> 本文為 [RFC 1683](https://rust-lang.github.io/rfcs/1683-docs-team.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2016-07-21
- RFC PR: [rust-lang/rfcs#1683](https://github.com/rust-lang/rfcs/pull/1683)
- Rust Issue: N/A

## Summary
[summary]: #summary

為 Rust 專案建立一個負責文件的團隊。

## Motivation
[motivation]: #motivation

[RFC 1068] 為 Rust 專案引入了聯邦治理模型，並設立了幾個初始的子團隊。在[原始子團隊清單][original subteam list]之後有一段說明：

[RFC 1068]: https://github.com/rust-lang/rfcs/blob/master/text/1068-rust-governance.md
[original subteam list]: https://github.com/rust-lang/rfcs/blob/master/text/1068-rust-governance.md#the-teams

> 長遠來看，我們或許也會需要負責文件和社群活動的團隊，但可以等到需求更明確（且有足夠資源）時再成立。

現在正是成立文件子團隊的時機。

### 為何文件被排除在外

文件之所以未被納入原始清單，是因為當時不確定除了我之外是否還有其他人會加入。此外，子團隊成立的原因之一是決定誰在 RFC 共識中有投票資格，但與文件相關的 RFC 究竟會有多少，當時也不清楚。

### 先有雞還是先有蛋

然而，子團隊的工作不僅限於 RFC。引用該 RFC 的說法：

> * 引導子團隊領域的 RFC。一如既往，這意味著 (1) 確保相關利害關係人知悉該 RFC，(2) 努力釐清各種設計取捨與替代方案，以及 (3) 協助建立共識。
> * 接受或拒絕子團隊領域的 RFC。
> * 為子團隊領域制定哪些變更需要 RFC 的政策，並審查不需要 RFC 的直接 PR 變更。
> * 授權子團隊領域的審查者權限。`r+` 的能力不限於團隊成員，事實上，獲得 `r+` 權限是邁向團隊成員資格的良好跳板。每個團隊應制定審查政策、管理審查權限，並確保審查能及時完成。（感謝 Nick Cameron 的建議。）

前兩點關於 RFC 本身，但後兩點與文件更為相關。特別是決定誰獲得 `r+` 權限這件事非常重要。這方面缺乏明確性是個遺憾，也導致了先有雞還是先有蛋的困境：沒有文件團隊，就不清楚如何更積極地參與 Rust 的文件工作；但沒有人加入團隊，也就沒有理由成立團隊。因此，我認為一個小型的初始團隊可以打破這個僵局，並為新貢獻者的成長提供空間。

## Detailed design
[design]: #detailed-design

Rust 文件團隊將負責上述所有事項。具體而言，他們將負責 Rust 專案的以下領域：

* 標準函式庫文件
* 《The Book》及其他長篇文件
* Cargo 的文件
* 錯誤索引（Error Index）

此外，文件團隊也將以幾種方式協助生態系的文件工作。首先是顧問角色：協助想要為其 crate 撰寫更好文件的人了解如何達成目標。其次是監控整體生態系的文件現況，找出我們可以貢獻並對所有 Rustacean 產生重大影響的地方。如果 Rust 專案本身擁有出色的文件，但生態系的文件卻很糟糕，那麼人們仍然會對 Rust 的文件感到沮喪，尤其考量到我們不內建電池（anti-batteries-included）的態度。需要說明的是，這並不意味著_擁有_生態系的文件，而是以超越 Rust 專案本身的方式來做出貢獻。

我們將在 `#rust-docs` IRC 頻道協調工作，並視團隊需要定期舉行會議。定期會議對於協調更廣泛的目標非常重要，團隊成員的參與也至關重要。我們每週舉行一次會議。

### 成員

* @steveklabnik，團隊負責人
* @GuillaumeGomez
* @jonathandturner
* @peschkaj

有一條通往團隊成員資格的明確路徑非常重要；還有一些已經在進行文件工作的人並不在這份名單上。這些準則並非硬性規定，但任何最終想成為團隊成員的人都應該追求以下目標：

* 向 Rust 本身貢獻文件修補程式
* 參加文件團隊會議（對所有人開放）
* 一般情況下在 [IRC][^IRC] 上保持可聯繫，以便與他人協作

我不會對此做出精確的量化，因為這不是要達到某個具體數字；如果一個人正在做所有這些事情，將其加入團隊就應該是合理的。

[^IRC]: irc.mozilla.org 上的 #rust-docs 頻道

## Drawbacks
[drawbacks]: #drawbacks

這又是一個新團隊。我們的團隊是否太多了？我不這麼認為，但或許有人會這樣想。

## Alternatives
[alternatives]: #alternatives

主要的替代方案是不成立團隊。這是現狀，因此情況是眾所周知的。

有可能文件歸屬於「工具」的範疇，因此文件團隊或許會是工具團隊的擴展，而非一個全新的獨立團隊。或者是某個其他子團隊。

## Unresolved questions
[unresolved]: #unresolved-questions

無。
