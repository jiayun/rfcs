> 本文為 [RFC 0060](https://rust-lang.github.io/rfcs/0060-rename-strbuf.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-04-30
- RFC PR：[rust-lang/rfcs#60](https://github.com/rust-lang/rfcs/pull/60)
- Rust Issue：[rust-lang/rust#14312](https://github.com/rust-lang/rust/issues/14312)

## 摘要

`StrBuf` 應重新命名為 `String`。

## 動機

由於 `StrBuf` 極為常用，採用一個更傳統的名稱會更有利。

## 缺點

`StrBuf` 可能是更好的名稱，因為它與 Java 的 `StringBuilder` 或 C# 的 `StringBuffer` 相呼應。此外，`String` 也可能因為與 `&str` 過於相似而造成混淆。

## 詳細設計

將 `StrBuf` 重新命名為 `String`。

## 替代方案

若不採取此變更，`StrBuf` 將維持原名 `StrBuf`。

## 未解決的問題

無。
