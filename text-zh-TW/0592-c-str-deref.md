> 本文為 [RFC 0592](https://rust-lang.github.io/rfcs/0592-c-str-deref.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-17
- RFC PR: [rust-lang/rfcs#592](https://github.com/rust-lang/rfcs/pull/592)
- Rust Issue: [rust-lang/rust#22469](https://github.com/rust-lang/rust/issues/22469)

## 摘要

讓 `CString` 解參考（dereference）為一個標記型別 `CStr`，用以表示以空字元（null）結尾的字串資料。

```rust
// Type-checked to only accept C strings
fn safe_puts(s: &CStr) {
    unsafe { libc::puts(s.as_ptr()) };
}

fn main() {
    let s = CString::from_slice("A Rust string");
    safe_puts(s);
}
```

## 動機

`std::ffi::CString` 型別用於將字串資料準備成以空字元結尾的形式，以便傳遞給 FFI 函式。此型別會解參考為一個 DST，即 `[libc::c_char]`。然而，切片（slice）型別並不適合用來表示借用的 C 字串資料，原因如下：

1. 切片無法在編譯（compile）時期表達 C 字串的不變條件（invariant）。
   包裝 FFI 函式的安全介面無法直接接受切片參考（reference），必須進行動態檢查（當預期為以空字元結尾的切片時），或是在內部建立一個暫時的 `CString`（此時必須傳入不含內部 NUL 字元的純 Rust 切片）。
2. 已分配的 `CString` 緩衝區並非借用 C 字串資料的唯一來源。具體而言，應該能夠以不安全（unsafe）且零額外開銷（zero overhead）的方式，將一個裸指標（raw pointer）解讀為指向以空字元結尾字串的參考，使得該參考之後可以安全使用。然而，為了建構一個切片（或包裝切片的動態大小新型別），必須先確定其長度，而這對於只會接收薄指標（thin pointer）的 FFI 函式來說是多餘的。另一個常見的資料來源是字串與位元組字串字面量（literal）：如果靜態字串已以空字元結尾，就應該有辦法在不透過 `CString` 進行中間分配的情況下將其傳遞給 FFI 函式。

其他模組已建立了擁有型別（owned type）與借用型別（borrowed type）成對的模式（參見例如
[path reform](https://github.com/rust-lang/rfcs/pull/474)），
因此讓 `CString` 擁有對應的借用型別是合理的做法。

## 詳細設計

本提案引入 `CStr`，一個用以表示以空字元結尾字串的型別。此型別不實作（implement） `Sized`、`Copy` 或 `Clone`。對 `CStr` 的參考只能透過解參考 `CString` 或下文所描述的少數輔助方法安全地取得。`CStr` 的值不應提供大小資訊，因為有意在日後將 `CStr` 轉換為[非大小型別（unsized type）](https://github.com/rust-lang/rfcs/issues/813)，待該提案確定後再行決定。

### 階段一：CStr，一個有重量問題的 DST

由於目前的 Rust 沒有非 DST 的非大小型別，在此階段 `CStr` 被定義為字元切片的新型別（newtype）：

```rust
#[repr(C)]
pub struct CStr {
    chars: [libc::c_char]
}

impl CStr {
    pub fn as_ptr(&self) -> *const libc::c_char {
        self.chars.as_ptr()
    }
}
```

`CString` 改為解參考為 `CStr`：

```rust
impl Deref for CString {
    type Target = CStr;
    fn deref(&self) -> &CStr { ... }
}
```

在實作（implementation）上，`CStr` 的值需要一個長度供內部切片使用。本 RFC 不保證該長度等於字串的長度，也不保證其為任何適合安全使用的特定值。

### 階段二：非大小的 CStr

若日後以某種方式啟用了非大小型別，`CStr` 的定義將改為具有靜態大小內容的非大小型別。本 RFC 的作者認為，這對於安全使用 `CStr` 的程式碼不會造成破壞性變更。考慮到這個未來的改變，建議避免任何依賴 `CStr` 內部表示的不安全程式碼。

### 回傳 C 字串

當 FFI 函式回傳（return）一個指向非擁有（non-owned）C 字串的指標（pointer）時，將回傳的字串安全地包裝為「薄（thin）」的 `&CStr` 可能比預先掃描成切片更為理想。為此，應新增從裸指標（raw pointer）轉換的方式（生命週期（lifetime）依[既有慣例](https://github.com/rust-lang/rfcs/pull/556)推斷）：
```rust
impl CStr {
    pub unsafe fn from_ptr<'a>(ptr: *const libc::c_char) -> &'a CStr {
        ...
    }
}
```

為了從 `CStr` 參考取得切片，提供了 `to_bytes` 方法。此名稱優於 `as_bytes`，以反映計算長度的線性開銷。
```rust
impl CStr {
    pub fn to_bytes(&self) -> &[u8] { ... }
    pub fn to_bytes_with_nul(&self) -> &[u8] { ... }
}
```

有一個稍顯奇特的結果：透過自動解參考（auto-dereferencing）對 `CString` 呼叫 `to_bytes` 雖然合法，但會造成浪費。

### 移除 c_str_to_bytes

函式 `c_str_to_bytes` 和 `c_str_to_bytes_with_nul` 由於其生命週期語義存在問題，將被棄用並最終移除，改以上述函式的組合取代：`c_str_to_bytes(&ptr)` 改為 `CStr::from_ptr(ptr).to_bytes()`。

### 概念驗證

上述介面變更已在 crate [c_string](https://github.com/mzabaluev/rust-c-str) 中實作。

## 缺點

變更解參考目標型別是對 `CString` 的又一次破壞性變更。實際上，從 `CString` 借用的主要目的是透過 `.as_ptr()` 取得裸指標；對於只執行此操作且未在型別標註、參數（parameter）簽章等處暴露切片的程式碼而言，此變更不應造成破壞，因為 `CStr` 同樣提供了這個方法。

讓解參考目標成為非大小型別（unsized）會捨棄 `CString` 內建的長度資訊，使其作為位元組容器的用途降低。這一點的反駁是：核心函式庫（library）中已有通用的位元組容器，而 `CString` 的目的是為了滿足將字串資料從 Rust 傳遞給 C 風格 API 的特定需求。

## 替代方案

若本提案的增強功能或其他等效設施未被採納，Rust 使用者可以轉向第三方函式庫（library）以獲得處理 C 字串時更好的便利性與安全性。這可能導致公開 API 中出現大量不相容的輔助型別，直到某個主流的事實標準解決方案確立為止。

## 未解決的問題

是否需要 `Cow`？
