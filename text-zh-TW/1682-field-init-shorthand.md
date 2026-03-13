> 本文為 [RFC 1682](https://rust-lang.github.io/rfcs/1682-field-init-shorthand.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: field-init-shorthand
- Start Date: 2016-07-18
- RFC PR: [rust-lang/rfcs#1682](https://github.com/rust-lang/rfcs/pull/1682)
- Rust Issue: [rust-lang/rust#37340](https://github.com/rust-lang/rust/issues/37340)

## 摘要
[summary]: #summary

當以具名欄位初始化資料結構（結構體、列舉、聯合體）時，
允許將 `fieldname` 作為 `fieldname: fieldname` 的簡寫。
這提供了一種更緊湊的初始化語法，減少重複。

使用範例：

    struct SomeStruct { field1: ComplexType, field2: AnotherType }

    impl SomeStruct {
        fn new() -> Self {
            let field1 = {
                // Various initialization code
            };
            let field2 = {
                // More initialization code
            };
            SomeStruct { field1, field2 }
        }
    }

## 動機
[motivation]: #motivation

在為資料結構撰寫初始化程式碼時，結構欄位的名稱往往也是其初始值最直觀的命名選擇。因此，在這類初始化函式的結尾，初始化器中會出現大量重複欄位名稱作為欄位值的模式：`field: field, field2: field2, field3: field3`。

這種欄位名稱的重複，使得分別宣告和初始化各個欄位變得不那麼人性化，同時也讓人傾向於將複雜程式碼直接嵌入初始化器中以避免重複。

Rust 已經允許[在模式配對中進行類似的解構語法](https://doc.rust-lang.org/book/patterns.html#destructuring)：模式配對可以使用 `SomeStruct { field1, field2 } => ...` 將 `field1` 和 `field2` 配對到同名的變數中。本 RFC 為初始化器引入了對稱的語法。

一組相關的結構體常常會對語意相近的值使用相同的欄位名稱。將此新語法與現有的模式配對語法結合，可以透過模式配對輕鬆地在欄位之間移動資料：`Struct1 { field1, .. } => Struct2 { field1 }`。

所提議的語法也改善了閉包中的結構初始化器，例如在迭代器轉接器鏈中可能出現的情況：`|field1, field2| SomeStruct { field1, field2 }`。

本 RFC 的靈感來自 Haskell 的 [NamedFieldPuns 擴充](https://downloads.haskell.org/~ghc/latest/docs/html/users_guide/glasgow_exts.html#record-puns)，以及 ES6 的[簡寫屬性名稱](http://www.ecma-international.org/ecma-262/6.0/#sec-object-initializer)。

## 詳細設計
[design]: #detailed-design

### 語法

在具名欄位的 `struct`、具名欄位的 `union`，或具名欄位的列舉變體的初始化器中，接受識別字 `field` 作為 `field: field` 的簡寫。

參照 `parser-lalr.y` 中的語法，本提案將把 `field_init` [規則](https://github.com/rust-lang/rust/blob/master/src/grammar/parser-lalr.y#L1663-L1665)擴充為以下形式：

    field_init
    : ident
    | ident ':' expr
    ;

### 解釋

簡寫初始化器 `field` 在所有可能的情況下，其行為均與完整初始化器 `field: field` 完全相同。本 RFC 不引入任何新的行為或語意，僅為純粹的語法簡寫。本節的其餘部分僅提供進一步的範例，以明確說明此新語法在任何情況下都與其他初始化器的行為和語意正交。

### 範例

若結構體 `SomeStruct` 具有欄位 `field1` 和 `field2`，則初始化器 `SomeStruct { field1, field2 }` 在各方面的行為均與初始化器 `SomeStruct { field1: field1, field2: field2 }` 相同。

初始化器可以包含簡寫欄位初始化器和完整欄位初始化器的任意組合：

    let a = SomeStruct { field1, field2: expression, field3 };
    let b = SomeStruct { field1: field1, field2: expression, field3: field3 };
    assert_eq!(a, b);

初始化器可以將簡寫欄位初始化器與[更新語法](https://doc.rust-lang.org/book/structs.html#update-syntax)結合使用：

    let a = SomeStruct { field1, .. someStructInstance };
    let b = SomeStruct { field1: field1, .. someStructInstance };
    assert_eq!(a, b);

### 編譯錯誤

此簡寫初始化器語法不會引入任何使用完整初始化器語法 `field: field` 時不會出現的新編譯器錯誤。使用完整初始化器語法 `field: field` 時可能出現的現有編譯器錯誤，同樣適用於簡寫初始化器語法 `field`：

- 與完整初始化器 `field: field` 相同，若結構體中不存在指定名稱為 `field` 的欄位，則簡寫初始化器 `field` 會因嘗試初始化不存在的欄位而產生編譯器錯誤。

- 與完整初始化器 `field: field` 相同，在同一個初始化器中重複使用欄位名稱會產生編譯器錯誤（[E0062](https://doc.rust-lang.org/error-index.html#E0062)）；這適用於簡寫初始化器或完整 `field: expression` 初始化器的任意組合。

- 與完整初始化器 `field: field` 相同，若名稱 `field` 無法被解析，則簡寫初始化器 `field` 會因無法解析的名稱而產生編譯器錯誤（[E0425](https://doc.rust-lang.org/error-index.html#E0425)）。

- 與完整初始化器 `field: field` 相同，若名稱 `field` 解析到一個型別與結構體中欄位 `field` 不相容的值，則簡寫初始化器 `field` 會因型別不匹配而產生編譯器錯誤（[E0308](https://doc.rust-lang.org/error-index.html#E0308)）。

## 缺點
[drawbacks]: #drawbacks

在使用清晰且局部的欄位雙關變數時，此新語法可以顯著提高可讀性，但若與較遠的變數一起使用，也可能被濫用而降低可讀性。

與許多語法變更一樣，可以用巨集來實作此功能。詳見替代方案章節的討論。

簡寫初始化器語法看起來類似於不使用欄位名稱的位置初始化；更進一步地，初始化器通常會按照結構體宣告欄位的相同順序列出欄位。然而，簡寫初始化器語法與位置初始化器語法（例如元組結構體）的不同之處在於，位置語法使用小括號而非大括號：`SomeStruct(x, y)` 明確是位置初始化器，而 `SomeStruct { x, y }` 則明確是具名欄位 `x` 和 `y` 的簡寫初始化器。

## 替代方案
[alternatives]: #alternatives

### 萬用字元

除了此語法之外，初始化器還可以支援完全省略欄位名稱，使用類似 `SomeStruct { .. }` 的語法，這將從同名變數中隱式初始化省略的欄位。然而，這會為初始化器引入過多的魔法，而這種依賴上下文的特性似乎很可能導致可讀性更差、更不明確的程式碼。

### 巨集

包裹初始化器的巨集可以實作此語法，而無需更改語言；例如，`pun! { SomeStruct { field1, field2 } }` 可以展開為 `SomeStruct { field1: field1, field2: field2 }`。然而，此變更的目的在於使結構體建構更簡短、更具表達力；必須使用巨集將會抵消部分收益，尤其是在簡潔性能提高可讀性的地方，例如在較大運算式中間的閉包裡。語言層級的支援也有先例可循。模式配對已經允許透過解構將欄位名稱作為欄位值的_目標_。此變更新增了一個對稱的機制，用於以現有名稱作為_來源_來進行建構。

### 符號前綴

為了盡量減少將簡寫運算式與元組類結構體的建構混淆，我們可以選擇為展開的欄位名稱加上符號前綴。

例如，若符號為 `:`，現有語法 `S { x: x }` 可以表達為 `S { :x }`。這種方式用於 [MoonScript](http://moonscript.org/reference/#the-language/table-literals)。

這種特定的符號選擇可能會造成混淆，因為 `:` 已經被超載用於欄位和型別歸屬。此外，在 Ruby 和 Elixir 等語言中，`:x` 表示符號（symbol）或原子（atom），對新手來說可能造成混淆。

也可以使用其他符號，但即便如此，我們仍在增加引入的新語法數量。這既增加了語言的複雜性，又降低了所獲得的緊湊性，使添加簡寫的成本效益比變差。任何符號的使用也都會打破綁定模式配對與所提議的簡寫之間的對稱性。

### 關鍵字前綴

與符號前綴類似，我們可以像 Nix 使用 [inherit](http://nixos.org/nix/manual/#idm46912467627696) 那樣使用關鍵字。我們可以決定的一些形式（此處使用 `use` 作為選擇的關鍵字，但也可以是其他關鍵字），看起來如下所示：

* `S { use x, y, z: 10}`
* `S { use (x, y), z: 10 }`
* `S { use {x, y}, z: 10 }`
* `S { use x, use y, z: 10}`

這與符號前綴有相同的缺點，但不會被混淆為其他語言中的符號，也不會添加更多符號字元。它還有一個好處，就是可以在文件中被搜尋到。
