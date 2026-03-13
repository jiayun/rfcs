> 本文為 [RFC 1011](https://rust-lang.github.io/rfcs/1011-process.exit.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: exit
- Start Date: 2015-03-24
- RFC PR: [rust-lang/rfcs#1011](https://github.com/rust-lang/rfcs/pull/1011)
- Rust Issue: (leave this empty)

## 摘要

在 `std::process` 模組中新增一個函式，使程序能夠以指定的結束碼立即終止。

## 動機

目前在 Rust 中，若要以非零結束碼結束程式，在不觸發 panic 的情況下並沒有穩定的方法。現有的不穩定方式是透過 `exit_status` 功能特性搭配 `std::env::set_exit_status` 函式來達成。

這個函式尚未穩定化，原因在於它與系統 API 的設計有所差異（系統層面並沒有對應的等效機制），且對 Rust 程式而言它代表一種奇特的全域狀態。其中一個可能產生奇怪行為的例子是：若某個函式庫呼叫了 `env::set_exit_status`，程序並不保證一定會以該狀態碼結束（例如 Rust 從 C 程式中被呼叫的情況）。

本 RFC 的目的是在通往穩定化的路上，至少提供一種方法，讓程式能夠以任意結束碼終止程序。

## 詳細設計

以下函式將被新增至 `std::process` 模組：

```rust
/// Terminates the current process with the specified exit code.
///
/// This function will never return and will immediately terminate the current
/// process. The exit code is passed through to the underlying OS and will be
/// available for consumption by another process.
///
/// Note that because this function never returns, and that it terminates the
/// process, no destructors on the current stack or any other thread's stack
/// will be run. If a clean shutdown is needed it is recommended to only call
/// this function at a known point where there are no more destructors left
/// to run.
pub fn exit(code: i32) -> !;
```

在實作上，這將對應至 Unix 上的 [`exit` 函式][unix]，以及 Windows 上的 [`ExitProcess` 函式][win]。

[unix]: http://pubs.opengroup.org/onlinepubs/000095399/functions/exit.html
[win]: https://msdn.microsoft.com/en-us/library/windows/desktop/ms682658%28v=vs.85%29.aspx

此函式未被標記為 `unsafe`，儘管它存在洩漏已配置資源的風險（例如解構子可能不會被執行）。然而，在 Rust 中已可透過安全的方式製造記憶體洩漏（使用 `Rc` + `RefCell`），因此這個考量不足以成為將函式標記為 `unsafe` 的充分理由。

## 缺點

* 此 API 並未解決所有以非零結束碼退出的使用情境。有時候，直接從 `main` 函式回傳一個結束碼，會比呼叫標準函式庫中的另一個函式更為方便。

## 替代方案

* 其中一個替代方案是將 `set_exit_status` 以現有形式穩定化。該函式的語義將被明確記錄，以防止意外情況，但這仍難以避免所有潛在的意外。動機一節中已概述了不採用此路線的幾項原因。

* 可以修改二進位程式的 `main` 函式，要求其回傳 `i32` 值。這將大幅減少以現有形式穩定此函式的必要性，因為屆時可透過從 `main` 回傳非零值來以非零結束碼退出。然而，這是一個不向下相容的變更。

* 二進位程式的 `main` 函式可選擇性地定義為 `fn() -> i32` 而非僅 `fn()`。這將是一個向下相容的變更，但確實增加了一定的複雜度。部分人可能會覺得，在 Rust 中能夠以兩種不同的簽名定義 `main` 函式是件奇怪的事。此外，無論 main 函式是否能回傳結束碼，所提議的 `exit` 功能很可能仍是必要的。

## 未解決的問題

* 文件應在多大程度上暗示 `rt::at_exit` 處理函式會被執行？在實作層面，其執行是有保證的，但我們或許不希望這個保證永遠成立。
