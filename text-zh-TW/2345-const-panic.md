> 本文為 [RFC 2345](https://rust-lang.github.io/rfcs/2345-const-panic.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `const_panic`
- Start Date: 2018-02-22
- RFC PR: [rust-lang/rfcs#2345](https://github.com/rust-lang/rfcs/pull/2345)
- Rust Issue: [rust-lang/rust#51999](https://github.com/rust-lang/rust/issues/51999)

## 摘要
[summary]: #summary

允許在常數與 `const fn` 中使用 `panic!`、`assert!` 及 `assert_eq!`，並將其求值結果回報為編譯期錯誤。

## 動機
[motivation]: #motivation

在某些情況下，我們希望能在偵測到無效引數時終止常數求值。目前除了使用 `Result` 在發生錯誤時回傳 `Err` 之外，並無其他方式。然而這樣做只會在執行期產生問題，無法在編譯期中止程式，即使問題早已在編譯期被偵測到了。目前雖然有一些方式可以中止編譯，例如在常數中呼叫 `["some assert failed"][42]`，這會在索引運算式的位置產生一個編譯期錯誤。但這種做法很不方便，而且會產生錯誤的錯誤訊息。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

現在你可以在 `const fn` 中使用 `panic!` 和 `assert!`。這表示當 const fn 在執行期被呼叫時，你會得到一般的 panic；但若它是在編譯期被呼叫，panic 訊息將會以錯誤訊息的形式顯示。

舉例來說，假設有一個將字串轉換為對應布林值的函式：

```rust
const fn parse_bool(s: &str) -> bool {
    match s {
        "true" => true,
        "false" => false,
        other => panic!("`{}` is not a valid bool", other),
    }
}
parse_bool("true");
parse_bool("false");
parse_bool("foo");
```

將會產生包含自訂錯誤訊息的錯誤：

```
error[E0080]: `foo` is not a valid bool
 --> src/main.rs: 5:25
  |
5 |        other => panic!("`{}` is not a valid bool", other),
  |                 ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
note: during the evaluation of
   |
10 | parse_bool("foo");
   | ^^^^^^^^^^^^^^^^^
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

MIR 直譯器針對 panic 機制（本身並非 const fn）加入了特殊處理。當進入 `panic` 語言項目時，不再產生「非 const fn」的錯誤，而是產生一個帶有 panic 訊息的特化錯誤。這套 panic 回報機制在 MIR 直譯器中已經存在，但需要透過語言項目偵測才能運作。

請注意，這套內部機制本質上是不穩定的，因此不會由使用者直接呼叫。使用者應以 `panic!` 巨集作為進入點。panic 處理的內部細節在未來可能會有所改變，但始終會以能讓 MIR 直譯器繼續對其求值的方式進行。所有未來的修改都必須直接處理這一點，並應透過回歸測試確保我們不會破壞常數求值能力。

## 缺點
[drawbacks]: #drawbacks

我們必須實作一些處理 `fmt::Arguments` 物件並從中產生 panic 訊息的特殊邏輯。

## 理由與替代方案
[alternatives]: #alternatives

* 我們可以加入一個特殊的常數錯誤回報機制。這樣做的缺點是會擴大常數求值與執行期之間的差距。
* 我們可以讓 `String` 和格式化功能在常數層面上足夠完整，使得 panic 格式化機制能被直譯並成為 const fn。
* 不產生良好的錯誤訊息，只顯示「const eval encountered an error」並將使用者指向 panic 發生的位置。這目前已直接可用。未來可以透過 `String` + 格式化的替代方案來改善錯誤訊息。這是本 RFC 最精簡的替代方案。

## 待解決問題
[unresolved]: #unresolved-questions

* 錯誤訊息中是否應額外說明「這是一個被轉換為錯誤的 panic」？還是直接輸出 panic 原本會產生的訊息？

* 若 `Result::unwrap` 和 `Option::unwrap` 能成為 const fn，這項改變將會非常實用，一起實作或許是個好主意。
