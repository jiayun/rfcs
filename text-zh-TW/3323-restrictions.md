> 本文為 [RFC 3323](https://rust-lang.github.io/rfcs/3323-restrictions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## 限制（Restrictions）

- 開始日期：2022-10-09
- RFC PR：[rust-lang/rfcs#3323](https://github.com/rust-lang/rfcs/pull/3323)
- Rust Issue：[rust-lang/rust#105077](https://github.com/rust-lang/rust/issues/105077)

## 摘要

你可以撰寫 `pub impl(crate) trait Foo {}`，這會限制只有定義該特徵的 crate 能夠實作它。類似地，你可以撰寫 `pub struct Foo(pub mut(crate) u8);` 和 `pub struct Foo { pub mut(crate) foo: u8 }`，這會限制只有 `crate` 範圍內才能對 `u8` 進行修改。在宣告範圍之外，不允許實作該特徵或修改該欄位。若未指定任何限制，則實作或修改的能力不受限制。

## 動機

目前，一個特徵在某個位置可見（且可命名）意味著你有能力去實作它。然而，這並不意味著你希望任何人都能實作它。出於各種原因，合理地希望一個特徵只能由特定型別實作是很常見的需求。這通常被稱為「封裝特徵（sealed trait）」，且頻繁透過在私有或受限模組中使用公開特徵來模擬。

類似地，一個欄位可見目前意味著你有能力修改它。就像特徵可以在任何地方實作一樣，這並不總是期望的行為。例如，欄位的語義正確性可能取決於其他欄位的值。這意味著將欄位設為公開，雖然對讀取存取是可接受的，但對寫入存取卻不可接受。在這些情況下，將修改欄位的能力限制在特定範圍內是可取的，同時仍允許其他地方的讀取存取。

## 指南級說明

**限制（Restrictions）** 限制了你被允許對型別執行的操作。從這個意義上說，可見性本身就是一種限制！編譯器會阻止你使用私有型別。`#[non_exhaustive]` 也是一種限制，因為它要求你在 `match` 運算式中使用萬用字元分支。這兩者都被無數 Rust 程式設計師在日常中使用。

限制是一種強大的工具，因為編譯器會阻止你做不被允許的事情。如果你透過使用 unsafe 技巧來違反限制，例如對型別進行 transmute，則產生的程式碼是*不健全的（unsound）*。

那麼我們為什麼需要限制？事實上，它們非常重要。那些資深的開發者會記得 `#[non_exhaustive]` 出現之前的時代。當時的標準做法是在列舉上加入 `#[doc(hidden)] __NonExhaustive` 變體，以及在結構體上加入私有欄位 `non_exhaustive: ()`。這種方法有兩個問題。首先，該變體或欄位真實存在！是的，這很明顯，但值得注意的是使用者仍然可以進行窮盡配對。其次，即使在定義它的 crate 內部也必須處理這個虛假變體。使用 `#[non_exhaustive]` 限制則不存在這個問題。

### `impl` 受限特徵

函式庫希望有一個特徵存在，但只讓它被特定型別實作，這是非常常見的需求。事實上，它如此常見，以至於[有官方指南][sealed traits]說明如何做到這一點！這個模式通常被稱為「封裝特徵（sealed trait）」。以下是來自指南的一個改編範例：

[sealed traits]: https://rust-lang.github.io/api-guidelines/future-proofing.html#sealed-traits-protect-against-downstream-implementations-c-sealed

```rust
/// This trait is sealed and cannot be implemented for types outside this crate.
pub trait Foo: private::Sealed {
    // Methods that the user is allowed to call.
    fn bar();
}

// Implement for some types.
impl Foo for usize {
    fn bar() {}
}

mod private {
    pub trait Sealed {}

    // Implement for those same types, but no others.
    impl Sealed for usize {}
}
```

這需要相當多的程式碼才能表達「你不能實作 `Foo`」！這之所以有效，是因為允許在私有模組（`private`）中放置公開項目（`Sealed`）。更具體地說，`Sealed` 是公開的，但其他 crate 的使用者無法命名這個特徵。這實際上使特徵變為私有，前提是它未被以其他方式使用。如果你可以直接撰寫以下程式碼會好得多：

```rust
pub impl(crate) trait Foo {
    fn bar();
}

impl Foo for usize {
    fn bar() {}
}
```

請注意，這裡既沒有 `Sealed` 特徵也沒有 `private` 模組。實作 `Foo` 的能力由編譯器來限制。編譯器知道這一點是因為我們使用了 `impl(crate)`——這裡引入的新語法。就像 `pub` 接受模組路徑一樣，`impl` 也是如此。這意味著 `impl(super)` 和 `impl(in path::to::module)` 也是有效的。在這個位置使用 `impl` 關鍵字是現有可見性語法的自然延伸。上面的範例會將實作特徵的能力限制在定義它的 crate 中。如果我們改用 `impl(super)`，則會限制在父模組中。如果我們使用 `impl(in path::to::module)`，則會限制在指定模組中。任何在這些模組之外實作特徵的嘗試都會產生錯誤。例如，以下程式碼：

```rust
pub mod foo {
    pub mod bar {
        pub(crate) impl(super) trait Foo {}
    }

    // Okay to implement `Foo` here.
    impl bar::Foo for i8 {}
}

impl foo::bar::Foo for u8 {} // Uh oh! We cannot implement `Foo` here.
```

可能會產生以下錯誤：

```text
error: trait cannot be implemented outside `foo`
  --> $DIR/impl-restriction.rs:13:1
   |
 LL |         pub(crate) impl(super) trait Foo {}
   |                    ----------- trait restricted here
...
 LL | impl foo::bar::Foo for u8 {}
   | ^^^^^^^^^^^^^^^^^^^^^^^^^

error: aborting due to previous error
```

將這種限制內建到語言中有其好處。首先，它更清楚地表達了作者的意圖。文件可以自動顯示實作受到限制，編譯器在有人嘗試實作 `Foo` 時可以提供更好的診斷訊息。另一個好處是，不再可能意外地為某個型別實作了 `Sealed` 但忘記實作 `Foo`。這是一個很容易犯的錯誤，且很難發現。使用新語法，你只需要擔心一個特徵。

### `mut` 受限欄位

你是否曾想在 Rust 中擁有唯讀欄位？C++、C#、Java、TypeScript、Kotlin 和 Swift 都以某種形式支援它們！在 Rust 中，更進一步擁有只在特定模組內可修改的欄位是可行的。換句話說，你可以修改它，但其他人不能。這在許多情況下很有用。例如，你可能有一個 `struct`，其值在語義上始終在給定範圍內。這在 `time` 中就有這種情況：

```rust
pub struct Time {
    hour: u8,
    minute: u8,
    second: u8,
    nanosecond: u32,
}
```

`time` 的作者非常希望這些欄位是公開的。然而，他們不希望使用者能夠修改這些值，因為那會違反型別的不變式。因此，他們目前不得不保持欄位私有並撰寫「getter」方法。如果他們可以像 `pub(crate)` 那樣對欄位新增 `mut(crate)` 呢？這將允許他們撰寫：

```rust
pub struct Time {
    pub mut(crate) hour: u8,
    pub mut(crate) minute: u8,
    pub mut(crate) second: u8,
    pub mut(crate) nanosecond: u32,
}
```

這意味著欄位在 `time` 內是可修改的，但在外部則不行。這避免了為已存在的欄位撰寫 getter 的需求。雖然對於像 `Time` 這樣的型別來說影響不大，但直接存取欄位而不是透過 getter 可以幫助借用檢查。這是因為編譯器足夠智慧，知道欄位存取不會重疊，但僅從 getter 的函式簽名中它無法得知這一點。

雖然有 [`readonly` crate]，但這種方法有其缺點。也就是說，型別無法實作 `Deref`：由於這個巨集，它已經實作了。不可能只讓某些欄位是唯讀的：`Deref` 是全有或全無的。不可能讓欄位只在特定模組內是可修改的：`Deref` 是一個不能只在特定位置實作的特徵。此外，`readonly` 對借用檢查沒有任何幫助。雖然在某些情況下有用，但它絕不是完整的解決方案。

[`readonly` crate]: https://crates.io/crates/readonly

#### 修改發生在哪裡？

有一個主要問題：什麼算是修改？這並不像你想的那麼簡單。如果你撰寫

```rust
let mut x = 5;
let y = &mut x;
*y = 6;
```

毫無疑問地，修改發生了。但在哪裡？是在第二行還是第三行？在這個範例中，這並不重要，但很容易想像將可修改參考傳遞給一個函式，然後該函式修改了值。在那裡，不清楚修改發生在哪裡。答案是修改發生在取得參考的那一行。從使用者的角度來看，這是最合理的選擇。

```rust
fn foo<T>(x: &mut T, value: T) {
    if random() {
        *x = value;
    }
}

let mut x = 5;
foo(&mut x, 6);
```

在這裡，`x` 在最後一行被可修改借用，但值在記憶體中是在 `if` 區塊內被改變的。你可能會說，邏輯上，修改發生在 `if` 區塊內。但如果我們使用這個定義，那麼在單態化（monomorphization）之後才能知道修改的情況。在單態化後產生的錯誤通常是不受歡迎的，因為這發生在編譯過程相當晚的階段。但請考慮這一點：如果 `x` 在 `foo` 的主體內實際上並沒有被修改呢？現在我們對函式內部實際發生的事情有了一個視角，而這不是在函式簽名中表述的。不太好。在這個具體範例中，它甚至不是確定性的！因此，我們確實無法知道 `x` 是否在給定函式內實際被修改。結果我們別無選擇：錯誤*必須*在取得參考的點產生。

好的，我們解決了那個問題。我們知道可修改使用發生在最後一行。但這個呢？

```rust
let x = Cell::new(5);
x.set(6);
```

Rust 有[內部可變性（interior mutability）][interior mutability]，這正是我們在這裡使用的。`x` 沒有被宣告為可修改，也不需要如此。這正是內部可變性的目的，從定義上說。但它引入了一個關鍵問題：修改在哪裡？答案是，就此限制的目的而言，這**不是**修改。這不是因為值沒有被改變：它確實被改變了。而是，這是 `mut` 限制語義及錯誤必須發生位置（如前一個範例後描述的）的邏輯結果。如果錯誤是在建立可修改參考的點發出的，那麼這裡就不會有這樣的錯誤，因為從未建立可修改參考。`Cell::set` 是一個接受 `&self` 而非 `&mut self` 的方法。內部可變性不是特殊情況；唯一的解決方法是讓即使是對具有內部可變性型別的非可修改參考也被視為修改。因此，你永遠無法有對包含 `mut` 受限、具有內部可變性欄位的型別的參考。這是不可接受的，所以內部可變性不能被視為此限制目的下的修改。希望限制甚至*內部*可變性的介面應該避免將其作為具有私有可變性的公開欄位暴露。

[interior mutability]: https://doc.rust-lang.org/reference/interior-mutability.html

#### 不允許 `struct` 運算式

鑑於 `mut` 受限欄位最常見的用途是確保不變式，確保不變式得到執行是重要的。考慮之前 `Time` 的定義。如果你可以撰寫

```rust
Time {
    hour: 32,
    minute: 0,
    second: 0,
    nanosecond: 0,
}
```

那麼不變式將被違反，因為一天只有 24 小時（編號 0–23）。鑑於不變式不是由型別系統強制執行的，在這種情況下它根本無法被強制執行。因此，我們別無選擇，必須在 `mut` 受限欄位存在且任何欄位在當前範圍受限的情況下，禁止對含有此類欄位的型別使用 `struct` 運算式。即使欄位不是直接宣告的情況也適用，例如使用[函式式記錄更新語法（functional record update syntax）][fru-syntax]時。

[fru-syntax]: https://doc.rust-lang.org/stable/reference/expressions/struct-expr.html#functional-update-syntax

請注意，儘管名稱如此，`struct` 運算式並不局限於 `struct`。它們也被用於初始化列舉變體和 `union`。對於列舉和 `union`，此限制僅適用於正在構建的特定變體。例如，以下是允許的：

```rust
pub enum Foo {
    Alpha { mut(crate) x: u8 },
    Beta { y: u8 },
}

// In another crate:
Foo::Beta { y: 5 };
```

在這個範例中，當 `Foo::Alpha { x: 5 }` 在與 `Foo` 相同的 crate 中時是允許的。這是因為在此範圍內 `x` 不受限制，所以欄位可以自由修改。因此，前面關於維護不變式的擔憂不適用。

## 參考級說明

### 語法

使用[結構體參考手冊][struct syntax]中的語法，支援 `mut` 限制所需的變更相當小。

[struct syntax]: https://doc.rust-lang.org/stable/reference/items/structs.html

```diff
StructField :
   OuterAttribute*
   Visibility?
+  MutRestriction?
   IDENTIFIER : Type

TupleField :
   OuterAttribute*
   Visibility?
+  MutRestriction?
   Type

+MutRestriction :
+   mut ( crate )
+   | mut ( self )
+   | mut ( super )
+   | mut ( in SimplePath )
```

特徵定義需要對[特徵語法][trait syntax]進行類似的變更以容納 `impl` 限制。

[trait syntax]: https://doc.rust-lang.org/stable/reference/items/traits.html

```diff
Trait :
   unsafe?
+  ImplRestriction?
   trait IDENTIFIER
   GenericParams? ( : TypeParamBounds? )? WhereClause? {
     InnerAttribute*
     AssociatedItem*
   }

+ImplRestriction :
+   impl ( crate )
+   | impl ( self )
+   | impl ( super )
+   | impl ( in SimplePath )
```

本質上，`mut` 和 `impl` 與 `pub` 具有相同的語法，只是使用不同的關鍵字。不允許使用關鍵字而不提供路徑。

### 行為

`pub` 目前的行為是 `pub` 使某事物在宣告範圍內可見。如果未宣告範圍（使其僅為 `pub`），則該項目在任何地方都可見。此行為對 `impl` 和 `mut` 也適用。當使用限制時，行為只在宣告範圍內允許。雖然在大多數情況下預設可見性是私有的，但 `pub` 在某些情況下是預設的，即列舉變體、列舉欄位和特徵項目。`impl` 和 `mut` 將有一個一致的預設值：當完全省略時，範圍從 `pub` 繼承。這既是最方便的，也是與現有程式碼向後相容所必需的。

當存在 `ImplRestriction` 時，相關特徵的實作只允許在指定路徑內。任何在此範圍外的特徵實作都是編譯錯誤。當存在 `MutRestriction` 時，相關欄位的可修改使用只允許在指定路徑內。任何在範圍外對欄位的可修改使用都是編譯錯誤。此外，包含具有相關 `MutRestriction` 欄位的 `struct`、`union` 或列舉變體不得使用 `struct` 運算式進行構建，除非所有欄位在當前範圍內都不受限制。即使欄位不是直接宣告的情況也是如此，例如當使用函式式記錄更新時。

### 編譯器中的「可修改使用」

「可修改使用（mutable use）」的概念[已存在][mutating use method]於編譯器中。這涵蓋了所有這裡相關的情況，包括 `ptr::addr_of_mut!`、`&mut` 和直接對欄位賦值，同時排除內部可變性。因此，這裡不陳述「可修改使用」構成什麼的正式語義。

[mutating use method]: https://doc.rust-lang.org/nightly/nightly-rustc/rustc_middle/mir/visit/enum.PlaceContext.html#method.is_mutating_use

### 與特徵別名的互動

特徵別名無法被實作。因此，`impl` 限制與特徵別名之間的相容性不存在問題。

## 缺點

- 巨集需要處理額外的語法
- 需要學習更多語法
- 雖然解析是無歧義的，但 `trait impl(crate) Foo` 可能由於其與 `impl Foo` 的相似性而令人困惑。

## 替代方案

- `impl` 和 `mut` 限制可以是屬性，類似於 `#[non_exhaustive]`。
  - 提議的語法可以作為這些屬性的語法糖。
- 可見性可以被修改為接受限制作為參數類型，例如 `pub(crate, mut = self)`。這並不理想，因為限制並非在可見性有效的所有地方都允許。因此，任何錯誤都必須在編譯過程中比提議語法更晚出現。這也意味著巨集作者將無法只接受在給定上下文中有效的語法。此外，某些位置如列舉變體在語義上不接受可見性，但它們確實接受限制。
- 目前的語法將 `mut`/`impl` 關鍵字與限制範圍分開。這產生了冗長的語法。許多使用者可能想要類似的限制。如果我們提供更少的靈活性，我們能提供更簡單的語法嗎？新增一兩個關鍵字是否有幫助？我們可以選擇靈活性和冗長性較少但更簡單的語法。例如，`sealed` 或 `readonly`。

## 先前藝術

- [`readonly` crate] 模擬了在定義模組之外的不可修改欄位。具有此屬性的型別無法定義 `Deref`，這可能會有限制。此外，它適用於所有欄位，並且在定義 crate 內適用。使用此 crate 時，與借用檢查相關的原生唯讀欄位的優點也不適用。
- `derive-getters` 和 `getset` crates 是用於生成 getter 方法的 derive 巨集。後者還具有派生 setter 的能力。這展示了為常見行為提供簡化語法的實用性。此外，`getset` 允許明確設定派生方法的可見性。在這種方式上，它非常類似於為 `mut` 限制提供路徑的能力。
- 限制特徵實作的能力可以透過在私有模組中使用公開特徵來模擬。這的缺點是外部使用者無法再命名該特徵，防止其作為泛型界限使用。目前的診斷雖然技術上正確，但對下游使用者來說並不有用。
- 各種其他語言都有唯讀欄位，包括 C++、C#、Java、TypeScript、Kotlin 和 Swift。
- 許多語言的使用者，包括 Rust，定期透過提供 getter 方法而不提供 setter 方法來實作唯讀欄位，這展示了對此功能的需求。

## 未解決的問題

- 是否應該引入「不必要的限制」lint？當限制與可見性一樣嚴格或更不嚴格時它會觸發。此警告也可以用於 `pub(self)`。
  - 這是否必須作為此 RFC 的一部分來決定？
- 限制如何與 `macro_rules!` 匹配器一起使用？目前有一個 `vis` 匹配器，但為每種限制新增一個新的匹配器可能不明智。
  - 提議的語法不能新增到 `vis` 匹配器，因為它目前不限制可以跟隨的標記。因此，它可能會破壞現有程式碼，例如以下範例。

  ```rust
  macro_rules! foo {
      ($v:vis impl(crate) trait Foo) => {}
  }

  foo!(pub impl(crate) trait Foo);
  ```

  - `restriction` 匹配器可以工作，但限制在不同地方並不相同。
  - `mut_restriction` 和 `impl_restriction` 相對較長。
- 穩定性與限制之間的互動是什麼？
  - 建議：可見性是項目的固有部分；限制也應該如此。如果適用，可以在未來新增元資料，指示項目何時解除限制。這個設計留給語言團隊在必要時處理。在穩定化之前*不需要*做出決定，因為穩定性屬性本身並不穩定。
- 限制是否應該允許 `in` 語法？包含它與現有可見性語法一致。此外，不包含它將導致繼續使用 `impl` 的解決方法。對於 `mut`，沒有解決方法。這個語法對可見性不常使用，但在使用時非常有用。
- 是否應該禁止 `struct` 運算式？
  - 在哪些情況下希望在構建後禁止可修改性，但仍允許使用未檢查值進行構建？
- 是否應該為常見情況提供更簡單的語法？例如，`sealed` 或 `readonly`。也可以使用完全不同的語法。

## 未來可能性

- 明確封裝/窮盡特徵可能在未來發生。這有能力影響一致性，使其他 crate 可以依賴實作列表是窮盡的這一事實。由於特徵預設為未封裝，這不必現在決定。
- 特徵項目可以獲得自己適當的可見性和/或限制。這將允許不能被覆蓋的私有和/或預設特徵項目。
- 一次設定的欄位可能在未來出現。功能上，這將是「真正」的唯讀欄位，因為它們可以被構建但永遠不會被修改。它們不包含在此提議中，因為使用案例不明確，也沒有立即顯而易見的語法來支援這一點。
- 預設值可以在未來的 edition 中改變，例如使 `pub field: Type` 只在模組內可修改，而不是在任何地方都可修改。這似乎不太可能，因為這將是一個非常破壞性的改變，且好處必須是顯著的。
- 可以新增如 `impl(mod)` 這樣的語法作為 `impl(self)` 的替代，以提高清晰度。
- 如果認為必要，`impl` 和 `mut` 可以在不提供路徑的情況下使用。此行為將與完全省略關鍵字相同。
- `mut` 可以放置在 `struct` 或變體本身上，這等同於對每個欄位具有相同的限制。這將避免重複。
- 特徵實作可以被限制為只在特定範圍內使用。
