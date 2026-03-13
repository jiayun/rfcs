> 本文為 [RFC 3028](https://rust-lang.github.io/rfcs/3028-cargo-binary-dependencies.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: (`bindeps`)
- Start Date: 2020-11-30
- RFC PR: [rust-lang/rfcs#3028](https://github.com/rust-lang/rfcs/pull/3028)
- Tracking Issue: [rust-lang/cargo#9096](https://github.com/rust-lang/cargo/issues/9096)

## 摘要
[summary]: #summary

允許 Cargo 套件依賴 `bin`、`cdylib` 和 `staticlib` crate，並使用這些 crate 所建構的產物。

## 動機
[motivation]: #motivation

此功能有許多不同的使用情境。

- [執行一個依賴另一個二進位檔的二進位檔](https://github.com/rust-lang/rustc-perf/tree/master/collector#how-to-benchmark-a-change-on-your-own-machine)。目前這需要執行 `cargo build`，導致難以追蹤二進位檔何時被重新建構。`rustc-perf` 的使用情境是有一個主要的二進位檔作為「執行器」，多次執行 `rustc`，以及一個較小的「shim」包裝 `rustc` 並附加額外的環境變數和引數。此 RFC 將允許把 shim 拆分成獨立的 crate，將該 crate 建構為產物依賴，並在頂層 crate 中呼叫它。
- 建構建置時期所需的工具。目前這需要將工具拆分為函式庫 crate（若以 Rust 撰寫），或告知使用者在主機上安裝該工具並偵測其可用性。此功能將允許從原始碼建構必要的工具，然後在建置過程中從 `build.rs` 腳本中呼叫它。
- 建構測試所需的工具。一個 crate 可能會建構一個設計用來與其他工具配合使用的二進位檔或模組。頂層 crate 的測試套件可以對該工具有產物依賴，並在測試套件中呼叫該工具。
- 建構並嵌入其他目標的二進位檔，例如韌體、WebAssembly 或 SPIR-V 著色器。此功能將允許對提供二進位檔的適當 crate 有版本化依賴，然後將二進位檔（或其壓縮或以其他方式轉換過的版本）嵌入到最終的 crate 中。例如，虛擬機器可以建構其系統韌體，或 WebAssembly 執行環境可以建構輔助函式庫。
- 建構並嵌入執行期使用的共享函式庫。例如，用於剖析或偵錯其他程式的工具可以依賴一個共享函式庫，並使用 [`LD_PRELOAD`](https://man7.org/linux/man-pages/man8/ld.so.8.html#ENVIRONMENT) 將其載入到那些程式中。或者，作業系統核心可以建構一個使用者空間 API 函式庫，並以 Linux 核心 [VDSO](https://man7.org/linux/man-pages/man7/vdso.7.html) 的風格將其載入到在其上執行的使用者空間應用程式中。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

Cargo 允許你依賴另一個套件的二進位檔或 C ABI 產物；這稱為「二進位依賴」或「產物依賴」。例如，你可以在 `build.rs` 中這樣依賴 `cmake` 二進位檔：

```toml
[build-dependencies]
cmake = { version = "1.0", artifact = "bin" }
```

Cargo 將建構 `cmake` 二進位檔，然後透過環境變數將其提供給你的 `build.rs`：

```rust
// build.rs
use std::{env, process::Command};

fn main() {
    let cmake_path = env::var_os("CARGO_BIN_FILE_CMAKE_cmake").expect("cmake binary");
    let mut cmake = Command::new(cmake_path).arg("--version");
    assert!(cmake.status().expect("cmake --version failed").success());
}
```

如果你需要依賴一個 crate 的多種產物類型，例如同時依賴一個 crate 的二進位檔和 cdylib，你可以為 `artifact` 提供字串陣列：`artifact = ["bin", "cdylib"]`。

你可以選擇性地使用 `bin:name` 依賴 crate 中特定的二進位產物：

```toml
[build-dependencies]
somedep = { version = "1.0", artifact = ["bin:somebinary", "bin:anotherbinary"] }
```

若未指定特定二進位檔，套件中所有的二進位檔都將被建構並提供使用。

你可以使用 `CARGO_BIN_DIR_CMAKE` 取得包含 `cmake` crate 所有已建構二進位檔的目錄，例如在呼叫另一個建置系統或腳本之前將其加入 `$PATH`。

Cargo 也允許依賴 `cdylib` 或 `staticlib` 產物。例如，你可以在二進位檔中嵌入一個動態函式庫：

```toml
[dependencies]
mypreload = { version = "1.2.3", artifact = "cdylib" }
```

```rust
// main.rs
const MY_PRELOAD_LIB: &[u8] = include_bytes!(env!("CARGO_CDYLIB_FILE_MYPRELOAD"));
```

請注意，Cargo 只在建構你的 crate 時提供這些依賴。如果你的程式或函式庫在執行期需要產物，你仍然需要透過其他方式自行處理。已安裝 crate 的執行期需求超出本次變更的範疇。

預設情況下，指定了 `artifact` 的依賴將僅作為產物依賴，不會作為一般的 Rust 依賴，即使該依賴通常提供 Rust 函式庫也是如此。如果你需要依賴一個 crate 的產物，同時也對同一個 crate 表達一般的 Rust 依賴，你可以在依賴中加入 `lib = true`；例如：`cratename = { version = "1.2.3", lib = true, artifact = "bin" }`。（這適用於 Rust 的 `lib`、`rlib` 或 `proc-macro` crate，它們都使用相同的 `lib = true` 選項。）

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

`artifact` 有三個有效值：
1. `"bin"`，已編譯的二進位檔，對應依賴套件 manifest 中的 `[[bin]]` 區段。
2. `"cdylib"`，C 相容的動態函式庫，對應依賴套件 manifest 中 `crate-type = "cdylib"` 的 `[lib]` 區段。
3. `"staticlib"`，C 相容的靜態函式庫，對應依賴套件 manifest 中 `crate-type = "staticlib"` 的 `[lib]` 區段。

`"lib"` 對應目前所有可以被依賴的 crate，包括 `lib`、`rlib` 和 `proc-macro` 函式庫。更多資訊請參閱 [linkage](https://doc.rust-lang.org/reference/linkage.html)。

產物依賴可以出現在依賴的三個區段中的任何一個（或這些區段的目標特定版本）：
- `[build-dependencies]`
- `[dependencies]`
- `[dev-dependencies]`

預設情況下，`build-dependencies` 是為主機建構的，而 `dependencies` 和 `dev-dependencies` 是為目標建構的。你可以指定 `target` 屬性來為特定目標建構，例如 `target = "wasm32-wasi"`；字面值 `target = "target"` 即使在指定建置依賴時也會為目標建構。（如果目標不可用，這將在建置時產生錯誤，就像使用 `--target` 選項為不可用目標建構指定的 crate 一樣。）

Cargo 向正在建構的 crate 提供以下環境變數：

- `CARGO_<ARTIFACT-TYPE>_DIR_<DEP>`，其中 `<ARTIFACT-TYPE>` 是為依賴指定的 `artifact`（大寫），`<DEP>` 是依賴的名稱。（與其他 Cargo 環境變數一樣，依賴名稱會轉換為大寫，並以底線替換破折號。）這是包含依賴所有產物的目錄。
    - 如果你的 manifest [重新命名了依賴](https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html#renaming-dependencies-in-cargotoml)，`<DEP>` 對應你指定的名稱，而不是原始套件名稱。
- `CARGO_<ARTIFACT-TYPE>_FILE_<DEP>_<NAME>`，其中 `<ARTIFACT-TYPE>` 是為依賴指定的 `artifact`（如上大寫），`<DEP>` 是被依賴的 crate 的套件名稱（如上轉換），`<NAME>` 是依賴中產物的名稱。這是產物的完整路徑。
    - 請注意，`<NAME>` 不會以任何方式修改提供產物的 crate 中 `name` 所指定的值，或未指定時的 crate 名稱；例如，它可能是小寫的，或包含破折號。
    - 為了方便起見，如果產物名稱與原始套件名稱相符，Cargo 還會額外提供一個省略了 `_<NAME>` 後綴的此變數副本。例如，如果 `cmake` crate 提供了一個名為 `cmake` 的二進位檔，Cargo 會同時提供 `CARGO_BIN_FILE_CMAKE` 和 `CARGO_BIN_FILE_CMAKE_cmake`。

對於每種依賴，這些變數會提供給建置過程中有權存取該種依賴的部分：
- 對於 `build-dependencies`，這些變數會提供給 `build.rs` 腳本，可以使用 `std::env::var_os` 存取。（與任何作業系統檔案路徑一樣，這些可能是也可能不是有效的 UTF-8。）
- 對於 `dependencies`，這些變數會在 crate 的編譯過程中提供，可以使用 `env!` 存取。
- 對於 `dev-dependencies`，這些變數會在範例、測試和基準測試的編譯過程中提供，可以使用 `env!` 存取。

（關於使用 `env!` 的注意事項，請參閱「未來可能性」章節。）

與功能特性類似，如果依賴中的其他 crate 也依賴同一個二進位 crate，並請求不同的二進位檔，Cargo 將建構所有被請求的二進位檔的聯集。

Cargo 將在所有種類的依賴中統一版本，包括產物依賴，就像它在依賴樹中對同一個 crate 的多個依賴所做的那樣。

Cargo 不會在針對不同目標的依賴間統一功能特性。一個依賴樹可能同時對同一個 crate 有普通依賴和產物依賴，且普通依賴與不同目標的產物依賴使用不同的功能特性。

`artifact` 可以是字串或字串列表；在後一種情況下，這指定了對 crate 中每種產物類型的依賴，等同於指定具有不同 `artifact` 值的多個依賴。例如，你可以指定對同一個 crate 的二進位檔和 cdylib 的建置依賴。你也可以指定具有不同 `artifact` 值的獨立依賴，以及對同一個 crate 未指定 `artifact` 的依賴；例如，你可以對一個 crate 的二進位檔有建置依賴，同時對同一個 crate 的 Rust 函式庫有普通依賴。

Cargo 在解析 crate 版本時不會考慮指定的 `artifact` 值；它會正常解析版本，然後在該版本不支援所有指定的 `artifact` 值時產生錯誤。同樣地，如果該版本未建構 `"bin:name"` 值所要求的所有二進位產物，Cargo 也會產生錯誤。移除 crate 類型或產物是語意版本不相容的變更。（二進位檔或函式庫所提供介面的任何進一步語意版本要求取決於該二進位檔或函式庫的性質。）

與其他種類的依賴一樣，你可以使用[覆寫](https://doc.rust-lang.org/cargo/reference/profiles.html#overrides)指定用於建構產物依賴的設定檔設定。如果未覆寫，在 `build-dependencies` 中為主機編譯的產物依賴將使用 [`build-override` 設定](https://doc.rust-lang.org/cargo/reference/profiles.html#build-dependencies)，而所有其他產物依賴將繼承用於建構依賴它們的 crate 的相同設定檔設定。

在此功能穩定化之前，需要向 `cargo` 指定僅限 nightly 的選項 `-Z bindeps`。如果 `cargo` 遇到產物依賴但未指定此選項，它將發出錯誤並立即停止建構。

產物目錄的放置位置是 Cargo 的實作細節，可能會有所變動。提議的實作會將每個 crate 的產物目錄放置在 `target/<TARGET>/artifact/<CRATE_NAME>-<METADATA_HASH>/<ARTIFACT_TYPE>`，其中 `<TARGET>` 是產物依賴所建構的目標三元組（可能是主機的目標三元組），`<CRATE_NAME>` 是 crate 的名稱，`<METADATA_HASH>` 是 Cargo 通常附加到 crate 相關檔案和目錄名稱的雜湊值，以確保影響 crate 建構的屬性變更（例如功能特性）將建構到不同的路徑中，`<ARTIFACT_TYPE>` 是產物類型（`bin`、`cdylib` 或 `staticlib`）。

如果 Cargo 需要為多個目標建構一個 crate，且該 crate 有一個 `target="target"` 的產物依賴，Cargo 將為每個目標建構產物依賴，並將其提供給依賴 crate 的對應建構。

## 缺點
[drawbacks]: #drawbacks

某些動機使用情境有替代解決方案，例如從以 Rust 撰寫的工具中提取函式庫，並使工具成為函式庫的薄包裝。進行此變更可能會降低提取此類函式庫的動機。然而，許多其他使用情境目前沒有任何可用的解決方案（除了使用替代建置系統，如替代方案部分所述），而且即使在此功能可用後，提取的函式庫仍具有額外的價值，因此我們不認為這是避免引入此功能的理由。

加入此功能將使 Cargo 可用於更多使用情境，這可能會激勵人們在更多地方使用 Cargo 並進一步延伸它；這可能反過來產生更多支援和功能請求。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

此 RFC 教導 Cargo 理解產物依賴。作為替代方案，撰寫具有產物依賴的 crate 的人可以從 `build.rs` 呼叫 `cargo`，或將整個建置包裝在一個多次呼叫 Cargo 的獨立建置系統中。這將有許多缺點，包括：
- Cargo 無法以統一的方式跨依賴進行依賴解析，因此無法幫助確保依賴版本的一致性。這將破壞多個使用情境，而不需要大量額外的複雜性（例如 vendored crate，或替換更多 Cargo）。
- 具有產物依賴的 crate 本身作為依賴的可用性將降低。使用不同建置系統的 crate 完全無法作為 Cargo 依賴。使用遞迴 cargo 呼叫的 crate 將引入脆弱性、怪異之處和限制。
- 鼓勵人們使用除 Cargo 以外的建置系統將失去 Cargo 及其預設值在生態系統中設定規範的機會。
- 透過其他建置系統或遞迴 cargo 呼叫手動實作此功能的 crate 會使 crate 的一致性降低，並減少 Rust crate 使用者的一致性。
- 多次或遞迴呼叫 Cargo 將為 Linux 發行版、企業和其他需要謹慎管理/打包/vendor 依賴的人帶來挑戰。Crate 元資料將無法反映其完整依賴。手動呼叫 cargo 可能不一致地處理依賴版本管理，或根本不處理。Cargo 呼叫可能不會傳遞提供給頂層 cargo 呼叫的必要選項。使用者可能沒有限制網路存取的能力。

此 RFC 提議同時提供根目錄和每個特定產物的路徑。特定產物的路徑對於存取該特定產物很有用，並避免需要對可執行檔（`.exe`）或函式庫（`lib*.so`、`*.dll`、...）的名稱有目標特定的知識。根目錄對於 `$PATH`、`$LD_LIBRARY_PATH` 等很有用。從一個推導到另一個需要做出假設。我們認為同時提供兩者是有價值的。

我們可以指定 `target = "host"` 值，即使對於通常預設為目標建構的 `[dependencies]` 或 `[dev-dependencies]` 也能為主機建構。如果出現此類依賴的使用情境，我們可以輕鬆加入。

我們可以使 `[dependencies]` 中關於產物依賴的資訊對 `build.rs` 腳本可用，這將允許執行任意 Rust 程式碼在建置時處理此類依賴（而不是限於 `env!`、proc macro 和常數求值）。然而，我們可以透過在 `[build-dependencies]` 中加入 `target = "target"` 的條目來達到相同的效果，而且該模型似乎更易於解釋和使用。

我們可以將所有二進位檔安裝到 `$OUT_DIR` 下一個眾所周知路徑的公共二進位目錄中，並期望 crate 使用該目錄，而不是透過環境變數傳入路徑。`npm` 採用了類似的方法。然而，這將不允許依賴具有相同名稱的多個不同二進位檔，無論是由不同 crate 提供的，還是由同一個 crate 為不同目標建構的。硬編碼路徑也會降低 Cargo 在未來變更這些路徑的靈活性，例如為了容納新功能或擴充。

此 RFC 不排除 Cargo 未來對 cdylib/staticlib 依賴提供更「原生」處理的支援，如果 Cargo 可以提供合理的預設值；此類依賴可以使用不同的語法（例如 `somedep = { version = "...", link = ["cdylib-name"] }`）。

作為 `lib = true` 的替代方案，我們可以重新命名 `artifact` 並為該欄位提供 `"lib"` 或類似的值。這將提供更簡單的語法（使用單一的依賴類型列表），但可能將不同的依賴類型混為一談（因為 `"lib"` 依賴類型將表達對 Rust 函式庫的普通依賴，而 `"bin"` 將表達產物依賴）。

與其使用 `artifact = ["bin:binary-name", "bin:another-binary"]` 來指定對特定二進位檔的依賴，我們可以使用獨立欄位 `bins = ["binary-name", "another-binary"]`。這似乎不必要地冗長，並將產物依賴的指示與二進位檔列表分離。

作為指定對特定二進位檔依賴的另一個替代方案，我們可以使用基於表格的結構，例如：`artifact = [{bin = ["binary-name", "another-binary"]}, "cdylib"]`。這將避免解析像 `bin:binary-name` 這樣的值，但它似乎過於複雜且巢狀層次過多。此主題的其他變體看起來同樣複雜。提議的語法感覺是恰當的平衡。

## 先前技術
[prior-art]: #prior-art

- Cargo 已經為 -sys crate 的 C 函式庫依賴提供了類似的功能。一個 `-sys` crate 可以為函式庫、標頭檔等提供任意產物路徑。依賴 `-sys` crate 的 crate 可以透過 Cargo 提供的環境變數取得這些路徑，例如使用相同的 C 函式庫編譯其他函式庫。此提案為其他類型的 crate 和函式庫提供了類似的功能。
- Swift 套件管理器有一個[「產品」](https://docs.swift.org/package-manager/PackageDescription/PackageDescription.html#product)的概念，可以是函式庫或可執行檔。對套件表達依賴允許你使用該套件的函式庫或可執行檔產品。
- `make`、`cmake` 和許多其他建置系統允許將任意目標設定為其他目標的依賴。這允許建構一個二進位檔，然後在依賴該二進位檔的規則中執行它。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

Cargo 處理指定了不同目標的依賴有多容易？這將如何與依賴解析互動？Cargo 已經必須處理主機和目標的依賴（用於交叉編譯），所以這些情況應該已經可以運作。

## 未來可能性
[future-possibilities]: #future-possibilities

目前，如果環境變數的值不是有效的 UTF-8，沒有機制可以在編譯時取得該值。未來，我們可能想要像 `env_os!` 或 `env_path!` 這樣的巨集，分別回傳 `&'static OsStr` 或 `&'static Path`，而不是 `&'static str`。這對於提供給建置的包含檔案路徑的現有環境變數來說已經是一個問題。

在某些情況下，一個 crate 可能希望依賴一個二進位檔而不與該二進位檔統一依賴版本。此機制的未來擴充可能允許 cargo 孤立地建構一個二進位 crate，而不嘗試統一版本。

就像 `-sys` crate 可以提供除已建構的二進位檔之外的額外產物一樣，此機制在未來可能會擴充，以允許建構除已建構的二進位檔之外的產物，例如 C 相容的包含檔案、各種類型的介面定義或協定定義檔案，或任意資料檔案。

如果依賴有特定的 `target`（主機或目標以外的），且目標不可用，cargo 只能在建置時發出錯誤，告知使用者安裝目標。某些專案可能希望使用 `rustup` 對 `rust-toolchain` TOML 檔案的支援來指定它們或其依賴所需的目標。然而，未來 Cargo 可以對目標有更原生的支援，可以像 rustup 那樣下載預先編譯的目標，或透過 `build-std` 或同等功能為這些目標建構支援。將此類支援整合到 Cargo 中將改善對交叉編譯產物依賴的支援。
