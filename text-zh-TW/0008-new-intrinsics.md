> 本文為 [RFC 0008](https://rust-lang.github.io/rfcs/0008-new-intrinsics.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-03-14
- RFC PR: [rust-lang/rfcs#8](https://github.com/rust-lang/rfcs/pull/8)
- Rust Issue:

**注意：此 RFC 從未被實作，且已被廢止。該設計在未來或許仍有參考價值，但在實作之前，我們希望重新審視以確保其內容是最新的。**

## 摘要

目前 intrinsic 的運作方式迫使它們必須被包裝才能像一般函式一樣使用。因此，rustc 被迫內聯大量微小的 intrinsic 包裝函式，這對編譯時效能和無最佳化情況下的執行時效能都有負面影響。此提案透過移除 `"rust-intrinsic"` 外部 ABI 並重用 `"Rust"` ABI，改變 intrinsic 在語言中的呈現方式，使其與一般 Rust 函式行為一致。

## 動機

許多常用的 intrinsic，包括 `transmute`、`forget`、`init`、`uninit` 和 `move_val_init`，都是透過包裝函式來存取的，而這些包裝函式的唯一目的是將 intrinsic 呈現為一般函式。因此，rustc 被迫內聯大量微小的 intrinsic 包裝函式，這對編譯時效能和無最佳化情況下的執行時效能都有負面影響。

Intrinsic 的 ABI 名稱與 Rust 函式不同（`"rust-intrinsic"` 對比 `"Rust"`），儘管實際的 ABI 實作是相同的。因此，無法將 intrinsic 的值作為函式來使用：

```
// error: the type of transmute is `extern "rust-intrinsic" fn ...`
let transmute: fn(int) -> uint = intrinsics::transmute;
```

這種不一致性意味著我們無法直接將 intrinsic 作為公開 API 的一部分暴露出來。

## 詳細設計

`extern "Rust" fn` 已經等同於 `fn`，因此若 intrinsic 使用 `"Rust"` ABI，問題便迎刃而解。

在此方案下，intrinsic 將被宣告為 `extern "Rust"` 函式，並以 `#[lang = "..."]` 屬性標識為 intrinsic：

```
extern "Rust" {
    #[lang = "transmute"]
    fn transmute<T, U>(T) -> U;
}
```

編譯器將以與目前相同的方式對 intrinsic 進行型別檢查和轉譯。此外，當 trans 遇到被標記為 intrinsic 的 `"Rust"` extern 時，不會向 LLVM bitcode 發出函式宣告。

由於 intrinsic 將成為 lang item，它們將無法再被任意次數地重新宣告。這將需要對少量現有函式庫程式碼進行重構，並讓所有 intrinsic 透過公開的抽象層暴露出來。

目前，`"Rust"` 外部函式不可以是泛型的；此變更將需要一個特殊情況，允許 intrinsic 為泛型。

## 替代方案

1. 除了將 intrinsic 設為 lang item 之外，我們也可以建立一個稍微不同的機制，例如 `#[intrinsic]` 屬性，以繼續允許 intrinsic 被重新宣告。

2. 在使用 lang item 來識別 intrinsic 的同時，intrinsic lang item *可以* 被允許重新宣告。

3. 我們也可以讓 `"rust-intrinsic"` 強制轉換或以其他方式與 `"Rust"` extern 及一般 Rust 函式相同。

## 未解決的問題

無。
