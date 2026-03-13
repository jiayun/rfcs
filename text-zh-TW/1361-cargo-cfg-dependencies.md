> 本文為 [RFC 1361](https://rust-lang.github.io/rfcs/1361-cargo-cfg-dependencies.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2015-11-10
- RFC PR: [rust-lang/rfcs#1361](https://github.com/rust-lang/rfcs/pull/1361)
- Rust Issue: N/A

## 摘要
[summary]: #summary

透過沿用 Rust 現有的 `#[cfg]` 語法，改善 Cargo 中針對特定目標平台的依賴套件使用體驗。

## 動機
[motivation]: #motivation

目前在 Cargo 中，列出[針對特定目標平台的依賴套件][issue]相當麻煩。這只能透過列出完整的目標字串來完成，而無法使用 Rust 原始碼中更方便的 `#[cfg]` 標記。因此，一個僅用於 Windows 的依賴套件最終必須針對四個三元組定義：`{i686,x86_64}-pc-windows-{gnu,msvc}`，而且這樣的方式也無法向前相容！

[issue]: https://github.com/rust-lang/cargo/issues/1007

結果大多數 crate 最終無條件地依賴特定平台的套件，並依靠 crate 本身的 `#[cfg]` 來確保只在正確的平台上編譯。這種方式導致了過多的下載、過多的編譯，以及使用「不乾淨的方法」來處理平台特定依賴套件的整體問題。

本 RFC 提議沿用 Rust 本身所使用的熟悉語法來定義這些依賴套件。

## 詳細設計
[design]: #detailed-design

Cargo 中針對特定目標平台的依賴套件語法將擴展為不僅支援完整的目標字串，還支援 `#[cfg]` 運算式：

```toml
[target."cfg(windows)".dependencies]
winapi = "0.2"

[target."cfg(unix)".dependencies]
unix-socket = "0.4"

[target.'cfg(target_os = "macos")'.dependencies]
core-foundation = "0.2"
```

具體而言，如果此處列出的「target」以字串 `"cfg("` 開頭並以 `")"` 結尾，則視為特殊用法。如果不符合此條件，Cargo 將繼續將其視為不透明字串，並透過 `--target` 傳遞給編譯器（這是 Cargo 目前的行為）。

Cargo 將在 `cfg` 運算式內部實作自己的語法解析器，而不依賴編譯器本身。但語法將與編譯器目前相同：

```
cfg := "cfg(" meta-item * ")"
meta-item := ident |
             ident "=" string |
             ident "(" meta-item * ")"
```

與 Rust 相同，Cargo 將為 `ident(list)` 語法實作 `any`、`all` 和 `not` 運算子。最後缺少的部分是了解特定目標平台定義了哪些 `ident` 和 `ident = "string"` 值。為了獲取這些資訊，Cargo 將透過一個新的命令列旗標向編譯器查詢：

```
$ rustc --print cfg
unix
target_os="apple"
target_pointer_width="64"
...

$ rustc --print cfg --target i686-pc-windows-msvc
windows
target_os="windows"
target_pointer_width="32"
...
```

`--print cfg` 命令列旗標將把編譯器定義的所有內建 `#[cfg]` 指示詞輸出到標準輸出。每個 cfg 將單獨輸出一行，以便外部解析。Cargo 將在解析開始時呼叫一次（或兩次，若指定了明確的目標平台）編譯器，並使用這些鍵值對來執行正在建構的依賴圖中的 `cfg` 查詢。

## 缺點
[drawbacks]: #drawbacks

這不是對 Cargo 的向前相容擴展，因此這將破壞與舊版 Cargo 的相容性。如果一個 crate 是用支援此 `cfg` 語法的 Cargo 發布的，那麼無法理解 `cfg` 語法的 Cargo 將無法建置它。不過，registry 本身已準備好處理這種情況，因為「target」字串只是不透明的。

這可以透過以下幾種策略加以緩解：

1. 讓 crates.io 拒絕 `cfg` 語法，直到實作在穩定版 Cargo 上至少完整發布一個週期。應用程式、路徑依賴和 git 依賴仍然可以使用此語法，但 crates.io 無法立即利用它。
2. 希望保持相容性的 crates.io 上的 crate，可以暫緩使用此語法，直到實作在穩定版 Cargo 上至少完整發布一個週期。這意味著所有人都可以立即使用它，但建議「大型 crate」暫時推遲以維持相容性。
3. 讓 crates.io 在發布時改寫依賴套件。如果你發布一個帶有 `cfg(windows)` 依賴的 crate，crates.io 可以在內部儲存元資料時將其展開為所有符合 `cfg(windows)` 的已知三元組。這意味著使用 `cfg` 語法的 crate，只要它們作為 crates.io 的依賴套件使用，就能繼續與舊版 Cargo 相容。

為了方便實作，本 RFC 建議採用策略（1），以協助在不造成太多相容性或實作問題的情況下，讓此功能融入生態系統。

## 替代方案
[alternatives]: #alternatives

除了使用 Rust 的 `#[cfg]` 語法之外，Cargo 還可以支援其他選項，例如對目標字串進行模式匹配。例如，它可以接受類似以下的語法：

```toml
[target."*-pc-windows-*".dependencies]
winapi = "0.2"

[target."*-apple-*".dependencies]
core-foundation = "0.2"
```

雖然這比現今的實作更靈活，但不幸的是相對容易出錯，而且無法涵蓋所有可能的使用情境：

* 對字串進行匹配不一定能保證在未來持續穩健可靠。
* 這不支援否定和其他運算子，例如 `all(unix, not(osx))`。
* 這不支援像 `cfg(unix)` 這樣的元族群。

另一種可能的替代方案是讓 Cargo 提供預先定義的族群，例如 `windows` 和 `unix`，以及上述的模式匹配，但這最終只是在往 `#[cfg]` 已提供的功能領域靠攏，卻可能仍未完全達到。

## 未解決的問題
[unresolved]: #unresolved-questions

* 這並非 Cargo 中已知的唯一一個不向前相容的變更，因此最好將它們全部合併到一個 Cargo 發布版本中，而不是分散發布，但這是否應該因為這些想法而被阻擋？（注意：這些想法尚未形成 RFC）
