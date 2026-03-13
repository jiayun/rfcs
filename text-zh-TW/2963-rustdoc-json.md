> 本文為 [RFC 2963](https://rust-lang.github.io/rfcs/2963-rustdoc-json.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `rustdoc_json`
- Start Date: 2020-06-26
- RFC PR: [rust-lang/rfcs#2963](https://github.com/rust-lang/rfcs/pull/2963)
- Rust Issue: [rust-lang/rust#76578](https://github.com/rust-lang/rust/issues/76578)

## 摘要
[summary]: #summary

本 RFC 描述了 `rustdoc` 工具的 JSON 輸出設計，讓工具能夠利用其資料收集與精煉能力，但提供不同的前端介面。

## 動機
[motivation]: #motivation

`rustdoc` 目前的 HTML 輸出常被視為 Rust 的一大賣點。它是一個無所不在的工具，讓你可以輕鬆找到關於一個 crate 幾乎所有需要知道的事情。然而，儘管功能多樣，其輸出格式仍有一些缺點：

- 檢視這種輸出需要網頁瀏覽器，以及（部分輸出特性需要）JavaScript 直譯器。
- `rustdoc` 的 HTML 輸出明確未被穩定化，以讓 `rustdoc` 開發者能夠調整資訊顯示方式、新增資訊等。此外，它並非以被使用者爬取為目的生成，因此將此 HTML 轉換為不同格式並不實際。人們仍能在其上建立[有趣的東西](https://crates.io/crates/rocdoc)，但像這樣解析 HTML 既笨重又受限。對於這類使用案例，一個穩定、文件完善、易於解析且帶有語義資訊的格式會更有用。
- 由於 HTML 是 `rustdoc` 唯一的輸出格式，將其整合到集中式、多語言的文件瀏覽器中相當困難。

此外，`rustdoc` 過去曾有 JSON 輸出，但它未能跟上語言的變化而[在 2016 年被移除][remove-json]。隨著 `rustdoc` 進入更穩定的狀態，重新引入此功能並確保其穩定性是可能的。這在 [2018 年被提出][2018-discussion]並獲得正面回應，且有[幾個][2019-interest][近期][rustdoc-infopages]討論顯示這將是一個有用的功能。

在 [2018 年的草稿 RFC][previous-rfc] 中，有些討論提到利用 `save-analysis` 來提供這些資訊，但由於 [RLS 正在被 rust-analyzer 取代][RA-RLS]，這個功能可能最終會從編譯器中移除。此外，`save-analysis` 的輸出與目前 `rustdoc` 的 HTML 輸出一樣不穩定，因此偏好使用獨立的格式。

[remove-json]: https://github.com/rust-lang/rust/pull/32773
[2018-discussion]: https://internals.rust-lang.org/t/design-discussion-json-output-for-rustdoc/8271/6
[2019-interest]: https://github.com/rust-lang/rust/issues/44136#issuecomment-467144974
[rustdoc-infopages]: https://internals.rust-lang.org/t/current-state-of-rustdoc-and-cargo/11721
[previous-rfc]: https://github.com/QuietMisdreavus/rfcs/blob/rustdoc-json/text/0000-rustdoc-json.md#unresolved-questions
[RA-RLS]: https://github.com/rust-lang/rfcs/pull/2912

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

（*成功實作／穩定化後，此文件應存放於 The Rustdoc Book 中。*）

除了生成一般的 HTML 之外，`rustdoc` 也能根據你的 crate 建立一個 JSON 檔案。其他工具可以使用這些檔案來獲取關於你的 crate 的資訊，並將其轉換成其他輸出格式、插入集中式文件系統、建立語言綁定等。

要取得此輸出，請傳遞 `--output-format json` 旗標給 `rustdoc`：

```shell
$ rustdoc lib.rs --output-format json
```

這將（預設情況下）在當前目錄輸出一個 JSON 檔案。舉例來說，假設你有以下 crate：

```rust
//! Here are some crate-level docs!

/// Here are some docs for `some_fn`!
pub fn some_fn() {}

/// Here are some docs for `SomeStruct`!
pub struct SomeStruct;
```

執行上述命令後，你應該會得到如下的 `lib.json` 檔案：

```json
{
  "root": "0:0",
  "version": null,
  "includes_private": false,
  "index": {
    "0:3": {
      "crate_id": 0,
      "name": "some_fn",
      "source": {
        "filename": "lib.rs",
        "begin": [4, 0],
        "end": [4, 19]
      },
      "visibility": "public",
      "docs": "Here are some docs for `some_fn`!",
      "attrs": [],
      "kind": "function",
      "inner": {
        "decl": {
          "inputs": [],
          "output": null,
          "c_variadic": false
        },
        "generics": {...},
        "header": "",
        "abi": "\"Rust\""
      }
    },
    "0:4": {
      "crate_id": 0,
      "name": "SomeStruct",
      "source": {
        "filename": "lib.rs",
        "begin": [7, 0],
        "end": [7, 22]
      },
      "visibility": "public",
      "docs": "Here are some docs for `SomeStruct`!",
      "attrs": [],
      "kind": "struct",
      "inner": {
        "struct_type": "unit",
        "generics": {...},
        "fields_stripped": false,
        "fields": [],
        "impls": [...]
      }
    },
    "0:0": {
      "crate_id": 0,
      "name": "lib",
      "source": {
        "filename": "lib.rs",
        "begin": [1, 0],
        "end": [7, 22]
      },
      "visibility": "public",
      "docs": "Here are some crate-level docs!",
      "attrs": [],
      "kind": "module",
      "inner": {
        "is_crate": true,
        "items": [
          "0:4",
          "0:3"
        ]
      }
    }
  },
  "paths": {
    "0:3": {
      "crate_id": 0,
      "path": ["lib", "some_fn"],
      "kind": "function"
    },
    "0:4": {
      "crate_id": 0,
      "path": ["lib", "SomeStruct"],
      "kind": "struct"
    },
    ...
  },
  "extern_crates": {
    "9": {
      "name": "backtrace",
      "html_root_url": "https://docs.rs/backtrace/"
      },
    "2": {
      "name": "core",
      "html_root_url": "https://doc.rust-lang.org/nightly/"
    },
    "1": {
      "name": "std",
      "html_root_url": "https://doc.rust-lang.org/nightly/"
    },
    ...
  }
}
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

（*成功實作／穩定化後，此文件應存放於 The Rustdoc Book 及／或外部 crate 的 Rustdoc 中。*）

（*鑑於 JSON 輸出將以一組帶有 serde 序列化的 Rust 型別來實作，對它們最有用的文件是那約 40 個型別本身。透過在這些型別上撰寫文件，該模組的 Rustdoc 頁面就會成為一個好的參考資料。提供某種[結構描述](http://json-schema.org/)供其他語言使用或許也有幫助。*）

當你向 `rustdoc` 請求 JSON 輸出時，你取得的是 Rust 抽象語法樹（AST）的一個版本，因此你可能看到任何能從有效 Rust crate 中匯出的東西。以下型別可能出現在輸出中：

### ID

為了提供各種項目的對映／參考，JSON 輸出對每個項目使用唯一字串作為 ID。這些恰好是編譯器內部的 DefId，但在 JSON blob 中應將其視為不透明的，因為不保證它們在不同編譯器呼叫之間是穩定的。ID 僅在單一 JSON blob 內有效／一致。它們不能用於解析不同 crate 的 JSON 輸出之間的參考（參見[解析 ID 章節](#resolving-ids)）。

### Crate

Crate 是輸出 JSON blob 的根節點。它包含關於本地 crate 所有與文件相關的資訊，以及一些關於本地所引用的外部項目的資訊。

名稱       | 型別    | 描述
----------|---------|------------------------------------------------------------------------------
`name`    | String  | crate 的名稱。若未提供 `--crate-name`，則使用檔案名稱。
`version` | String  | （*可選*）傳遞給 `--crate-version` 的版本字串（若有）。
`includes_private`  | bool  | 輸出是否包含私有項目。
`root`    | [ID](#ID)      | 根模組 Item 的 ID。
`index`   | Map<[ID](#ID), [Item](#Item)> | crate 中所有 Item 的集合[\*](#resolving-ids)。
`paths`   | Map<[ID](#ID), [ItemSummary](#ItemSummary)> | 將所有 ID（甚至外部的[\*](#resolving-ids)）對映到包含其名稱、來源 crate 及種類的簡要描述。
`extern_crates` | Map<int, [ExternalCrate](#ExternalCrate)> | 「crate 編號」到該 crate 元資料的對映。
`format_version` | int | 此 blob 結構的版本。本 RFC 描述的結構將是版本 `1`，若日後有不相容的變更則會更新。

#### 解析 ID
[resolving-ids]: #resolving-ids

crate 的 `index` 主要包含本地項目，其中包括本地型別上外部 trait 的 impl，或外部型別上本地 trait 的 impl。例外情況是外部 trait 定義及其關聯項目也包含在 `index` 中，因為在生成型別的完整方法清單時，這些資訊很有用。

這意味著許多 ID 不包含在 `index` 中（任何對來自不同 crate 的 struct、macro 等的參考）。在這些情況下，備選方案是在 crate 的 `paths` 中查找該 ID。這提供了[足夠的資訊](#ItemSummary)來建立交叉參考，或者在不將所有外部項目資訊複製到本地 crate 的 JSON 輸出的情況下，簡單地提供一個名稱。

#### ExternalCrate

名稱       | 型別    | 描述
----------|---------|------------------------------------------------------------------------------
`name`    | String  | crate 的名稱。
`html_root_url` | String  | （*可選*）若該 crate 有指定 `html_root_url`，則提供該值。

#### ItemSummary

名稱       | 型別    | 描述
----------|---------|------------------------------------------------------------------------------
`crate_id` | int   | 對應此 Item 所屬 crate 的編號。用作 [Crate](#Crate) 中 `extern_crates` 對映的鍵。值為零表示 Item 來自本地 crate，其他數字表示此 Item 是外部的。
`path`    | [String] | 此 Item 的完整限定路徑（例如 `["std", "io", "lazy", "Lazy"]` 對應 `std::io::lazy::Lazy`）。
`kind`    | String  | 此 Item 的型別（參見 [Item](#Item)）。

### Item

Item 代表任何可以持有文件的東西——模組、struct、enum、函式、trait、型別別名等等。Item 資料型別持有可適用於任何這些的欄位，並將特定種類的細節（如函式引數或 enum 變體）留給 `inner` 欄位。

名稱       | 型別    | 描述
----------|---------|------------------------------------------------------------------------------
`crate_id` | int   | 對應此 Item 所屬 crate 的編號。用作 [Crate](#Crate) 中 `extern_crates` 對映的鍵。值為零表示 Item 來自本地 crate，其他數字表示此 Item 是外部的。
`name`    | String  | Item 的名稱（若有）。某些 Item（如 impl 區塊）沒有名稱。
`span`    | [Span](#Span) | （*可選*）此 Item 的原始碼位置。
`visibility` | String | `"default"`、`"public"` 或 `"crate"`[\*](#restricted-visibility)。
`docs`    | String  | 從 Item 中擷取的文件文字。
`links`   | Map<String, [ID](#ID)> | 文件內連結名稱到其解析目標 Item ID 的對映。例如，若 `docs` 字串包含 `"see [HashMap][std::collections::HashMap] for more details"`，則 `links` 將有 `"std::collections::HashMap": "<some id>"`。
`attrs`   | [String] | Item 上[不穩定的](#Unstable)字串化屬性（文件注釋除外）（例如 `["#[inline]", "#[test]"]`）。
`deprecation` | [Deprecation](#Deprecation) | （*可選*）Item 的棄用資訊（若有）。
`kind`    | String  | 此 Item 的種類。決定 `inner` 中有哪些欄位。
`inner`   | Object  | 描述此 Item 的特定型別欄位。查看 `kind` 欄位以確定可用的內容。

#### 受限可見性
[restricted-visibility]: #restricted-visibility

當使用 `--document-private-items` 時，`pub(in path)` 的項目可能出現在輸出中，此時可見性欄位將是一個 Object 而非字串。它將包含單一鍵 `"restricted"`，具有以下值：

名稱       | 型別    | 描述
----------|---------|------------------------------------------------------------------------------
`parent`  | [ID](#ID) | 此項目可見性受限的模組 ID。
`path`    | String | 該模組路徑在程式碼中的參考方式（如 `"super::super"` 或 `"crate::foo"`）。

#### `kind == "module"`

名稱      | 型別   | 描述
---------|--------|--------------------------------------------------------------------------------
`items`  | [[ID](#ID)] | 此模組中包含的 Item 清單。定義順序被保留。

#### `kind == "function"`

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`decl`     | [FnDecl](#FnDecl) | 關於函式簽名或宣告的資訊。
`generics` | [Generics](#Generics) | 關於函式型別參數和 `where` 子句的資訊。
`header`   | String   | `"const"`、`"async"`、`"unsafe"`，或這些修飾符的空格分隔組合。
`abi`      | String   | 函式上的 ABI 字串。非 `extern` 函式具有 `"Rust"` ABI，而沒有明確 ABI 的 `extern` 函式則為 `"C"`。詳情見[參考文件](https://doc.rust-lang.org/reference/items/external-blocks.html#abi)。

#### `kind == "struct" || "union"`

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`struct_type` | String   | 花括號 struct 為 `"plain"`，元組 struct 為 `"tuple"`，單元 struct 為 `"unit"`。
`generics`    | [Generics](#Generics) | 關於 struct 型別參數和 `where` 子句的資訊。
`fields_stripped` | bool | 是否有欄位因為私有或隱藏而從結果中移除。
`fields`      | [[ID](#ID)] | struct 中的欄位清單。所有對應的 Item 的 `kind == "struct_field"`。
`impls`       | [[ID](#ID)] | 此型別的所有 impl（包含 trait 和固有的）。所有對應的 Item 的 `kind = "impl"`。

#### `kind == "struct_field"`

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`type`        | [Type](#Type) | 此欄位的型別。

#### `kind == "enum"`

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`generics`    | [Generics](#Generics) | 關於 enum 型別參數和 `where` 子句的資訊。
`fields`      | [[ID](#ID)]     | enum 中的變體清單。所有對應的 Item 的 `kind == "variant"`。
`fields_stripped` | bool | 是否有變體因為私有或隱藏而從結果中移除。
`impls`       | [[ID](#ID)] | 此型別的所有 impl（包含 trait 和固有的）。所有對應的 Item 的 `kind = "impl"`。

#### `kind == "variant"`

有一個 `variant_kind` 欄位，有 3 種可能的值，以及一個 `variant_inner` 欄位，在必要時提供更多資訊：
- `"plain"`（例如 `Enum::Variant`）不含 `variant_inner` 值。
- `"tuple"`（例如 `Enum::Variant(u32, String)`）含 `"variant_inner": [Type]`。
- `"struct"`（例如 `Enum::Variant{foo: u32, bar: String}`）含 `"variant_inner": [ID]`，是此變體的「struct_field」項目清單。

#### `kind == "trait"`

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`is_auto`     | bool     | 此 trait 是否為像 `Sync` 這樣的自動 trait。
`is_unsafe`   | bool     | 此 trait 是否為像 `GlobalAlloc` 這樣的 `unsafe trait`。
`items`       | [[ID](#ID)] | 此 trait 定義中包含的關聯項目清單。
`generics`    | [Generics](#Generics) | 關於 trait 型別參數和 `where` 子句的資訊。
`bounds`      | [[GenericBound](#GenericBound)] | 此 trait 定義的 trait 界限（例如 `trait Foo: Bar<T> + Clone`）。

#### `kind == "trait_alias"`

一個[不穩定功能](https://doc.rust-lang.org/beta/unstable-book/language-features/trait-alias.html)，允許撰寫類似 `trait Foo = std::fmt::Debug + Send` 的別名，然後在界限中使用 `Foo` 而非逐一寫出各個 trait。

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`generics`    | [Generics](#Generics) | trait 別名所接受的任何型別參數。
`bounds`      | [[GenericBound](#GenericBound)] | 等號後面的 trait 清單。

#### `kind == "method"`

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`decl`        | [FnDecl](#FnDecl) | 關於方法簽名或宣告的資訊。
`generics`    | [Generics](#Generics) | 關於方法型別參數和 `where` 子句的資訊。
`header`      | String   | `"const"`、`"async"`、`"unsafe"`，或這些修飾符的空格分隔組合。
`has_body`    | bool     | 這是僅有方法簽名（在 trait 定義中）還是有實際主體的方法。

#### `kind == "assoc_const"`

這些項目只出現在 trait _定義_中。在查看 trait impl 項目時，定義關聯常數的項目是一個 `"constant"` 項目。

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`type`        | [Type](#Type) | 此關聯常數的型別。
`default`     | String | （*可選*）預設值的字串化運算式（若有提供）。

#### `kind == "assoc_type"`

這些項目只出現在 trait _定義_中。在查看 trait impl 項目時，定義關聯型別的項目是一個 `"typedef"` 項目。

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`bounds`      | [[GenericBound](#GenericBound)] | 此關聯型別的界限。
`default`     | [Type](#Type) | （*可選*）此型別的預設值（若有提供）。

#### `kind == "impl"`

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`is_unsafe`   | bool     | 此 impl 是否針對 unsafe trait。
`generics`    | [Generics](#Generics) | 關於 impl 型別參數和 `where` 子句的資訊。
`provided_trait_methods` | [String] | 此 impl 區塊中所有已提供方法的名稱清單。若不需要 `items` 欄位的更多資訊，可以方便地使用此欄位。
`trait`       | [Type](#Type) | （*可選*）被實作的 trait，若 impl 是「固有的」（即 `impl Struct {}` 而非 `impl Trait for Struct {}`）則為 `null`。
`for`         | [Type](#Type) | 此 impl 區塊所針對的型別。
`items`       | [[ID](#ID)] | 此 impl 區塊中包含的關聯項目清單。
`negative`    | bool     | 這是否為負向 impl（例如 `!Sized` 或 `!Send`）。
`synthetic`   | bool     | 這是否為編譯器隱含的 impl（針對自動 trait，例如 `Send` 或 `Sync`）。
`blanket_impl` | String | （*可選*）若此 impl 是由一個涵蓋性 impl 產生，則為用於涵蓋性 impl 的泛型參數名稱。例如 `impl<T, U> Into<U> for T` 將使 `blanket_impl == "T"`。

#### `kind == "constant"`

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`type`        | [Type](#Type) | 此常數的型別。
`expr`        | String   | 此常數的[不穩定](#Unstable)字串化運算式。
`value`       | String   | （*可選*）此常數求值後的值，僅對數值型別計算。
`is_literal`  | bool     | 此常數是否為 bool、數值、字串或字元字面值。

#### `kind == "static"`

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`type`        | [Type](#Type) | 此靜態變數的型別。
`expr`        | String   | 此靜態變數被賦值的[不穩定](#Unstable)字串化運算式。
`mutable`     | bool     | 此靜態變數是否可變。

#### `kind == "typedef"`

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`type`        | [Type](#Type) | 此定義右側的型別。
`generics`    | [Generics](#Generics) | 此定義左側的任何泛型參數。

#### `kind == "opaque_ty"`

表示以下形式的[型別別名](https://doc.rust-lang.org/beta/unstable-book/language-features/trait-alias.html)：

```rust
type Foo<T> = Clone + std::fmt::Debug + Into<T>;
```

名稱           | 型別      | 描述
--------------|----------|-------------------------------------------------------------------------
`bounds`      | [[GenericBound](#GenericBound)] | 右側的 trait 界限。
`generics`    | [Generics](#Generics) | 型別本身的任何泛型參數。

#### `kind == "foreign_type"`

`inner` 不包含任何欄位。此項目表示 extern 區塊中的型別宣告（詳見[此處](https://github.com/rust-lang/rfcs/blob/master/text/1861-extern-types.md)）：

```rust
extern {
    type Foo;
}
```

#### `kind == "extern_crate"`

名稱      | 型別      | 描述
---------|----------|-------------------------------------------------------------------------
`name`   | String   | extern crate 的名稱。
`rename` | String   | （*可選*）使用 `extern crate foo as bar` 重命名此 crate 的名稱。

#### `kind == "import"`

名稱      | 型別      | 描述
---------|----------|-------------------------------------------------------------------------
`source` | String   | 被匯入的完整路徑（例如 `"super::some_mod::other_mod::Struct"`）。
`name`   | String   | 被匯入項目的名稱（可能因為匯入重命名而與 `source` 的最後一個片段不同：`use source as name`）。
`id`     | [ID](#ID) | （*可選*）被匯入項目的 ID。
`glob`   | bool     | 此匯入是否以 glob 結尾：`use source::*`。

#### `kind == "macro"`

一個 `macro_rules!` 宣告式巨集。包含一個字串，為去除模式後的巨集原始碼表示，例如：

```rust
macro_rules! vec {
    () => { ... };
    ($elem:expr; $n:expr) => { ... };
    ($($x:expr),+ $(,)?) => { ... };
}
```

TODO: proc macros

### Span

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`filename` | String   | 此 span 的原始碼檔案路徑，相對於 crate 根目錄。
`begin`    | (int, int) | 此 span 第一個字元的零索引行號和欄號。
`end`      | (int, int) | 此 span 最後一個字元的零索引行號和欄號。

### Deprecation

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`since`    | String   | （*可選*）此 Item 首次被棄用的版本號（通常）。
`note`     | String   | （*可選*）棄用原因及／或替代方案。

### FnDecl

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`inputs`   | [(String, [Type](#Type))] | 參數名稱及其型別的清單。名稱是[不穩定的](#Unstable)，因為任意模式都可以作為參數使用，此時名稱是其美化列印版本。例如 `fn foo((_, x): (u32, u32)){…}` 的參數名稱為 `"(_, x)"`，而 `fn foo(MyStruct {some_field: u32, ..}: MyStruct){…}`) 的名稱為 `"MyStruct {some_field, ..}"`。
`output`   | [Type](#Type) | （*可選*）回傳型別。
`c_variadic` | bool   | 此函式是否使用[不穩定功能](https://doc.rust-lang.org/beta/unstable-book/language-features/c-variadic.html)的可變引數 FFI 函式。

### Generics

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`params`   | [[GenericParamDef](#GenericParamDef)] | 泛型參數定義的清單（例如 `<T: Clone + Hash, U: Copy>`）。
`where_predicates` | [[WherePredicate](#WherePredicate)] | where 斷言的清單（例如 `where T: Iterator, T::Item: Copy`）。

#### 範例

以下是不同 Rust 程式碼的 Generics 欄位完整範例：

##### 生命週期界限

```rust
pub fn foo<'a, 'b, 'c>(a: &'a str, b: &'b str, c: &'c str)
where
    'a: 'b + 'c, {…}
```

```json
"generics": {
  "params": [
    {
      "name": "'a",
      "kind": "lifetime"
    },
    {
      "name": "'b",
      "kind": "lifetime"
    },
    {
      "name": "'c",
      "kind": "lifetime"
    }
  ],
  "where_predicates": [
    {
      "region_predicate": {
        "lifetime": "'a",
        "bounds": [
          {
            "outlives": "'b"
          },
          {
            "outlives": "'c"
          }
        ]
      }
    }
  ]
```

##### Trait 界限

```rust
pub fn bar<T, U: Clone>(a: T, b: U)
where
    T: Iterator,
    T::Item: Copy,
    U: Iterator<Item=u32>, {…}
```

```json
"generics": {
  "params": [
    {
      "name": "T",
      "kind": {
        "type": {
          "bounds": [],
          "synthetic": false
        }
      }
    },
    {
      "name": "U",
      "kind": {
        "type": {
          "bounds": [
            {
              "trait_bound": {
                "trait": {/* `Type` representation for `Clone`*/},
                "generic_params": [],
                "modifier": "none"
              }
            }
          ],
          "synthetic": false
        }
      }
    }
  ],
  "where_predicates": [
    {
      "bound_predicate": {
        "ty": {
          "generic": "T"
        },
        "bounds": [
          {
            "trait_bound": {
              "trait": {/* `Type` representation for `Iterator`*/},
              "generic_params": [],
              "modifier": "none"
            }
          }
        ]
      }
    },
    {
      "bound_predicate": {
        "ty": {/* `Type` representation for `Iterator::Item`},
        "bounds": [
          {
            "trait_bound": {
              "trait": {/* `Type` representation for `Copy`*/},
              "generic_params": [],
              "modifier": "none"
            }
          }
        ]
      }
    },
    {
      "bound_predicate": {
        "ty": {
          "generic": "U"
        },
        "bounds": [
          {
            "trait_bound": {
              "trait": {/* `Type` representation for `Iterator<Item=u32>`*/},
              "generic_params": [],
              "modifier": "none"
            }
          }
        ]
      }
    }
  ]
}
```

#### GenericParamDef

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`name`     | String   | 泛型參數的型別變數名稱（例如 `T` 或 `'static`）。
`kind`     | Object   | `"lifetime"`、`"const": Type`，或含以下欄位的 `"type: Object"`：

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`bounds`   | [[GenericBound](#GenericBound)] | 此參數的界限。
`default`  | [Type](#Type) | （*可選*）此參數的預設型別（例如 `PartialEq<Rhs = Self>`）。

#### WherePredicate

可以是以下 3 種物件之一：
- `"bound_predicate": {"ty": Type, "bounds": [GenericBound]}` 對應 `T::Item: Copy + Clone`
- `"region_predicate": {"lifetime": String, "bounds": [GenericBound]}` 對應 `'a: 'b`
- `"eq_predicate": {"lhs": Type, "rhs": Type}`

#### GenericBound

可以是含以下欄位的 `"trait_bound"`：

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`trait`    | [Type](#Type) | 此界限的 trait。
`modifier` | String   | `"none"`、`"maybe"` 或 `"maybe_const"`。
`generic_params` | [[GenericParamDef](#GenericParamDef)] | 用於 [HRTB](https://doc.rust-lang.org/nomicon/hrtb.html) 的 `for<>` 參數。

### Type

Rustdoc 對型別的表示相當複雜。與 Item 一樣，它們由 `"kind"` 欄位和帶有相關資訊的 `"inner"` 欄位表示。以下是該 inner Object 可能的內容：

#### `kind = "resolved_path"`

這是表示所有使用者定義型別的主要種類。

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`name`     | String   | 此型別在程式碼中的路徑（`"std::iter::Iterator"`、`"::module::Struct"` 等）。
`args`     | [GenericArgs](#GenericArgs) | （*可選*）此型別上的任何引數，例如 `Vec<i32>` 或 `SomeStruct<'a, 5, u8, B: Copy, C = 'static str>`。
`id`       | [ID](#ID) | 此型別所參考的 trait／struct／enum 等的 ID。
`param_names` | [GenericBound](#GenericBound) | 若此型別的形式為 `dyn Foo + Bar + ...`，則此欄位包含那些 trait 界限。

##### GenericArgs

可以是含以下欄位的 `"angle_bracketed"`：

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`args`     | [[GenericArg](#GenericArg)] | 此型別上每個引數的清單。
`bindings` | [TypeBinding](#TypeBinding) | 此型別的關聯型別或常數綁定（例如 `Item=i32` 或 `Item: Clone`）。

或 `"parenthesized"`（用於 `Fn(A, B) -> C` 引數語法），含以下欄位：

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`inputs`   | [[Type](#Type)] | 此引數的 `Fn` 參數型別。
`output`   | [Type](#Type) | （*可選*）此引數的回傳型別。

##### GenericArg

可以是以下 3 種物件之一：
- `"lifetime": String`
- `"type": Type`
- `"const": Object`，其中物件具有單一鍵 `"constant"`，其值與 `kind == "constant"` 時 `Item` 的 `inner` 欄位是相同的物件。

##### TypeBinding

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`name`     | String   | 此引數的 `Fn` 參數型別。
`binding`  | Object   | `"equality": Type` 或 `"constraint": [GenericBound]`。


#### `kind = "generic"`

`"inner"'` 是一個字串，即型別參數的名稱。

#### `kind = "tuple"`

`"inner"` 是一個包含每個元組項目型別的清單。

#### `kind = "slice"`

`"inner"` 是切片中元素的型別。

#### `kind = "array"`

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`type`     | [Type](#Type) | 陣列中元素的型別。
`len`      | String   | 陣列的長度，為[不穩定的](#Unstable)字串化運算式。

#### `kind = "impl_trait"`

`"inner"` 是此型別的 [GenericBound](#GenericBound) 的單一清單。

#### `kind = "never"`

用於表示 `!` 型別，無欄位。

#### `kind = "infer"`

用於表示型別參數中的 `_`，無欄位。

#### `kind = "function_pointer"`

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`is_unsafe` | bool    | 這是否為 `unsafe fn`。
`decl`     | [FnDecl](#FnDecl) | 關於函式簽名或宣告的資訊。
`params`   | [[GenericParamDef](#GenericParamDef)] | 泛型參數定義的清單（例如 `<T: Clone + Hash, U: Copy>`）。
`abi`      | String   | 函式上的 ABI 字串。

#### `kind = "raw_pointer"`

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`mutable`  | bool     | 這是 `*mut` 還是僅為 `*`。
`type`     | [Type](#Type) | 此指標所指向的型別。

#### `kind = "borrowed_ref"`

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`lifetime` | String   | （*可選*）此參考上的生命週期參數名稱（若有）。
`mutable`  | bool     | 這是 `&mut` 還是僅為 `&`。
`type`     | [Type](#Type) | 此參考所參考的型別。

#### `kind = "qualified_path"`

當型別以 trait 限定（`<Type as Trait>::Name`）或關聯型別（`T::Item`，其中 `T: Iterator`）時使用。

名稱        | 型別      | 描述
-----------|----------|----------------------------------------------------------------------------
`name`     | String   | 路徑末尾的名稱（上述範例中的 `"Name"` 和 `"Item"`）。
`self_type` | [Type](#Type) | 作為 trait 使用的型別（上述範例中的 `Type` 和 `T`）。
`trait`    | [Type](#Type) | 路徑所在的 trait（上述範例中的 `Trait` 和 `Iterator`）。

#### 範例

以下是一些帶有各種型別的函式簽名及其對應的 JSON 表示：

##### 原始型別
```rust
pub fn primitives(a: u32, b: (u32, u32), c: [u32], d: [u32; 5]) -> *mut u32 {}
```

```json
"decl": {
  "inputs": [
    [
      "a",
      {
        "kind": "primitive",
        "inner": "u32"
      }
    ],
    [
      "b",
      {
        "kind": "tuple",
        "inner": [
          {
            "kind": "primitive",
            "inner": "u32"
          },
          {
            "kind": "primitive",
            "inner": "u32"
          }
        ]
      }
    ],
    [
      "c",
      {
        "kind": "slice",
        "inner": {
          "kind": "primitive",
          "inner": "u32"
        }
      }
    ],
    [
      "d",
      {
        "kind": "array",
        "inner": {
          "type": {
            "kind": "primitive",
            "inner": "u32"
          },
          "len": "5"
        }
      }
    ]
  ],
  "output": {
    "kind": "raw_pointer",
    "inner": {
      "mutable": true,
      "type": {
        "kind": "primitive",
        "inner": "u32"
      }
    }
  }
}
```
##### 參考
```rust
pub fn references<'a>(a: &'a mut str) -> &'static MyType {}
```

```json
"decl": {
  "inputs": [
    [
      "a",
      {
        "kind": "borrowed_ref",
        "inner": {
          "lifetime": "'a",
          "mutable": true,
          "type": {
            "kind": "primitive",
            "inner": "str"
          }
        }
      }
    ]
  ],
  "output": {
    "kind": "borrowed_ref",
    "inner": {
      "lifetime": "'static",
      "mutable": false,
      "type": {
        "kind": "resolved_path",
        "inner": {
          "name": "MyType",
          "id": "5:4936",
          "args": {
            "angle_bracketed": {
              "args": [],
              "bindings": []
            }
          },
          "param_names": null
        }
      }
    }
  }
}
```
##### 泛型
```rust
pub fn generics<T>(a: T, b: impl Iterator<Item = bool>) -> ! {}
```

```json
"decl": {
  "inputs": [
    [
      "a",
      {
        "kind": "generic",
        "inner": "T"
      }
    ],
    [
      "b",
      {
        "kind": "impl_trait",
        "inner": [
          {
            "trait_bound": {
              "trait": {
                "kind": "resolved_path",
                "inner": {
                  "name": "Iterator",
                  "id": "2:5000",
                  "args": {
                    "angle_bracketed": {
                      "args": [],
                      "bindings": [
                        {
                          "name": "Item",
                          "binding": {
                            "equality": {
                              "kind": "primitive",
                              "inner": "bool"
                            }
                          }
                        }
                      ]
                    }
                  },
                  "param_names": null
                }
              },
              "generic_params": [],
              "modifier": "none"
            }
          }
        ]
      }
    ]
  ],
  "output": {
    "kind": "never"
  }
}
```
##### 泛型引數
```rust
pub trait MyTrait<'a, T> {
    type Item;
    type Other;
}

pub fn generic_args<'a>(x: impl MyTrait<'a, i32, Item = u8, Other = f32>) {
    unimplemented!()
}
```

```json
"decl": {
  "inputs": [
    [
      "x",
      {
        "kind": "impl_trait",
        "inner": [
          {
            "trait_bound": {
              "trait": {
                "kind": "resolved_path",
                "inner": {
                  "name": "MyTrait",
                  "id": "0:11",
                  "args": {
                    "angle_bracketed": {
                      "args": [
                        {
                          "lifetime": "'a"
                        },
                        {
                          "type": {
                            "kind": "primitive",
                            "inner": "i32"
                          }
                        }
                      ],
                      "bindings": [
                        {
                          "name": "Item",
                          "binding": {
                            "equality": {
                              "kind": "primitive",
                              "inner": "u8"
                            }
                          }
                        },
                        {
                          "name": "Other",
                          "binding": {
                            "equality": {
                              "kind": "primitive",
                              "inner": "f32"
                            }
                          }
                        }
                      ]
                    }
                  },
                  "param_names": null
                }
              },
              "generic_params": [],
              "modifier": "none"
            }
          }
        ]
      }
    ]
  ],
  "output": null
}
```

### 不穩定
[Unstable]: #unstable

標記為不穩定的欄位其內容可能會改變。它們可以顯示給使用者，但工具不應依賴能夠解析其輸出，否則將因編譯器內部變更而中斷。

## 缺點
[drawbacks]: #drawbacks

- 透過支援 `rustdoc` 的 JSON 輸出，我們應該考慮它應在多大程度上反映 `rustdoc` 和編譯器中使用的內部結構。根據我們想要穩定化的程度，可能會意外穩定化 `rustdoc` 的內部結構。我們嘗試透過引入 `rustdoc` AST 型別的鏡像來避免這種情況，該鏡像透過字串化或不包含某些欄位，盡可能少地暴露編譯器內部。
- 新增 JSON 輸出增加了*另一個*必須與語言變更保持同步的東西，以及另一個可能因編譯器貢獻者的變更而中斷的東西。希望這種摩擦能降到最低，因為 JSON 輸出不需要像 HTML 輸出那樣複雜的渲染邏輯。新增一個語言項目所需要的只是在一個 struct 中新增一個欄位。

## 替代方案
[alternatives]: #alternatives

- **維持現狀。** 保持 HTML 原樣，讓想要機器可讀版本 crate 的使用者自己解析。在沒有被接受的 JSON 輸出的情況下，rustdoc 中的 `--output-format` 旗標保持棄用且未使用狀態。
- **替代資料格式（XML、Bincode、CapnProto 等）。** 選擇 JSON 是因為它在可用解析器中的普遍性，但選擇不同的資料格式可能在檔案大小、可壓縮性、轉換速度等方面提供優勢。由於實作將依賴 serde，這可能並不是問題，因為切換序列化格式將是微不足道的。
- **替代資料結構。** 提議的輸出非常緊密地反映了 rustdoc 中的內部 `clean` AST 型別。這簡化了實作，但可能不是使用者的最佳結構。若有顯著改善，未來的 RFC 可以提供必要的改良，如有必要可作為另一種替代輸出格式。

## 先前藝術
[prior-art]: #prior-art

少數其他語言和系統擁有能輸出獨立於人類可讀輸出的中間表示的文件工具：

- [ClangDoc] 具有輸出渲染後的 HTML 或工具可用的 YAML 的能力。
- [PureScript] 在發布套件資訊到其 [Pursuit] 目錄時使用中間 JSON 表示。它主要用於生成文件，但也可用於生成 `etags` 檔案。
- [DartDoc] 正在實作 JSON 輸出。
- [Doxygen] 有一個生成包含程式碼資訊的 XML 檔案的選項。
- [Haskell] 的文件工具 [Haddock] 可以生成中間表示，供型別搜尋引擎 [Hoogle] 用於整合數個套件的文件。
- [Kythe] 是一個「（大致）語言無關」的系統，用於整合多種語言的文件。它具有自己的結構描述，程式碼資訊可以被翻譯成該結構描述，服務可以使用它來彙總跨多種語言的專案資訊。
- [GObject Introspection] 有一個名為 GIR 的中間 XML 表示，用於為基於 GObject 的 C 函式庫建立語言綁定。雖然（在撰寫本文時）目前尚未用於建立文件，但使用這些資訊來記錄這些函式庫是一個既定目標。

[ClangDoc]: https://clang.llvm.org/extra/clang-doc.html/
[PureScript]: http://www.purescript.org/
[Pursuit]: https://pursuit.purescript.org/
[DartDoc]: https://dart.dev/tools/dartdoc/
[Doxygen]: https://www.doxygen.nl/
[Haskell]: https://www.haskell.org/
[Haddock]: https://www.haskell.org/haddock/
[Hoogle]: https://www.haskell.org/hoogle/
[Kythe]: http://kythe.io/
[GObject Introspection]: https://gi.readthedocs.io/en/latest/

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 穩定化的故事是什麼？隨著語言功能的增加，此表示需要擴展以適應。由於這將改變資料結構，對其消費者意味著什麼？
- 使用者如何能夠操作資料？在編譯器外部托管一個包含所有被序列化型別的 struct 定義的 crate 是否是個好主意，這樣人們可以輕鬆地操作資料而不需要編譯器？那個 crate 應該是這些型別的真實來源並被 librustdoc 依賴，還是應該是一個外部更新以反映編譯器副本變更的鏡像？
- 文件內連結將如何處理？
  - 支援 `struct.SomeStruct.html` 風格的連結似乎不可行，因為它會將替代前端綁定到 `rustdoc` 的檔案／資料夾格式。
  - 使用 nightly [文件內 rustdoc 連結語法](https://github.com/rust-lang/rust/pull/47046)，是否應該將這些解析為 HTML 連結，或者將其留給 JSON 的消費者決定，這是有爭議的。保持未解析似乎更可取，但這意味著消費者必須進行 markdown 解析以將其替換為實際連結。
  - 對於來自本地 crate 與外部 crate 的項目，行為是否應該不同？
  - 若外部 crate 有 `html_root_url` 屬性／引數，行為是否應該不同？

### 輸出結構問題

這些不是必要的，可以推遲到之後的 RFC。目前的實作確實包含 span，但沒有做這裡提到的其他任何事情。

- 我們是否應該在輸出中儲存 `Span`，即使我們不像 HTML 輸出那樣匯出原始碼本身？若是，是否有一種簡單的方法來清理對檔案的相對連結，以避免根據 `rustdoc` 呼叫位置產生不一致的輸出。例如 `rustdoc --output-format json /home/user/Downloads/project/crate/src/lib.rs` 將在 span 中包含該絕對路徑，但對於單個檔案可能更希望只列出檔名，對於 cargo 專案則列出從 crate 根目錄的路徑。
- 提議的實作公開了 HTML 後端可用資訊的嚴格子集：Item 的 `clean` 型別和 `Cache` 中的一些對映。是否有其他對映／資訊可以有用地公開給使用者？
- 有些項目，例如屬性，在其 `clean` 表示中延遲到編譯器內部符號，這使得忠實地表示它們成為問題。直接將這些字串化並將其處理留給使用者是否可以接受？
- 我們是否應該特別處理 `Deref` trait impl，以便 struct 更容易找到它們可以從 deref 目標存取的方法？
- 我們是否應該特別處理自動 trait？它們可以包含在每個型別的正常 trait impl 集合中，但這會使輸出變得混雜。每次使用者瀏覽型別的 impl 時，都需要過濾掉那些合成的 impl。
