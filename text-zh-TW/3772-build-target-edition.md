> 本文為 [RFC 3772](https://rust-lang.github.io/rfcs/3772-build-target-edition.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `build-target-edition`
- Start Date: 2025-02-13
- RFC PR: [rust-lang/rfcs#3772](https://github.com/rust-lang/rfcs/pull/3772)
- Rust Issue: [rust-lang/cargo#15283](https://github.com/rust-lang/cargo/issues/15283)

## 摘要
[summary]: #summary

將 `lib.edition` 等欄位標記為棄用，改為僅設定 `package.edition`，並在下一個 Edition 中移除這些欄位。

## 動機
[motivation]: #motivation

Cargo 支援對每個建置目標個別設定 edition：
```toml
[package]
name = "foo"
edition = "2021"

[lib]
edition = "2015"

[[bin]]
name = "foo"
path = "src/main.rs"
edition = "2015"

[[example]]
name = "foo"
path = "examples/foo.rs"
edition = "2015"

[[test]]
name = "foo"
path = "tests/foo.rs"
edition = "2015"

[[bench]]
name = "foo"
path = "benches/foo.rs"
edition = "2015"
```

此功能原本的設計目的（[cargo#5661](https://github.com/rust-lang/cargo/issues/5661)）是：
- 逐個建置目標遷移至新 edition
- 針對不同 edition 編寫測試

然而在實際使用中，此功能似乎並不普遍。
我們搜尋了 crates.io 上每個套件最新的 `Cargo.toml` 檔案，
發現僅有 13 個套件使用此功能
（[zulip](https://rust-lang.zulipchat.com/#narrow/channel/246057-t-cargo/topic/Deprecate.20build-target.20.60edition.60.20field.3F/near/499047806)）：
- 4 個在唯一的建置目標上設定 `edition`，而非在 `package` 上設定
- 3 個是因為列舉了每個建置目標欄位，但在更新 `package.edition` 時忘記同步更新
- 3 個（+2 個 fork）有針對不同 edition 的測試
- 1 個的所有版本均已撤銷（yanked）

雖然這無法涵蓋在 Edition 遷移過程中暫時使用此功能的情況，
但根據我們的經驗以及觀察他人的做法，我們認為這種實踐並不常見。
事實上，逐個 lint 進行遷移的方式似乎更有益處
（[cargo#11125](https://github.com/rust-lang/cargo/issues/11125#issuecomment-2641119791)）。
Cargo 團隊也有一個懸而未決的問題，即應更側重於每個套件有多個建置目標，
還是側重於獨立的套件
（參見 [This Development-cycle in Cargo: 1.77](https://blog.rust-lang.org/inside-rust/2024/02/13/this-development-cycle-in-cargo-1-77.html#when-to-use-packages-or-workspaces)）。

此功能的缺點包括：
- 使用此功能有很大的摩擦，因為使用者必須明確列舉每個想要設定 `edition` 的建置目標，這通常還需要同時設定 `name` 和 `path`。
- 這導致了一些錯誤，使用者以為自己已完成 edition 遷移，實際上並沒有。
- 這是一個在擴充 Cargo 時容易被忽略的功能。
- Cargo 無法告知 `build.rs` 應為哪個 Edition 產生程式碼，因為它可能為數個 Edition 之一產生程式碼
  （[cargo#6408](https://github.com/rust-lang/cargo/issues/6408)）。
  一旦我們有了 [metabuild](https://github.com/rust-lang/cargo/issues/14903) 來將建置腳本委派給依賴項，這個問題將變得更加重要。
- 這使得 `cargo fmt` 等工具更難使用
  （[rustfmt#5071](https://github.com/rust-lang/rustfmt/pull/5071)），這些工具需要將一個檔案對應到其 edition，而這需要使用啟發式方法將一個 `.rs` 檔案與 `Cargo.toml` 關聯，再將其與特定的建置目標關聯。

## 指南級別說明
[guide-level-explanation]: #guide-level-explanation

文件更新：

### 設定目標

*摘自 [Cargo book](https://doc.rust-lang.org/cargo/reference/cargo-targets.html#configuring-a-target)*

...

```toml
[lib]
name = "foo"           # The name of the target.
path = "src/lib.rs"    # The source file of the target.
test = true            # Is tested by default.
doctest = true         # Documentation examples are tested by default.
bench = true           # Is benchmarked by default.
doc = true             # Is documented by default.
proc-macro = false     # Set to `true` for a proc-macro library.
harness = true         # Use libtest harness.
crate-type = ["lib"]   # The crate types to generate.
required-features = [] # Features required to build this target (N/A for lib).

edition = "2015"       # Deprecated, N/A for Edition 20XX+
```

...

#### `edition` 欄位

`edition` 欄位定義目標將使用的 [Rust edition]。若未指定，
預設為 `[package]` 的 [`edition` 欄位][package-edition]。

此欄位已棄用，且在 Edition 20XX+ 中不受支援。

### 遷移指南

*摘自 [Rust Edition Guide: Advanced migration strategies](https://doc.rust-lang.org/nightly/edition-guide/editions/advanced-migrations.html#migrating-a-large-project-or-workspace)*

#### 遷移大型專案或工作區

若遇到問題，您可以漸進式地遷移大型專案，以便讓整個過程更輕鬆。

在 [Cargo workspace] 中，每個套件各自定義其 edition，因此此流程自然地涉及一次遷移一個套件。

在 [Cargo package] 中，您可以一次遷移整個套件，或是逐個遷移個別的 [Cargo targets]。
例如，若您有多個二進位檔、測試和範例，您可以搭配 `cargo fix --edition` 使用特定的目標選擇旗標，僅遷移該目標。
預設情況下，`cargo fix` 使用 `--all-targets`。

*（移除了關於建置目標 `edition` 欄位的說明）*

#### 遷移巨集

...

若您有巨集，建議您確保有測試能完整覆蓋巨集的語法。您可能還想透過在多個 edition 的 crate 中匯入並使用這些巨集來進行測試，以確保它們在各處都能正常運作。
您可以在 doctests 中透過設定 [edition attribute](https://doc.rust-lang.org/stable/rustdoc/write-documentation/documentation-tests.html#attributes) 來完成此操作，
或是在您的工作區中為每個 edition 建立一個專用的測試套件。

若遇到問題，您需要閱讀本指南的相關章節，以了解如何修改程式碼以在所有 edition 中正常運作。

*（新增了一個先前未說明的測試策略）*

## 參考級別說明
[reference-level-explanation]: #reference-level-explanation

非 `None` 的 edition 將被視為棄用：
- Cargo 最終將顯示棄用訊息
  - 時機取決於是否需要等待 `[lints]` 對此進行控制
- 當 `package.edition` 設定為 Edition 20XX+ 時，若設定了 `<build-target>.edition` 欄位，將回報錯誤。

## 缺點
[drawbacks]: #drawbacks

- 這使得測試巨集更加困難，因為僅限於以下方式：
  - doctests
  - 建立套件僅為了定義測試

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 一個 Edition 欄位控制另一個

`package.edition` 與 `<build-target>.edition` 在清單格式本身中的確切語義尚未明確定義。

`package.edition` 的[文件](https://doc.rust-lang.org/cargo/reference/manifest.html#the-edition-field)說明：

> [它] 影響您的套件以哪個 Rust Edition 編譯

而 `<build-target>.edition` 的[文件](https://doc.rust-lang.org/cargo/reference/cargo-targets.html#the-edition-field)說明：

> [它] 定義目標將使用的 Rust edition

對於 Edition 2024，`<build-target>.proc_macro` 和 `<build-target>.crate_type` 的支援
是基於 `package.edition` 而非 `<build-target>.edition` 移除的。

透過讓 `package.edition` 影響 `<build-target>.edition`，
我們實際上是在表明 `package.edition` 影響清單格式，
而 `<build-target>.edition` 僅影響建置目標的原始碼。

## 先前技術
[prior-art]: #prior-art

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- Cargo 何時開始回報棄用訊息？
  - Cargo 目前缺乏對自身的 lint 控制（[cargo#12235](https://github.com/rust-lang/cargo/issues/12235)），我們可以等待此功能完成
  - 我們可以無條件地回報警告，但 Cargo 團隊傾向於避免在沒有不改變行為就能抑制的方式之前添加警告

## 未來可能性
[future-possibilities]: #future-possibilities

- 向 `build.rs` 回報 Edition 資訊
