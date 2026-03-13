> 本文為 [RFC 1300](https://rust-lang.github.io/rfcs/1300-intrinsic-semantics.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: intrinsic-semantics
- Start Date: 2015-09-29
- RFC PR: [rust-lang/rfcs#1300](https://github.com/rust-lang/rfcs/pull/1300)
- Rust Issue: N/A

## 摘要

定義 intrinsic 函式的一般語意。本文並非定義個別 intrinsic 的語意，而是定義 intrinsic 函式整體的語意。

## 動機

Intrinsic 目前在運作方式上的規範相當不足。這意味著它們是 ICE 和普遍混淆的根源。規範不足也導致涉及 intrinsic 的討論陷入對 intrinsic 應該是什麼樣子、應該如何運作或如何實作的意見分歧中。

## 詳細設計

Intrinsic 目前的實作方式是在呼叫處生成 intrinsic 的程式碼。這使得 intrinsic 在許多情況下能以更高效率的方式實作。例如，`transmute` 能夠將輸入表達式直接求值到結果的儲存位置，省去一次可能的複製。這就是 intrinsic 的核心理念——一種生成在 Rust 中無法以其他方式表達的程式碼的方法。

保留這種就地行為是可取的，因此本 RFC 提議 intrinsic 只能在被呼叫時作為函式使用。這與目前的行為並無不同，因為你目前已經無法將 intrinsic 當作函式指標使用。以直接呼叫以外的任何方式使用 intrinsic 都應視為錯誤。

Intrinsic 應繼續以相同方式定義和宣告。`rust-intrinsic` 和 `platform-intrinsic` ABI 表示該函式是一個 intrinsic 函式。

## 缺點

* 較少的 bikeshed 可以粉刷。
* 不允許 intrinsic 作為一般函式使用。（請注意，目前沒有證據表明這是人們期望的特性，因為現況本來就是如此）

## 替代方案

* 允許強制轉換為一般函式並生成包裝函式。這類似於我們處理具名 tuple 建構子的方式。然而，這樣做會削弱 intrinsic 作為讓編譯器在呼叫處生成特定程式碼的手段這一理念。
* 什麼都不做。

## 未解決的問題

無。
