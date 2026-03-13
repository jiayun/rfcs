> 本文為 [RFC 0107](https://rust-lang.github.io/rfcs/0107-pattern-guards-with-bind-by-move.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-06-05
- RFC PR：[rust-lang/rfcs#107](https://github.com/rust-lang/rfcs/pull/107)
- Rust Issue：[rust-lang/rust#15287](https://github.com/rust-lang/rust/issues/15287)

## 摘要

Rust 目前禁止在含有以移動方式繫結變數的 match 分支上使用模式守衛。允許這樣做將提升模式守衛的適用性。

## 動機

目前，如果你嘗試在含有以移動方式繫結變數的 match 分支上使用守衛，例如：

```rust
struct A { a: Box<int> }

fn foo(n: int) {
    let x = A { a: box n };
    let y = match x {
        A { a: v } if *v == 42 => v,
        _ => box 0
    };
}
```

你會得到一個錯誤：

```
test.rs:6:16: 6:17 error: cannot bind by-move into a pattern guard
test.rs:6         A { a: v } if *v == 42 => v,
                         ^
```

在守衛僅透過參考存取移動值或從衍生路徑複製的情況下，應該允許這樣做。

這樣可以讓程式碼更簡潔，減少模式配對的重複，並在執行期間將複製次數降到最低。@kmcallister 在開發 Servo 的新 HTML 5 解析器時遇到了缺少此功能的問題。

## 詳細設計

此變更要求守衛中所有以移動方式繫結的模式變數，被視為指向被配對值在移動之前的路徑，而非移動後的值本身。任何將配對值移動到繫結變數的操作，都會發生在守衛與分支表達式之間的控制流邊緣上。對以參考方式繫結的模式變數的處理不會有任何變更。

該分支在借用方面會被視為其自身的巢狀作用域，使得模式繫結的變數可以在守衛中自由地被借用和解參考，但這些借用不會在分支表達式的作用域中。由於守衛支配著表達式以及將值移動到模式繫結變數的操作，在守衛中移動 match 的主表達式或任何模式繫結變數都會觸發錯誤。

以下範例會被接受：

```rust
struct A { a: Box<int> }

impl A {
    fn get(&self) -> int { *self.a }
}

fn foo(n: int) {
    let x = A { a: box n };
    let y = match x {
        A { a: v } if *v == 42 => v,
        _ => box 0
    };
}

fn bar(n: int) {
    let x = A { a: box n };
    let y = match x {
        A { a: v } if x.get() == 42 => v,
        _ => box 0
    };
}

fn baz(n: int) {
    let x = A { a: box n };
    let y = match x {
        A { a: v } if *v.clone() == 42 => v,
        _ => box 0
    };
}
```

此範例會被拒絕，因為 `v` 被雙重移動：

```rust
struct A { a: Box<int> }

fn foo(n: int) {
    let x = A { a: box n };
    let y = match x {
        A { a: v } if { drop(v); true } => v,
        _ => box 0
    };
}
```

此範例也會被拒絕，即使第一個分支的表達式中沒有使用以移動方式繫結的變數，因為移動到繫結變數會導致同一個值被移動第二次：

```rust
enum VecWrapper { A(Vec<int>) }

fn foo(x: VecWrapper) -> uint {
    match x {
        A(v) if { drop(v); false } => 1,
        A(v) => v.len()
    }
}
```

繫結值的可變性存在一些問題，但即使沒有本 RFC 提議的變更也是如此，例如 [Rust issue #14684](https://github.com/mozilla/rust/issues/14684)。解決該問題的一般方法也應適用於本提議的變更。

此功能將在 `feature(bind_by_move_pattern_guards)` 特性閘門後實作，直到我們累積足夠的使用經驗後再移除特性閘門。

## 缺點

目前的錯誤訊息能更清楚地指出使用者做錯了什麼，但如果進行此變更，對此功能無效使用的錯誤訊息（即使是意外的）會指示使用了已移動的值，這可能更令人困惑。

這在 `rustc` 中的實作可能有一定難度。

## 替代方案

據我所知，缺少此功能的唯一解決方法是手動展開守衛的控制流（這很快會變得混亂），或使用不必要的複製。

## 未解決的問題

這與 [#99](https://github.com/rust-lang/rfcs/pull/99) 中提議的任意模式守衛有非平凡的交互。
