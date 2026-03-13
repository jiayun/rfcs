> 本文為 [RFC 0201](https://rust-lang.github.io/rfcs/0201-error-chaining.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-07-17
- RFC PR #：[rust-lang/rfcs#201](https://github.com/rust-lang/rfcs/pull/201)
- Rust Issue #：[rust-lang/rust#17747](https://github.com/rust-lang/rust/issues/17747)

## 摘要

本 RFC 改善了具有不同錯誤型別的 API 之間的互操作性。提議內容包括：

* 提升 `try!` 巨集的靈活性，使其能服務使用多個具有不同錯誤型別的函式庫的客戶端。

* 透過引入 `Error` 特徵，標準化任何錯誤型別都應具備的基本功能。

* 在跨越抽象邊界時，支援簡便的錯誤串接。

所提議的變更全部是函式庫層面的變更；不需要語言層面的變更——但本提案依賴於
[多重分派](https://github.com/rust-lang/rfcs/pull/195)的實現。

## 動機

通常，一個模組（或 crate）會定義一個自訂的錯誤型別，涵蓋其所提供操作中可能出現的錯誤結果，並搭配一個內建此型別的自訂 `Result` 實例。例如，我們有 `io::IoError` 和 `io::IoResult<T> = Result<T, io::IoError>`，其他函式庫也是如此。搭配 `try!` 巨集，與單一函式庫的錯誤互動的體驗還算不錯。

然而，當需要消費或建構多個 API 的錯誤，或對錯誤進行抽象時，我們缺乏相應的基礎設施。

### 消費多種錯誤型別

我們目前的錯誤處理基礎設施無法妥善處理混合的錯誤概念。

抽象而言，如[此 issue](https://github.com/rust-lang/rust/issues/14419) 所描述的，我們無法做到以下事情：

```
fn func() -> Result<T, Error> {
    try!(may_return_error_type_A());
    try!(may_return_error_type_B());
}
```

具體來說，想像一個同時與檔案和 HTTP 伺服器互動的 CLI 應用程式，使用 `std::io` 和一個假想的 `http` crate：

```
fn download() -> Result<(), CLIError> {
    let contents = try!(http::get(some_url));
    let file = try!(File::create(some_path));
    try!(file.write_str(contents));
    Ok(())
}
```

`download` 函式可能遇到 `io` 和 `http` 兩種錯誤，並希望將它們都歸入 `CLIError` 這個共同概念下回報。但 `try!` 巨集一次只能處理單一錯誤型別。

大致上有兩種場景需要將多個函式庫的錯誤型別合併為一個共同型別，各有不同的需求：應用程式錯誤回報，以及函式庫錯誤回報。

#### 應用程式錯誤回報：向使用者呈現錯誤

應用程式通常是錯誤處理的「最後一站」：在無法以程式方式處理剩餘錯誤時，以某種形式將其呈現給使用者。

因此，應用程式層級的錯誤所需的資料通常與人類互動有關。對於 CLI 應用程式，通常只需要一段簡短的文字描述和較長的詳細描述。對於 GUI 應用程式，有時需要更豐富的資料，但通常不需要一個完整的 `enum` 來描述所有可能的錯誤。

具體而言，對於像上面 `download` 函式這樣的 CLI 應用程式，人們可能希望 `CLIError` 大致如下：

```rust
struct CLIError<'a> {
    description: &'a str,
    detail: Option<String>,
    ... // possibly more fields here; see detailed design
}
```

理想情況下，人們可以像 `download` 範例那樣使用 `try!` 巨集，將各種錯誤型別合併為這個單一、簡單的 `struct`。

#### 函式庫錯誤回報：抽象邊界

當一個函式庫建構在其他函式庫之上時，它需要將下層的錯誤型別轉換為自己的錯誤型別。例如，一個 web 伺服器框架可能建構在一個存取 SQL 資料庫的函式庫之上，並需要某種方式將 SQL 錯誤「提升」為自己的錯誤概念。

一般而言，函式庫可能不希望暴露其所依賴的上游函式庫——這些是可能隨時間變化的實作細節。因此，上游函式庫的錯誤型別不應洩漏至關重要，而將錯誤從一個函式庫「提升」到另一個函式庫是一種施加抽象邊界的方式。

在某些情況下，提升特定錯誤的正確方式取決於操作和上下文。但在其他情況下，會有一種通用的方式將一種錯誤嵌入另一種錯誤中（通常透過[「原因鏈」](http://docs.oracle.com/javase/tutorial/essential/exceptions/chained.html)）。Rust 的錯誤處理基礎設施應該同時支援這兩種場景。

### 對錯誤進行抽象

最後，函式庫有時需要以泛型方式處理錯誤。例如，`serialize::Encoder` 型別對任意錯誤型別 `E` 是泛型的。目前，這樣的型別完全是任意的：沒有 `Error` 特徵來提供所有錯誤應具備的共同功能。因此，錯誤泛型的程式碼無法有意義地與錯誤互動。

（參見[此 issue](https://github.com/rust-lang/rust/issues/15036) 了解一個需要約束的具體案例；但請注意，如替代方案中所解釋的，以下設計並未涵蓋此用例。）

提供例外機制的語言通常有標準的例外類別或介面，保證一些基本功能，包括簡短和詳細的描述以及「原因」。我們應該在 `libstd` 中開始發展類似的功能，以確保我們有一個公認的基線錯誤 API。

## 詳細設計

我們可以透過在 `libstd` 中新增一些簡單的函式庫程式碼來解決動機章節中提出的所有問題，因此本 RFC 將提供完整的實作。

**但請注意**，此實作依賴於目前正在考慮中的[多重分派](https://github.com/rust-lang/rfcs/pull/195)提案。

本提案由兩部分組成：一個標準化的 `Error` 特徵和 `try!` 巨集的擴充。

### `Error` 特徵

標準的 `Error` 特徵遵循許多語言中 `Exception` 基底類別的廣泛模式：

```rust
pub trait Error: Send + Any {
    fn description(&self) -> &str;

    fn detail(&self) -> Option<&str> { None }
    fn cause(&self) -> Option<&Error> { None }
}
```

每個具體的錯誤型別都應至少提供一個描述。透過使此方法回傳切片，可以定義輕量的 `enum` 錯誤型別，然後將此方法實作為根據變體回傳靜態字串切片。

`cause` 方法允許在錯誤跨越抽象邊界時進行原因串接。原因被記錄為實作了 `Error` 的特徵物件，這使得可以讀取一種抽象的回溯資訊（通常比完整的回溯更能立即提供幫助）。

`Any` 約束是為了允許錯誤的*向下轉型*。本 RFC 規定必須能夠以 `Any` 特徵的風格對錯誤進行向下轉型，但不指定確切的實作策略。（如果特徵物件的向上轉型可用，可以簡單地向上轉型為 `Any`；否則，我們可能需要在 `Error` 物件上以 blanket `impl` 的形式複製 `downcast` API。）

值得將 `Error` 特徵與 `libstd` 中最廣泛使用的錯誤型別 `IoError` 進行比較：

```rust
pub struct IoError {
    pub kind: IoErrorKind,
    pub desc: &'static str,
    pub detail: Option<String>,
}
```

明確回傳或要求 `IoError` 的程式碼將能夠存取 `kind` 欄位，從而對不同種類的錯誤做出不同的反應。但使用泛型 `Error` 的程式碼（例如應用程式碼）只能看到錯誤中供人類消費的部分。特別是，應用程式碼在向使用者回報錯誤時，通常會使用 `Box<Error>` 作為錯誤型別。下面說明的 `try!` 巨集支援使這種做法更為符合人體工學。

### 擴充的 `try!` 巨集

提案的另一部分是讓 `try!` 能夠自動在不同的錯誤型別之間進行轉換。

其概念是引入一個 `FromError<E>` 特徵，描述如何從某個較低層級的錯誤型別 `E` 轉換為 `Self`。`try!` 巨集接著會在回傳之前，將其接收到的錯誤通過此轉換：

```rust
// E here is an "input" for dispatch, so conversions from multiple error
// types can be provided
pub trait FromError<E> {
    fn from_err(err: E) -> Self;
}

impl<E> FromError<E> for E {
    fn from_err(err: E) -> E {
        err
    }
}

impl<E: Error> FromError<E> for Box<Error> {
    fn from_err(err: E) -> Box<Error> {
        box err as Box<Error>
    }
}

macro_rules! try (
    ($expr:expr) => ({
        use error;
        match $expr {
            Ok(val) => val,
            Err(err) => return Err(error::FromError::from_err(err))
        }
    })
)
```

此程式碼依賴於[多重分派](https://github.com/rust-lang/rfcs/pull/195)，因為轉換同時取決於來源和目標錯誤型別。（在今天的 Rust 中，上面給出的兩個 `FromError` 實作會被認為是重疊的。）

鑑於 `FromError<E>` 對 `E` 的 blanket `impl`，所有現有的 `try!` 使用方式將繼續如常運作。

有了這個基礎設施，應用程式碼通常可以使用 `Box<Error>` 作為其錯誤型別，而 `try!` 會處理剩下的事情：

```
fn download() -> Result<(), Box<Error>> {
    let contents = try!(http::get(some_url));
    let file = try!(File::create(some_path));
    try!(file.write_str(contents));
    Ok(())
}
```

定義自己錯誤型別的函式庫程式碼可以定義自訂的 `FromError` 實作來提升較低層級的錯誤（提升時也應進行原因串接）——至少在提升在整個函式庫中是統一的情況下。效果是從一種錯誤型別到另一種的映射只需要寫一次，而不是在每次使用 `try!` 時都寫：

```
impl FromError<ErrorA> MyError { ... }
impl FromError<ErrorB> MyError { ... }

fn my_lib_func() -> Result<T, MyError> {
    try!(may_return_error_type_A());
    try!(may_return_error_type_B());
}
```

## 缺點

主要的缺點是 `try!` 巨集變得稍微複雜了一些。

## 未解決的問題

### 慣例

本 RFC 未定義任何關於原因串接或具體錯誤型別的特定慣例。在使用所提議的基礎設施累積一些時間和經驗之後，我們才可能確定這些慣例。

### 擴充

`Error` 特徵中的功能相當精簡，隨著時間推移應該會增長。一些額外的功能可能包括：

#### `Error` 特徵上的功能

* **`Error` 的泛型建構。** 讓 `Error` 特徵公開一個關聯建構子可能會很有用。參見[此 issue](https://github.com/rust-lang/rust/issues/15036) 了解此功能有用的範例。

* **`Error` 的修改。** `Error` 特徵可以擴充以提供設定器以及取得器。

不包含上述兩個功能的主要原因是讓 `Error` 可以搭配極為精簡的資料結構使用，例如簡單的 `enum`。對於這樣的資料結構，可以產生固定的描述，但無法修改描述或其他錯誤屬性。允許對任何受 `Error` 約束的型別進行泛型建構，也會要求這些 `enum` 包含類似 `GenericError` 的變體，這並不理想。因此目前的設計維持在最小公約數。

#### 具體錯誤型別

另一方面，對於不在意其錯誤型別佔用空間的程式碼，提供類似以下的泛型錯誤型別可能會很有用：

```rust
pub struct WrappedError<E> {
    pub kind: E,
    pub description: String,
    pub detail: Option<String>,
    pub cause: Option<Box<Error>>
}

impl<E: Show> WrappedError<E> {
    pub fn new(err: E) {
        WrappedErr {
            kind: err,
            description: err.to_string(),
            detail: None,
            cause: None
        }
    }
}

impl<E> Error for WrappedError<E> {
    fn description(&self) -> &str {
        self.description.as_slice()
    }
    fn detail(&self) -> Option<&str> {
        self.detail.as_ref().map(|s| s.as_slice())
    }
    fn cause(&self) -> Option<&Error> {
        self.cause.as_ref().map(|c| &**c)
    }
}
```

此型別可以在之後輕鬆新增，因此本 RFC 目前同樣維持最精簡的功能。
