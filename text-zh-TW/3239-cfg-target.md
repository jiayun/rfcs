> 本文為 [RFC 3239](https://rust-lang.github.io/rfcs/3239-cfg-target.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cfg-target`
- Start Date: 2020-09-27
- RFC PR: [rust-lang/rfcs#3239](https://github.com/rust-lang/rfcs/pull/3239)
- Rust Issue: [rust-lang/rust#96901](https://github.com/rust-lang/rust/issues/96901)

## 此 RFC 先前已獲批准，但其中一部分後來**撤回**

`cfg(target = "...")` 條件編譯鍵先前已獲批准，但後來被撤回。詳情請見 [摘要留言]。

[摘要留言]: https://github.com/rust-lang/rust/pull/96909#issuecomment-1148979831

## 摘要
[summary]: #summary

本提案提出一個新的 `cfg`：`target`，用於匹配完整的目標三元組字串（例如 `arm-unknown-linux-gnueabihf`）。同時新增一個 `CARGO_CFG_TARGET` 環境變數，以與其他 `CARGO_CFG_*` 變數保持一致。

此外，本提案還提出一個簡寫語法 `cfg(target(...))`，用於一次匹配目標字串的多個元件。

## 動機
[motivation]: #motivation

若要針對特定目標使用 `#[cfg]`，需要撰寫一個 `build.rs` 腳本，根據 `TARGET` 環境變數發出自訂的 `cfg`。新增建置腳本會增加編譯時間，並使 crate 與某些建置系統不相容。

否則，就必須個別指定所有可用的元件：`target_arch`、`target_vendor`、`target_os`、`target_env` 和 `target_abi`。這可能非常繁瑣。請注意，目前無法針對目標 ABI 使用 `#[cfg]`，因此仍需要 `build.rs` 才能匹配所有目標元件。

## 指南級別說明
[guide-level-explanation]: #guide-level-explanation

此功能的行為類似現有的 `target_*` 配置（`target_feature` 除外），但可匹配所有元件。

```rust
#[cfg(target = "x86_64-apple-ios-macabi")]
mod mac_catalyst;
```

這也包括 `#[cfg_attr(target = "...", attr)]`。

此外，它還支援在新的 `target` 屬性中指定各個 `target_*`，如下所示：

```rust
// 例如，我們可以將以下寫法：
#[cfg(all(target_os = "linux", target_arch = "arm"))]
// 改寫為：
#[cfg(target(os = "linux", arch = "arm"))]
```

## 參考級別說明
[reference-level-explanation]: #reference-level-explanation

`target` 是一個鍵值選項，以目標的 Rust 三元組設定一次。

範例值：

- `"aarch64-apple-darwin"`
- `"arm-unknown-linux-gnueabihf"`
- `"x86_64-apple-ios-macabi"`
- `"x86_64-pc-windows-gnu"`
- `"x86_64-pc-windows-msvc"`
- `"x86_64-unknown-linux-gnu"`

### 含屬性的 target 語意

`#[cfg(target(os = "linux))]` 的簡寫形式會展開，且完全等同於 `#[cfg(target_os = "linux")]`（`arch` 及其他潛在屬性亦同）。

## 缺點
[drawbacks]: #drawbacks

- 針對特定目標進行配置可能過於嚴格，可能導致某些 `#[cfg]` 遺漏略有差異的相似配置。

  例如：`aarch64-unknown-none` 不會匹配 `aarch64-unknown-none-softfloat`，但人們可能希望涵蓋 ABI 變體。同樣的顧慮也適用於目標廠商。

  一個潛在的解決方案是允許 glob 匹配（例如 `aarch64-unknown-none*`），但這不在本提案的範圍內，因為目前其他 `#[cfg]` 中也未使用此功能。

- `CARGO_CFG_TARGET` 環境變數與現有的 `TARGET` 重複。然而，加入它能與其他 `CARGO_CFG_*` 變數保持一致。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

我們可以保留現有的變通方法，在 `build.rs` 腳本中檢查 `TARGET` 環境變數。然而，這會增加編譯時間，並使 crate 與某些建置系統不相容。

## 先前技術
[prior-art]: #prior-art

- [目標元件配置](https://doc.rust-lang.org/reference/conditional-compilation.html#set-configuration-options)：`target_arch`、`target_vendor`、`target_os` 和 `target_env`。

- `TARGET` 和 `CARGO_CFG_TARGET_*` [用於 `build.rs` 的環境變數](https://doc.rust-lang.org/cargo/reference/environment-variables.html#environment-variables-cargo-sets-for-build-scripts)。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 我們如何確保專案不會遺漏與此功能所 `#[cfg]` 的配置相似的其他配置？或許應該將此作為一個預設關閉的 Clippy lint 加入。

## 未來可能性
[future-possibilities]: #future-possibilities

這將允許針對特定目標 ABI（例如 `macabi`、`eabihf`）使用 `#[cfg]`。然而，這並非本提案的動機，應另行處理。
