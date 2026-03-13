> 本文為 [RFC 3593](https://rust-lang.github.io/rfcs/3593-unprefixed-guarded-strings.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `unprefixed_guarded_strings`
- Start Date: 2024-03-24
- RFC PR: [rust-lang/rfcs#3593](https://github.com/rust-lang/rfcs/pull/3593)
- Tracking Issue: [rust-lang/rust#123735](https://github.com/rust-lang/rust/issues/123735)

## 摘要
[summary]: #summary

從 2024 版次開始，保留 `#"foo"#` 語法，以便為未來的語言變更預留空間。

## 動機
[motivation]: #motivation

[RFC 3101](https://github.com/rust-lang/rfcs/blob/master/text/3101-reserved_prefixes.md) 保留了許多語法，包括所有以識別符為前綴的字串，例如 `ident"foo"` 和 `ident##"foo"##`。儘管這些前綴不會與基本的 Rust 語法衝突，保留各種前綴仍可避免未來巨集遭到破壞。

保留所有識別符前綴涵蓋了大量未來可能的用途，但有一個邊緣情況未被納入：無前綴的「受保護」字串字面值。

```rust
// 基本字串字面值
"bar";
// 有前綴的字串字面值
r"foo";
// 有前綴的受保護字串字面值
r#"foo"#;
// 無前綴的受保護字串字面值
#"foo"#; // 尚未被保留
```

[RFC 3475](https://github.com/rust-lang/rfcs/pull/3475) 提議將此語法用於一種新型字串字面值，並在 Edition 2024 中保留該語法。然而，該 RFC 不太可能在 Edition 2024 之前合併，也可能被拒絕，從而將該語法留給完全不同的提案使用。為了能夠在未來使用此語法而無需等待下一個版次邊界，本 RFC 提議獨立保留 `#"foo"#` 語法。

與 RFC 3101 相同，我們必須跨版次邊界保留此語法，以避免破壞巨集。這項保留對終端使用者幾乎不可見，只會在使用如下巨集的程式碼中顯現：

```rust
macro_rules! demo {
    ( $a:tt ) => { println!("one token") };
    ( $a:tt $b:tt $c:tt ) => { println!("three tokens") };
}

demo!("foo");
demo!(r#"foo"#);
demo!(#"foo"#);
```

在 2024 版次之前，這會產生：
```
one token
one token
three tokens
```

在 2021 版次之後，`#"foo"#` 將成為編譯錯誤。

請注意，此語法保留對空白字元敏感：在中間的 `#` 兩側加入任意空白字元都可讓程式碼正常編譯。這為受到此變更影響的使用者提供了簡單的遷移路徑；他們只需將巨集呼叫從 `foo!(#"qux"#)` 改為 `foo!(# "qux" #)` 或 `foo!(# "qux"#)` 即可。此機械式遷移可透過 rustfix 自動化完成。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

在透過巨集設計 DSL（以 token tree 作為輸入）時，請注意某些在 Rust 中沒有意義的語法產生式仍被語法規則所禁止，因為它們代表著「為未來語言發展預留的空間」。除了在 Edition 2021 中保留的 `<identifier>#<identifier>`、`<identifier>"<string contents>"`、`<identifier>'<char contents>'` 和 `<identifier>#<numeric literal>` 形式之外，`#"<string contents>"`（可帶任意數量的前導 `#`）也保留供語言未來使用。

請注意，此語法依賴於空白字元的缺失，因此巨集呼叫可以使用 `# "<string contents>"`（注意其中的空格）來消費緊鄰 `#` 的字串字面值 token。

綜合以上，以下是合法的巨集呼叫：

* `foo!("qux")`
* `foo!("qux"#)`
* `foo!(r#"qux"#)`
* `foo!(# "qux")`

……但以下是非法的巨集呼叫：

* `foo!(#"qux")`
* `foo!(#"qux"#)`
* `foo!(####"qux"####)`

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

引入新的詞法分析規則：

> RESERVED_GUARDED_STRING_LITERAL : `#`<sup>+</sup> STRING_LITERAL

在使用 Rust 2024 版次編譯時（由當前 crate 的版次決定），任何符合上述規則的情況都會產生詞法分析錯誤。

可以實作版次遷移工具，在巨集呼叫中查找 `#"string"#` 等模式，並插入空白字元以強制正確的詞法分析。

以下是建議的錯誤訊息範本範例：
```
error: invalid string literal
 --> file.rs:x:y
  |
1 | foo!(#"qux"#);
  |      ^^^^^^^ help: try using whitespace here: `# "qux" #`
  |
  = note: unprefixed guarded string literals are reserved for future use
```

## 缺點
[drawbacks]: #drawbacks

* 使巨集詞法分析規則更加複雜。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

- 直接合併 [RFC 3475: Unified String Literals](https://github.com/rust-lang/rfcs/pull/3475)。該 RFC 是本 RFC 的嚴格超集。

## 先前技術
[prior-art]: #prior-art

* [RFC 3101: Reserved prefixes in the 2021 edition](https://github.com/rust-lang/rfcs/blob/master/text/3101-reserved_prefixes.md)
* [Swift: Extended String Delimiters](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/stringsandcharacters/#Extended-String-Delimiters)
