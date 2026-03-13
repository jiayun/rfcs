> 本文為 [RFC 1695](https://rust-lang.github.io/rfcs/1695-add-error-macro.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: compile\_error\_macro
- Start Date: 2016-08-01
- RFC PR: [rust-lang/rfcs#1695](https://github.com/rust-lang/rfcs/pull/1695)
- Rust Issue: [rust-lang/rust#40872](https://github.com/rust-lang/rust/issues/40872)

## 摘要
[summary]: #summary

本 RFC 提議在 `libcore` 中新增一個巨集 `compile_error!`，當遇到此巨集時，將無條件導致編譯失敗，並顯示指定的錯誤訊息。

## 動機
[motivation]: #motivation

使用巨集或 `cfg` 等屬性的 crate，在穩定版（stable）上沒有任何工具能以有意義的方式傳達錯誤情況。例如，給定以下巨集：

```rust
macro_rules! give_me_foo_or_bar {
    (foo) => {};
    (bar) => {};
}
```

當以 `baz` 呼叫時，錯誤訊息將會是 `error: no rules expected the token baz`。在實際情況中，此錯誤可能發生在巨集呼叫堆疊的深處，並產生更令人困惑的錯誤訊息。有了本 RFC，巨集作者可以提供以下寫法：

```rust
macro_rules! give_me_foo_or_bar {
    (foo) => {};
    (bar) => {};
    ($x:ident) => {
        compile_error!("This macro only accepts `foo` or `bar`");
    }
}
```

與屬性結合使用時，這也為作者提供了一種驗證 feature 組合的方式。

```rust
#[cfg(not(any(feature = "postgresql", feature = "sqlite")))]
compile_error!("At least one backend must be used with this crate. \
    Please specify `features = [\"postgresql\"]` or `features = [\"sqlite\"]`")
```

## 詳細設計
[design]: #detailed-design

編譯失敗時所顯示的 span 應為 `compile_error!` 巨集的呼叫位置。此巨集必須接受恰好一個參數，且該參數必須是字串字面值。巨集會在展開上下文中使用提供的訊息呼叫 `span_err`，且不會展開為任何後續程式碼。

## 缺點
[drawbacks]: #drawbacks

無

## 替代方案
[alternatives]: #alternatives

等待程序式巨集（procedural macros）穩定化，屆時 crate 可自行提供此功能。

## 未解決的問題
[unresolved]: #unresolved-questions

無
