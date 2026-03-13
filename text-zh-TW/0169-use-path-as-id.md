> 本文為 [RFC 0169](https://rust-lang.github.io/rfcs/0169-use-path-as-id.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-07-16
- RFC PR #: [#169](https://github.com/rust-lang/rfcs/pull/169)
- Rust Issue #: https://github.com/rust-lang/rust/issues/16461

## 摘要

將重新綁定語法從 `use ID = PATH` 改為 `use PATH as ID`，使所有路徑對齊在左側，而被匯入的識別字全部在右側。同時以相同方式修改 `extern crate` 語法，以保持一致性。

## 動機

目前，模組開頭的 view item 看起來大概像這樣：

```rust
mod old_code {
  use a::b::c::d::www;
  use a::b::c::e::xxx;
  use yyy = a::b::yummy;
  use a::b::c::g::zzz;
}
```

這意味著如果你想查看哪些識別字已被匯入，你的眼睛需要在左側（緊接在 `use` 旁邊）和右側（每行的末尾）來回掃描。特別注意，`yummy` 在 `old_code` 的主體內*不*在作用域中。

本 RFC 提議修改 Rust 的語法，使上述範例看起來如下：

```rust
mod new_code {
  use a::b::c::d::www;
  use a::b::c::e::xxx;
  use a::b::yummy as yyy;
  use a::b::c::g::zzz;
}
```

比較 `mod old_code` 和 `mod new_code`，我們可以看到兩個好處：

 * 如上所述，現在所有被匯入的識別字都在 view item 區塊的右側。

 * 此外，左側看起來更加規律，因為可以看到 `a::b::` 字元一路整齊排列，這使不同路徑之間的*實際*差異在視覺上更加明顯。

## 詳細設計

目前，`use` 陳述式的語法大致如下：

```
  use_decl : "pub" ? "use" [ ident '=' path
                            | path_glob ] ;
```

同樣地，`extern crate` 宣告的語法大致如下：

```
  extern_crate_decl : "extern" "crate" ident [ '(' link_attrs ')' ] ? [ '=' string_lit ] ? ;
```

本 RFC 提議將 `use` 陳述式的語法改為如下：

```
  use_decl : "pub" ? "use" [ path "as" ident
                            | path_glob ] ;
```

以及將 `extern crate` 宣告的語法改為如下：

```
  extern_crate_decl : "extern" "crate" [ string_lit "as" ] ? ident [ '(' link_attrs ')' ] ? ;
```

`use` 和 `pub use` 兩種形式都改為使用 `path as ident` 而非 `ident = path`。`use path as ident` 的形式與今日的 `use ident = path` 具有相同的限制和含義。

路徑通配（path glob）的部分沒有任何變更；使用 `ident = path` 的 view item 與使用路徑通配的 view item 是互斥的，在 `path as ident` 下這一點仍然成立。

舊語法
  `"use" ident '=' path`
以及
  `"extern" "crate" ident '=' string_lit`
將被移除（或至少標記為棄用）。

## 缺點

* `pub use export = import_path` 可能比 `pub use import_path as export` 更受歡迎，因為人們習慣在 `=` 號左側看到由 `pub` 項目匯出的名稱。（參見下方「為 `use` 和 `pub use` 提供不同的重新綁定語法」。）

* `as` 關鍵字目前在 Rust 中不用於任何綁定形式。採用本 RFC 將改變這一先例。（參見下方「更換訊號 token」。）

## 替代方案

### 維持現狀

這只是保留了動機中概述的缺點：view item 的左側較不規律，且需要同時掃描左側和右側才能看到所有被匯入的識別字。

### 更換訊號 token

繼續進行切換，使被匯入的識別字位於右側，但使用不同於 `as` 的 token 來表示重新綁定。

例如，我們可以使用 `@`，類比它在 match 運算式中作為綁定運算子的用法：

```rust
mod new_code {
  use a::b::c::d::www;
  use a::b::c::e::xxx;
  use a::b::yummy @ yyy;
  use a::b::c::g::zzz;
}
```
（我不反對 `path @ ident`，不過我覺得在這個情境中它比 `as` 更「雜訊感」。）

或者，我們可以使用 `=`：

```rust
mod new_code {
  use a::b::c::d::www;
  use a::b::c::e::xxx;
  use a::b::yummy = yyy;
  use a::b::c::g::zzz;
}
```
（我*確實*反對 `path = ident`，因為通常當用 `=` 進行綁定時，被綁定的識別字出現在左側。）

或者，我們可以使用 `:`，以（較弱的）類比 struct 模式語法：
```rust
mod new_code {
  use a::b::c::d::www;
  use a::b::c::e::xxx;
  use a::b::yummy : yyy;
  use a::b::c::g::zzz;
}
```
（我無法判斷這是天才之舉還是瘋狂之舉。大概是瘋狂，尤其是如果允許省略 `:` 周圍的空白的話。）

### 為 `use` 和 `pub use` 提供不同的重新綁定語法

如果人們真的喜歡在 `pub use` 中使用 `ident = path`，基於上述理由——人們習慣在 `pub` 項目的 `=` 號左側看到匯出的名稱——那麼我們可以繼續支援 `pub use ident = path` 來滿足這一需求。

如果我們要走這條路，我會傾向於對匯出名稱和匯入名稱有明確的區分，使得：

`pub use a = foo::bar;` 實際上會*匯入* `bar`（而 `a` 只作為*匯出*可見），然後可以同時重新綁定匯出和匯入，如下所示：
`pub use exported_bar = foo::bar as imported_bar;`

但說真的，`pub use foo::bar as a` 有那麼不好嗎？

### 允許 `extern crate ident as ident`

依本 RFC 的寫法，允許兩種 `extern_crate_decl` 的變體：

```rust
extern crate old_name;
extern crate "old_name" as new_name;
```

這些只是與目前使用 `=` 而非 `as` 的選項相對應。

然而，RFC 的評論討論也建議允許不使用字串字面值的重新命名形式：

```rust
extern crate old_name as new_name;
```

我對是否應該加入這個選項沒有意見。可以說，這個選擇與本 RFC 的目標是正交的（因為如果這是個好主意，用 `=` 語法同樣可以實作）。或許應該單獨作為一個獨立的 RFC 提出。

## 未解決的問題

* 在修訂後的 `extern crate` 形式中，將 `link_attrs` 放在識別字之後是否最佳（如上所述）？或者在使用 `extern crate string_literal as ident` 形式時，將它們放在 `string_literal` 之後是否更好？
