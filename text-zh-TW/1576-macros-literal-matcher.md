> 本文為 [RFC 1576](https://rust-lang.github.io/rfcs/1576-macros-literal-matcher.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: macros-literal-match
- Start Date: 2016-04-08
- RFC PR: [rust-lang/rfcs#1576](https://github.com/rust-lang/rfcs/pull/1576)
- Rust Issue: [rust-lang/rust#35625](https://github.com/rust-lang/rust/issues/35625)

## 摘要

為 `macro_rules!` 模式新增一個 `literal` fragment specifier，用於匹配字面常數：

```rust
macro_rules! foo {
    ($l:literal) => ( /* ... */ );
};
```

## 動機

有許多巨集會接受字面常數作為引數（通常是字串常數）。目前大多數使用 `expr` fragment specifier，這是可行的，因為字面常數是運算式的子集。但這存在以下問題：
* 它限制了這些巨集的語法。在 `expr` specifier 之後只允許有限的 FOLLOW token。例如 `$e:expr : $t:ty` 是不允許的，而 `$l:literal : $t:ty` 應該是可以的。沒有理由在這些巨集實際上只會使用字面常數的情況下，任意限制其語法。一個變通方法是使用 `tt` matcher。
* 它無法在巨集確實*需要*參數為字面常數時提供適當的錯誤報告。有了這個 RFC，錯誤使用這類巨集將會給出適當的語法錯誤訊息，而使用 `expr` 則可能會在產生的程式碼中給出語法或型別錯誤，這很難理解。
* 它不一致。沒有理由允許運算式、型別等，卻不允許字面值。

## 設計

在巨集模式中新增一個 `literal`（或 `lit`、或 `constant`）matcher，用於匹配所有單一 token 的字面常數（即目前由 `token::Literal` 表示的那些）。
將輸入與此 matcher 進行匹配時，會呼叫 `libsyntax::parse::Parser` 的 `parse_lit` 方法。此 matcher 的 FOLLOW set 應與 `ident` 相同，因為它匹配的是單一 token。

## 缺點

這僅包含單一 token 的字面常數，不包含複合字面值，例如 struct 字面值 `Foo { x: some_literal, y: some_literal }` 或陣列 `[some_literal ; N]`，其中 `some_literal` 本身也可以是複合字面值。請參閱替代方案中為何不允許這些的說明。

## 替代方案

* 同時允許複合字面值。理論上沒有理由排除它們，因為它們不需要任何運算。但在實務上，允許它們需要使用運算式解析器，但限制其只允許其他複合字面值，而非任意運算式出現在複合字面值內部（例如在 struct 欄位中）。這可能需要更多的工作來實作，也削弱了第一個動機，因為它可能會大幅限制此類 fragment 的 FOLLOW set。
* 為每種常數型別新增 fragment specifier：`$s:str` 期望字面字串、`$i:integer` 期望字面整數等。透過這種設計，我們可以允許類似 `$s:struct` 的複合字面值，這仍然需要大量工作來實作，但優點是不會「污染」其他 specifier（如 `str`）的 FOLLOW set。它也提供更好的「靜態」（展開前）引數檢查，因此有更好的錯誤報告。型別對於文件來說也是好的。這裡的主要缺點當然是我們無法允許任意可能的型別，因為我們無法交錯解析和型別檢查，所以我們必須定義一個可接受型別的清單，例如 `str`、`integer`、`bool`、`struct` 和 `array`（不指定 struct 和陣列的完整型別）。這會有點不一致，因為這些型別在此脈絡中實際上更像是語法類別，而非真正的 Rust 型別。這會令人沮喪且困惑，因為它可能給人巨集會對其引數進行型別檢查的印象，但當然它們並不會。
* 不做這件事。繼續使用 `expr` 或 `tt` 來指稱字面常數。

## 未解決的問題

Matcher 的關鍵字可以是 `literal`、`lit`、`constant`，或其他名稱。
