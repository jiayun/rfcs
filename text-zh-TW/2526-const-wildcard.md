> 本文為 [RFC 2526](https://rust-lang.github.io/rfcs/2526-const-wildcard.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `const_wildcard`
- Start Date: 2018-08-18
- RFC PR: [rust-lang/rfcs#2526](https://github.com/rust-lang/rfcs/pull/2526)
- Rust Issue: [rust-lang/rust#54912](https://github.com/rust-lang/rust/issues/54912)

## 摘要
[summary]: #summary

允許將常數賦值給 `_`，如 `const _: TYPE = VALUE`，類比於 `let _ = VALUE`。

## 動機
[motivation]: #motivation

在捨棄結果的同時確保程式碼能通過型別檢查的能力非常有用，尤其是在自訂 derive 中。例如，如果型別 `MyType` 沒有實作特徵 `MyTrait`，下列程式碼將無法編譯：

```rust
const _FOO: () = {
    use std::marker::PhantomData;
    struct ImplementsMyTrait<T: MyTrait>(PhantomData<T>);
    let _ = ImplementsMyTrait::<MyType>(PhantomData); // type checking error if MyType: !MyTrait
    ()
};
```

不幸的是，這需要想出一個唯一的識別符來賦值。這很容易出錯，因為無論選擇什麼識別符，使用者都有可能已經在他們的程式碼中使用了相同的識別符。如果 `const _: () = { ... }` 是合法的寫法，那麼這就不是問題了——`const _` 可以重複多次使用，而不會與作用域中的任何其他識別符產生衝突。

## 導引層級說明
[guide-level-explanation]: #guide-level-explanation

允許在定義新常數時賦值給 `_`。就像 `let _` 一樣，這不會引入任何新的綁定，但仍然會像其他任何常數一樣在編譯期對右值求值。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

對語言進行以下變更：

### 文法

`item_const` 的文法從：

```text
item_const : CONST ident ':' ty '=' expr ';' ;
```

變更為：

```text
item_const : CONST (ident | UNDERSCORE) ':' ty '=' expr ';' ;
```

### 型別檢查

對關聯 `const` 項目進行型別檢查時，標記 `_` 不得作為項目名稱出現。

對不在 `impl` 項目內的 `const` 項目進行型別檢查時，允許使用標記 `_` 作為此類項目的名稱。當該標記出現時，它會被替換為一個新生成的唯一識別符。

## 缺點
[drawbacks]: #drawbacks

常數識別符的相關規則變得稍微複雜了一些，處理它們的編譯器邏輯也是如此。這引入了關聯 `const` 項目（在 `impl` 內部）與非關聯 `const` 項目之間的區別。

## 理由與替代方案
[alternatives]: #alternatives

### 理由

這將使今日使用的許多模式能夠更符合人體工學地運用：
- 在自訂 derive 中確保型別具有特定的特徵約束，如[動機](#motivation)一節所述。
- [`const_assert!`](https://docs.rs/static_assertions/0.2.5/static_assertions/macro.const_assert.html)
  以及
  [`static_assertions`](https://docs.rs/static_assertions/0.2.5/static_assertions/index.html)
  crate 中的其他巨集，這些巨集目前僅能在作用域中使用（以便使用 `let` 綁定），或者需要使用者為一個函式指定一個作用域唯一的名稱，該函式將用於包含作為巨集核心的運算式。

最終，我們可能希望支援完全通用的模式配對，就像在 `let` 綁定中一樣（例如，`const (a, b): (u8, u8) = (1, 1)`），以避免 `const _` 成為語言中的特殊案例。然而，本 RFC 將此類設計的細節留給未來的 RFC 處理。

### 替代方案

- 我們可以為程序式巨集提供一個 API，用於取得新的全域唯一識別符。
- 我們可以支援匿名模組（`mod { ... }` 或 `mod _ { ... }`）。
- 我們可以支援匿名頂層函式（`fn _() { ... }`）。

## 先前藝術
[prior-art]: #prior-art

Go 允許使用語法 `const _ = ...` 定義未命名常數。它也允許頂層變數綁定，在 `main` 執行之前的初始化階段進行求值——`var _ = ...`。後者常用於確保特定型別實作了特定介面，如這個[來自標準函式庫](https://golang.org/src/math/big/ftoa.go#L379)的範例：

```go
var _ fmt.Formatter = &floatZero // *Float must implement fmt.Formatter
```

## 未解決問題
[unresolved]: #unresolved-questions

無。
