> 本文為 [RFC 2071](https://rust-lang.github.io/rfcs/2071-impl-trait-existential-types.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: impl-trait-existential-types
- Start Date: 2017-07-20
- RFC PR: [rust-lang/rfcs#2071](https://github.com/rust-lang/rfcs/pull/2071)
- Rust Issue: [rust-lang/rust#63063](https://github.com/rust-lang/rust/issues/63063) (existential types)
- Rust Issue: [rust-lang/rust#63065](https://github.com/rust-lang/rust/issues/63065) (impl Trait in const/static/let)

## 摘要
[summary]: #summary

新增建立具名存在型別（existential type）的能力，並在 `let`、`const` 及 `static` 宣告中支援 `impl Trait`。

```rust
// existential types
existential type Adder: Fn(usize) -> usize;
fn adder(a: usize) -> Adder {
    |b| a + b
}

// existential type in associated type position:
struct MyType;
impl Iterator for MyType {
    existential type Item: Debug;
    fn next(&mut self) -> Option<Self::Item> {
        Some("Another item!")
    }
}

// `impl Trait` in `let`, `const`, and `static`:

const ADD_ONE: impl Fn(usize) -> usize = |x| x + 1;
static MAYBE_PRINT: Option<impl Fn(usize)> = Some(|x| println!("{}", x));
fn my_func() {
    let iter: impl Iterator<Item = i32> = (0..5).map(|x| x * 5);
    ...
}
```

## 動機
[motivation]: #motivation

本 RFC 提議對 Rust 的 `impl Trait` 功能進行兩項擴展。`impl Trait` 最初在 [RFC 1522][1522] 中引入，允許函式回傳實作了特定 trait 的型別，同時保持其具體型別匿名。`impl Trait` 在 [RFC 1951][1951] 中進一步擴展，新增了在引數位置使用 `impl Trait` 的功能，並解決了語法和參數作用域相關的問題。在目前的形式下，此功能使得函式可以回傳無法命名或複雜的型別，例如閉包和疊代器組合子。`impl Trait` 也允許函式庫作者隱藏函式回傳的具體型別，使得日後可以變更回傳型別。

然而，目前的功能有一些嚴重的限制。現在無法從 trait 實作中回傳 `impl Trait` 型別。這是一個巨大的限制，本 RFC 透過允許建立具名存在型別來解決此問題：

```rust
// `impl Trait` in traits:
struct MyStruct;
impl Iterator for MyStruct {

    // Here we can declare an associated type whose concrete type is hidden
    // to other modules.
    //
    // External users only know that `Item` implements the `Debug` trait.
    existential type Item: Debug;

    fn next(&mut self) -> Option<Self::Item> {
        Some("hello")
    }
}
```

此語法允許我們宣告多個引用相同存在型別的項目：

```rust
// Type `Foo` refers to a type that implements the `Debug` trait.
// The concrete type to which `Foo` refers is inferred from this module,
// and this concrete type is hidden from outer modules (but not submodules).
pub existential type Foo: Debug;

const FOO: Foo = 5;

// This function can be used by outer modules to manufacture an instance of
// `Foo`. Other modules don't know the concrete type of `Foo`,
// so they can't make their own `Foo`s.
pub fn get_foo() -> Foo {
    5
}

// We know that the argument and return value of `get_larger_foo` must be the
// same type as is returned from `get_foo`.
pub fn get_larger_foo(x: Foo) -> Foo {
    let x: i32 = x;
    x + 10
}

// Since we know that all `Foo`s have the same (hidden) concrete type, we can
// write a function which returns `Foo`s acquired from different places.
fn one_of_the_foos(which: usize) -> Foo {
    match which {
        0 => FOO,
        1 => foo1(),
        2 => foo2(),
        3 => opt_foo().unwrap(),

        // It also allows us to make recursive calls to functions with an
        // `impl Trait` return type:
        x => one_of_the_foos(x - 4),
    }
}
```

另外，本 RFC 新增了在 `let`、`const` 或 `static` 中儲存 `impl Trait` 型別的能力。這使得 `const` 和 `static` 宣告更加簡潔，並且使得可以在 `const` 和 `static` 中儲存閉包或疊代器組合子等型別。

在未來 `const fn` 擴展到 trait 函式的世界中，可以想像如下的疊代器常數：

```rust
const THREES: impl Iterator<Item = i32> = (0..).map(|x| x * 3);
```

由於 `THREES` 的型別包含一個閉包，因此無法寫下其型別。[`const`/`static` 型別標註省略 RFC][2010] 提出了一個可能的解決方案。該 RFC 提議讓使用者省略 `const` 和 `static` 的型別。然而，在某些情況下，完全省略 `const` 和 `static` 項目的型別可能會使得難以辨識儲存在 `const` 或 `static` 中的值是什麼類型。允許在 `const` 和 `static` 中使用 `impl Trait` 可以解決無法命名型別的問題，同時仍允許使用者提供一些關於型別的資訊。

[1522]: https://github.com/rust-lang/rfcs/blob/master/text/1522-conservative-impl-trait.md
[1951]: https://github.com/rust-lang/rfcs/blob/master/text/1951-expand-impl-trait.md
[2010]: https://github.com/rust-lang/rfcs/pull/2010

## 指南層級說明
[guide]: #guide

### 指南：`let`、`const` 和 `static` 中的 `impl Trait`
[guide-declarations]: #guide-declarations

`impl Trait` 可用於 `let`、`const` 和 `static` 宣告中，如下所示：
```rust
use std::fmt::Display;

let displayable: impl Display = "Hello, world!";
println!("{}", displayable);
```

將變數宣告為 `impl Trait` 型別會隱藏其具體型別。這在宣告一個實作了某個 trait 但具體型別可能在日後變更的值時非常有用。在上面的範例中，這意味著雖然我們可以「顯示」`displayable` 的值，但具體型別 `&str` 是隱藏的：

```rust
use std::fmt::Display;

// Without `impl Trait`:
const DISPLAYABLE: &str = "Hello, world!";
fn display() {
    println!("{}", DISPLAYABLE);
    assert_eq!(DISPLAYABLE.len(), 5);
}

// With `impl Trait`:
const DISPLAYABLE: impl Display = "Hello, world!";

fn display() {
    // We know `DISPLAYABLE` implements `Display`.
    println!("{}", DISPLAYABLE);

    // ERROR: no method `len` on `impl Display`
    // We don't know the concrete type of `DISPLAYABLE`,
    // so we don't know that it has a `len` method.
    assert_eq!(DISPLAYABLE.len(), 5);
}
```

`impl Trait` 宣告在宣告型別無法命名的常數或靜態變數時也很有用，例如閉包：

```rust
// Without `impl Trait`, we can't declare this constant because we can't
// write down the type of the closure.
const MY_CLOSURE: ??? = |x| x + 1;

// With `impl Trait`:
const MY_CLOSURE: impl Fn(i32) -> i32 = |x| x + 1;
```

最後，請注意 `impl Trait` 的 `let` 宣告會隱藏區域變數的具體型別：

```rust
let displayable: impl Display = "Hello, world!";

// We know `displayable` implements `Display`.
println!("{}", displayable);

// ERROR: no method `len` on `impl Display`
// We don't know the concrete type of `displayable`,
// so we don't know that it has a `len` method.
assert_eq!(displayable.len(), 5);
```

乍看之下，這個行為似乎不是特別有用。事實上，`let` 繫結中的 `impl Trait` 主要是為了與 `const` 和 `static` 保持一致性。然而，它可以用於記錄變數的特定使用方式。它也可以用來為複雜的巢狀型別提供更好的錯誤訊息：

```rust
// Without `impl Trait`:
let x = (0..100).map(|x| x * 3).filter(|x| x % 5 == 0);

// ERROR: no method named `bogus_missing_method` found for type
// `std::iter::Filter<std::iter::Map<std::ops::Range<{integer}>, [closure@src/main.rs:2:26: 2:35]>, [closure@src/main.rs:2:44: 2:58]>` in the current scope
x.bogus_missing_method();

// With `impl Trait`:
let x: impl Iterator<Item = i32> = (0..100).map(|x| x * 3).filter(|x| x % 5);

// ERROR: no method named `bogus_missing_method` found for type
// `impl std::iter::Iterator` in the current scope
x.bogus_missing_method();
```

### 指南：存在型別
[guide-existential]: #guide-existential

Rust 允許使用者宣告 `existential type`。存在型別允許你為一個型別命名，而不需要揭露所使用的確切型別。

```rust
use std::fmt::Debug;

existential type Foo: Debug;

fn foo() -> Foo {
    5i32
}
```

在上面的範例中，`Foo` 指向 `i32`，類似於型別別名。然而，與一般的型別別名不同，`Foo` 的具體型別在模組外部是隱藏的。在模組外部，關於 `Foo` 唯一已知的是它實作了宣告中出現的 trait（例如 `existential type Foo: Debug;` 中的 `Debug`）。如果模組外部的使用者嘗試將 `Foo` 當作 `i32` 使用，他們會看到一個錯誤：

```rust
use std::fmt::Debug;

mod my_mod {
  pub existential type Foo: Debug;

  pub fn foo() -> Foo {
      5i32
  }

  pub fn use_foo_inside_mod() -> Foo {
      // Creates a variable `x` of type `i32`, which is equal to type `Foo`
      let x: i32 = foo();
      x + 5
  }
}

fn use_foo_outside_mod() {
    // Creates a variable `x` of type `Foo`, which is only known to implement `Debug`
    let x = my_mod::foo();

    // Because we're outside `my_mod`, the user cannot determine the type of `Foo`.
    let y: i32 = my_mod::foo(); // ERROR: expected type `i32`, found existential type `Foo`

    // However, the user can use its `Debug` impl:
    println!("{:?}", x);
}
```

這使得可以撰寫對外界隱藏其具體型別的模組，讓它們可以變更實作細節而不影響 API 的消費者。

請注意，有時候需要手動指定存在型別的具體型別，如上面的 `let x: i32 = foo();`。這有助於函式在區域層級推斷 `Foo` 的具體型別。

存在型別一個特別值得注意的用途是在 trait 實作中。透過此功能，我們可以如下宣告關聯型別：

```rust
struct MyType;
impl Iterator for MyType {
    existential type Item: Debug;
    fn next(&mut self) -> Option<Self::Item> {
        Some("Another item!")
    }
}
```

在此 trait 實作中，我們宣告了疊代器回傳的項目實作了 `Debug`，但我們將其具體型別（`&'static str`）對外界隱藏。

我們甚至可以使用此功能來指定無法命名的關聯型別，例如閉包：

```rust
struct MyType;
impl Iterator for MyType {
    existential type Item: Fn(i32) -> i32;
    fn next(&mut self) -> Option<Self::Item> {
        Some(|x| x + 5)
    }
}
```

存在型別也可以用於在結構體定義中參考無法命名的型別：

```rust
existential type Foo: Debug;
fn foo() -> Foo { 5i32 }

struct ContainsFoo {
    some_foo: Foo
}
```

也可以撰寫泛型存在型別：

```rust
#[derive(Debug)]
struct MyStruct<T: Debug> {
    inner: T
};

existential type Foo<T>: Debug;

fn get_foo<T: Debug>(x: T) -> Foo<T> {
    MyStruct {
        inner: x
    }
}
```

與 [RFC 1951](https://github.com/rust-lang/rfcs/blob/master/text/1951-expand-impl-trait.md) 中的 `impl Trait` 類似，`existential type` 隱式捕獲作用域中的所有泛型型別參數。在實務上，這意味著存在關聯型別可以包含來自其 impl 的泛型參數：

```rust
struct MyStruct;
trait Foo<T> {
    type Bar;
    fn bar() -> Bar;
}

impl<T> Foo<T> for MyStruct {
    existential type Bar: Trait;
    fn bar() -> Self::Bar {
        ...
        // Returns some type MyBar<T>
    }
}
```

然而，如同 1951 中所述，生命週期參數必須明確標註。

## 參考層級說明
[reference]: #reference

### 參考：`let`、`const` 和 `static` 中的 `impl Trait`
[reference-declarations]: #reference-declarations

`let`、`const` 和 `static` 宣告中 `impl Trait` 值的規則大致與 [RFC 1951](https://github.com/rust-lang/rfcs/blob/master/text/1951-expand-impl-trait.md) 中指定的 `impl Trait` 回傳值相同。

這些值隱藏其具體型別，只能作為已知實作了指定 trait 的值來使用。它們繼承作用域中的任何型別參數。與 `impl Trait` 回傳型別的一個不同之處是，它們也繼承作用域中的任何生命週期參數。這對於 `let` 繫結使用 `impl Trait` 是必要的。`let` 繫結通常包含持續匿名的基於作用域的生命週期的參考，而手動標註這些生命週期是不可能的。

### 參考：存在型別
[reference-existential]: #reference-existential

存在型別與一般的型別別名類似，不同的是它們的具體型別是從定義它們的作用域中確定的（通常是模組或 trait impl）。例如，以下程式碼需要檢查 `foo` 的函式本體才能確定 `Foo` 的具體型別是 `i32`：

```rust
existential type Foo: Debug;

fn foo() -> Foo {
    5i32
}
```

`Foo` 可以在模組中的多個地方作為 `i32` 使用。然而，每個將 `Foo` 用作 `i32` 的函式必須獨立地對 `Foo` 施加約束，使其*必須*是 `i32`：

```rust
fn add_to_foo_1(x: Foo) {
    x + 1 // ERROR: binary operation `+` cannot be applied to existential type `Foo`
//  ^ `x` here is type `Foo`.
//    Type annotations needed to resolve the concrete type of `x`.
//    (^ This particular error should only appear within the module in which
//      `Foo` is defined)
}

fn add_to_foo_2(x: Foo) {
    let x: i32 = x;
    x + 1
}

fn return_foo(x: Foo) -> Foo {
    // This is allowed.
    // We don't need to know the concrete type of `Foo` for this function to
    // typecheck.
    x
}
```

每個存在型別宣告必須至少被一個函式本體或 const/static 初始化器約束。一個本體或初始化器必須對一個給定的存在型別完全約束或完全不約束。

在模組外部，存在型別的行為與 `impl Trait` 型別相同：它們的具體型別對模組是隱藏的。然而，可以假設同一存在型別的兩個值實際上是同一型別的值：

```rust
mod my_mod {
    pub existential type Foo: Debug;
    pub fn foo() -> Foo {
        5i32
    }
    pub fn bar() -> Foo {
        10i32
    }
    pub fn baz(x: Foo) -> Foo {
        let x: i32 = x;
        x + 5
    }
}

fn outside_mod() -> Foo {
    if true {
        my_mod::foo()
    } else {
        my_mod::baz(my_mod::bar())
    }
}
```

存在型別別名與一般型別別名最後一個不同之處是，存在型別別名不能用於 `impl` 區塊中：

```rust
existential type Foo: Debug;
impl Foo { // ERROR: `impl` cannot be used on existential type aliases
    ...
}
impl MyTrait for Foo { // ERROR ^
    ...
}
```

雖然此功能未來可能會被加入，但目前尚不清楚它應該具有什麼行為——它是否應該導致在底層型別上實作函式和 trait？答案似乎應該是「否」，因為這樣做會暴露隱藏在 impl 下的底層型別。不過，此功能的某個版本最終可以用來為閉包實作 trait 或函式，或者在存在型別簽名中表達條件式約束（例如 `existential type Foo<T>: Debug; impl<T: Clone> Clone for Foo<T> { ... }`）。這是一個複雜的設計空間，尚未被充分探索。未來，此類功能可以以向後相容的方式加入。

## 缺點
[drawbacks]: #drawbacks

本 RFC 提議新增一個複雜的功能，Rust 開發者需要時間來學習和理解。有一些可能更簡單的方式可以達成本 RFC 的部分目標，例如讓 `impl Trait` 可在 trait 中使用。本 RFC 選擇引入一個更複雜的解決方案，以允許更高的表達力和清晰度。

本 RFC 讓 `impl Trait` 更像是一個型別，因為它允許出現在更多以前只允許具體型別的位置。然而，`impl Trait` 無法出現在這類型別可以出現的其他位置，例如 `impl` 區塊和 `struct` 定義（即 `struct Foo { x: impl Trait }`）。這種不一致性可能會讓使用者感到意外。

## 替代方案
[alternatives]: #alternatives

我們可以改為以更聚焦但有限的方式擴展 `impl Trait`，例如專門擴展 `impl Trait` 以在 trait 中運作，而不允許完整的存在型別別名。此類提案的草稿 RFC 可在[此處](https://github.com/cramertj/impl-trait-goals/blob/impl-trait-in-traits/0000-impl-trait-in-traits.md)查看。任何此類功能在未來都可以本質上作為本 RFC 之上的語法糖加入，本 RFC 嚴格來說更具表達力。目前的 RFC 也將幫助我們累積人們在實務中如何使用存在型別別名的經驗，讓我們能解決上述連結草稿中的一些剩餘問題，特別是關於 `impl Trait` 關聯型別如何被使用。

在整個過程中，我們考慮了多種存在型別的替代語法。語法 `existential type Foo: Trait;` 旨在作為更簡潔且更易理解的語法的佔位符，例如 `abstract type Foo: Trait;`。我們考慮了此主題的多種變體：

- 可以使用某個單一關鍵字如 `abstype` 來取代 `abstract type`。
- 可以使用不同於 `abstract` 的關鍵字，如 `opaque` 或 `exists`。
- 可以完全省略關鍵字，使用 `type Foo: Trait;` 語法（在 trait 定義之外）。

一個更發散的替代方案是完全不使用「存在型別」功能，而是允許 `impl Trait` 出現在型別別名位置。本 RFC 中所有寫成 `existential type $NAME: $BOUND;` 的內容將改為寫成 `type $NAME = impl $BOUND;`。

本 RFC 選擇避免 `type Foo = impl Trait;` 語法，因為它可能帶來教學上的困難。由於 [RFC 1951][1951] 的結果，`impl Trait` 有時是全稱量化，有時是存在量化。透過為「顯式」存在量化提供獨立的語法，`impl Trait` 可以被教授為泛型和存在型別的語法糖。如果「直接使用 `impl Trait`」來作為具名存在型別宣告，那麼就不存在基於去糖化的解釋來涵蓋所有形式的 `impl Trait`。

此選擇與在型別別名中使用 impl Trait 相比有一些缺點：

- 我們在 `impl Trait` 之上引入了另一種新語法，這本身就有一些成本。
- 使用者無法以巢狀方式使用它，除非建立一個額外的存在型別。

由於這些缺點，我們願意在獲得更多實務經驗後重新考慮此問題，最終語法作為本 RFC 的未解決問題保留。

## 未解決問題
[unresolved]: #unresolved-questions

如上面[替代方案][alternatives]一節所述，我們需要在穩定化此功能之前重新考慮最佳語法。

此外，未來應考慮以下擴展：

- 條件式約束。即使有了本提案，仍然無法指定實作像 `Iterator` 這樣的 trait 所需的 `impl Trait` 約束，這些 trait 的函式其回傳型別根據輸入有條件地實作 trait，例如 `fn foo<T>(x: T) -> impl Clone if T: Clone`。
- 在 trait 宣告和實作中無需關聯型別的 `impl Trait`，例如替代方案一節中提到的提案。如上所述，此功能嚴格來說不如本 RFC 有表達力。本 RFC 中提出的更通用功能將幫助我們定義一個更好的版本，以便在未來加入。
- 一種更通用的 `impl Trait` 型別別名推斷形式。本 RFC 強制每個函式要麼完全約束，要麼完全不約束一個 `impl Trait` 型別。透過如[此留言](https://github.com/rust-lang/rfcs/pull/2071#issuecomment-320458113)中所描述的過程，可以允許一些部分約束。然而，這些部分約束帶來了實作上的顧慮，因此已從本 RFC 中移除。如果事實證明部分約束在實務中非常有用，它們可以在未來的 RFC 中以向後相容的方式加入。
