> 本文為 [RFC 2436](https://rust-lang.github.io/rfcs/2436-style-guide.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2018-05-04
- RFC PR: [rust-lang/rfcs#2436](https://github.com/rust-lang/rfcs/pull/2436)
- Rust Issue: N/A

## 摘要
[summary]: #summary

本 RFC 定義了官方的 Rust 風格指南。此風格是 [Rustfmt](https://github.com/rust-lang-nursery/rustfmt) 預設行為的規範，Rust 官方專案（包括編譯器和標準函式庫）必須遵守，並建議所有 Rust 專案採用。本 RFC 中的風格指南僅涵蓋程式碼的格式化，不包含任何關於如何撰寫慣用或高品質 Rust 程式碼的建議。

風格指南中的格式化準則是由風格團隊在[格式化 RFC 流程](https://github.com/rust-lang/rfcs/blob/master/text/1607-style-rfcs.md)中決定的。這些準則經過[廣泛討論](https://github.com/rust-lang-nursery/fmt-rfcs/issues?utf8=%E2%9C%93&q=is%3Aissue)，本 RFC 是該共識流程的成果。本文不鼓勵重新開啟對準則本身的辯論，請將討論限制在指南的呈現與應用、指南的遺漏之處，以及格式化 RFC 流程中遺漏的問題。

感謝風格團隊在準則制定上的付出：Brian Anderson、Jorge Aparicio、Nick Cameron、Steve Klabnik、Nicole Mazzuca、Scott Olson 和 Josh Triplett。

## 動機
[motivation]: #motivation

格式化程式碼是一項大多為機械性的工作，既耗費時間又需要心力。透過使用自動格式化工具，程式設計師可以從這項工作中解放出來，專注於更重要的事情。

此外，藉由遵循既定的風格指南（例如本指南），程式設計師不需要臨時制定風格規則，也不需要與其他程式設計師爭論應該使用哪些風格規則，從而節省時間、降低溝通開銷並減少心理負擔。

人類透過模式識別來理解資訊。藉由確保所有 Rust 程式碼具有相似的格式，理解新專案所需的心力將大幅降低，從而降低新開發者的入門門檻。

因此，使用格式化工具（例如 rustfmt）有助於提升生產力，而採用社群一致的格式化方式（通常透過使用格式化工具的預設設定）則能帶來更大的效益。

### 選項

Rustfmt 提供許多自訂格式化的選項，這些選項的行為超出本 RFC 的範疇。我們建議使用者不要透過可用選項配置 Rustfmt，而是使用預設設定。這樣做的原因是維持整個生態系中程式碼格式化的一致性——這降低了開發者從一個專案轉移到另一個專案的門檻，因為他們不需要適應閱讀新的格式化風格。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

請參閱[指南正文](https://doc.rust-lang.org/nightly/style-guide/)。

風格指南原先存放在 RFC 儲存庫中，作為本 RFC 的附錄。自 RFC 3309 起，風格指南已移至 `rust-lang/rust` 儲存庫。對風格指南的修訂須經過 FCP 流程。



## 缺點
[drawbacks]: #drawbacks

對於設立風格指南，可以提出一些批評：

* 它具有官僚色彩，給開發者帶來更多顧慮，並壓抑創造力；
* 在某些邊緣案例中，風格規則會讓程式碼看起來更糟（例如，在 FFI 相關的情境下）。

然而，這些缺點遠遠被其優點所抵消。


## 原理與替代方案
[alternatives]: #alternatives

許多替代的格式化準則已在[格式化 RFC 流程](https://github.com/rust-lang-nursery/fmt-rfcs/issues?utf8=%E2%9C%93&q=is%3Aissue)中討論過。該流程背後的指導原則概述於[該儲存庫](https://github.com/rust-lang-nursery/fmt-rfcs#guiding-principles)中。

這種風格指南的一個可能替代方案，是嘗試提供一份完整且詳盡的規範，使得任何兩個正確實作該規範的工具，都能以相同的風格格式化程式碼。然而，這將是一項龐大的工程，且實際價值有限（它能讓專案輕鬆從一個工具切換到另一個工具，但由於工具受到如此多的約束，製作第二個工具的意義不大）。

我們也可以不制定書面的風格指南，直接聲明 Rustfmt 的輸出就是官方 Rust 風格，然而這樣做將無法促成格式化 RFC 流程所帶來的社群參與，也無法提供評判 Rustfmt 重大變更的良好依據。


## 先前技術
[prior-art]: #prior-art

Rust 有 [API 設計指南](https://rust-lang-nursery.github.io/api-guidelines/)；早期版本（「Rust 風格指南」）同時包含格式化和 API 設計指南。

部分語言有官方風格指南（例如 [Python](https://www.python.org/dev/peps/pep-0008/) 和 [Kotlin](https://kotlinlang.org/docs/reference/coding-conventions.html#formatting)）。對於沒有官方指南的語言，通常會出現多份非官方指南，例如 C++ 就有多份風格指南，如 [Google 的](https://google.github.io/styleguide/cppguide.html)和 [Mozilla 的](https://developer.mozilla.org/en-US/docs/Mozilla/Developer_guide/Coding_Style)。


## 未解決的問題
[unresolved]: #unresolved-questions


