> 本文為 [RFC 1047](https://rust-lang.github.io/rfcs/1047-socket-timeouts.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `socket_timeouts`
- Start Date: 2015-04-08
- RFC PR: [rust-lang/rfcs#1047](https://github.com/rust-lang/rfcs/pull/1047)
- Rust Issue: [rust-lang/rust#25619](https://github.com/rust-lang/rust/issues/25619)

## 摘要

為 `std::net` 的型別加入 sockopt 風格的逾時機制。

## 動機

目前，`std::net` 中各種 socket 型別的操作會無限期地阻塞（即直到連線關閉或資料傳輸完成為止）。然而在許多情境下，讓阻塞呼叫能夠逾時是相當重要的。

[現行 IO 系統的目標][io-reform] 是逐步提供跨平台、阻塞式的 IO API，尤其是那些能直接對應底層系統 API 的介面。Socket 在 Rust 所支援的各平台上均廣泛可用，且系統 API 幾乎完全一致，其中也包含透過 [sockopts][sockopt] 支援逾時機制。

因此，逾時機制對 `std::net` 來說既有充分的理由，也十分合適。

## 詳細設計

本提案是以與目前公開 `set_nodelay` 等功能相同的方式，*直接公開* [`setsockopt`][sockopt] 所提供的逾時功能：

```rust
impl TcpStream {
    pub fn set_read_timeout(&self, dur: Option<Duration>) -> io::Result<()> { ... }
    pub fn read_timeout(&self) -> io::Result<Option<Duration>>;

    pub fn set_write_timeout(&self, dur: Option<Duration>) -> io::Result<()> { ... }
    pub fn write_timeout(&self) -> io::Result<Option<Duration>>;
}

impl UdpSocket {
    pub fn set_read_timeout(&self, dur: Option<Duration>) -> io::Result<()> { ... }
    pub fn read_timeout(&self) -> io::Result<Option<Duration>>;

    pub fn set_write_timeout(&self, dur: Option<Duration>) -> io::Result<()> { ... }
    pub fn write_timeout(&self) -> io::Result<Option<Duration>>;
}
```

setter 方法接受以 `Duration` 表示的時間長度，`Duration` 目前[正在進行穩定化][duration-reform]。這些方法透過直接呼叫 `setsockopt` 來實作。`Option` 用來表示無逾時狀態（在設定與取得時皆適用）。因此，`Some(Duration::new(0, 0))` 是一個可能的參數；在此情況下，setter 方法將回傳種類為 `InvalidInput` 的 IO 錯誤。（其他處理方式請見替代方案一節。）

對應的 socket 選項為 `SO_RCVTIMEO` 與 `SO_SNDTIMEO`。

## 缺點

此設計的潛在缺點之一在於，逾時是透過直接修改 socket 狀態來設定的，這可能導致組合性問題。例如，一個 socket 可能被傳入另一個需要搭配逾時使用的函式，但設定逾時會覆蓋先前的值。這種缺乏可組合性的情況會導致防禦性程式設計，例如採用「被呼叫者儲存」的逾時重置模式。替代設計請見下方說明。

直接綁定可修改 API 的優點在於，我們能讓 `std::net` 型別與其底層系統型別保持緊密對應，同時也讓 Rust API 與系統 API 保持緊密對應。目前尚不清楚這種可組合性在實務上是否重要到足以讓我們偏離傳統 API。

## 替代方案

### 直接接受 `Duration`

使用 `Option<Duration>` 會引入一定程度的複雜性——它引發了 `Some(Duration::new(0, 0))` 的問題，而且設定逾時的語法也稍微繁瑣一些。

另一種做法是直接接受 `Duration`，並將零長度的 duration 解讀為「無逾時」（這在 C API 中有一定的傳統）。這樣會讓 API 稍微更貼近開發者的直覺，但較不符合 Rust 慣用風格，也更容易在未考慮此可能性的情況下意外傳入零值。

請注意，兩種 API 風格都需要對 duration 進行算術運算的程式碼提前檢查是否為零。

除了更符合 Rust 慣用語之外，主要提案在出錯時也能提供更明確的錯誤提示（例如，而不只是單純地未能逾時）。

### 與非阻塞支援合併

另一種可能性是提供單一方法，可在無限期阻塞、帶逾時阻塞以及非阻塞模式之間進行選擇：

```rust
enum BlockingMode {
    Nonblocking,
    Blocking,
    Timeout(Duration)
}
```

這個列舉清楚地表明，同時設定逾時並將 socket 設為非阻塞模式是沒有意義的。另一方面，這樣做將放棄 Rust 設定 API 與底層 socket 選項之間一對一的對應關係。

### 以包裝方式實現可組合性

另一種做法是以「逾時修飾器」來*包裝* socket 型別，由它負責設定與重置逾時：

```rust
struct WithTimeout<T> {
    timeout: Duration,
    inner: T
}

impl<T> WithTimeout<T> {
    /// Returns the wrapped object, resetting the timeout
    pub fn into_inner(self) -> T { ... }
}

impl TcpStream {
    /// Wraps the stream with a timeout
    pub fn with_timeout(self, timeout: Duration) -> WithTimeout<TcpStream> { ... }
}

impl<T: Read> Read for WithTimeout<T> { ... }
impl<T: Write> Write for WithTimeout<T> { ... }
```

[先前的一份 RFC][deadlines] 對此有更詳盡的說明。

不幸的是，這種「包裝」API 本身也有問題。它會造成不便的型別不相容性，因為無法在預期「一般」socket 的地方儲存帶逾時包裝的 socket。想對逾時保持「多型」也很困難。

最終，目前尚不清楚型別區分所帶來的額外複雜性，是否值得換取理論上更好的可組合性。

## 未解決問題

我們是否應考慮此 RFC 的初步版本，引入類似 `set_read_timeout_ms` 的方法，類似於 `Condvar` 上的 `wait_timeout_ms`？這些方法已在其他地方引入，以便在 `Duration` 穩定化之前提供一種穩定的方式來使用逾時。

[io-reform]: https://github.com/rust-lang/rfcs/blob/master/text/0517-io-os-reform.md
[sockopt]: http://pubs.opengroup.org/onlinepubs/009695399/functions/setsockopt.html
[duration-reform]: https://github.com/rust-lang/rfcs/pull/1040
[deadlines]: https://github.com/rust-lang/rfcs/pull/577/
