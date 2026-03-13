> 本文為 [RFC 0438](https://rust-lang.github.io/rfcs/0438-precedence-of-plus.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-18
- RFC PR: [rust-lang/rfcs#438](https://github.com/rust-lang/rfcs/pull/438)
- Rust Issue: [rust-lang/rust#19092](https://github.com/rust-lang/rust/issues/19092)

## 摘要

修改型別語法中 `+`（物件約束）的優先權，使其與運算式語法中的優先權一致。

## 動機

目前型別中的 `+` 優先權遠高於運算式中的優先權。這意味著可以撰寫如下的型別：

```
&Object+Send
```

而若這是一個運算式，則需要加上括號：

```rust
&(Object+Send)
````

除了本身令人困惑之外，這種對優先權的寬鬆處理方式還會在無裝箱閉包約束中產生歧義：

```rust
fn foo<F>(f: F)
    where F: FnOnce(&int) -> &Object + Send
{ }
```

在這個範例中，不清楚 `F` 回傳的是一個具有 `Send` 特徵的物件，還是 `F` 本身具有 `Send` 特徵。

## 詳細設計

本 RFC 提議將 `+` 的優先權降低至低於一元型別運算子。此外，語法依上下文進行區分：在「開放式」上下文中（例如在 `->` 之後），使用 `+` 時必須加上括號；而在其他上下文中（例如在 `<>` 內部），則不需要括號。以下是一些範例：

```rust
// 修改前                              修改後                        說明
// ~~~~~~                             ~~~~~                         ~~~~
   &Object+Send                       &(Object+Send)
   &'a Object+'a                      &'a (Object+'a)
   Box<Object+Send>                   Box<Object+Send>
   foo::<Object+Send,int>(...)        foo::<Object+Send,int>(...)
   Fn() -> Object+Send                Fn() -> (Object+Send)         // (*)
   Fn() -> &Object+Send               Fn() -> &(Object+Send)

// (*) 必須產生型別錯誤，因為回傳型別必須是 `Sized`。
```

更完整的型別語法如下（EBNF 記法）：

    TYPE = PATH
         | '&' [LIFETIME] TYPE
         | '&' [LIFETIME] 'mut' TYPE
         | '*' 'const' TYPE
         | '*' 'mut' TYPE
         | ...
         | '(' SUM ')'
    SUM  = TYPE { '+' TYPE }
    PATH = IDS '<' SUM { ',' SUM } '>'
         | IDS '(' SUM { ',' SUM } ')' '->' TYPE
    IDS  = ['::'] ID { '::' ID }

Where 子句使用如下語法：

    WHERE_CLAUSE = PATH { '+' PATH }

此語法的一個特性是 `TYPE` 非終結符不需要終止符，因為它沒有「開放式」的展開形式。相對地，`SUM` 可以透過 `+` 標記無限次擴展。這也是為何必須用括號將 `SUM` 包起來才能轉換為 `TYPE` 的原因。

## 缺點

像 `&'a Foo+'a` 這樣的常見型別會變得稍長（`&'a (Foo+'a)`）。

## 替代方案

我們可以接受型別與運算式語法之間的不一致，並以臨時方式對 where 子句進行消歧義處理。

## 未解決的問題

無。
