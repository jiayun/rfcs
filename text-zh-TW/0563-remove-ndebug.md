> 本文為 [RFC 0563](https://rust-lang.github.io/rfcs/0563-remove-ndebug.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-08
- RFC PR: [rust-lang/rfcs#563](https://github.com/rust-lang/rfcs/pull/563)
- Rust Issue: [rust-lang/rust#22492](https://github.com/rust-lang/rust/issues/22492)

## 摘要

移除對 `ndebug` 組態變數的官方支援，以更適當的、由編譯器提供的 `debug_assertions` 組態變數取代其目前的用途。

## 動機

使用 'ndebug' 來表示 release 版本是從 C/C++ 遺留下來的奇怪慣例。它很少被使用，也容易被遺忘。由於它的使用方式與傳遞給 `cfg` 旗標的任何其他值相同，因此它不會與 `-g` 或 `-O` 等其他旗標互動。

`ndebug` 目前唯一的使用者是 `debug_assert!` 巨集的實作。在撰寫本文時，整數溢位檢查也將由這個變數控制。由於最佳化設定不會影響 `ndebug`，這意味著使用者預期會被最佳化的程式碼仍然會包含溢位檢查邏輯。同樣地，`debug_assert!` 的呼叫也不會被移除，這與直覺預期相反。啟用最佳化應被視為使用者要求讓程式碼更快的請求，移除 `debug_assert!` 和其他檢查似乎是自然的結果。

## 詳細設計

`debug_assertions` 組態變數作為 `ndebug` 變數的替代品，將由編譯器根據 `opt-level` 程式碼生成旗標的值來提供，包括從 `-O` 隱含的值。任何高於 0 的值都會停用該變數。

另一個程式碼生成旗標 `debug-assertions` 將覆寫此設定，根據傳遞給它的值強制啟用或停用。

## 缺點

技術上這是向後不相容的變更。然而，rust 原始碼樹中 `ndebug` 變數的唯一用途是在 `debug_assert!` 的實作中，因此外部程式碼不太可能正在使用它。

## 替代方案

除了不同的名稱和預設值之外，沒有真正的替代方案。

## 未解決的問題

從 RFC 討論中仍有一些未解決的細節：

* brson
  [寫道](https://github.com/rust-lang/rfcs/pull/563#issuecomment-72549694)，
  "I have a minor concern that `-C debug-assertions` might not be the
  right place for this command line flag - it doesn't really affect
  code generation, at least in the current codebase (also `--cfg
  debug_assertions` has the same effect).".
* huonw
  [寫道](https://github.com/rust-lang/rfcs/pull/563#issuecomment-72550619)，
  "It seems like the flag could be more than just a boolean, but
  rather take a list of what to enable to allow fine-grained control,
  e.g. none, overflow-checks, debug_cfg,overflow-checks, all. (Where
  -C debug-assertions=debug_cfg acts like --cfg debug.)".
* huonw
  [寫道](https://github.com/rust-lang/rfcs/pull/563#issuecomment-74762795)，
  "if we want this to apply to more than just debug_assert do we want
  to use a name other than -C debug-assertions?".
