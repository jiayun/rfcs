> 本文為 [RFC 3491](https://rust-lang.github.io/rfcs/3491-remove-implicit-features.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `remove-implicit-feature`
- Start Date: 2023-09-18
- RFC PR: [rust-lang/rfcs#3491](https://github.com/rust-lang/rfcs/pull/3491)
- Tracking Issue: [rust-lang/cargo#12826](https://github.com/rust-lang/cargo/issues/12826)

## 摘要
[summary]: #summary

預設情況下，cargo 會將任何選用依賴項視為一項
[功能（feature）](https://doc.rust-lang.org/cargo/reference/features.html)。
自 cargo 1.60 起，可以透過宣告一個以 `dep:<name>` 語法啟用該選用依賴項的功能來停用此行為
（參見 [RFC #3143](https://rust-lang.github.io/rfcs/3143-cargo-weak-namespaced-features.html)）。

在下一個版次（edition），cargo 將停止隱式地將選用依賴項暴露為功能，
要求使用者若仍希望公開該依賴項，需明確加入 `foo = ["dep:foo"]`。

## 動機
[motivation]: #motivation

雖然隱式功能提供了一種低開銷的功能定義方式，但：
- 當選用依賴項不打算對外公開時，很容易忘記使用 `dep:`
  - 導致 crate 作者容易使用錯誤的語法而遇到錯誤（[rust-lang/cargo#10125](https://github.com/rust-lang/cargo/issues/10125)）
  - 如果之後移除該功能，可能對使用者造成破壞性變更（[rust-lang/cargo#12687](https://github.com/rust-lang/cargo/pull/12687)）
  - 當 `cargo add` 列出看起來相同的功能時會造成混淆（例如 `cargo add serde` 同時顯示 `derive` 和 `serde_derive`）
  - 當呼叫者引用的是依賴項而非功能時，會產生令人困惑的錯誤
- 將功能名稱與依賴項名稱綁定是一種程式碼壞味道（code smell），因為這將 API 與實作耦合在一起
- 這要求開發者和工具必須處理此特殊情況（[rust-lang/cargo#10543](https://github.com/rust-lang/cargo/issues/10543)）
  - 當然，任何需要支援舊版次的程式碼仍須處理此問題

## 使用者指南說明
[guide-level-explanation]: #guide-level-explanation



更新後的說明文件：

### 選用依賴項
*(取代 [書中的同名章節](https://doc.rust-lang.org/cargo/reference/features.html#optional-dependencies))*

依賴項可以標記為「選用」，這表示它們預設不會被編譯。

例如，假設我們的 2D 影像處理函式庫使用一個外部套件來處理 GIF 影像，
可以這樣表達：

```toml
[features]
gif = ["dep:giffy"]

[dependencies]
giffy = { version = "0.11.1", optional = true }
```

這表示該依賴項只有在啟用 `gif` 功能時才會被包含。

> **注意**：在 202X 版次之前，未透過 `dep:` 引用的選用依賴項會隱式建立對應的功能。

> **注意**：另一種選擇性包含依賴項的方式是使用
> [平台相關依賴項]。與功能不同，這些依賴項是根據目標平台來條件性啟用的。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 現有版次

如同版次變更的慣例，`cargo fix --edition` 將會在需要時自動加入 `foo = ["dep:foo"]` 功能。
若不需要這些功能，使用者可以將其移除，並將對依賴項的引用從 `foo` 改為 `dep:foo`，
同時處理[潛在的破壞性變更](https://doc.rust-lang.org/cargo/reference/semver.html#cargo-remove-opt-dep)。

理想情況下，這將透過 `cargo` 在解析工作區成員套件時，針對未透過 `dep:` 引用的選用依賴項發出
預設允許（allow-by-default）的警告來實現
（[rust-lang/cargo#9088](https://github.com/rust-lang/cargo/issues/9088)），
並使用計畫中的警告控制系統
（[rust-lang/cargo#12235](https://github.com/rust-lang/cargo/issues/12235)）。
該警告將命名為類似 `cargo::implicit_feature` 的名稱，
並歸屬於 `cargo::rust-202X-compatibility` 群組。

建議的提示文字：
```
implicit features for optional dependencies is deprecated and will be unavailable in the 202X edition.
```
此提示可機器自動修復，建議加入 `foo = ["dep:foo"]`。`cargo fix` 接著會插入此功能。

若該系統未能及時就緒，我們也可以在 `cargo fix` 中直接硬編碼此變更。

### 下一個版次

在下一個版次中，此警告將升級為硬性錯誤。

建議的提示文字：
```
unused optional dependency `foo`.  To use it, a feature must activate it with `dep:foo` syntax
```
此提示可機器自動修復，建議加入 `foo = ["dep:foo"]`。

### 其他

為了協助使用者完成此遷移，`cargo add` 將進行更新，
使 `cargo add foo --optional` 在尚未被其他功能引用時，
自動建立 `foo = ["dep:foo"]`
（[rust-lang/cargo#11010](https://github.com/rust-lang/cargo/issues/11010)）。

## 缺點
[drawbacks]: #drawbacks

- 所有功能（而非只是部分功能）現在都需要一些樣板程式碼
- 在下一個版次更新時會造成額外的生態系統動盪

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

我們可以將此改動放入 `rust-202X-compatibility` 而非 `cargo::rust-202X-compatibility` 群組，
這樣在準備下一個版次時只需啟用一個群組，
但代價是使用者可能對「rust」lint 控制 cargo 行為感到困惑。

除了直接報錯之外，選用依賴項也可以：
- 改為私有功能（[RFC #3487](https://github.com/rust-lang/rfcs/pull/3487)）
  - 此需求似乎相對較低，且方式較不直觀
  - 未來仍可過渡至此方案
- 允許透過 `#[cfg(accessible)]` 存取（[RFC #2523](https://rust-lang.github.io/rfcs/2523-cfg-path-version.html)）

## 先例
[prior-art]: #prior-art

## 未解決的問題
[unresolved-questions]: #unresolved-questions

## 未來可能性
[future-possibilities]: #future-possibilities
