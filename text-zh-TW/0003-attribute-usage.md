> 本文為 [RFC 0003](https://rust-lang.github.io/rfcs/0003-attribute-usage.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2012-03-20
- RFC PR: [rust-lang/rfcs#3](https://github.com/rust-lang/rfcs/pull/3)
- Rust Issue: [rust-lang/rust#14373](https://github.com/rust-lang/rust/issues/14373)

## 摘要

Rust 目前有一個屬性使用 lint，但運作效果不甚理想。本 RFC 提出一套新的實作策略，應能大幅提升其實用性。

## 動機

目前的實作有兩個主要問題：

+ 對於放錯位置的有效屬性，警告極為有限。像下面這樣的程式碼會被靜默忽略：
```rust
#[deriving(Clone)]; // Shouldn't have put a ; here
struct Foo;

#[ignore(attribute-usage)] // Should have used #[allow(attribute-usage)] instead!
mod bar {
    //...
}
```
+ `ItemDecorators` 現在可以在編譯器外部定義，卻沒有辦法將它們以及相關屬性標記為有效。像下面這樣的程式碼需要加上 `#[allow(attribute-usage)]`：
```rust
#[feature(phase)];
#[phase(syntax, link)]
extern crate some_orm;

#[ormify]
pub struct Foo {
    #[column(foo_)]
    #[primary_key]
    foo: int
}
```

## 詳細設計

目前的實作是對 AST 進行簡單的折疊走訪，並將屬性與白名單進行比對。Crate 層級的屬性使用獨立的白名單，但不做其他區分。

本 RFC 將改變實作方式，改為在編譯過程中實際追蹤哪些屬性被使用。`syntax::ast::Attribute_` 將被修改以新增一個 ID 欄位：
```rust
pub struct AttrId(uint);

pub struct Attribute_ {
    id: AttrId,
    style: AttrStyle,
    value: @MetaItem,
    is_sugared_doc: bool,
}
```

`syntax::ast::parse::ParseSess` 將依需求產生新的 `AttrId`。我認為屬性只會在解析和展開階段建立，而 `ParseSess` 在這兩個階段都可存取。

`AttrId` 將用於建立一個記錄已使用屬性的側表（side table）。這很可能會是一個執行緒區域變數（thread local），使其在編譯的所有階段都能透過呼叫 `syntax::attr` 中的函式輕鬆存取：
```rust
fn mark_used(attr: &Attribute) { }
```

`attribute-usage` lint 將在編譯結束時執行，並對所有 ID 未出現在側表中的屬性發出警告。

一個有趣的邊界情況是像 `doc` 這樣的屬性——它們確實被使用，但不是在一般編譯流程中。可以新增一個獨立的折疊走訪來將所有 `doc` 屬性標記為已使用，或是直接將 `doc` 加入 `attribute-usage` lint 的白名單中。

被 `#[cfg()]` 排除的程式碼中的屬性不會被 lint，但我認為這與 `#[cfg()]` 的一般運作方式一致（例如，這些程式碼也不會進行型別檢查）。

## 替代方案

另一個替代方案是重寫 `rustc::middle::lint`，以健全地檢查屬性是否用在正確的位置。這將相當複雜，而且當 AST 新增更多節點時容易出錯。此方案也無法解決動機 #2 的問題，因為那需要外部載入的 lint 支援。

## 未解決的問題

+ 此實作無法區分「未使用」和「未知」屬性。`#[phase(syntax)]` 的 crate 載入基礎設施可以擴充，以從 crate 中拉取屬性列表供 lint 走訪使用，但我不確定這額外的複雜度是否值得。
+ 側表可以在所有需要使用它的編譯階段中傳遞，而非作為執行緒區域變數。然而，這樣做可能需要比執行緒區域變數方案多出相當多的工作量。執行緒區域變數方案不應對未來的平行化工作產生負面影響，因為每個執行緒可以保有自己的側表，並在 lint 走訪時合併為一個。
