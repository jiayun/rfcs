> 本文為 [RFC 0234](https://rust-lang.github.io/rfcs/0234-variants-namespace.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-09-16
- RFC PR #：https://github.com/rust-lang/rfcs/pull/234
- Rust Issue #：https://github.com/rust-lang/rust/issues/17323

## 摘要

使 enum 變體同時屬於型別與值的命名空間。

## 動機

在 1.0 之後，我們可能會希望允許將 enum 變體作為型別使用。這將會是不向後相容的變更，因為如果一個模組中已經有一個與變體同名的值在作用域內，就會發生名稱衝突。

## 詳細設計

Enum 變體將始終同時屬於型別與值的命名空間。然而，變體不會被允許作為型別使用——我們可能會在日後允許這樣做，但這不在本 RFC 的範圍內。

### 資料

Rust 原始碼庫中名稱衝突的出現情況：

* `Key` 在 `rustrt::local_data` 中

* `InAddr` 在 `native::io::net` 中

* `Ast` 在 `regex::parse` 中

* `Class` 在 `regex::parse` 中

* `Native` 在 `regex::re` 中

* `Dynamic` 在 `regex::re` 中

* `Zero` 在 `num::bigint` 中

* `String` 在 `term::terminfo::parm` 中

* `String` 在 `serialize::json` 中

* `List` 在 `serialize::json` 中

* `Object` 在 `serialize::json` 中

* `Argument` 在 `fmt_macros` 中

* `Metadata` 在 `rustc_llvm` 中

* `ObjectFile` 在 `rustc_llvm` 中

* `ItemDecorator` 在 `syntax::ext::base` 中

* `ItemModifier` 在 `syntax::ext::base` 中

* `FunctionDebugContext` 在 `rustc::middle::trans::debuginfo` 中

* `AutoDerefRef` 在 `rustc::middle::ty` 中

* `MethodParam` 在 `rustc::middle::typeck` 中

* `MethodObject` 在 `rustc::middle::typeck` 中

在編譯器與函式庫中共計 20 處。


## 缺點

阻止了一種常見的慣用寫法：建立一個與變體同名的結構體，然後將該結構體的值作為變體的資料。

## 替代方案

不採取任何行動。這將使我們無法在未來對 enum 變體的型別特性進行變更。如果我們接受了本 RFC，但在某個時間點決定不再對 enum 變體與型別做任何處理，我們始終可以向後相容地撤回此變更。

## 未解決的問題

無。
