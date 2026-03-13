> 本文為 [RFC 2008](https://rust-lang.github.io/rfcs/2008-non-exhaustive.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：non_exhaustive
- 開始日期：2017-05-24
- RFC PR：[rust-lang/rfcs#2008](https://github.com/rust-lang/rfcs/pull/2008)
- Rust Issue：[rust-lang/rust#44109](https://github.com/rust-lang/rust/issues/44109)

## 摘要

本 RFC 為 enum 和 struct 引入了 `#[non_exhaustive]` 屬性，用以表示未來可能會新增更多變體或欄位。

對 enum 加上此提示，將迫使下游 crate 在 `match` 陳述式中加入萬用字元分支，確保新增變體不會是一個破壞性變更。

對 struct 或 enum 變體加上此提示，將阻止下游 crate 進行建構或窮盡配對，以確保新增欄位不會是一個破壞性變更。

這是 [RFC 757] 的 1.0 後版本，並做了一些補充。

## 動機

### Enum

非窮盡 enum 最常見的用途是錯誤型別。因為對 crate 新增功能可能會產生不同的錯誤情況，在未來新增更多錯誤型別是合理的。

例如，[`std::io::ErrorKind`] 的 rustdoc 顯示：

```rust
pub enum ErrorKind {
    NotFound,
    PermissionDenied,
    ConnectionRefused,
    ConnectionReset,
    ConnectionAborted,
    NotConnected,
    AddrInUse,
    AddrNotAvailable,
    BrokenPipe,
    AlreadyExists,
    WouldBlock,
    InvalidInput,
    InvalidData,
    TimedOut,
    WriteZero,
    Interrupted,
    Other,
    UnexpectedEof,
    // some variants omitted
}
```

由於標準函式庫持續成長，最終新增更多錯誤型別是合理的。然而，如果我們不小心的話，這可能會是一個破壞性變更；假設使用者寫了如下的 match 陳述式：

```rust
use std::io::ErrorKind::*;

match error_kind {
    NotFound => ...,
    PermissionDenied => ...,
    ConnectionRefused => ...,
    ConnectionReset => ...,
    ConnectionAborted => ...,
    NotConnected => ...,
    AddrInUse => ...,
    AddrNotAvailable => ...,
    BrokenPipe => ...,
    AlreadyExists => ...,
    WouldBlock => ...,
    InvalidInput => ...,
    InvalidData => ...,
    TimedOut => ...,
    WriteZero => ...,
    Interrupted => ...,
    Other => ...,
    UnexpectedEof => ...,
}
```

如果我們在這個 enum 新增另一個變體，這個 `match` 就會失敗，需要額外的分支來處理新的情況。但如果我們強制使用者加上這樣的分支：

```rust
match error_kind {
    // ...
    _ => ...,
}
```

那麼我們就可以新增任意數量的變體，而不會破壞任何下游的配對。

#### 目前的做法

我們透過新增一個隱藏的變體來強制使用者為 [`std::io::ErrorKind`] 加上這個分支：

```rust
#[unstable(feature = "io_error_internals",
           reason = "better expressed through extensible enums that this \
                     enum cannot be exhaustively matched against",
           issue = "0")]
#[doc(hidden)]
__Nonexhaustive,
```

因為這個功能不會出現在文件中，且在穩定版 Rust 中無法使用，我們可以安全地假設使用者不會使用它。

許多 crate 利用 `#[doc(hidden)]` 變體來告訴使用者應該在配對中加入萬用字元分支。然而，標準函式庫更進一步地將該變體標記為 `unstable`，確保它無法在穩定版 Rust 中使用。在標準函式庫之外，來看看 [`diesel::result::Error`]：

```rust
pub enum Error {
    InvalidCString(NulError),
    DatabaseError(String),
    NotFound,
    QueryBuilderError(Box<StdError+Send+Sync>),
    DeserializationError(Box<StdError+Send+Sync>),
    #[doc(hidden)]
    __Nonexhaustive,
}
```

即使該變體在 rustdoc 中是隱藏的，實際上沒有任何東西能阻止使用者使用 `__Nonexhaustive` 變體。例如，以下程式碼完全可以正常運作：

```rust
use diesel::Error::*;
match error {
    InvalidCString(..) => ...,
    DatabaseError(..) => ...,
    NotFound => ...,
    QueryBuilderError(..) => ...,
    DeserializationError(..) => ...,
    __Nonexhaustive => ...,
}
```

這似乎不是預期的行為，即使這目前是在標準函式庫外建立非窮盡 enum 的最佳方式。事實上，連標準函式庫都承認這是一個 hack。回顧 [`std::io::ErrorKind`] 的隱藏變體：

```rust
#[unstable(feature = "io_error_internals",
           reason = "better expressed through extensible enums that this \
                     enum cannot be exhaustively matched against",
           issue = "0")]
#[doc(hidden)]
__Nonexhaustive,
```

使用 `#[doc(hidden)]` 來解決這個問題永遠都會像是一個 hack。此外，雖然許多 crate 都能從非窮盡的概念中受益，但許多 crate 並沒有採用，因為這在 Rust 書籍中沒有記載，在其他地方也只被記載為一個 hack，等待更好的解決方案被提出。

#### 最佳化的機會

目前，`#[doc(hidden)]` 的 hack 導致了一些錯失的最佳化機會。例如，以這個 enum 為例：

```rust
pub enum Error {
    Message(String),
    Other,
}
```

目前，由於非零值最佳化，這個 enum 佔用的空間與 `String` 相同。如果我們加上非窮盡變體：

```rust
pub enum Error {
    Message(String),
    Other,
    #[doc(hidden)]
    __Nonexhaustive,
}
```

那麼這個 enum 就需要額外的一個位元來區分 `Other` 和 `__Nonexhaustive`，而後者最終永遠不會被使用。在 64 位元系統上，這很可能會為了確保對齊而額外增加 8 個位元組。

更重要的是，考慮以下程式碼：

```rust
use Error::*;
match error {
    Message(ref s) => /* lots of code */,
    Other => /* lots of code */,
    _ => /* lots of code */,
}
```

作為人類，我們可以判斷萬用字元配對是死碼，可以從二進位檔中移除。不幸的是，Rust 無法做出這個判斷，因為我們在*技術上*仍然可能使用到那個萬用字元分支。

雖然這些選項在此範例中不太可能造成影響，因為錯誤處理程式碼（希望如此）不應該經常執行，但對於其他使用情境可能會有影響。

### Struct

非窮盡 struct 最常見的用途是設定型別。通常將欄位設為公開以方便使用是合理的，但如果不小心，最終可能會導致破壞性變更。

例如，以這個設定 struct 為例：

```rust
pub struct Config {
    pub window_width: u16,
    pub window_height: u16,
}
```

隨著這個設定 struct 變得越來越大，新增更多欄位是合理的。未來，crate 可能決定新增更多公開欄位或一些私有欄位。例如，假設我們做了以下新增：

```rust
pub struct Config {
    pub window_width: u16,
    pub window_height: u16,
    pub is_fullscreen: bool,
}
```

現在，像下面這樣建構 struct 的程式碼將無法編譯：

```
let config = Config { window_width: 640, window_height: 480 };
```

而像下面這樣配對 struct 的程式碼也將無法編譯：

```rust
if let Ok(Config { window_width, window_height }) = load_config() {
    // ...
}
```

新增這個新設定現在是一個破壞性變更！為了修正這個問題，我們可以總是加上一個私有欄位：

```rust
pub struct Config {
    pub window_width: u16,
    pub window_height: u16,
    pub is_fullscreen: bool,
    non_exhaustive: (),
}
```

但這使得 crate 本身建構 `Config` 變得更加困難，因為每次建立新值時都必須加上 `non_exhaustive: ()` 欄位。

#### 其他類型的 struct

因為 enum 變體在*某種程度上*類似於 struct，我們對 struct 所做的任何變更也應該適用於它們。此外，任何變更也應該適用於元組 struct。

## 詳細設計

在語言中新增一個 `#[non_exhaustive]` 屬性，目前如果用在 enum 或 struct 定義或 enum 變體以外的任何東西上，將無法編譯。

### Enum

在定義 enum 的 crate 內部，這個屬性基本上會被忽略，以便當前 crate 可以繼續窮盡地配對該 enum。其理由是，對 enum 的任何變更都可能導致 crate 其餘部分的更多變更。考慮這個範例：

```rust
use std::error::Error as StdError;

#[non_exhaustive]
pub enum Error {
    Message(String),
    Other,
}
impl StdError for Error {
    fn description(&self) -> &str {
        match *self {
            Message(ref s) => s,
            Other => "other or unknown error",
        }
    }
}
```

在這裡使用萬用字元分支對 crate 作者來說似乎是不可取的，因為這樣可以確保每個變體都有適當的描述。事實上，如果他們在現有變體之外使用萬用字元分支，它應該被識別為死碼，因為它永遠不會被執行。

在定義 enum 的 crate 外部，使用者應被要求加上萬用字元分支以確保向前相容，如下所示：

```rust
use mycrate::Error;

match error {
    Message(ref s) => ...,
    Other => ...,
    _ => ...,
}
```

而且它*不應該*被標記為死碼，即使編譯器確實將其標記為死碼並移除它。

請注意，如果使用者對 match 陳述式加上 `#[deny(dead_code)]`，*且*上游 crate 移除了 `#[non_exhaustive]` 標記，這*可能*會導致破壞性變更。也就是說，修改僅為警告的 lint 通常被認為不是破壞性變更，即使使用者可以透過手動拒絕 lint 來使其成為破壞性變更。

### Struct

與 enum 類似，該屬性在定義 struct 的 crate 內部基本上會被忽略，以便使用者可以繼續為該 struct 建構值。然而，這將阻止下游使用者建構或窮盡配對該 struct，因為未來可能會新增欄位。

此外，對 enum 變體加上 `#[non_exhaustive]` 將會與該變體是 struct 時的運作方式完全相同。

再次使用我們的 `Config`：

```rust
#[non_exhaustive]
pub struct Config {
    pub window_width: u16,
    pub window_height: u16,
}
```

我們仍然可以在定義的 crate 內建構我們的 config，如下所示：

```rust
let config = Config { window_width: 640, window_height: 480 };
```

我們甚至可以窮盡地配對它，如下所示：

```rust
if let Ok(Config { window_width, window_height }) = load_config() {
    // ...
}
```

但 crate 外部的使用者將無法建構自己的值，否則新增額外欄位將會是破壞性變更。

使用者仍然可以像往常一樣非窮盡地配對 `Config`：

```rust
let &Config { window_width, window_height, .. } = config;
```

但如果沒有 `..`，這段程式碼將無法編譯。

雖然語言不應該明確禁止將具有某些私有欄位的 struct 標記為非窮盡，但它應該發出警告告訴使用者該屬性沒有作用。

### 元組 struct

非窮盡元組 struct 的運作方式與 struct 類似，但會禁止直接配對。例如，以目前穩定版的這個範例為例：

```rust
pub Config(pub u16, pub u16, ());
```

以下程式碼無法運作，因為你無法配對具有私有欄位的元組 struct：

```rust
let Config(width, height, ..) = config;
```

然而，這段程式碼*可以*運作：

```rust
let Config { 0: width, 1: height, .. } = config;
```

所以，如果我們將 struct 標記為非窮盡：

```
#[non_exhaustive]
pub Config(pub u16, pub u16)
```

那麼唯一有效的配對方式將是：

```rust
let Config { 0: width, 1: height, .. } = config;
```

我們可以將此視為：如果建構子被標記為 `pub`，則將其可見性降低為 `pub(crate)`，然後套用標準的結構規則。

### 單元 struct

單元 struct 的運作方式與元組 struct 非常相似。考慮這個 struct：

```rust
#[non_exhaustive]
pub struct Unit;
```

我們將無法建構這個 struct 的任何值，但我們可以這樣配對它：

```rust
let Unit { .. } = unit;
```

與元組 struct 類似，如果建構子被標記為 `pub`，這會單純地將其可見性降低為 `pub(crate)`。

### 功能性記錄更新

功能性記錄更新的運作方式與 struct 具有額外私有欄位時非常相似。以這個範例為例：

```
#[derive(Debug)]
#[non_exhaustive]
pub struct Config {
    pub width: u16,
    pub height: u16,
    pub fullscreen: bool,
}
impl Default for Config {
    fn default() -> Config {
        Config { width: 640, height: 480, fullscreen: false }
    }
}
```

我們預期以下程式碼在沒有 `non_exhaustive` 屬性時可以正常運作：

```
let c = Config { width: 1920, height: 1080, ..Config::default() };
println!("{:?}", c);
```

但在定義 crate 的外部，它將無法運作，因為 `Config` 未來可能會包含使用者未考慮到的私有欄位。

### 對 rustdoc 的變更

目前，rustdoc 對非窮盡 enum 和 struct 給出的唯一提示是一條寫著「some variants/fields omitted」的註解。這會在變體或欄位被標記為 `#[doc(hidden)]`，或欄位為私有時出現。rustdoc 在這些情況下應該繼續發出這則訊息。

然而，在這則訊息之後（如果有的話），它應該提供一則額外的訊息，寫著「more variants/fields may be added in the future」，以闡明該 enum/struct 是非窮盡的。這也提示使用者，未來他們可能想要微調 enum 的配對程式碼，以在新變體被新增時將其納入。

這兩則訊息應該是不同的；前者表示「這個 enum/struct 有你不應該看到的東西」，而後者表示「這個 enum/struct 是不完整的，未來可能會被擴展」。

## 如何教授這個概念

對 rustdoc 的變更應該能讓使用者更容易理解實務中非窮盡 enum 和 struct 的概念。

在關於 enum 的章節中，應該專門為非窮盡 enum 新增一個小節。因為錯誤型別在幾乎所有 crate 中都很常見，這個情境在使用者第一次學習 Rust 時就重要到值得教授。

此外，非窮盡 struct 應該在 struct 的早期章節中記載。在 Rust 中，公開欄位應優先於 getter/setter 方法，但使用者應該要知道新增額外欄位是一個潛在的破壞性變更。在這個章節中，也應該教授非窮盡 enum 變體。

## 缺點

* `#[doc(hidden)]` 的 hack 在實務中通常已經夠用了。
* 屬性可能比專門的語法更令人困惑。
* `non_exhaustive` 可能不是最清楚的名稱。

## 替代方案

* 提供專門的語法而非屬性。這可能會透過新增 `...` 變體或欄位來實現，如原始的[可擴展 enum RFC][RFC 757] 所提議的。
* 允許建立私有 enum 變體及／或 enum 變體的私有欄位，提供一種較不 hack 的方式來建立隱藏的變體或欄位。
* 記載 `#[doc(hidden)]` 的 hack 並使其更廣為人知。

## 未解決的問題

對非窮盡 enum 或 struct 設置「窮盡性不足」的 lint 可能是有意義的，這樣使用者在有萬用字元分支的情況下缺少欄位或變體時可以收到警告。

雖然這超出了本 RFC 的範圍，但未來作為 clippy lint 可能會是不錯的。

### 擴展到 trait

附帶一提，擁有非窮盡 trait 也是有意義的，儘管它們的非窮盡方式會有所不同。以 [`byteorder`] 的這個範例為例：

```rust
pub trait ByteOrder: Clone + Copy + Debug + Default + Eq + Hash + Ord + PartialEq + PartialOrd {
   // ...
}
```

`ByteOrder` trait 要求這些 trait，以便使用者可以簡單地寫一個 `T: ByteOrder` 的約束，而不必加上其他實用的 trait，如 `Hash` 或 `Eq`。

這個 trait 很實用，但這個 crate 不打算讓其他使用者自行實作這個 trait，因為那樣的話，為 `ByteOrder` 新增額外的 trait 依賴可能會是一個破壞性變更。

這個 crate 解決此問題的方式是新增一個隱藏的 trait 依賴：

```rust
mod private {
    pub trait Sealed {}
    impl Sealed for super::LittleEndian {}
    impl Sealed for super::BigEndian {}
}

pub trait ByteOrder: /* ... */ + private::Sealed {
    // ...
}
```

這樣一來，雖然下游 crate 可以使用這個 trait，但他們實際上無法為這個 trait 實作任何東西。

這個模式同樣可以透過使用 `#[non_exhaustive]` 來解決：

```rust
#[non_exhaustive]
pub trait ByteOrder: /* ... */ {
    // ...
}
```

這將向下游 trait 表明，這個 trait 可能會獲得額外的要求（依賴的 trait 或需要實作的方法），因此無法在下游實作。

[RFC 757]: https://github.com/rust-lang/rfcs/pull/757
[`std::io::ErrorKind`]: https://doc.rust-lang.org/1.17.0/std/io/enum.ErrorKind.html
[`diesel::result::Error`]: https://docs.rs/diesel/0.13.0/diesel/result/enum.Error.html
[use clauses]: https://github.com/rust-lang/rfcs/pull/1976#issuecomment-301903528
[`byteorder`]: https://github.com/BurntSushi/byteorder/tree/f8e7685b3a81c52f5448fd77fb4e0535bc92f880
