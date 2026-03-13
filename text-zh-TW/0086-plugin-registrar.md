> 本文為 [RFC 0086](https://rust-lang.github.io/rfcs/0086-plugin-registrar.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-05-22
- RFC PR: [rust-lang/rfcs#86](https://github.com/rust-lang/rfcs/pull/86)
- Rust Issue: [rust-lang/rust#14637](https://github.com/rust-lang/rust/issues/14637)

## 摘要

將 `#[macro_registrar]` 功能一般化，使其能夠註冊其他種類的編譯器插件。

## 動機

我想要實作[可載入的 lint](https://github.com/mozilla/rust/issues/14067)，並將其用於 Servo 中針對特定專案的靜態分析流程。先落地這個功能，將讓插件系統在不破壞現有使用者源碼相容性的前提下持續演進。

## 詳細設計

在目前的 Rust 中，要註冊一個程序式巨集：

~~~ .rs
use syntax::ast::Name;
use syntax::parse::token;
use syntax::ext::base::{SyntaxExtension, BasicMacroExpander, NormalTT};

#[macro_registrar]
pub fn macro_registrar(register: |Name, SyntaxExtension|) {
    register(token::intern("named_entities"),
        NormalTT(box BasicMacroExpander {
            expander: named_entities::expand,
            span: None
        },
        None));
}
~~~

我提議採用如下的介面：

~~~ .rs
use syntax::parse::token;
use syntax::ext::base::{BasicMacroExpander, NormalTT};

use rustc::plugin::Registry;

#[plugin_registrar]
pub fn plugin_registrar(reg: &mut Registry) {
    reg.register_macro(token::intern("named_entities"),
        NormalTT(box BasicMacroExpander {
            expander: named_entities::expand,
            span: None
        },
        None));
}
~~~

如此一來，`Registry` 結構體便可在相關功能實作後提供額外的方法，例如 `register_lint`。

它也可以提供便利方法：

~~~ .rs
use rustc::plugin::Registry;

#[plugin_registrar]
pub fn plugin_registrar(reg: &mut Registry) {
    reg.register_simple_macro("named_entities", named_entities::expand);
}
~~~

`phase(syntax)` 改為 `phase(plugin)`，前者作為已棄用的同義詞並發出警告。這是為了避免非常普遍的 `#[phase(syntax)] extern crate log` 寫法無聲地遭到破壞。

我們只需要一個載入插件 crate 的階段，即使我們載入的插件可能在不同的時間點被使用（或完全不被使用）。

## 缺點

這是對現有程序式巨集的破壞性變更。

需要更多運作的零件。

`Registry` 由 `librustc` 提供，因為它將包含用於註冊 lint 及其他 `librustc` 相關事物的方法。這意味著語法擴充必須連結 `librustc`，而之前它們只需要 `libsyntax`（但也可以視需要連結 `librustc`）。此議題已在 [RFC PR](https://github.com/rust-lang/rfcs/pull/86)、[Rust PR](https://github.com/mozilla/rust/pull/14554) 以及 [IRC](https://botbot.me/mozilla/rust-internals/2014-05-22/?msg=15075433&page=5) 上討論過。

`#![feature(macro_registrar)]` 將變為未知，與 `feature_gate.rs` 中的一段注釋相矛盾：

> 此列表只能擴充，不能縮減（以防止舊程式無法編譯）

我們從什麼時候開始保證舊程式一定能編譯了呢？;) 反正 `#[macro_registrar]` 屬性也不會繼續運作了。

## 替代方案

我們可以在 `#[macro_registrar]` 旁邊加上 `#[lint_registrar]` 等屬性。但這似乎會在各方面產生更多重複的工作，也無法提供便利方法，更無法良好支援 API 的演進。

我們可以透過注入一個轉接墊片來支援舊有的 `#[macro_registrar]`。但為一個沒有穩定性保證的功能額外付出這些工作，代價相當可觀。

## 未解決的問題

命名的自行車棚討論。

我們應該提供哪些便利方法？
