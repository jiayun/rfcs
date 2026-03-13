> 本文為 [RFC 3671](https://rust-lang.github.io/rfcs/3671-promote-aarch64-apple-darwin-to-tier-1.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: promote-aarch64-apple-darwin-to-tier-1
- Start Date: 2024-07-09
- RFC PR: [rust-lang/rfcs#3671](https://github.com/rust-lang/rfcs/pull/3671)
- Rust Issue: [rust-lang/rust#73908](https://github.com/rust-lang/rust/issues/73908)

## 摘要
[summary]: #summary

將 aarch64-apple-darwin 提升至 Tier 1。

## 動機
[motivation]: #motivation

大約 [33% 的 Rust 使用者][survey-2023] 使用 macOS 進行開發。搭載 Apple Silicon CPU 的硬體在效能上明顯優於先前的 x86\_64 Apple 硬體，許多開發者已經轉移到 aarch64-apple-darwin。由於 Apple 已不再生產 x86\_64 硬體，這個比例預計將持續增加。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

這項變更不需要向 Rust 程式設計師額外說明，因為許多人已經認為 aarch64-apple-darwin _本來就是_ Tier 1。因此，我預期這項變更將減少潛在的混淆。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

Tier 1 目標必須遵守 [Tier 1 目標政策][tier-1-policy]。本 RFC 的意圖是讓 aarch64-apple-darwin 成為 Tier 1 [附帶主機工具][host-tools]。逐點檢視相關要求：

> Tier 1 目標必須在開發者社群中具有相當程度且廣泛的關注，並且必須服務於多個組織或專案中多位 Rust 正式使用者的持續需求。

如[前文所述][motivation]，macOS 使用者在所有 Rust 使用者中佔有相當比例。

> 目標維護者團隊必須包含至少 3 位開發者。

目前已有一個負責 [Apple 與 macOS 相關事務的團隊][apple-team]。aarch64-apple-darwin 目標正在被積極使用和維護。Rust 一直在[追蹤並修復 Apple Silicon 特定問題][silicon-issues]，LLVM 團隊也在做同樣的工作。

> 目標必須能在 CI 中可靠地建置並通過所有 Rust CI 視為必要的元件測試。

自 [2024-02-06][enabled-m1] 起，Rust 持續整合就已使用與 x86\_64 大致相同的設定來建置和測試 aarch64-apple-darwin 編譯器及主機工具。

> 目標必須提供盡可能完整且適當的 Rust 標準函式庫。

在這方面，x86\_64-apple-darwin 與 aarch64-apple-darwin 目標之間不存在實質差異。

> 建置目標及執行目標測試套件所需的時間不得比其他目標顯著更長，且不應顯著增加 CI 基礎設施的維護負擔。

由於硬體效能的提升，aarch64-apple-darwin 通常比 x86\_64-apple-darwin 更快。以最近的例子來看，[aarch64-apple-darwin 花費了 61 分鐘][dist-build-aarch64]，而 [x86\_64-apple-darwin 則花費了 118 分鐘][dist-build-x86\_64]。

> Tier 1 目標不得對已簽名、已驗證或其他形式的「核准」二進位檔有硬性要求。

在這方面，x86\_64-apple-darwin 與 aarch64-apple-darwin 目標之間不存在實質差異。

## 缺點
[drawbacks]: #drawbacks

Tier 1 狀態要求我們能夠為該平台建置並執行二進位檔。雖然 x86\_64 機器在持續整合工作流程中已可使用多年，但 aarch64 機器相對較新。GitHub Actions 的第一批 Apple Silicon 執行器於 [2023-10-02 發布][runner-m1]，開源專案的免費執行器則於 [2024-01-03 發布][runner-m1-oss]。這些執行器的可用性或穩定性可能低於 x86\_64。

Tier 1 狀態需要增加持續整合的資源使用量，這意味著專案成本的增加。然而，aarch64-apple-darwin 目標自 [2024-02-06][enabled-m1] 起便已被當作 Tier 1 對待，並未引發財務方面的疑慮。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

Apple Silicon 是 macOS 未來發展的 _事實標準_ 路徑。

## 先前技術
[prior-art]: #prior-art

- [RFC 2959][rfc-2959] 將 `aarch64-unknown-linux-gnu` 提升至 Tier 1。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無。

## 未來可能性
[future-possibilities]: #future-possibilities

預計在未來某個時間點，**x86\_64**-apple-darwin 將被降級至 Tier 2，因為此平台的硬體[已停止生產][transition]。這可能會降低我們的持續整合成本，抵消因新增 aarch64-apple-darwin 所帶來的增加。目前**沒有具體計劃**降級 x86\_64-apple-darwin，任何此類降級都需要有其專屬且廣泛宣傳的 RFC。

[apple-team]: https://github.com/rust-lang/team/blob/16fc8a96bf2733bc0e7ca553a645f3840ed0a7a4/teams/apple.toml
[dist-build-aarch64]: https://github.com/rust-lang-ci/rust/actions/runs/9856130302/job/27212491241
[dist-build-x86\_64]: https://github.com/rust-lang-ci/rust/actions/runs/9856130302/job/27212490161
[enabled-m1]: https://github.com/rust-lang/rust/pull/120509
[host-tools]: https://doc.rust-lang.org/nightly/rustc/target-tier-policy.html#tier-1-with-host-tools
[rfc-2959]: https://rust-lang.github.io/rfcs/2959-promote-aarch64-unknown-linux-gnu-to-tier1.html
[runner-m1-oss]: https://github.blog/changelog/2024-01-30-github-actions-introducing-the-new-m1-macos-runner-available-to-open-source/
[runner-m1]: https://github.blog/2023-10-02-introducing-the-new-apple-silicon-powered-m1-macos-larger-runner-for-github-actions/
[silicon-issues]: https://github.com/rust-lang/rust/issues?q=is%3Aissue+sort%3Aupdated-desc+label%3AO-macos+label%3AO-AArch64
[survey-2023]: https://blog.rust-lang.org/2024/02/19/2023-Rust-Annual-Survey-2023-results.html
[tier-1-policy]: https://doc.rust-lang.org/nightly/rustc/target-tier-policy.html#tier-1-target-policy
[transition]: https://en.wikipedia.org/wiki/Mac_transition_to_Apple_silicon
