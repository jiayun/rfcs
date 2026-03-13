> 本文為 [RFC 0390](https://rust-lang.github.io/rfcs/0390-enum-namespacing.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-07-16
- RFC PR #：https://github.com/rust-lang/rfcs/pull/390
- Rust Issue #：https://github.com/rust-lang/rust/issues/18478

## 摘要

enum 的變體目前定義在與 enum 本身相同的命名空間中。本 RFC 提議將變體定義在 enum 的命名空間之下。

### 備註

在本 RFC 的其餘部分中，*扁平 enum* 將用來指稱目前的 enum 行為，而*命名空間化 enum* 將用來指稱所提議的 enum 行為。

## 動機

簡單來說，扁平 enum 是錯誤的行為。它們與語言的其他部分不一致，而且更難使用。

### 實用性

有些人偏好扁平 enum，而另一些人偏好命名空間化 enum。用命名空間化 enum 來模擬扁平 enum 是很簡單的：
```rust
pub use MyEnum::*;

pub enum MyEnum {
    Foo,
    Bar,
}
```
另一方面，用目前的 enum 系統來模擬命名空間化 enum 是*不可能的*。它必須看起來像這樣：
```rust
pub enum MyEnum {
    Foo,
    Bar,
}

pub mod MyEnum {
    pub use super::{Foo, Bar};
}
```
然而，目前禁止在同一個命名空間中擁有同名的型別和模組。這個變通方法是先前 `enum mod` 提案被拒絕的理由之一。

今日 Rust 程式碼中許多變體*已經*透過手動名稱修飾（name mangling）來實現有效的命名空間化。舉一個極端的例子，考慮 `syntax::ast` 中的 enum：
```rust
pub enum Item_ {
    ItemStatic(...),
    ItemFn(...),
    ItemMod(...),
    ItemForeignMod(...),
    ...
}

pub enum Expr_ {
    ExprBox(...),
    ExprVec(...),
    ExprCall(...),
    ...
}

...
```
這些冗長的名稱是無法避免的，因為 `ast` 模組中 47 個 enum 的所有變體都被迫放入同一個命名空間。

不使用名稱修飾是一個冒險的做法。有時變體必須以不一致的方式進行修飾，例如 `IoErrorKind` 的情況。所有變體都未經修飾（例如 `EndOfFile` 或 `ConnectionRefused`），只有一個例外：`OtherIoError`。推測是因為單獨使用 `Other` 會太容易造成混淆。隨著函式庫的成長，也有發生名稱衝突的風險。

### 一致性

扁平 enum 與語言的其他部分不一致。考慮各種項目（item）。有些沒有自己的名稱，例如 `extern {}` 區塊，因此在其中宣告的項目只能放在外層命名空間中。有些項目不宣告任何「子名稱」，例如 `struct` 定義或靜態變數。考慮所有其他項目，以及子名稱的存取方式：
```rust
mod foo {
    fn bar() {}
}

foo::bar()
```

```rust
trait Foo {
    type T;

    fn bar();
}

Foo::T
Foo::bar()
```

```rust
impl Foo {
    fn bar() {}
    fn baz(&self) {}
}

Foo::bar()
Foo::baz(a_foo) // 使用 UFCS
```

```rust
enum Foo {
    Bar,
}

Bar // ??
```

enum 是格格不入的那一個。

目前的 Rustdoc 輸出反映了這種不一致性。Rustdoc 中的頁面對應到命名空間。模組的文件頁面包含其命名空間中定義的所有名稱——struct、typedef、自由函式、重新匯出、靜態變數、enum，但*不包括*變體。變體被放置在 enum 自己的頁面上，與 enum 的固有方法（inherent method）並列，而這些方法*確實*被放在 enum 的命名空間中。此外，搜尋結果為變體結果顯示了包含 enum 本身的路徑，例如 `std::option::Option::None`。這些問題當然可以修復，但這需要添加更多特殊情況來解決 enum 的不一致行為。

### 可用性

這種不一致性使得使用 enum 比使用其他項目更加困難。

影響函式庫設計有兩股相互競爭的力量。一方面，作者希望透過將 crate 拆分為多個模組來限制單一檔案的大小。另一方面，作者不一定希望將該模組結構暴露給函式庫的使用者，因為過深的命名空間層級很難使用。一個常見的解決方案是使用私有模組搭配公開重新匯出：
```rust
// lib.rs
pub use inner_stuff::{MyType, MyTrait};

mod inner_stuff;

// 大量程式碼
```
```rust
// inner_stuff.rs
pub struct MyType { ... }

pub trait MyTrait { ... }

// 大量程式碼
```
這個策略通常不適用於扁平 enum。enum 擁有*大量*變體的情況並不罕見——例如 [`rust-postgres` 的 `SqlState` enum](https://docs.rs/postgres/0.8.9/postgres/enum.SqlState.html) 就包含 232 個變體。要 `pub use` 所有變體是荒謬的！有了命名空間化 enum，這種重新匯出就變成簡單的 `pub use` enum 本身。

有時開發者希望以「非限定」的方式使用 enum 的多個變體，不需要透過包含的模組（扁平 enum 的情況）或 enum（命名空間化 enum 的情況）來限定。這在 crate 內部的私有 enum 中尤其常見。使用扁平 enum 時，在定義 enum 的模組中這是輕而易舉的，但在其他任何地方就非常痛苦，因為需要逐一 `use` 每個變體，這可能會變得*極其*冗長。例如，看看 [`rust-postgres` 中的這段程式碼](https://github.com/sfackler/rust-postgres/blob/557a159a8a4a8e33333b06ad2722b1322e95566c/src/lib.rs#L97-L136)：
```rust
use message::{AuthenticationCleartextPassword,
              AuthenticationGSS,
              AuthenticationKerberosV5,
              AuthenticationMD5Password,
              AuthenticationOk,
              AuthenticationSCMCredential,
              AuthenticationSSPI,
              BackendKeyData,
              BackendMessage,
              BindComplete,
              CommandComplete,
              CopyInResponse,
              DataRow,
              EmptyQueryResponse,
              ErrorResponse,
              NoData,
              NoticeResponse,
              NotificationResponse,
              ParameterDescription,
              ParameterStatus,
              ParseComplete,
              PortalSuspended,
              ReadyForQuery,
              RowDescription,
              RowDescriptionEntry};
use message::{Bind,
              CancelRequest,
              Close,
              CopyData,
              CopyDone,
              CopyFail,
              Describe,
              Execute,
              FrontendMessage,
              Parse,
              PasswordMessage,
              Query,
              StartupMessage,
              Sync,
              Terminate};
use message::{WriteMessage, ReadMessage};
```
不能使用 glob 匯入，因為那會拉入 `message` 模組中其他不需要的名稱。有了命名空間化 enum，這就變得簡單多了：
```rust
use messages::BackendMessage::*;
use messages::FrontendMessage::*;
use messages::{FrontendMessage, BackendMessage, WriteMessage, ReadMessage};
```

## 詳細設計

編譯器的解析（resolve）階段將被修改，將變體的值和型別定義放在其 enum 的模組中，就像固有 impl 的方法一樣。然而，變體的處理方式將與那些方法不同。目前方法不能透過 `use` 直接匯入，而變體可以。可匯入性的判定目前發生在模組層級。這個邏輯將被調整，將判定移到定義層級。具體來說，每個定義將追蹤其「可匯入性」，就像目前追蹤其「公開性」一樣。除了實作（implementation）和 trait 宣告中的方法外，所有定義都將是可匯入的。

實作將分兩個階段進行。在第一個階段，resolve 將如上所述進行修改。然而，變體將同時定義在扁平命名空間和巢狀命名空間中。這是為了保持編譯器的自舉（bootstrapping）所必需的。

在新的 stage 0 快照之後，標準函式庫將被移植，resolve 將被更新以移除扁平命名空間中的變體定義。這將作為一個原子性的 PR 來進行，以盡可能壓縮實作階段。此外，如果在這組工作中出現未預見的問題，我們可以回滾初始提交，將變更推遲到 1.0 之後，只需要一個小的 1.0 前變更。這次初始轉換將專注於透過在舊位置重新匯出變體，來進行移植編譯器和標準函式庫所需的最小變更集。後續工作可以修改 API 以利用新的定義位置。

### 函式庫變更

函式庫作者可以使用重新匯出來利用 enum 命名空間化，而不會對下游造成太多破壞：
```rust
pub enum Item {
    ItemStruct(Foo),
    ItemStatic(Bar),
}
```
可以轉換為
```rust
pub use Item::Struct as ItemStruct;
pub use Item::Static as ItemStatic;

pub enum Item {
    Struct(Foo),
    Static(Bar),
}
```
若只是為了讓現有程式碼繼續編譯，使用 glob 重新匯出就足夠了：
```rust
pub use Item::*;

pub enum Item {
    ItemStruct(Foo),
    ItemStatic(Bar),
}
```
一旦 RFC #385 實作完成，就可以撰寫一個語法擴展來自動生成重新匯出：
```rust
#[flatten]
pub enum Item {
    ItemStruct(Foo),
    ItemStatic(Bar),
}
```

## 缺點

過渡期間將對下游程式碼造成大量破壞。這也是對 resolve 的一個相當大的變更，而 resolve 本身已經有些脆弱。

## 替代方案

我們可以在 1.0 之後實作 enum 命名空間化，方法是在 resolve 中添加一個「回退」情況，當扁平定義位置沒有其他定義衝突時，變體可以從其「扁平」定義位置被引用。就保持向後相容性的各種技巧而言，這還不算太糟，但仍然明顯比完全不需要擔心回退來得差。

早期的命名空間化 enum 提案建議保留扁平 enum 並添加 `enum mod` 語法用於命名空間化 enum。然而，變體命名空間化的差異不夠大，不足以支撐添加第二種定義 enum 的方式作為語言特性。此外，這只會造成混淆，因為函式庫作者需要決定要使用哪一種，而函式庫使用者需要再三確認可以從哪裡匯入變體。

## 未解決的問題

最近的一個變更將 enum 變體放入型別命名空間以及值命名空間中，以允許未來的語言擴展。這破壞了一些看起來像這樣的程式碼：
```rust
pub enum MyEnum {
    Foo(Foo),
    Bar(Bar),
}

pub struct Foo { ... }
pub struct Bar { ... }
```
在命名空間化 enum 的世界中，是否可能讓這樣的宣告合法？從此 API 使用者的角度來看，變體 `Foo` 和 `Bar` 將不再與 struct `Foo` 和 `Bar` 衝突，但變體宣告 `Foo(Foo)` 和 `Bar(Bar)` 是有歧義的，因為 `Foo` 和 `Bar` struct 在 `MyEnum` 宣告的作用域內是可見的。
