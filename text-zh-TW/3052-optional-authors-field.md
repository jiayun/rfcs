> 本文為 [RFC 3052](https://rust-lang.github.io/rfcs/3052-optional-authors-field.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## RFC：將 authors 欄位改為選填

- Feature Name: `optional_authors_field`
- Start Date: 2021-01-07
- RFC PR: [rust-lang/rfcs#3052](https://github.com/rust-lang/rfcs/pull/3052)
- Rust Issue: [rust-lang/rust#83227](https://github.com/rust-lang/rust/issues/83227)

## 摘要
[summary]: #summary

本 RFC 提議將 `Cargo.toml` 的 `package.authors` 欄位改為選填。本 RFC 也提議阻止 Cargo 自動填入該欄位，允許在不包含該欄位的情況下將 crate 發布至 crates.io，並避免在 crates.io 和 docs.rs 的 UI 上顯示其內容。

## 動機
[motivation]: #motivation

crates.io registry 不允許使用者更改已發布版本的內容：這非常有助於確保正常運作的建置不會在未來中斷，但這也帶來一個不幸的副作用，即無法更新 `Cargo.toml` 的 `package.authors` 欄位中定義的 crate 作者清單。

當人們改名或想從網際網路上移除自己的名字時，這個問題尤為棘手。目前 crates.io 團隊除了完全刪除受影響的 crate 或版本外，沒有其他辦法來處理此問題。我們不會輕易這麼做，但已有少數案例迫使我們採取了這種措施。

隨著專案規模的擴大，該欄位的內容也容易變得難以維護，一些專案要麼只是填入「$PROJECT 開發者」讓欄位形同虛設，要麼只列出原始作者而未提及其他主要貢獻者。

## 使用者指南說明
[guide-level-explanation]: #guide-level-explanation

crates.io 將允許在不包含 `package.authors` 欄位的情況下發布 crate，並且將停止在其 UI 中顯示該欄位的內容（目前的所有者仍然會顯示）。docs.rs 也會以 crate 所有者的資訊來取代該資料。

`cargo init` 在執行命令時將停止預先填入該欄位，並且預設的 `Cargo.toml` 中將不再包含該欄位。如果 crate 作者希望，仍然可以在發布前手動加入該欄位。

目前依賴該欄位存在的 crate（例如透過讀取 `CARGO_PKG_AUTHORS` 環境變數）將需要處理欄位不存在的情況（例如從使用 `env!` 巨集改為使用 `option_env!`）。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 的實作橫跨 Rust 專案的多個部分：

### Cargo

Cargo 在執行 `cargo init` 時將停止擷取目前使用者的姓名和電子郵件地址，並且不再將該欄位包含在 `Cargo.toml` 的預設範本中。

### crates.io

crates.io 將允許在不含該欄位或欄位為空的情況下發布版本。Web UI 將移除作者區塊，但保留目前的所有者區塊。

API 將繼續在目前包含該欄位的所有端點中回傳 `authors` 欄位，但該欄位將始終為空（即使 crate 作者手動添加了資料也是如此）。資料庫轉儲（database dumps）也將停止包含該欄位。

### docs.rs

docs.rs 將在其 UI 中以目前所有者的資訊取代作者資訊。

## 缺點
[drawbacks]: #drawbacks

Cargo 目前透過 `CARGO_PKG_AUTHORS` 向 crate 提供作者資訊，某些 crate（例如 `clap`）會使用這些資訊。將 authors 欄位改為選填，將要求 crate 在沒有該欄位的專案中仍能正常運作時，必須處理欄位缺失的情況。

本 RFC 將使第三方工具查詢已發布至 crates.io 的 crate 作者資訊變得更加困難。

在設計上，本 RFC 不鼓勵添加允許查詢歷史 crate 作者的元資料，並使取得此類資訊變得更加困難。在某些情況下，crate 作者可能希望保留這些資訊。在本 RFC 之後，希望顯示非目前 crate 所有者的歷史作者的 crate 作者，將必須以其他方式呈現這些資訊。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

本 RFC 大幅減少了與更改 authors 欄位中姓名相關的問題，因為現在人們必須主動選擇添加這些資料，而非預設就包含在其中。

我們可以什麼都不做，但這將增加 crates.io 團隊的支援負擔，並導致更多 crate 因此問題而從 registry 中移除。

## 先前藝術
[prior-art]: #prior-art

* **JavaScript：** `package.json` 有一個選填的 `authors` 欄位，但不是必填，互動式 `npm init` 命令也不會預先填入該欄位，預設留空。npm Web UI 不顯示該欄位的內容。
* **Python：** `setup.py` 不要求 `authors` 欄位。PyPI Web UI 在欄位存在時會顯示其內容。
* **Ruby：** `*.gemspec` 要求填寫 `authors` 欄位，RubyGems Web UI 會顯示其內容。
* **PHP：** `composer.json` 有一個選填的 `authors` 欄位。雖然不是必填，但互動式 `composer init` 命令允許您選擇是否根據目前環境預先填入，或略過該欄位。Packagist Web UI 不顯示該欄位的內容。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 我們應該如何處理已發布 crate 中的元資料？

## 未來可能性
[future-possibilities]: #future-possibilities

`package.authors` 欄位可能在未來版次（edition）中被棄用並移除。

未來的 RFC 可以提議將可能受益於可變性的元資料欄位從 `Cargo.toml` 和 crate tarball 中分離出來，允許在不發布新版本的情況下進行更改。此類 RFC 也應提議一種標準化的方式來更新和發布所提取的元資料。
