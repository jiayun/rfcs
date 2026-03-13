> 本文為 [RFC 1542](https://rust-lang.github.io/rfcs/1542-try-from.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `try_from`
- Start Date: 2016-03-10
- RFC PR: [rust-lang/rfcs#1542](https://github.com/rust-lang/rfcs/pull/1542)
- Rust Issue: [rust-lang/rfcs#33147](https://github.com/rust-lang/rust/issues/33417)

## 摘要
[summary]: #summary

標準函式庫提供了 `From` 和 `Into` 特徵，作為型別之間轉換的標準方式。然而，這些特徵只支援*不可失敗*的轉換。本 RFC 提議新增 `TryFrom` 和 `TryInto` 特徵，以標準化的方式支援這些使用情境。

## 動機
[motivation]: #motivation

可失敗的型別轉換相當常見，目前已出現了一批臨時性的特徵來支援這類需求，包括[標準函式庫內部][from-str]以及[第三方 crate][into-connect-params] 中的實作。一套遵循 `From` 和 `Into` 設計模式的標準化特徵集合，能夠在我們擴展可失敗轉換的範圍時，透過提供統一的介面來簡化這些 API。

一個特別受到頻繁請求的擴展方向，是可失敗的整數轉換特徵。目前整數型別之間的轉換可以使用 `as` 運算子完成，但若值超出目標型別的範圍，`as` 會靜默地截斷該值。需要向下轉型的程式碼必須手動檢查轉型是否會成功，這既繁瑣又容易出錯。可失敗的轉換特徵可以將如下程式碼：

```rust
let value: isize = ...;

let value: u32 = if value < 0 || value > u32::max_value() as isize {
    return Err(BogusCast);
} else {
    value as u32
};
```

簡化為：

```rust
let value: isize = ...;
let value: u32 = try!(value.try_into());
```

## 詳細設計
[design]: #detailed-design

將在 `core::convert` 模組中新增兩個特徵：

```rust
pub trait TryFrom<T>: Sized {
    type Err;

    fn try_from(t: T) -> Result<Self, Self::Err>;
}

pub trait TryInto<T>: Sized {
    type Err;

    fn try_into(self) -> Result<T, Self::Err>;
}
```

類似於 `From` 和 `Into` 的做法，將為所有 `TryFrom` 的實作提供一個通用的 `TryInto` 實作：

```rust
impl<T, U> TryInto<U> for T where U: TryFrom<T> {
    type Error = U::Err;

    fn try_into(self) -> Result<U, Self::Err> {
        U::try_from(self)
    }
}
```

此外，將提供 `TryFrom` 的實作以支援*所有整數型別組合*之間的轉換：

```rust
#[derive(Debug)]
pub struct TryFromIntError(());

impl fmt::Display for TryFromIntError {
    fn fmt(&self, fmt: &mut fmt::Formatter) -> fmt::Result {
        fmt.write_str(self.description())
    }
}

impl Error for TryFromIntError {
    fn description(&self) -> &str {
        "out of range integral type conversion attempted"
    }
}

impl TryFrom<usize> for u8 {
    type Err = TryFromIntError;

    fn try_from(t: usize) -> Result<u8, TryFromIntError> {
        // ...
    }
}

// ...
```

值得注意的是，這也包含了實際上不可失敗的實作，包含型別對自身的轉換。這類轉換的常見使用情境是與 C API 互動，例如從 `u64` 轉換為 `libc::c_long`。由於 `c_long` 在某些平台上可能是 `u32`，在其他平台上則是 `u64`，因此提供 `impl TryFrom<u64> for u64` 可確保使用這些特徵的轉換程式碼能在所有架構上編譯通過。類似地，從 `usize` 到 `u32` 的轉換是否可失敗，也取決於目標架構。

標準函式庫為所有型別提供了 `From` 特徵的自反實作：`impl<T> From<T> for T`。我們也可以類似地為 `TryFrom` 提供一個「提升」實作：

```rust
impl<T, U: From<T>> TryFrom<T> for U {
    type Err = Void;

    fn try_from(t: T) -> Result<U, Void> {
        Ok(U::from(t))
    }
}
```

然而，此實作會與我們希望為所有整數型別組合提供統一 `TryFrom` 實作的目標直接衝突。此外，目前尚不清楚這樣的實作究竟能提供什麼實際價值，因此本 RFC *不*提議新增此實作。

## 缺點
[drawbacks]: #drawbacks

目前尚不清楚現有的可失敗轉換特徵能否以向後相容的方式被 `TryFrom` 和 `TryInto` 所取代，這可能導致這些臨時性特徵與 `TryFrom` 和 `TryInto` 並存而形成不協調的混合局面。

## 替代方案
[alternatives]: #alternatives

我們可以避免使用通用特徵，繼續針對每種使用情境分別定義不同的轉換特徵。

## 未解決的問題
[unresolved]: #unresolved-questions

`TryFrom` 和 `TryInto` 是正確的命名嗎？`try_` 前綴有一些先例：`TcpStream::try_clone`、`Mutex::try_lock` 等等。

對於 `FromStr`、`ToSocketAddrs` 以及其他臨時性的可失敗轉換特徵應該如何處理？未來或許可以透過特化（specialization）找到升級路徑，但現在下定論可能還為時過早。

`TryFrom` 和 `TryInto` 是否應該加入 prelude？這將會是自 1.0 發布以來首次新增 prelude 項目。

[from-str]: https://doc.rust-lang.org/1.7.0/std/str/trait.FromStr.html
[into-connect-params]: http://sfackler.github.io/rust-postgres/doc/v0.11.4/postgres/trait.IntoConnectParams.html
