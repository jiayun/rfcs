> 本文為 [RFC 3424](https://rust-lang.github.io/rfcs/3424-cargo-script.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: cargo-script
- Start Date: 2023-04-26
- Pre-RFC: [internals](https://internals.rust-lang.org/t/pre-rfc-cargo-script-for-everyone/18639)
- eRFC PR: [rust-lang/rfcs#3424](https://github.com/rust-lang/rfcs/pull/3424)
- Tracking Issue: [rust-lang/cargo#12207](https://github.com/rust-lang/cargo/issues/12207)

## 摘要
[summary]: #summary

這個*實驗性 RFC* 為 cargo 中的單一檔案套件新增不穩定支援，以便我們能透過實作來探索設計方向、解決問題並收集回饋。

單一檔案套件是內嵌了 manifest 的 `.rs` 檔案。這些檔案將如同 `Cargo.toml` 一樣，可透過 `--manifest-path` 接受使用。`cargo` 將被修改以接受 `cargo <file>.rs` 作為 `cargo run --manifest-path <file>.rs` 的捷徑。這使得可以將 `cargo` 放在 `#!` 行中，直接執行這些檔案。

範例：
```rust
#!/usr/bin/env cargo

//! ```cargo
//! [dependencies]
//! clap = { version = "4.2", features = ["derive"] }
//! ```

use clap::Parser;

#[derive(Parser, Debug)]
#[clap(version)]
struct Args {
    #[clap(short, long, help = "Path to config")]
    config: Option<std::path::PathBuf>,
}

fn main() {
    let args = Args::parse();
    println!("{:?}", args);
}
```
```console
$ ./prog --config file.toml
Args { config: Some("file.toml") }
```

請參閱 [`cargo-script-mvs`](https://crates.io/crates/cargo-script-mvs) 以取得示範。

## 動機
[motivation]: #motivation

**協作：**

在分享重現案例時，若所有內容都存在於單一程式碼片段中可供複製/貼上，會容易許多。否則，人們往往會省略 manifest 或對其細節說明不足。

這同樣使在教學時，與同事分享程式碼範例，或在書籍/部落格中分享變得更加容易。

**互通性：**

評估提案的一個角度是是否存在單一顯而易見的解決方案。雖然對於單一檔案套件並非如此，但其中仍有足夠的共同子集。透過標準化這個子集，我們可以讓各解決方案之間有更好的互通性（例如，[playground 可以獲得支援](https://users.rust-lang.org/t/call-for-contributors-to-the-rust-playground-for-upcoming-features/87110/14?u=epage)）。這將使協作更加容易。

**原型開發：**

目前，若要對 API 或語言進行原型開發或實驗，你需要：
- 使用 playground
  - 無法存取本地資源
  - 支援的 crate 有限
  - *注意：* 存在一些限制較少的 playground 替代方案，但這些方案知名度較低或有額外的複雜性。
- 找個地方執行 `cargo new`，視需要編輯 `Cargo.toml` 和 `main.rs`，然後 `cargo run` 它，再刪除它
  - 這需要許多額外步驟，增加了嘗試的阻力
  - 如果你在 `cargo` 認為應該是工作區成員的地方建立，這將會失敗

透過單一檔案套件：
- 建立和拆除這些實驗更容易，使其更有可能發生
- 所有 crate 都可使用
- 可使用本地資源

**一次性工具程式：**

建立一堆單一檔案的 bash 或 python 腳本並加入路徑中是相當簡單的事。相比之下，Rust 需要：
- 對每個「腳本」分別執行 `cargo new`，放入各自的目錄
- 為每個腳本建立包裝器，以便透過路徑存取，並將 `--manifest-path` 傳遞給 `cargo run`

## 指南層次說明
[guide-level-explanation]: #guide-level-explanation

作為 eRFC，本文旨在傳達我們希望達成的目標。許多細節在穩定化之前可能會有所變動。

### 建立新套件

*（改編自 [cargo book](https://doc.rust-lang.org/cargo/guide/creating-a-new-project.html)）*

要使用 Cargo 開始一個新的[套件][def-package]，建立一個名為 `hello_world.rs` 的檔案：
```rust
#!/usr/bin/env cargo

fn main() {
    println!("Hello, world!");
}
```

讓我們執行它
```console
$ chmod +x hello_world.rs
$ ./hello_world.rs
Hello, world!
```

### 依賴項

*（改編自 [cargo book](https://doc.rust-lang.org/cargo/guide/dependencies.html)）*

[crates.io] 是 Rust 社群的中央[*套件登錄所*][def-package-registry]，作為探索和下載[套件][def-package]的場所。`cargo` 預設設定為使用它來尋找所需的套件。

#### 新增依賴項

要依賴在 [crates.io] 上托管的函式庫，修改 `hello_world.rs`：
```rust
#!/usr/bin/env cargo

//! ```cargo
//! [dependencies]
//! regex = "1.8.0"
//! ```

fn main() {
    let re = Regex::new(r"^\d{4}-\d{2}-\d{2}$").unwrap();
    println!("Did our date match? {}", re.is_match("2014-01-01"));
}
```

doc comment 中的 `cargo` 區塊（支援任何模組內部 doc comment 風格）稱為 [***manifest***][def-manifest]，它包含 Cargo 編譯套件所需的所有元資料。這是以 [TOML] 格式（發音為 /tɑməl/）撰寫的。

`regex = "1.8.0"` 是 [crate][def-crate] 的名稱以及 [SemVer] 版本需求。[指定依賴項](https://doc.rust-lang.org/cargo/guide/../reference/specifying-dependencies.html)文件提供了更多有關此處選項的資訊。

你可以重新執行此程式，Cargo 將會取得新的依賴項及其所有相依套件。你可以透過傳入 `--verbose` 來觀察這個過程：
```console
$ cargo --verbose ./hello_world.rs
      Updating crates.io index
   Downloading memchr v0.1.5
   Downloading libc v0.1.10
   Downloading regex-syntax v0.2.1
   Downloading memchr v0.1.5
   Downloading aho-corasick v0.3.0
   Downloading regex v0.1.41
     Compiling memchr v0.1.5
     Compiling libc v0.1.10
     Compiling regex-syntax v0.2.1
     Compiling memchr v0.1.5
     Compiling aho-corasick v0.3.0
     Compiling regex v0.1.41
     Compiling hello_world v0.1.0 (file:///path/to/package/hello_world)
Did our date match? true
```

Cargo 將會快取關於我們使用的所有這些依賴項的確切修訂版本資訊（位於稱為 `CARGO_HOME` 的位置）。

現在，如果 `regex` 有更新，我們仍然會使用同一個修訂版本進行建置，直到我們選擇執行 `cargo update --manifest-path hello_world.rs`。

### 套件配置

*（改編自 [cargo book](https://doc.rust-lang.org/cargo/guide/project-layout.html)）*

當單一檔案不夠用時，你可以單獨定義一個 `Cargo.toml` 檔案以及 `src/main.rs` 檔案。執行：
```console
$ cargo new hello_world --bin
```

我們傳入 `--bin` 是因為我們要建立一個二進位程式；如果我們要建立函式庫，則會傳入 `--lib`。這預設也會初始化一個新的 `git` 儲存庫。如果你不想要這樣做，請傳入 `--vcs none`。

讓我們看看 Cargo 為我們產生了什麼：
```console
$ cd hello_world
$ tree .
.
├── Cargo.toml
└── src
    └── main.rs

1 directory, 2 files
```
與 `hello_world.rs` 不同，`Cargo.toml` 需要更多的上下文：
```toml
[package]
name = "hello_world"
version = "0.1.0"
edition = "2021"

[dependencies]

```

Cargo 使用檔案配置的慣例，讓初入一個新的 Cargo [套件][def-package]變得容易：

```text
.
├── Cargo.lock
├── Cargo.toml
├── src/
│   ├── lib.rs
│   ├── main.rs
│   └── bin/
│       ├── named-executable.rs
│       ├── another-executable.rs
│       └── multi-file-executable/
│           ├── main.rs
│           └── some_module.rs
├── benches/
│   ├── large-input.rs
│   └── multi-file-bench/
│       ├── main.rs
│       └── bench_module.rs
├── examples/
│   ├── simple.rs
│   └── multi-file-example/
│       ├── main.rs
│       └── ex_module.rs
└── tests/
    ├── some-integration-tests.rs
    └── multi-file-test/
        ├── main.rs
        └── test_module.rs
```

* `Cargo.toml` 和 `Cargo.lock` 存放在套件的根目錄（*套件根目錄*）。
* 原始碼放在 `src` 目錄中。
* 預設的函式庫檔案是 `src/lib.rs`。
* 預設的可執行檔案是 `src/main.rs`。
    * 其他可執行檔可以放在 `src/bin/` 中。
* 基準測試放在 `benches` 目錄中。
* 範例放在 `examples` 目錄中。
* 整合測試放在 `tests` 目錄中。

如果一個二進位檔、範例、基準測試或整合測試由多個原始碼檔案組成，請將 `main.rs` 檔案與額外的[*模組*][def-module]一起放在 `src/bin`、`examples`、`benches` 或 `tests` 目錄的子目錄中。可執行檔的名稱將是目錄名稱。

你可以在 [the book][book-modules] 中了解更多關於 Rust 模組系統的資訊。

請參閱[設定目標]以了解手動設定目標的更多細節。
請參閱[目標自動探索]以了解更多關於控制 Cargo 如何自動推斷目標名稱的資訊。

[book-modules]: https://doc.rust-lang.org/cargo/guide/../../book/ch07-00-managing-growing-projects-with-packages-crates-and-modules.html
[Configuring a target]: https://doc.rust-lang.org/cargo/guide/../reference/cargo-targets.html#configuring-a-target
[def-package]:           https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#package          '"package" (glossary entry)'
[Target auto-discovery]: https://doc.rust-lang.org/cargo/guide/../reference/cargo-targets.html#target-auto-discovery
[TOML]: https://toml.io/
[crates.io]: https://crates.io/
[SemVer]: https://semver.org
[def-crate]:             https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#crate             '"crate" (glossary entry)'
[def-package]:           https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#package           '"package" (glossary entry)'
[def-package-registry]:  https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#package-registry  '"package-registry" (glossary entry)'
[def-manifest]:          https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#manifest          '"manifest" (glossary entry)'

## 參考層次說明
[reference-level-explanation]: #reference-level-explanation

細節將交由實作決定。

評估決策的初步準則：
- 單一檔案套件應具備一流的使用體驗
  - 提供更高品質的體驗（不像是一種臨時方案或附加功能）
  - 可遷移的知識，無論是使用經驗、Stack Overflow 解答等
  - 在單一檔案和多檔案套件之間更容易進行無輔助的遷移
  - 工作流程差異越大，cargo 團隊的維護和支援成本就越高
  - 應用範例：
    - 像執行測試這樣的工作流程，應與多檔案套件相同，而非分歧
    - Manifest 格式應相同，而非使用特殊的結構描述或資料格式
- 開始新的單一檔案套件的阻力應該最小
  - 容易記憶、語法簡潔，使人們在一次性情境、實驗或原型開發使用案例中無需工具輔助就更願意使用
  - 應用範例：
    - 內嵌 manifest 是可選的，這也意味著我們不能要求使用者指定 `edition`
    - 另請參閱一流體驗的應用範例
    - 單一檔案套件的工作區不應自動探索，因為這將會失敗，除非工作區也擁有該單一檔案套件，而這將會破壞只是在任意位置建立檔案來嘗試想法的工作流程。
- Cargo/rustc 的診斷和訊息（包括 `cargo metadata`）應該以單一檔案套件的角度來呈現，而非任何暫存檔案
  - 更容易理解訊息
  - 提供更高品質的體驗（不像是一種臨時方案或附加功能）
  - 應用範例：
    - 很可能需要 rustc 直接理解單一檔案套件，這樣 cargo 就不必將 `.rs` 內容分離到暫存檔案再傳遞給 cargo，以避免錯誤指向錯誤的檔案
    - 很可能需要調整 `toml_edit` 回傳的錯誤，以便根據原始原始碼呈現 manifest 錯誤，這需要精確的位置資訊。

## 缺點
[drawbacks]: #drawbacks

這可能會滲透到 cargo 的整個程式碼庫。雖然我們相當有把握這有通往穩定化的路徑，且不會拖延太久，但在此之前，我們將為此付出代價卻幾乎沒有收益。

等到這個功能穩定化後，這也增加了 cargo 團隊需要維護和支援的 cargo 表面積。

我們不會為 `build.rs`、`[lib]` 支援、過程宏或其他後續功能預留語法，前提是假設如果需要這些功能，使用者應該使用多檔案套件。

## 原理與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 範疇

`cargo-script` 系列工具有單一指令：
- 執行帶有內嵌 manifest 的 `.rs` 檔案
- 評估命令列引數（`--expr`、`--loop`）

這種行為（不含內嵌 manifest）反映了你對腳本環境的期望，但不含 REPL。我們可以在設計時考慮未來加入 REPL 的可能性。

然而：
- `.rs` 檔案與 REPL/CLI 引數的需求不同，例如它們取得依賴項定義的方式
- REPL 是一個更大的問題，需要引入許多與 `.rs` 檔案無關的互動行為
- Rust 的 REPL 在未來的可能性更加模糊，使得現在就為其設計顯得過早

因此，這個 eRFC 的範疇僅限於執行單一檔案 Rust 套件。

### 第一方 vs 第三方

如前所述，成為第一方的原因之一是為了標準化這方面的慣例，這也能提供更好的互通性。

預設實作可確保人們會使用它。例如，`clap` 收到了一個使用 `cargo-play` 腳本的重現案例的 issue，但該腳本未被使用，因為安裝另一個陌生的工具實在不值得。

這也改善了整體體驗，因為你不需要第三方指令來重新實現對每個潛在功能的支援，包括：
- `cargo test` 和其他內建 cargo 指令
- `cargo expand` 和其他第三方 cargo 指令
- `rust-analyzer` 和其他編輯器/IDE 整合

雖然其他第三方 cargo 指令可能不會立即採用單一檔案套件，但第一方支援將有助於鼓勵其採用。

這仍為第三方實作留有空間，可以進行差異化或實驗：
- 降低開銷的替代快取機制
- 支援隱式 `main`，如 doc comment 範例
- 隱式 `main` 的範本支援，用於自訂 `use`、`extern`、`#[feature]` 等
- 速記依賴語法（例如 `//# serde_json = "*"`）
- 優先考量其他工作流程，如執行期效能

## 先前技術
[prior-art]: #prior-art

請參閱[下載依賴項的單一檔案腳本](https://dbohdan.com/scripts-with-dependencies)以廣泛了解這個領域。

現有的 Rust 解決方案：
- [`cargo-script`](https://github.com/DanielKeep/cargo-script)
  - 單一檔案（`.crs` 副檔名）Rust 程式碼
    - 在 `cargo` doc comment 程式碼圍欄中的部分 manifest，或在 comment 指令中的依賴項
    - 用於 shebang 和在 Windows 上設定檔案關聯的 `run-cargo-script`
  - 效能：共享 `CARGO_TARGET_DIR`，重用依賴項建置
  - `--expr <expr>` 用於將表達式作為引數（包裝在區塊中，並以 `{:?}` 列印區塊值）
     - `--dep` 旗標，因為指令在此處不易使用
  - `--loop <expr>` 用於在每一行上執行的閉包
  - `--test` 等旗標以彌補 cargo 不理解這些檔案的問題
  - `--force` 強制重建以及 `--clear-cache`
  - 透過一些環境變數與腳本通訊
- [`cargo-scripter`](https://crates.io/crates/cargo-scripter)
  - 見上文，多了 8 個 commit
- [`cargo-eval`](https://crates.io/crates/cargo-eval)
  - 見上文，多了幾個 commit
- [`rust-script`](https://crates.io/crates/rust-script)
  - 見上文
  - 副檔名改為 `.ers` / `.rs`
  - 主要使用情境為不帶子指令的單一二進位檔，便於執行
  - 支援隱式 main，包含 `async main`（與 rustdoc 不同的實作）
  - `--toolchain-version` 旗標
- [`cargo-play`](https://crates.io/crates/cargo-play)
  - 允許多檔案腳本，第一個指定的為 `main`
  - 依賴語法 `//# serde_json = "*"`
  - 其他方面似乎具有 `cargo-script` 功能的子集
- [`cargo-wop`](https://crates.io/crates/cargo-wop)
  - `cargo wop` 對於單一檔案 Rust 腳本，就如同 `cargo` 對於多檔案 Rust 專案

相關的 Rust 解決方案：
- [Playground](https://play.rust-lang.org/)
  - 包含前 100 個 crate
- [Rust Explorer](https://users.rust-lang.org/t/rust-playground-with-the-top-10k-crates/75746)
  - 使用 comment 語法指定依賴項
- [`runner`](https://github.com/stevedonovan/runner/)
  - 全域 `Cargo.toml`，透過 `runner --add <dep>` 新增依賴項，以及各種指令/引數與共享 crate 互動
  - 全域、可編輯的前置/範本
  - `-e <expr>` 支援
  - `-i <expr>` 支援，用於消費和列印迭代器值
  - `-n <expr>` 逐行執行
- [`evcxr`](https://github.com/google/evcxr)
  - 包含 REPL 和 Jupyter kernel 的傘形專案
  - 需要選擇不在 panic 時結束
  - 以 `:` 開頭的表達式是 REPL 指令
  - 使用參考有限制
- [`irust`](https://github.com/sigmaSd/IRust)
  - Rust REPL
  - 以 `:` 開頭的表達式是 REPL 指令
  - 全域、使用者可編輯的前置 crate
- [papyrust](https://crates.io/crates/papyrust)
  - 非單一檔案；僅為 cargo 套件提供快速快取

D：
- [dub](https://dub.pm/advanced_usage)
  - `dub hello.d` 是 `dub run --single hello.d` 的捷徑
  - 位於檔案頂部的普通巢狀區塊 comment（非 doc comment），帶有 `dub.sdl:` 標頭

Java
- [JEP 330: 啟動單一原始碼檔案程式](https://openjdk.org/jeps/330)
- [jbang](https://www.jbang.dev/)
  - 帶有範本的 `jbang init`
  - `jbang edit` 支援，設定推薦的編輯器和環境
  - 不鼓勵使用 `#!`，而是鼓勵像 shell 程式碼那樣使用 `///usr/bin/env jbang "$0" "$@" ; exit $?`
  - 透過 comment 指令控制依賴項和編譯器旗標，包含：
    - `//DEPS info.picocli:picocli:4.5.0`（gradle 風格的定位器）
      - 可以宣告一個依賴項作為其他依賴項版本的來源（bom-pom）
    - `//COMPILE_OPTIONS <flags>`
    - `//NATIVE_OPTIONS <flags>`
    - `//RUNTIME_OPTIONS <flags>`
  - 可以從 markdown 執行程式碼區塊
  - `--code` 旗標在命令列執行程式碼
  - 接受來自 `stdin` 的腳本

Haskell
- [`runghc` / `runhaskell`](https://downloads.haskell.org/ghc/latest/docs/users_guide/runghc.html)
  - 使用者可以在傳入時省略副檔名（即只用檔案主名）
- [cabal 的單一檔案 Haskell 腳本](https://cabal.readthedocs.io/en/stable/getting-started.html#run-a-single-file-haskell-script)
  - 指令就是 `cabal`，如果一個檔案與子指令同名可能會有奇怪的情況
  - Manifest 放在以 `cabal:` 開頭的多行 comment 中
  - 無論使用哪種調用方式，腳本都以 `--quiet` 執行
  - 記錄在「入門指南」中，並在 `cabal run` 下進一步說明。
- [`stack script`](https://www.wespiser.com/posts/2020-02-02-Command-Line-Haskell.html)
  - `stack` 充當 `#!` 中使用的捷徑
  - 委派解析器資訊，但可以在命令列上擴充
  - 可以在以 `stack script` 開頭的多行 comment 中指定命令列旗標

跨語言
- [`scriptisto`](https://github.com/igor-petruk/scriptisto)
  - 支援任何編譯型語言
  - Comment 指令提供建置指令
- [nix-script](https://github.com/BrianHicks/nix-script)
  - scriptisto 的 Nix 版本，讓你使用任何 Nix 依賴項

## 未解決問題
[unresolved-questions]: #unresolved-questions

透過 eRFC 流程，我們特別希望解決：

`#!` 行中應該使用什麼指令？
- 如果使用 `cargo`，它相對於內建指令、別名和外部指令的優先順序為何。
- 如果使用其他名稱，要叫什麼？
- 如果使用 `cargo-<foo>`，如何處理 `cargo foo` 和 `cargo-foo` 之間的行為差異，因為 `cargo foo` 在跨平台的 `#!` 行中無法正常運作

如何降低建置時間以獲得最佳的探索體驗？
- 例如使用中央 `CARGO_TARGET_DIR`
- 例如在腳本間鎖定到類似的依賴項，以在 `CARGO_TARGET_DIR` 中重用更多快取

預設的 `RUST_BACKTRACE` 設定如何影響單一檔案套件的使用案例，以及解決這個問題是否值得？

單一檔案套件是否應在當前工作目錄的環境（`.cargo/config.toml`、`rust-toolchain.toml`）中執行（如 `cargo run`），還是在像自己目錄這樣的固定位置執行（更像 `cargo install`）？

如何在檔案中內嵌 manifest？
- 新使用者看到時有多明顯
- 新使用者記憶和輸入有多容易
- 機器可編輯性，供 `cargo add` 等工具使用
- 需要根據前述設計準則是有效的 Rust 程式碼
- 鎖定檔案可能也需要重用我們將元資料附加到檔案的方式

我們如何處理鎖定檔案，在單一檔案套件使用案例需求（單一檔案、容易複製/貼上等）與 Rust 可重現性期望之間取得平衡？
- 分享單一檔案專案應該簡單
  - 在「複製/貼上」場景（如 issue 中的重現案例）中，鎖定檔案對重現有多大影響？
- 有對 Rust 可重現體驗的期望
- 產生額外檔案可能讓使用者感到煩惱（此外也讓分享所有內容變得更困難）
- 我們需要一種方式來儲存 `stdin` 的鎖定檔案，而不會與並行執行衝突
- `cargo` 已經讓多檔案套件的 `Cargo.lock` 持久化成為可選項，在某些情況下鼓勵不持久化
- 新使用者應該能夠輕鬆閱讀和撰寫單一檔案套件
- 未來的可能性是允許單一檔案套件屬於工作區，此時它們將使用工作區的 `Cargo.lock` 檔案。這限制了討論的範疇，並提供了一個替代方案來處理此處所決定的事項。
- 唯讀的單一檔案套件（例如，在沒有 root 權限的情況下執行 `/usr/bin/package.rs`）

我們如何處理 `package.edition` 欄位，在單一檔案套件使用案例需求（無樣板程式碼、現代化體驗）與 Rust 可重現性期望之間取得平衡？
- 符合可重現 Rust 體驗的期望
- 使用者通常希望獲得最新體驗
- 樣板程式碼與實驗和原型開發相悖
- 如果我們從 `stdin` 讀取，可能沒有支撐的檔案

較小的問題包括：
- 我們是否應該支援使用 `-` 的明確 stdin？隱式 stdin？
- 我們是否應該在初始 MVP 中支援工作區？
- 單一檔案套件是否需要獨特的副檔名？
- 在 Windows 上應該註冊哪些（如有）檔案關聯？
- 由於單一檔案套件不會自動探索（例如 `cargo test` 是 `cargo test --manifest-path Cargo.toml` 的縮寫），是否有辦法讓在單一檔案套件上執行 cargo 指令更方便？

這些問題的潛在答案被刻意省略，以幫助將討論集中在所提議的實驗上。有關這些問題潛在答案的先前列舉，請參閱 [Internals 上的 Pre-RFC](https://internals.rust-lang.org/t/pre-rfc-cargo-script-for-everyone/18639)。

## 未來可能性
[future-possibilities]: #future-possibilities

### 隱式 `main` 支援

如同 doc comment 範例，我們可以支援隱式 `main`。

理想情況下，這應該在語言層面提供支援：
- 確保 playground、`rustdoc` 和 `cargo` 之間統一的體驗
- `cargo` 可以直接執行檔案，而無需寫入中間檔案
  - 這在有頂層陳述式如 `extern`（較歷史性的）或二進位層級屬性時會變得脆弱

行為可以透過 edition 控制

### REPL

請參閱 [REPL 探索](https://github.com/epage/cargo-script-mvs/discussions/102)

就 CLI 方面而言，我們可以將其命名為 `cargo shell`，它會讓你進入當前套件中的互動式 shell，載入現有的依賴項（包括開發依賴項）。這樣也很自然地可以加入 `--eval <expr>` 旗標。

理想情況下，這個 REPL 也應允許等同於 `python -i <file>` 的功能，不是執行現有程式碼，而是讓特定檔案的 API 項目可用，以便在較大專案中對私有程式碼進行互動式白箱測試。
