> 本文為 [RFC 2841](https://rust-lang.github.io/rfcs/2841-export-executable-symbols.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: export-executable-symbols
- Start Date: 2019-12-28
- RFC PR: [rust-lang/rfcs#2841](https://github.com/rust-lang/rfcs/pull/2841)
- Rust Issue: [rust-lang/rust#84161](https://github.com/rust-lang/rust/issues/84161)

## 摘要
[summary]: #summary

新增一個編譯器旗標 `-C export-executable-symbols`，使可執行檔能夠匯出符號，而不僅限於動態函式庫。

## 動機
[motivation]: #motivation

Java 和 C# 無法靜態連結 C/Rust 程式碼。這兩者的原生互通解決方案都需要動態函式庫的符號。如果讓它們的可執行檔呼叫你的動態函式庫，這沒有問題；但如果你想讓 Rust 可執行檔載入 JVM 實例，並讓 JVM 回呼你的可執行檔，就會遇到問題。你可能希望這樣做的原因包括：

* 在同一個行程中載入多個語言執行環境（Rust + C# + Java + Lua？只有其中一個能作為進入點的可執行檔……）
* 當語言執行環境缺失時顯示友好的錯誤訊息（甚至提供下載連結！）
* [透過 cargo test 測試 Java/Rust 互通性（使用 `#[test]`）](https://github.com/MaulingMonkey/jerk/blob/04250c9d1b6ccc292eb27663f70919345c31007f/example-hello-world-jar/src/Global.rs)

針對最後一個情況，我
[手動匯出](https://github.com/MaulingMonkey/jerk/blob/04250c9d1b6ccc292eb27663f70919345c31007f/example-hello-world-jar/exports.def)
可執行檔符號，透過
[LINK](https://github.com/MaulingMonkey/jerk/blob/04250c9d1b6ccc292eb27663f70919345c31007f/example-hello-world-jar/build.rs#L4)。
這種方式既醜陋又脆弱，而 rustc
[早已知道](https://github.com/rust-lang/rust/blob/a916ac22b9f7f1f0f7aba0a41a789b3ecd765018/src/librustc_codegen_ssa/back/linker.rs#L706-L717)
如何自動完成這件事，能跨更多平台且效果更好。

## 教學等級說明
[guide-level-explanation]: #guide-level-explanation

https://doc.rust-lang.org/rustc/codegen-options/index.html 可以加入：

```md
## export-executable-symbols

此旗標使 `rustc` 從可執行檔匯出符號，如同它們是動態函式庫一樣。

你可以用此旗標讓 JVM 或 MSCLR 在將其執行環境嵌入你的 Rust 可執行檔時，
從 Java/C# 回呼你的 Rust 程式碼。
```

`rustc -C help` 可以加入：

```
    -C    export-executable-symbols -- export symbols from executables, as if they were dynamic libraries.
```

我的 Java 互通
[快速入門](https://github.com/MaulingMonkey/jerk/blob/master/Readme.md#quick-start)
會開始建議在 `.cargo/config` 中加入：

```toml
[build]
rustflags = ["-C", "export-executable-symbols"]
```

## 參考等級說明
[reference-level-explanation]: #reference-level-explanation

在技術層面，這只需在對可執行檔呼叫 `fn export_symbols` 時，防止使用 MSVC 或 GNU 連結器後端的提前中止即可。其他連結器後端（EmLinker、WasmLd、PtxLinker）本來就沒有這個提前中止的邏輯，因此不受影響。

## 缺點
[drawbacks]: #drawbacks

* 選項膨脹
* 在極度平台特定的程式碼中，支援小眾使用情境的維護負擔

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

這個方案*非常*簡單易於實作，充分利用現有程式碼來完成其原本設計的功能，且缺點極少。

替代方案：

- 無條件從可執行檔匯出符號，而不引入新的編譯器旗標。
- 引入 crate 層級的屬性而非編譯器旗標（`#![export_all_symbols]`？`#![export_symbols]`？）。
- 另外再寫一個 cargo 子命令來安裝/記憶，以用於互通性測試，而不是使用 cargo test。
- 將互通性測試完全作為整合測試撰寫，放在獨立的 crate 中，讓其以動態函式庫形式載入被測 crate。
- 繼續濫用 LINK，撰寫工具透過建置腳本自動生成 .def 檔——可能藉由讀取其他工具的中繼資料。
- 使用 nightly 的 link-args 替代 LINK，但仍需撰寫 .def 生成器。
- 記得在每次 `cargo test` 之前手動 `cargo build` 一份動態函式庫版本的 crate，然後載入該版本。
  （這樣在同一個單元測試行程中還會加入所有函式和靜態變數的第二份副本！）

## 先前技術
[prior-art]: #prior-art

C 和 C++ 編譯器已經可以透過 `__declspec(dllexport)` 標註來完成這件事。大多數人不太會注意到它，不論好壞。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 這個名稱適合嗎？
- 是否應該更通用，在 `limit_rdylib_exports` 或 `crate_type == ProcMacro` 時也匯出？

## 未來可能性
[future-possibilities]: #future-possibilities

我們可以引入新的原始碼標註 `#[export]`。為了與目前行為向後相容，`#[no_mangle]` 的符號可以預設匯出——並可能透過 `#[export(false)]` 停用。這樣就能減少將此編譯器/連結器行為變更隱藏在編譯器旗標或 crate 標註後面的需求。

也許還有其他選項可以控制哪些符號被匯出？不過我擔心這樣會讓 rustc 變成另一個連結器腳本的實作，所以或許還是算了。

我本身在更廣泛的語言生態系統中，會基於此功能進一步改善 Java/Rust 互通與測試，最終目標是為 Rust 提供更完善的 Android API 支援。許多 API 僅透過 Java 公開，而我希望這些 API 能以安全且健全的方式被使用。
