> 本文為 [RFC 3841](https://rust-lang.github.io/rfcs/3841-demote-x86_64-apple-darwin.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: none
- Start Date: 2025-07-23
- RFC PR: [rust-lang/rfcs#3841](https://github.com/rust-lang/rfcs/pull/3841)
- Rust Issue: [rust-lang/rust#145252](https://github.com/rust-lang/rust/pull/145252)

## 摘要
[summary]: #summary

將目標平台 `x86_64-apple-darwin` 從第 1 層降級至含有主機工具的第 2 層，因為此平台的生命週期有限。

含有主機工具的第 2 層意味著 `x86_64-apple-darwin` 目標平台（包含 `rustc` 和 `cargo` 等工具）保證能夠建置，但不保證能通過測試。

本 RFC **不**提議從程式碼庫中完全移除此目標平台。

## 動機
[motivation]: #motivation

`x86_64-apple-darwin` 目標平台沒有長遠的未來。即將發生的變化將影響 Rust 確保此目標平台符合第 1 層要求的能力，因此我們應以有計劃的方式將其降級至含有主機工具的第 2 層。

最迫切的關鍵變化是，Rust 專案所依賴的 GitHub Actions 免費 macOS x86\_64 執行器將[很快停止提供][macos-13-sunset]。目前尚無已知的長期替代方案。

### 簡要時間軸

- 2020-06-22：Apple [宣布計劃][trans]轉移至 x86\_64 架構之外。
- 2020-12-31：Rust [將 `aarch64-apple-darwin`][aarch-tier-2] 升至含有主機工具的第 2 層。
- 2023-06-05：Apple [宣布替換][trans]最後一款 x86\_64 硬體。
- 2023-10-02：GitHub [宣布公開 GitHub Actions 執行器][m1-runners]支援 Apple Silicon。
- 2024-10-17：Rust [將 `aarch64-apple-darwin`][aarch-tier-1] 升至第 1 層。
- **2025-07-23**：本 RFC 開啟。
- 2025-09-01：GitHub [將停止][macos-13-sunset]為公開儲存庫提供免費的 macOS x86\_64 執行器。
- 2025 年（秋季）：[macOS 26][tahoe] 將是最後一個支援 x86\_64 架構的 macOS 版本。
- 2027 年：[Rosetta 2][trans] 相容層將大部分被移除。

[trans]: https://en.wikipedia.org/wiki/Mac_transition_to_Apple_silicon
[aarch-tier-2]: https://blog.rust-lang.org/2020/12/31/Rust-1.49.0/#64-bit-arm-macos-and-windows-reach-tier-2
[aarch-tier-1]: https://blog.rust-lang.org/2024/10/17/Rust-1.82.0/#macos-on-64-bit-arm-is-now-tier-1
[m1-runners]: https://github.blog/changelog/2023-10-02-github-actions-apple-silicon-m1-macos-runners-are-now-available-in-public-beta/
[macos-13-sunset]: https://github.blog/changelog/2025-07-11-upcoming-changes-to-macos-hosted-runners-macos-latest-migration-and-xcode-support-policy-updates/#macos-13-is-closing-down
[tahoe]: https://en.wikipedia.org/wiki/MacOS_Tahoe

### `x86_64-apple-darwin` 的使用量

查看[公開下載統計資料][dl-stats]（上個月，於 2025-07-21 擷取），可以看出 `x86_64-apple-darwin` 的下載量大幅低於 `aarch64-apple-darwin`：

[dl-stats]: https://p.datadoghq.com/sb/3a172e20-e9e1-11ed-80e3-da7ad0900002-60425c7cb1b7beb2e8959a305a301c0c?fromUser=false&refresh_mode=sliding&from_ts=1750525313022&to_ts=1753117313022&live=true

#### `rustc`

| 平台                       | 下載次數  | 百分比     |
|----------------------------|----------:|-----------:|
| `x86_64-unknown-linux-gnu` |   194.38M |     81.58% |
| `aarch64-apple-darwin`     |     7.15M |      3.00% |
| `x86_64-apple-darwin`      |     2.74M |      1.15% |

#### `std`

| 平台                       | 下載次數  | 百分比     |
|----------------------------|----------:|-----------:|
| `x86_64-unknown-linux-gnu` |    95.12M |     66.20% |
| `aarch64-apple-darwin`     |     4.82M |      3.35% |
| `x86_64-apple-darwin`      |     2.76M |      1.92% |

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

本 RFC 合併後的第一個發行版將是最後一個對 `x86_64-apple-darwin` 目標平台提供第 1 層支援的版本。之後的發行版將把此目標平台降級至含有主機工具的第 2 層，這意味著我們不再保證其會由 CI 進行測試。

本 RFC 一旦合併，將在 Rust 官方部落格發布一篇文章，宣告此變更以提醒使用者注意此降級。

降級消息也將在最後一個含有第 1 層支援的發行公告，以及第一個含有第 2 層支援的發行公告中提及。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

[`rust-lang/rust`][r-l/r] 的 CI 設定將被修改，讓 `dist-x86_64-apple` 建置器不再建置或執行測試。

[r-l/r]: https://github.com/rust-lang/rust

## 缺點
[drawbacks]: #drawbacks

沒有自動化測試，此目標平台可能會更快退化。

使用者可能依賴 Rust 的第 1 層支援來為其自身的產出物提供信心保證。這些使用者將被迫停留在舊版編譯器。

## 原理與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

- Rust CI 可以使用模擬方式，例如 [Rosetta 2][rosetta-2] 所提供的模擬。
  輕量級實驗顯示，這可能使 CI 時間增加 3 倍
  （例如，原本需要 200 秒的步驟現在將需要 600 秒）。
  這將是臨時解決方案，因為 Apple 最終將[停用 Rosetta 2][trans]。

  即使目標平台降級至含有主機工具的第 2 層後，我們仍可能選擇在模擬環境中執行測試。
  該變更將獨立於本 RFC 進行評估，方式與其他具有額外測試的非第 1 層目標平台類似。
  此評估將包含 CI 複雜性、測試不穩定性、測試執行時間、貢獻者取得硬體以修復問題的能力等方面。
  任何額外的測試都將由各 Rust 團隊自行決定，可在任何時間點無需事先通知即可減少或移除。

- Rust Foundation 可以付費使用 GitHub Actions 執行器，繼續使用 x86\_64 架構，
  例如 `macos-13-large`、`macos-14-large` 或 `macos-15-large`。
  這將是臨時解決方案，因為 GitHub 最終將[停用所有 x86\_64 相容的執行器][n-1-policy]。

- 第三方可以無限期地為 x86\_64 架構提供所有適當的 CI 資源。
  目前尚無任何第三方表明意願，
  Rust 基礎設施團隊也尚未確定如何最佳整合此類資源。

[rosetta-2]: https://en.wikipedia.org/wiki/Rosetta_(software)
[n-1-policy]: https://github.com/actions/runner-images?tab=readme-ov-file#software-and-image-support

## 先前技術
[prior-art]: #prior-art

- `i686-pc-windows-gnu` 目標平台在 [RFC 3771][rfc-3771] 中被降級。
  與本 RFC 類似，可靠測試此目標平台的能力存在疑問。

- `i686-apple-darwin` 目標平台在 [RFC 2837][rfc-2837] 中被降級。
  與本 RFC 類似，相關硬體已停止生產，且已宣布即將推出的作業系統將不再支援該架構。

[rfc-2837]: https://rust-lang.github.io/rfcs/2837-demote-apple-32bit.html
[rfc-3771]: https://rust-lang.github.io/rfcs/3771-demote-i686-pc-windows-gnu.html

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 無

## 未來可能性
[future-possibilities]: #future-possibilities

`x86_64-apple-darwin` 可能被降級至第 3 層，或完全移除支援。
目前在技術或財務上沒有充分的理由這樣做。
若未來提出進一步的降級提案，將依據[目標層級政策][tier-policy]作為指引，個別評估其自身的優劣。

[tier-policy]: https://doc.rust-lang.org/stable/rustc/target-tier-policy.html
