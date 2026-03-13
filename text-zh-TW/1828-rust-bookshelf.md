> 本文為 [RFC 1828](https://rust-lang.github.io/rfcs/1828-rust-bookshelf.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2016-12-25
- RFC PR: [rust-lang/rfcs#1828](https://github.com/rust-lang/rfcs/pull/1828)
- Rust Issue: [rust-lang/rust#39588](https://github.com/rust-lang/rust/issues/39588)

## 摘要
[summary]: #summary

為 Rust 建立一套「Rust 書架」學習資源。

* 將書本從主樹中拉出，移至 `rust-lang/book`，目前存放的是第二版。
* 將 nomicon 和參考手冊從主樹中拉出，並轉換為 mdBook 格式。
* 將 cargo 文件從主樹中拉出，並轉換為 mdBook 格式。
* 在主樹中建立新的「Nightly 書籍」。
* 為未來更多長篇文件由專案維護提供一條明確的路徑。

這主要關係到 doc.rust-lang.org 的組織方式；目前它指向書本、參考手冊、nomicon、錯誤索引以及標準函式庫文件。本提案建議將前三者統一整合。

## 動機
[motivation]: #motivation

本 RFC 有幾個獨立的動機。

* 不同專案使用獨立的儲存庫。
* 長篇文件之間的一致性。
* 為不穩定文件提供一個明確的位置，這在穩定化過程中是必要的。
* 更好地推廣像 nomicon 這樣的優良資源，這些資源的知名度可能不如「書本」。

以下將在詳細設計中進一步討論這些動機。

## 詳細設計
[design]: #detailed-design

將會建立幾個新的儲存庫，分別對應：

* Rustinomicon（「nomicon」）
* Cargo 書籍
* Rust 參考手冊

這些儲存庫將位於 `rust-lang` 組織下。

它們都將使用 mdBook 進行建置。現有的文字內容將重新整理成相應格式；起初進行簡單的轉換，然後再進行更重大的改進。現有文字內容將從主樹中移除。

書本的第一版位於主樹中，但第二版位於 `rust-lang/book`。我們將從主樹中移除現有文字，並將其移入 `rust-lang/book`。

將從書本的「Nightly Rust」章節建立一本新書，稱為「Nightly 書籍」，其中包含 rustc 和 Cargo 的不穩定功能文件，以及最終將進入參考手冊的內容。這個想法是在[嘗試記錄 RFC 1623](https://github.com/rust-lang/rust/pull/37928) 時產生的。我們目前沒有統一處理不穩定文件的方式。這將為其提供一個發展的場所，而穩定化過程的一部分將是把文件從這本書移到文件的其他部分。

Nightly 書籍將以 `#![feature]` 為組織架構，讓你可以查找每個功能的文件，以及查看目前存在哪些功能。

Nightly 書籍位於主樹中，以便在開發者的一般測試套件中更頻繁地執行。這並不代表這本書不會在每次提交時執行；只是樹外的書籍主要在 CI 中執行，而 Nightly 書籍會在開發者執行 `x.py check` 時執行。這類似於目前 Travis 執行部分測試、buildbot 執行所有測試的方式。

doc.rust-lang.org 的首頁將展示完整的書架，讓使用者找到所需的文件，並連結至各自的儲存庫。

最後，這為未來更多書籍創造了一條路徑：「FFI 書籍」就是這類可能性的一個例子。文件團隊將制定接受一本書成為官方專案一部分的標準。

## 如何教導這個概念
[how-we-teach-this]: #how-we-teach-this

doc.rust-lang.org 的首頁將展示完整的書架，讓使用者找到所需的文件，並連結至各自的儲存庫。

## 缺點
[drawbacks]: #drawbacks

大量較小的儲存庫可能使人更難找到內容所在的位置。

將工作從 `rust-lang/rust` 移出，意味著貢獻者不再會在版本說明中獲得署名。我將另開一個 RFC 來解決這個問題，即使不接受本 RFC，這也是一個存在的問題。

維運工作會變得更複雜，但出於其他原因，這些工作本就需要調整以支援此類使用情境，因此本提案並不會增加額外的負擔。

## 替代方案
[alternatives]: #alternatives

什麼都不做。

只實作其中一部分，而非全部。

將所有「書架」內容整合到一個儲存庫中，而非各自獨立。這需要處理更多標籤事務，但或許更容易管理。

## 未解決的問題
[unresolved]: #unresolved-questions

書本的第一版和第二版應如何共存於同一個儲存庫中？

我們應使用什麼標準來接受新書籍？

我們是否應採用「用太多鏈結串列學習 Rust」？
