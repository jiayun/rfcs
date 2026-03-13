> 本文為 [RFC 3307](https://rust-lang.github.io/rfcs/3307-de-rfc-type-ascription.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `ascription`
- Start Date: 2022-08-07
- RFC PR: [rust-lang/rfcs#3307](https://github.com/rust-lang/rfcs/pull/3307)
- Rust Issue: [rust-lang/rust#101728](https://github.com/rust-lang/rust/issues/101728)


_來自那個為你帶來 Pre-RFC 和 e-RFC 的社群，我們現在隆重推出：de-RFC！_

## 摘要
[summary]: #summary

型別標注（[RFC #803][ascript-rfc]、[追蹤 issue]）作為已合併的 RFC 已歷經七年，卻遲遲找不到穩定化的明確路徑。這段期間，Rust 的語法規範已大幅轉移，若這份 RFC 放到今日提出，愈來愈不可能以現有形式通過。在此期間，夜間版本對此功能的支援影響了剖析器診斷訊息的品質，形成一個龐大的潛在錯誤黑洞——原本可以提供更精準的診斷，卻往往只給出與標注相關的建議（而大多數人根本無法使用此功能）。

本 RFC 主張應將此功能完全移除（或至少將其實作移至語法空間中較不核心的位置），並要求提交全新的 RFC 才能重新加入。

## 反動機
[demotivation]: #demotivation

最主要的反動機是對診斷訊息的負面影響。`:` 在 Rust 中是使用頻率相當高的語法元素：雙冒號是路徑運作方式的關鍵組成，而路徑在 Rust 中_隨處可見_（每個變數和型別名稱都是一條路徑）。不小心把 `::` 打成 `:` 是相當容易發生的事，而這往往會被解讀為型別標注語法。對使用者而言，犯了一個難以察覺的錯誤，卻被告知正在嘗試使用一個他們可能從未聽說過的功能，實在是非常糟糕的體驗。[這裡][ekuber-tweet]有一個因型別標注造成的不良診斷範例；雖然這類診斷可以修復，但類似的案例實在太多了。儘管大家在診斷訊息上投入了大量心力，這個問題_至今依然_存在，這表明它可能永遠會是個問題。而且若這個功能以現有形式穩定化，情況可能會更糟，因為會有反向壓力要求改善標注合法用途的診斷訊息。良好的診斷是猜測使用者意圖的藝術；我們把這件事搞得愈複雜，診斷就會愈糟。

另一個反動機是語法規範的轉移。

型別標注最初在 2015 年提出 RFC。那個時代還沒有 `?`，這個運算子在當時是_極具爭議_的 RFC，但現在社群認為它非常自然且合理。同樣地，雖然對 `.await` 很難做出完全相同的斷言，但自從它最初被提出以來，社群對它的接受度確實提升了不少。如果型別標注是今日提出的，似乎不太可能選擇現有的這個語法。

語法並非唯一原因；雖然型別標注本身可能是個好主意，但如此重要的功能值得根據時代精神重新好好設計。

## 指南級混淆
[guide-level-obfuscation]: #guide-level-obfuscation

`:` 型別標注語法將從夜間語言中移除。至於是否要將其完全從編譯器中刪除，或是暫時讓它無法剖析並使用某個神奇的不穩定 `ascript!()` 巨集（以便進行測試），則由編譯器團隊自行決定。

這並不阻止未來提出型別標注的 RFC，但新的 RFC 必須從第一原則出發提出此功能，並為其語法選擇提供理由。當然，它們可以自由引用或複製舊 RFC 的研究成果或文字。

## 參考級混淆
[reference-level-obfuscation]: #reference-level-obfuscation

![diff shortstat of 275k removed lines](https://user-images.githubusercontent.com/1617736/187055431-2ab9f46b-4c23-4ec4-9884-d050501bf0c2.png)

## 前向缺點
[drawforwards]: #drawforwards

保留此功能有幾個優點。整體而言，人們對型別標注這個_概念_似乎並無反對，問題在於，我認為它不清楚是否能以_現有形式_穩定化。一個潛在的前進路徑是重新展開相關討論，看看需要什麼條件才能讓它穩定化。這可能與讓功能根據_當前_ Rust 語言和語法重新審視並相應更新具有同等效果。

或許這份 de-RFC 的存在本身，就能激勵某人嘗試去做這件事。

## 非理性與替代方案
[irrationale-and-alternatives]: #irrationale-and-alternatives

雖然這份 de-RFC 的本意不是要提出新語法，但更適合現今 Rust 的新語法想法應能說明為何要移除此功能。

請勿使用本 RFC 討論潛在的語法；以下範例是為了說明設計選擇的全新格局，並非建議採用某種特定方案。

`: Foo` 和 `as Foo` 都是緊密結合的後置語法，但它們看起來並不像緊密結合。例如 `x / y as u8` 中的轉型作用於 `y` 而非整個商運算式，這往往令人感到意外，因為它_看起來像_一個算術運算子。標注語法雖然不以空格開頭，但由於空格的存在，仍有類似的問題。或許人們習慣了這個語法之後這個問題就會消失，但這並不確定。

另一方面，點運算子後置語法的優先順序——方法呼叫、欄位存取以及 `.await`——因為沒有空格而相當清晰。`?` 也有類似的好處，雖然它是一元運算子，所以無論如何都不會有那個問題。此前已有關於後置巨集的討論，它也屬於這個範疇。

優先順序並不是唯一的問題：串接是標注（以及 `as`）的_巨大_問題，其中 `foo: Foo.bar()`（以及 `foo as Foo.bar()`）無法運作，必須用括號包起來。考慮到標注的熱門目標如 `.collect()` 和 `.into()` 往往回傳程式設計師希望進一步處理的值，必須寫成 `(x.into(): Foo).foo()` 的形式並不是很符合人體工學。`?` 和 `.await` 在設計上都避免了這個問題，而我們整體似乎也朝著使用串接而非括號的方向前進。

一些可能可行的點後置標注語法包括：

 - `.is::<Type>`
 - `.<Type>`
 - `.::<Type>`
 - `.become::<Type>`（已保留！感謝 @mystor）


這只是點後置語法的範疇。雖然 Rust 的風向相當明確地朝著點後置方向吹，但也可能有其他語法選擇同樣適用。



## 後驗藝術
[posterior-art]: #posterior-art

Rust 過去曾完全移除夜間功能，有時甚至在之後以不同形式重新加入。

例如，Rust 的非同步程式設計支援曾被 [RFC 230] 在 1.0 之前移除，最終以 Rust 可插拔的 async/await/Future 支援形式回歸。

更多夜間功能被移除的範例可以在[這裡][dispo-closed]找到。這對函式庫功能而言相當常見，對語言功能則較少發生。

對於已通過 RFC 的功能，這種情況更為罕見，因此才需要 de-RFC。

## 未解答問題
[unresolved-answers]: #unresolved-answers

 - 這是否應由編譯器完全移除，還是以無法直接透過 Rust 語法存取的方式保留（或需要使用包裝巨集）？

## 未來機率
[future-probabilities]: #future-probabilities


未來很可能會有人撰寫 RFC 來重新引入此功能。祝好運！

這份 de-RFC 提供的全新起點，也可能引發關於模式標注和運算式標注是否需要成為同一功能的問題：例如 `:` 語法在_模式_中確實很合理，或許模式標注可以使用它，而運算式標注則採用新的方式。也許我們需要兩份 RFC！

此外，或許值得審視許多其他長期處於懸而未決狀態的夜間語言功能，考慮為它們重新出發。

最後，或許值得研究一種點運算子後置 `as` 語法。

 [ascript-rfc]: https://rust-lang.github.io/rfcs/0803-type-ascription.html
 [追蹤 issue]: https://github.com/rust-lang/rust/issues/23416
 [ekuber-tweet]: https://twitter.com/ekuber/status/1554868154630897666
 [RFC 230]:https://rust-lang.github.io/rfcs/0230-remove-runtime.html
 [dispo-closed]: https://github.com/rust-lang/rust/issues?q=label%3Adisposition-close+label%3AC-tracking-issue
