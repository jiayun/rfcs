> 本文為 [RFC 2151](https://rust-lang.github.io/rfcs/2151-raw-identifiers.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `raw_identifiers`
- Start Date: 2017-09-14
- RFC PR: [rust-lang/rfcs#2151](https://github.com/rust-lang/rfcs/pull/2151)
- Rust Issue: [rust-lang/rust#48589](https://github.com/rust-lang/rust/issues/48589)

## 摘要
[summary]: #summary

新增原始識別字格式 `r#ident`，使以未來語言版本（edition/version）撰寫的 crate 仍能使用與新關鍵字重疊的舊版 API。

## 動機
[motivation]: #motivation

版本（edition）RFC 中關於破壞性變更的主要範例之一，是新增關鍵字，其中 `catch` 是第一個候選。然而，由於此舉尋求跨版本的 crate 相容性，這可能導致以較新版本撰寫的 crate 無法使用較舊版本 crate 的 API 中的 `catch` 識別字。[@matklad 發現]有 28 個 crate 使用 `catch` 識別字，其中部分是公開的。

一種*永遠*作為識別字的原始語法，可以讓這些情況保持相容，因此在需要將 `catch` 作為識別字的地方，可以寫成 `r#catch`。

[@matklad 發現]: https://internals.rust-lang.org/t/pre-rfc-raw-identifiers/5502/40

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

雖然某些識別字被 Rust 語言保留為關鍵字，但仍然可以使用 `r#` 前綴將其寫成原始識別字，例如 `r#ident`。以這種方式撰寫時，它*永遠*會被視為等同於裸 `ident` 名稱的普通識別字，而不是關鍵字。

舉例來說，以下是 `match` 關鍵字的錯誤用法：

```rust
fn match(needle: &str, haystack: &str) -> bool {
    haystack.contains(needle)
}
```

```text
error: expected identifier, found keyword `match`
 --> src/lib.rs:1:4
  |
1 | fn match(needle: &str, haystack: &str) -> bool {
  |    ^^^^^
```

可以改寫成 `fn r#match(needle: &str, haystack: &str)`，使用 `r#match` 原始識別字，編譯器將接受此寫法為真正的 `match` 函式。

一般來說，在定義項目（item）時，應該直接避免使用關鍵字並選擇不同的名稱。原始識別字每次被提及時都需要 `r#` 前綴，這對開發者和使用者來說都相當繁瑣。通常替代方案更為可取，例如：`crate` -> `krate`、`const` -> `constant` 等。

然而，新的 Rust 版本可能會擴充保留關鍵字清單，使原本合法的識別字被以不同方式解讀。由於不同版本的 crate 之間維持相容性，這可能意味著以新版本撰寫的程式碼，可能無法命名另一個 crate 的 API 中的某個識別字。使用原始識別字，仍然可以命名並使用它。

```rust
//! baseball.rs in edition 2015
pub struct Ball;
pub struct Player;
impl Player {
    pub fn throw(&mut self) -> Result<Ball> { ... }
    pub fn catch(&mut self, ball: Ball) -> Result<()> { ... }
}
```

```rust
//! main.rs in edition 2018 -- `catch` is now a keyword!
use baseball::*;
fn main() {
    let mut player = Player;
    let ball = player.throw()?;
    player.r#catch(ball)?;
}
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

識別字的語法允許可選的 `r#` 前綴作為原始識別字，其餘部分遵循一般識別字規則。原始識別字無論在何種情境下，都始終被解讀為普通識別字，而非關鍵字。它們也被視為與非原始識別字完全等價——例如，以下寫法是完全合法的：

```rust
let foo = 123;
let bar = r#foo * 2;
```

## 缺點
[drawbacks]: #drawbacks

- 新語法總是讓人感到陌生、嘈雜等。
- 對於第一次接觸此語法的使用者而言，「原始（raw）」的直覺可能不夠直觀。

## 理由與替代方案
[alternatives]: #alternatives

如果我們沒有任何方式來參照在舊版本中合法、但後來成為關鍵字的識別字，那麼這可能會損害不同版本 crate 之間的互通性。`r#ident` 語法能夠實現互通性，並希望能喚起某種「原始」的直覺，類似於原始字串（raw string）。

`br#ident` 語法也是可行的，但我認為相較於 `r#ident` 並無優勢。識別字不需要像 `str` 和 `[u8]` 那樣的區分。

一個較小的替代可能性是同時以結尾符號終止，如 `r#ident#`，這可以允許非識別字字元成為原始識別字的一部分。這可以借鑒原始字串的做法，允許重複來處理內部的 `#`，例如 `r##my #1 ident##`。不過這不允許以 `#` 或 `"` 開頭。

另一種可能性是使用反引號來建立類字串的 `` `ident` `` 語法，如 [Kotlin]、[Scala] 和 [Swift] 所採用的方式。若允許非識別字字元，可以採用 `\u` 等跳脫字元，並具有原始字串識別字 `` r`slash\ident` `` 甚至 `` r#`tick`ident`# ``。然而，反引號識別字在 Markdown 中撰寫起來相當惱人（例如 ``` `` `ident` `` ```）。

反斜線可以表示對識別字的跳脫，如 `\ident`，也許以 `\ident\`、`\{ident}` 等形式包覆。然而，中綴 RFC #1579 目前似乎已傾向採用 `\op` 語法。

已經以合法 token 開頭的替代方案，例如 [C#] 的 `@ident`、[Dart] 的 `#ident`，或替代前綴如 `identifier#catch`，都會破壞 Macros 1.0，正如 [@kennytm 所示範]：

```
macro_rules! x {
    (@ $a:ident) => {};
    (# $a:ident) => {};
    ($a:ident # $b:ident) => {};
    ($a:ident) => { should error };
}
x!(@catch);
x!(#catch);
x!(identifier#catch);
x!(keyword#catch);
```

C# 允許在識別字中直接使用 Unicode 跳脫字元，這也將它們與關鍵字區分開來，因此 `@catch` 和 `cl\u0061ss` 都是合法的 `class` 識別字。Java 也允許 Unicode 跳脫字元，但它們無法避免關鍵字衝突。

對於某些新關鍵字，可能存在情境性的緩解措施。以 `catch` 為例，它無法成為完全情境性的關鍵字，因為 `catch { ... }` 可能是一個結構體字面值（struct literal）。這種情境可以透過路徑來解決，例如使用 `old_edition::catch { ... }` 來使用識別字。在語意上不可能是 `catch` 運算式的情境，直接將其視為識別字即可，例如 `foo.catch()`。然而，這對於所有未來的關鍵字來說可能並不可行。

也可能存在另一個方向的原始關鍵字需求，例如讓舊版本仍能以某種方式使用新的 `catch` 功能。我認為這個特定情況已由 `do catch { ... }` 足夠良好地處理，如果我們選擇以這種方式穩定化的話。也許 `br#keyword` 可以用於此目的，但這可能不是一個直觀的對應關係。

[C#]: https://msdn.microsoft.com/en-us/library/aa664670(v=vs.71).aspx
[Dart]: https://www.dartlang.org/guides/language/language-tour#symbols
[Kotlin]: https://kotlinlang.org/docs/reference/grammar.html
[Scala]: https://www.scala-lang.org/files/archive/spec/2.13/01-lexical-syntax.html#identifiers
[Swift]: https://developer.apple.com/library/content/documentation/Swift/Conceptual/Swift_Programming_Language/LexicalStructure.html
[@kennytm 所示範]: https://internals.rust-lang.org/t/pre-rfc-raw-identifiers/5502/28

## 未解決的問題
[unresolved]: #unresolved-questions

- 巨集（macro）對這類識別字 token 是否需要特別處理？
- 診斷訊息在列印與關鍵字重疊的識別字時，是否應使用 `r#` 語法？
- rustdoc 是否需要使用 `r#` 語法？例如為 `pub use old_edition::*` 產生文件時。
