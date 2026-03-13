> 本文為 [RFC 3289](https://rust-lang.github.io/rfcs/3289-source_replacement_ambiguity.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: source_replacement_ambiguity
- Start Date: 2022-07-05
- RFC PR: [rust-lang/rfcs#3289](https://github.com/rust-lang/rfcs/pull/3289)
- Tracking Issue: [rust-lang/cargo#10894](https://github.com/rust-lang/cargo/issues/10894)

## 摘要
[summary]: #summary

當 Cargo 對已進行來源替換（source-replaced）的 `crates-io` 執行 API 操作（`yank`/`login`/`publish` 等）時，要求使用者傳入 `--registry <NAME>` 以明確指定要使用的登錄庫（registry）。此外，確保 `crates-io` 的憑證（token）絕不會被傳送至替換登錄庫。

## 動機
[motivation]: #motivation

本 RFC 試圖解決幾個與來源替換相關的問題。

* 當 Cargo 執行 API 操作時，來源替換僅適用於 `crates-io`，而不適用於替代登錄庫，這是不一致的行為。
* 嘗試發布到已替換的 crates-io 時的[錯誤訊息](https://github.com/rust-lang/cargo/issues/6722)令人困惑，且除了暫時移除來源替換設定之外別無解決方法。
* 當對已替換的 `crates-io` 來源執行 `publish` 以外的 API 操作時，`crates-io` 的憑證會被傳送至替換登錄庫的 API，這是一個安全風險。
* 當獲取（fetching）已進行來源替換的已驗證替代登錄庫時，應使用哪組憑證並不明確（[RFC 3139][3139]）。

## 指南級別說明
[guide-level-explanation]: #guide-level-explanation

當 `crates-io` 來源被替換時，使用者在執行 API 操作時需要指定 `--registry <NAME>` 以消除歧義，明確要使用哪個登錄庫。否則，`cargo` 將會回報錯誤。

`cargo` 只會將特定登錄庫的憑證傳送至該登錄庫本身，不會傳送至其他登錄庫（即使設定了來源替換也是如此）。

當以登錄庫替換某個來源時，`replace-with` 鍵值可以參照 `[registries]` 表格中的登錄庫名稱。

### 範例情境

#### 本地來源替換（vendoring）
某個儲存庫（repository）有一個本地的 `.cargo/config.toml`，將所有來自 crates.io 的相依套件（dependencies）都 vendor 在本地。在儲存庫內進行獲取和編譯（build）時，會如預期地使用 vendor 的來源。

若使用者決定發布此 crate，`cargo publish --registry crates-io` 將會忽略來源替換並發布到 crates.io。

#### `crates-io` 鏡像登錄庫
某伺服器已設置為 crates.io 的完整鏡像。使用者在 `~/.cargo/config.toml` 中的 `[registries]` 表格設定了指向鏡像登錄庫的設定。該鏡像需要驗證才能存取（基於 [RFC 3139][3139]）。

使用者可以用 `cargo login --registry mirror` 登入鏡像。獲取和編譯時使用鏡像。

使用者決定將 crate 發布到 crates.io，並執行 `cargo login --registry crates-io` 登入 crates.io。來源替換被忽略，憑證被儲存。

接著，使用者執行 `cargo publish --registry crates-io` 發布到 crates.io。Cargo 在編譯和發布 crate 至 crates.io 時忽略來源替換。

## 參考級別說明
[reference-level-explanation]: #reference-level-explanation

### 變更 1：尊重 `--registry`
執行 API 操作（`login`、`logout`、`owner`、`publish`、`search`、`yank`）時，Cargo 始終使用 `--registry <NAME>` 所指定的登錄庫，而不使用來源替換。

### 變更 2：對已替換的 crates-io 回報錯誤
執行 API 操作（如上所定義）時，若以下**所有**條件均成立：
* `crates-io` 已被替換為遠端登錄庫（remote-registry）來源。
* 命令列引數 `--registry <NAME>` 不存在。
* 命令列引數 `--index <URL>` 不存在。
* `Cargo.toml` 的 manifest 鍵值 `publish = <NAME>` 未設定（僅適用於發布操作）。

則 `cargo` 回報錯誤：
```
error: crates-io is replaced: use `--registry replacement` or `--registry crates-io`
```

### 變更 3：憑證只傳送至對應的登錄庫
若 `crates-io` 來源被另一個遠端登錄庫替換，則 `crates-io` 的憑證絕不會傳送至替換登錄庫。這使 `crates-io` 與替代登錄庫的行為一致，並確保憑證只傳送至與之關聯的登錄庫。

### 變更 4：`[source]` 表格可以參照 `[registries]` 表格
`[source]` 表格中的 `replace-with` 鍵值可以參照 `[registries]` 表格中定義的登錄庫。

例如，以下設定是有效的：

```
[source.crates-io]
replace-with = "my-registry"

[registries.my-registry]
index = "https://my-registry-index/"
```

這是讓 `--registry <NAME>` 命令列引數能與來源替換的登錄庫搭配使用所必要的。它也允許為來源替換登錄庫指定額外的設定（例如憑證），而無需在 `[registries]` 和 `[source]` 表格之間重複設定。

## 缺點
[drawbacks]: #drawbacks

憑證傳送方式的行為有所改變，可能會破壞某些工作流程。

若某個 crates.io 鏡像的 `config.json` 中包含 `"api": "https://crates.io"`，則目前將 crates.io 憑證傳送至替換來源的機制可以正常運作，而此 RFC 將會破壞該機制。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 替代方案：對 API 操作忽略來源替換
對已替換的 `crates-io` 執行 API 操作時，`cargo` 在沒有額外引數的情況下忽略來源替換。這是目前替代登錄庫的運作方式。

若使用者想要使用替換後的登錄庫，可以傳入 `--registry <NAME>`，但不強制要求這樣做。

可以新增一個選項 `--respect-source-config`，讓 cargo 在 API 操作時遵循來源替換設定（類似於 `cargo vendor` 已有的機制）。

這對使用者而言可能過於令人困惑，因為它會悄悄地改變行為。本 RFC 提出的解決方案要求使用者在模糊情況下（crates-io 替換）明確指定要使用的登錄庫。

### 替代方案：禁止對已替換的來源執行 API 操作

對已替換的來源嘗試 API 操作將回報錯誤。使用者可以使用 `--registry crates-io` 明確繞過來源替換。
```
Error: <operation> is not supported on replaced source `crates-io-mirror`; use `--registry crates-io` for the original source
```

## 先前技術
[prior-art]: #prior-art

其他套件管理器似乎沒有來源替換功能。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

`--registry <NAME>` 命令列引數是否也應允許參照 `[source]` 表格中 `source` 的名稱？這樣做更有彈性，但也增加了可能不必要的複雜度。

Cargo 的測試依賴於替換 crates.io 來源並將 crates.io 憑證傳送至替換來源的能力。我們需要找到一種方法讓這些測試繼續正常運作。

## 未來可能性
[future-possibilities]: #future-possibilities

目前想不到任何方向。

[3139]: https://rust-lang.github.io/rfcs/3139-cargo-alternative-registry-auth.html
