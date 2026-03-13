> 本文為 [RFC 1014](https://rust-lang.github.io/rfcs/1014-stdout-existential-crisis.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `stdout_existential_crisis`
- Start Date: 2015-03-25
- RFC PR: [rust-lang/rfcs#1014](https://github.com/rust-lang/rfcs/pull/1014)
- Rust Issue: [rust-lang/rust#25977](https://github.com/rust-lang/rust/issues/25977)

## 摘要

目前呼叫 `println!` 時，若 `stdout` 不存在會導致 panic。將此行為改為忽略這個特定錯誤，並直接丟棄輸出。

## 動機

在 Linux 上，`stdout` 幾乎總是存在的，因此當開發者撰寫遊戲並關閉終端機時，仍然有一個可供寫入的 `stdout`。然而當程式碼移植到 Windows 上執行時，若主控台被停用，`stdout` 會突然不存在，導致 `println!` 發生 panic。這種行為差異對於嘗試移植到 Windows 的開發者來說相當令人困擾。

C 和 C++ 也有類似的先例。在 Linux 和 Windows 上，如果 `stdout` 被關閉或不存在，兩個平台在嘗試輸出到主控台時都不會產生錯誤。

## 詳細設計

當使用任何寫入 `stdout` 或 `stderr` 的便利巨集時，例如 `println!`、`print!`、`panic!` 和 `assert!`，將實作改為忽略 `stdout` 或 `stderr` 不存在的特定錯誤。所有其他錯誤的行為不受影響。這可以透過在原始 handle 不存在時，將 `stdout` 和 `stderr` 重新導向到 `std::io::sink` 來實作。

更新 `std::io::stdin`、`std::io::stdout` 和 `std::io::stderr` 方法如下：
* 若 `stdout` 或 `stderr` 不存在，回傳等同於 `std::io::sink` 的結果。
* 若 `stdin` 不存在，回傳等同於 `std::io::empty` 的結果。
* 對於 raw 版本，回傳一個 `Result`，若對應的 handle 不存在，則回傳 `Err`。

## 缺點

* 對使用者隱藏了一個我們可能想要揭露的錯誤，且可能導致開發者遺漏在執行緒中發生的 panic。
* 某些語言，例如 Ruby 和 Python，會在 stdout 不存在時拋出例外。

## 替代方案

* 讓 `println!`、`print!`、`panic!`、`assert!` 回傳使用者必須處理的錯誤。這將大幅失去這些巨集的便利性。
* 維持現狀，在 `stdout` 或 `stderr` 不存在時 panic。
* 對於 `std::io::stdin`、`std::io::stdout` 和 `std::io::stderr`，讓它們回傳 `Result`。這將會是一個破壞性的簽名變更，因此如果需要這樣做，應該在 1.0 之前立即進行。
  * 或者，讓這些方法回傳的物件在嘗試寫入／讀取時，若對應的 handle 不存在則產生錯誤。

## 未解決的問題

* 哪種方式更好？破壞 `std::io` 中那三個方法的簽名、靜默地重新導向到 `empty`/`sink`，還是在嘗試寫入／讀取 handle 時產生錯誤？
