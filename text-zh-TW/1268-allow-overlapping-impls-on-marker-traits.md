> 本文為 [RFC 1268](https://rust-lang.github.io/rfcs/1268-allow-overlapping-impls-on-marker-traits.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `overlapping_marker_traits`
- Start Date: 2015-09-02
- RFC PR: [rust-lang/rfcs#1268](https://github.com/rust-lang/rfcs/pull/1268)
- Rust Issue: [rust-lang/rust#29864](https://github.com/rust-lang/rust/issues/29864)

## 摘要

在決定方法派發的情境下，禁止特徵的重疊實作是完全合理的。對於給定型別，實際執行的程式碼不得存在歧義。然而，對於標記特徵（marker traits）而言，並沒有相關的方法會產生歧義。一個型別因多種原因被標記為 `Sync` 並不會造成任何問題。

## 動機

這純粹是為了改善新增／實作標記特徵的人體工學。雖然特化（specialization）最終肯定能讓目前所有不可能的情境成為可能，但完全移除此限制可以在幾個邊界情況中改善人體工學。

一些範例包括：

- [RFC #91][91] 提出的可強制轉型特徵（coercible trait）設計；
- [RFC #1236][1236] 提出的 `ExnSafe` 特徵。

[91]: https://github.com/rust-lang/rfcs/pull/91
[1236]: https://github.com/rust-lang/rfcs/pull/1236

## 詳細設計

就本 RFC 而言，標記特徵的定義是沒有任何關聯項目的特徵。設計相當直觀。以下程式碼在目前無法編譯：

```rust
trait Marker<A> {}

struct GenericThing<A, B> {
    a: A,
    b: B,
}

impl<A, B> Marker<GenericThing<A, B>> for A {}
impl<A, B> Marker<GenericThing<A, B>> for B {}
```

這兩個實作被認為是重疊的，因為目前無法證明 `A` 和 `B` 不是同一型別。然而，對於標記特徵來說，它們重疊其實並無實質問題，因為不會有任何程式碼因該 `impl` 而改變。

來看一個具體的使用情境，考慮如下的設置：

```rust
trait QuerySource {
    fn select<T, C: Selectable<T, Self>>(&self, columns: C) -> SelectSource<C, Self> {
        ...
    }
}

trait Column<T> {}
trait Table: QuerySource {}
trait Selectable<T, QS: QuerySource>: Column<T> {}

impl<T: Table, C: Column<T>> Selectable<T, T> for C {}
```

然而，當引入以下內容時：

```rust
struct JoinSource<Left, Right> {
    left: Left,
    right: Right,
}

impl<Left, Right> QuerySource for JoinSource<Left, Right> where
    Left: Table + JoinTo<Right>,
    Right: Table,
{
    ...
}
```

滿足 `select` 的要求就變得不可能了。以下實作在目前是不被允許的：

```rust
impl<Left, Right, C> Selectable<Left, JoinSource<Left, Right>> for C where
    Left: Table + JoinTo<Right>,
    Right: Table,
    C: Column<Left>,
{}

impl<Left, Right, C> Selectable<Right, JoinSource<Left, Right>> for C where
    Left: Table + JoinTo<Right>,
    Right: Table,
    C: Column<Right>,
{}
```

由於 `Left` 和 `Right` 可能是同一型別，這會造成重疊。然而，禁止這個重疊也毫無理由。目前沒有辦法繞過這個問題。即使你撰寫一個對資料表更具體的實作，那也會被視為非當前 crate 本地的全面實作（blanket implementation）。目前唯一的做法是逐一指定每個欄位。

## 缺點

有了這項變更，對現有標記特徵新增任何方法（即使是有預設值的方法）都將是破壞性變更。一旦特化落地，這或許可以被視為可接受的破壞。

## 替代方案

如果特化的格規則（lattice rule）最終被接受，看起來不存在無法撰寫的情境，儘管需要一些額外的樣板程式碼，因為你必須手動為可能發生的任何重疊指定空的實作。

## 未解決的問題

**我們如何實作這個設計？** 單純解除一致性（coherence）限制已足夠簡單，但當我們要測試給定的特徵實作是否成立時，會遭遇一些挑戰。例如，如果我們有類似以下的情況：

```rust
impl<T:Send> MarkerTrait for T { }
impl<T:Sync> MarkerTrait for T { }
```

這意味著型別 `Foo: MarkerTrait` 可以透過 `Foo: Send` *或* `Foo: Sync` 來成立。目前，我們傾向於將 `Foo: MarkerTrait` 這樣的義務分解為組成義務（例如 `Foo: Send`）。由於一致性，這樣做永遠有唯一最佳方式（某種程度上——where 子句會讓事情複雜化）。也就是說，除了型別推斷帶來的複雜性之外，有一個最佳的實作可以選擇。但在本提案之下，情況就不同了。需要進行實驗（特化相關提案也出現了類似的疑慮，因此在那方面的進展或許能解答這裡提出的問題）。

**我們是否應該新增某種明確的方式來表明這是一個標記特徵？** 這將解決「新增項目是不相容的破壞性變更」這個缺點。
