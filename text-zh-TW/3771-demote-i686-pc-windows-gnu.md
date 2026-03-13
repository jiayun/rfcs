> 本文為 [RFC 3771](https://rust-lang.github.io/rfcs/3771-demote-i686-pc-windows-gnu.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: none
- Start Date: 2025-02-11
- RFC PR: [rust-lang/rfcs#3771](https://github.com/rust-lang/rfcs/pull/3771)
- Rust Issue: [rust-lang/rust#0000](https://github.com/rust-lang/rust/issues/0000)

## 摘要
[summary]: #summary

將目標平台 `i686-pc-windows-gnu` 從第一層（Tier 1）降級至第二層（Tier 2，含主機工具），以更準確地反映其目前的維護狀況與使用情形。

## 動機
[motivation]: #motivation

### 背景

Rust 長期以來支援 Windows，並提供兩種不同風格的 Windows 目標平台：基於 MSVC 的版本和基於 GNU 的版本。
基於 MSVC 的目標平台（例如主要的 Windows 目標 `x86_64-pc-windows-msvc`）使用 Microsoft 原生的 `link.exe` 連結器和函式庫，而基於 GNU 的目標平台（如 `i686-pc-windows-gnu`）則完全由自由軟體元件構成，包括 `gcc`、`ld` 和 MinGW。

選擇 GNU 工具鏈而非原生 MSVC 工具鏈的主要原因是跨平台編譯與授權問題。`link.exe` 只能在 Windows 上執行（除非使用 Wine 等變通方式），且商業使用需要授權。

Rust 目前支援下列主要 Windows 目標平台，這些平台均含有主機工具。下載次數擷取自[公開儀表板](https://p.datadoghq.com/sb/3a172e20-e9e1-11ed-80e3-da7ad0900002-60425c7cb1b7beb2e8959a305a301c0c?fromUser=false&refresh_mode=sliding&from_ts=1736618152507&to_ts=1739210152507&live=true)，資料日期為 2025-02-10。
我們同時列出 `std` 的下載次數，以反映跨平台編譯的使用情況。

| 名稱 | 層級 | `rustc` 下載次數 | `std` 下載次數
| -------- | -------- | ---- | ------ |
| `x86_64-pc-windows-msvc` | 1 | 6.72M | 3.56M |
| `x86_64-pc-windows-gnu` | 1 | 375K | 1.06M |
| `i686-pc-windows-msvc` | 1 | 260k | 793K |
| `i686-pc-windows-gnu` | 1 | 76K | 56K |
| `aarch64-pc-windows-msvc` | 2 | 46K | 241K |

為了對下載數字有更直觀的概念，以下列出其他一些目標平台的資料：

| 名稱 | 層級 | `rustc` 下載次數 | `std` 下載次數
| -------- | -------- | ---- | ------ |
| `x86_64-unknown-linux-gnu` | 1 | 135M | 65M |
| `i686-unknown-linux-gnu` | 1 | 332K | 437K |
| `x86_64-unknown-freebsd`   | 2 | 138K | 89K |
| `x86_64-unknown-netbsd`    | 2 | 36K | 32K |

僅就下載次數而言，`i686-pc-windows-gnu` 更接近 FreeBSD 和 NetBSD 等第二層目標平台。

但這還不是全部。基於 GNU 的 Windows 目標平台，如開頭所述，是為 Windows 進行編譯的另一種（可以說是非標準的）方式，因此容易遭遇各種特有問題。
Rust 專案目前在處理這些問題上並不具備充足的專業知識。
Windows GNU 的設定與建置過程相當複雜，且容易出錯，在 CI 中經常失敗，導致修復工作往往由對 64 位元 Windows 或 Windows MSVC 只有基本了解的人員來執行。
這使得 Windows GNU 的問題往往長期未被解決，或者更糟的是：修復方式不當，反而在日後引發更多錯誤。

以下是一些範例問題，透過在 rust-lang/rust 中搜尋 `ignore-windows-gnu` 找到：

- https://github.com/rust-lang/rust/issues/128973
- https://github.com/rust-lang/rust/issues/128981
- https://github.com/rust-lang/rust/pull/116837
- https://github.com/rust-lang/rust/issues/128911

#### 32 位元 x86 問題

雖然部分問題適用於所有基於 GNU 的目標平台，但 32 位元 x86 似乎受到的影響尤為嚴重。
每當 32 位元 Windows GNU 的問題出現時，貢獻者鮮少真正深入調查，因為與 64 位元 Windows GNU 相比，這是一個更為複雜且非標準的環境，而 64 位元版本的設定與使用都容易得多。

32 位元 x86 架構本身的特殊性，加上 Windows 在其上的運作方式，也已被 Windows 專家所注意到[^2]。
直接為 Rust 專案提供支援的 Windows GNU 專家幾乎完全專注於 64 位元目標平台，並曾建議停用 32 位元目標平台[^1]。

MSYS2 是 GNU 版 Windows 平台的主要發行商，已開始[停止部分 32 位元套件](https://www.msys2.org/news/#2023-12-13-starting-to-drop-some-32-bit-packages)，並[不再發行 32 位元的 Clang](https://github.com/msys2/MINGW-packages/pull/21998)，顯示出他們也在逐步遠離此平台。
在詢問他們對於減少該目標平台支援的看法時，[MSYS2 的人員表示支持](https://github.com/msys2/MINGW-packages/issues/23346)。

[^1]: 儘管 mati865 表示自己只是 x86_64-pc-windows-gnullvm 的維護者，但他實際上也是我們 x86_64-pc-windows-gnu 的維護者 https://rust-lang.zulipchat.com/#narrow/channel/233931-t-compiler.2Fmajor-changes/topic/Demote.20.60i686-pc-windows-gnu.60.20compiler-team.23822/near/490675824
[^2]: https://devblogs.microsoft.com/oldnewthing/20220418-00/?p=106489

### 目標層級政策要求

有了以上認識，我們可以對照[目標層級政策](https://doc.rust-lang.org/1.84.1/rustc/target-tier-policy.html#tier-1-target-policy)中的第一層要求，逐一檢視是否滿足。

> *第一層目標在開發者社群中必須具有相當程度的廣泛關注，並且必須持續服務於多個組織或專案中多位 Rust 正式生產使用者的需求。*

雖然無法精確量化，但下載次數顯示此目標平台的普及程度不如 FreeBSD 等部分第二層目標平台。
因此，我們將此條件視為不符合。

> 目標維護者團隊必須包含至少 3 位開發者。

目前完全不符合此要求。現有沒有任何維護者團隊。
不過應當注意，這對許多其他第一層目標平台目前也同樣成立，因為這是一項新規則，尚未在所有地方落實。
但經驗告訴我們，要找到 3 位 32 位元 Windows GNU 的維護者，可能性極低。

> 目標平台必須能夠在 CI 中穩定建置並通過所有測試，涵蓋 Rust CI 視為必要的所有元件。

如前所述，確實存在問題，並造成相當多的麻煩。

> 為了達成上述目標，目標平台在測試套件中停用的測試數量或測試片段不得過多。這是一項主觀要求。

目前有相當數量的測試被停用，且對應的 issue 沒有任何回應。
我認為這已接近「過多」的邊緣，雖然尚未完全達到（但很可能遲早會到達）。
例如，[#134777](https://github.com/rust-lang/rust/pull/134777) 觀察並取消忽略了許多被忽略的 Windows 測試，其中許多很可能是因為 Windows GNU 的問題而對所有 Windows 版本全部停用。
另一個被忽略測試的範例是 [#135572](https://github.com/rust-lang/rust/pull/135572)，該測試因在本地測試過於費力而不支援 Windows GNU。

> 目標平台必須在可行且適當的範圍內盡可能完整地提供 Rust 標準函式庫 [...]。

標準函式庫對 Windows 的支援相當完善。

> 建置目標平台及執行其測試套件所需的時間不得明顯長於其他目標平台

建置 `i686-pc-windows-gnu` 的速度相當合理。

> 若執行測試套件需要額外的基礎設施

GitHub Actions 提供 Windows 支援，`i686-pc-windows-gnu` 即使用此支援（在 64 位元主機上），無需外部基礎設施。

> 第一層目標不得對已簽署、已驗證或以其他方式「批准」的二進位檔案有強制要求。

不存在此類要求。

> 所有第二層目標的要求均適用。

此處不逐一列出第二層要求，但除維護者要求（比第一層寬鬆）外，其餘均已滿足。
未來若維護者要求被更嚴格地執行，在找不到維護者的情況下，`i686-pc-windows-gnu`（以及 `x86_64-pc-windows-gnu`）可能會進一步降級。

### 結論

鑑於使用量和缺乏維護導致超過一項要求未能滿足，可以清楚地看出 `i686-pc-windows-gnu` 不值得維持第一層目標的地位，目前所獲得的支援品質已遠低於第一層目標應有的水準。

## 說明
[explanation]: #explanation

`i686-pc-windows-gnu` 現在是[含主機工具的第二層](https://doc.rust-lang.org/1.84.1/rustc/target-tier-policy.html#tier-2-target-policy)目標平台，而非[含主機工具的第一層](https://doc.rust-lang.org/1.84.1/rustc/target-tier-policy.html#tier-1-target-policy)目標平台。
官方建置的標準函式庫和 rustc **繼續為此目標平台發行**，但不再在 CI 中進行測試。
如有必要，進一步的降級（例如移除主機工具）將不需要 RFC，而是透過更簡便的 [MCP](https://forge.rust-lang.org/compiler/mcp.html) 程序進行。

將會發布一篇部落格文章說明此次變更。

## 缺點
[drawbacks]: #drawbacks

由於不再對此目標平台進行自動化測試，其品質可能比繼續進行自動化測試的情況下更快劣化。

此外，這為未來進一步降級開了大門，例如移除主機工具，而這對某些人仍然有用。
但此類降級都必須各自提出理由加以論證。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

違反維護者要求的問題，可以透過多人自願維護此目標平台來解決。但目前為止尚未發生此情況。

普及程度的要求理論上可以透過更多人使用此目標平台來滿足，但這似乎不太可能，因為 32 位元 x86 已衰退很長一段時間，該架構的新 CPU 型號已不再生產。

## 先前藝術
[prior-art]: #prior-art

這是[自目標層級政策建立以來](https://rust-lang.github.io/rfcs/2803-target-tier-policy.html)（注意此連結指向舊版本，最新版本請參閱[《rustc 手冊》](https://doc.rust-lang.org/1.84.1/rustc/target-tier-policy.html)），首次對第一層目標平台進行降級。

在此之前，曾有 [2019 年將 `i686-apple-darwin` 從第一層降至第三層](https://github.com/rust-lang/rfcs/pull/2837)的案例。
當時的理由主要是 Apple 停止了對該平台的支援，這與本次情況不同。
本 RFC 所採取的措施遠不那麼激進。

[將 `aarch64-apple-darwin` 升至第一層](https://github.com/rust-lang/rfcs/pull/3671)時，以普及程度作為主要動機，這與本次以不普及作為動機之一相互呼應。

本 RFC 是 [MCP 822](https://github.com/rust-lang/compiler-team/issues/822) 的延續，其中包含更多描述細節和相關的 Zulip 討論串。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

目前無。

## 未來可能性
[future-possibilities]: #future-possibilities

本 RFC 通過後，`x86_64-pc-windows-gnu` 仍將維持第一層目標平台的地位。
雖然其普及程度較符合第一層的標準，但它與其 32 位元的親戚同樣面臨維護不足的問題（程度較輕）。
未來也可能對其進行降級。

若 `i686-pc-windows-gnu` 被認為不夠實用，未來可能進一步降至不含主機工具的第二層目標平台。
這很可能在近期發生，但不在本 RFC 的討論範圍內。
該降級無需 RFC 即可進行。

基於 LLVM 而非 GNU 工具的 `*-windows-gnullvm` 目標平台，未來可能獲得更多維護資源和使用者，逐漸取代 `*-windows-gnu` 目標平台。
但 `i686-pc-windows-gnullvm` 似乎不太可能獲得第一層地位。
