> 本文為 [RFC 0565](https://rust-lang.github.io/rfcs/0565-show-string-guidelines.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-08
- RFC PR: [rust-lang/rfcs#565](https://github.com/rust-lang/rfcs/pull/565)
- Rust Issue: [rust-lang/rust#21436](https://github.com/rust-lang/rust/issues/21436)

## 摘要

[最近的一份 RFC](https://github.com/rust-lang/rfcs/pull/504) 將原本的 `fmt::Show` 拆分為兩個特徵：`fmt::Show` 與 `fmt::String`，格式指定符分別為 `{:?}` 和 `{}`。

然而，該 RFC 並未完整建立何時應實作哪個特徵的慣例，也未規範輸出的預期格式。本 RFC 的目的即在於此。

事實上，由於建議的慣例與其他考量，重新命名這些特徵也是有必要的。

## 動機

當初拆分 `Show` 的部分原因，在於它試圖涵蓋多種使用情境所產生的張力，以及它無法同時滿足所有情境的事實。既然特徵已經拆分，本 RFC 旨在提供更清晰的使用指引。

## 詳細設計

此慣例的設計源自兩個基本需求：

1. 應能輕鬆產生幾乎任何型別的除錯表示。

2. 應能透過便利的字串插值建立面向使用者的文字輸出。

(2) 背後的前提是：面向使用者的輸出無法自動從較小的面向使用者的輸出「組合」而成（例如透過 `#[derive]`）。大多數時候，當你在為使用者準備文字時，輸出必須相當量身訂製，而透過 `format` 進行插值正是適合這項工作的工具。

作為此處制定慣例的一部分，本 RFC 提議：

1. 將 `fmt::Show` 重新命名為 `fmt::Debug`，以及
2. 將 `fmt::String` 重新命名為 `fmt::Display`。

### 除錯用途：`fmt::Debug`

`fmt::Debug` 特徵用於除錯目的。它應該：

* 在每個型別上實作，通常透過 `#[derive(Debug)]`。
* 永不 panic。
* 將控制字元進行跳脫處理。
* 視需要加入引號和其他分隔符，以清楚表示所涉及的資料。
* 著重於型別的*執行期*面向；重複諸如整數字面值後綴等資訊通常沒有用處，因為這些資料可以直接從型別定義取得。

就產生的輸出而言，目標是讓各種複合資料易於理解，同時不讓除錯輸出充斥大量型別資訊——這些資訊大多可直接從原始碼取得。以下規則提供粗略的指引：

* 純量值以無後綴的字面值形式印出。
* 字串以一般帶引號的標記印出，並包含跳脫字元。
* 智慧指標印出其所指向的內容（不加額外標注）。
* 完全公開的結構體以通常的建構方式印出：`MyStruct { f1: ..., f2: ... }`
* 列舉以建構其變體的方式印出（對於 `Option` 和單一變體的列舉，可能有特殊處理）。
* 容器使用某種能清楚表示其型別和內容的標記印出（由於並非所有容器型別都有字面值，這部分將以特設方式處理）。

除錯輸出*不*要求*必須*是合法的 Rust 原始碼。在存在私有欄位和其他抽象的情況下，這通常是不可能的。然而，當可行時，除錯輸出*應該*符合 Rust 語法；這樣做有助於更容易地將除錯輸出複製到單元測試中。

### 面向使用者：`fmt::Display`

`fmt::Display` 特徵用於面向使用者的輸出。它應該：

* 為純量、字串和其他基本型別實作。
* 為泛型包裝器（如 `Option<T>` 或智慧指標）實作，其中輸出可完全委派給底層型別上的單一 `fmt::Display` 實作。
* *不*為泛型容器（如 `Vec<T>` 甚至 `Result<T, E>`）實作，因為這些容器沒有通用且有意義的方式來量身訂製輸出以供使用者消費。
* 為*特定的*使用者自訂型別實作，依應用程式需求提供面向使用者的輸出。特別是，應用程式通常會讓其型別實作 `fmt::Display`，以便在 `format` 插值中使用。
* 永不 panic。
* 除非特別需要用於面向使用者的目的，否則避免使用引號、跳脫字元等。
* 當可能遺失重要資訊時，要求使用明確的轉接器（如 `Path` 中的 `display` 方法）。

`fmt::Display` 的一個常見模式是提供簡單的「轉接器」，即包裝另一個型別的型別，其唯一目的是以特定樣式或情境進行格式化。例如：

```rust
pub struct ForHtml<'a, T>(&'a T);
pub struct ForCli<'a, T>(&'a T);

impl MyInterestingType {
    fn for_html(&self) -> ForHtml<MyInterestingType> { ForHtml(self) }
    fn for_cli(&self) -> ForCli<MyInterestingType> { ForCli(self) }
}

impl<'a> fmt::Display for ForHtml<'a, MyInterestingType> { ... }
impl<'a> fmt::Display for ForCli<'a, MyInterestingType> { ... }
```

### 格式指定符的設計理由

根據上述慣例，可以清楚看出 `fmt::Debug` 在型別上的實作遠比 `fmt::Display` 普遍。那麼，為什麼 `{}` 對應 `fmt::Display`，而 `{:?}` 對應 `fmt::Debug` 呢？這樣的預設值難道不是搞反了嗎？

這個選擇有兩個主要原因：

* 除錯輸出通常很少使用插值。一般來說，通常是使用 `#[derive(Show)]` 或 `format!("{:?}", something_to_debug)`，而後者更適合透過[更直接的便利方式](https://github.com/SimonSapin/rust-std-candidates#the-show-debugging-macro)來完成。

* 當透過插值建立量身訂製的字串輸出時，字串等事物的預期「預設」格式是不帶引號且不含跳脫字元的。如果以下預設指定符的輸出字串不是 `"hello, world!"`，那將令人驚訝：

  ```rust
  format!("{}, {}!", "hello", "world")
  ```

換句話說，儘管有更多型別實作了 `fmt::Debug`，但大多數有意義的插值用途（除了在這些實作內部之外）都會使用 `fmt::Display`，因此 `{}` 是正確的選擇。

### 在錯誤處理中的使用

目前，（不穩定的）`Error` 特徵附帶了一個 `description` 方法，回傳 `Option<String>`。本 RFC 提議移除此方法，改為繼承自 `fmt::Display`。同樣地，本 RFC 也提議讓 `Result` 中的 `unwrap` 依賴並使用 `fmt::Display` 而非 `fmt::Debug`。

兩種情況的理由相同：儘管錯誤通常被視為除錯相關的事物，但它們產生的訊息往往會直接呈現給使用者，因此應該量身訂製。將它們綁定到 `fmt::Display` 使得記住並加入這種量身訂製更為容易，也較不容易洩漏大量不需要的內部表示。

## 替代方案

我們已經探討過讓 `Show` 試圖同時扮演上述兩種角色的替代方案，並發現這是有問題的。然而，在多特徵的世界中可能存在其他的慣例選擇。本 RFC 作者希望這能從討論串中浮現。

## 未解決的問題

（此處的先前問題已在 RFC 更新中解決。）
