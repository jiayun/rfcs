> 本文為 [RFC 0164](https://rust-lang.github.io/rfcs/0164-feature-gate-slice-pats.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-07-14
- RFC PR #：[rust-lang/rfcs#164](https://github.com/rust-lang/rfcs/pull/164)
- Rust Issue #：[rust-lang/rust#16951](https://github.com/rust-lang/rust/issues/16951)

## 摘要

Rust 對 slice 模式配對的支援是逐步且漸進地成長的，缺乏充分的整體審視。我們擔心 Rust 在這方面做得太多，而其複雜度並不值得。本 RFC 提議將 head 和 middle 位置的多元素 slice 配對（`[xs.., 0, 0]` 和 `[0, xs.., 0]`）加入 feature gate。

## 動機

有一些一般性的理由以及一個具體的理由：首先，Rust 的 match 機制實作以複雜著稱，且不太受人喜愛。移除功能被視為降低複雜度的有效方式。其次，slice 配對尤其難以實作，同時它的用途也僅屬中等（集合類型有很多種——slice 只是剛好內建在語言中）。最後，由於 slice pattern 的複雜性，窮盡性檢查（exhaustiveness check）目前是不正確的；目前尚不確定是否能正確實作，也不確定是否值得為此投入心力。

## 詳細設計

將新增 `advanced_slice_patterns` feature gate。當編譯器遇到 head 或 middle 位置的 slice pattern 配對時，將根據目前的設定發出警告或錯誤。

## 缺點

這會移除兩個部分人喜愛的功能。

## 替代方案

修正窮盡性檢查將可以讓這些功能保留下來。

## 未解決的問題

無
