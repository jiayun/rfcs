> 本文為 [RFC 0572](https://rust-lang.github.io/rfcs/0572-rustc-attribute.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-11
- RFC PR: [#572](https://github.com/rust-lang/rfcs/pull/572)
- Rust Issue: [#22203](https://github.com/rust-lang/rust/issues/22203)

## 摘要

對未使用的 attribute 進行 feature gate，以維持向後相容性。

## 動機

嚴格解讀目前的向後相容性規則，任何使用新 attribute 的語言功能都無法新增。例如，如果我們希望新增一個功能，將 attribute `#[awesome_deriving(Encodable)]` 展開為 `Encodable` 的實作，那麼任何包含 `#[awesome_deriving]` attribute 用法的既有程式碼都可能被破壞。雖然這類 attribute 在 1.0 正式版程式碼中毫無用處（因為尚不允許語法擴充），但我們仍然面臨程式碼在更新正式版建置後無法編譯的情況。


## 詳細設計

我們新增一個 feature gate `custom_attribute`，禁止使用任何非由編譯器定義或未被其他方式消耗的 attribute。

這透過將 `unused_attribute` lint 提升為 feature gate 檢查來達成（當 gate 開啟時，它會恢復為 lint）。我們也需要確保它在所有其他 lint 之後執行（目前它作為主要 lint 檢查的一部分執行，可能會對實際上稍後被其他 lint 消耗的 attribute 發出警告）。

最終，我們可以嘗試如下所述的命名空間系統，但在未使用的 attribute 被 feature gate 控制的情況下，直到我們開始考慮穩定化 plugin 之前都不需要擔心這個問題。

## 缺點

我看不出太大的缺點（除了下列替代方案可能更有吸引力之外）。這可能會讓希望在 1.0 程式碼中使用自訂 attribute 進行靜態分析的人更加困難。

## 替代方案

### 禁止 `#[rustc_*]` 和 `#[rustc(...)]` attribute

（這是 RFC 中的原始提案）

這對使用者的限制較少，但會限制我們對未來可能引入的任何新 attribute 採用某種形式的命名空間。這不是最理想的，因為到 plugin 穩定化時（也就是使用者定義的 attribute 對正式版程式碼變得有用之時），我們可能已經在編譯器中新增了許多 attribute，而它們的名稱都會很冗長。

### 不做任何變更

如果我們什麼都不做，仍然可以設法新增新的 attribute，但我們需要為此發明新的語法。這可能會以基本的命名空間支援（`#[rustc::awesome_deriving]`）或任意 token tree 支援的形式出現（其使用情境最終可能仍然類似 `#[rustc::awesome_deriving]`）。

這個方案的缺點是，在能夠向編譯器新增任何新 attribute 之前，需要先大幅重構 attribute 的解析與表示方式。

## 未解決的問題

該使用哪個提案——禁止 `#[rustc_*]` 和 `#[rustc]` attribute，還是對所有東西使用 `#[forbid(unused_attribute)]`。

Feature gate 的名稱或許可以改進。
