> 本文為 [RFC 2341](https://rust-lang.github.io/rfcs/2341-const-locals.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `const_locals`
- Start Date: 2018-01-11
- RFC PR: [rust-lang/rfcs#2341](https://github.com/rust-lang/rfcs/pull/2341)
- Rust Issue: [rust-lang/rust#48821](https://github.com/rust-lang/rust/issues/48821)

## 摘要
[summary]: #summary

允許在常數和 const fn 的主體中使用 `let` 綁定。此外，也啟用 `let` 綁定和 const fn 參數中的解構。

## 動機
[motivation]: #motivation

這使得撰寫 const fn 更接近撰寫一般函式，而目前無法這樣做是因為舊的常數求值器是一個常數摺疊器，只能處理運算式。透過 miri 常數求值器，這項功能已經存在，但仍然被禁止使用。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

常數和 const fn 中的 `let` 綁定與其他地方的 `let` 綁定運作方式完全相同。歷史上，常數和 const fn 中不存在這些綁定，因為在舊的常數求值器中支援它們會非常困難。

這意味著你只能從任何 let 綁定中移出一次，即使在 const 環境中，理論上可以透過無副作用地執行程式碼兩次來取得物件的副本。所有在執行期程式碼中維持的不變量，在常數求值中也同樣會被維持。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

像 `a + b + c` 這樣的運算式已經會被轉換為

```rust
let tmp = a + b;
tmp + c
```

透過這個 RFC，我們可以自行建立綁定，而不是只允許編譯器產生的綁定。

## 缺點
[drawbacks]: #drawbacks

你可以在常數中建立可變的區域變數，然後實際修改它們。這對常數性沒有實際影響，因為變更完全發生在編譯期，最終產生的是一個不可變的值。

## 理由與替代方案
[alternatives]: #alternatives

後端已經 100% 支援此功能。這基本上只是停用一項檢查。

### 為什麼這個設計在所有可能的設計中是最佳的？

作為唯一的設計，依定義它就是最佳設計。

### 不這樣做會有什麼影響？

沒有區域變數和解構會嚴重限制可以轉換為 const fn 的函式，並且普遍導致 const fn 難以閱讀。

## 未解決的問題
[unresolved]: #unresolved-questions
