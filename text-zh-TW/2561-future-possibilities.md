> 本文為 [RFC 2561](https://rust-lang.github.io/rfcs/2561-future-possibilities.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `future_possibilities`
- Start Date: 2018-10-11
- RFC PR: [rust-lang/rfcs#2561](https://github.com/rust-lang/rfcs/pull/2561)
- Rust Issue: N/A. The RFC is self-executing.

## 摘要
[summary]: #summary

在 `0000-template.md` RFC 範本中新增一個「未來可能性」小節，要求作者詳細說明其 RFC 可能有哪些自然的延伸，以及這可能將專案帶往哪些未來方向。此小節要求作者從「全面性」的角度思考。

## 動機
[motivation]: #motivation

### 對作者的好處

很多時候，在撰寫 RFC 時，作者可能只考慮到功能或變更提案本身，而未考量 RFC 運作的更大背景與脈絡。透過要求作者反思未來的可能性，作者本身可能會產生更高程度的自我省察。由此希望他們能考量其提案可能帶來的更大影響，以及後續可能出現哪些提案。

[#2532]: https://github.com/Centril/rfcs/blob/rfc/assoc-default-groups/text/0000-assoc-default-groups.md#future-work
[#2529]: https://github.com/Centril/rfcs/blob/rfc/hidden-impls/text/0000-hidden-impls.md#future-work-1
[#2524]: https://github.com/Centril/rfcs/blob/rfc/inferred-type-aliases/text/0000-inferred-type-aliases.md#possible-future-work
[#2523]: https://github.com/Centril/rfcs/blob/rfc/cfg-path-version/text/0000-cfg-path-version.md#possible-future-work
[#2522]: https://github.com/Centril/rfcs/blob/rfc/generalized-type-ascription/text/0000-generalized-type-ascription.md#possible-future-work
[#2401]: https://github.com/Centril/rfcs/blob/rfc/mut-pattern-shorthand/text/0000-mut-pattern-shorthand.md#future-work
[#2421]: https://github.com/rust-lang/rfcs/blob/master/text/2421-unreservations-2018.md#possible-future-unreservations
[#2385]: https://github.com/Centril/rfcs/blob/rfc/implied-derive/text/0000-implied-derive.md#future-work
[#2306]: https://github.com/rust-lang/rfcs/blob/master/text/2306-convert-id.md#possible-future-work

本 RFC 的作者本人已從撰寫未來可能性小節中獲益（[#2532]、[#2529]、[#2524]、[#2523]、[#2522]、[#2401]、[#2421]、[#2385] 和 [#2306]）。這些已撰寫的小節也使現任作者對每篇 RFC 中的互動關係有了更清晰的思考。即便沒有其他理由，這些小節在撰寫 RFC 時也提供了一個永久的「傾倒想法」空間。

### 對團隊的好處

未來可能性小節所能提供的全面性觀點，也可以幫助相關子團隊了解：

1. 為何某事被提出，
2. 該提案的長期影響為何，
4. 這些提案如何與團隊目前所持有的產品願景和路線圖相符。

### 對一般讀者的好處

更廣泛地說，上述對各團隊的好處同樣適用於所有讀者。特別是，讀者可以從未來可能性小節的資訊中，更好地推斷 Rust 正在成為何種語言。擁有這樣的小節也可能有助於激發對後續提案的興趣，進而由其他作者撰寫。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

此 Meta-RFC 透過在「未解決的問題」之後新增一個「未來可能性」小節來修改 RFC 範本。新引入的小節旨在幫助作者、團隊和一般讀者從全面性角度反思特定 RFC 提案所帶來的整體影響。

請閱讀 [reference-level-explanation] 以了解 RFC 作者在修改後的範本中將看到的確切內容。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 的實作包含在「未解決的問題」小節之後，於 RFC 範本中插入以下文字：

> ## Future possibilities
>
> Think about what the natural extension and evolution of your proposal would
> be and how it would affect the language and project as a whole in a holistic
> way. Try to use this section as a tool to more fully consider all possible
> interactions with the project and language in your proposal.
> Also consider how the this all fits into the roadmap for the project
> and of the relevant sub-team.
>
> This is also a good place to "dump ideas", if they are out of scope for the
> RFC you are writing but otherwise related.
>
> If you have tried and cannot think of any future possibilities,
> you may simply state that you cannot think of anything.
>
> Note that having something written down in the future-possibilities section
> is not a reason to accept the current or a future RFC; such notes should be
> in the section on motivation or rationale in this or subsequent RFCs.
> The section merely provides additional information.

## 缺點
[drawbacks]: #drawbacks

主要有三個潛在缺點：

### 小節將被閒置

此小節可能只是被留空而閒置，這有一定的風險。然而，如[動機][motivation]中所述，在作者近期撰寫的 RFC 中，這並未成為問題。相反地，新增此小節的想法正是來自於在上述 RFC 中撰寫未來可能性小節的經驗。

然而，本 RFC 作者所撰寫的部分 RFC 並未包含此類小節。因此，如果某個 RFC 將新引入的小節留空，也不是世界末日。此小節旨在作為鼓勵與建議；它並非強制性的，就像 RFC 中的任何小節從來都不是真正強制的一樣。

### 提高門檻

[RFC 2333]: https://github.com/rust-lang/rfcs/blob/master/text/2333-prior-art.md#drawbacks

如 [RFC 2333] 所述，那是上一個擴展範本的 RFC，範本越長，撰寫 RFC 的工作量就越大。這可能會在一定程度上提高入門門檻。然而，我們認為這略微提高的門檻是值得的，因為 RFC 可以將此小節留空。

### 讀者對未來可能性反應過度

另一個潛在缺點是，RFC 的讀者可能過於關注未來可能性小節中的內容，而非 RFC 中的實際提案。這種情況在[動機][motivation]中提及的 RFC 裡並未發生。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

1. 我們可以用各種方式重新措辭此小節。未來可以進行這樣的調整。

2. 我們可以將其重新命名為「可能的未來工作」或「未來工作」，後者更為慣用，但我們選擇使用一個能更清楚表明小節內容並非已被接受，而只是「可能性」的小節標題。

3. 我們可以上下移動此小節的位置。

4. 我們可以乾脆不設置此小節，將其留給每位作者自行決定。然而，我們在此主張，提示提供此類小節的可能性是有益的。否則，作者可能不會想到可以撰寫這樣的小節。

## 先前技術
[prior-art]: #prior-art

[RFC 2333] 中列舉的語言均未提議本 RFC 中此類小節。然而，已發表的學術論文中有大量包含涉及未來可能性的小節。此類小節慣例上置於論文末尾，以免令讀者感到厭倦，並保持他們的閱讀興趣。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

目前尚無。

## 未來可能性
[future-possibilities]: #future-possibilities

[staged]: http://smallcultfollowing.com/babysteps/blog/2018/06/20/proposal-for-a-staged-rfc-process/

如果我們對 RFC 流程本身進行更大規模的變更（如 [staged]-RFCs 概念所提議的），我們可能會全面翻修 RFC 範本。然而，在提案的生命週期中的某個時間點，我們很可能仍希望確定答案並獲取現行範本中每個小節所提供的資訊。
