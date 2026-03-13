> 本文為 [RFC 3535](https://rust-lang.github.io/rfcs/3535-constants-in-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `constants_in_patterns`
- Start Date: 2023-11-19
- RFC PR: [rust-lang/rfcs#3535](https://github.com/rust-lang/rfcs/pull/3535)
- Tracking Issue: [rust-lang/rust#120362](https://github.com/rust-lang/rust/issues/120362)

## 摘要
[summary]: #summary

當常數出現在模式中時，這是一種語法糖，等同於手動撰寫對應該常數值的模式。
此操作僅在以下條件成立時才被允許：(a) 該常數的型別實作了 `PartialEq`，且 (b) 被配對的常數的*值*具有「結構相等性」(structural equality)，意即 `PartialEq` 的行為與該展開後的模式相同。

本 RFC 相較於目前 stable 版本已可編譯的程式碼，並不允許任何新的程式碼。
其目的在於以一份連貫的文件說明常數在模式中的規則，
並解釋為何我們將開始*拒絕*某些目前可以運作的程式碼（請參閱下方的[破壞性變更](#breaking-changes)）。

## 動機
[motivation]: #motivation

撰寫本 RFC 的主要動機是完成 [RFC 1445][rfc-1445] 所開啟的工作：定義當常數被用作模式時會發生什麼。
該 RFC 在多個方面尚未完成：

- 它從未被完全實作；由於早期實作中的 bug，部分內容仍被擋在未來相容性 lint 後面。
  這也導致 rustc 中相當混亂的情況，const-in-pattern 的處理必須應對後備情境並發出四個（！）此類 lint。
  我們應該同時清理語言規格和 rustc 中的實作。
- 該 RFC 表示應完全拒絕對浮點數的配對，但當提交 PR 來強制執行此規則時，[許多人表示反對且該 PR 被否決了](https://github.com/rust-lang/rust/pull/84045)。
- 該 RFC 並未說明如何處理原始指標和函式指標。

[rfc-1445]: https://rust-lang.github.io/rfcs/1445-restrict-constants-in-patterns.html

RFC 1445 的目標是保持開放性，不決定我們是否要將模式中的常數視為原始模式的語法糖或基於 `PartialEq` 的相等性測試。
本新 RFC 基於以下主要設計目標，採取前者的立場：

- 將不含繫結器 (binder)、萬用字元 (wildcard) 或範圍 (range) 的模式重構為常數，永遠不應改變行為。
  這與常被重複提及的直覺一致：常數的運作方式「就如同」其值被直接複製貼上到每個使用該常數的地方。
  這對於語法上看起來與常數完全相同的模式尤其重要，亦即無欄位的 enum variant。考慮以下程式碼：

    ```rust
    enum E { Var1, Var2 }

    const BEST_VAR: E = E::Var1;

    fn is_best(e: E) -> bool { matches!(e, BEST_VAR) }
    fn is_var1(e: E) -> bool { matches!(e, E::Var1) }
    ```

    如果這兩個函式的行為可能不同，那將令人非常驚訝。
  由此可知，我們不能讓 `PartialEq` 影響模式中常數的行為。

- 我們不希望在程式庫作者未明確提供相等性測試的型別上暴露相等性測試。
  這意味著不允許對未實作 `PartialEq` 的型別的常數進行配對。
  這也意味著不允許對執行 `PartialEq` 會與對應模式行為不同的常數進行配對：
  模式可以存取私有欄位，而程式庫所提供的 `PartialEq` 實作可能以特定方式處理這些欄位；
  我們不應讓使用者撰寫「繞過」此類處理的模式，在 crate 作者未提供結構性 `PartialEq` 的情況下進行結構性配對。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

常數可以用作模式，但僅限於其型別實作了 `PartialEq` 的情況。
此外，此實作必須是自動衍生的，且這一要求也遞迴地適用於其欄位的型別：

```rust
#[derive(PartialEq)] // code fails to build if we remove this or replace it by a manual impl
enum E { Var1, Var2 }

const BEST_VAR: E = E::VAR1;

fn is_best(e: E) -> bool { matches!(e, BEST_VAR) }
```

```rust
#[derive(PartialEq)]
struct S { f1: i32, f2: E }

const MY_S: S = S { f1: 42, f2: BEST_VAR };

// Removing *either* `derive` or implementing `PartialEq` manually would lead to rejecting this code
fn is_mine(s: S) -> bool { matches!(s, MY_S) }
```

我們說一個衍生了 `PartialEq` 的型別具有「結構相等性」：此型別的相等性完全由其欄位的相等性定義。

對於 enum 型別的值進行配對時，只需要實際選擇的 variant 具有結構相等性即可；其他 variant 不受影響：

```rust
struct NonStructuralEq(i32);

impl PartialEq for NonStructuralEq {
    fn eq(&self) -> bool { true }
}

#[derive(PartialEq)]
enum MyEnum { GoodVariant(i32), NonStructuralVariant(NonStructuralEq) }

// This constant *can* be used in a pattern.
const C: MyEnum = MyEnum::GoodVariant(0);
```

這意味著一個常數是否適合用於模式取決於其值，而不僅僅是其型別。
這種情況在 stable Rust 上已存在多年，且被廣泛使用的 crate（如 [`http`](https://github.com/rust-lang/rust/issues/62411#issuecomment-510604193)）所依賴。

總體而言，我們說常數的*值*必須具有遞迴結構相等性，
當值中遞迴出現的所有型別（忽略「其他」enum variant）都具有結構相等性時，此條件即為成立。

大多數 Rust 原始型別的值都具有結構相等性（整數、`bool`、`char`、參考），但有兩族型別需要特別考量：

- 指標型別（原始指標和函式指標）：這些透過測試記憶體位址的相等性來比較。
  這是否應被視為「結構性的」尚不明確，但相當確定的是這應被視為不良做法：
  Rust 基本上不保證兩個函式指標何時相等或不相等
  （「同一個」函式可能在不同的 codegen unit 間被複製因而擁有不同的位址，
  而不同的函式可能在編譯為相同的組合語言時被合併因而擁有相同的位址）。
  類似地，對於在常數中產生的指標，其相等性也幾乎沒有保證。
  然而，對於像 `4 as *const i32` 這樣的指標，*確實*有一個非常明確的相等性概念，且此類指標偶爾被用作哨兵值 (sentinel value) 並用於 `match`。
  這種情況常見到[甚至出現在標準程式庫中](https://github.com/rust-lang/rust/blob/b18db7a13e52f71e94bdf221a7a013fd9ace4c7f/library/std/src/sys/windows/thread_parking.rs#L225-L226)。
  因此我們宣告原始指標型別的值僅在其為透過整數轉型 (cast) 所建立的指標時才具有結構相等性。
  函式指標型別的值永遠不具有結構相等性；
  將整數「轉型」（實際上是 transmute）為函式指標是非常不尋常的做法，且目前沒有充分的動機允許此用法出現在模式中。
- 浮點數型別：在 `f32` 和 `f64` 中，NaN 不等於自身。
  此外，`+0.0`（在 Rust 中寫為 `0.0`）和 `-0.0` 具有不同的位元表示，但它們*確實*比較為相等。
  我們可以輕易地宣告 NaN 不具有結構相等性，並在模式中拒絕它們，因為在模式中包含 NaN 沒有任何合理的情境。
  然而，對於零值來說情況更棘手——允許對 `1.0` 進行配對但拒絕 `0.0` 很可能會被認為極其武斷且不一致。
  因此本 RFC 建議所有零值都應具有結構相等性，且配對所有零值。
  作為模式中使用的常數值，`0.0` 和 `-0.0` 都將配對 `0.0` 和 `-0.0`，如同今日的行為。
  （作為字面值，`0.0` 和 `-0.0` 目前都被接受，但 `+0.0` 不被接受。本 RFC 不提議在此做任何更改，不過我們可以考慮對 `-0.0` 發出 lint 警告。）

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

當常數 `C`（型別為 `T`）被用作模式時，我們首先檢查 `T: PartialEq`。
此外我們要求 `C` 的值*具有（遞迴）結構相等性*，其遞迴定義如下：

- 整數以及 `bool` 和 `char` 值永遠具有結構相等性。
- Tuple、陣列和 slice 在其所有欄位/元素都具有結構相等性時具有結構相等性。
  （特別是 `()` 和 `[]` 永遠具有結構相等性。）
- 參考在其指向的值具有結構相等性時具有結構相等性。
- `struct` 或 `enum` 型別的值在其 `PartialEq` 的行為與 `derive(PartialEq)` 產生的完全相同，
  且所有欄位（對於 enum：活躍 variant 的欄位）都具有結構相等性時，該值具有結構相等性。
- 原始指標在其被定義為常數整數（然後進行轉型/transmute）時具有結構相等性。
- 浮點數值在其不是 `NaN` 時具有結構相等性。
- 其他情況都不具有結構相等性。

特別是，`C` 的值必須在模式建構時（即單態化之前）是已知的。

在確保所有條件都滿足後，常數值會被轉譯為模式，且其行為與直接撰寫該模式完全相同。
特別是，它完全參與窮舉性檢查 (exhaustiveness checking)。
（對於原始指標，常數是撰寫此類模式的唯一方式。對於這些型別，只有 `_` 被視為窮舉的。）

實務上，為了判斷 `struct`/`enum` 型別的 `PartialEq` 是否與 `derive(PartialEq)` 產生的行為完全相同，我們使用一個 trait：

```rust
/// When implemented on a `struct` or `enum`, this trait indicates that
/// the `PartialEq` impl of `Self` behaves exactly like the one
/// generated by `derive(PartialEq)`:
/// - on a `struct`, it returns `true` if and only if comparing all
///   fields with their respective `PartialEq` returns `true`.
/// - in an `enum`, it returns `true` if and only if both values
///   have the same variant, and furthermore comparing the fields of
///   that variant with their respective `PartialEq` returns `true`
///   for all fields.
///
/// This trait should not be implemented on `union` types.
///
/// This is a "shallow" property in the sense that it says nothing about
/// the behavior of `PartialEq` on the fields of this type, it only relates
/// `PartialEq` on this type to that of its fields.
///
/// This trait is used when determining whether a constant may be used as a pattern:
/// all types appearing in the value of the constant must implement this trait.
///
/// All that said, this is a safe trait, so violating these requirements
/// can only lead to logic bugs or accidentally exposing an equality test that your
/// library would otherwise not provide, not to unsoundness.
trait StructuralPartialEq: PartialEq {}
```

此 trait 在撰寫 `derive(PartialEq)` 時會自動實作。
為實作本 RFC，此 trait 可以保持不穩定 (unstable)，因此使用者無法直接實作它。
未來，手動實作 `PartialEq` 的程式庫（例如出於效能考量）可能也可以手動實作 `StructuralPartialEq`，前提是它們能保證比較行為符合文件所述。
（有關此選項的一些未決問題，請參閱「未來可能性」。）
此 trait 以 `PartialEq` 為 supertrait，因為其整個契約僅對實作了 `PartialEq` 的型別有意義。

範圍模式 (range pattern) 僅允許用於整數、`char` 和浮點數；對於浮點數，兩端都不得為 `NaN`。

此類常數作為模式的*行為*與對應的原生模式相同。
對於浮點數和原始指標，模式配對的行為如同 `==`，
這特別意味著值 `-0.0` 會配對模式 `0.0`，且 NaN 值不配對任何模式（萬用字元除外）。

### 破壞性變更

本 RFC 會破壞目前可編譯的程式碼，但僅限於已發出未來相容性 lint 的程式碼：
- 對未實作 `PartialEq` 的常數進行配對有時會意外成功，但會觸發 `const_patterns_without_partial_eq`。
  此 lint 從 Rust 1.74（最近的 stable 版本）開始引入，且也會在依賴項中顯示。
- 對未 `derive(PartialEq)` 的 `struct`/`enum` 進行配對在某些條件下意外可行，但會觸發 `indirect_structural_match`。
  這已是未來相容性 lint 多年，但目前不會在依賴項中顯示。
- 對函式指標或非常數整數定義的原始指標進行配對會觸發 `pointer_structural_match`。
  此 lint 最近才引入（Rust 1.75，目前在 beta 中），且目前不會在依賴項中顯示。
  Crater 在整個生態系統中發現了[三個案例](https://github.com/rust-lang/rust/pull/116930#issuecomment-1784648989)使用 `match` 來比較函式指標；
  由於上述使函式指標比較不可靠的原因，這些程式碼是有 bug 的。
- 對浮點數進行配對會觸發 `illegal_floating_point_literal_pattern`。這會對*所有*浮點數配對觸發，而非僅限於本 RFC 禁止的情況。
  此 lint 已存在多年，但目前不會在依賴項中顯示。

當 RFC 被接受後，浮點數 lint 應調整為僅涵蓋我們真正要拒絕的情況，
且所有 lint 都應在依賴項中顯示或直接轉為硬性錯誤。

### 編譯器/程式庫清理

還存在 `nontrivial_structural_match` 未來相容性 lint；
本 RFC 不需要它，因此在 RFC 被接受後可以移除。

同樣地，`StructuralEq` trait 不再有用途，可以移除。

## 缺點
[drawbacks]: #drawbacks

- 本提案最大的缺點是它將 `derive(PartialEq)` 與語意版本穩定的承諾——此型別將永遠具有結構相等性——混為一談。
  一旦型別擁有 `derive(PartialEq)`，它就可能出現在模式中，因此將此 `PartialEq` 替換為自訂實作是一個破壞性變更。
  一旦 `StructuralPartialEq` trait 穩定後，`derive(PartialEq)` *可以*被自訂實作替換，只要同時實作 `StructuralPartialEq`，
  但這意味著承諾該 `impl` 仍然以結構性方式運作，包括對所有私有欄位的處理。
  這仍然阻止新增應被 `PartialEq` 完全忽略的欄位。

    修復此缺點需要一個全新的語言功能：使用者控制的模式行為。
  這當然很有趣，但需要大量的設計工作。
  本 RFC 不排除我們未來這樣做的可能性，但建議我們*現在*清理 const-in-pattern 的問題，而不是等待此類設計的完成。

- 另一個缺點是我們要求常數值在模式建構時是已知的，而這是在單態化之前。
  為了允許對「不透明」常數進行配對，我們需要新增新的機制，例如一個 trait 來表明某個型別的*所有*值都具有遞迴結構相等性。
  （請記住 `StructuralPartialEq` 僅反映「淺層」結構相等性。）

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

主要的設計理由已在「動機」章節中說明。

一些可能的替代方案包括：

- **嚴格實作 RFC 1445。**
  該 RFC 對於某個型別中出現的*所有*欄位是否必須遞迴具有結構相等性，或者這僅適用於我們在常數值中實際遇到的欄位，並不明確；
  然而，「將常數值轉換為模式時」的措辭暗示了基於值的思維方式。
  該 RFC 對原始指標和函式指標也沒有表態。
  這意味著本 RFC 與 RFC 1445 之間唯一的區別是浮點數的處理方式。
  此調整是為了回應[此 PR](https://github.com/rust-lang/rust/pull/84045)，其中 lang team 決定*不*拒絕模式中的浮點數，因為浮點數被廣泛使用，且大多數使用方式並沒有明顯的問題——例外是 `NaN` 和零值，而本 RFC 排除了 `NaN`。
  這使得接受浮點數零值作為模式成為本 RFC 與 RFC 1445 唯一真正的分歧。
  這樣做是因為大多數程式設計師並不知道 `0.0` 和 `-0.0` 是具有不同位元表示但比較為相等的不同值，且可能會對 Rust 接受 `1.0` 作為模式但拒絕 `0.0` 感到困惑。
- **完全拒絕指標。**
  這曾被考慮過，但對原始指標的哨兵值進行配對是一種相當常見的模式，因此我們應該有非常充分的理由來破壞該程式碼——而我們沒有。
- **引入 `Eq`。**
  本 RFC 完全以 `PartialEq` 來定義；`Eq` trait 不扮演任何角色。
  這主要是因為我們允許浮點數值出現在模式中，這意味著我們首先就不能要求常數實作 `Eq`。
- **不要求 `PartialEq`。**
  目前我們同時檢查常數值是否具有遞迴結構相等性，以及其型別是否實作了 `PartialEq`。
  因此，對 `const NONE: Option<NotPartialEq> = None;` 進行配對會被拒絕。
  這是為了確保配對只做已經可以用 `==` 完成的事情，
  使程式庫作者在推理語意版本穩定性時不需要考慮配對。
- **回退至 `==`。**
  當常數未通過結構相等性測試時，我們可以不直接拒絕程式碼，而是接受它並改用 `==` 來比較。
  這可能會令人驚訝，因為使用者並未要求呼叫 `==`。
  這也使得未來新增程式庫自行控制配對行為的支援更加困難，因為已經可以對所有具有 `PartialEq` 的值進行配對，
  但後者的問題可以透過僅在實作了標記 trait 時才允許此類配對來緩解。
  目前似乎沒有足夠的動機這樣做，且本 RFC 的提案與未來在需求出現時這樣做是向前相容的。
- 做出違反「動機」章節中列出的核心設計原則的事情。
  本 RFC 認為這是不可行的：
  在將無欄位的 enum variant「提取」為常數時可能發生行為變更，這是一個太大的陷阱，
  且在未經定義該型別的 crate 同意的情況下允許配對，會使抽象和語意版本控制太難維護（考慮到配對時私有欄位會被比較）。

## 先前技術
[prior-art]: #prior-art

[RFC 1445][rfc-1445] 定義了與本 RFC 基本相同的檢查；本 RFC 只是對舊 RFC 未明確涵蓋的情況（巢狀使用者定義型別、原始指標）做了更清楚的說明，
並根據後來做出的決定進行了調整（接受浮點數模式）。

本 RFC 源自 [t-lang 設計會議](https://github.com/rust-lang/lang-team/issues/220)中的討論。

## 未決問題
[unresolved-questions]: #unresolved-questions

- 當常數在 `const fn` 中被用作模式時，我們究竟應該要求什麼？
  撰寫 `x == C` 在這裡是*不*可能的，因為在 `const fn` 中目前無法呼叫像 `partial_eq` 這樣的 trait 方法。
  未來，撰寫 `x == C` 可能需要一個 `const impl PartialEq`。
  因此透過允許 `match x { C => ... }`，我們允許了 `C` 的用法，而這些用法在其他情況下是不被允許的，這正是 `PartialEq` 檢查旨在避免的。
  另一方面，這只是在編譯期允許了在執行期已經可以做的事情，所以也許這沒問題？
  拒絕此做法肯定是一個破壞性變更；我們目前甚至沒有對這些情況發出 lint。
  另請參閱[此 issue](https://github.com/rust-lang/rust/issues/119398)。

## 未來可能性
[future-possibilities]: #future-possibilities

- 在某個時間點，我們可能會想穩定 `StructuralPartialEq` trait。
  然而這裡有許多未決問題：
  + `StructuralPartialEq` 應該是 unsafe trait 嗎？
    該 trait 有明確的語意含義，因此將其設為 `unsafe` 以便能依賴它保證健全性 (soundness) 是有吸引力的。
    特別是，我們可以*確定*模式配對總是與 `==` 具有相同的語意。
    若該 trait 是 safe 的，實際上可以撰寫行為與明確定義並刻意暴露的 `PartialEq` 不同的模式，
    但前提是其中一個相關 crate 錯誤地實作了 `StructuralPartialEq`。
    這可能導致語意版本問題和邏輯 bug，但這些對 safe trait 來說都是允許的。
    然而，這也意味著 unsafe 程式碼不能依賴 `==` 和模式配對具有相同行為。
    為使該 trait 成為 unsafe，`derive(PartialEq)` 的邏輯應使用 `#[allow_internal_unsafe]` 以仍然通過 `forbid(unsafe_code)`。
  + `StructuralPartialEq` trait 應該叫什麼名字？
    目前的名稱可能被認為令人困惑，因為該 trait 反映的是淺層屬性，而在常數被用於模式時執行的基於值的檢查是遞迴定義的。
  + Trait bound `T: StructuralPartialEq` 似乎是一個奇怪的概念。我們真的應該允許它們嗎？

- 為避免將 `derive(PartialEq)` 解讀為語意版本穩定的承諾——可以對此型別進行結構性配對，
  我們可以引入明確的 `derive(PartialEq, StructuralPartialEq)`。
  然而，這將是一個大規模的破壞性變更，因此只能跨 edition 邊界進行。
  它可能也需要提供某種方式來表達「幫我衍生所有常用 trait」，這樣就不必列出這麼多 trait 名稱。
- 語意版本穩定性的論點僅適用於跨 crate 的情況。
  這暗示了一種可能的未來：在定義型別的 crate 內部（或者，如果我們想考慮抽象：在可以存取該型別所有私有欄位的任何地方），
  即使沒有 `PartialEq` 實作也允許配對。
  然而，當存在自訂（非衍生）的 `PartialEq` 時，我們需要顧及期望 `match` 像 `==` 一樣運作的程式設計師，因此不確定我們是否要允許此做法。
  本 RFC 刻意保持最小化，因此不為模式中的常數引入任何依賴 crate 的規則；
  自 RFC 1445 被接受以來已超過七年，所以我們不想透過新增功能來進一步延遲完成其實作。
- 我們可以考慮引入「模式別名」(pattern alias) 的概念，讓使用者定義具名的「常數」，也適用於包含萬用字元和範圍的模式。
  這些模式別名甚至可以有繫結器 (binder)。
- 最終我們可能希望允許對*不*具有結構相等性操作的常數進行配對，而是具有完全由使用者定義的配對行為。
  透過拒絕對非結構相等性常數進行配對，本提案與這樣的新語言功能保持向前相容。
- 未來，我們可以考慮透過進一步的 opt-in 來允許更多型別用於範圍模式，例如類似 `StructuralPartialOrd` 的東西。
