> 本文為 [RFC 3180](https://rust-lang.github.io/rfcs/3180-cargo-cli-crate-type.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## RFC：Cargo `--crate-type` CLI 引數

- Feature Name: `cargo_cli_crate_type`
- Start Date: 2021-10-07
- RFC PR: [rust-lang/rfcs#3180](https://github.com/rust-lang/rfcs/pull/3180)
- Tracking Issue: [rust-lang/cargo#10083](https://github.com/rust-lang/cargo/issues/10083)

## 摘要
[summary]: #summary

新增在 `cargo rustc` 中提供 `--crate-type <crate-type>` 引數的功能。其效果與在 `Cargo.toml` 中加入 `crate-type` 相同，且優先級高於該處所指定的任何值。

[先前的實作 PR](https://github.com/rust-lang/cargo/pull/8789)

## 動機
[motivation]: #motivation

一個 crate 可以在 `Cargo.toml` 的 manifest 中宣告要產生何種編譯產物。然而，有時候 crate 的*使用者*（相對於作者）會希望更改所產生的產物。

某些 crate 可能同時提供 Rust API 和選擇性的 C API，[hyper](https://github.com/hyperium/hyper) crate 便是一個現有的例子。大多數使用 Rust API 的使用者只需要 `rlib`，因此強制同時編譯 `cdylib` 是一種浪費。這在跨平台編譯時將此類 crate 作為依賴項引入，或與 `-C prefer-dynamic` 搭配使用時，也可能導致問題（[範例](https://github.com/rust-lang/rust/issues/82151)）。

另一個使用情境是在不同平台（例如 iOS、Android、WASM）之間共用函式庫。iOS 需要靜態連結（`staticlib`）[[1]](https://github.com/rust-lang/cargo/issues/4881#issuecomment-732751642)、[[2]](https://github.com/rust-lang/rust/pull/77716)，Android 和 WASM 需要動態連結（`cdylib`），而在 Rust 中作為依賴項使用時則需要 `rlib`。

最後，能夠選擇特定的 crate 類型，在已知目標平台的情況下，也能縮短建置時間。

## 入門說明
[guide-level-explanation]: #guide-level-explanation

當使用者以 `cargo rustc` 建置函式庫時，可以提供 `--crate-type` 引數來調整所編譯的 crate 類型。該引數可以使用任何也能在 `Cargo.toml` 中列出的值。

一些範例：

```shell
cargo rustc --crate-type staticlib

cargo rustc --crate-type cdylib --features ffi
```

## 參考說明
[reference-level-explanation]: #reference-level-explanation

Cargo 將新增一個命令列引數 `--crate-type`。它必須提供一個以逗號分隔、包含 1 個或多個 crate 類型的清單，允許的值與可[在 manifest 中提供](https://doc.rust-lang.org/cargo/reference/cargo-targets.html#the-crate-type-field)的值相同。

此引數將加入至 `cargo rustc`。

與現有的 `crate-type` manifest 屬性相同，這僅在建置 `lib` 或 `example` 時有效。

如果 manifest 包含一個清單，且使用者提供了此新的命令列引數，則命令列引數的值將覆蓋 manifest 中的內容。例如：

```toml
[lib]
crate-type = ["lib", "staticlib", "cdylib"]
```

```shell
cargo rustc --crate-type staticlib
```

這將只產生 `staticlib` 格式的輸出，忽略 manifest 中的其他值。

## 缺點
[drawbacks]: #drawbacks

不採用此方案的常見理由在此同樣適用：

- 額外的功能意味著更多需要維護的範疇，以及更多出現 bug 的可能性。
- Cargo 團隊已十分忙碌，不適合再提出新功能的要求。不過在此情況下，實作已經寫好了。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

這讓終端使用者能夠直接控制編譯過程，而不必依賴 crate 作者在 `Cargo.toml` 中所設定的內容。

此提案的一個替代細節是，讓指定 `--crate-type` 的行為變為*追加*到 `Cargo.toml` 的清單中，而非覆蓋它。然而，終端使用者仍然有覆蓋的需求，因此需要額外的引數，例如 `--no-default-crate-type`。覆蓋的方式對使用者而言感覺是更簡單易懂的解決方案。

為不同目標編譯 Rust，尤其是以與 C 相容的方式，需要更完善的支援。若不採用此方案，這個痛點將持續存在，不利於以 Rust 取代 C 來撰寫函式庫的推廣。

## 先例
[prior-art]: #prior-art

Cargo 中已有幾個類似的功能：

- `--target`：建置 crate 時，使用者可以指定編譯輸出的目標架構。若未指定，則預設為宿主機架構。
- `--features`：使用者在以 `cargo build` 直接建置 crate 時，可以指定要啟用的功能清單。`Cargo.toml` 可以提供一組預設要編譯的功能。這與其他先例不同，因為指定 `--features` 會*追加*到預設值，而非*覆蓋*它。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

**使用者是否應能夠設定依賴圖中_所有_ crate 的 crate-type？**

當此功能最初被提出時，[有人建議](https://github.com/rust-lang/cargo/pull/8789#issuecomment-713161246)使用者可能希望同時設定許多依賴項，而不只是頂層 crate。本 RFC 不提議如何解決此問題，但主張這可以安全地視為超出範疇。

首先，這樣的功能規模大得多，而且在 Cargo *內部*也沒有透過命令列引數設定其他依賴項的先例。設計此功能需要更多的心力，目前似乎也沒有足夠的資源來探索。

此外，本 RFC 所提議功能的小規模並不妨礙日後探索並加入更大的設計。要找到為其他依賴項指定設定引數的方法，很可能也需要適用於現有的 `--features` 引數。因此，這並非一個「不可逆」的決定，我們不需要在解決這個問題之前停止修復這個特定的痛點。

## 未來可能性
[future-possibilities]: #future-possibilities

此命令列引數在未來可能對其他 `cargo` 命令也有用。本 RFC 從保守的範圍開始。

讓 crate 的「feature」啟用不同的 crate-type 或許也有其價值，例如 `--features ffi` 啟用 `--crate-type cdylib`。
