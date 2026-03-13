> 本文為 [RFC 0342](https://rust-lang.github.io/rfcs/0342-keywords.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-10-07
- RFC PR：[rust-lang/rfcs#342](https://github.com/rust-lang/rfcs/pull/342)
- Rust Issue：[rust-lang/rust#17862](https://github.com/rust-lang/rust/issues/17862)

## 摘要

保留 `abstract`、`final` 和 `override` 作為可能的關鍵字。

## 動機

我們打算為 Rust 加入某種機制以支援更高效的繼承（參見 RFC PR #245 和 #250，以及 discuss 上的這個[討論串](http://discuss.rust-lang.org/t/summary-of-efficient-inheritance-rfcs/494/43)）。雖然我們尚未決定具體做法，但我們確定會這麼做。任何實作都很可能會使用 `virtual`（已被使用，將繼續保留）、`abstract`、`final` 和 `override` 等關鍵字，因此現在先保留這些關鍵字是合理的，以使最終的實作盡可能向後相容。

## 詳細設計

將 `abstract`、`final` 和 `override` 設為保留關鍵字。

## 缺點

從 Rust 程式設計師可用的詞彙中再多拿走了幾個字。

## 替代方案

不這麼做，等到有實作時再處理。這可能意味著需要提升語言版本。

## 未解決的問題

不適用
