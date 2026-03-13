> 本文為 [RFC 0461](https://rust-lang.github.io/rfcs/0461-tls-overhaul.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-11
- RFC PR: [rust-lang/rfcs#461](https://github.com/rust-lang/rfcs/pull/461)
- Rust Issue: [rust-lang/rust#19175](https://github.com/rust-lang/rust/issues/19175)

## 摘要

在標準函式庫中引入新的執行緒本地儲存模組 `std::tls`，提供：

* 有範圍的 TLS（Scoped TLS）：適用於任意值的非所有權 TLS 變體。
* 擁有權 TLS（Owning TLS）：具有所有權、動態初始化、動態解構的變體，類似於現今的 `std::local_data`。

## 動機

過去，標準函式庫對執行緒本地儲存（Thread Local Storage，TLS）的解決方案是 `std::local_data` 模組。該模組的設計基於 Rust 任務模型，其中任務可以是 1:1 或 M:N 模式。這個設計限制[已經被取消][runtime-rfc]，使得某些現有模組缺陷有了更簡單的解決方案。在重新設計 `std::local_data` 的同時，也可以審視它與現代 Rust 風格、指導方針和慣例的符合程度。

[runtime-rfc]: https://github.com/rust-lang/rfcs/blob/master/text/0230-remove-runtime.md

一般來說，1.0 排程的工作量正在盡量精簡，特別是標準函式庫中那些不以縮減已發布內容為重點的新工作。然而，執行緒本地儲存是許多應用程式的關鍵組成部分，並且為有趣的功能集開啟了許多大門，因此本 RFC 認為有必要將其納入排程。目前的 `std::local_data` 模組根本無法滿足人們對於 Rust 這樣的語言所期望的 TLS 實作要求。

### 現有缺點

目前的執行緒本地儲存實作 `std::local_data` 有幾個缺點：

* 實作速度並不算快，且不清楚如何增強現有實作以達到與基於 OS 的 TLS 或 `#[thread_local]` 支援相當的水準。舉例來說，目前一次查找需要 `O(log N)` 的時間，其中 N 是任務已設定的 TLS 鍵數量。

  這個缺點也不容忽視。TLS 是豐富應用程式和函式庫的基本建構元件，低效率的實作只會阻礙使用者使用這個原本相當有用的構件。

* 可以儲存到 TLS 中的型別彈性不足。目前只有符合 `'static` 的型別才能儲存到 TLS 中。然而，通常需要將帶有參考的型別短暫放入 TLS 中。

* TLS 解構子與 TLS 本身之間的互動目前規格不夠完善，很容易導致難以除錯的執行時期 panic 或未記錄的記憶體洩漏。

* 實作目前假設有本地 `Task` 可用。一旦執行時期移除完成，這將不再是有效的假設。

### 現有優點

然而，目前模組的使用有幾個優點，任何替代方案都應該保留：

* 支援所有平台。
* `std::local_data` 允許消耗資料的所有權，使其能夠存活超過當前堆疊框架。

### 可用的建構元件

目前在建構執行緒本地儲存抽象時，Rust 有兩個主要可用的建構元件：`#[thread_local]` 和基於 OS 的 TLS。這兩者目前都未用於 `std::local_data`，但通常被視為 TLS 的「足夠高效」實作。例如，對 `#[thread_local]` 全域變數的 TLS 存取只是一個指標偏移，與 `O(log N)` 的查找相比速度相當快！

有了這些可用的建構元件，本 RFC 的動機在於重新設計 TLS 以利用這些基本元件。

## 詳細設計

標準函式庫將新增三個模組：

* `std::sys::tls` 模組提供基於 OS 的 TLS 支援的跨平台綁定。此支援僅用於本來就不安全的程式碼中，因為它只支援取得和設定一個 `*mut u8` 參數。

* `std::tls` 模組提供動態初始化和動態解構的 TLS 變體。這與目前的 `std::local_data` 模組非常相似，只是不強制要求隱式的 `Option<T>`，因為初始化運算式是必須的。

* `std::tls::scoped` 模組提供一種 TLS 風格，可以在有範圍的時間內儲存對任意型別 `T` 的參考。這是目前未提供的 TLS 變體。其背後的想法是，如果一個參考在固定時間內只存在於 TLS 中，那麼 TLS 就不需要消耗值本身的所有權。

  這種 TLS 模式在編譯器自身對 `std::local_data` 的使用中非常普遍，並且通常更具表達力，因為不需要複雜的操作來將值移入和移出 TLS。

下述設計可作為現有的 cargo 套件找到：
https://github.com/alexcrichton/tls-rs。

### OS 層

雖然 LLVM 支援 `#[thread_local]` 靜態變數，但此功能並非在 LLVM 可以作為目標的所有平台上都受支援。然而，幾乎所有平台都提供某種形式的基於 OS 的 TLS。例如，Unix 通常提供 `pthread_key_create`，而 Windows 提供 `TlsAlloc`。

本 RFC 提議引入一個 `std::sys::tls` 模組，其中包含基於 OS 的 TLS 機制的綁定。這對應於範例實作中的 `os` 模組。雖然目前不是公開的，但 `sys` 的內容計劃隨著時間的推移變為公開，`std::sys::tls` 模組的 API 將在那時進行 API 穩定化。

此模組將支援「靜態分配」鍵以及動態分配鍵。靜態分配的鍵實際上會在第一次使用時分配一個鍵。

#### 解構子支援

Unix 和 Windows TLS 支援之間的主要區別在於，Unix 為每個 TLS 插槽支援解構子函式，而 Windows 不支援。當創建每個 Unix TLS 鍵時，可以指定一個可選的解構子。如果任何鍵在執行緒退出時有非 NULL 值，則會對該值執行解構子。

此 `std::sys::tls` 模組的一種可能性是完全不提供解構子支援（最小公分母），但本 RFC 提議為 Windows 實作解構子支援，以確保在編寫僅 Unix 的程式碼時功能不會遺失。

Windows 的解構子支援將透過自訂實作來追蹤 TLS 鍵的已知解構子來提供。

### 有範圍的 TLS

如前所述，本 RFC 的動機之一是提供一種將任意值插入 TLS 的方法，而不僅限於符合 `'static` 的型別。這提供了最大的彈性，可以將值儲存到 TLS 中，確保任何「執行緒本地」模式都能涵蓋。

不符合 `'static` 的型別包含具有受限生命週期的參考，因此無法移入 TLS。然而，它們可以被 TLS *借用*。這個有範圍的 TLS API 提供了在特定時間段內插入參考的能力，然後可以在之後的任何時間提取一個不逃逸的參考。

為了實作這種形式的 TLS，將添加一個新模組 `std::tls::scoped`。它將與 prelude 中的 `scoped_tls!` 巨集配合使用。API 如下：

```rust
/// Declares a new scoped TLS key. The keyword `static` is required in front to
/// emphasize that a `static` item is being created. There is no initializer
/// expression because this key initially contains no value.
///
/// A `pub` variant is also provided to generate a public `static` item.
macro_rules! scoped_tls(
    (static $name:ident: $t:ty) => (/* ... */);
    (pub static $name:ident: $t:ty) => (/* ... */);
)

/// A structure representing a scoped TLS key.
///
/// This structure cannot be created dynamically, and it is accessed via its
/// methods.
pub struct Key<T> { /* ... */ }

impl<T> Key<T> {
    /// Insert a value into this scoped TLS slot for a duration of a closure.
    ///
    /// While `cb` is running, the value `t` will be returned by `get` unless
    /// this function is called recursively inside of cb.
    ///
    /// Upon return, this function will restore the previous TLS value, if any
    /// was available.
    pub fn set<R>(&'static self, t: &T, cb: || -> R) -> R { /* ... */ }

    /// Get a value out of this scoped TLS variable.
    ///
    /// This function takes a closure which receives the value of this TLS
    /// variable, if any is available. If this variable has not yet been set,
    /// then None is yielded.
    pub fn with<R>(&'static self, cb: |Option<&T>| -> R) -> R { /* ... */ }
}
```

此模組的目的是提供在有範圍的時間段內將值插入 TLS 的能力。雖然能夠涵蓋許多 TLS 模式，但這種 TLS 風格並不全面，因此需要擁有權 TLS 變體。

#### 變體

具體來說，`with` API 使用起來可能有些笨拙。`with` 函式接受一個要執行的閉包，並將值傳遞給閉包。據信這是實作健全所必需的，但也與標準函式庫其他地方所見的「到處使用 RAII」原則相違背。

此外，`with` 函式在標準函式庫中存取包含值時更常被稱為 `get`。之所以推薦使用 `with` 這個名稱，是因為未來可能可以表達一個 `get` 函式，返回生命週期與呼叫者堆疊框架綁定的參考，但目前還無法做到。

`with` 函式產生 `Option<&T>` 而不是 `&T`。這是為了涵蓋鍵在透過 `with` 使用之前尚未被 `set` 的情況。然而，這在使用上有些不便，因為幾乎總是緊跟著 `unwrap()`。另一種設計是提供一個 `is_set` 函式，並讓 `with` 改為 `panic!`。

### 擁有權 TLS

雖然有範圍的 TLS 可以儲存任意值，但它也有一個限制，就是無法擁有值。這意味著 TLS 值不能從其起源的堆疊逃逸。這本身是另一種常見的 TLS 使用模式，為了解決這個問題，`std::tls` 模組將提供對將擁有值放入 TLS 的支援。

這些值不得包含參考，因為那可能觸發釋放後使用，但除此之外，將靜態值放入擁有 TLS 中沒有其他限制。該模組將支援動態初始化（在第一次使用變數時執行）以及動態解構（`Drop` 的實作者）。

提供的介面將類似於 `std::local_data` 今天提供的介面，只是 `replace` 函式沒有對應（可以用 `RefCell<Option<T>>` 來實作）。

```rust
/// Similar to the `scoped_tls!` macro, except allows for an initializer
/// expression as well.
macro_rules! tls(
    (static $name:ident: $t:ty = $init:expr) => (/* ... */)
    (pub static $name:ident: $t:ty = $init:expr) => (/* ... */)
)

pub struct Key<T: 'static> { /* ... */ }

impl<T: 'static> Key<T> {
    /// Access this TLS variable, lazily initializing it if necessary.
    ///
    /// The first time this function is called on each thread the TLS key will
    /// be initialized by having the specified init expression evaluated on the
    /// current thread.
    ///
    /// This function can return `None` for the same reasons of static TLS
    /// returning `None` (destructors are running or may have run).
    pub fn with<R>(&'static self, f: |Option<&T>| -> R) -> R { /* ... */ }
}
```

#### 解構子

此實作的主要要點之一是允許帶有解構子的值，這意味著當執行緒退出時必須執行解構子。這類似於將帶有解構子的值放入 `std::local_data` 中。本 RFC 嘗試完善關於解構子的說明：

* 在 TLS 鍵的解構子執行時，無法存取該鍵。這目前透過 `Option` 回傳值來體現。
* TLS 鍵在其解構子執行後*可能*無法存取。
* 在解構期間重新初始化 TLS 鍵可能導致記憶體洩漏（例如，在 BAR 的解構子中設定鍵 FOO，並在 FOO 的解構子中初始化 BAR）。實作將盡量在可能的情況下解構已初始化的鍵，但也可能導致記憶體洩漏。
* TLS 解構子中的 `panic!` 將導致行程中止。這類似於雙重失敗。

這些語義仍然有點不清楚，最終行為可能還需要進一步磨合。範例實作有一些額外的缺點，但據信更多的實作工作可以克服一些次要的缺點。

#### 變體

與有範圍的 TLS 變體一樣，此鍵有一個 `with` 函式，而不是通常預期的返回參考的 `get` 函式。一種可能的替代方案是產生 `&T` 而不是 `Option<&T>`，如果變數已被銷毀則 `panic!`。另一種可能的替代方案是有一個返回 `Ref<T>` 的 `get` 函式。然而，目前這是不安全的，因為沒有辦法確保 `Ref<T>` 不滿足 `'static`。如果返回的參考滿足 `'static`，那麼 TLS 值在其中一個被銷毀後可能互相參考，導致釋放後使用。

## 缺點

* 沒有靜態初始化資料的 TLS 變體。目前 `std::tls` 模組需要動態初始化，這意味著每次存取都需要付出輕微的代價（檢查是否已初始化）。
* 擁有 TLS 值上解構子的規格在最好的情況下仍然不夠穩固。在不安全程式碼中可能洩漏資源，並且跨平台可能有不同的行為。
* 由於使用巨集進行初始化，在所有情況下 `Key` 的所有欄位都必須是公開的。注意 `os` 是例外，因為它的初始化器是 `const`。
* 雖然宣告為安全，但此實作對於任何形式的將多個執行緒多工到一個執行緒的系統（即綠色任務或 greenlets）並不安全。本 RFC 認為多工系統有責任在必要時維護原生 TLS，或強烈建議不使用原生 TLS。

## 替代方案

API 上的替代方案可以在上面的「變體」小節中找到。

其他一些替代方案可能包括：

* 對 `#[thread_local]` 和基於 OS 的 TLS 進行零成本抽象，不支援解構子但需要靜態初始化。請注意，此變體仍然需要*某種方式*的解構子支援，因為基於 OS 的 TLS 值必須是指標大小，這意味著 rust 值本身必須被裝箱（而 `#[thread_local]` 可以支援任意大小的任意型別）。

* `tls!` 巨集的一個變體可以在不需要動態初始化的特定使用情況下選擇退出動態初始化。

* 來自 @thestinger 的[前一個 PR][prev-pr] 比本 RFC 更大量地利用巨集，並透過 `transmute` 的使用提供了靜態可構造的 `Cell` 和 `RefCell` 等價物。然而，提供的實作不包含本 RFC 的有範圍形式。

[prev-pr]: https://github.com/rust-lang/rust/pull/17583

## 未解決的問題

* 關於解構子的問題是否足夠模糊，以至於需要讓擁有 TLS 上的 `get` 方法為 `unsafe`？
* API 應該傾向於內部 `panic!`，還是公開一個 `Option`？
