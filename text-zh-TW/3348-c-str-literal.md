> 本文為 [RFC 3348](https://rust-lang.github.io/rfcs/3348-c-str-literal.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `c_str_literal`
- Start Date: 2022-11-15
- RFC PR: [rust-lang/rfcs#3348](https://github.com/rust-lang/rfcs/pull/3348)
- Rust Issue: [rust-lang/rust#105723](https://github.com/rust-lang/rust/issues/105723)

## 摘要
[summary]: #summary

`c"…"` 字串字面值。

## 動機
[motivation]: #motivation

從 [GitHub 上 `cstr!()` 的使用量](https://cs.github.com/?scopeName=All+repos&scope=&q=cstr%21+lang%3Arust)（約 3.2k 個檔案有匹配結果）來看，C 字串字面值是一個廣泛使用的功能。將 `cstr!()` 以 `macro_rules` 或 `proc_macro` 實作需要非常複雜的程式碼才能完全正確（例如拒絕嵌入的 nul 位元組），而且仍然不夠靈活（例如在接受的跳脫碼方面）。

在 Rust 2021 中，我們為（字串）字面值保留了前綴，所以讓我們善加利用。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

`c"abc"` 是一個 [`&CStr`](https://doc.rust-lang.org/stable/core/ffi/struct.CStr.html)。一個 nul 位元組（`b'\0'`）會在記憶體中附加到其末尾，結果是一個 `&CStr`。

所有 `""` 和 `b""` 字面值接受的跳脫碼和字元都被接受，但不包括 nul 位元組。因此，UTF-8 和非 UTF-8 資料可以在 C 字串中共存。例如 `c"hello\x80我叫\u{1F980}"`。

原始字串字面值的變體以 `cr` 為前綴。例如 `cr"\"` 和 `cr##"Hello "world"!"##`。（就像 `r""` 和 `br""`。）

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

兩種新的[字串字面值型別](https://doc.rust-lang.org/reference/tokens.html#characters-and-strings)：`c"…"` 和 `cr#"…"#`。

接受的跳脫碼：[引號](https://doc.rust-lang.org/reference/tokens.html#quote-escapes)、[Unicode](https://doc.rust-lang.org/reference/tokens.html#unicode-escapes) 和[位元組](https://doc.rust-lang.org/reference/tokens.html#byte-escapes)。

Nul 位元組不被允許，無論是作為跳脫碼還是原始字元（例如 `"\0"`、`"\x00"`、`"\u{0}"` 或 `"␀"`）。

Unicode 字元被接受並以 UTF-8 編碼。也就是說，`c"🦀"`、`c"\u{1F980}"` 和 `c"\xf0\x9f\xa6\x80"` 都被接受且等價。

運算式的型別為 [`&core::ffi::CStr`](https://doc.rust-lang.org/stable/core/ffi/struct.CStr.html)。因此，`CStr` 型別必須成為語言項目（lang item）。（不使用 `c""` 字串字面值的 `no_core` 程式不需要定義此語言項目。）

與字串相關巨集的互動：

- [`concat` 巨集](https://doc.rust-lang.org/stable/std/macro.concat.html)將**不**接受這些字面值，就像它不接受位元組字串字面值一樣。
- [`format_args` 巨集](https://doc.rust-lang.org/stable/std/macro.format_args.html)將**不**接受此類字面值作為格式字串，就像它不接受位元組字串字面值一樣。

（這在未來可能會改變。例如 `format_args!(c"…")` 會很棒，但那需要將巨集和 `fmt::Arguments` 泛化以支援其他種類的字串。（理想情況下也適用於 `b"…"`。））

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

* 不用 `c""` 字面值，而只用 `cstr!()` 巨集。（可能作為標準函式庫的一部分。）

  這需要[複雜的機制](https://github.com/rust-lang/rust/pull/101607/files)才能正確實作。

  使用 `concat!($s, "\0")` 的簡單實作有幾個問題，包括非字串輸入和嵌入的 nul 位元組。（不穩定的 `concat_bytes!()` 解決了部分問題。）

  熱門的 [`cstr` crate](https://crates.io/crates/cstr) 是一個 proc macro，用於繞過 `macro_rules` 實作的限制，但那也有很多缺點。

  即使我們有正確的語言功能來進行簡單的正確實作，也有許多程式碼庫以 C 字串作為主要字串形式，使得 `cstr!("..")` 語法相當繁瑣。

- 不用 `c""` 字面值，而是讓 `""` 通過魔法隱式地變成 `&CStr`。

  我們已經允許整數字面值（例如 `123`）成為多種型別之一，所以或許我們也可以對字串字面值做同樣的事。

  （它可以是一組內建的固定型別（例如只有 `str`、`[u8]` 和 `CStr`），或者它可以是通過類似 `const trait FromStringLiteral` 的東西來擴展的。不確定那會如何精確運作，但聽起來很酷。）

* 只允許有效的 UTF-8 和以 Unicode 為導向的跳脫碼（如 `"…"` 中，例如 `螃蟹` 或 `\u{1F980}` 但不包括 `\xff`）。

  對於一般字串字面值，我們有這個限制是因為 `&str` 必須是有效的 UTF-8。然而，C 字面值（以及我們的 `&CStr` 型別的物件）不一定是有效的 UTF-8。

* 只允許 ASCII 字元和以位元組為導向的跳脫碼（如 `b"…"` 中，例如 `\xff` 但不包括 `螃蟹` 或 `\u{1F980}`）。

  雖然 C 字面值（以及 `&CStr`）不一定是有效的 UTF-8，但它們通常確實包含 UTF-8 資料。拒絕在其中放入 UTF-8 會使該功能不夠有用，並且會不必要地使主要使用 C 字串的程式更難使用 Unicode。

* 分別使用 `c"…"` 和 `bc"…"` 字串字面值前綴來區分 UTF-8 和非 UTF-8。

  兩者都是相同的型別（`&CStr`）。除非我們添加一個特殊的「始終有效 UTF-8 的 C 字串」型別，否則將它們分開用處不大。

* 使用 `z` 代替 `c`（`z"…"`），代表「零終止」而非「C 字串」。

  我們已經有一個叫做 `CStr` 的型別，所以 `c` 看起來是一致的。

- 同時添加 `c'…'` 作為 [`c_char`](https://doc.rust-lang.org/stable/core/ffi/type.c_char.html) 字面值。

  它與 `b'…'` 相同，只是型別是 `c_char` 而非 `u8`。

  這很容易導致不可移植的程式碼，因為 `c_char` 在不同平台上是 `i8` 或 `u8`。（不是包裝型別，而是直接的型別別名。）例如 `fn f(_: i8) {} f(c'a');` 只會在某些平台上編譯通過。

  另一個替代方案是允許 `c'…'` 隱式地成為 `u8` 或 `i8`。（就像整數字面值可以隱式地成為多種型別之一。）

## 缺點
[drawbacks]: #drawbacks

- `CStr` 型別需要一些改進。`&CStr` 目前是一個寬指標（wide pointer），但它應該是一個細指標（thin pointer）。參見 https://doc.rust-lang.org/1.65.0/src/core/ffi/c_str.rs.html#87

  這不是阻礙因素，但我們可能希望在穩定化 `c"…"` 之前嘗試修復它。

## 先前技術
[prior-art]: #prior-art

- C 有 C 字串字面值（`"…"`）。:)
- Nim 有 `cstring"…"`。
- COBOL 有 `Z"…"`。
- 可能還有更多語言，但很難搜尋。:)

## 未解決問題
[unresolved-questions]: #unresolved-questions

- 是否同時添加 `c'…'` C 字元字面值？（`u8`、`i8`、`c_char` 或更靈活的型別？）

- 我們是否應該在穩定化之前讓 `&CStr` 成為細指標？（如果是，怎麼做？）

- （不穩定的）[`concat_bytes` 巨集](https://github.com/rust-lang/rust/issues/87555)是否應該接受 C 字串字面值？（如果是，它應該求值為 C 字串還是位元組字串？）

## 未來可能性
[future-possibilities]: #future-possibilities

（這些不一定都是好主意。）

- 使 `concat!()` 或 `concat_bytes!()` 能與 `c"…"` 配合使用。
- 使 `format_args!(c"…")`（以及 `format_args!(b"…")`）能運作。
- 改進 `&CStr` 型別，使其對 FFI 安全。
- 同樣在 `b""` 字面值中接受 Unicode 字元和跳脫碼：[RFC 3349](https://github.com/rust-lang/rfcs/pull/3349)。
- 更多前綴！`w""`、`os""`、`path""`、`utf16""`、`brokenutf16""`、`utf32""`、`wtf8""`、`ebcdic""`……
- 不再需要前綴！讓 `let a: &CStr = "…";` 通過魔法運作，消除對前綴的需求。（這可能在短期內不會發生，所以不應該阻礙現在的 `c"…"`。）
