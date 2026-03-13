> 本文為 [RFC 0221](https://rust-lang.github.io/rfcs/0221-panic.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-09-23
- RFC PR #：[rust-lang/rfcs#221](https://github.com/rust-lang/rfcs/pull/221)
- Rust Issue #：[rust-lang/rust#17489](https://github.com/rust-lang/rust/issues/17489)

## 概要

將「任務失敗」（task failure）重新命名為「任務 panic」（task panic），並將 `fail!` 改為 `panic!`。

## 動機

目前「任務失敗」（task failure）的用語在撰寫或討論程式碼時經常造成困擾。我們常常想談論回傳 `Result` 的操作「失敗」的可能性，卻因為與任務失敗的歧義而無法這樣表達。取而代之的是，你必須用「失敗的情況」或「當操作未成功時」等迂迴的說法。

同樣地，我們在 rustdoc 中使用「Failure」標題來描述操作何時可能使任務失敗，但若能另外區分出描述「產生 Err 的情況」的章節，往往會更有幫助。

我們一直在逐步從任務失敗轉向以 `Result` 作為錯誤處理機制，因此我們應該相應地優化我們的術語：回傳 `Result` 的函式應該要容易描述。

## 詳細設計

除了概要中所述的內容之外，沒有太多需要補充的：在文件中將「任務失敗」（task failure）重新命名為「任務 panic」（task panic），並在程式碼中將 `fail!` 改為 `panic!`。

`panic` 這個選擇源自一則[討論串](http://discuss.rust-lang.org/t/renaming-task-failure/310/20)以及[工作週討論](https://github.com/rust-lang/meeting-minutes/blob/master/workweek-2014-08-18/error-handling.md)。它在程式語言領域中有 Go 語言的先例，當然也可以追溯到 Kernel panic。

有了這個選擇，我們可以用「失敗」（failure）來指稱產生 `Err` 或 `None` 的操作，用「panic」來指稱任務層級的回溯，用「中止」（abort）來指稱中止整個程序。

panic 的語意似乎相當貼切：程序不會立即結束，但它正在迅速逃離某些有問題的情況（透過終止任務），直到到達一個恢復點。

## 缺點

「panic」這個術語有點不正式，有些人認為這是一個缺點。

進行這項變更可能需要大量的工作。

## 替代方案

其他選擇包括：

- `throw!` 或 `unwind!`。這些選項合理地描述了目前任務失敗的行為，但「throw」暗示了通用的例外處理，而且兩者都將重點放在機制而非策略上。我們也在考慮最終加入一個旗標，允許 `fail!` 中止程序，這將使這些術語產生誤導。

- `abort!`。與程序中止（process abort）有歧義。

- `die!`。一個合理的選擇，但不能立即看出什麼東西被終止了。
