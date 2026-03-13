> 本文為 [RFC 0160](https://rust-lang.github.io/rfcs/0160-if-let.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-08-26
- RFC PR #：[rust-lang/rfcs#160](https://github.com/rust-lang/rfcs/pull/160)
- Rust Issue #：[rust-lang/rust#16779](https://github.com/rust-lang/rust/issues/16779)

## 摘要

引入一個新的 `if let PAT = EXPR { BODY }` 結構。這允許進行可駁回的模式配對，而不需要完整 `match` 的語法與語意負擔，也不會造成對應的額外向右縮排。非正式地，這被稱為「if-let 陳述式」。

## 動機

過去曾多次有人提議各種機制來進行可駁回的 let 繫結。但這些提案都沒有進展，主要原因是語法不夠好，或者提案在模式配對失敗時會引入執行期錯誤。

本提案將可駁回的模式配對綁定到既有的條件結構（即 `if` 陳述式），這提供了一個清晰且直覺的解釋，說明為什麼此處允許可駁回的模式（相對於不允許的 `let` 陳述式），以及當模式不配對時應如何處理。

擁有這種結構的動機在於簡化那些目前需要使用只有單一非平凡情況的 `match` 陳述式的場景。這主要用於解包 `Option<T>` 值，但也可用於其他地方。

目前測試和解包 `Option<T>` 的慣用方式如下：

```rust
match optVal {
    Some(x) => {
        doSomethingWith(x);
    }
    None => {}
}
```

這不必要地冗長，需要 `None => {}`（或 `_ => {}`）的情況，並引入了不必要的向右縮排（這引入了兩層縮排，而普通的條件式只需要一層）。

替代方式如下：

```rust
if optVal.is_some() {
    let x = optVal.unwrap();
    doSomethingWith(x);
}
```

這通常被認為是比 `match` 更不慣用的方式。它的好處是修正了向右縮排的問題，但最終會測試該值兩次（這應該會被最佳化掉，但語意上仍然發生了），而第二次測試是一個可能引入失敗的方法。從上下文來看，失敗不會發生，但這仍然對讀者施加了語意上的負擔。最後，它需要對可選值有一個預先存在的 let 繫結；如果該值是一個暫時值，那麼需要在父作用域中建立新的 let 繫結，才能在兩個獨立的運算式中進行測試和解包。

`if let` 結構解決了所有這些問題，如下所示：

```rust
if let Some(x) = optVal {
    doSomethingWith(x);
}
```

## 詳細設計

`if let` 結構是基於 Swift 所建立的先例，Swift 引入了自己的 `if let` 陳述式。在 Swift 中，`if let var = expr { ... }` 直接與可選值的概念相關，並解包 `expr` 求值後的可選值。在本提案中，等效的寫法是 `if let Some(var) = expr { ... }`。

給定以下 `if` 條件的粗略文法：

```
if-expr     = 'if' if-cond block else-clause?
if-cond     = expression
else-clause = 'else' block | 'else' if-expr
```

文法被修改以新增以下產生式：

```
if-cond = 'let' pattern '=' expression
```

`expression` 被限制為不允許尾隨的大括號區塊（例如結構體字面值），方式與普通 `if` 陳述式中的 `expression` 相同，以避免與 then 區塊的歧義。

與 `let` 陳述式不同的是，`if let` 運算式中的模式允許可駁回的模式。編譯器應該對帶有不可駁回模式的 `if let` 運算式發出警告，並建議將其改為一般的 `let` 陳述式。

就像之前的 `for` 迴圈一樣，這個結構可以在語法降級階段轉換為等效的 `match` 陳述式。`expression` 被傳給 `match`，而 `pattern` 成為一個配對分支。如果有 `else` 區塊，它會成為 `_ => {}` 分支的主體，否則提供 `_ => {}`。

可選地，一個或多個 `else if`（不是 `else if let`）區塊可以使用 `_` 上的模式守衛放入同一個 `match` 中。這可以在美化列印展開結果時簡化程式碼。否則，這是一個不必要的轉換。

由於對 AST 重寫可能帶來的意外後果存在一些不確定性，以及對窮舉性檢查的一些擔憂（例如，恆真的 `if let` 會是一個錯誤，這可能出乎意料），因此這被放在一個名為 `if_let` 的功能閘門之後。

### 範例

原始碼：

```rust
if let Some(x) = foo() {
    doSomethingWith(x)
}
```

結果：

```rust
match foo() {
    Some(x) => {
        doSomethingWith(x)
    }
    _ => {}
}
```

原始碼：

```rust
if let Some(x) = foo() {
    doSomethingWith(x)
} else {
    defaultBehavior()
}
```

結果：

```rust
match foo() {
    Some(x) => {
        doSomethingWith(x)
    }
    _ => {
        defaultBehavior()
    }
}
```

原始碼：

```rust
if cond() {
    doSomething()
} else if let Some(x) = foo() {
    doSomethingWith(x)
} else {
    defaultBehavior()
}
```

結果：

```rust
if cond() {
    doSomething()
} else {
    match foo() {
        Some(x) => {
            doSomethingWith(x)
        }
        _ => {
            defaultBehavior()
        }
    }
}
```

加上上述提到的可選附加項：

```rust
if let Some(x) = foo() {
    doSomethingWith(x)
} else if cond() {
    doSomething()
} else if other_cond() {
    doSomethingElse()
}
```

結果：

```rust
match foo() {
    Some(x) => {
        doSomethingWith(x)
    }
    _ if cond() => {
        doSomething()
    }
    _ if other_cond() => {
        doSomethingElse()
    }
    _ => {}
}
```

## 缺點

這是對文法的又一項新增。

## 替代方案

這可以透過巨集來實現，但呼叫語法會相當糟糕，基本上會抵消擁有這個語法糖的全部意義。

或者，完全不做這件事。我們到目前為止沒有它也過得很好，但代價是讓 Option 使用起來更加煩人了一些。

## 未解決的問題

有人建議應該允許替代模式或模式守衛。我認為如果你需要那些功能，你可以直接使用 `match`，而且 `if let` 可以在未來找到有說服力的使用案例時再擴展以支援它們。

我不知道在我們目前的程式碼庫中有多少 `match` 陳述式可以被這種語法取代。可能相當多，但有真實數據會更有參考價值。
