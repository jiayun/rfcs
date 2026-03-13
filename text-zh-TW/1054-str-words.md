> 本文為 [RFC 1054](https://rust-lang.github.io/rfcs/1054-str-words.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: str-words
- Start Date: 2015-04-10
- RFC PR: [rust-lang/rfcs#1054](https://github.com/rust-lang/rfcs/pull/1054)
- Rust Issue: [rust-lang/rust#24543](https://github.com/rust-lang/rust/issues/24543)

## 摘要

重新命名或取代 `str::words`，以避免「單詞」定義的模糊性。


## 動機

[`str::words`](http://doc.rust-lang.org/std/primitive.str.html#method.words) 方法目前標記為 `#[unstable(reason = "the precise algorithm to use is unclear")]`。確實，「單詞」的概念在面對標點符號或各種語言慣例（包括完全不使用空格來分隔單詞的語言）時，並不容易定義。

[Issue #15628](https://github.com/rust-lang/rust/issues/15628) 建議將演算法改為基於 [*Unicode 標準附件 #29：Unicode 文字分段* 中的 *Word Boundaries* 章節](http://www.unicode.org/reports/tr29/#Word_Boundaries)。

雖然 UAX#29 的 Rust 實作會很有用，但它更適合放在 crates.io 上而非 `std` 中：

* 它帶有顯著的複雜性，對於標準函式庫中看起來像是無參數的簡單 "words" 方法來說，可能會令人驚訝。
  使用者可能沒有意識到定義「單詞」可以多麼微妙。
* 它並非最終答案。標準本身指出：

  > 不可能提供一套統一的規則來解決所有語言的所有問題，
  > 或處理特定語言中的所有模糊情況。
  > 本附件中規範的目標是提供一個可行的預設值；
  > 客製化的實作可以更加精密。

  並給出了許多此類模糊情況的範例。

因此，`std` 最好完全避免定義單詞邊界的問題。


## 詳細設計

將 `words` 方法重新命名為 `split_whitespace`，並保持目前的行為不變。
（也就是說，回傳一個等同於 `s.split(char::is_whitespace).filter(|s| !s.is_empty())` 的迭代器。）

將回傳型別 `std::str::Words` 重新命名為 `std::str::SplitWhitespace`。

可選地，暫時保留一個 `words` 包裝方法，同時標記為 `#[deprecated]` 和 `#[unstable]`，並附上建議使用 `split_whitespace` 或所選替代方案的錯誤訊息。


## 缺點

`split_whitespace` 與現有的 `str::split<P: Pattern>(&self, P)` 方法非常相似，擁有一個獨立的方法似乎是較弱的 API 設計。（但請參見下方。）


## 替代方案

* 將 `str::words` 替換為帶有自訂 `Pattern` 實作的 `struct Whitespace;`，可用於 `str::split`。
  然而這需要額外匯入 `Whitespace` 符號。
* 完全移除 `str::words`，並告訴使用者改用
  `s.split(char::is_whitespace).filter(|s| !s.is_empty())`。


## 未解決的問題

是否有更好的替代方案？
