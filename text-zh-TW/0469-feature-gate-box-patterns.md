> 本文為 [RFC 0469](https://rust-lang.github.io/rfcs/0469-feature-gate-box-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-11-17
- RFC PR：[rust-lang/rfcs#469](https://github.com/rust-lang/rfcs/pull/469)
- Rust Issue：[rust-lang/rust#21931](https://github.com/rust-lang/rust/issues/21931)

## 摘要

將 `box` 模式移至 feature gate 之後。

## 動機

最近一個 RFC（https://github.com/rust-lang/rfcs/pull/462）提議將 `box` 模式重新命名為 `deref`。隨後的討論表明，雖然語言社群可能贊成某種形式的重新命名，但對於任何具體的提案——包括原始提案或討論中出現的任何提案——都沒有顯著的共識。

本 RFC 提議將 `box` 模式移至 feature gate 之後，以推遲該討論和決定，直到 `box` 模式應如何與 `Box` 以外的型別互動變得更加明確時再議。

此外，未來 `box` 模式預計將透過使其能夠解構任何實作了 `Deref` 系列 trait 的型別來變得更加通用。由於這樣的泛化可能會因為與型別推導或其他語言特性的交互作用，導致某些目前有效的程式被拒絕，因此在那之前讓這個特定功能保持在 feature gate 之後是理想的做法。

## 詳細設計

將定義一個 `box_patterns` feature gate，所有使用 `box` 模式的地方都需要啟用該 gate。

## 缺點

某些目前有效的 Rust 程式將需要額外啟用一個 feature gate。

## 替代方案

在 1.0 之前推進 https://github.com/rust-lang/rfcs/pull/462，並在沒有 feature gate 的情況下穩定化 `box` 模式。

維持 `box` 模式現狀，不將其放在 feature gate 之後。

## 未解決的問題

無。
