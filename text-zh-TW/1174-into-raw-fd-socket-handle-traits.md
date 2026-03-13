> 本文為 [RFC 1174](https://rust-lang.github.io/rfcs/1174-into-raw-fd-socket-handle-traits.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: into-raw-fd-socket-handle-traits
- Start Date: 2015-06-24
- RFC PR: [rust-lang/rfcs#1174](https://github.com/rust-lang/rfcs/pull/1174)
- Rust Issue: [rust-lang/rust#27062](https://github.com/rust-lang/rust/issues/27062)

## 摘要

引入並實作 `IntoRaw{Fd, Socket, Handle}` trait，以補充標準函式庫中已有的 `AsRaw{Fd, Socket, Handle}` trait。

## 動機

`FromRaw{Fd, Socket, Handle}` trait 會取得所提供控制代碼（handle）的所有權，然而 `AsRaw{Fd, Socket, Handle}` trait 不會放棄所有權。因此，要從一個控制代碼包裝器轉換為另一個（例如將一個已開啟的 `fs::File` 轉換為 `process::Stdio`），呼叫者必須手動 `dup` 控制代碼，或是對包裝器使用 `mem::forget`，這不符合人體工學且容易出錯。

`IntoRaw{Fd, Socket, Handle}` 這樣的 trait 將允許輕鬆轉移作業系統控制代碼的所有權，也讓包裝器能夠依需求執行任何清理／設定工作。

## 詳細設計

`IntoRaw{Fd, Socket, Handle}` trait 的行為與對應的 `AsRaw{Fd, Socket, Handle}` 完全相同，差別在於它們會在轉移控制代碼的所有權之前消耗（consume）該包裝器。

請注意，這些 trait **不應**對 `T: AsRaw{Fd, Socket, Handle}` 提供全面實作（blanket implementation）：這些 trait 應該採用選擇性加入（opt-in）的方式，讓實作者自行決定透過 `mem::forget` 洩漏是否可以接受，或是否需要採取其他行動。

```rust
// Unix
pub trait IntoRawFd {
    fn into_raw_fd(self) -> RawFd;
}

// Windows
pub trait IntoRawSocket {
    fn into_raw_socket(self) -> RawSocket;
}

// Windows
pub trait IntoRawHandle {
    fn into_raw_handle(self) -> RawHandle;
}
```

## 缺點

這會新增三個需要維護的 trait 和方法。

## 替代方案

我們可以不定義三個新的 trait，而是對不同的作業系統控制代碼使用 `std::convert::Into<T>` trait。然而，這種方式無法在方法之間呈現對偶關係，例如 `as_raw_fd()`/`into_raw_fd()`，而是變成 `as_raw_fd()`/`into()`。

另一種可能性是同時定義新提出的 trait 以及作業系統控制代碼上的 `Into<T>` trait，讓呼叫者自行選擇偏好的方式。

## 未解決的問題

目前沒有。
