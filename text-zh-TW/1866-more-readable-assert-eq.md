> 本文為 [RFC 1866](https://rust-lang.github.io/rfcs/1866-more-readable-assert-eq.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: more-readable-assert-eq
- Start Date: 2017-01-23
- RFC PR: [rust-lang/rfcs#1866](https://github.com/rust-lang/rfcs/pull/1866)
- Rust Issue: [rust-lang/rust#41615](https://github.com/rust-lang/rust/issues/41615)


## 摘要
[summary]: #summary

改善 `assert_eq` 失敗訊息的格式，以提升可讀性。

[先前的 RFC issue](https://github.com/rust-lang/rfcs/issues/1864)。


## 動機
[motivation]: #motivation

目前 `assert_eq` 失敗時，預設的 panic 訊息會把所有資訊擠在同一行，難以閱讀。當處理較大的資料結構時，問題更加明顯。本提案旨在調整此訊息的格式以提升可讀性，將每項資訊分行顯示。


## 詳細設計
[design]: #detailed-design

以下是目前格式下的一個失敗測試範例：

```
---- log_packet::tests::syntax_error_test stdout ----
        thread 'log_packet::tests::syntax_error_test' panicked at 'assertion failed: `(left == right)` (left: `"Syntax Error: a.rb:1: syntax error, unexpected end-of-input\n\n"`, right: `"Syntax error: a.rb:1: syntax error, unexpected end-of-input\n\n"`)', src/log_packet.rs:102
note: Run with `RUST_BACKTRACE=1` for a backtrace.
```

以下是採用替代格式的失敗測試範例：

```
---- log_packet::tests::syntax_error_test stdout ----
        thread 'log_packet::tests::syntax_error_test' panicked at 'assertion failed: `(left == right)`

left:  `"Syntax Error: a.rb:1: syntax error, unexpected end-of-input\n\n"`
right: `"Syntax error: a.rb:1: syntax error, unexpected end-of-input\n\n"`

', src/log_packet.rs:102
note: Run with `RUST_BACKTRACE=1` for a backtrace.
```

除了將每個運算式分行顯示之外，我也在「left」前多加了一個空格，使兩個值能夠對齊，方便視覺比對差異。

此外，還可以透過彩色 diff 或標示差異的方式進一步改善。例如，若兩個字串的 Levenshtein 距離在某個範圍內，可將多餘的字元標示為綠色，缺少的字元標示為紅色。

以下是 Elixir 語言 ExUnit 測試斷言巨集的輸出截圖，我認為其呈現方式非常清晰：

![2017-01-22-232834_932x347_scrot](https://cloud.githubusercontent.com/assets/6134406/22187245/a862ea0a-e0fa-11e6-8861-2a7c08df4332.png)

由於標準函式庫目前尚不包含終端機色彩操控功能，也可以採用 LLVM 風格的箭頭來標示差異，如 @p-kraszewski 所建議：

```
---- log_packet::tests::syntax_error_test stdout ----
        thread 'log_packet::tests::syntax_error_test' panicked at 'assertion failed: `(left == right)`

left:  `"Syntax Error: a.rb:1: syntax error, unexpected end-of-input\n\n"`
right: `"Syntax error: a.rb:1: syntax error, unexpected end-of-input\n\n"`
         ~~~~~~ ^ ~~~~
', src/log_packet.rs:102
note: Run with `RUST_BACKTRACE=1` for a backtrace.
```


## 缺點
[drawbacks]: #drawbacks

若有人正在解析此訊息文字，這可能是一個破壞性變更。不過筆者認為不應依賴此訊息的格式，因此這應該是可以接受的。

彩色 diff 功能需要相當多的額外工作，才能在所有平台的終端機上正常支援。


## 未解決問題
[unresolved]: #unresolved-questions
