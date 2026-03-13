> 本文為 [RFC 2495](https://rust-lang.github.io/rfcs/2495-min-rust-version.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `min_rust_version`
- Start Date: 2018-06-28
- RFC PR: [rust-lang/rfcs#2495](https://github.com/rust-lang/rfcs/pull/2495)
- Rust Issue: [rust-lang/rust#65262](https://github.com/rust-lang/rust/issues/65262)

## 摘要
[summary]: #summary

在 `Cargo.toml` 的 package 區段中新增 `rust` 欄位，用於指定 crate 的最低支援 Rust 版本（MSRV，Minimum Supported Rust Version）：
```toml
[package]
name = "foo"
version = "0.1.0"
rust = "1.30"
```

## 動機
[motivation]: #motivation

目前 crate 沒有正式指定 MSRV 的方式。因此，使用者在不實際建置 crate 的情況下，無法確認 crate 是否能在他們的工具鏈上建置。這也引發了關於如何處理 MSRV 變動時 crate 版本更新的爭論——保守的做法是將此類變更視為破壞性變更，這可能妨礙生態系整體採用新功能，或導致版本號膨脹，使下游 crate 難以保持最新狀態。另一方面，較寬鬆的做法則可能導致使用舊版編譯器的使用者遭遇 crate 建置失敗。

## 導引層級說明
[guide-level-explanation]: #guide-level-explanation

若您針對特定 MSRV 進行開發，請在 `Cargo.toml` 的 `[package]` 區段新增 `rust` 欄位，其值設為目標 Rust 版本。若您建置的 crate 依賴某個 MSRV 高於目前工具鏈版本的相依套件，`cargo` 將回傳一個編譯錯誤，說明該相依套件及其 MSRV。此行為可透過 `--no-msrv-check` 旗標停用。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

在建置過程中（包含 `run`、`test`、`benchmark`、`verify` 與 `publish` 子指令），`cargo` 將檢查相依樹中所有排定建置或檢查的 crate 的 MSRV 需求。屬於相依樹但不會被建置的 crate 將排除在此檢查之外（例如目標相依或選用的 crate）。

`rust` 欄位應遵守以下最低要求：
- 值必須為 semver 格式的版本，**不含**範圍運算子。請注意 "1.50" 是合法的值，意指 "1.50.0"。
- 版本不得大於目前的穩定版工具鏈（此項目將由 crates.io 在上傳 crate 時進行檢查）。
- 版本不得小於 1.27（即 `package.rust` 欄位從錯誤改為警告的版本）。
- 版本不得小於所使用 edition 的發布版本，例如 `rust = "1.27"` 與 `edition = "2018"` 的組合是無效的。

## 未來工作與擴充
[future-work]: #future-work

### 影響版本解析

`rust` 欄位的值（明確指定或由 `cargo` 自動選擇）將用於選擇適當的相依套件版本。

舉例來說，假設您的 crate 依賴 crate `foo`，而 `foo` 共有 10 個已發布版本，從 `0.1.0` 到 `0.1.9`。在 `0.1.0` 到 `0.1.5` 的版本中，發送至 crates.io 的 `Cargo.toml` 裡的 `rust` 欄位值為 "1.30"，其餘版本則為 "1.40"。此時若您以 Rust 1.33 建置專案，`cargo` 將選擇 `foo v0.1.5`；只有在使用 Rust 1.40 或更高版本建置時，才會選擇 `foo v0.1.9`。但若您嘗試以 Rust 1.29 建置，cargo 將回報錯誤。

同時也會檢查 `rust` 欄位的值。在建置 crate 時，`cargo` 將確認所有上游相依套件是否能以指定的 MSRV 建置（即確認給定 crate 與 Rust 版本約束是否存在可行解）。在此過程中，已被撤銷（yanked）的 crate 將被忽略。

實作此功能有望讓我們終結長久以來關於 MSRV 升版是否屬於破壞性變更的爭論，並讓 crate 作者在升版其 MSRV 時感到較少顧慮。（不過，對於 1.0 後的 crate 而言，在升版 MSRV 時同時升版次要版本可能是個實用的慣例，以便透過修補版本發布修復重大問題的向後移植版本）

請注意，上述針對相依套件版本解析的 MSRV 約束與檢查可透過 `--no-msrv-check` 選項停用。

### 發布時檢查 MSRV

`cargo publish` 將檢查上傳時所使用的工具鏈版本是否符合 `rust` 欄位中指定的版本。若工具鏈版本不符，`cargo` 將拒絕上傳 crate。此機制作為防護措施，可避免因意外升版 MSRV 而使用不正確的 `rust` 值。此檢查可透過現有的 `--no-verify` 選項停用。

### 使 `rust` 欄位成為必填

未來（可能在下一個 edition）我們可以對新上傳的 crate 要求 `rust` 欄位為必填。對於較舊的 crate，MSRV 將由 `edition` 欄位決定。換言之，`edition = "2018"` 將隱含 `rust = "1.31"`，而 `edition = "2015"` 將隱含 `rust = "1.0"`。

`cargo init` 將使用所用工具鏈的版本。

### 基於 `cfg` 的 MSRV

部分 crate 可能因目標架構或已啟用的功能而有不同的 MSRV。在此類情況下，描述 MSRV 如何依賴這些因素可能很有用，例如以下方式：
```toml
[package]
rust = "1.30"

[target.x86_64-pc-windows-gnu.package]
rust = "1.35"

[target.'cfg(feature = "foo")'.package]
rust = "1.33"
```

`target` 區段中所有 `rust` 的值應等於或大於 `package` 區段中指定的 `rust` 值。

若目標條件為真，`cargo` 將使用該區段的 `rust` 值。若多個目標區段的條件均為真，則取最大值。

### Nightly 與穩定版

部分 crate 可能傾向於只針對最新的穩定版或 nightly 工具鏈。除版本號之外，我們還可以允許使用 `stable` 和 `nightly` 值，以宣告維護者不為該 crate 追蹤 MSRV。

對於一些前沿 crate（如 `rocket`），這些 crate 在 Nightly 更新時頻繁發生建置失敗，指定 crate 可建置的確切 Nightly 版本可能很有用。實現此目標的一種方式是使用以下語法：
- 自動選擇：`"nightly"` 此變體的行為與 `"stable"` 相同，即取當前的 nightly 版本，並以「大於等於」的約束使用。
- 單一版本：`"nightly: 2018-01-01"`（主要變體）
- 列舉：`"nightly: 2018-01-01, 2018-01-15"`
- 類 semver 條件：`"nightly: >=2018-01-01"`、`"nightly: >=2018-01-01, <=2018-01-15"`、`"nightly: >=2018-01-01, <=2018-01-15, 2018-01-20"`（後者被解釋為 `(version >= 2018-01-01 && version <= 2018-01-20) || version == 2018-01-20"`）

此類限制可能相當嚴格，但希望此功能只被少數 crate 所使用。

## 缺點
[drawbacks]: #drawbacks

- 宣告 MSRV（即使有相關檢查）並不能保證 crate 能在指定的 MSRV 上正確運作，只有適當的 CI 測試才能做到這一點。
- 更複雜的相依套件版本解析演算法。
- `cargo publish` 在 `rust = "stable"` 時所選擇的 MSRV 可能過於保守。

## 替代方案
[alternatives]: #alternatives

- 自動計算 MSRV。
- 什麼都不做，依賴 [LTS 版本](https://github.com/rust-lang/rfcs/pull/2483)來升版 crate 的 MSRV。
- 允許基於版本和路徑的 `cfg` 屬性，如 [RFC 2523](https://github.com/rust-lang/rfcs/pull/2523) 中所提議的。

## 先前技藝
[prior-art]: #prior-art

先前的提案：
- [RFC 1707](https://github.com/rust-lang/rfcs/pull/1707)
- [RFC 1709](https://github.com/rust-lang/rfcs/pull/1709)
- [RFC 1953](https://github.com/rust-lang/rfcs/pull/1953)
- [RFC 2182](https://github.com/rust-lang/rfcs/pull/2182)（可以說此提案偏離了原本的主題）

## 未解決的問題
[unresolved]: #unresolved-questions

- 名稱的選擇：`rust` vs `rustc` vs `min-rust-version`
- 是否需要額外的檢查？
- 更完善的版本解析演算法說明。
- Nightly 版本如何與「基於 cfg 的 MSRV」配合運作？
