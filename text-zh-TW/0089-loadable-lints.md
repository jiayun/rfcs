> 本文為 [RFC 0089](https://rust-lang.github.io/rfcs/0089-loadable-lints.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-05-23
- RFC PR: [rust-lang/rfcs#89](https://github.com/rust-lang/rfcs/pull/89)
- Rust Issue: [rust-lang/rust#14067](https://github.com/rust-lang/rust/issues/14067)

## 摘要

允許使用者將自訂的 lint 載入 `rustc`，類似於可載入的語法擴充功能。

## 動機

使用者定義的靜態檢查有許多可能的應用情境：

* 強制正確使用 Servo 的 [JS 管理指標](https://github.com/mozilla/servo/blob/master/src/components/script/dom/bindings/js.rs)
* lilyball 的使用情境：檢查呼叫 `longjmp` 的 `rust-lua` 函式，確保堆疊變數上沒有解構子
* 強制執行公司或專案的程式碼風格指南
* 偵測函式庫的常見誤用，例如昂貴或非慣用的結構
* 在密碼學程式碼中，標注哪些變數包含機密，並禁止將其用於依賴變數時間的運算或記憶體定址

現有的專案專屬靜態檢查工具包括：

* 一個 [Clang 外掛](https://tecnocode.co.uk/2013/12/09/clang-plugin-for-glib-and-gnome/)，用於偵測 GLib 和 GObject 的誤用
* 一個 [GCC 外掛](https://gcc-python-plugin.readthedocs.org/en/latest/cpychecker.html)（以 Python 撰寫！），用於偵測 CPython 擴充 API 的誤用
* [Sparse](https://sparse.wiki.kernel.org/index.php/Main_Page)，用於檢查 Linux 核心程式碼中的問題，例如混淆使用者空間與核心空間指標（常被利用來提升權限）

我們應該讓建立此類工具並將其整合至現有 Rust 專案變得更加容易。

## 詳細設計

在 `rustc::lint` 中（目前為 `rustc::middle::lint`）：

~~~ .rs
pub struct Lint {
    /// An identifier for the lint, written with underscores,
    /// e.g. "unused_imports".
    pub name: &'static str,

    /// Default level for the lint.
    pub default_level: Level,

    /// Description of the lint or the issue it detects,
    /// e.g. "imports that are never used"
    pub desc: &'static str,
}

#[macro_export]
macro_rules! declare_lint ( ($name:ident, $level:ident, $desc:expr) => (
    static $name: &'static ::rustc::lint::Lint
        = &::rustc::lint::Lint {
            name: stringify!($name),
            default_level: ::rustc::lint::$level,
            desc: $desc,
        };
))

pub type LintArray = &'static [&'static Lint];

#[macro_export]
macro_rules! lint_array ( ($( $lint:expr ),*) => (
    {
        static array: LintArray = &[ $( $lint ),* ];
        array
    }
))

pub trait LintPass {
    fn get_lints(&self) -> LintArray;

    fn check_item(&mut self, cx: &Context, it: &ast::Item) { }
    fn check_expr(&mut self, cx: &Context, e: &ast::Expr) { }
    ...
}

pub type LintPassObject = Box<LintPass: 'static>;
~~~

定義一個 lint：

~~~ .rs
#![crate_id="lipogram"]
#![crate_type="dylib"]
#![feature(phase, plugin_registrar)]

extern crate syntax;

// Load rustc as a plugin to get macros
#[phase(plugin, link)]
extern crate rustc;

use syntax::ast;
use syntax::parse::token;
use rustc::lint::{Context, LintPass, LintPassObject, LintArray};
use rustc::plugin::Registry;

declare_lint!(letter_e, Warn, "forbid use of the letter 'e'")

struct Lipogram;

impl LintPass for Lipogram {
    fn get_lints(&self) -> LintArray {
        lint_array!(letter_e)
    }

    fn check_item(&mut self, cx: &Context, it: &ast::Item) {
        let name = token::get_ident(it.ident);
        if name.get().contains_char('e') || name.get().contains_char('E') {
            cx.span_lint(letter_e, it.span, "item name contains the letter 'e'");
        }
    }
}

#[plugin_registrar]
pub fn plugin_registrar(reg: &mut Registry) {
    reg.register_lint_pass(box Lipogram as LintPassObject);
}
~~~

一個定義多個 lint 的傳遞（pass）範例，例如 `lint_array!(deprecated, experimental, unstable)`。

在編譯另一個 crate 時使用某個 lint：

~~~ .rs
#![feature(phase)]

#[phase(plugin)]
extern crate lipogram;

fn hello() { }

fn main() { hello() }
~~~

你將會看到：

~~~
test.rs:6:1: 6:15 warning: item name contains the letter 'e', #[warn(letter_e)] on by default
test.rs:6 fn hello() { }
          ^~~~~~~~~~~~~~
~~~

在內部，lint 是透過靜態 `Lint` 的位址來識別的。這有幾個好處：

* 連結器負責分配唯一的 ID，即使在動態載入的外掛情況下也是如此。
* 在寫 lint ID 時發生的拼字錯誤，通常會是編譯器錯誤，而不像字串 ID 那樣難以察覺。
* 輸出特定 lint 的能力，由一般的可見性機制控制。在 `rustc` 中定義的 lint 使用相同的基礎設施，若編譯器的其他部分需要輸出這些 lint，只需匯出其 `Lint` 即可。
* ID 很小且容易雜湊。
* 從 ID 取得名稱、說明等資訊非常容易。

使用者定義的 lint 透過一般的屬性機制以及 `rustc` 的 `-A -W -D -F` 旗標來控制。若同時提供了 crate 檔名，使用者定義的 lint 將會顯示在 `-W help` 中；否則將附加一則訊息，建議使用者重新執行並提供 crate 檔名。

另請參閱[完整示範](https://gist.github.com/kmcallister/3409ece44ead6d280b8e)。

## 缺點

這增加了 `rustc` 中用於實作 lint 的程式碼量，雖然它讓每個個別的 lint 更容易單獨理解。

可載入的 lint 會使使用者程式碼對 `rustc` 內部產生更多耦合（當然，沒有官方的穩定性保證）。

屬性和編譯器旗標所使用的 lint 名稱字串沒有作用域或命名空間。嘗試以重複的名稱註冊 lint 會在註冊時期產生錯誤。

使用 `&'static` 意味著 lint 外掛無法根據某些外部資源動態生成 lint 集合。

## 替代方案

我們可以為使用者定義的 AST 訪問器（visitor）提供一個更通用的機制，這可以支援其他使用情境，例如程式碼轉換。但這樣做較難使用，也較難與 lint 基礎設施整合。

如果能自動找到 crate 中所有靜態的 `Lint`，就不需要 `get_lints` 了。這是否值得增加另一個屬性和另一個 crate 元資料型別？`plugin::Registry` 機制原本是為了避免這類元資料型別的增生而設計的，但它不如我所希望的那樣具有宣告式風格。

## 未解決的問題

我們是否對 lint 的訪問順序，或在同一個 crate 中定義的多個 lint 的順序提供保證？某些 lint 可能需要多次傳遞。

在執行 lint 時，我們是否應該強制要求每個透過 `span_lint` 印出的 lint 都已由對應的 `LintPass` 註冊？特別在意這一點的使用者，已經可以將 lint 包裝在模組中，並利用可見性機制來靜態強制執行。

我們是否應該將「註冊 lint pass」與「初始化/建構實作 `LintPass` 的值」分離？這將有助於未來的情境，其中單次 `rustc` 調用需要編譯多個 crate，並需要重置 lint 狀態。
