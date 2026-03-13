> 本文為 [RFC 2906](https://rust-lang.github.io/rfcs/2906-cargo-workspace-deduplicate.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `workspace-deduplicate`
- Start Date: 2020-04-13
- RFC PR: [rust-lang/rfcs#2906](https://github.com/rust-lang/rfcs/pull/2906)
- Rust Issue: [rust-lang/cargo#8415](https://github.com/rust-lang/cargo/issues/8415)

> **注意**：此功能已在 Rust 1.64 穩定化。在實作過程中進行了數項設計變更。請參閱 [`[workspace.package]`](https://doc.rust-lang.org/nightly/cargo/reference/workspaces.html#the-package-table) 和 [`[workspace.dependencies]`](https://doc.rust-lang.org/nightly/cargo/reference/workspaces.html#the-dependencies-table) 的文件，了解如何使用此功能。

## 摘要
[summary]: #summary

透過擴充 `Cargo.toml` 中的 `[workspace]` 區段，在 Cargo 的一組 workspace crate 之間去除重複的相依性與後設資料 (metadata) 指令。

## 動機
[motivation]: #motivation

Cargo 已支援 workspace 相當長的時間，但在管理大型 workspace 時，成員 crate 之間往往存在大量冗餘。目前本提案試圖解決幾個主要的重複問題。許多重複問題是透過手動或腳本來管理的，本提案的目標是大幅消除對腳本的依賴，也不再需要手動管理這麼多內容。

### `[dependencies]` 區段的重複

在管理 workspace 時，你通常會有許多 crate 都依賴相同的 crate。例如，你的許多 crate 可能都依賴 `log`。目前你必須在所有 manifest 中重複寫下相同的 `log` 指令：

```toml
[dependencies]
log = "0.3.1"
```

根據你正在處理的 crate 數量，要記住 `0.3.1` 這件事需要重複很多次！此外，如果你想更新此相依性，例如當 `1.0.0` 版本發布時，你需要編輯每一個 `Cargo.toml` 以確保它們保持同步。這是大量重複的工作！

當你開始修改每個 crate 的 feature 時，這種重複問題會變得更嚴重。例如：

```toml
[dependencies]
log = { version = "0.3.1", features = ['release_max_level_warn'] }
```

如果你想在許多 crate 中統一寫下這個指令，很快就會變得相當繁瑣。

### 相互依賴 crate 之間的重複

在管理 workspace 時，你通常會有許多 workspace 成員互相依賴。「推薦」的做法實際上相當冗長：

```toml
[dependencies]
other-workspace-member = { path = "../other-member", version = "0.2.3" }
```

在這裡你需要同時指定 `path` 和 `version`。使用 `path` 意味著你依賴的是本地檔案系統上的那個確切副本。這也意味著如果之後你透過 `git` 相依性依賴任何 workspace 成員，它將正確地從 git 儲存庫中引入其他 workspace 成員。（請注意，某些專案使用 `[patch]` 來只寫下 `other-workspace-member = "0.2.3"`，但這在 crate 之後使用 git 相依性時會造成問題。）

如果你從不發布到 crates.io，只需要 `path` 就夠了。然而，如果 crate 最終需要發布，它們也需要 `version` 指令，以知道發布後你將依賴 crates.io 上的哪個版本。

自然地，對於一個可能相當大的高度互連 workspace，這很快就會導致大量重複。這需要管理許多 `path` 和 `version` 指令。

### crate 版本的重複

在發布到 crates.io 的 Cargo workspace 中，常見的模式是讓所有 crate 保持相同的語義化版本 (semver)。這些 crate 在發布期間同步移動並同時升版。

雖然這只是個小麻煩，但基本上意味著每個擁有大量 crate 的 workspace 的人都會自製腳本來更新版本和管理更新/發布。如果我們能在 Rust 生態系統中標準化管理這些資訊的方式，那將會相當方便！

### crate 後設資料的重複

本提案試圖解決的最後一個主要重複問題是 `[package]` 區段中的 crate 後設資料。這包括以下項目：

```toml
[package]
authors = []
license = "..."
repository = "..."
documentation = "..."
```

這些後設資料指令在所有 crate 之間經常重複，尤其是作者/授權/儲存庫資訊。如果你必須在這麼多地方重複寫下這些資訊，這是相當糟糕的體驗！

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

Cargo 的 manifest 解析將會更新新功能，以支援去除上述每個領域的重複。雖然這些新功能本身都相當小，但它們加總起來可以大幅降低管理多個 crate 的 workspace 的負擔。Cargo 中的新功能列表如下：

### Workspace 層級相依性

`[workspace]` 區段現在可以有一個 `dependencies` 子區段，其運作方式與 `Cargo.toml` 中的 `[dependencies]` 區段相同：

```toml
# in workspace's Cargo.toml
[workspace.dependencies]
log = "0.3.1"
log2 = { version = "2.0.0", package = "log" }
serde = { git = 'https://github.com/serde-rs/serde' }
wasm-bindgen-cli = { path = "crates/cli" }
```

每個 workspace 成員可以透過新的相依性指令來引用 workspace 中的這個區段：

```toml
# in a workspace member's Cargo.toml
[dependencies]
log = { workspace = true }
```

此指令表示 `log` 相依性應從 workspace 根目錄的 `workspace.dependencies` 中查找。你也可以引用在 `[workspace.dependencies]` 中定義的任何名稱：

```toml
[dependencies]
log2 = { workspace = true }
```

### 發布到 Crates.io 不再需要同時指定 `version` 和 `path`

當你有 `path` 相依性時，Cargo 目前在發布時的行為如下：

* 如果你同時有 `version` 指定值，則 `path` 鍵會被刪除，crate 會以指定的 `version` 作為相依性需求上傳。
* 如果你沒有 `version` 指定值，則相依性指令會被刪除，crates.io 將不會知道這個相依性。這通常只對 `dev-dependencies` 有用。

Cargo 在第二種情況下的行為將會改變，改而遵循針對缺少 `version` 指定值的新邏輯。對於被引用套件為 `publish = false` 的 dev-dependencies，相依性將被捨棄。否則 Cargo 將假設指定了 `version = "$dependency_version"`，意味著它至少需要目前版本，以及任何與其語義化版本相容的版本。

這個行為意味著如果你發布到 crates.io，你不再需要在 `path` 相依性中寫下 `version = "..."`。結合上述 workspace 層級相依性，這意味著你永遠不需要在任何地方寫下 path 相依性的版本！

### 套件後設資料可以引用其他 workspace 成員

為了去除 workspace 成員 `Cargo.toml` 中 `[package]` 指令的重複，Cargo 現在將支援宣告後設資料指令應從 workspace 繼承。例如，要讓 workspace 中每個套件的版本相同，你可以指定：

```toml
[package]
name = "foo"
version = { workspace = true }
```

此指令告訴 Cargo，`foo` 的版本與 workspace manifest 中的 `workspace.version` 指令相同。這意味著除了新的 `[workspace.dependencies]` 區段外，套件後設資料鍵現在也可以在 `[workspace]` 區段內定義：

```toml
[workspace]
version = "0.25.2"
```

許多其他套件後設資料屬性也受到支援：

```toml
[package]
authors = { workspace = true }
license = { workspace = true }
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

Cargo 的 `[workspace]` 區段首先將擴充幾個新屬性。與之前一樣，`[workspace]` 表格只能出現在 workspace 根目錄中，不能出現在其他任何 manifest 中。此外，`[workspace]` 表格不必與套件關聯，它可以是虛擬 manifest 的一部分。

### `[workspace]` 的更新

`[workspace]` 表格的第一個新增是 `dependencies` 子表格，如下所示：

```toml
[workspace.dependencies]
foo = "0.1"
```

`dependencies` 子表格的形式與 manifest 中的 `[dependencies]` 表格相同，但有幾個例外：

* 相依性不能宣告為 `optional`。`optional` 鍵必須省略，或如果存在，必須為 `false`。
* `workspace` 鍵（本提案稍後定義）不允許使用。

`[workspace]` 表格不支援其他類型的相依性，例如 `dev-dependencies`、`build-dependencies` 或 `target."...".dependencies`。只支援 `[workspace.dependencies]`。

回顧一下，`[workspace.dependencies]` 表格將是鍵/值對。每個鍵是相依性的名稱，而相依性是一個相依性指令。這可以是表示 crates.io 相依性的字串，或進一步配置相依性的表格。

在 `[workspace.dependencies]` 中宣告的相依性本身沒有任何意義。它們不影響建置，也不強制套件依賴這些相依性。這部分在下面介紹。

`[workspace]` 區段也將允許定義目前在 `[package]` 中定義的一些鍵，即：

```toml
[workspace]
version = "1.2.3"
authors = ["Nice Folks"]
description = "..."
documentation = "https://example.github.io/example"
readme = "README.md"
homepage = "https://example.com"
repository = "https://github.com/example/example"
license = "MIT"
license-file = "./LICENSE"
keywords = ["cli"]
categories = ["development-tools"]
publish = false
edition = "2018"

[workspace.badges]
# ...
```

這些鍵在 `[workspace]` 表格中目前沒有任何意義，但在它們被指派給內部 crate 時將會有意義。不過這部分在本設計的後面才會說明！請注意，這些鍵的格式和可接受的值與 `Cargo.toml` 的 `[package]` 區段相同。

目前 `metadata` 鍵被明確排除在外（由於合併表格值的複雜性），但如有必要，未來可以隨時添加。

### 套件 `Cargo.toml` 的更新

Cargo 中 `Cargo.toml` manifest 的解析現在將需要建立一個 `Workspace` 物件。這個 `Workspace` 將用於詳細說明和展開每個成員的 `Cargo.toml` 指令。此外，`Cargo.toml` 在語法上將接受更多形式。

#### 占位符值

以前，套件後設資料值必須在每個 `Cargo.toml` 中明確宣告：

```toml
[package]
version = "1.2.3"
```

Cargo 現在將接受 `package.$key` 的表格定義，其中將 `package.$key.workspace` 鍵定義為布林值。例如你可以指定：

```toml
[package]
name = "foo"
license = { workspace = true }
```

此指令表示 `foo` 的授權與 `workspace.license` 相同。如果 `workspace.license` 未定義，則會產生錯誤。

`[package]` 中以下鍵可以透過新的 `workspace = true` 指令從 `[workspace]` 繼承：

```toml
[package]
version = { workspace = true }
authors = { workspace = true }
description = { workspace = true }
documentation = { workspace = true }
readme = { workspace = true }
homepage = { workspace = true }
repository = { workspace = true }
license = { workspace = true }
license-file = { workspace = true }
keywords = { workspace = true }
categories = { workspace = true }
publish = { workspace = true }
```

請注意，像 `license-file` 這樣的指令是相對於其定義位置解析的，因此 `license-file` 是相對於定義它的 `[workspace]` 區段的。

#### 新的相依性指令

`[dependencies]`、`[dev-dependencies]`、`[build-dependencies]` 和 `[target."...".dependencies]` 區段中的相依性將支援引用 `[workspace.dependencies]` 相依性定義的能力。這是透過相依性指令中的新 `workspace` 鍵來完成的。範例如下：

```toml
[dependencies]
log = { workspace = true }
```

`workspace` 鍵不能與其他配置相依性來源的鍵一起定義。這意味著你不能將 `workspace` 與以下鍵一起定義：`version`、`registry`、`registry-index`、`path`、`git`、`branch`、`tag`、`rev` 或 `package`。但是，`workspace` 鍵可以與其他鍵組合：

* `optional` - 這會如常引入可選相依性，並在相依性指令的鍵（左側）之後命名一個 feature。請注意，`[workspace.dependencies]` 表格不允許指定 `optional`。

* `features` - 這表示，如常，在 `[workspace.dependencies]` 中的指令已啟用的 feature 之上，還啟用了額外的 feature。啟用的 feature 結果集是內聯指定的 feature 與 workspace 表格中指令指定的 feature 的聯集。

目前，如果指定了 `workspace = true` 相依性，則不允許同時指定 `default-features` 值。指令的 `default-features` 值從 `[workspace.dependencies]` 宣告中繼承，如果沒有指定其他值，則預設為 `true`。

#### Path 相依性推斷 `version` 指令

對 `Cargo.toml` 的最後一個變更是，使用 `path` 指令且未指定 `version` 指令的相依性，將會自動推斷 `version` 指令。

例如，如果我們有：

```toml
# foo/Cargo.toml
[dependencies]
bar = { path = "../bar" }
```

以及：

```toml
# bar/Cargo.toml
[package]
name = "bar"
version = "1.0.1"
```

這在 `foo/Cargo.toml` 中等效於如同寫下了：

```toml
# foo/Cargo.toml
[dependencies]
bar = { path = "../bar", version = "1.0.1" }
```

`path` 相依性的 `version` 鍵如果未指定，將被推斷為 path 相依性本身的版本。請注意，這是一個版本需求而非實際的語義化版本，版本需求將被解讀為「至少是目前版本，以及任何與其語義化版本相容的版本」。

然而，這個推斷邏輯也會遵循 `publish` 鍵。例如，如果我們有以下情況：

```toml
# bar/Cargo.toml
[package]
name = "bar"
version = "1.0.1"
publish = false
```

那麼 Cargo 將不會更改此相依性指令：

```toml
# foo/Cargo.toml
[dependencies]
bar = { path = "../bar" }
```

### 對 `cargo publish` 的影響

Cargo 目前在發布時已經會「詳細說明 (elaborate)」manifest。例如，它會移除相依性列表中的 `path` 鍵，只保留指向 crates.io 的版本需求。在發布期間，Cargo 也將詳細說明任何從 `[workspace]` 替換的資訊，因為 `[workspace]` 在發布時也會被移除！

這意味著 `workspace = true` 永遠不會出現在發布到 crates.io 的 `Cargo.toml` 檔案中，而且有關 `workspace = true` 的資訊也不會進入 registry 索引。此外，像 `package.repository` 這樣的後設資料欄位將被填入，並會出現在 crates.io 的 UI 上。

換句話說，發布到 crates.io 的 `Cargo.toml` 檔案，或透過 crates.io 找到的後設資料，不會與今天的有所不同。

### 對 `Cargo.lock` 的影響

在建立 `Cargo.lock` 檔案時，Cargo 將執行 crate 解析，就好像某個 crate 依賴了 `[workspace.dependencies]` 中的所有相依性，即使沒有任何 crate 實際引用 `[workspace.dependencies]` 中的條目。這意味著如果某個 crate 使用了 `[workspace.dependencies]` 中的條目，lock 檔案中保證會有一個條目指出其相依性應該是什麼。

請注意，`[workspace.dependencies]` 中沒有被任何 workspace crate 使用的條目可能會觸發警告，這樣使用者可以繼續清除意外未使用的條目。

### 對 `cargo metadata` 的影響

執行 `cargo metadata` 以了解 crate 圖形時，將隱式執行本提案中定義的所有替換。`cargo metadata` 的使用者將繼續獲得與本提案之前相同的輸出，這意味著隱式替換（如有的話）對 `cargo metadata` 的使用者是不可見的。

### 對 `cargo read-manifest` 的影響

與 `cargo metadata` 類似，`cargo read-manifest` 命令在以 JSON 格式呈現輸出時，將執行所有必要的替換。

### 相對 `path` 相依性的解析影響

與今天一樣，`path` 相依性將相對於定義它們的檔案進行解析。這意味著對 workspace 中定義的相依性的引用，路徑仍然是相對於 workspace 根目錄本身的。

例如，如果你在 `[workspace.dependencies]` 指令中寫下了相對路徑：

```toml
# Cargo.toml
[workspace.dependencies]
my-crate = { path = "crates/my-crate" }
```

然後你在另一個 crate 中引用它：

```toml
# crates/other-crate/Cargo.toml
[dependencies]
my-crate = { workspace = true }
```

那麼 `my-crate` 相依性引用的是位於 workspace 根目錄相對路徑 `crates/my-crate` 的 crate，而不是位於 `crates/other-crate/crates/my-crate` 的 crate。

## 缺點
[drawbacks]: #drawbacks

本提案大幅增加了解析 `Cargo.toml` 的複雜度。使用 TOML 來指定 crate manifest 的主要目的之一是讓其他工具能夠輕鬆解析 Cargo manifest 並與之配合。這不僅包括基於 Rust 的工具，也包括其他語言的工具（如有必要）。以前，只需要你語言的 TOML 解析器就足夠了，但本提案在 TOML 之上添加了一層間接層，你必須解析多個 manifest 才能弄清楚一個 manifest 的含義。例如，你不再能快速輕鬆地保證解析套件的版本，而可能必須去找到 workspace 根目錄或其他 crate 才能弄清楚。workspace 發現和成員資格相當複雜，因此非 Cargo 的工具將很難在不使用 Cargo 的情況下 100% 的時間都能得到 manifest 的完整詳細說明形式。

本提案也對 `Cargo.toml` 進行了擴充，這些變更將破壞任何假設 `Cargo.toml` 具有特定格式的現有工具。例如，如果某個工具期望 `package.version` 是一個 `String`，那麼由於未來可以在那裡指定表格，這個工具就有被破壞的風險。

此外，本提案增加了讀者對 `Cargo.toml` 理解的複雜度。雖然對維護者來說資訊重複很繁瑣，但對 `Cargo.toml` 的讀者來說，資訊重複實際上相當好，因為你不必追蹤其他地方就能弄清楚相依性是什麼。如果實作了本提案，每當你看到 `foo = { workspace = true }` 時，你必須查閱其他地方才能弄清楚相依性實際上是什麼。這層間接層可能會讓讀者感到驚訝，或者在理解 manifest 內容時增加障礙。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

Cargo 的 manifest 是 Cargo 設計中相當精心策劃的部分，以確保它們在可能的情況下保持一致可讀且簡潔。例如，Cargo 的許多 manifest 慣例透過支援許多零配置情況（例如測試的放置位置和命名方式）來輕輕引導使用者走向社群標準。

本提案是這些設計原則的延伸，提供了一個溫和的引導，使 Rust 社群能夠一致地管理 workspace、相依性和後設資料。這裡的目標是以一種仍然保留 Cargo 現有靈活性的方式，增加這些資訊在專案中管理的一致性。

請注意，靈活性是本提案的關鍵部分，在這裡可以將簡短形式與較長形式混合使用。例如，如果 workspace 宣告了：

```toml
[workspace.dependencies]
log = "0.3"
```

但你真的想在一個 workspace 成員中嘗試新版本的 `log`，你可以很容易地將

```toml
[dependencies]
log = { workspace = true }
```

改為：

```toml
[dependencies]
log = "0.4"
```

此外，你總是可以自訂版本你的套件，你只是有了引用另一個套件的選項。總體而言，本提案應該讓 Cargo 的更高級使用者能夠輕鬆管理 workspace，而不會取走 Cargo 已支援的任何現有配置。

### 替代語法

本提案主要是針對 `Cargo.toml` 的語法提案，以及如何更改一些指令的指定方式。自然地，這為大量可能的細節討論提供了空間！幾乎所有修改 `Cargo.toml` 的提案方面都可以以各種方式調整，例如使用的名稱或它們放置的位置。無論如何，關於令人信服的替代方案的討論始終是受歡迎的！

一些替代語法：

```toml
[dependencies]
# Instead of `foo = { workspace = true }`
foo = {}
foo = "ws"
foo = "workspace"
foo.workspace = true # technically the same, but idiomatically different
```

### 預設包含後設資料

本提案指出套件後設資料預設不從 workspace 繼承。在某些情況下，這可能比到處重複 `license = { workspace = true }` 更受歡迎，可能有兩種方式可以實現。

* Workspace 指令可以隱式自動繼承到成員。然而，未來 Cargo 將希望支援巢狀 workspace，目前不清楚這些功能將如何互動。為了現在取得合理的中間地帶，提出了一個應該解決許多使用案例的簡單解決方案，我們可以隨著時間的推移根據需要繼續改進。

* 指令可以被標記為明確繼承到 workspace 成員，作為指定此內容的可選方式。但目前為了保持本提案的簡單性，這被留作 Cargo 未來可能的擴充。

### 從其他套件繼承後設資料

本 RFC 的一個可能擴充是後設資料不僅可以從 `[workspace]` 表格繼承，也可以從其他套件繼承。例如，在實際場景中，一些儲存庫有多個 crate「群組」，它們作為一個單位進行版本管理。在這種情況下，一個「群組」可以透過本提案去除版本指令的重複，但不能去除多個群組的重複。

然而，希望 Cargo 最終的巢狀 workspace 功能能夠解決這個問題。這樣每個「群組」可以對應一個 workspace，這樣我們就不需要額外支援從任何地方繼承指令。

### 動機問題

在整個 workspace 中的重複問題自 workspace 誕生以來就一直是 Cargo 的棘手問題。自然地，在 Cargo 的問題追蹤器上有相當多的 bug 報告提供了一些背景資訊，說明為什麼要提出此提案以及如何設計此提案。

* [#3931] - 更新 workspace 中 crate 的版本意味著大量編輯
* [#7552] - crate 可能在 crates.io 所需的版本上略有不同
* [#7964] - 當前慣例推動使用者使用 `[patch]`，這會破壞 git 相依性
* [#5471] - 關於 workspace 中共享相依性的問題
* [#6126] - 一個關於使用 `[patch]` 表格的問題，似乎是為了讓在 workspace 中指定相依性更容易，但將所有內容放在 `[workspace.dependencies]` 中使指定更簡潔。
* [#6828] - 關於繼承 workspace 屬性的問題

[#3931]: https://github.com/rust-lang/cargo/issues/3931
[#7552]: https://github.com/rust-lang/cargo/issues/7552
[#7964]: https://github.com/rust-lang/cargo/issues/7964
[#5471]: https://github.com/rust-lang/cargo/issues/5471
[#6126]: https://github.com/rust-lang/cargo/issues/6126
[#6828]: https://github.com/rust-lang/cargo/issues/6828

### 完整範本語言

我們可以採用的一種有些遙遠的替代方案是更加雄心勃勃，在 TOML 之上建立我們自己的「範本語言」。這可以說比這裡提出的有限去重方式靈活得多，但你可以想像類似這樣的東西：

```toml
[package]
name = "foo"
version = "1.{workspace.vars.minor}.0"

[dependencies]
bar = "{workspace.dependencies.bar}"
baz = { version = "1", features = "{workspace.vars.baz_features}" }
```

或者「在這裡插入你自己的全力以赴的想法」。但總體而言，我認為 TOML 的簡單性以及優先考慮其他工具讀取 Cargo manifest 有很多可以獲益的地方，所以我們現在可能不想走完整範本語言這條路。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 我們肯定需要解決的一件事是確定所有語法決策，這預計將透過共識演進。

* 目前不清楚在 Cargo 中實作本提案有多複雜。它可能複雜到難以實作，但希望這在 Cargo 中是相對簡單的重構。
