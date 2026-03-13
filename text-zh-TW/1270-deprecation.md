> 本文為 [RFC 1270](https://rust-lang.github.io/rfcs/1270-deprecation.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: Public Stability
- Start Date: 2015-09-03
- RFC PR: [rust-lang/rfcs#1270](https://github.com/rust-lang/rfcs/pull/1270)
- Rust Issue: [rust-lang/rust#29935](https://github.com/rust-lang/rust/issues/29935)

## 摘要

本 RFC 提議允許函式庫作者使用 `#[deprecated]` 屬性，並附帶可選的 `since = "`*版本*`"` 與 `note = "`*自由文字*`"` 欄位。編譯器可對已棄用的項目發出警告，而 `rustdoc` 也能相應地記錄其棄用狀態。

## 動機

函式庫作者希望能夠演進其 API，這也包含了棄用既有項目的需求。為了做到這一點，他們需要記錄自己的意圖，並給予使用者足夠的時間來因應。

目前語言層面並不支援這個常被需求的功能（儘管 Rust 標準函式庫本身已有類似的功能，但僅供其內部演進使用）。本 RFC 旨在彌補這一缺陷，同時提供一個易於使用的介面，並盡可能發揮所引入的元資料的效用。

## 詳細設計

公開 API 項目（包含普通的 `fn`、方法、特徵與固有 `impl` 實作，以及 `const` 定義、型別定義、結構體欄位和列舉變體）均可加上 `#[deprecated]` 屬性。所有可選欄位均非必填：

* `since` 定義為包含棄用該項目時 crate 的版本號，遵循 semver 規範。由於 rustc 本身不了解版本資訊，因此此欄位的內容不會被檢查（但會由外部 lint 工具檢查，例如 [rust-clippy](https://github.com/Manishearth/rust-clippy)）。
* `note` 應包含一段人類可讀的文字，說明棄用該項目的原因及／或建議改用的替代方案。雖然此欄位非必填，但強烈建議函式庫作者善加利用。該字串被解讀為純未格式化文字（目前如此），以便 rustdoc 在不破壞排版的情況下將其納入項目的說明文件中。

當使用到*已棄用*的項目時，`rustc` 將發出 `warn` 警告。請注意，在 Cargo 建置過程中，來自相依套件的警告會被靜音。這雖然有助於保持輸出整潔，但在棄用方面卻有其缺點：

假設我的 `llogiq` crate 相依於 `foobar`，而 `foobar` 使用了 `serde` 中某個已棄用的項目。除非我直接建置 `foobar`，否則我永遠不會收到這個警告。我們可能會考慮建立類似 `crater` 的服務，用來警示函式庫 crate 中對已棄用項目的使用，但這超出了本 RFC 的範疇。

`rustdoc` 會在項目上顯示棄用狀態，以 `[deprecated]` 方塊呈現，並可選擇性地顯示版本號和說明（若有的話）。

語言參考文件將擴充以描述本 RFC 所概述的此功能。建議作者在*移除*已棄用的項目之前，給予使用者足夠的反應時間。

內部使用的功能可被本功能取代，或可能重新命名以避免名稱衝突。

## 預期用途

Crate 作者 Anna 希望演進其 crate 的 API。她發現其中一個型別 `Foo` 在 `rust-foo` crate 中有更好的實作。此外，她也撰寫了一個 `frob(Foo)` 函式，用以取代先前的 `Foo::frobnicate(self)` 方法。

因此，Anna 首先將她的 crate 版本從 `0.1.1` 升級至 `0.2.1`（因為棄用操作一定會伴隨版本變更）。她也在 `Foo` 型別前加上以下前綴：

```
extern crate rust_foo;

#[deprecated(since = "0.2.1",
    note="The rust_foo version is more advanced, and this crate's will likely be discontinued")]
struct Foo { .. }
```

她的 crate 使用者在執行 `cargo update` 和 `build` 後，將會看到以下訊息：

```
src/foo_use.rs:27:5: 27:8 warning: Foo is marked deprecated as of version 0.2.1
src/foo_use.rs:27:5: 27:8 note: The rust_foo version is more advanced, and this crate's will likely be discontinued
```

Rust-clippy 可能會針對棄用功能加入更精細的檢查：

* `future_deprecation` 會對標記為已棄用但版本號低於其 crate 版本的項目發出警告，而 `current_deprecation` 則只對版本號等於或低於 crate 版本的已棄用項目發出警告。
* `deprecation_syntax` 會檢查 `since` 欄位是否確實包含 semver 版本號，而非任意字串。

Clippy 使用者可以啟用 clippy 的相關檢查，並停用標準的棄用警告。

## 缺點

* 一旦此功能公開，便無法再更改其設計。

## 替代方案

* 什麼都不做
* 將 `since` 欄位設為必填，並檢查其是否為單一版本號
* 要求 `reason` 或 `use` 其中一個欄位必須存在
* `reason` 可以支援 Markdown 格式
* 將 `reason` 欄位重新命名為 `note`，以更清楚地表達其更廣泛的用途。（**已完成！**）
* 新增一個 `note` 欄位，並將 `reason` 定義為具有特定含義的欄位，甚至可以預先定義一組有效的原因字串，類似 JEP277 目前的做法
* 新增一個 `use` 欄位，包含建議替代方案的純文字說明
* 新增一個 `use` 欄位，包含用於取代當前功能的函式、型別等的路徑。目前使用 rustc 私有功能時，人們會在 `reason` 欄位中描述替代方案，這顯然不是該欄位的原始用途
* 可選地，`cargo` 可以提供一種新的相依性類別：「doc-dependencies」，用於引入其他 crate 的說明文件以建立連結（這顯然不僅適用於棄用功能）

## 未解決的問題

* 我們現在應該引入哪些其他限制，以避免被可能存在缺陷的設計所綁定？
* `std` 函式庫是否可以／應該使用 `#[deprecated]` 擴充功能？
* 自行車棚問題：這些命名是否已足夠恰當？
