> 本文為 [RFC 2342](https://rust-lang.github.io/rfcs/2342-const-control-flow.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `const-control-flow`
- Start Date: 2018-01-11
- RFC PR: [rust-lang/rfcs#2342](https://github.com/rust-lang/rfcs/pull/2342)
- Rust Issue: [rust-lang/rust#49146](https://github.com/rust-lang/rust/issues/49146)

## 摘要
[summary]: #summary

在常數求值期間啟用 `if` 和 `match`，並使其進行惰性求值。
簡而言之，這將允許 `if x < y { y - x } else { x - y }` 的寫法，即使對於無號型別而言，當 `x < y` 時，`else` 分支會產生溢位錯誤。

## 動機
[motivation]: #motivation

常數中的條件判斷對於讓 `NonZero::new` 等函式成為 const fn，以及解釋斷言（assertion）而言非常重要。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

如果你撰寫了以下程式碼：

```rust
let x: u32 = ...;
let y: u32 = ...;
let a = x - y;
let b = y - x;
if x > y {
    // do something with a
} else {
    // do something with b
}
```

這個程式幾乎必然會 panic（除非 `x` 和 `y` 都是 `0`），因為 `x - y` 或 `y - x` 其中一個會溢位。要解決這個問題，必須將 `let a` 和 `let b` 分別移入 `if` 和 `else` 分支中。

```rust
let x: u32 = ...;
let y: u32 = ...;
if x > y {
    let a = x - y;
    // do something with a
} else {
    let b = y - x;
    // do something with b
}
```

當涉及常數時，會出現新的問題：

```rust
const X: u32 = ...;
const Y: u32 = ...;
const FOO: SomeType = if X > Y {
    const A: u32 = X - Y;
    ...
} else {
    const B: u32 = Y - X;
    ...
};
```

`A` 和 `B` 會在 `FOO` 之前被求值，因為常數按定義是固定不變的，所以它們的求值順序理論上不重要。然而，在有錯誤的情況下，這個假設就不成立了，因為錯誤是有副作用的，因此並非純粹的計算。

要解決這個問題，需要消除中間常數，直接對 `X - Y` 和 `Y - X` 進行求值。

```rust
const X: u32 = ...;
const Y: u32 = ...;
const FOO: SomeType = if X > Y {
    let a = X - Y;
    ...
} else {
    let b = Y - X;
    ...
};
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

對變體（variant）沒有欄位的列舉進行 `match` 或使用 `if`，在 HIR 轉換為 MIR 的降階（lowering）過程中會被轉譯為 `switchInt` 終止子（terminator）。MIR 直譯器現在必須能夠對這些終止子進行求值（它實際上已經可以做到）。

對變體含有欄位的列舉進行 `match` 會被轉譯為 `switch`，它會檢查判別值（discriminant），或在封裝列舉（packed enum）的情況下計算判別值，例如 `Option<&T>`（它沒有專用的記憶體位置存放判別值，而是將 `None` 編碼為全零，並將其他所有值視為 `Some`）。進入 `match` 分支時，被比對的值實際上會被轉型（transmute）為該列舉變體的型別，以便後續程式碼能夠存取其欄位。

## 缺點
[drawbacks]: #drawbacks

這使得在隨機「常數」值（如 `size_of::<T>()` 或其他平台特定常數）上發生編譯失敗變得更加容易。

## 理由與替代方案
[alternatives]: #alternatives

### 要求使用中間 const fn 來打破積極的常數求值

與其撰寫以下程式碼：

```rust
const X: u32 = ...;
const Y: u32 = ...;
const AB: u32 = if X > Y {
    X - Y
} else {
    Y - X
};
```

其中 `X - Y` 或 `Y - X` 其中一個會產生錯誤，不如加入一個中間 const fn：

```rust
const X: u32 = ...;
const Y: u32 = ...;
const fn foo(x: u32, y: u32) -> u32 {
    if x > y {
        x - y
    } else {
        y - x
    }
}
const AB: u32 = foo(X, Y);
```

由於 const fn 的參數 `x` 和 `y` 是未知的，它們無法被常數求值。當 const fn 以給定的引數（argument）被求值時，只有實際執行的分支會被求值。

## 未解決的問題
[unresolved]: #unresolved-questions
