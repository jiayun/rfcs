> 本文為 [RFC 3817](https://rust-lang.github.io/rfcs/3817-promote-aarch64-pc-windows-msvc-to-tier-1.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: promote-aarch64-pc-windows-msvc-to-tier-1
- Start Date: 2025-05-22
- RFC PR: [rust-lang/rfcs#3817](https://github.com/rust-lang/rfcs/pull/3817)
- Rust Issue: [rust-lang/rust#145671](https://github.com/rust-lang/rust/issues/145671)

## 摘要
[summary]: #summary

將 aarch64-pc-windows-msvc 晉升至 Tier 1（含 Host Tools）。

## 動機
[motivation]: #motivation

約有 [30% 的 Rust 使用者使用 Windows][survey-2024]，儘管其中大多數開發者及其客戶仍使用 x64 硬體，但 Arm64 Windows 的使用量自 Windows 10 首次推出以來持續成長，尤其隨著 SnapDragon X 處理器的問世，成長速度更是加快。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

無需任何變更：Rust 針對 Arm64 Windows 的工具鏈已可使用一段時間，因此此次晉升不影響終端使用者體驗。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

Tier 1 目標必須遵守 [Tier 1 目標政策][tier-1-policy]。以下逐點說明各項要求：

> Tier 1 目標必須在開發者社群中擁有廣泛且實質的興趣，並且必須持續服務多個組織或專案中使用 Rust 的生產環境使用者。這些要求具有主觀性，由審核團隊共識決定。

如前所述，Windows 使用者占 Rust 開發者的相當大比例，而 Arm64 硬體也越來越廣泛地被他們及其客戶所使用。

過去兩年間，Arm64 PC 占 Windows 銷售量的 10-14%：
- <https://www.prnewswire.com/news-releases/2025-will-see-ai-pcs-become-the-new-normal-but-arm-based-pcs-will-not-grow-out-of-its-minority-segment-302340341.html>
- <https://www.counterpointresearch.com/insights/arm-based-pcs-to-nearly-double-market-share-by-2027/>
- <https://www.tomshardware.com/pc-components/cpus/arm-pc-market-share-shrinks-mercury-research>

整體而言，估計占 Windows 裝置總數的 1 至 1.5%：
- <https://www.canalys.com/insights/arming-your-pc-for-the-upcoming-ai-era>
- <https://www.techpowerup.com/329255/snapdragon-x-failed-qualcomm-sold-720-000-pcs-in-q3-around-0-8-market-share>

雖然相對比例看似不高，但換算成絕對數量則達 1.4 億至 2.1 億台裝置。

就 Rust 本身而言，根據 [Rust 下載儀表板][download-dashboard]，`aarch64-pc-windows-msvc` 是非 Tier 1 版本中下載量第三高的 rustc（僅次於 x64 和 Arm64 Linux musl 版本），下載量約為 `x86_64-pc-windows-msvc` 的 3%。

> 目標維護者團隊必須包含至少 3 位開發者。

`aarch64-pc-windows-msvc` 由 [5 位 `*-pc-windows-msvc` 維護者][msvc-support]負責維護。

> 目標必須在 CI 中穩定地建置並通過測試，涵蓋 Rust CI 所有必要元件。
> 為達此目的，目標不得在測試套件中停用過多的測試或測試片段。這是一項主觀要求。

[`dist-aarch64-msvc` CI 任務已穩定運行超過 4 年][promote-tier-2]，且我已有 [在 Arm64 Windows 執行器上建置並測試 Rust 的新 CI 任務正常運作][ci-draft-pr]。

以下測試必須針對 `aarch64-pc-windows-msvc` 停用：
- [`std::fs` 中需要符號連結的測試][disable-fs]：這是執行器映像的限制，我已 [提交 issue 要求修復][fix-symlinks]。
- [各種除錯資訊測試][disable-debuginfo]
  - `tests/debuginfo/step-into-match.rs`：從函式步出的行為有所不同。
  - `tests/debuginfo/type-names.rs`：Arm64 Windows 的 cdb 不支援 JavaScript 擴充功能。我已向除錯器團隊內部提交錯誤報告請求修復。
  - `tests/ui/runtime/backtrace-debuginfo.rs`：回溯追蹤被截斷。我已提交 [一個 issue 來調查此問題][backtrace-issue]。

> 目標必須盡可能提供完整的 Rust 標準函式庫。

完整的標準函式庫已可使用。

> 建置目標並執行測試套件所花費的時間不應比其他目標顯著更長，且不應大幅增加 CI 基礎設施的維護負擔。

[新 CI 任務的 `try` 執行在不到 2 小時內完成。][try-job]

> 若執行測試套件需要額外的基礎設施（例如實際運行目標的實體系統），目標維護者必須安排向 Rust 專案提供此類資源，並獲得 Rust 基礎設施團隊的認可和批准。
> 此類資源可透過雲端系統、模擬器或實體硬體提供。

新的 CI 任務使用 [GitHub 提供的免費 `windows-11-arm` 執行器][runner-announcement]。

> Tier 1 目標不得硬性要求已簽署、已驗證或其他「已核准」的二進位檔案。開發者必須能夠在他們所控制的系統上為目標建置、執行和測試二進位檔案，或提供此類二進位檔案供他人執行。（這樣做可能需要在此類系統上啟用某種適當的「開發者模式」，但不得要求支付任何額外費用或其他對價，或同意任何繁重的法律協議。）

在這方面，x64 和 Arm64 Windows 之間沒有任何差異。

> 所有 Tier 2 的要求均適用。

以下逐一說明 Tier 2 政策：

> 目標不得對非特別關注該目標的 Rust 開發者造成不當負擔。Rust 開發者應避免隨意破壞 Tier 2 目標，但不需要成為每個 Tier 2 目標的專家，也不需要為每個 Tier 2 目標提供特定目標的實作。

了解。

> 目標必須為 Rust 社群提供文件，說明如何使用交叉編譯為目標進行建置，以及如何執行目標的測試。如果可行，文件應說明如何使用模擬器執行目標的 Rust 程式和測試，讓任何人都能操作。如果目標無法合理地模擬，文件應說明如何取得並使用實體硬體、雲端系統或同等設施。
> 目標必須記錄其對 CPU 功能或版本、作業系統、函式庫、執行時期環境及類似項目的基本要求。

了解，作為晉升 PR 的一部分，我將在平台支援頁面新增一個說明頁面。

> 目標的程式碼生成後端不應存在使 Rust 安全性質失效的缺陷，此評估由 Rust 編譯器團隊負責。

LLVM 對 Arm64 Windows 的支援目前沒有已知缺陷。

> 若目標支援 C 程式碼，且目標具有與 C 程式碼互通的呼叫慣例，則 Rust 目標必須透過 `extern "C"` 支援該平台的 C 呼叫慣例。C 呼叫慣例不需要是目標的預設 Rust 呼叫慣例。

`extern "C"` 可正確用於呼叫 C 程式碼。

> Tier 2 目標應盡可能支援交叉編譯。Tier 2 目標不應要求使用目標本身作為建置主機，即使該目標支援 host tools。

`aarch64-pc-windows-msvc` 可從 x86 和 x64 Windows，或其他能執行這些工具的平台進行交叉編譯。

> 除所有目標的法律要求（在 Tier 3 要求中規定）之外，由於 Tier 2 目標通常涉及 Rust 專案建置和提供各種已編譯的二進位檔案，納入目標並重新散佈任何由此產生的已編譯二進位檔案（例如已建置的函式庫、host tools 等）不得對 Rust 專案的任何成員（包括基礎設施團隊成員和 CI 系統操作人員）施加任何繁重的授權要求。

Arm64 Windows 程式碼沒有此類授權要求。

> Tier 2 目標不得對 Pull Request 作者或社群中的其他開發者造成負擔，要求他們確保目標的測試通過。

了解。

> 目標維護者應定期為目標執行測試套件，並應在合理的時間內修復任何測試失敗。

了解，晉升至 Tier 1 後，此項工作將自動化。

## 缺點
[drawbacks]: #drawbacks

GitHub 提供的 `windows-11-arm` 執行器相對較新，因此我們尚不清楚這些執行器的可用性和可靠性。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

`aarch64-pc-windows-msvc` 可以保持為 Tier 2（含 Host Tools）目標，但鑑於此目標對 Microsoft 的重要性以及 Windows 使用者對 Arm64 的使用量持續增加，與此目標相關的問題越來越可能需要被視為關鍵問題處理。在開發早期發現問題，可以避免日後需要進行 Beta 和 Stable 版本的向後移植。

## 先前技藝
[prior-art]: #prior-art

- [RFC 2959][rfc-2959] 將 `aarch64-unknown-linux-gnu` 晉升至 Tier 1。
- [RFC 3671][rfc-3671] 將 `aarch64-apple-darwin` 晉升至 Tier 1。
- [`stdarch` 自 5 月初起已使用 `windows-11-arm` 執行器][stdarch-pr]。
- LLVM 擁有專用的 [Arm64 Windows 建置器][llvm-builders]。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無。

## 未來可能性
[future-possibilities]: #future-possibilities

* 在更多 Rust 倉庫（如 `cargo`）中新增 Arm64 Windows 任務。
* 將 `arm64ec-pc-windows-msvc` 晉升至 Tier 1。
* 新增 `aarch64-pc-windows-gnu` 目標。
* 將 `aarch64-pc-windows-gnullvm` 晉升至 Tier 1。

[backtrace-issue]: https://github.com/rust-lang/rust/issues/140489
[ci-draft-pr]: https://github.com/rust-lang/rust/pull/140136
[disable-debuginfo]: https://github.com/rust-lang/rust/pull/140755
[disable-fs]: https://github.com/rust-lang/rust/pull/140759
[download-dashboard]: https://p.datadoghq.com/sb/3a172e20-e9e1-11ed-80e3-da7ad0900002-60425c7cb1b7beb2e8959a305a301c0c?fromUser=false&refresh_mode=sliding&from_ts=1747503249629&to_ts=1750095249629&live=true
[fix-symlinks]: https://github.com/actions/partner-runner-images/issues/94
[llvm-builders]: https://lab.llvm.org/buildbot/#/builders/161
[msvc-support]: https://doc.rust-lang.org/nightly/rustc/platform-support/windows-msvc.html
[platform-support]: https://github.com/rust-lang/rust/blob/e3892a40a9d06034fdf2432a9d3d29fa97726299/src/doc/rustc/src/platform-support.md?plain=1#:~:text=aarch64%2Dpc%2Dwindows%2Dmsvc
[promote-tier-2]: https://github.com/rust-lang/rust/pull/75914
[rfc-2959]: https://rust-lang.github.io/rfcs/2959-promote-aarch64-unknown-linux-gnu-to-tier1.html
[rfc-3671]: https://rust-lang.github.io/rfcs/3671-promote-aarch64-apple-darwin-to-tier-1.html
[runner-announcement]: https://github.com/orgs/community/discussions/155713
[stdarch-pr]: https://github.com/rust-lang/stdarch/pull/1785
[survey-2024]: https://blog.rust-lang.org/2025/02/13/2024-State-Of-Rust-Survey-results
[tier-1-policy]: https://doc.rust-lang.org/rustc/target-tier-policy.html#tier-1-target-policy
[try-job]: https://github.com/rust-lang-ci/rust/actions/runs/14871501014
