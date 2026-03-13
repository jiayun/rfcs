> 本文為 [RFC 1461](https://rust-lang.github.io/rfcs/1461-net2-mutators.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `net2_mutators`
- Start Date: 2016-01-12
- RFC PR: [rust-lang/rfcs#1461](https://github.com/rust-lang/rfcs/pull/1461)
- Rust Issue: [rust-lang/rust#31766](https://github.com/rust-lang/rust/issues/31766)

## 摘要
[summary]: #summary

[RFC 1158](https://github.com/rust-lang/rfcs/pull/1158) 提議為 `TcpStream`、`TcpListener` 和 `UdpSocket` 型別新增更多功能，但遭到拒絕，以便讓這些 API 能在 [net2 crate](https://crates.io/crates/net2/) 這個外部套件中逐步建立。本 RFC 提議將 net2 API 的部分內容納入標準函式庫。

## 動機
[motivation]: #motivation

標準函式庫對標準網路型別的封裝所提供的功能相當有限，有一大批已獲良好支援的標準功能目前尚未在 `std::net` 中實作，但已在 net2 中存在了相當一段時間。

所有待新增的方法都直接對應到等效的系統呼叫。

本提案並不涵蓋 net2 的全部 API。特別是，本 RFC 不打算觸及建構器（builder）型別。

## 詳細設計
[design]: #detailed-design

以下方法將被新增：

```rust
impl TcpStream {
    fn set_nodelay(&self, nodelay: bool) -> io::Result<()>;
    fn nodelay(&self) -> io::Result<bool>;

    fn set_ttl(&self, ttl: u32) -> io::Result<()>;
    fn ttl(&self) -> io::Result<u32>;

    fn set_only_v6(&self, only_v6: bool) -> io::Result<()>;
    fn only_v6(&self) -> io::Result<bool>;

    fn take_error(&self) -> io::Result<Option<io::Error>>;

    fn set_nonblocking(&self, nonblocking: bool) -> io::Result<()>;
}

impl TcpListener {
    fn set_ttl(&self, ttl: u32) -> io::Result<()>;
    fn ttl(&self) -> io::Result<u32>;

    fn set_only_v6(&self, only_v6: bool) -> io::Result<()>;
    fn only_v6(&self) -> io::Result<bool>;

    fn take_error(&self) -> io::Result<Option<io::Error>>;

    fn set_nonblocking(&self, nonblocking: bool) -> io::Result<()>;
}

impl UdpSocket {
    fn set_broadcast(&self, broadcast: bool) -> io::Result<()>;
    fn broadcast(&self) -> io::Result<bool>;

    fn set_multicast_loop_v4(&self, multicast_loop_v4: bool) -> io::Result<()>;
    fn multicast_loop_v4(&self) -> io::Result<bool>;

    fn set_multicast_ttl_v4(&self, multicast_ttl_v4: u32) -> io::Result<()>;
    fn multicast_ttl_v4(&self) -> io::Result<u32>;

    fn set_multicast_loop_v6(&self, multicast_loop_v6: bool) -> io::Result<()>;
    fn multicast_loop_v6(&self) -> io::Result<bool>;

    fn set_ttl(&self, ttl: u32) -> io::Result<()>;
    fn ttl(&self) -> io::Result<u32>;

    fn set_only_v6(&self, only_v6: bool) -> io::Result<()>;
    fn only_v6(&self) -> io::Result<bool>;

    fn join_multicast_v4(&self, multiaddr: &Ipv4Addr, interface: &Ipv4Addr) -> io::Result<()>;
    fn join_multicast_v6(&self, multiaddr: &Ipv6Addr, interface: u32) -> io::Result<()>;

    fn leave_multicast_v4(&self, multiaddr: &Ipv4Addr, interface: &Ipv4Addr) -> io::Result<()>;
    fn leave_multicast_v6(&self, multiaddr: &Ipv6Addr, interface: u32) -> io::Result<()>;

    fn connect<A: ToSocketAddrs>(&self, addr: A) -> Result<()>;
    fn send(&self, buf: &[u8]) -> Result<usize>;
    fn recv(&self, buf: &mut [u8]) -> Result<usize>;

    fn take_error(&self) -> io::Result<Option<io::Error>>;

    fn set_nonblocking(&self, nonblocking: bool) -> io::Result<()>;
}
```

傳統的做法是將這些方法以不穩定（unstable）的固有方法（inherent methods）形式加入。然而，由於固有方法的優先順序高於特徵（trait）方法，這將導致所有使用 net2 擴充特徵的程式碼開始回報穩定性錯誤。因此，我們有兩個選擇：

1. 以*穩定的*固有方法形式新增此功能。其理由是，在孵化器（nursery）crate 中的時間可視為事實上的穩定化期間。
2. 透過*不穩定的*擴充特徵（extension traits）新增此功能。當我們決定穩定化時，將棄用該特徵並新增穩定的固有方法。擴充特徵使用起來稍微麻煩一些，但這將為我們提供一個正式的穩定化期間。

選項 2 似乎是更安全的做法，除非大家對這些 API 已感到足夠放心。

## 缺點
[drawbacks]: #drawbacks

這將相當顯著地增加這些 API 的表面積，而且大多數使用者永遠不會接觸到其中某些較為冷僻的功能。

## 替代方案
[alternatives]: #alternatives

我們可以將部分或全部此類功能留在 net2 中。

## 未解決的問題
[unresolved]: #unresolved-questions

穩定化路徑（詳見上文）。
