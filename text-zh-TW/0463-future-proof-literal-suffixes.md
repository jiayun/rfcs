> 本文為 [RFC 0463](https://rust-lang.github.io/rfcs/0463-future-proof-literal-suffixes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-09-28
- RFC PR: [#463](https://github.com/rust-lang/rfcs/pull/463)
- Rust Issue: [#19088](https://github.com/rust-lang/rust/issues/19088)

## 摘要

將緊接在字面量後面的識別符號納入字面量 token 中，以允許未來擴充。例如，`"foo"bar` 和 `1baz` 被視為完整（但語義上無效）的 token，而非兩個分開的 token `"foo"`、`bar` 與 `1`、`baz`。這允許在未來擴充字面量的處理方式，而不會冒著破壞（巨集）程式碼的風險。


## 動機

目前有幾種字面量（整數和浮點數）可以帶有固定的後綴集合，其他種類則不包含任何後綴。數字上的有效後綴為：


```text
u, u8, u16, u32, u64
i, i8, i16, i32, i64
f32, f64
```

大多數不在此列表中的後綴都會被忽略並被視為完全獨立的 token（`128` 的前綴會產生錯誤：例如 `1u12` 會有「無效的整數後綴」錯誤），同樣地，其他字面量上的後綴也是獨立的 token。例如：

```rust
#![feature(macro_rules)]

// makes a tuple
macro_rules! foo( ($($a: expr)*) => { ($($a, )+) } )

fn main() {
    let bar = "suffix";
    let y = "suffix";

    let t: (uint, uint) = foo!(1u256);
    println!("{}", foo!("foo"bar));
    println!("{}", foo!('x'y));
}
/*
output:
(1, 256)
(foo, suffix)
(x, suffix)
*/
```

編譯器消耗了 `1u`，然後看到無效後綴 `256`，因此將其視為獨立的 token，字串和字元字面量也是如此。（這個問題只在巨集中可見，因為那是唯一能將兩個字面量/識別符號直接相鄰放置的地方。）

這種行為意味著在凍結語言/巨集之後，我們將無法擴充字面量的可能性，這會相當可惜。因為 [C++ 中的使用者自訂字面量][cpp] 據說非常好用，「位元資料」的提案希望使用如 `u1` 和 `u5` 這樣的型別（例如 [RFC PR 327][327]），還有像 [`f16`][f16]、[`f128`][f128] 和 `u128` 這樣的「邊緣」型別有其用途，但目前還不夠普遍，不值得現在就加入語言中。

[cpp]: http://en.cppreference.com/w/cpp/language/user_literal
[327]: https://github.com/rust-lang/rfcs/pull/327
[f16]: http://en.wikipedia.org/wiki/Half-precision_floating-point_format
[f128]: https://en.wikipedia.org/wiki/Quadruple-precision_floating-point_format

## 詳細設計

詞法分析器將採用文法 `literal: raw_literal identifier?`，其中 `raw_literal` 涵蓋不帶後綴的字串、字元和數字（例如 `"foo"`、`'a'`、`1`、`0x10`）。

此變更後「有效」字面量的範例（即會被作為單一 token 消耗的實體）：

```
"foo"bar "foo"_baz
'a'x 'a'_y

15u16 17i18 19f20 21.22f23
0b11u25 0x26i27 28.29e30f31

123foo 0.0bar
```

在後綴字母與字面量之間加入空格，會使其被解析為兩個獨立的 token，就像今天一樣。也就是說，`"foo"bar` 是一個 token，而 `"foo" bar` 是兩個 token。

上面的範例之後將會是錯誤，類似這樣：

```rust
    let t: (uint, uint) = foo!(1u256); // error: literal with unsupported size
    println!("{}", foo!("foo"bar)); // error: literal with unsupported suffix
    println!("{}", foo!('x'y)); // error: literal with unsupported suffix
```

上面示範了數字後綴可以特殊處理來偵測 `u<...>` 和 `i<...>`，以提供更有用的錯誤訊息。

（上面的巨集範例確定是錯誤的，因為它將帶有錯誤後綴的字面量當作 `expr` 來使用。如果只是將它們當作 token 來處理，也就是 `tt`，則有可能不必非法。例如，`stringify!(1u256)` 不必非法，因為 `1u256` 在執行時期/型別系統中從未出現。）

## 缺點

除了禁止將字面量緊接在模式前之外，沒有其他缺點，而且目前的行為可以輕易透過加入空格來恢復：`123u 456`。（如果一個巨集以此用於駭客式的通用字面量目的，下面的未解決問題有提及這一點。）

## 替代方案

不進行此變更，或考慮使用替代語法來處理相鄰的後綴，例如 `10'bar` 或 `10$bar`。

## 未解決問題

- 應該由解析器還是詞法分析器來拒絕無效後綴？這實際上是在問語法擴充是否可以接收原始字面量？也就是說，一個 `foo` 程序性語法擴充能夠接受並處理像 `foo!(1u2)` 這樣的字面量嗎？

- 這是否應該套用於所有運算式，例如 `(1 + 2)bar`？
