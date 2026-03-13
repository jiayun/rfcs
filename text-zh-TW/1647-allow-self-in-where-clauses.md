> 本文為 [RFC 1647](https://rust-lang.github.io/rfcs/1647-allow-self-in-where-clauses.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `allow_self_in_where_clauses`
- Start Date: 2016-06-13
- RFC PR: [#1647](https://github.com/rust-lang/rfcs/pull/1647)
- Rust Issue: [#38864](https://github.com/rust-lang/rust/issues/38864)

## 摘要
[summary]: #summary

本 RFC 提議允許在特徵實作的所有位置使用 `Self` 型別，包括 where 子句以及被實作特徵的其他參數。

## 動機
[motivation]: #motivation

`Self` 是一個實用的工具，可以在型別因各種原因發生變更時減少需要同步修改的地方。一般人會期望能夠這樣寫：

```rust
impl SomeTrait for MySuperLongType<T, U, V, W, X> where
  Self: SomeOtherTrait,
```

但這段程式碼目前無法編譯，被迫必須重複寫出型別，且一旦型別發生變更，就多了一個需要修改的地方。

基於同樣的理由，我們也希望能夠參照被實作特徵中的關聯型別。在處理泛型程式碼時，常常會出現這類模式：

```rust
trait MyTrait {
    type MyType: SomeBound;
}

impl<T, U, V> MyTrait for SomeStruct<T, U, V> where
    SomeOtherStruct<T, U, V>: SomeBound,
{
    type MyType = SomeOtherStruct<T, U, V>;
}
```

關聯型別之所以需要重複出現，唯一的原因是為了重申關聯型別上的約束。若能減少這類重複，將是一大改善。

## 詳細設計
[design]: #detailed-design

不再禁止在特徵 impl 的「標頭」中使用 `Self`，它將被視為對實作型別的參照。舉例來說，以下這些寫法都將是合法的：

```rust
impl SomeTrait for SomeType where Self: SomeOtherTrait { }

impl SomeTrait<Self> for SomeType { }

impl SomeTrait for SomeType where SomeOtherType<Self>: SomeTrait { }

impl SomeTrait for SomeType where Self::AssocType: SomeOtherTrait {
    AssocType = SomeOtherType;
}
```

若 `Self` 型別以 `Self` 作為參數，則會拋出型別定義遞迴的錯誤，而非無法識別 self。

```rust
// 此處的錯誤是因為這會導致 Vec<Vec<Self>>、Vec<Vec<Vec<Self>>>、……
impl SomeTrait for Vec<Self> { }
```

## 缺點
[drawbacks]: #drawbacks

`Self` 相較於替代方案，表達上總是較不明確。

## 替代方案
[alternatives]: #alternatives

不實作此功能是一種替代方案，另一種是僅在 where 子句中接受 `Self`，而不允許在 impl 標頭的其他位置使用。

## 未解決的問題
[unresolved]: #unresolved-questions

無
