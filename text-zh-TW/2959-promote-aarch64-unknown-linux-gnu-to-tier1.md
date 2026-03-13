> 本文為 [RFC 2959](https://rust-lang.github.io/rfcs/2959-promote-aarch64-unknown-linux-gnu-to-tier1.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `promote-aarch64-unknown-linux-gnu-to-tier-1`
- Start Date: 2020-07-17
- RFC PR: [rust-lang/rfcs#2959](https://github.com/rust-lang/rfcs/pull/2959)
- Rust Issue: [rust-lang/rust#78251](https://github.com/rust-lang/rust/issues/78251)

## 摘要
[summary]: #summary

將 Arm aarch64-unknown-linux-gnu Rust 目標平台提升至 Tier-1。

下一節將說明此次提升的理由。

**請注意，以下為必要的後續步驟，理想上應在後續討論中確認：**

   * 編譯器團隊確認已達到 Tier-1 目標平台的要求。

   * 基礎設施團隊確認該目標平台可整合進 CI。

   * 發布團隊確認長期支援該目標平台是可行的。


## 動機
[motivation]: #motivation

Arm aarch64-unknown-linux-gnu 目標平台[目前為 Tier-2 Rust 目標平台](https://forge.rust-lang.org/release/platform-support.html#tier-2)，這符合[此處](https://rust-lang.github.io/compiler-team/minutes/design-meeting/2019-09-20-target-tier-policy/)所闡述的目標平台分級政策。

在過去兩個季度中，在理解並填補達到此目標平台 Tier-1 狀態路徑上仍存在的差距方面取得了非常好的進展。

直接的結果是，這些差距已填補，或即將填補。

因此，本 RFC 旨在：

- 提供已完成工作的佐證。

- 基於此佐證，提議啟動將 aarch64-unknown-linux-gnu 目標平台提升至 Tier-1 類別的程序。

- 最終實現 aarch64-unknown-linux-gnu 目標平台晉升至 Tier-1，包括所有相關流程與適當行動。

請注意，本文的敘述方式並不總是完全符合 RFC 模板，因此在表達上可能有所自由發揮。

另請注意，作為主動揭露，本 RFC 的作者為 Arm 的員工。

## 指導說明
[guide-level-explanation]: #guide-level-explanation

1. **本質上，Tier-1 目標平台的目標平台分級政策旨在獲得以下技術與實質的保證：**

   a. Rust 編譯器及編譯器測試必須能夠可靠地為該目標平台進行建置並全部通過。

   b. 所有必要的支援基礎設施（包括專用硬體），以便可靠地建置並執行 Rust 編譯器及編譯器測試，必須以公開方式提供。

   c. 該目標平台必須有穩健且便利的 CI 整合。

2. **此外，Tier-1 目標平台的目標平台分級政策旨在獲得以下策略性保證：**

   a. 目標平台特定生態系統長期存在的可行性應是清楚的。

   b. 長期支援該目標平台的可行性應是清楚的。

   c. 該目標平台在 Rust 開發者社群中必須有廣泛且深厚的興趣。

   d. 該目標平台必須服務於跨多個組織或專案的多位 Rust 生產環境使用者的利益。

3. **最後，Tier-1 目標平台的目標平台分級政策旨在獲得以下批准：**

   a. 編譯器團隊確認已達到 Tier-1 目標平台的要求。

   b. 基礎設施團隊確認該目標平台可整合進 CI。

   c. 發布團隊確認長期支援該目標平台是可行的。

以下章節詳細說明上述保證中第 1 點和第 2 點已達成或接近達成的情況。

如[摘要](#Summary)所述，第 3 點的項目為**必要的後續步驟。**

## 參考說明
[reference-level-explanation]: #reference-level-explanation

**1.a. Rust 編譯器及編譯器測試必須能夠可靠地為該目標平台進行建置並全部通過。**

 - 截至目前，***所有***測試均可靠地通過。

 - 此外，根據核心團隊的意見，Arm 的工程師對目前標記為 **'only-x86_64'** 和 **'only-aarch64'** 的所有測試進行了審查。這是為了確認過去導致這些標記的觀點和/或決定是否仍然有效。
     - 審查報告可在[此處](https://docs.google.com/spreadsheets/d/1B-Jg1Ml6nAF6Tf9wJGTgqkFUNeJEejC3aMikGl6vXlc/edit?usp=sharing)取得。

     - 目前正在核心團隊成員的指導下規劃工作，以將審查產生的補丁合併至上游，並解決所有待議問題。

**1.b. 所有必要的支援基礎設施（包括專用硬體），以便可靠地建置並執行 Rust 編譯器及編譯器測試，必須以公開方式提供。**

 - 兩個季度前，Arm 向核心團隊捐贈了一台 [Packet c2.large.arm 系統](https://www.packet.com/cloud/servers/c2-large-arm/)。

 - 值得一提的是，核心團隊在將此系統整合至 Rust 的 CI 基礎設施方面做了出色的工作，同時也解決了許多隨之而來的 Github Actions 安全性問題。

 - 隨著時間推移，Arm 計劃進一步向此計劃捐贈更新、更強大的硬體。

**1.c. 該目標平台必須有穩健且便利的 CI 整合。**

 - 核心團隊使用捐贈系統所取得的喜人成果是，該系統與現有的 Rust CI 基礎設施基本上無縫整合。

 - 一旦兩個待審 PR 的補丁就位，已驗證此整合可產生全綠的執行結果。

**2.a. 目標平台特定生態系統長期存在的可行性應是清楚的。**

 - 這方面很難以具體數據量化。

 - 話雖如此，Arm AArch64 晶片在廣泛的應用領域中已相當普及或正走向普及，這些領域從「傳統」嵌入式系統的一端，延伸至行動電話、折疊式設備、桌上型電腦、車輛自主控制器、資料中心伺服器等，一直到高效能超級電腦。

 - 支持此觀點的證據不勝枚舉，且通常易於公開驗證。

 - 可以公平地說，這是一個持續的現實，在可預見的未來不太可能停止向上和橫向發展的趨勢。

 - 為這些領域建置的軟體堆疊主要使用 AArch64 Linux 核心建置。

 - 無論底層處理器架構為何，Rust 在所有此類領域都呈現出具有吸引力的價值主張。

 - **因此，Rust aarch64-unknown-linux-gnu 目標平台的生態系統在長期上呈現出非常強大的可行性。**

**2.b. 長期支援該目標平台的可行性應是清楚的。**

 - 這方面很難以具體數據量化。

 - 與前一點同理，鑑於 AArch64 晶片部署日益普及以及 Rust 的一般價值主張，值得指出的是，**支援 Rust aarch64-unknown-linux-gnu 目標平台在長期上呈現出非常強大的可行性。**

 - 請注意，核心團隊為 Arm 建立了一個[「標記團隊」](https://github.com/rust-lang/team/blob/master/teams/arm.toml)以及 [t-compiler/arm Zulip 串流](https://zulip-archive.rust-lang.org/242906tcompilerarm/index.html)。這些構成了 aarch64-unknown-linux-gnu（以及其他 Arm 目標平台）支援體系的重要組成部分。Arm 的 Rust 團隊在兩者中均有代表。

**2.c. 該目標平台在 Rust 開發者社群中必須有廣泛且深厚的興趣。**

 - 這方面很難以具體數據量化。

 - 一般而言，可以公平地說，**Rust 開發者社群對 aarch64-unknown-linux-gnu 目標平台已有廣泛且深厚的興趣**。

 - 同樣可以公平地說，將 AArch64 系統作為自我託管開發環境的使用呈現出明顯的上升趨勢。

 - 大多數主要作業系統環境都支援在基於 AArch64 的系統上進行本地開發，且此趨勢持續增長。

 - 作為一個相關說明：支援 Windows AArch64 目標平台的工作正在緩慢但穩定地推進，最初針對跨平台開發。這必然會趨向本地開發。

 - 因此，**開發者對 aarch64-unknown-linux-gnu 上 Rust 的興趣在中長期內很可能持續增長。**

**2.d. 該目標平台必須服務於跨多個組織或專案的多位 Rust 生產環境使用者的利益。**

 - 這方面很難以具體數據量化。

 - 大多數主要的 Arm 軟體生態系統合作夥伴要麼已廣泛使用 Rust，要麼正在積累廣泛使用的基礎。幾個公開已知的例子包括 Microsoft、Google 和 Amazon，此外還有許多其他組織。

 - Arm 本身將 Rust 視為在多個處理器產品組合中建立更廣泛的水平安全與保安基礎的重要元件。

 - Arm 已專門組建了一個小型團隊來協助改進 aarch64-unknown-linux-gnu 目標平台的 Rust。該團隊已納入核心團隊建立的 [Arm「標記團隊」](https://github.com/rust-lang/team/blob/master/teams/arm.toml)以及 [t-compiler/arm Zulip 串流](https://zulip-archive.rust-lang.org/242906tcompilerarm/index.html)。

 - **這些組織對 aarch64-unknown-linux-gnu 的支援很可能隨著基於 AArch64 晶片系統日益普及而持續增長。**

上方[指導說明](#Guide-level-explanation)章節中第 3.a 至 3.c 點在下方的[待議問題](#unresolved-questions)章節中處理。

## 缺點
[drawbacks]: #drawbacks

**將 Rust aarch64-unknown-linux-gnu 提升至 Tier-1 沒有任何預期的缺點。**

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

基於上述敘述，作者認為現在從策略上將 aarch64-unknown-linux-gnu 提升至 Tier-1 是明智之舉。

- 納入 Tier-1 類別很可能是一個自我維持的行動，因為它將促進更嚴格的審查，並以品質提升作為回報。有了這個回報，Rust 的興趣將在 AArch64 背景下乃至更廣泛地進一步增長。

- 有些軼事顯示，缺乏 Tier-1「標章」已被視為增加此目標平台 Rust 影響力的障礙。組織傾向於將 Tier-1 分類與更高品質、適合關鍵專案、長久性等聯繫起來。有了合理的 Tier-1 標章，此類組織將傾向於在生產環境中推廣 Rust 的使用。

因此，**沒有充分有力的理由不繼續推進將 aarch64-unknown-linux-gnu 提升至 Tier-1。**

## 先前技術
[prior-art]: #prior-art

- 現有的 Tier-1 目標平台即為先前技術。

- 值得一提的是，從未有任何非 i686 或 x86_64 的目標平台被提升至 Tier-1。這些目標平台本來就支援自我託管開發，可以說這是它們成熟的主要原因。

- 因此，aarch64-unknown-linux-gnu 目標平台是一片相對未知的領域。

然而，如本文中強調的，**aarch64-unknown-linux-gnu 目標平台現在已展現出目標平台分級政策要求的 Tier-1 目標平台所需特性。**

## 待議問題
[unresolved-questions]: #unresolved-questions

沒有待議的問題或議題。

## 未來可能性
[future-possibilities]: #future-possibilities

作為第一個被考慮提升至 Tier-1 的非 i686 和非 x86_64 目標平台，aarch64-unknown-linux-gnu 目標平台很可能為未來其他 AArch64 和非 AArch64 目標平台的提升樹立先例。
