> 本文為 [RFC 1845](https://rust-lang.github.io/rfcs/1845-shared-from-slice.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `shared_from_slice`
- Start Date: 2017-01-05
- RFC PR: [rust-lang/rfcs#1845](https://github.com/rust-lang/rfcs/pull/1845)
- Rust Issue: [rust-lang/rust#40475](https://github.com/rust-lang/rust/issues/40475)

## 摘要
[summary]: #summary

本 RFC 提議新增以下 API：`From<&[T]> for Rc<[T]>`（其中 [`T: Clone`][Clone] 或 [`T: Copy`][Copy]）以及 `From<&str> for Rc<str>`。此外，也會新增 `From<Vec<T>> for Rc<[T]>` 和 `From<Box<T: ?Sized>> for Rc<T>`。

相同的 API 也會同步新增至 [`Arc`][Arc]。

## 動機
[motivation]: #motivation

### 快取與[字串駐留（string interning）][string interning]

這些 [`From`][From] trait 的實作，尤其是後者——即 `From<&str>`——在處理任何形式的切片（slice）快取時非常有用。

這特別適用於*可控制的*[字串駐留][string interning]，你可以透過將 [`Rc`][Rc] 放入 [`HashSet`][HashSet] 的方式（如 `HashSet<Rc<str>>`）來低成本地快取字串。

字串駐留範例：

```rust
#![feature(ptr_eq)]
#![feature(shared_from_slice)]
use std::rc::Rc;
use std::collections::HashSet;
use std::mem::drop;

fn cache_str(cache: &mut HashSet<Rc<str>>, input: &str) -> Rc<str> {
     // If the input hasn't been cached, do it:
     if !cache.contains(input) {
         cache.insert(input.into());
     }

    // Retrieve the cached element.
    cache.get(input).unwrap().clone()
}

let first   = "hello world!";
let second  = "goodbye!";
let mut set = HashSet::new();

// Cache the slices:
let rc_first  = cache_str(&mut set, first);
let rc_second = cache_str(&mut set, second);
let rc_third  = cache_str(&mut set, second);

// The contents match:
assert_eq!(rc_first.as_ref(),  first);
assert_eq!(rc_second.as_ref(), second);
assert_eq!(rc_third.as_ref(),  rc_second.as_ref());

// It was cached:
assert_eq!(set.len(), 2);
drop(set);
assert_eq!(Rc::strong_count(&rc_first),  1);
assert_eq!(Rc::strong_count(&rc_second), 2);
assert_eq!(Rc::strong_count(&rc_third),  2);
assert!(Rc::ptr_eq(&rc_second, &rc_third));
```

可以想像這樣的使用場景：你有一棵[抽象語法樹（AST）][Abstract Syntax Tree]，其中有大量重複的字串字面值。例如，[XML] 文件中的[命名空間（namespace）][namespace]往往會重複出現許多次。

[tendril] crate 就實作了一種駐留形式：
> 緩衝區共享透過執行緒本地（非原子）的引用計數來實現。

同時提供 `From<&[T]>` 的實作（不僅限於 [`&str`][str]）也很有用，因為有時需要處理非 UTF-8 字串，例如 `&[u8]`。這也可以潛在地複用於 [`Path`][Path]、[`OsStr`][OsStr]。

### `unsafe` 程式碼的安全抽象

在 Rust 目前的狀態下，要提供這些實作需要大量的 `unsafe` 程式碼。因此，為了確保實作的安全性，最好在標準函式庫中完成。

### [`RcBox`][RcBox] 未公開

此外，由於 [`RcBox`][RcBox] 並未從 [`std::rc`][std::rc] 公開暴露，若不對 [`Rc`][Rc] 的內部佈局做假設，就無法在標準函式庫外部實作這些功能。替代方案是自行實作完整的 [`Rc`][Rc]，但這需要使用大量功能開關（feature gate），使得在近期的穩定版 Rust 上使用這些功能幾乎不可行。

### 關於 [`Arc`][Arc]

對於 [`Arc`][Arc] 而言，執行 `.clone()` 的同步開銷可能大於使用 `Arc<Box<str>>` 的開銷。但一旦克隆完成，`Arc<str>` 的解參考（dereference）因為資料局部性的關係，可能會更有效率。

[`Rc`][Rc] 的大多數動機也適用於 [`Arc`][Arc]，但使用情境可能較少。因此，為 [`Arc`][Arc] 新增相同 API 的必要性不那麼明顯。不過，可以考慮將其用於多執行緒駐留，例如使用 `Arc<Mutex<HashSet<Arc<str>>>>` 這樣的型別。

由於 [`Rc`][Rc] 與 [`Arc`][Arc] 的記憶體佈局非常相似，幾乎相同的實作可以用於 `From<&[T]> for Arc<[T]>` 和 `From<&str> for Arc<str>`。這樣做也符合一致性原則。

綜合以上考量，為 [`Arc`][Arc] 新增這些 API 是合理的。

## 詳細設計
[design]: #detailed-design

### 現有實作
[theres-already-an-implementation]: #theres-already-an-implementation

[`alloc::rc`][Rc] 中[已有某種形式的實作](https://doc.rust-lang.org/nightly/src/alloc/rc.rs.html#417-440)，但它隱藏在功能開關 `rustc_private` 之下，據作者所知，這個功能開關永遠不會穩定化。該實作在撰寫本文當日的內容如下：

```rust
impl Rc<str> {
    /// Constructs a new `Rc<str>` from a string slice.
    #[doc(hidden)]
    #[unstable(feature = "rustc_private",
               reason = "for internal use in rustc",
               issue = "0")]
    pub fn __from_str(value: &str) -> Rc<str> {
        unsafe {
            // Allocate enough space for `RcBox<str>`.
            let aligned_len = 2 + (value.len() + size_of::<usize>() - 1) / size_of::<usize>();
            let vec = RawVec::<usize>::with_capacity(aligned_len);
            let ptr = vec.ptr();
            forget(vec);
            // Initialize fields of `RcBox<str>`.
            *ptr.offset(0) = 1; // strong: Cell::new(1)
            *ptr.offset(1) = 1; // weak: Cell::new(1)
            ptr::copy_nonoverlapping(value.as_ptr(), ptr.offset(2) as *mut u8, value.len());
            // Combine the allocation address and the string length into a fat pointer to `RcBox`.
            let rcbox_ptr: *mut RcBox<str> = mem::transmute([ptr as usize, value.len()]);
            assert!(aligned_len * size_of::<usize>() == size_of_val(&*rcbox_ptr));
            Rc { ptr: Shared::new(rcbox_ptr) }
        }
    }
}
```

其構想是以該實作為基礎，將其推廣至 [`Vec`][Vec] 和[切片][slice]，並針對 [`&str`][str] 做特化，同時為兩者提供文件說明。

### [`Copy`][Copy] 與 [`Clone`][Clone]
[copy-clone]: #copy-clone

對於 `From<&[T]> for Rc<[T]>` 的實作，若使用 `ptr::copy_nonoverlapping`，則 `T` 必須是 [`Copy`][Copy]，因為這依賴於直接複製位元組是記憶體安全的。若改用迴圈呼叫 [`T::clone()`][Clone]，則 `T` 只需是 [`Clone`][Clone] 即可，但這比使用 `ptr::copy_nonoverlapping` 更慢。

### [`Vec`][Vec] 與 [`Box`][Box]

對於 `From<Vec<T>> for Rc<[T]>` 的實作，`T` 不需要是 [`Copy`][Copy] 或 [`Clone`][Clone]。輸入的向量已擁有有效的 `T` 元素，這些元素直接按位元組複製過去。複製完所有元素後，它們在向量中不再被擁有，向量隨即被釋放。遺憾的是，在此階段，向量使用的記憶體無法被重複利用——這在未來可能會改變。

[`Box`][Box] 的情況與此類似。

### 建議實作

實際的實作大致如下：

#### 針對 [`Rc`][Rc]

```rust
#[inline(always)]
unsafe fn slice_to_rc<'a, T, U, W, C>(src: &'a [T], cast: C, write_elems: W)
   -> Rc<U>
where U: ?Sized,
      W: FnOnce(&mut [T], &[T]),
      C: FnOnce(*mut RcBox<[T]>) -> *mut RcBox<U> {
    // Compute space to allocate for `RcBox<U>`.
    let susize = mem::size_of::<usize>();
    let aligned_len = 2 + (mem::size_of_val(src) + susize - 1) / susize;

    // Allocate enough space for `RcBox<U>`.
    let vec = RawVec::<usize>::with_capacity(aligned_len);
    let ptr = vec.ptr();
    forget(vec);

    // Combine the allocation address and the slice length into a
    // fat pointer to RcBox<[T]>.
    let rbp = slice::from_raw_parts_mut(ptr as *mut T, src.len())
                as *mut [T] as *mut RcBox<[T]>;

    // Initialize fields of RcBox<[T]>.
    (*rbp).strong.set(1);
    (*rbp).weak.set(1);
    write_elems(&mut (*rbp).value, src);

    // Recast to RcBox<U> and yield the Rc:
    let rcbox_ptr = cast(rbp);
    assert_eq!(aligned_len * susize, mem::size_of_val(&*rcbox_ptr));
    Rc { ptr: Shared::new(rcbox_ptr) }
}

#[unstable(feature = "shared_from_slice",
           reason = "TODO",
           issue = "TODO")]
impl<T> From<Vec<T>> for Rc<[T]> {
    /// Constructs a new `Rc<[T]>` from a `Vec<T>`.
    /// The allocated space of the `Vec<T>` is not reused,
    /// but new space is allocated and the old is deallocated.
    /// This happens due to the internal layout of `Rc`.
    ///
    /// # Examples
    ///
    /// ```
    /// #![feature(shared_from_slice)]
    /// use std::rc::Rc;
    ///
    /// let arr = [1, 2, 3];
    /// let vec = vec![Box::new(1), Box::new(2), Box::new(3)];
    /// let rc: Rc<[Box<usize>]> = Rc::from(vec);
    /// assert_eq!(rc.len(), arr.len());
    /// for (x, y) in rc.iter().zip(&arr) {
    ///     assert_eq!(**x, *y);
    /// }
    /// ```
    #[inline]
    fn from(mut vec: Vec<T>) -> Self {
        unsafe {
            let rc = slice_to_rc(vec.as_slice(), |p| p, |dst, src|
                ptr::copy_nonoverlapping(
                    src.as_ptr(), dst.as_mut_ptr(), src.len())
            );
            // Prevent vec from trying to drop the elements:
            vec.set_len(0);
            rc
        }
    }
}

#[unstable(feature = "shared_from_slice",
           reason = "TODO",
           issue = "TODO")]
impl<'a, T: Clone> From<&'a [T]> for Rc<[T]> {
    /// Constructs a new `Rc<[T]>` by cloning all elements from the shared slice
    /// [`&[T]`][slice]. The length of the reference counted slice will be exactly
    /// the given [slice].
    ///
    /// # Examples
    ///
    /// ```
    /// #![feature(shared_from_slice)]
    /// use std::rc::Rc;
    ///
    /// #[derive(PartialEq, Clone, Debug)]
    /// struct Wrap(u8);
    ///
    /// let arr = [Wrap(1), Wrap(2), Wrap(3)];
    /// let rc: Rc<[Wrap]> = Rc::from(arr.as_ref());
    /// assert_eq!(rc.as_ref(), &arr);   // The elements match.
    /// assert_eq!(rc.len(), arr.len()); // The lengths match.
    /// ```
    ///
    /// Using the [`Into`][Into] trait:
    ///
    /// ```
    /// #![feature(shared_from_slice)]
    /// use std::rc::Rc;
    ///
    /// #[derive(PartialEq, Clone, Debug)]
    /// struct Wrap(u8);
    ///
    /// let rc: Rc<[Wrap]> = arr.as_ref().into();
    /// assert_eq!(rc.as_ref(), &arr);   // The elements match.
    /// assert_eq!(rc.len(), arr.len()); // The lengths match.
    /// ```
    ///
    /// [Into]: https://doc.rust-lang.org/std/convert/trait.Into.html
    /// [slice]: https://doc.rust-lang.org/std/primitive.slice.html
    #[inline]
    default fn from(slice: &'a [T]) -> Self {
        unsafe {
            slice_to_rc(slice, |p| p, |dst, src| {
                for (d, s) in dst.iter_mut().zip(src) {
                    ptr::write(d, s.clone())
                }
            })
        }
    }
}

#[unstable(feature = "shared_from_slice",
           reason = "TODO",
           issue = "TODO")]
impl<'a, T: Copy> From<&'a [T]> for Rc<[T]> {
    /// Constructs a new `Rc<[T]>` from a shared slice [`&[T]`][slice].
    /// All elements in the slice are copied and the length is exactly that of
    /// the given [slice]. In this case, `T` must be `Copy`.
    ///
    /// # Examples
    ///
    /// ```
    /// #![feature(shared_from_slice)]
    /// use std::rc::Rc;
    ///
    /// let arr = [1, 2, 3];
    /// let rc  = Rc::from(arr);
    /// assert_eq!(rc.as_ref(), &arr);   // The elements match.
    /// assert_eq!(rc.len(), arr.len()); // The length is the same.
    /// ```
    ///
    /// Using the [`Into`][Into] trait:
    ///
    /// ```
    /// #![feature(shared_from_slice)]
    /// use std::rc::Rc;
    ///
    /// let arr          = [1, 2, 3];
    /// let rc: Rc<[u8]> = arr.as_ref().into();
    /// assert_eq!(rc.as_ref(), &arr);   // The elements match.
    /// assert_eq!(rc.len(), arr.len()); // The length is the same.
    /// ```
    ///
    /// [Into]: ../../std/convert/trait.Into.html
    /// [slice]: ../../std/primitive.slice.html
    #[inline]
    fn from(slice: &'a [T]) -> Self {
        unsafe {
            slice_to_rc(slice, |p| p, <[T]>::copy_from_slice)
        }
    }
}

#[unstable(feature = "shared_from_slice",
           reason = "TODO",
           issue = "TODO")]
impl<'a> From<&'a str> for Rc<str> {
    /// Constructs a new `Rc<str>` from a [string slice].
    /// The underlying bytes are copied from it.
    ///
    /// # Examples
    ///
    /// ```
    /// #![feature(shared_from_slice)]
    /// use std::rc::Rc;
    ///
    /// let slice = "hello world!";
    /// let rc: Rc<str> = Rc::from(slice);
    /// assert_eq!(rc.as_ref(), slice);    // The elements match.
    /// assert_eq!(rc.len(), slice.len()); // The length is the same.
    /// ```
    ///
    /// Using the [`Into`][Into] trait:
    ///
    /// ```
    /// #![feature(shared_from_slice)]
    /// use std::rc::Rc;
    ///
    /// let slice = "hello world!";
    /// let rc: Rc<str> = slice.into();
    /// assert_eq!(rc.as_ref(), slice);    // The elements match.
    /// assert_eq!(rc.len(), slice.len()); // The length is the same.
    /// ```
    ///
    /// This can be useful in doing [string interning], and caching your strings.
    ///
    /// ```
    /// // For Rc::ptr_eq
    /// #![feature(ptr_eq)]
    ///
    /// #![feature(shared_from_slice)]
    /// use std::rc::Rc;
    /// use std::collections::HashSet;
    /// use std::mem::drop;
    ///
    /// fn cache_str(cache: &mut HashSet<Rc<str>>, input: &str) -> Rc<str> {
    ///     // If the input hasn't been cached, do it:
    ///     if !cache.contains(input) {
    ///         cache.insert(input.into());
    ///     }
    ///
    ///     // Retrieve the cached element.
    ///     cache.get(input).unwrap().clone()
    /// }
    ///
    /// let first   = "hello world!";
    /// let second  = "goodbye!";
    /// let mut set = HashSet::new();
    ///
    /// // Cache the slices:
    /// let rc_first  = cache_str(&mut set, first);
    /// let rc_second = cache_str(&mut set, second);
    /// let rc_third  = cache_str(&mut set, second);
    ///
    /// // The contents match:
    /// assert_eq!(rc_first.as_ref(),  first);
    /// assert_eq!(rc_second.as_ref(), second);
    /// assert_eq!(rc_third.as_ref(),  rc_second.as_ref());
    ///
    /// // It was cached:
    /// assert_eq!(set.len(), 2);
    /// drop(set);
    /// assert_eq!(Rc::strong_count(&rc_first),  1);
    /// assert_eq!(Rc::strong_count(&rc_second), 2);
    /// assert_eq!(Rc::strong_count(&rc_third),  2);
    /// assert!(Rc::ptr_eq(&rc_second, &rc_third));
    ///
    /// [string interning]: https://en.wikipedia.org/wiki/String_interning
    fn from(slice: &'a str) -> Self {
        // This is safe since the input was valid utf8 to begin with, and thus
        // the invariants hold.
        unsafe {
            let bytes = slice.as_bytes();
            slice_to_rc(bytes, |p| p as *mut RcBox<str>, <[u8]>::copy_from_slice)
        }
    }
}

#[unstable(feature = "shared_from_slice",
           reason = "TODO",
           issue = "TODO")]
impl<T: ?Sized> From<Box<T>> for Rc<T> {
    /// Constructs a new `Rc<T>` from a `Box<T>` where `T` can be unsized.
    /// The allocated space of the `Box<T>` is not reused,
    /// but new space is allocated and the old is deallocated.
    /// This happens due to the internal layout of `Rc`.
    ///
    /// # Examples
    ///
    /// ```
    /// #![feature(shared_from_slice)]
    /// use std::rc::Rc;
    ///
    /// let arr = [1, 2, 3];
    /// let vec = vec![Box::new(1), Box::new(2), Box::new(3)].into_boxed_slice();
    /// let rc: Rc<[Box<usize>]> = Rc::from(vec);
    /// assert_eq!(rc.len(), arr.len());
    /// for (x, y) in rc.iter().zip(&arr) {
    ///     assert_eq!(**x, *y);
    /// }
    /// ```
    #[inline]
    fn from(boxed: Box<T>) -> Self {
        unsafe {
            // Compute space to allocate + alignment for `RcBox<T>`.
            let sizeb  = mem::size_of_val(&*boxed);
            let alignb = mem::align_of_val(&*boxed);
            let align  = cmp::max(alignb, mem::align_of::<usize>());
            let size   = offset_of_unsafe!(RcBox<T>, value) + sizeb;

            // Allocate the space.
            let alloc  = heap::allocate(size, align);

            // Cast to fat pointer: *mut RcBox<T>.
            let bptr      = Box::into_raw(boxed);
            let rcbox_ptr = {
                let mut tmp = bptr;
                ptr::write(&mut tmp as *mut _ as *mut * mut u8, alloc);
                tmp as *mut RcBox<T>
            };

            // Initialize fields of RcBox<T>.
            (*rcbox_ptr).strong.set(1);
            (*rcbox_ptr).weak.set(1);
            ptr::copy_nonoverlapping(
                bptr as *const u8,
                (&mut (*rcbox_ptr).value) as *mut T as *mut u8,
                sizeb);

            // Deallocate box, we've already forgotten it.
            heap::deallocate(bptr as *mut u8, sizeb, alignb);

            // Yield the Rc:
            assert_eq!(size, mem::size_of_val(&*rcbox_ptr));
            Rc { ptr: Shared::new(rcbox_ptr) }
        }
    }
}
```

這些實作對零長度的切片和向量也同樣適用。

隨著未來有更多安全抽象可用，或許可以用更少的 `unsafe` 程式碼來重寫。但這不會改變 API 本身，因此永遠不會造成破壞性變更。

#### 針對 [`Arc`][Arc]

為求簡潔，使用上述實作並替換以下內容：
+ `slice_to_rc` 改為 `slice_to_arc`
+ `RcBox` 改為 `ArcInner`
+ `rcbox_ptr` 改為 `arcinner_ptr`
+ `Rc` 改為 `Arc`

## 如何教導這些概念
[how-we-teach-this]: #how-we-teach-this

`impl` 中提供的文件說明應已足夠。

## 缺點
[drawbacks]: #drawbacks

主要缺點是會增加標準函式庫的體積。

## 替代方案
[alternatives]: #alternatives

1. 只為 [`T: Copy`][Copy] 實作，跳過 [`T: Clone`][Clone]。
2. 讓其他函式庫來實作。但如[動機][motivation]一節中所說，[`RcBox`][RcBox] 未公開以及自行實作 [`Rc`][Rc] 替代品所需的大量功能開關，使這個選項效益甚低。
3. 只為 [`Rc`][Rc] 實作，跳過 [`Arc`][Arc]。
4. 跳過 [`Vec`][Vec] 的實作。
4. 只為 [`Vec`][Vec] 實作。
5. 跳過 [`Box`][Box] 的實作。
6. 使用 [`AsRef`][AsRef]。例如，將 `impl<'a> From<&'a str> for Rc<str>` 改為 `impl From<AsRef<str>> for Rc<str>`。這可能讓 API 更符合人體工學，但可能會與一致性規則衝突，阻礙其他預期的 impl。本 RFC 目前傾向不使用此方案。
7. 將這些 [`From`][From] trait 實作改為 [`&str`][str] 上的方法（如 `.into_rc_str()`）以及 [`&[T]`][slice] 上的方法（如 `.into_rc_slice()`）。本 RFC 目前傾向使用 [`From`][From] 實作，以求統一性和人體工學——只需記住一個方法名稱而非多個。也可以參考 [`String::into_boxed_str`][into_boxed_str] 和 [`Vec::into_boxed_slice`][into_boxed_slice]，這些方法與此類似，差別在於本提案使用 [`From`][From] trait，且轉換目標是共享智慧指標。
8. **同時**在 [`Rc`][Rc] 和 [`Arc`][Arc] 上以[關聯函式][associated functions]的形式新增這些 API，如下所示：

```rust
impl<T: Clone> Rc<[T]> {
    fn from_slice(slice: &[T]) -> Self;
}

impl Rc<str> {
  fn from_str(slice: &str) -> Self;
}

impl<T: Clone> Arc<[T]> {
    fn from_slice(slice: &[T]) -> Self;
}

impl Arc<str> {
  fn from_str(slice: &str) -> Self;
}
```

## 未解決問題
[unresolved]: #unresolved-questions

+ 是否應該為 `Rc<[T]>` 新增特殊版本的 [`make_mut`][make_mut]？可能的形式如下：
```rust
impl<T> Rc<[T]> where T: Clone {
    fn make_mut_slice(this: &mut Rc<[T]>) -> &mut [T]
}
```

<!-- references -->
[Box]: https://doc.rust-lang.org/alloc/boxed/struct.Box.html
[Vec]: https://doc.rust-lang.org/std/collections/struct.HashSet.html
[Clone]: https://doc.rust-lang.org/std/clone/trait.Clone.html
[Copy]: https://doc.rust-lang.org/std/marker/trait.Copy.html
[From]: https://doc.rust-lang.org/std/convert/trait.From.html
[Rc]: https://doc.rust-lang.org/std/rc/struct.Rc.html
[Arc]: https://doc.rust-lang.org/std/sync/struct.Arc.html
[HashSet]: https://doc.rust-lang.org/std/collections/struct.HashSet.html
[str]: https://doc.rust-lang.org/std/primitive.str.html
[Path]: https://doc.rust-lang.org/std/path/struct.Path.html
[OsStr]: https://doc.rust-lang.org/std/ffi/struct.OsStr.html
[RcBox]: https://doc.rust-lang.org/src/alloc/rc.rs.html#242-246
[std::rc]: https://doc.rust-lang.org/std/rc/index.html
[slice]: https://doc.rust-lang.org/std/primitive.slice.html
[into_boxed_str]: https://doc.rust-lang.org/std/string/struct.String.html#method.into_boxed_str
[into_boxed_slice]: https://doc.rust-lang.org/std/vec/struct.Vec.html#method.into_boxed_slice
[AsRef]: https://doc.rust-lang.org/std/convert/trait.AsRef.html
[string interning]: https://en.wikipedia.org/wiki/String_interning
[tendril]: https://kmcallister.github.io/docs/html5ever/tendril/struct.Tendril.html
[Abstract Syntax Tree]: https://en.wikipedia.org/wiki/Abstract_syntax_tree
[XML]: https://en.wikipedia.org/wiki/XML
[namespace]: https://www.w3.org/TR/xml-names11/
[associated functions]: https://doc.rust-lang.org/book/method-syntax.html#associated-functions
[make_mut]: https://doc.rust-lang.org/stable/std/rc/struct.Rc.html#method.make_mut

<!-- references -->
