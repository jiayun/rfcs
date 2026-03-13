> 本文為 [RFC 0385](https://rust-lang.github.io/rfcs/0385-module-system-cleanup.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

# 模組系統清理

- 開始日期：2014-10-10
- RFC PR：[rust-lang/rfcs#385](https://github.com/rust-lang/rfcs/pull/385)
- Rust Issue：[rust-lang/rust#18219](https://github.com/rust-lang/rust/issues/18219)

## 摘要

- 解除 `extern crate`、`use` 與其他項目之間的嚴格排列順序限制。
- 允許 `pub extern crate`，而非僅限於私有的 `extern crate`。
- 允許在區塊／函式中使用 `extern crate`，而非僅限於模組中。

## 動機

主要動機是一致性與簡潔性：
本提案所建議的變更並未從根本上改變模組系統，它們只是移除了一些奇怪的禁止情況——而這些情況在今天都已經可以透過變通方法來表達。

因此，這些變更讓初學者更容易學習這個系統，也讓開發者更容易演進他們的模組層級結構。

### 解除 `extern crate`、`use` 與其他項目之間的排列順序限制

目前，某些項目需要以固定順序撰寫：首先是所有 `extern crate`，接著是所有 `use`，最後是所有其他項目。這有其歷史原因，源自於較舊且更複雜的解析演算法——當時允許這些項目按照該順序進行遮蔽（shadowing），同時也有可用性方面的原因，因為這樣可以方便地定位匯入項目與程式庫依賴。

然而，在 [RFC 50](https://github.com/rust-lang/rfcs/blob/master/complete/0050-no-module-shadowing.md) 被接受之後，作用域中來自任何給定來源的名稱只會有一個，因此歷史上的「硬性」理由已經失去效力：任何過去先處理所有 `extern crate`、再處理所有 `use`、最後處理所有項目的解析演算法仍然可以這樣做，只是需要從整個模組本體中篩選出相關項目，而非從其中的連續區段來篩選。而任何保持順序的可用性理由，用慣例和 lint 來處理會比硬性的解析器規則更好。

（這裡的例外是特殊處理的 prelude，以及 glob 和巨集，它們受 feature gate 限制，不在本提案的範圍內。）

目前，這個排序規則是不必要的複雜化，它經常讓初學者在以下情況中碰壁：

```rust
mod foo;
use foo::bar; // ERROR: Imports have to precede items
```

此外，它甚至無法防止某些模式，因為可以透過使用子模組來繞過順序限制：

```rust
struct Foo;
// One of many ways to expose the crate out of order:
mod bar { extern crate bar; pub use self::bar::x; pub use self::bar::y; ... }
```

實作本 RFC 後，上述程式碼等同於：

```rust
struct Foo;
extern crate bar;
```

另一個使用情境是項目巨集／屬性想要自動包含它們的 crate 依賴。這可以透過讓巨集展開為一個連結到所需 crate 的項目來實現，例如：

```rust
#[my_attribute]
struct UserType;
```

展開為：

```rust
struct UserType;
extern crate "MyCrate" as <gensymb>
impl <gensymb>::MyTrait for UserType { ... }
```

在順序限制仍然存在的情況下，這需要子模組的變通方法，顯得不必要地冗長。

舉例來說，[gfx-rs](https://github.com/gfx-rs/gfx-rs) 目前就採用了這種策略。

### 允許 `pub extern crate`，而非僅限於私有的

`extern crate` 在語義上介於 `use` 匯入模組與用 `mod` 宣告模組之間，就模組路徑而言，它與兩者是相同的。因此，令人意外的是無法將 `extern crate` 宣告為公開的，儘管你仍然可以透過重新匯出來達成：

```rust

mod foo {
    extern crate "bar" as bar_;
    pub use bar_ as bar;
}

```

雖然通常不需要直接匯出外部程式庫，但在重構大型 crate 集合時偶爾會需要，通常是在將公開模組轉為獨立 crate 的時候。

舉例來說，作者回想起在重構 gfx-rs 時就碰到了這個問題。

### 允許在區塊／函式中使用 `extern crate`，而非僅限於模組中

與上述觀點類似，目前可以在區塊運算式或函式本體中匯入和宣告模組，但無法連結到程式庫：

```rust
fn foo() {
    let x = {
        extern crate qux; // ERROR: Extern crate not allowed here
        use bar::baz;     // OK
        mod bar { ... };  // OK
        qux::foo()
    };
}
```

這同樣是不必要的限制，因為你可以在那裡宣告模組和匯入，因此可以在該處使外部程式庫可達：

```rust
fn foo() {
    let x = {
        mod qux { extern crate "qux" as qux_; pub use self::qux_ as qux; }
        qux::foo()
    };
}
```

這同樣有利於巨集，並且讓開發者能夠將僅用於單一函式的外部依賴放置在詞法上靠近它的地方。

### 整體效益

總體而言，這些變更帶來的簡化和自由度將正面影響 Rust 模組系統的文件（外界已經經常認為它過於複雜），並可能基於視圖項目（view items）與項目在模組系統中的平等性，促成其他簡化或 RFC。

（舉例來說，作者正在考慮一個關於合併 `use` 和 `type` 功能的 RFC；解除順序限制後，它們變得更相似，因此也更冗餘。）

這也不必是 1.0 功能，因為它完全向後相容，且嚴格來說只會讓更多程式能夠編譯。然而，如上所述，無論如何將其納入 1.0 可能是個好主意。

## 詳細設計

- 從解析器中移除排列順序限制。
- 如有必要，修改解析器以在整個作用域區塊中尋找視圖項目，而非僅在其前綴部分。
- 使 `pub extern crate` 可被解析，並讓隱私檢查機制理解它。
- 允許 `extern crate` 視圖項目出現在區塊中。

## 缺點

- 作用域中名稱的來源可能更難追蹤。
- 同樣地，程式庫依賴何時存在可能變得令人困惑。

然而，這些問題在今天已經以某種形式存在，可以透過清楚說明程式庫依賴的適當文件，以及定義通常可在檔案中被搜尋到的事實來解決。

## 替代方案

由於這只是清理模組系統的幾個面向，除了不實作或僅部分實作之外，實際上沒有其他替代方案。

若不實作本提案，模組系統對使用者而言將持續比必要更加複雜。

## 未解決的問題

- 內部屬性（inner attributes）與項目和視圖項目佔用相同的語法空間，目前也因為必須首先撰寫而被強制進入特定順序。由於與上述視圖項目相同的原因，這也可能令人困惑或造成限制，尤其是在內建的 crate 屬性方面，並且有一個重大問題：目前無法載入一個提供 crate 層級屬性的語法擴充（syntax extension），因為在目前的巨集系統中，這必須寫成：

  ```
  #[phase(plugin)]
  extern crate mycrate;
  #![myattr]
  ```

  由於排列順序限制，這是不可能寫出的。然而，由於屬性和巨集系統也尚未定案，因此未直接納入本 RFC。
- 本 RFC 也明確不討論萬用字元匯入（wildcard imports）和巨集在解析方面的問題，因為它們目前受 feature gate 限制且可能會改變。無論如何，它們似乎不太可能與本提案的變更衝突，因為巨集可能會在可行的情況下遵循相同的模組系統規則，而萬用字元匯入可能會被移除，或以不與明確匯入的名稱衝突的方式來允許，以避免上游程式庫變更（新的公開項目不應與下游項目衝突）導致編譯錯誤。
