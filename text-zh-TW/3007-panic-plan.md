> 本文為 [RFC 3007](https://rust-lang.github.io/rfcs/3007-panic-plan.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2020-10-25
- RFC PR: [rust-lang/rfcs#3007](https://github.com/rust-lang/rfcs/pull/3007)
- Rust Issue: [#80162](https://github.com/rust-lang/rust/issues/80162)

## 摘要

本 RFC 提議在 Rust 2021 中使 `core::panic!` 與 `std::panic!` 保持一致且相同，
並提出一種在不破壞程式碼的前提下處理舊版本差異的方式。

## 問題

`core::panic!` 與 `std::panic!` 的行為大致相同，但在單一引數的情況下各自有不相容的怪異行為。

這導致了幾個不同的問題，若它們不對 `panic!(one_argument)` 做特殊處理，這些問題都將迎刃而解。

對於多引數的情況（例如 `panic!("error: {}", e)`），兩者的行為已完全一致。

### Panic

兩者在 `panic!("..")` 時都不像處理多引數那樣使用 `format_args!("..")`，而是直接使用字串字面值。

*💔 **問題 1：** `panic!("error: {}")` 可能是個錯誤，但卻可以正常編譯。*

*💔 **問題 2：** `panic!("Here's a brace: {{")` 輸出兩個大括號（`{{`），而非一個（`{`）。*

在 `std::panic!(x)` 的情況下，`x` 不必是字串字面值，可以是任意（`Any + Send`）型別。
這意味著 `std::panic!("{}")` 甚至 `std::panic!(&"hi")` 都可以在無錯誤或警告的情況下編譯，儘管這些很可能是錯誤用法。

*💔 **問題 3：** `panic!(123)`、`panic!(&"..")`、`panic!(b"..")` 等可能是錯誤用法，但在 `std` 下可以正常編譯。*

在 `core::panic!(x)` 的情況下，`x` 必須是 `&str`，但不必是字串字面值，也不必是 `'static`。
這意味著 `core::panic!("{}")` 與 `core::panic!(string.as_str())` 均可正常編譯。

*💔 **問題 4：** `let error = String::from("error"); panic!(&error);` 在 `no_std` 程式碼中可以正常運作，但切換回非 `no_std` 時就無法編譯了。*

*💔 **問題 5：** `panic!(CustomError::Error);` 在有 std 時可以運作，但切換至 `no_std` 時就無法編譯了。*

### Assert

`assert!(expr, args..)` 與 `assert_debug(expr, args..)` 會展開為 `panic!(args..)`，因此會有所有相同的問題。
此外，這些巨集還可能導致令人困惑的錯誤：

```rust
assert!(v.is_empty(), false); // runs panic!(false) if v is not empty  😕
```

*💔 **問題 6：** `assert!(expr, expr)` 原本應該是 `assert_eq!`，但卻可以正常編譯，且不會給出有用的 panic 訊息。*

由於 `core::panic!` 與 `std::panic!` 有所不同，`assert!` 及相關巨集展開為 `panic!(..)`，而非 `$crate::panic!(..)`，
這使得這些巨集在使用 `#![no_implicit_prelude]` 時無法正常運作，如 [#78333](https://github.com/rust-lang/rust/issues/78333) 所回報。
這也意味著 assert 的 panic 可能被本地定義的 `panic!` 巨集意外「劫持」。

*💔 **問題 7：** `assert!` 及相關巨集需要在 `core::panic!` 與 `std::panic!` 之間做選擇，無法使用 `$crate::panic!` 來確保適當的衛生性（hygiene）。*

### 隱式格式化引數

[RFC 2795] 新增了隱式格式化引數，如下所示：

```rust
let a = 4;
println!("a is {a}");
```

它修改了 `format_args!()` 以自動捕獲在格式化佔位符中命名的變數。

以目前 `panic!()` 的實作（無論是 core 還是 std），若沒有額外的顯式引數，這將無法運作：

```rust
let a = 4;

println!("{}", a); // prints `4`
panic!("{}", a); // panics with `4`

println!("{a}"); // prints `4`
panic!("{a}"); // panics with `{a}`  😕

println!("{a} {}", 4); // prints `4 4`
panic!("{a} {}", 4); // panics with `4 4`
```

*💔 **問題 8：** 在 [RFC 2795] 實作後，`panic!("error: {error}")` 將靜默地無法如預期般運作。*

### 程式碼膨脹

`core::panic!("hello {")` 產生的 `fmt::Arguments` 與 `format_args!("hello {{")` 相同，而非 `format_args!("{}", "hello {")` 以避免引入字串的 `Display` 程式碼，
因為後者可能相當龐大。

然而，`core::panic!(non_static_str)` 確實需要展開為 `format_args!("{}", non_static_str)`，因為 `fmt::Arguments` 對非格式化部分需要 `'static` 生命週期。
由於 `panic!` 的 `macro_rules` 巨集無法區分非 `'static` 與 `'static` 的值，
這個最佳化僅適用於 macro_rules 認為是 `$_:literal` 的內容，不包含 `concat!(..)` 或 `CONST_STR`。

*💔 **問題 9：** `const CONST_STR: &'static str = "hi"; core::panic!(CONST_STR)` 可以運作，
但會靜默地產生比 `core::panic!("hi")` 多得多的生成程式碼。
（而且還需要[特殊處理](https://github.com/rust-lang/rust/pull/78069)才能使 `const_panic` 正常運作。）*

## 如果能夠回到過去的解決方案

如果以下兩個條件成立，這些問題根本不會存在：
1\) `panic!()` 不對單一引數的情況做特殊處理，以及
2\) `std::panic!` 與 `core::panic!` 沒有差異：

```rust
// core
macro_rules! panic {
    () => (
        $crate::panic!("explicit panic")
    );
    ($($t:tt)*) => (
        $crate::panicking::panic_fmt($crate::format_args!($($t)+))
    );
}

// std
use core::panic;
```

問題 1、2、3、4、5、6 和 9 中的範例將根本無法編譯，而問題 7 和 8 也不會發生。

然而，這樣會破壞太多現有程式碼。

## 提議的解決方案

考量到不應破壞現有程式碼，我提議將這些破壞性變更限定於 2021 版本。

此外，我們新增一個 lint，在 Rust 2015/2018 中對這些問題發出*警告*，但不產生錯誤或改變行為。

具體而言：

- 僅對 Rust 2021，我們套用前一節所述的破壞性變更。
  因此，`core::panic!` 與 `std::panic!` 相同，且*總是*將引數傳入 `format_args!()`。

  任何需要特殊處理的最佳化都應在 `format_args!()` *之後*進行。
  （例如使用 [`fmt::Arguments::as_str()`](https://github.com/rust-lang/rust/pull/74056)，
  就像 `core::panic!("literal")` [已經做到](https://github.com/rust-lang/rust/pull/78119)的那樣。）

  這意味著 `std::panic!(x)` 不再能用於以任意（`Any + Send`）酬載（payload）進行 panic。

- 我們[新增 `std::panic::panic_any(x)`](https://github.com/rust-lang/rust/pull/74622)，
  仍允許有 std 的程式以任意（`Any + Send`）酬載進行 panic。

- 我們[為 Rust 2015/2018 新增一個 lint](https://github.com/rust-lang/rust/pull/78088)，對問題 1、2 和 8 發出警告，
  類似於 [Clippy 已有的功能](https://rust-lang.github.io/rust-clippy/master/index.html#panic_params)。

  請注意，這個 lint 不僅僅是警告與 Rust 2021 的不相容性，也是為了警告很可能是錯誤的 `panic!()` 用法。

  這個 lint 建議為 `panic!("hello: {}")` 新增引數，或插入 `"{}", ` 以字面使用：`panic!("{}", "hello: {}")`。
  （[截圖在此。](https://user-images.githubusercontent.com/783247/96643867-79eb1080-1328-11eb-8d4e-a5586837c70a.png)）
  第二個建議對程式碼大小可能是一種退化，但我相信這[可以單獨解決](https://github.com/rust-lang/rust/issues/78356)。

- 在 `panic_any` 穩定後，我們為 Rust 2015/2018 新增一個 lint（或擴展上述的 lint）以警告問題 3、4、5 和 9。
  它對非字串字面值的 `panic!(x)` 發出警告，並建議：
  使用 `panic_any(x)` 取代 `std::panic!(x)`，以及
  使用 `panic!("{}", x)` 取代 `core::panic!(x)`。

  它也會偵測問題 6（例如 `assert!(true, false)`），因為那會展開為這樣的 panic 呼叫，
  但在這種情況下會建議改用 `assert_eq!()`。

- 我們[修改 core 與 std 之間的 panic 膠合層](https://github.com/rust-lang/rust/pull/78119)，
  使用 `Arguments::as_str()` 確保 `std::panic!("literal")` 與 `core::panic!("literal")` 都
  產生 `&'static str` 酬載。這消除了 Rust 2015/2018 中兩個巨集之間的一個差異。

  此項已合併。

- 現在 `std::panic!("literal")` 與 `core::panic!("literal")` 行為完全相同，
  [我們修改 `todo!()`、`unimplemented!()`、`assert_eq!()` 等](https://github.com/rust-lang/rust/pull/78343)
  使用 `$crate::panic!()` 取代 `panic!()`。這解決了除 `assert!()` 之外所有巨集的問題 7。

- 我們修改 `assert!()` 在 Rust 2015/2018 的單引數情況下使用 `$crate::panic!()` 取代 `panic!()`，
  並在 Rust 2021 中的所有情況下使用。

  這解決了 Rust 2015/2018 中 `assert!(expr)` 常見情況的問題 7，以及 Rust 2021 中 `assert!` 所有情況的問題 7。

這些措施共同解決了所有問題，且不破壞任何現有程式碼。

## 缺點

- 這導致不同 Rust 版本之間存在細微差異。

- 這要求 `assert!` 與 `panic!` 根據所使用 crate 的 Rust 版本而有不同的行為。
  `panic!` 目前只是一個 `macro_rules` 巨集，原生並不支援這一點。

## 替代方案

- 我們也可以直接在所有版本中破壞 `assert!(expr, non_string_literal)` 的使用，而非進行最後一個步驟。
  這種用法的普遍程度可能遠低於 `panic!(non_string_literal)`。

[RFC 2795]: https://rust-lang.github.io/rfcs/2795-format-args-implicit-identifiers.html
