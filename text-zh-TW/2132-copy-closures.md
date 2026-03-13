> 本文為 [RFC 2132](https://rust-lang.github.io/rfcs/2132-copy-closures.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `copy_closures`
- Start Date: 2017-08-27
- RFC PR: [rust-lang/rfcs#2132](https://github.com/rust-lang/rfcs/pull/2132)
- Rust Issue: [rust-lang/rust#44490](https://github.com/rust-lang/rust/issues/44490)

## 摘要
[summary]: #summary

在可能的情況下，為閉包實作 `Clone` 和 `Copy`：

```rust
// Many closures can now be passed by-value to multiple functions:
fn call<F: FnOnce()>(f: F) { f() }
let hello = || println!("Hello, world!");
call(hello);
call(hello);

// Many `Iterator` combinators are now `Copy`/`Clone`:
let x = (1..100).map(|x| x * 5);
let _ = x.map(|x| x - 3); // moves `x` by `Copy`ing
let _ = x.chain(y); // moves `x` again
let _ = x.cycle(); // `.cycle()` is only possible when `Self: Clone`

// Closures which reference data mutably are not `Copy`/`Clone`:
let mut x = 0;
let incr_x = || x += 1;
call(incr_x);
call(incr_x); // ERROR: `incr_x` moved in the call above.

// `move` closures implement `Clone`/`Copy` if the values they capture
// implement `Clone`/`Copy`:
let mut x = 0;
let print_incr = move || { println!("{}", x); x += 1; };

fn call_three_times<F: FnMut()>(mut f: F) {
    for i in 0..3 {
        f();
    }
}

call_three_times(print_incr); // prints "0", "1", "2"
call_three_times(print_incr); // prints "0", "1", "2"
```

## 動機
[motivation]: #motivation

慣用的 Rust 程式碼中往往大量使用閉包。許多 API 提供了組合器函式（combinator functions），將閉包包裝起來以提供額外功能（例如 [`Iterator`] 和 [`Future`] 特徵中的方法）。

然而，閉包是獨特的、無法命名的型別，並未實作 `Copy` 或 `Clone`。這使得使用閉包不夠符合人體工學，也限制了它們的可用性。接受閉包、`Iterator` 或 `Future` 組合器，或其他以閉包為基礎型別的函式，若以值（by-value）的方式傳入，就無法被多次呼叫。

目前的一個變通方法是利用非捕獲閉包到 `fn` 指標的型別轉換（coercion），但這會引入不必要的動態分派，並且阻止閉包捕獲變數，即使是零大小的變數也不例外。

本 RFC 透過在可能的情況下為閉包實作 `Copy` 和 `Clone` 特徵來解決此問題。

[`Iterator`]: https://doc.rust-lang.org/std/iter/trait.Iterator.html
[`Future`]: https://docs.rs/futures/*/futures/future/trait.Future.html

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

若一個非 `move` 閉包不對捕獲的變數進行可變操作，則它同時具備 `Copy` 和 `Clone`：

```rust
let x = 5;
let print_x = || println!("{}", x); // `print_x` is `Copy + Clone`.

// No-op helper function which moves a value
fn move_it<T>(_: T) {}

// Because `print_x` is `Copy`, we can pass it by-value multiple times:
move_it(print_x);
move_it(print_x);
```

對捕獲的變數進行可變操作的非 `move` 閉包，既不是 `Copy` 也不是 `Clone`：

```rust
let mut x = 0;

// `incr` mutates `x` and isn't a `move` closure,
// so it's neither `Copy` nor `Clone`
let incr = || { x += 1; };

move_it(incr);
move_it(incr); // ERROR: `print_incr` moved in the call above
```

`move` 閉包只有在其捕獲的值具備 `Copy` 或 `Clone` 時，才分別具備 `Copy` 或 `Clone`：

```rust
let x = 5;

// `x` is `Copy + Clone`, so `print_x` is `Copy + Clone`:
let print_x = move || println!("{}", x);

let foo = String::from("foo");
// `foo` is `Clone` but not `Copy`, so `print_foo` is `Clone` but not `Copy`:
let print_foo = move || println!("{}", foo);

// Even closures which mutate variables are `Clone + Copy`
// if their captures are `Clone + Copy`:
let mut x = 0;

// `x` is `Clone + Copy`, so `print_incr` is `Clone + Copy`:
let print_incr = move || { println!("{}", x); x += 1; };
move_it(print_incr);
move_it(print_incr);
move_it(print_incr);
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

閉包在內部被表示為結構體，其中包含捕獲變數的值或參考（分別對應 `move` 或非 `move` 閉包）。一個閉包型別實作 `Clone` 或 `Copy` 的條件，是且僅當閉包內部表示中的所有值都實作了 `Clone` 或 `Copy`：

- 非可變操作的非 `move` 閉包只包含不可變參考（其為 `Copy + Clone`），因此這類閉包具備 `Copy + Clone`。

- 進行可變操作的非 `move` 閉包包含可變參考，而可變參考既不是 `Copy` 也不是 `Clone`，因此這類閉包也不具備 `Copy` 或 `Clone`。

- `move` 閉包包含從外層作用域移入（move）的值，因此這類閉包具備 `Clone` 或 `Copy` 的條件，是且僅當其所有捕獲的值都具備 `Clone` 或 `Copy`。

非 `Copy` 閉包的 `Clone` 內部實作將類似於 `derive` 所產生的基本實作，但值被 `Clone` 的順序將不予規範。

## 缺點
[drawbacks]: #drawbacks

此功能增加了語言的複雜性，因為它將迫使使用者思考哪些變數正在被捕獲，才能判斷閉包是否具備 `Copy` 或 `Clone`。

然而，這可以透過錯誤訊息來緩解，這些訊息可以指出具體是哪些被捕獲的變數阻止了閉包滿足 `Copy` 或 `Clone` 的約束（bounds）。

## 理由與替代方案
[alternatives]: #alternatives

可以考慮僅對更有限的閉包集合實作 `Clone` 或 `Copy`，例如只針對非 `move` 閉包，或只針對非可變操作的閉包。這樣做可以讓使用者更容易推斷哪些閉包實作了 `Copy` 或 `Clone`，但代價是功能性大幅降低。

## 未解決的問題
[unresolved]: #unresolved-questions

- 我們如何提供高品質、針對性的錯誤訊息，以說明為何某個閉包不具備 `Copy` 或 `Clone`？
