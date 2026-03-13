> 本文為 [RFC 2678](https://rust-lang.github.io/rfcs/2678-named-custom-cargo-profiles.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `custom_named_cargo_profiles`
- Start Date: 2019-04-04
- RFC PR: [rust-lang/rfcs#2678](https://github.com/rust-lang/rfcs/pull/2678)
- Cargo Issue: [rust-lang/cargo#6988](https://github.com/rust-lang/cargo/issues/6988)

## 摘要
[summary]: #summary

本提案對 Cargo 所做的變更，是在現有五個預設 profile（`dev`、`release`、`test`、`bench`）之外，加入使用者自訂 profile 的能力。此範疇內亦希望減少最終輸出位置的混淆，並提升指定使用者自訂 profile 屬性的彈性。

## 動機
[motivation]: #motivation

過去為了提升 Cargo 在單次 `cargo build` 呼叫中各 crate 建置旗標彈性的提案，催生了 [RFC 2282](https://github.com/rust-lang/rfcs/blob/master/text/2282-profile-dependencies.md)，該 RFC 加入了在其中一個預設 profile 下變更特定 crate 屬性的彈性。然而，它並不允許完整自訂 profile 名稱定義，使其擁有自己的額外最終輸出。

動機可由一個明顯的範例說明——能夠輕鬆地在現有編譯模式之外，將所有東西置於自訂編譯模式下。

例如，假設我們經常需要比較普通的 release 建置與超優化的 release+LTO 建置，我們希望 Cargo 能有兩個獨立的 `target/` 目錄，例如 `target/release` 和 `target/release-lto`，讓二進位檔案與增量編譯分別管理。這樣我們就可以輕鬆地在兩種模式之間切換而不需付出額外代價。

以下是一個真實世界的使用者案例：[tikv/issue/4189](https://github.com/tikv/tikv/issues/4189)

## 導引層級說明
[guide-level-explanation]: #guide-level-explanation

實作本提案後，使用者可以用新名稱定義自訂 profile，前提是必須使用 `inherits` 鍵來繼承其他 profile 的屬性。

例如：

    [profile.release-lto]
    inherits = "release"
    lto = true

有效的 profile 名稱：不得為空，且只能使用字母數字字元或 `-` 或 `_`。

在各種 Cargo 指令中傳入 `--profile` 加上 profile 名稱，即可解析為自訂 profile。自訂 profile 繼承的 profile 中所指定的覆寫設定也會被繼承，且所有最終輸出預設可以輸出到不同目錄：

    $ cargo build
    $ cargo build --release
    $ cargo build --profile release-lto
    $ ls -l target
    debug release release-lto

若偵測到 `inherits` 循環，Cargo 會發出錯誤。在考慮繼承層級時，所有 profile 直接或間接地繼承自 `release` 或 `dev`。

這也影響其他 Cargo 指令：

* `cargo test` 同樣接受 `--profile`，但若未指定，則使用下方說明的預定義 `test` profile。
* `cargo bench` 同樣接受 `--profile`，但若未指定，則使用下方說明的預定義 `bench` profile。

### 對指令中 profile 使用的影響

`--all-targets` 所使用的混合 profile 仍然有效，只要未指定 `--profile`。

### 與 `--release` 的組合指定

目前，`--release` 基於向後相容性而繼續支援。

在同一次呼叫中同時使用 `--profile` 和 `--release` 會發出錯誤，除非 `--profile=release`。單獨使用 `--release` 等同於指定 `--profile=release`。

### 新的 `dir-name` 屬性

`target/` 下產生的部分路徑已形成事實上的「建置協定」，其中 `cargo` 作為更大型專案建置的一部分被呼叫。因此，為了保留現有行為，新增了一個 `dir-name` 屬性，若未指定，預設為 profile 的名稱。例如：

    [profile.release-lto]
    inherits = "release"
	dir-name = "lto"  # 輸出到 target/lto 而非 target/release-lto
    lto = true

* `dir-name` 屬性主要用於將 `bench` 和 `test` 的輸出導向各自的目錄：`target/release` 和 `target/debug`。這保留了現有行為。
* `dir-name` 屬性是唯一不透過繼承傳遞的屬性。
* 有效的目錄名稱：不得為空，且只能使用字母數字字元或 `-` 或 `_`。

### 跨平台編譯

在使用 profile 進行跨平台編譯時，將建立對應 `target/<platform-triple>/<dir-name>` 的路徑。

### 對預定義 profile 的處理

* `release` profile 保持不變，設定可如以往覆寫。
* `dev` profile 獲得 `dir-name = "debug"` 屬性，使其最終輸出到 `target/debug`，這是現有 Rust 開發者所預期的行為。這應加入 Cargo manifest 的官方文件中，讓使用者更清楚這個事實。
* 不允許使用 `debug` 作為 profile 名稱，並附帶警告說明應使用已建立的 `dev` 名稱。
* `bench` profile 預設為以下定義，以保留目前行為：

```
[profile.bench]
inherits = "release"
dir-name = "release"
```

* `test` profile 預設為以下定義，以保留目前行為：
```
[profile.test]
inherits = "dev"
dir-name = "debug"
```

* （即將推出的）`build` profile 預設為以下定義：

```
[profile.build]
inherits = "dev"
dir-name = "build"
debug = false
```

（注意：`build` profile 為實驗性功能，之後可能移除）

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 使用了「最終輸出」這個說法，因為 `target/` 下還有中間輸出，這些通常不是大多數 Cargo 使用者所關心的。然而，構成最終建置輸出的路徑，在 Cargo 的呼叫者之間形成了一種協定。本 RFC 擴展了這個協定，允許在更多目錄中輸出。

### Cargo 程式碼變更

在實作細節上，有各種硬式編碼的預定義 profile 參照需要移除。

`BuildConfig` 結構體目前有一個 `release` 布林值。實作上將以 `enum Profile {Dev, Release, Custom(String))` 型別的值取代它。

* `cargo/core/profiles.rs` 中的 `Profiles` 結構體目前硬式編碼了 `dev`、`release`、`test`、`bench`。這應改為基於 profile 名稱的 `BTreeMap`。預定義 profile 可先載入其中，再套用 `TomlProfile` 的覆寫。
* 類似地，`TomlProfiles` 將改為以 `BTreeMap` 儲存 profile。
* 需要根據 `inherits` 鍵的解析來計算 profile 的實際 `build_override`。
* 自訂建置腳本：為了相容性，目前傳遞給 `build.rs` 腳本的 `PROFILE` 環境變數，根據指定 profile 的 `inherits` 繼承關係設定為 `release` 或 `debug`，即使該 profile 不直接是 `release` 或 `dev`。

### Profile 名稱與目錄名稱排除

為防止 target 目錄下的名稱衝突，預定義的排除字串集合同時限制自訂 profile 名稱和 `dir-name`。例如，`package`、`build`、`debug`、`doc` 以及以 `.` 開頭的字串皆不允許使用。

## 缺點
[drawbacks]: #drawbacks

主要缺點是，如果未來有關 Cargo 工作流程的想法得以實作，可能會取代實作本 RFC 所帶來的好處，使得所增加的複雜性在事後看來變得不合理。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

考慮到上述提供的範例，還有其他方式可以達到相同結果。

### 直接 `cargo build` 旗標替代方案

如果比較最終建置輸出是主要需求，可以有一個替代方案：從命令列提供這些覆寫設定。例如，為 `cargo build` 加入 `--enable-lto` 旗標。搭配 `CARGO_TARGET_DIR` 使用，我們可以執行以下操作：


	$ cargo build --release
	$ CARGO_TARGET_DIR=target/lto cargo build --release --enable-lto

	$ ls -1 target/release/exe target/lto/release/exe
	target/release/exe target/lto/release/exe

這個替代方案的主要缺點是呼叫複雜度較高，且無法利用未來 target 目錄下的二進位快取實作（見「未來可能性」）。


### 工作區 `Cargo.toml` 自動產生

透過腳本在每次建置時產生工作區的 `Cargo.toml`，我們可以在不編輯受版本控制的檔案的情況下控制 `release` profile 的參數。除了建置時的複雜度外，這還有另一個缺點——例如，它會觸發與 `Cargo.lock` 的時間戳記比較，並造成不必要的更新。

### Cargo 工作流程

目前尚不清楚有關 [Cargo 工作流程](http://aturon.github.io/2018/04/05/workflows/)的想法何時會實現為允許類似功能的變更。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* `inherits` 關鍵字名稱的討論（Bikeshedding）。
* 是否應將使用者 profile 置於自己的 Toml 命名空間下？

例如：

	[profile.custom.release-lto]
    inherits = "release"
    lto = true

* 若是如此，`inherits` 關鍵字是否應能以不同方式參照自訂 profile 和預定義 profile？
* Profile 名稱在 `target/` 下可能與 rustc 目標名稱衝突。輸出目錄是否也應置於不同命名空間下，例如 `target/custom/release-lto`？
* 我們真的需要 `test`、`bench` 的預定義 profile 嗎？還是可以讓它們被淘汰？
* 是否值得將 `test` 和 `bench` 的輸出保留在 `target/debug` 和 `target/release` 中？這樣做可以節省編譯時間和空間。
* 若是如此，`dir-name` 關鍵字是否必要？另一個選擇是硬式編碼 `bench` 和 `test` 的輸出目錄分別為 `release` 和 `debug`，以保持目前行為。在實作「全域二進位快取」功能或每個工作區的 `target/.cache` 之前，這可能已足夠（[相關討論](https://github.com/rust-lang/cargo/pull/6577#issuecomment-459415283)）。

### Cargo 中現有的 `--profile` 參數

`check`、`fix` 和 `rustc` 指令透過 `--profile` 接受 profile 名稱。然而，這些只控制 `rustc` 的呼叫方式，與實際的 Cargo profile（無論是預定義還是自訂）並無直接關係。例如，`cargo rustc` 可以同時或分別接受 `--profile bench` 和 `--release`，結果相當令人困惑。如果我們繼續推進這個變更，也許值得移除這個參數以避免進一步的混淆，並以不同的方式提供類似的功能。


## 未來可能性
[future-possibilities]: #future-possibilities

本 RFC 提到了全域二進位快取。全域二進位快取可以位於 `target/.cache` 或使用者主目錄的 `.cargo` 下，供多個工作區共用。這可能進一步有助於在切換編譯旗標時減少編譯時間。

### 對 Cargo 「Finished」輸出的處理

目前，Cargo 建置完成時發出的 `Finished` 行令人困惑，有時與指定的 profile 沒有對應關係。我們可以藉此機會修改這一行的輸出，使其包含 profile 的名稱。

由於某些目標在其編譯過程中使用了超過一個 profile，我們可能需要選擇一種不同的方案，而非單純輸出所用主要 profile 的名稱。一個選項是為每個建置的目標輸出一行，簡潔地描述用於建置它的 profile，但在實作本 RFC 後，可能還有更好的選項值得考慮。
