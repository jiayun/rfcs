> 本文為 [RFC 3595](https://rust-lang.github.io/rfcs/3595-move-crates-io-team-under-dev-tools.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: move-crates-io-team-under-dev-tools
- Start Date: 2024-03-25
- RFC PR: [rust-lang/rfcs#3595](https://github.com/rust-lang/rfcs/pull/3595)
- Rust Issue: N/A

## 摘要

本 RFC 提議將 Crates.io 團隊合併至 Dev tools 團隊，成為其子團隊。Crates.io 與 Dev tools 團隊本身的成員組成維持不變。[^subteam]

[^subteam]: 注意：子團隊的成員並不自動成為上層團隊的直接成員。因此，Crates.io 的成員將屬於更廣泛的 Dev tools 團隊家族，但*不*是該團隊的直接成員。實際上，這意味著（除其他事項外）Crates.io 團隊成員不具備直接 Dev tools 團隊成員所擁有的核准權限，但 Crates.io 團隊成員可以擔任 Dev tools 的領導委員會代表。

## 動機

與其他團隊相比，Crates.io 團隊的成員基礎相當小，無論從頂層成員數或子團隊數量來看皆是如此。它是唯一一個沒有任何子團隊的團隊[^subteam-requirement]。

截至 2024-03-19：

| 團隊 | 頂層成員數 | 子團隊/工作組/專案組數[^count] |
|--|--|--|
| Crates.io | 8 | 0 |
| Compiler | 15 | 31 |
| Dev tools | 6 | 11 |
| Infrastructure | 6 | 4 |
| Language | 5 | 19 |
| Library | 6 | 7 |
| Moderation[^mods] | 2 | 2 |

[^count]: 透過在 [Teams repo](https://github.com/rust-lang/team) 中搜尋 `subteam-of = "team-id"` 所計算得出
[^mods]: Moderation 團隊是一個特殊案例，成為其成員需要高度的社群信任並承擔艱難的工作，而且 Moderation 團隊的工作始終需要在領導委員會中佔有一席之地，儘管他們的規模也很小。

此外，在為數不多的 crates.io 團隊成員中，許多人要麼沒有足夠的時間和精力服務於領導委員會，要麼存在潛在的利益衝突（即受雇於 Rust 基金會），使他們不是擔任領導委員會代表的最佳人選。

[^subteam-requirement]: 本 RFC 並非在提議任何類似「頂層團隊必須擁有子團隊」的要求（此類要求留待未來的 RFC 提議）。指出 Crates.io 團隊是唯一沒有子團隊的頂層團隊，僅是一個訊號，說明 Crates.io 團隊與其他頂層團隊不具可比性。

[RFC 3392](https://github.com/rust-lang/rfcs/blob/master/text/3392-leadership-council.md#top-level-teams) 概述了通常使一個團隊具備「頂層」資格的條件。雖然可以爭辯說 Crates.io 團隊符合這些條件，但有兩個方面可以說並不完全吻合：

* 「擁有不屬於其他任何團隊職責範圍子集的職責範圍」：這一點很難確切地加以論證，因為大多數團隊並沒有明確界定的職責範圍，但有人可以主張 Crates.io 的職責範圍是多個團隊職責範圍的子集（此觀點詳見「替代方案」一節）。

* 「是其職責範圍所有方面的最終決策者」：涉及 crates.io 團隊的許多決策，最終往往歸屬於以下一種或多種情形：
  * 由基金會處理的法律決策或資金事務
  * 由 Infrastructure 團隊做出的托管決策
  * 與 Cargo 介接的功能

  雖然 Crates.io 團隊確實參與這些決策並負責執行，但 Crates.io 團隊是否為運營 crates.io 所有方面的最終決策者，仍有待商榷。

過去，一個團隊是否為「頂層」並沒有太大影響。然而，自從 [RFC 3392](https://github.com/rust-lang/rfcs/pull/3392) 引入以頂層團隊資格為基礎進行代表制的領導委員會後，情況已不再如此。RFC 3392 明確指出需要重新審視哪些團隊屬於頂層，而本提案是繼 [RFC 3533]（將 Release 團隊移至 Infrastructure 團隊旗下）之後，第二次進行此類重新審視的嘗試。

目前，代表制的負擔既不具生產力也不公平：由於 Crates.io 團隊規模較小，團隊集體花費在領導委員會代表職務上的時間比例更高。此外，Crates.io 的領導委員會代表所代表的人數，少於其他團隊代表所代表的人數。

就實際決策而言，Crates.io 子團隊在 crates.io 相關議題上保留所有決策權（即本提案不改變任何特定決策的制定者，純粹是委員會代表制的調整）。若 Dev tools 團隊日後選擇以不同方式重組，此情況可能會有所改變。

## 實施細節

一旦本提案獲得通過，Crates.io 團隊將成為 Dev tools 的子團隊。Dev tools 團隊的頂層形式不變。

Dev tools 團隊的委員會代表將繼續在委員會中任職，而 Crates.io 代表則將立即停止在任何情況下被計為代表。[^plan]

[^plan]: 目前有一項非正式計劃：Carol Nichols 將卸任 Crates.io 代表一職，由 Eric Huss 接任，但此事將在合併後透過 Dev tools 團隊內部程序正式確定。

## 替代方案

### 將 Crates.io 合併至 Infrastructure

Crates.io 使用諸如 Fastly、CloudFront、S3、Heroku、GitHub 等由 Infrastructure 團隊管理的基礎設施和服務。確實可以主張 Crates.io 團隊應隸屬於此，然而，docs.rs 團隊處境類似，卻是 Dev tools 的子團隊。

### 同時成為 Dev tools 和 Infra 的子團隊

Types 團隊為此提供了先例；從技術上講，Types 團隊同時是 Compiler 和 Lang 團隊的子團隊。然而，teams repo 並不真正支援多重繼承。Crates.io 團隊希望特別與 Cargo 團隊建立更緊密的關係，並認為與 Infra 團隊的關係可以延續現有方式。

### 建立新團隊

Crates.io 團隊職責範圍的某些方面更偏向政策決策，而非實作細節，例如 Crates.io 應公開呈現每個 crate 的哪些資訊、如何處理不同的 crate 所有權情況，或網站應支援哪些瀏覽器。

可以設立一個新團隊，專門負責此類政策問題以及其他目前已提交至領導委員會的問題。喜歡思考和討論政策的人，可能會喜歡加入這個團隊，且不必承擔實作政策的責任。而負責實作政策的人，則可能喜歡不必負責制定政策。

然而，目前尚不清楚設立政策團隊是否可行且值得期待。若可行，此分工可作為未來的改進方向；本 RFC 並不排除此種可能。

## 先前藝術

衷心感謝 Ryan Levick 的 [RFC 3533]，本文有許多內容是從中複製貼上的。❤️

[RFC 3533]: https://github.com/rust-lang/rfcs/pull/3533
