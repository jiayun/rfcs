> 本文為 [RFC 2289](https://rust-lang.github.io/rfcs/2289-associated-type-bounds.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `associated_type_bounds`
- Start Date: 2018-01-13
- RFC PR: [rust-lang/rfcs#2289](https://github.com/rust-lang/rfcs/pull/2289)
- Rust Issue: [rust-lang/rust#52662](https://github.com/rust-lang/rust/issues/52662)

## 摘要
[summary]: #summary

引入約束形式 `MyTrait<AssociatedType: Bounds>`，凡是允許 `MyTrait<AssociatedType = T>` 形式約束的地方皆可使用。約束 `T: Trait<AssociatedType: Bounds>` 會解語法糖為約束 `T: Trait` 和 `<T as Trait>::AssociatedType: Bounds`。
詳細內容請參閱[參考說明][reference-level-explanation]與[設計理念][alternatives]。

## 動機
[motivation]: #motivation

目前，在使用含有關聯型別的特徵指定約束時，開發者可以透過語法 `MyTrait<AssociatedType = T>` 來指定精確的型別。隨著 `impl Trait` 語法用於靜態派發存在型別的引入，這個語法也允許 `MyTrait<AssociatedType = impl Bounds>` 作為引入新型別變數並指定那些約束的簡寫形式。

然而，這引入了不必要的間接層次，無法很好地符合開發者的直覺和心智模型。特別是，鑒於可以將型別變數的約束寫成 `T: Bounds`，直接在關聯型別上寫約束也應合理。這就產生了更簡潔的語法 `MyTrait<AssociatedType: Bounds>`。

## 指引層次說明
[guide-level-explanation]: #guide-level-explanation

我們可以不為關聯型別指定具體型別，而是在關聯型別上指定約束，以確保它實作特定的特徵，如下方範例所示：

```rust
fn print_all<T: Iterator<Item: Display>>(printables: T) {
    for p in printables {
        println!("{}", p);
    }
}
```

### 在匿名存在型別中

```rust
fn printables() -> impl Iterator<Item: Display> {
    // ..
}
```

### 進一步範例

原本的寫法：

```rust
impl<I> Clone for Peekable<I>
where
    I: Clone + Iterator,
    <I as Iterator>::Item: Clone,
{
    // ..
}
```

可以改寫為：

```rust
impl<I> Clone for Peekable<I>
where
    I: Clone + Iterator<Item: Clone>
{
    // ..
}
```

或完全取代 `where` 子句：

```rust
impl<I: Clone + Iterator<Item: Clone>> Clone for Peekable<I> {
    // ..
}
```

## 參考層次說明
[reference-level-explanation]: #reference-level-explanation

表層語法 `T: Trait<AssociatedType: Bounds>` 應解語法糖為兩個約束：`T: Trait` 和 `<T as Trait>::AssociatedType: Bounds`。Rust 目前允許這兩個約束出現在任何可以出現約束的地方；新語法不引入任何新的語意。

此外，表層語法 `impl Trait<AssociatedType: Bounds>` 會轉換為具名型別變數 `T`，根據上下文為全稱或存在量化，附帶一般約束 `T: Trait` 以及額外約束 `<T as Trait>::AssociatedType: Bounds`。

同時，表層語法 `dyn Trait<AssociatedType: Bounds>` 會解語法糖為 `dyn Trait<AssociatedType = T>`，其中 `T` 是帶有約束 `T: Bounds` 的具名型別變數。

### 關聯型別的解語法糖

當關聯型別帶有如下形式的約束時：

```rust
trait TraitA {
    type AssocA: TraitB<AssocB: TraitC>;
}
```

我們解語法糖為 `AssocB` 的匿名關聯型別，對應如下：

```rust
trait TraitA {
    type AssocA: TraitB<AssocB = Self::AssocA_0>;
    type AssocA_0: TraitC; // 關聯型別為匿名！
}
```

### `impl Trait<Assoc: Bound>` 的語意說明

請注意，在 `-> impl Trait<Assoc: Bound>` 的情境下，由於 `Trait` 是存在量化的，`Assoc` 也是如此。從語意上來說，`fn printables..` 等價於：

```rust
fn printables() -> impl Iterator<Item = impl Display> { .. }
```

對於 `arg: impl Trait<Assoc: Bound>`，在語意上等價於：`arg: impl Trait<Assoc = impl Bound>`。

### `existential type Foo: Trait<Assoc: Bound>` 的語意

給定：

```
existential type Foo: Trait<Assoc: Bound>;
```

可視為等同於：

```rust
existential type Foo: Trait<Assoc = _0>;
existential type _0: Bound;
```

[RFC 2071]: ./2071-impl-trait-existential-types.md

此語法在 [RFC 2071] 中指定。如同該 RFC，本文件使用非最終版本的存在型別別名語法。

## 缺點
[drawbacks]: #drawbacks

Rust 程式碼已可使用解語法糖形式來表達這些內容。本提案只是引入了一個更簡潔的表層語法，與其他地方約束的使用方式相互呼應。引入新的語法形式，向來都會給開發者帶來額外的認知負擔，需要了解並理解這些形式，本提案也不例外。然而，我們相信這個新語法與其他地方約束的使用方式高度平行，使其能立即被識別和理解。

## 設計理念與替代方案
[alternatives]: #rationale-and-alternatives

與任何新的表層語法一樣，一個替代方案是完全不引入該語法。這樣開發者仍可使用 `MyTrait<AssociatedType = impl Bounds>` 形式。然而，允許更直接的約束語法，可與其他地方約束的使用方式形成更好的平行對應。本 RFC 引入的形式相較而言既更簡短又更清晰。

### 關聯型別約束的替代解語法糖方式

[RFC 2089]: ./2089-implied-bounds.md

以下定義的另一種解語法糖方式：

```rust
trait TraitA {
    type AssocA: TraitB<AssocB: TraitC>;
}
```

是將 `where` 子句（如上所述）添加到特徵中，解語法糖為：

```rust
trait TraitA
where
    <Self::AssocA as TraitB>::AssocB: TraitC,
{
    type AssocA: TraitB;
}
```

然而，在撰寫本文時，Rust 編譯器對此的處理方式與參考中提出的解語法糖方式不同。以下程式碼片段說明了兩者的差異：

```rust
trait Foo where <Self::Bar as Iterator>::Item: Copy {
    type Bar: Iterator;
}

trait Foo2 {
    type Bar: Iterator<Item = Self::BarItem>;
    type BarItem: Copy;
}

fn use_foo<X: Foo>(arg: X)
where <X::Bar as Iterator>::Item: Copy
// ^-- 移除這一行會出現以下錯誤：
// error[E0277]: `<<X as Foo>::Bar as std::iter::Iterator>::Item` doesn't implement `Copy`
{
    let item: <X::Bar as Iterator>::Item;
}

fn use_foo2<X: Foo2>(arg: X) {
    let item: <X::Bar as Iterator>::Item;
}
```

因此，從可用性角度來看，使用 `where` 的解語法糖方式會造成問題。

然而，[RFC 2089，隱含約束][RFC 2089] 指出，在特徵中解語法糖為 `where` 子句，將允許 `use_foo` 函式省略其 `where` 子句。這意味著從使用者角度來看，兩種解語法糖方式將變得等價。在 [RFC 2089] 存在的情況下，使用 `where` 的解語法糖方式因此變得可行。

## 未解決的問題
[unresolved]: #unresolved-questions

- 允許在 `dyn` 特徵物件上使用此語法是否會引入任何未預見的問題？這可以在穩定化期間解決。

- 在特徵的關聯型別上設置約束時的確切解語法糖方式仍未解決。然而，語意應當被保留。本 RFC 中其他的解語法糖方式也是如此。
