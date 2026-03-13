> 本文為 [RFC 0809](https://rust-lang.github.io/rfcs/0809-box-and-in-for-stdlib.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: box_syntax, placement_in_syntax
- Start Date: 2015-02-04
- RFC PR: [rust-lang/rfcs#809](https://github.com/rust-lang/rfcs/pull/809)
- Rust Issue: [rust-lang/rust#22181](https://github.com/rust-lang/rust/issues/22181)

## 本 RFC 曾獲批准，但後來**已撤回**

詳情請見[摘要留言]。

[摘要留言]: https://github.com/rust-lang/rust/issues/27779#issuecomment-378416911

## 摘要

  * 將定置 new（placement-new）語法從 `box (<place-expr>) <expr>` 改為
    `in <place-expr> { <block> }`。

  * 將 `box <expr>` 改為多載運算子，依據預期型別選擇對應的實作。

  * 在 `core::ops` 中為兩種運算子使用不穩定的 trait，使 libstd 得以為這些多載運算子提供支援；這些 trait 保持不穩定，讓語言設計者在 1.0 之後仍可自由修訂底層協定。

  * 透過功能名稱 `placement_in_syntax` 對定置-`in` 語法進行功能閘控。

  * 多載的 `box <expr>` 將沿用功能名稱 `box_syntax`。

（注意：此處的 `<block>` 表示區塊運算式的內容，即：
```
<block> ::= [ <stmt> ';' | <item> ] * [ <expr> ]
```
這與參考手冊中 `block` 非終端符號的用法相同。）

## 動機

目標一：我們希望支援類似 C++ 定置 new 的操作，如先前在 [Placement Box RFC PR 470] 中所討論。

[Placement Box RFC PR 470]: https://github.com/rust-lang/rfcs/pull/470

目標二：我們也希望多載 `box` 語法，使更多型別（如 `Rc<T>` 和 `Arc<T>`）能享有避免中間複製的好處（即在建立 `Rc<T>` 或 `Arc<T>` 時，允許運算式直接將結果寫入其後備儲存空間）。

然而，在討論 [Placement Box RFC PR 470] 的過程中，有幾件事變得清楚：

 *  許多使用 `in` 關鍵字的語法，對於類似定置 new 的操作而言，都優於 `box (<place-expr>) <expr>`。

    提議的 `in`-based 語法可避免歧義，例如當需要用括號包住 `<expr>` 時，無需再寫成 `box () (<expr>)` 或 `box (alloc::HEAP) (<expr>)`。
    它也讓解析器在遇到 `in <place-expr> <expr>` 時能提供更清晰的錯誤訊息（比先前 `box <place-expr> <expr>` 的情況更清楚）。

 *  Rust 現在就承諾任何特定的定置-`in` 支援協定，會顯得過於倉促。[Placement Box RFC PR 470] 的討論中，許多參與者對那個複雜的協定感到不滿，尤其是因為它不支援 DST，而且未來潛在的語言改動可以讓那裡提出的協定大幅簡化。

因此，本 RFC 為 1.0 提出一個折衷方案：支援所需的語法，但不為終端使用者提供穩定的運算子實作支援。使用多載的 `box <expr>` 或 `in <place-expr> { <block> }` 運算子的唯一穩定方式，是搭配 stdlib 提供的型別（如 `Box<T>`）使用。

## 詳細設計

* 在 `core::ops` 中加入支援新運算子的 trait。
  本 RFC 不承諾任何特定的 trait 集合，
  因為它們目前不打算在 stdlib 外部實作。（不過，[附錄 A] 中提供了一個可運作的 trait 集合示範。）

  我們為運算子採用的任何協定都必須正確處理 panic；即 `box <expr>` 在 `<expr>` 計算過程中發生 panic 時，必須正確清理任何中間狀態，`in <place-expr> { <block> }` 亦同。

  （關於如何實現這一點，請參閱 [Placement Box RFC PR 470] 或 [附錄 A]。）

* 將 `box <expr>` 從內建語法（緊密整合 `Box<T>`）改為多載的 `box` 運算子，依據預期的回傳型別決定要建立哪種值。例如，如果 `Rc<T>` 擴充了對應運算子 trait 的實作，那麼：

  ```rust
  let x: Rc<_> = box format!("Hello");
  ```

  這將成為建立 `Rc<String>` 的合法方式，無需呼叫 `Rc::new` 函式。對於 `T` 是大型型別的情況，這在建立 `Rc<T>` 實例時會更有效率。（無論型別 `T` 為何，這也可以說是更簡潔易讀的語法。）

  請注意，此變更將要求終端使用者不再假設 `box <expr>` 必定產生 `Box<T>`；這樣的程式碼需要加上型別標註（例如寫明 `Box<_>`），或改用 `Box::new(<expr>)` 取代 `box <expr>`。

* 加入對 `in <place-expr> { <block> }` 的語法解析支援，作為定置運算子的基礎。

  從解析器中移除對 `box (<place-expr>) <expr>` 的支援。

  將 `in <place-expr> { <block> }` 實作為多載運算子，使用 `<place-expr>` 決定要執行的定置程式碼。

  注意：當 `<place-expr>` 只是一個識別字時，`<place-expr> { <block> }` 不會被解析為結構體字面值。我們透過與 `if` 運算式相同的方式來實現這一點：限制 `<place-expr>` 不包含結構體字面值（見 [RFC 92]）。

[RFC 92]: https://github.com/rust-lang/rfcs/blob/master/text/0092-struct-grammar.md

* 本 RFC 為 `box <expr>` 運算子提議的唯一穩定實作是 `Box<T>`。哪些其他型別應支援與 `box <expr>` 的整合，是程式庫設計問題，需要經過慣例與程式庫穩定化流程。

  同樣，本 RFC 不為 `in <place-expr> { <block> }` 運算子提議*任何*穩定的實作。（`in <place-expr> { <block> }` 整合的明顯候選者是 `Vec::emplace_back` 方法；但同樣地，要加入哪些此類方法是程式庫設計問題，超出本 RFC 的範疇。）

  （[附錄 A] 中提供了一個示範如何在其他型別上支援這些運算子的範例實作。）

* 在不同的功能識別字下對兩種語法分別進行功能閘控，這樣我們就可以選擇為其中一種語法解除閘控而不影響另一種。（即我們對非多載的 `box <expr>` 已有豐富經驗，但對此處描述的定置-`in` 幾乎毫無經驗。）

## 缺點

* 終端使用者可能會惱火於無法自行為多載-`box` 和定置-`in` 運算子添加實作。但是，想要這樣做的使用者可能正在使用 nightly 發布頻道，而該頻道沒有同樣的穩定性限制。

* 目前實作的去糖（desugaring）無法推斷在 `box <expr> as Box<Trait>` 這樣的運算式中，`box <expr>` 應該計算為某個 `Box<_>`。pnkfelix 發現這是因為編譯器本身的弱點（[Rust PR 22012]）。

  同樣，目前實作的去糖與型別推斷和隱式強制轉型到 trait 物件的組合互動不佳。也就是說，當 `box <expr>` 在如下情境中使用時：
  ```
  fn foo(Box<SomeTrait>) { ... }
  foo(box some_expr());
  ```
  型別推斷系統會嘗試將 `Box<SomeTrait>` 型別與 `::protocol::Boxed::finalize(place)` 的回傳型別統一。這也可能是由於編譯器的弱點，但這一點並不立即顯而易見。

  [附錄 B] 有一個完整的程式碼片段（使用與另一個附錄中類似的去糖），說明了兩個出現此弱點的案例。

[Rust PR 22012]: https://github.com/rust-lang/rust/pull/22012

## 替代方案

* 我們可以保留 `box (<place-expr>) <expr>` 語法。很難看出其優勢，除非（1.）我們能識別出許多能同時從多載-`box` 和定置-`in` 中獲益的型別，或者（2.）我們預期到與 `box` 模式語法的某種整合，這將促使使用 `box` 關鍵字進行定置操作。

* 我們可以使用 `in (<place-expr>) <expr>` 語法。本 RFC 的早期版本使用了這個替代方案。它在當前程式碼庫上更容易實作，但我不知道有任何其他優勢。（或許括號比大括號更「輕量」？）

* 過去已提出許多其他的定置語法；例如請參閱 [RFC PR 405] 的討論以及[先前的定置 RFC][RFC Surface Syntax Discussion]。

  我希望滿足的主要限制是：
  1. 不在 Rust 語法中引入歧義
  2. 維持從左到右的求值順序（因此位置應出現在文字中值運算式的左側）。

  除此之外，我對任何特定語法並沒有特別的偏好。

  一個可能讓反對定置-`in` 無 `box` 形式的人滿意的特定替代方案是：
  `box (in <place-expr>) <expr>`。

[RFC PR 405]: https://github.com/rust-lang/rfcs/issues/405

[RFC Surface Syntax Discussion]: https://github.com/pnkfelix/rfcs/blob/fsk-placement-box-rfc/text/0000-placement-box.md#same-semantics-but-different-surface-syntax

* 什麼都不做。即不接受任何不穩定的僅限 libstd 協定用於定置-`in` 和多載-`box`。這樣也說得過去，但有些遺憾，因為過去一些使用者已指出中間複製是效能低落的來源，而正確使用 `box <expr>` 和定置-`in` 可以幫助消除中間複製。

## 未解決的問題

本 RFC 代表了 `box`/`in` 的當前計畫。然而，在 [RFC 討論][809] 中出現了一些問題，包括可能使 `in` 關鍵字不再必要的設計替代方案。在本 RFC 的工作可以解除功能閘控之前，這些問題應獲得令人滿意的解答：

* 編譯器的型別推斷和強制轉型系統是否能豐富到多載的 `box` 和 `in` 可以無縫使用的程度？還是在支援多載時，型別標注是不可避免的？

  特別是，我在此假設目前的某些弱點不能歸咎於範例去糖的任何特定細節。

  （關於顯示 `rustc` 當前弱點的範例程式碼，請見 [附錄 B]。）
* 我們是否要改變 `in(place) expr` / `in place { expr }` 的語法？
* 我們是否完全需要 `in`，還是可以用未來可能的功能（如 `DerefSet` 或 `&out` 等）取代？
* 我們是否希望以某種方式改進協定？
  - 請注意，協定被特意排除在本 RFC 之外。
  - 是否支援 DST 運算式，如 `box [22, ..count]`（其中 `count` 是動態值）？
  - 是否有協定能利用更高階的語言功能？

## 附錄

### 附錄 A：運算子 trait 範例
[附錄 A]: #附錄-a運算子-trait-範例

目標是展示以下程式碼可以透過適當的去糖和 trait 定義在現今的 Rust 中運作。

```rust
fn main() {
    use std::rc::Rc;

    let mut v = vec![1,2];
    in v.emplace_back() { 3 }; // has return type `()`
    println!("v: {:?}", v); // prints [1,2,3]

    let b4: Box<i32> = box 4;
    println!("b4: {}", b4);

    let b5: Rc<i32> = box 5;
    println!("b5: {}", b5);

    let b6 = in HEAP { 6 }; // return type Box<i32>
    println!("b6: {}", b6);
}
```

為了示範以上內容，本附錄提供了現今可運行的程式碼；它示範了提議的運算子的範例協定。
（以下整個程式碼區塊應可在例如剪貼至 http::play.rust-lang.org 時運作。）

```rust
#![feature(unsafe_destructor)] // (hopefully unnecessary soon with RFC PR 769)
#![feature(alloc)]

// The easiest way to illustrate the desugaring is by implementing
// it with macros.  So, we will use the macro `in_` for placement-`in`
// and the macro `box_` for overloaded-`box`; you should read
// `in_!( (<place-expr>) <expr> )` as if it were `in <place-expr> { <expr> }`
// and
// `box_!( <expr> )` as if it were `box <expr>`.

// The two macros have been designed to both 1. work with current Rust
// syntax (which in some cases meant avoiding certain associated-item
// syntax that currently causes the compiler to ICE) and 2. infer the
// appropriate code to run based only on either `<place-expr>` (for
// placement-`in`) or on the expected result type (for
// overloaded-`box`).

macro_rules! in_ {
    (($placer:expr) $value:expr) => { {
        let p = $placer;
        let mut place = ::protocol::Placer::make_place(p);
        let raw_place = ::protocol::Place::pointer(&mut place);
        let value = $value;
        unsafe {
            ::std::ptr::write(raw_place, value);
            ::protocol::InPlace::finalize(place)
        }
    } }
}

macro_rules! box_ {
    ($value:expr) => { {
        let mut place = ::protocol::BoxPlace::make_place();
        let raw_place = ::protocol::Place::pointer(&mut place);
        let value = $value;
        unsafe {
            ::std::ptr::write(raw_place, value);
            ::protocol::Boxed::finalize(place)
        }
    } }
}

// Note that while both desugarings are very similar, there are some
// slight differences.  In particular, the placement-`in` desugaring
// uses `InPlace::finalize(place)`, which is a `finalize` method that
// is overloaded based on the `place` argument (the type of which is
// derived from the `<place-expr>` input); on the other hand, the
// overloaded-`box` desugaring uses `Boxed::finalize(place)`, which is
// a `finalize` method that is overloaded based on the expected return
// type. Thus, the determination of which `finalize` method to call is
// derived from different sources in the two desugarings.

// The above desugarings refer to traits in a `protocol` module; these
// are the traits that would be put into `std::ops`, and are given
// below.

mod protocol {

/// Both `in PLACE { BLOCK }` and `box EXPR` desugar into expressions
/// that allocate an intermediate "place" that holds uninitialized
/// state.  The desugaring evaluates EXPR, and writes the result at
/// the address returned by the `pointer` method of this trait.
///
/// A `Place` can be thought of as a special representation for a
/// hypothetical `&uninit` reference (which Rust cannot currently
/// express directly). That is, it represents a pointer to
/// uninitialized storage.
///
/// The client is responsible for two steps: First, initializing the
/// payload (it can access its address via `pointer`). Second,
/// converting the agent to an instance of the owning pointer, via the
/// appropriate `finalize` method (see the `InPlace`.
///
/// If evaluating EXPR fails, then the destructor for the
/// implementation of Place to clean up any intermediate state
/// (e.g. deallocate box storage, pop a stack, etc).
pub trait Place<Data: ?Sized> {
    /// Returns the address where the input value will be written.
    /// Note that the data at this address is generally uninitialized,
    /// and thus one should use `ptr::write` for initializing it.
    fn pointer(&mut self) -> *mut Data;
}

/// Interface to implementations of  `in PLACE { BLOCK }`.
///
/// `in PLACE { BLOCK }` effectively desugars into:
///
/// ```
/// let p = PLACE;
/// let mut place = Placer::make_place(p);
/// let raw_place = Place::pointer(&mut place);
/// let value = { BLOCK };
/// unsafe {
///     std::ptr::write(raw_place, value);
///     InPlace::finalize(place)
/// }
/// ```
///
/// The type of `in PLACE { BLOCK }` is derived from the type of `PLACE`;
/// if the type of `PLACE` is `P`, then the final type of the whole
/// expression is `P::Place::Owner` (see the `InPlace` and `Boxed`
/// traits).
///
/// Values for types implementing this trait usually are transient
/// intermediate values (e.g. the return value of `Vec::emplace_back`)
/// or `Copy`, since the `make_place` method takes `self` by value.
pub trait Placer<Data: ?Sized> {
    /// `Place` is the intermediate agent guarding the
    /// uninitialized state for `Data`.
    type Place: InPlace<Data>;

    /// Creates a fresh place from `self`.
    fn make_place(self) -> Self::Place;
}

/// Specialization of `Place` trait supporting `in PLACE { BLOCK }`.
pub trait InPlace<Data: ?Sized>: Place<Data> {
    /// `Owner` is the type of the end value of `in PLACE { BLOCK }`
    ///
    /// Note that when `in PLACE { BLOCK }` is solely used for
    /// side-effecting an existing data-structure,
    /// e.g. `Vec::emplace_back`, then `Owner` need not carry any
    /// information at all (e.g. it can be the unit type `()` in that
    /// case).
    type Owner;

    /// Converts self into the final value, shifting
    /// deallocation/cleanup responsibilities (if any remain), over to
    /// the returned instance of `Owner` and forgetting self.
    unsafe fn finalize(self) -> Self::Owner;
}

/// Core trait for the `box EXPR` form.
///
/// `box EXPR` effectively desugars into:
///
/// ```
/// let mut place = BoxPlace::make_place();
/// let raw_place = Place::pointer(&mut place);
/// let value = $value;
/// unsafe {
///     ::std::ptr::write(raw_place, value);
///     Boxed::finalize(place)
/// }
/// ```
///
/// The type of `box EXPR` is supplied from its surrounding
/// context; in the above expansion, the result type `T` is used
/// to determine which implementation of `Boxed` to use, and that
/// `<T as Boxed>` in turn dictates determines which
/// implementation of `BoxPlace` to use, namely:
/// `<<T as Boxed>::Place as BoxPlace>`.
pub trait Boxed {
    /// The kind of data that is stored in this kind of box.
    type Data;  /* (`Data` unused b/c cannot yet express below bound.) */
    type Place; /* should be bounded by BoxPlace<Self::Data> */

    /// Converts filled place into final owning value, shifting
    /// deallocation/cleanup responsibilities (if any remain), over to
    /// returned instance of `Self` and forgetting `filled`.
    unsafe fn finalize(filled: Self::Place) -> Self;
}

/// Specialization of `Place` trait supporting `box EXPR`.
pub trait BoxPlace<Data: ?Sized> : Place<Data> {
    /// Creates a globally fresh place.
    fn make_place() -> Self;
}

} // end of `mod protocol`

// Next, we need to see sample implementations of these traits.
// First, `Box<T>` needs to support overloaded-`box`: (Note that this
// is not the desired end implementation; e.g.  the `BoxPlace`
// representation here is less efficient than it could be. This is
// just meant to illustrate that an implementation *can* be made;
// i.e. that the overloading *works*.)
//
// Also, just for kicks, I am throwing in `in HEAP { <block> }` support,
// though I do not think that needs to be part of the stable libstd.

struct HEAP;

mod impl_box_for_box {
    use protocol as proto;
    use std::mem;
    use super::HEAP;

    struct BoxPlace<T> { fake_box: Option<Box<T>> }

    fn make_place<T>() -> BoxPlace<T> {
        let t: T = unsafe { mem::zeroed() };
        BoxPlace { fake_box: Some(Box::new(t)) }
    }

    unsafe fn finalize<T>(mut filled: BoxPlace<T>) -> Box<T> {
        let mut ret = None;
        mem::swap(&mut filled.fake_box, &mut ret);
        ret.unwrap()
    }

    impl<'a, T> proto::Placer<T> for HEAP {
        type Place = BoxPlace<T>;
        fn make_place(self) -> BoxPlace<T> { make_place() }
    }

    impl<T> proto::Place<T> for BoxPlace<T> {
        fn pointer(&mut self) -> *mut T {
            match self.fake_box {
                Some(ref mut b) => &mut **b as *mut T,
                None => panic!("impossible"),
            }
        }
    }

    impl<T> proto::BoxPlace<T> for BoxPlace<T> {
        fn make_place() -> BoxPlace<T> { make_place() }
    }

    impl<T> proto::InPlace<T> for BoxPlace<T> {
        type Owner = Box<T>;
        unsafe fn finalize(self) -> Box<T> { finalize(self) }
    }

    impl<T> proto::Boxed for Box<T> {
        type Data = T;
        type Place = BoxPlace<T>;
        unsafe fn finalize(filled: BoxPlace<T>) -> Self { finalize(filled) }
    }
}

// Second, it might be nice if `Rc<T>` supported overloaded-`box`.
//
// (Note again that this may not be the most efficient implementation;
// it is just meant to illustrate that an implementation *can* be
// made; i.e. that the overloading *works*.)

mod impl_box_for_rc {
    use protocol as proto;
    use std::mem;
    use std::rc::{self, Rc};

    struct RcPlace<T> { fake_box: Option<Rc<T>> }

    impl<T> proto::Place<T> for RcPlace<T> {
        fn pointer(&mut self) -> *mut T {
            if let Some(ref mut b) = self.fake_box {
                if let Some(r) = rc::get_mut(b) {
                    return r as *mut T
                }
            }
            panic!("impossible");
        }
    }

    impl<T> proto::BoxPlace<T> for RcPlace<T> {
        fn make_place() -> RcPlace<T> {
            unsafe {
                let t: T = mem::zeroed();
                RcPlace { fake_box: Some(Rc::new(t)) }
            }
        }
    }

    impl<T> proto::Boxed for Rc<T> {
        type Data = T;
        type Place = RcPlace<T>;
        unsafe fn finalize(mut filled: RcPlace<T>) -> Self {
            let mut ret = None;
            mem::swap(&mut filled.fake_box, &mut ret);
            ret.unwrap()
        }
    }
}

// Third, we want something to demonstrate placement-`in`. Let us use
// `Vec::emplace_back` for that:

mod impl_in_for_vec_emplace_back {
    use protocol as proto;

    use std::mem;

    struct VecPlacer<'a, T:'a> { v: &'a mut Vec<T> }
    struct VecPlace<'a, T:'a> { v: &'a mut Vec<T> }

    pub trait EmplaceBack<T> { fn emplace_back(&mut self) -> VecPlacer<T>; }

    impl<T> EmplaceBack<T> for Vec<T> {
        fn emplace_back(&mut self) -> VecPlacer<T> { VecPlacer { v: self } }
    }

    impl<'a, T> proto::Placer<T> for VecPlacer<'a, T> {
        type Place = VecPlace<'a, T>;
        fn make_place(self) -> VecPlace<'a, T> { VecPlace { v: self.v } }
    }

    impl<'a, T> proto::Place<T> for VecPlace<'a, T> {
        fn pointer(&mut self) -> *mut T {
            unsafe {
                let idx = self.v.len();
                self.v.push(mem::zeroed());
                &mut self.v[idx]
            }
        }
    }
    impl<'a, T> proto::InPlace<T> for VecPlace<'a, T> {
        type Owner = ();
        unsafe fn finalize(self) -> () {
            mem::forget(self);
        }
    }

    #[unsafe_destructor]
    impl<'a, T> Drop for VecPlace<'a, T> {
        fn drop(&mut self) {
            unsafe {
                mem::forget(self.v.pop())
            }
        }
    }
}

// Okay, that's enough for us to actually demonstrate the syntax!
// Here's our `fn main`:

fn main() {
    use std::rc::Rc;
    // get hacked-in `emplace_back` into scope
    use impl_in_for_vec_emplace_back::EmplaceBack;

    let mut v = vec![1,2];
    in_!( (v.emplace_back()) 3 );
    println!("v: {:?}", v);

    let b4: Box<i32> = box_!( 4 );
    println!("b4: {}", b4);

    let b5: Rc<i32> = box_!( 5 );
    println!("b5: {}", b5);

    let b6 = in_!( (HEAP) 6 ); // return type Box<i32>
    println!("b6: {}", b6);
}
```

### 附錄 B：去糖、型別推斷與強制轉型之間的互動範例
[附錄 B]: #附錄-b去糖型別推斷與強制轉型之間的互動範例

以下程式碼可在當前版本的 Rust `box` 語法下運作，但在今日的 Rust 中，對 `box` 去糖後的版本需要某種型別標注才能正常運作。

（以下程式碼使用 `cfg` 屬性，以便輕鬆切換揭示弱點的細微變化。）

```rust
#![feature(box_syntax)]

// NOTE: Scroll down to "START HERE"

fn main() { }

macro_rules! box_ {
    ($value:expr) => { {
        let mut place = ::BoxPlace::make();
        let raw_place = ::Place::pointer(&mut place);
        let value = $value;
        unsafe { ::std::ptr::write(raw_place, value); ::Boxed::fin(place) }
    } }
}

// (Support traits and impls for examples below.)

pub trait BoxPlace<Data: ?Sized> : Place<Data> { fn make() -> Self; }
pub trait Place<Data: ?Sized> { fn pointer(&mut self) -> *mut Data; }
pub trait Boxed { type Place; fn fin(filled: Self::Place) -> Self; }

struct BP<T: ?Sized> { _fake_box: Option<Box<T>> }

impl<T> BoxPlace<T> for BP<T> { fn make() -> BP<T> { make_pl() } }
impl<T: ?Sized> Place<T> for BP<T> { fn pointer(&mut self) -> *mut T { pointer(self) } }
impl<T: ?Sized> Boxed for Box<T> { type Place = BP<T>; fn fin(x: BP<T>) -> Self { finaliz(x) } }

fn make_pl<T>() -> BP<T> { loop { } }
fn finaliz<T: ?Sized>(mut _filled: BP<T>) -> Box<T> { loop { } }
fn pointer<T: ?Sized>(_p: &mut BP<T>) -> *mut T { loop { } }

// START HERE

pub type BoxFn<'a> = Box<Fn() + 'a>;

#[cfg(all(not(coerce_works1),not(coerce_works2),not(coerce_works3)))]
pub fn coerce<'a, F>(f: F) -> BoxFn<'a> where F: Fn(), F: 'a { box_!( f ) }

#[cfg(coerce_works1)]
pub fn coerce<'a, F>(f: F) -> BoxFn<'a> where F: Fn(), F: 'a {   box  f   }

#[cfg(coerce_works2)]
pub fn coerce<'a, F>(f: F) -> BoxFn<'a> where F: Fn(), F: 'a { let b: Box<_> = box_!( f ); b }

#[cfg(coerce_works3)] // (This one assumes PR 22012 has landed)
pub fn coerce<'a, F>(f: F) -> BoxFn<'a> where F: Fn(), F: 'a { box_!( f ) as BoxFn }


trait Duh { fn duh() -> Self; }

#[cfg(all(not(duh_works1),not(duh_works2)))]
impl<T> Duh for Box<[T]> { fn duh() -> Box<[T]> { box_!( [] ) } }

#[cfg(duh_works1)]
impl<T> Duh for Box<[T]> { fn duh() -> Box<[T]> {   box  [] } }

#[cfg(duh_works2)]
impl<T> Duh for Box<[T]> { fn duh() -> Box<[T]> { let b: Box<[_; 0]> =  box_!( [] ); b } }
```

你可以傳入 `--cfg duh_worksN` 和 `--cfg coerce_worksM`（適當的 `N` 和 `M`）來看到它們編譯成功。以下是嘗試的轉錄，包含型別推斷在去糖中失敗的案例。

```
% rustc /tmp/foo6.rs --cfg duh_works1 --cfg coerce_works1
% rustc /tmp/foo6.rs --cfg duh_works1 --cfg coerce_works2
% rustc /tmp/foo6.rs --cfg duh_works2 --cfg coerce_works1
% rustc /tmp/foo6.rs --cfg duh_works1
/tmp/foo6.rs:10:25: 10:41 error: the trait `Place<F>` is not implemented for the type `BP<core::ops::Fn()>` [E0277]
/tmp/foo6.rs:10         let raw_place = ::Place::pointer(&mut place);
                                        ^~~~~~~~~~~~~~~~
/tmp/foo6.rs:7:1: 14:2 note: in expansion of box_!
/tmp/foo6.rs:37:64: 37:76 note: expansion site
/tmp/foo6.rs:9:25: 9:41 error: the trait `core::marker::Sized` is not implemented for the type `core::ops::Fn()` [E0277]
/tmp/foo6.rs:9         let mut place = ::BoxPlace::make();
                                       ^~~~~~~~~~~~~~~~
/tmp/foo6.rs:7:1: 14:2 note: in expansion of box_!
/tmp/foo6.rs:37:64: 37:76 note: expansion site
error: aborting due to 2 previous errors
% rustc /tmp/foo6.rs                  --cfg coerce_works1
/tmp/foo6.rs:10:25: 10:41 error: the trait `Place<[_; 0]>` is not implemented for the type `BP<[T]>` [E0277]
/tmp/foo6.rs:10         let raw_place = ::Place::pointer(&mut place);
                                        ^~~~~~~~~~~~~~~~
/tmp/foo6.rs:7:1: 14:2 note: in expansion of box_!
/tmp/foo6.rs:52:51: 52:64 note: expansion site
/tmp/foo6.rs:9:25: 9:41 error: the trait `core::marker::Sized` is not implemented for the type `[T]` [E0277]
/tmp/foo6.rs:9         let mut place = ::BoxPlace::make();
                                       ^~~~~~~~~~~~~~~~
/tmp/foo6.rs:7:1: 14:2 note: in expansion of box_!
/tmp/foo6.rs:52:51: 52:64 note: expansion site
error: aborting due to 2 previous errors
%
```

我想表達的重點是：兩個案例看起來都可以透過明確的型別標注來解決。這是否是可接受的代價，是個合理的問題。

 * 請注意，型別標注對 `fn duh` 的案例尤其令人惱火，因為需要保持型別中陣列長度與運算式產生的陣列長度一致。這可能促使將萬用字元 `_` 在型別運算式中的使用延伸到包含萬用字元常數，用於陣列長度，即：`[T; _]`。

`fn coerce` 範例來自 `libsyntax` crate 中 `fn combine_structure` 函式的使用。

`fn duh` 範例來自 `Box<[T]>` 的 `Default` trait 實作。

兩個範例都是強制轉型的實例；`fn coerce` 範例嘗試表達將 `Box<Type>` 強制轉型為 `Box<Trait>`（即建立 trait 物件），而 `fn duh` 範例嘗試表達將 `Box<[T; k]>`（具體而言是 `[T; 0]`）強制轉型為 `Box<[T]>`。兩者都是從指向已知大小型別的指標轉換為指向未知大小型別的指標。

（也許有一種方式可以通用地處理這兩個案例；pnkfelix 對強制轉型如何與型別推斷互動的現狀並不夠熟悉。）

[809]: https://github.com/rust-lang/rfcs/pull/809
