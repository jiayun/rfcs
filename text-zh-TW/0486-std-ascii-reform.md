> 本文為 [RFC 0486](https://rust-lang.github.io/rfcs/0486-std-ascii-reform.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-27
- RFC PR: [rust-lang/rfcs#486](https://github.com/rust-lang/rfcs/pull/486)
- Rust Issue: [rust-lang/rust#19908](https://github.com/rust-lang/rust/issues/19908)

## 摘要

將 `std::ascii::Ascii` 型別及相關特徵移至 crates.io 上的新 Cargo 套件，
並改為針對 `u8`、`[u8]`、`char` 和 `str` 型別提供對應功能。

## 動機

`std::ascii::Ascii` 型別是 `u8` 的包裝器，用於強制確保
（除非使用 `unsafe` 程式碼）
值在 ASCII 範圍內，
類似於 `char` 之於 Unicode 純量值範圍內的 `u32`，
以及 `String` 之於包含格式正確 UTF-8 資料的 `Vec<u8>`。
`[Ascii]` 和 `Vec<Ascii>` 自然地成為完全在 ASCII 範圍內的文字字串。

像這樣使用型別系統來強制資料不變條件雖然很有趣，
但實際上 `Ascii` 並不那麼實用。
資料（例如來自網路的資料）很少能保證只包含 ASCII，
也不希望移除或替換非 ASCII 位元組，
即使僅使用 ASCII 範圍內的操作。
（例如，*ASCII 大小寫不敏感比對* 在 HTML 和 CSS 中很常見。）

在 Rust 發行版中，每一個 `Ascii` 型別的使用
都只是為了使用 `to_lowercase` 或 `to_uppercase` 方法，
然後立即轉換回 `u8` 或 `char`。

## 詳細設計

`Ascii` 型別，
以及 `AsciiCast`、`OwnedAsciiCast`、`AsciiStr` 和 `IntoBytes` 特徵，
應該複製到 crates.io 上的新 `ascii` Cargo 套件中。
`std::ascii` 中的副本應在 Rust 1.0 發布之前某個時間點被棄用並移除。

目前，`AsciiExt` 特徵如下：

```rust
pub trait AsciiExt<T> {
    fn to_ascii_upper(&self) -> T;
    fn to_ascii_lower(&self) -> T;
    fn eq_ignore_ascii_case(&self, other: &Self) -> bool;
}

impl AsciiExt<String> for str { ... }
impl AsciiExt<Vec<u8>> for [u8] { ... }
```

它應該獲得新方法以承接隨 `Ascii` 移除的功能，
為 `u8` 和 `char` 實作，
並（如果目前已足夠穩定的話）使用關聯型別來替代 `T` 參數：

```rust
pub trait AsciiExt {
    type Owned = Self;
    fn to_ascii_upper(&self) -> Owned;
    fn to_ascii_lower(&self) -> Owned;
    fn eq_ignore_ascii_case(&self, other: &Self) -> bool;
    fn is_ascii(&self) -> bool;

    // Maybe? See unresolved questions
    fn is_ascii_lowercase(&self) -> bool;
    fn is_ascii_uppercase(&self) -> bool;
    ...
}

impl AsciiExt for str { type Owned = String; ... }
impl AsciiExt for [u8] { type Owned = Vec<u8>; ... }
impl AsciiExt char { ... }
impl AsciiExt u8 { ... }
```

`OwnedAsciiExt` 特徵應保持現狀：

```rust
pub trait OwnedAsciiExt {
    fn into_ascii_upper(self) -> Self;
    fn into_ascii_lower(self) -> Self;
}

impl OwnedAsciiExt for String { ... }
impl OwnedAsciiExt for Vec<u8> { ... }
```

`std::ascii::escape_default` 函式與 ASCII 的關聯不大。
我*認為*它與 `b'x'` 和 `b"foo"` 位元組字面值有關，
這些字面值的型別分別為 `u8` 和 `&'static [u8]`。
我建議將它移入 `std::u8`。

我（@SimonSapin）可以協助進行實作工作。

## 缺點

使用 `Ascii` 的程式碼（不只是例如 `to_lowercase`）
將需要安裝 Cargo 套件才能使用。
這確實比直接從 `std` 中取得需要更多工作，
但應該仍然很容易。

## 替代方案

* `Ascii` 型別可以保留在 `std::ascii` 中
* 以下*未解決問題*中的某些變體。

## 未解決問題

* `std::ascii::escape_default` 該如何處理？
* 是否要重新命名 `AsciiExt` 和 `OwnedAsciiExt` 特徵？
* 它們是否應該放入 prelude？`Ascii` 型別和相關特徵目前就在其中。
* 關聯型別目前是否已足夠穩定？
  若否，`AsciiExt` 應該暫時保留其型別參數。
* 所有 `Ascii::is_*` 方法中，哪些應該包含在 `AsciiExt` 中？納入的方法應在名稱中加上 `ascii`。
  * *也許* `is_lowercase`、`is_uppercase`、`is_alphabetic` 或 `is_alphanumeric` 可能有用，
    但我也接受捨棄它們，若有人需要再重新考慮。
    相同的結果可以透過
    `.is_ascii() &&` 加上對應的 `UnicodeChar` 方法來達成，
    而在大多數情況下，那些方法都有 ASCII 快速路徑。
    某些情況下，也可以用簡單的範圍檢查，例如 `'a' <= c && c <= 'z'`。
  * `is_digit` 和 `is_hex` 與 `Char::is_digit(10)` 和 `Char::is_digit(16)` 完全相同。
  * `is_blank`、`is_control`、`is_graph`、`is_print` 和 `is_punctuation` 在
    Rust 發行版或 Servo 中從未被使用過。
