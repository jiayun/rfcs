> 本文為 [RFC 1479](https://rust-lang.github.io/rfcs/1479-unix-socket.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `unix_socket`
- Start Date: 2016-01-25
- RFC PR: [rust-lang/rfcs#1479](https://github.com/rust-lang/rfcs/pull/1479)
- Rust Issue: [rust-lang/rust#32312](https://github.com/rust-lang/rust/issues/32312)

## 摘要
[summary]: #summary

[Unix domain socket](https://en.wikipedia.org/wiki/Unix_domain_socket) 是 Unix 衍生系統上常用的 IPC 形式。本 RFC 提議將 [unix_socket](https://crates.io/crates/unix_socket/) nursery crate 移入 `std::os::unix` 模組。

## 動機
[motivation]: #motivation

Unix socket 是類 Unix 系統上常見的 IPC 形式。PostgreSQL 和 Redis 等資料庫允許透過 Unix socket 建立連線，Servo 也使用它與子程序通訊。雖然 Unix socket 在 Windows 上不存在，但其使用已足夠普遍，值得納入標準函式庫的平台專屬部分。

## 詳細設計
[design]: #detailed-design

Unix socket 可以使用 `SOCK_STREAM`、`SOCK_DGRAM` 和 `SOCK_SEQPACKET` 類型進行設定。`SOCK_STREAM` 建立行為類似 TCP socket 的連線導向 socket，`SOCK_DGRAM` 建立行為類似 UDP socket 的封包導向 socket，`SOCK_SEQPACKET` 則提供兩者之間的混合形式——一種連線導向、可靠且有序的封包串流。`unix_socket` crate 尚未實作 `SOCK_SEQPACKET` 支援，因此標準函式庫初期只會支援前兩種 socket 類型。

TCP 或 UDP socket 以 IP 位址和埠號識別，而 Unix socket 通常以檔案系統路徑識別。例如，在某些設定中，Postgres 伺服器會監聽位於 `/run/postgresql/.s.PGSQL.5432` 的 Unix socket。然而，`socketpair` 函式可以建立一對不與檔案系統路徑關聯的*無名稱*已連線 Unix socket。此外，Linux 提供一個獨立的*抽象*命名空間，不與檔案系統關聯，以位址中的前導空位元組表示。在初始實作中，抽象命名空間將不被支援——各種 socket 建構子會檢查並拒絕含有內部空位元組的位址。

將建立一個 `std::os::unix::net` 模組，內容如下：

`UnixStream` 類型對應 `TcpStream`：
```rust
pub struct UnixStream {
    ...
}

impl UnixStream {
    /// Connects to the socket named by `path`.
    ///
    /// `path` may not contain any null bytes.
    pub fn connect<P: AsRef<Path>>(path: P) -> io::Result<UnixStream> {
        ...
    }

    /// Creates an unnamed pair of connected sockets.
    ///
    /// Returns two `UnixStream`s which are connected to each other.
    pub fn pair() -> io::Result<(UnixStream, UnixStream)> {
        ...
    }

    /// Creates a new independently owned handle to the underlying socket.
    ///
    /// The returned `UnixStream` is a reference to the same stream that this
    /// object references. Both handles will read and write the same stream of
    /// data, and options set on one stream will be propagated to the other
    /// stream.
    pub fn try_clone(&self) -> io::Result<UnixStream> {
        ...
    }

    /// Returns the socket address of the local half of this connection.
    pub fn local_addr(&self) -> io::Result<SocketAddr> {
        ...
    }

    /// Returns the socket address of the remote half of this connection.
    pub fn peer_addr(&self) -> io::Result<SocketAddr> {
        ...
    }

    /// Sets the read timeout for the socket.
    ///
    /// If the provided value is `None`, then `read` calls will block
    /// indefinitely. It is an error to pass the zero `Duration` to this
    /// method.
    pub fn set_read_timeout(&self, timeout: Option<Duration>) -> io::Result<()> {
        ...
    }

    /// Sets the write timeout for the socket.
    ///
    /// If the provided value is `None`, then `write` calls will block
    /// indefinitely. It is an error to pass the zero `Duration` to this
    /// method.
    pub fn set_write_timeout(&self, timeout: Option<Duration>) -> io::Result<()> {
        ...
    }

    /// Returns the read timeout of this socket.
    pub fn read_timeout(&self) -> io::Result<Option<Duration>> {
        ...
    }

    /// Returns the write timeout of this socket.
    pub fn write_timeout(&self) -> io::Result<Option<Duration>> {
        ...
    }

    /// Moves the socket into or out of nonblocking mode.
    pub fn set_nonblocking(&self, nonblocking: bool) -> io::Result<()> {
        ...
    }

    /// Returns the value of the `SO_ERROR` option.
    pub fn take_error(&self) -> io::Result<Option<io::Error>> {
        ...
    }

    /// Shuts down the read, write, or both halves of this connection.
    ///
    /// This function will cause all pending and future I/O calls on the
    /// specified portions to immediately return with an appropriate value
    /// (see the documentation of `Shutdown`).
    pub fn shutdown(&self, how: Shutdown) -> io::Result<()> {
        ...
    }
}

impl Read for UnixStream {
    ...
}

impl<'a> Read for &'a UnixStream {
    ...
}

impl Write for UnixStream {
    ...
}

impl<'a> Write for UnixStream {
    ...
}

impl FromRawFd for UnixStream {
    ...
}

impl AsRawFd for UnixStream {
    ...
}

impl IntoRawFd for UnixStream {
    ...
}
```

與 `TcpStream` 的差異：
* `connect` 接受 `AsRef<Path>` 而非 `ToSocketAddrs`。
* `pair` 方法建立一對已連線的無名稱 socket，這在 IPC 中很常用。
* `local_addr` 和 `peer_addr` 方法回傳的 `SocketAddr` 類型不同。
* `set_nonblocking` 和 `take_error` 方法目前不存在於 `TcpStream`，但已在 `net2` crate 中提供，並在另一份 RFC 中提議加入標準函式庫。

如前所述，Unix socket 可以是無名稱的、與檔案系統路徑關聯，或（在 Linux 上）與抽象命名空間中的 ID 關聯。`SocketAddr` 結構體相當簡單：

```rust
pub struct SocketAddr {
    ...
}

impl SocketAddr {
    /// Returns true if the address is unnamed.
    pub fn is_unnamed(&self) -> bool {
        ...
    }

    /// Returns the contents of this address if it corresponds to a filesystem path.
    pub fn as_pathname(&self) -> Option<&Path> {
        ...
    }
}
```

`UnixListener` 類型對應 `TcpListener` 類型：
```rust
pub struct UnixListener {
    ...
}

impl UnixListener {
    /// Creates a new `UnixListener` bound to the specified socket.
    ///
    /// `path` may not contain any null bytes.
    pub fn bind<P: AsRef<Path>>(path: P) -> io::Result<UnixListener> {
        ...
    }

    /// Accepts a new incoming connection to this listener.
    ///
    /// This function will block the calling thread until a new Unix connection
    /// is established. When established, the corersponding `UnixStream` and
    /// the remote peer's address will be returned.
    pub fn accept(&self) -> io::Result<(UnixStream, SocketAddr)> {
        ...
    }

    /// Creates a new independently owned handle to the underlying socket.
    ///
    /// The returned `UnixListener` is a reference to the same socket that this
    /// object references. Both handles can be used to accept incoming
    /// connections and options set on one listener will affect the other.
    pub fn try_clone(&self) -> io::Result<UnixListener> {
        ...
    }

    /// Returns the local socket address of this listener.
    pub fn local_addr(&self) -> io::Result<SocketAddr> {
        ...
    }

    /// Moves the socket into or out of nonblocking mode.
    pub fn set_nonblocking(&self, nonblocking: bool) -> io::Result<()> {
        ...
    }

    /// Returns the value of the `SO_ERROR` option.
    pub fn take_error(&self) -> io::Result<Option<io::Error>> {
        ...
    }

    /// Returns an iterator over incoming connections.
    ///
    /// The iterator will never return `None` and will also not yield the
    /// peer's `SocketAddr` structure.
    pub fn incoming<'a>(&'a self) -> Incoming<'a> {
        ...
    }
}

impl FromRawFd for UnixListener {
    ...
}

impl AsRawFd for UnixListener {
    ...
}

impl IntoRawFd for UnixListener {
    ...
}
```

與 `TcpListener` 的差異：
* `bind` 接受 `AsRef<Path>` 而非 `ToSocketAddrs`。
* `SocketAddr` 類型不同。
* `set_nonblocking` 和 `take_error` 方法目前不存在於 `TcpListener`，但已在 `net2` crate 中提供，並在另一份 RFC 中提議加入標準函式庫。

最後，`UnixDatagram` 類型對應 `UdpSocket` 類型：
```rust
pub struct UnixDatagram {
    ...
}

impl UnixDatagram {
    /// Creates a Unix datagram socket bound to the given path.
    ///
    /// `path` may not contain any null bytes.
    pub fn bind<P: AsRef<Path>>(path: P) -> io::Result<UnixDatagram> {
        ...
    }

    /// Creates a Unix Datagram socket which is not bound to any address.
    pub fn unbound() -> io::Result<UnixDatagram> {
        ...
    }

    /// Create an unnamed pair of connected sockets.
    ///
    /// Returns two `UnixDatagrams`s which are connected to each other.
    pub fn pair() -> io::Result<(UnixDatagram, UnixDatagram)> {
        ...
    }

    /// Creates a new independently owned handle to the underlying socket.
    ///
    /// The returned `UnixDatagram` is a reference to the same stream that this
    /// object references. Both handles will read and write the same stream of
    /// data, and options set on one stream will be propagated to the other
    /// stream.
    pub fn try_clone(&self) -> io::Result<UnixStream> {
        ...
    }

    /// Connects the socket to the specified address.
    ///
    /// The `send` method may be used to send data to the specified address.
    /// `recv` and `recv_from` will only receive data from that address.
    ///
    /// `path` may not contain any null bytes.
    pub fn connect<P: AsRef<Path>>(&self, path: P) -> io::Result<()> {
        ...
    }

    /// Returns the address of this socket.
    pub fn local_addr(&self) -> io::Result<SocketAddr> {
        ...
    }

    /// Returns the address of this socket's peer.
    ///
    /// The `connect` method will connect the socket to a peer.
    pub fn peer_addr(&self) -> io::Result<SocketAddr> {
        ...
    }

    /// Receives data from the socket.
    ///
    /// On success, returns the number of bytes read and the address from
    /// whence the data came.
    pub fn recv_from(&self, buf: &mut [u8]) -> io::Result<(usize, SocketAddr)> {
        ...
    }

    /// Receives data from the socket.
    ///
    /// On success, returns the number of bytes read.
    pub fn recv(&self, buf: &mut [u8]) -> io::Result<usize> {
        ...
    }

    /// Sends data on the socket to the specified address.
    ///
    /// On success, returns the number of bytes written.
    ///
    /// `path` may not contain any null bytes.
    pub fn send_to<P: AsRef<Path>>(&self, buf: &[u8], path: P) -> io::Result<usize> {
        ...
    }

    /// Sends data on the socket to the socket's peer.
    ///
    /// The peer address may be set by the `connect` method, and this method
    /// will return an error if the socket has not already been connected.
    ///
    /// On success, returns the number of bytes written.
    pub fn send(&self, buf: &[u8]) -> io::Result<usize> {
        ...
    }

    /// Sets the read timeout for the socket.
    ///
    /// If the provided value is `None`, then `recv` and `recv_from` calls will
    /// block indefinitely. It is an error to pass the zero `Duration` to this
    /// method.
    pub fn set_read_timeout(&self, timeout: Option<Duration>) -> io::Result<()> {
        ...
    }

    /// Sets the write timeout for the socket.
    ///
    /// If the provided value is `None`, then `send` and `send_to` calls will
    /// block indefinitely. It is an error to pass the zero `Duration` to this
    /// method.
    pub fn set_write_timeout(&self, timeout: Option<Duration>) -> io::Result<()> {
        ...
    }

    /// Returns the read timeout of this socket.
    pub fn read_timeout(&self) -> io::Result<Option<Duration>> {
        ...
    }

    /// Returns the write timeout of this socket.
    pub fn write_timeout(&self) -> io::Result<Option<Duration>> {
        ...
    }

    /// Moves the socket into or out of nonblocking mode.
    pub fn set_nonblocking(&self, nonblocking: bool) -> io::Result<()> {
        ...
    }

    /// Returns the value of the `SO_ERROR` option.
    pub fn take_error(&self) -> io::Result<Option<io::Error>> {
        ...
    }

    /// Shut down the read, write, or both halves of this connection.
    ///
    /// This function will cause all pending and future I/O calls on the
    /// specified portions to immediately return with an appropriate value
    /// (see the documentation of `Shutdown`).
    pub fn shutdown(&self, how: Shutdown) -> io::Result<()> {
        ...
    }
}

impl FromRawFd for UnixDatagram {
    ...
}

impl AsRawFd for UnixDatagram {
    ...
}

impl IntoRawFd for UnixDatagram {
    ...
}
```

與 `UdpSocket` 的差異：
* `bind` 接受 `AsRef<Path>` 而非 `ToSocketAddrs`。
* `unbound` 方法建立一個未繫結的 socket，因為 Unix socket 不需要繫結就能發送訊息。
* `pair` 方法建立一對已連線的無名稱 socket，這在 IPC 中很常用。
* `local_addr` 和 `peer_addr` 方法回傳的 `SocketAddr` 類型不同。
* `connect`、`send`、`recv`、`set_nonblocking` 和 `take_error` 方法目前不存在於 `UdpSocket`，但已在 `net2` crate 中提供，並在另一份 RFC 中提議加入標準函式庫。

### 未包含的功能

本提案明顯缺少一些功能：

* 不支援 Linux 的抽象命名空間。未來可透過 `std::os::linux::net` 中的擴充特徵來新增此功能。
* 不提議支援 `SOCK_SEQPACKET` socket，因為尚未實作。由於它是連線導向的，將會有一個 socket 類型 `UnixSeqPacket` 和一個監聽器類型 `UnixSeqListener`。監聽器的命名略顯不妥，但 `SOCK_SEQPACKET` 的使用相較於 `SOCK_STREAM` 較為罕見，因此命名優先權可以給後者。
* Unix socket 支援檔案描述符和憑證傳輸，但初期不會支援，因為 `sendmsg`/`recvmsg` 介面複雜，綁定需要一些時間來製作原型。

這些功能可以在 `rust-lang-nursery/unix-socket` 中持續開發。

## 缺點
[drawbacks]: #drawbacks

雖然標準函式庫中已有平台專屬元件的先例，但這將是迄今為止最大規模的平台專屬新增內容。

## 替代方案
[alternatives]: #alternatives

Unix socket 支援可以保留在標準函式庫之外。

`UnixStream` 和 `UnixDatagram` 的命名慣例並未完美對應 `TcpStream` 和 `UdpSocket`，但 `UnixStream` 和 `UnixSocket` 感覺太容易混淆了。

## 未解決的問題
[unresolved]: #unresolved-questions

`std::os::unix::net` 是否為此模組的正確名稱？嚴格來說它並非「網路」功能，因為所有通訊都是在同一台機器上進行的。`std::os::unix::unix` 更為精確，但顯得奇怪地重複，而擴充特徵模組 `std::os::linux::unix` 則更奇怪。`std::os::unix::socket` 是一個選項，但對於專指 `AF_UNIX` socket（而非*所有* socket）來說，這個名稱似乎過於寬泛。
