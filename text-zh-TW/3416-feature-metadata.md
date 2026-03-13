> 本文為 [RFC 3416](https://rust-lang.github.io/rfcs/3416-feature-metadata.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: feature-metadata
- Start Date: 2023-04-14
- RFC PR: [rust-lang/rfcs#3416](https://github.com/rust-lang/rfcs/pull/3416)
- Rust Issue:
  [rust-lang/cargo#14157](https://github.com/rust-lang/cargo/issues/14157)

## 摘要

[summary]: #summary

本 RFC 新增一種「詳細」的 feature 定義方式：
```toml
[features]
# 等同於 `foo = []`
foo = { enables = [] }
```

此舉是為了解除以下 RFC 的封鎖：

- [Cargo feature 說明文件](https://github.com/rust-lang/rfcs/pull/3485)
- [Cargo feature 棄用](https://github.com/rust-lang/rfcs/pull/3486)
- [Cargo feature 可見性](https://github.com/rust-lang/rfcs/pull/3487)

## 動機

[motivation]: #motivation

Feature 被廣泛使用，常見用途包括減少相依套件數量、隔離依賴 `std` 或 `alloc` 的程式碼段落，或隱藏尚不穩定的 API。由於使用如此普遍，許多較大型的 crate 最終會擁有數十個 feature gate，例如 [`tokio`] 就有 24 個。儘管 feature 是 crate 結構的重要組成部分，目前仍有一些缺乏優雅解決方案的限制：

- 文件撰寫困難，函式庫作者往往需要手動維護一張說明表格
- 沒有辦法棄用舊有的 feature，以協助 crate 維持語意化版本（semver）合規性
- Feature 無法以任何方式隱藏，以限制其使用

本 RFC 提出一個計劃，將這些資訊加入 `Cargo.toml`，以解決上述問題。

## 使用指南說明

[guide-level-explanation]: #guide-level-explanation

使用方式十分簡單：feature 將可以用表格（table）的形式來定義，而不再僅限於相依陣列。以下是 `Cargo.toml` 的範例片段，展示了新的可能性：

```toml
[features]
# 現有的設定方式仍然有效
foo = []
# 新的設定方式
bar = { enables = ["foo"], doc = "simple docstring here"}
baz = { enables = ["foo"], public = false}
qux = { enables = [], deprecated = true }
quux = { enables = [], deprecated = { since = "1.2.3", note = "don't use this!" } }

# Feature 也可以是完整的表格，適用於較長的說明
[features.corge]
enables = ["bar", "baz"]
doc = """
# corge

This could be a longer description of this feature
"""
```

`enables` 鍵等同於現有的陣列，用於描述某個 feature 所啟用的其他 feature。例如，`foo = ["dep:serde", "otherfeat"]` 與 `foo = { enables = ["dep:serde", "otherfeat"] }` 完全相同。

其他所有鍵的說明詳見各自的 RFC。

### 一般實作與使用方式

這些新鍵的使用情境可能會隨時間發展，但最簡單的應用之一是搭配 `cargo add` 的資訊輸出：

```text
crab@rust foobar % cargo add regex
    Updating crates.io index
      Adding regex v1.7.3 to dependencies.
             Features:
             + perf             Enables all performance related features
             + perf-dfa         Enables the use of a lazy DFA for matching
             + perf-inline      Enables the use of aggressive inlining inside
                                match routines
             + perf-literal     Enables the use of literal optimizations for
                                speeding up matches
             + std              When enabled, this will cause regex to use the
                                standard library
             + unicode          Enables all Unicode features
             - deprecated (D)   Not a real feature, but it could be

    Updating crates.io index
```

像 `aho-corasick`、`memchr` 或 `use_std` 這樣的 feature 很可能會設定為 `public = false`，因為它們並未列在 crate 的說明頁面上。

## 參考層級說明

[reference-level-explanation]: #reference-level-explanation

`enables` 將取代目前既有的 feature 相依陣列，語意維持不變。

這是一個必填鍵。如果沒有任何需求，應提供空串列（`enables = []`）。此內容已存在於 index 中。

這個新語法的可用性不應要求提升 MSRV（最低支援的 Rust 版本）。這意味著如果你在 `Cargo.toml` 中使用 `feature_name = []`，則發布的 `Cargo.toml` 也應如此。然而，使用 `feature_name = { enables = [] }` 是否需要為你發布套件的使用者提升 MSRV，我們將其視為實作細節，因為我們尚未積極簡化維護獨立開發版與發布版 MSRV 的工作流程。

## 缺點

[drawbacks]: #drawbacks

- 增加了 Cargo 的複雜度。解析本身很簡單，但具體的實作細節確實會增加測試的範疇
- 擴充 `Cargo.toml` 的結構定義（schema），尤其是讓某個欄位支援額外的型別，會對第三方解析器造成破壞性影響

## 理由與替代方案

[rationale-and-alternatives]: #rationale-and-alternatives

本 RFC 對 Index Summaries 沒有影響，未來的 RFC 需要針對此部分進行處理。

### 命名

- `enables` 比 `enable` 在行內閱讀起來更自然
- 對於非母語英文使用者來說，`enables` 可能比 `activates` 更容易理解
- `required` 在其他地方用於表示「如果滿足條件，此項目應自動可用」

### 結構定義

我們可以將特殊的 feature 語法（`dep:` 等）拆分為獨立欄位，但我們偏好從「簡單」結構定義到「詳細」結構定義的轉換能像 `dependencies` 一樣簡單直觀。不過，對於新功能，我們可能更傾向於使用新欄位而非增加更多語法，就像[停用預設 feature](https://github.com/rust-lang/cargo/issues/3126) 的做法一樣。

## 先前藝術

[prior-art]: #prior-art

## 未解決的問題

[unresolved-questions]: #unresolved-questions

## 未來可能性

[future-possibilities]: #future-possibilities

- [Cargo feature 說明文件](https://github.com/rust-lang/rfcs/pull/3485)
- [Cargo feature 棄用](https://github.com/rust-lang/rfcs/pull/3486)
- [Cargo feature 可見性](https://github.com/rust-lang/rfcs/pull/3487)
- [Cargo feature 穩定性](https://github.com/rust-lang/cargo/issues/10881)

[cargo #12335]: https://github.com/rust-lang/cargo/issues/12235
[cargo #10882]: https://github.com/rust-lang/cargo/issues/10882
[`cargo-info`]: https://github.com/rust-lang/cargo/issues/948
[`deprecated`]: https://doc.rust-lang.org/reference/attributes/diagnostics.html#the-deprecated-attribute
[`deprecated-suggestions`]: https://github.com/rust-lang/rust/issues/94785
[discussion on since]: https://github.com/rust-lang/rfcs/pull/3416#discussion_r1172895497
[`public_private_dependencies`]: https://rust-lang.github.io/rfcs/1977-public-private-dependencies.html
[`rustdoc-cargo-configuration`]: https://github.com/rust-lang/rfcs/pull/3421
[`tokio`]: https://docs.rs/crate/tokio/latest/features
[visibility attribute]: https://ant.apache.org/ivy/history/latest-milestone/ivyfile/conf.html
