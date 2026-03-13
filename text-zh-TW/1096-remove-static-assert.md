> 本文為 [RFC 1096](https://rust-lang.github.io/rfcs/1096-remove-static-assert.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: remove-static-assert
- Start Date: 2015-04-28
- RFC PR: [rust-lang/rfcs#1096](https://github.com/rust-lang/rfcs/pull/1096)
- Rust Issue: https://github.com/rust-lang/rust/pull/24910

## 摘要

移除 `static_assert` 功能。

## 動機

回顧一下，`static_assert` 的使用方式如下：

```rust
#![feature(static_assert)]
#[static_assert]
static assertion: bool = true;
```

若 `assertion` 的值為 `false`，則會編譯失敗：

```text
error: static assertion failed
static assertion: bool = false;
                         ^~~~~
```

若沒有加上 `feature` 旗標，則會出現另一個有趣的錯誤：

```text
error: `#[static_assert]` is an experimental feature, and has a poor API
```

在其存在的整段期間，`static_assert` 一直都顯得有些奇特。Graydon 於 [2013 年 5 月][suggest]提出了這個想法，不久後便[實作](https://github.com/rust-lang/rust/pull/6670)了。隨後又建立了[另一個 issue][issue]，希望提供「更好的介面」。原因如下：

> 最大的問題在於你需要一個帶有名稱的靜態變數，它會經過 trans 的處理，最終出現在目的檔中。

換句話說，上述的 `assertion` 最終會作為符號出現在最終的輸出中。這並不是大多數人對靜態斷言所期待的行為。

[suggest]: https://github.com/rust-lang/rust/issues/6568
[issue]: https://github.com/rust-lang/rust/issues/6676

那麼，為何不改善 `static_assert` 呢？有了編譯期函式求值（compile time function evaluation）之後，「靜態斷言」的概念不再需要語言層面的語義支援。無論是 `const` 函式還是完整的 CTFE，本身都是我們希望加入 Rust 的有用功能。在這些功能終將被加入的前提下，`static_assert` 便不再有存在的意義。

此外，`static_assert` 完全沒有被編譯器本身所使用。

## 詳細設計

移除 `static_assert`。[實作已提交於此][here]。

[here]: https://github.com/rust-lang/rust/pull/24910

## 缺點

為何我們*不應該*這樣做？

## 替代方案

這個功能的選擇相當二元：要嘛移除它，要嘛保留它。我們可以選擇保留此功能，但同時建立某種替代版本，使其不那麼奇特。

## 未解決的問題

設計層面沒有未解決的問題，唯一的問題是「我們是否應該這樣做？」
