> 本文為 [RFC 3692](https://rust-lang.github.io/rfcs/3692-feature-unification.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `feature-unification`
- Start Date: 2024-09-11
- RFC PR: [rust-lang/rfcs#3692](https://github.com/rust-lang/rfcs/pull/3692)
- Tracking Issue: [rust-lang/cargo#14774](https://github.com/rust-lang/cargo/issues/14774)

## 摘要
[summary]: #summary

讓使用者能夠控制根據所選套件而發生的 feature 統一（feature unification）行為。
- 讓 `cargo check -p foo -p bar` 能夠像 `cargo check -p foo && cargo check -p bar` 一樣建置
- 讓 `cargo check -p foo` 能夠像使用 `cargo check --workspace` 時一樣建置 `foo`

相關 issue：
- [#5210: Resolve feature and optional dependencies for workspace as a whole](https://github.com/rust-lang/cargo/issues/5210)
- [#4463: Feature selection in workspace depends on the set of packages compiled](https://github.com/rust-lang/cargo/issues/4463)
- [#8157: --bin B resolves features differently than -p B in a workspace](https://github.com/rust-lang/cargo/issues/8157)
- [#13844: The cargo build --bins re-builds binaries again after cargo build --all-targets](https://github.com/rust-lang/cargo/issues/13844)

## 動機
[motivation]: #motivation

目前，Cargo 在建置時，依賴項的 feature 會根據選擇建置的套件集合來啟用。
這是一種試圖平衡以下兩者的做法：
- 建置速度：在同一次呼叫中，我們應重複使用各套件之間的建置結果
- 驗證特定套件 feature 的能力

但這並不總是理想的。

若使用者正在建置一個應用程式，他們可能會在應用程式的各個元件（即 workspace 內的套件）之間來回切換。
最終產出的成品是相同的，但 Cargo 會根據當前正在建置的套件選擇不同的 feature，
導致對於同一組依賴項反覆重新建置，而這些依賴項最終只會以相同的 feature 集合被使用。
「cargo-workspace-hack」是一個存在多年的模式
（例如 [`rustc-workspace-hack`](https://crates.io/crates/rustc-workspace-hack)），
使用者讓所有 workspace 成員都依賴一個自動產生的套件，該套件依賴 workspace 中的直接依賴項及其 feature。
像 [`cargo-hakari`](https://crates.io/crates/cargo-hakari) 這樣的工具能自動化這個流程。
為了讓其他人能夠透過 git 依賴項引入一個依賴 workspace-hack 套件的套件，你還需要將 workspace-hack 發布為一個沒有任何依賴項的空套件，
然後在本地以真實版本進行替換（patch）。

這也使得 feature 的測試更加困難，因為使用者無法僅執行 `cargo check --workspace` 來驗證正確的 feature 集合是否已啟用。
這促使了像 [cargo-hack](https://crates.io/crates/cargo-hack) 這類工具的興起，它們會取消套件的 feature 統一。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation


## 參考級說明
[reference-level-explanation]: #reference-level-explanation

我們將為 feature 統一新增兩種模式：

**跨 workspace 統一 feature，不受所選套件的影響**

這將是對「cargo-workspace-hack」的內建支援。

這實際上需要將流程從：
1. 解析依賴項
2. 根據當前建置目標和所選套件篩選依賴項
3. 解析 feature

改為：
1. 解析依賴項
2. 根據當前建置目標篩選依賴項
3. 解析 feature
4. 篩選所選套件

使用 `cargo check --workspace` 可以達到相同的結果，
但建置的套件數量更少。
因此，此處並未引入根本上全新的「模式」。

**以各套件為單位單獨評估 feature**

當存在不相交的 feature 集合時，這將需要建置重複的建置單元（build unit）。

例如，這可以透過以下任一方式來實作：
- 逐一迭代套件，進行解析，然後為該套件執行建置計劃
- 為每個套件分別解析，並將所有結果整合到同一個建置計劃中

這並非對實作方式的強制規定，只是為了說明此功能的用途。
初始實作可能不是最優解，
但實作方式可能會隨時間逐步改進。

使用 `cargo check -p foo && cargo check -p bar` 可以達到相同的結果，
但有進一步最佳化建置的潛力。
因此，此處並未引入根本上全新的「模式」。

**注意：** 這些功能不需要同時穩定化。

##### `resolver.feature-unification`

*(更新 [Configuration](https://doc.rust-lang.org/cargo/reference/config.html))*

* Type: string
* Default: "selected"
* Environment: `CARGO_RESOLVER_FEATURE_UNIFICATION`

指定哪些套件參與 [feature 統一](https://doc.rust-lang.org/cargo/reference/features.html#feature-unification)。

* `selected`：合併當前建置中所有指定套件的依賴項 feature
* `workspace`：合併所有 workspace 成員的依賴項 feature，不論當前建置中指定了哪些套件
* `package`：依賴項 feature 只以逐套件為基礎來考量，當各套件啟用不同 feature 集合時，優先選擇建置重複的依賴項副本

## 缺點
[drawbacks]: #drawbacks

這增加了 Cargo 以及整體生態系的複雜度。

由於 `workspace` 統一以與 `--workspace` 相同的方式建置依賴項，它具有與 `--workspace` 相同的缺點，包括：
- 若某個建置在 `--workspace` 下會失敗，則使用 `workspace` 統一時也會失敗。
  - 例如，若 workspace 中有兩個套件啟用了互斥的 feature，則使用 `--workspace` 和 `workspace` 統一時建置都將失敗。
    官方上，feature 應當是可疊加的（additive），因此互斥 feature 是官方未支援的用法。
    應將精力投入到實作[官方的互斥全域 feature](https://internals.rust-lang.org/t/pre-rfc-mutually-excusive-global-features/19618)。
- 若 `--workspace` 會為你的需求產生無效的二進位檔，則使用 `workspace` 統一時也會如此。
  - 例如，若你在同一個 workspace 中有一般套件和 `no_std` 套件，`no_std` 套件可能最終會以啟用了 `std` feature 的方式建置依賴項。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

此設定放在 config 而非 manifest 中：
- 由於這可能在每次執行時有所不同，這樣能涵蓋更多使用案例。
- 由於這很自然地放入 `resolver` 表中，所需的設計工作更少。

我們可以透過設定來擴充此功能，以排除各種使用案例中提到的特定套件。
支援排除功能會增加環境/專案設定的複雜度以及實作複雜度。

此欄位不適用於 `cargo install`，以符合 `resolver.incompatible-rust-versions` 的行為。

當 workspace 中有多個「應用程式」時，`workspace` 設定會出現問題，
特別是當存在具有刻意不相交 feature 集合的共享依賴項時。
這個使用案例真正模擬的是能夠告訴 Cargo「將套件 X 建置得像它是套件 Y 的依賴項一樣」。
有許多類似的使用案例（例如 [cargo#2644](https://github.com/rust-lang/cargo/issues/2644)、[cargo#14434](https://github.com/rust-lang/cargo/issues/14434)）。
雖然針對這個更高層次需求的解決方案能涵蓋更多使用案例，
但設計空間中還有很多工作要做，最終可能變得更加難以使用。
本 RFC 提供的解決方案很簡單，它只是對命令列中已有行為的重新框架。

## 先前技術
[prior-art]: #prior-art

[`cargo-hakari`](https://crates.io/crates/cargo-hakari) 是一個「cargo-workspace-hack」產生器，它基於 `cargo metadata` 建立依賴圖並重新實作 feature 統一。

[cargo-hack](https://crates.io/crates/cargo-hack) 能在單獨的 `cargo` 呼叫中執行每個所選套件，以防止統一。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 如何為 config 欄位命名，以不阻礙未來的可能性

## 未來展望
[future-possibilities]: #future-possibilities

### 在 manifest 中的支援

在 manifest 中新增相關欄位，讓 config 可以覆蓋它。

### 依賴版本統一

與 feature 統一不同，依賴版本始終在整個 workspace 範圍內統一，
使得 `Cargo.lock` 無論選擇哪個套件或如何建置都保持一致。

這可能會掩蓋最小版本的 bug。
若某個版本需求（version-req）比所需的低，`-Zminimal-versions` 在 workspace 中有其他更高版本需求的情況下不會解析到那個版本以顯示問題。
我們有 `-Zdirect-minimal-versions`，若 workspace 成員沒有所有 workspace 中最低的版本需求則會報錯，但這很脆弱。

若你的 workspace 包含多個不同的最低支援 Rust 版本（MSRV），
當你為某個高 MSRV 套件的依賴項設定了一個使低 MSRV 套件的 MSRV 需求失效的版本需求時，
你將無法驗證你的 MSRV。

我們可以提供每套件 `Cargo.lock` 檔案的選擇性支援（opt-in）。對於建置，
這可以類似於 `resolver.feature-unification = "package"` 來實作。

這可能會遇到以下問題：
- `cargo update` 以 workspace 為導向
- 第三方更新工具

對於 MSRV 的情況，只有當你在本地使用最新版本進行開發，
然後透過某個 CI 工作解析到你的 MSRV 時，這才會有幫助。

### 在其他設定中統一 feature

[`workspace.resolver = "2"`](https://doc.rust-lang.org/cargo/reference/resolver.html#features) 從以下情境中移除了統一：
- 跨平台建置目標統一
- `build-dependencies` / `dependencies` 統一
- `dev-dependencies` / `dependencies` 統一（除非啟用了 dev 建置目標）

根據我們的設計方式，此解決方案可能足夠好，
足以重新評估 [build-target features](https://github.com/rust-lang/rfcs/pull/3374)，
因為我們可以提供讓使用者選擇退出建置目標統一的方式。

與 `resolver.incompatible-rust-version` 類似，此處的解決方案將會覆蓋 `workspace.resolver` 的預設值。

`cargo hakari` 透過 [`unify-target-host`](https://docs.rs/cargo-hakari/latest/cargo_hakari/config/index.html#unify-target-host) 提供對 `build-dependencies` / `dependencies` 統一的控制：
- [`none`](https://docs.rs/hakari/0.17.4/hakari/enum.UnifyTargetHost.html#variant.None)：不在目標和主機 feature 集合之間進行任何統一。
  - 與 `resolver = "2"` 相同
- [`unify-if-both`](https://docs.rs/hakari/0.17.4/hakari/enum.UnifyTargetHost.html#variant.UnifyIfBoth)：在目標和主機 feature 集合之間進行統一，但僅當依賴項同時在平台目標和主機上建置時。
- [`replicate-target-on-host`](https://docs.rs/hakari/0.17.4/hakari/enum.UnifyTargetHost.html#variant.ReplicateTargetOnHost)：在平台目標和主機 feature 集合之間進行統一，並將所有僅限目標的條目也複製到主機。
- [`auto`](https://docs.rs/hakari/0.17.4/hakari/enum.UnifyTargetHost.html#variant.Auto)（預設）：若 workspace 成員可能為主機建置（作為 proc-macro 或 build-dependency 使用），則選擇 `replicate-target-on-host`

`unify-target-host` 可能與 [`-Ztarget-applies-to-host`](https://doc.rust-lang.org/nightly/cargo/reference/unstable.html#target-applies-to-host) 有所關聯

對於 Oxide 而言，`unify-target-host` 將建置單元從 1900 個減少到 1500 個，大幅改善了編譯時間，詳見 https://github.com/oxidecomputer/omicron/pull/4535
若整合到 cargo 中，當前 `cargo-hakari` 的維護者將不再有繼續維護的使用案例。

若我們像 `resolver = "1"` 一樣支援 `dev-dependencies` / `dependencies` 統一，
可能有助於像 `cargo miri` 這樣的情況，
其中透過 `dev-dependencies` 啟用了 `libc` 的某個 feature，
導致本地開發時 `cargo build` 和 `cargo test` 之間無法重複使用建置結果。

在協助解決此案例的同時，我們應明確說明這也可能造成問題：
- `fail` 會將失敗注入你的正式程式碼，只希望在測試時啟用
- 測試通常為 `no_std` 套件的依賴項啟用 `std`
- 我們被告知有關於私鑰的使用案例，其中 `Clone` 只在測試時提供而非正式環境，以協助防止機密的洩漏
