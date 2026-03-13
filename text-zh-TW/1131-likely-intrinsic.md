> 本文為 [RFC 1131](https://rust-lang.github.io/rfcs/1131-likely-intrinsic.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: expect_intrinsic
- Start Date: 2015-05-20
- RFC PR: [rust-lang/rfcs#1131](https://github.com/rust-lang/rfcs/pull/1131)
- Rust Issue: [rust-lang/rust#26179](https://github.com/rust-lang/rust/issues/26179)

## 摘要

提供一對 intrinsic 函式，用於提示分支被採用的可能性。

## 動機

分支預測對某些程式碼的執行時間有顯著影響，尤其是可能執行數百萬次的緊密內層迴圈。雖然一般來說程式設計師無法有效地向編譯器提供提示，但在某些情況下，某個分支被採用的可能性是可以預知的。

例如：在任意精度算術中，運算通常以等於 `2^word_size` 的基數進行。最基本的除法演算法「Schoolbook Division」有一個步驟，在隨機輸入的情況下，只會在 `2/B`（其中 `B` 是數字所使用的基數）的情況下被執行。在 32 位元處理器上，大約是二十億分之一的機率；對於 64 位元，則是一千八百京（quintillion）分之一的機率。

## 詳細設計

實作一對 intrinsic `likely` 和 `unlikely`，兩者的簽名皆為 `fn(bool) -> bool`，用於提示所傳入的值為 true 或 false 的機率。具體來說，`likely` 提示編譯器所傳入的值很可能為 true，而 `unlikely` 則提示該值很可能為 false。兩個函式都只是回傳所傳入的值。

這個設計的主要原因是它反映了此功能在許多 C 和 C++ 專案中的常見用法，其中大多數在 gcc 的 `__builtin_expect` intrinsic 上定義了簡單的 `LIKELY` 和 `UNLIKELY` 巨集。它也提供了最大的彈性，允許對任何條件的分支進行提示，即使產生分支判斷值的過程很複雜。關於為何不直接暴露等同於 `__builtin_expect` 的介面，請參閱替代方案章節。

使用這些 intrinsic 不會產生可觀察到的行為變化。將這些 intrinsic 簡單地實作為恆等函式是完全合理的。雖然預期這些 intrinsic 會向最佳化器提供資訊，但不保證該資訊會改變最佳化器所做的決策。

## 缺點

這些 intrinsic 無法用於提示 `match` 表達式中的分支。然而，考慮到提示需要是 variant，簡單的 intrinsic 並不足以達成此目的。

## 替代方案

暴露一個 `expect` intrinsic。這是 gcc/clang 透過 `__builtin_expect` 所採用的做法。然而，這有一個限制：第二個引數必須是常數值，這個要求在 Rust 程式碼中不容易表達。將其拆分為 `likely` 和 `unlikely` intrinsic 反映了我們在類似限制上所使用的策略，例如 atomic intrinsic 的 ordering 約束。

## 未解決的問題

無。
