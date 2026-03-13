> 本文為 [RFC 2832](https://rust-lang.github.io/rfcs/2832-core-net-types.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `core_net_types`
- Start Date: 2019-12-06
- RFC PR: [rust-lang/rfcs#2832](https://github.com/rust-lang/rfcs/pull/2832)
- Rust Issue: [rust-lang/rust#108443](https://github.com/rust-lang/rust/issues/108443)

## 摘要
[summary]: #summary

將 `IpAddr`、`Ipv4Addr`、`Ipv6Addr`、`SocketAddr`、`SocketAddrV4`、
`SocketAddrV6`、`Ipv6MulticastScope` 和 `AddrParseError` 等型別移入 `core::net` 模組，
使其可在 `no_std` 環境中使用。

## 動機
[motivation]: #motivation

本提案的動機是為 `no_std` 和 `std` 目標平台提供共通型別，進而降低以 IP 位址為基礎的函式庫開發門檻。嵌入式 IoT 開發是其中一個將受益的領域。IP 位址可跨所有平台移植，且沒有外部依賴，這符合 core 函式庫的定義。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

`core::net::IpAddr`、`core::net::Ipv4Addr`、`core::net::Ipv6Addr`、
`core::net::SocketAddr`、`core::net::SocketAddrV4`、`core::net::SocketAddrV6`、
`core::net::Ipv6MulticastScope` 和 `core::net::AddrParseError` 等型別
可在 `no_std` 環境中使用。

函式庫開發者應使用 `core::net` 來實作抽象化，以便其同樣能在 `no_std` 環境中運作。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

自 https://github.com/rust-lang/rust/pull/78802 合併後，IP 和 socket 位址型別已改以理想的 Rust 記憶體佈局實作，不再包裝對應的 `libc` 表示方式。

這些型別的格式化輸出也分別在
https://github.com/rust-lang/rust/pull/100625 和
https://github.com/rust-lang/rust/pull/100640 中調整，以移除對 `std::io::Write` 的依賴。

這意味著這些型別現在已與平台無關，可以從 `std::net` 移入 `core::net`。

## 缺點
[drawbacks]: #drawbacks

將 `std::net` 中的型別移至 `core::net` 會使 core 函式庫變得較不*精簡*。

## 原理與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

- 消除了在 `no_std` 和 `std` 之間使用不同抽象化的需求。

- 或者，將這些型別移入 `core` 以外的其他函式庫，使其能在不依賴 `std` 的情況下使用，並在 `std` 中重新匯出。

## 前例
[prior-art]: #prior-art

此前在以下連結有過相關討論：

https://internals.rust-lang.org/t/std-ipv4addr-in-core/11247/15

[@Nemo157](https://github.com/Nemo157) 也有一個實驗性分支：

https://github.com/Nemo157/rust/tree/core-ip

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無。

## 未來可能性
[future-possibilities]: #future-possibilities

將 `ToSocketAddrs` trait 也移入 `core::net`。這取決於 `core::io::Result` 的實現。
