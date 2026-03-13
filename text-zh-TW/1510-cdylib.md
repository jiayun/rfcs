> 本文為 [RFC 1510](https://rust-lang.github.io/rfcs/1510-cdylib.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2016-02-23
- RFC PR: [rust-lang/rfcs#1510](https://github.com/rust-lang/rfcs/pull/1510)
- Rust Issue: [rust-lang/rust#33132](https://github.com/rust-lang/rust/issues/33132)

## 摘要
[summary]: #summary

新增一個編譯器接受的 crate 類型，稱為 `cdylib`，對應於從 Rust 動態函式庫匯出 C 介面的使用情境。

## 動機
[motivation]: #motivation

目前編譯器支援兩種生成動態函式庫的模式：

1. 第一種動態函式庫的形式是為了在後續編譯中重複使用。這種函式庫會公開所有 Rust 符號、動態連結到標準函式庫等。我將此模式稱為 **rdylib**，因為它是一個 Rust 動態函式庫，供 Rust 程式使用。
2. 另一種動態函式庫的形式是為了將 Rust 應用程式嵌入到其他程式中。目前與前一種動態函式庫的唯一差異，在於它傾向靜態連結到其他 Rust 函式庫（將它們打包在內）。我將此稱為 **cdylib**，因為它是一個匯出 C API 的 Rust 動態函式庫。

這兩種動態函式庫各有其明確的使用情境。舉例來說，rdylib 被編譯器本身用來實作外掛程式，而 cdylib 則用於需要從其他語言或應用程式動態載入 Rust 的場合。

然而，目前功能的比重稍微過度偏向使用頻率較低的 rdylib。實際上，由於 Rust 預設採用靜態連結且 ABI 不穩定，rdylib 的使用相當罕見。不過它們強加了許多對 cdylib 來說並不必要的要求：

* 所有動態函式庫都包含元資料（metadata）。但若您只是將 Rust 載入到其他地方，根本不需要這些元資料！
* 動態函式庫會公開*可達（reachable）*的符號，但若您是將 Rust 載入到其他地方，如同可執行檔一樣，只有*公開（public）*的非 Rust ABI 函式需要被匯出。這可能導致 Rust 動態函式庫的物件大小不必要地膨脹，並因為無法得知某函式實際上是私有的而錯失最佳化的機會。
* 我們無法對 dylib 執行 LTO，因為它們是作為最終產品使用，而非像 (1) 那樣的中間產物。

本 RFC 的目的是透過新增一個 crate 類型來解決上述缺點，以代表使用頻率較低的動態函式庫形式（rdylib）。

## 詳細設計
[design]: #detailed-design

編譯器將接受一個新的 crate 類型 `cdylib`，可透過命令列參數 `--crate-type cdylib` 或 crate 屬性 `#![crate_type = "cdylib"]` 來指定。此 crate 類型在概念上對應於上述 cdylib 的使用情境，而現有的 `dylib` crate 類型將繼續對應於上述 rdylib 的使用情境。請注意，這兩種 crate 類型的實際輸出產物（檔案、檔名等）將保持相同。

這兩種格式在動機一節所列的部分會有所不同，具體如下：

* **元資料** — rdylib 將在函式庫中包含一個元資料區段，而 cdylib 則不包含。
* **符號可見性** — rdylib 將如同 rlib 一樣公開所有符號，cdylib 則如同可執行檔一樣公開符號。這意味著 `pub fn foo() {}` 將不會是一個匯出符號，但 `#[no_mangle] pub extern fn foo() {}` 將會是一個匯出符號。請注意，編譯器也可以自行傳遞額外的連結器旗標，主動隱藏已連結函式庫中匯出的 Rust 符號。
* **LTO** — rdylib 將禁用 LTO，而 cdylib 則啟用 LTO。
* **連結方式** — rdylib 預設會動態連結到彼此，例如標準函式庫預設將以動態方式連結。另一方面，cdylib 則預設將所有 Rust 相依套件靜態連結。

## 缺點
[drawbacks]: #drawbacks

Rust 那短暫且定義不明確的「連結模型」……確實……定義不明確且短暫。本 RFC 是該模型的延伸，但對一個定義不清的事物進行延伸是難以推理的。因此，此輸出格式與其使用場合之間可能存在無法預見的交互影響。

## 替代方案
[alternatives]: #alternatives

* 本 RFC 最初提議新增一個新的 crate 類型 `rdylib`，而非新增 `cdylib`。現有的 `dylib` 輸出類型將被重新詮釋為 cdylib 的使用情境。然而，這不幸地是一個破壞性變更，並且需要在 Cargo 中為外掛程式制定一個相當複雜的過渡計劃。最終，為了「cdylib 可能才是您想要的」這個好處而付出如此代價，似乎並不值得。

## 未解決的問題
[unresolved]: #unresolved-questions

* 現有的 `dylib` 格式是否應被視為不穩定？（是否應要求使用 nightly 編譯器？）Rust 動態函式庫的使用情境如此有限且多變，我們或許應該預設限制其存取。
