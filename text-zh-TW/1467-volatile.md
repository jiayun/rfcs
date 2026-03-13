> 本文為 [RFC 1467](https://rust-lang.github.io/rfcs/1467-volatile.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: volatile
- Start Date: 2016-01-18
- RFC PR: [rust-lang/rfcs#1467](https://github.com/rust-lang/rfcs/pull/1467)
- Rust Issue: [rust-lang/rust#31756](https://github.com/rust-lang/rust/issues/31756)

## 摘要
[summary]: #summary

將 `volatile_load` 和 `volatile_store` intrinsic 穩定化為 `ptr::read_volatile` 和 `ptr::write_volatile`。

## 動機
[motivation]: #motivation

這對於在穩定版程式碼中允許對 memory-mapped I/O 進行 volatile 存取是必要的。目前這只能透過不穩定的 intrinsic 來實現，或者濫用 atomic 型別上 `load` 和 `store` 函式的一個 bug，該 bug 賦予了它們 volatile 語意（[rust-lang/rust#30962](https://github.com/rust-lang/rust/pull/30962)）。

## 詳細設計
[design]: #detailed-design

`ptr::read_volatile` 和 `ptr::write_volatile` 的運作方式將分別與 `ptr::read` 和 `ptr::write` 相同，但記憶體存取將使用 volatile 語意。volatile 存取的語意已由 C 標準和 LLVM 做了相當完善的定義。在文件中我們可以參考 http://llvm.org/docs/LangRef.html#volatile-memory-accesses。

## 缺點
[drawbacks]: #drawbacks

無。

## 替代方案
[alternatives]: #alternatives

我們也可以將 `volatile_set_memory`、`volatile_copy_memory` 和 `volatile_copy_nonoverlapping_memory` intrinsic 穩定化為 `ptr::write_bytes_volatile`、`ptr::copy_volatile` 和 `ptr::copy_nonoverlapping_volatile`，但這些並不如前者廣泛使用，且在 C 中也不可用。

## 未解決的問題
[unresolved]: #unresolved-questions

無。
