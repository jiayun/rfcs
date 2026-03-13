> 本文為 [RFC 0063](https://rust-lang.github.io/rfcs/0063-module-file-system-hierarchy.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-05-02
- RFC PR: [rust-lang/rfcs#63](https://github.com/rust-lang/rfcs/pull/63)
- Rust Issue: [rust-lang/rust#14180](https://github.com/rust-lang/rust/issues/14180)

## 摘要

關於 `mod foo;` 使用位置的規則將被收緊，僅允許在 crate 根目錄和 `mod.rs` 檔案中使用，以確保模組結構與檔案系統層次結構之間有更合理的對應關係。最值得注意的是，這能防止一個常見的新手錯誤——一個模組被載入多次，導致它們之間出現令人意外的不相容性。此提案並不剝奪人們在真正有需求時「搬石頭砸自己腳」的能力；它只是移除了幾乎所有的繩索，只留下混用的比喻。

## 動機

這是一個常見的新手錯誤，例如像這樣撰寫程式碼：

`lib.rs`：

```rust
mod foo;
pub mod bar;
```

`foo.rs`：

```rust
mod baz;

pub fn foo(_baz: baz::Baz) { }
```

`bar.rs`：

```rust
mod baz;
use foo::foo;

pub fn bar(baz: baz::Baz) {
    foo(baz)
}
```

`baz.rs`：

```rust
pub struct Baz;
```

這段程式碼無法編譯，因為 `foo::foo()` 期望一個 `foo::baz::Baz`，而 `bar::bar()` 傳給它的卻是 `bar::baz::Baz`。

這種將同一個檔案多次匯入的情況，極少是使用者真正想做的事，但現有的設計允許這種情況在沒有任何警告的情況下發生。本提案所包含的修改確保了不會有任何情況下發生此類重複載入，除非透過 `#[path = "….rs"]` 明確表達意圖。

## 缺點

目前未知。

## 詳細設計

當使用 `mod foo;` 陳述式時，編譯器會嘗試找到合適的檔案。目前，它只是盲目地尋找 `foo.rs` 或 `foo/mod.rs`（相對於正在解析的檔案）。

新的行為將只在以下至少一個條件成立時才允許使用 `mod foo;`：

- 正在解析的檔案是 crate 根目錄，或

- 正在解析的檔案是 `mod.rs`，或

- 指定了 `#[path]`，例如 `#[path = "foo.rs"] mod foo;`。

用通俗的話來說，正在解析的檔案必須「擁有」該目錄，可以這麼說。

## 替代方案

其理由已在摘要中說明。這是對目前缺乏結構問題最簡單的修復方式；所有替代方案都會更加複雜且影響層面更廣。

一個非侵入性的替代方案是使用一個 lint 來偵測重複載入。這不如本 RFC 中討論的解決方案理想，因為它並沒有修復根本問題——而這個問題所幸可以相當容易地修復。

## 未解決的問題

無。
