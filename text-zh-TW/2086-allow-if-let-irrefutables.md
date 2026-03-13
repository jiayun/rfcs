> 本文為 [RFC 2086](https://rust-lang.github.io/rfcs/2086-allow-if-let-irrefutables.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: allow_if_let_irrefutables
- Start Date: 2017-07-27
- RFC PR: [rust-lang/rfcs#2086](https://github.com/rust-lang/rfcs/pull/2086)
- Rust Issue: [rust-lang/rust#44495](https://github.com/rust-lang/rust/issues/44495)

## 摘要
[summary]: #summary

目前在使用 `if let` 陳述式時，若使用了不可反駁的模式（即永遠匹配的模式），編譯器會產生 `E0162: irrefutable if-let pattern` 的錯誤。
這個現狀會破壞那些想要泛型接受模式的巨集，因此本 RFC 提議將此錯誤改為預設為錯誤的 lint，允許此類巨集將其停用。

## 動機
[motivation]: #motivation

這個需求的使用情境在於建立允許傳入模式的巨集。為了支援 `_` 模式，程式碼必須改寫得更為龐大，並且還需要加入一個 `#[allow]` 屬性來抑制一個看似與問題無關的 lint。
預期的結果是讓不可反駁的模式被編譯為恆真式（tautology），使 `if` 區塊接受它，就如同 `if true { }` 一樣。
為了支援這一點，目前必須採用類似以下的寫法，這似乎抵消了在語言規格中引入 `if let` 和 `while let` 的好處。

```rust
#[allow(unreachable_patterns)]
match $val {
    $p => { $b; },
    _ => ()
}
```
以下的寫法無法使用，所以必須採用前者。此處使用 `#[allow(irrefutable_let_pattern)]` 是為了讓預設為錯誤的 lint 不會顯示給使用者。

```rust
if let $p = $val {
    $b
}
```

## 詳細設計
[design]: #detailed-design

1. 將編譯器錯誤 `irrefutable if-let-pattern` 及類似的模式改為可透過 `#[allow]` 屬性停用的「預設為錯誤」lint
2. 提議的 lint 名稱：`irrefutable_let_pattern`

程式碼範例（明確使用）：
```rust
#[allow(irrefutable_let_pattern)]
if let _ = 'a' {
    println!("Hello World");
}
```

程式碼範例（隱含使用）：
```rust
macro_rules! check_five {
    ($p:pat) => {{
        #[allow(irrefutable_let_pattern)]
        if let $p = 5 {
            println!("Pattern matches five");
        }
    }};
}
```

## 如何教導這個概念
[how-we-teach-this]: #how-we-teach-this

可以透過修改[《The Book》](https://doc.rust-lang.org/book/second-edition/ch18-02-refutability.html)第二版，不再明確說明這是不被允許的，並補充說明這是一個可以停用的 lint，來教導這個概念。

## 缺點
[drawbacks]: #drawbacks

這允許程式設計師手動撰寫 `if let _ = expr { } else { }` 這樣的程式碼，這通常會使程式碼難以理解且不理想。然而，這只有在明確加上 `#[allow(irrefutable_let_pattern)]` 的情況下才被允許。

## 替代方案
[alternatives]: #alternatives

* 平凡的替代方案：什麼都不做。如動機所解釋，這個問題本來就只在巨集中才有影響，而且現有的解決方案（`match`）是可接受的。需要頻繁用到此功能的程式碼，只需將這個解決方案包裝成自己的巨集即可。

## 未解決的問題
[unresolved]: #unresolved-questions
