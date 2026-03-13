> 本文為 [RFC 2420](https://rust-lang.github.io/rfcs/2420-unreserve-proc.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `unreserve_proc`
- Start Date: 2018-04-26
- RFC PR: [rust-lang/rfcs#2420](https://github.com/rust-lang/rfcs/pull/2420)
- Rust Issue: N/A. Already implemented.

## 摘要
[summary]: #summary

關鍵字 `proc` 解除保留。

## 動機
[motivation]: #motivation

目前語言中並未將 `proc` 作為關鍵字使用於任何功能。目前 `proc` 是一個保留關鍵字，留作未來使用。然而，我們並沒有打算在未來將此關鍵字用於任何用途，因此我們希望解除其保留狀態，讓 Rustacean 能夠將其作為識別字使用。

就 `proc` 這個特定情況而言，它是一個在許多場合都很實用的識別字。特別是在處理程序（process）、作業系統內部機制與核心開發時尤為有用。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

請參閱 [reference-level-explanation]。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

[list of reserved keywords]: https://doc.rust-lang.org/book/second-edition/appendix-01-keywords.html#keywords-currently-in-use

關鍵字 `proc` 將從[保留關鍵字列表][list of reserved keywords]中移除，不再被保留。此變更立即生效，並適用於 2015 版次（edition 2015）。

## 缺點
[drawbacks]: #drawbacks

唯一的缺點是，如果日後我們發現此決定有誤，在未進行新版次保留的情況下，將無法再把 `proc` 作為關鍵字使用。

[arrow]: https://downloads.haskell.org/~ghc/7.8.1/docs/html/users_guide/arrow-notation.html

關鍵字 `proc` 有可能用於類似 Haskell 中的 [`Arrow` 記法][arrow]。然而，`proc` 記法在 Haskell 中鮮少使用，因為 `Arrow` 並未被廣泛理解；若連最具學術傾向的社群之一都難以理解這個概念，那它對 Rust 來說更是不合適——Rust 的社群混合了習慣函數式程式設計、系統程式設計以及動態型別語言的使用者。此外，`Arrow` 很可能需要高階型別（HKT），而這是我們可能不會實作的功能。

## 理由與替代方案
[alternatives]: #alternatives

只有一個替代方案：什麼都不做。

在過去，`proc` 曾是 `move |..| { .. }` 閉包所使用的關鍵字，但現在 `proc` 已不再用於任何用途。

若不解除此關鍵字的保留，該詞彙將無法作為識別字使用。

## 先前藝術
[prior-art]: #prior-art

不適用。

## 未解決的問題
[unresolved]: #unresolved-questions

無。
