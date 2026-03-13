> 本文為 [RFC 3327](https://rust-lang.github.io/rfcs/3327-lang-team-advisors.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

---
title: Lang team advisors RFC
---

- Feature Name: N/A
- Start Date: 2022-09-21
- RFC PR: [rust-lang/rfcs#3327](https://github.com/rust-lang/rfcs/pull/3327)
- Rust Issue: N/A

## Summary
[summary]: #summary

建立 lang 團隊的一個新子團隊，名為 **Lang Team Advisors（語言團隊顧問）**：

* 顧問是指其意見與判斷受到 lang 團隊高度重視的人員。
* 當 lang 團隊進行 FCP 決策時，顧問會收到通知；他們無需明確批准，但可以提出阻斷性反對意見。
* 顧問通常不需要出席會議，除非該會議與其專業領域有關。

## Motivation
[motivation]: #motivation

有許多人定期協助 Rust 社群，尤其是在語言設計決策方面對 lang 團隊貢獻良多，但基於各種原因，將他們加入為正式成員並不適合。實際上，若其中一位提出反對意見，往往會受到相當大的重視，然而我們的流程並沒有任何官方方式來認可他們。lang 團隊顧問子團隊填補了這個缺口，讓我們能夠公開認可顧問的貢獻，並賦予他們提出可阻斷 FCP 的正式反對意見的能力。

Lang 團隊顧問在以下幾種情況下非常有用：

* 受邀加入但因無暇出席會議等原因而婉拒的人，可能會發現顧問團隊更為合適，有助於讓他們持續參與 Rust 專案（並認可其貢獻）。
* 顧問非常適合那些在特定主題上定期受到諮詢、但對 Rust 語言設計的所有面向並不感興趣的領域專家。
* 顧問也可以作為成為正式成員的跳板：讓團隊有機會在承諾正式成員資格之前，先認可積極參與的人員。

## Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

**lang-team advisors** 是 lang 團隊的子團隊，包含 lang 團隊定期諮詢的人員。當 lang 團隊透過 FCP 做出決策時，顧問會收到通知；雖然他們不需要明確批准（例如勾選核取方塊），但顧問可以提出阻斷性反對意見。

顧問團隊的成員通常是領域專家或時間與精力有限的 Rust 社群成員。顧問團隊讓我們能夠正式化他們與 Rust 的關係，而無需要求他們承擔成為 lang 團隊成員的完整責任。顧問團隊也可以作為邁向正式成員的有益跳板，讓某人有機會更全面地參與 lang 團隊的流程。

## Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

### 新增 lang-team advisor

Lang 團隊顧問透過[與一般 lang 團隊成員相同的流程][new-member-process]加入：

[new-member-process]: https://github.com/rust-lang/lang-team/pull/174/

* 任何 lang 團隊成員都可以傳送訊息提名 lang-team advisor。
    * 訊息應包含一份簡短說明，回答以下問題。提供具體範例特別有幫助（例如，我們在某個時間點徵詢了他們的意見）。

以下是我們在決定某人是否適合擔任 lang 團隊顧問時所問自己的問題。

* 我們在**審議**時是否定期徵詢此人的意見？
    * 例如，在分類討論中，我們是否經常說「讓我們聽聽這個人的想法」。
* 此人是否對某個領域或 Rust 的某個特定部分有專業知識？或者，他們是否對 Rust 有廣泛的了解？
* 即使經過漫長的爭論，如果你知道此人對某個設計有疑慮，你是否會希望在聽取他們的意見之前阻止該設計繼續推進？

當然，[lang 團隊成員資格的問題][new-member-process]也同樣適用，但這些屬於「加分項目」；顧問的門檻較低。（且有關出席會議或其他團隊職責的要求均不適用。）

當主要因為特定專業領域而新增顧問時，我們應在 `lang-team-advisors.toml` 檔案的註解中記錄該專業領域。

### 移除 lang-team advisor

顧問可依其要求被移除，或在團隊認為其長期處於非活躍狀態時被移除。然而，顧問（如同任何團隊成員）可以自由地休假，並維持生活與 Rust 之間的平衡。

### 融入決策流程

rust repo 中將有一個團隊（`rust-lang/lang-team-advisors`）。當 lang 團隊發起 FCP 時，我們將抄送此團隊，讓他們知悉此事。顧問將能夠透過 rfcbot 的「concern（疑慮）」功能，或未來決策工具中的同等功能，提出阻斷性反對意見。（作為臨時措施，在 rfcbot 包含此功能之前，團隊成員可應顧問要求代為提出疑慮。）

顧問融入 lang 團隊[決策流程](https://lang-team.rust-lang.org/decision_process/reference.html)的具體細節如下：

* 與 lang 團隊成員一樣，顧問可以對 FCP 提出阻斷性疑慮。預期顧問將與實作者合作，以令各方滿意的方式解決疑慮。
* 與 lang 團隊成員不同的是，顧問無法堅持疑慮以防止其被否決；只有正式的 lang 團隊成員才能選擇堅持疑慮。若「除一名以外」的所有 lang 團隊成員都同意某疑慮已被充分聆聽和理解，則顧問提出的疑慮可被否決（此規則確保顧問沒有動機代替正式成員「代理」疑慮）。

### 融入實驗流程

若有 lang 團隊成員批准，顧問可以擔任[實驗性功能閘道](https://lang-team.rust-lang.org/how_to/experiment.html)的聯絡人。這僅建議適用於定期出席分類/設計會議、且對哪些內容可能具爭議性或可能被接受有強烈判斷力的顧問（而非僅為領域專家但並未關注 Rust 所有面向的顧問）。

## Drawbacks
[drawbacks]: #drawbacks

### 更多可提出阻斷性反對意見的來源

將會有比以前更多的人能夠提出阻斷性反對意見。然而，請注意，我們只會將那些無論如何我們都會徵詢意見且很可能據此阻斷的人加入名單，因此這主要在我們不謹慎地添加顧問時才會成為問題。

### 記錄過時的潛在風險

保持團隊成員名單的更新一直是項挑戰，而這又新增了一份名單。

## Rationale and alternatives
[rationale-and-alternatives]: #rationale-and-alternatives

lang 團隊已定期與許多我們視為潛在顧問候選人的人進行諮詢。主要的替代方案是繼續使用現有的臨時機制進行此類諮詢。

## Prior art
[prior-art]: #prior-art

compiler 團隊的貢獻者團隊有許多用途，其中之一是可以加入在編譯器特定領域有所貢獻、但並非整個編譯器程式碼庫的整體維護者或專家的成員。它也可以作為邁向完整 compiler 團隊成員資格的跳板。lang-team advisors 可以扮演類似的角色。

## Unresolved questions
[unresolved-questions]: #unresolved-questions

無。

## Future possibilities
[future-possibilities]: #future-possibilities

近期趨勢是組建專門的子團隊，例如[型別團隊](https://github.com/rust-lang/rfcs/pull/3254)，專注於語言的特定領域。我們希望讓這些團隊的成員在發現與其專業領域相關的問題時，能夠提出阻斷性反對意見。雖然我們可以將這些團隊的成員以個人身分加入為顧問，但我們也可以選擇整體認可該團隊。
