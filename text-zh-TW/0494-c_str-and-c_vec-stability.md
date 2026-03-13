> 本文為 [RFC 0494](https://rust-lang.github.io/rfcs/0494-c_str-and-c_vec-stability.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-02
- RFC PR: [rust-lang/rfcs#494](https://github.com/rust-lang/rfcs/pull/494)
- Rust Issue: [rust-lang/rust#20444](https://github.com/rust-lang/rust/issues/20444)

## 摘要

* 移除 `std::c_vec` 模組
* 將 `std::c_str` 移至新的 `std::ffi` 模組，不再匯出 `c_str` 模組。
* 讓 `CString` 專注於 *Rust 所有的* 位元組，提供靜態斷言確保一組位元組中沒有內部空字元，但有結尾空字元。
* 提供便利函式，將 *C 所有的* 型別轉換為 Rust 中的切片。

## 動機

此 RFC 的主要動機是解決 `c_str` 和 `c_vec` 模組的穩定化問題。這兩個模組的存在是為了與 C 型別互通，確保數值能夠相對安全地跨越 Rust 與 C 的邊界。這些型別的設計也需要考量人體工學，以確保難以出錯、容易正確使用。

目前的 `CString` 和 `CVec` 型別相當老舊，早該接受審視，而這些型別目前同時服務於幾個相互競爭的需求：

1. `CString` 既可以取得指標的所有權，也可以檢查指標。
2. `CString` 始終在 libc 堆積上分配／釋放記憶體。
3. `CVec` 看起來像切片，但行為並不完全相同。
4. `CString` 看起來像位元組切片，但行為並不完全相同。
5. 標準函式庫中在處理原始 C 型別時存在許多重複的功能，`Vec` 和 `String` 型別以及 `str` 和 `slice` 模組上有許多轉換函式。

總體而言，所有這些功能都需要相互協調，以便在操作來自 C 的型別時提供一致且連貫的介面。

## 詳細設計

在重構過程中，所有使用情境可歸納為以下三種類別：

1. Rust 型別想要傳入 C。
2. C 型別被傳遞給 Rust，但 Rust 不擁有它。
3. C 型別被傳遞給 Rust，且 Rust 擁有它。

目前的 `CString` 試圖同時處理這三種情境，造成需求之間有些混淆。此外，`CVec` 在提供類似功能的同時，卻與 `CString` 提供了相當不同的介面。

### 新的 `std::ffi`

> **注意**：以下設計的舊版實作可在[我的分支][c_str]中找到。

[c_str]: https://github.com/alexcrichton/rust/blob/cstr/src/librustrt/c_str.rs

整個 `c_str` 模組將按現狀刪除，並以下列介面取代，位置為新的 `std::ffi`：

```rust
#[deriving(Clone, PartialEq, PartialOrd, Eq, Ord, Hash)]
pub struct CString { /* ... */ }

impl CString {
    pub fn from_slice(s: &[u8]) -> CString { /* ... */ }
    pub fn from_vec(s: Vec<u8>) -> CString { /* ... */ }
    pub unsafe fn from_vec_unchecked(s: Vec<u8>) -> CString { /* ... */ }

    pub fn as_slice(&self) -> &[libc::c_char] { /* ... */ }
    pub fn as_slice_with_nul(&self) -> &[libc::c_char] { /* ... */ }
    pub fn as_bytes(&self) -> &[u8] { /* ... */ }
    pub fn as_bytes_with_nul(&self) -> &[u8] { /* ... */ }
}

impl Deref<[libc::c_char]> for CString { /* ... */ }
impl Show for CString { /* ... */ }

pub unsafe fn c_str_to_bytes<'a>(raw: &'a *const libc::c_char) -> &'a [u8] { /* ... */ }
pub unsafe fn c_str_to_bytes_with_nul<'a>(raw: &'a *const libc::c_char) -> &'a [u8] { /* ... */ }
```

新的 `CString` API 專注於提供靜態斷言，確保位元組切片中不含內部空位元組，且有結尾空位元組。`CString` 可作為 `libc::c_char` 的切片來使用，類似於 `Vec` 可作為切片使用，但 `CString` 也可以作為具體 `u8` 型別的位元組切片來檢視。預設使用 `libc::c_char` 是為了確保 `.as_ptr()` 回傳正確型別的指標。請注意，`CString` 不提供 `DerefMut` 實作，以維持沒有內部空位元組的靜態保證。

#### 建構 `CString`

與目前 API 的主要差異之一是 `CString` 的建構方式。目前可透過 `CString::new` 函式或 `ToCStr` 特徵來完成。這兩種建構途徑服務於兩個截然不同的目的，一個用於 C 來源的資料，另一個用於 Rust 來源的資料。此次 `CString` 的重新設計專注於從 Rust 到 C（上述情境 1），並且只支援這種方式的建構函式。

第一個建構函式 `from_slice` 的設計是為了讓 `CString` 未來能夠實作堆疊緩衝區最佳化，而無需借助需要分配記憶體的 `Vec`。這類似於目前 `with_c_str` 所執行的最佳化。在其他兩個建構函式中，`from_vec` 會消耗一個向量，斷言其中沒有 0 位元組，然後在末尾推入一個 0 位元組。`from_vec_unchecked` 建構函式不執行驗證，但仍會推入一個零。請注意，這兩個建構函式都暴露了 `CString` 不一定是有效 UTF-8 的事實。

`ToCStr` 特徵將被完全移除（包括從 prelude 中移除），改為使用這些建構函式。這在未來可能重新加入，但目前將從該模組中移除。

#### 與 `*const libc::c_char` 搭配使用

此模組現在提供兩個轉換函式，用於從 C 字串轉換為位元組切片，而不是使用 `CString` 來查看 `*const libc::c_char`。此函式的簽名類似於新的 `std::slice::from_raw_buf` 函式，並將使用指標本身的生命週期作為回傳切片生命週期的錨點。

這兩個函式解決了上述使用情境 (2)，即只需要檢查 C 字串的場景。由於 C 字串本質上只是一堆位元組，在 Rust 中會被解釋為 `u8` 切片。有了這兩個函式，以下所有函式也將被棄用：

* `std::str::from_c_str` — 此函式應以 `ffi::c_str_to_bytes` 加上 `str::from_utf8` 或 `str::from_utf8_unchecked` 其中之一來取代。
* `String::from_raw_buf` — 與 `from_c_str` 類似，每個步驟應逐一組合以執行所需的檢查。這需要使用 `ffi::c_str_to_bytes`、`str::from_utf8` 和 `.to_string()`。
* `String::from_raw_buf_len` — 應以與 `String::from_raw_buf` 相同的方式取代，但使用 `slice::from_raw_buf` 而非 `ffi`。

### 移除 `c_vec`

新的 `ffi` 模組解決了上述需求 (1) 和 (2)，但第三種使用情境目前尚未解決。這正是目前 `c_vec` 模組試圖解決的問題，但其方式有些臨時湊合。該型別的建構函式接受一個 `proc` 解構函式，在向量被丟棄時呼叫以允許自訂析構。更複雜的是，`CVec` 型別提供了一個預設建構函式，會對指標呼叫 `libc::free`。

在沒有自訂釋放函式的情況下轉移指標的所有權，對於函式庫來說通常是相當危險的操作。並非所有平台都支援在一個函式庫中 `malloc` 而在另一個函式庫中 `free` 的能力，這也通常被視為反模式。

在必要時建立一個帶有簡單 `Deref` 和 `Drop` 實作的自訂包裝結構體，對於此使用情境應已足夠，因此此 RFC 提議在沒有替代品的情況下移除整個 `c_vec` 模組。預期在 crates.io 上可能會出現用於以此方式與原始指標互通的工具 crate，屆時可再考慮是否納入標準函式庫。

### 與 C 字串搭配使用

上述設計已在[我的分支][branch]中實作，可以看到影響範圍。此變更的主要影響是 `to_c_str` 和 `with_c_str` 方法不再預設包含在 prelude 中，必須呼叫 `CString::from_*` 才能建立 C 字串。

[branch]: https://github.com/alexcrichton/rust/tree/cstr

## 缺點

* 每當 Rust 與 C 字串搭配使用時，很難避免初始長度計算所帶來的開銷。此處提供的所有型別都涉及預先計算 C 字串的長度，且沒有任何型別可以在不計算長度的情況下操作 C 字串。

* 隨著 `ToCStr` 特徵的移除，轉換為 `CString` 時可能會產生不必要的記憶體分配。例如，`Vec<u8>` 可以直接呼叫 `CString::from_vec` 來轉換，但更常見的做法可能是透過 `CString::from_slice`，導致不必要的分配。不過值得注意的是，使用 `ToCStr` 特徵時也必須記得呼叫 `into_c_str`，所以這並不一定有太大幫助。

* 此設計使操作 C 字串的人體工學有所降低。`CString::from_slice` 方法呼叫起來較繁瑣（與 `to_c_string` 相比），而直接從 `*const libc::c_char` 轉換的便利方法也被棄用，改為只支援轉換為切片。

## 替代方案

* 有一個[替代 RFC](https://github.com/rust-lang/rfcs/pull/435)，討論了延續目前 `c_str` 模組的整體設計，以及對其當前型別的精煉。

* `from_vec_unchecked` 函式可以做到完全不執行任何工作，而不是始終在末尾推入一個 0。

## 未解決的問題

* 在某些平台上，`libc::c_char` 不一定只有一個位元組，而這些型別依賴於此假設。目前尚不清楚這對模組設計的影響程度，以及這些平台的重要性為何。

* `CString` 上的 `*_with_nul` 函式是否有必要？
