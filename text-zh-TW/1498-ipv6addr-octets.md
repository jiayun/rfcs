> 本文為 [RFC 1498](https://rust-lang.github.io/rfcs/1498-ipv6addr-octets.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `ipaddr_octet_arrays`
- Start Date: 2016-02-12
- RFC PR: [rust-lang/rfcs#1498](https://github.com/rust-lang/rfcs/pull/1498)
- Rust Issue: [rust-lang/rust#32313](https://github.com/rust-lang/rust/issues/32313)

## 摘要
[summary]: #summary

為 `std::net::Ipv6Addr` 和 `std::net::Ipv4Addr` 新增以位元組陣列為導向的建構函式與轉換函式。

## 動機
[motivation]: #motivation

目前，`std::net::Ipv6Addr` 的介面是以 16 位元的「段（segment）」為導向。建構函式接受八個 16 位元整數作為參數，而唯一的取值函式 `segments` 則回傳一個由八個 16 位元整數組成的陣列。在進行底層網路程式設計時，這種介面並不自然，因為 IPv6 位址通常被視為 16 個位元組（octet）的序列。舉例來說，建構和解析 IPv6 封包時，需要進行位元運算，並仔細注意位元組順序，才能在 16 個位元組的線上格式與 `std::net::Ipv6Addr` 所使用的八段格式之間進行轉換。

## 詳細設計
[design]: #detailed-design

以下方法將新增至 `impl std::net::Ipv6Addr`：

```
pub fn octets(&self) -> [u8; 16] {
	self.inner.s6_addr
}
```

以下 `From` trait 將被實作：

```
impl From<[u8; 16]> for Ipv6Addr {
	fn from(octets: [u8; 16]) -> Ipv6Addr {
		let mut addr: c::in6_addr = unsafe { std::mem::zeroed() };
		addr.s6_addr = octets;
		Ipv6Addr { inner: addr }
	}
}
```

為了保持一致性，以下 `From` trait 將為 `Ipv4Addr` 實作：

```
impl From<[u8; 4]> for Ipv4Addr {
	fn from(octets: [u8; 4]) -> Ipv4Addr {
		Ipv4Addr::new(octets[0], octets[1], octets[2], octets[3])
	}
}
```

注意：`Ipv4Addr` 已有 `octets` 方法，可回傳 `[u8; 4]`。

## 缺點
[drawbacks]: #drawbacks

此提案會在 API 中新增額外的函式，增加認知負擔與維護成本。話雖如此，這些函式在概念上非常簡單，實作也很簡短。

## 替代方案
[alternatives]: #alternatives

不做任何變更。缺點是開發者將需要訴諸位元運算，而這既麻煩又容易出錯（尤其在位元組順序方面），才能在 `Ipv6Addr` 與 IPv6 位址的線上表示格式之間進行轉換。或者他們會使用自己的 `Ipv6Addr` 替代實作，導致生態系統碎片化。

## 待解問題
[unresolved]: #unresolved-questions
