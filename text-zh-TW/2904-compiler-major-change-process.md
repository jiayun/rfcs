> 本文為 [RFC 2904](https://rust-lang.github.io/rfcs/2904-compiler-major-change-process.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

# 重大變更提案 RFC

- Feature Name: N/A
- Start Date: 2020-05-07
- RFC PR: [rust-lang/rfcs#2904](https://github.com/rust-lang/rfcs/pull/2904)
- Rust Issue: N/A

## 摘要
[summary]: #summary

為編譯器團隊引入**重大變更流程**。此流程具有以下目標：

* 公告重大變更，讓團隊有機會表達意見；
* 透過事先指定審查者，協助調整工作量與審查能力之間的比例；
* 避免過多的流程負擔。

其意圖是：如果您計劃對編譯器進行某些「重大變更」，您將從此流程開始。提案可能直接獲得批准，但如果變更更具爭議性或複雜性，我們可能在達成最終決定之前，將其升級為設計會議、更詳細的書面說明或完整的 RFC。

此流程不適用於新增語言功能，但可用於較小的功能，例如向編譯器新增新的 `-C` 旗標。

## 動機
[motivation]: #motivation

隨著編譯器日趨複雜，追蹤發生的事情變得越來越困難。目前我們沒有清晰的管道，讓人們以輕量級的方式表達他們對可能影響其他開發者的「重大變更」的意圖（並可能獲得回饋）。

我們的目標是建立一個表達意圖的管道，介於開啟 PR（可能在該 PR 上 cc 其他人）和建立編譯器團隊設計會議提案或 RFC 之間。

### 目標

我們對 MCP 的目標如下：

* 鼓勵進行重大變更的人撰寫至少幾段關於他們計劃做什麼的說明。
* 確保編譯器團隊的成員知悉該變更正在進行，並有機會回應。
* 確保每個提案都有一個「附議者」，即團隊中認為這是個好主意的某位專家。
* 確保重大變更有一位已指定且願意的審查者。
* 避免大型、全面的 PR 「突如其來」出現在某人的審查佇列中。
* 避免 PR 因為不清楚需要哪個層級的批准才能合併而陷入停滯的現象。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### 重大變更提案

如果您希望對編譯器進行[重大變更]，流程如下：

[重大變更]: #What-constitutes-a-major-change

* 使用[重大變更範本]在 [rust-lang/compiler-team] 儲存庫開啟一個追蹤 issue。
    * 機器人將自動在 `#t-compiler/major changes` 串流中為您建立一個 Zulip 主題。
    * 如果有疑慮被提出，您可能需要修改提案以解決這些疑慮。
    * 或者，您可以提交[設計會議提案]以進行更長、更集中的討論。
* 重大變更提案若要被接受，需要滿足三個條件：
    * 一位或多位**審查者**，承諾審查該工作。如果提案者打算指導他人，這可以是提案者本身。
    * 一位**附議者**，即編譯器團隊成員或贊同該想法的貢獻者，但不是提案的發起人。
    * 一個**最終評論期**（等待 10 天，給予人們評論的時間）。
        * 如果變更很容易被撤銷，且/或進一步的反對意見被認為不太可能出現，則可以跳過 FCP。例如，如果之前已有大量討論，通常就會如此。
* 一旦 FCP 完成且沒有未解決的疑慮，PR 就可以開始合併。
    * 如果這些 PR 進行了影響穩定程式碼的對外可見變更，則 MCP 或 PR 必須使用 `rfcbot fcp merge` 評論來批准。

### 條件式接受

部分重大變更提案將被條件式接受。這表示我們希望看到該工作合併，但我們希望在有時間積累經驗後，重新評估是否要致力於該設計的決定。我們應該盡量明確說明我們想要評估的事項，以及理想上的時間表。

### 延後或不接受

部分提案將不會被接受。可能的原因包括：

* 您可能被要求在達成最終決定之前先進行一些原型設計或實驗
* 這個想法可能是合理的，但可能沒有足夠的審查能力，或者可能只是同時有太多其他事情在進行。
* 這個想法可能很好，但可能被判斷為最終的程式碼太複雜而難以維護，且不值得付出代價。
* 這個想法可能存在缺陷，或者收益不夠充分。

[rust-lang/compiler-team]: https://github.com/rust-lang/compiler-team
[設計會議提案]: https://forge.rust-lang.org/compiler/steering-meeting.html

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 如果有人開啟了看起來像是重大變更的 PR，但*沒有*經過此流程，該怎麼辦？

該 PR 應被關閉或標記為已封鎖，並附上請求先建立重大變更提案的說明。

如果 PR 描述已包含可用作 MCP 的適合文字，則只需將其複製並貼上到 MCP issue 中。一致地使用 issue 有助於確保工具和流程順暢運作。

### 在 MCP 被接受之前，我可以實驗性地進行程式碼開發嗎？

當然可以！您可以自由地進行 PR 開發或撰寫程式碼。但那些 PR 應被標記為實驗性的，且不應合併，也不應期望任何人審查它們（除非有人願意）。

### 什麼構成重大變更？

大致上的直覺是「需要更新 [rustc-dev-guide] 或 [rustc book] 的內容」。換句話說：

* 改變編譯器某些部分架構的內容，因為這是 rustc-dev-guide 旨在記錄的內容。
* 影響很多人的簡單變更，例如更改非常常用的型別名稱或更改編碼慣例。
* 新增編譯器旗標或其他對外可見的變更，這些應該（最終）記錄在 rustc book 中。然而，這僅適用於「較小」的調整，而非可能影響大量使用者的重大事項。（另外，對外可見的變更在落地到穩定版之前需要完整的 FCP，但 MCP 可以是提出想法的好方式。）

請注意，在某些情況下，變更可能被認為**太大**，需要完整的 FCP 或 RFC 才能推進。這可能發生在重大的對外可見變更或對架構足夠大的變更上。編譯器團隊負責人可以做出此判斷。

請注意，是否為重大變更提案與受影響的程式碼行數不一定相關。重新命名一個方法可能影響大量行數，甚至需要編輯 rustc-dev-guide，但它可能不是重大變更。同時，更改被廣泛使用的名稱可能構成重大變更（例如，將編譯器中的 `tcx` 上下文重新命名為其他名稱將是一個重大變更）。

[rustc-dev-guide]: https://rustc-dev-guide.rust-lang.org
[rustc book]: https://doc.rust-lang.org/rustc/index.html

### 對外可見的變更需要 rfcbot fcp

MCP 的「附議」流程僅用於就我們計劃使用的技術架構達成共識。它不足以穩定新功能或進行對外可見的變更，例如新增 `-C` 旗標。為此，需要 `rfcbot fcp`（或者如果變更足夠大，可能需要 RFC）。

特別是對於合併編譯器旗標，一個好的方法是從引入 `-Z` 旗標的 MCP 開始，然後在後來的 PR 中將旗標移動到 `-C` 來「穩定化」它（這需要 `rfcbot fcp`）。

重大變更提案對於語言變更或影響 cargo 的變更是不夠的。

### 開啟 MCP 的步驟

* 使用[重大變更範本]在 [rust-lang/compiler-team] 儲存庫開啟追蹤 issue。
* 在 `#t-compiler/major changes` 串流中建立一個 Zulip 主題：
  * 主題應命名為類似「modify the whiz-bang component compiler-team#123」的形式，描述變更並連結到追蹤 issue。
  * 該串流將用於人們提問或提出變更建議。

### 在 compiler-team 儲存庫的追蹤 issue 上應該留下哪些類型的評論？

請將技術討論引導到 Zulip 串流。

compiler-team 儲存庫的 issue 旨在流量低且用於程序目的。請注意，若要「附議」一個設計或提出審查意願，您應該是熟悉該程式碼的人，通常但不一定是編譯器團隊成員或貢獻者。

* 宣布您「附議」或批准該設計。
* 宣布您能夠審查或指導該工作。
* 注意您不希望被忽視的疑慮。
* 宣布提案將進入 FCP 或已被接受。

### 如何登記為審查者、登記批准意見或提出反對意見？

這些類型的程序性評論可以留在 issue 上（在 Zulip 中留下訊息也很好）。請參閱上一節。

### 誰來決定疑慮是否未解決？

通常，特定領域的專家將在此達成共識。但如果需要「決定勝負」的投票或判斷，編譯器團隊負責人將做出最終決定。

### 過去有哪些重大變更的例子？

以下是過去進行的一些需要重大變更流程的變更示例：

* 全面翻新我們對 crate 元資料進行編碼的方式
* 合併 gcx、tcx arenas
* 重新命名廣泛使用的核心抽象，例如 `Ty` 型別
* 引入 cargo pipelining
* 新增公開某個小型變體的 `-C` 旗標

### 有哪些對重大變更流程來說太大的例子？

以下是一些對重大變更流程來說太大，或至少需要輔助設計會議或更完善的設計才能推進的變更示例：

* 引入增量編譯或查詢系統
* 引入 MIR 或某種新的 IR
* 引入並行執行
* 新增 ThinLTO 支援

### 有哪些對重大變更流程來說太小的例子？

以下是一些不需要任何 MCP 的事項示例：

* 在元資料中新增新資訊
* 修復 ICE 或調整診斷訊息
* 重新命名「較少被廣泛使用」的方法

### 重大變更提案何時應該被關閉？

重大變更提案可以在以下情況下關閉：

* 由作者關閉，如果他們已對追求該提案失去興趣。
* 由團隊負責人或專家關閉，如果來自團隊關鍵成員的強烈反對意見看起來不太可能被克服。
* 由進行分流的人員關閉，如果已有三個月的不活躍狀態。在這種情況下，如果人們希望「重振」它，應可以自由地重新開啟 issue。

## 重大變更提案的範本

[重大變更範本]: #Template-for-major-change-proposals

重大變更提案的範本如下：

```
# What is this issue?

This is a **major change proposal**, which means a proposal to make a notable change to the compiler -- one that either alters the architecture of some component, affects a lot of people, or makes a small but noticeable public change (e.g., adding a compiler flag). You can read more about the MCP process on https://forge.rust-lang.org/.

**This issue is not meant to be used for technical discussion. There is a Zulip stream for that. Use this issue to leave procedural comments, such as volunteering to review, indicating that you second the proposal (or third, etc), or raising a concern that you would like to be addressed.**

# MCP Checklist

* [x] MCP **filed**. Automatically, as a result of filing this issue:
  * The @rust-lang/wg-prioritization group will add this to the triage meeting agenda so folks see it.
  * A Zulip topic in the stream `#t-compiler/major changes` will be created for this issue.
* [ ] MCP **seconded**. The MCP is "seconded" when a compiler team member or contributor issues the `@rustbot second` command. This should only be done by someone knowledgable with the area -- before seconding, it may be a good idea to cc other stakeholders as well and get their opinion.
* [ ] **Final comment period** (FCP). Once the MCP is approved, the FCP begins and lasts for 10 days. This is a time for other members to review and raise concerns -- **concerns that should block acceptance should be noted as comments on the thread**, ideally with a link to Zulip for further discussion.
* [ ] MCP **Accepted**. At the end of the FCP, a compiler team lead will review the comments and discussion and decide whether to accept the MCP.
  * At this point, the `major-change-accepted` label is added and the issue is closed. You can link to it for future reference.

**A note on stability.** If your change is proposing a new stable feature, such as a `-C flag`, then a full team checkoff will be required before the feature can be landed. Often it is better to start with an unstable flag, like a `-Z` flag, and then move to stabilize as a secondary step.

# TL;DR

*Summarize what you'd like to do in a sentence or two, or a few bullet points.*

# Links and Details

*Add a few paragraphs explaining your design. The level of detail should be
sufficient for someone familiar with the compiler to understand what you're
proposing. Where possible, linking to relevant issues, old PRs, or external
documents like LLVM pages etc is very useful.*

# Mentors or Reviewers

*Who will review this work? If you are being mentored by someone, then list
their name here. If you are a compiler team member/contributor, and you
intend to mentor someone else, then you can put your own name here. You can
also leave it blank if you are looking for a reviewer. (Multiple names are ok
too.)*
```

## 缺點
[drawbacks]: #drawbacks

這增加了程序性負擔。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為什麼不使用 FCP 流程來進行批准？

我們選擇不要求普通的 rfcbot fcp，因為那感覺太繁瑣。我們希望這是輕量級的。要求至少一個人批准似乎是最低限度的流程。

## 先前技術
[prior-art]: #prior-art

這類事情的現有做法是，人們直接撰寫 PR，或者有人開啟一個 Zulip 主題並 ping 一組合適的人。這在實踐中通常效果良好，但也可能導致意外，即利益相關者被忽視。此外，它沒有提供任何管理審查負載或在大量程式碼編寫之前有機會表達疑慮的手段。

此想法大致上是基於許多瀏覽器採用的「intent to ship」慣例。例如，請參閱 Mozilla 的 [Exposure Guidelines](https://wiki.mozilla.org/ExposureGuidelines) 或 Chrome 的[功能發布](https://www.chromium.org/blink/launching-features)流程。然而，與這些流程不同，它也適用於內部重構以及（較小的）對外可見功能。

RFC 本身是一種「重大變更提案」，但它們更為重量級，適用於較長的討論或更具爭議性的決定。它們最終會向更廣泛的受眾徵求回饋，並且需要所有團隊成員在被接受之前積極同意。MCP 流程旨在成為我們可以用來提出和公告想法，並迅速達成共識的工具——或者，如果發現爭議，則將提案移至更複雜的流程。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無。

## 未來可能性
[future-possibilities]: #future-possibilities

此程序的細節肯定會演進，我們不期望為每次此類演進使用 RFC 流程。本 RFC 的主要重點是批准對編譯器重大變更採用**強制性重大變更流程**。
