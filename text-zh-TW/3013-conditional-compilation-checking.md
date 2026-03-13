> 本文為 [RFC 3013](https://rust-lang.github.io/rfcs/3013-conditional-compilation-checking.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2020-11-04
- RFC PR: [rust-lang/rfcs#3013](https://github.com/rust-lang/rfcs/pull/3013)
- Rust Issue: [rust-lang/rust#82450](https://github.com/rust-lang/rust/issues/82450)

## 在編譯期檢查條件式編譯

## 摘要

Rust 支援條件式編譯，類似於 C / C++ / C# 中的 `#ifdef`。實際經驗顯示，管理條件式編譯對大型開發專案是一項顯著的負擔。其中一個風險是條件式可能包含拼寫錯誤的識別符，或使用了過時或已從產品中移除的識別符。例如：

```rust
#[cfg(feature = "widnows")]    // 注意這裡有拼寫錯誤！
fn do_windows_thing() { /* ... */ }
```

開發者本意是測試名為 `windows` 的 feature。如果 `rustc` 知道所有合法 `feature` 旗標的集合（而不只是目前啟用的那些），就能輕易偵測到這個錯誤。

本 RFC 提議為 `rustc` 新增命令列選項，讓 Cargo（及其他建置工具）能夠告知 `rustc` 合法條件的集合，例如 `feature` 測試。使用不合法的條件將觸發診斷警告。此功能採用選擇性啟用（opt-in）設計以維持向後相容性；若未向 `rustc` 提供任何合法的設定選項，則不會產生任何警告。

## 動機

* 更強的保證，確保大型程式碼庫的正確性。
* 防範拼寫錯誤、不良合併（bad merge）等問題。
* 偵測死碼（dead code），通常是由已從 crate 的 manifest 中移除的 feature 旗標所造成，但原始碼中仍有 `#[cfg(...)]` 屬性引用這些 feature。

## 指南層級說明

### 背景

Rust 程式可以使用條件式編譯，根據使用者選擇的 feature、目標 CPU 架構、目標作業系統或其他由使用者控制的參數來修改程式。Rust 程式可透過以下方式使用條件式編譯：

* 對語言元素套用 `#[cfg(c)]` 屬性，其中 `c` 是一個條件式。
* 對語言元素套用 `#[cfg_attr(c, attr)]` 屬性，其中 `c` 是一個條件式，`attr` 是要套用的屬性。
* 使用內建巨集 `cfg!(c)`，其中 `c` 是一個條件式。編譯器會將巨集呼叫替換為 `true` 或 `false` 字面值。

_條件式_ 可以採用以下兩種形式之一：

* 單一識別符，例如 `#[cfg(test)]` 或 `#[cfg(linux)]`。這些是布林條件式；它們要麼啟用，要麼停用。
* 條件式可以測試某個值是否存在於具名的值列表中。例如，`#[cfg(feature = "lighting")]` 測試是否啟用了 `lighting` feature。注意，給定的條件式名稱可以有任意數量的啟用值；例如，合法的呼叫方式是 `rustc --cfg feature="lighting" --cfg feature="bump_maps"`。
* 條件式上的布林運算子，例如 `not(...)`、`all(...)` 和 `any(...)`。

### 檢查條件式名稱

`rustc` 可以選擇性地驗證原始碼中使用的條件式名稱是否合法。_合法（valid）_ 與 _啟用（enabled）_ 是不同的概念。_合法_ 的條件式是允許出現在原始碼中的條件式；該條件式可能是啟用或停用的，但它仍然是合法的。_啟用_ 的條件式是已透過 `--cfg foo` 或 `--cfg 'foo = "value"'` 選項指定的條件式。

例如，`rustc` 可以偵測這個錯誤，其中 `test` 條件式被拼寫錯誤為 `tset`：

```rust
if cfg!(tset) {    // 糟糕，應該是 'test'
   ...
}
```

為了捕捉此錯誤，我們向 `rustc` 提供合法條件式名稱的集合：

```bash
rustc --check-cfg 'names(name1, name2, ..., nameN)' ...
```

`--check-cfg` 選項做兩件事：第一，它開啟對條件式名稱（以及分別針對值）的驗證。第二，它指定合法條件式名稱（值）的集合。

與許多 `rustc` 選項類似，`--check-cfg` 選項可以以單一引數形式指定（選項名稱與引數以 `=` 連接），也可以以雙引數形式指定。

#### 已知的條件式名稱

`rustc` 定義了一組已知條件式，例如 `test`、`target_os` 等。這些條件式永遠是合法的；無需為這些條件式啟用檢查。如果這些條件式被指定於 `--check-cfg names(...)` 選項中，它們將被忽略。這組已知名稱是編譯器穩定介面的一部分。未來可能會新增新的已知條件式，因為新增名稱不會破壞現有程式碼。但是，名稱不能從已知名稱集合中移除，因為這樣做將是一個破壞性變更（breaking change）。

以下是已知條件式：

* `feature`
* `linux`
* `test`
* `target_os`
* `target_arch`
* `windows`
* TODO: 在實作期間完成此列表的列舉

### 檢查鍵值條件式

對於定義了值列表的條件式，例如 `feature`，我們希望驗證任何 `#[cfg(feature = "v")]` 測試都使用合法的值 `v`。我們希望偵測此類錯誤：

```rust
if cfg!(feature = "awwwwsome") {    // 應該是 "awesome"
    ...
}
```

這類錯誤可能是由拼寫錯誤或不良的 PR 合併所導致。也可能是因為某個 feature 已從 `Cargo.toml` 中移除，但原始碼中仍有對它的引用。或者，feature 名稱可能在一個分支中被重新命名，而在另一個分支中新增了對該 feature 的使用。我們希望在合併時捕捉到這類錯誤。

為了捕捉這些錯誤，我們透過指定 `--check-cfg` 選項向 `rustc` 提供給定條件式名稱的合法值集合。例如：

```bash
rustc --check-cfg 'values(feature, "derive", "parsing", "printing", "proc-macro")' ...

# 為不同名稱指定值需要多個 --cfg 選項
rustc --check-cfg 'values(foo, "red", "green")' --check-cfg 'values(bar, "up", "down")'
```

### 檢查為選擇性啟用（預設停用）

`rustc` 的預設行為是不檢查條件式編譯的名稱和值。這維持了與現有版本的 Cargo 及其他可能直接呼叫 `rustc` 的建置系統的相容性。所有用於檢查條件式編譯的資訊都使用現有 `--cfg` 選項的新語法形式。

檢查條件式名稱與檢查條件式值（針對使用值列表的條件式）是相互獨立的。

#### 範例：只檢查條件式名稱，不檢查值

```bash
# 這會開啟對條件式名稱的檢查，但不檢查值，例如 'feature' 的值。
rustc --check-cfg 'names(is_embedded, has_feathers)' \
      --cfg has_feathers \
      --cfg 'feature = "zapping"'
```

```rust
#[cfg(is_embedded)] // 這是合法的，且 #[cfg] 評估為停用
fn do_embedded() {}

#[cfg(has_feathers)] // 這是合法的，且 #[cfg] 評估為啟用
fn do_features() {}

#[cfg(has_mumble_frotz)] // 這是不合法的
fn do_mumble_frotz() {}

#[cfg(feature = "lasers")] // 這是合法的，因為從未使用 values()
fn shoot_lasers() {}
```

#### 範例：只檢查 feature 值，不檢查條件式名稱

```bash
# 這會開啟對 feature 值的檢查，但不檢查條件式名稱。
rustc --check-cfg 'values(feature, "zapping", "lasers")' \
      --cfg 'feature="zapping"'
```

```rust
#[cfg(is_embedded)]         // 這是合法的，因為從未使用 --check-cfg names(...)
fn do_embedded() {}

#[cfg(has_feathers)]        // 這是合法的，因為從未使用 --check-cfg names(...)
fn do_features() {}

#[cfg(has_mumble_frotz)]    // 這是合法的，因為從未使用 --check-cfg names(...)
fn do_mumble_frotz() {}

#[cfg(feature = "lasers")]  // 這是合法的，因為 "lasers" 在
                            // --check-cfg values(feature) 列表中
fn shoot_lasers() {}

#[cfg(feature = "monkeys")] // 這是不合法的，因為 "monkeys" 不在
                            // --check-cfg values(feature) 列表中
fn write_shakespeare() {}
```

#### 範例：同時檢查條件式名稱和 feature 值

```bash
# 這會同時開啟對 feature 值和條件式名稱的檢查。
rustc --check-cfg 'names(is_embedded, has_feathers)' \
      --check-cfg 'values(feature, "zapping", "lasers")' \
      --cfg has_feathers \
      --cfg 'feature="zapping"' \
```

```rust
#[cfg(is_embedded)]         // 這是合法的，且 #[cfg] 評估為停用
fn do_embedded() {}

#[cfg(has_feathers)]        // 這是合法的，且 #[cfg] 評估為啟用
fn do_features() {}

#[cfg(has_mumble_frotz)]    // 這是不合法的，因為 has_mumble_frotz 不在
                            // --check-cfg names(...) 列表中
fn do_mumble_frotz() {}

#[cfg(feature = "lasers")]  // 這是合法的，因為 "lasers" 在 values(feature) 列表中
fn shoot_lasers() {}

#[cfg(feature = "monkeys")] // 這是不合法的，因為 "monkeys" 不在
                            // values(feature) 列表中
fn write_shakespear() {}
```

### Cargo 支援

Cargo 處於檢查 `feature` 旗標的理想位置，因為 Cargo 知道所有合法 feature 的集合。Cargo 將呼叫 `rustc --check-cfg 'values(feature, "...", ...)'`，以啟用 feature 的檢查。Cargo 也可以選擇性地指定合法條件式名稱的集合。

Cargo 使用者無需做任何事即可享受此功能。Cargo 將始終指定合法的 `feature` 旗標集合。這可能會導致含有不合法 `#[cfg]` 條件式的 crate 產生警告。（Rust 允許新增 lint；新增 lint 不被視為破壞性變更。）如果使用者升級到支援 feature 驗證的 Cargo / Rust 版本，且其 crate 現在回報錯誤，那麼他們需要將原始碼與 `Cargo.toml` 檔案對齊以修復錯誤。（或使用 `#[allow(...)]` 來抑制警告。）這是一個好處，因為它揭露了潛在的既有錯誤。

### 支援 Cargo 以外的建置系統

部分使用者使用 Cargo 以外的建置系統來呼叫 `rustc`。在這種情況下，`rustc` 將提供驗證條件式的機制，但這些建置系統需要更新才能使用此功能。預期這樣做既簡單又不具破壞性，因為此功能不會改變現有 `--cfg` 選項的語義。

## 參考層級說明

### Cargo 的行為

當 Cargo 建立 `rustc` 命令列時，它知道哪些 feature 已啟用、哪些已停用。Cargo 通常像這樣指定已啟用的 feature 集合：

```bash
rustc --cfg 'feature="lighting"' --cfg 'feature="bump_maps"' ...
```

當條件式編譯檢查啟用時，Cargo 還會指定哪些 feature 是合法的，以便 `rustc` 可以驗證條件式編譯測試。例如：

```bash
rustc --cfg 'feature="lighting"' --cfg 'feature="bump_maps"' \
      --check-cfg 'values(feature, "lighting", "bump_maps", "mip_maps", "vulkan")'
```

在此命令列中，Cargo 指定了完整的 _合法_ feature 集合（`lighting`、`bump_maps`、`mip_maps`、`vulkan`），同時也指定了其中哪些 feature 目前是 _啟用_ 的（`lighting`、`bump_maps`）。

### 命令列引數參考

`rustc` 接受 `--check-cfg` 選項，用於指定是否要檢查條件式以及如何檢查。`--check-cfg` 選項接受一個值，稱為 _check cfg 規格（check cfg specification）_。check cfg 規格使用 Rust 元資料語法解析，與 `--cfg` 選項相同。（這允許未來輕鬆擴充，並能方便地指定中等複雜度的資料。）

每個 `--check-cfg` 選項可以採用以下兩種形式之一：

1. `--check-cfg names(...)` 啟用對條件式名稱的檢查。
2. `--check-cfg values(...)` 啟用對列表值條件式中值的檢查。

#### `names(...)` 形式

此形式使用具名的元資料列表：

```bash
rustc --check-cfg 'names(name1, name2, ... nameN)'
```

其中每個 `name` 是一個裸識別符（無引號）。名稱的順序不重要。

如果至少指定一次 `--check-cfg names(...)`，則 `rustc` 將檢查所有對條件式名稱的引用。`rustc` 將對照提供的合法條件式名稱列表，檢查每個 `#[cfg]` 屬性、`#[cfg_attr]` 屬性以及 `cfg!(...)` 呼叫。如果某個名稱不在此列表中，則 `rustc` 將回報 `invalid_cfg_name` lint 診斷。此 lint 的預設診斷層級為 `Warn`（警告）。

如果未指定 `--check-cfg names(...)`，則 `rustc` 不會檢查對條件式名稱的引用。

`--check-cfg names(...)` 可以指定多次。結果是合法條件式名稱的列表會合併所有選項。條件式名稱被指定多次是合法的；重複指定條件式名稱沒有任何效果。

若要啟用條件式名稱檢查但合法條件式名稱集合為空，請使用以下形式。括號是必要的。

```bash
rustc --check-cfg 'names()'
```

注意，`--check-cfg 'names()'` _不_ 等同於完全省略此選項。前者啟用條件式名稱檢查，同時指定沒有合法的條件式名稱（除了 `rustc` 定義的已知名稱集合之外）。省略 `--check-cfg 'names(...)'` 選項則不會啟用條件式名稱檢查。

已啟用的條件式隱性地是合法的；無需（但合法）同時將條件式名稱指定為已啟用和合法。例如，以下呼叫是等效的：

```bash
# 條件式名稱將被檢查，且 'has_time_travel' 是合法的
rustc --cfg 'has_time_travel' --check-cfg 'names()'

# 條件式名稱將被檢查，且 'has_time_travel' 是合法的
rustc --cfg 'has_time_travel' --check-cfg 'names(has_time_travel)'
```

相比之下，以下兩個呼叫 _不_ 等效：

```bash
# 條件式名稱將不會被檢查（因為沒有 --check-cfg names(...)）
rustc --cfg 'has_time_travel'

# 條件式名稱將被檢查，且 'has_time_travel' 既合法又已啟用。
rustc --cfg 'has_time_travel' --check-cfg 'names(has_time_travel)'
```

#### `values(...)` 形式

`values(...)` 形式啟用對列表值條件式中值的檢查。其形式如下：

```bash
rustc --check-cfg `values(name, "value1", "value2", ... "valueN")'
```

其中 `name` 是一個裸識別符（無引號），每個 `"value"` 項目是一個帶引號的字串字面值。`name` 指定條件式的名稱，例如 `feature` 或 `target_os`。

當指定 `values(...)` 選項時，`rustc` 將檢查每個 `#[cfg(name = "value")]` 屬性、`#[cfg_attr(name = "value")]` 屬性以及 `cfg!(name = "value")` 呼叫。它將驗證所指定的 `"value"` 是否存在於合法值列表中。如果 `"value"` 不合法，則 `rustc` 將回報 `invalid_cfg_value` lint 診斷。此 lint 的預設診斷層級為 `Warn`（警告）。

`values()` 形式是一個錯誤，因為它沒有指定條件式名稱。

若要啟用值的檢查但提供一個空的合法值集合，請使用此形式：

```bash
rustc --check-cfg `values(name)`
```

`--check-cfg values(...)` 選項可以重複使用，可針對相同的條件式名稱或不同的名稱。如果針對相同的條件式名稱重複使用，則該條件式的值集合會合併在一起。

> `--check-cfg names(...)` 和 `--check-cfg values(...)` 選項是獨立的。`names` 檢查條件式名稱的命名空間；`values` 檢查列表值條件式的值命名空間。

#### 合法值可以分散於多個選項中

合法的條件式值是命令列上所有選項指定的聯集。例如，此命令列：

```bash
# 合法但多餘的寫法：
rustc --check-cfg 'values(animals, "lion")' --check-cfg 'values(animals, "zebra")'

# 等效寫法：
rustc --check-cfg 'values(animals, "lion", "zebra")'
```

這是為了讓工具開發者在生成 Rustc 命令列時有更大的彈性。

#### 已啟用的條件式名稱隱性地是合法的

指定已啟用的條件式名稱會隱性地使其成為合法的。例如，以下呼叫是等效的：

```bash
# 合法但多餘的寫法：
rustc --check-cfg 'names(animals)' --cfg 'animals = "lion"'

# 等效寫法：
rustc --check-cfg 'names()' --cfg 'animals = "lion"'
```

#### 已啟用的條件式值隱性地是合法的

指定已啟用的條件式 _值_ 會隱性地使該 _值_ 成為合法的。例如，以下呼叫是等效的：

```bash
# 合法但多餘的寫法
rustc --check-cfg 'values(animals, "lion", "zebra")' --cfg 'animals = "lion"'

# 等效寫法
rustc --check-cfg 'values(animals, "zebra")' --cfg 'animals = "lion"'
```

指定條件式值也會隱性地將該條件式 _名稱_ 標記為合法。例如，以下呼叫是等效的：

```bash
# 合法但多餘的寫法：
rustc --check-cfg 'names(other, animals)' --check-cfg 'values(animals, "lion")'

# 因此以上可以簡化為：
rustc --check-cfg 'names(other)' --check-cfg 'values(animals, "lion")'
```

#### 條件式名稱和值的檢查是獨立的

條件式名稱的檢查可以獨立於條件式值的檢查而啟用。如果條件式值的檢查已啟用，則會針對每個條件式名稱分別啟用。

範例：

```bash

# 不執行任何檢查
rustc

# 檢查名稱，但不檢查值
rustc --check-cfg 'names(has_time_travel)'

# 不檢查名稱，但檢查 'feature' 的值。
# 注意：#[cfg(market = "...")] 的值不會被檢查。
rustc --check-cfg 'values(feature, "lighting", "bump_maps")'

# 不檢查名稱，但同時檢查 'feature' 和 'market' 的值。
rustc --check-cfg 'values(feature, "lighting", "bump_maps")' \
      --check-cfg 'values(market, "europe", "asia")'

# 同時檢查名稱和 feature 的值。
rustc --check-cfg 'names(has_time_travel)' \
      --check-cfg 'values(feature, "lighting", "bump_maps")'
```

### 穩定化

在此功能穩定化之前，只能在 `nightly` 版本的編譯器中使用，且只有在指定 `rustc -Z check-cfg ...` 選項時才能使用。

同樣地，使用 `nightly` 版本 Cargo 的使用者也必須透過指定 `cargo build -Z check-cfg ...` 來選擇使用此功能。

穩定化期間獲得的經驗將決定此功能在最終產品中的最佳啟用方式。理想情況下，一旦此功能在 `rustc` 中穩定化，`rustc` 就不再需要 `-Z check-cfg` 要求。然而，在 Cargo 中穩定化可能需要一個穩定的選擇性啟用旗標。

### 診斷訊息

條件式編譯檢查可以回報以下診斷訊息：

* `invalid_cfg_name`：表示條件式名稱不在合法名稱集合中。只有在命令列選項啟用條件式名稱檢查時（即至少有一個 `--cfg 'names(...)'` 選項）且在編譯期間發現不合法的條件式名稱時，才會回報此診斷訊息。

* `invalid_cfg_value`：表示原始碼包含不合法的條件式值。只有在命令列選項為指定的條件式名稱啟用條件式值檢查時（即對給定條件式名稱 `c` 至少有一個 `--check-cfg 'values(c, ...)'`），才會回報此診斷訊息。

本 RFC 定義的所有診斷訊息均以警告形式回報。可以使用常規診斷控制機制將其升級為錯誤或靜默處理。

### 範例

考慮以下命令列：

```bash
rustc --check-cfg 'name(feature)' \
      --check-cfg 'values(feature,"lion","zebra")' \
      --cfg 'feature="lion"'
      example.rs
```

此命令列表示此 crate 有兩個 feature：`lion` 和 `zebra`。`lion` feature 已啟用，而 `zebra` feature 已停用。考慮編譯以下程式碼：

```rust
// 這是合法的，且 tame_lion() 將被編譯
#[cfg(feature = "lion")]
fn tame_lion(lion: Lion) { ... }

// 這是合法的，且 ride_zebra() 將不會被編譯
#[cfg(feature = "zebra")]
fn ride_zebra(zebra: Zebra) { ... }

// 這是不合法的，將導致編譯器錯誤
#[cfg(feature = "platypus")]
fn poke_platypus() { ... }

// 這是不合法的，因為 'feechure' 不是已知的條件式名稱，
// 將導致編譯器錯誤。
#[cfg(feechure = "lion")]
fn tame_lion() { ... }
```

> 注意：`--check-cfg names(feature)` 選項僅在需要啟用條件式名稱檢查時才需要，如最後一個範例所示。`feature` 是一個已知（始終合法）的條件式名稱，因此不需要在 `--check-cfg 'names(...)'` 選項中指定它。該選項可以縮短為 `--check-cfg names()` 以啟用條件式名稱檢查。

### 缺點

* 增加了複雜性，以額外命令列選項的形式呈現。幸運的是，這種複雜性主要暴露給建置系統，例如 Cargo。
* 與所有 lint 一樣，正確的程式碼可能會觸發 lint。開發者需要花時間審查它們，判斷是否合理。
* 為了充分發揮此功能，建置系統（包括但不限於 Cargo）必須更新。但對於那些未更新的系統，沒有任何懲罰或缺點，因為 `--check-cfg` 是選擇性啟用的。

* 此 lint 無法偵測位於未被編譯的模組中的不合法 `#[cfg]` 測試，這通常是因為某個祖先 `mod` 由於某個原因被停用。例如：

  檔案 `lib.rs`（根模組）：
  ```rust
  #[cfg(feature = "this_is_disabled_but_valid")]
  mod foo
  ```

  檔案 `foo.rs`（巢狀模組）：
  ```rust
  #[cfg(feature = "oooooops_this_feature_is_misspelled_and_invalid")]
  mod uh_uh;
  ```

  `foo.rs` 中不合法的 `#[cfg]` 屬性不會被偵測到，因為 `foo.rs` 未被讀取和解析。這是一個輕微的缺點，不應妨礙使用者在大多數常見情況下受益於此檢查。

### 原理與替代方案

此設計使得一類錯誤可以在編譯期偵測，而不需要執行程式碼。

此設計不會破壞任何現有的 Rustc 使用方式。它不會改變現有程式或現有 Rustc 命令列選項的語義。它嚴格採用選擇性啟用的設計。如果此功能提供的驗證是有價值的，則未來可以將其提升為警告，甚至最終成為錯誤。但在此之前需要有一個清理期，在此期間偵測現有 crate 中的失敗並加以修復。

不採用此方案的影響是，一類錯誤可能無法被偵測到。這些錯誤在相對較小的程式碼系統中通常很容易發現，但經驗表明，在大型程式碼庫中這類錯誤更難以驗證。Rust 應該讓開發者能夠從小型系統擴展到大型系統，而不失去敏捷性或可靠性。

### 先前技術

Rust 非常注重在編譯期發現缺陷，而不是讓缺陷在開發週期的後期才被發現。靜態檢查條件式編譯的正確使用與這種方法一致。

許多語言都有類似的條件式編譯機制。C、C++、C# 及其許多變體都廣泛使用條件式編譯。作者不知道有任何在這些語言中系統性驗證條件式編譯正確使用的努力。

### 未解決的問題

本 RFC 指定了此功能在原始碼和 `rustc` 命令列選項中的確切語法。但是，它沒有說明這些將如何被工具（例如 Cargo）使用。這是「機制」與「策略」之間的分離；機制（`rustc` 中的內容）在本 RFC 中指定，但控制此機制的策略有意地排除在範圍之外。

我們預期機制（`rustc` 中的支援）的穩定化過程相對較快。另外，在更長的時間框架內，我們預期控制這些選項的策略將更緩慢地穩定化。例如，Cargo 立即啟用 `feature = "..."` 值的檢查似乎沒有爭議；這可以快速實作和穩定化。

然而，Cargo 何時（如果曾經）應該啟用條件式 _名稱_ 的檢查？對於沒有 `build.rs` 腳本的 crate，Cargo 可以立即啟用條件式名稱的檢查。但對於有 `build.rs` 腳本的 crate，我們可能需要一種方法讓這些腳本控制條件式名稱檢查的行為。

一個可能的問題來源是建置腳本（`build.rs` 檔案）新增了 Cargo 不知道的 `--cfg` 選項。例如，如果 `Cargo.toml` 檔案 _沒有_ 定義名為 `foo` 的 feature 旗標，但 `build.rs` 檔案新增了 `--cfg feature="foo"` 選項，那麼原始碼就可以在條件式中使用 `foo`。我的猜測是這種情況很少見，且 Crater 執行將揭露這類問題。

## 未來的可能性

* 這些檢查是否應該在 Cargo 中預設啟用？
* 有多少公開 crate 會無法通過這些檢查？
* 如果這些檢查在 Cargo 中預設啟用，它們應該是警告還是錯誤？
