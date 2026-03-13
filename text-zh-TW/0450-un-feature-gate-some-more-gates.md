> 本文為 [RFC 0450](https://rust-lang.github.io/rfcs/0450-un-feature-gate-some-more-gates.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-12-02
- RFC PR：[450](https://github.com/rust-lang/rfcs/pull/450)
- Rust Issue：[19469](https://github.com/rust-lang/rust/issues/19469)

## 摘要

移除 `tuple_indexing`、`if_let` 和 `while_let` feature gate，並將它們加入語言中。

## 動機

### Tuple Indexing

此功能已證明對 tuple 和 struct variant 相當實用，並且允許移除標準函式庫中一些不必要的 tuple 存取 trait（TupleN）。

其實作也已證明相當穩固，與此功能相關的內部編譯器錯誤報告非常少。

### `if let` 和 `while let`

此功能隨著時間推移也已證明相當實用。許多專案目前正在使用這些 feature gate，這證明了它們的實用性。

此外，其實作也已證明相當穩固，與此功能相關的內部編譯器錯誤報告非常少。

## 詳細設計

* 移除 `if_let`、`while_let` 和 `tuple_indexing` feature gate。
* 將這些功能加入語言中（使用時不需要 feature gate）。
* 棄用 `std::tuple` 中的 `TupleN` trait。

## 缺點

在這個階段為語言新增功能總是有一定的風險。這些功能雖然已經歷了數週的驗證，但就語言的整體發展而言，驗證時間並不算長。這兩者都是向後相容的，也可以說這件事可以晚一些再做而不必急於現在。

整體而言，本 RFC 的主要缺點在於時程風險和「功能膨脹」的疑慮。然而，本 RFC 相當容易實作（降低了時程風險），且涉及的是兩個相當小的功能，它們的價值是毫無疑問的。

## 替代方案

* 與其在 1.0 之前取消 feature gate，這些功能可以在 1.0 之後才釋出（如果有的話）。屆時 `TupleN` trait 將需要在整個 1.0 發布週期中標記為棄用。

## 未解決的問題

目前沒有。
