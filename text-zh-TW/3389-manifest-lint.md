> 本文為 [RFC 3389](https://rust-lang.github.io/rfcs/3389-manifest-lint.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `manifest-lint`
- Start Date: 2023-02-14
- RFC PR: [rust-lang/rfcs#3389](https://github.com/rust-lang/rfcs/pull/3389)
- Tracking Issue: [rust-lang/cargo#12115](https://github.com/rust-lang/cargo/issues/12115)

## 摘要
[summary]: #summary

在 `Cargo.toml` 中新增 `[lints]` 表格，用於設定 rustc 及其他工具的 lint 回報等級。

## 動機
[motivation]: #motivation

目前，您可以透過以下方式設定 lint：
- `#[<level>(<lint>)]` 或 `#![<level>(<lint>)]`，例如 `#[forbid(unsafe_code)]`
  - 但這在有多個編譯目標（benches、examples、tests）或工作區時難以擴展
- 在命令列，例如 `cargo clippy -- --forbid unsafe_code`
  - 這將負擔轉嫁給呼叫者
- 透過 `RUSTFLAGS`，例如 `RUSTFLAGS=--forbid=unsafe_code cargo clippy`
  - 這將負擔轉嫁給呼叫者
- 在 `.cargo/config.toml` 的 `target.*.rustflags` 中
  - 這使您與特定目錄產生耦合，而在錯誤目錄執行會導致重新建置
  - Cargo 團隊先前表示[希望將套件特定的設定移至 manifest](https://internals.rust-lang.org/t/proposal-move-some-cargo-config-settings-to-cargo-toml/13336/14?u=epage)

我們希望有一個解決方案，能更輕鬆地跨所有工具的目標和套件進行共享。

另請參閱：
- [rust-lang/rust-clippy#1313](https://github.com/rust-lang/rust-clippy/issues/1313)
- [rust-lang/cargo#5034](https://github.com/rust-lang/cargo/issues/5034)
- [EmbarkStudios/rust-ecosystem#59](https://github.com/EmbarkStudios/rust-ecosystem/issues/59)
- [Proposal: Cargo Lint configuration](https://internals.rust-lang.org/t/proposal-cargo-lint-configuration/9135)

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

將新增一個 `lints` 表格用於設定 lint：
```toml
[lints.rust]
unsafe_code = "forbid"
```
`cargo` 會將這些設定以旗標的形式傳遞給 `rustc`、`clippy` 或其他 lint 工具。

這可以與 [RFC 2906 `workspace-deduplicate`](https://rust-lang.github.io/rfcs/2906-cargo-workspace-deduplicate.html?highlight=2906#) 搭配使用：
```toml
[lints]
workspace = true

[workspace.lints.rust]
unsafe_code = "forbid"
```

### 文件更新

### `lints` 區段

*作為新的 ["Manifest Format" 條目](https://doc.rust-lang.org/cargo/reference/manifest.html#the-manifest-format)*

在表格中為不同工具的 lint 指定新的等級，以覆寫其預設等級，例如：
```toml
[lints.rust]
unsafe_code = "forbid"
```

這是以下寫法的簡寫：
```toml
[lints.rust]
unsafe_code = { level = "forbid", priority = 0 }
```

`level` 對應 `rustc` 中的 lint 等級：
- `forbid`
- `deny`
- `warn`
- `allow`

`priority` 是一個有號整數，控制哪些 lint 或 lint 群組會覆寫其他 lint 群組：
- 數字越小（尤其是負數）優先權越低，會被較大數字的設定覆寫，並且在傳遞給 `rustc` 等工具的命令列中排在前面

要知道特定 lint 屬於 `[lints]` 下的哪個表格，是 lint 名稱中 `::` 之前的部分。若沒有 `::`，則工具為 `rust`。例如，`unsafe_code` 的警告屬於 `lints.rust.unsafe_code`，而 `clippy::enum_glob_use` 的 lint 則屬於 `lints.clippy.enum_glob_use`。

### `lints` 表格

*作為新的 [`[workspace]` 條目](https://doc.rust-lang.org/cargo/reference/workspaces.html#the-workspace-section)*

`workspace.lints` 表格是您定義 lint 設定的地方，可供工作區成員繼承使用。

指定工作區 lint 設定的方式與套件 lint 類似。

範例：

```toml
# [PROJECT_DIR]/Cargo.toml
[workspace]
members = ["crates/*"]

[workspace.lints.rust]
unsafe_code = "forbid"
```

```toml
# [PROJECT_DIR]/crates/bar/Cargo.toml
[package]
name = "bar"
version = "0.1.0"

[lints]
workspace = true
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

在解析 manifest 時，cargo 會針對 `lints.workspace = true` 解析工作區繼承，處理方式與基本欄位相同。當 `workspace` 存在時，不允許同時存在其他欄位。這排除了套件在個別 lint 上覆寫工作區設定的可能。

cargo 將維護一個工具到底層命令的對應關係（例如 `rust` 對應 `rustc`、以 clippy 作為驅動程式時 `clippy` 對應 `rustc`、`rustdoc` 對應 `rustdoc`）。在為指定套件執行底層命令時，cargo 會：
1. 將 lint 從 `tool.lint = level` 格式轉換為 `--level tool::lint`
  - 當工具為 `rust` 時省略 `tool::`
  - 若 `lint` 包含 `::`，cargo 會報錯，因為第一部分被視為工具名稱，應列在該工具的表格中
2. 依優先權排序，然後在相同優先權內以未指定的順序排序（此順序未來可能變更，詳見[未來可能性](#future-possibilities)）
  - 在初始版本中，排序可能是逆字母順序，這會使 `all` 排在最後，讓其不太可能達到使用者期望的效果，從而提高使用者對於需要為所有群組設定 `priority` 的認識
3. 在其他設定（如 `RUSTFLAGS`）之前將其傳入命令列，允許使用者設定覆寫套件設定
  - 這些旗標會被納入指紋計算，因此變更它們只會觸發使用到這些旗標的命令重新建置。透過只納入當前命令所需的 lint，我們減少了指紋計算的範圍，從而在 `[lints]` 變更時減少重新建置的次數

請注意，這意味著 `[lints]` 只適用於定義它的套件，而不適用於其依賴項（無論是本地依賴還是外部依賴）。這避免了需要在本地套件之間統一 `[lints]` 表格。通常，非本地依賴項的 lint 因為 `--cap-lints` 而不會顯示。至於本地依賴項，它們很可能有自己的 `[lints]` 表格，大多數情況下是繼承自工作區的相同設定。

初始版本僅支援以下工具：
- `rust`
- `clippy`
- `rustdoc`

`rust` 存在的原因（儘管 lint 不以 `rust::` 為前綴）是為了避免在 `lint.<lint>` 和 `lint.<tool>.<lint>` 的資料模型之間產生歧義。將工具命名為 `rust` 的缺點是，如果我們未來公開 `rustc::` lint，可能會造成混淆。

新增第三方工具將遵循其[工具屬性](https://github.com/rust-lang/rust/issues/44690)規範。

**注意：** 這保留了工具名稱 `workspace`，以允許工作區繼承。

## 缺點
[drawbacks]: #drawbacks

由於 `[lints]` 只影響相關聯的套件而非其依賴項，因此無法與旨在套用於依賴項的 `future-incompat` lint 搭配使用。這可能會造成使用者混淆。

曾有使用者或 IDE 在直接執行 `rustfmt` 等命令時，期望它能讀取只與其上層 cargo 插件相關聯的設定（例如 `package.edition` 這類 cargo 特有的設定），儘管這些設定是 cargo 特有的。由於我們將 rustc、rustdoc 和 clippy 設定的 lint 等級直接烘焙進 cargo 中，這種情況將更加普遍。我們希望這個 RFC 實際上能改善這一情況。隨著時間推移，工具將需要改為透過執行 `cargo` 來獲取設定，以回應此 RFC。就使用者而言，如果工具的主要設定在 `Cargo.toml` 中，這將在使用者心中建立與 `cargo` 的強烈關聯，相較於使用外部設定檔並忽略從 `Cargo.toml` 讀取的一兩個欄位的做法，這種方式更為清晰。

由於此提案專注於 lint，這排除了需要設定但非 linter 的第一方工具，即 `rustfmt`，若未來 `clippy.toml` 消失（如果我們實作了支援 linter 設定的未來可能性），將導致體驗不一致。

[rust-lang/rust-clippy#1313](https://github.com/rust-lang/rust-clippy/issues/1313) 中提出的一個疑慮是，這將無條件地將 lint 傳遞給底層工具，在舊版本上使用時會產生「未定義 lint」的警告，需要另外抑制該警告，降低其價值。然而，在「未來可能性」章節中，我們提到了直接支援將 lint 與 Rust 版本綁定的功能。

這不允許跨工作區共享 lint。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

在設計時，我們希望考慮目前的運作方式，包括：
- `clippy` 將所有設定定義為 linter/工具設定，而非 lint 設定（linter/lint 設定是未來的可能性）
- 所有 `clippy` lint 群組互不相交
- `rustdoc` 除了 `all` 之外沒有其他群組的計畫
- 目前 `rustc` 有一些相交的群組

然而，我們也需要考慮決策未來可能帶來的限制，以及是否要將未來的決策與此 RFC 綁定，包括：
- 現有決策是否會被重新審視
- 新增工具時（如 `cargo` 和 `cargo-semver-check`），這些工具的 lint 等級和設定尚未有足夠長時間（或根本沒有）來探索其問題和設計空間

### 其他考量

這可以交給 `clippy.toml` 處理，但這讓 `rustc`、`rustdoc` 和未來的 linter 沒有解決方案。

`[lints]` 可以是 `[package.lints]`，將其與套件綁定，與 `[patch]` 和其他更偏向工作區的欄位不同。但我們選擇以 `[dependencies]` 作為模型。

`[lints]` 可以是 `[lint]`，但我們決定遵循 `[dependencies]` 的先例。

### 結構描述

在評估先前的做法時，我們看到了兩種主要的 lint 等級設定風格：

Python 風格：
```toml
[lints]
warn = [
  { lint = "rust_2018_idioms", priority = -1 },
  { lint = "clippy::all", priority = -1 },
  "clippy::await_holding_lock",
  "clippy::char_lit_as_u8",
  "clippy::checked_conversions",
]
deny = [
  "unsafe_code",
]
```

受 ESLint 風格啟發：
```toml
[lints.rust]
rust_2018_idioms = { level = "warn", priority = -1}

unsafe_code = "deny"

[lints.clippy]
all = { level = "warn", priority = -1 }

await_holding_lock = "warn"
char_lit_as_u8 = "warn"
checked_conversions = "warn"
```
- 更接近 `eslint`

在許多方面，選擇哪種方式取決於個人偏好和使用習慣：
- 若要查詢某個等級的所有 lint，Python 風格更好
- 若要查詢某個 lint 的等級，ESLint 風格更好
- Python 風格更簡潔
- Python 風格邊角情況較少

我們最終偏向 ESLint 風格，原因如下：
- ESLint 風格為 lint 設定提供了更多語法選擇（行內表格、標準表格、點分鍵）。一般來說，深度嵌套的行內結構在 TOML 中的體驗並不好
  - 目前除了 `level` 之外，唯一的 lint 欄位是 `priority`。未來我們可能會新增 lint 設定。雖然我們不應只為這種可能性設計，但在條件相同的情況下，我們不應讓那個潛在未來的體驗變得更差
- ESLint 風格更容易直觀地突顯群組及其相關 lint
- Cargo 團隊曾遇到使用者或 IDE 的問題，部分原因是使用者因依賴項清單過長，導致 `dependencies` 表格標頭距離太遠（或超出螢幕範圍）而迷失方向。Python 風格也會出現類似問題，因為等級的脈絡在表格標頭中。請參閱 [EmbarkStudios 的 lint 清單作為可能發生此情況的範例](https://github.com/EmbarkStudios/rust-ecosystem/blob/81d62539a57add13f4b0f1c503e267b6de358f70/lints.toml)
- 如果我們未來支援套件覆寫從工作區繼承的部分 lint，ESLint 風格讓使用者更容易理解這種對應關係

### Linter 表格 vs Linter 命名空間

我們最初以工具作為命名空間來引用 lint（例如 `"clippy::enum_glob_use"`），就像在診斷訊息中一樣，方便複製貼上。

然而，我們改為更層級化的資料模型（例如 `clippy.enum_glob_use`），以避免在 `lints.<lint> = <level>` 結構中需要對鍵加引號。

如果我們未來新增 lint/linter 設定：
- 更層級化的結構意味著 lint 設定與 linter 設定彼此更接近，更容易評估它們之間的相互影響
- `lints.<lint> = <level>` 加上 `lints.<linter>.metadata` 使 cargo 更難收集所有要傳遞給編譯器驅動程式的 lint

### Lint 優先權

目前，`rustc` 允許在命令列上控制 lint，最後指定的等級獲勝。也可以透過屬性指定，同樣是最後一個實例獲勝。`cargo` 在此基礎上新增了 `RUSTFLAGS` 環境變數和 `config.toml` 條目。此外，還有 lint 群組作為 lint 集合的別名，這些群組可能互不相交、呈超集關係，甚至相互交叉。

`RUSTFLAGS` 範例：
- `-Aclippy::all -Wclippy::doc_markdown`
- `-Dfuture-incompatible -Asemicolon_in_expressions_from_macros`

在 `Cargo.toml` 中提供 lint 等級設定時，使用者需要能夠為群組設定 lint 等級，然後在與現有 `RUSTFLAGS` 系統互動的同時覆寫該群組中的個別 lint。

我們選擇了**方案 6**，`priority` 在此 RFC 的範疇內，而警告和自動排序作為未來的可能性。

**方案 1：自動排序**
```rust
[lints.rust]
unsafe_code = "deny"
allow_dead_code = "allow"
all = "warn"
```
- 無法處理兩個相交群組被指定不同等級的情況

**方案 2：有序鍵**
```rust
[lints.rust]
all = "warn"
allow_dead_code = "allow"
unsafe_code = "deny"
```
- 依賴 TOML 表格中鍵的順序，但這是未定義行為
- 若沒有標準的順序語義（如 `[]`），使用者或格式化工具可能會天真地重新排版表格，進而影響語義

**方案 3：表格陣列**
```toml
# 行內表格
[lints]
rust = [
    { lint = "all", level = "warn" },
    { lint = "allow_dead_code", level = "allow" },
    { lint = "unsafe_code", level = "deny" },
]
# 標準表格
[[lints.clippy]]
lint = "all"
level = "warn"
[[lints.clippy]]
lint = "cyclomatic_complexity"
level = "allow"
```
- 語法顯得過於冗長
- 深度嵌套的結構在 TOML 中不易操作

**方案 4：緊湊型表格陣列**
```toml
[tools.rust]
lints = [
    { warn = "all" },
    { allow = "allow_dead_code" },
    { deny = "unsafe_code" },
]
```
- *注意：* 未使用 `lints.rust = []`，因為這在未來無法與 linter 設定搭配使用
- *注意：* 頂層表格已更名以避免 `lints.rust.lints` 的冗餘，並允許未來擴展到更多工具
- *注意：* 使用 `<level> = <lint>`（而非相反）以保持鍵的有限性，使我們未來能新增更多欄位
- 對應熟悉的 `RUSTFLAGS` 語法
- 深度嵌套的結構在 TOML 中不易操作

**方案 5：`priority` 欄位**
```rust
[lints.rust]
all = { level = "warn", priority = -1 }
allow_dead_code = "allow"
unsafe_code = "deny"
```
- 使用者難以發現問題或知道如何解決

**方案 6：帶有警告且可能有自動排序的 `priority` 欄位**
```rust
[lints.rust]
all = "warn"
allow_dead_code = "allow"
unsafe_code = "deny"
```
- 方案 1（自動排序）但使用方案 5（`priority` 欄位）來打破平局
- 產生警告以告知使用者何時可能需要 `priority`
- 由於 `priority` 是低階子集，我們可以先以此作為最小可行版本。之後，我們可以為所有歧義情況新增警告。隨著信心增加，再新增自動排序功能

**方案 7：顯式群組**
```rust
[lints.rust.groups]
all = "warn"
[lints.rust.lints]
allow_dead_code = "allow"
unsafe_code = "deny"
```
- 將 `all` 的知識硬編碼進去
- 無法解決相交群組的問題
- 若不重複方案 1（自動排序）所需的工作，名稱無法被驗證為來自某個群組

### 工作區繼承

我們可以讓 `[lint]` 成為工作區層級的設定（類似 `[patch]` 自動套用於所有工作區成員），而非使用工作區繼承。然而，`[patch]` 及其相關功能是因為它們影響解析器/`Cargo.toml`，所以只能在工作區層級運作。`[lints]` 更像 `[dependencies]`——是套用於套件層級的設定，但我們希望能跨工作區共享。

我們也可以不用傳統的工作區繼承（透過 `workspace = true` 繼承單一值），而是使用 `[workspace.lints.<preset>]` 定義預設集，讓使用者透過 `lints.<preset> = true` 使用。使用者可以自由命名以避免與 rustc lint 衝突。

### `rustfmt`

我們可以透過將焦點從「lint」轉向「規則」（參見 [eslint](https://eslint.org/docs/latest/use/configure/rules)）來將此新欄位擴展到 `rustfmt`。然而，我們對此欄位的泛化程度越高，能做的假設就越少。極端情況是 `package.metadata`，它過於自由形式，無法支援工作區繼承。一個不那麼極端的例子是，如果我們讓設定過於通用，我們將排除支援套件覆寫的選項，因為我們無法充分了解資料形狀來知道如何合併。這中間可能有一個可行的中間地帶，但需要時間和實驗才能找到，這與維護穩定檔案格式的目標相悖。`rules` 的另一個問題是它脫離了任何脈絡。在 eslint 中，它在 eslint 特定的設定檔中，但 `[rules]` 表格不如 `[lints]` 表格那樣清楚地表明其功能。

### 目標特定 lint

我們可以支援平台或功能特定的設定，例如 `[lints.<target>]` 或 `[target.<target>.lints]`，但：
- 目前尚無明確的使用案例，除了支援 `cfg(feature = "clippy")` 之外，這似乎還不夠重要到需要圍繞它設計
- `[lints.<target>]` 在 `[lints]` 表格中，對於什麼是 `<target>` 條目和什麼是 `<lint>` 條目存在歧義
- 我們尚未定義如何在工作區間共享此類設定的語義

## 先前技術
[prior-art]: #prior-art

Rust
- [cargo cranky](https://github.com/ericseppanen/cargo-cranky)

Python
- [flake8](https://flake8.pycqa.org/en/latest/user/configuration.html)
  - 格式為 `level = [lint, ...]`
- [pylint](https://github.com/PyCQA/pylint/blob/main/examples/pylintrc#L402)
  - 格式為 `level = [lint, ...]`，但[設定檔是 CLI 的反映](https://pylint.pycqa.org/en/latest/user_guide/configuration/index.html)
- [ruff](https://beta.ruff.rs/docs/configuration/)
  - 格式為 `level = [lint, ...]`，因生態系統中的先例（見上文）

Javascript
- [eslint](https://eslint.org/docs/latest/use/configure/rules)
  - 格式為 `lint = level` / `lint = [ level, 額外設定 ]`

Go
- [golangci-lint](https://golangci-lint.run/usage/configuration/)
  - 格式為 `level = [lint, ...]`

Ruby
- [rubocop](https://docs.rubocop.org/rubocop/1.45/configuration.html)
  - 格式為 `Lint: Enabled: true`

## 未解決的問題
[unresolved-questions]: #unresolved-questions

穩定化前需解決的問題：
- 我們是否仍對結構描述的選擇感到滿意？
- 我們是否仍對優先權的選擇感到滿意？
- 我們能否只對當前執行工具的 lint 進行指紋計算？

## 未來可能性
[future-possibilities]: #future-possibilities

### 協助使用者處理 `priority`

透過 cargo 執行 linter 時，我們可以在存在歧義時警告使用者，包括：
- 群組與 lint 在相同優先權
- 群組是另一個群組的超集且在相同優先權
- 兩個相交群組在相同優先權
- lint 或群組被較高優先權的群組所遮蔽

我們可以進一步改變在同一優先權層級內的排序方式，將最具體的條目放在最後（歧義不存在的地方）。這將幾乎消除指定 `priority` 的需求（對於當前的群組而言）。

我們特別建議使用警告而非錯誤，這樣群組即使變為相交關係也不會是破壞性變更。

要實作這一功能，cargo 需要以能夠傳達優先權批次的方式將 lint 傳遞給工具、允許 cargo 從 linter 查詢群組成員，或者像 rust-analyzer 一樣在編譯時將其硬編碼
（[lints](https://rust-lang.github.io/rust-clippy/master/lints.json)、
[generate](https://github.com/rust-lang/rust-analyzer/blob/a6464392c15fa8788215d669c4c0b1e46bcadeea/crates/ide-db/src/tests/sourcegen_lints.rs)）。
需要記住的一點是未來[自訂工具](https://rust-lang.github.io/rfcs/2103-tool-attributes.html)的潛力。

### rustc 將 `Cargo.toml` 作為 lint 等級來源回報

目前，Rust 在發出 lint 時會告知您 lint 等級在哪裡啟用。`rustc` 只知道這些 lint 是從命令列傳入的，而不知道 `[lints]` 的存在。
如果它也能指向 Cargo.toml 就太好了。這可以像加入一個 `--lint-source=Cargo.toml` 旗標一樣簡單，讓 rustc 對 `[lints]` 表格有足夠的了解以直接處理它。

### 外部檔案

就像 `package.license` 一樣，使用者可能希望引用外部檔案來存放其 lint。這在跨專案複製貼上 lint 時特別有用。

### 可設定的 lint

我們可以擴展基本 lint 語法：
```toml
[lints.clippy]
cyclomatic_complexity = "allow"
```
以支援設定，無論是針對 cargo 還是 lint 工具：
```toml
[lints.clippy]
cyclomatic_complexity = { level = "allow", rust-version = "1.23.0", threshold = 30 }
```
其中 `rust-version` 由 cargo 用於決定是否傳遞此 lint，而 `threshold` 由工具使用。我們需要定義如何區分保留和非保留的欄位名稱。

工具整體設定將放在 `lints.<tool>.metadata` 表格中，完全被 `cargo` 忽略。例如：
```toml
[lints.clippy.metadata]
avoid-breaking-exported-api = true
```

工具將需要 `cargo metadata` 來回報 `lints` 表格，這樣它們就可以在不重新實作工作區繼承的情況下讀取它。

**注意：** 目前 clippy 沒有 lint 設定，只有工具設定。`lints.clippy.cyclomatic_complexity` 的存在是為了說明 linter 可以支援什麼，並不代表 clippy 本身未來的任何計劃。

### 套件覆寫繼承的 lint

目前，混用 `workspace = true` 和 lint 會是硬性錯誤。未來我們可以開放此限制，允許套件覆寫從工作區繼承的 lint。這不會是破壞性變更，因為我們只是將錯誤情況改為可運作的情況。我們應該考慮未來新增可設定 lint 的可能性，以及這與覆寫 lint 的搭配方式。

### 將語法擴展到 `.cargo/config.toml`

類似於 `profile` 和 `patch` 都在兩個檔案中，我們可以在兩個檔案中都支援 `[lints]`。這為實驗此功能提供了更大的彈性，例如有條件地套用 lint 或透過環境變數套用。目前，使用者仍可以使用 `rustflags`。

我們需要定義這是否只影響本地套件（如同使用者在 `Cargo.toml` 中設定一樣），或者是否也影響依賴項。

在此過程中，我們需要定義 `priority` 如何與不同來源的 `[lints]` 互動。

### Cargo Lint

Cargo 團隊已表示有興趣為更多情況產生警告，但這需要為其定義 lint 控制系統。這樣做的開銷讓人們望而卻步，不敢新增額外的警告。此提案將為控制 cargo lint 提供一個最小可行版本，解除 cargo 團隊新增更多警告的阻礙。這只留下了一個問題：這些 lint 應該屬於 cargo 還是已有一些 cargo 特定 lint 的 clippy。
