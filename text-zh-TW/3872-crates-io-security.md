> 本文為 [RFC 3872](https://rust-lang.github.io/rfcs/3872-crates-io-security.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: crates-io-security
- Start Date: 2025-10-27
- RFC PR: [rust-lang/rfcs#3872](https://github.com/rust-lang/rfcs/pull/3872)
- Rust Issue: [rust-lang/crates.io#12507](https://github.com/rust-lang/crates.io/issues/12507)

## 摘要

[summary]: #summary

本 RFC 提議 crates.io 應根據 RustSec 安全公告資料庫，提供關於漏洞與不健全 API 介面的相關資訊。

## 動機

[motivation]: #motivation

crates.io 對 Rust 開發者而言扮演著函式庫套件探索機制的角色之一。因此，使用者能夠快速評估特定 crate 的品質至關重要，包括不健全程式碼/API 或已知漏洞等安全性考量。RustSec 安全公告資料庫是針對 Rust crate 精心策劃的安全公告資料庫，追蹤已知漏洞、不健全程式碼以及 crate 的維護狀態。

Rust 生態系統有著使用小型、專注且目標明確之 crate 的文化。因此，許多 Rust 專案擁有大量相依套件，這增加了透過相依套件供應鏈在最終成品中引入問題的風險。惡意 crate（或 crate 版本）是這些風險的其中一個例子；crates.io 團隊會在發現後將其刪除來處理此類問題。

本 RFC 主要關注非蓄意的漏洞與不健全 API。Java 生態系統中的一個例子是廣受歡迎的 Log4j 日誌函式庫中的 [Log4Shell] 漏洞，當一個廣泛使用的套件使受影響的服務暴露於遠端程式碼執行攻擊之下。

開放原始碼安全基金會（OpenSSF）列舉了[套件儲存庫安全原則][Principles for Package Repository Security]；雖然 crates.io 已涵蓋其中許多原則，但其中一項為：

> 套件儲存庫會在套件儲存庫 UI 中警告相依套件中已知的安全漏洞。

RustSec 安全公告資料庫工具已支援以 OSV 格式匯出公告。目前，crates.io 不顯示任何關於特定 crate 已知漏洞或不健全 API 的資訊。如何在專案相依圖中最有效地呈現這些資訊是一個更複雜的問題，超出本 RFC 的範圍（但請參見未來展望）。

[Log4Shell]: https://en.wikipedia.org/wiki/Log4j#Log4Shell_vulnerability
[Principles for Package Repository Security]: https://repos.openssf.org/principles-for-package-repository-security.html

## 指南級說明

[guide-level-explanation]: #guide-level-explanation

crates.io 網站將顯示已知漏洞與不健全 API 的相關資訊。雖然這些資訊今日已可透過 RustSec 網站取得（包括可被工具自動取用的資料流），但將這些資訊直接呈現於 crates.io 上，將使其對更廣泛的受眾更易取得且更具可見性。

我們希望傳達 crate 安全狀態的快速概覽，讓使用者能在是否於專案中使用該 crate 上做出知情決策。應特別注意確保過去漏洞的存在本身不會對 crate 的感知品質造成負面影響；非常受歡迎的 crate 單純因其受歡迎程度和受到的審查量，更有可能被回報漏洞。

例如，UI 可能如下所示：

> 在 crate 頁面新增一個「安全性」標籤頁。如果目前選定的版本有已知漏洞，該標籤頁可能會被醒目標示。無論 crate 是否有現有公告，安全性標籤頁都將存在。開啟 crate 的安全性標籤頁應顯示影響該 crate 的公告列表，包括問題摘要、受影響版本列表以及更多資訊的連結。

crates.io UI 中公告的呈現方式將根據可用資料和使用者回饋隨時間演進。本 RFC 不強制規定特定的 UI 設計。

## 參考級說明

[reference-level-explanation]: #reference-level-explanation

RustSec 專案發布了多個 Rust crate，可用於解析和查詢安全公告資料庫，這些 crate 可在 crates.io 程式碼庫中重複使用。目前，crates.io 僅在 UI 中顯示公告；我們不會新增用於查詢 RustSec 公告的 API。希望取用此資料的下游使用者可以直接使用 RustSec crate 和 [advisory-db 儲存庫][advisory-db repository]。

[advisory-db repository]: https://github.com/RustSec/advisory-db

## 缺點

[drawbacks]: #drawbacks

RustSec 專案由一個獨立的志願者團隊維護，因此 crates.io 安全性標籤頁所反映的資料，本質上由某種第三方維護。領導委員會正針對管轄 RustSec 專案的安全程式碼工作小組（Secure Code WG）進行[持續討論][ongoing discussion]，這可能與本提案相關。關於 RustSec 公告資料的回饋可透過其問題追蹤器回饋給 RustSec 團隊。

Rust 開發者可能因 crate 有已知漏洞而卻步，即使這些漏洞與其使用情境無關，或已在較新版本中修復。這對我來說似乎是合理的取捨——我們應允許知情使用者為其專案做出最佳決策。

[ongoing discussion]: https://github.com/rust-lang/leadership-council/issues/140

## 理由與替代方案

[rationale-and-alternatives]: #rationale-and-alternatives

crates.io 是 Rust 生態系統的官方套件儲存庫，因此透過此介面分享重要的安全性背景資訊，似乎是讓廣大受眾能夠取得這些資訊的有效方式。

廣泛使用的工具如 [cargo-audit] 和 [cargo-deny] 已提供了一種檢查 Rust 專案相依套件中安全敏感問題的方式，但這些工具需要主動選用，且要求使用者了解它們並執行它們。它們也更專注於審計專案現有的相依套件，而非在探索階段協助告知使用者。

另外，我們可以考慮直接透過 cargo 提供 RustSec 安全公告資料庫。這似乎與 crates.io 的功能大致無關，且看起來是一個有趣的未來可能性。

[cargo-audit]: https://crates.io/crates/cargo-audit
[cargo-deny]: https://crates.io/crates/cargo-deny

## 先前藝術

[prior-art]: #prior-art

npm 和 PyPI 目前似乎都不支援顯示安全公告。

[lib.rs] 是有主見的替代 crate 索引，確實有一個[審計頁面][audit page]，顯示 RustSec 公告以及來自 [cargo-crev] 和 [cargo-vet] 的審查。

[lib.rs]: https://lib.rs/
[audit page]: https://lib.rs/crates/tokio-tar/audit
[cargo-crev]: https://github.com/crev-dev/cargo-crev
[cargo-vet]: https://github.com/mozilla/cargo-vet

## 未解決問題

[unresolved-questions]: #unresolved-questions

這似乎是一個範圍有限、相對直觀的功能。主要問題在於功能的合意性、實作方式以及來源資料的治理。

## 未來展望

[future-possibilities]: #future-possibilities

未來，若 lockfile 更新能在 Cargo CLI 中暴露專案相依圖中的公開漏洞（例如在執行 `cargo update` 或 `cargo check` 時），將會很有價值。crates.io 不一定能良好地存取專案的相依圖，因此簡單的實作將僅限於直接相依套件，這限制了其實用性。

crates.io 可以擴展其現有 API，以查詢特定 crate 的公告。

`SECURITY.md` 檔案常被用來傳達專案的安全政策。crates.io 可以在新的安全性頁面上呈現這些檔案的內容。然而，`SECURITY.md` 檔案通常位於儲存庫根目錄，而儲存庫根目錄通常是一個 crate 工作區（workspace），因此不直接與特定 crate 相關聯。Cargo 可能需要一些前置工作，才能將 crate 與相關的 `SECURITY.md` 檔案建立關聯。
