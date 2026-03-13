> 本文為 [RFC 2580](https://rust-lang.github.io/rfcs/2580-ptr-meta.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `ptr-meta`
- Start Date: 2018-10-26
- RFC PR: https://github.com/rust-lang/rfcs/pull/2580
- Rust Issue: https://github.com/rust-lang/rust/issues/81513

## 摘要
[summary]: #summary

新增泛型 API，允許操作胖指標的中繼資料：

* 命名中繼資料的型別（作為關聯型別）
* 從指標中提取中繼資料
* 從資料指標和中繼資料重建指標
* 將虛擬函式表（vtable）——即 trait 物件的中繼資料——表示為具有有限 API 的型別

本 RFC *不*提議定義自訂動態大小型別的機制，但嘗試與未來的相關提案保持相容。


## 背景
[background]: #background

典型的高階程式碼不需要擔心胖指標，
無論 `Foo` 是否為 DST，參考 `&Foo` 都能「正常運作」。
但不安全程式碼（例如自訂集合函式庫）可能需要分別存取胖指標的各個組成部分。

在 Rust 1.11 中，我們從標準函式庫中*移除*了 [`std::raw::Repr`] trait 和 [`std::raw::Slice`] 型別。
`Slice` 可以透過 `transmute` 轉換為 `&[U]` 或 `&mut [U]` 切片參考，
因為它保證具有相同的記憶體佈局。
這被更具體且較不危險的
`std::slice::from_raw_parts` 和 `std::slice::from_raw_parts_mut` 函式所取代，
加上 `as_ptr` 和 `len` 方法，可以分別提取胖指標的各個組成部分。

對於 trait 物件，我們仍有一個不穩定的 `std::raw::TraitObject` 型別，
只能與 `transmute` 一起使用：

```rust
#[repr(C)]
pub struct TraitObject {
    pub data: *mut (),
    pub vtable: *mut (),
}
```

[`std::raw::Repr`]: https://doc.rust-lang.org/1.10.0/std/raw/trait.Repr.html
[`std::raw::Slice`]: https://doc.rust-lang.org/1.10.0/std/raw/struct.Slice.html
[`std::raw::TraitObject`]: https://doc.rust-lang.org/1.30.0/std/raw/struct.TraitObject.html


## 動機
[motivation]: #motivation

我們現在在穩定版 Rust 中擁有 API，讓不安全程式碼可以自由且可靠地操作切片，
存取胖指標的各個組成部分，然後重新組裝它們。
然而 `std::raw::TraitObject` 仍然是不穩定的，
而且它可能不是我們想要穩定化的 API 風格，
因為它鼓勵危險的 `transmute` 呼叫。
這是操作現有 Rust 型別的可用 API 中的一個「漏洞」。

例如[這個函式庫][lib]將多個不同大小的 trait 物件
儲存在連續記憶體中，連同它們的虛擬函式表指標，
並在迭代過程中從分開的資料指標和虛擬函式表指標重新建立胖指標。

新的 `Thin` trait 別名也將一些 API 擴展到 [extern types]，
這些 API 之前不必要地限制為 `Sized` 型別，
因為過去沒有辦法在泛型程式碼中表達指標的「薄」性質。

[lib]: https://play.rust-lang.org/?version=nightly&mode=debug&edition=2015&gist=bbeecccc025f5a7a0ad06086678e13f3


## 指南層級說明
[guide-level-explanation]: #guide-level-explanation


讓我們建構一個類似 `Box<dyn Trait>` 的泛型型別，
但虛擬函式表指標儲存在堆積記憶體中，緊鄰值旁邊，
使得指標是薄的。
首先，讓我們處理一些樣板程式碼：

```rust
use std::marker::{PhantomData, Unsize};
use std::ptr::{self, DynMetadata};

trait DynTrait<Dyn> = Pointee<Metadata=DynMetadata<Dyn>>;

pub struct ThinBox<Dyn: ?Sized + DynTrait<Dyn>> {
    ptr: ptr::NonNull<WithMeta<()>>,
    phantom: PhantomData<Dyn>,
}

#[repr(C)]
struct WithMeta<T: ?Sized> {
    vtable: DynMetadata,
    value: T,
}
```

由於 [unsized rvalues] 尚未實作，
我們的建構子將從實作我們 trait 的具體型別進行「取消大小化」（unsize）。
`Unsize` 約束確保我們可以從 `&S` 轉型為 `&Dyn` trait 物件，
並建構適當的中繼資料。

[unsized rvalues]: https://github.com/rust-lang/rust/issues/48055

我們讓 `Box` 來處理記憶體佈局計算和配置：

```rust
impl<Dyn: ?Sized + DynTrait> ThinBox<Dyn> {
    pub fn new_unsize<S>(value: S) -> Self where S: Unsize<Dyn> {
        let vtable = ptr::metadata(&value as &Dyn);
        let ptr = NonNull::from(Box::leak(Box::new(WithMeta { vtable, value }))).cast();
        ThinBox { ptr, phantom: PhantomData }
    }
}
```

（另一個可能的建構子是 `pub fn new_copy(value: &Dyn) where Dyn: Copy`，
但它會涉及稍微多一點的程式碼。）

存取值需要知道其對齊方式：

```rust
impl<Dyn: ?Sized + DynTrait> ThinBox<Dyn> {
    fn data_ptr(&self) -> *mut () {
        unsafe {
            let offset = std::mem::size_of::<DynMetadata<Dyn>();
            let value_align = self.ptr.as_ref().vtable.align();
            let offset = align_up_to(offset, value_align);
            (self.ptr.as_ptr() as *mut u8).add(offset) as *mut ()
        }
    }
}

/// <https://github.com/rust-lang/rust/blob/1.30.0/src/libcore/alloc.rs#L199-L219>
fn align_up_to(offset: usize, align: usize) -> usize {
    offset.wrapping_add(align).wrapping_sub(1) & !align.wrapping_sub(1)
}

// Similarly Deref
impl<Dyn: ?Sized + DynTrait> DerefMut for ThinBox<Dyn> {
    fn deref_mut(&mut self) -> &mut Dyn {
        unsafe {
            &mut *<*mut Dyn>::from_raw_parts(self.data_ptr(), *self.ptr.as_ref().vtable)
        }
    }
}
```

最後，在 `Drop` 中我們可能無法再次利用 `Box`，
因為原始的 `Sized` 型別 `S` 在此時並非靜態已知。

```rust
impl<Dyn: ?Sized + DynTrait> Drop for ThinBox<Dyn> {
    fn drop(&mut self) {
        unsafe {
            let layout = /* left as an exercise for the reader */;
            ptr::drop_in_place::<Dyn>(&mut **self);
            alloc::dealloc(self.ptr.cast(), layout);
        }
    }
}
```


## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

以下完整定義的 API
被新增到 `core::ptr` 並在 `std::ptr` 中重新匯出：

* 一個 `Pointee` trait，
  自動為所有型別實作
  （類似於 `Sized` 和 `Unsize` 的自動實作方式）。
* 一個 `Thin` [trait 別名][trait alias]。
  如果本 RFC 在 trait 別名之前實作，
  `Thin` 的使用應替換為其定義。
* 一個 `metadata` 自由函式
* 一個 `DynMetadata` 結構體
* `*const T`、`*mut T` 和 `NonNull<T>` 各自的 `from_raw_parts` 建構子。

同一模組中 `null()` 和 `null_mut()` 函式的約束，
以及 `NonNull::dangling` 建構子，
從（隱含的）`T: Sized` 改為 `T: ?Sized + Thin`。
`NonNull::cast` 方法的 `U` 型別參數也是如此。
這使得這些函式可以與 [extern types] 一起使用。

`Pointee` trait 為所有型別實作。
在泛型程式碼中可以依賴這一點，
即使型別參數 `T` 沒有明確的 `T: Pointee` 約束。
這類似於 `Any` trait 可以在沒有明確 `T: Any` 約束的情況下使用，
只需要 `T: 'static`，因為存在一個全面實作 `impl<T: 'static> Any for T {…}`。
（除了 `Pointee` 不限於 `'static`。）

就 `as` 運算子允許的指標轉型而言，
如果 `T: Thin` 而非 `T: Sized`，則指向 `T` 的指標被視為薄指標。
這同樣包含 extern types。

`std::raw::TraitObject` 和 `std::raw` 被棄用並最終移除。

[trait alias]: https://github.com/rust-lang/rust/issues/41517
[extern types]: https://github.com/rust-lang/rust/issues/43467

```rust
/// This trait is automatically implemented for every type.
///
/// Raw pointer types and reference types in Rust can be thought of as made of two parts:
/// a data pointer that contains the memory address of the value, and some metadata.
///
/// For statically-sized types (that implement the `Sized` traits)
/// as well as for `extern` types,
/// pointers are said to be "thin": metadata is zero-sized and its type is `()`.
///
/// Pointers to [dynamically-sized types][dst] are said to be "fat"
/// and have non-zero-sized metadata:
///
/// * For structs whose last field is a DST, metadata is the metadata for the last field
/// * For the `str` type, metadata is the length in bytes as `usize`
/// * For slice types like `[T]`, metadata is the length in items as `usize`
/// * For trait objects like `dyn SomeTrait`, metadata is [`DynMetadata<Self>`][DynMetadata]
///   (e.g. `DynMetadata<dyn SomeTrait>`).
///
/// In the future, the Rust language may gain new kinds of types
/// that have different pointer metadata.
///
/// Pointer metadata can be extracted from a pointer or reference with the [`metadata`] function.
/// The data pointer can be extracted by casting a (fat) pointer
/// to a (thin) pointer to a `Sized` type with the `as` operator,
/// for example `(x: &dyn SomeTrait) as *const SomeTrait as *const ()`
/// or `(x: *const dyn SomeTrait).cast::<()>()`.
///
/// [dst]: https://doc.rust-lang.org/nomicon/exotic-sizes.html#dynamically-sized-types-dsts
#[lang = "pointee"]
pub trait Pointee {
    /// The type for metadata in pointers and references to `Self`.
    type Metadata: Copy + Send + Sync + Ord + Hash + Unpin;
}

/// Pointers to types implementing this trait alias are "thin":
///
/// ```rust
/// fn this_never_panics<T: std::ptr::Thin>() {
///     assert_eq!(std::mem::size_of::<&T>(), std::mem::size_of::<usize>())
/// }
/// ```
pub trait Thin = Pointee<Metadata=()>;

/// Extract the metadata component of a pointer.
///
/// Values of type `*mut T`, `&T`, or `&mut T` can be passed directly to this function
/// as they implicitly coerce to `*const T`.
/// For example:
///
/// ```
/// assert_eq(std::ptr::metadata("foo"), 3_usize);
/// ```
///
/// Note that the data component of a (fat) pointer can be extracted by casting
/// to a (thin) pointer to any `Sized` type:
///
/// ```
/// # trait SomeTrait {}
/// # fn example(something: &SomeTrait) {
/// let object: &SomeTrait = something;
/// let data_ptr = object as *const SomeTrait as *const ();
/// # }
/// ```
pub fn metadata<T: ?Sized>(ptr: *const T) -> <T as Pointee>::Metadata {…}

impl<T: ?Sized> *const T {
    pub fn from_raw_parts(data: *const (), meta: <T as Pointee>::Metadata) -> Self {…}
}

impl<T: ?Sized> *mut T {
    pub fn from_raw_parts(data: *mut (), meta: <T as Pointee>::Metadata) -> Self {…}
}

impl<T: ?Sized> NonNull<T> {
    pub fn from_raw_parts(data: NonNull<()>, meta: <T as Pointee>::Metadata) -> Self {
        unsafe {
            NonNull::new_unchecked(<*mut _>::from_raw_parts(data.as_ptr(), meta))
        }
    }
}

/// The metadata for a `DynTrait = dyn SomeTrait` trait object type.
///
/// It is a pointer to a vtable (virtual call table)
/// that represents all the necessary information
/// to manipulate the concrete type stored inside a trait object.
/// The vtable notably it contains:
///
/// * type size
/// * type alignment
/// * a pointer to the type's `drop_in_place` impl (may be a no-op for plain-old-data)
/// * pointers to all the methods for the type's implementation of the trait
///
/// Note that the first three are special because they're necessary to allocate, drop,
/// and deallocate any trait object.
///
/// It is possible to name this struct with a type parameter that is not a `dyn` trait object
/// (for example `DynMetadata<u64>`) but not to obtain a meaningful value of that struct.
#[derive(Copy, Clone)]
pub struct DynMetadata<DynTrait: ?Sized> {
    // Private fields
    vtable_ptr: ptr::NonNull<()>,
    phantom: PhantomData<DynTrait>
}

impl<DynTrait: ?Sized> DynMetadata<DynTrait> {
    /// Returns the size of the type associated with this vtable.
    pub fn size(self) -> usize { ... }

    /// Returns the alignment of the type associated with this vtable.
    pub fn align(self) -> usize { ... }

    /// Returns the size and alignment together as a `Layout`
    pub fn layout(self) -> alloc::Layout {
        unsafe {
            alloc::Layout::from_size_align_unchecked(self.size(), self.align())
        }
    }
}
```


## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

現狀是需要此功能的程式碼（例如[動機]中連結的程式碼）
需要對 `std::raw::TraitObject` 進行 transmute 轉換，
或使用其複製版本（以相容穩定版 Rust）。
此外，在建構資料指標需要知道具體型別對齊方式的情況下，
需要建立一個懸空指標，例如 `0x8000_0000_usize as *mut ()`。
目前不清楚當 `ptr: *const dyn SomeTrait` 的資料指標是懸空的時候，
`std::mem::align_of(&*ptr)` 是否為未定義行為。

本 RFC 的[前一個版本][2579]提議了一個 `DynTrait`，
它只會為 `dyn SomeTrait` 這樣的 trait 物件實作。
那時沒有 `Metadata` 關聯型別，`DynMetadata` 被硬編碼在 trait 中。
除了更具通用性以及（希望能）與未來的自訂 DST 提案更相容之外，
本 RFC 還解決了如果未來新增具有超胖指標（含多個虛擬函式表指標）的 trait 物件會發生什麼的問題。
（答案：它們可以使用不同的中繼資料型別，
可能類似 `(DynMetadata<dyn Trait>, DynMetadata<dyn OtherTrait>)`。）

[2579]: https://github.com/rust-lang/rfcs/pull/2579


## 先前技術
[prior-art]: #prior-art

先前的[自訂動態大小型別][cdst] RFC 已被延後。
[Internals 討論串 #6663][6663] 採用了相同的想法，
並且在通用性方面更加雄心勃勃。
除了 `DynMetadata` 的方法外，本 RFC 提議了該討論串內容的子集。

[cdst]: https://github.com/rust-lang/rfcs/pull/1524
[6663]: https://internals.rust-lang.org/t/pre-erfc-lets-fix-dsts/6663


## 未解決問題
[unresolved-questions]: #unresolved-questions

* `Pointee` 的命名。[Internals 討論串 #6663][6663] 使用了 `Referent`。

* `DynMetadata` 的位置。是否有比 `std::ptr` 更合適的模組？

* `DynMetadata` 是否應該沒有型別參數？
  這可能會減少單態化成本，
  但會強制要求大小、對齊和解構指標
  在每個虛擬函式表中位於相同的位置（偏移量）。
  不過，將它們保持在相同位置可能本來就是理想的，以保持程式碼大小較小。

* `Thin` 的命名。
  這個名稱簡短而優雅，但 `T: Thin` 暗示 `T` 本身是薄的，
  而不是指向 `T` 的指標和參考是薄的。

* `Thin` 的位置。放在 `std::marker` 中是否更好？

* `Thin` 是否應該作為 `Sized` 的超級 trait？
  或者對靜態大小型別使用胖指標是否有意義？

* 是否有其他泛型標準函式庫 API 像 `ptr::null()` 一樣
  有（隱含的）`T: Sized` 約束，不必要地排除了 extern types？

* `<*mut _>::from_raw_parts` 及相關函式是否應該是 `unsafe fn`？

* API 設計：自由函式 vs. `*mut _` 和 `*const _` 上的方法/建構子？

* 新增回傳 `(*const (), T::Metadata)` 的 `into_raw_parts`？
  使用 `cast` 方法轉型為 `Sized` 型別來提取地址作為薄指標
  較不容易被發現。
  可能*取代* metadata 函式？
