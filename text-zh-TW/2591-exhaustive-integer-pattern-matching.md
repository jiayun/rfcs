> 本文為 [RFC 2591](https://rust-lang.github.io/rfcs/2591-exhaustive-integer-pattern-matching.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `exhaustive_integer_patterns`
- Start Date: 2018-10-11
- RFC PR: [rust-lang/rfcs#2591](https://github.com/rust-lang/rfcs/pull/2591)
- Rust Issue: [rust-lang/rust#50907](https://github.com/rust-lang/rust/issues/50907)

## 摘要
[summary]: #summary

擴展 Rust 的模式配對窮舉性檢查，使其涵蓋整數型別：`u8`、`u16`、`u32`、`u64`、`u128`、`usize`、`i8`、`i16`、`i32`、`i64`、`i128`、`isize` 以及 `char`。

```rust
fn matcher_full(x: u8) {
  match x { // ok
    0 ..= 31 => { /* ... */ }
    32 => { /* ... */ }
    33 ..= 255 => { /* ... */ }
  }
}

fn matcher_incomplete(x: u8) {
  match x { //~ ERROR: non-exhaustive patterns: `32u8..=255u8` not covered
    0 ..= 31 => { /* ... */ }
  }
}
```

## 動機
[motivation]: #motivation

這基本上被視為一個錯誤修正：除了實作上的挑戰之外，沒有理由不對整數模式進行正確的窮舉性檢查，尤其是在允許使用範圍模式的情況下，要提供涵蓋每個整數的模式是非常直觀的。

這項變更意味著 Rust 將對目前型別系統中所有型別正確地執行窮舉性檢查。

此功能已經[實作完成](https://github.com/rust-lang/rust/pull/50912)，並置於功能旗標 `exhaustive_integer_patterns` 之後，因此本 RFC 被視為穩定化此功能的提案。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

整數型別的窮舉性模式配對與其他任何型別一樣有效。此外，缺少的整數範圍將被回報為錯誤。

```rust
fn matcher_full(x: u8) {
  match x { // ok
    0 ..= 31 => { /* ... */ }
    32 => { /* ... */ }
    33 ..= 255 => { /* ... */ }
  }
}

fn matcher_incomplete(x: u8) {
  match x { //~ ERROR: non-exhaustive patterns: `32u8..=255u8` not covered
    0 ..= 31 => { /* ... */ }
  }
}
```

具體而言，對於非 `char` 的整數型別，從 `{integer}::MIN` 到 `{integer}::MAX` 的整個值域都被視為有效的建構子。對於 `char`，Unicode 純量值（USV）範圍（`\u{0000}..=\u{D7FF}` 和 `\u{E000}..=\u{10FFFF}`）被視為有效的建構子。

更多範例可在[測試案例檔案](https://github.com/rust-lang/rust/pull/50912/files#diff-8809036e5fb5a9a0fcc283431046ef51)中找到。

請注意，帶有守衛條件的分支在窮舉性檢查時會被忽略，與其他任何型別相同（即帶有 `if` 條件的分支始終被視為可能失敗，不被認為涵蓋任何可能性）。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

此功能的實作使用了區間運算，以及[這篇論文](http://moscova.inria.fr/~maranget/papers/warn/index.html)中描述的模式配對窮舉性檢查的擴展。

此功能已經[實作完成](https://github.com/rust-lang/rust/pull/50912)，可以參閱其中的程式碼以進一步了解。原始碼中包含關於實作的詳細註解。

對於 `usize` 和 `isize`，不允許對最大值做任何假設。若要對指標大小的整數型別進行窮舉性配對，必須使用萬用字元模式（`_`）（或者若[開放式範圍模式被加入](https://github.com/rust-lang/rfcs/issues/947)後，範圍必須是開放式的，例如 `0..`）。將新增一個不穩定功能 `precise_pointer_size_matching`，以允許對指標大小的整數型別進行精確配對。

## 缺點
[drawbacks]: #drawbacks

沒有理由不這樣做：它修正了現有模式窮舉性檢查的限制。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

這是對現有窮舉性檢查的直觀擴展，是此功能唯一合理的設計。

## 先前技藝
[prior-art]: #prior-art

據作者所知，Rust 是第一個支援整數模式窮舉性配對的語言。在撰寫本文時，Swift 和 OCaml 這兩個同樣適合支援此功能的語言，均未實作此擴展。這可能是因為此功能實作起來並不簡單，且其實用性僅體現在特定領域。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

此功能已實作完成，且似乎符合對此類功能的預期，因為目前尚未有針對實作或設計方面的問題被提出。

## 未來可能性
[future-possibilities]: #future-possibilities

在為整數加入了窮舉性模式配對之後，Rust 中所有適合進行窮舉性配對的型別都已能被窮舉地配對。我們應努力確保這種狀態得以維持。目前而言，Rust 中的窮舉性模式配對被視為已完整。
