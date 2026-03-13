> 本文為 [RFC 2521](https://rust-lang.github.io/rfcs/2521-c_void-reunification.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `c_void_reunification`
- Start Date: 2018-08-02
- RFC PR: [rust-lang/rfcs#2521](https://github.com/rust-lang/rfcs/pull/2521)
- Rust Issue: [rust-lang/rust#53856](https://github.com/rust-lang/rust/issues/53856)

## 摘要
[summary]: #summary

透過將 `std::os::raw::c_void` 和 `libc::c_void` 都改為 libcore 中某個定義的重新匯出（re-export），來統一這兩者。


## 動機
[motivation]: #motivation

`std::os::raw::c_void` 和 `libc::c_void` 是不同的型別：

```rust
extern crate libc;

fn allocate_something() -> *mut std::os::raw::c_void {
    unimplemented!()
}

fn foo() {
    let something = allocate_something();
    // ...
    libc::free(something)
}
```
```rust
error[E0308]: mismatched types
  --> a.rs:10:16
   |
10 |     libc::free(something)
   |                ^^^^^^^^^ expected enum `libc::c_void`, found enum `std::os::raw::c_void`
   |
   = note: expected type `*mut libc::c_void`
              found type `*mut std::os::raw::c_void`

error: aborting due to previous error
```

這樣的設計沒有任何充分理由，上述程式應該能夠正常編譯。

請注意，對其他 `c_*` 型別而言，擁有各自獨立的定義並不會造成太大問題，因為它們是 `type` 別名。例如，`c_int` *就是* `i32`，而擁有相同定義的不同別名在型別系統中是相容的。然而，`c_void` 目前是以 `enum` 的形式定義的（大小為 1 個位元組，且變體（variants）是半私有的），而兩個擁有相同定義的 `enum` 型別仍然是不同的型別。

關於這個問題已有大量討論：

* [Issue #31536：std 的 `c_void` 和 libc 的 `c_void` 是不同型別](https://github.com/rust-lang/rust/issues/31536)
* [Internals #3268：解決 `std::os::raw::c_void`](https://internals.rust-lang.org/t/solve-std-os-raw-c-void/3268)
* [Issue #36193：將 std::os::raw 移至 libcore？](https://github.com/rust-lang/rust/issues/36193)
* [RFC #1783：為基本 C 型別建立獨立的 libc_types crate](https://github.com/rust-lang/rfcs/pull/1783)
* [Issue #47027：std::os::raw 中的型別應與 libc crate 相同](https://github.com/rust-lang/rust/issues/47027)
* [Internals #8086：在 core 中複製 std::os::raw？](https://internals.rust-lang.org/t/duplicate-std-raw-in-core/8086)
* [PR #52839：將 std::os::raw 移至 core](https://github.com/rust-lang/rust/pull/52839)


## 指南級說明
[guide-level-explanation]: #guide-level-explanation

在本 RFC 於標準函式庫和 `libc` crate 中都完成實作之後，`std::os::raw::c_void` 和 `libc::c_void` 將成為同一個型別的兩種命名方式。

若兩個相互獨立的函式庫都提供了涉及 `void*` 指標的 C 函式 FFI 繫結（bindings），其中一個可能使用 `std`，另一個可能使用 `libc` 來存取 `c_void` 型別，以便在各自的公開 API 中公開 `*mut c_void`。現在，從一個函式庫回傳的指標可以直接傳遞給另一個函式庫，而無需使用 `as` 進行指標轉型。

`#![no_std]` crate 現在也可以透過 `core::ffi::c_void` 來存取同一個型別。


## 參考級說明
[reference-level-explanation]: #reference-level-explanation

在標準函式庫中：

* 建立新的 `core::ffi` 模組。
* 將 `c_void` 的 `enum` 定義移至該模組。
* 在 `c_void` 原本的位置（`std::os::raw`），以 `pub use` 重新匯出取代之。
* 為了保持 `core` 與 `std` 之間的一致性，同時在 `std::ffi::c_void` 加入類似的 `pub use` 重新匯出。
  （請注意，`std::ffi` 模組已存在。）

在上述變更進入 Nightly 之後，對 `libc` crate 進行以下調整：

* 新增一個建置腳本（build script），用於偵測 `core::ffi::c_void` 是否存在
  （例如，透過以類似
  `#![crate_type = "lib"] #![no_std] pub use core::ffi::c_void;` 的臨時檔案執行 `$RUSTC`），
  並依條件為函式庫設定編譯旗標。
* 在函式庫中，根據該旗標是否存在，
  將 `c_void` 設定為 `pub use core::ffi::c_void;` 或保留其目前的 `enum` 定義，
  以維持對舊版 Rust 的相容性。


## 缺點
[drawbacks]: #drawbacks

對於以下列方式實作自訂特徵的使用者，此提案是一個破壞性變更（breaking change）：

```rust
trait VoidPointerExt {…}
impl VoidPointerExt for *mut std::os::raw::c_void {…}
impl VoidPointerExt for *mut libc::c_void {…}
```

由於兩個 `c_void` 型別被統一，這兩個 `impl` 將會重疊並導致編譯失敗。

希望這類破壞性影響足夠罕見，以便我們能夠妥善處理。
可以透過 Crater 來評估其罕見程度，方式如下：

* 若 Crater 尚未支援，可新增支援，讓其在每個受測的根 `Cargo.toml` 中加入 `[patch.crates-io]` 區段，
  以便在測試時同時使用修補過的 `libc` crate 和修補過的 Rust。

* 或者，在 Rust 端的變更落地之前，投機性地先在 `libc` 中落地並發布至 crates.io。


## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

`libc` 無法重新匯出 `std::os::raw::c_void`，
因為這樣做會破壞對 `#![no_std]` 的相容性。

[RFC #1783](https://github.com/rust-lang/rfcs/pull/1783) 提議在標準函式庫發行版中新增一個專門存放 C 相容型別的新 crate。
`std` 和 `libc` 都將依賴此 crate。

這個提議的背景，似乎是因為有人對於在 libcore 中放置依賴作業系統的定義
（例如 `c_long`）感到猶豫。
這項顧慮並不適用於 `c_void`，因為其定義與目標平台無關。
不過，也有人對於為這麼少的功能建立一個完整的 crate 感到抗拒。

該 RFC 最終以如下說明被關閉/推遲：

> 目前的共識是提供一種標準方式來產生
> 「未知的不透明型別」（即更好的 c_void），可能沿用
> [#1861](https://github.com/rust-lang/rfcs/pull/1861) 的方向進行

RFC 1861 的 `extern` 型別目前正在實作中，但這些型別是 `!Sized` 的。
將 `c_void` 從 `Sized` 改為 `!Sized` 將是一個重大的破壞性變更：
例如，`ptr::null::<c_void>()` 和 `<*mut c_void>::offset(n)` 將無法再使用。

我們可以棄用（deprecated）`c_void` 並以一個新命名的 extern 型別取代它，
但強迫整個生態系進行這樣的遷移，為了這個理論上的優雅性而付出如此高昂的代價，似乎並不值得。
此外，這仍然會是一個名義型別（nominal type）。
若這個新型別要同時存在於 `libc` 和 `std` 中，
它同樣必須放在 `core` 中。


## 未解決的問題
[unresolved-questions]: #unresolved-questions

`c_void` 在 libcore 中的適當位置為何？

本 RFC 提議使用 `core::ffi` 而非 `core::os::raw`，
理由是 C 相容型別被放在 `std::os::raw` 中是不恰當的。
`std::os` 文件中描述其為「作業系統特定功能」，
但 `std::os::raw` 目前所有可用的內容都是關於與 C 的互通性（interoperability），
而非作業系統功能。
（儘管 `c_char`、`c_long` 和 `c_ulong` 的確切定義確實會依目標作業系統而有所不同。）
FFI 代表「外部函式介面」（Foreign Function Interface），用於呼叫或被其他語言（如 C）的函式所呼叫。
因此，對於 C 型別而言，`ffi` 模組似乎比 `os` 更為合適，而且它在 `std` 中已存在。

沿著此邏輯推論，
也許 `std::os::raw` 的其餘部分也應移至 `std::ffi`，
而原模組最終被棄用。
這一點留待未來的 RFC 處理。

本 RFC 並未針對 `c_void` 以外的 C 型別提議任何移至 libcore 的變更。

儘管在先前的討論中，有些人表達了希望在不連結至 C 執行時期函式庫（`libc` crate 會進行連結）或不依賴 `std` 的情況下使用 C 相容型別的願望。
此使用案例同樣留待未來的提案或 RFC 處理。
