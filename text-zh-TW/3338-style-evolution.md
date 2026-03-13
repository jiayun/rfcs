> 本文為 [RFC 3338](https://rust-lang.github.io/rfcs/3338-style-evolution.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: style-evolution
- Start Date: 2022-10-26
- RFC PR: [rust-lang/rfcs#3338](https://github.com/rust-lang/rfcs/pull/3338)
- Rust Issue: [rust-lang/rust#105336](https://github.com/rust-lang/rust/issues/105336)

## 摘要
[summary]: #summary

本 RFC 定義了一種透過 Rust 版本（edition）機制，在不破壞向後相容性的前提下，隨時間演進預設 Rust 程式碼風格的機制。

## 動機
[motivation]: #motivation

目前的 Rust 程式碼風格，如同 Rust 風格指南所定義並由 rustfmt 實作的，具有一定的穩定性預期。特別是，許多專案實作了持續整合的鉤子（hook）來驗證 Rust 程式碼的風格（例如使用 `cargo fmt --check`），而風格的更改不僅會破壞這些專案的 CI，還會造成不必要的變動。

本文件提議在不破壞向後相容性的情況下演進目前的 Rust 程式碼風格，方式是將風格演進與 Rust 版本綁定。Rust 2015、2018 或 2021 的程式碼將使用現有的預設風格。未來版本（Rust 2024 及以後）的程式碼可能使用新的風格版本（style edition）。

本 RFC 僅定義演進 Rust 風格的機制；本 RFC *不*定義任何具體的風格變更。未來的 RFC 或風格指南 PR 將定義未來的風格版本。本 RFC 不提議或定義任何特定的未來風格版本或其他格式化變更。

## 說明
[explanation]: #explanation

`rustfmt` 和 `cargo fmt` 將依照預設的 Rust 風格格式化程式碼。預設的 Rust 風格依 Rust 版本而異。（並非每個版本都會更改 Rust 風格，因此某些版本具有相同的預設風格；Rust 2015、2018 和 2021 都使用相同的預設風格。）

直接呼叫 `rustfmt` 時，會從其設定檔（`rustfmt.toml` 或 `.rustfmt.toml`）中的 `edition` 選項，或透過 `--edition` 命令列選項取得用於解析 Rust 程式碼的版本；`cargo fmt` 則從 `Cargo.toml` 中的 `edition` 選項取得版本，並將其傳遞給 `rustfmt`。預設情況下，`rustfmt` 和 `cargo fmt` 將使用與解析所用相同的 Rust 版本作為風格版本。

然而，在版本轉換過程中，專案可能希望分別提交以下兩件事的變更：1) 轉換到新的 Rust 版本，以及 2) 轉換到新的風格版本。將格式化變更保存在獨立的提交（commit）中，也有助於工具忽略該提交，例如使用 git 的 `blame.ignoreRevsFile`。

為了允許這種做法，`rustfmt` 也允許透過獨立的 `style_edition` 設定選項或 `--style-edition` 命令列選項直接設定風格版本。`style_edition` 或 `--style-edition` 若已設定，在風格方面將始終覆蓋 `edition` 或 `--edition`，但 `edition` 或 `--edition` 仍用於決定解析 Rust 程式碼的版本。

請注意，rustfmt 不一定支援所有 Rust 版本與風格版本的組合；特別是，它可能不支援使用與 Rust 版本相差超過一個步驟的風格版本。同樣地，rustfmt 無需在新風格版本中支援所有現有的設定選項。

新的風格版本最初將以 nightly 限定的方式引入，以便進行測試；此類 nightly 限定的版本在穩定版 rustfmt 中請求時將產生錯誤。Nightly 版本的風格版本可能會有所更改，不提供穩定性保證。新的風格版本將與對應的 Rust 版本同步穩定化。

風格指南的目前版本將描述最新的 Rust 版本。每個過去的獨特風格都將有對應的已封存版本的風格指南。請注意，已封存版本的風格指南不一定會記錄在該版本風格指南封存時尚不存在的較新 Rust 構件（construct）的格式化方式。然而，每個風格版本仍將格式化在該 Rust 版本中有效的所有構件，這些構件的風格將來自第一個後續提供該構件格式化規則的風格版本。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

我們可以建立一個完全獨立的設定機制，與版本無關。這會增加 rustfmt 的開發和測試負擔，且似乎不太可能提供相應的價值。這也會增加終端使用者的複雜性，他們將不得不理解兩個獨立的機制來處理向前相容性，並思考它們之間的差異。我們認為，既然我們提供的機制類似於版本機制，就應該讓使用者清楚了解它的運作方式與版本相似。

我們可以允許風格版本完全獨立於 Rust 版本進行變化。這將允許專案無限期地停留在舊風格版本上。然而，這將大幅增加格式化工具的開發和測試負擔，並需要就舊風格版本如何格式化在對應 Rust 版本中不存在的構件做出更複雜的決策。一般而言，雖然 Rust 版本機制允許專案停留在舊的 Rust 版本上，這樣做的專案同樣可以停留在對應的舊風格版本上，但風格版本機制的存在並不是為了在繼續使用更新的 Rust 版本的同時，*無限期地*停留在舊風格上。

我們可以省略風格版本的獨立設定，讓風格版本與 Rust 版本保持同步。這在開發和測試上會更容易，但意味著從一個版本轉換到另一個版本的專案將會有更大、更嘈雜的提交。

我們可以永遠保持 Rust 風格靜態不變，從不更改它。

我們可以在沒有向後相容性機制的情況下演進 Rust 風格。如果協作的開發者擁有不同版本的 Rust，這將導致儲存庫中的不斷變動，並會破壞用於檢查格式化的持續整合檢查。

## 先前技術
[prior-art]: #prior-art

Rust 版本機制本身作為先前技術，nightly 功能在穩定化之前仍可能更改的機制亦然。

`rustfmt` 有一個仍不穩定的選項 `version = "Two"`，可以選擇加入新的格式化方式，但此選項所做的確切變更並未記錄在文件中。

`rustfmt` 的穩定性保證記錄在 [RFC 2437](https://github.com/rust-lang/rfcs/pull/2437/) 中。

## 未來可能性
[future-possibilities]: #future-possibilities

Rust 2024 或未來版本的 Rust 風格的實際變更。
