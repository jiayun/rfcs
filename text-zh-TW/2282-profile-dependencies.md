> 本文為 [RFC 2282](https://rust-lang.github.io/rfcs/2282-profile-dependencies.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: profile_dependencies
- Start Date: 2018-01-08
- RFC PR: [rust-lang/rfcs#2282](https://github.com/rust-lang/rfcs/pull/2282)
- Rust Issue: [rust-lang/rust#48683](https://github.com/rust-lang/rust/issues/48683)


## 摘要
[summary]: #summary

允許針對特定相依套件覆寫 profile 的鍵值，並提供一種在 `.cargo/config` 中設定 profile 的方式。

## 動機
[motivation]: #motivation

目前調整「除錯符號」、「除錯斷言」與「最佳化等級」等建置參數的「穩定」方式是編輯 Cargo.toml。

此檔案通常會被提交到版本控制中，因此對於許多專案來說，覆寫這些設定需要對其進行暫時性修改，感覺很像是一種權宜之計。此外，如果 Cargo 是由上層建置系統所呼叫（如 Firefox 的情況），這些變更可能會令人感到意外。

這也不允許太多的客製化。例如，當嘗試透過以 debug 模式建置來縮短編譯時間時，建置腳本也會以 debug 模式建置。對於像 bindgen 這類複雜的建置時期相依套件，這最終可能會大幅拖慢編譯速度。若能夠指定「以 debug 模式建置，但以 release 模式建置建置相依套件」就好了。此外，你的程式可能有一些不在關鍵路徑上使用的大型相依套件，若能要求僅對這些相依套件以 debug 模式執行，也會很方便。


## 指引層級說明
[guide-level-explanation]: #guide-level-explanation


目前，[Cargo 指南中有關於此的章節](http://doc.crates.io/manifest.html#the-profile-sections)。

我們在此基礎上補充，你可以透過 `profile.foo.overrides` 覆寫相依套件的設定：

```toml
[profile.dev]
opt-level = 0
debug = true

# the `image` crate will be compiled with -Copt-level=3
[profile.dev.overrides.image]
opt-level = 3

# All dependencies (but not this crate itself) will be compiled
# with -Copt-level=2 . This includes build dependencies.
[profile.dev.overrides."*"]
opt-level = 2

# Build scripts and their dependencies will be compiled with -Copt-level=3
# By default, build scripts use the same rules as the rest of the profile
[profile.dev.build_override]
opt-level = 3
```

此外，profile 可以列在 `.cargo/config` 中。建置時，cargo 會計算目前的 profile，若有變更則會執行全新的/乾淨的建置。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

在規則重疊的情況下，優先順序為：`overrides.foo` 優先於 `overrides."*"`，兩者均優先於 `build_override`。

因此，若你指定了 `build_override`，它不會影響任何同時作為建置相依套件和一般相依套件的套件的編譯。若你有：

```toml
[profile.dev]
opt-level = 0
[profile.dev.build_override]
opt-level = 3
```

而 `image` crate 同時是建置相依套件和一般相依套件，它將依照頂層的 `opt-level=0` 規則進行編譯。若你希望它依照 `build_override` 規則編譯，請使用一般的覆寫規則：

```toml
[profile.dev]
opt-level = 0
[profile.dev.build_override]
opt-level = 3
[profile.dev.overrides.image]
opt-level = 3
```

此衝突在交叉編譯時可能不會發生，因為屆時會編譯兩個獨立版本的 crate。（本 RFC 將是否處理此問題的決定留給實作者）

在不進行交叉編譯的情況下，無法在同一 profile 中讓相同的 crate 以不同模式分別作為建置相依套件和一般相依套件進行編譯。（這是 Cargo 目前的限制，但若能修復會很好）

簡言之，`build_override` 無法影響任何編譯進最終二進位檔的內容。

`cargo build --target foo` 若 `foo` 與某個 profile 的名稱相衝突則會執行失敗；因此請避免將 profile 命名成與可能的建置目標相同的名稱。

在工作區（workspace）中，`"*"` 將套用於所有「非」工作區成員的相依套件，你可以透過 `[profile.dev.overrides.membername]` 明確地套用到工作區成員。

`panic` 鍵無法在覆寫中指定，只能在 profile 的頂層指定。Rust 不允許將具有不同 `panic` 設定的 crate 連結在一起。

## 缺點
[drawbacks]: #drawbacks

這使 cargo 變得更複雜。

## 理由與替代方案
[alternatives]: #alternatives

這裡實際上有兩到三個關注點：

 - 用於設定各種 profile 鍵值的穩定介面（例如，`cargo rustc -- -Clto` 並不理想，且無法整合進 Cargo 的目標目錄）
 - 能夠對建置腳本使用不同 profile 的能力（通常是切換最佳化模式的能力；我認為大家對建置腳本中的 `-g` 沒那麼在乎）
 - 能夠對特定相依套件使用不同 profile 的能力

第一點可以透過穩定化 `cargo` 的覆寫參數來部分解決。這無法修復目標目錄的問題，但那可能不是主要顧慮。允許 profile 來自 `.cargo/config` 是另一個針對像 Firefox 這類使用案例的最小化解決方案，這些使用案例將 Cargo 包裝在另一個建置系統中。

第二點可以透過在 profile 中加入特定的 `build-scripts = release` 鍵來修復。

第三點則較難輕易修復，不過目前尚不清楚這是否是主要需求。

本提案的優點在於它能夠處理這三個關注點。不過，也可以針對不同功能分別引入獨立的 RFC。

一般而言，Cargo 有計劃透過讓其更加模組化來支援其他建置系統（這樣你就可以要求它提供建置計畫，然後自行執行）。此類建置系統將能夠自行提供覆寫 profile 的能力。目前尚不清楚一般 Rust 社群是否需要覆寫 profile 的能力。

## 未解決的問題
[unresolved]: #unresolved-questions

- 鍵名命名的自行車棚討論
- 目前的提案提供了一種方式來表達「特殊處理所有建置相依套件，即使它們同時也是一般相依套件」，但無法表達「特殊處理所有僅作為建置相依套件的套件」（這可以用 `!build_override` 之類的東西解決，但那樣既奇怪又笨重）
- 若能讓 crate 能夠「宣告」自己使用特定的 panic 模式（例如 `allow-panic=all` vs `allow-panic=abort`/`allow_panic=unwind`，預設為 `all`）就好了，這樣它們就可以假設某個 panic 模式，且 cargo 會拒絕以其他模式編譯它們
