> 本文為 [RFC 3516](https://rust-lang.github.io/rfcs/3516-public-private-dependencies.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `public_private_dependencies`
- Start Date: 2023-10-13
- Prior RFC PR: [rust-lang/rfcs#1977](https://github.com/rust-lang/rfcs/pull/1977)
- Pre-RFC: [Pre-RFC: Superseding public/private dependencies](https://internals.rust-lang.org/t/pre-rfc-superseding-public-private-dependencies/19708)
- RFC PR: [rust-lang/rfcs#3516](https://github.com/rust-lang/rfcs/pull/3516)
- Rust Issue: [rust-lang/rust#44663](https://github.com/rust-lang/rust/issues/44663)

## Summary
[summary]: #summary

為 crate 的依賴項引入公開/私有的區別。

注意：本 RFC 取代 [RFC 1977]。自該 RFC 獲批以來，情況已發生了足夠多的變化，我們認為有必要重新廣泛徵詢意見，而不是僅透過追蹤 issue 來處理決策。
- [RFC 1977] 撰寫於 Edition、`cfg` 依賴項及套件重新命名功能出現之前，這些功能都可能影響它
- resolver 的變更是 [RFC 1977] 的重要組成部分，但對此存在疑慮，我們認為最好將其解耦，以便提供更快的穩定化路徑

注意：本 RFC 中參考了 2024 Edition，但這只是一個佔位符，代表穩定化後下一個發布的 Edition。

## Motivation
[motivation]: #motivation

自 Rust 1.0 以來，crate 生態系統已大幅擴展。隨之而來，依賴項的一些使用模式對 Cargo 和 Rust 現有的依賴項宣告系統提出了挑戰。最常見的問題是 crate `A` 依賴另一個 crate `B`，但來自 crate `B` 的某些型別透過 crate `A` 的 API 暴露出來。

- 語意化版本 (semver) 相容性脆弱，因為 `A` 可能並非有意暴露 `B`，例如當為了方便在 `A` 的實作中使用 `?` 而添加 `impl From<B::error> for AError` 時。
- 在自行託管文件時，你可能希望同時為所有公開依賴項渲染文件
- 在執行 `cargo doc` 時，使用者可能希望[為可存取的依賴項渲染文件](https://github.com/rust-lang/cargo/issues/2025)，[而不需要為不可存取的依賴項付出代價](https://github.com/rust-lang/cargo/issues/4049)
- 在對 semver 相容性進行 lint 時，[沒有足夠的資訊來推論依賴項](https://github.com/obi1kenobi/cargo-semver-checks/issues/121)

本 RFC 未處理此情境的相關問題：
- 當使用者直接依賴 `A` 和 `B`，但對 `B` 的版本要求與 `A` 對 `B` 的版本要求在 semver 上不相容時，錯誤訊息較差。
  - 請參閱[依賴項可見性與 resolver](#rationale-and-alternatives) 了解排除此問題的原因。
- 透過不要求統一私有依賴項，來允許互斥功能或過度受限的版本要求。
  - 私有依賴項本身不足以解決此問題
  - 可能有更好的替代方案，例如 [Pre-RFC: Mutually-exclusive, global features](https://internals.rust-lang.org/t/pre-rfc-mutually-excusive-global-features/19618)
- 透過複製依賴項而非統一功能特性來協助檢查缺失的功能特性宣告
  - 請參閱[缺失功能特性宣告檢查](#future-possibilities)

## Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

以一個簡單的人工範例說明：
```toml
[package]
name = "diagnostic"
version = "1.0.0"

[dependencies]
serde = { version = "1", features = ["derive"] }
serde_json = "1"
```
```rust
#[derive(Clone, Debug, PartialEq, Eq, serde::Deserialize, serde::Serialize)]
pub struct Diagnostic {
    code: String,
    message: String,
    file: std::path::PathBuf,
    span: std::ops::Range<usize>,
}

impl std::str::FromStr for Diagnostic {
    type Err = serde_json::Error;

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        serde_json::from_str(s)
    }
}
```

依賴項 `serde` 和 `serde_json` 都是公開依賴項，這意味著它們的型別在公開 API 中被引用。這隱含著對這些依賴項進行 semver 不相容升級，對此套件來說是一個破壞性變更。

透過本 RFC，在 2024 之前的 Edition 中，你可以在 manifest 中添加 `lints.rust.exported_private_dependencies = "warn"`，rustc 將警告說 `serde` 和 `serde_json` 是公開 API 中的私有依賴項。在 2024+ Edition 中，這將是一個錯誤。

若要以 semver 相容的方式解決此警告，需要將兩個依賴項都宣告為公開：
```toml
[package]
name = "diagnostic"
version = "1.0.0"

[dependencies]
serde = { version = "1", features = ["derive"], public = true }
serde_json = { version = "1", public = true }
```
對於 Edition 遷移，`cargo fix` 將查找警告碼並將這些依賴項標記為 `public`。

然而，在本範例中，在公開 API 中暴露 `serde_json` 是一個疏忽。請注意，從公開 API 中移除它是一個 semver 不相容的變更。
```toml
[package]
name = "diagnostic"
version = "1.0.0"

[dependencies]
serde = { version = "1", features = ["derive"], public = true }
serde_json = "1"
```
```rust
#[derive(Clone, Debug, PartialEq, Eq, serde::Deserialize, serde::Serialize)]
pub struct Diagnostic {
    code: String,
    message: String,
    file: std::path::PathBuf,
    span: std::ops::Range<usize>,
}

impl std::str::FromStr for Diagnostic {
    type Err = Error

    fn from_str(s: &str) -> Result<Self, Self::Err> {
        serde_json::from_str(s).map_err(Error)
    }
}

pub struct Error(serde_json::Error);
```

如果你隨後對 `diagnostic` 有一個公開依賴項，那麼 `serde` 將自動被視為你的公開依賴項。

有時，某些公開依賴項實際上是私有的。以舊版本的 `clap` 中的這段程式碼為例：
```rust
#[doc(hidden)]
#[cfg(feature = "derive")]
pub mod __derive_refs {
    #[doc(hidden)]
    pub use once_cell;
}
```
由於 proc-macro 只能保證命名空間 `clap` 是可存取的，`clap` 必須重新匯出生成程式碼在執行時所需的任何功能。作為處理此問題的最後手段，使用者可以允許該錯誤：
```rust
#[doc(hidden)]
#[allow(exported_private_dependencies)]
#[cfg(feature = "derive")]
pub mod __derive_refs {
    #[doc(hidden)]
    pub use once_cell;
}
```
類似的情況是 pub-in-private（私有中的公開）：
```rust
mod private {
    #[allow(exported_private_dependencies)]
    pub struct Foo { pub x: some_dependency::SomeType }
}
```
雖然這可以透過將可見性降低至 `pub(crate)` 來解決。

我說「最後手段」是因為在大多數其他情況下，使用者最好透過包裝 API 來解決，而像型別別名中的 `impl Trait`（如果我們有的話）這樣的功能特性將對此有所幫助。

## Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

### rustc

對編譯器的主要變更是接受 Cargo 傳遞的 `--extern` 旗標上的新修飾符，將其標記為私有依賴項。此修飾符將被稱為 `priv`（例如 `--extern priv:serde`）。編譯器隨後會在遇到作為 `public` 暴露的私有依賴項時發出 lint `exported-private-dependencies`。

`exported-private-dependencies` 對於 2024 之前的 Edition 預設將是 `allow`。它將是 `rust-2024-compatibility` lint 群組的成員，以便 `cargo fix --edition` 自動處理它。在 2024 Edition 中，此 lint 將是 `deny`。

在某些情況下，可能需要允許私有依賴項成為公開 API 的一部分。在這種情況下，可以使用 `#[allow(exported_private_dependencies)]` 來允許此行為。這在與 `#[doc(hidden)]` 和其他現有技巧配合使用時特別有用。這很可能在 Rust 本身的 `libcore` 和 `libstd` 更複雜的關係中也是必要的。

### cargo

將新增一個依賴項欄位 `public = <bool>`，預設值為 `false`。此欄位可在 `workspace.dependencies` 中指定，並在依賴項中包含 `workspace = true` 時覆蓋。在建置 `lib` 時，Cargo 將對所有私有依賴項使用帶有 `priv` 修飾符的 `--extern`。私有的定義是遞迴遍歷公開依賴項（`public = true`）後剩餘的部分。對於其他 [`crate-type`](https://doc.rust-lang.org/cargo/reference/cargo-targets.html#the-crate-type-field)（例如 `bin`），我們將告知 rustc 所有依賴項都是公開的，以減少不可存取的 `public` 項目所產生的雜訊。

Cargo 不會在使用此功能時強制升級 `rust-version`，因為使用舊版 cargo 的人若依賴設定了 `public = true` 的套件，在升級至新版 cargo 時不會開始失敗。

`cargo add` 將新增 `--public <bool>` 旗標來控制此欄位。今天添加依賴項時，版本要求會從你的 manifest 中其他依賴項表格重複使用。透過本 RFC，這將延伸至同時檢查你的依賴項是否有任何 `public` 依賴項，並重複使用它們的版本要求。這最容易透過在 Index 中包含此欄位來實現，但 `cargo add` 也可以讀取 `.crate` 檔案作為備用方案。

### crates.io

Crates.io 應比私有依賴項更顯著地顯示公開依賴項。

## Drawbacks
[drawbacks]: #drawbacks

解決警告/錯誤的方式可能不明確，因為它由 rustc 發出，但通常（並非總是）需要透過變更建置系統（一般是 cargo）中的資訊來解決。作為最後手段，我們可以在 cargo 中加入一個 hack，攔截此 lint 並發出一個新版本，以 cargo 的術語解釋問題。

`cargo fix` 方法存在風險，因為它需要我們接受一個非機器可套用的 lint，從中解析出識別對應 `Cargo.toml` 所需的資訊，並將其轉換為對 `Cargo.toml` 的變更。

在你依賴 `foo = "300"` 的情況下，沒有辦法澄清公開的實際上來自 `foo-core = "1"`，除非明確依賴它。

這不涵蓋依賴項僅在某個功能特性啟用時才是公開的情況。

即使 `pub` 項目無法存取，警告/錯誤仍會發出。我們至少透過不將 `crate-type=["bin"]` 的依賴項標記為私有來減少了此影響。

你無法確定性地 lint `public = true` 何時未被使用，因為這可能取決於平台或功能特性。

## Rationale and alternatives
[rationale-and-alternatives]: #rationale-and-alternatives

### Misc

- `Cargo.toml`：除了使用 `public`（如 [RFC 1977]）之外，我們可以將欄位命名為 `pub`（以 [Rust 關鍵字](https://doc.rust-lang.org/reference/visibility-and-privacy.html)命名）或將欄位命名為 `visibility = "<public|private>"`
  - `pub` 與 Rust 有很好的對應關係
  - `pub`：Cargo 不像 Rust 那樣頻繁使用縮寫（儘管有些是用的）
  - `pub` 可能被視為與 `publish` 有歧義
  - `public` 已被保留並需要 `cargo_features`，意味著使用它需要升級 MSRV
  - 雖然 `visibility` 提供了更大的靈活性，但不清楚我們是否需要這種靈活性，以及利用它的任何功能特性的摩擦是否值得
- `rustc`：除了對 2024 之前的 Edition 預設為 `allow` 之外，我們可以預設為 warn
  - 更多人現在就能獲得此功能特性的好處
  - 然而，這將極為嘈雜，可能讓人感到不滿
  - 如果我們這樣做，我們可能希望不要求 MSRV 升級，以便人們可以立即消除警告，這需要使用 `public` 以外的鍵（因為它已被保留），並在未啟用 `-Z` 時將該欄位視為未使用的鍵。
- `Cargo.toml`：除了 `public = false` 作為預設值並在 Edition 邊界改變警告等級之外，我們可以從 `public = true` 開始並在 Edition 邊界改變預設值。
  - 這將需要 `cargo fix` 將所有依賴項標記為 `public = true`，而使用警告意味著我們可以將其限制於只有需要它的那些依賴項。
- `Cargo.toml`：除了 `public = false` 作為預設值之外，我們可以有一個「未檢查」/「未設定」狀態
  - 這將需要 `cargo fix` 將所有依賴項標記為 `public = true`，而使用警告意味著我們可以將其限制於只有需要它的那些依賴項。
- `Cargo.toml`：從長遠來看，我們決定預設為 `public = false`，因為這是常見情況，並且比支援 `public = "unchecked"` 並以其作為長期解決方案提供更多資訊。
- `cargo add`：除了 `--public <bool>` 之外，可以像 `--optional` 那樣使用 `--public` / `--no-public`，或使用 `--public` / `--private`
- `cargo add`：添加依賴項時，我們可以自動添加其所有 `public` 依賴項。
  - 這被放棄，因為太過嘈雜，尤其是在處理門面 crate（那些完全重新匯出其 `public = true` 依賴項的 crate）時
- 我們將 `public` 是否在 Index 中保持未指定狀態
  - 現在並非嚴格需要
  - 這將使 `cargo add` 更容易
  - 如果我們在 resolver 中依賴 `public`，我們可能需要它，但我們可以隨時回填
  - 部分實作已從原始 RFC 中存在

### Minimal version resolution

[RFC 1977] 包含了驗證版本要求是否足夠高的想法。無論依賴項是私有還是公開，這都是一個問題。這應該獨立於本 RFC 處理。

### Dependency visibility and the resolver

這被推遲至[未來可能性](#future-possibilities)
- 這一直是 [RFC 1977] 獲批後過去 6 年間穩定化的主要阻礙
  - 關於所涉及的複雜性，請參閱從[此評論](https://github.com/rust-lang/rust/issues/44663#issuecomment-881965668)開始的討論串
- 需要更多思考，因為我們發現將依賴項設為 `public = true` 可能是一個破壞性變更，如果呼叫者也依賴它但使用了 semver 不相容的不同版本
- 需要更多思考，如果你有多個版本的套件是公開的（透過像 `tokio_03` 和 `tokio_1` 這樣的重新命名），會發生什麼

可能依賴此問題的相關問題
- 希望 resolver 變更有助於解決 [cargo#9029](https://github.com/rust-lang/cargo/issues/9029)
- 如果我們允許複製私有 semver 相容依賴項，將有助於解決 [cargo#10053](https://github.com/rust-lang/cargo/issues/10053)

## Prior art
[prior-art]: #prior-art

在 cargo 生態系統中：
- [cargo public-api-crates](https://github.com/davidpdrsn/cargo-public-api-crates)

## Unresolved questions
[unresolved]: #unresolved-questions

## Future possibilities
[future-possibilities]: #future-possibilities

### Help keep versions in-sync

升級一個依賴項時，你可能需要升級另一個，因為你使用它來與第一個互動，例如 `clap` 和 `clap_complete`。現有的錯誤訊息不夠好，大概是「expected `clap::Command`, found `clap::Command`」這樣的訊息。理想情況下，你會看到一條訊息說「clap_complete 3.4 與 clap 4.0 不相容，請嘗試升級至 clap_complete 4.0」。如果我們能幫助使用者自動完成此升級就更好了。

由於透過 resolver 解決此問題一直是 [RFC 1977] 的主要阻礙點，因此將其推遲出去，採取更小、更漸進的步驟，為未來更多的實驗打開大門，以便更好地了解如何最好地解決這些問題。

一些可能的路線：

#### Dependency visibility and the resolver

[RFC 1977] 最初提議在 resolver 中處理此問題

Cargo 將特別拒絕包含兩個不同版本的相同 crate 被公開依賴且可從彼此到達的圖。這將在版本解析時而非在編譯時防止今天可能出現的奇怪錯誤。

運作方式如下：

* 首先，解析圖有一堆節點。這些節點是「套件 ID」，是（名稱、來源、版本）的三元組。基本上這意味著同一個 crate 的不同版本是不同的節點，同一名稱的不同來源（例如 git 和 crates.io）也是不同的節點。
* 節點之間有*有向邊*。有向邊代表一個依賴項。例如，如果 A 依賴 B，那麼從 A 到 B 有一條有向邊。
* 透過公開/私有依賴項，我們現在可以說每條邊都被標記為公開或私有。
* 這意味著我們可以有一組完全透過公開依賴項邊連接的子圖。公開依賴項邊在子圖中的方向性無關緊要。這些子圖中的每一個都代表一個相互公開依賴的 crate「生態系統」。這些子圖是「公開型別池」，如果你可以存取子圖，你就可以存取該型別池中的所有型別。
* 我們可以施加一個約束，即這些「公開連接子圖」中的每一個都必須在內部只有所有 crate 的一個版本。例如，每個子圖只能有一個版本的 Hyper。
* 最後，我們可以考慮解析圖中一個節點發出的所有邊的配對。如果兩條邊指向*上述兩個不同的公開連接子圖*，且這些子圖包含同一個 crate 的兩個不同版本，我們認為這是一個錯誤。這基本上意味著如果你私下依賴 Hyper 0.3 和 Hyper 0.4，那就是一個錯誤。

如果我們想走這條路線，需要克服的一些障礙包括：
- 與 cargo 的 resolver 合作的困難，因為這一直是 [RFC 1977] 獲批後過去 6 年間穩定化的主要阻礙
  - 關於所涉及的複雜性，請參閱從[此評論](https://github.com/rust-lang/rust/issues/44663#issuecomment-881965668)開始的討論串
- 需要更多思考，因為我們發現將依賴項設為 `public = true` 可能是一個破壞性變更，如果呼叫者也依賴它但使用了 semver 不相容的不同版本
- 需要更多思考，如果你有多個版本的套件是公開的（透過像 `tokio_03` 和 `tokio_1` 這樣的重新命名），會發生什麼

#### Caller-declared relations

作為替代方案，在宣告依賴項時，使用者可以[明確地將版本要求委託給另一個套件](https://github.com/rust-lang/cargo/issues/4641)

此方法的一種可能實現：
```toml
[package]
name = "some-cli"

[dependencies]
clap = { from = ["clap_complete", "clap_mangen"] }
clap_complete = "3.4"
clap_mangen = "3.4"
```
在解析 `some-cli` 的依賴項時，resolver 不會明確選擇 `clap` 的版本，但會繼續解析圖。完成後，它將查看解析了哪個 `clap_complete` 實例，並將其視為在記憶體中 `clap` 依賴項內指定的版本。

使用 `from` 的套件必須是 `from` 套件的公開依賴項。在這種情況下，`clap` 必須是 `clap_complete` 的公開依賴項。如果 `from` 中的不同套件對套件版本應該解析為什麼達不成一致（clap 3.4 vs clap 4.0），則這是一個錯誤。

與 resolver 隱式執行此操作相比：
- 不清楚這在 resolver 中是否會更難實作
- 將依賴項從 `public = false` 改為 `public = true` 是向後相容的，因為它對現有呼叫者沒有影響。
- 不清楚這將如何處理套件的多個版本都是公開的情況

缺點是感覺宣告是反向的。如果你有一個核心 crate（例如 `clap`）和許多從它分支出來的 crate（例如 `clap_complete`、`clap_mangen`），似乎應該從 `clap` 中選取那些輔助 crate 的版本。這可以透過發布一個對每個套件都有依賴項的 `clap_distribution` 套件來解決。使用者將透過永遠不會匹配的 target-dependency 依賴 `clap_distribution`，以使其不影響建置。它的存在是為了讓使用者透過 `version.from = ["clap_distribution"]` 保持集合同步。這只有在套件由單個專案管理時才有幫助。

是否應該跨所有來源（`from`）還是每個來源（`registry.from`、`git.from`、`path.from`）指定，這需要解決。有關將此用於 git 依賴項的範例，請參閱 [rust-lang/cargo#6921](https://github.com/rust-lang/cargo/issues/6921)。

### Missing feature declaration check

套件很容易意外地依賴某個依賴項為其啟用功能特性。我們可以添加一種模式，將功能特性統一限制在可到達的依賴項範圍內，強制複製並延長建置時間，以檢查是否有任何功能特性需要指定。

然而，這仍然可能遺漏很多情況，使得回報值得懷疑。這也有被濫用作為變通方法的風險，讓人們使用互斥功能特性。如果套件開始依賴它，它可能會強迫呼叫者濫用此機制，在生態系統中產生向錯誤方向的連鎖效應。

### Warn about semver incompatible public dependency

`cargo update`（或 manifest linter）可以警告有關可用的新的不相容公開依賴項，以幫助生態系統同步進展。

### Warn about pre-1.0 public dependencies in 1.0+ packages

請參閱 [rust-lang/cargo#6018](https://github.com/rust-lang/cargo/issues/6018)

### Flag for `cargo doc` to skip inaccessible dependencies

在為本地開發建置文件時，很多時候只有直接依賴項及其公開依賴項是相關的，但你可能會被迫為大型依賴項生成文件（[rust-lang/cargo#4049](https://github.com/rust-lang/cargo/issues/4049)）。相反，`cargo doc` 可以有一個旗標來跳過任何與本地開發不相關的依賴項，即私有的傳遞依賴項。請參閱 [rust-lang/cargo#2025](https://github.com/rust-lang/cargo/issues/2025)。

[RFC 1977]: https://github.com/rust-lang/rfcs/pull/1977
