> 本文為 [RFC 3127](https://rust-lang.github.io/rfcs/3127-trim-paths.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: trim-paths
- Start Date: 2021-05-24
- RFC PR: [rust-lang/rfcs#3127](https://github.com/rust-lang/rfcs/pull/3127)
- Rust Issue: [rust-lang/rust#111540](https://github.com/rust-lang/rust/issues/111540)

## 摘要
[summary]: #summary

Cargo 應新增一個名為 `trim-paths` 的[設定檔選項](https://doc.rust-lang.org/cargo/reference/profiles.html#profile-settings)，用於清理編譯過程中產生的絕對路徑，這些路徑可能被嵌入到編譯後的二進位可執行檔或函式庫中。

使用預設 `release` 設定檔執行 `cargo build` 時，不應在二進位可執行檔或函式庫中產生任何依賴主機檔案系統的路徑。但如果存在獨立的除錯符號檔，仍會保留其中的路徑，以便除錯器和效能分析器能找到原始碼檔案。

為此，應在 `rustc` 中新增一個名為 `--remap-path-scope` 的旗標，用於控制 `--remap-path-prefix` 的行為，讓我們可以精細調整重新映射的範圍，指定哪些情境下（巨集展開、除錯資訊或診斷訊息）的路徑應該或不應該被重新映射。

## 動機
[motivation]: #motivation

### 清理目前嵌入的本地路徑

目前，Rust 和 Cargo 建置的可執行檔與函式庫中嵌入了大量絕對路徑。這些路徑最常出現在除錯資訊和 panic 訊息中（指向 panic 發生位置的原始碼檔案）。以下列套件為例：

`Cargo.toml`：

```toml
[package]
name = "rfc"
version = "0.1.0"
edition = "2018"

[dependencies]
rand = "0.8.0"
```

`src/main.rs`

```rust
use rand::prelude::*;

fn main() {
    let r: f64 = rand::thread_rng().gen();
    println!("{}", r);
}
```

執行以下指令：

```bash
$ cargo build --release
$ strings target/release/rfc | grep $HOME
```

我們會看到一些絕對路徑，指向 Cargo 下載的相依套件，其中包含我們的使用者名稱：

```
could not initialize thread_rng: /home/username/.cargo/registry/src/github.com-1ecc6299db9ec823/rand-0.8.3/src/rngs/thread.rs
/home/username/.cargo/registry/src/github.com-1ecc6299db9ec823/rand_chacha-0.3.0/src/guts.rsdescription() is deprecated; use Display
/home/username/.cargo/registry/src/github.com-1ecc6299db9ec823/getrandom-0.2.2/src/util_libc.rs
```

這種情況有以下不理想之處：

1. **隱私問題**。`release` 二進位檔可能會被發布，任何人都能看到建置者的本地作業系統帳號使用者名稱。此外，某些 CI（例如 [GitLab CI](https://docs.gitlab.com/runner/best_practice/#build-directory)）會將儲存庫簽出到包含非公開資訊的路徑下。若預設不清理路徑，可能會不經意地洩漏這些資訊。
2. **建置可重現性**。我們希望讓二進位等效建置更容易重現。雖然不需要在不同環境間保持可重現性，但從建置中移除環境相關資訊可以提高對不可避免的環境差異的容忍度。這有助於建置驗證，以及在使用分散式建置系統時產生確定性的建置結果。

### 處理系統根目錄路徑

目前，即使存在標準函式庫和核心函式庫原始碼檔案的路徑，它們也總是以 `/rustc/[SHA1 雜湊值]/library` 形式的虛擬前綴開頭。當原始碼檔案不存在時（即未安裝 `rust-src` 元件），這不是問題，但當使用者安裝了 `rust-src` 後，他們可能希望看到指向本地原始碼副本的路徑。有時這是不可能的，因為路徑來自預先編譯的 std 和 core，超出了 rustc 的控制範圍；但在可能的情況下應使用本地路徑。因此，安裝了 `rust-src` 時的預設行為應改為使用本地路徑，這些本地路徑隨後會以正常方式受到路徑重新映射的影響。

### 保留除錯資訊以協助除錯器

目前，`--remap-path-prefix` 會導致除錯資訊中指向原始碼檔案的路徑被重新映射。在除錯資訊與可發布二進位檔分離存放的平台上，這可能是不必要的，且會使除錯器無法找到原始碼。因此，`rustc` 應支援對哪些情境下的路徑應被重新映射進行更精細的控制。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### rustc 使用手冊：命令列參數

#### `--remap-path-scope`：設定路徑重新映射的範圍

當 `--remap-path-prefix` 選項傳遞給 rustc 時，預設情況下所有輸出中的原始碼路徑前綴都會受到影響。`--remap-path-scope` 參數可與 `--remap-path-prefix` 搭配使用，用於決定哪些輸出情境中的路徑應受到影響。此旗標接受以逗號分隔的值列表，可多次指定，範圍會累積合併。有效的範圍如下：

- `macro` - 將重新映射套用於 `std::file!()` 巨集的展開。嵌入式 panic 訊息中的路徑即來源於此。
- `diagnostics` - 將重新映射套用於印出的編譯器診斷訊息。
- `unsplit-debuginfo` - 僅當除錯資訊寫入到已編譯的可執行檔或函式庫時才套用重新映射，而不針對分離的除錯資訊檔案。
- `split-debuginfo` - 僅當除錯資訊寫入到分離的除錯資訊檔案時才套用重新映射，而不針對已編譯的可執行檔或函式庫。
- `split-debuginfo-path` - 將重新映射套用於指向分離除錯資訊檔案的路徑。當這些檔案未生成時不起作用。
- `object` - `macro,unsplit-debuginfo,split-debuginfo-path` 的別名。確保已編譯可執行檔或函式庫中的所有路徑都被重新映射，但其他地方不受影響。
- `all` 和 `true` - 以上所有選項的別名，等同於僅提供 `--remap-path-prefix` 而不搭配 `--remap-path-scope`。

當獨立的程式碼產生選項 `-C split-debuginfo=packed` 或 `unpacked` 被設定時（無論是預設還是明確設定），除錯資訊會被寫入到分離的檔案中。

注意：本 RFC 並不承諾穩定化上述所有選項；穩定化評估將逐一審視每個選項是否具有足夠的穩定化價值。

### Cargo

`trim-paths` 是一個設定檔選項，用於啟用和控制建置輸出中檔案路徑的清理。它是 rustc `--remap-path-scope` 的簡化版本，接受以下以逗號分隔的值列表：

- `none` 和 `false` - 停用路徑清理
- `macro` - 清理 `std::file!()` 巨集展開中的路徑。嵌入式 panic 訊息中的路徑即來源於此。
- `diagnostics` - 清理印出的編譯器診斷訊息中的路徑
- `object` - 清理已編譯可執行檔或函式庫中的路徑
- `all` 和 `true` - 清理所有可能位置的路徑

注意：本 RFC 並不承諾穩定化上述所有選項；穩定化評估將逐一審視每個選項是否具有足夠的穩定化價值。

除錯設定檔的預設值為 `none`，發布設定檔的預設值為 `object`。你可以在 `Cargo.toml` 中指定此選項來手動覆寫：

```toml
[profile.dev]
trim-paths = "all"

[profile.release]
trim-paths = "none"
```

預設的發布設定檔設定（`object`）僅清理發出的可執行檔或函式庫中的路徑。它始終會影響來自巨集的路徑（如 panic 訊息），以及僅當除錯資訊與二進位檔一同嵌入時才影響除錯資訊（這是 ELF 二進位平台的預設行為，如 Linux 和 windows-gnu），但若除錯資訊在單獨的檔案中（Windows MSVC 和 macOS 的預設行為），則不會處理。但指向這些獨立檔案的路徑會被清理。

如果 `trim-paths` 不是 `none` 或 `false`，則以下路徑在選定範圍內出現時會被清理：

1. 標準函式庫和核心函式庫（系統根目錄）原始碼檔案的路徑將以 `/rustc/[rustc commit hash]` 開頭。例如：`/home/username/.rustup/toolchains/nightly-x86_64-unknown-linux-gnu/lib/rustlib/src/rust/library/core/src/result.rs` -> `/rustc/fe72845f7bb6a77b9e671e6a4f32fe714962cec4/library/core/src/result.rs`
2. 當前套件的路徑將被去除。例如：`/home/username/crate/src/lib.rs` -> `src/lib.rs`
3. 相依套件的路徑將被替換為 `[套件名稱]-[版本]`。例如：`/home/username/deps/foo/src/lib.rs` -> `foo-0.1.0/src/lib.rs`

當標準函式庫和核心函式庫原始碼檔案的路徑*不在*清理範圍內時，發出的路徑取決於是否安裝了 `rust-src` 元件。如果已安裝，部分路徑將指向檔案系統上的原始碼副本；如果未安裝，它們將顯示為 `/rustc/[rustc commit hash]/library/...`（與選擇清理時相同）。所有其他原始碼檔案的路徑不受影響。

這不會影響原始碼中任何硬式編碼的路徑，例如字串中的路徑。

#### Cargo 為建置腳本設定的環境變數

* `CARGO_TRIM_PATHS` - `trim-paths` 設定檔選項的值。如果建置腳本在建置產物中引入了絕對路徑（例如透過呼叫編譯器），使用者可能會要求在不同類型的產物中清理這些路徑。常見需要清理的路徑包括 `OUT_DIR` 和 `CARGO_MANIFEST_DIR`，以及建置腳本引入的任何其他路徑，例如 include 目錄。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### `trim-paths` 在 Cargo 中的實作

如果 `trim-paths` 為 `none`（`false`），則不向 `rustc` 提供額外旗標。

如果 `trim-paths` 為其他值，則其值會直接提供給 `rustc` 的 `--remap-path-scope` 選項，並附帶兩個 `--remap-path-prefix` 參數：
- 從本地系統根目錄的路徑映射到 `/rustc/[commit hash]`。
- 對於當前套件（當前工作目錄所在的套件），從套件根目錄的絕對路徑映射到空字串。對於其他套件，從套件根目錄的絕對路徑映射到 `[套件名稱]-[套件版本]`。

`trim-paths` 對於發布設定檔的預設值為 `object`。因此，panic 訊息（始終被嵌入）會被清理。如果除錯資訊被嵌入，則會被清理；如果除錯資訊是分離的，則保持不變，但指向這些分離檔案的路徑會被清理。

需要考慮與編譯器內建巨集的一些互動：
1. [`file!()`](https://doc.rust-lang.org/std/macro.file.html) 引入的路徑（當前檔案的路徑）*將*被重新映射。**如果程式碼在執行期透過此巨集與自身的原始碼檔案互動，可能會發生問題**。
2. [`include!()`](https://doc.rust-lang.org/std/macro.include.html) 引入的路徑*將*被重新映射，前提是被包含的檔案位於當前套件或相依套件下。

如果使用者透過 `RUSTFLAGS` 或類似機制進一步提供自訂的 `--remap-path-prefix` 參數，這些參數將優先於 `trim-paths` 提供的參數。這意味著使用者自訂的重新映射參數必須在 Cargo 自身的重新映射*之後*提供。

### 修改 `rustc` 中系統根目錄路徑的處理方式

系統根目錄路徑到 `/rustc/[commit hash]/library/...` 的重新映射是在 Rust 發布 CI 編譯 std 和 core 函式庫時完成的。除非指定了 [`build-std`](https://doc.rust-lang.org/cargo/reference/unstable.html#build-std)，否則會使用這些預先編譯的產物。

大多數情況下，`rustc` 從不處理這些路徑，因為它們存在於預先編譯二進位檔的除錯資訊中，由鏈接器直接複製。然而，有時（例如在編譯單態化函式時），`rustc` 會取得這些中繼資料。發生這種情況時，`rustc` 會嘗試將這個虛擬路徑關聯到本地檔案系統上的真實路徑。目前，其結果在內部被表示為路徑透過 `--remap-path-prefix` 從本地 `rust-src` 路徑重新映射到虛擬路徑 `/rustc/[commit hash]/library/...` 的方式。中繼資料或程式碼產生時只會發出虛擬路徑。我們希望改變這種行為：當能夠發現 `rust-src` 原始碼檔案時，虛擬路徑將被捨棄，因此本地路徑將被嵌入，除非有 `--remap-path-prefix` 以正常方式重新映射這個本地路徑。

### 分離除錯資訊

當除錯資訊未嵌入二進位檔時（即 `split-debuginfo` 不為 `off`），包含除錯資訊的各種檔案的絕對路徑將被嵌入二進位檔中。例如 `.pdb` 檔案的絕對路徑（MSVC，`packed`）、`.dwo` 檔案（ELF，`unpacked`）和 `.o` 檔案（ELF，`packed`）。這可能並不理想。因此，`split-debuginfo-path` 專門針對這些嵌入的路徑而設計。

在 macOS 和 ELF 平台上，這些路徑由 `rustc` 在程式碼產生期間引入。然而在 MSVC 上，`.pdb` 檔案的路徑是由鏈接器 `link.exe` 生成並嵌入二進位檔中的。鏈接器提供 `/PDBALTPATH` 選項，允許我們修改寫入二進位檔的嵌入路徑，這可以由 `rustc` 提供。

## 使用範例

### Alice 想要發布她的二進位檔，但不希望他人看到她的使用者名稱

開箱即用！

```console
Alice$ cargo build --release
```

### Bob 想要對他的程式進行效能分析，並在報告中看到原始的函式名稱

他需要發出並保留除錯資訊，因此修改了他的 `Cargo.toml` 檔案：

```toml
[profile.release]
trim-paths = "none"
debuginfo = 1
```

```console
Bob$ cargo build --release && perf record cargo run --release
```

### Eve 想要從沒有除錯資訊的二進位檔中符號化她的使用者崩潰報告

她需要使用 `split-debuginfo` 功能來產生包含除錯資訊的獨立檔案：

```toml
[profile.release]
split-debuginfo = "packed"
debuginfo = 1
```

預設設定同樣適用。

```console
Eve$ cargo build --release
```

她可以像 Alice 一樣發布她的二進位檔，而不必擔心洩漏使用者名稱。

### Hana 需要在建置腳本中編譯 C 程式

他們可以在建置腳本中查閱 `CARGO_TRIM_PATHS`，以了解使用者希望在哪些地方清理路徑：

```rust
// in build.rs
use std::env;
use std::process::Command;

let mut gcc = Command::new("gcc");
let out_dir = env::var("OUT_DIR").unwrap();
let scope = env::var("CARGO_TRIM_PATHS").unwrap();

if scope != "none" && scope != "false" {
   // Runtime working directory of the build script
   let cwd = env::var("CARGO_MANIFEST_DIR").unwrap();
   let gcc_scope = match scope.as_str() {
      "macro" => "-fmacro-prefix-map",
      _       => "-ffile-prefix-map",
   };
   gcc.args([&format!("{gcc_scope}={cwd}=redacted"), &format!("{gcc_scope}={out_dir}=redacted")]);
}

gcc.args(["-std=c11", &format!("-o={out_dir}/lib.o"), "lib.c"]);

let output = gcc.output();

//... do stuff
```

```console
Hana$ cargo build --release
```

## 缺點
[drawbacks]: #drawbacks

使用者將無法在 panic 訊息或回溯堆疊中對工作目錄以外的任何路徑使用 `Ctrl+Click`。但這應該不會造成困惑，因為套件名稱和版本的組合可以用來精確定位檔案。

如上所述，`trim-paths` 可能會破壞依賴 `std::file!()` 求值為可存取檔案路徑的程式碼。因此，預設在發布建置中啟用此功能可能是一個技術性的破壞性變更。此類使用情況應極為罕見，但應透過 Crater 執行進行調查。如果這種破壞是不可接受的，可以將 `trim-paths` 改為選擇性加入的選項，而非任何建置設定檔的預設值。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

有一個 issue（https://github.com/rust-lang/rust/issues/40552）要求預設為發布建置實作並啟用路徑清理。在過去 4 年間，它獲得了相當多的支持。這裡提出的重新映射規則非常簡單易於實作。

系統根目錄套件的路徑由 `rustc` 特殊處理。由於這個原因，我們目前的行為是所有此類路徑都被虛擬化。雖然這對隱私和可重現性有好處，但有些人發現這妨礙了除錯：https://github.com/rust-lang/rust/issues/85463。因此應讓使用者控制是否要使用虛擬路徑或本地路徑。

另一種方案是擴展 `--remap-path-prefix` 接受的語法，或新增一個名為 `--remap-path-prefix-scoped` 的選項，允許對每個重新映射明確套用範圍規則。這可以與 `--remap-path-scope` 共存，將在[未來可能性](#future-possibilities)章節中進一步討論。

### `--remap-path-scope` 選項的理由

`--remap-path-scope` 有相當多的選項可用，並非所有選項都預期獨立使用時有實質意義。有些選項的新增純粹是為了完整性，即 `--remap-path-scope=all`（或單獨使用的原始 `--remap-path-prefix`）的行為與指定所有個別範圍相同。未來，我們預期部分範圍將作為獨立選項被移除，同時保留 `--remap-path-scope=all` 和穩定的 `--remap-path-prefix` 的行為，即「在所有輸出中重新映射原始碼名稱」。

- `macro` 主要用於嵌入二進位檔的 panic 訊息。
- `diagnostics` 單獨使用可能性不大，因為它只影響主控台輸出，但為完整性而需要。參見 [#87745](https://github.com/rust-lang/rust/issues/87745)。
- `unsplit-debuginfo` 用於清理嵌入二進位檔中的除錯資訊。
- `split-debuginfo` 用於清理與二進位檔分離的除錯資訊。當除錯資訊檔案是獨立的且作者仍希望發布它們時可使用此選項。
- `split-debuginfo-path` 用於清理嵌入二進位檔中指向獨立除錯資訊檔案的路徑。在使用 `unsplit-debuginfo` 的所有情境中可能都需要此選項，但從技術上來說，這是由鏈接器而非 rustc 插入的獨立資訊。
- `object` 是最常見使用情境的簡寫：清理二進位檔中的所有路徑，但不影響其他地方。
- `all` 和 `true` 保留了 `--remap-path-prefix` 的說明行為。

## 先前技術
[prior-art]: #prior-art

`trim-paths` 這個名稱來自 Go 中的[類似功能](https://golang.org/cmd/go/#hdr-Compile_packages_and_dependencies)。最初考慮過替代名稱 `sanitize-paths`，但「sanitise」的拼寫在英美之間和大洋洲之間有所不同，且不如前者簡短精確。

Go 預設不啟用此功能。由於 Go 不區分除錯和發布建置，對所有建置移除絕對路徑對除錯來說會很麻煩。但這對 Rust 來說不是問題，因為我們有獨立的除錯建置設定檔。

GCC 和 Clang 都有等效於 `--remap-path-prefix` 的旗標，但它們也各自有兩個獨立的旗標，一個僅針對巨集展開，另一個僅針對除錯資訊：https://reproducible-builds.org/docs/build-path/。這就是 `--remap-path-scope` 想法的起源。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 我們是否應使用稍微複雜的重新映射規則，例如區分來自 registry、git 和路徑的套件，如 [Issue #40552](https://github.com/rust-lang/rust/issues/40552) 中所提議的？
- 當除錯資訊在獨立的檔案中時，除錯器和 Rust 自身的回溯堆疊依賴嵌入二進位檔中的路徑來找到這些檔案，以顯示原始碼行、列和符號等。如果我們將這些路徑清理為相對路徑，則除錯器和回溯堆疊必須在特定目錄下呼叫才能使這些路徑正常運作。[例如](https://github.com/rust-lang/rust/issues/87825#issuecomment-920693005)，如果 `.pdb` 檔案的絕對路徑被清理為相對路徑 `target/release/foo.pdb`，則必須在套件根目錄下以 `target/release/foo` 的方式呼叫二進位檔，才能正確顯示回溯堆疊。
- 我們是否應將當前套件與其他套件同等對待？透過將所有套件根目錄映射到 `[套件名稱]-[版本]`，可以減少一條重新映射規則。這樣做的一個小缺點是，使用者無法從 panic 訊息中 `Ctrl+Click` 點擊他們正在編輯的檔案路徑。
- 這些規則是否涵蓋所有可能嵌入的路徑？我們是否遺漏了什麼？

## 未來可能性
[future-possibilities]: #future-possibilities

### 逐映射範圍控制

如果我們需要對每個個別映射啟用更精細的範圍控制，可以使用 `scopes:from=to` 語法。例如，`split-debuginfo,unsplit-debuginfo,diagnostics:/path/to/src=src` 將從編譯器診斷訊息和除錯資訊中移除所有對 `/path/to/src` 的引用，但在 panic 訊息中保留它們。

這種新語法的具體外觀當然有待進一步討論。使用逗號作為範圍分隔符號可能看起來有歧義，因為 `macro,diagnostics:/path/from=to` 可能被解釋為 `macro` 和 `diagnostics:/path/from=to`。

這個語法可以與全新的 `--remap-path-prefix-scoped` 選項一起使用，或者我們可以擴展現有的 `--remap-path-prefix` 選項來接受這種新語法。

如果我們擴展現有的 `--remap-path-prefix`，可能會有歧義：`:` 究竟是範圍列表和映射之間的分隔符號，還是路徑的一部分？如果第一個 `:` 屬於路徑，則需要對其進行轉義。這可能在技術上造成破壞性變更。

無論如何，未來引入這種新語法不會影響本 RFC 中引入的 `--remap-path-scope`。在 `--remap-path-scope` 中指定的範圍將作為所有映射的預設值，而針對個別映射的明確範圍將優先於該映射上的預設值。

### 系統根目錄路徑的一致性

由於部分虛擬化的系統根目錄路徑被硬式編碼在預先編譯的除錯資訊中，而其他路徑可以透過 `rust-src` 解析回本地路徑，使用者可能會看到它們交錯出現：

```
   0: rust_begin_unwind
             at /rustc/881c1ac408d93bb7adaa3a51dabab9266e82eee8/library/std/src/panicking.rs:493:5
   1: core::panicking::panic_fmt
             at /rustc/881c1ac408d93bb7adaa3a51dabab9266e82eee8/library/core/src/panicking.rs:92:14
   2: core::result::unwrap_failed
             at /rustc/881c1ac408d93bb7adaa3a51dabab9266e82eee8/library/core/src/result.rs:1355:5
   3: core::result::Result<T,E>::unwrap
             at /home/jonas/.rustup/toolchains/nightly-x86_64-unknown-linux-gnu/lib/rustlib/src/rust/library/core/src/result.rs:1037:23
```

這看起來並不理想。在鏈接前修正預先編譯的除錯資訊以完全移除虛擬路徑是不可行的，因此去映射需要在顯示時發生（在本例中，即列印回溯堆疊時）。這超出了本 RFC 的範圍，但未來可能會單獨處理。
