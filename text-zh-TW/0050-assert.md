> 本文為 [RFC 0050](https://rust-lang.github.io/rfcs/0050-assert.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-04-18
- RFC PR：[rust-lang/rfcs#50](https://github.com/rust-lang/rfcs/pull/50)
- Rust Issue：[rust-lang/rust#13789](https://github.com/rust-lang/rust/issues/13789)

## 摘要

Assert 在 release 建置中代價過高，且會影響 inlining。必須有方法能將其關閉。我提議使用 `debug_assert!` 和 `assert!` 巨集。在測試案例中，應使用 `assert!`。

## 動機

Assert 在 release 建置中代價過高。

## 詳細設計

應提供兩個巨集：`debug_assert!(EXPR)` 和 `assert!(EXPR)`。在 debug 建置中（未使用 `--cfg ndebug`），`debug_assert!()` 與 `assert!()` 相同。在 release 建置中（使用 `--cfg ndebug`），`debug_assert!()` 會被編譯為空操作。`assert!()` 的定義為 `if (!EXPR) { fail!("assertion failed ({}, {}): {}", file!(), line!(), stringify!(expr) }`

## 替代方案

曾考慮過的其他設計是在測試案例中使用 `debug_assert!` 而不提供 `assert!`，但這在分離編譯的情況下無法運作。

若不這樣做的影響是 `assert!` 將會代價過高，促使人們撰寫自己的本地 `debug_assert!` 巨集，重複了應由標準函式庫提供的功能。

## 未解決的問題

無。
