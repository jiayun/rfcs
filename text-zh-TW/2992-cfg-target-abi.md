> 本文為 [RFC 2992](https://rust-lang.github.io/rfcs/2992-cfg-target-abi.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cfg-target-abi`
- Start Date: 2020-09-27
- RFC PR: [rust-lang/rfcs#2992](https://github.com/rust-lang/rfcs/pull/2992)
- Rust Issue: [rust-lang/rust#80970](https://github.com/rust-lang/rust/issues/80970)

## 摘要
[summary]: #summary

本提案新增一個 `cfg`：`target_abi`，用於指定目標平台的[應用程式二進位介面（ABI）][abi]的特定面向。同時新增 `CARGO_CFG_TARGET_ABI` 環境變數，以與其他 `CARGO_CFG_TARGET_*` 變數保持一致。

## 動機
[motivation]: #motivation

某些目標平台僅以 ABI 作為區分依據。例如：`ios` 作業系統搭配 `macabi` ABI 代表以 Mac Catalyst（macOS 上的 iOS）為目標。非 `macabi` 的 `x86_64-apple-ios` 目標並非用於 Mac Catalyst，而是用於 iOS 模擬器，兩者是截然不同的環境。

目前若不撰寫 `build.rs` 腳本，以 `TARGET` 環境變數來輸出自訂 `cfg`，就無法針對特定目標 ABI 使用 `#[cfg]`。這並不理想，原因如下：

- 新增建置腳本會增加編譯時間，並使 crate 與某些建置系統不相容。

- 檢查 `TARGET` 容易出錯，主要是因為 ABI 通常緊接在 `target_env` 後方且沒有分隔符。

## 使用者導向說明
[guide-level-explanation]: #guide-level-explanation

此功能的使用方式與[現有的 `target_*` 設定][cfg-options]相同。

舉例來說：若某個模組包含 [Apple AppKit](https://developer.apple.com/documentation/appkit) 的綁定，可以使用此功能確保該模組在以一般 macOS 和 Mac Catalyst 為目標時可用。

```rust
#[cfg(any(
    target_os = "macos",
    all(
        target_os = "ios",
        target_abi = "macabi",
    ),
))]
pub mod app_kit;
```

此設定選項也可作為 `#[cfg_attr(target_abi = "...", attr)]` 使用。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

`target_abi` 是一個鍵值選項，以目標平台的 ABI 進行一次性設定。其值類似於平台目標三元組的第四個元素，通常位於 `target_env` 值之後。嵌入式 ABI（如 `gnueabihf`）會將 `target_env` 定義為 `"gnu"`，並將 `target_abi` 定義為 `"eabihf"`。

範例值：

- `""`
- `"abi64"`
- `"eabi"`
- `"eabihf"`
- `"macabi"`

## 缺點
[drawbacks]: #drawbacks

- 編譯器需要追蹤額外的元資料。

- 與其他 `cfg` 一樣，此選項可在建置時被修改為與實際目標不符的值。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

我們可以保留現有的替代方案，即在 `build.rs` 腳本中檢查 `TARGET` 環境變數。然而，這並不理想，原因如下：

- 新增建置腳本會增加編譯時間，並使 crate 與某些建置系統不相容。

- 檢查 `TARGET` 容易出錯，主要是因為 ABI 通常緊接在 `target_env` 後方且沒有分隔符。

## 先前技藝
[prior-art]: #prior-art

- [目標元件設定][cfg-options]：`target_arch`、`target_vendor`、`target_os` 與 `target_env`。

- `CARGO_CFG_TARGET_*`
  [`build.rs` 的環境變數](https://doc.rust-lang.org/cargo/reference/environment-variables.html#environment-variables-cargo-sets-for-build-scripts)。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無。

## 未來可能性
[future-possibilities]: #future-possibilities

無。

[abi]: https://en.wikipedia.org/wiki/Application_binary_interface
[cfg-options]: https://doc.rust-lang.org/reference/conditional-compilation.html#set-configuration-options
