> 本文為 [RFC 2835](https://rust-lang.github.io/rfcs/2835-project-safe-transmute.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `project-safe-transmute`
- Start Date: 2019-12-06
- RFC PR: [rust-lang/rfcs#2835](https://github.com/rust-lang/rfcs/pull/2835)
- Rust Issue: N/A

## 摘要
[summary]: #summary

成立一個專案小組，目的是圍繞型別之間安全 transmute 的主題設計後續的 RFC。
* 本 RFC 明確建立於 [FFI unwinding 專案小組 RFC](https://github.com/rust-lang/rfcs/pull/2797/files) 所引入的流程之上。
* 小組的主要目標是決定如何以安全的替代方案取代大多數 [`std::mem::transmute`][transmute] 的使用場景。
  * 後續目標可能包含擴展其他因安全 transmute 而得以實現的語言功能，例如對 union 欄位的安全讀取。

## 動機
[motivation]: #motivation

在 Rust 中將一種型別 transmute 為另一種型別（或反向操作）是極其危險的——危險到 [std::mem::transmute][transmute] 的文件本質上就是一長串關於如何避免這樣做的說明。然而，transmute 在許多時候仍是必要的，尤其是在較底層的情境中，當複製位元組的代價高得令人無法接受時。舉例來說，在對效能極度敏感的使用案例中，可能有必要直接從位元組進行 transmute，而非明確地將位元組從緩衝區複製到結構體中。

基於此事實，[許多][zerocopy] [外部][safe-transmute] [函式庫][bytemuck]已被開發出來以解決這個問題，但至今沒有任何一個函式庫能在此領域確立自身為明確的首選。此外，儘管在函式庫層面大幅改善不安全 transmute 是可行的，但將此類功能納入標準函式庫，將為更多目前仍屬不安全的功能帶來安全構造的可能性。

基於這些理由，我們計畫從既有技術中汲取經驗，以實作一種以安全方式 transmute 型別的標準途徑。

### safe transmute 專案小組詳情

[儲存庫][repository]

初始引導人：

* [rylev (Ryan)](https://github.com/rylev)

語言團隊聯絡人：

* [joshtriplett (Josh)](https://github.com/joshtriplett)

#### 章程
[charter]: #charter

safe transmute 專案小組的初始範疇如下：

* 定義 API，以完全記憶體安全的方式在型別之間實現零複製 transmute

一旦達成此範疇，小組可繼續致力於作為安全 transmute 自然延伸的功能，例如對 union 欄位的安全讀取。

#### 限制與考量事項

在工作過程中，專案小組應考量各種限制與考量事項：

* 此功能旨在服務對效能敏感的工作負載
* 安全性至關重要，因為現有的不安全 API 已提供 transmute 的途徑

#### 加入專案小組

如同任何 Rust 小組，safe transmute 專案小組致力於以公開透明的方式運作並歡迎各方參與。詳情請造訪[儲存庫][repository]。

## 缺點
[drawbacks]: #drawbacks

* 本項工作的範疇可能尚不足以成立獨立專案小組。
* 可以主張設計空間尚未被充分探索——現有眾多函式庫都在處理此問題卻無一成為明確的「首選」便是佐證——因此此問題應留給函式庫進一步迭代。我們認為，雖然現有函式庫中沒有明確的勝出者，但它們已足夠穩定、足夠精簡，且共享了足夠多的實作特徵，已準備好讓社群在標準函式庫中凝聚於一個設計方向。

## 先前技術
[prior-art]: #prior-art

專案小組的成立最初在 [FFI unwind 專案小組 RFC][ffi unwind] 中被討論。如該 RFC 所述，此工作小組可被視為當前[「引導式專案小組」提案][shepherd]的前身。

## 未解決問題與未來可能性
[unresolved-questions]: #unresolved-questions

由於本 RFC 僅是正式確立專案小組的成立，它有意將專案範疇內的所有技術細節留待後續解決。

## 未來可能性
[future-possibilities]: #future-possibilities

專案小組將從相當[有限的範疇][charter]出發，但若初步致力於設計並穩定安全 transmute 型別間的 API，至少還有一個領域可由本小組進一步拓展：對 union 欄位的安全讀取。

[transmute]: https://doc.rust-lang.org/std/mem/fn.transmute.html
[ffi unwind]: https://github.com/rust-lang/rfcs/pull/2797
[zerocopy]: https://docs.rs/zerocopy
[safe-transmute]: https://docs.rs/safe-transmute
[bytemuck]: https://docs.rs/bytemuck
[shepherd]: http://smallcultfollowing.com/babysteps/blog/2019/09/11/aic-shepherds-3-0/
[repository]: https://github.com/rust-lang/project-safe-transmute
