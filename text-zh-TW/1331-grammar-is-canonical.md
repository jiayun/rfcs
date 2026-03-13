> 本文為 [RFC 1331](https://rust-lang.github.io/rfcs/1331-grammar-is-canonical.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: grammar
- Start Date: 2015-10-21
- RFC PR: [rust-lang/rfcs#1331](https://github.com/rust-lang/rfcs/pull/1331)
- Rust Issue: [rust-lang/rust#30942](https://github.com/rust-lang/rust/issues/30942)

## 摘要
[summary]: #summary
[src/grammar]: https://github.com/rust-lang/rust/tree/master/src/grammar

Rust 語言的文法不應由 rustc 的實作來定義。我們在 [src/grammar] 維護了一份正式文法，它將作為 Rust 語言的權威正式表述。

## 動機
[motivation]: #motivation
[#1228]: https://github.com/rust-lang/rfcs/blob/master/text/1228-placement-left-arrow.md
[#1219]: https://github.com/rust-lang/rfcs/blob/master/text/1219-use-group-as.md
[#1192]: https://github.com/rust-lang/rfcs/blob/master/text/1192-inclusive-ranges.md

許多提案語法變更的 RFC（[#1228]、[#1219] 和 [#1192] 是近期合併的幾個例子）對變更的描述相當不正式，無論是實作還是討論都頗為困難，進而導致討論中充斥著大量猜測。

將 [src/grammar] 訂為權威文法，並要求語法變更的描述以正式文法的修改形式呈現，將能大幅簡化 RFC 的討論與實作過程。使用正式文法也讓我們得以在設計階段就發現並排除各種文法問題（例如文法歧義），而不必等到實作階段，甚至更糟糕地，等到穩定化之後才發現。

## 詳細設計
[design]: #detailed-design
[A-grammar]: https://github.com/rust-lang/rust/issues?utf8=✓&q=is:issue+is:open+label:A-grammar

遺憾的是，[src/grammar] 目前[尚未完全等同於][A-grammar] rustc 的實作。我們不可能捕捉到 rustc 解析器實作中的所有細微差異，因此需要採取其他方式來推進這件事。

本 RFC 提出以下方法，逐步將 [src/grammar] 推進為 Rust 語言的權威文法：

1. 修正實作與 [src/grammar] 之間已知的差異；
2. 將 [src/grammar] 設為[半權威文法]；
3. 經過一段時間後，將 [src/grammar] 過渡至[全權威文法]。

### 半權威文法
[半權威文法]: #semi-canonical-grammar

一旦 [src/grammar] 與 rustc 解析器實作之間所有已知的差異都解決後，[src/grammar] 便進入 Rust 語言半權威文法的狀態。

所謂半權威，是指所有涉及語法變更的新開發工作都以修改 [src/grammar] 的形式進行與討論，且 [src/grammar] 在一般情況下被視為權威文法，除非發現新的差異。這些差異必須迅速解決，但解決方式將取決於差異的類型：

1. 對於在 [src/grammar] 取得半權威狀態之後引入的語法變更／新增，以 [src/grammar] 為準；
2. 對於在 [src/grammar] 取得半權威狀態之前就已存在的語法，大多數情況下以實作為準。

隨著語法不斷調整，這個過程難免會隨時間變得模糊（相較於語法新增，語法變更更難「追責」），因此差異的解決過程也將更多地依賴 Rust 團隊的決策。

### 全權威文法
[全權威文法]: #fully-canonical-grammar

經過一段時間後，[src/grammar] 將過渡至全權威文法的狀態。進入此狀態後，對於任何發現的差異，rustc 解析器的實作都必須調整以符合 [src/grammar]，除非透過 RFC 流程另行決定。

### RFC 流程針對語法變更與新增的調整

一旦 [src/grammar] 進入半權威狀態，所有 RFC 都必須以正式的 [src/grammar] 形式來描述語法新增與變更。對這些變更的討論也預期（但不必然）將變得更加正式且易於追蹤。

## 缺點
[drawbacks]: #drawbacks

本 RFC 引入了一段模糊期，在此期間實作與 [src/grammar] 均非 Rust 語言真正的權威表述。隨著差異逐漸解決，這個問題將隨時間減輕，但它終究是個問題。

## 替代方案
[alternatives]: #alternatives

一種替代方案是在未來某個任意時間點，立即將 [src/grammar] 設為 Rust 語言的全權威文法。

另一種替代方案是直接放棄讓正式文法成為 Rust 語言權威文法的想法。

## 待解決問題
[unresolved]: #unresolved-questions

[src/grammar] 從半權威過渡到全權威之間，應該間隔多長時間？
