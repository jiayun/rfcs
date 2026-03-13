> 本文為 [RFC 2056](https://rust-lang.github.io/rfcs/2056-allow-trivial-where-clause-constraints.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `allow_trivial_constraints`
- Start Date: 2017-07-05
- RFC PR: [rust-lang/rfcs#2056](https://github.com/rust-lang/rfcs/pull/2056)
- Rust Issue: [rust-lang/rust#48214](https://github.com/rust-lang/rust/issues/48214)

## 概述
[summary]: #summary

允許在 where 子句中出現必然成立或必然不成立的約束。這意味著 `impl Foo for Bar where i32: Iterator` 將變為合法，而該 impl 永遠無法被滿足。

## 動機
[motivation]: #motivation

乍看之下，加入一個必然成立或必然不成立的約束似乎毫無意義。然而，與許多類似情況一樣，允許這種寫法對巨集而言十分有用。例如，自訂 derive 可能希望在兩個 derive 同時使用時提供額外功能。另一個更具體的例子是 Diesel，它允許使用普通的 Rust 運算子來產生對應的 SQL。由於一致性規則的限制，我們無法提供全面覆蓋的 impl，但我們希望當欄位的型別支援 `+` 運算子時，能自動為其實作 `std::ops::Add`。產生的 impl 看起來會像這樣：

```rust
impl<T> std::ops::Add<T> for my_column
where
    my_column::SqlType: diesel::types::ops::Add,
    T: AsExpression<<my_column::SqlType as diesel::types::ops::Add>::Rhs>,
{
    // ...
}
```

在一般情況下，沒有人會手寫這個 impl，因為我們始終清楚 `my_column::SqlType` 的型別。然而，在巨集的使用情境下，我們在產生程式碼時不一定能輕易判斷該約束是否成立。

## 詳細設計
[design]: #detailed-design

具體實作這項功能意味著移除 [`E0193`]。有趣的是，自 Rust 1.7 起，該錯誤實際上從未出現過。目前的行為是：`impl Foo for Bar where i32: Copy` 這類約束（即約束必然成立的情況）可以正常編譯；而 `impl Foo for Bar where i32: Iterator` 則會因 `i32` 未實作 `Iterator` 而編譯失敗。原本明確禁止此情況的錯誤訊息似乎從未實際出現。

實作此功能時顯而易見的複雜之處在於，它也會允許無意義的投影出現在 where 子句中。例如，當 `i32: IntoIterator` 出現在 where 子句時，我們也需要允許 `i32::Item: SomeTrait` 出現在同一子句中，甚至允許 `for _ in 1` 出現在項目主體中，並讓這一切都能成功編譯。

由於被此錯誤捕捉到的程式碼在巨集以外的情況通常毫無意義，讓該錯誤以 lint 的形式繼續存在會很有價值。將新增名為 `trivial_constraints` 的 lint，對應 E0193 在 1.7 版之前的語意，預設設為警告等級。

[`E0193`]: https://doc.rust-lang.org/error-index.html#E0193

## 如何教導此概念
[how-we-teach-this]: #how-we-teach-this

此功能不需要特別說明。了解 where 子句的基本規則後，人們自然會預期這種寫法可以運作。

## 缺點
[drawbacks]: #drawbacks

- 對編譯器的修改可能會大幅增加複雜度

## 替代方案
[alternatives]: #alternatives

不適用

## 未解決的問題
[unresolved]: #unresolved-questions

lint 預設應為錯誤等級而非警告等級嗎？
