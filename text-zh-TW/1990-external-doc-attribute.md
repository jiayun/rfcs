<!---
-- Copyright 2017 The Rust Project Developers. See the COPYRIGHT
-- file at the top-level directory of this distribution.
--
-- Licensed under the Apache License, Version 2.0 <LICENSE-APACHE or
-- http://www.apache.org/licenses/LICENSE-2.0> or the MIT license
-- <LICENSE-MIT or http://opensource.org/licenses/MIT>, at your
-- option. This file may not be copied, modified, or distributed
-- except according to those terms.
-->

> 本文為 [RFC 1990](https://rust-lang.github.io/rfcs/1990-external-doc-attribute.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: external_doc
- Start Date: 2017-04-26
- RFC PR: [rust-lang/rfcs#1990](https://github.com/rust-lang/rfcs/pull/1990)
- Rust Issue: [rust-lang/rust#44732](https://github.com/rust-lang/rust/issues/44732)

## 摘要
[summary]: #summary

文件是任何專案的重要組成部分，它讓開發者能夠說明如何使用函式庫中的項目，並透過範例傳達使用意圖。Rust 長期以來透過文件註解和 `rustdoc` 來推廣這項功能，以產生美觀且易於瀏覽的文件。然而，目前沒有辦法從外部檔案將文件匯入程式碼中。本 RFC 提出一種擴展 Rust 功能以包含此能力的方式。

## 動機
[motivation]: #motivation

1. 許多較小的 crate 能夠在其儲存庫的 README 檔案中完成所有所需的文件撰寫。能夠將其作為 crate 或模組層級的文件註解引入，意味著不必重複撰寫文件，且更易於維護。這表示可以將該小型 crate 作為相依套件執行 `cargo doc`，並能存取 README 的內容，而無需前往線上儲存庫閱讀。這也有助於解決 [crates.io 上的這個問題](https://github.com/rust-lang/crates.io/issues/81)，使 README 可以同時存在於 crate 中和 crate 根目錄。
2. 此功能將為函式庫維護者提供更易讀的程式碼。有時文件註解在行數上相當長（[libstd](https://github.com/rust-lang/rust/blob/master/src/libstd) 中的項目就是很好的例子）。文件註解向最終使用者說明函式、結構體和型別的行為，而不是向在函式庫上工作的程式設計師說明其內部運作方式。在實際為函式庫撰寫程式碼時，文件註解最終會雜亂程式碼，使得更難找到相關行進行修改，或快速瀏覽和閱讀正在發生的事情。
3. 本地化是進一步向社群開放存取的另一件事。透過提供不同語言的文件，我們可以作為社群大幅擴大我們的影響範圍，並對那些英語不是母語的人更加包容。這將透過設定旗標選擇要匯入哪個檔案作為文件註解來實現。

這些只是我們應該這樣做的幾個原因，但此功能的預期結果對使用者而言是正面的，幾乎沒有缺點。

## 詳細設計
[design]: #detailed-design

透過屬性引入的所有檔案路徑都相對於 crate 根目錄。給定一個儲存在 `docs/example.md` 中的檔案：

```md
# I'm an example
This is a markdown file that gets imported to Rust as a Doc comment.
```
其中 `src` 與 `docs` 在同一目錄下。給定如下程式碼：

```rust
#[doc(include = "../docs/example.md")]
fn my_func() {
  // Hidden implementation
}
```

在編譯時應展開為：

```rust
#[doc("# I'm an example\nThis is a markdown file that gets imported to Rust as a doc comment.")]
fn my_func() {
  // Hidden implementation
}
```

`rustdoc` 應該能夠理解並將其用於文件。

如果程式碼這樣撰寫：

```rust
#![doc(include = "../docs/example.md")]
fn my_func() {
  // Hidden implementation
}
```

在編譯時應展開為：

```rust
#![doc("# I'm an example\nThis is a markdown file that gets imported to Rust as a doc comment.")]
fn my_func() {
  // Hidden implementation
}
```

在這段程式碼的情況下：

```rust
mod example {
    #![doc(include = "../docs/example.md")]
    fn my_func() {
      // Hidden implementation
    }
}
```

應展開為：

```rust
mod example {
    #![doc("# I'm an example\nThis is a markdown file that gets imported to Rust as a doc comment.")]
    fn my_func() {
      // Hidden implementation
    }
}
```

### 可接受的路徑

如果你注意到路徑 `../docs/example.md` 是相對於 `src` 的相對路徑。這被決定為良好的第一個實作，未來的 RFC 可以撰寫以擴展路徑可接受的語法。例如不相對於 `src` 的情況。

### 遺失的檔案或不正確的路徑
如果提供給 `include` 的檔案遺失，則應觸發編譯錯誤，因為給定的檔案應該被放入程式碼中，但由於某些原因它不在那裡。

### 錯誤發生時的行號
與所有展開中的巨集一樣，這引發了行號的問題，對於文件測試尤其如此。為了保持對使用者的簡單性，文件應與程式碼分開處理。由於屬性只需要在使用 `rustdoc` 或 `cargo test` 時展開，編譯器應忽略它，但仍需為錯誤訊息提供正確的行號。

例如，如果我們有這個：

```rust
#[doc(include = "../docs/example.md")] // Line 1
f my_func() {                          // Line 2
  // Hidden implementation             // Line 3
}                                      // Line 4
```

那麼第 2 行會有語法錯誤，但文件註解在其之前。在這種情況下，編譯器會忽略屬性的展開，但會說錯誤發生在第 2 行，而不是在屬性被忽略時說它在第 1 行。這讓使用者可以輕鬆找到錯誤。在行內測試和測試目錄中的測試情況下，應觀察到相同的行為。

如果有文件測試失敗，行號應指向外部文件檔案和失敗的行號，而不是程式碼庫本身的行號。使用因被插入程式碼而產生的行號會造成混亂，並會模糊錯誤發生的位置，使最終使用者更難而不是更容易，如果它產生這樣的人體工學負擔，會讓此功能變得無用。

## 如何教導此功能
[how-we-teach-this]: #how-we-teach-this

`#[doc(include = "file_path")]` 是目前 `#[doc = "doc"]` 屬性的擴展，允許文件存在於原始程式碼之外。如果熟悉屬性，這並不難理解，但如果不熟悉，這種語法與 `///` 或 `//!` 類型的註解相比可能會造成混亂。透過將屬性標記為 `external_doc`，提供清晰的路徑和類型（`line` 或 `mod`），至少應該能提供關於正在發生什麼以及在哪裡找到此引入檔案的上下文。

接受此提案對所有層次的 Rust 使用者的影響最小，因為它提供了便利性，但不是學習使用 Rust 的必要事項。應透過更新文件以顯示其使用方式，並在《Rust 程式語言》書籍中加入以教導新使用者，來向現有使用者講授。目前最新版本的《Rust 程式語言》書籍有一個[文件註解](https://doc.rust-lang.org/nightly/book/second-edition/ch14-02-publishing-to-crates-io.html#documentation-comments)部分，需要擴展以顯示使用者如何從外部來源引入文件。Rust 參考的註解部分也需要更新以包含這種新語法。

## 缺點
[drawbacks]: #drawbacks

- 這可能會讓直接閱讀程式碼的人感到困惑或沮喪，他們偏好文件註解與程式碼內聯，而不是在單獨的檔案中。這造成了人體工學的負擔，因為在與程式碼分開閱讀文件時，需要了解文件所記錄的程式碼上下文。

## 替代方案
[alternatives]: #alternatives

目前已經[存在一個插件](https://github.com/mgattozzi/rdoc)可以作為參考，並已顯示[有人對此感興趣](https://www.reddit.com/r/rust/comments/67kqs6/announcing_rdoc_a_tiny_rustc_plugin_to_host_your/)。但有些限制，例如它不支援模組文件，且文件測試失敗時不清楚錯誤發生在哪裡，這些可以透過編譯器更好的支援和內部函式來解決。

這個相同的想法可以作為具有程序巨集（目前在 nightly 上）的 crate 來實作，讓其他人可以選擇加入，而不是將其作為語言本身的一部分。如果選擇這個替代方案，文件將保持不變，並繼續如常運作，但這意味著我們限制了 rustc/rustdoc 在文件方面能夠實現的功能。

## 未解決的問題
[unresolved]: #unresolved-questions

- 為 crate 添加文件的最佳實踐是什麼？
