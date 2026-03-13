> 本文為 [RFC 3698](https://rust-lang.github.io/rfcs/3698-declarative-derive-macros.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `macro_derive`
- Start Date: 2024-09-20
- RFC PR: [rust-lang/rfcs#3698](https://github.com/rust-lang/rfcs/pull/3698)
- Rust Issue: [rust-lang/rust#143549](https://github.com/rust-lang/rust/issues/143549)

## 摘要
[summary]: #summary

支援透過 `macro_rules!` 巨集來實作 `derive(Trait)`。

## 動機
[motivation]: #motivation

許多 crate 支援使用 `derive(Trait)` 來推導其 trait。目前，這需要在獨立的 crate 中定義 proc macro，通常會帶入多個額外的依賴項，大幅增加編譯時間，且通常需要透過 feature flag 來啟用，使用者必須記得手動開啟。

然而，許多常見的 derive 使用情境並不需要比普通 `macro_rules!` 巨集更強大的功能。支援這些常見情境將使許多 crate 不再需要定義 proc macro，減少依賴項與編譯時間，並能無條件提供這些巨集，而不需要使用者啟用 feature。

[`macro_rules_attribute`](https://crates.io/crates/macro_rules_attribute) crate 定義了 proc macro，允許將宣告式巨集作為 derive 來呼叫，顯示了對此功能的需求。此功能將允許完全不需要 proc macro 就能定義此類 derive，並支援與 proc macro 相同的呼叫語法。

該 crate 的 derive 功能在[生態系中有廣泛的使用](https://github.com/search?q=macro_rules_attribute%3A%3Aderive&type=code)。

`derive` 巨集有一個標準語法，Rust 使用者已習以為常地用它來定義 trait；這促使我們為使用者提供一種方式，讓宣告式巨集也能使用這個機制。attribute 或 `macro_name!` 呼叫可以達到相同目的，但不如 `derive(Trait)` 直觀地表達巨集的用途，且會賦予巨集更多權力來改寫底層定義。Derive 巨集簡化了像 rust-analyzer 這類工具的處理，因為它們可以確知 derive 巨集不會改變底層項目定義。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

你可以透過定義帶有一個或多個 `derive()` 規則的 `macro_rules!` 巨集來實作 `derive(MyTrait)`。這樣的巨集可以基於 struct、enum 或 union 建立新的項目。請注意，巨集只能附加新的項目；它無法修改所套用的項目。

例如：

```rust
trait Answer { fn answer(&self) -> u32; }

macro_rules! Answer {
    // Simplified for this example
    derive() (struct $n:ident $_:tt) => {
        impl Answer for $n {
            fn answer(&self) -> u32 { 42 }
        }
    };
}

#[derive(Answer)]
struct Struct;

fn main() {
    let s = Struct;
    assert_eq!(42, s.answer());
}
```

使用 `macro_rules!` 定義的 derive 巨集遵循與其他巨集相同的作用域規則，並可透過任何能解析到它們的路徑來呼叫。

Derive 巨集可以與同名的 trait 共用相同的路徑。例如，名稱 `mycrate::MyTrait` 可以同時指向 `MyTrait` trait 和 `derive(MyTrait)` 的巨集。這與現有的 derive 巨集行為一致。

如果 derive 巨集為該型別產生 trait impl，它可能會想加上 [`#[automatically_derived]`](https://doc.rust-lang.org/reference/attributes/derive.html#the-automatically_derived-attribute) 屬性，以利於診斷訊息。

如果 derive 巨集錯誤地輸出了它所套用的 token stream（導致重複的項目定義），編譯器應在重複項目的錯誤訊息中提示使用者該巨集定義有誤，並提醒使用者 derive 巨集只能附加新項目。

`derive()` 規則可以標記為 `unsafe`：
`unsafe derive() (...) => { ... }`。
呼叫使用標記為 `unsafe` 規則的 derive 需要使用 `unsafe` derive 語法：
`#[derive(unsafe(DangerousDeriveMacro))]`

在未使用 unsafe derive 語法的情況下呼叫 unsafe derive 規則會產生編譯錯誤。在沒有 unsafe derive 的情況下使用 unsafe derive 語法會觸發「unused unsafe」lint。（RFC 3715 定義了 proc macro derive 的等效機制。）

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

巨集的文法擴展如下：

> _MacroRule_ :\
> &nbsp;&nbsp; ( `unsafe`<sup>?</sup> `derive` `(` `)` )<sup>?</sup>  _MacroMatcher_ `=>` _MacroTranscriber_

_MacroMatcher_ 匹配 attribute 所套用的整個構造，接收的內容與同一位置的 proc-macro-based attribute 完全相同。

（`derive` 後的空括號為將來接受引數的 derive 保留了語法空間，届時它們會被匹配引數的第二個 _MacroMatcher_ 取代。）

使用 `unsafe derive` 規則的 derive 呼叫如果未使用 `unsafe` derive 語法，將會產生錯誤。使用 `derive` 規則（不帶 `unsafe`）的 derive 呼叫如果使用了 `unsafe` derive 語法，將會觸發「unused unsafe」lint。單一 derive 巨集可以同時擁有 `derive` 和 `unsafe derive` 規則，例如只有部分呼叫是 unsafe 的情況。

此文法新增是向後相容的：先前 _MacroRule_ 只能以 `(`、`[` 或 `{` 開頭，因此解析器可以輕易區分以 `derive` 或 `unsafe` 開頭的規則。

為現有巨集新增 `derive` 規則是一個 semver 相容的變更，但在實務上這可能不太常見。

如果使用者將一個沒有任何 `derive` 規則的巨集作為 derive 來呼叫，編譯器應給出明確的錯誤訊息，說明該巨集因為沒有任何 `derive` 規則而無法作為 derive 使用。

## 缺點
[drawbacks]: #drawbacks

此功能無法涵蓋生態系中 *所有* proc macro 的使用情境，且其存在可能會對 crate 維護者產生社會壓力，促使他們轉換，即使結果更難維護。我們可以且應該努力避免此類壓力，例如提供一篇包含指引的文章，讓 crate 維護者在回應此類請求時可以引用。

在穩定此功能之前，我們應收集 crate 維護者的回饋，並可能進一步改進 `macro_rules` 以使其更易於支援他們的使用情境。此功能將提供動力去評估許多先前未使用 `macro_rules` 撰寫的新使用情境，我們應考慮提升使用體驗的改進，以更好地支援這些使用情境。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

新增此功能將使生態系中許多 crate 能夠移除其 proc macro crate 及相應的依賴項，並減少建構時間。

這也將使 derive 巨集能夠使用 `$crate` 機制來引用定義 crate，這比 proc macro 中目前用來達成相同目標的機制更為簡單。

以此方式定義的巨集可以更容易地支援快取，因為它們無法依賴任意未指定的輸入。

Crate 也可以定義 `macro_rules!` 巨集，並鼓勵使用者使用現有語法如 `macroname! { ... }` 來呼叫它們，而非使用 derive。這可以提供相同的功能，但不會支援使用者習慣的語法，且無法與現有的 proc-macro-based derive 保持 semver 相容性。此外，這也不會保留 derive 巨集通常具有的特性——它們無法改變所套用的項目。

定義 attribute 巨集的機制可以讓人們撰寫像 `#[derive_mytrait]` 這樣的 attribute，但這無法與現有的 derive 語法相容。

我們可以允許 `macro_rules!` derive 巨集輸出替換的 token stream。這會與 proc macro 不允許這樣做的限制不一致，但它會賦予巨集更多能力，並簡化某些使用情境。值得注意的是，這會使 derive 巨集能夠輕易地重新輸出一個帶有另一個 `derive` 的結構。

我們可以允許直接將 `macro_rules!` derive 巨集作為 function-like 巨集來呼叫。考慮到 derive 巨集的僅附加特性與一般 function-like 巨集的行為差異，這可能造成混淆。然而，這對程式碼重用可能有潛在的用處。

### 語法替代方案

除了使用 `derive()` 規則，我們可以讓 `macro_rules!` 巨集使用 `#[macro_derive]` attribute，類似於 proc macro 使用的 `#[proc_macro_derive]` attribute。

然而，這會與 RFC 3697 中定義的 `attr()` 規則不一致。這也會使未來新增參數化 derive 更加困難（例如 `derive(MyTrait(params))`）。

## 先前技術
[prior-art]: #prior-art

我們長期以來一直擁有基於 proc macro 的 derive 巨集，生態系對其有廣泛使用。

[`macro_rules_attribute`](https://crates.io/crates/macro_rules_attribute) crate 定義了 proc macro，允許將宣告式巨集作為 derive 來呼叫，顯示了對此功能的需求。此功能將允許完全不需要 proc macro 就能定義此類 derive，並支援與 proc macro 相同的呼叫語法。

該 crate 的 derive 功能在[生態系中有廣泛的使用](https://github.com/search?q=macro_rules_attribute%3A%3Aderive&type=code)。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

在穩定此功能之前，我們應確保巨集有一種機制，能確保產生 impl 時的錯誤不會導致因缺少 impl 而引發一連串額外錯誤。這可能採用後備 impl 的形式，例如。

在穩定此功能之前，我們應確保它在常見情況下不會產生明顯更差的錯誤訊息。

在穩定此功能之前，我們應收集 crate 維護者的回饋，並可能進一步改進 `macro_rules` 以使其更易於支援他們的使用情境。此功能將提供動力去評估許多先前未使用 `macro_rules` 撰寫的新使用情境，我們應考慮提升使用體驗的改進，以更好地支援這些使用情境。

在穩定此功能之前，我們應有明確的公開指引，建議不要對 crate 維護者施壓以快速採用此功能，並鼓勵 crate 維護者在此類請求出現時引用該指引。

## 未來的可能性
[future-possibilities]: #future-possibilities

我們應提供一種方式讓 derive 巨集能夠呼叫其他 derive 巨集。`macro_rules_attribute` crate 包含一個 `derive_alias` 機制，若有呼叫另一個 derive 巨集的方法，我們可以輕易地實作它。

我們應提供一種方式在不直接附加在該 struct 上的情況下對其執行 `derive`。（這可能也需要類似編譯期反射機制的支援。）

我們可以支援向 derive 巨集傳遞參數（例如 `#[derive(Trait(params), OtherTrait(other, params))]`）。這可能受益於在 `macro_rules!` 巨集宣告內部使用 `derive(...)` 規則，類似於 RFC 3697 中提議的 `attr(...)` 規則。

未來如果我們支援類似 `const Trait` 或類似的 trait 修飾符，我們會想要支援 `derive(const Trait)`，並定義 `macro_rules!` derive 如何處理它。

我們應提供一種方式讓 `macro_rules!` 巨集能提供更好的錯誤報告，包含 span 資訊，而不是只指向巨集本身。

我們可能想要支援錯誤恢復，使 derive 可以產生錯誤但仍提供足夠資訊，讓剩餘的編譯能夠進行到足以有效報告後續錯誤的程度。

隨著人們測試此功能並遇到 `macro_rules!` 解析的限制，我們應考慮新增額外功能以使其更容易用於各種使用情境。

我們可以提供一個巨集匹配器來匹配整個 struct 欄位，並搭配語法（基於巨集 metavariable 表達式）來提取欄位名稱或型別（例如 `${f.name}`）。這將透過利用編譯器自身的解析器來簡化許多常見情況。

我們可以對其他各種高階構造做相同的事。

我們可能想要提供簡單的輔助工具來產生 / 傳播 `where` bounds，否則在 `macro_rules!` 巨集中處理這些會相當複雜。

我們可能想要新增一個 lint 來規範巨集名稱，鼓勵有 derive 規則的巨集使用 `CamelCase` 名稱，而鼓勵沒有 derive 規則的巨集使用 `snake_case` 名稱。

### 輔助 attribute 的命名空間與衛生性

我們應提供一種方式讓 derive 巨集能定義輔助 attribute（[惰性 attribute](https://doc.rust-lang.org/reference/attributes.html#active-and-inert-attributes)，存在的目的是讓 derive 巨集解析並據此行動）。此類 attribute 在 proc macro derive 中受支援；然而，此類 attribute 沒有命名空間，因此目前存在相容性風險，因為它們可能發生衝突。我們應提供一種有命名空間且符合衛生性的機制來定義和使用輔助 attribute。

例如，我們是否可以在標準函式庫中使用 `pub macro_helper_attr! skip`，並將其置於 `core::derives` 或類似的命名空間下？我們是否可以讓巨集以命名空間方式解析它，使得：
- 如果你寫 `#[core::derives::skip]`，巨集能匹配它
- 如果你 `use core::derives::skip;` 並寫 `#[skip]`，巨集能匹配它
- 如果你 `use elsewhere::skip`（或完全沒有 import）並寫 `#[skip]`，巨集 *不會* 匹配它

我們已經有巨集與名稱解析之間的 *某些* 互動，以支援有命名空間的 `macro_rules!` 巨集。類似的機制是否可行？

（我們仍需要指定巨集匹配這些輔助 attribute 的確切機制。）
