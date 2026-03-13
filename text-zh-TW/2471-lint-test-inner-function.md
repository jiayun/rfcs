> 本文為 [RFC 2471](https://rust-lang.github.io/rfcs/2471-lint-test-inner-function.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `lint_test_inner_function`
- Start Date: 2018-06-10
- RFC PR: [rust-lang/rfcs#2471](https://github.com/rust-lang/rfcs/pull/2471)
- Rust Issue: [rust-lang/rust#53911](https://github.com/rust-lang/rust/issues/53911)

## 摘要
[summary]: #summary

新增一個 lint，在內部函式被標記為 `#[test]` 時發出警告。

## 動機
[motivation]: #motivation

`#[test]` 用於標記要作為測試套件一部分執行的函式。被標記的函式需要可被定址才能正常運作。目前，將內部函式標記為 `#[test]` 不會引發任何錯誤或警告，但該測試會靜默地不被執行。透過新增能識別這些情況的 lint，使用者較不容易忽略這個問題。

## 導引級別說明
[guide-level-explanation]: #guide-level-explanation

此 lint 會在不可定址的函式中發現 `#[test]` 標註時觸發，警告該函式無法被測試。

例如，在以下程式碼中，`bar` 永遠不會在測試執行時被呼叫：

```rust
fn foo() {
    #[test]
    fn bar() {
        assert!(true);
    }
}
```

輸出應類似如下：

```
error: cannot test inner function
  --> $DIR/test-inner-fn.rs:15:5
   |
LL |     #[test] //~ ERROR cannot test inner function [untestable_method]
   |     ^^^^^^^
   |
   = note: requested on the command line with `-D untestable-method`
```

## 參考級別說明
[reference-level-explanation]: #reference-level-explanation

這是一個新的 lint，不應與其他 lint 產生互動。由於與 `cfg` 屬性的互動，此 lint 可能只在以 `--test` 編譯時才會發出警告。這是可以接受的。

## 缺點
[drawbacks]: #drawbacks

想不出任何不這樣做的理由。

## 理由與替代方案
[alternatives]: #alternatives

以 lint 方式新增，允許使用者在有需要時靜默該錯誤。

若不處理此問題，則這個問題將在不向終端使用者發出任何警告的情況下持續發生。

## 先前技藝
[prior-art]: #prior-art

此 lint 的作用方式與其他針對可能有問題的合法程式碼發出警告的 lint 相同。

## 未解決的問題
[unresolved]: #unresolved-questions

無。
