> 本文為 [RFC 0909](https://rust-lang.github.io/rfcs/0909-move-thread-local-to-std-thread.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2015-02-25
- RFC PR: [rust-lang/rfcs#909](https://github.com/rust-lang/rfcs/pull/909)
- Rust Issue: [rust-lang/rust#23547](https://github.com/rust-lang/rust/issues/23547)

## 摘要

將 `std::thread_local` 的內容移入 `std::thread`。從標準函式庫中完全移除 `std::thread_local`。

## 動機

執行緒區域變數與執行緒直接相關。合併這些模組可以減少頂層模組的數量、整合相關概念，並使文件瀏覽更加容易。這也有可能稍微減少 `use` 陳述式的數量。

## 詳細設計

`std::thread_local` 模組的內容將會被移入 `std::thread::local`。`Key` 會被重新命名為 `LocalKey`，而 `scoped` 也會被展平，提供 `ScopedKey` 等。如此一來，所有與執行緒相關的程式碼都整合在同一個模組中。

這也允許以如下方式使用：

```rust
use std::thread::{LocalKey, Thread};
```

## 缺點

目前已接近 1.0 版本的發布週期尾聲。這基本上是一個 bikeshedding 等級的變更。在此時進行修改、並維持 `std` 中兩個頂層模組的做法，可能不值得。此外，有些使用者可能偏好擁有更多頂層模組。

## 替代方案

一個替代方案（如同本 RFC 最初所提議的）是將 `thread_local` 作為子模組引入，而非展平。最終決定不採用此方案，是為了保持層級結構的扁平化，也因為 `thread_local` 模組的內容相當精簡。

## 未解決的問題

將內容移入 `std::thread` 的具體策略。
