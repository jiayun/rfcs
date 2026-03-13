> 本文為 [RFC 1260](https://rust-lang.github.io/rfcs/1260-main-reexport.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: main_reexport
- Start Date: 2015-08-19
- RFC PR: [rust-lang/rfcs#1260](https://github.com/rust-lang/rfcs/pull/1260)
- Rust Issue: [rust-lang/rust#28937](https://github.com/rust-lang/rust/issues/28937)

## 摘要

允許將函式的 re-export 作為程式進入點 `main`。

## 動機

函式與函式的 re-export 通常行為相同，但在程式進入點 `main` 的情況下卻並非如此。本 RFC 旨在修正這個不一致性。

上述的不一致性意味著，例如你目前無法將一個函式庫匯出的函式作為你的 main 函式。

範例：

    pub mod foo {
        pub fn bar() {
            println!("Hello world!");
        }
    }
    use foo::bar as main;

範例 2：

    extern crate main_functions;
    pub use main_functions::rmdir as main;

相關的 issue 討論請參閱 https://github.com/rust-lang/rust/issues/27640。

`#[main]` attribute 也可以用來改變產生的二進位檔的進入點。這與本 RFC 大致無關，因為本 RFC 試圖修正的是 re-export 與直接定義的函式之間的不一致性。儘管如此，仍可指出 `#[main]` attribute 並未涵蓋上述所有使用情境。

## 詳細設計

在以程式形式編譯（`--crate-type=bin`）的 crate 頂層使用符號 `main` 時——不再僅明確接受直接定義的函式，同時也允許（可能非 `pub` 的）re-export。

## 缺點

無。

## 替代方案

無。

## 未解決的問題

無。
