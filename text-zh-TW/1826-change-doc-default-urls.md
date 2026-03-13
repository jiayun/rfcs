> 本文為 [RFC 1826](https://rust-lang.github.io/rfcs/1826-change-doc-default-urls.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2016-12-22
- RFC PR: [rust-lang/rfcs#1826](https://github.com/rust-lang/rfcs/pull/1826)
- Rust Issue: [rust-lang/rust#44687](https://github.com/rust-lang/rust/issues/44687)

## 摘要
[summary]: #summary

將 doc.rust-lang.org 改為重新導向至最新版本，而非作為 stable 的別名。

新增一個包含下拉選單的橫幅，讓使用者可以在不同版本之間切換，並在瀏覽非最新版本時顯示提示。

## 動機
[motivation]: #motivation

目前，當你存取 https://doc.rust-lang.org/ 時，所見內容與 https://doc.rust-lang.org/stable/ 相同。它並不會重新導向，而是直接顯示相同的文件。這種做法有多個缺點：

* Rust 最古老的開放 Bug 之一，自 2013 年 9 月起（四位數的 issue 編號！），是關於缺少 `rel=canonical` 的問題，這意味著搜尋結果在 `/` 和 `/stable` 之間被重複索引（[issue 連結][9461]）
* `/` 沒有任何版本資訊是類似的 Bug，以不同方式表述，但仍存在相同的問題。（[issue 連結][14466]）
* 我們過去曾嘗試變更 Rustdoc 的 URL 結構，但引發了許多問題，詳情將在下方說明。（[issue 連結][34271]）

[9461]: http://github.com/rust-lang/rust/issues/9461
[14466]: https://github.com/rust-lang/rust/issues/14466
[34271]: https://github.com/rust-lang/rust/issues/34271

還有其他衍生問題尚未被記錄為 issue。兩個值得注意的例子：

* 當我們發布新版書籍時，連結將會失效。這個問題有多種解決方式，因此並非強烈的動機，但修復此問題將會很有幫助。
* 為了維持連結可用，我們修改了 rustdoc [以新增舊格式的重新導向](https://github.com/rust-lang/rust/issues/35020)。但這在某些 crate 中可能導致退化情況。`libc` 是 Rust 中最重要的 crate 之一，也被收錄於官方文件中，[其文件曾因此出現問題](https://github.com/rust-lang/libc/pull/438)——由於產生了過多額外檔案，GitHub Pages 拒絕繼續提供服務。

來自 2016-12-22 的 `#rust-internals` 頻道：

```text
18:19 <@brson> lots of libc docs
18:19 <@steveklabnik> :(
18:20 <@brson> 6k to document every C constant
```

短網址固然方便，但其維護成本不斷增加，對專案其他部分造成了不利影響。

根本問題在於，人們傾向於連結到 `/`，因為那是預設取得的網址。透過改變預設值，使用者將改為連結到特定版本。這意味著他們的連結不會失效，也讓我們能夠更自由地更新文件的 URL 結構。

## 詳細設計
[design]: #detailed-design

https://doc.rust-lang.org/ 將更新為在頁面顯示一個帶有下拉選單的標題區塊，讓你可以選擇不同版本的文件。當瀏覽較舊的文件時，也會顯示提示訊息。

https://doc.rust-lang.org/ 應重新導向至 https://doc.rust-lang.org/RELEASE，其中 RELEASE 為最新的穩定版本，例如 `1.14.0`。

確切的細節將在此功能於 doc.rust-lang.org 「穩定化」之前確定；本 RFC 僅呈現整體方向。

## 如何教授此概念
[how-we-teach-this]: #how-we-teach-this

沒有太多需要教授的內容；使用者最終會落在與以往不同的頁面上。

## 缺點
[drawbacks]: #drawbacks

失去短網址是一個缺點。在我看來，這一點相較於其他考量而言微不足道，正如 RFC 其餘部分所呈現的。

## 替代方案
[alternatives]: #alternatives

我們可以維持現狀不做任何更改。到目前為止我們已經應對了所有這些問題，因此未來也有可能不會遇到更多問題。

我們可以改為針對 `rel=canonical` 問題進行修復，以不同的方式解決此問題。然而這並不能完全解決所有問題，只能解決重複索引的問題。

我們可以將所有不以版本前綴開頭的 URL 都重新導向至 `/`，作為顯示各種可前往位置的索引頁面。目前尚不清楚有多少人知道我們提供特定舊版本，或像 `/beta` 這樣的路徑。

## 未解決的問題
[unresolved]: #unresolved-questions

無。
