> 本文為 [RFC 2797](https://rust-lang.github.io/rfcs/2797-project-ffi-unwind.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `project-unwind-FFI`
- Start Date: 2019-10-27
- RFC PR: [rust-lang/rfcs#2797](https://github.com/rust-lang/rfcs/pull/2797)
- Rust Issue: N/A

## 摘要
[summary]: #summary

* 建立一個「專案群組」，其目的是設計後續的 RFC，以擴充語言，支援跨越 FFI 邊界的堆疊展開（unwind）
  * 「專案群組」一詞為新引入的術語：這是一種特定類型的工作群組，其目標是充實特定提案或完成某項專案。
  * 此專案群組計劃針對主要平台推薦「C unwind」運作方式的規範。
  * 主要目標是讓 Rust 的 panic 能安全地跨越外部框架（foreign frame）進行傳播。
    * 未來的目標可能是讓外部例外（foreign exception）能夠跨越 Rust 框架進行傳播。
    * 我們不計劃允許從 Rust 程式碼中捕獲或拋出外部例外。

## 動機
[motivation]: #motivation

透過 Rust 的 `extern "C"` ABI 進行堆疊展開屬於[未定義行為（Undefined Behavior）][Undefined Behavior]。目前有一個[現有計劃][abort-unwind]，打算透過讓以 `extern "C"` 定義的 Rust 函式在未捕獲的 `panic` 即將逸出至呼叫端時中止應用程式，藉此使 Rust `panic` 的行為變得明確。然而，先前嘗試穩定此行為時，卻造成現有且正常運作的專案損壞。

問題並不在於現有專案的損壞本身：它們本來就依賴[未定義行為][Undefined Behavior]，損壞是預料中的可能性。真正的問題在於，沒有任何替代方案可以讓它們繼續正常運作（即使它們仍繼續依賴尚未完全規範的行為）。

先前嘗試為跨越 FFI 邊界的堆疊展開提供明確定義機制的努力，均未能達成共識。值得注意的是，兩個提案 RFC 在最終被關閉前，累計產生了超過 400 則留言：

* [rust-lang/rfcs#2699](https://github.com/rust-lang/rfcs/pull/2699)
* [rust-lang/rfcs#2753](https://github.com/rust-lang/rfcs/pull/2753)

如此冗長的討論在 GitHub 留言串中難以追蹤，而這些串中的分歧感覺也不如在更有組織的結構下所能達到的效果。

我們也希望展示 Rust lang 團隊對提供此類機制的承諾，而無需事先就哪些語言變更將被穩定達成共識。

## 原型化「有人引導的」專案群組
[prototyping-project-groups]: #prototyping-shepherded-project-groups

透過本 RFC，我們正式宣布成立一個以專案為核心、有人引導的「專案群組」，負責推動 FFI 邊界堆疊展開行為規範的進展。

### 什麼是「專案群組」？

「專案群組」一詞先前未曾使用過：其目的是將一個非正式存在已久的概念正式化，該概念曾以多種名稱出現（包括「工作群組」）。

「專案群組」是一群在官方 Rust 團隊授命下共同從事特定專案的人員。專案群組必須具備：

* 一份定義專案範疇的**章程（charter）**
* 一位與官方 Rust 團隊對接的**聯絡人（liaison）**（此人可能同時也是引導者，也可能不是）
* 少數幾位**引導者（shepherd）**，負責彙整討論並讓 lang 團隊掌握重要進展。
* 一個託管於 `rust-lang` 組織下的 GitHub 儲存庫，包含章程以及社群成員如何監控群組進度和/或參與的說明。

[此部落格文章][shepherds-3.0]詳細說明了引導者的角色。

### 專案群組的路線圖與 RFC

專案群組的第一步是制定一份**路線圖（roadmap）**，指明其設計和提案特定行為與功能的計劃順序。一旦專案群組認為已完成路線圖中某個項目的工作，該項目將作為 RFC 或 FCP 提交給 lang 團隊和整個社群進行審查。

### 穩定未指定的「待定（TBD）」行為
[stabilizing-tbd]: stabilizing-unspecified-tbd-behavior

我們希望能夠在穩定版 Rust 中提供部分細節尚未完整規範的功能。例如，我們可能會新增一個新的 ABI `"C unwind"` 供穩定版 Rust 使用，同時明確留下當外部例外跨越此類邊界展開時的行為為未規範狀態。在這類情況下，我們會嘗試提供一些可能發生情況的邊界——例如，我們可能聲明 Rust panic 跨越 `"C unwind"` 邊界傳播時必須被保留並正常處理。

在某些情況下，我們打算將部分未規範的行為標記為「待定（To Be Determined，TBD）」。此分類旨在傳達，這是我們打算作為此群組工作的一部分加以規範的行為，儘管我們*尚未*這樣做。然而，此分類純粹是工作群組內部的意向性分類；此類行為在 RFC 或其他具約束力的決定達成之前，仍屬正式未規範狀態。

### FFI-unwind 專案群組的詳細資訊

[儲存庫][ffi-unwind project]

初始引導者：

* [acfoltzer (Adam)](https://github.com/acfoltzer)
* [batmanaod (Kyle)](https://github.com/batmanaod)

Lang 團隊聯絡人：

* [nikmoatsakis (Niko)](https://github.com/nikmoatsakis)
* [joshtriplett (Josh)](https://github.com/joshtriplett)

#### 章程
[charter]: #charter

FFI-unwind 專案群組的初始範疇如下：

* 定義「C unwind」ABI 在主要 Tier 1 平台上的細節
* 特別是，提供足夠詳細的定義，以啟用本 RFC 動機章節中所述的使用案例

某些元素被視為範疇之外，至少一開始是如此：

* 我們不打算新增用於與外部例外互動或拋出外部例外的新機制。
    * 然而，如果我們規範了外部例外進入 Rust 程式碼時會發生什麼，那麼我們也必須規範該例外將如何與現有機制（如解構子（destructor）和 `catch_unwind`）互動。我們只是不打算建立新的機制。

#### 限制與考量

在工作中，專案群組應考量各種限制與考量事項：

* C++ 未來可能採用新的堆疊展開機制的可能性。
* Rust 未來可能更改其堆疊展開機制的可能性——特別是，專案群組不得提出會限制 Rust 在任何目標平台上之堆疊展開實作的設計。

#### 參與專案群組

如同任何 Rust 群組，FFI-unwind 專案群組打算以公開透明的方式運作，並歡迎參與。請造訪[儲存庫][ffi-unwind project]以取得更多詳細資訊。

## 缺點
[drawbacks]: #drawbacks

* 為重大語言設計工作採用專案群組是對現狀的一種改變。我們相信此改變將是對目前以 RFC 為中心之流程的改進，但我們應警惕此類改變可能帶來的意外後果。
* [穩定「待定（TBD）」功能][stabilizing-tbd]可能對使用者造成意外或困惑，並且會鼓勵對（部分）未規範行為的依賴。

## 先前技藝
[prior-art]: #prior-art

雖然「專案群組」一詞是新的，但某些現有的努力，例如不安全程式碼指引（Unsafe Code Guidelines）的工作以及定義常數求值（const evaluation）的相關工作，都是以類似的方式組織的。

除了 [Niko Matsakis 的部落格文章][shepherds-3.0]中關於引導工作的說明外，James Munns 也撰寫了一份[更正式的引導提案][shepherding-3.1]。

[治理工作群組（governance WG）][governance-wg]和 [lang-team 元工作群組][lang-meta-wg]的成立，至少部分是為了改進大規模設計工作的流程。現有的一個提案是[「分階段 RFC（staged RFCs）」][staged-rfc]；這可以被視為當前「有人引導的專案群組」提案的前身。

## 未解決的問題與未來可能性
[unresolved-questions]: #unresolved-questions

由於本 RFC 僅正式確立專案群組的建立，它有意將所有屬於專案範疇內的技術細節留待後續解決。

## 未來可能性
[future-possibilities]: #future-possibilities

專案群組將以相當[有限的範疇][charter]開始，但如果在有限平台集合上設計和穩定安全的跨語言堆疊展開功能的初步工作進展順利，有許多相關的潛在探索領域。三個值得關注的例子是：

* 捕獲外部堆疊展開（例如 Rust 捕獲 C++ 例外，或 C++ 捕獲 Rust `panic`）
* 定義使用具有不同 `unwind` 行為之 ABI 的 `fn` 之間的強制轉換（coercion）
* 監控進度，甚至參與討論[ISO C 和 C++ 提案][c-cpp-unified-proposal]中關於跨語言錯誤處理的內容

[Undefined Behavior]: https://doc.rust-lang.org/reference/behavior-considered-undefined.html
[abort-unwind]: https://github.com/rust-lang/rust/issues/52652
[ffi-unwind project]: https://github.com/rust-lang/project-ffi-unwind
[shepherds-3.0]: http://smallcultfollowing.com/babysteps/blog/2019/09/11/aic-shepherds-3-0/
[c-cpp-unified-proposal]: http://open-std.org/JTC1/SC22/WG21/docs/papers/2018/p1095r0.pdf
[shepherding-3.1]: https://jamesmunns.com/blog/shepherding-3-1/
[governance-wg]: https://github.com/rust-lang/wg-governance
[lang-meta-wg]: https://github.com/rust-lang/lang-team/tree/master/working-groups/meta
[staged-rfc]: http://smallcultfollowing.com/babysteps/blog/2018/06/20/proposal-for-a-staged-rfc-process/
