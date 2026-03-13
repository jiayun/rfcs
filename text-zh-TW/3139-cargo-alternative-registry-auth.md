> 本文為 [RFC 3139](https://rust-lang.github.io/rfcs/3139-cargo-alternative-registry-auth.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: cargo_alternative_registry_auth
- Start Date: 2021-03-31
- RFC PR: [rust-lang/rfcs#3139](https://github.com/rust-lang/rfcs/pull/3139)
- Tracking Issue: [rust-lang/cargo#10474](https://github.com/rust-lang/cargo/issues/10474)

## 摘要

透過在套件庫索引的 `config.json` 中新增設定選項，讓 Cargo 在所有 API 請求、crate 下載及索引更新（使用 HTTP 時）中包含授權 token。

## 動機

組織需要一種安全發布和分發內部 Rust crate 的方式。目前可用的私有 crate 分發方式都十分笨拙：**git 儲存庫**在使用 `cargo update` 解析語意化版本相容的相依套件時效果不佳，且不支援套件庫 API。**替代套件庫**不支援私有存取，必須在防火牆後運作，或只能將憑證編碼到 URL 中。

目前有許多支援多種協議的套件管理器：Artifactory、AWS CodeArtifact、Azure Artifacts、GitHub Artifacts、Google Artifact Registry 以及 CloudSmith。然而，只有 CloudSmith 和 Artifactory 支援 Cargo，而且它們只能將憑證編碼在 URL 中，或允許匿名下載套件。本 RFC（尤其是與已通過的 http-registry RFC 結合後）將大幅降低在私有套件管理器上實作 Cargo 支援的難度。

## 指南層級說明

替代套件庫的營運者可在套件庫的 `config.json` 檔案中設定新的鍵 `auth-required = true`，這將使 Cargo 在所有 API 請求、crate 下載以及索引更新（若透過 HTTP）中包含 Authorization token。

```json
{
    "dl": "https://example.com/index/api/v1/crates",
    "api": "https://example.com/",
    "auth-required": true
}
```

若索引是透過 HTTP 使用 [RFC2789](https://github.com/rust-lang/rfcs/pull/2789) 托管，且 Cargo 在擷取 `config.json` 時收到 `HTTP 401` 錯誤，Cargo 將自動重新嘗試該請求並附上 Authorization token。

## 參考層級說明

套件庫索引中儲存的 [`config.json`](https://doc.rust-lang.org/cargo/reference/registries.html#index-format) 檔案將允許新增一個選填鍵 `auth-required`。當此鍵設為 `true` 時，授權 token 將隨對套件庫 API 的任何 HTTP 請求、crate 下載以及索引（若使用 http）一併傳送。若 Cargo 嘗試發出請求時沒有可用的 token，使用者將被提示執行 `cargo login --registry NAME` 來儲存 token。

授權 token 將以 HTTP 標頭的形式傳送，與目前 `publish` 或 `yank` 等操作的傳送方式完全相同：
```
Authorization: <token>
```

本 RFC 不規定或更改 Authorization Token 的格式。就本 RFC 而言，token 是不透明的；未指定任何特定格式或協議，第三方套件庫身份驗證不應假設支援任何特定格式。這包括共享密鑰 token，儘管 crates.io 以及現有的第三方套件庫發布支援目前支援此類 bearer token。未來的 RFC（例如 [RFC2789](https://github.com/rust-lang/rfcs/pull/3231)）可能會更新 token 所使用的格式和協議。

### 與 HTTP 套件庫的互動

已通過（但目前尚未實作）的 [RFC2789](https://github.com/rust-lang/rfcs/pull/2789) 讓 Cargo 能夠透過 HTTP 擷取索引。當從 HTTP 索引擷取 `config.json` 時，若 Cargo 收到 `HTTP 401` 回應，請求將重新嘗試並附上 Authorization 標頭。若沒有可用的授權 token，Cargo 會建議使用者執行 `cargo login` 來新增一個。來自套件庫伺服器的 `HTTP 401` 回應也可以包含 `X-Cargo-Token-Url: ` 標頭，以指定使用者應前往何處取得 token。在這種情況下，`cargo` 可以顯示更有幫助的訊息，例如「請將 https://example.com/token-url-from-header 上找到的 Token 貼到下方」。

### 安全性

若伺服器以 HTTP 重新導向回應，將會跟隨重新導向，但 Authorization 標頭*不會*傳送至重新導向目標。

### 與 `credential-process` 的互動

不穩定的 [credential-process](https://doc.rust-lang.org/nightly/cargo/reference/unstable.html#credential-process) 功能以套件庫 api url 作為憑證的鍵，而 api url 只有在從索引擷取 `config.json` 之後才能取得。若對索引的存取是透過授權 token 保護的，那麼 Cargo 在呼叫憑證處理程序之前將無法擷取 `config.json` 檔案。

例如，以下指令需要在儲存憑證之前從索引下載 `config.json`：
`cargo login --registry my-registry -Z http-registry -Z credential-process`

為了解決這個問題，credential process 功能將使用套件庫的*索引 url* 作為鍵，而非 *api url*。

由於 token 可能在單一 cargo 工作階段中被多次使用（例如更新索引 + 下載 crate），若 token 由 `credential-process` 提供，Cargo 應快取該 token，以避免重複呼叫 credential process。

### 依索引 URL 查找 Token

Cargo 並不總是知道套件庫的名稱，有時只知道索引 url。考慮以下情境：我們有兩個私有套件庫 A 和 B，A 允許已發布的 crate 相依於 B 中的 crate。當 cargo 建置這樣的 crate 時，該 crate 標準化後的 cargo.toml 檔案不會包含相依套件庫的名稱，只有其索引 URL。當 Cargo 需要查找 B 的授權 token 時，這就成了問題。

```
[dependencies.B]
version = "0.1"
registry-index = "https://index-url-for-registry-containing-b/"
```

`Cargo.lock` 檔案也只包含索引 url，而非套件庫名稱。

儲存在 'credentials' 檔案中的套件庫憑證是以套件庫名稱為鍵，而非索引 url。Cargo 會透過檢查所有（索引, token）配對來搜尋符合索引的 token。為了能透過索引 URL 明確地找到憑證，若兩個套件庫設定了相同的索引 URL，Cargo 將發出錯誤。這種透過索引 URL 尋找憑證的方式不支援基於環境變數的設定覆寫（因為 Cargo 不知道要查找哪個環境變數）。

### 命令列選項

支援 `--index <INDEX>` 命令列選項（用於使用設定檔以外的套件庫）的 Cargo 指令（例如 `install` 或 `search`）將獲得一個 `--token <TOKEN>` 命令列選項（類似今日的 `publish`）。若給定 `--token <TOKEN>` 命令列選項，所提供的授權 token 將隨請求一併傳送。

## 先前技術

[prior-art]: #prior-art

擬議中的 **private-registry-auth** RFC [也提出](https://github.com/jdemilledt/rfcs/blob/master/text/0000-private-registry-auth.md)隨所有請求傳送授權 token，但缺乏細節。

**NuGet** 首先嘗試匿名存取索引，然後嘗試呼叫憑證輔助程式，最後提示身份驗證。

**NPM** 使用本地設定鍵 [`always-auth`](https://docs.npmjs.com/cli/v7/using-npm/config#always-auth)。當設為 `true` 時，授權 token 將隨所有請求傳送。

**Gradle / Maven（Java）**對私有套件儲存庫使用[本地設定選項](https://docs.gradle.org/current/dsl/org.gradle.api.artifacts.repositories.MavenArtifactRepository.html)，使得 authorization 標頭隨之傳送。

**git** 首先嘗試在不驗證身份的情況下擷取。若伺服器回傳 HTTP 401，git 將傳送使用者名稱和密碼（如果有的話），或呼叫已設定的[憑證輔助程式](https://git-scm.com/book/en/v2/Git-Tools-Credential-Storage)。

## 缺點

[drawbacks]: #drawbacks

* 透過 `git` 下載索引時，沒有好的方式新增 authorization 標頭，因此索引授權將繼續由 `git` 處理，直到 http-registry RFC 完成為止。
* 需要對不穩定的 `credential-process` 功能進行破壞性變更，如上方「與 `credential-process` 的互動」所述。

## 原理與替代方案

[rationale-and-alternatives]: #rationale-and-alternatives

此設計為 cargo 提供了一種簡單的機制來向套件庫傳送 authorization 標頭，其運作方式與其他套件管理器類似。此外，它也可以與 [RFC2789](https://github.com/rust-lang/rfcs/pull/2789) 結合，透過 HTTP 提供索引，包括使用具有基本身份驗證的標準 web 伺服器，因為 `token` 可以設為 `Basic <base64_encoded_credentials>`。

### 替代方案：

* 不在 `config.json` 或 `[registries]` 表格中新增任何設定選項，而是對所有情況都依賴自動偵測方式：首先嘗試未驗證身份的請求，然後在 HTTP 401 時重試並附上 token。這帶來更高的風險，即 token 可能在伺服器並未預期的情況下被傳送，但可以避免為套件庫營運者提供設定選項。這也需要更多 HTTP 請求，因為每種類型的請求都需要先在不附 token 的情況下嘗試。
* 不在 `config.json` 中新增設定選項，而僅依賴 `[registries]` 表格中的本地設定。這避免了自動偵測，但需要使用者進行設定，可能設定不正確或遺漏。

## 未解決問題

[unresolved-questions]: #unresolved-questions

* 套件庫是否需要更細粒度的開關來控制哪些 API 指令需要身份驗證？

## 未來可能性

[future-possibilities]: #future-possibilities

### Credential Process

`credential-process` 功能可以擴展以支援產生 token，而不僅僅是儲存它們。這將進一步提升安全性，並允許額外的功能，例如 2FA 提示。

### 基於 git 的套件庫的身份驗證

私有套件庫可能希望使用相同的 Authorization 標頭來對基於 git 的索引進行 `https` 身份驗證，而不是讓 git 處理身份驗證。

這可以透過在 `[registries]` 表格中新增本地設定鍵 `cargo-handles-auth = true` 來啟用。`libgit2` 和 `git` 命令列都有包含額外標頭的機制，可用於傳遞 Authorization 標頭。

```toml
[registries]
my-registry = { index = "sparse+https://example.com/index", cargo-handles-auth = true }
```

使用 http sparse 索引很可能是私有套件庫的首選路徑，因為它避免了 git 協議的複雜性。
