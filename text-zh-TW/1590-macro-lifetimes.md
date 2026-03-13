> 本文為 [RFC 1590](https://rust-lang.github.io/rfcs/1590-macro-lifetimes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：允許將 `lifetime` 指定符傳遞給巨集
- 開始日期：2016-04-22
- RFC PR：[rust-lang/rfcs#1590](https://github.com/rust-lang/rfcs/pull/1590)
- Rust Issue：[rust-lang/rust#34303](https://github.com/rust-lang/rust/issues/34303)

## 摘要
[summary]: #summary

為 `macro_rules!` 模式新增一個 `lifetime` 指定符，用來匹配任何有效的生命週期。

## 動機
[motivation]: #motivation

如果無法傳遞生命週期，某些類別的巨集就完全無法實現。具體來說，任何想要在巨集內部實作 trait 的情況，最終都需要處理生命週期。此外，任何需要以比 `ty` 更細緻的方式處理型別的巨集，也經常需要生命週期。

由於生命週期是單一 token，匹配生命週期的唯一方式是將其捕獲為 `tt`。像 `'$lifetime:ident` 這樣的寫法會導致編譯失敗。這帶來了極大的限制，因為輸入的清理變得困難，而且 `tt` 在序列中極難使用，除非搭配不自然的分隔符。

## 詳細設計
[design]: #detailed-design

本 RFC 提議將 `lifetime` 作為 `macro_rules!` 的額外指定符（替代方案：`life` 或 `lt`）。由於它是單一 token，因此可以接在任何其他指定符之後。因為生命週期的行為非常類似於識別符，且幾乎可以出現在同樣多的位置，所以處理方式幾乎完全相同。

初步實作可以在以下連結找到：
https://github.com/rust-lang/rust/pull/33135

## 缺點
[drawbacks]: #drawbacks

無

## 替代方案
[alternatives]: #alternatives

一個更通用的指定符，例如「型別參數列表」，大致對應到 `ast::Generics`，可以涵蓋大多數個別匹配生命週期所能處理的情況。

## 未解決的問題
[unresolved]: #unresolved-questions

無
