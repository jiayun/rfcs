> 本文為 [RFC 0445](https://rust-lang.github.io/rfcs/0445-extension-trait-conventions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-11-05
- RFC PR：[rust-lang/rfcs#445](https://github.com/rust-lang/rfcs/pull/445)
- Rust Issue：[rust-lang/rust#19324](https://github.com/rust-lang/rust/issues/19324)

## 摘要

這是一份慣例 RFC，建立擴充特徵（extension traits）的定義與命名慣例：`FooExt`。

## 動機

本 RFC 是持續進行中的 API 慣例與穩定化工作的一部分。

擴充特徵是一種程式設計模式，使得在定義該型別的 crate 之外，仍能為既有型別添加方法。雖然應謹慎使用，但新的[物件安全規則](https://github.com/rust-lang/rfcs/pull/255)增加了對這類特徵的需求，因此也需要一個明確的慣例。

## 詳細設計

### 什麼是擴充特徵？

Rust 目前只允許在定義型別的 crate 中為該型別定義固有方法（inherent methods）。但型別的使用者往往希望能為其添加額外的方法。擴充特徵就是實現此目的的一種模式：

```rust
extern crate foo;
use foo::Foo;

trait FooExt {
    fn bar(&self);
}

impl FooExt for Foo {
    fn bar(&self) { .. }
}
```

透過定義一個新的特徵，`foo` 的使用者可以為 `Foo` 添加新方法。

當然，透過新特徵添加方法是很常見的事。使其成為「擴充」特徵的關鍵在於：該特徵並非為「泛型」用途而設計，而只是作為為特定型別或一系列型別添加方法的方式。

這當然是一個有些主觀的區分。每當設計擴充特徵時，都應考慮該特徵是否能以更泛型的方式使用。如果可以，則該特徵應按「一般」特徵的方式命名和匯出。但那些提供的方法群組真正只在某些特定型別的脈絡下才有意義的特徵，才是真正的擴充特徵。

新的[物件安全規則](https://github.com/rust-lang/rfcs/pull/255)意味著，一個特徵只有在其「所有」方法都可用時，才能用於特徵物件；換言之，它確保對於「物件安全的特徵」，始終存在一種標準的方式來為 `Box<Trait>` 實作 `Trait`。為了應對這個新規則，有時需要將特徵拆分為一個物件安全的特徵和擴充特徵：

```rust
// The core, object-safe trait
trait Iterator<A> {
    fn next(&mut self) -> Option<A>;
}

// The extension trait offering object-unsafe methods
trait IteratorExt<A>: Iterator<A> {
    fn chain<U: Iterator<A>>(self, other: U) -> Chain<Self, U> { ... }
    fn zip<B, U: Iterator<B>>(self, other: U) -> Zip<Self, U> { ... }
    fn map<B>(self, f: |A| -> B) -> Map<'r, A, B, Self> { ... }
    ...
}

// A blanket impl
impl<A, I> IteratorExt<A> for I where I: Iterator<A> {
    ...
}
```

請注意，雖然這種拆分定義稍微複雜一些，但也更加靈活：因為 `Box<Iterator<A>>` 會實作 `Iterator<A>`，所以現在可以在特徵物件上使用 `IteratorExt` 提供的「所有」轉接方法，即使這些方法並非物件安全的。

### 慣例

提議的慣例首先是：(1) 優先為既有特徵添加預設方法，或 (2) 在可行的情況下，優先採用泛型用途的特徵，而非擴充特徵。

對於真正的擴充特徵，應有一個明確的被擴充型別或特徵。擴充特徵應命名為 `FooExt`，其中 `Foo` 是該型別或特徵的名稱。

在某些情況下，擴充特徵僅在特定條件下適用。例如，`AdditiveIterator` 是目前 `std` 中的一個擴充特徵，適用於數值型別的迭代器。這些擴充特徵應遵循類似的慣例，將型別/特徵名稱與限定條件組合在一起，加上 `Ext` 後綴：`IteratorAddExt`。

#### 那 `Prelude` 呢？

[先前的慣例](https://github.com/rust-lang/rfcs/pull/344)對同時也是 `std` 預載模組一部分的擴充特徵使用 `Prelude` 後綴；本新慣例將取代該慣例。

### 未來相容性

未來，隨著其他語言特性的加入，許多擴充特徵的需求可能會消失。例如，方法層級的 `where` 子句將消除對 `AdditiveIterator` 的需求。而允許定義 `Trait` 的 crate 撰寫 `impl<T: Trait> T { .. }` 這樣的固有 impl 則會消除更多需求。

然而，擴充特徵「總是」會有一些用途，而且我們需要在這些語言特性落地之前穩定 1.0 函式庫。因此這是目前提議的慣例，未來可能可以棄用一些由此產生的特徵。

## 替代方案

顯然我們需要「某種」慣例。其他可能的後綴包括 `Util` 或 `Methods`，但 `Ext` 既更短，也與該模式的名稱相呼應。

## 缺點

一般而言，擴充特徵往往需要額外的匯入——在處理物件安全問題時尤其令人困擾。然而，這更多是與語言目前的現狀有關，而非與本 RFC 的慣例有關。

函式庫已經開始匯出自己的 `prelude` 模組，其中包含擴充特徵等內容，按慣例使用全域匯入（glob import）。

從長遠來看，我們應該為外部函式庫添加一個通用的「預載模組」機制，使得可以從 crate 中「全域」匯入一小組名稱。對此功能的一些早期研究已在進行中，但不在本 RFC 的範圍內。
