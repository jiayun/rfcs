> 本文為 [RFC 1925](https://rust-lang.github.io/rfcs/1925-optional-match-vert.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `match_vert_prefix`
- Start Date: 2017-02-23
- RFC PR: [rust-lang/rfcs#1925](https://github.com/rust-lang/rfcs/pull/1925)
- Rust Issue: [rust-lang/rust#44101](https://github.com/rust-lang/rust/issues/44101)

## 摘要
[summary]: #summary

本提案建議修改 Rust 語法，以支援在模式開頭加上豎線 `|`。請參考以下範例：

```rust
use E::*;

enum E { A, B, C, D }

// 這是合法的 Rust 語法
match foo {
    A | B | C | D => (),
}

// 這是本提案所要允許的寫法。
match foo {
    | A | B | C | D => (),
}
```

## 動機
[motivation]: #motivation

此功能取自 `F#` 中一項相當實用的特性，透過對現有 Rust 語法的直接延伸來實現。在使用過 `F#` 的這項特性後，語言層面上連這種寫法都不支援，似乎顯得有些侷限。

### `F#` 的背景

在 `F#` 中，列舉（稱為 `unions`）以下列方式宣告，以下這些寫法均等價：

```F#
// 一般的 union
type IntOrBool = I of int | B of bool
// 為了一致性，讓所有行看起來相同
type IntOrBool =
   | I of int
   | B of bool
// 合併成單行也是允許的
type IntOrBool = | I of int | B of bool
```

`F#` 的 `match` 陳述式採用了類似的風格。注意每個 `|` 都是對齊的，這在目前的 Rust 中是無法做到的：

```F#
match foo with
    | I -> ""
    | B -> ""
```

### 最大化 `|` 的對齊

在 Rust 中，目前最佳的做法是採用以下兩種選項之一，但都會產生不一致的對齊：

```rust
use E::*;

enum E { A, B, C, D }

match foo {
//  |
//  V 不一致地缺少一個 `|`。
      A
    | B
    | C
    | D => (),
}

match foo {
    A |
    B |
    C |
    D => (),
//    ^ 同樣不一致，但由於這是序列中的最後一個，
//    | 沒有後續豎線或許有其合理性。
}
```

本提案將允許以下形式：

```rust
use E::*;

enum E { A, B, C, D }

match foo {
    | A
    | B
    | C
    | D => (),
//  ^ 透過加上對應的豎線，獲得一致性。
}
```

### 單行配對的靈活性

這將允許以下這些等價的寫法：

```rust
use E::*;

enum E { A, B, C, D }

// 前置豎線
match foo {
    | A | B | C | D => (),
}

// 目前允許的配對寫法
match foo {
    A | B | C | D => (),
}
```

> 這兩種寫法的意義應該毫無歧義。如何選擇純粹是風格偏好的問題。

### 對巨集的好處

此功能對巨集也有益處。待補充。

### 多個分支

以下這些配對均等價，每一種都以不同的風格撰寫：

```rust
use E::*;

enum E { A, B, C, D }

match foo {
    A | B => println!("Give me A | B!"),
    C | D => println!("Give me C | D!"),
}

match foo {
    | A | B => println!("Give me A | B!"),
    | C | D => println!("Give me C | D!"),
}

match foo {
    | A
    | B => println!("Give me A | B!"),
    | C
    | D => println!("Give me C | D!"),
}

match foo {
    A | B =>
        println!("Give me A | B!"),
    C | D =>
        println!("Give me C | D!"),
}
```

### 比較對齊不一致的情況

```rust
use E::*;

enum E { A, B, C }

match foo {
    | A
    | B => {},
    | C => {}
//  ^ 依照上述風格，可以在每個分支的第一個元素前加上 `|`。

match value {
    | A
    | B => {},
    C => {}
//  ^ 對 `A` 加了 `|` 但對 `C` 沒有，看起來不一致，
// 但並非無效。分支*永遠*跟隨在 `=>` 之後。這不是
// *語法*應該過度在意的問題。
}
```

## 詳細設計
[design]: #detailed-design

我對實作細節尚不清楚，但語法可以更新為允許在開頭加上可選的 `|`。語法中其他部分不需要任何修改。

```text
// 修改前
match_pat : pat [ '|' pat ] * [ "if" expr ] ? ;
// 修改後
match_pat : '|' ? pat [ '|' pat ] * [ "if" expr ] ? ;
```

## 如何教導此特性
[how-we-teach-this]: #how-we-teach-this

新增此特性的範例相當直觀。只需加入一個範例，說明開頭豎線是允許的。如下所示的簡單範例應該很容易加入各種教學資源中。

```rust
use Letter::*;

enum Letter {
    A,
    B,
    C,
    D,
}

fn main() {
    let a = Letter::A;
    let b = Letter::B;
    let c = Letter::C;
    let d = Letter::D;

    match a {
        A => "A",
        // 可以用 `|` 來表示多個選項。
        B | C | D => "B, C, or D",
    }

    match b {
        | A => "A",
        // 允許使用前置 `|`。
        | B
        | C
        | D => "B, C, or D",
    }
}
```

## 缺點
[drawbacks]: #drawbacks

N/A

## 替代方案
[alternatives]: #alternatives

N/A

## 未解決的問題
[unresolved]: #unresolved-questions

N/A
