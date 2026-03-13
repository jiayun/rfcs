> 本文為 [RFC 0049](https://rust-lang.github.io/rfcs/0049-match-arm-attributes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-03-20
- RFC PR：[rust-lang/rfcs#49](https://github.com/rust-lang/rfcs/pull/49)
- Rust Issue：[rust-lang/rust#12812](https://github.com/rust-lang/rust/issues/12812)

## 摘要

允許在配對分支上使用屬性。

## 動機

有時候我們會希望在 match 語句的分支上標註屬性，例如條件編譯的 `#[cfg]` 或分支權重（後者是最重要的用途）。

對於條件編譯，目前的替代方案是使用 `#[cfg]` 複製整個包含該分支的函式。一個案例研究是 [sfackler 的 OpenSSL 綁定](https://github.com/sfackler/rust-openssl)，許多發行版會移除 SSLv2 支援，因此 Rust 綁定的該部分需要有條件地停用。支援各種不同 SSL 版本的顯而易見的方式是使用列舉：

```rust
pub enum SslMethod {
    #[cfg(sslv2)]
    /// Only support the SSLv2 protocol
    Sslv2,
    /// Only support the SSLv3 protocol
    Sslv3,
    /// Only support the TLSv1 protocol
    Tlsv1,
    /// Support the SSLv2, SSLv3 and TLSv1 protocols
    Sslv23,
}
```

然而，所有的 `match` 只能在 `cfg` 啟用時才能提及 `Sslv2`，也就是說以下寫法是無效的：

```rust
fn name(method: SslMethod) -> &'static str {
    match method {
        Sslv2 => "SSLv2",
        Sslv3 => "SSLv3",
        _ => "..."
    }
}
```

一個有效的做法是定義兩個版本：`#[cfg(sslv2)] fn name(...)` 和 `#[cfg(not(sslv2)] fn name(...)`。前者包含 `Sslv2` 分支，後者則不包含。顯然，每增加一個帶有 cfg 的列舉變體，這種做法就會呈指數級膨脹。

分支權重可以讓細心的微觀最佳化者告知編譯器，例如某個配對分支很少被執行：

```rust
match foo {
    Common => {}
    #[cold]
    Rare => {}
}
```


## 詳細設計

使用一般的屬性語法，套用於整個配對分支。

```rust
match x {
    #[attr]
    Thing => {}

    #[attr]
    Foo | Bar => {}

    #[attr]
    _ => {}
}
```

## 替代方案

實際上沒有什麼通用的替代方案；可以透過一些巨集和輔助函式來拼湊處理條件列舉變體的配對，以盡可能共用程式碼；但通常這行不通。

## 未解決的問題

沒有特別需要提出的。
