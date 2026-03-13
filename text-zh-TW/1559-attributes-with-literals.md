> 本文為 [RFC 1559](https://rust-lang.github.io/rfcs/1559-attributes-with-literals.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: attributes_with_literals
- Start Date: 2016-03-28
- RFC PR: [rust-lang/rfcs#1559](https://github.com/rust-lang/rfcs/pull/1559)
- Rust Issue: [rust-lang/rust#34981](https://github.com/rust-lang/rust/issues/34981)

## 摘要
[summary]: #summary

本 RFC 提議透過將屬性 (attribute) 的語法定義如下，來允許在屬性中使用字面值 (literal)：

```ebnf
attr : '#' '!'? '[' meta_item ']' ;

meta_item : IDENT ( '=' LIT | '(' meta_item_inner? ')' )? ;

meta_item_inner : (meta_item | LIT) (',' meta_item_inner)? ;
```

注意 `LIT` 是有效的 Rust 字面值，`IDENT` 是有效的 Rust 識別字 (identifier)。下列屬性（以及其他）皆符合此語法：

```rust
#[attr]
#[attr(true)]
#[attr(ident)]
#[attr(ident, 100, true, "true", ident = 100, ident = "hello", ident(100))]
#[attr(100)]
#[attr(enabled = true)]
#[enabled(true)]
#[attr("hello")]
#[repr(C, align = 4)]
#[repr(C, align(4))]
```

## 動機
[motivation]: #motivation

目前，字面值只被允許作為屬性中鍵值對的值使用，而且只接受 _字串_ 字面值。這意味著字面值只能出現在 `#[attr(name = "value")]` 或 `#[attr = "value"]` 的形式中。

這迫使非字串字面值被笨拙地字串化。例如，雖然對齊值 (alignment) 顯然應該是整數，但下列寫法是不被允許的：`#[align(4)]`、`#[align = 4]`。我們只能使用類似 `#[align = "4"]` 的寫法。甚至 `#[align("4")]` 和 `#[name("name")]` 也不被允許，而必須改用鍵值對或識別字：`#[align(size = "4")]` 或 `#[name(name)]`。

簡言之，目前的設計迫使使用者在屬性中只能使用單一類型的值，因此有時候不得不使用 _錯誤的_ 類型。

### 更簡潔的屬性

實作本 RFC 可以簡化標準函式庫中的以下屬性：

* `#![recursion_limit = "64"]` **=>** `#![recursion_limit = 64]` 或 `#![recursion_limit(64)]`
* `#[cfg(all(unix, target_pointer_width = "32"))]` **=>** `#[cfg(all(unix, target_pointer_width = 32))]`

若 `align` 作為屬性被加入，以下都是其語法的有效選項：

* `#[repr(align(4))]`
* `#[repr(align = 4)]`
* `#[align = 4]`
* `#[align(4)]`

### 語法擴充

隨著語法擴充 (syntax extension) 日趨成熟並被廣泛使用，在各種位置使用字面值的能力變得越來越重要。

## 詳細設計
[design]: #detailed-design

說明一下，_字面值_ 包括：

  * **字串：** `"foo"`、`r##"foo"##`
  * **位元組字串：** `b"foo"`
  * **位元組字元：** `b'f'`
  * **字元：** `'a'`
  * **整數：** `1`、`1{i,u}{8,16,32,64,size}`
  * **浮點數：** `1.0`、`1.0f{32,64}`
  * **布林值：** `true`、`false`

它們的定義見於 [手冊][manual] 以及 [AST] 的實作中。

  [manual]: https://doc.rust-lang.org/reference.html#literals
  [AST]: http://manishearth.github.io/rust-internals-docs/syntax/ast/enum.LitKind.html

實作本 RFC 需要進行以下變更：

1.  `MetaItemKind` 結構體需要允許字面值作為頂層實體：

     ```rust
     pub enum MetaItemKind {
         Word(InternedString),
         List(InternedString, Vec<P<MetaItem>>),
         NameValue(InternedString, Lit),
         Literal(Lit),
     }
     ```

2.  `libsyntax`（`libsyntax/parse/attr.rs`）需要修改，以允許字面值作為鍵值對中的值，以及列表的頂層實體。

3.  Crate 元資料 (metadata) 的編碼/解碼需要對屬性中的字面值進行編碼和解碼。

## 缺點
[drawbacks]: #drawbacks

本 RFC 需要對 AST 進行修改，可能會破壞現有使用屬性的語法擴充。

## 替代方案
[alternatives]: #alternatives

### Token 樹

一種替代方案是允許屬性內部使用任意 token。也就是說，語法可以是：

```ebnf
attr : '#' '!'? '[' TOKEN+ ']' ;
```

其中 `TOKEN` 是任何有效的 Rust token。這種方法的缺點是屬性會失去所有結構感。這會導致屬性解析更加困難且冗長，雖然可以透過函式庫來改善。此外，這幾乎需要修改所有現有的屬性解析程式碼。

當然，其優點是允許任意語法，並且相當具有前瞻性。這也更符合 `macro!` 的風格。

### 只允許無後綴字面值

本 RFC 提議允許任何有效的 Rust 字面值出現在屬性中。作為替代，字面值的使用可以限制為只有無後綴 (unsuffixed) 的字面值。也就是說，只允許下列字面值：

  * **字串：** `"foo"`
  * **字元：** `'a'`
  * **整數：** `1`
  * **浮點數：** `1.0`
  * **布林值：** `true`、`false`

這在增加靈活性的同時，也讓屬性的外觀更加整潔。

### 只允許字面值作為鍵值對的值

相較於在頂層位置允許字面值（即 `#[attr(4)]`），只允許字面值作為鍵值對的值：`#[attr = 4]` 或 `#[attr(ident = 4)]`。這有一個好處，因為這是屬性最初的設計想法，AST 型別已經反映了這一點。因此，現有程式碼無需任何修改。當然，缺點是缺乏靈活性，`#[repr(C, align(4))]` 將不再有效。

### 不做任何改變

當然，現有的設計也可以保留。雖然最初的意圖似乎是允許某種形式的字面值。不幸的是，這個想法 [因為發布壓力而被捨棄][scrapped due to release pressure]，並從未被重新考慮。甚至 [參考手冊][the reference] 也暗示允許所有字面值作為鍵值對的值。

  [scrapped due to release pressure]: https://github.com/rust-lang/rust/issues/623
  [the reference]: https://doc.rust-lang.org/reference.html#attributes

## 未解決的問題
[unresolved]: #unresolved-questions

目前想不到任何未解決的問題。
