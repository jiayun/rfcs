> 本文為 [RFC 0214](https://rust-lang.github.io/rfcs/0214-while-let.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-08-27
- RFC PR：[rust-lang/rfcs#214](https://github.com/rust-lang/rfcs/pull/214)
- Rust Issue：[rust-lang/rust#17687](https://github.com/rust-lang/rust/issues/17687)

## 摘要

引入新的 `while let PAT = EXPR { BODY }` 語法結構。這允許使用可駁斥的模式配對（可選擇性地綁定變數）作為迴圈的條件。

## 動機

正如 `if let` 是受 Swift 啟發，Swift 同樣也支援 `while let`。這一點直到太晚才被發現，未能納入 `if let` 的 RFC 中。事實上，這種迴圈方式偶爾確實很有用。例如，`for` 迴圈的展開形式實際上就是它的一種變體；如果 `while let` 存在的話，`for PAT in EXPR { BODY }` 就可以被實作為對應到以下形式：

```rust
// 這裡的 match 是為了讓 `for` 能接受迭代器的右值，
// 並且曾在「真正的」展開版本中使用。
match &mut EXPR {
    i => {
        while let Some(PAT) = i.next() {
            BODY
        }
    }
}
```

（注意，未展開形式的 `for` 已不再等價於此。）

更一般而言，此語法結構可用於任何需要迴圈加模式配對的場合。

這也使語言更加一致；目前，任何可用於 `if` 的條件都可以用於 `while`。新的 `if let` 新增了一種無法對應到 `while` 的 `if` 形式。支援 `while let` 能恢復這兩種控制流結構的對等性。

## 詳細設計

`while let` 的運作方式類似於 `if let`，會展開為現有語法。具體而言，以下語法：

```rust
['ident:] while let PAT = EXPR {
    BODY
}
```

會展開為：

```rust
['ident:] loop {
    match EXPR {
        PAT => BODY,
        _ => break
    }
}
```

與 `if let` 相同，對 `while let` 使用不可駁斥的模式會被視為錯誤。這主要是因為展開後的 `match` 會產生一個不可達的模式分支，而非此語法的設計目標。此錯誤未來可能會被抑制，這將是一個向後相容的變更。

與 `if let` 相同，`while let` 將透過功能閘門（feature gate，名為 `while_let`）引入。

## 缺點

又一個語法的新增。與 `if let` 不同的是，此語法的實用程度並不明顯。

## 替代方案

與 `if let` 一樣，這理論上可以用巨集實現，但會很醜陋且產生不良的錯誤訊息。

`while let` 可以擴展為支援替代模式，就像 match 分支那樣。這未被納入主要提案的原因與 `if let` 相同：a) 看起來很奇怪，b) 與 `let` 關鍵字的搭配有些怪異，因為這類替代模式不會引入變數綁定。然而，這將使 `while let` 更加通用，能取代比主要設計更多的 `loop { match { ... } }` 實例。

## 未解決的問題

無。
