> 本文為 [RFC 3662](https://rust-lang.github.io/rfcs/3662-mergeable-rustdoc-cross-crate-info.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2024-06-18
- RFC PR：[rust-lang/rfcs#3662](https://github.com/rust-lang/rfcs/pull/3662)
- Rust Issue：[rust-lang/rust#130676](https://github.com/rust-lang/rust/issues/130676)

## 摘要

本 RFC 討論 rustdoc 中可合併的跨 crate 資訊。它透過允許每個 crate 寫入獨立的輸出目錄，來促進在包含大量 crate 的工作區中生成文件索引。最終文件是透過輕量級的合併步驟將這些獨立目錄組合而成的。當提供 `--parts-out-dir` 時，本提案會寫入一個 `doc.parts` 目錄來存放合併前的跨 crate 資訊。目前，rustdoc 需要對單一輸出目錄進行全域可變存取才能生成跨 crate 資訊，這是將 rustdoc 整合到強制執行建置操作獨立性的建置系統中的障礙。

## 動機

本提案的主要目標是方便使用者在大型環境中為每個 crate 產生文件套件。當某個 crate 需要重新產生文件時，只需要一個相對輕量的合併步驟即可產生更新的文件套件。本提案旨在促進這些套件的建立和更新。

本提案也針對在非 Cargo 建置系統中為個別 crate 及其依賴項產生文件的場景。如下所述，非 Cargo 建置系統中的文件目標通常不支援跨 crate 資訊。

rustdoc 輸出目錄中有些檔案在每次呼叫 rustdoc 時都會被讀取並覆寫。本提案將這些檔案稱為**跨 crate 資訊**，或簡稱 **CCI**，如 <https://rustc-dev-guide.rust-lang.org/rustdoc.html#multiple-runs-same-output-directory> 所述。

建置系統可能在跨不同邏輯檔案系統的分散式環境中執行建置操作。也可能需要在無鎖並行模式下執行 rustdoc，讓每個 rustdoc 進程寫入不相交的檔案集合。

Cargo 支援跨 crate 資訊。它使用單一的 `--out-dir` 呼叫 rustdoc，這需要對文件根目錄（例如 `target/doc`）進行全域讀寫存取。這種方法存在顯著的可擴展性問題。對編碼此跨 crate 資訊的檔案進行全域可變存取，對快取、可重現建置和內容雜湊有影響。透過新增避免此種變動的選項，rustdoc 將成為非 Cargo 建置系統中的一等公民。

這些考量促使我們新增輸出部分 CCI（部件）的選項，這些部件將在後續步驟中被合併（連結）。

本 RFC 的目標是為未來廢棄預設（此處稱為 `--merge=shared`）的追加跨 crate 資訊到文件根目錄的做法提供支援。

## 指南層級說明

### 新旗標摘要

詳細資訊請參閱參考層級說明。

* `--merge=none`：不將跨 crate 資訊寫入 `--out-dir`。可以改為提供 `--parts-out-dir` 來指定當前 crate 的跨 crate 資訊部件的目標位置。
* `--parts-out-dir=path/to/doc.parts/<crate-name>`：將跨 crate 連結資訊寫入指定目錄（僅可與 `--merge=none` 模式搭配使用）。此資訊允許在後續的 rustdoc 呼叫中將當前 crate 的文件與其他文件連結。
* `--include-parts-dir=path/to/doc.parts/<crate-name>`：將先前寫入的 `doc.parts` 目錄中的跨 crate 資訊納入當前 rustdoc 呼叫所要寫入的集合中。只能與 `--merge=finalize` 搭配使用。可提供任意次數。
* `--merge=shared`（預設）：將當前 crate 的資訊追加到 `--out-dir` 中找到的任何資訊檔案。
* `--merge=finalize`：根據當前 crate 和透過 `--include-parts-dir` 納入的所有 crate，將跨 crate 資訊寫入 `--out-dir`，覆寫衝突的檔案。此旗標可帶或不帶輸入 crate 根目錄使用，若不帶則僅連結透過 `--include-parts-dir` 納入的 crate。

### 範例

在本範例中，有一個 crate `trait-crate` 定義了一個特徵 `Trait`，以及一個 crate `struct-crate` 定義了實作 `Trait` 的結構體 `Struct`。我們的目標是讓 `Struct` 作為實作者出現在 `Trait` 的文件中，即使 `struct-crate` 和 `trait-crate` 是獨立產生文件的。

```shell
mkdir -p trait-crate/src struct-crate/src merged/doc
echo "pub trait Trait {}" > trait-crate/src/lib.rs
echo "pub struct Struct; impl trait-crate::Trait for Struct {}" > struct-crate/src/lib.rs
MERGED=file://$(realpath merged/doc)
```

編譯 `trait-crate`，以便 `struct-crate` 可以依賴其 `.rmeta` 檔案。

```shell
rustc \
    --crate-name=trait-crate \
    --crate-type=lib \
    --edition=2021 \
    --emit=metadata \
    --out-dir=trait-crate/target \
    trait-crate/src/lib.rs
```

獨立地為 `struct-crate` 和 `trait-crate` 產生文件，提供 `--merge=none` 和 `--parts-out-dir`。

```shell
rustdoc \
    --crate-name=trait-crate \
    --crate-type=lib \
    --edition=2021 \
    --out-dir=trait-crate/target/doc \
    --extern-html-root-url trait-crate=$MERGED \
    --merge=none \
    --parts-out-dir=trait-crate/target/doc.parts/trait-crate \
    trait-crate/src/lib.rs
rustdoc \
    --crate-name=struct-crate \
    --crate-type=lib \
    --edition=2021 \
    --out-dir=struct-crate/target/doc \
    --extern-html-root-url struct-crate=$MERGED \
    --extern-html-root-url trait-crate=$MERGED \
    --merge=none \
    --parts-out-dir=struct-crate/target/doc.parts/struct-crate \
    --extern trait-crate=trait-crate/target/libt.rmeta \
    struct-crate/src/lib.rs
```

使用最後一次 rustdoc 呼叫連結所有內容。我們將提供 `--merge=finalize` 和 `--include-parts-dir`。請參閱關於這些旗標的參考層級說明。請注意，此次呼叫沒有提供來源輸入檔案。

```shell
rustdoc \
    --enable-index-page \
    --include-parts-dir=trait-crate/target/doc.parts/trait-crate \
    --include-parts-dir=struct-crate/target/doc.parts/struct-crate \
    --out-dir=merged/doc \
    --merge=finalize
```

將文件從各 `--out-dir` 複製到中央位置。

```shell
cp -r struct-crate/target/doc/* trait-crate/target/doc/* merged/doc
```

瀏覽帶有跨 crate 資訊的 `merged/doc/index.html`。

一般來說，環境中可能有數千個 crate，而不只是範例中的兩個（`struct-crate` 和 `trait-crate`）。當有任何變更時，只需要重新為變更的 crate 產生文件。

<details>
<summary>點擊展開執行上述範例後的目錄結構。</summary>

<pre>
$ tree . -a
.
├── merged
│   └── doc
│       ├── crates.js
│       ├── help.html
│       ├── index.html
│       ├── struct-crate
│       │   ├── all.html
│       │   ├── index.html
│       │   ├── sidebar-items.js
│       │   └── struct.Struct.html
│       ├── search.desc
│       │   ├── struct-crate
│       │   │   └── struct-crate-desc-0-.js
│       │   └── trait-crate
│       │       └── trait-crate-desc-0-.js
│       ├── search-index.js
│       ├── settings.html
│       ├── src
│       │   ├── struct-crate
│       │   │   └── lib.rs.html
│       │   └── trait-crate
│       │       └── lib.rs.html
│       ├── src-files.js
│       ├── static.files
│           │   ├── COPYRIGHT-23e9bde6c69aea69.txt
│           │   ├── favicon-2c020d218678b618.svg
│           │   └── &lt;rest of the contents excluded&gt;
│       ├── trait-crate
│       │   ├── all.html
│       │   ├── index.html
│       │   ├── sidebar-items.js
│       │   └── trait.Trait.html
│       └── trait.impl
│           ├── core
│           │   ├── marker
│           │   │   ├── trait.Freeze.js
│           │   │   ├── trait.Send.js
│           │   │   ├── trait.Sync.js
│           │   │   └── trait.Unpin.js
│           │   └── panic
│           │       └── unwind_safe
│           │           ├── trait.RefUnwindSafe.js
│           │           └── trait.UnwindSafe.js
│           └── trait-crate
│               └── trait.Trait.js
├── struct-crate
│   ├── src
│   │   └── lib.rs
│   └── target
│       ├── doc
│       │   ├── help.html
│       │   ├── .lock
│       │   ├── struct-crate
│       │   │   ├── all.html
│       │   │   ├── index.html
│       │   │   ├── sidebar-items.js
│       │   │   └── struct.Struct.html
│       │   ├── search.desc
│       │   │   └── struct-crate
│       │   │       └── struct-crate-desc-0-.js
│       │   ├── settings.html
│       │   └── src
│       │       └── struct-crate
│       │           └── lib.rs.html
│       ├── doc.parts
│       │   └── struct-crate
│       │       └── crate-info
│       └── libs.rmeta
└── trait-crate
    ├── src
    │   └── lib.rs
    └── target
        ├── doc
        │   ├── help.html
        │   ├── .lock
        │   ├── search.desc
        │   │   └── trait-crate
        │   │       └── trait-crate-desc-0-.js
        │   ├── settings.html
        │   ├── src
        │   │   └── trait-crate
        │   │       └── lib.rs.html
        │   └── trait-crate
        │       ├── all.html
        │       ├── index.html
        │       ├── sidebar-items.js
        │       └── trait.Trait.html
        ├── doc.parts
        │   └── trait-crate
        │       └── crate-info
        └── libt.rmeta
</pre>

</details>

### 建議的工作流程

透過本提案，有三種呼叫 rustdoc 的模式：`--merge=shared`、`--merge=none` 和 `--merge=finalize`。

#### 預設工作流程：修改共享目錄：`--merge=shared`

在此工作流程中，我們為單個 crate 或一組 crate 產生文件，寫入持續更新的共享輸出目錄。此輸出目錄中的檔案由多次 rustdoc 呼叫修改。使用 `--merge=shared`，並為每次 rustdoc 呼叫指定相同的 `--out-dir`。若未提供 `--merge`，則 `--merge=shared` 將為預設值。這是 Cargo 使用的工作流程，也是本 RFC 之前呼叫 rustdoc 的唯一模式。本 RFC 旨在為未來廢棄此模式提供支援。

#### 產生 crate 文件，延遲生成跨 crate 資訊：`--merge=none`

使用專用的 HTML 輸出目錄和專用的「部件」輸出目錄為 crate 產生文件。不包含來自其他 crate 的跨 crate 資料或已渲染的 HTML 輸出。

此模式僅渲染當前 crate 的 HTML 項目文件。它不會產生搜尋索引、跨 crate 特徵實作或索引頁面。若需要這些跨 crate 特性，預計使用者會在此模式後執行「連結文件」步驟。

在此模式中，使用者將為每個 crate 的 rustdoc 呼叫提供 `--parts-out-dir=<crate 特定目錄路徑>` 和 `--merge=none`。使用者應提供 `--extern-html-root-url`，並以 URL 形式指定文件的最終目的地（絕對路徑）。應為每個 crate 的 rustdoc 呼叫的每個依賴項提供 `--extern-html-root-url` 旗標。

使用者可以為每個 crate 的 rustdoc 呼叫選擇不同的 `--out-dir`。

多個並行的 rustdoc 呼叫也可以使用相同的 `--out-dir`，因為 rustdoc 將繼續在 `--out-dir` 上獲取 flock 以處理衝突。這是預期在未來可能廢棄 `--merge=shared` 以及 Cargo 採用 `--merge=none` + `--merge=finalize` 工作流程的情況下的安排。預計 Cargo 將繼續為工作區中的所有 crate 使用相同的 `--out-dir`，因為這消除了合併多個 `--out-dir` 所需的操作。

#### 連結文件：`--merge=finalize`

在此模式中，已渲染的 HTML 和*最終確定的*跨 crate 資訊會生成到 `doc` 資料夾中。不會生成*增量*部件（即不會生成 `target/doc.parts/my-final-crate`）。

此旗標可帶或不帶目標 crate 根目錄使用。當與目標 crate 一起使用時，目標 crate 的部件會包含在最終文件中。否則，此模式僅用於合併輸入文件。

當使用者為最終 crate 產生文件時，他們將為每個要合併文件的 crate 提供 `--include-parts-dir=<先前選擇的 crate 特定路徑>`，以及 `--merge=finalize`。

使用者必須合併在 `--merge=none` 期間選擇的每個不同的 `--out-dir`（例如 `cp -r crate1/doc crate2/doc crate3/doc destination`）。大多數工作區預計使用單一 `--out-dir`，因此不需要手動合併。

## 參考層級說明

現有的跨 crate 資訊檔案，如 `search-index.js`，都是以特定方式渲染的元素列表（例如，作為包含 JSON 陣列的 JavaScript 檔案或包含無序列表的 HTML 索引頁面）。當前的 rustdoc（在 `write_shared` 中）將當前 crate 版本的 CCI 推入 `doc` 中已有的版本，並渲染新版本。本提案的其餘部分使用**部件**（part）一詞來指稱 CCI 的合併前、渲染前的元素。本提案不新增任何新的 CCI 或變更其內容（不計排序順序、空白字元）。

### 新旗標：`--merge=none|shared|finalize`

此旗標對應於「建議的工作流程」中描述的三種呼叫 rustdoc 的模式。它控制兩個內部參數：`read_rendered_cci` 和 `write_rendered_cci`。它也控制使用者是否可以提供 `--parts-out-dir` 和 `--include-parts-dir` 旗標。最多可提供一次。

當 `write_rendered_cci` 啟用時，rustdoc 將已渲染的部件輸出到文件根目錄（`--out-dir`）。rustdoc 當且僅當此參數為 true 時才會生成 `doc/search-index.js`、`doc/search.desc`、`doc/index.html` 等檔案。

當 `read_rendered_cci` 啟用時，rustdoc 將在 `--out-dir` 中尋找已渲染的跨 crate 資訊檔案。這些檔案將用作基礎。rustdoc 在當前呼叫中生成的任何新部件以及透過 `include-parts-dir` 獲取的任何部件都將追加到這些基礎檔案中。當它被禁用時，跨 crate 資訊檔案從空開始，並以當前 crate 的資訊和透過 `--include-parts-dir` 獲取的任何 crate 填充。

* `--merge=shared`（`read_rendered_cci && write_rendered_cci`）是預設值，反映當前 rustdoc 的行為。rustdoc 將在其 `--out-dir` 中尋找預先存在的跨 crate 資訊檔案，並從當前 crate 追加資訊到這些檔案中。在此模式中，使用者不允許提供 `--parts-out-dir` 或 `--include-parts-dir`。
* `--merge=none`（`!read_rendered_cci && !write_rendered_cci`）表示 rustdoc 將忽略文件根目錄中的跨 crate 檔案。它只生成項目文件。使用者可選擇性地包含 `--parts-out-dir`，但不能包含 `--include-parts-dir`。
* `--merge=finalize`（`!read_rendered_cci && write_rendered_cci`）僅根據當前 crate 和 `--include-parts-dir` 的 crate 輸出 crate 資訊。使用者可選擇性地包含 `--include-parts-dir`，但不能包含 `--parts-out-dir`。
* (`read_rendered_cci && !write_rendered_cci`) 模式將毫無意義，因為讀取的資料將被忽略而不寫入。

`--include-parts-dir` 和 `--parts-out-dir` 的使用受 `--merge` 控制，以防止無意義的呼叫、偵測使用者錯誤，並為介面的未來變更提供支援。

### 新目錄：`doc.parts/`

`doc.parts` 是使用者提供給 `--parts-out-dir` 和 `--include-parts-dir` 的子目錄的父目錄的建議名稱。必須為每個 crate 提供唯一的子目錄給 `--parts-out-dir` 和 `--include-parts-dir`。建議使用者選擇 `--out-dir` 以外的目錄，因為 `--parts-out-dir` 寫入的是不打算在靜態文件伺服器上提供的中間資訊。

Rustdoc 只保證接受由相同版本的 rustdoc 寫入的 `doc.parts` 檔案。Rustdoc 是 `doc.parts` 唯一明確支援的消費者。在初始實作中，rustdoc 將在提供給 `--parts-out-dir` 的目錄的子目錄下寫入一個名為 `crate-info` 的檔案，並且會盡合理努力維持這種目錄結構。然而，`--parts-out-dir` 的內容被視為形式上不穩定的，為未來可能新增其他相關檔案留有餘地。非規範性地，`doc.parts` 可能包含以下幾種資訊：

* 用於生成 `doc/src-files.js` 的部分原始碼檔案索引。
* 用於生成 `doc/search-index.js` 的部分搜尋索引。
* 用於生成 `doc/crates.js` 的 crate 名稱。
* 用於生成 `doc/index.html` 的 crate 名稱和資訊。
* 用於生成 `doc/trait.impl/**/*.js` 的特徵實作列表。
* 用於生成 `doc/type.impl/**/*.js` 的型別實作列表。
* 該檔案可能包含版本資訊，用於在透過 `--include-parts-dir` 提供不相容的 `doc.parts` 時協助生成錯誤訊息。
* 該檔案可能包含未來新增的與跨 crate 資訊相關的其他資訊。

### 新旗標：`--parts-out-dir=path/to/doc.parts/<crate-name>`

當提供此旗標時，當前 crate 的未合併部件將寫入 `path/to/doc.parts/<crate-name>`。典型的引數是 `./target/doc.parts/rand`。

此旗標只能在 `--merge=none` 模式下使用。它是可選的，最多可提供一次。

透過 `--include-parts-dir` 納入的 crate 不會出現在 `doc.parts` 中，因為 `doc.parts` 只包含當前 crate 的 CCI 部件。

若未提供此旗標，則不會寫入 `doc.parts`。

此旗標生成的輸出可以被未來提供 `--include-parts-dir=path/to/doc.parts/<crate-name>` 的 rustdoc 呼叫所使用。

### 新旗標：`--include-parts-dir=path/to/doc.parts/<crate-name>`

若提供此旗標，rustdoc 將預期之前已使用 `--parts-out-dir=path/to/doc.parts/<crate-name>` 進行過 rustdoc 呼叫。它將把先前呼叫的部件追加到將在文件根目錄（`--out-dir`）中渲染的部件中。納入的資訊不會寫入其自身的 `doc.parts`，因為 `doc.parts` 只存放當前 crate 的 CCI 部件。

此旗標只能在 `--merge=finalize` 模式下使用。它是可選的，可提供任意次數（每個要合併文件的 crate 一次）。

在指南層級說明的範例中，最後一次 rustdoc 呼叫需要識別 `struct-crate` 部件的位置。由於它們可能位於任意目錄，最後的呼叫必須被告知在哪裡獲取它們。在此範例中，`struct-crate` 的部件恰好位於 `./struct-crate/target/doc.parts/struct-crate`，因此 rustdoc 使用 `--include-parts-dir=struct-crate/target/doc.parts/struct-crate` 呼叫。

此旗標類似於 `--extern-html-root-url`，它只需要為外部文件的 crate 提供。旗標 `--extern-html-root-url` 控制超連結的生成。`--extern-html-root-url` 中提供的超連結永遠不會被 rustdoc 存取，而是代表文件的最終目的地。新旗標 `--include-parts-dir` 告訴 rustdoc 在文件生成時在哪裡搜尋 `doc.parts` 目錄。它不能是 URL。

### 合併步驟

本提案能夠解決兩個主要使用場景。它允許開發人員在以下場景中啟用 CCI：
* 在需要建置操作相互獨立的建置系統中，並行地為 crate 及其傳遞依賴項產生文件
* 為工作區中的每個 crate 產生文件索引，以便當一個 crate 更新時，只有更新的 crate 和一個索引需要重新產生文件。此場景在指南層級說明中有示範。

CCI 在任一場景中都不會自動啟用。需要結合使用 `--include-parts-dir`、`--merge` 和 `--parts-out-dir` 旗標才能產生此行為。本 RFC 提供了一套最小工具，允許 Bazel 和 Buck2 等建置系統的開發者為這些場景建立規則。

使用不同的 `--out-dir` 時，需要將項目文件複製到輸出目的地。Rustdoc 永遠不會支援合併任意目錄所需的全部工作流程，並將依賴使用者執行外部命令（如 `mv`、`cp`、`rsync`、`scp` 等）來達成此目的。大多數使用者預計將繼續為所有 crate 使用單一 `--out-dir`，在這種情況下不需要這些外部工具。預計需要密封性的建置系統將在 `--merge=none` 時使用單獨的 `--out-dir`，而 Cargo 將繼續為每次 rustdoc 呼叫使用相同的 `--out-dir`。

### 相容性

本 RFC 不改變之前對 rustdoc 輸出所做的相容性保證。特別地，它不穩定化已渲染的跨 crate 資訊檔案的存在、其內容或 rustdoc 生成的 HTML。

`doc.parts` 的內容將被視為不穩定的。在 rustdoc 版本之間，應預期 `doc.parts` 內容會有重大變更。在 `--parts-out-dir` 下，只保證 `doc.parts` 目錄的存在。不支援合併由不同版本的 rustdoc 生成的跨 crate 資訊。為了偵測 `doc.parts` 是否相容，rustdoc 在這些檔案中包含版本號碼（參見新目錄：`doc.parts`）。

本 RFC 的實作設計為對跨 crate 資訊檔案和 rustdoc 的 HTML 輸出只產生最小的變更。詳盡地說，實作被允許：
* 改變 rustdoc HTML 輸出中特徵實作、型別實作和其他跨 crate 資訊的排序順序。
* 在生成的 HTML 頁面的最後一行新增註解，以存放與追加項目相關的元資料。
* 以不改變其整體行為的方式重構跨 crate 資訊檔案的 JavaScript 內容。如果 JavaScript 片段宣告了一個名為 `ALL_CRATES` 的陣列並包含特定內容，它將繼續這樣做。

這些最小化的變更旨在避免破壞近期使用 rustdoc 輸出的工具，如 Cargo、docs.rs 和 rustdoc 的 JavaScript 前端。未來，rustdoc 不會對跨 crate 資訊檔案的內容做出正式保證。

### 關於現有旗標 `--extern-html-root-url` 的說明

為了生成跨 crate 連結，rustdoc 將 crate 的位置分類為外部、本地或未知（相對於當前 rustdoc 呼叫中的 crate）。本地 crate 是共享相同 `--out-dir` 的 crate。外部 crate 的文件無法在當前 `--out-dir` 中找到，但有已知的位置。不會為位置未知的 crate 生成項目連結。當提供 `--extern-html-root-url=<crate 名稱>=<url>` 旗標時，原本位置未知的 crate `<crate 名稱>` 將成為外部定位的 crate，強制生成項目連結。

這與本提案相關，因為使用不同 `--out-dir` 為 crate 產生文件的使用者可能仍然期望跨 crate 連結能夠正常工作。目前，`--extern-html-root-url` 是用於為位置未知的 crate 指定連結目的地的唯一命令列選項。我們將期望使用者為他們正在產生文件的 crate 的所有直接依賴項提供 `--extern-html-root-url`，如果他們使用了不同的 `--out-dir`。此旗標的使用範例在指南層級說明中。

`--extern-html-root-url` 的限制在於它需要提供最終文件目的地的絕對 URL。如果您的文件託管在 `https://example.com/docs/`，則此 URL 必須在*文件生成時*已知，並透過 `--extern-html-root-url=<crate 名稱>=https://example.com/docs/` 提供。對於外部定位的 crate 中的項目，會生成*絕對 URL*，而不是相對 URL。未來的提案可能會透過提供一個命令列選項來為選定的外部 crate 生成相對 URL（就像當前 crate 或其他本地文件 crate 中的項目之間所做的那樣）來解決此限制，假設這些 crate 最終會在同一個套件中。儘管有此限制，現有的 `--extern-html-root-url` 對於本 RFC 所設想的使用場景已經足夠。

## 缺點

實作可能會改變 CCI 中元素的排序順序。它不改變文件的內容，且旨在在不修改 Cargo 和 docs.rs 的情況下工作。

## 原理與替代方案

並行執行 rustdoc 對於使工具能夠擴展到大型專案至關重要。Cargo 採用的方法是透過鎖定 CCI 檔案來並行執行 rustdoc。有些工作區無法進行同步存取 CCI。本提案實作了一個合理的共享 rustdoc 方法，因為它能夠乾淨地支援新種類的 CCI，而不改變現有文件。

## 先前技術

在 Javadoc、Godoc、Doxygen、Sphinx（intersphinx）或其他語言的任何文件系統中，**未**找到連結和合併獨立生成文件的先前技術。雖然未找到跨 crate 資訊的類似物，但可能需要更徹底的調查或對其他系統的使用經驗。

然而，此處提出的問題已在多個與 rustdoc 互動的建置系統中遇到過。它們限制了 rustdoc 在大型工作區中的有用性。

### Bazel

Bazel 有 `rules_rust` 用於建置 Rust 目標和 rustdoc 文件。

* <https://bazelbuild.github.io/rules_rust/rust_doc.html>
* <https://github.com/bazelbuild/rules_rust/blob/67b3571d7e5e341de337317d84a6bec6b9d02ed7/rust/private/rustdoc.bzl#L174>

它不為 crate 的依賴項產生文件。例如，`search-index.js` 在多 crate 文件工作區中既是 rustdoc 的依賴項又是輸出檔案。如果以這種方式宣告為依賴項，Bazel 無法在單一輸出目錄中並行地為環境的成員建置文件，因為它嚴格執行密封性。為了讓遞迴、並行的 rustdoc 在 Bazel 中成為一等公民，需要類似本提案中描述的變更。

有一個[開放的 issue](https://github.com/bazelbuild/rules_rust/issues/1837) 提出了 Bazel 不為 crate 依賴項產生文件的問題。issue 中的評論討論了一個在 Bazel 上為每個 crate 的依賴項在單獨的輸出目錄中產生文件的拉取請求。討論中指出，在當前 rustdoc 下實作的此解決方案「擴展性不佳，長期應以不同方式實作。」為了在此類模式下獲得 CCI，rustdoc 需要採納類似本提案的變更來合併跨 crate 資訊。

### Buck2

Buck2 建置系統有用於建置和測試 Rust 二進位檔和函式庫的規則。<https://buck2.build/docs/prelude/globals/#rust_library>

它有一個子目標 `[doc]`，用於為 crate 生成 rustdoc。

你可以提供 `extern-html-root-url`。你可以獨立地為所有 crate 產生文件並手動合併，但不會共享跨 crate 資訊。

buck2 不原生地合併來自不同目標的 rustdoc。buck2 維護者有一個[專有搜尋後端](https://rust-lang.zulipchat.com/#narrow/stream/266220-t-rustdoc/topic/mergable.20rustdoc.20proposal/near/445952204)，可以合併並解析來自獨立文件的 crate 的 `search-index.js` 檔案。他們的專有工具不處理來自上游 crate 的跨 crate 特徵實作。透過直接在 rustdoc 中實作此合併，我們可以避免碎片化並將跨 crate 資訊帶給更多使用者。

<https://github.com/facebook/buck2/blob/d390e31632d3b4a726aaa2aaf3c9f1f63935e069/prelude/rust/build.bzl#L213>


### Ninja [(GN)](https://fuchsia.dev/fuchsia-src/development/build/build_system/intro) + Fuchsia

目前，Fuchsia 專案在其所有 crate 上執行 rustdoc 以生成[文件索引](https://fuchsia-docs.firebaseapp.com/rust/rustdoc_index/)。此索引實際上是在建置系統中作為[原子步驟](https://cs.opensource.google/fuchsia/fuchsia/+/4eefc272d36835959f2e44be6e06a6fbb504e418:tools/devshell/contrib/lib/rust/rustdoc.py)生成的。為環境中約 2700 個 crate 產生文件需要 [3 小時](https://ci.chromium.org/ui/p/fuchsia/builders/global.ci/firebase-docs/b8744777376580022225/overview)。透過本提案，為每個 crate 產生文件可以作為獨立的建置操作完成，這將帶來許多好處，包括並行性、快取（避免不必要地重新建置文件）和健壯性（自動拒絕破壞文件的拉取請求）。

## 未解決的問題

### 無條件生成 `doc.parts` 檔案？

不生成額外檔案（當前）vs. 無條件建立 `doc.parts` 以啟用更複雜的未來 CCI（應考慮）。

當前版本的 rustdoc 透過從已渲染的 CCI 內容中[收集 JSON](https://github.com/rust-lang/rust/blob/c25ac9d6cc285e57e1176dc2da6848b9d0163810/src/librustdoc/html/render/write_shared.rs#L166) 來進行合併。
本提案提議在預設的 `--merge=shared` 下繼續從已渲染的跨 crate 資訊讀取。它也可以在 `--include-parts-dir` 下讀取 `doc.parts` 目錄。然而，從已渲染的 CCI 讀取有幾個問題需要說明：
* 每個 rustdoc 進程預設將 CCI 輸出到相同的文件根目錄
* 從多樣化的已渲染 HTML 檔案集合中提取項目很困難。這是預期 CCI 將包含例如靜態直接包含型別+特徵實作的 HTML 檔案的情況
* 僅從 `doc.parts` 讀取比現有的用於提取 JSON 的 `serde_json` 依賴更簡單，相對於手寫的 CCI 型別特定解析（當前方法）
* 透過本提案，將有重複的邏輯來同時從 `doc.parts` 檔案和已渲染的 CCI 讀取。

[@jsha 提議](https://github.com/rust-lang/rfcs/pull/3662#issuecomment-2184077829)無條件生成並從 `doc.parts` 讀取，不追加到已渲染的 crate 資訊。

## 未來可能性

本 RFC 主要打算在廢棄當前預設的 `--merge=shared` 模式之前提供支援。這將長期減少複雜性。需要對 Cargo、docs.rs 和其他直接呼叫 rustdoc 的工具進行變更。為了驗證 `--merge=none` -> `--merge=finalize` 工作流程對真實使用場景是否足夠，廢棄 `--merge=shared` 將被推遲到未來的 RFC。

此變更可能開始促進特徵實作作為 .html 文件的靜態編譯部分，而不是作為單獨的 JavaScript 檔案載入。每個特徵實作可以存儲為 HTML 部件，然後合併到常規文件中。型別別名上的特徵實作應保持單獨，因為它們作為[大小最佳化](https://github.com/rust-lang/rust/pull/116471)使用。

另一個可能性是讓 `doc.parts` 與常規文件一起在 `docs.rs` 上分發。這將促進一種可以從外部下載依賴項文件的模式，而不是在本地重新建置。

本提案中的變更旨在在不修改 Cargo 和 docs.rs 的情況下工作。然而，在 Cargo 中使用 `--merge=finalize` 可能會有好處，因為它將消除鎖定輸出目錄的需要。更多的文件生成過程可以並行進行，這可能會加快執行時間。
