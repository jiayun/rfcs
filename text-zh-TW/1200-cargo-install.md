> 本文為 [RFC 1200](https://rust-lang.github.io/rfcs/1200-cargo-install.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2015-07-10
- RFC PR: [rust-lang/rfcs#1200](https://github.com/rust-lang/rfcs/pull/1200)
- Rust Issue: N/A

## 摘要

在 Cargo 中新增一個子命令 `install`，將以 `[[bin]]` 為目標的套件安裝至本地系統中 Cargo 專屬的目錄裡。

## 動機

長久以來，[幾乎一直有人希望][cargo-37]能夠在本地安裝 Cargo 套件，但這個需求確切的含義在一段時間內並不明確。然而，現在我們有了 crates.io 以及豐富的 Cargo 使用經驗，`cargo install` 所要填補的空缺已經清晰許多。

[cargo-37]: https://github.com/rust-lang/cargo/issues/37

從根本上而言，Cargo 是 Rust 社群中無所不在的工具，實作 `cargo install` 將有助於開發者之間共享 Rust 程式碼。安裝新的 cargo 子命令、安裝編輯器插件等簡單任務，只需一個 `cargo install` 即可完成。Cargo 可以自行管理依賴關係與版本，讓整個流程盡可能無縫接軌。

換個角度說，讓程式碼的共享變得輕而易舉是 Cargo 的核心設計目標之一，而擴展至二進位檔案不過是 Cargo 核心功能的延伸。

## 詳細設計

以下新的子命令將被加入 Cargo：

```
Install a crate onto the local system

Installing new crates:
    cargo install [options]
    cargo install [options] [-p CRATE | --package CRATE] [--vers VERS]
    cargo install [options] --git URL [--branch BRANCH | --tag TAG | --rev SHA]
    cargo install [options] --path PATH

Managing installed crates:
    cargo install [options] --list

Options:
    -h, --help              Print this message
    -j N, --jobs N          The number of jobs to run in parallel
    --features FEATURES     Space-separated list of features to activate
    --no-default-features   Do not build the `default` feature
    --debug                 Build in debug mode instead of release mode
    --bin NAME              Only install the binary NAME
    --example EXAMPLE       Install the example EXAMPLE instead of binaries
    -p, --package CRATE     Install this crate from crates.io or select the
                            package in a repository/path to install.
    -v, --verbose           Use verbose output
    --root                  Directory to install packages into

This command manages Cargo's local set of install binary crates. Only packages
which have [[bin]] targets can be installed, and all binaries are installed into
`$HOME/.cargo/bin` by default (or `$CARGO_HOME/bin` if you change the home
directory).

There are multiple methods of installing a new crate onto the system. The
`cargo install` command with no arguments will install the current crate (as
specified by the current directory). Otherwise the `-p`, `--package`, `--git`,
and `--path` options all specify the source from which a crate is being
installed. The `-p` and `--package` options will download crates from crates.io.

Crates from crates.io can optionally specify the version they wish to install
via the `--vers` flags, and similarly packages from git repositories can
optionally specify the branch, tag, or revision that should be installed. If a
crate has multiple binaries, the `--bin` argument can selectively install only
one of them, and if you'd rather install examples the `--example` argument can
be used as well.

The `--list` option will list all installed packages (and their versions).
```

### 安裝 Crate

Cargo 在從各種來源安裝 crate 以及指定安裝內容方面，力求盡可能靈活。所有二進位檔案將儲存在一個 **cargo 本地**目錄中，關於確切位置的更多細節請見下文。

Cargo 不會嘗試將二進位檔案或 crate 安裝至系統目錄（例如 `/usr`），那是系統套件管理器的職責。

要使用已安裝的 crate，只需將二進位檔案路徑加入 `PATH` 環境變數中即可。若執行 `cargo install` 時偵測到 `PATH` 尚未正確設定，系統將會提示此建議。

##### Crate 來源

`cargo install` 命令能夠從 Cargo 已支援的任何來源安裝 crate。例如，它一開始即可從 crates.io、git 儲存庫以及本地路徑進行安裝。如同一般的依賴關係，從 crates.io 下載時可指定版本，git 儲存庫則可指定分支、標籤或修訂版本。

##### 包含多個 Crate 的來源

git 儲存庫和路徑等來源可能包含多個 crate，Cargo 需要一種方式來判斷要安裝哪一個。若儲存庫（或路徑）中存在多個 crate，Cargo 將依序套用以下啟發式規則來選擇：

1. 若指定了 `-p` 參數，使用該 crate。
2. 若只有一個 crate 包含二進位目標，使用該 crate。
3. 若只有一個 crate 包含範例，使用該 crate。
4. 輸出錯誤訊息，建議使用 `-p` 旗標。

##### Crate 中的多個二進位目標

選定 crate 後，Cargo 預設會建置並安裝所有二進位檔案。可透過 `--bin` 或 `--example` 旗標來調整本地系統上所安裝的內容。

##### 建置二進位檔案

`cargo install` 命令具備一些與 `cargo build` 等命令相同的標準建置選項，但一個關鍵差異是：已安裝二進位檔案的預設模式為 `--release`，因此提供了 `--debug` 旗標以切換回除錯模式。此外，也可指定 `--features` 旗標來啟用待安裝 crate 的各項功能。

`--target` 選項被省略，因為 `cargo install` 並非為了建立要部署至其他平台的交叉編譯二進位檔案而設計。

##### 衝突的 Crate

Cargo 不會為 crate 的安裝目錄設置命名空間，因此二進位檔案名稱可能發生衝突。例如，若 crate A 與 crate B 都提供一個名為 `foo` 的二進位檔案，則兩者無法同時安裝。Cargo 將拒絕此類情況，並建議透過 `--bin` 選擇特定二進位檔案，或先解除安裝衝突的 crate。

##### 輸出產物的放置位置

`cargo install` 命令可自訂輸出產物的存放位置，以便將套件安裝至自訂位置。安裝的根目錄將依照以下優先順序決定，取第一個有效指定的值：

1. 命令列上的 `--root` 參數。
2. 環境變數 `CARGO_INSTALL_ROOT`。
3. 設定選項 `install.root`。
4. `$CARGO_HOME` 的值（同樣以獨立的優先順序決定）。

確定根目錄後，Cargo 將所有二進位檔案放置於 `$INSTALL_ROOT/bin` 資料夾中。Cargo 也保留在此資料夾中保存一些中繼資料的權利，以便追蹤已安裝的內容以及各二進位檔案所屬的套件。

### 管理已安裝的套件

若 Cargo 提供安裝套件的功能，理應也提供管理已安裝內容的能力！第一步只是查看已安裝的項目，這可透過 `cargo install --list` 來完成。

### 移除 Crate

要移除已安裝的 crate，將在 Cargo 中新增另一個子命令：

```
Remove a locally installed crate

Usage:
    cargo uninstall [options] SPEC

Options:
    -h, --help              Print this message
    --bin NAME              Only uninstall the binary NAME
    --example EXAMPLE       Only uninstall the example EXAMPLE
    -v, --verbose           Use verbose output

The argument SPEC is a package id specification (see `cargo help pkgid`) to
specify which crate should be uninstalled. By default all binaries are
uninstalled for a crate but the `--bin` and `--example` flags can be used to
only uninstall particular binaries.
```

Cargo 不會移除已解除安裝 crate 的原始碼，只會移除由 Cargo 本身安裝的二進位檔案。

### 非二進位產物

Cargo 目前不會嘗試管理 `cargo build` 所產生的二進位產物以外的任何內容。例如，以下項目對已安裝的 crate 將不可用：

* 作為 `cargo build` 一部分所建置的動態原生函式庫。
* 未包含在二進位檔案本身中的原生資產，例如圖片。
* 原始碼不保證存在，且二進位檔案也不知道原始碼的位置。

此外，Cargo 目前不會提供設定套件安裝階段的功能。人們常常希望有一個「預安裝腳本」來執行各種清理任務，這留待未來作為 Cargo 的擴展功能。

## 缺點

除了標準的「這增加了更多介面面積」以及「一開始可能想積極加入更多功能」等顧慮外，目前沒有已知的缺點。

## 替代方案

### 系統套件管理器

將精力投入 `cargo install` 的主要替代方案，是改為投入系統特定的套件管理器。例如，系統套件管理器與 `cargo install` 之間的界線有些模糊，而「官方」的套件發布方式理論上應該透過系統套件管理器進行。這種方式也有一個好處：對 Rust 社群以外的人也有利，因為管理程式不需要安裝 Cargo。然而，此方法並非沒有缺點：

* 系統套件管理器**種類繁多**，Cargo 要支援為所有系統套件管理器建置套件，所需付出的精力尚不明確。
* 實際上為系統套件管理器準備一個套件可能相當繁瑣，且往往伴隨著大量額外負擔。
* 即使系統套件建立完成，也必須以某種形式加入線上儲存庫，而各個發行版的要求往往各不相同。

總體而言，即使 Cargo 投入精力促進系統套件的建立，**發布 Rust 程式的門檻仍然過高**。如果一切按計劃進行，僅透過系統套件管理器發布套件，由於各種要求及其多樣性，仍然存在固有的複雜性，實屬遺憾。`cargo install` 命令提供了一個跨平台、易於使用的介面（儘管是 Rust 特有的）來安裝二進位檔案。

預期所有主要的 Rust 專案仍然會投入精力透過標準套件管理器進行發布，Cargo 當然也有空間在這方面提供協助，但這並不能取代 `cargo install` 的需求。

### 安裝函式庫

`cargo install` 的另一種可能是不僅能安裝二進位檔案，還能安裝函式庫。然而，這樣做的意義相當模糊，且其價值並不明確。例如，所有 Cargo 建置都無法存取這些函式庫（因為 Cargo 保留對依賴關係的控制權）。這或許意味著正常呼叫 `rustc` 時可以存取這些函式庫（例如用於小型一次性腳本），但目前尚不清楚這樣做是否值得支援函式庫的安裝。

另一種對安裝函式庫的可能解釋是：開發者告知 Cargo 某個函式庫應以預先編譯的形式存在。若任何編譯過程需要使用該函式庫，則可直接使用預先編譯的版本，而無需重新編譯。然而，這項工作似乎最好留給 `cargo build` 處理，因為它能自動應對編譯器版本變更等情況。在 `cargo build` 層級加入快取機制，也可能比在 `cargo install` 層級更為適當。

## 未解決的問題

目前尚無。
