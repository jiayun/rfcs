> 本文為 [RFC 0840](https://rust-lang.github.io/rfcs/0840-no-panic-in-c-string.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: non_panicky_cstring
- Start Date: 2015-02-13
- RFC PR: [rust-lang/rfcs#840](https://github.com/rust-lang/rfcs/pull/840)
- Rust Issue: [rust-lang/rust#22470](https://github.com/rust-lang/rust/issues/22470)

## 摘要

移除 `CString::from_slice` 和 `CString::from_vec` 中的 panic，讓這些函式改為回傳 `Result`。

## 動機

> 當我在顫抖中沉思那令人心神崩潰的陰影時，
> 我知道我終於撬開了大地至深的恐怖之一——
> 那些來自外層虛空、無以名狀的腐蝕存在，
> 我們偶爾能在宇宙最遠的邊緣聽見牠們隱約的鬼魅抓撓聲，
> 然而我們有限的視野卻賜予了我們一份仁慈的免疫。
>
> — H. P. Lovecraft，<cite>The Lurking Fear</cite>

目前，從 Rust 位元組字串產生 `std::ffi::CString` 的函式，在輸入包含 NUL 位元組時會發生 panic。由於含有 NUL 的字串在實際使用中並不常見，開發者很容易忽略這個潛在的 panic，除非他們對這類非典型輸入進行測試。

當這個 panic 隱藏在使用一般 Rust 字串型別的 API 背後時，尤其難以察覺。請看以下範例：

```rust
fn set_text(text: &str) {
    let c_text = CString::from_slice(text.as_bytes());  // panic lurks here
    unsafe { ffi::set_text(c_text.as_ptr()) };
}
```

這個實作實際上對輸入字串施加了「不得含有內部 NUL 位元組」的限制，而這在純 Rust 中通常是允許的。此限制在函式簽名中並不明顯，需要在文件中加以說明。此外，程式碼的撰寫者可能根本不知道存在這個潛在的 panic。

Rust 函式庫在其他地方對失敗模式的慣例，傾向於將 panic 限制在程式設計師錯誤的情境下。用於驗證外部資料的函式應該回傳 `Result`，以便能夠妥善處理錯誤。

## 詳細設計

`CString::from_slice` 和 `CString::from_vec` 的回傳型別改為 `Result`：

```rust
impl CString {
    pub fn from_slice(s: &[u8]) -> Result<CString, NulError> { ... }
    pub fn from_vec(v: Vec<u8>) -> Result<CString, IntoCStrError> { ... }
}
```

錯誤型別 `NulError` 提供字串中第一個 NUL 位元組所在位置的資訊。`IntoCStrError` 包裝了 `NulError`，並額外提供已被移入 `CString::from_vec` 的 `Vec`。

另外提供 `std::error::FromError` 的實作，可將上述錯誤型別轉換為 `InvalidInput` 種類的 `std::io::Error`，便於在輸入處理程式碼中使用這些轉換函式。

## 概念驗證實作

本提案的變更已在 crates.io 專案 [c_string](https://github.com/mzabaluev/rust-c-str) 中實作，其中 `CString` 的對應型別命名為 `CStrBuf`。

## 缺點

在成功情況下需要從 `Result` 中取出資料，這稍嫌麻煩。不過，這也可以視為一個減速機制，促使開發者意識到潛在的失敗，並要求明確選擇如何處理。即使是最不優雅的方式——呼叫 `unwrap`——也能讓潛在的 panic 在程式碼中清晰可見。

## 替代方案

可以在現有函式旁新增不會 panic 的函式，例如 `from_slice_failing`。然而，在理由不充分的情況下新增函式會使 API 變得複雜；相較於新增函式變體，組合性的設計更為理想。更長的函式名稱加上較不方便的回傳值，可能會讓人不願使用較安全的函式。

也可以將會 panic 的函式分別更名為 `unpack_slice` 和 `unpack_vec`，以凸顯它們在概念上與 `unpack` 的相近性。

若保留 panic 行為，不知道輸入限制的程式碼可能會引入大量 DoS 攻擊或其他無法預見的線上故障。

## 未解決問題

無。
