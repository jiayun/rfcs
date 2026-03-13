> 本文為 [RFC 0002](https://rust-lang.github.io/rfcs/0002-rfc-process.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-03-11
- RFC PR：[rust-lang/rfcs#2](https://github.com/rust-lang/rfcs/pull/2)、[rust-lang/rfcs#6](https://github.com/rust-lang/rfcs/pull/6)
- Rust Issue：N/A

## 摘要

「RFC」（request for comments）流程旨在為新功能進入語言和標準函式庫提供一條一致且受控的路徑，使所有利害關係人都能對語言的演進方向充滿信心。

## 動機

我們過去以隨性的方式為 Rust 新增功能，這對早期開發是有益的，但若要讓 Rust 成為一個成熟的平台，我們在變更系統時需要更多的自律。這是一項關於更有原則的 RFC 流程的提案，旨在使其成為整體開發流程中更不可或缺的一部分，並在為 Rust 引入功能時能被一致地遵循。

## 詳細設計

許多變更，包括錯誤修復和文件改善，都可以透過正常的 GitHub pull request 工作流程來實作和審查。

然而，有些變更是「重大的」，我們要求這些變更經過一定的設計流程，並在 Rust 社群和[核心團隊]之間達成共識。

### 何時需要遵循此流程

如果你打算對 Rust 發行版進行「重大」變更，就需要遵循此流程。什麼構成「重大」變更是基於社群規範不斷演變的，但可能包括以下內容。

   - 任何非錯誤修復的語義或語法變更。
   - 移除語言功能，包括那些受功能閘控（feature-gated）的功能。
   - 編譯器與函式庫之間的介面變更，包括 lang items 和 intrinsics。
   - 對 `std` 的新增。

有些變更不需要 RFC：

   - 重新措辭、重新組織、重構，或其他「改變形式但不改變意義」的變更。
   - 嚴格改善客觀、量化品質指標的新增（移除警告、加速、更好的平台覆蓋率、更多平行化、捕捉更多錯誤等等）。
   - 僅可能被其他 Rust 開發者_注意到_，對 Rust 使用者不可見的新增。

如果你提交了一個 pull request 來實作新功能，但未經過 RFC 流程，它可能會被禮貌地關閉，並請求你先提交一個 RFC。

### 流程是什麼

簡而言之，要讓一項主要功能被加入 Rust，必須先將 RFC 以 markdown 檔案的形式合併到 RFC 倉庫中。此時 RFC 即為「活躍的」，並可以開始實作，目標是最終納入 Rust。

* Fork RFC 倉庫 https://github.com/rust-lang/rfcs
* 將 `0000-template.md` 複製為 `text/0000-my-feature.md`（其中 'my-feature' 應是描述性的名稱，暫時不要分配 RFC 編號）。
* 填寫 RFC
* 提交 pull request。pull request 是從更廣泛的社群獲取設計審查的時機。
* 建立共識並整合回饋。擁有廣泛支持的 RFC 比那些沒有收到任何評論的 RFC 更有可能取得進展。

最終，[核心團隊]中的某人將會透過合併 pull request 來接受 RFC，此時 RFC 變為「活躍的」；或者透過關閉 pull request 來拒絕它。

合併 RFC 的人應執行以下步驟：

* 分配一個 id，使用 RFC pull request 的 PR 編號。（如果 RFC 有多個相關的 pull request，選擇一個 PR 編號，最好是最小的那個。）
* 將檔案新增到 `text/` 目錄中。
* 在 [Rust 倉庫](https://github.com/rust-lang/rust) 中建立對應的 issue。
* 填寫 RFC 標頭中的其餘元資料，包括原始 pull request 和新建立的 Rust issue 的連結。
* 在根目錄 `README.md` 的 [Active RFC List] 中新增一個條目。
* 提交所有變更。

一旦 RFC 變為活躍的，作者就可以實作它，並以 pull request 的形式向 Rust 倉庫提交該功能。「活躍的」並非蓋橡皮圖章，特別是這仍然不代表該功能最終一定會被合併；它確實意味著原則上所有主要利害關係人已同意該功能，並且願意合併它。

對活躍 RFC 的修改可以在後續的 PR 中進行。一個走完整個流程直到實作的 RFC 被視為「完成的」，並從 [Active RFC List] 中移除；一個在變為活躍後失敗的 RFC 則為「非活躍的」，並移至「inactive」資料夾。

[Active RFC List]: ../README.md#active-rfc-list

## 替代方案

保留目前的非正式 RFC 流程。新提出的 RFC 流程旨在以下方面改善非正式流程：

* 減少不可行動或含糊的 RFC
* 確保所有認真的 RFC 都被平等地考慮
* 讓在 Rust 開發中有利害關係的人有信心理解為何新功能會被合併

作為替代方案，我們可以採用比此處提出的更嚴格的 RFC 流程。如果有需要，我們可能應該參考 Python 的 [PEP] 流程來獲得靈感。

## 未解決的問題

1. 此 RFC 是否在正式性和敏捷性之間取得了良好的平衡？
2. 此 RFC 是否成功解決了上述當前非正式 RFC 流程的問題？
3. 我們是否應該在存檔中保留被拒絕的 RFC？

[核心團隊]: https://www.rust-lang.org/en-US/team.html
[PEP]: http://legacy.python.org/dev/peps/pep-0001/
