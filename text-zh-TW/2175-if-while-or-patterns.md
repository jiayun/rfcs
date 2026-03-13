> 本文為 [RFC 2175](https://rust-lang.github.io/rfcs/2175-if-while-or-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: if_while_or_patterns
- Start Date: 2017-10-16
- RFC PR: [rust-lang/rfcs#2175](https://github.com/rust-lang/rfcs/pull/2175)
- Rust Issue: [rust-lang/rust#48215](https://github.com/rust-lang/rust/issues/48215)

## 摘要
[summary]: #summary

[`if let`]: https://github.com/rust-lang/rfcs/pull/160
[`while let`]: https://github.com/rust-lang/rfcs/pull/214

為 [`if let`] 和 [`while let`] 運算式以及 `let` 和 `for` 陳述式啟用「或」模式。換句話說，以下範例現在是可行的：

```rust
enum E<T> {
    A(T), B(T), C, D, E, F
}

// Assume the enum E and the following for the remainder of the RFC:
use E::*;

let x = A(1);
let r = if let C | D = x { 1 } else { 2 };

while let A(x) | B(x) = source() {
    react_to(x);
}

enum ParameterKind<T, L = T> { Ty(T), Lifetime(L), }
use ParameterKind::*;

// Only possible when `L = T` such that `kind : ParameterKind<T, T>`.
let Ty(x) | Lifetime(x) = kind;

for Ty(x) | Lifetime(x) in ::std::iter::once(kind);
```

## 動機
[motivation]: #motivation

雖然本 RFC 中的任何內容在目前的 Rust 中都並非不可能實現，但本 RFC 提議的變更改善了在處理具有三個或更多變體的 `enum`（sum type）時的控制流人因工程，特別是當程式需要對一組變體做出一種反應，而對另一組變體做出另一種反應時。這類 sum type 出現的場景包括協定、語言處理（AST）以及非平凡的迭代器。

以下程式碼片段（使用本 RFC 撰寫）：

```rust
if let A(x) | B(x) = expr {
    do_stuff_with(x);
}
```

目前必須寫成：

```rust
if let A(x) = expr {
    do_stuff_with(x);
} else if let B(x) = expr {
    do_stuff_with(x);
}
```

或者使用 `match`：

```rust
match expr {
    A(x) | B(x) => do_stuff_with(x),
    _           => {},
}
```

[`std::iter`]: https://doc.rust-lang.org/nightly/src/core/iter/mod.rs.html#691

這種使用 `match` 的方式在 [`std::iter`] 中處理 `Chain` 迭代器轉接器時多次出現。以下是一個範例：

```rust
    fn fold<Acc, F>(self, init: Acc, mut f: F) -> Acc
        where F: FnMut(Acc, Self::Item) -> Acc,
    {
        let mut accum = init;
        match self.state {
            ChainState::Both | ChainState::Front => {
                accum = self.a.fold(accum, &mut f);
            }
            _ => { }
        }
        match self.state {
            ChainState::Both | ChainState::Back => {
                accum = self.b.fold(accum, &mut f);
            }
            _ => { }
        }
        accum
    }
```

可以改寫為：

```rust
    fn fold<Acc, F>(self, init: Acc, mut f: F) -> Acc
        where F: FnMut(Acc, Self::Item) -> Acc,
    {
        use ChainState::*;
        let mut accum = init;
        if let Both | Front = self.state { accum = self.a.fold(accum, &mut f); }
        if let Both | Back  = self.state { accum = self.b.fold(accum, &mut f); }
        accum
    }
```

這個版本更為簡短且清晰。

使用 `while let` 時，人因工程和可讀性可以獲得顯著改善。

以下程式碼片段（使用本 RFC 撰寫）：

```rust
while let A(x) | B(x) = source() {
    react_to(x);
}
```

目前必須寫成：

```rust
loop {
    match source() {
        A(x) | B(x) => react_to(x),
        _ => { break; }
    }
}
```

本 RFC 的另一個主要動機是與 `match` 保持一致性。

為了讓 `let` 和 `for` 陳述式與 `if let` 保持一致，並且啟用 [motivation] 中 `ParameterKind` 所示的場景，這些或模式允許在 `let` 和 `for` 陳述式的最上層使用。

除了 `ParameterKind` 的範例之外，我們也可以考慮 `slice.binary_search(&x)`。如果我們只對 `x` 所在或應該插入的 `index` 感興趣，而不在意它是否已經存在，我們現在可以簡單地寫成：

```rust
let Ok(index) | Err(index) = slice.binary_search(&x);
```

這樣我們在任何情況下都能取得 `index` 並繼續後續處理。

## 教學層級說明
[guide-level-explanation]: #guide-level-explanation

[RFC 2005]: https://github.com/rust-lang/rfcs/blob/master/text/2005-match-ergonomics.md#examples

[RFC 2005] 在描述「範例」章節中的第三個範例時，將包含 `|` 的模式稱為「或」模式。本 RFC 採用相同的術語。

雖然 `match` 中所有模式的「總和」必須是不可反駁的（irrefutable），換句話說必須涵蓋所有情況、具有窮舉性，但 `if/while let`（目前）並非如此，它可以有一個可反駁的（refutable）模式。本 RFC 不改變這一點。

本 RFC 僅將最上層或模式的使用從 `match` 擴展到 `if let` 和 `while let` 運算式以及 `let` 和 `for` 陳述式。

範例請參閱 [motivation]。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 文法

[§ 7.2.24]: https://doc.rust-lang.org/grammar.html#if-let-expressions
[§ 7.2.25]: https://doc.rust-lang.org/grammar.html#while-let-loops

#### `if let`

[§ 7.2.24] 中的文法從：

```
if_let_expr : "if" "let" pat '=' expr '{' block '}'
               else_tail ? ;
```

變更為：

```
if_let_expr : "if" "let" '|'? pat [ '|' pat ] * '=' expr '{' block '}'
               else_tail ? ;
```

#### `while let`

[§ 7.2.25] 中的文法從：

```
while_let_expr : [ lifetime ':' ] ? "while" "let" pat '=' expr '{' block '}' ;
```

變更為：

```
while_let_expr : [ lifetime ':' ] ? "while" "let" '|'? pat [ '|' pat ] * '=' expr '{' block '}' ;
```

#### `for`

[for_grammar]: https://github.com/rust-lang/rust/blob/master/src/grammar/parser-lalr.y

`expr_for` 文法[從][for_grammar]：

```
expr_for : maybe_label FOR pat IN expr_nostruct block ;
```

變更為：

```
expr_for : maybe_label FOR '|'? pat ('|' pat)* IN expr_nostruct block ;
```

#### `let` 陳述式

陳述式 `stmt` 文法替換為等價於以下的語言：

```
stmt ::= old_stmt_grammar
       | let_stmt_many
       ;

let_stmt_many ::= "let" pat_two_plus "=" expr ";"

pat_two_plus ::= '|'? pat [ '|' pat ] + ;
```

### 語法降低

本 RFC 針對 `if let`、`while let` 和 `for` 提出的變更可以透過語法降低（syntax-lowering）階段將 `if/while let` 結構轉換為 `match` 和 `loop` + `match` 運算式來實作。

同時，`let` 陳述式可以如下所述透過 `match` 轉換為後續程式碼。

#### 範例，`if let`

[`if let` RFC]: https://github.com/rust-lang/rfcs/pull/160

這些範例是 [`if let` RFC] 的延伸。因此，本 RFC 避免重複該處已指定的任何細節。

來源：
```rust
if let |? PAT [| PAT]* = EXPR { BODY }
```
結果：
```rust
match EXPR {
    PAT [| PAT]* => { BODY }
    _ => {}
}
```

來源：
```rust
if let |? PAT [| PAT]* = EXPR { BODY_IF } else { BODY_ELSE }
```
結果：
```rust
match EXPR {
    PAT [| PAT]* => { BODY_IF }
    _ => { BODY_ELSE }
}
```

來源：
```rust
if COND {
    BODY_IF
} else if let |? PAT [| PAT]* = EXPR {
    BODY_ELSE_IF
} else {
    BODY_ELSE
}
```
結果：
```rust
if COND {
    BODY_IF
} else {
    match EXPR {
        |? PAT [| PAT]* => { BODY_ELSE_IF }
        _ => { BODY_ELSE }
    }
}
```

來源
```rust
if let |? PAT [| PAT]* = EXPR {
    BODY_IF
} else if COND {
    BODY_ELSE_IF_1
} else if OTHER_COND {
    BODY_ELSE_IF_2
}
```
結果：
```rust
match EXPR {
    |? PAT [| PAT]* => { BODY_IF }
    _ if COND => { BODY_ELSE_IF_1 }
    _ if OTHER_COND => { BODY_ELSE_IF_2 }
    _ => {}
}
```

#### 範例，`while let`

[`while let` RFC]: https://github.com/rust-lang/rfcs/pull/214

以下範例是 [`while let` RFC] 的延伸。

來源
```rust
['label:] while let |? PAT [| PAT]* = EXPR {
    BODY
}
```
結果：
```rust
['label:] loop {
    match EXPR {
        PAT [| PAT]* => BODY,
        _ => break
    }
}
```

#### 範例，`for`

假設 `for` 的語意由以下脫糖（desugaring）定義：

```rust
for PAT in EXPR_ITER {
    BODY
}
```

轉換為：

```rust
match IntoIterator::into_iter(EXPR_ITER) {
    mut iter => loop {
        let next = match iter.next() {
            Some(val) => val,
            None => break,
        };
        let PAT = next;
        { BODY };
    },
};
```

則唯一的改變是 `PAT` 可以在 `for` 迴圈的最上層包含 `|`，其脫糖方式如文法章節所述。

### 對包含 `|` 的最上層模式的 `let` 陳述式進行脫糖

`let` 陳述式中的窮舉性檢查仍然存在，但此檢查現在能夠支援多個模式。

以下是 Rust 編譯器可能進行的一種脫糖方式。雖然編譯器可以選擇以不同方式實作，但應保持這些語意。

來源：
```rust
{
    // prefix of statements:
    stmt*
    // The let statement which is the cause for desugaring:
    let_stmt_many
    // the continuation / suffix of statements:
    stmt*
    tail_expr? // Meta-variable for optional tail expression without ; at end
}
```
結果
```rust
{
    stmt*
    match expr {
        pat_two_plus => {
            stmt*
            tail_expr?
        }
    }
}
```

例如，以下程式碼：

```rust
{
    foo();
    bar();
    let Ok(index) | Err(index) = slice.binary_search(&thing);
    println!("{}", index);
    do_something_to(index)
}
```

可以脫糖為

```rust
{
    foo();
    bar();
    match slice.binary_search(&thing) {
        Ok(index) | Err(index) => {
            println!("{}", index);
            do_something_to(index)
        }
    }
}
```

也可以脫糖為：

```rust
{
    foo();
    bar();
    let index = match slice.binary_search(&thing) {
        Ok(index) | Err(index) => index,
    }
    println!("{}", index);
    do_something_to(index)
}
```

（兩者等價）
## 缺點
[drawbacks]: #drawbacks

這會對文法增加更多擴充，並使編譯器更加複雜。

## 理由與替代方案
[alternatives]: #alternatives

可以選擇不做這件事。然而，單是與 `match` 保持一致性就已經是足夠的理由了。

有人可能主張 `if/while let` RFC 已經隱含要求了本 RFC，本 RFC 不回答這個問題，而是直接明確要求它。

另一個替代方案是只處理 `if/while let` 運算式，而不處理 `let` 和 `for` 陳述式。

## 未解決的問題
[unresolved]: #unresolved-questions

確切的語法轉換應推遲到實作階段。本 RFC 不強制規定 AST 應如何轉換，只要求支援或模式功能。

沒有未解決的問題。
