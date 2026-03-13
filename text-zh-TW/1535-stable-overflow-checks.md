> 本文為 [RFC 1535](https://rust-lang.github.io/rfcs/1535-stable-overflow-checks.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2016-03-09
- RFC PR: [rust-lang/rfcs#1535](https://github.com/rust-lang/rfcs/pull/1535)
- Rust Issue: [rust-lang/rust#33134](https://github.com/rust-lang/rust/issues/33134)

## 摘要
[summary]: #summary

穩定化 `-C overflow-checks` 命令列引數。

## 動機
[motivation]: #motivation

這是一種在 release 建置中開啟溢位檢查的簡便方式，而不需要透過 `-C debug-assertions` 旗標來同時開啟除錯斷言。在目前穩定版的 Rust 中，你無法只開啟其中一個而不開啟另一個。

使用者可以在 Cargo 設定中使用 `-C overflow-checks` 旗標，為整個應用程式開啟溢位檢查。

此旗標接受 'yes'/'no'、'on'/'off' 的值，並從 `force-overflow-checks` 重新命名，因為 `force` 在 'yes'/'no' 的語境下並未增加額外意義。

## 詳細設計
[design]: #detailed-design

這是一個穩定化 RFC。唯一的步驟是將 `force-overflow-checks` 從 `-Z` 移至 `-C`，重新命名為 `overflow-checks`，並使其成為穩定功能。

## 缺點
[drawbacks]: #drawbacks

這又是一個相當特設性的程式碼生成修改旗標。

與其他類似旗標一樣，此旗標適用於整個程式碼單元，不論單態化的情況。這意味著單一函式的程式碼生成可能會因為它被實例化在哪個程式碼單元中而有所不同。

## 替代方案
[alternatives]: #alternatives

此旗標可以改為綁定到 crate，使得每當來自該 crate 的程式碼被內聯/單態化時，就會開啟溢位檢查。

我們也可能需要一個提供逐函式控制溢位檢查的設計。

## 未解決的問題
[unresolved]: #unresolved-questions

Cargo 也可能新增一個 profile 選項，例如：

```toml
[profile.dev]
overflow-checks = true
```

這也可以透過 Cargo 即將支援的向 rustc 傳遞任意旗標功能來達成。
