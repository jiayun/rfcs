> 本文為 [RFC 3873](https://rust-lang.github.io/rfcs/3873-build-std-context.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `build-std-context`
- Start Date: 2025-06-05
- RFC PR: [rust-lang/rfcs#3873](https://github.com/rust-lang/rfcs/pull/3873)
- Rust Issue: N/A

## 摘要
[summary]: #summary

雖然 Rust 預先建置的標準函式庫已被證明足以應付大多數使用情境，但仍有少數使用情境未能獲得良好支援：

1. 重新建置標準函式庫以符合使用者的設定檔
2. 以修改 ABI 的旗標重新建置標準函式庫
3. 為第三層目標平台建置標準函式庫

解決這些問題的提案廣泛地被歸類在「build-std」的範疇下，其歷史可追溯至十多年前，但迄今尚未有完整的解決方案達成共識。

**本 RFC 並未直接提出任何變更，僅記錄 build-std 的背景、歷史與動機。它是一系列 build-std RFC 的一部分，後續的 RFC 將會引用本文。** 本 RFC 是 [build-std 專案目標][build-std project goal] 的一部分。

1. build-std 背景脈絡（本 RFC）
    - [背景][background]
    - [歷史][history]
    - [動機][motivation]
2. `build-std="always"` ([rfcs#3874])
    - [提案][rfcs#3874-proposal]
    - [理由與替代方案][rfcs#3874-rationale-and-alternatives]
    - [未解決的問題][rfcs#3874-unresolved-questions]
    - [未來可能性][rfcs#3874-future-possibilities]
    - [提案變更摘要][rfcs#3874-summary]
3. 明確的標準函式庫依賴關係 ([rfcs#3875])
    - [提案][rfcs#3875-proposal]
    - [理由與替代方案][rfcs#3875-rationale-and-alternatives]
    - [未解決的問題][rfcs#3875-unresolved-questions]
    - [未來可能性][rfcs#3875-future-possibilities]
4. `build-std="compatible"`（RFC 尚未開啟）
5. `build-std="match-profile"`（RFC 尚未開啟）

本 RFC 由 [David Wood][davidtwco] 與 [Adam Gemmell][adamgemmell] 共同撰寫。為提升本 RFC 的可讀性，它未遵循標準 RFC 範本，但仍力求涵蓋範本所鼓勵呈現的所有重要細節。

此外，在 HackMD 上還有一份[文獻回顧附錄][appendix]，包含撰寫本 RFC 過程中發現的所有文獻摘要。

### 範疇
[scope]: #scope

build-std 有著悠久且豐富的討論與提案歷史，涵蓋廣泛的領域與許多使用情境。任何未來的個別 RFC 都無法支援那些等待 build-std 的使用者所期望的許多使用情境。這也是 build-std 專案目標提案的一個明確且刻意的選擇。

本 RFC 將專注於彙整這些先前的討論與提案，以使 build-std 的最小可行產品（MVP）能夠被接受並穩定化。這將為未來提案解除限制並使 build-std 支援更多使用情境奠定基礎，而無需那些提案重新梳理本 RFC 所涵蓋的十餘年議題、Pull Request 和討論。

### 致謝
[acknowledgements]: #acknowledgements

本 RFC 若沒有 [Josh Triplett][joshtriplett]、[Eric Huss][ehuss]、[Wesley Wiser][wesleywiser] 和 [Tomas Sedovic][tomassedovic] 在整個過程中的建議、回饋和支持，將無法完成。

感謝 [mati865] 就特殊目標檔案的相關細節提供建議；[petrochenkov] 在 rustc 依賴載入與名稱解析方面的專業知識；[fee1-dead] 早期且詳盡的審閱；[Ed Page][epage] 撰寫關於不透明依賴關係的文章以及寶貴的 Cargo 專業知識；[Jacob Bramley][jacobbramley] 對早期草稿的回饋；以及 [Amanieu D'Antras][amanieu]、[Tobias Bieniek][turbo87]、[Adam Harvey][lawngnome]、[James Munns][jamesmunns]、[Jonathan Pallant][thejpster]、[Jieyou Xu][jieyouxu]、[Jakub Beránek][kobzol]、[Weihang Lo][weihanglo] 和 [Mark Rousskov][simulacrum] 在後期草稿上提供的各專業領域回饋。

### 術語
[terminology]: #terminology

本 RFC 全文使用以下術語：

- 「標準函式庫」用於指稱構成標準函式庫的多個 crate，例如 `core`、`alloc`、`std`、`test`、`proc_macro` 或其依賴關係。
- 「std」僅用於指稱 `std` crate，而非標準函式庫的全體。

在 build-std 專案目標的後續 RFC 中，括號內會出現帶有「?」連結的標記（[?][rationale-rationale]），連結至相關的「理由與替代方案」小節，以說明某個決策的理由或提供替代方案。

此外，*提案*小節中將使用「注意提示框」來區分實作考量與核心提案。實作細節應視為非規範性內容。這些細節在實作過程中可能會有所變動，其存在僅是為了展示已考慮過實作可行性，並提供實作方式的示例。

> [!NOTE]
>
> 這是一個「注意提示框」的範例，用於將實作細節與提案本體分開。

## 背景
[background]: #background

本節旨在介紹標準函式庫和編譯器的相關背景知識，這些知識被引用來源和後續 RFC 視為已知前提。

關於 Cargo 中目前不穩定的 build-std 功能摘要，請參閱[*實作摘要*][implementation-summary]。

### 標準函式庫
[background-standard-library]: #standard-library

自 Rust 首次穩定發布以來，標準函式庫便以預先建置的產物形式透過 rustup 分發，這有多種優點與理由：

- 讓 Rust 使用者在每次開始新專案或進行乾淨建置時，無需重新建置標準函式庫
- 標準函式庫目前及過去都有依賴關係，需要比一般 Rust 專案更複雜的建置環境
  - 例如，建置 `compiler_builtins` 的 `c` 功能需要一個可用的 C 工具鏈
- 在開發的不同階段，標準函式庫的實作在不同程度上與編譯器實作緊密耦合，必須同步變更

並非所有目標平台都透過 rustup 分發預先建置的標準函式庫，但這是某些平台支援層級的最低要求。根據 rustc 的[平台支援文件][platform-support]，對於第三層目標平台：

> 第三層目標平台是指 Rust 程式碼庫有支援，但 Rust 專案未自動建置或測試的目標平台，因此它們可能正常運作，也可能無法正常運作。官方建置版本不可用。

以及第二層目標平台：

> Rust 專案為每個第二層目標平台建置官方二進位版本的標準函式庫（在某些情況下，僅為 core 函式庫），自動化建置確保每個第二層目標平台在每次變更後都能作為建置目標使用。

以及最後，第一層目標平台：

> Rust 專案為每個第一層目標平台建置官方二進位版本，自動化測試確保每個第一層目標平台在每次變更後都能建置並通過測試。

作為目標平台的內在屬性，並非所有目標平台都能支援 `std` crate。這與其層級無關，如[目標平台層級政策][target-tier-policy]所述，較低層級的目標平台對其能支援的 crate 中的所有 API 可能沒有完整實作。

所有標準函式庫 crate 都使用了編譯器提供的永久不穩定功能，這些功能永遠不會被穩定化，因此需要 nightly 版本才能建置。

預先建置標準函式庫的設定分散在 bootstrap、標準函式庫工作空間、個別標準函式庫 crate 的 manifest 以及目標規格中。預先建置的標準函式庫被安裝到 sysroot 中。

在編譯開始時，除非 crate 具有 `#![no_std]` 屬性，否則編譯器將從 sysroot 載入 `libstd.rlib` 檔案作為當前 crate 的依賴關係，並為其添加隱式的 `extern crate std`。這就是每個 crate 隱式依賴標準函式庫的機制。

標準函式庫原始碼透過 rustup 的 `rust-src` 元件分發，並放置在 sysroot 的 `lib/rustlib/src/` 目錄下。原始碼由 `library/` 工作空間加上 `src/llvm-project/libunwind` 組成，後者過去在某些目標平台上建置 `unwind` crate 時是必需的。

Cargo 支援使用 `path` 來源明確聲明對與標準函式庫 crate 同名的 crate 之依賴（例如 `core = { path = "../my_core" }`），rustc 將載入這些 crate 而非 sysroot 中的 crate。具有這些依賴關係的 crate 不被 crates.io 接受，但 GitHub 上有一些使用此模式的 crate，例如 [embed-rs/stm32f7-discovery][embed-rs-cargo-toml]，被其他 GitHub 上的 crate 作為 `git` 依賴使用。

#### 依賴關係
[background-dependencies]: #dependencies

在表象之下，標準函式庫被拆分為多個 crate，其中一些位於不同的儲存庫，並以子模組或使用 [JOSH] 的方式引入。

除了本地 crate 之外，標準函式庫還依賴 crates.io 上的 crate。它需要能夠將這些 crate 對標準函式庫的依賴，指向當前 [rust-lang/rust] 簽出版本中 `core`、`alloc` 和 `std` 的原始碼。

這是透過使用 `rustc-dep-of-std` 功能來實現的。`std` 依賴圖中使用的 crate 聲明一個 `rustc-dep-of-std` 功能，啟用時會添加對 `rustc-std-workspace-{core,alloc,std}` 的新依賴。`rustc-std-workspace-{core,alloc,std}` 是發布在 crates.io 上的空 crate。作為標準函式庫工作空間的一部分，`rustc-std-workspace-{core,alloc,std}` 被以 `path` 來源修補，指向相應 crate 的目錄。

從歷史上看，標準函式庫必然有 C 語言依賴關係，這增加了所需建置環境的複雜性。雖然這些依賴關係大多已隨時間移除——例如，`libbacktrace` 過去依賴 `backtrace-sys`，但現在使用 `gimli`（[rust#46439]），一個純 Rust 的實作——但仍有一些 C 語言依賴：

- `libunwind` 將連結到 LLVM 的 `libunwind` 或系統的 `libunwind`/`libgcc_s`。LLVM 的 `libunwind` 作為標準函式庫 rustup 元件的一部分發布，使用 `-Clink-self-contained` 時將靜態連結
  - 這僅適用於 Linux 和 Fuchsia 目標平台
- `compiler_builtins` 有一個可選的 `c` 功能，啟用時將使用 `compiler-rt` 中更優化的常式。預先建置的標準函式庫啟用了此功能
- `compiler_builtins` 有一個可選的 `mem` 功能，為沒有 `std` 的平台提供常見記憶體常式的符號（例如 `memcpy`）
  - 在某些 `no_std` 平台上，當建置 `std` 時 `libc` 提供這些常式，因此此功能會自動啟用
  - 使用者可以依賴弱連結來覆蓋這些符號，但在弱連結不受支援或需要從共享函式庫覆蓋符號的情境中，使用者必須直接關閉此功能
- 若要使用 sanitizer，需要連結 LLVM compiler-rt 中的 sanitizer 執行時期。這些的建置在 `bootstrap.toml`（[`build.sanitizers`][bootstrap-sanitizers]）中啟用，並包含在專案發布的 rustup 元件中

標準函式庫的依賴關係只有在作為標準函式庫的依賴關係時，才能使用不穩定或內部的編譯器及語言功能。

#### 功能
[background-features]: #features

標準函式庫 crate 的 `Cargo.toml` 中定義了少數功能。這些功能並非嚴格可加性的（`llvm-libunwind` 和 `system-llvm-libunwind` 互相排斥）。目前沒有穩定的現有機制讓使用者啟用或停用這些功能。預設功能集由 [bootstrap 中的邏輯][bootstrap-features-logic] 和 [`bootstrap.toml` 中的 `rust.std-features` 鍵][bootstrap-features-toml] 決定。啟用的功能通常依目標平台而不同。

使用者的 crate 也常見地根據 Cargo 功能是否啟用（例如 `std` 功能或使用 `--test` 時），有條件地依賴標準函式庫（透過 `#![no_std]`）。

#### 目標平台支援
[background-target-support]: #target-support

`std` crate 的 [`build.rs`][std-build.rs] 會檢查 `CARGO_CFG_TARGET_*` 環境變數的支援值。這些變數類似於條件編譯的[設定選項][conditional-compilation-config-options]，通常對應到目標三元組的各個部分（例如，`CARGO_CFG_TARGET_OS` 對應目標三元組的「os」部分——在 "aarch64-unknown-linux-gnu" 中為 "linux"）。此過濾足夠嚴格，可以區分內建目標平台，但又足夠寬鬆，可以匹配相似的自訂目標平台。`alloc` 或 `core` crate 上沒有等效的機制。

當遇到未知或不受支援的作業系統時，會設定 `restricted_std` cfg。`restricted_std` 將整個標準函式庫標記為不穩定，要求任何依賴它的 crate 啟用 `feature(restricted_std)`。使用者代表依賴關係啟用 `restricted_std` 功能的唯一方式是不常見的 `-Zcrate-attr=features(restricted_std)` rustc 旗標，使用者普遍反映不知道如何做到這一點。

Cargo 和 rustc 支援自訂目標平台，以 JSON 檔案定義，遵循編譯器中定義的不穩定 schema。在 nightly 版本中，使用者可以使用 `--print target-spec-json` 來傾印現有目標平台的 target-spec-json。此 JSON 可以儲存在檔案中、進行調整後作為 `--target` 的引數使用。自訂目標規格即使在穩定工具鏈上也可以與 `--target` 搭配使用，這是非預期的行為（[rust#71009] 提議將此行為去穩定化）。然而，由於自訂目標平台沒有預先建置的標準函式庫，必須使用 `-Zbuild-std`，實際上其使用被限制在 nightly 工具鏈上。自訂目標平台可能會根據其 `cfg` 設定選項設定 `restricted_std`。

### Prelude
[background-prelude]: #prelude

rustc 有「extern prelude」的概念，即一組可以在不使用明確 `extern crate` 陳述式的情況下引用的 crate。最初這是由使用者在其程式碼中為每個直接依賴撰寫 `extern crate $crate` 來填充的。自 2018 版本起，透過 `--extern` 傳遞的 crate 會被添加到 extern prelude。`core` 始終被添加到 extern prelude。對於沒有 `#![no_std]` 屬性的 crate，`std` 會被添加到 extern prelude。

`core` 或 `std` 的 prelude 模組（取決於 `#![no_std]` 的存在）由 rustc 注入一個 `use $crate::prelude::rust_20XX::*` 陳述式來匯入。

`extern crate` 仍然可以使用，並將在可以找到直接依賴關係的位置搜尋依賴關係，例如 `-L crate=` 路徑或 sysroot 中。`-L dependency=` 路徑不會被搜尋，因為這些目錄僅包含間接依賴關係（即直接依賴關係的依賴關係）。

雖然只有 `std` 或 `core` 會被自動添加到 extern prelude，使用者仍然可以撰寫 `extern crate alloc` 或 `extern crate test` 來從 sysroot 載入它們。

`--extern` 有一個 `noprelude` 修飾符，允許使用者使用 `--extern` 指定可以找到 crate 的位置，而不將其添加到 extern prelude。這可以為 `alloc` 或 `test` 等 crate 提供路徑，而不影響語言的可觀察行為。

### Panic 策略
[background-panic-strategies]: #panic-strategies

Rust 有 *panic 處理器* 的概念，即負責執行 panic 的 crate。crates.io 上有各種 panic 處理器 crate，例如 [panic-abort]（與 `panic_abort` panic 執行時期不同！）、[panic-halt]、[panic-itm] 和 [panic-semihosting]。Panic 處理器 crate 定義一個帶有 `#[panic_handler]` 標注的函式。在整個 crate 圖中只能有一個 `#[panic_handler]`。

`core` 使用 panic 處理器來實作由程式碼生成插入的 panic（例如算術溢位或越界存取），而 `core::panic!` 巨集會直接委派給 panic 處理器 crate。

`std` 定義了一個 panic 處理器。`std` 的 panic 處理器函式及其 `std::panic!` 巨集會將 panic 資訊印到 stderr，並委派給 *panic 執行時期*，由 *panic 策略* 決定接下來要做什麼。

標準函式庫中有兩個 panic 執行時期 crate——`panic_unwind`（使用 `libunwind` 優雅地展開堆疊並執行清理）和 `panic_abort`（在被呼叫後不久終止程式）。rustc 支援的每個目標平台都指定了預設的 panic 策略——「unwind」或「abort」——但這些只在 `std` 的 panic 處理器被使用時才相關（即目標平台不是 `no_std` 目標平台，或未與 `no_std` crate 一起使用）。

Rust 的 `-Cpanic` 旗標允許使用者選擇 panic 策略，以目標平台的預設值作為備選。如果提供了 `-Cpanic=unwind`，這並不保證使用 unwind 策略，因為目標平台可能不支援它。

兩個 crate 都已針對支援 `std` 的目標平台編譯並隨預先建置的標準函式庫一起發布。某些目標平台的預先建置標準函式庫只包含 `core` 和 `alloc` crate，例如 `x86_64-unknown-none` 目標平台。雖然 `x86_64-unknown-none` 預設使用 `abort` panic 策略，但由於此目標平台不支援標準函式庫，此預設值實際上並不相關。

`std` crate 有一個 `panic_unwind` 功能，可以啟用對 `panic_unwind` crate 的可選依賴。

`core` 還透過修改 `core::panic!` 巨集以立即呼叫 abort 內建函式而不呼叫 panic 處理器，支援（不穩定的）`-Cpanic=immediate_abort` 策略，這可以大幅減少程式碼大小。`std` 也在其 `panic!` 巨集中添加了立即 abort。

### Cargo
[background-cargo]: #cargo

Cargo 建置依賴圖主要由 registry 索引驅動，但來自 `git` 或 `path` 來源的 crate 除外。

[Cargo registry][cargo-docs-registry]，如 crates.io，是 crate 的集中式來源。Registry 的索引是 Cargo 與 registry 之間的介面，Cargo 透過它查詢任何給定 crate 的可用版本、其依賴關係等資訊。

Cargo 可以使用 Git 協定查詢 registry，此方式會在磁碟上快取 registry，或使用稀疏協定透過 HTTP 公開索引，允許 Cargo 避免擁有整個索引的本地副本，而 crates.io 的索引已變得相當大。

crates.io 的 registry 索引以 HTTP API 和 Git 儲存庫兩種形式公開——[rust-lang/crates.io-index]——兩者都會在 crate 發布、yanked 等情況下由 crates.io 自動更新。HTTP API 是主要使用方式。

registry 索引中的每個 crate 都有一個 JSON 檔案，遵循由 Cargo 和 crates.io 團隊共同維護的[已定義 schema][cargo-json-schema]。Crate 可以引用其他 registry 中的 crate，但依賴圖中所有非 `path`/`git` 的 crate 都必須存在於某個 registry 中。由於 registry 索引驅動著 Cargo 依賴圖的建置，所有最終出現在依賴圖中的非 `path`/`git` crate 都必須存在於某個 registry 中。

當發布套件時，Cargo 會向 registry 發布一個 JSON 資料，這不是索引條目，但包含足夠的資訊來生成一個。crates.io 不使用 Cargo 的 JSON 資料，而是從 `Cargo.toml` 重新生成（這可以避免因錯誤或惡意發布導致索引和 `Cargo.toml` 不同步）。因此，對索引格式的變更必須在 Cargo 和 crates.io 中同時進行。在底層，crates.io 從 `Cargo.toml` 提取的資料被寫入資料庫，索引條目和前端頁面都從這裡生成。

registry 中 crate 的依賴關係資訊會在 crates.io 前端頁面上呈現。

Registry 可以對接受哪些 crate 有不同的政策。例如，crates.io 不允許發布名為 `std` 或 `core` 的套件，但其他 registry 可能允許。

#### 公開/私有依賴關係
[background-pubpriv-dependencies]: #publicprivate-dependencies

[公開和私有依賴關係][rust#44663] 是一個不穩定的功能，允許聲明哪些依賴關係構成函式庫公開介面的一部分，以便更容易避免破壞 semver 相容性。

啟用 `public-dependency` 功能後，依賴關係預設標記為「私有」，可以透過 `public = true` 聲明來覆蓋。

私有依賴關係以 `priv` 修飾符傳遞給 rustc 的 `--extern` 旗標。為了向後相容，沒有此修飾符的依賴關係被 rustc 視為公開的。如果私有依賴關係中的項目被重新匯出，rust 會發出 `exported-private-dependencies` lint。

### 目標修飾符
[background-target-modifiers]: #target-modifiers

[rfcs#3716] 為 rustc 引入了*目標修飾符*的概念。標記為目標修飾符的旗標必須在整個 crate 圖中一致，否則編譯將失敗。

例如，當旗標會改變生成程式碼的 ABI，且若兩個 crate 以不同的旗標值連結在一起可能導致不健全的 ABI 不匹配時，該旗標會被設為目標修飾符。

## 歷史
[history]: #history

*以下先前技術的摘要必然比來源材料更不詳細，來源材料在[附錄：詳盡文獻回顧][appendix]中有完整的調查。*

### [rfcs#1133]（2015 年）
[rfcs-1133-2015]: #rfcs1133-2015

build-std 最初是在 [2015 年的 RFC (rfcs#1133)][rfcs#1133] 中由 [Ericson2314] 提出，目的是改善對沒有預先建置標準函式庫的目標平台的支援；啟用以不同設定檔建置標準函式庫；以及簡化 `rustbuild`（現在的 `bootstrap`）。該提案還以支援使用者提供自訂標準函式庫實作，以及支援提供自己標準函式庫的不同語言實作為目標而撰寫。

本 RFC 提議標準函式庫成為 `Cargo.toml` 中的顯式依賴關係，並在需要時自動重新建置。除非撰寫了明確的依賴關係，否則將自動添加對標準函式庫的隱式依賴。本 RFC 是在穩定的 `#![no_std]` 屬性出現之前撰寫的，因此未考慮隱式依賴會使 `#![no_std]` crate 在不支援標準函式庫的目標平台上編譯失敗的情況。

RFC 的一些目標和其所啟用的可能性在當時並未與專案團隊分享，例如標準函式庫成為 crates.io 上的常規 crate，以及 sysroot 概念的廢棄。儘管如此，RFC 似乎接近被接受，後來因為 Cargo 有了支援不穩定功能的機制而被阻擋，最終在 [cargo#4959] 的偏好下被關閉。

### [xargo] 和 [cargo#4959]（2016 年）
[xargo-and-cargo-4959-2016]: #xargo-and-cargo4959-2016

在 [rfcs#1133] 的討論進行期間，[xargo] 於 2016 年發布。Xargo 是一個 Cargo 包裝器，用於建置具有自訂標準函式庫的 sysroot，然後在常規 Cargo 操作中使用它（即 `xargo build` 執行與 `cargo build` 相同的操作，但使用自訂標準函式庫）。自訂標準函式庫的設定在 `Xargo.toml` 中配置，支援設定 codegen 旗標、設定檔設定、Cargo 功能和多階段建置。它需要 nightly 來建置標準函式庫，因為它不使用 `RUSTC_BOOTSTRAP`。Xargo 因作為 Cargo 包裝器而有其固有限制，導致有建議將其功能整合到 Cargo 中。

[cargo#4959] 是一個受 [xargo] 啟發的提案，建議在 `.cargo/config` 中添加一個 `[sysroot]` 區段，以啟用與 `Xargo.toml` 類似的設定。如果設定了此設定，Cargo 將根據指定的設定和 release 設定檔建置並使用具有自訂標準函式庫的 sysroot。每當相關設定變更時（例如設定檔），此 sysroot 將被重新建置。[cargo#4959] 收到了多樣化的回饋：提議的語法不夠對使用者友善；它不允許使用者自訂標準函式庫實作；以及公開 bootstrap 階段是脆弱且不友善的。[cargo#4959] 在提交後未再更新，最終擱置並保持開放狀態。

[rfcs#1133] 和 [cargo#4959] 採取了非常不同的 build-std 方式，[cargo#4959] 提議了一個更簡單的方式，向使用者公開必要的低層機制，而 [rfcs#1133] 則嘗試採取更一流且對使用者友善的方式，但有許多棘手的設計含義。

### [rfcs#2663]（2019 年）
[rfcs-2663-2019]: #rfcs2663-2019

2019 年，[*rfcs#2663：`std` Aware Cargo*][rfcs#2663] 作為最近一次嘗試推進 build-std 的 RFC 被開啟。[rfcs#2663] 與 [rfcs#1133] 有許多共同的動機：為第三層和自訂目標平台建置標準函式庫；使用不同 Cargo 功能自訂標準函式庫；以及對標準函式庫套用不同的 codegen 旗標。它不涉及 build-std 在 `rustbuild` 中的潛在用途，也不涉及廢棄 sysroot。

[rfcs#2663] 主要關注使用者應獲得哪些功能以及使用者體驗應該如何。它提議當目標平台沒有透過 rustup 提供的預先建置標準函式庫時，自動建置 `core`、`alloc` 和 `std`。當設定檔設定被修改以致不再符合預先建置的標準函式庫時，它將在任何目標平台上自動重新建置。如果使用 nightly，使用者可以啟用 Cargo 功能並修改標準函式庫的原始碼。標準函式庫依賴關係預設為隱式，如同今日，但在啟用 Cargo 功能時會明確撰寫。它還旨在穩定 target-spec-json 格式，並允許在穩定工具鏈上啟用「穩定的」Cargo 功能，因此提議引入穩定和不穩定 Cargo 功能的概念。

[rfcs#2663] 收到了很多回饋，這主要源於它非常高層次，包含許多大型未解決問題和留給實作者解決的細節。例如，它提議引入穩定和不穩定 Cargo 功能的概念，但沒有進一步說明，將其留作實作細節。儘管如此，該提案在更清晰地闡明 build-std 可以追求的潛在使用者體驗方面很有價值，提供的回饋也被納入了下述的 [wg-cargo-std-aware] 工作中。

### [wg-cargo-std-aware]（2019 年至今）
[wg-cargo-std-aware-2019-]: #wg-cargo-std-aware-2019-

[rfcs#2663] 展示了對能夠（重新）建置標準函式庫的機制的需求，回饋也顯示這是一個複雜的棘手問題，因此在 2019 年，[wg-cargo-std-aware] 儲存庫被創建，以組織相關工作並探討 build-std 涉及的問題。

[wg-cargo-std-aware] 導致了 Cargo 中當前不穩定的 `-Zbuild-std` 實作，在下面的[*實作摘要*小節][implementation-summary]中有詳細描述。

wg-cargo-std-aware 儲存庫中的議題大致可以分為七個類別：

1. **探索標準函式庫的動機和使用情境**

   [wg-cargo-std-aware] 儲存庫中記錄了少數動機，對應於早期 RFC 和提案中提出的動機：

   - 以自訂設定檔設定建置 ([wg-cargo-std-aware#2])
   - 為不受支援的目標平台建置 ([wg-cargo-std-aware#3])
   - 以不同 Cargo 功能建置 ([wg-cargo-std-aware#4])
   - 替換標準函式庫的來源 ([wg-cargo-std-aware#7])
   - 在 bootstrap/rustbuild 中使用 build-std ([wg-cargo-std-aware#19])
   - 改善 `no_std` 二進位專案的使用者體驗 ([wg-cargo-std-aware#36])

   這些都相當顯而易見，或在上面的先前 RFC/提案摘要中有所描述，或在本 RFC 的[*動機*][motivation]小節中有所描述。

2. **Cargo 子命令對 build-std 的支援**

   Cargo 有各種子命令，在與 build-std 一起使用時需要一些思考和考慮。創建了少數議題來追蹤這些，大多數幾乎沒有收到討論：[`cargo metadata`][wg-cargo-std-aware#20]、[`cargo clean`][wg-cargo-std-aware#21]、[`cargo pkgid`][wg-cargo-std-aware#24] 和 [`-p` 旗標][wg-cargo-std-aware#26]。

   [`cargo fetch`][wg-cargo-std-aware#22] 與 build-std 有相當直觀的互動——`cargo fetch` 也應該獲取標準函式庫的任何依賴關係——這已在 [cargo#10129] 中實作。

   [`--build-plan` 旗標][wg-cargo-std-aware#45] 不支援 build-std，其議題沒有收到很多討論，但此旗標整體的未來似乎不確定。

   [`cargo vendor`][wg-cargo-std-aware#23] 收到了很多討論。Vendor 標準函式庫是可取的（與任何 vendor 的原因相同），但會在使用 vendor 的標準函式庫時將使用者鎖定到特定版本的工具鏈。然而，如果 `rust-src` 元件包含已 vendor 的依賴關係，則 `cargo vendor` 就不需要支援 build-std，使用者也能獲得相同的優勢。

   Vendor 的標準函式庫依賴關係曾以一種臨時的方式實作（在標準函式庫擁有自己的工作空間之前是必要的），但後來因錯誤而被還原。自標準函式庫擁有自己的工作空間以來，沒有嘗試重新實作 vendor。

3. **標準函式庫的依賴關係**

   標準函式庫有少數依賴關係，由於需要可用的 C 工具鏈或特殊處理，可能會給 build-std 帶來挑戰。

   [`libbacktrace`][wg-cargo-std-aware#16] 過去需要 C 編譯器來建置 `backtrace-sys`，但現在內部使用 `gimli`。

   [`compiler_builtins`][wg-cargo-std-aware#15] 有一個 `c` 功能，使用某些更優化的 C 版本內建函式。這被預先建置的標準函式庫使用，如果 build-std 不使用，可能會成為差異點。`compiler-builtins/c` 可能對程式碼品質和建置大小有重大影響。它還有一個 `mem` 功能，為沒有 `std` 且沒有 `libc` 提供這些符號的平台提供符號（`memcpy` 等）。`compiler_builtins` 還使用大量編譯單元建置，強制每個函式進入不同的單元，避免無意間引入與系統 `libgcc` 中符號衝突的符號。

   [`unwind`][wg-cargo-std-aware#29] 連結到系統版本的 libunwind。啟用 `llvm-libunwind` 功能、`-Clink-self-contained` 或 `-Ctarget-feature=+crt-static` 將靜態連結到目標平台標準函式庫元件中預先建置的 `libunwind`（如果存在）。

   [Sanitizer][wg-cargo-std-aware#17] 啟用時需要 sanitizer 執行時期。這些目前由 bootstrap 建置，是 LLVM 的一部分。

4. **設計考量**

   [wg-cargo-std-aware] 儲存庫中討論了許多設計考量：

   [wg-cargo-std-aware#5] 探討了如何/是否應該聲明對標準函式庫的依賴關係。該議題聲稱使用者應該需要選擇啟用 build-std，支援替代標準函式庫實作，以及 Cargo 需要能夠為所有依賴關係向 rustc 傳遞 `--extern`。

   如何處理多個依賴關係都聲明對標準函式庫的依賴，這是一個開放問題。有一種傾向是統一標準函式庫依賴關係（這些沒有版本的概念，所以只需聯集所有功能）。

   對於在明確依賴標準函式庫和隱式依賴之間如何取得平衡，或者預先建置性是否應該向使用者呈現，沒有達成共識。

   [wg-cargo-std-aware#6] 認為，如果 target-spec-json 可以在穩定版 build-std 中使用，它將實際上成為穩定的。雖然今天在穩定版本上可以使用 `--target=custom.json`，但實際上需要 build-std，因此需要 nightly 工具鏈。由於 build-std 允許在穩定版本上使用自訂目標平台，這實際上會比目前存在更大程度地承諾當前自訂目標平台的穩定性，並值得做出明確決定。

   [wg-cargo-std-aware#8] 強調更可移植的標準函式庫對 build-std 有益（即可以在任何目標平台上建置的 `std`），但使標準函式庫更可移植不一定在 build-std 的範疇內。

   [wg-cargo-std-aware#11] 調查了 build-std 如何獲取標準函式庫原始碼。rustup 可以下載 `rust-src`，但有一種偏好是不要求 rustup。Cargo 可以有合理的預設探測位置，這些位置可以被發行版使用，並且包含 rustup 放置 `rust-src` 的位置。

   [wg-cargo-std-aware#12] 得出結論，標準函式庫的 `Cargo.lock` 需要被遵守，以便專案能夠保證標準函式庫與專案當前的測試相容。

   [wg-cargo-std-aware#13] 探討了如何確定標準函式庫的預設 cfg 值集合。這目前由 bootstrap 計算。這可以在短期內在 Cargo 中複製、透過某些設定向 build-std 公開，或要求使用者明確聲明它們。

   [wg-cargo-std-aware#14] 研究了 bootstrap 傳遞給編譯器的額外 rustc 旗標和環境變數。[一則評論中][wg-cargo-std-aware#14-review]發布了 bootstrap 和 build-std 的編譯旗標比較。沒有提出解決方案，只是它可能需要類似 [wg-cargo-std-aware#13] 的機制。

   [wg-cargo-std-aware#29] 試圖確定如何支援不同的 panic 策略。Cargo 應該使用設定檔來決定使用什麼嗎？它如何知道要使用哪個 panic 策略 crate？有人認為 Cargo 應該透明地運作——如果使用者設定了不同的 panic 策略，則觸發重新建置。

   [wg-cargo-std-aware#30] 發現某些目標平台在 bootstrap 中有特殊處理，這需要在 build-std 中複製。可以將目標平台列入白名單或黑名單，以避免最初必須解決此問題。

   [wg-cargo-std-aware#38] 認為強制鎖定標準函式庫是可取的，對此沒有異議。這在 build-std 不使用磁碟上的 `Cargo.lock` 時更為相關。

   [wg-cargo-std-aware#39] 探討了 build-std 與公開/私有依賴關係（[rfcs#3516]）之間的互動。標準函式庫應該始終是公開的嗎？沒有提出解決方案，只是如果在 `Cargo.toml` 中定義，標準函式庫可能會繼承其中的預設值。

   [wg-cargo-std-aware#43] 調查了 build-std UX 的選項。`-Zbuild-std` 旗標體驗不佳，因為它需要添加到每次調用，且幾乎沒有擴展點。使用 build-std 最初應該是一個不穩定功能。有人認為 build-std 應該是透明的，在 Cargo 確定必要時自動發生。有人擔心這可能觸發得太頻繁，且它只應在 ABI 修改旗標的情況下自動發生。

   [wg-cargo-std-aware#46] 觀察到某些目標平台連結了特殊目標檔案（例如 musl 上的 `crt1.o`），而 build-std 需要在不硬編碼目標特定邏輯的情況下處理這些問題。沒有結論，但 `-Clink-self-contained` 可能有所幫助。

   [wg-cargo-std-aware#47] 討論如何處理通常附帶不同連結器的目標平台（例如 `rust-lld` 或 `gcc`）。`rust-lld` 現在預設發布，減少了其潛在影響，但它是透過 sysroot 發現的，因此如果被停用，需要透過另一種機制來找到它。

   [wg-cargo-std-aware#50] 認為應該考慮對建置探針的影響，後來被關閉，因為 t-cargo 不想支援建置探針。

   [wg-cargo-std-aware#51] 計劃移除 `rustc-dep-of-std`，指出如果採用對標準函式庫的明確依賴關係，此功能的需求可能變得多餘。

   [wg-cargo-std-aware#68] 注意到 `profiler_builtins` 需要在 `core` 之後編譯（即 `core` 不能與分析一起編譯）。對此的錯誤訊息已得到改善，但否則沒有評論。自議題提交以來，這已發生變化，因為 `profiler_builtins` 現在是一個 `#![no_core]` crate。

   [wg-cargo-std-aware#85] 認為 [rust-lang/rust] 和 [rust-lang/cargo] 儲存庫之間必須有一個刻意的測試策略，以確保沒有損壞。可以使用 `rust-toolstate`，但它不是很好。或者，Cargo 可以成為 [rust-lang/rust] 的一個 [JOSH] 子樹。

   [wg-cargo-std-aware#86] 提議最初 build-std 支援的目標平台集合應該有所限制，以進一步縮小範疇並限制接觸更棘手問題的可能性。

   [wg-cargo-std-aware#88] 報告 `cargo doc -Zbuild-std` 不會生成到標準函式庫的連結。Cargo 不認為標準函式庫來自 crates.io，而 bootstrap 不參與傳遞 `-Zcrate-attr="doc(html_root_url=..)"` 像預先建置標準函式庫那樣。

   [wg-cargo-std-aware#90] 詢問 `restricted_std` 應如何適用於自訂目標平台。`restricted_std` 基於 `target_os` 值觸發，這意味著它將適用於某些自訂目標平台但不是其他。build-std 需要確定哪些保證是可取的/預期的。當前實作希望接受與預設略有修改的目標規格，而完全新的目標規格則觸發 `restricted_std`。

   [wg-cargo-std-aware#92] 建議某些目標平台可以被設為「不穩定」，因此僅在 nightly 上支援 build-std。這迫使這些目標平台的使用者使用 nightly，在那裡他們將更頻繁地收到針對其目標平台的修復。這也將允許在為主流目標平台啟用穩定化的同時，對 build-std 進行更多實驗。

5. **實作考量**
   這些不會在本摘要中討論，請參閱[實作摘要][implementation-summary]或[文獻回顧的相關小節][appendix-impl]以獲取更多詳細資訊。

6. **編譯器或標準函式庫中的錯誤**
   這些與本摘要關係不大，請參閱[文獻回顧的相關小節][appendix-bugs]以獲取更多詳細資訊。

7. **狹義應用於 build-std 的 Cargo 功能請求**
   這些與本摘要關係不大，請參閱[文獻回顧的相關小節][appendix-cargo-feats]以獲取更多詳細資訊。

大約自 2020 年起，[wg-cargo-std-aware] 儲存庫的活動大幅減少，此後與 build-std 相關的重大進展也未曾出現。

#### 實作摘要
[implementation-summary]: #implementation-summary

*與實作相關的議題、pull request 和討論的詳盡回顧可在[文獻回顧的相關小節][appendix-impl]中找到。*

自 2019 年 8 月起，Cargo 中就有了 build-std 的不穩定實驗性實作（[wg-cargo-std-aware#10]/[cargo#7216]）。

[cargo#7216] 為 Cargo 添加了 [`-Zbuild-std`][build-std] 旗標。`-Zbuild-std` 重新建置標準函式庫 crate，rustc 然後使用這些 crate 而不是 sysroot 中預先建置的標準函式庫。

最初，`-Zbuild-std` 預設始終建置 `std`。自 [rust#122305] 中向目標元資料添加 `std` 欄位以來，Cargo 僅在 `metadata.std` 為 true 時才預設建置 `std`。

如果正在建置 `std` 且使用預設測試框架運行測試，也會建置 `test`。

可選地，使用者可以提供要建置的 crate 列表，但這旨在作為繞過錯誤的緊急出口——旗標的引數是不穩定的，因為組成標準函式庫的 crate 名稱是不穩定的。

Cargo 有一個硬編碼的列表，說明給定使用者請求的 crate 需要添加哪些依賴關係（即 `std` 意味著建置 `core`、`alloc`、`compiler_builtins` 等）。使用者通常會手動指定 `panic_abort` crate。

最初，`-Zbuild-std` 要求提供 `--target`（[wg-cargo-std-aware#25]），以強制 Cargo 為主機和目標使用不同的 sysroot，但此限制後來被解決了（[cargo#14317]）。

第二個旗標 [`-Zbuild-std-features`][build-std-features] 在 [cargo#8490] 中被添加，允許覆蓋標準函式庫的預設 Cargo 功能。與 `-Zbuild-std` 的引數一樣，此旗標接受的值本質上是不穩定的，因為函式庫團隊未承諾任何標準函式庫的 Cargo 功能是穩定的。功能在 `sysroot` crate 上啟用，並透過標準函式庫的 crate 圖向下傳播（例如 `compiler-builtins-mem` 是 `sysroot`、`std`、`alloc` 和 `core` 中的一個功能，直到 `compiler_builtins`）。

build-std 從 `rust-src` rustup 元件獲取標準函式庫的原始碼。這不是自動發生的，使用者必須自行確保元件已被下載。`rust-src` 依賴關係中僅包含來自 [rust-lang/rust] 儲存庫的標準函式庫 crate（即不包含 crates.io 的依賴關係）。

當傳遞了 `-Zbuild-std` 時，Cargo 會根據 `rust-src` 元件中的 `Cargo.{toml,lock}` 為標準函式庫創建第二個工作空間。最初這是一個記憶體中的工作空間，在標準函式庫擁有可以獨立使用的獨立工作空間之前（[rust#128534]/[cargo#14358]）。然後此工作空間被單獨解析，解析結果與使用者的解析結果合併，以產生一個依賴圖，包含要建置的項目，使用者的 crate 依賴於標準函式庫的 crate。還做了一些額外工作來對圖中的 crate 進行去重，然後此 crate 圖像往常一樣用於驅動工作（通常是 rustc 調用）。這種方式允許建置時並行性和兩個獨立解析之間的 crate 共享，但確實涉及 build-std 特定的邏輯，在單元生成的內部和周圍，與 Cargo 的其他部分非常不同（[wg-cargo-std-aware#64]）。

將標準函式庫與使用者的 crate 分開解析有助於保證使用了與預先建置標準函式庫完全相同的依賴關係版本，這是一個關鍵約束（[wg-cargo-std-aware#12]）。鎖定標準函式庫也有所幫助（[wg-cargo-std-aware#38]）。這樣做的結果是，每個 Cargo 子命令（例如 `cargo metadata`）都需要實作 build-std 的特殊支援，但這可能是可取的。

標準函式庫 crate 被視為非本地套件，因此不會以增量編譯或 dep-info 指紋追蹤進行編譯，任何警告也將被靜默。

build-std 使用 `--extern noprelude:$crate` 向 rustc 提供新建置的標準函式庫依賴關係。`noprelude` 在 [rust#67074] 中被添加，以支援 build-std 並確保從 sysroot 載入和使用 `--extern` 是等效的（[wg-cargo-std-aware#40]）。在添加 `noprelude` 之前，build-std 曾短暫地創建新的 sysroot 並使用那些而不是 `--extern`（[cargo#7421]）。如果使用者使用，rustc 仍然可能嘗試從 sysroot 載入 crate，這目前是令人困惑的「重複語言項」錯誤的常見來源（因為使用者最終會有 build-std `core` 和 sysroot `core` 相互衝突）。

像建置腳本和 `proc_macro` crate 這樣的主機依賴關係使用 sysroot 中現有的預先建置標準函式庫，因此 Cargo 不會向這些傳遞 `--extern`。

不支援對標準函式庫的修改。雖然 build-std 沒有機制來偵測或阻止對 `rust-src` 內容的修改，但不會自動觸發重新建置。使用者無法透過其 `Cargo.toml` 的 `[patch]` 小節來覆蓋標準函式庫工作空間中的依賴關係。

為了簡化 Cargo 中的 build-std，build-std 希望能夠始終建置 `std`，這透過在 `std` 的[平台抽象層中使用 `unsupported` 模組][std-unsupported]以及 `restricted_std` 來實現。`std` 在其 [`build.rs`][std-build.rs] 中檢查不受支援的目標平台，並套用 `restricted_std` cfg，對於不受支援的目標平台，這將標準函式庫標記為不穩定。

使用者可以在其 crate 中啟用 `restricted_std` 功能。此機制已被注意到令人困惑（[wg-cargo-std-aware#87]），且存在使用者無法代表依賴關係選擇啟用此功能的問題（[wg-cargo-std-aware#69]）。

初始實作不包括在許多 Cargo 子命令中對 build-std 的支援，包括 `metadata`、`clean`、`vendor`、`pkgid` 和各種命令的 `-p` 選項。對 `cargo fetch` 的支援已在 [cargo#10129] 中實作。

### `no_std` 可用性
[no_std-usability]: #no_std-usability

還有一些與 `no_std` crate 可用性相關的問題：

- `no_std` crate 的可發現性很困難，混合使用了類別（`no-std`）和關鍵字（`nostd`/`no_std`），且 `no_std` crate 並未一致使用（[crates.io#7306]）。

- `no_std` crate 可能意外且輕易地依賴使用 `std` 的 crate，這可能導致某些目標平台上的建置失敗（[cargo#8798]）。

### 相關工作
[related-work]: #related-work

有各種進行中的工作、想法、RFC 或草稿說明，描述與 build-std 相關或對 build-std 有益的功能：

- **[不透明依賴關係][Opaque dependencies]**，[epage]，2025 年 5 月
  - 引入了不透明依賴關係的概念，其具有自己的 `Cargo.lock`、`RUSTFLAGS` 和 `profile`
  - 不透明依賴關係可以實現各種建置時效能改進：
    - 快取——依賴關係版本的差異可能導致每個依賴 crate 的唯一實例
    - 預先建置二進位——可以利用給定不透明依賴關係的預先建置產物
      - 例如標準函式庫分發的 `rlib`
    - 僅 MIR/跨 crate 惰性編譯——小型依賴關係可以惰性建置，較大的依賴關係建置一次
    - 優化依賴關係——依賴關係在除錯時可能不需要，可以始終被優化

## 動機
[motivation]: #motivation

> [!IMPORTANT]
>
> 本節列出了與 build-std 相關的所有動機，但並非所有這些使用情境都將由本專案目標解決。
>
> 未被解決的動機仍在此提及，以便審閱者對 build-std 長期以來所期望和未期望的內容有更完整的認識。

雖然預先建置的標準函式庫已足以應付大多數 Rust 使用者的需求，但有各種使用情境需要重新建置標準函式庫的能力。

1. **不依賴不穩定緊急出口建置標準函式庫**

    - 雖然與 build-std 作為功能的核心相切，但像 Rust for Linux 這樣的專案希望能夠使用穩定工具鏈建置標準函式庫中的 crate，而不依賴 Rust 專案不鼓勵使用的緊急出口，如 `RUSTC_BOOTSTRAP`。

        - 支援這一點相對簡單，因此將其納入

        - Cargo 的 build-std 實作應該能夠重用為解決此問題而設計的任何機制

2. **建置未針對目標平台發布的標準函式庫 crate**

    - 對 `std` 支援有限的目標平台可能希望使用可以工作但未由專案發布的標準函式庫子集（例如 `x86_64-unknown-none` 上的 `std`）

3. **在第三層目標平台上使用標準函式庫**

    - 對於未發布預先建置 std 的第三層目標平台，沒有穩定的使用標準函式庫的機制

    - 雖然這些目標平台通常不支援 `std` crate，但它們應該能夠使用 `core`

    - 這些使用者被迫使用 nightly 和不穩定的 `-Zbuild-std` 功能，或像 [cargo-xbuild]（前身為 [xargo]）這樣的第三方工具

4. **解除對 ABI 修改編譯器旗標穩定化的阻擋**

    - 任何改變 ABI 的編譯器旗標目前都無法被穩定化，因為它們會立即與預先建置的標準函式庫不匹配

        - 若沒有使用這些旗標重新建置標準函式庫的能力，即使穩定化，也無法有效且安全地使用它們

    - 修改 ABI 的旗標被指定為目標修飾符（[rfcs#3716]/[rust#136966]），要求對所有編譯單元傳遞相同的旗標值

        - 需要在整個 crate 圖中設定以維持某些屬性的旗標（即增強的安全性）也是目標修飾符

        - 例如：sanitizer、控制流完整性、`-Zfixed-x18` 等

5. **以不同 codegen 旗標或設定檔重新建置標準函式庫** ([wg-cargo-std-aware#2])

    - 嵌入式使用者需要針對大小進行激進優化，由於其目標平台上可用的有限空間，這可以在 Cargo 中透過在其設定檔中設定 `opt-level = s/z` 和 `panic = "abort"` 來實現。然而，這些設定不會應用於預先建置的標準函式庫

    - 類似地，在部署到已知環境時，使用 `target-cpu` 或 `target-feature` 可以改善程式碼生成的效能，或允許使用比目標基準提供的更新的硬體功能。如上所述，這些設定不會應用於預先建置的標準函式庫

    - 雖然預先建置的標準函式庫透過設定 `debuginfo=1` 來支援除錯而不損害大小和效能，但這並不理想，以 dev 設定檔建置標準函式庫將提供更好的除錯體驗

以下使用情境目前未計劃作為本專案目標的一部分，但可以透過後續 RFC 支援（本目標中提議的任何 RFC 都將嘗試確保它們作為未來可能性保持可行）：

1. **在自訂目標平台上使用標準函式庫**

    - 對於自訂目標平台（使用 target-spec-json），沒有穩定的使用標準函式庫的機制

    - 像第三層目標平台一樣，這些目標平台通常只支援 `core`，今天被迫使用 nightly

2. **為標準函式庫啟用 Cargo 功能** ([wg-cargo-std-aware#4])

    - 有機會從標準函式庫公開對某些 Rust 使用者子集有用的 Cargo 功能

        - 例如，嵌入式使用者可能希望啟用 `optimize_for_size` 或停用 `backtrace` 以減少二進位大小

3. **朝向在穩定工具鏈上使用 miri 的進展**

    - miri 的限制之一是它需要以特定編譯器旗標建置標準函式庫，這對於預先建置的標準函式庫來說是不合適的，這是 miri 依賴 nightly 使用 [rustc-build-sysroot] 建置其自己的 sysroot 的部分原因

某些使用情境不太可能被本專案所支援，除非提出新的和令人信服的使用情境，因此本專案目標可能做出使這些動機在未來更難解決的決策：

1. **修改標準函式庫的原始碼** ([wg-cargo-std-aware#7])

    - 某些平台需要大幅修改的標準函式庫，這不適合上游，例如 [Apache 的 SGX SDK][sgx]，它用針對自訂 `x86_64-unknown-linux-sgx` 目標的 fork 或自訂 crate 替換了一些標準函式庫和生態系統 crate

    - 類似地，某些第三層目標平台可能希望修補標準函式庫的依賴關係以添加或改善對目標的支援

    - 如果提供了進行此類標準函式庫修改的穩定機制，這將限制未來標準函式庫的開發。這些修改最好透過維護標準函式庫的 fork 來嘗試。

2. **廢棄 sysroot 的概念**

    - 早期的 build-std 提案部分是出於希望廢棄 sysroot 概念的動機。

      - 這在維持向後相容性的同時具有挑戰性，特別是對於不使用 Cargo 且假設 rustc 可以在 sysroot 中找到標準函式庫的使用者。移除 sysroot 對 Rust 的終端使用者本身沒有任何優勢。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

這些理由與替代方案適用於整個 build-std 提案：

### 為何有理由小節？
[rationale-rationale]: #why-have-rationale-sections

獨立的理由小節透過讓 RFC 的提案小節不被打斷或偏題而更易讀。

↩ [*術語*][terminology]

### 為何不什麼都不做？
[rationale-why-not-do-nothing]: #why-not-do-nothing

重建標準函式庫的支援是 Rust 社群部分成員長期提出的功能請求，也阻擋了一些專案團隊的工作（例如編譯器團隊中的 sanitizer 和分支保護等）。無所作為將迫使這些使用者無限期地留在 nightly 並依賴不穩定的 `-Zbuild-std` 旗標。可追溯到語言首次穩定發布的 RFC 和討論，展示了 build-std 作為需求的持久性。

### build-std 不應該是 rustup 的一部分嗎？
[rationale-in-rustup]: #shouldnt-build-std-be-part-of-rustup

build-std 實際上是在創建一個具有自訂標準函式庫的新 sysroot。作為 Rust 工具鏈管理器的 rustup 有現有的機制來創建和維護 sysroot，如果它可以調用 Cargo 來建置標準函式庫，它就可以從 `rust-src` 元件的建置中創建新的工具鏈。rustup 將以與 Cargo 調用其之後的抽象層工具（rustc）相同的方式，調用下一個抽象層的工具（Cargo）。

創建了這個想法的簡短原型，並[起草了一份簡短的設計文件][why-not-rustup]，然後得出結論認為這是不可能的。透過 Cargo 的產物依賴關係，可能希望以不同的標準函式庫建置，如果 rustup 為每個自訂標準函式庫創建不同的工具鏈，Cargo 需要了解這些以在它們之間切換，這是不可能的（並且在某種程度上違反了層次結構）。也不清楚 Cargo 如何為建置腳本和程式性巨集找到並使用未自訂的主機 sysroot。此外，rustup 對 sysroot 和工具鏈的了解僅限於其解壓縮的存檔——讓它成為建置系統的一部分並非易事，特別是考慮到它使用與 Cargo、Rust 和標準函式庫不同的版本控制系統。

[build-std project goal]: https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html

[rfcs#3874]: https://github.com/rust-lang/rfcs/pull/3874
[rfcs#3874-proposal]: https://github.com/davidtwco/rfcs/blob/build-std-part-two-always/text/3874-build-std-always.md#proposal
[rfcs#3874-rationale-and-alternatives]: https://github.com/davidtwco/rfcs/blob/build-std-part-two-always/text/3874-build-std-always.md#rationale-and-alternatives
[rfcs#3874-unresolved-questions]: https://github.com/davidtwco/rfcs/blob/build-std-part-two-always/text/3874-build-std-always.md#unresolved-questions
[rfcs#3874-future-possibilities]: https://github.com/davidtwco/rfcs/blob/build-std-part-two-always/text/3874-build-std-always.md#future-possibilities
[rfcs#3874-summary]: https://github.com/davidtwco/rfcs/blob/build-std-part-two-always/text/3874-build-std-always.md#summary-of-proposed-changes
[rfcs#3875]: https://github.com/rust-lang/rfcs/pull/3875
[rfcs#3875-proposal]: https://github.com/davidtwco/rfcs/blob/build-std-part-three-explicit-dependencies/text/3875-build-std-explicit-dependencies.md#proposal
[rfcs#3875-rationale-and-alternatives]: https://github.com/davidtwco/rfcs/blob/build-std-part-three-explicit-dependencies/text/3875-build-std-explicit-dependencies.md#rationale-and-alternatives
[rfcs#3875-unresolved-questions]: https://github.com/davidtwco/rfcs/blob/build-std-part-three-explicit-dependencies/text/3875-build-std-explicit-dependencies.md#unresolved-questions
[rfcs#3875-future-possibilities]: https://github.com/davidtwco/rfcs/blob/build-std-part-three-explicit-dependencies/text/3875-build-std-explicit-dependencies.md#future-possibilities

[davidtwco]: https://github.com/davidtwco
[adamgemmell]: https://github.com/adamgemmell
[amanieu]: https://github.com/Amanieu
[ehuss]: https://github.com/ehuss
[epage]: https://github.com/epage
[fee1-dead]: https://github.com/fee1-dead
[jacobbramley]: https://github.com/jacobbramley
[jamesmunns]: https://github.com/JamesMunns
[jieyouxu]: https://github.com/jieyouxu
[joshtriplett]: https://github.com/joshtriplett
[kobzol]: https://github.com/kobzol
[lawngnome]: https://github.com/LawnGnome
[mati865]: https://github.com/mati865
[petrochenkov]: https://github.com/petrochenkov
[simulacrum]: https://github.com/simulacrum
[thejpster]: https://github.com/thejpster
[tomassedovic]: https://github.com/tomassedovic
[turbo87]: https://github.com/Turbo87
[weihanglo]: https://github.com/weihanglo
[wesleywiser]: https://github.com/wesleywiser
[Ericson2314]: https://github.com/Ericson2314

[appendix]: https://hackmd.io/@davidtwco/BJG0jgZkbl
[appendix-impl]: https://hackmd.io/@davidtwco/BJG0jgZkbl#implementation
[appendix-bugs]: https://hackmd.io/@davidtwco/BJG0jgZkbl#bugs-in-the-compiler-or-standard-library
[appendix-cargo-feats]: https://hackmd.io/@davidtwco/BJG0jgZkbl#cargo-feature-requests-narrowly-applied-to-build-std

[why-not-rustup]: https://hackmd.io/@davidtwco/rkYRlKv_1x
[Opaque dependencies]: https://hackmd.io/@epage/ByGfPtRell

[JOSH]: https://josh-project.github.io/josh/intro.html
[panic-abort]: https://crates.io/crates/panic-abort
[panic-halt]: https://crates.io/crates/panic-halt
[panic-itm]: https://crates.io/crates/panic-itm
[panic-semihosting]: https://crates.io/crates/panic-semihosting
[rust-lang/cargo]: https://github.com/rust-lang/cargo
[rust-lang/crates.io-index]: https://github.com/rust-lang/crates.io-index
[rust-lang/rust]: https://github.com/rust-lang/rust
[sgx]: https://github.com/apache/incubator-teaclave-sgx-sdk
[wg-cargo-std-aware]: https://github.com/rust-lang/wg-cargo-std-aware
[cargo-xbuild]: https://github.com/rust-osdev/cargo-xbuild
[xargo]: https://github.com/japaric/xargo
[rustc-build-sysroot]: https://github.com/ralfjung/rustc-build-sysroot

[build-std]: https://doc.rust-lang.org/cargo/reference/unstable.html#build-std
[build-std-features]: https://doc.rust-lang.org/cargo/reference/unstable.html#build-std-features
[bootstrap-features-logic]: https://github.com/rust-lang/rust/blob/00b526212bbdd68872d6f964fcc9a14a66c36fd8/src/bootstrap/src/lib.rs#L732
[bootstrap-features-toml]: https://github.com/rust-lang/rust/blob/00b526212bbdd68872d6f964fcc9a14a66c36fd8/bootstrap.example.toml#L816
[bootstrap-sanitizers]: https://github.com/rust-lang/rust/blob/d13a431a6cc69cd65efe7c3eb7808251d6fd7a46/bootstrap.example.toml#L388
[cargo-docs-registry]: https://doc.rust-lang.org/nightly/nightly-rustc/cargo/sources/registry/index.html
[cargo-json-schema]: https://doc.rust-lang.org/cargo/reference/registry-index.html#json-schema
[conditional-compilation-config-options]: https://doc.rust-lang.org/reference/conditional-compilation.html#set-configuration-options
[embed-rs-cargo-toml]: https://github.com/embed-rs/stm32f7-discovery/blob/e2bf713263791c028c2a897f2eb1830d7f09eceb/Cargo.toml#L21
[platform-support]: https://doc.rust-lang.org/nightly/rustc/platform-support.html
[std-build.rs]: https://github.com/rust-lang/rust/blob/f315e6145802e091ff9fceab6db627a4b4ec2b86/library/std/build.rs#L17
[std-unsupported]: https://github.com/rust-lang/rust/blob/f768dc01da9a681716724418ccf64ce55bd396c5/library/std/src/sys/pal/mod.rs#L68-L69
[target-tier-policy]: https://doc.rust-lang.org/nightly/rustc/target-tier-policy.html

[cargo#10129]: https://github.com/rust-lang/cargo/pull/10129
[cargo#14317]: https://github.com/rust-lang/cargo/pull/14317
[cargo#14358]: https://github.com/rust-lang/cargo/pull/14358
[cargo#4959]: https://github.com/rust-lang/cargo/issues/4959
[cargo#7216]: https://github.com/rust-lang/cargo/pull/7216
[cargo#7421]: https://github.com/rust-lang/cargo/pull/7421
[cargo#8490]: https://github.com/rust-lang/cargo/pull/8490
[cargo#8798]: https://github.com/rust-lang/cargo/issues/8798
[crates.io#7306]: https://github.com/rust-lang/crates.io/pull/7306
[rfcs#1133]: https://github.com/rust-lang/rfcs/pull/1133
[rfcs#2663]: https://github.com/rust-lang/rfcs/pull/2663
[rfcs#3516]: https://rust-lang.github.io/rfcs/3516-public-private-dependencies.html
[rfcs#3716]: https://rust-lang.github.io/rfcs/3716-target-modifiers.html
[rust#44663]: https://github.com/rust-lang/rust/issues/44663
[rust#46439]: https://github.com/rust-lang/rust/pull/46439
[rust#71009]: https://github.com/rust-lang/rust/issues/71009
[rust#67074]: https://github.com/rust-lang/rust/issues/67074
[rust#122305]: https://github.com/rust-lang/rust/pull/122305
[rust#128534]: https://github.com/rust-lang/rust/pull/128534
[rust#136966]: https://github.com/rust-lang/rust/issues/136966

[wg-cargo-std-aware#2]: https://github.com/rust-lang/wg-cargo-std-aware/issues/2
[wg-cargo-std-aware#3]: https://github.com/rust-lang/wg-cargo-std-aware/issues/3
[wg-cargo-std-aware#4]: https://github.com/rust-lang/wg-cargo-std-aware/issues/4
[wg-cargo-std-aware#5]: https://github.com/rust-lang/wg-cargo-std-aware/issues/5
[wg-cargo-std-aware#6]: https://github.com/rust-lang/wg-cargo-std-aware/issues/6
[wg-cargo-std-aware#7]: https://github.com/rust-lang/wg-cargo-std-aware/issues/7
[wg-cargo-std-aware#8]: https://github.com/rust-lang/wg-cargo-std-aware/issues/8
[wg-cargo-std-aware#10]: https://github.com/rust-lang/wg-cargo-std-aware/issues/10
[wg-cargo-std-aware#11]: https://github.com/rust-lang/wg-cargo-std-aware/issues/11
[wg-cargo-std-aware#12]: https://github.com/rust-lang/wg-cargo-std-aware/issues/12
[wg-cargo-std-aware#13]: https://github.com/rust-lang/wg-cargo-std-aware/issues/13
[wg-cargo-std-aware#14-review]: https://github.com/rust-lang/wg-cargo-std-aware/issues/14#issuecomment-2315878717
[wg-cargo-std-aware#14]: https://github.com/rust-lang/wg-cargo-std-aware/issues/14
[wg-cargo-std-aware#15]: https://github.com/rust-lang/wg-cargo-std-aware/issues/15
[wg-cargo-std-aware#16]: https://github.com/rust-lang/wg-cargo-std-aware/issues/16
[wg-cargo-std-aware#17]: https://github.com/rust-lang/wg-cargo-std-aware/issues/17
[wg-cargo-std-aware#19]: https://github.com/rust-lang/wg-cargo-std-aware/issues/19
[wg-cargo-std-aware#20]: https://github.com/rust-lang/wg-cargo-std-aware/issues/20
[wg-cargo-std-aware#21]: https://github.com/rust-lang/wg-cargo-std-aware/issues/21
[wg-cargo-std-aware#22]: https://github.com/rust-lang/wg-cargo-std-aware/issues/22
[wg-cargo-std-aware#23]: https://github.com/rust-lang/wg-cargo-std-aware/issues/23
[wg-cargo-std-aware#24]: https://github.com/rust-lang/wg-cargo-std-aware/issues/24
[wg-cargo-std-aware#25]: https://github.com/rust-lang/wg-cargo-std-aware/issues/25
[wg-cargo-std-aware#26]: https://github.com/rust-lang/wg-cargo-std-aware/issues/26
[wg-cargo-std-aware#29]: https://github.com/rust-lang/wg-cargo-std-aware/issues/29
[wg-cargo-std-aware#30]: https://github.com/rust-lang/wg-cargo-std-aware/issues/30
[wg-cargo-std-aware#36]: https://github.com/rust-lang/wg-cargo-std-aware/issues/36
[wg-cargo-std-aware#38]: https://github.com/rust-lang/wg-cargo-std-aware/issues/38
[wg-cargo-std-aware#39]: https://github.com/rust-lang/wg-cargo-std-aware/issues/39
[wg-cargo-std-aware#40]: https://github.com/rust-lang/wg-cargo-std-aware/issues/40
[wg-cargo-std-aware#43]: https://github.com/rust-lang/wg-cargo-std-aware/issues/43
[wg-cargo-std-aware#45]: https://github.com/rust-lang/wg-cargo-std-aware/issues/45
[wg-cargo-std-aware#46]: https://github.com/rust-lang/wg-cargo-std-aware/issues/46
[wg-cargo-std-aware#47]: https://github.com/rust-lang/wg-cargo-std-aware/issues/47
[wg-cargo-std-aware#50]: https://github.com/rust-lang/wg-cargo-std-aware/issues/50
[wg-cargo-std-aware#51]: https://github.com/rust-lang/wg-cargo-std-aware/issues/51
[wg-cargo-std-aware#64]: https://github.com/rust-lang/wg-cargo-std-aware/issues/64
[wg-cargo-std-aware#68]: https://github.com/rust-lang/wg-cargo-std-aware/issues/68
[wg-cargo-std-aware#69]: https://github.com/rust-lang/wg-cargo-std-aware/issues/69
[wg-cargo-std-aware#85]: https://github.com/rust-lang/wg-cargo-std-aware/issues/85
[wg-cargo-std-aware#86]: https://github.com/rust-lang/wg-cargo-std-aware/issues/86
[wg-cargo-std-aware#87]: https://github.com/rust-lang/wg-cargo-std-aware/issues/87
[wg-cargo-std-aware#88]: https://github.com/rust-lang/wg-cargo-std-aware/issues/88
[wg-cargo-std-aware#90]: https://github.com/rust-lang/wg-cargo-std-aware/issues/90
[wg-cargo-std-aware#92]: https://github.com/rust-lang/wg-cargo-std-aware/issues/92
