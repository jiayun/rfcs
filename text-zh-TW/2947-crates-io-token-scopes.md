> 本文為 [RFC 2947](https://rust-lang.github.io/rfcs/2947-crates-io-token-scopes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

# crates.io token scopes RFC

- Feature Name: `crates_io_token_scopes`
- Start Date: 2020-06-24
- RFC PR: [rust-lang/rfcs#2947](https://github.com/rust-lang/rfcs/pull/2947)
- crates.io issue: [rust-lang/crates.io#5443](https://github.com/rust-lang/crates.io/issues/5443)

## 摘要
[summary]: #summary

本 RFC 提議為 crates.io 的 token 實作範疇（scopes）功能，讓使用者可以選擇該 token 被允許呼叫哪些端點，以及被允許影響哪些 crate。

## 動機
[motivation]: #motivation

雖然目前 crates.io API token 的實作對於在工作站上使用 `cargo` CLI 的開發者而言運作正常，但在 CI 情境下卻不夠理想，例如在推送 git 標籤後自動發布 crate 的場景。

實作有範疇限制的 token，可以讓使用者限制 token 能執行的操作，從而在自動化出現錯誤或 token 遭到洩漏時降低風險。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

在建立 token 時，使用者將被提示選擇該 token 所擁有的權限。將提供兩組相互獨立的範疇：token 被授權呼叫的端點，以及 token 被允許操作的 crate。

### 端點範疇

使用者可以選擇一個或多個端點範疇。本 RFC 提議新增以下端點範疇：

* **publish-new**：允許發布新的 crate
* **publish-update**：允許為使用者擁有的既有 crate 發布新版本
* **yank**：允許對使用者的 crate 既有版本執行 yank 或 unyank 操作
* **change-owners**：允許邀請新擁有者或移除既有擁有者
* **legacy**：允許存取 crates.io 上除了建立新 token 以外的所有端點，等同於在本 RFC 實作之前建立的 token。

未來可能會新增更多端點範疇，而無需另行撰寫專屬的 RFC。

在本 RFC 實作之前建立的 token 將預設為 legacy 範疇。

### Crate 範疇

使用者可以選擇透過定義 crate 範疇來限制 token 可以操作的 crate。

crate 範疇可以包含一個 crate 名稱模式的清單，token 只能與符合這些模式的 crate 互動。Crate 名稱模式可以是一般的 crate 名稱，也可以以 `*` 字元結尾，用來配對零個或多個字元。

例如，crate 名稱模式 `lazy_static` 只會讓 token 適用於對應的 crate，而 `serde*` 則允許 token 對任何現有或未來以 `serde` 開頭的 crate（包括 `serde` 本身）進行操作，但前提是使用者是這些 crate 的擁有者。

crate 範疇將允許存取所有現有和未來符合條件的 crate。當帶有 crate 範疇的 token 呼叫一個不與 crate 互動的端點時，crate 範疇將被忽略並授權該呼叫，除非受到端點範疇的限制（見上文）。

在本 RFC 實作之前建立的 token 將預設為空的 crate 範疇過濾器（等同於無限制）。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

端點範疇與 crate 範疇是兩個完全獨立的系統，可以互相獨立使用。

Token 範疇將完全在 crates.io 端實作，`cargo` 或其他替代登錄庫無需進行任何更改。

### 端點範疇

本 RFC 所提議的範疇允許存取以下端點：

| 端點                                       | 所需範疇           |
|--------------------------------------------|--------------------|
| `PUT /crates/new`（新 crate）              | **publish-new**    |
| `PUT /crates/new`（既有 crate）            | **publish-update** |
| `DELETE /crates/:crate_id/:version/yank`   | **yank**           |
| `PUT /crates/:crate_id/:version/unyank`    | **yank**           |
| `PUT /crates/:crate_id/owners`             | **change-owners**  |
| `DELETE /crates/:crate_id/owners`          | **change-owners**  |
| 除 `PUT /me/tokens` 以外的所有端點         | **legacy**         |

從某個範疇中移除端點，或將既有端點加入既有範疇，將被視為破壞性變更。只有在新建立端點的時候，才允許將其加入既有範疇，且必須是 crates.io 團隊認為該新端點不會授予超過該範疇既有端點所提供的更多權限的情況下，方可為之。

### Crate 範疇

模式將在每次 API 呼叫時進行評估，如果找不到符合的項目，請求將被拒絕。由於每次都會重新評估，crate 範疇也將允許與在 token 建立之後才發布的、符合條件的 crate 進行互動。

crate 範疇的檢查與 crate 的所有權是分開的：技術上允許與使用者並未擁有的 crate 互動的範疇，後端將予以接受，但如果該模式與使用者擁有的任何 crate 都不符合，則會顯示警告。

## 缺點
[drawbacks]: #drawbacks

在撰寫本 RFC 時，尚未發現任何已知缺點。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

端點範疇的另一種實作方式，是允許使用者直接選擇他們想要為 token 開放的每個端點，而無需一次選擇整個群組。這將帶來更細緻的粒度和可能更好的安全性，但會讓建立新 token 的使用者體驗變得更加複雜（需要做出更多選擇，並且需要了解 crates.io API）。

crate 範疇的另一種實作方式，是讓使用者在 UI 中直接選擇他們想要開放的 crate，而非撰寫模式。這對於擁有大量 crate 的使用者而言，建立 token 的難度會更高（在 RFC 作者看來，這類使用者比只有少數幾個 crate 的使用者更可能需要 crate 範疇），而且也無法允許在 token 建立之後才上傳的、符合模式的新 crate 被存取。

最後，另一種替代方案是什麼都不做，並鼓勵使用者為每組他們擁有的 crate 建立「機器帳號」。此方案的缺點在於，GitHub 的服務條款限制了單一人員可以擁有的帳號數量。

## 先前技術
[prior-art]: #prior-art

端點範疇系統深受 GitHub 的啟發，而提案的其餘部分則與 nuget 類似。以下是各主流套件登錄庫實作範疇的方式：

* [nuget]（.NET 生態系統的套件登錄庫）實作了三種端點範疇（發布新套件、發布新版本、下架套件），具有強制過期機制，並支援透過勾選方塊或定義單一 glob 模式來指定 token 適用的套件。
  [(文件)][nuget-docs]
* [npm]（JavaScript 的套件登錄庫）實作了二元的「唯讀」/「讀寫」權限模型，同時允許限制可存取 token 的 IP 範圍，但不允許限制 token 可以更改的套件。[(文件)][npm-docs]
* [pypi]（Python 的套件登錄庫）只實作了「上傳套件」權限，並允許將每個 token 的範疇限定為*單一*套件。[(文件)][pypi-docs]
* [rubygems]（Ruby 的套件登錄庫）和 [packagist]（PHP 的套件登錄庫）未對 API token 實作任何形式的範疇限制。

[nuget]: https://www.nuget.org/
[nuget-docs]: https://docs.microsoft.com/en-us/nuget/nuget-org/scoped-api-keys
[npm]: https://www.npmjs.com
[npm-docs]: https://docs.npmjs.com/creating-and-viewing-authentication-tokens
[pypi]: https://pypi.org
[pypi-docs]: https://pypi.org/help/#apitoken
[rubygems]: https://rubygems.org/
[packagist]: https://packagist.org/

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 是否有更多範疇值得從一開始就加以實作？
* crate 範疇在不與 crate 互動的端點上的目前行為是否最為恰當，或者擁有 crate 範疇的 token 應該阻止存取那些不操作 crate 的端點？

## 未來可能性
[future-possibilities]: #future-possibilities

crates.io 授權模型的未來擴充方向，可以是為 token 新增可選的過期機制，以便在 token 遭到洩漏時，能隨時間限制所造成的損害。

另一個擴充方向，可以是一個能以程式化方式建立短效 token 的 API 端點（類似於 AWS STS 對 AWS Access Keys 的做法），允許開發服務，為 CI 建置提供具有短暫過期時間的 token。此類 token 的範疇需要與父 token 的範疇相同或為其子集：本 RFC 應考慮這種使用情境，並避免實作會使此檢查變得困難的方案。

為了進一步提升 CI 環境的安全性，我們可以實作一個選項，要求對 token 所執行的操作進行額外的確認。例如，我們可以發送一封帶有連結的確認電子郵件，擁有者需要點擊該連結才能實際發布由 CI 上傳的 crate，從而防止任何使用竊取 token 進行的惡意操作。

為了消除對機器帳號的需求，未來的 RFC 可以提議新增由團隊擁有的 API token，授予對該團隊所有資源的存取權，並允許任何團隊成員撤銷這些 token。
