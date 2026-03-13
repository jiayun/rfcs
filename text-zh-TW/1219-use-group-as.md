> 本文為 [RFC 1219](https://rust-lang.github.io/rfcs/1219-use-group-as.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: use_group_as
- Start Date: 2015-02-15
- RFC PR: [rust-lang/rfcs#1219](https://github.com/rust-lang/rfcs/pull/1219)
- Rust Issue: [rust-lang/rust#27578](https://github.com/rust-lang/rust/issues/27578)

## 摘要

允許在從模組匯入一組符號時對匯入項目進行重新命名。

```rust
use std::io::{
    Error as IoError,
    Result as IoResult,
    Read,
    Write
}
```

## 動機

目前的設計要求將上述範例寫成這樣：

```rust
use std::io::Error as IoError;
use std::io::Result as IoResult;
use std::io::{Read, Write};
```

在 3 行中重複 `use std::io::` 顯得相當多餘，而提案中的寫法感覺更合乎邏輯，也是在這種情境下自然會想嘗試的寫法，即便事先不確定它是否能運作。

## 詳細設計

目前 use 陳述式的語法大致如下：

```
  use_decl : "pub" ? "use" [ path "as" ident
                            | path_glob ] ;

  path_glob : ident [ "::" [ path_glob
                            | '*' ] ] ?
            | '{' path_item [ ',' path_item ] * '}' ;

  path_item : ident | "self" ;
```

本 RFC 提議將語法修改為：

```
  use_decl : "pub" ? "use" [ path [ "as" ident ] ?
                            | path_glob ] ;

  path_glob : ident [ "::" [ path_glob
                            | '*' ] ] ?
            | '{' path_item [ ',' path_item ] * '}' ;

  path_item : ident [ "as" ident] ?
            | "self" [ "as" ident];
```

`"as" ident` 部分在每個位置都是選用的，若省略則展開為別名至相同名稱，例如 `use foo::{bar}` 展開為 `use foo::{bar as bar}`。

這也包含了可以對 `self` 進行重新命名的能力，例如 `use std::io::{self as stdio, Result as IoResult};`。

## 缺點

## 替代方案

## 未解決的問題
