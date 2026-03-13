> 本文為 [RFC 2141](https://rust-lang.github.io/rfcs/2141-alternative-registries.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: cargo_alternative_registries
- Start Date: 2017-09-06
- RFC PR: [rust-lang/rfcs#2141](https://github.com/rust-lang/rfcs/pull/2141)
- Rust Issue: [rust-lang/rust#44931](https://github.com/rust-lang/rust/issues/44931)

## 摘要
[summary]: #summary

本 RFC 提議新增對替代 crates.io 伺服器的支援，使其可與公開的 crates.io 伺服器並行使用。這將允許使用者將 crate 發布到自己的私有 crates.io 實例，同時仍能使用公開的 crates.io 實例。

## 動機
[motivation]: #motivation

Cargo 目前支援從公開伺服器取得 crate，這對使用 Rust 的開源專案運作良好，但對閉源程式碼則存在問題。其中一個變通方案是使用 Git 儲存庫來指定套件，但這樣就失去了 Cargo 和 crates.io 所提供的版本管理與可探索性優勢。我們希望能改變這一現狀，使建立本地 crates.io 伺服器成為可能，讓 crate 可以推送到該伺服器，同時仍能使用公開的 crates.io 伺服器。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### 登錄表定義規格
[registry-definition-specification]: #registry-definition-specification

我們需要一種方式來定義哪些登錄表（registry）對 Cargo 而言是有效的，可供其拉取和發布。為此，我們提議使用者可以在 [`.cargo/config` 檔案](http://doc.crates.io/config.html)中定義多個登錄表。這讓使用者可以在所有專案的父目錄中的一個地方指定登錄表位置，而不需要在每個專案的 `Cargo.toml` 中個別設定登錄表位置。一旦為登錄表設定了名稱，每個 `Cargo.toml` 就可以使用該名稱來參照對應的登錄表。

使用 `.cargo/config` 的另一個好處是，這些檔案通常不會被提交到專案的版本控制系統中。登錄表可能帶有認證資訊，這些資訊不應被提交。以這種方式區分 URL 與 URL 的使用，有助於養成不提交認證資訊的良好安全習慣。

若要讓 Cargo 得知 crates.io 以外的登錄表，可以在 `.cargo/config` 的 `registries` 鍵下指定並命名，如下所示：

```toml
[registries]
choose-a-name = "https://my-intranet:8080/index"
```

請將 `choose-a-name` 替換為您想在 `Cargo.toml` 檔案中用來參照此登錄表的名稱。所指定的 URL 應包含該登錄表索引的位置；登錄表格式詳見[登錄表索引格式規格節][registry-index-format-specification]。

或者，您也可以用以下方式指定各登錄表：

```toml
[registries.choose-a-name]
index = "https://my-intranet:8080/index"
```

若需要指定存取登錄表索引所需的認證資訊（如使用者名稱或密碼），應將其填寫在 `.cargo/credentials` 檔案中，因為該檔案的存取權限比 `.cargo/config` 更嚴格。為名為 `my-registry` 的登錄表新增使用者名稱和密碼的方式如下：

```toml
[registries.my-registry]
username = "myusername"
password = "mypassword"
```

#### 持續整合（CI）

由於本系統不鼓勵將登錄表設定提交至版本控制，因此持續整合系統（如 TravisCI）將無法直接取得登錄表設定。不過，Cargo 目前支援透過環境變數來設定 `.cargo/config` 中的任何鍵值：

> 除了上述 TOML 語法外，Cargo 也可以透過環境變數進行設定。
> 對於上述每個格式為 `foo.bar` 的設定鍵，也可以使用環境變數 `CARGO_FOO_BAR`
> 來定義其值。例如，`build.jobs` 鍵也可以由
> `CARGO_BUILD_JOBS` 來定義。

例如，若要設定 TravisCI 使用名為 `my-registry` 的替代登錄表，您可以使用 [Travis 的加密環境變數功能](https://docs.travis-ci.com/user/environment-variables/#Defining-encrypted-variables-in-.travis.yml)來設定：

`CARGO_REGISTRIES_MY_REGISTRY_INDEX=https://my-intranet:8080/index`

### 使用來自其他登錄表的相依套件

*注意：此語法最初將作為[不穩定的 Cargo 功能](https://github.com/rust-lang/cargo/pull/4433)實作，僅在 nightly 版 Cargo 中可用，待功能穩定後再正式推出。*

在 `.cargo/config` 中設定好登錄表（例如命名為 `my-registry`）後，您可以使用 `registry` 鍵來指定相依套件來自替代登錄表：

```toml
[dependencies]
secret-crate = { version = "1.0", registry = "my-registry" }
```

### 發布到其他登錄表；防止意外發布

目前，Cargo 允許在 `Cargo.toml` 中新增 `publish = false` 鍵，以表示您不希望將 crate 發布到任何地方。為了指定 crate 只應發布到特定的登錄表集合，此鍵將擴充為可接受一個允許使用 `cargo publish` 的登錄表清單：

```
publish = ["my-registry"]
```

如果執行 `cargo publish` 時未透過 `--index` 參數指向已允許的登錄表，該命令將會失敗。這可以防止私有 crate 意外發布到 crates.io 等情況。

沒有 `publish` 鍵等同於指定 `publish = true`，表示允許發布到 crates.io。`publish = []` 等同於 `publish = false`，表示禁止發布到任何地方。

### 執行最小化登錄表

Cargo 可使用的最小化登錄表形式包含：

- 符合[登錄表索引格式規格節][registry-index-format-specification]所規定格式的登錄表索引，其中包含指向以下內容的指標：
- 一個存放登錄表中各 crate 之 `.crate` 檔案的位置。

### 執行完整功能的登錄表

本 RFC 不嘗試對 crates.io 的 API 進行標準化或規格化，但應可取用 crates.io 的程式碼庫並搭配登錄表索引一同執行，以作為替代登錄表提供 crates.io 的功能。

### Crates.io

由於 crates.io 的目的是成為開源 crate 的可靠託管平台，因此在發布時，相依套件來自 crates.io 以外登錄表的 crate 將被拒絕。Crates.io 無法對替代登錄表的可用性作出保證，因此就像目前的 git 相依套件一樣，包含來自其他登錄表的相依套件的 crate 將不被允許發布。

在 crates.io 的程式碼庫中，我們將新增一個設定選項，用於指定相依套件可以使用的已批准替代登錄表位置清單。對於使用 crates.io 程式碼執行的私有登錄表，此清單可能同時包含私有登錄表本身和 crates.io，以便私有 crate 可以相依開源 crate。任何相依套件來自未列於此設定選項之登錄表的 crate，在發布時將被拒絕。

### 與現有功能的互動

本 RFC 不提議對[來源替換](http://doc.crates.io/source-replacement.html)和 [cargo-vendor](https://crates.io/crates/cargo-vendor) 的運作方式作任何更改；此處提議的所有內容應與這些功能相容。

映像（mirror）仍需提供與其所映像之來源完全相同的檔案（匹配的校驗碼）。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 登錄表索引格式規格
[registry-index-format-specification]: #registry-index-format-specification

Cargo 需要能夠取得包含替代登錄表中所有 crate 及其相依套件元資料的登錄表索引，以便執行離線版本解析。crates.io 的登錄表索引位於 [https://github.com/rust-lang/crates.io-index](https://github.com/rust-lang/crates.io-index)，本節旨在規格化此登錄表索引的格式，以便其他登錄表能提供 Cargo 可理解的登錄表索引。

這是登錄表索引格式規格的第 1 版。未來可能會有其他版本的規格。隨著新規格版本的推出，將制定支援使用舊規格之登錄表的計劃，以及供登錄表升級索引所使用規格版本的遷移計劃。

有效的登錄表索引需符合以下條件：

- 登錄表索引儲存於一個 git 儲存庫中，以便 Cargo 可以有效率地取得索引的增量更新。
- 在頂層將有一個名為 `config.json` 的檔案。此檔案將是一個有效的 JSON 物件，包含以下鍵：

  ```json
  {
    "dl": "https://my-crates-server.com/api/v1/crates/{crate}/{version}/download",
    "api": "https://my-crates-server.com/",
    "allowed-registries": ["https://github.com/rust-lang/crates.io-index", "https://my-intranet:8080/index"]
  }
  ```

  `dl` 鍵為必填項，指定 Cargo 可以下載登錄表中各 crate 原始檔案之 tar 壓縮包的位置。其中使用 `{crate}` 和 `{version}` 作為模板字串，分別替換為要下載之 crate 的名稱和版本。

  `api` 鍵為選填項，指定 Cargo 可以找到 API 伺服器的位置，該伺服器提供與目前 crates.io 相同的 API 功能，例如發布和搜尋。若未設定 `api` 鍵，這些功能將無法使用。本 RFC 不嘗試以任何方式標準化 crates.io 的 API，但這可作為未來的功能增強方向。

  `allowed-registries` 鍵為選填項，指定此索引中的 crate 被允許相依的其他登錄表。預設值為空，表示只允許相依於當前登錄表中其他 crate 的 crate。目前 crates.io 就是這種情況，未來也將維持不變。替代登錄表可能會希望將 crates.io 加入此清單。

- git 儲存庫中將有若干目錄：
  - `1/` — 存放所有名稱只有一個字母之 crate 的檔案。
  - `2/` — 存放所有名稱只有兩個字母之 crate 的檔案。
  - `3/a` 等 — 對於名稱有三個字母的 crate，其檔案將存放在名為 `3` 的目錄下，再按名稱第一個字母命名的子目錄中。
  - `aa/aa/` 等 — 對於名稱有四個或更多字母的 crate，其檔案將存放在以名稱第一、二個字母命名的目錄下，再按第三、四個字母命名的子目錄中。例如，名為 `sample` 的 crate 檔案將位於 `sa/mp/`。

- 登錄表中的每個 crate，將在上述目錄結構中有一個以該 crate 命名的檔案。該檔案將包含 crate 各版本的元資料，每行一個版本。每行將是有效的 JSON，至少包含以下所示的鍵。可以新增更多鍵，但 Cargo 可能會忽略它們。以下為便於閱讀而格式化顯示一行的內容：

  ```json
  {
      "name": "my_serde",
      "vers": "1.0.11",
      "deps": [
          {
              "name": "serde",
              "req": "^1.0",
              "registry": "https://github.com/rust-lang/crates.io-index",
              "features": [],
              "optional": true,
              "default_features": true,
              "target": null,
              "kind": "normal"
          }
      ],
      "cksum": "f7726f29ddf9731b17ff113c461e362c381d9d69433f79de4f3dd572488823e9",
      "features": {
          "default": [
              "std"
          ],
          "derive": [
              "serde_derive"
          ],
          "std": [

          ],
      },
      "yanked": false
  }
  ```

  crate 的頂層鍵如下：

    - `name`：crate 的名稱
    - `vers`：此行所描述的 crate 版本
    - `deps`：此 crate 所有相依套件的清單
    - `cksum`：下載的 tar 壓縮包的 SHA256 校驗碼
    - `features`：此 crate 可用的功能（feature）清單
    - `yanked`：此版本是否已被撤除（yank）

  在 `deps` 清單中，每個相依套件應作為 `deps` 陣列中的項目列出，包含以下鍵：

    - `name`：相依套件的名稱
    - `req`：此相依套件的語意化版本需求字串
    - `registry`：**本 RFC 新增：此 crate 可取得的登錄表**
    - `features`：此 crate 可用的功能清單
    - `optional`：此相依套件是否為選用的
    - `default_features`：父 crate 是否使用此相依套件的預設功能
    - `target`：此相依套件所需的目標平台
    - `kind`：可為 `normal`、`build` 或 `dev`，分別對應一般相依套件、建置時相依套件或開發相依套件。注意：此為必填欄位，但 crates.io 索引中存在少數條目因實作缺陷而缺少或 `kind` 欄位為 null。

若未指定相依套件的登錄表，Cargo 將假設該相依套件可在當前登錄表中找到。透過在索引中指定相依套件的登錄表，Cargo 將獲得從相關登錄表索引取得 crate 檔案所需的資訊，而無需透過 API 伺服器。

### 新命令：`cargo generate-index-metadata`

目前，建立登錄表索引格式檔案的相關知識分散在 Cargo 和 crates.io 之間。本 RFC 提議新增一個 Cargo 命令，可在本地為當前 crate 產生此格式的檔案，以便透過非 crates.io 程式碼庫伺服器的機制將其加入 git 儲存庫。

### 相關議題

為了讓使用多個登錄表更加便利，我們也希望支援以下功能：

- 新增 `cargo add-registry` 命令，可提示輸入索引 URL 和認證資訊，並將正確的資訊以正確的格式放入正確的檔案，以便為每位使用者簡化設定流程。
- [能夠指定 API 位置而非索引位置](https://github.com/rust-lang/cargo/issues/4208)，例如可以指定 `https://host.company.com/api/cargo/private-repo` 而非 `https://github.com/host-company/cargo-index`。我們不希望*要求*指定 API 位置，因為有些登錄表可能選擇不提供 API，只提供索引和 crate 檔案位置。這將需要 API 具備告知 Cargo 關聯登錄表索引位置的方式。
- [能夠在 `.cargo/credentials` 中儲存多個 token](https://github.com/rust-lang/cargo/issues/3365)，每個登錄表一個，這樣向多個登錄表發布的使用者就不需要反覆登入或在每次發布時指定 token。
- 能夠對所有目前接受 `--index` 的 Cargo 命令指定 `--registry registry-name`。
- 能夠以不同名稱使用相依套件。非映像的替代登錄表應被允許擁有與任何其他登錄表（包括 crates.io）中 crate 同名的 crate。為了允許 crate 同時相依於（例如）crates.io 上的 `http` crate 和私有登錄表上的 `http` crate，在 `Cargo.toml` 中列為相依套件時，至少需要將其中一個重新命名。[RFC 2126](https://github.com/aturon/rfcs/blob/path-clarity/text/0000-path-clarity.md#basic-changes) 提議此變更如下：

  > Cargo 將為相依套件別名提供一個新的 crate 鍵，例如，想要使用 `rand` crate 但稱之為 `random` 的使用者，現在可以寫 `random = { version = "0.3", crate = "rand" }`。

- 能夠使用環境變數來指定 `.cargo/credentials` 中的值，就像可以使用環境變數來指定 `.cargo/config` 中的值一樣。
- 對於不需要任何認證即可存取的登錄表，例如公開登錄表或僅在防火牆內可存取的登錄表，我們可以支援一種簡寫方式，將索引位置（或當支援時的 API 位置）完全在 crate 相依套件中指定：

  ```toml
  [dependencies]
  my-crate = { version = "1.0", registry = "http://crate-mirror.org/index" }
  ```

  為了阻止／禁止在 `Cargo.toml` 中提交認證資訊，若 URL 包含使用者名稱或密碼，Cargo 將主動將其移除。若登錄表因此無法存取，錯誤訊息將提示 `Cargo.toml` 中的 URL 不允許包含使用者名稱和密碼。

## 缺點
[drawbacks]: #drawbacks

支援替代登錄表及擁有多個公開登錄表，可能導致生態系統碎片化。然而，我們認為支援私有登錄表所帶來的 Rust 採用率提升，足以超越擁有多個公開登錄表所帶來的潛在負面影響。

## 理由與替代方案
[alternatives]: #alternatives

[先前的一份 RFC](https://github.com/rust-lang/rfcs/pull/2006) 提議將登錄表資訊完全定義在 `Cargo.toml` 中，而非使用 `.cargo/config`。這需要在多個專案中重複相同的資訊，並可能導致將存取登錄表所需的認證資訊提交至版本控制。那份 RFC 也未規格化登錄表索引的格式，而該格式需要在所有登錄表之間共享。

另一種設計方案是同時支援在 `.cargo/config` 或 `Cargo.toml` 中指定登錄表 URL。這樣做的缺點是為使用者帶來更多選擇，並可能鼓勵將認證資訊提交至專案版本控制等不良做法。此功能的實作也會更加複雜。優點則是在各種情況下支援更便利的設定方式。

## 未解決的問題
[unresolved]: #unresolved-questions

- 所有名稱是否符合我們的期望？
  - `cargo generate-index-metadata`？
  - `registry = my-registry`？
  - `publish-registries = []`？

- 我們需要在 `.cargo/credentials` 中支援哪些類型的認證參數？
