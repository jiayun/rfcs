> 本文為 [RFC 0430](https://rust-lang.github.io/rfcs/0430-finalizing-naming-conventions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-02
- RFC PR: [rust-lang/rfcs#430](https://github.com/rust-lang/rfcs/pull/430)
- Rust Issue: [rust-lang/rust#19091](https://github.com/rust-lang/rust/issues/19091)

## 摘要

本慣例 RFC 調整並定案了幾個長期以來沿用的事實標準慣例，包含大小寫/底線規則，以及 `unwrap` 方法的角色定位。

關於 `unwrap` 的競爭提案，請參閱[此 RFC](https://github.com/rust-lang/rfcs/pull/328)。

## 動機

這是持續進行中的慣例正式化流程的一部分。這些慣例已被大致遵循許久，但本 RFC 旨在確立幾個最終細節並使其正式生效。

## 詳細設計

### 通用命名慣例

一般而言，Rust 傾向對「型別層級」的構件（型別與 trait）使用 `UpperCamelCase`，對「值層級」的構件使用 `snake_case`。更精確地說，提議（且大致遵循）的慣例如下：

| 項目 | 慣例 |
| ---- | ---------- |
| Crate | `snake_case`（但偏好單一單詞） |
| 模組 | `snake_case` |
| 型別 | `UpperCamelCase` |
| Trait | `UpperCamelCase` |
| 列舉變體 | `UpperCamelCase` |
| 函式 | `snake_case` |
| 方法 | `snake_case` |
| 一般建構子 | `new` 或 `with_more_details` |
| 轉換建構子 | `from_some_other_type` |
| 區域變數 | `snake_case` |
| 靜態變數 | `SCREAMING_SNAKE_CASE` |
| 常數變數 | `SCREAMING_SNAKE_CASE` |
| 型別參數 | 簡潔的 `UpperCamelCase`，通常為單一大寫字母：`T` |
| 生命週期 | 簡短、小寫：`'a` |

#### 細節說明

在 `UpperCamelCase` 中，縮寫詞視為一個單詞：應使用 `Uuid` 而非 `UUID`。在 `snake_case` 中，縮寫詞一律小寫：`is_xid_start`。

在 `UpperCamelCase` 名稱中，多個數字之間可用 `_` 分隔以提高可讀性：使用 `Windows10_1709` 而非 `Windows101709`。

在 `snake_case` 或 `SCREAMING_SNAKE_CASE` 中，「單詞」永遠不應由單一字母構成，除非它是最後一個「單詞」。因此，應使用 `btree_map` 而非 `b_tree_map`，但使用 `PI_2` 而非 `PI2`。

### `unwrap`、`into_foo` 與 `into_inner`

關於 `Option` 和 `Result` 中 `unwrap` 方法的命名，長久以來一直存在[持續](https://github.com/mozilla/rust/issues/13159)[不斷](https://github.com/rust-lang/rust/pull/16436)的[爭議](https://github.com/rust-lang/rust/pull/16436)，[討論](https://github.com/rust-lang/rfcs/pull/328)也涵蓋了標準函式庫中的其他幾個型別。部分問題在於，對某些型別（例如 `BufferedReader`）而言，`unwrap` 永遠不會 panic；但對 `Option` 和 `Result` 來說，呼叫 `unwrap` 等同於斷言其值為 `Some`/`Ok`。

基本上大家都認同，應為 `Option`/`Result` 版本的 `unwrap` 訂立一個明確的術語。提案包括 `assert`、`ensure`、`expect`、`unwrap_or_panic` 等；詳細討論請參閱上方連結。目前尚未形成明確共識。

本 RFC 提出一個簡單的解決方式：對 `Option` 和 `Result` 繼續沿用 `unwrap` 方法名稱，並將*其他*使用 `unwrap` 的地方重新命名以遵循轉換慣例。只要可能，這些不會 panic 的解包操作應命名為 `into_foo`（`foo` 為具體名稱），但對於像 `RefCell` 這樣的泛型型別，使用 `into_inner` 即可。依慣例，這些 `into_` 方法不可 panic；而依（提議的）慣例，`unwrap` 應保留給*可能* panic 的 `into_inner` 轉換使用。

## 缺點

實際上不適用；我們需要定案這些慣例。

## 未解決的問題

這些規則是否還有需要釐清的細節之處？
