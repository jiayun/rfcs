> 本文為 [RFC 2145](https://rust-lang.github.io/rfcs/2145-type-privacy.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2017-09-09
- RFC PR: [rust-lang/rfcs#2145](https://github.com/rust-lang/rfcs/pull/2145)
- Rust Issue: [rust-lang/rust#48054](https://github.com/rust-lang/rust/issues/48054)

## 摘要
[summary]: #summary

記錄型別隱私規則。
將「公開介面中的私有型別」錯誤放寬並轉換為 lint 警告。

## 動機
[motivation]: #motivation

型別隱私已實作，但其規則仍需要被記錄和說明。

「公開介面中的私有型別」檢查器是型別隱私的前身，目前仍存在於編譯器中。
經驗顯示，儘管規則本身簡單且在說明後足夠清晰，「公開介面中的私有型別」錯誤仍常被認為不直觀。
人們常常期望「公開介面中的私有型別」檢查器去檢查它本不應該檢查的事情，或是允許本不應該允許的程式碼，造成混淆。

隨著型別隱私的實作，「公開介面中的私有型別」錯誤已不再嚴格必要，因此可以從語言中移除，從而消除混淆的根源。
然而，及早診斷「公開介面中的私有型別」的情況仍然有助於程式設計師預防大多數用戶端的型別隱私錯誤，因此這類診斷可以轉換為 lint 警告而非完全移除。
Lint 不同於錯誤，可以使用啟發式方法，因此「公開介面中的私有型別」診斷現在可以透過基於可達性的啟發式方法（而非僅依賴區域性 `pub` 標註）更貼近程式設計師的直覺。

## 使用者導引說明
[guide-level-explanation]: #guide-level-explanation

### 型別隱私

型別隱私確保私有於某個模組的型別，若未經匿名化，則無法在該模組外部使用，否則會產生隱私錯誤。
這類似於更熟悉的名稱隱私——確保私有項目或欄位若未經匿名化，則無法在其模組外部被*命名*，否則會產生隱私錯誤。

「使用」一個型別意味著明確地命名它（可能透過 `type` 別名），或是取得該型別的值。

```rust
mod m {
    struct Priv; // 這是私有於模組 `m` 的型別

    // OK，指向私有型別的公開別名
    pub type Alias = Priv;
    pub type AliasOpt = Option<Priv>;

    // OK，回傳私有型別值的公開函式
    pub fn get_value() -> Priv { ... }
}

// ERROR，無法在模組外命名私有型別 `m::Priv`
type X = m::Alias;

// 即使其主要元件（型別建構器）是公開的，但若有私有泛型參數，
// 該型別仍被視為私有。
// ERROR，無法在模組外命名私有型別 `Option<m::Priv>`
type X = m::AliasOpt;

fn main() {
    // ERROR，無法在模組外持有私有型別 `m::Priv` 的值
    let x = m::get_value();
}
```

型別隱私確保私有型別是其模組的實作細節，你可以隨時以任何方式變更它（例如新增或移除方法、新增或移除特徵實作），而無需在其他模組中進行任何更改。

讓我們想像一下，若型別隱私不起作用，你可以透過別名命名私有型別 `Priv`，或在其模組外部取得其值。
然後假設目前這個型別實作了某個特徵 `Trait`。
那麼外部程式碼就可以自由地定義如下函式：
```rust
fn require_trait_value<T: Trait>(arg: T) { ... }
fn require_trait_type<T: Trait>() { ... }
```
並將 `Priv` 傳遞給它們：
```rust
require_trait_value(value_of_priv);
require_trait_type::<AliasOfPriv>();
```
如此一來，`Priv` 實作 `Trait` 就成為一項*要求*，我們再也無法移除它。
型別隱私有助於避免這類非預期的要求。

引入型別隱私的句子包含一個說明——「除非匿名化」。
這意味著私有型別可以透過特徵物件（動態匿名化）、`impl Trait`（靜態匿名化）或一般泛型（同樣是靜態匿名化）洩漏到其他模組中。

```rust
struct Priv;

// 透過定義這樣的函式，你明確承諾它們將始終回傳實作 `Trait` 的東西，
// 也許是 `Priv`，也許是其他型別（這是實作細節）。
impl Trait for Priv {}
pub fn leak_anonymized1() -> Box<Trait> { Box::new(Priv) }
pub fn leak_anonymized2() -> impl Trait { Priv }

// 這裡，我們模組外部的某些程式碼（在 `liballoc` 中）處理我們私有型別的物件，
// 但只知道它們是 `Clone`，對 `liballoc` 中的程式碼而言，
// 容器元素的具體型別是匿名的。
impl Clone for Priv {}
let my_vec: Vec<Priv> = vec![Priv, Priv, Priv];
let my_vec2 = my_vec.clone();
```

型別隱私規則同樣適用於特徵，例如，當特徵別名實作後，你將無法這樣做：
```rust
mod m {
    trait PrivTr {}
    pub trait Alias = PrivTr;
}

// ERROR，無法在模組外命名私有特徵 `m::PrivTr`
fn f<T: m::Alias>() { ... }
```
（特徵物件被視為型別，因此它們由前面的段落涵蓋。）

### 公開介面中的私有型別 lint

以前，型別隱私是透過所謂的「公開介面中的私有型別」錯誤來保障的，這些錯誤以預防的方式運作。
```rust
mod m {
    struct Priv;

    // ERROR，公開介面中存在私有型別 `Priv`。
    pub fn leak() -> Priv { ... }
}

// 無法取得 `Priv` 的值，因為 `leak` 的函式定義本身就是非法的。
let x = m::leak();
```

「公開介面中的私有型別」規則的邏輯非常簡單：若某個型別具有可見性 `vis_type`，則它不能用於可見性為 `vis_interface`（其中 `vis_interface > vis_type`）的項目介面中。
具體而言，以下程式碼是非法的：
```rust
mod outer {
    struct S;

    mod inner {
        pub fn f() -> S { ... }
    }
}
```
原因很簡單——`vis(f) = pub, vis(S) = pub(in outer), pub > pub(in outer)`。
許多人覺得這令人困惑，因為他們期望「公開介面中的私有型別」規則基於 crate 全域可達性，而不是基於區域性 `pub` 標註。
（`S` 和 `f` 都只能從 `outer` 中存取，儘管 `f` 被標記為 `pub`。）

此外，「公開介面中的私有型別」規則被發現
[不足以](https://github.com/rust-lang/rust/issues/30476)
確保型別隱私，因為型別推斷相當聰明。
因此，型別隱私檢查被直接實作——當我們看到值 `m::leak()` 時，我們只需檢查其型別是否為私有，所以「公開介面中的私有型別」規則對編譯器來說已不再嚴格必要。

然而，「公開介面中的私有型別」診斷對人類來說仍然非常有用！
例如，若一個函式定義如下：
```
mod m {
    struct Priv;
    pub fn f() -> Priv { ... }
}
```
由於每次使用都會引起型別隱私錯誤，它在 `m` 外部*保證*無法使用。
這可能不是 `f` 的作者想要的。要麼 `Priv` 應該是公開的，要麼 `f` 應該是私有的。
診斷這類情況很有必要，但也要避免像前面 `outer`/`inner` 範例中的「誤報」。
有請基於可達性的「公開介面中的私有型別」*lint*！

#### Lint #1：有效公開項目的主要介面中的私有型別

項目的有效可見性是指它實際上被重新匯出，或透過其他方式（例如回傳型別）洩漏的範圍。
有效可見性永遠不會大於名義可見性（即 `pub` 標註所表示的），但可以更小。

例如，在 `outer`/`inner` 範例中，`f` 的名義可見性是 `pub`，但其有效可見性是 `pub(in outer)`，因為它既沒有從 `outer` 重新匯出，也無法從外部直接命名。
`effective_vis(f) <= vis(Priv)` 表示 lint #1 對 `f` *不會*被觸發。

lint 名稱中的「主要介面」是指介面中除特徵約束和 `where` 子句以外的所有內容，後者被視為次要介面。
```rust
trait PrivTr {}
pub fn bad()
    -> Box<PrivTr> // WARN，主要介面中存在私有型別
{ ... }
pub fn better<T>(arg: T)
    where T: PrivTr // OK，次要介面中的私有特徵
{ ... }
```
此 lint 取代了部分「公開介面中的私有型別」錯誤。在主要介面中存在私有內容，保證了該項目在外部模組中因型別隱私而無法使用（主要介面在型別隱私檢查時被視為型別的一部分），因此提前警告這種情況非常有必要，此 lint 至少應設為預設警告。

此 lint 的暫定名稱為 `private_interfaces`。

#### Lint #2：有效公開項目的次要介面中的私有特徵/型別

若在有效公開項目的特徵約束或 `where` 子句中發現私有型別或特徵，則會觸發此 lint。
```rust
trait PrivTr {}
pub fn overloaded<T>(arg: T)
    where T: PrivTr // WARN，次要介面中存在私有特徵
{ ... }
```
函式 `overloaded` 擁有公開型別，不會洩漏任何其他私有型別的值，且可以在其模組外部自由使用而不會引起型別隱私錯誤。此類函式有合理的使用場景，例如模擬封閉特徵（sealed trait）。
唯一可疑之處在於文件說明——它究竟接受什麼參數？可能的參數型別集合是封閉的，由私有特徵 `PrivTr` 的實作決定，因此除非 `overloaded` 的作者有完善的文件說明，否則有些神秘。
此外還有穩定性隱憂——可能的 `T` 集合仍然是 `overload` 的介面，因此無法以向後相容的方式移除 `PrivTr` 的實作。
此 lint 取代了部分「公開介面中的私有型別」錯誤，可設為預設警告或預設允許。

此 lint 的暫定名稱為 `private_bounds`。

#### Lint #3：「佛地魔型別」（它是可達的，但我無法命名它）

考慮以下程式碼：
```rust
mod m {
    // `S` 具有公開的名義和有效可見性，
    // 但它無法在 `m::super` 外部被*命名*。
    pub struct S;
}

// OK，可以回傳公開型別 `m::S` 並在外部模組中使用回傳值。
// 但是，除非我們有 `typeof`，否則我們無法命名回傳型別，
// 而目前我們還沒有。
pub fn get_voldemort() -> m::S { ... }
```
「佛地魔型別」（Voldemort type）（或更常見的「佛地魔特徵」）模式有其合法用途，但通常只是疏忽，`S` 應該被重新匯出並可從外部模組命名。
此 lint 旨在報告有效可見性大於其可被命名範圍的項目。
此 lint 是全新的，不取代「公開介面中的私有型別」錯誤，但它提供了許多人*期望*從「公開介面中的私有型別」中得到的檢查。
此 lint 應設為預設允許，或可放入 Clippy 作為替代方案。

此 lint 的暫定名稱為 `unnameable_types`。

#### Lint #4：`private_in_public`

出於相容性考量，部分「公開介面中的私有型別」錯誤目前作為 lint `private_in_public` 被報告。
這個相容性 lint 將被移除，其使用將由 `renamed_and_removed_lints` 報告為警告。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 型別隱私

#### 如何確定型別的可見性？

- 內建型別被視為 `pub`（整數和浮點型別、`bool`、`char`、`str`、`!`）。
- 型別參數（包括特徵中的 `Self`）也被視為 `pub`。
- 陣列和切片從其元素型別繼承可見性。
  `vis([T; N]) = vis([T]) = vis(T)`。
- 參考和指標從其指向型別繼承可見性。
  `vis(&MUTABILITY T) = vis(*MUTABILITY T) = vis(T)`。
- 元組型別的可見性等於其最不可見元件的可見性。
  `vis((A, B)) = min(vis(A), vis(B))`。
- 結構體（struct）、聯合體（union）和列舉（enum）型別的可見性等於其最不可見的型別參數或型別建構器的可見性。
  `vis(Struct<A, B>) = min(vis(Struct), vis(A), vis(B))`。
- 閉包和生成器的可見性與定義在同一模組中的等效結構體相同。
  `vis(CLOSURE<A, B>) = min(vis(CURRENT_MOD), vis(A), vis(B))`。
- 特徵或特徵型別的可見性等於其最不可見的型別參數或特徵建構器的可見性。
  `vis(Tr<A, B>) = min(vis(Tr), vis(A), vis(B))`。
- 特徵物件和 `impl Trait` 型別的可見性等於其最不可見元件的可見性。
  `vis(TrA + TrB) = vis(impl TrA + TrB) = min(vis(TrA), vis(TrB))`。
- 無法正規化的關聯型別的可見性等於其最不可見元件的可見性。
  `vis(<Type as Trait>::AssocType) = min(vis(Type), vis(Trait))`。
- 函式指標型別的可見性等於其簽名中最不可見型別的可見性。
  `vis(fn(A, B) -> R) = min(vis(A), vis(B), vis(R))`。
- 函式項目型別同樣等於其最不可見元件的可見性，但「元件」的定義稍微複雜一些。
    - 對於自由函式和外部函式，元件包括簽名、型別參數和函式項目的名義可見性。
    `vis(fn(A, B) -> R { foo<C> }) = min(vis(fn(A, B) -> R), vis(C), vis(foo))`
    - 對於結構體和列舉變體建構器，元件包括簽名、型別參數和建構器項目的名義可見性。
    `vis(fn(A, B) -> S<C> { S_CTOR<C> }) = min(vis(fn(A, B) -> S<C>), vis(S_CTOR))`。
    `vis(fn(A, B) -> E<C> { E::V_CTOR<C> }) = min(vis(fn(A, B) -> E<C>), vis(E::V_CTOR))`。
    `vis(S_CTOR) = min(vis(S), vis(field_1), ..., vis(field_N))`。
    `vis(E::V_CTOR) = vis(E)`。
    - 對於固有方法（inherent method），元件包括簽名、impl 型別、型別參數和方法的名義可見性。
    `vis(fn(A, B) -> R { <Type>::foo<C> })) = min(vis(fn(A, B) -> R), vis(C), vis(Type), vis(foo))`。
    - 對於特徵方法，元件包括簽名、特徵、型別參數（包括 impl 型別 `Self`）和方法項目的名義可見性（從特徵繼承，自動包含）。
    `vis(fn(A, B) -> R { <Type as Trait>::foo<C> })) = min(vis(fn(A, B) -> R), vis(C), vis(Type), vis(Trait))`。
- 「推斷我」型別 `_` 在檢查前會被替換為其推斷型別。

#### 型別隱私規則

私有於模組 `m` 的型別或特徵（`vis(in m)`）不能在該模組外部使用（`vis(outside) > vis(in m)`）。
使用包括命名此型別或特徵（可能透過別名），或取得此型別的值（運算式或模式）。

此規則以非衛生方式（non-hygienically）執行。
因此，宏 2.0 可能命名某個私有型別而不引起名稱隱私錯誤，但仍然會被報告為型別隱私違規。
未來可能會部分放寬此規定，但此類放寬超出了本 RFC 的範疇。

#### 關聯項目的額外限制

出於技術原因，在對關聯型別進行隱私檢查之前，並非總是需要或可能完全正規化它們。
因此，當我們看到 `<Type as Trait>::AssocType` 時，我們只能保證檢查 `Type` 和 `Trait`，而不是結果型別。
因此，我們必須確保它的私有程度不超過我們能夠檢查的範圍。

因此，關聯型別定義中違反「公開介面中的私有型別」的情況，仍然使用基於區域性 `pub` 標註而非可達性的舊規則，被積極地報告為錯誤。
```rust
struct Priv;
pub struct Type;
pub trait Trait {}

impl Trait for Type {
    type AssocType = Priv; // ERROR，vis(Priv) < min(vis(Trait), vis(Type))
}
```

當關聯函式定義在私有 impl 中（即 impl 型別或特徵是私有的）時，可以保證該函式無法在 impl 的可見範圍之外使用。
型別隱私之所以能確保這一點，是因為關聯函式擁有附著於它們的唯一型別。

來自私有 impl 的關聯常數和關聯型別沒有附著的唯一型別，因此有時可能由於足夠智慧的型別推斷而從外部模組使用。
```rust
mod m {
    struct Priv;
    pub struct Pub<T>(T);
    pub trait Trait { type A; }

    // 這是私有 impl，因為 `Pub<Priv>` 是私有型別
    impl Pub<Priv> {
        const C: u8 = 0;
    }

    // 這是私有 impl，因為 `Pub<Priv>` 是私有型別
    impl Trait for Pub<Priv> { type A = u8; }
}
use m::*;

// 但我們仍然可以在 `m` 外部使用 `C` 嗎？
let x = Pub::C; // 透過型別推斷，這表示 `<Pub<Priv>>::C`
```

為關聯常數和型別提供與關聯函式相同的保障是很好的。
因此，型別隱私還禁止使用來自私有 impl 的任何關聯項目。
```rust
// ERROR，`C` 來自型別為 `Pub<Priv>` 的私有 impl
let x = Pub::C;
// ERROR，`A` 來自型別為 `Pub<Priv>` 的私有 impl，
// 即使 `x` 的整體型別是公開的 `u8`。
let x: <Pub<_> as Trait>::A;
```
原則上，如果所有 `_`（待推斷的型別，無論是顯式還是隱式）在檢查前都被替換為其推斷型別，從而使上述範例中的 `Pub` 和 `Pub<_>` 變成 `Pub<Priv>`，那麼此限制可被視為主要型別隱私規則「不能命名私有型別」的一部分。

#### Lint

項目的有效可見性由以下方式決定其可被洩漏到的模組：
- 公開父模組鏈（使其可直接命名）
- 重新匯出或型別別名鏈（使其可透過別名命名）
- 若該項目是型別，則為「回傳」該項目值的函式、常數、欄位
- 如有必要可能包括其他內容，但大概不包括宏 2.0。

（這裡我們為了統一性，也將「整個宇宙」視為一個模組。）
若項目的有效可見性大於其名義可見性（`pub` 標註），則以名義可見性為上限。

項目的主要介面是其所有介面（回傳值的型別、欄位的型別、函式參數的型別），不包括泛型參數上的約束和 `where` 子句。

項目的次要介面由泛型參數上的約束和 `where` 子句組成，包括特徵項目的父特徵（supertrait）。

當可見性為 `x` 的型別被用於有效可見性為 `y` 的項目的主要介面中，且 `x < y` 時，觸發 lint `private_interfaces`。
此 lint 預設為警告。

當可見性為 `x` 的型別或特徵被用於有效可見性為 `y` 的項目的次要介面中，且 `x < y` 時，觸發 lint `private_bounds`。
此 lint 預設為警告。

當型別的有效可見性大於其可被命名的模組（直接命名、透過重新匯出命名，或透過平凡型別別名 `type X = Y;`（兩側均無泛型）命名）時，觸發 lint `unnameable_types`。
此 lint 預設為允許。

相容性 lint `private_in_public` 不再報告並被移除。

## 缺點
[drawbacks]: #drawbacks

以下程式碼
```rust
pub fn f<T>(arg: T)
    where T: PrivateTrait
{ ... }
```
是合法的（即使預設情況下會觸發警告），`PrivateTrait` 的實作集合成為 `f` 介面的一部分。
`PrivateTrait` 仍然可以自由重命名，甚至拆分成多個特徵。
`rustdoc` 可能還未完全準備好為約束中帶有私有特徵的項目生成文件，可能需要手動撰寫說明如何使用該介面的文件。

## 理由與替代方案
[alternatives]: #alternatives

lint 的名稱可以進一步討論。

`private_interfaces` 和 `private_bounds` 可以合併為一個 lint。
保持它們分離的理由是，違反 lint 時發生錯誤的概率不同。
第一個 lint 表示用戶端幾乎必然會出錯，第二個更多屬於「缺少文件」的類別。

## 未解決的問題
[unresolved]: #unresolved-questions

目前尚不完全清楚，關聯型別定義的限制是型別隱私健全性所必需的，還是只是技術困難的權宜之計。

宏 2.0 與用於 lint 的可達性/有效可見性概念之間的互動尚不清楚。
