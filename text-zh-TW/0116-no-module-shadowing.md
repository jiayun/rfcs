> 本文為 [RFC 0116](https://rust-lang.github.io/rfcs/0116-no-module-shadowing.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-06-12
- RFC PR #: https://github.com/rust-lang/rfcs/pull/116
- Rust Issue #: https://github.com/rust-lang/rust/issues/16464

## 摘要

移除或以功能開關（feature gate）限制同一作用域層級中 view item 的遮蔽行為，以簡化語義，並為未來模組系統的變更或實驗提供更好的擴展性。

這意味著由 `extern crate` 和 `use` 帶入作用域的名稱彼此之間不得衝突，也不得與其他任何 item 衝突（除非它們位於不同命名空間）。例如，以下程式碼將不再有效：

```rust
extern crate foo;
use foo::bar::foo; // ERROR: There is already a module `foo` in scope
```

詞法作用域中的遮蔽仍然允許，因此以下程式碼繼續有效：

```rust
extern crate foo;

fn bar() {
    use foo::bar::foo; // Shadows the outer foo

    foo::baz();
}

```

## 定義

由於缺乏官方明確定義的語義和術語，此處列出相關定義：

- __作用域（Scope）__
  Rust 中的_作用域_基本上由一個區塊（block）定義，遵循詞法作用域規則：

  ```
  scope 1 (visible: scope 1)
  {
        scope 1-1 (visible: scope 1, scope 1-1)
        {
            scope 1-1-1 (visible: scope 1, scope 1-1, scope 1-1-1)
        }
        scope 1-1
        {
            scope 1-1-2
        }
        scope 1-1
  }
  scope 1
  ```

  區塊包括區塊運算式、`fn` item 和 `mod` item，但不包括 `extern`、`enum` 或 `struct` 等。此外，`mod` 比較特殊，它會與父作用域隔離。

- __作用域層級（Scope Level）__
  上例中名稱相同的任何項目都位於同一作用域層級。在一個作用域層級中，父作用域中定義的所有名稱都可見，但可被同名的新定義遮蔽，該新定義將在其自身及所有子作用域中生效。

- __命名空間（Namespace）__
  Rust 有不同的命名空間，作用域規則分別適用於每個命名空間。不同命名空間的確切數量並未明確定義，大致如下：
  - 型別（`enum Foo {}`）
  - 模組（`mod foo {}`）
  - item 值（`static FOO: uint = 0;`）
  - 區域值（`let foo = 0;`）
  - 生命週期（`impl<'a> ...`）
  - 巨集（`macro_rules! foo {...}`）

- __定義 Item（Definition Item）__
  在 crate 中創建新實體的宣告稱為（作者定義的）定義 item。它們包括 `struct`、`enum`、`mod`、`fn` 等。每個定義 item 都在其所在的同一作用域層級中，在型別、模組、item 值或巨集命名空間中創建一個名稱。

- __View Item__
  只對 crate 中現有宣告創建別名的宣告稱為 view item。它們包括 `use` 和 `extern crate`，同樣在其所在的同一作用域層級中，在型別、模組、item 值或巨集命名空間中創建一個名稱。

- __Item__
  定義 item 和 view item 合稱為 item。

- __遮蔽（Shadowing）__
  雖然遮蔽原則存在於所有命名空間中，但有不同形式：
  - item 風格：宣告遮蔽外部作用域的名稱，並在其自身中的任何位置可見，包括在其定義之前的詞法位置。這要求每個作用域層級中每個命名空間只有一個同名定義。型別、模組、item 值和生命週期遵循這些規則。
  - 順序式：宣告遮蔽詞法上在其之前的名稱，包括父作用域和自身中的名稱。這意味著你可以在同一作用域中重複使用同一名稱，但定義在其自身之前不可見。區域值和巨集就是這樣工作的（分別由於順序執行和解析的特性）。
  - _view item_ 風格：view item 存在一個特殊情況；在同一作用域層級中，`extern crate` 在模組命名空間創建條目，可被 `use` 創建的名稱遮蔽，而 `use` 創建的名稱又可被任何定義 item 遮蔽。**本 RFC 的唯一目標就是移除 view item 的這種遮蔽行為。**

## 動機

如上所述，在給定作用域中，某個命名空間下的名稱當前由一個較複雜的三步驟過程決定：

1. 首先，每個 `extern crate` item 在模組命名空間中創建一個名稱。
2. 然後，每個 `use` 可以在任何命名空間中創建名稱，遮蔽 `extern crate` 中的名稱。
3. 最後，任何定義 item 可以遮蔽由 `extern crate` 和 `use` 帶入作用域的任何名稱。

這些規則大多是為了回應舊有的、更複雜的匯入系統，以及萬用字元匯入（`use foo::*`）的存在而演進而來的。對於萬用字元匯入，這種遮蔽行為可以防止當來源模組更新為包含恰好在本地定義的新名稱時，本地程式碼發生中斷。

然而，萬用字元匯入現在已受功能開關限制，一般情況下的名稱衝突可以透過 `extern crate` 和 `use` 的重新命名功能解決，因此在語言目前未受開關限制的狀態下，這種遮蔽行為並無必要。

用功能開關限制它，可以為以向後相容的方式完全移除它打開大門，或在萬用字元匯入再次得到官方支援時重新啟用它。

這也使得關於 item 的心理模型更加簡單：item 的任何遮蔽都只透過詞法作用域發生，每個 item 都可以被視為無序且相互遞迴的。

如果本 RFC 被採納，一個可能的後續步驟是提出一個 RFC，取消 `extern crate`、`use` 和定義 item 之間的排序限制，使它們在遮蔽和重新排序方面真正行為相同。這也將消除 `use foo::bar; mod foo;` 的怪異之處。

實作本 RFC 也不會改變名稱解析的工作方式，因為它只是對現有規則的收緊。

## 缺點

- 對匯入遮蔽使用功能開關可能會破壞一些使用 `#[feature(globs)]` 的程式碼。
- 如果 `libstd` 的 prelude 仍然允許遮蔽，其行為會顯得更加神奇，但可以透過一個新功能再次去除這種神奇感，詳見下方未解決的問題。
- 或者，如果 `libstd` 的 prelude 不允許遮蔽，其實用性將受到更多限制。

## 詳細設計

創建一個新的功能開關 `import_shadowing`。

在編譯的名稱解析階段，每當編譯器在同一作用域層級中偵測到 `extern crate`、`use` 和定義 item 之間的遮蔽時，除非啟用了該功能開關，否則將報錯退出。這包含兩條規則：

- 在同一作用域層級中，處於型別、模組、item 值或生命週期命名空間的 item 不得在各自的命名空間中相互遮蔽。
- item 可以在任何命名空間中遮蔽外部作用域的名稱。

與 `globs` 功能一樣，`libstd` 的 prelude 匯入將豁免於此規則，仍然允許被遮蔽。

## 替代方案

替代方案是什麼都不做，從而冒著向後相容性風險，或在 1.0 釋出之前針對整個模組系統做出最終設計決定。

## 未解決的問題

- `libstd` prelude 如何融入其中尚不明確。

  一方面，它基本上充當一個隱藏的 `use std::prelude::*;` 匯入，忽略 `globs` 功能，因此它也可以簡單地忽略 `import_shadowing` 功能，規則就變成：prelude 是一個魔法編譯器功能，它將匯入注入每個模組，但不阻止使用者使用相同的名稱。

  另一方面，也可以考慮禁止遮蔽 prelude 的 item，因為無論如何都不建議定義與 std 匯出同名的東西，這樣可以很好地強制執行。然而，這將意味著 prelude 不能在不破壞向後相容性的情況下發生變更，這可能過於限制。

  一個折衷方案是將萬用字元匯入特化為新的 `prelude use` 功能，其明確屬性是可被遮蔽且使用萬用字元匯入。`libstd` 的 prelude 之後可以直接使用該功能，使用者也可以定義並使用自己的 prelude。但這是一個較獨立的功能，應在其自己的 RFC 中討論。

- 與重疊匯入的互動。

  目前以下程式碼是合法的：
  ```rust
  fn main() {
        use Bar = std::result::Result;
        use Bar = std::option::Option;
        let x: Bar<uint> = None;
  }
  ```
  後一個 `use` 遮蔽了前一個。這也必須被禁止，不過目前的語義似乎本就是個意外。
