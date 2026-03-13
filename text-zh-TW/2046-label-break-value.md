> 本文為 [RFC 2046](https://rust-lang.github.io/rfcs/2046-label-break-value.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: label_break_value
- Start Date: 2017-06-26
- RFC PR: [rust-lang/rfcs#2046](https://github.com/rust-lang/rfcs/pull/2046)
- Rust Issue: [rust-lang/rust#48594](https://github.com/rust-lang/rust/issues/48594)


## 摘要
[summary]: #summary

允許對沒有迴圈的標籤區塊使用 `break`，並且可以攜帶一個值。

## 動機
[motivation]: #motivation

在最簡單的形式下，這允許你提前終止一個區塊，就像 `return` 允許你提前終止一個函式一樣。

```rust
'block: {
    do_thing();
    if condition_not_met() {
        break 'block;
    }
    do_next_thing();
    if condition_not_met() {
        break 'block;
    }
    do_last_thing();
}
```
與 `return` 以及 [RFC 1624](https://github.com/rust-lang/rfcs/blob/master/text/1624-loop-break-value.md) 中標籤迴圈的 `break` 相同，這個 `break` 可以攜帶一個值：
```rust
let result = 'block: {
    if foo() { break 'block 1; }
    if bar() { break 'block 2; }
    3
};
```
RFC 1624 選擇不允許從 `for` 或 `while` 迴圈回傳選項，因為找不到好的語法方案，而且很難以自然的方式實作。這個提案提供了一種自然的方式來處理此類迴圈，無需更改其語法：
```rust
let result = 'block: {
    for &v in container.iter() {
        if v > 0 { break 'block v; }
    }
    0
};
```
這個擴充以相同方式處理比迴圈更複雜的搜尋：
```rust
let result = 'block: {
    for &v in first_container.iter() {
        if v > 0 { break 'block v; }
    }
    for &v in second_container.iter() {
        if v < 0 { break 'block v; }
    }
    0
};
```
不使用標籤 `break` 來實作這個功能就不那麼清晰了：
```rust
let mut result = None;
for &v in first_container.iter() {
    if v > 0 {
        result = Some(v);
        break;
    }
}
if result.is_none() {
    for &v in second_container.iter() {
        if v < 0 {
            result = Some(v);
            break;
        }
    }
}
let result = result.unwrap_or(0);
```

## 詳細設計
[design]: #detailed-design
```rust
'BLOCK_LABEL: { EXPR }
```
基本上是以下程式碼的語法糖：
```rust
'BLOCK_LABEL: loop { break { EXPR } }
```
但在 *EXPR* 內部，會綁定到隱含 `loop` 的無標籤 `break` 或 `continue` 是被禁止的。

這或許並不是一個概念上更簡單的東西，但它的優點在於，由於 RFC 1624 所做的工作，所有的細節都已被充分理解。如果 *EXPR* 同時包含明確的 `break` 陳述式和隱含的 `break`，編譯器必須能夠從所有這些 `break` 陳述式（包括整個 *EXPR*）中的運算式推斷出單一的具體型別；這個具體型別將成為標籤區塊所代表的運算式的型別。

由於 `break` 的目標不明確，如下程式碼將在編譯時產生錯誤：
```rust
loop {
    'labelled_block: {
        if condition() {
            break;
        }
    }
}
```
如果 `break` 的預期目標是外層迴圈，使用者可能不清楚如何表達。當存在外層迴圈時，錯誤訊息應明確建議為迴圈加上標籤，以便 `break` 能夠指定目標。
```rust
'loop_label: loop {
    'labelled_block: {
        if condition() {
            break 'loop_label;
        }
    }
}
```

## 如何教授此功能
[how-we-teach-this]: #how-we-teach-this

這可以與基於迴圈的標籤 `break` 範例一起教授。

## 缺點
[drawbacks]: #drawbacks

此提案為區塊新增了新語法，需要更新解析器，以及可能需要更新語法高亮工具。

## 替代方案
[alternatives]: #alternatives

所有可以用這個功能完成的事情都可以不使用它來完成。然而在我自己的程式碼中，我經常發現自己將某些東西提取成一個函式，只是為了能夠提前回傳，而傳遞參數和回傳值時附帶完整型別簽名所帶來的冗長確實是一種代價。

另一個替代方案是重新審視某個向 `for` 和 `while` 新增語法的提案。

對於在標籤區塊內部使用無標籤 `break` 或 `continue` 的情況，我們有三種處理選項：

 - 對 `break` 和 `continue` 都產生編譯錯誤
 - 將 `break` 綁定到標籤區塊，對 `continue` 產生編譯錯誤
 - 將 `break` 和 `continue` 穿透標籤區塊綁定到包含的 `loop`/`while`/`for`

這個 RFC 選擇第一個選項，因為它最為保守，這樣日後可以切換到不同的行為而不會破壞現有的正常程式。第二個選項最簡單，但在標籤區塊和無標籤區塊之間造成很大的差異，並且意味著一個程式可能僅為了改變行為而為區塊加上標籤，卻從未明確引用該標籤。第三個選項與無標籤區塊以及 Java 的行為一致，但似乎是一個容易引起混淆的潛在來源。

## 未解決的問題
[unresolved]: #unresolved-questions

據我所知，目前沒有未解決的問題。
