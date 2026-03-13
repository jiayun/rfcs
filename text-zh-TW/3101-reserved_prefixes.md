> 本文為 [RFC 3101](https://rust-lang.github.io/rfcs/3101-reserved_prefixes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: reserved_prefixes
- Start Date: 2021-03-31
- RFC PR: [rust-lang/rfcs#3101](https://github.com/rust-lang/rfcs/pull/3101)
- Rust Issue: [rust-lang/rust#84978](https://github.com/rust-lang/rust/issues/84978)

## 摘要
[summary]: #summary

從 2021 edition 開始，保留 `ident#foo`、`ident"foo"`、`ident'f'` 以及 `ident#123` 等語法，以便為未來的語言變更提供前瞻性保護。

## 動機
[motivation]: #motivation

在 [RFC 2151](https://rust-lang.github.io/rfcs/2151-raw-identifiers.html) 中，語言語法被擴展為允許識別字可選擇性地加上 `r#` 前綴，以便在引入新關鍵字時簡化程式碼遷移。相對地，[RFC 3098](https://github.com/rust-lang/rfcs/pull/3098)（撰寫本文時仍在討論中）提議允許關鍵字加上 `k#` 前綴，作為一種引入新關鍵字而無需任何遷移工作或 edition 層級協調的低衝突方式。

在幾乎所有情況下，這些都是無摩擦的新增；在基本 Rust 語法中，沒有任何地方會與 `foo#bar` 形式的產生式發生衝突。然而，關於巨集（macro）有一個小的問題。請考慮以下程式碼：
```rust
macro_rules! demo {
    ( $a:tt ) => { println!("one token") };
    ( $a:tt $b:tt $c:tt ) => { println!("three tokens") };
}

demo!(a#foo);
demo!(r#foo);
demo!(k#foo);
```

在 Rust 1.30 和原始識別字（RFC 2151）穩定化之前，上述程式碼會產生以下編譯器錯誤：
```
error: found invalid character; only `#` is allowed in raw string delimitation: f
 --> tokens.rs:8:7
  |
8 | demo!(r#foo);
  |       ^^
```

原始識別字的 `r#` 前綴最初被選中，是因為它利用了解析器的一個特性，該特性會因為解析器認為正在處理原始字串字面值（raw string literal）而阻止任何包含 `r#foo` 的程式碼編譯。

在 Rust 1.30 之後，它會印出以下結果：
```
three tokens
one token
three tokens
```

如果 RFC 3098 被接受，它將印出以下結果：
```
three tokens
one token
one token
```

這將是一個破壞性變更，這也是為什麼 RFC 3098 目前計劃透過 edition 來實作。然而，如果語言僅保證此類空間在語法上可用，則該 RFC 的時間敏感性便可消除。因此，本 RFC 提議保留此類語法空間，但不附加任何語義意義，以容納「原始關鍵字」提案或任何其他可能受益的未來語言變更。

保留「語法空間」作為向後相容性輔助手段的概念，在其他語言中也有先例。[C 語言保留了大量識別字空間](https://www.gnu.org/software/libc/manual/html_node/Reserved-Names.html)供自身使用，最值得注意的是以 `_` 或 `__` 開頭的識別字。同樣地，Python 保留所有形式為 `__foo__` 的識別字供語言特殊使用。

與 Python 或 C 相比，透過 `#` 而非 `_` 來保留語法對普通使用者的限制要小得多，因為 `#` 在 Rust 識別字中不是有效字元。此變更唯一可觀察到的情境是在巨集內：`foo!(bar#qux)` 現在將無法進行詞法分析（lex，又稱 tokenize）。因此，上述程式碼在升級至 2021 edition 時將產生以下編譯錯誤（措辭待定）：
```
error: unknown prefix on identifier: a#
 --> tokens.rs:7:7
  |
7 | demo!(a#foo);
  |       ^^ help: try using whitespace here: `a # foo`
  |
  = note: prefixed identifiers are reserved for future use
```

請注意，此語法保留對空白字元敏感：在 `#` 兩側的任何空白字元都可以使此程式碼正常編譯。這為任何受此變更影響的人提供了簡單的遷移路徑；他們只需將巨集呼叫從 `foo!(bar#qux)` 改為 `foo!(bar # qux)`、`foo!(bar# qux)` 或 `foo!(bar #qux)` 中的任意一種。可以透過 rustfix 自動化這種機械式遷移。

本 RFC 並非試圖猜測哪些前綴可能有用而加以保留，而是保留*所有*直接位於 `#` 之前的[識別字](https://doc.rust-lang.org/reference/identifiers.html)。這具有以下優點：

1. 它增加了未來語言變更可能希望使用此空間的餘地（例如，一個假想的 edition 專用關鍵字機制可能寫成 `edition2015#use`）。
2. 它與現有的[字面值後綴](https://doc.rust-lang.org/reference/tokens.html#suffixes)概念具有對稱性。
3. 它避免了用特定概念使語法和解析器複雜化。

最後，本 RFC 還提議對字串字面值（`ident"foo"`）、字元字面值（`ident'f'`）和數值字面值（`ident#123`）保留相同的語法。同樣地，此保留對終端使用者幾乎是不可觀察的，只會在使用如下巨集的程式碼中顯現：

```rust
macro_rules! demo {
    ( $a:tt ) => { println!("one token") };
    ( $a:tt $b:tt ) => { println!("two tokens") };
    ( $a:tt $b:tt $c:tt $d:tt ) => { println!("four tokens") };
}

demo!(br"foo");
demo!(bar"foo");
demo!(bar#"foo"#);
```

在 2021 edition 之前，這會產生：
```
one token
two tokens
four tokens
```

在 2021 edition 之後，這些將成為編譯器錯誤。同樣地，可以（自動）插入空白字元來緩解任何破壞性問題。

此處的動機，除了與前綴識別字和[字面值後綴](https://doc.rust-lang.org/reference/tokens.html#suffixes)的對稱性之外，還在於保留新字面值前綴的設計空間，類似於現有的 `b"` 和 `r"` 前綴。一些假想的例子（不一定是計劃中的功能或語法）：格式字串字面值 `f"`、`String` 字面值 `s"`、`CString` 字面值 `c"`、`OsString` 字面值 `o"`、UTF-16 字面值 `w"`、使用者可多載的字串字面值 `x"` 等。

關於此保留有一個細節需要注意：由於原始字串字面值和普通字串字面值的詞法分析方式不同，任何以 `r` 結尾的前綴將按原始字串字面值的方式進行詞法分析，而任何不以 `r` 結尾的前綴將按非原始字串字面值的方式進行詞法分析。這被認為是可接受的，因為假設字面值上的新前綴本質上將是「組合式」的，與今日 `b` 和 `r` 在字串字面值上的組合方式相同，因此，在需要原始字串語義時，與 `r` 組合任何此類前綴將是自然且有意的。然而，任何假想的*非*組合式前綴都需要謹慎選擇，以實現其期望的詞法分析結果。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

在透過巨集設計以 token tree 作為輸入的 DSL 時，請注意某些在 Rust 中沒有意義的語法產生式仍然被語法所禁止，因為它們代表了未來語言發展的「保留空間」。特別是，任何形如 `<識別字>#<識別字>`、`<識別字>"<字串內容>"`、`<識別字>'<字元內容>'` 以及 `<識別字>#<數值字面值>` 的內容，都保留供語言專用；這些被稱為*保留前綴*。

除非語言已為某前綴賦予特定含義（例如 `r#async`、`b"foo"`），否則 Rust 在遇到任何試圖使用此類前綴的程式碼時將無法完成詞法分析。請注意，這些前綴依賴於空白字元的缺失，因此巨集呼叫可以使用 `<識別字> # <識別字>`（注意空格）作為消耗 `#` 旁邊個別 token 的方式。

綜合以上，這意味著以下是有效的巨集呼叫：

* `foo!(r#async)`，
* `foo!(b'x')`
* `foo!(bar # qux)`，
* `foo!(bar #123)`
* `foo!(bar# "qux")`

……但以下是無效的巨集呼叫：

* `foo!(bar#async)`
* `foo!(bar#123)`
* `foo!(bar"qux")`

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

引入新的詞法分析規則：

> RESERVED_IDENTIFIER : IDENTIFIER_OR_KEYWORD<sub>Except `r`</sub> `#` IDENTIFIER_OR_KEYWORD
>
> RESERVED_BYTE_LITERAL : IDENTIFIER_OR_KEYWORD BYTE_LITERAL
>
> RESERVED_CHAR_LITERAL : IDENTIFIER_OR_KEYWORD<sub>Except `b`</sub> CHAR_LITERAL
>
> RESERVED_RAW_BYTE_STRING_LITERAL : IDENTIFIER_OR_KEYWORD RAW_BYTE_STRING_LITERAL
>
> RESERVED_BYTE_STRING_LITERAL : IDENTIFIER_OR_KEYWORD BYTE_STRING_LITERAL
>
> RESERVED_RAW_STRING_LITERAL : IDENTIFIER_OR_KEYWORD<sub>Except`b`</sub> RAW_STRING_LITERAL
>
> RESERVED_STRING_LITERAL : IDENTIFIER_OR_KEYWORD<sub>Except `b`, `r`, `br`</sub> STRING_LITERAL
>
> RESERVED_NUMERIC_LITERAL : IDENTIFIER_OR_KEYWORD `#` (INTEGER_LITERAL | FLOAT_LITERAL)

在 Rust 2021 edition 下編譯時（由當前 crate 的 edition 決定），上述任何情況都會產生詞法分析錯誤。

本文件中「識別字」的使用，主動指的是 Rust 在 2021 edition 中使用的「識別字」定義。在撰寫本文時，`non_ascii_idents` 功能尚未穩定化，但預計即將穩定。如果 `non_ascii_idents` 在 2021 edition 之前穩定化，則 2021 edition 中進行的語法保留將包括 `über#foo` 之類的內容。然而，如果 `non_ascii_idents` 在 2021 edition 之前*未*穩定化，則任何後續的 `non_ascii_idents` 穩定化都需要注意*不要*擴展本 RFC 中的保留範圍，而是將該任務推遲到下一個 edition。

可以實作一個 edition 遷移工具，用於在巨集呼叫中查找 `ident#ident`、`ident"string"` 等，並插入空白字元以強制正確的詞法分析。

以下是一些建議的錯誤訊息範本範例：
```
error: unknown prefix on identifier: bar#
 --> file.rs:x:y
  |
1 | bar#qux;
  | ^^^^
  |
```
```
error: unknown prefix on identifier: bar#
 --> file.rs:x:y
  |
1 | foo!(bar#qux);
  |      ^^^^ help: try using whitespace here: `bar # qux`
  |
  = note: prefixed identifiers are reserved for future use
```
```
error: unknown prefix on string literal: bar
 --> file.rs:x:y
  |
1 | foo!(bar"qux");
  |      ^^^ help: try using whitespace here: `bar "qux"`
  |
  = note: prefixed string literals are reserved for future use
```

## 缺點
[drawbacks]: #drawbacks

* 使巨集的詞法分析規則更加複雜。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

* 只保留前綴識別字，而不保留前綴字面值。前者有一個具體的 RFC 可以從中受益，但後者目前只是一種願景。
* 用 `[a-z]+` 或 `[a-z]` 來替代 `ident` 的保留範圍。然而，只保留 `[a-z]` 將迫使未來的語言擴展僅能使用簡短的單字母語法，即使對於可能不常見到需要如此縮寫語法的功能也是如此。在此空間中保留識別字為未來的語言設計提供了更多彈性，而不會影響 Rust 程式。
* 用 `[a-zA-Z_][a-zA-Z0-9_]*`（僅 ASCII 識別字的集合）來替代 `ident` 的保留範圍。這將涵蓋未來 Rust 語言設計擴展可能使用的空間。然而，保留空間的說明將需要提出一個獨立於識別字定義的不同概念。此外，只保留 ASCII 識別字似乎不太可能為未來的 Rust 程式帶來好處。
* 用允許任何識別字接續字元序列的前綴來替代 `ident` 的保留範圍。這將允許在前面加上數字，例如 `4#foo`。

## 未解決問題
[unresolved-questions]: #unresolved-questions

* 如何管理不接受任何 edition 資訊的 API `proc_macro::TokenStream::from_str`？（[在此提出](https://github.com/rust-lang/rfcs/pull/3101#issuecomment-832686934)）

## 先前技藝
[prior-art]: #prior-art

* [C：保留名稱](https://www.gnu.org/software/libc/manual/html_node/Reserved-Names.html)
* [Python：保留的識別字類別](https://docs.python.org/3/reference/lexical_analysis.html#reserved-classes-of-identifiers)
* [Ada：基數字面值](archive.adaic.com/standards/83lrm/html/lrm-02-04.html#2.4.2)
* [Emacs Calc：整數](https://www.gnu.org/software/emacs/manual/html_mono/calc.html#Integers)
