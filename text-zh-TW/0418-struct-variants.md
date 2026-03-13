> 本文為 [RFC 0418](https://rust-lang.github.io/rfcs/0418-struct-variants.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-10-25
- RFC PR: [rust-lang/rfcs#418](https://github.com/rust-lang/rfcs/pull/418)
- Rust Issue: [rust-lang/rust#18641](https://github.com/rust-lang/rust/issues/18641)

## 摘要

就如同結構體一樣，列舉的變體 (variant) 可以有三種形式——類單元 (unit-like)、類元組 (tuple-like) 或類結構體 (struct-like)：

```rust
enum Foo {
    Foo,
    Bar(int, String),
    Baz { a: int, b: String }
}
```

最後一種形式目前受到功能閘控 (feature gate) 限制。本 RFC 提議在 1.0 版本之前移除該閘控。

## 動機

擁有多個欄位的元組變體可能難以使用，特別是當欄位的型別無法清楚表達各自用途時。在編譯器程式碼中，常見到使用行內註解來幫助識別列舉的各個變體，例如來自 `rustc::middle::def` 的這段程式碼：

```rust
pub enum Def {
    // ...
    DefVariant(ast::DefId /* enum */, ast::DefId /* variant */, bool /* is_structure */),
    DefTy(ast::DefId, bool /* is_enum */),
    // ...
}
```

如果將這些改為結構體變體，這些臨時性的文件說明就會移進欄位名稱本身。這些名稱在 rustdoc 中是可見的，因此開發者不需要深入閱讀原始碼就能了解其含義。此外，結構體變體的欄位也可以附上文件說明。

```rust
pub enum Def {
    // ...
    DefVariant {
        enum_did: ast::DefId,
        variant_did: ast::DefId,
        /// Identifies the variant as tuple-like or struct-like
        is_structure: bool,
    },
    DefTy {
        did: ast::DefId,
        is_enum: bool,
    },
    // ...
}
```

隨著變體欄位數量的增加，使用結構體變體變得越來越關鍵。舉例來說，請看這段來自 `rust-postgres` 的程式碼：

```rust
enum FrontendMessage<'a> {
    // ...
    Bind {
        pub portal: &'a str,
        pub statement: &'a str,
        pub formats: &'a [i16],
        pub values: &'a [Option<Vec<u8>>],
        pub result_formats: &'a [i16]
    },
    // ...
}
```

如果將 `Bind` 轉換為元組變體：

```rust
enum FrontendMessage<'a> {
    // ...
    Bind(&'a str, &'a str, &'a [i16], &'a [Option<Vec<u8>>], &'a [i16]),
    // ...
}
```

我們不只會遭遇上述的文件問題，還有人因工程問題。若程式碼只關心 `values` 和 `formats` 欄位，使用結構體變體會更方便：

```rust
match msg {
    // you can reorder too!
    Bind { values, formats, .. } => ...
    // ...
}
```

相較於：

```rust
match msg {
    Bind(_, _, formats, values, _) => ...
    // ...
}
```

最初設置這個功能閘控，是因為編譯器對結構體變體的支援存在許多嚴重的錯誤。但現今情況已不同。問題追蹤器中似乎沒有任何與結構體變體相關的開放正確性問題，而許多函式庫（包括 rustc 本身）也已經長期使用它們而未遇到問題。

## 詳細設計

將 `struct_variant` 功能的 `Status` 從 `Active` 改為 `Accepted`。

結構體變體的欄位使用與一般結構體欄位相同的可見性規則——除非標記為 `pub`，否則預設為私有。這與元組變體不一致，元組變體的欄位繼承外部的可見性。結構體變體的欄位將改為繼承可見性，且不再允許使用 `pub`。

## 缺點

為某項功能新增正式支援會增加 rustc 的維護負擔。

## 替代方案

如果結構體變體在 1.0 版本仍受功能閘控限制，那些希望確保未來相容性的函式庫將被迫避免使用結構體變體，因為語言中受功能閘控的部分沒有向後相容性的保證。

## 未解決的問題

無。
