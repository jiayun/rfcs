> 本文為 [RFC 2128](https://rust-lang.github.io/rfcs/2128-use-nested-groups.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: use_nested_groups
- Start Date: 2017-08-25
- RFC PR: [rust-lang/rfcs#2128](https://github.com/rust-lang/rfcs/pull/2128)
- Rust Issue: [rust-lang/rust#44494](https://github.com/rust-lang/rust/issues/44494)

## Summary
[summary]: #summary

允許在引入宣告中使用巢狀的 `{}` 群組。
允許在引入宣告的 `{}` 群組中使用 `*`。

```rust
use syntax::{
    tokenstream::TokenTree, // >1 segments
    ext::base::{ExtCtxt, MacResult, DummyResult, MacEager}, // nested braces
    ext::build::AstBuilder,
    ext::quote::rt::Span,
};

use syntax::ast::{self, *}; // * in braces

use rustc::mir::{*, transform::{MirPass, MirSource}}; // both * and nested braces
```

## Motivation
[motivation]: #motivation

此提案的動機是提升人體工學（ergonomics）。
前綴路徑在引入宣告之間經常共享，尤其是當許多引入宣告從同一個 crate 中匯入名稱時。透過這種巢狀分組，可以更頻繁地合併共同的引入前綴，只需撰寫一次，而不必重複撰寫多次。

## Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

多個具有共同前綴的 `use` 項目可以合併成一個 `use` 項目，前綴只需撰寫一次，而所有後綴則列在花括號 `{}` 內。
所有種類的後綴都可以列在花括號內，包括萬用字元 `*` 以及帶有自己花括號的「子樹」。

```rust
// BEFORE
use syntax::tokenstream::TokenTree;
use syntax::ext::base::{ExtCtxt, MacResult, DummyResult, MacEager};
use syntax::ext::build::AstBuilder,
use syntax::ext::quote::rt::Span,

use syntax::ast;
use syntax::ast::*;

use rustc::mir::*;
use rustc::mir::transform::{MirPass, MirSource};

// AFTER
use syntax::{
    // paths with >1 segments are permitted inside braces
    tokenstream::TokenTree,
    // nested braces are permitted as well
    ext::base::{ExtCtxt, MacResult, DummyResult, MacEager},
    ext::build::AstBuilder,
    ext::quote::rt::Span,
};

// `*` can be listed in braces too
use syntax::ast::{self, *};

// both `*` and nested braces
use rustc::mir::{*, transform::{MirPass, MirSource}};

// the prefix can be empty
use {
    syntax::ast::*;
    rustc::mir::*;
};

// `pub` imports can use this syntax as well
pub use self::Visibility::{self, Public, Inherited};
```

帶有合併前綴的 `use` 項目，其行為與將所有前綴「展開」後的多個 `use` 項目完全相同。

## Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

語法：
```
IMPORT = ATTRS VISIBILITY `use` [`::`] IMPORT_TREE `;`

IMPORT_TREE = `*` |
              REL_MOD_PATH `::` `*` |
              `{` IMPORT_TREE_LIST `}` |
              REL_MOD_PATH `::` `{` IMPORT_TREE_LIST `}` |
              REL_MOD_PATH [`as` IDENT]

IMPORT_TREE_LIST = Ø | (IMPORT_TREE `,`)* IMPORT_TREE [`,`]

REL_MOD_PATH = (IDENT `::`)* IDENT
```

解析規則：
首先，除非引入樹已經以 `::`、`self` 或 `super` 開頭，否則會在引入樹前加上 `::`。
接著，解析過程如同將整個引入樹展開後進行，但 `{self}` / `{self as name}` 會被特殊處理，因為 `a::b::self` 是不合法的。

```rust
use a::{
    b::{self as s, c, d as e},
    f::*,
    g::h as i,
    *,
};

=>

use ::a::b as s;
use ::a::b::c;
use ::a::b::d as e;
use ::a::f::*;
use ::a::g::h as i;
use ::a::*;
```

各種邊界情形可透過脫糖（desugaring）自然地解析：
```rust
use an::{*, *}; // Use an owl!

=>

use an::*;
use an::*; // Legal, but reported as unused by `unused_imports` lint.
```

## Relationships with other proposal

此 RFC 是一項增量改進，大體上與其他引入相關的提案互相獨立，但可能對某些其他 RFC 產生影響。

部分 RFC 提出了用於當前 crate 中絕對路徑以及來自其他 crate 路徑的新語法。這些提案中的一些論點是基於使用統計——「來自其他 crate 的引入更為常見」或「來自當前 crate 的引入更為常見」。較常見的引入應獲得較不冗長的語法。

此 RFC 透過減少所有具有共同前綴的引入的冗長性，將這些統計數據從考量中移除。
例如，`A`、`B` 和 `C` 之間的冗長度差異很小，且不取決於引入的數量。
```rust
// A
use extern::{
    a::b::c,
    d::e::f,
    g::h::i,
};
// B
use crate::{
    a::b::c,
    d::e::f,
    g::h::i,
};
// C
use {
    a::b::c,
    d::e::f,
    g::h::i,
};
```

## Drawbacks
[drawbacks]: #drawbacks

此功能鼓勵（但不強制）將單一引入宣告格式化為多行：
```rust
use prefix::{
    MyName,
    x::YourName,
    y::Surname,
};
```
採用這種格式後，使用 `grep` 搜尋 `use.*MyName` 會變得較為困難。

## Rationale and Alternatives
[alternatives]: #alternatives

維持現狀（status quo）永遠是一個替代方案。

## Unresolved questions
[unresolved]: #unresolved-questions

目前尚無。
