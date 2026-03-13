> 本文為 [RFC 3697](https://rust-lang.github.io/rfcs/3697-declarative-attribute-macros.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `macro_attr`
- Start Date: 2024-09-20
- RFC PR: [rust-lang/rfcs#3697](https://github.com/rust-lang/rfcs/pull/3697)
- Rust Issue: [rust-lang/rust#143547](https://github.com/rust-lang/rust/issues/143547)

## 摘要
[summary]: #summary

支援定義可作為屬性巨集使用的 `macro_rules!` 巨集。

## 動機
[motivation]: #motivation

許多 crate 提供屬性巨集。目前，這需要在獨立的 crate 中定義程序巨集（proc macros），通常還需要數個額外的相依套件，這會大幅增加編譯時間，且通常需要透過使用者記得啟用的 feature flag 來控制。

然而，許多屬性巨集的常見使用情境並不需要比普通 `macro_rules!` 巨集更強的能力。支援這些常見情境，將使許多 crate 得以避免定義程序巨集、減少相依套件與編譯時間，並無條件提供這些巨集，而不需要使用者啟用任何 feature。

[`macro_rules_attribute`](https://crates.io/crates/macro_rules_attribute) crate 定義了可將宣告式巨集作為屬性呼叫的程序巨集，說明了此需求的存在。本功能將允許在完全不需要程序巨集的情況下定義此類屬性，並支援與程序巨集相同的呼叫語法。

生態系統中的一些巨集已透過宣告式巨集實作了等同於屬性的功能；例如 [smol-macros](https://crates.io/crates/smol-macros)，它提供了一個 `main!` 巨集，並建議搭配 `macro_rules_attribute::apply` 一起使用。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

在定義 `macro_rules!` 巨集時，你可以在巨集的部分規則前加上 `attr(...)` 前綴，使該巨集可作為屬性使用。屬性的引數（如果有的話）由第一對括號中的 *MacroMatcher* 解析；第二個 *MacroMatcher* 解析屬性所套用的完整結構。產生的巨集可在任何目前屬性能使用的地方運作。

```rust
macro_rules! main {
    attr() ($func:item) => { make_async_main!($func) };
    attr(threads = $threads:literal) ($func:item) => { make_async_main!($threads, $func) };
}

#[main]
async fn main() { ... }

#[main(threads = 42)]
async fn main() { ... }
```

使用 `macro_rules!` 定義的屬性巨集遵循與其他巨集相同的作用域規則，且可透過任何解析至它們的路徑來呼叫。

屬性巨集不得直接或間接地要求自身才能被解析（例如，套用於含有它的模組或項目）。

請注意，單一巨集可以同時擁有 `attr` 和非 `attr` 規則。屬性呼叫只能配對 `attr` 規則，非屬性呼叫只能配對非 `attr` 規則。這允許在不破壞向後相容性的情況下，為現有巨集新增 `attr` 規則。

屬性巨集可以輸出包含另一個屬性的程式碼，包括由屬性巨集提供的屬性。屬性巨集可以利用這一點來遞迴地呼叫自身。

`attr` 規則可以加上 `unsafe` 前綴。以使用了宣告為 `unsafe attr` 的規則的方式呼叫屬性巨集，需要使用 unsafe 屬性語法 `#[unsafe(attribute_name)]`。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

巨集的語法擴展如下：

> _MacroRule_ :\
> &nbsp;&nbsp; ( `unsafe`<sup>?</sup> `attr` _MacroMatcher_ )<sup>?</sup>  _MacroMatcher_ `=>` _MacroTranscriber_

第一個 _MacroMatcher_ 配對屬性的引數，若引數不存在（`#[myattr]`）或為空（`#[myattr()]`），則為空的 token 樹。第二個 _MacroMatcher_ 配對屬性所套用的完整結構，接收的內容與程序巨集形式的屬性在相同位置所接收的完全相同。

只有同時配對屬性引數與屬性所套用結構的規則才會生效。請注意，兩個 `MacroMatcher` 中的捕獲共用同一個命名空間；若嘗試對兩個捕獲使用相同名稱，將產生「重複的 matcher 綁定」錯誤。

使用 `unsafe attr` 規則的屬性巨集呼叫，若未使用 `unsafe` 屬性語法，將產生錯誤。使用 `attr` 規則的屬性巨集呼叫，若使用 `unsafe` 屬性語法，將觸發「unused unsafe」lint。單一屬性巨集可以同時擁有 `attr` 和 `unsafe attr` 規則，例如僅部分呼叫為 unsafe 的情況。

此語法新增具有向後相容性：過去，_MacroRule_ 只能以 `(`、`[` 或 `{` 開頭，因此剖析器可以輕易區分以 `attr` 或 `unsafe` 開頭的規則。

使用 `macro_rules!` 宣告的屬性巨集與使用程序巨集宣告的屬性巨集一樣，都是[主動的（active）](https://doc.rust-lang.org/reference/attributes.html#active-and-inert-attributes)。

為現有巨集新增 `attr` 規則是一項語意版本相容的變更。

若使用者將巨集作為屬性呼叫，但該巨集沒有任何 `attr` 規則，編譯器應給出明確的錯誤訊息，說明該巨集因為沒有任何 `attr` 規則而無法作為屬性使用。

## 缺點
[drawbacks]: #drawbacks

本功能並不足以涵蓋生態系統中程序巨集的*所有*使用情境，其存在可能造成社群壓力，迫使 crate 維護者切換，即使結果反而更難維護。

在穩定此功能之前，我們應該蒐集 crate 維護者的回饋，並可能進一步改進 `macro_rules`，使其更易於滿足他們的使用情境。本功能將促使我們評估許多先前未使用 `macro_rules` 撰寫的新使用情境，我們應該考慮生活品質（quality-of-life）的改進，以更好地支援這些情境。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

新增此功能將允許生態系統中許多 crate 捨棄其程序巨集 crate 及對應的相依套件，並縮短建置時間。

這也將使屬性巨集能夠使用 `$crate` 機制來參照定義它們的 crate，這比程序巨集中為達相同目的而使用的機制更為簡潔。

以此方式定義的巨集可以更容易地支援快取，因為它們不依賴任意的未指定輸入。

Crate 可以改為定義 `macro_rules!` 巨集，並鼓勵使用者使用現有語法（如 `macroname! { ... }`）來呼叫它們。這將提供相同的功能，但不支援人們習慣的語法，也無法與現有基於程序巨集的屬性保持語意版本相容性。

我們可以要求屬性巨集中必須有 `!`（如 `#[myattr!]` 或類似語法）。然而，基於程序巨集的屬性巨集並不要求這一點，這也將使宣告式屬性巨集無法與基於程序巨集的屬性巨集完全相容。

許多巨集會希望分開解析引數和所套用的結構，而非面對兩者的組合爆炸。這個問題並非屬性巨集所獨有。在兩種情況下，標準的解決方案都是在解析其中一個的同時攜帶另一個。

我們可以省略對以相同名稱同時撰寫函式式巨集和屬性巨集的支援。然而，這將阻止 crate 在為現有函式式巨集新增屬性支援時保持向後相容性。

除了或附加於標記個別規則之外，我們可以用 `#[attribute_macro]` 或類似方式標記整個巨集，並允許同時擁有一個屬性巨集和一個非屬性巨集使用相同名稱。

我們可以在第一個和第二個巨集 matcher 之間加入另一個 `=>` 或其他語法。

我們可以使用 `attribute` 而非 `attr`。Rust 通常避免縮寫，除了最常用的結構；然而，`cfg_attr` 為此縮寫提供了先例，且 `attr` 在多個規則中重複出現，這也是縮寫的動機。

## 先前藝術
[prior-art]: #prior-art

我們長期以來擁有基於程序巨集的屬性巨集，生態系統也廣泛使用它們。

[`macro_rules_attribute`](https://crates.io/crates/macro_rules_attribute) crate 定義了可將宣告式巨集作為屬性呼叫的程序巨集，說明了此需求的存在。本功能將允許在完全不需要程序巨集的情況下定義此類屬性，並支援與程序巨集相同的呼叫語法。

生態系統中的一些巨集已透過宣告式巨集實作了等同於屬性的功能；例如 [smol-macros](https://crates.io/crates/smol-macros)，它提供了一個 `main!` 巨集，並建議搭配 `macro_rules_attribute::apply` 一起使用。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

屬性巨集是否允許透過在輸出中輸出該屬性來遞迴地呼叫自身？如果在技術上允許這樣做沒有問題，那我們就應該這樣做，以支援簡單的遞迴（例如，透過呼叫相同的規則來處理預設值，如同它們被明確指定一樣）。

目前是否有任何我們允許使用屬性的地方，但由於實作上的考量，難以允許使用 `macro_rules` 屬性？（例如，目前允許屬性但不允許程序巨集屬性的地方。）

在穩定此功能之前，我們應確保它在常見情況下不會產生明顯更差的錯誤訊息。

在穩定此功能之前，我們應該蒐集 crate 維護者的回饋，並可能進一步改進 `macro_rules`，使其更易於滿足他們的使用情境。本功能將促使我們評估許多先前未使用 `macro_rules` 撰寫的新使用情境，我們應該考慮生活品質的改進，以更好地支援這些情境。

## 未來可能性
[future-possibilities]: #future-possibilities

我們也應該提供一種以宣告式方式定義 `derive` 巨集的方法。

我們應該提供一種讓 `macro_rules!` 巨集能夠提供更好錯誤回報的方法，包含 span 資訊，而不只是指向巨集本身。

我們可能希望對 `unsafe` 的要求提供更細粒度的控制，使屬性巨集更容易在某些情況下是安全的、在其他情況下是 unsafe 的（例如，僅在提供特定參數時才是 unsafe）。

隨著人們測試此功能並遇到 `macro_rules!` 解析的限制，我們應考慮新增額外的功能，使其在各種使用情境下更易於使用。

部分使用情境涉及多個屬性巨集，使用者期望能以任意順序套用它們。例如，`#[test]` 和 `#[should_panic]` 可以以任意順序出現在同一個函式上。透過此機制為屬性巨集實作這一點，需要將這兩個屬性都變成巨集，且無論哪個先被呼叫，兩者都必須完成所有的解析工作，可能透過呼叫一個共通的輔助函式來實現。我們應考慮這個機制是否足夠，或者是否應為一組相關的屬性巨集提供另一種機制，使它們可以以任意順序出現。

如果事實證明許多屬性巨集的使用者希望輸出新的 token，但保留他們所套用的 token 不變，我們可能需要為此提供一個方便的機制。
