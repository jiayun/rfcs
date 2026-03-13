> 本文為 [RFC 3502](https://rust-lang.github.io/rfcs/3502-cargo-script.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cargo-script`
- Start Date: 2023-03-31
- Pre-RFC: [internals](https://internals.rust-lang.org/t/pre-rfc-cargo-script-for-everyone/18639)
- eRFC PR: [rust-lang/rfcs#3424](https://github.com/rust-lang/rfcs/pull/3424)
- RFC PR: [rust-lang/rfcs#3502](https://github.com/rust-lang/rfcs/pull/3502)
- Rust Issue: [rust-lang/cargo#12207](https://github.com/rust-lang/cargo/issues/12207)

## 摘要
[summary]: #summary

本 RFC 為 cargo 新增單一檔案 bin 套件的支援。
單一檔案 bin 套件是內嵌 manifest 且含有 `main` 的 Rust 原始碼檔案。
這些檔案將被 cargo 命令接受作為 `--manifest-path`，就像 `Cargo.toml` 檔案一樣。
`cargo` 將被修改以接受 `cargo <file>.rs` 作為 `cargo run --manifest-path <file>.rs` 的捷徑；
這允許將 `cargo` 放在 `#!` 行中以直接執行這些檔案。

單一檔案 lib 套件、發布及工作區（workspace）的支援暫緩。

範例：
````rust
#!/usr/bin/env cargo
---
[dependencies]
clap = { version = "4.2", features = ["derive"] }
---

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
````
```console
$ ./prog.rs --config file.toml
warning: `package.edition` is unspecified, defaulting to `2021`
    Finished dev [unoptimized + debuginfo] target(s) in 0.06s
     Running `/home/epage/.cargo/target/98/07dcd6510bdcec/debug/prog`
Args { config: Some("file.toml") }
```

請參閱 [`-Zscript`](https://doc.rust-lang.org/nightly/cargo/reference/unstable.html#script) 以了解現有的實作。

## 動機
[motivation]: #motivation

**協作：**

在分享重現案例時，若所有內容都存在於單一程式碼片段中可以直接複製貼上，會方便許多。
否則，人們往往會省略 manifest 或對其細節描述不足。

這同樣使得在教學書籍或部落格中與同事或讀者分享程式碼樣本變得更加容易。

**互通性：**

評估是否納入某項功能的角度之一，是看是否存在一個明顯的單一解決方案。
雖然對單一檔案套件而言並非如此，但確實存在足夠的子集。
透過標準化該子集，我們能讓不同解決方案之間的互通性更高
（例如 [playground 可以獲得支援](https://users.rust-lang.org/t/call-for-contributors-to-the-rust-playground-for-upcoming-features/87110/14?u=epage)）。
這將使協作更加容易。

**原型開發：**

目前若要進行原型開發或試驗 API 或語言特性，你需要：
- 使用 playground
  - 無法存取本機資源
  - 支援的 crate 有限
  - *注意：* 有一些 playground 的替代方案限制可能較少，但要麼知名度較低，要麼有額外的複雜性。
- 找地方執行 `cargo new`，視需要編輯 `Cargo.toml` 和 `main.rs`，執行 `cargo run`，然後刪除
  - 這需要許多額外步驟，增加了嘗試的摩擦力
  - 若你在 `cargo` 認為應為工作區成員的位置建立，這將失敗

透過單一檔案套件，
- 設置和拆除這些實驗更加容易，讓它更可能發生
- 所有 crate 都將可用
- 本機資源也可存取

**一次性工具程式：**

將一堆單一檔案的 bash 或 Python 腳本放入目錄並加入 PATH，相當簡單。
相較之下，Rust 需要：
- 用 `cargo new` 將每個「腳本」建立在各自的目錄中
- 為每個腳本建立包裝程式，以便能在 PATH 中存取，並傳入 `--manifest-path` 給 `cargo run`

**非目標：**

儘管如此，這並不需要完全處理協作、互通性、原型開發或一次性工具程式的所有使用情境。
使用者隨時可以升級為帶有明確 `Cargo.toml` 檔案的一般套件。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

### 建立新套件

*（改編自 [cargo 書](https://doc.rust-lang.org/cargo/guide/creating-a-new-project.html)）*

要使用 Cargo 啟動一個新的[套件][def-package]，請建立名為 `hello_world.rs` 的檔案：
```rust
#!/usr/bin/env cargo

fn main() {
    println!("Hello, world!");
}
```

讓我們執行它：
```console
$ chmod +x hello_world.rs
$ ./hello_world.rs
warning: `package.edition` is unspecified, defaulting to `2021`
    Finished dev [unoptimized + debuginfo] target(s) in 0.06s
     Running `/home/epage/.cargo/target/98/07dcd6510bdcec/debug/hello_world`
Hello, world!
```

### 依賴項

*（改編自 [cargo 書](https://doc.rust-lang.org/cargo/guide/dependencies.html)）*

[crates.io] 是 Rust 社群的中央[*套件登錄庫*][def-package-registry]，
用於探索和下載[套件][def-package]。`cargo` 預設配置為使用它來尋找所需的套件。

#### 新增依賴項

要依賴 [crates.io] 上託管的函式庫，請修改 `hello_world.rs`：
````rust
#!/usr/bin/env cargo
---
[dependencies]
time = "0.1.12"
---

fn main() {
    println!("Hello, world!");
}
````

`cargo` frontmatter 內的資料稱為 [***manifest***][def-manifest]，
它包含 Cargo 編譯套件所需的所有元資料。
這是以 [TOML] 格式（發音為 /tɑməl/）撰寫的。

`time = "0.1.12"` 是 [crate][def-crate] 的名稱及 [SemVer] 版本需求。
[指定依賴項](https://doc.rust-lang.org/cargo/guide/../reference/specifying-dependencies.html)文件中有更多關於可用選項的資訊。

如果我們還想新增對 `regex` crate 的依賴，我們不需要為每個列出的 crate 添加 `[dependencies]`。
以下是包含對 `time` 和 `regex` crate 依賴的完整 `hello_world.rs` 檔案：

````rust
#!/usr/bin/env cargo
---
[dependencies]
time = "0.1.12"
regex = "0.1.41"
---

fn main() {
    let re = Regex::new(r"^\d{4}-\d{2}-\d{2}$").unwrap();
    println!("Did our date match? {}", re.is_match("2014-01-01"));
}
````

接著你可以重新執行，Cargo 將取得新的依賴項及其所有的依賴項。你可以透過傳入 `--verbose` 來查看此過程：
```console
$ cargo --verbose ./hello_world.rs
warning: `package.edition` is unspecified, defaulting to `2021`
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
    Finished dev [unoptimized + debuginfo] target(s) in 0.06s
     Running `/home/epage/.cargo/target/98/07dcd6510bdcec/debug/hello_world`
Did our date match? true
```

## 套件佈局

*（改編自 [cargo 書](https://doc.rust-lang.org/cargo/guide/project-layout.html)）*

當單一檔案不夠用時，你可以另外定義一個 `Cargo.toml` 檔案以及 `src/main.rs` 檔案。執行：
```console
$ cargo new hello_world --bin
```

我們傳入 `--bin` 是因為我們要建立一個二進位程式：若我們要建立函式庫，則傳入 `--lib`。
這也會預設初始化一個新的 `git` 儲存庫。
若你不希望如此，請傳入 `--vcs none`。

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
與 `hello_world.rs` 不同，`Cargo.toml` 中需要更多背景資訊：
```toml
[package]
name = "hello_world"
version = "0.1.0"
edition = "2021"

[dependencies]

```

Cargo 使用檔案放置的慣例，使人能夠輕鬆進入一個新的 Cargo [套件][def-package]：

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

* `Cargo.toml` 和 `Cargo.lock` 存放在套件根目錄（*package root*）。
* 原始碼放在 `src` 目錄中。
* 預設函式庫檔案為 `src/lib.rs`。
* 預設可執行檔為 `src/main.rs`。
    * 其他可執行檔可放在 `src/bin/`。
* 基準測試（benchmark）放在 `benches` 目錄中。
* 範例放在 `examples` 目錄中。
* 整合測試放在 `tests` 目錄中。

若二進位程式、範例、基準測試或整合測試由多個原始碼檔案組成，
請將 `main.rs` 檔案連同額外的[*模組*][def-module]一起放在 `src/bin`、`examples`、`benches` 或 `tests` 目錄的子目錄中。
可執行檔的名稱將是目錄名稱。

你可以在[書籍][book-modules]中了解更多關於 Rust 模組系統的內容。

請參閱[配置 target] 以了解手動配置 target 的更多詳情。
請參閱 [Target 自動探索] 以了解更多關於控制 Cargo 自動推斷 target 名稱的資訊。

[book-modules]: https://doc.rust-lang.org/cargo/guide/../../book/ch07-00-managing-growing-projects-with-packages-crates-and-modules.html
[配置 target]: https://doc.rust-lang.org/cargo/guide/../reference/cargo-targets.html#configuring-a-target
[def-package]:           https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#package          '"package" (glossary entry)'
[Target 自動探索]: https://doc.rust-lang.org/cargo/guide/../reference/cargo-targets.html#target-auto-discovery
[TOML]: https://toml.io/
[crates.io]: https://crates.io/
[SemVer]: https://semver.org
[def-crate]:             https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#crate             '"crate" (glossary entry)'
[def-package]:           https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#package           '"package" (glossary entry)'
[def-package-registry]:  https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#package-registry  '"package-registry" (glossary entry)'
[def-manifest]:          https://doc.rust-lang.org/cargo/guide/../appendix/glossary.html#manifest          '"manifest" (glossary entry)'

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 單一檔案套件

除了現今的多檔案套件（帶有其他 `.rs` 檔案的 `Cargo.toml` 檔案）之外，
我們正在新增單一檔案套件的概念，該套件可能包含內嵌 manifest。
沒有必要的方式來區分單一檔案 `.rs` 套件和任何其他 `.rs` 檔案。

單一檔案套件可以包含內嵌 manifest。
內嵌 manifest 使用 `TOML` 儲存在 Rust 的「frontmatter」中，
即在檔案頂部以 `cargo` 作為 infostring 開頭的 markdown code fence。

推斷/預設的 manifest 欄位：
- `package.name = <slugified 的檔案名稱（不含副檔名）>`
- `package.edition = <current>`，以避免總是需要新增內嵌 manifest，代價是在 Rust 升級時可能導致腳本失效
  - 當未指定 `edition` 時發出警告。由於管道命令以 `--quiet` 執行，這可能不會顯示。
  - 根據回饋，我們可能會新增 `cargo-<edition>` 代理，以放在 `#!` 中作為簡寫
  - 根據回饋，我們可以切換為「edition 在 &lt;未來的&gt; edition 開始為必填」

注意：自 [rust-lang/cargo#123](https://github.com/rust-lang/cargo/pull/12786) 起，
當 `package.version` 缺失時，
它會預設為 `0.0.0`，且 `package.publish` 預設為 `false`。

不允許的 manifest 欄位：
- `[workspace]`、`[lib]`、`[[bin]]`、`[[example]]`、`[[test]]`、`[[bench]]`
- `package.workspace`、`package.build`、`package.links`、`package.publish`、`package.autobins`、`package.autoexamples`、`package.autotests`、`package.autobenches`

單一檔案套件預設維護一個非本機的 target 目錄。
這是由實作定義的。
目前為 `$CARGO_HOME/target/<路徑的雜湊值>`。

單一檔案套件被 cargo 命令接受作為 `--manifest-path`：
- 若檔案以 `.rs` 結尾，或沒有副檔名且類型為檔案，則視為包含內嵌 manifest
- 這允許執行 `cargo test --manifest-path single.rs`
- `cargo add` 和 `cargo remove` 初期可能不支援編輯內嵌 manifest
- 路徑依賴目前不能引用單一檔案套件（它們本來也沒有 `lib` target）

單一檔案套件不會被接受作為 `path` 或 `git` 依賴項。

單一檔案套件的 lockfile 將放置在 `CARGO_TARGET_DIR`。
未來支援工作區時，這將允許使用者擁有持久的 lockfile。
我們也可能在[未來](#future-possibilities)允許自訂非工作區 lockfile 的位置。

### `cargo <file>.rs`

`cargo` 的設計是用於放在單一檔案套件的 `#!` 中：
```rust
#!/usr/bin/env cargo

fn main() {
    println!("Hello world");
}
```
- 與 `cargo run --manifest-path <file>.rs` 不同，`.cargo/config.toml` 不會從當前目錄載入，而是從 `CARGO_HOME` 載入。
  - 這受到 `cargo install` 的啟發，雖然其邏輯不同：
    - `cargo install --path <path>` 會從 `<path>` 載入配置
    - 所有其他 `cargo install` 將從 `CARGO_HOME` 載入配置
  - 與 `cargo install` 不同，我們預期人們會在不安全的位置執行單一檔案套件，如暫存目錄或下載目錄，不希望載入不夠可信的配置
- 與所有 cargo 命令（包括 `cargo install`）一樣，當前目錄的 `rust-toolchain.toml` 會被遵守（[cargo#7312](https://github.com/rust-lang/cargo/issues/7312)）
- 不傳入 `--release`，因為主要使用情境是探索性程式設計，重點在於建置時間效能和偵錯，而非執行時效能

大多數其他標誌和行為將類似於 `cargo run`。

`cargo foo` 的優先順序將從：
1. 內建命令
2. 使用者別名
3. 第三方命令

變更為：
1. 內建命令 xor manifest
2. 使用者別名
3. 第三方命令

為了允許 xor，我們強制規定：
- 只有當引數包含 `/`、以 `.rs` 副檔名結尾，或是 `Cargo.toml` 時，才假設該引數是 manifest
  - 因此 `./build` 可用於執行名為 `build` 的腳本，而不是 `cargo build` 命令
- 任何內建命令都不得看起來像可接受的 manifest

當 `cargo <file>.rs` 的 stdout 或 stderr 不是輸出到終端機時，cargo 將假設 `--quiet`。
未來可能對互動模式的輸出進行進一步改善。

## 缺點
[drawbacks]: #drawbacks

manifest 的隱式內容對使用者來說將不清楚。
我們可以在文件中盡力彌補，但結果不會理想。
使用者可以使用 `cargo metadata --manifest-path <file>.rs`
或 `cargo read-manifest --manifest-path <file>.rs` 來解決這個問題。

與所有 cargo 套件一樣，`target/` 目錄會無限增長。
由於這些目錄不在顯眼位置，且腳本很可能是短暫的，
在沒有執行 `cargo clean --manifest-path foo.rs` 的情況下就被刪除，這個問題更加嚴重。
一些先前技術包含快取垃圾回收機制，但那也是為了清理儲存在其他位置的暫存檔案
（我們的暫存檔案在 `target/` 目錄內，應該更少見）。
cargo 的垃圾回收機制正在 [rust-lang/cargo#12633](https://github.com/rust-lang/cargo/issues/12633) 中追蹤。

由於 lockfile 「藏」在 `target/` 中，
使用者可能不會意識到他們正在使用舊的依賴項。

由於 `target/` 包含腳本的路徑雜湊值，移動腳本將丟棄建置快取。
[cargo#5931](https://github.com/rust-lang/cargo/issues/5931) 可以幫助減少這種情況。

語法不為 `build.rs`、proc-macro、嵌入額外套件或其他後續要新增的功能保留，
前提假設是若需要這些功能，使用者應該使用多檔案套件。
如動機所述，這不需要完美涵蓋 `Cargo.toml` 所能處理的每一個使用情境。

`cargo foo` 的優先順序方案有其限制：
- 若你的腳本與內建子命令同名，則必須加上 `./` 前綴
- 若你瀏覽一個隨機的儲存庫並嘗試執行你的別名或第三方命令，可能會意外執行本機腳本
- 同樣地，新的 cargo 命令可能會遮蔽使用者腳本
- 若 `PATH` 未設定或設為空字串，則執行 `build` 將執行 `cargo build` 並執行內建的 `build` 命令，而非你的腳本
  - 腳本名稱與 cargo 子命令相同，且在 PATH 中或以奇怪方式呼叫的可能性似乎不大
- 對 `execve`（及類似函式）的呼叫不依賴 `PATH` 解析，因此以 `build` 呼叫將執行 `cargo build` 並執行內建的 `build` 命令，而非你的腳本

這增加了 cargo 團隊的維護和支援負擔，而該團隊的可用人力已相當有限。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

評估決策的初始準則：
- 單一檔案套件應有一流的體驗
  - 提供更高品質的體驗（不感覺像是一個 hack 或附加功能）
  - 可遷移的知識，無論是經驗、Stack Overflow 的解答等
  - 在單一檔案和多檔案套件之間更容易進行無輔助的遷移
  - 工作流程的差異越大，cargo 團隊的維護和支援成本就越高
  - 示例含義：
    - 工作流程（如執行測試）應與多檔案套件相同，而非分叉
    - Manifest 格式應相同，而非使用特殊的架構或資料格式
- 啟動新單一檔案套件的摩擦應最小化
  - 易於記憶、語法精簡，使人們更可能在一次性、實驗或原型開發使用情境中不借助工具就直接使用
  - 示例含義：
    - 內嵌 manifest 是可選的，這也意味著我們無法要求使用者指定 `edition`
    - 另見一流體驗的含義
    - 單一檔案套件的工作區不應被自動探索，因為這會導致失敗，除非工作區也擁有該單一檔案套件，而這會破壞隨處建立檔案來試驗想法的工作流程
- Cargo/rustc 的診斷和訊息（包括 `cargo metadata`）應以單一檔案套件的角度呈現，而非任何暫存檔案
  - 更易於理解訊息
  - 提供更高品質的體驗（不感覺像是 hack 或附加功能）
  - 示例含義：
    - 我們最可能需要 rustc 直接理解單一檔案套件，這樣 cargo 就不必將 `.rs` 內容分割到傳遞給 cargo 的暫存檔案中，這會導致錯誤指向錯誤的檔案
    - 我們最可能需要修改 `toml_edit` 回傳的錯誤，以便根據原始原始碼呈現 manifest 錯誤，這需要準確的 span 資訊

### 雜項

- 已拒絕：為 `cargo foo.rs` 執行預設 `RUST_BACKTRACE=1`
  - 啟用回溯（backtrace）提供了更多問題背景，就像 Python 腳本一樣，有助於實驗
  - 這以使腳本體驗變差為代價
  - 決定反對，以最小化特殊情況處理
  - 另見 [t-cargo zulip 討論串](https://rust-lang.zulipchat.com/#narrow/stream/246057-t-cargo/topic/Smarter.20.60RUST_BACKTRACE.60.20behavior.3F)
- 套件名稱根據更嚴格的 `cargo new` 驗證規則進行 slugify，使其在各平台間保持一致，因為某些名稱在某些平台上無效
  - 參見 [rust-lang/cargo#12255](https://github.com/rust-lang/cargo/pull/12255)

### 命令列 / 互動式求值

[`cargo-script`](https://crates.io/crates/cargo-script) 系列工具有一個單一命令用於：
- 執行帶有內嵌 manifest 的 `.rs` 檔案
- 求值命令列引數（`--expr`、`--loop`）

這種行為（不含內嵌 manifest）反映了你可能期望的腳本環境，減去 REPL。我們可以在設計時考慮 REPL 的未來可能性。

然而：
- `.rs` 檔案和 REPL / CLI 引數的需求不同，例如它們從何處獲取依賴項定義
- REPL 是一個更大的問題，需要引入大量與 `.rs` 檔案無關的互動行為
- Rust 的 REPL 是一個更模糊的未來可能性，使得為其預先設計顯得過早

因此，本 RFC 建議將新命令的範圍限制為單一檔案 Rust 套件的 `cargo run`。

### 命名
[naming]: #naming

考量事項：
- 名稱應與 `cargo` 有所關聯，以傳達此關係
- 在 `#!` 行中執行的命令不應需要引數（例如不應是 `#!/usr/bin/env cargo <something>`），因為這會失敗。`env` 將其餘部分（包括空格）視為 bin 名稱。你需要使用 `env -S`，但這在所有 `env` 實作中並不通用（例如 busybox）。
- 要麼使用不像 cargo 插件的名稱（例如不要是 `cargo-<something>`）以避免混淆，要麼使其正常運作（預設情況下，`cargo something` 會轉換為 `cargo-something something`，這在 `something` 是腳本還是子命令方面會產生歧義）

候選名稱：
- `rust`：
  - 非常適合 Rust 腳本
  - 不能清楚表明涉及 cargo
- `cargo-script`：
  - 超出範圍
  - 偏好動詞
- `cargo-shell`：
  - 超出範圍
  - 偏好動詞
- `cargo-run`：
  - 這將是 `cargo run --manifest-path <script>.rs` 的簡寫
  - `cargo-run` 和 `cargo run` 之間的 CLI 略有不同可能令人混淆
  - 可以為 `cargo run` 新增位置引數，但 cargo 命令通常避免這樣做
- `cargo-eval`：
  - 目前選定的提案
  - 可能傳達 REPL 行為
  - 我們如何描述這與 `cargo-run` 的區別？
- `cargo-exec`：
  - 我們如何描述這與 `cargo-run` 的區別？
- `cargo`：
  - 仿照 Haskell 的 `cabal` 或 D 的 `dub`
  - 若嘗試以 `cargo <script>` 執行（不帶路徑分隔符號如 `./` 前綴），可能與子命令產生混淆
    - 使用 `#!` 時，至少必須傳入本機路徑（例如 `./` 前綴）或包含前綴的匹配 `PATH` 元素
  - 可能影響無效子命令錯誤訊息的品質，除非我們做出假設
  - 限制使用者存取更複雜的編譯器設定，除非切換到 `cargo run`，後者可能有不同的預設值（例如設定 `RUST_BACKTRACE=1`）
  - 強制所有命令平等對待這些檔案（例如 `--<edition>` 解決方案需要在所有地方都支援）
  - 避免了將 `cargo-script` 類命令過載以處理單一檔案套件所有特殊情況的風險，無論是執行、展開為多檔案套件等

### 第一方與第三方

如前所述，成為第一方的一個原因是標準化此慣例，從而也允許更大的互通性。

預設實作確保人們會使用它。例如，`clap` 收到了一個使用 `cargo-play` 腳本的重現案例，
但因為安裝另一個不知名的工具不值得，而且不清楚它是否與 `rust-script` 互通，所以這個案例未被使用。

這也改善了整體體驗，因為你不需要第三方命令來複製對每個潛在功能的支援，包括：
- `cargo test` 和其他內建 cargo 命令
- `cargo expand` 和其他第三方 cargo 命令
- `rust-analyzer` 和其他編輯器/IDE 整合

雖然其他第三方 cargo 命令可能不會立即採用單一檔案套件，但對它們的第一方支援將有助於鼓勵其採用。

這仍然為第三方實作留有空間，無論是差異化自身還是進行實驗，例如：
- 用於降低開銷的替代快取機制
- 支援隱式 `main`，如 doc-comment 範例
- 隱式 `main` 的模板支援，用於自訂 `use`、`extern`、`#[feature]` 等
- 簡短的依賴項語法（例如 `//# serde_json = "*"`）
- 優先考慮其他工作流程，如執行時效能

### Windows 上的檔案關聯

我們可以新增一個非預設的關聯來執行檔案。
我們不希望它是預設的，以避免意外的傷害，以及考慮到有人可能想要編輯這些檔案的可能性。

### 檔案副檔名

這些檔案應使用 `.rs` 還是自訂副檔名？

使用唯一檔案類型的理由：
- 語意與普通的 `.rs` 檔案不同
  - 不過普通的 `.rs` 檔案已有上下文相依的語意（`build.rs`、`main.rs`、`random.rs`），所以這似乎不太離譜
- Windows 上不同的檔案關聯
- 工具對新語意的更好偵測（特別是 `rust-analyzer`）

自訂副檔名的缺點：
- 在採用推廣時，不同工具（rust-analyzer、語法高亮、非 LSP 編輯器操作）的支援有限

目前，面對緩慢推廣的缺點，我們認為沒有足夠理由使用自訂副檔名。

對於 Windows，不同的副檔名並不能帶來太多好處。
我們可以在點擊檔案時關聯「執行」動作，但人們最可能想要的動作是編輯而非執行，而且可能會擔心意外執行程式碼。
更有趣的是命令列，但我們不知道 `cmd` 有公認的 `#!` 等效物。
通常，使用者只是引用直譯器（`python x.py`）或新增一個 `x.bat` 包裝程式。

雖然 `rust-analyzer` 需要能夠區分普通 `.rs` 檔案和單一檔案套件，以查找相關 manifest 來執行操作，但我們建議透過檢查 `#!` 行來實作（例如[Perl 如何在 `#!` 中偵測 perl](https://stackoverflow.com/questions/38059830/how-does-perl-avoid-shebang-loops)）。雖然這為 Windows 開發者增加了一些樣板程式碼，但有助於鼓勵跨平台開發。

若我們採用唯一副檔名，一些選項包括：
- `.crs`（`cargo-script` 使用）
- `.ers`（`rust-script` 使用）
  - 與 cargo 沒有關聯
- `.rss`
  - 與 cargo 沒有關聯
  - 與 [RSS](https://en.wikipedia.org/wiki/RSS) 混淆
- `.rsscript`
  - 與 cargo 沒有關聯
  - 不好用
- `.rspkg`
  - 與 cargo 沒有關聯，但傳達了它是單一檔案套件

### 內嵌 Manifest 格式

內嵌 manifest 的考量包括：
- 對新使用者看到它時的直觀性
- 對較新使用者記住並輸入它的容易程度
- 對 `cargo add` 等工具的機器可編輯性
- 根據前述設計準則，必須是有效的 Rust 程式碼
- Lockfile 可能也需要重用我們將元資料附加到檔案的方式

請參閱 [RFC 3503](https://github.com/rust-lang/rfcs/pull/3503) 以了解語法討論。

選擇 `cargo` infostring 的原因：
- 另一個選項是 `Cargo.toml`，但 infostring 語言欄位通常是識別符而非檔案名稱
- 另一個選項是將 cargo 的 payload 指定為屬性，如 `cargo,file=Cargo.toml`，但語言通常應傳達格式/架構，而非屬性
  - 這也增加了大量教學、撰寫和出錯的冗長程度
- 若我們在未來新增其他 frontmatter 區塊（如 lockfile），manifest 區塊至少是必需的，而其他區塊可能只在 manifest 區塊存在的 1% 的情況下使用，因此我們不應因更進階的長尾情況而損害簡單的常見情況

### `edition`

[`edition` 欄位控制使用哪個 cargo 和 Rust 語言的變體來解釋所有內容。](https://doc.rust-lang.org/edition-guide/introduction.html)

對此的政策需要在以下因素間取得平衡：
- 符合可重現 Rust 體驗的期望
- 使用者通常希望獲得最新體驗
- 樣板程式碼與實驗和原型開發背道而馳，特別是在「無依賴項」的情況下
  - `cargo new --script`（標誌待定）可以幫助減少樣板程式碼的撰寫
- 若我們從 `stdin` 讀取（未來可能性），可能沒有對應的檔案

**解決方案：預設為最新版**

預設使用當前 `cargo` 版本的 `edition`，假設單一檔案套件本質上是短暫的，使用者會想要當前的 `edition`。
但是，當未指定 `edition` 時，我們將發出警告，引導人們走向可重現的程式碼。

這保持了以下情況的低樣板程式碼：
- 錯誤重現（理想情況下這些是短暫的，通常可以從時間框架中判斷）
- 一次性腳本

警告將有助於長期腳本和「無警告」的教育材料保持可重現性。

長期來看，工作區支援（未來可能性）也將有助於推動人們設定 edition，尤其是若我們進行隱式繼承。

```rust
#!/usr/bin/env cargo

fn main() {
}
```

注意：這是 edition 邊界上的可逆決策

> 決策傾向：已選定，因為它提供了低開銷，同時支援我們在 edition 方面的工作。若我們發現這不如預期有效，這將允許我們在未來切換為要求 edition。

另見 [t-cargo zulip 討論串](https://rust-lang.zulipchat.com/#narrow/stream/246057-t-cargo/topic/cargo.20script.20and.20edition)

**替代方案 1：沒有預設值但報錯**

內嵌 manifest 中缺少 `edition` 為無效，缺少時報錯。

最小的單一套件檔案將最終變成：
````rust
#!/usr/bin/env cargo
---
[package]
edition = "2018"
---

fn main() {
}
````
這大大增加了啟動單一檔案套件所需的樣板程式碼。

這也與我們處理大多數 manifest 變更的方式背道而馳，我們通常要求更少的資訊，而非更多。

注意：這是 edition 邊界上的可逆決策

> 決策傾向：目前拒絕，因為一次性腳本需要額外的樣板程式碼，且不符合我們處理 manifest 與 `Cargo.toml` 不同的模式。若我們發現「預設為最新版」不如預期有效，我們可能會在未來切換到這個方案。

**替代方案 2：`cargo-<edition>` 變體**

```rust
#!/usr/bin/env cargo-2018

fn main() {
}
```
若同時使用 `cargo-<edition>` 和 `package.edition`，單一檔案套件將失敗。
當兩者都未指定時，仍需要做出決策。

在類 Unix 系統上，這些可以是指向 `cargo` 的符號連結，cargo 可以解析 `argv[0]` 來提取 `edition`。

然而，在 Windows 上，最好的做法是一個重定向到 `cargo` 的代理程式。

在接下來的 40 年裡，我們將有數十個 edition，這將使目錄臃腫，無論是檔案數量（可能拖慢速度）還是 Windows 上的檔案大小。

這也可能使 `cargo` 的 shell 補全比今天帶有第三方插件的情況更嘈雜。

> 決策傾向：延後，根據回饋重新評估

**替代方案 3：`cargo --edition <YEAR>`**

使用者可以：
```rust
#!/usr/bin/env -S cargo --edition 2018

fn main() {
}
```

> 決策傾向：已拒絕，因為 `-S` 標誌在不同的 `/usr/bin/env` 實作中不具可移植性

**替代方案 4：固定預設值**

多檔案套件預設 edition 為 `2015`，實際上要求每個專案都覆蓋它以獲得現代 Rust 體驗。
我們可以將其設定為功能穩定化時的 edition（2021？），但那只是在拖延問題。
人們很可能通過執行 `cargo new` 來獲取這個，否則可能輕易忘記。
````rust
---
[package]
edition = "2018"
---

fn main() {
}
````

注意：這是一扇單向門，我們無法根據新資訊在未來改變決策。

> 決策傾向：已拒絕，因為這實際上總是要求設定 edition

**替代方案 5：自動插入最新版**

當未指定 edition 時，我們編輯原始碼以包含最新的 edition。

```rust
#!/usr/bin/env cargo

fn main() {
}
```
自動轉換為：
````rust
#!/usr/bin/env cargo
---
[package]
edition = "2018"
---

fn main() {
}
````

這在 `stdin` 情況下無法運作（未來可能性）。

> 決策傾向：已拒絕，因為隱式修改使用者程式碼，特別是在編輯過程中，體驗很差。

## 先前技術
[prior-art]: #prior-art

Rust，同一領域：
- [`cargo-script`](https://github.com/DanielKeep/cargo-script)
  - 單一檔案（`.crs` 副檔名）Rust 程式碼
    - `cargo` doc comment 程式碼圍欄或依賴項指令中的部分 manifest
    - `run-cargo-script` 用於 shebang 和在 Windows 上設定檔案關聯
  - 效能：共享 `CARGO_TARGET_DIR`，重用依賴項建置
  - `--expr <expr>` 用於作為引數的運算式（包裝在區塊中並以 `{:?}` 列印區塊值）
     - 由於指令不那麼容易運作，使用 `--dep` 標誌
  - `--loop <expr>` 用於在每行執行的閉包
  - `--test` 等標誌，彌補 cargo 不理解這些檔案的不足
  - `--force` 強制重建，`--clear-cache` 清除快取
  - 通過一些環境變數與腳本通訊
- [`cargo-scripter`](https://crates.io/crates/cargo-scripter)
  - 見上，多了 8 個提交
- [`cargo-eval`](https://crates.io/crates/cargo-eval)
  - 見上，多了幾個提交
- [`rust-script`](https://crates.io/crates/rust-script)
  - 見上
  - 將副檔名改為 `.ers` / `.rs`
  - 在主要使用情境下無子命令的單一二進位檔案，便於執行
  - 支援隱式 main，包括 `async main`（與 rustdoc 不同的實作）
  - `--toolchain-version` 標誌
- [`cargo-play`](https://crates.io/crates/cargo-play)
  - 允許多檔案腳本，第一個指定的是 `main`
  - 依賴項語法 `//# serde_json = "*"`
  - 否則，似乎具有 `cargo-script` 功能的子集
- [`cargo-wop`](https://crates.io/crates/cargo-wop)
  - `cargo wop` 對單一檔案 Rust 腳本的關係，就像 `cargo` 對多檔案 Rust 專案的關係

Rust，相關領域：
- [Playground](https://play.rust-lang.org/)
  - 包含前 100 個 crate
- [Rust Explorer](https://users.rust-lang.org/t/rust-playground-with-the-top-10k-crates/75746)
  - 使用一種注釋語法來指定依賴項
- [`runner`](https://github.com/stevedonovan/runner/)
  - 全域 `Cargo.toml`，通過 `runner --add <dep>` 新增依賴項，以及各種命令/引數與共享 crate 互動
  - 全域可編輯的前置程式碼/模板
  - `-e <expr>` 支援
  - `-i <expr>` 支援，用於消耗和列印迭代器值
  - `-n <expr>` 每行執行一次
- [`evcxr`](https://github.com/google/evcxr)
  - 包含 REPL 和 Jupyter kernel 的傘形專案
  - 需要選擇不在 panic 時結束
  - 以 `:` 開頭的運算式是 REPL 命令
  - 使用引用時有限制
- [`irust`](https://github.com/sigmaSd/IRust)
  - Rust REPL
  - 以 `:` 開頭的運算式是 REPL 命令
  - 全域使用者可編輯的前置 crate
- [papyrust](https://crates.io/crates/papyrust)
  - 非單一檔案；只是為 cargo 套件提供快速快取

D：
- [rdmd](https://dlang.org/rdmd.html)
  - 更像 `rustc`，不支援套件管理器依賴項？
  - `--eval=<code>` 標誌
  - `--loop=<code>` 標誌
  - `--force` 強制重建
  - `--main` 用於新增空的 `main`，例如執行包含測試的檔案
- [dub](https://dub.pm/advanced_usage)
  - `dub hello.d` 是 `dub run --single hello.d` 的簡寫
  - 在檔案頂部帶有 `dub.sdl:` 標頭的普通巢狀區塊注釋（非 doc-comment）

Java：
- [JEP 330: Launch Single-File Source-Code Programs](https://openjdk.org/jeps/330)
- [jbang](https://www.jbang.dev/)
  - 帶模板的 `jbang init`
  - `jbang edit` 支援，設置推薦的編輯器與環境
  - 不鼓勵使用 `#!`，而是鼓勵使用看起來像 shell 程式碼的 `///usr/bin/env jbang "$0" "$@" ; exit $?`
  - 依賴項和編譯器標誌通過注釋指令控制，包括：
    - `//DEPS info.picocli:picocli:4.5.0`（gradle 風格的定位符）
      - 可以將一個依賴項宣告為其他依賴項版本的來源（bom-pom）
    - `//COMPILE_OPTIONS <flags>`
    - `//NATIVE_OPTIONS <flags>`
    - `//RUNTIME_OPTIONS <flags>`
  - 可以從 markdown 中執行程式碼區塊
  - `--code` 標誌，用於在命令列執行程式碼
  - 接受來自 `stdin` 的腳本

Kotlin：
- [kscript](https://github.com/holgerbrandl/kscript)（子集現已在 Kotlin 中支援）
  - 使用類似注解/屬性的語法

.NET：
- [dotnet-script](https://github.com/dotnet-script/dotnet-script)
  - [`#` REPL 指令](https://github.com/dotnet-script/dotnet-script#repl-commands)可以出現在 `#!` 之後的行

Haskell：
- [`runghc` / `runhaskell`](https://downloads.haskell.org/ghc/latest/docs/users_guide/runghc.html)
  - 使用者在傳入時可以使用檔案名稱（即省略副檔名）
- [cabal 的單一檔案 Haskell 腳本](https://cabal.readthedocs.io/en/stable/getting-started.html#run-a-single-file-haskell-script)
  - 命令就是 `cabal`，若檔案名稱與子命令相同，可能會出現奇怪的情況
  - Manifest 放在以 `cabal:` 開頭的多行注釋中
  - 無論使用哪種呼叫方式，腳本都以 `--quiet` 執行
  - 記錄在「入門」中，然後進一步記錄在 `cabal run` 下
- [`stack script`](https://www.wespiser.com/posts/2020-02-02-Command-Line-Haskell.html)
  - `stack` 作為用於 `#!` 的快捷方式
  - 委派 resolver 資訊，但可以在命令列上擴充
  - 命令列標誌可在以 `stack script` 開頭的多行注釋中指定

Bash：
- `bash` 用於互動式輸入程式碼
- `bash file` 將執行 `file` 中的程式碼，若本機不可用則在 `PATH` 中搜尋
- 帶有 `#!/usr/bin/env bash` 的 `./file` 用於製作獨立可執行檔
- `bash -c <expr>` 用於立即試驗一個想法
- 通過 rc 檔案進行常見配置，`--rcfile <path>`

Python：
- `python` 用於互動式輸入程式碼
- `python -i ...` 使其他執行方式變為互動式
- `python <file>` 執行該檔案
- 帶有 `#!/usr/bin/env python` 的 `./file` 用於製作獨立可執行檔
- `python -c <expr>` 用於立即試驗一個想法
- 可以執行專案中的任何檔案（它們可以有自己的「main」），以進行白盒探索性程式設計，而非僅限於黑盒

Go：
- [`gorun`](https://github.com/erning/gorun/) 嘗試將這種體驗帶到編譯型語言 Go 中
  - `gorun <file>` 用於建置並執行檔案
  - 隱式的建置快取垃圾回收
  - 專案元資料在普通程式碼注釋的 HEREDOC 中指定

Perl：
- [重新解釋 `#!`](https://stackoverflow.com/questions/38059830/how-does-perl-avoid-shebang-loops)

Ruby：
- [`bundler/inline`](https://bundler.io/guides/bundler_in_a_single_file_ruby_script.html)
  - 使用程式碼區塊來定義依賴項，使其可供使用

跨語言：
- [`scriptisto`](https://github.com/igor-petruk/scriptisto)
  - 支援任何編譯型語言
  - 注釋指令提供建置命令
- [nix-script](https://github.com/BrianHicks/nix-script)
  - Nix 版本的 scriptisto，讓你使用任何 Nix 依賴項

另見[下載依賴項的單一檔案腳本](https://dbohdan.com/scripts-with-dependencies)

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 考慮在決定優先順序時納入 [AT_EXECFN](https://www.man7.org/linux/man-pages/man3/getauxval.3.html)

## 未來可能性
[future-possibilities]: #future-possibilities

注意：我們假設以下內容**不在**本設計的未來可能性範圍之內：
- 嵌入建置腳本
- 嵌入 `.cargo/config.toml` 檔案
- 嵌入 `rust-toolchain.toml` 檔案
- 嵌入其他原始碼檔案或額外套件

### Playground 支援

[playground](play.rust-lang.org/) 可以獲得對內嵌 manifest 的支援，
讓使用者能夠存取更多套件、特定套件版本和特定功能集。

### 處理洩漏的 `target/`

由於 `target/` 不在顯眼位置，很容易「洩漏」它們，佔用磁碟空間。
使用者需要知道在刪除 `foo.rs` 前執行 `cargo clean --manifest-path foo.rs`，
或乾脆執行 `rm -rf ~/.cargo/target` 清除所有內容
（因為特定的 target 目錄不會一目了然）。

未來我們可以[追蹤內嵌 manifest 並對其 `target/` 進行垃圾回收](https://github.com/rust-lang/cargo/issues/12633)。

### `cargo new` 支援

`cargo new <flag> foo.rs` 可以產生包含內嵌 manifest 的原始碼檔案。

問題：
- 我們是否應該用 `.rs` 副檔名隱式地執行此操作？
- 若我們有一個標誌，應該如何命名？

### `--manifest-path` 的較短標誌

Cargo 使用者習慣從當前工作目錄推斷 `--manifest-path` 引數，但這對內嵌 manifest 不適用。

若我們有此引數的別名，無論是短詞還是「短標誌」，都會很有幫助。

選項包括：
- `--script` 搭配 `-s` 或 `-S` 作為短標誌，但含義是否足夠清晰？多檔案套件使用它時呢？
- `p` 已被 `--package` 使用
- `-m`、`-M` 和 `-P` 可用，但含義是否足夠清晰？

### 更清晰的輸出

`cargo foo.rs` 只是 `cargo run --manifest-path foo.rs` 的包裝器，cargo 可能會相當嘈雜。
此功能的非官方原型改為執行 `cargo run --quiet --manifest-path foo.rs`，
但這令人困惑，因為當執行時間很長時，不清楚是由於編譯緩慢還是程式本身。

未來，我們可以嘗試找到更好地控制 cargo 輸出的方法，
使至少 `cargo foo.rs` 更不嘈雜但看起來有反應。

參見 [t-cargo zulip 討論串](https://rust-lang.zulipchat.com/#narrow/stream/246057-t-cargo/topic/Re-thinking.20cargo's.20output)
和 [rust-lang/cargo#8889](https://github.com/rust-lang/cargo/issues/8889)。

注意：當重定向/管道輸出時會推斷 `--quiet`（[rust-lang/cargo#12305](https://github.com/rust-lang/cargo/pull/12305)）

### 執行 `<stdin>`

我們可以擴充此功能，允許從 stdin 接受單一檔案套件，
要麼顯式地使用 `-`，要麼在 `<stdin>` 不是互動式時隱式地接受。

### 隱式 `main` 支援

與 doc-comment 範例一樣，我們可以支援隱式 `main`。

理想情況下，這將在語言層面得到支援：
- 確保 playground、`rustdoc` 和 `cargo` 之間的統一體驗
- `cargo` 可以直接執行檔案，而不需要寫入中間檔案
  - 這在有頂層語句如 `extern`（較為歷史性）或 bin 層級屬性時會變得脆弱

行為可以通過 edition 來控制

### `[lib]` 支援

為了允許工作區中的低開銷套件，我們也可以允許定義 `[lib]`。

單一檔案套件只能是 `[bin]` 或 `[lib]`，不能兩者兼具。

我們將支援依賴這些套件、發布它們等。

我們可以在未來通過以下方式新增支援：
- 使用 `syn` 檢查是否存在頂層 `main` 函式（這與隱式 `main` 互斥）
- 檢查 manifest 是否有空的 `[lib]` 表

### 工作區支援

允許腳本成為工作區的成員。

假設這將是選擇加入的，而非隱式的，這樣你可以輕鬆地在任何地方放置這些腳本，
而不會因為工作區根目錄和腳本在工作區成員資格上不一致而失敗。
為此，我們將擴充 `package.workspace` 為也可以是 `bool`，以控制是否禁止工作區查找或是否自動偵測工作區：
- 對於 `Cargo.toml`，`package.workspace = true` 是預設值
- 對於單一檔案套件，`package.workspace = false` 是預設值

當指定工作區時：
- 使用其 target 目錄
- 使用其 lock file
- 被視為任何其他工作區成員，用於 `cargo <cmd> --workspace`
- 檢查存在哪些 `workspace.package` 欄位，並自動將它們應用於預設 manifest 欄位上
- 明確要求繼承 `workspace.dependencies`
  - 我本想自動繼承它們，但 `cargo rm` 的垃圾回收會移除它們，因為無法知道它們正在被使用
- 應用所有 `profile` 和 `patch` 設定

這可以作為 [`cargo xtask`](https://github.com/matklad/cargo-xtask) 的替代方案，
讓腳本共享 lockfile 和 `target/` 目錄。

### 腳本相對配置

由於 `.cargo/config.toml` 從 `CARGO_HOME` 載入，無法確保我們載入儲存庫中腳本的配置（例如 xtask）。
當支援工作區時，這可能成為更普遍的問題。

選項：
- 一種選擇加入的方式，表示假設父目錄是安全目錄（另見 [RFC #3279](https://github.com/rust-lang/rfcs/pull/3279)）
- 以工作區成員資格為鍵（因為這樣不太可能是暫存檔案）
  - 這有先有雞還是先有蛋的問題，因為我們需要在載入 manifest 之前載入配置

### 在 shebang 中存取 `--release`

雖然此功能的主要目標是對效能不敏感的一次性使用，
但使用者可能希望有執行密集操作的長期腳本。

這通常被視為腳本作者的決策，而非使用者的決策，因為他們最可能了解腳本的效能特性。

短期內，使用者可以配置 `[profile.dev]` 以匹配 `[profile.release]`，
參見 [Cargo 的 Profiles 章節](https://doc.rust-lang.org/cargo/reference/profiles.html#default-profiles)。

解決此問題的潛在選項包括：
- 新增 `cargo --release <script>` 或 `cargo --profile=<name> <script>`
  - 這只適用於支援 `env -S` 的系統，這對於這個更專業的情況可能沒問題
  - 這對其他自訂的擴展性不太好
- 在 manifest 格式中新增某種「預設 profile」
  - 另見 [zulip: cargo build default profile](https://rust-lang.zulipchat.com/#narrow/stream/246057-t-cargo/topic/cargo.20build.20default.20profile)
- 允許內建 profile 從其他內建 profile 繼承（這樣 `dev` 就可以從 `release` 繼承）

### 擴展規模

我們為將單一檔案套件轉換為多檔案套件提供了一個工作流程，
在 `cargo-new` / `cargo-init` 上。這將有助於在程式超出單一檔案範圍時順利過渡。

### REPL

參見 [REPL 探索](https://github.com/epage/cargo-script-mvs/discussions/102)

在 CLI 方面，我們可以將其命名為 `cargo shell`，讓你進入當前套件的互動式 shell，
載入現有依賴項（包括開發依賴項）。這樣就自然地適合同時有一個 `--eval <expr>` 標誌。

理想情況下，這個 REPL 也將允許相當於 `python -i <file>` 的操作，
不是執行現有程式碼，而是使特定檔案的 API 項目可供使用，
以便對較大專案中的私有程式碼進行互動式白盒測試。

### 讓在腳本上執行 cargo 命令更容易

執行：
```console
$ cargo update --manifest-path foo.rs
```
對於一個通常旨在低開銷的功能來說，這說起來容易做起來難，因為人們習慣只執行 `cargo update`。

探索減少此開銷的方法會很好，例如：
- `--manifest-path` 的短標誌

我們可以允許腳本作為位置引數，但大多數命令已經接受位置引數，且將其與腳本區分開來可能會變得混亂。

### 讓指定套件欄位更容易

指定：
```toml
package.edition = "2021"
```
對於低開銷的語法來說有點多。我們有沒有辦法做得更好？

我們可以允許 `package` 欄位在頂層，但：
- 這可能使工作區根套件偵測變得更混亂
- 這限制了我們在表/欄位選擇上的空間

### 內嵌或相鄰的 Lockfile

[Lockfile](https://doc.rust-lang.org/cargo/guide/cargo-toml-vs-cargo-lock.html)
記錄每個可能的依賴項所使用的確切版本，以確保可重現性。
特別是，這可以防止升級到損壞的版本，並允許繼續使用已撤銷的版本。

對於多檔案套件，`cargo` 將 `Cargo.lock` 檔案寫入套件目錄。
由於單一檔案套件沒有套件目錄，我們需要決定如何處理鎖定依賴項。

考量事項：
- 單一檔案專案的共享應該容易
  - 在「複製貼上」情境中，如問題中的重現案例，lockfile 對重現有多重要？
- 對於 lockfile 而言，跨系統的可重現 Rust 體驗是一種期望
- 額外檔案可能會讓使用者感到煩惱（此外也使分享更難）
- 我們需要決定在 lockfile 和 `stdin` 情況下（另一個未來可能性）如何處理，而不與並行執行衝突
- `cargo` 已使 `Cargo.lock` 的持久化對多檔案套件來說是可選的，在某些情況下鼓勵不持久化
- 較新的使用者應該能夠輕鬆地讀寫單一檔案套件
- 一個未來的可能性是允許單一檔案套件屬於工作區，屆時他們將使用工作區的 `Cargo.lock` 檔案。這限制了討論的範圍，並為這裡決定的內容提供了替代方案
- 唯讀的單一檔案套件（例如在沒有 root 權限的情況下執行 `/usr/bin/package.rs`）

> 決策傾向：延後。我們認為這可以稍後處理，要麼透過檢查 manifest 欄位（如 `workspace.lock`），要麼透過檢查 lock 內容是否存在（無論儲存在哪裡）。主要限制是，若我們想要將 lock 內容嵌入 `.rs` 檔案，我們需要為其留有語法空間。

**位置 1：在 `CARGO_TARGET_DIR` 中**

路徑將包含 manifest 的雜湊值以避免衝突。

- 暫存位置，透過 `cargo clean --manifest-path foo.rs` 會丟失
- 難以找到以在問題中共享（若需要）

**位置 2：在 `$CARGO_HOME` 中**

路徑將包含 manifest 的雜湊值以避免衝突。

- 暫存位置，但不會透過 `cargo clean --manifest-path foo.rs` 丟失
- 沒有垃圾回收來幫助處理暫存原始碼檔案，特別是 `stdin`

**位置 3：作為 `<file-stem>.lock`**

在 `<file-stem>.rs` 旁邊，放置一個 `<file-stem>.lock` 檔案。我們可以加入 `_` 或 `.` 前綴以區別於目錄中的常規檔案。

- 使用者可以發現此檔案位置
- 使用者可以根據自己的選擇持久化此檔案
- 使用者可能不欣賞暫存情況下的檔案「殘留物」
- 分享時這是一個需要複製的單獨檔案，雖然不清楚這需要多常見
- 當位置是唯讀時需要政策
  - 回退到使用者可寫位置
  - 始終重新計算 lockfile
  - 報錯

**位置 4：嵌入在原始碼中**

以我們對 manifest 相同的方式嵌入在單一檔案套件中。解析時將插入/編輯 lockfile 條目。編輯檔案應該沒問題，就重建而言，因為這只會在回應編輯時發生。

- 使用者可以發現位置
- 使用者若持久化原始碼，則被強制持久化 lock 內容
- 這對新使用者閱讀可能令人畏懼
- 這在複製貼上和瀏覽錯誤報告時更為尷尬，因為僅 `serde_json` 的 lockfile 就有 89 行長
- 這使解決衝突更難（使用者無法僅簽出舊檔案並重新解析）
- 當位置是唯讀時需要政策
  - 回退到使用者可寫位置
  - 始終重新計算 lockfile
  - 報錯

**配置 1：硬編碼**

除非因唯讀位置而作為回退，否則使用者無法控制 lockfile 位置。

**配置 2：命令列標誌**

`cargo generate-lockfile --manifest-path <file>.rs` 將被特殊處理以將 lockfile 寫入持久位置，否則我們回退到無可見 lockfile 的解決方案。

- 在 `#!` 中傳遞標誌無法跨平台運作

**配置 3：新的 manifest 欄位**

我們可以新增一個 `workspace.lock` 欄位來控制一些 lockfile 位置行為，
具體取決於我們對哪些政策感到適切。這意味著我們將允許對 `[workspace]` 表的有限訪問（目前整個表都被禁止）。

- 需要可能僅針對此功能的 manifest 設計工作

**配置 4：存在檢查**

`cargo` 可以檢查 lockfile 是否存在於約定好的位置，若存在則使用/更新它，否則回退到無可見 lockfile 的解決方案。要初始選擇加入，使用者可以在該位置放置一個空 lockfile。

**格式 1：Cargo.lock**

我們可以繼續使用現有的 `Cargo.lock`。

目前，僅引入 `clap` 和 `tokio` 就包含 51 個 `[[package]]` 表，佔用 419 行。這作為相鄰檔案沒問題，但嵌入時可能讓人不知所措。
我們可能想要考慮減少冗餘的方式。
但是，最多我們可以將檔案縮減到 51、102 或 153 行（每個套件 1-3 行），這仍然可能令人不知所措。

**格式 2：最小版本**

我們可以使用 [`-Zminimal-versions`](https://github.com/rust-lang/cargo/issues/5657) 來獲得大部分鎖定好的好處，而不是追蹤不同的 lockfile。

- 無需 lockfile 即可跨機器一致執行
- 更可能在單一檔案套件之間共享版本，從而在共享建置快取中允許更多重用
- 偏離了通常的解析方式，讓人感到驚訝
- 不是所有的間接依賴項都有有效的版本需求

**格式 3：時間戳**

若我們記錄套件發布的時間戳，我們可以解析到登錄庫套件的特定時間戳。

挑戰：
- Cargo 在處理新的或修改的依賴項或 `cargo update -p` 時保留現有的解析版本。
- 非登錄庫依賴項。

若我們希望這接近無損，似乎需要：
- 編輯日誌，而不是簡單的時間戳
- 非登錄庫依賴項的常規 lockfile 條目

另見 [Cargo 時光機（根據舊登錄庫狀態產生 lock 檔案）](https://github.com/rust-lang/cargo/issues/5221)

**格式 4：最小 lockfile 格式**

我們可以簡化 lockfile 格式以儲存較少的資訊，使其更適合嵌入二進位中。我們可以儲存足以輕鬆重新建立 lockfile 的資訊，而不需要基於時間戳的索引狀態重建。這主要包括每個依賴項的確切版本。
