> 本文為 [RFC 3617](https://rust-lang.github.io/rfcs/3617-precise-capturing.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `precise_capturing`
- Start Date: 2024-04-03
- RFC PR: [rust-lang/rfcs#3617](https://github.com/rust-lang/rfcs/pull/3617)
- Tracking Issue: [rust-lang/rust#123432](https://github.com/rust-lang/rust/issues/123432)

## 摘要
[summary]: #summary

本 RFC 新增 `use<..>` 語法，用於指定哪些泛型參數應被不透明的 RPIT 式 `impl Trait` 型別所捕獲，例如 `impl use<'t, T> Trait`。這解決了過度捕獲的問題，並將允許生命週期捕獲規則 2024 在 Rust 2024 中針對 RPIT 完整穩定化。

## 動機
[motivation]: #motivation

### 背景

Rust 中 RPIT 式的不透明 `impl Trait` 型別會*捕獲*特定的泛型參數。

*捕獲*一個泛型參數意味著該參數可以在稍後為該不透明型別註冊的隱藏型別中使用。任何未被捕獲的泛型參數都無法使用。

然而，被捕獲但*未*被隱藏型別使用的泛型參數仍然會影響借用檢查。這導致了*過度捕獲*的現象。請考慮：

```rust
fn foo<T>(_: T) -> impl Sized {}
//                 ^^^^^^^^^^
//                 ^ The returned opaque type captures `T`
//                   but the hidden type does not.

fn bar(x: ()) -> impl Sized + 'static {
    foo(&x)
//~^ ERROR returns a value referencing data owned by the
//~|       current function
}
```

在這個範例中，我們會說 `foo` *過度捕獲*了型別參數 `T`。`foo` 回傳的隱藏型別並未*使用* `T`，然而它（及其所包含的任何生命週期組成部分）都是回傳的不透明型別的一部分。這導致了我們上面看到的錯誤。

過度捕獲以經常令人驚訝和沮喪的方式限制了呼叫者使用回傳的不透明型別。在當今的 Rust 中沒有好的方法來解決這個問題。

### 生命週期捕獲規則 2024

所有作用域內的型別參數都會被隱式捕獲到 RPIT 式的 `impl Trait` 不透明型別中。在 Rust 2021 及更早版本中，對於獨立函式及固有函式和方法上的 RPIT，除非在不透明型別的邊界中命名了生命週期參數，否則不會隱式捕獲它們。這導致了「`Captures` 技巧」的使用等問題。更多詳情請參見 [RFC 3498][]。

在 RFC 3498 中，我們決定在所有版本中，對於我們正在穩定化的新功能（如特徵中的回傳位置 `impl Trait`（RPITIT）和關聯型別位置 `impl Trait`（ATPIT）），捕獲 RPIT 式 `impl Trait` 不透明型別中所有作用域內的泛型參數，並從 Rust 2024 版本開始，對獨立函式及固有函式和方法上的 RPIT 捕獲所有作用域內的泛型參數。這樣做使語言更加可預測和一致，消除了奇怪的「技巧」，並透過解決關鍵問題，允許了 RPITIT 的穩定化。

然而，Rust 2024 中 RPIT 捕獲規則的擴展意味著，一些現有的 RPIT 用法在遷移到 Rust 2024 時，現在會捕獲先前未被捕獲的生命週期參數，這可能導致程式碼編譯失敗。例如，請考慮：

```rust
//@ edition: 2021
fn foo<'t>(_: &'t ()) -> impl Sized {}

fn bar(x: ()) -> impl Sized + 'static {
    foo(&x)
}
```

根據 Rust 2021 的規則，這段程式碼是被接受的，因為 `'t` 不會被隱式捕獲到回傳的不透明型別中。當遷移到 Rust 2024 時，`'t` 生命週期將被捕獲，因此這將無法編譯，就像之前過度捕獲型別參數的類似範例一樣。

我們需要某種方式來遷移這類程式碼。

[RFC 3498]: https://github.com/rust-lang/rfcs/blob/master/text/3498-lifetime-capture-rules-2024.md

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

在所有版本中，RPIT 式的 `impl Trait` 不透明型別可以在任何邊界之前包含 `use<..>`，以指定捕獲哪些作用域內的泛型參數，或不捕獲任何作用域內的泛型參數（使用 `use<>`）。如果提供了 `use<..>`，它將完全覆蓋隱式捕獲泛型參數的規則。

理解 `use<..>` 的一種方式是，在 Rust 中，`use` 將事物*帶入作用域*，而在這裡我們是將特定的泛型參數帶入隱藏型別的作用域中。

例如，我們可以透過以下方式解決原始動機範例中的過度捕獲：

```rust
fn foo<T>(_: T) -> impl use<> Sized {}
//                 ^^^^^^^^^^^^^^^^
//                 ^ Captures nothing.
```

類似地，我們可以使用它來避免過度捕獲生命週期參數，以便將程式碼遷移到 Rust 2024：

```rust
fn foo<'t>(_: &'t ()) -> impl use<> Sized {}
//                       ^^^^^^^^^^^^^^^^
//                       ^ Captures nothing.
```

我們可以使用它來捕獲一些泛型參數但不捕獲其他的：

```rust
fn foo<'t, T, U>(_: &'t (), _: T, y: U) -> impl use<U> Sized { y }
//                                         ^^^^^^^^^^^^^^^^^
//                                         ^ Captures `U` only.
```

### 泛型常數參數

除了型別和生命週期參數外，我們還可以使用它來捕獲泛型常數參數：

```rust
fn foo<'t, const C: u8>(_: &'t ()) -> impl use<C> Sized { C }
//                                    ^^^^^^^^^^^^^^^^^
//                                    ^ Captures `C` only.
```

### 從外層固有 impl 捕獲

我們可以從外層固有 impl 捕獲泛型參數：

```rust
struct Ty<'a, 'b>(&'a (), &'b ());

impl<'a, 'b> Ty<'a, 'b> {
    fn foo(x: &'a (), _: &'b ()) -> impl use<'a> Sized { x }
    //                              ^^^^^^^^^^^^^^^^^^
    //                              ^ Captures `'a` only.
}
```

### 從外層特徵 impl 捕獲

我們可以從外層特徵 impl 捕獲泛型參數：

```rust
trait Trait<'a, 'b> {
    type Foo;
    fn foo(_: &'a (), _: &'b ()) -> Self::Foo;
}

impl<'a, 'b> Trait<'a, 'b> for () {
    type Foo = impl use<'a> Sized;
    //         ^^^^^^^^^^^^^^^^^^
    //         ^ Captures `'a` only.
    fn foo(x: &'a (), _: &'b ()) -> Self::Foo { x }
}
```

### 在特徵定義中捕獲

我們可以從特徵定義中捕獲泛型參數：

```rust
trait Trait<'a, 'b> {
    fn foo(_: &'a (), _: &'b ()) -> impl use<'a, Self> Sized;
    //                              ^^^^^^^^^^^^^^^^^^^^^^^^
    //                              ^ Captures `'a` and `Self` only.
}
```

### 捕獲省略的生命週期

我們可以捕獲省略的生命週期：

```rust
fn foo(x: &()) -> impl use<'_> Sized { x }
//                ^^^^^^^^^^^^^^^^^^
//                ^ Captures `'_` only.
```

### 與 `for<..>` 結合使用

`use<..>` 規格器適用於整個 `impl Trait` 不透明型別。相比之下，`for<..>` 繫結器適用於不透明型別中的個別*邊界*。因此，當兩者在同一型別中使用時，`use<..>` 總是出現在前面。例如：

```rust
fn foo<T>(_: T) -> impl use<T> for<'a> FnOnce(&'a ()) { |&()| () }
```

### 可選的尾隨逗號

與 Rust 中其他泛型引數列表一樣，`use<..>` 規格器中的尾隨逗號是可選的：

```rust
fn foo1<T>(_: T) -> impl use<T> Sized {} //~ OK.
fn foo2<T>(_: T) -> impl use<T,> Sized {} //~ Also OK.
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 語法

[`impl Trait` 的語法][syntax for `impl Trait`]被修訂並擴展如下：

[syntax for `impl Trait`]: https://doc.rust-lang.org/nightly/reference/types/impl-trait.html

> _ImplTraitType_ :
> &nbsp;&nbsp; `impl` _UseCaptures_<sup>?</sup> [_TypeParamBounds_][]
>
> _ImplTraitTypeOneBound_ :
> &nbsp;&nbsp; `impl` _UseCaptures_<sup>?</sup> [_TraitBound_][]
>
> _UseCaptures_ :\
> &nbsp;&nbsp; `use` _UseCapturesGenericArgs_
>
> _UseCapturesGenericArgs_ :\
> &nbsp;&nbsp; &nbsp;&nbsp; `<` `>` \
> &nbsp;&nbsp; | `<` \
> &nbsp;&nbsp; &nbsp;&nbsp; ( _UseCapturesGenericArg_ `,`)<sup>\*</sup> \
> &nbsp;&nbsp; &nbsp;&nbsp; _UseCapturesGenericArg_ `,`<sup>?</sup> \
> &nbsp;&nbsp; &nbsp;&nbsp; `>`
>
> _UseCapturesGenericArg_ :\
> &nbsp;&nbsp; &nbsp;&nbsp; [LIFETIME_OR_LABEL][] \
> &nbsp;&nbsp; | [IDENTIFIER][]

[IDENTIFIER]: https://doc.rust-lang.org/nightly/reference/identifiers.html
[LIFETIME_OR_LABEL]: https://doc.rust-lang.org/nightly/reference/tokens.html#lifetimes-and-loop-labels
[_TraitBound_]: https://doc.rust-lang.org/nightly/reference/trait-bounds.html
[_TypeParamBounds_]: https://doc.rust-lang.org/nightly/reference/trait-bounds.html

### 參考脫糖

以下的脫糖可用於回答 `use<..>` 在泛型參數捕獲方面的預期運作方式。

#### RPIT 中 `use<..>` 的參考脫糖

關聯型別位置 `impl Trait`（ATPIT）可以更冗長地用於控制不透明型別中泛型參數的捕獲。我們可以用它來描述 `use<..>` 的語義。如果我們考慮以下程式碼：

```rust
use core::marker::PhantomData;

struct C<'s, 't, S, T, const CS: u8, const CT: u8> {
    _p: PhantomData<(&'s (), &'t (), S, T)>,
}

struct Ty<'s, S, const CS: u8>(&'s (), S);
impl<'s, S, const CS: u8> Ty<'s, S, CS> {
    pub fn f<'t, T, const CT: u8>(
    ) -> impl use<'s, 't, S, T, CS, CT> Sized {
        //    ^^^^^^^^^^^^^^^^^^^^^^^^^
        // This is the `use<..>` specifier to desugar.
        C::<'s, 't, S, T, CS, CT> { _p: PhantomData }
    }
}
```

那麼我們可以如下脫糖，不使用 `use<..>` 規格器，同時在泛型參數捕獲方面保留等效語義：

```rust
use core::marker::PhantomData;

struct C<'s, 't, S, T, const CS: u8, const CT: u8> {
    _p: PhantomData<(&'s (), &'t (), S, T)>,
}

struct Ty<'s, S, const CS: u8>(&'s (), S);
impl<'s, S, const CS: u8> Ty<'s, S, CS> {
    pub fn f<'t, T, const CT: u8>(
    ) -> <() as _0::H>::Opaque<'s, 't, S, T, CS, CT> {
        //                     ^^^^^^^^^^^^^^^^^^^^
        // These are the arguments given to the `use<..>` specifier.
        //
        // Reducing what is captured by removing arguments from
        // `use<..>` is equivalent to removing arguments from this
        // list and as needed below.
        <() as _0::H>::f::<'s, 't, S, T, CS, CT>()
    }
}

mod _0 {
    use super::*;
    pub trait H {
        type Opaque<'s, 't, S, T, const CS: u8, const CT: u8>;
        fn f<'s, 't, S, T, const CS: u8, const CT: u8>(
        ) -> Self::Opaque<'s, 't, S, T, CS, CT>;
    }
    impl H for () {
        type Opaque<'s, 't, S, T, const CS: u8, const CT: u8>
            = impl Sized;
        #[inline(always)]
        fn f<'s, 't, S, T, const CS: u8, const CT: u8>(
        ) -> Self::Opaque<'s, 't, S, T, CS, CT> {
            C::<'s, 't, S, T, CS, CT> { _p: PhantomData }
        }
    }
}
```

#### RPITIT 中 `use<..>` 的參考脫糖

類似地，我們可以使用匿名關聯型別來描述特徵中回傳位置 `impl Trait`（RPITIT）中 `use<..>` 的語義。如果我們考慮以下程式碼：

```rust
trait Trait<'r, R, const CR: u8> {
    fn f<'t, T, const CT: u8>(
    ) -> impl use<'r, 't, R, T, CR, CT, Self> Sized;
    //        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    // This is the `use<..>` specifier to desugar.
}
```

那麼我們可以如下脫糖，不使用 `use<..>` 規格器，同時在泛型參數捕獲方面保留等效語義：

```rust
trait Trait<'r, R, const CR: u8> {
    type _0<'t, T, const CT: u8>: Sized;
    fn f<'t, T, const CT: u8>(
    ) -> <Self as Trait<'r, R, CR>>::_0<'t, T, CT>;
    //    ^^^^          ^^^^^^^^^       ^^^^^^^^^
    // These are the arguments given to the `use<..>` specifier.
}
```

請注意，此脫糖不允許從 `use<..>` 規格器中移除 `Self` 或任何作為特徵輸入參數的泛型。這實際上是一個實作限制，很可能是初始穩定化輪次的一部分。

### 避免在巢狀不透明型別中捕獲高階生命週期

根據生命週期捕獲規則 2024，巢狀的 `impl Trait` 不透明型別*必須*捕獲作用域內的所有泛型參數，包括高階的。然而，由於實作原因，Rust 尚不支援巢狀不透明型別上的高階生命週期邊界（見 [#104288][]）。因此，在 Rust 2024 中，以下在 Rust 2021 中有效的程式碼將無法編譯：

```rust
//@ edition: 2024
trait Trait<'a> { type Ty; }
impl<F> Trait<'_> for F { type Ty = (); }

fn foo() -> impl for<'a> Trait<'a, Ty = impl Sized> {
    //~^ ERROR `impl Trait` cannot capture higher-ranked lifetime
    //~|        from outer `impl Trait`
    fn f(_: &()) -> &'static () { &() }
    f
}
```

使用 `use<..>`，我們可以避免捕獲這個高階生命週期，從而允許編譯：

```rust
fn foo() -> impl for<'a> Trait<'a, Ty = impl use<> Sized> {
    //                                  ^^^^^^^^^^^^^^^^
    //                                  ^ Captures nothing.
    fn f(_: &()) -> &'static () { &() }
    f
}
```

[#104288]: https://github.com/rust-lang/rust/issues/104288

### 在巢狀不透明型別中捕獲高階生命週期

一旦 Rust 支援巢狀不透明型別上的高階生命週期邊界（見 [#104288][]），我們將能夠使用 `use<..>` 規格器從外層不透明型別上的高階 `for<..>` 繫結器中捕獲生命週期參數：

```rust
trait Trait<'a> { type Ty; }
impl<'a, F: Fn(&'a ()) -> &'a ()> Trait<'a> for F { type Ty = &'a (); }

fn foo() -> impl for<'a> Trait<'a, Ty = impl use<'a> Sized> {
    //                                  ^^^^^^^^^^^^^^^^^^
    //                                  ^ Captures `'a`.
    fn f(x: &()) -> &() { x }
    f
}
```

### 精煉

如果我們撰寫如下特徵：

```rust
trait Trait {
    type Foo<'a>: Sized where Self: 'a;
    fn foo(&self) -> Self::Foo<'_>;
}
```

...那麼此特徵的 impl 可以為關聯型別 `Foo` 提供使用 `&'_ self` 生命週期的型別：

```rust
struct A;
impl Trait for A {
    type Foo<'a> = &'a Self; // Or, e.g.: `impl use<'a> Sized`
    fn foo(&self) -> Self::Foo<'_> { self }
}
```

然而，這樣的 impl 也可以提供一個*不*使用該生命週期的型別：

```rust
struct B;
impl Trait for B {
    type Foo<'a> = (); // Or, e.g.: `impl use<> Sized`
    fn foo(&self) -> Self::Foo<'_> {}
}
```

如果我們只知道該值是某個實作了該特徵的型別，那麼我們必須假設 `foo` 回傳的型別*可能*使用了該生命週期：

```rust
fn test_trait<T: Trait + 'static>(x: T) -> impl Sized + 'static {
    x.foo()
//~^ ERROR cannot return value referencing function parameter `x`
}
```

然而，如果我們知道我們有一個型別為 `B` 的值，我們可以*依賴*生命週期未被使用的事實：

```rust
fn test_b(x: B) -> impl Sized + 'static {
    x.foo() //~ OK.
}
```

我們會說 `B` 的 impl 是*精煉的*，因為它向呼叫者提供了比特徵最低限度能提供的更多東西，或要求了比最大限度能要求的更少東西。關聯型別定義在這方面總是精煉的。

RPITIT 會脫糖為類似於上述的關聯型別，但在這裡我們目前決定對這種精煉發出 lint 警告，例如：

```rust
trait Trait {
    fn foo(&self) -> impl Sized;
}

impl Trait for () {
    fn foo(&self) -> () {}
//~^ WARN impl trait in impl method signature does not match
//~|      trait method signature
//~| NOTE add `#[allow(refining_impl_trait)]` if it is intended
//~|      for this to be part of the public API of this crate
//~| NOTE we are soliciting feedback, see issue #121718
//~|      <https://github.com/rust-lang/rust/issues/121718>
//~|      for more information
}
```

類似地，為了一致性，我們會對使用 `use<..>` 時，impl 中 RPIT 捕獲的內容少於特徵定義中捕獲的 RPITIT 情況發出 lint 警告。

#### 精煉的範例

按照上述規則，如果我們在 impl 中不捕獲特徵定義中捕獲的函式簽名中的所有泛型參數，我們認為這是精煉的：

```rust
trait Trait {
    fn foo(&self) -> impl Sized; // Or: `impl use<'_, Self> Sized`
}

impl Trait for () {
    fn foo(&self) -> impl use<> Sized {}
//~^ WARN impl trait in impl method signature does not match
//~|      trait method signature
//~| NOTE add `#[allow(refining_impl_trait)]` if it is intended
//~|      for this to be part of the public API of this crate
//~| NOTE we are soliciting feedback, see issue #121718
//~|      <https://github.com/rust-lang/rust/issues/121718>
//~|      for more information
}
```

類似地，如果在 impl 中，我們不捕獲在 impl 標頭中作為引數應用於特徵的任何泛型參數，而對應的泛型參數在特徵定義中是被捕獲的，這就是精煉。例如：

```rust
trait Trait<'x> {
    fn f() -> impl Sized; // Or: `impl use<'x, Self> Sized`
}

impl<'a> Trait<'a> for () {
    fn f() -> impl use<> Sized {}
//~^ WARN impl trait in impl method signature does not match
//~|      trait method signature
//~| NOTE add `#[allow(refining_impl_trait)]` if it is intended
//~|      for this to be part of the public API of this crate
//~| NOTE we are soliciting feedback, see issue #121718
//~|      <https://github.com/rust-lang/rust/issues/121718>
//~|      for more information
}
```

即使特徵 impl 被*重新參數化*，這仍然成立。在這種情況下，除非在 impl 中捕獲了在 impl 標頭中作為對應特徵參數的泛型引數應用的*所有*泛型參數（且該參數在特徵定義中是被捕獲的），否則就是精煉，例如：

```rust
trait Trait<T> {
    fn f() -> impl Sized; // Or: `impl use<T, Self> Sized`
}

impl<'a, 'b> Trait<(&'a (), &'b ())> for () {
    fn f() -> impl use<'b> Sized {}
//~^ WARN impl trait in impl method signature does not match
//~|      trait method signature
//~| NOTE add `#[allow(refining_impl_trait)]` if it is intended
//~|      for this to be part of the public API of this crate
//~| NOTE we are soliciting feedback, see issue #121718
//~|      <https://github.com/rust-lang/rust/issues/121718>
//~|      for more information
}
```

類似地，如果 `Self` 在特徵定義中被捕獲，而在 impl 中我們沒有捕獲在 impl 標頭中作為泛型引數應用於 `Self` 型別的所有泛型參數，這也是精煉，例如：

```rust
trait Trait {
    fn f() -> impl Sized; // Or: `impl use<Self> Sized`
}

struct S<T>(T);
impl<'a, 'b> Trait for S<(&'a (), &'b ())> {
    fn f() -> impl use<'b> Sized {}
//~^ WARN impl trait in impl method signature does not match
//~|      trait method signature
//~| NOTE add `#[allow(refining_impl_trait)]` if it is intended
//~|      for this to be part of the public API of this crate
//~| NOTE we are soliciting feedback, see issue #121718
//~|      <https://github.com/rust-lang/rust/issues/121718>
//~|      for more information
}
```

### 生命週期相等性

雖然泛型參數的捕獲通常是語法上的，但以下在 Rust 2021 中目前是允許的：

```rust
//@ edition: 2021
fn foo<'a: 'b, 'b: 'a>() -> impl Sized + 'b {
    core::marker::PhantomData::<&'a ()>
}
```

Rust 2021 對於像這樣的獨立 RPIT 不遵循生命週期捕獲規則 2024。相應地，只有當生命週期出現在邊界中時才會被捕獲。這裡，`'b` 但不是 `'a` 出現在邊界中，然而我們仍然能夠捕獲 `'a`，因為它必須等於 `'b`。

為了與此保持一致，以下也是有效的：


```rust
fn foo<'a: 'b, 'b: 'a>() -> impl use<'b> Sized {
    core::marker::PhantomData::<&'a ()>
}
```

一個更困難的情況是，在特徵定義中，只捕獲了特徵上泛型參數的一個子集，而在 impl 中我們捕獲了一個生命週期，該生命週期在語法上*不是*作為被捕獲參數之一的引數應用的，但它等於一個作為被捕獲參數之一的引數應用的生命週期，例如：

```rust
trait Trait<'x, 'y> {
    fn f() -> impl use<'y, Self> Sized;
}

impl<'a: 'b, 'b: 'a> Trait<'a, 'b> for () {
    fn f() -> impl use<'b> Sized {
        core::marker::PhantomData::<&'a ()>
    }
}
```

為了本 RFC 的目的，基於與上述情況的一致性，我們將認為這是有效的。然而，如同其他地方提到的，部分捕獲作為特徵輸入參數的泛型（包括 `Self`）不太可能是初始穩定化輪次的一部分，而且實作經驗可能會導致我們對這種情況得出不同的答案。

### 重新參數化

在 Rust 中，特徵 impl 可以使用與特徵本身不同的泛型集合來參數化。例如：

```rust
trait Trait<X, Y> {
    fn f() -> impl use<X, Y, Self> Sized;
}

impl<'a, B, const C: usize> Trait<(), (&'a (), B, [(); C])> for () {
    fn f() -> impl use<'a, B, C> Sized {
        core::marker::PhantomData::<(&'a (), B, [(); C])>
    }
}
```

在這些情況下，我們看的是這些泛型如何作為引數應用於 impl 標頭中的特徵。在這個範例中，`'a`、`B` 和 `C` 都被應用在特徵的 `Y` 輸入參數的位置。由於 `Y` 在特徵定義中被捕獲，我們相應地被允許在 impl 中捕獲 `'a`、`B` 和 `C`。

### `Self` 型別

在特徵定義中（但不在其他地方），`use<..>` 可以捕獲 `Self`。這樣做意味著在 impl 中，不透明型別可以捕獲作為泛型引數應用於 `Self` 型別的任何泛型參數。例如：

```rust
trait Trait {
    fn f() -> impl use<Self> Sized;
}

struct S<T>(T);
impl<'a, B, const C: usize> Trait for S<(&'a (), B, [(); C])> {
    fn f() -> impl use<'a, B, C> Sized {
        core::marker::PhantomData::<(&'a (), B, [(); C])>
    }
}
```

### 投影型別的處理

如果我們在特徵 impl 標頭中，將投影型別應用於特徵以替代在特徵定義中被捕獲的參數，這不允許我們在 impl 中捕獲型別被投影的來源泛型參數。例如：

```rust
trait Trait<X, Y> {
    fn f() -> impl use<Y, Self> Sized;
}

impl<A: Iterator> Trait<A, A::Item> for () {
    fn f() -> impl use<A> Sized {}
    //~^ ERROR cannot capture `A`
}
```

這是一個錯誤的原因與以下事實相關：在 Rust 中，作為關聯型別使用的泛型參數不會約束 impl 中的該泛型參數。例如：

```rust
trait Trait {
    type Ty;
}

impl<A> Trait for () {
//~^ ERROR the type parameter `A` is not constrained
    type Ty = A;
}
```

### 捕獲常數泛型參數的含義

與其他泛型參數一樣，常數泛型參數必須在不透明型別中被捕獲，才能在隱藏*型別*中使用。例如，我們必須在這裡捕獲 `C`：

```rust
fn f<const C: usize>() -> impl use<C> Sized {
    [(); C]
}
```

然而，請注意，我們不需要僅僅為了將 `C` 用作*值*就捕獲它，例如：

```rust
fn f<const C: usize>() -> impl use<> Sized {
    C + 1
}
```

### 引數位置 impl Trait

請注意，要使用 `use<..>` 捕獲泛型型別參數，它必須有一個名稱。使用引數位置 `impl Trait`（APIT）語法引入的匿名泛型型別參數沒有名稱，因此無法使用 `use<..>` 捕獲。例如：

```rust
fn foo(x: impl Sized) -> impl use<> Sized { x }
//                       ^^^^^^^^^^^^^^^^
//                       ^ Captures nothing.
```

### 生命週期捕獲規則 2024 的遷移策略

Rust 2024 的遷移 lint 將根據需要插入 `use<..>`，以保留每個 RPIT 不透明型別捕獲的泛型參數集合。也就是說，我們將轉換，例如：

```rust
//@ edition: 2021
fn foo<'t, T>(_: &'t (), x: T) -> impl Sized { x }
```

...為：

```rust
//@ edition: 2024
fn foo<'t, T>(_: &'t (), x: T) -> impl use<T> Sized { x }
```

請注意，由於泛型型別參數必須有名稱才能使用 `use<..>` 捕獲，一些 APIT 的使用將需要轉換為具名泛型參數。例如，我們將轉換：

```rust
//@ edition: 2021
fn foo<'t>(_: &'t (), x: impl Sized) -> impl Sized { x }
```

...為：

```rust
//@ edition: 2024
fn foo<'t, T: Sized>(_: &'t (), x: T) -> impl use<T> Sized { x }
```

由於我們始終注意在遷移過程中減少雜訊，值得一提的是，這也允許*移除*雜訊。例如，這段程式碼：

```rust
#[doc(hidden)]
pub trait Captures<'t> {}
impl<T: ?Sized> Captures<'_> for T {}

pub fn foo<'a, 'b, 'c>(
    x: &'a (), y: &'b (), _: &'c (),
) -> impl Sized + Captures<'a> + Captures<'b> {
    (x, y)
}
```

...可以替換為：

```rust
pub fn foo<'a, 'b, 'c>(
    x: &'a (), y: &'b (), _: &'c (),
) -> impl use<'a, 'b> Sized {
    (x, y)
}
```

作為在 `rustc` 自身中遷移到明確 `use<..>` 捕獲的範例（尚未遷移到生命週期捕獲規則 2024，這將進一步簡化許多情況），請參見[此差異][this diff]。

[this diff]: https://github.com/rust-lang/rust/compare/efd136e5cd57789834c7555eed36c490b7be6fe7...0d15c5c62d2a6f46269e5812653900e0945738bf?expand=1

### 穩定化策略

由於實作考量，此功能的初始穩定化很可能是部分的。我們預計部分穩定化將有以下限制：

- `use<..>`，如果提供，必須包含所有作用域內的型別和常數泛型參數。
- 在特徵定義中的 RPIT 裡，`use<..>`，如果提供，必須包含所有作用域內的泛型參數。

我們預計隨時間推移會解除這些限制。

由於所有作用域內的型別和常數泛型參數在 Rust 2021 及更早版本中已經被捕獲，且 RPITIT 已經遵循生命週期捕獲規則 2024，這些限制不會妨礙使用此功能來將程式碼遷移到 Rust 2024。

## 替代方案
[alternatives]: #alternatives

### ATPIT / TAIT

如同我們在上述參考脫糖中所見，關聯型別位置 `impl Trait`（ATPIT）一旦穩定化，可用於實現精確捕獲。最初，我們曾希望這（特別是擴展到完整的型別別名 `impl Trait`（TAIT）後）可能就足夠了，而本 RFC 中的語法可能不是必要的。

結果證明，這有四個問題：

1. 這些功能作為解決方案太過間接。
2. 它們可能無法及時穩定化。
3. 它們會導致更糟糕的遷移體驗。
4. 我們無論如何都會想要這種語法。

逐一說明：

第一，如參考脫糖中所示，以這種方式使用 ATPIT/TAIT 可能相當間接，這在我們遷移程式碼的實際經驗中得到了證實。ATPIT 和 TAIT 是好工具，但它們不是為解決這個特定問題而設計的。這個問題需要一個更直接的解決方案。

第二，雖然 ATPIT 接近穩定化，但仍有一些型別系統細節正在解決中。對於 TAIT，還有很多工作要做。將這些功能放在關鍵路徑上會增加版本、生命週期捕獲規則 2024 以及這些功能本身的風險。

第三，作為一個實際問題，明確的 `impl use<..> Trait` 語法讓我們能撰寫更好的自動遷移 lint，並為我們的使用者提供更直接的遷移體驗。

第四，不透明型別捕獲的泛型參數集合是該不透明型別的基本且實用的屬性。在像 Rust 這樣的語言中，*感覺*應該有一個明確的語法來表達它。在任何世界中我們可能都想要這個。

### 推斷的精確捕獲

我們曾希望透過型別系統的改進，以額外的泛型生命週期參數的代價，可能達到與精確捕獲類似的效果。目標是允許以下程式碼運作而非報錯：

```rust
fn foo<'o, T>(_: T) -> impl Sized + 'o {}

fn bar(x: ()) -> impl Sized + 'static {
    foo(&x)
//~^ ERROR returns a value referencing data owned by the
//~|       current function
}
```

想法是，即使 `foo` 回傳的不透明型別確實捕獲了泛型型別參數 `T`，由於不透明型別明確以 `'o` 為邊界且簽名未斷言 `T: 'o`，我們知道隱藏型別實際上不能使用 `T`。

事實證明，充分利用這個觀察是具有挑戰性的（見 [#116040][] 和 [#116733][]）。雖然我們確實在這裡對型別系統做了改進，而且更多改進可能是可行的，但這在今天所有重要的情況下（包括避免在巢狀不透明型別中捕獲高階生命週期）都無法解決問題，而且在可預見的未來也不會。

此外，即使有這些改進的最完整版本，泛型參數是否被不透明型別捕獲仍然是可觀察的。擁有明確的語法來控制捕獲的內容更直接、更具表達力，並帶來更好的遷移體驗。

更多詳情請參見 [RFC 3498][] 中的[附錄 G][Appendix G]。

[#116040]: https://github.com/rust-lang/rust/pull/116040
[#116733]: https://github.com/rust-lang/rust/pull/116733
[Appendix G]: https://github.com/rust-lang/rfcs/blob/master/text/3498-lifetime-capture-rules-2024.md#appendix-g-future-possibility-inferred-precise-capturing

### 語法

在確定 `impl use<..> Trait` 之前，我們考慮了許多不同的可能語法。我們將逐一討論。

#### `impl use<..> Trait`

這是本 RFC 中使用的語法（但請參見[未解決的問題][unresolved questions]）。

使用單獨的關鍵字使這種語法更具可擴展性，因為我們可以在其他地方應用 `use<..>`。

方便的是，「use」這個詞在這裡非常合適，因為我們在不透明型別中*使用*列出的泛型參數，並允許泛型參數在隱藏型別中被*使用*。也就是說，透過 `use`，我們將泛型參數*帶入*隱藏型別的作用域，而 `use` 是 Rust 中用於將事物帶入作用域的關鍵字。

選擇現有關鍵字允許這種語法（包括擴展到其他位置）在舊版本中使用。因為 `use` 是一個完整的關鍵字，我們在放置它的位置上不受限制。

透過不將泛型參數放在 `impl<..>` 上，我們降低了產生混淆的風險，即我們在這裡是在引入泛型參數而不是使用它們。

我們將 `impl` 放在 `use<..>` 之前，因為 `use<..>` 是不透明型別的屬性，我們是在將泛型*參數*作為泛型*引數*應用於這個不透明型別。在 `impl Trait` 語法中，`impl` 關鍵字是不透明型別本身的替身。從這個角度來看，`impl use<..> Trait` 維持了在 Rust 中隨處可見的以下順序：*型別*、*泛型引數*、*邊界*。

使用角括號而非圓括號或方括號，與語言中其他將型別參數應用於型別的地方保持一致。

`use` 關鍵字只有三個字母，足夠短，使用起來不會感覺太吵雜或太大的負擔，並且與 Rust 中其他簡短關鍵字保持簡約。

總的來說，命名是困難的，但平均而言，人們似乎最不討厭這個選擇。

#### `impl<..> Trait`

最初的語法提案是 `impl<..> Trait`。這有比 `impl use<..> Trait` 更簡潔的好處，但有可能暗示它像其他 `impl<..>` 用法一樣在引入泛型參數的缺點。許多人出於這個原因傾向於使用不同的關鍵字。

對某些人來說，決定性的因素是我們可能希望這種語法能*擴展*到其他用途，最特別是控制閉包式區塊捕獲的泛型參數和值的集合。正如我們在未來可能性中討論的，很容易看出 `use<..>` 如何能夠擴展來解決這個問題，而 `impl<..> Trait` 則不能。

#### `use<..> impl Trait`

將 `use<..>` 規格器放在 `impl` 關鍵字*之前*可能很有吸引力，因為 `use<..>` 適用於整個 `impl Trait` 不透明型別而非僅一個邊界，而這種排序可能更好地暗示了這一點。

讓我們討論一些支持的論點、一些反對的論點，然後討論這裡的根本張力。

##### `use<..>` 在 `impl` 之前的理由

我們一直將 RPIT 式不透明型別的語法稱為「`impl Trait`」，正如通常所做的那樣。但這有點不精確。語法實際上是 `impl $bounds`。例如，我們可能會說：

```rust
fn foo() -> impl 'static + Unpin + for<'a> FnMut(&'a ()) {
    |_| ()
}
```

每個*邊界*，以 `+` 分隔，可以是*生命週期*或*特徵邊界*。每個特徵邊界可以包含一個高階 `for<..>` *繫結器*。在這樣的繫結器中引入的生命週期只在該繫結器出現的邊界範圍內有效。

這可能會在 `use<..>` 放在 `impl` 之後時造成混淆。如果我們說，例如：

```rust
fn foo<'a>(
    _: &'a (),
) -> impl use<'a> for<'b> FnMut(&'b ()) + for<'c> Trait<'c> {
    //    ^^^^^^^ ^^^^^^^                 ^^^^^^^
    //    |       |                       ^ Applies to one bound.
    //    |       ^ Applies to one bound.
    //    ^ Applies to the whole type.
    |_| ()
}
```

...那麼可能會感覺 `use<..>` 應該只適用於第一個邊界，就像它旁邊的 `for<..>` 繫結器一樣。將 `use<..>` 放在 `impl` *之前*可能會避免這個問題。例如：

```rust
fn foo<'a>(
    _: &'a (),
) -> use<'a> impl for<'b> FnMut(&'b ()) + for<'c> Trait<'c> {
    |_| ()
}
```

這將清楚地表明 `use<..>` 適用於整個型別。這似乎是將 `use<..>` 放在 `impl` 之前最強的論點，而且這是一個*好的*論點。

##### 支持和反對 `use<..>` 在 `impl` 之前的理由

還有一些其他已知的支持這種排序的論點，可能會也可能不會引起讀者的共鳴；我們將這些論點連同可能提出的標準回應一起呈現，作為 Alice 和 Bob 之間的想像對話：

> **Bob**: 我們將這裡的基礎功能稱為「`impl Trait`」。任何我們放在 `impl` 和 `Trait` 之間的東西都可能使人們更難辨認它。
>
> **Alice**: 也許吧，但使用者不會真的字面上寫 `impl Trait`；他們寫 `impl` 然後一組邊界。他們甚至可以寫 `impl 'static + Fn()`，例如。生命週期或 `for<..>` 繫結器可能出現在 `impl` 和第一個特徵之間，以及可以有多個特徵，這些事實似乎不是問題，所以也許新增 `use<..>` 也不會是。
>
> **Bob**: 但正字法呢？在英語中，我們可能會說「using 'x, we implement the trait」。我們可能會盡量避免說「we implement, using 'x, the trait」。將 `use<..>` 放在前面更符合這一點。
>
> **Alice**: 是這樣嗎？我們總是偏好第一個版本嗎？在我聽來，「using 'x, we implement the trait」聽起來有點像 Yoda 會說的話。如果必須選擇，我可能會說第二個版本。當然，實際上我大多會嘗試說「we implement the trait using 'x」，但在 Rust 中可能有好的理由不使用這種排序。
>
> **Bob**: RFC 討論了之後可能將 `use<..>` 語法擴展到閉包式區塊，例如 `use<> |x| x`。如果在這裡將 `use<..>` 放在前面有意義，我們不是應該在 `use<..> impl Trait` 中也把它放在前面嗎？
>
> **Alice**: 這是一個有趣的想法。在閉包式區塊的情況下，我們可能會想將 `use<..>` 放在與 `move` 相同的位置，因為它可以被擴展以服務於類似的目的。對於閉包，這意味著將它放在引數之前，例如 `use<> |x| x`，就像我們對 `move` 所做的那樣。但這也意味著 `use<..>` 應該出現在某些關鍵字*之後*，例如對於 `async` 區塊，我們目前寫 `async move {}`，所以也許在這裡我們會寫 `async use<> {}`。
>
> **Alice**: 這裡有一個需要記住的關鍵區別。閉包式區塊是*運算式*但 `impl Trait` 是*型別*的語法。在 Rust 中，我們通常在型別位置和運算式位置有不同的慣例。也許（也許不是）這是一個這種區別可能重要的地方。

##### 反對 `use<..>` 在 `impl` 之前的理由

`use<..>` 規格器語法將列出的泛型*參數*作為泛型*引數*應用於不透明型別。它類似於這裡的泛型引數：

```rust
impl Trait for () {
    type Opaque<'t, T> = Concrete<'t, T>
    //                   ^^^^^^^^ ^^^^^
    //                   ^ Type   ^ Generic arguments
    where Self: 'static;
    //    ^^^^^^^^^^^^^
    //    ^ Bounds
}
```

就像上面將 `<'t, T>` *應用*於 `Concrete` 一樣，`use<..>` 將其引數應用於不透明型別。

在上面的範例和整個 Rust 中，我們觀察到以下順序：*型別*、*泛型引數*（應用於型別）、*邊界*。在 `impl Trait` 語法中，`impl` 關鍵字是不透明型別本身的替身。`use<..>` 規格器列出要應用於該型別的泛型引數。然後邊界跟隨其後。將 `use<..>` 放在 `impl` 之後與這個規則一致，但另一種方式則不一致。

這個觀察——我們正在將泛型*引數*應用於不透明型別且 `impl` 關鍵字是該型別的替身——也是支持 `impl<..> Trait` 語法的有力論點。可以想像，稍後隨著更多經驗並與 [Stroustrup 規則][Stroustrup's Rule]一致，我們可能會決定要更簡潔並最終採用 `impl<..> Trait` 語法。將 `use<..>` 放在 `impl` 之後的一個優勢是，在稍後進行該變更時，視覺和概念上的變動會更小。

最後，將 `impl` 放在 `use<..>` 之前還有一個實際優勢。如果我們反過來將 `use<..>` 放在 `impl` 之前，我們需要對 `ty` 巨集匹配器片段規格器進行向後不相容的變更。這要求我們根據 [RFC 3531][] 中的政策來遷移這個規格器。這是我們可以做的事情，但對我們和使用者來說都是成本，即使只是一個適度的成本。

[RFC 3531]: https://github.com/rust-lang/rfcs/blob/master/text/3531-macro-fragment-policy.md
[Stroustrup's Rule]: https://www.thefeedbackloop.xyz/stroustrups-rule-and-layering-over-time/

##### `impl use<..>` vs. `use<..> impl` 的根本張力

在整個 RFC 中，我們為 `use<..>` 的語義給出了兩個直覺：

- **直覺 #1**：`use<..>` 將泛型引數*應用*於不透明型別。
- **直覺 #2**：`use<..>` 將泛型參數*帶入*隱藏型別的作用域。

這兩者*都*是正確的，也都是有效的*直覺*，但在做出這個語法選擇時，它們之間存在一些張力。

用泛型關聯型別（GATs）來思考 `impl Trait` 通常是有幫助的，讓我們在這裡做這個類比。請考慮：

```rust
impl Trait for () {
    type Opaque<'t, T> = Concrete<'t, T>;
    //   ^^^^^^ ^^^^^    ^^^^^^^^ ^^^^^
    //   |      |        |        ^ Generic arguments applied
    //   |      |        ^ Concrete type
    //   |      ^ Generic parameters introduced into scope
    //   ^ Alias type (similar to an opaque type)
    fn foo<T>(&self) -> Self::Opaque<'_, T> { todo!() }
    //                  ^^^^^^^^^^^^ ^^^^^
    //                  ^ Alias type ^ Generic arguments applied
}
```

問題是，`use<..>` 中的泛型更像上面的泛型*參數*還是更像泛型*引數*？

如果這些泛型更像上面的泛型*引數*（*直覺 #1*），那麼 `impl<..> Trait` 和 `impl use<..> Trait` 很有意義，因為我們正在將這些引數*應用*於型別。在 Rust 中，當我們將泛型引數應用於型別時，泛型引數出現在型別*之後*，而 `impl` 是這裡型別的替身。

然而，如果這些泛型更像上面的泛型*參數*（*直覺 #2*），那麼 `use<..> impl Trait` 更有意義。在 Rust 中，當我們將泛型參數帶入作用域時，它們出現在型別之前。

由於兩個直覺都是有效的，但各自支持不同的語法選擇，做出選擇是困難的。作者對兩種選擇都表示同情。導致我們在本 RFC 中使用 `impl use<..> Trait` 語法的關鍵歷史和決定性因素是：

- 此功能最初的長期動機語義直覺是*直覺 #1*，它支持這種語法。第二個直覺，*直覺 #2*，是在撰寫本 RFC 的過程中，在本 RFC 大部分已經撰寫完成後才發展出來的。
- `use<..> impl Trait` 語法在本 RFC 撰寫之前從未被提出過（它可能受到本 RFC 中對第二個直覺的呈現的啟發），而且在討論中，尚未出現明確的共識支持它。
- `use<..> impl Trait` 存在一些實際成本，而 `impl use<..> Trait` 則沒有。
- 此功能的「顯而易見」語法是 `impl<..> Trait`。我們有朝一日可能還是想切換到這個，而從 `impl use<..> Trait` 遷移似乎是更小的一步。

儘管如此，我們將此留作[未解決的問題][unresolved question]。

#### `impl Trait & ..`

在某些概念中，`impl Trait + 'a + 'b` 和 `impl use<'a, 'b> Trait` 之間的差異是捕獲那些生命週期的聯集和捕獲它們的交集之間的差異。這啟發了如 `impl Trait & 't & T` 或 `impl Trait & ['t, T]` 這樣的語法提案來表達這種交集。

前者的一個問題是它沒有提供明顯的方式來表達不透明型別什麼都不捕獲。另一個問題是它會給 `AsRef &T` 一個有效但與 `AsRef<&T>` 不同的含義，這可能令人困惑。

對於這兩者中的任何一個，出現在型別的後面意味著它們會在高階 `for<..>` 生命週期可能已經被引入之後。這可能令人困惑，因為 `use<..>`（使用任何語法）捕獲整個型別的泛型參數，而 `for<..>` 個別適用於每個邊界。

總的來說，似乎沒有人喜歡這種語法。

#### `impl k#captures<..> Trait`

我們可以使用一個新的、非常字面的關鍵字如 `captures` 而非 `use`。這有三個主要缺點：

1. 這在舊版本中的使用方式有限制。
2. 每個新關鍵字都有成本，而 `use` 可能已經夠好了。
3. 它有點長。

逐一說明：

第一，雖然 `captures` 可以在 Rust 2024 中保留並在該版本的任何位置使用，在 Rust 2021 中可以在任何位置用 `k#captures`，但在更舊的版本中，它只能在可以設為上下文相關的地方使用。這可能會限制我們將這種語法擴展到處理其他用例（如控制閉包式區塊中泛型參數和值的捕獲，如未來可能性中所討論的）的方式。

第二，每個關鍵字都從使用者可用的名稱空間中取走空間，並增加使用者必須熟悉的關鍵字數量（例如，以免在選擇名稱時無意中踩到）。也就是說，每個關鍵字都有成本。如果現有關鍵字可以合理地在更多地方使用，那麼我們以該成本獲得更多收益。在這種情況下，`use` 可能是一個足夠好的選擇，為新關鍵字付出成本似乎不值得。

第三，`captures` 會是一個有點長的關鍵字，特別是當我們考慮如何將這種語法的使用擴展到其他地方（如閉包式區塊）時。我們不希望人們因為明確指定捕獲的泛型而感到被懲罰，我們也不希望他們為了避免程式碼中的視覺膨脹而做其他更糟糕的事情（如不應過度捕獲的地方過度捕獲），所以如果我們能在這裡更簡潔，那似乎是一個勝利。

#### `impl move<'t, T> Trait`

我們可以使用現有的 `move` 關鍵字，然而「move」這個詞在語義上更差。在 Rust 中，我們已經在型別中*使用*泛型參數，但我們不*移動*任何泛型參數。我們只移動*值*，所以這可能令人困惑。「use」這個詞更好。

#### `impl k#via<'t, T> Trait`

我們可以使用一個新的簡短關鍵字如 `via`。這具有上述 `k#captures` 的第 1 和第 2 個缺點。與 `move` 一樣，它在語義上似乎也是一個更差的詞。使用 `use<..>`，我們可以解釋它意味著不透明型別*使用*列出的泛型參數。相比之下，不清楚我們如何在這個上下文中解釋「via」這個詞。

#### 使用圓括號或方括號

我們可以說 `use('t, T)` 或 `use['t, T]`。然而，在今天的 Rust 中，泛型參數總是在角括號內，即使在應用於型別時也是如此。在這裡做不同的事情可能感覺不一致，而且似乎不合理。

## 未解決的問題
[unresolved question]: #unresolved-questions
[unresolved questions]: #unresolved-questions

### 語法問題

我們留下以下兩種語法之間的選擇作為開放問題：

1. `impl use<..> Trait`
   - 這是本 RFC 中使用的語法。
2. `use<..> impl Trait`
   - 這是有力的挑戰者。

請參見上方的[替代方案][alternatives]章節，以獲取這些選項的詳細比較分析。

## 未來可能性
[future-possibilities]: #future-possibilities

### 選擇不捕獲

合理地會有我們想要捕獲許多泛型參數而只不捕獲少數的情況。如果有一種方式可以在不列出所有作用域內的型別參數（除了不被捕獲的那些）的情況下表達這一點，會很方便。

我們使用 `use<..>` 語法的方法是新增某種表示「填入所有作用域內的泛型參數」的語法，然後新增語法來從列表中移除特定的泛型參數。例如：

```rust
fn foo<'a, A, B, C, D>(
    _: &'a A, b: B, c: C, d: D,
) -> impl use<.., !'a, !A> Sized {}
//   ^^^^^^^^^^^^^^^^^^^^^^^^^^^
//   ^ Captures `B`, `C`, and `D` but not `'a` or `A`.
```

這裡，`..` 表示包含所有作用域內的泛型參數，`!` 表示排除特定的泛型參數，即使先前已包含。

我們將此留給未來的工作。

### 閉包式區塊的明確捕獲

閉包和閉包式區塊（例如 `async`、`gen`、`async gen`、`async` 閉包、`gen` 閉包、`async gen` 閉包等）回傳的不透明型別會從外層作用域捕獲*值*和*泛型參數*。

#### 為閉包式區塊指定捕獲的泛型

閉包式區塊中外層泛型的捕獲可能導致過度捕獲，如 [#65442][] 中所示。請考慮：

```rust
trait Trait {
    type Ty;
    fn define<T>(_: T) -> Self::Ty;
}

impl Trait for () {
    type Ty = impl Fn();
    fn define<T>(_: T) -> Self::Ty {
        || ()
    //~^ ERROR type parameter `T` is part of concrete type but not
    //~|       used in parameter list for the `impl Trait` type alias
    }
}
```

這裡，閉包的不透明型別正在捕獲 `T`。我們可能想要一種方式來指定閉包式區塊捕獲哪些外層泛型參數。我們可以將 `use<..>` 語法應用於閉包式區塊來解決這個問題，例如：

```rust
trait Trait {
    type Ty;
    fn define<T>(_: T) -> Self::Ty;
}

impl Trait for () {
    type Ty = impl Fn();
    fn define<T>(_: T) -> Self::Ty {
        use<> || ()
    //  ^^^^^^^^^^^
    //  ^ Captures no generic parameters.
    }
}
```

我們將此留給未來的工作，但這展示了 `use<..>` 語法如何擴展來解決其他問題。

[#65442]: https://github.com/rust-lang/rust/issues/65442

#### 為閉包式區塊指定捕獲的值

閉包式區塊透過*移動*或*引用*來捕獲值。Rust 決定值應該透過移動還是引用來捕獲的方式是隱式的，可能有些微妙。例如，這可以運作：

```rust
fn foo<T>(x: T) -> impl FnOnce() -> T {
    || x
}
```

...但這不行：

```rust
fn foo<T: Copy>(x: T) -> impl FnOnce() -> T {
    || x
//~^ ERROR may outlive borrowed value `x`
}
```

雖然在像這樣的簡單情況下，我們可以對整個閉包式區塊應用 `move` 來獲得我們想要的結果，但在其他情況下需要其他技巧。

我們可能想要一種語法來指定閉包式區塊捕獲哪些值以及每個值如何被捕獲。我們可以應用 `use` 語法來解決這個問題。例如：

```rust
fn foo<A, B, C, D>(a: A, b: B, mut c: C, _: D) {
    let f = use(a, ref b, ref mut c) || {
        //      ^  ^^^^^  ^^^^^^^^^
        //      |  |      ^ Captures `c` by mutable reference.
        //      |  ^ Captures `b` by immutable reference.
        //      ^ Captures `a` by move.
        todo!()
    }
    todo!()
}
```

這可以與指定要捕獲哪些外層泛型參數結合使用，例如 `use<A, B, C>(a, ref b, ref mut c)`。

我們將此留給未來的工作，但這展示了 `use<..>` 語法如何擴展來解決其他問題。
