> 本文為 [RFC 1525](https://rust-lang.github.io/rfcs/1525-cargo-workspace.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2015-09-15
- RFC PR: [rust-lang/rfcs#1525](https://github.com/rust-lang/rfcs/pull/1525)
- Rust Issue: [rust-lang/cargo#2122](https://github.com/rust-lang/cargo/issues/2122)

## 摘要

透過引入工作區（workspace）的概念，改善 Cargo 在單一儲存庫多 crate 專案管理上的體驗。工作區中的所有套件將共享 `Cargo.lock` 及產出物的輸出目錄。

## 動機

組織多 crate 專案的常見方式是使用一個儲存庫存放所有 crate。每個 crate 對應一個子目錄，並附有描述建置方式的 `Cargo.toml`。然而，這種做法有幾個缺點：

* 每個子 crate 都有自己的 `Cargo.lock`，因此難以確保整個專案使用相同版本的所有依賴套件。通常主 crate（通常是二進位執行檔）的 `Cargo.lock`「才算數」，但需要與所有依賴套件保持同步。

* 在建置或測試子 crate 時，由於在原始碼樹中移動時 target 目錄會改變，所有依賴套件都會被重新編譯。雖然可以透過 `build.target-dir` 或 `CARGO_TARGET_DIR` 覆寫，但設定起來並不總是方便。

解決這兩個問題，應能透過確保所有依賴套件保持同步、並在預設情況下使用既有的已建置產出物（若有的話），來簡化大型 Rust 專案的開發。

## 詳細設計

Cargo 將引入**工作區（workspace）**的概念，用於管理包含多個 crate 的儲存庫。工作區具有以下特性：

* 一個工作區可包含多個本地 crate：一個「根 crate」與任意數量的「成員 crate」。
* 工作區的根 crate 擁有包含 `[workspace]` 鍵的 `Cargo.toml` 檔案，稱為「根 `Cargo.toml`」。
* 每當工作區中的任何 crate 被編譯時，輸出將放置在根 `Cargo.toml` 旁邊的 `target` 目錄中。
* 整個工作區共用一個 `Cargo.lock` 檔案，位於根 `Cargo.toml` 旁邊，涵蓋工作區中所有 crate 的依賴套件（以及開發依賴套件）。

有了工作區，Cargo 現在可以解決動機章節中提出的問題。接下來，需要定義工作區。秉持 Cargo 現有設定的精神，對於慣例的專案佈局這將大致自動處理，但也會提供明確的設定控制。

### 新的 manifest 鍵

首先，讓我們看看將新增到 `Cargo.toml` 的新 manifest 鍵：

```toml
[workspace]
members = ["relative/path/to/child1", "../child2"]

# 或是 ...

[package]
workspace = "../foo"
```

工作區的根 `Cargo.toml`（以 `[workspace]` 的存在來標示）負責定義整個工作區（列出所有成員）。此範例表示另外兩個 crate 將成為工作區的成員（同時包含根 crate 本身）。

`package.workspace` 鍵用於指向工作區的根 crate。例如，此 `Cargo.toml` 表示 `../foo` 中的 `Cargo.toml` 是此套件所屬的根 crate 的根 `Cargo.toml`。

這些鍵在 `Cargo.toml` 中套用時互斥。一個 crate *只能*指定 `package.workspace` 或指定 `[workspace]` 其中之一。也就是說，一個 crate 不能同時是工作區的根 crate（包含 `[workspace]`）並且也是另一個工作區的成員 crate（包含 `package.workspace`）。

### 「虛擬」`Cargo.toml`

有相當多的專案並不一定有適合作為工作區根的「根 `Cargo.toml`」。為了容納這些專案，並允許無論 crate 位於何處都能設定工作區的輸出，Cargo 現在將允許「虛擬 manifest」檔案。這些 manifest 目前**只會**包含 `[workspace]` 表格，且明顯缺少 `[project]` 或 `[package]` 頂層鍵。

Cargo 暫時將拒絕針對虛擬 manifest 執行許多指令，例如 `cargo build` 將被拒絕。然而，接受套件參數的指令，例如 `cargo test -p foo` 將被允許。工作區最終可透過 `--all` 旗標擴展，如此一來在工作區根目錄執行 `cargo build --all` 即可編譯所有 crate。

### 驗證工作區

若以下兩個條件成立，則工作區有效：

1. 工作區只有一個根 crate（即 `Cargo.toml` 中含有 `[workspace]` 的那個）。
2. `workspace.members` 中定義的所有工作區 crate 都透過 `package.workspace` 指回工作區根。

雖然每個工作區只有一個根的限制可能合理，但要求 crate 指回根的限制就不那麼直觀了。然而，若沒有這個限制，從不同 crate 的視角來看，工作區中的 crate 集合可能會有所不同。例如，若工作區根 A 包含 B，則 A 會認為 B 在 A 的工作區中。但若 B 未指回 A，則 B 不會認為 A 在其工作區中。這將導致每個工作區的 crate 集合不同，若被允許的話，進一步導致 `Cargo.lock` 失去同步。藉由確保工作區中所有 crate 彼此都有邊連接，Cargo 可以防止這種情況，並保證無論在工作區的何處執行，建置都是可靠的。

為減少錯誤設定，若上述兩個條件不成立，Cargo 將對任何試圖成為工作區一部分的 crate 發出錯誤。例如，若指定了 `package.workspace` 鍵，但該 crate 不是工作區根，或未指回原始 crate，則會發出錯誤。

### 隱式關聯

`package.workspace` 鍵與 `[workspace]` 表格的組合足以在 Cargo 中指定任何工作區。然而，必須為所有 crate 標註 `package.workspace` 父項或 `workspace.members` 列表可能相當繁瑣！為了減輕這個設定負擔，Cargo 將允許在某些情況下隱式定義這些鍵。

若 `package.workspace` 只會包含 `../`（或其重複），則可以省略。也就是說，若工作區的根在檔案系統層次結構中是 crate 上方第一個含有 `[workspace]` 的 `Cargo.toml`，則該 crate 可以省略 `package.workspace` 鍵。

其次，指定了 `[workspace]` **但沒有 `members` 鍵**的 crate 將遞迴爬取 `path` 依賴套件來填入此鍵。這樣一來，所有 `path` 依賴套件（以及遞迴地它們自己的 `path` 依賴套件）將天然地成為 `workspace.members` 的預設值。

請注意，這些隱式關聯也將受到上述所有明確設定中提到的相同驗證約束。

### 實際應用中的工作區

今日許多 Rust 專案在儲存庫根目錄已有 `Cargo.toml`，只需在根 `Cargo.toml` 中小幅新增 `[workspace]`，即可為該儲存庫中的所有 crate 建立工作區。例如：

* 具有 FFI 綁定子 crate 的 FFI crate

  ```
  Cargo.toml
  src/
  foo-sys/
    Cargo.toml
    src/
  ```

* 具有多個樹內依賴套件的 crate

  ```
  Cargo.toml
  src/
  dep1/
    Cargo.toml
    src/
  dep2/
    Cargo.toml
    src/
  ```

一些需要額外設定的佈局範例，以及所需的設定如下：

* 沒有任何根 crate 的目錄樹

  ```
  crate1/
    Cargo.toml
    src/
  crate2/
    Cargo.toml
    src/
  crate3/
    Cargo.toml
    src/
  ```

  這些 crate 可以透過在根目錄放置如下的 `Cargo.toml` 檔案，全部加入同一個工作區：

  ```toml
  [workspace]
  members = ["crate1", "crate2", "crate3"]
  ```

* 具有多個工作區的目錄樹

  ```
  ws1/
    crate1/
      Cargo.toml
      src/
    crate2/
      Cargo.toml
      src/
  ws2/
    Cargo.toml
    src/
    crate3/
      Cargo.toml
      src/
  ```

  這兩個工作區可以透過在各 manifest 中放置以下內容來設定：

  ```toml
  # ws1/Cargo.toml
  [workspace]
  members = ["crate1", "crate2"]
  ```

  ```toml
  # ws2/Cargo.toml
  [workspace]
  ```

* 具有非階層式工作區的目錄樹

  ```
  root/
    Cargo.toml
    src/
  crates/
    crate1/
      Cargo.toml
      src/
    crate2/
      Cargo.toml
      src/
  ```

  此工作區可以透過在各 manifest 中放置以下內容來設定：

  ```toml
  # root/Cargo.toml
  #
  # 注意：若這些是 path 依賴套件，則不需要 `members`。
  [workspace]
  members = ["../crates/crate1", "../crates/crate2"]
  ```

  ```toml
  # crates/crate1/Cargo.toml
  [package]
  workspace = "../../root"
  ```

  ```toml
  # crates/crate2/Cargo.toml
  [package]
  workspace = "../../root"
  ```

像編譯器這樣的專案可能需要完全明確的設定。`rust` 儲存庫在概念上有兩個工作區：標準函式庫和編譯器，這些需要在所有 crate 之間透過 `workspace.members` 和 `package.workspace` 鍵手動設定。

### 鎖定檔與覆寫的互動

工作區的主要特性之一是整個工作區只產生一個 `Cargo.lock`。然而，這個鎖定檔可能受到 [`[replace]` 覆寫][replace] 以及 `paths` 覆寫的影響。

[replace]: https://github.com/rust-lang/cargo/pull/2385

首先，產生的 `Cargo.lock` 不會只是各個專案鎖定檔的簡單串接。相反地，整個工作區將一次性整體解析，盡量減少使用的 crate 版本並盡可能共享依賴套件。例如，無論正在編譯哪個 crate，一個 `path` 依賴套件將始終擁有相同的依賴套件集合。

在與覆寫互動時，工作區將被修改為只允許 `[replace]` 存在於工作區根。此 `Cargo.toml` 將影響鎖定檔的產生，但不允許其他工作區成員擁有 `[replace]` 指令（並會產生具有說明性的錯誤訊息）。

最後，`paths` 覆寫將如常套用，並繼續相對於正在編譯的 crate（而非工作區根）套用。這些覆寫用於更局部的測試，因此不需要「必須在根目錄」的限制。

請注意，鎖定檔格式的此變更在技術上與舊版 `Cargo.lock` 不相容，但整個工作區功能也與舊版 Cargo 不相容。這將要求希望同時使用工作區和多個版本 Cargo 的專案提交多個 `Cargo.lock` 檔案；但若專案避免使用工作區，Cargo 將保持向前與向後相容。

### 未來擴展

一旦 Cargo 理解了 crate 工作區，我們可以輕鬆地為各種子指令擴展 `--all` 旗標，以執行以下任務：

* 測試工作區內的所有 crate（執行所有單元測試、文件測試等）
* 為工作區內一組 crate 建置所有二進位執行檔
* 視需要將工作區中的所有 crate 發布到 crates.io

此外，工作區可以開始在 crate 之間去重複（deduplicate）版本號、URL 資訊、作者資訊等中繼資料。

此 RFC 並不特別提議新增這些支援，只是展示工作區可用於解決 Cargo 中其他現有問題。

## 缺點

* 如提案所述，沒有辦法停用 Cargo 採取的隱式動作。雖然目前不清楚這種需求的使用場景，但理論上可能出現。

* 此功能實作後，沒有任何 crate 會隱式受益於工作區。現有的 crate 必須透過在某處加入 `[workspace]` 鍵來明確選用。

## 替代方案

* `workspace.members` 鍵可以支援 glob，以一次定義多個目錄。例如可以想像：

  ```toml
  [workspace]
  members = ["crates/*"]
  ```

  作為一種符合人體工學的方式，將 `crates` 資料夾中的所有子資料夾納入為 crate。

* Cargo 可以嘗試透過從 `Cargo.toml` 開始走訪整個目錄樹來推斷工作區成員。找到的所有子項目可以隱式成為工作區的成員。然而，走訪整個目錄樹並不總是有效率的，且無條件這樣做會造成不便。

## 未解決的問題

* 這種做法對於擁有大量 crate 的儲存庫是否能良好擴展？例如，winapi-rs 儲存庫是否會因此在標準 `cargo build` 時出現效能下降？
