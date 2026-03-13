> 本文為 [RFC 3245](https://rust-lang.github.io/rfcs/3245-refined-impls.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## 精煉的 trait 實作

- Feature Name: `refined_impls`
- Start Date: 2022-03-22
- RFC PR: [rust-lang/rfcs#3245](https://github.com/rust-lang/rfcs/pull/3245)
- Rust Issue: [rust-lang/rust#100706](https://github.com/rust-lang/rust/issues/100706)

## 摘要
[summary]: #summary

本 RFC 泛化了 [`safe_unsafe_trait_methods` RFC][safe_unsafe]，允許 trait 的實作為其方法和常數的 API 添加型別資訊，這些資訊隨後成為該型別 API 的一部分。具體而言，生命週期和 where 子句允許超出 trait 所提供的範圍。

[safe_unsafe]: https://rust-lang.github.io/rfcs/2316-safe-unsafe-trait-methods.html

## 動機
[motivation]: #motivation

[RFC 2316][safe_unsafe] 引入了不安全 trait 方法的_安全實作_概念。這允許知道自己正在呼叫不安全 trait 方法的安全實作的程式碼，在不使用 unsafe 區塊的情況下進行呼叫。換句話說，以下程式碼在 RFC 2316 下是可行的（但尚未實作）：

```rust
trait Foo {
    unsafe fn foo(&self);
}

struct Bar;
impl Foo for Bar {
    fn foo(&self) {
        println!("No unsafe in this impl!")
    }
}

fn main() {
    // Call Bar::foo without using an unsafe block.
    let bar = Bar;
    bar.foo();
}
```

Unsafe 並不是唯一允許 impl 簽名比它們所實作的 trait「更具體」的領域。不幸的是，目前我們對這些情況的處理方式並不一致：

### 關聯型別

關聯型別是 impl _必須_透過指定具體型別來「更具體」的情況。

```rust
struct OnlyZero;

impl Iterator for OnlyZero {
    type Item = usize;
    fn next(&mut self) -> Option<Self::Item> {
        Some(0)
    }
}
```

這個具體型別對於任何可以使用該 impl 的程式碼都是完全透明的。呼叫端的程式碼可以依賴 `<OnlyZero as Iterator>::Item = usize` 這個事實。

```rust
let mut iter = OnlyZero;
assert_eq!(0usize, iter.next().unwrap());
```

### 方法簽名中的型別
[not-usable]: #types-in-method-signatures

我們也允許方法簽名與它們所實作的 trait 不同。

```rust
trait Log {
    fn log_all(iter: impl ExactSizeIterator);
}

struct OrderedLogger;

impl Log for OrderedLogger {
    // Don't need the exact size here; any iterator will do.
    fn log_all(iter: impl Iterator) { ... }
}
```

**然而，與 `unsafe` 和關聯型別不同，呼叫端的程式碼_無法_依賴 `log_all` 方法實作上放寬的要求。**

```rust
fn main() {
    let odds = (1..50).filter(|n| *n % 2 == 1);
    OrderedLogger::log_all(odds)
    // ERROR:              ^^^^ the trait `ExactSizeIterator` is not implemented
}
```

這是一個小痛點：為了讓使用者能夠使用這個 API，`OrderedLogger` 型別必須完全繞過 `Log` trait，改為提供固有方法。只需將上面範例中的 `impl Log for OrderedLogger` 改為 `impl OrderedLogger` 就足以使這段程式碼編譯通過，但它將不再實作該 trait。

本 RFC 的目的是修正語言中的不一致性，並透過移除這個小痛點來增加彈性。最後，它建立了一項政策以防止未來出現此類不一致性。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

在實作 trait 時，你可以使用比 trait 中定義更具體的函式簽名來_精煉_它們。例如，

```rust
trait Error {
    fn description(&self) -> &str;
}

impl Error for MyError {
    #[refine]
    fn description(&self) -> &'static str {
        "My Error Message"
    }
}
```

在這裡，`MyError` 的錯誤描述不依賴於 `MyError` 的值。`impl` 透過在回傳型別上添加 `'static` 生命週期來包含這個資訊。

知道自己正在處理 `MyError` 的程式碼就可以利用這個資訊。例如，

```rust
fn attempt_with_status() -> &'static str {
    match do_something() {
        Ok(_) => "Success!",
        Err(e @ MyError) => e.description(),
    }
}
```

這在引數位置或回傳位置使用 impl Trait 時會很有用。[^rpitit]

```rust
trait Iterable {
    fn iter(&self) -> impl Iterator;
}

impl<T> Iterable for MyVec<T> {
    #[refine]
    fn iter(&self) -> impl Iterator + ExactSizeIterator { ... }
}
```

請注意，在引數位置使用 impl Trait 時，函式簽名是透過_移除_限制來精煉的，這意味著這個特定的 impl 可以接受比一般情況更廣泛的輸入。Where 子句的運作方式相同：由於 where 子句始終必須由呼叫者證明，因此在 impl 中移除它們並為你的 API 允許更廣泛的使用情境是可以的。

```rust
trait Sink {
    fn consume(&mut self, input: impl Iterator + ExactSizeIterator);
}

impl Sink for SimpleSink {
    #[refine]
    fn consume(&mut self, input: impl Iterator) { ... }
}
```

最後，在 trait 中標記為 `unsafe` 的方法可以被精煉為安全的 API，允許程式碼在不使用 `unsafe` 區塊的情況下呼叫它們。

[^rpitit]: 在撰寫本文時，trait 中的回傳位置 impl Trait 尚不被允許。此處撰寫的指南文字僅用於說明如果允許此功能，我們將如何記錄這個特性。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### Trait 實作

以下文字應添加在 Rust 參考文件中[這個段落](https://doc.rust-lang.org/nightly/reference/items/implementations.html#trait-implementations)之後：

> Trait 實作必須定義所實作 trait 所宣告的所有非預設關聯項目，可以重新定義所實作 trait 定義的預設關聯項目，且不能定義任何其他項目。

實作中定義的每個關聯項目必須滿足以下條件。

**關聯常數**

* 必須是 trait 中對應項目型別的子型別。

**關聯型別**

* 關聯型別的值必須滿足 trait 項目上的所有限制。
* 每個 where 子句必須由 trait 本身和/或 trait 定義中的關聯型別上的 where 子句所蘊含，其中「蘊含」僅限於 supertrait 和 outlives 關係。_當[隱含限制][implied bounds]功能啟用時，這將擴展到所有隱含限制。_

**關聯函式**

* 必須回傳 trait 定義中回傳型別的任何子型別。
* 每個引數必須接受 trait 定義中對應引數型別的任何父型別。
* 每個 where 子句必須由 trait 本身和/或 trait 定義中的關聯函式上的 where 子句所蘊含，其中「蘊含」僅限於 supertrait 和 outlives 關係。_當[隱含限制][implied bounds]功能啟用時，這將擴展到所有隱含限制。_
* 除非 trait 定義也標記為 `unsafe`，否則不得標記為 `unsafe`。

當 impl 中的項目滿足這些條件時，我們稱它是 trait 項目的_有效精煉_。

[implied bounds]: https://rust-lang.github.io/rfcs/2089-implied-bounds.html

#### 使用精煉的實作

精煉的 API 在任何可以得知所使用 impl 的地方都可以使用。如果編譯器可以推斷出正在使用某個特定的 impl，則該 impl 所撰寫的 API 可供呼叫者使用。這包括 UFCS 呼叫，例如 `<MyType as Trait>::foo()`。

### 從目前行為的過渡

因為我們允許撰寫看起來是精煉的但[不可使用][not-usable]的 impl，所以上線此功能可能意味著自動穩定化新的生態系 API 表面。我們應該保守一些，要求函式庫作者使用 `#[refine]` 屬性來選擇加入精煉的 API。這可以分兩部分完成。

#### 對未標記的精煉 impl 發出 lint

在此 RFC 合併後，當使用者撰寫看起來是精煉的 impl 時，我們應該發出警告並建議他們複製所實作 trait 的確切 API。一旦此功能穩定化，我們可以建議使用 `#[refine]` 屬性來標記 impl 是有意精煉的。

#### 下一個版本的自動遷移

我們可能希望在 2024 版本中將上述 lint 升級為錯誤，或者使精煉成為預設行為而完全不需要任何屬性。無論哪種情況，我們都應該有一個自動的版本遷移來重寫使用者的程式碼以保留其語義。這意味著我們將把看起來是精煉的 trait 實作替換為所實作 trait 項目的原始 API。

#### 文件

以下內容可以添加到參考文件中，以記錄不同版本之間的差異。

##### `#[refine]` 屬性

在 Rust 2021 及更早版本中，與 trait 的 API 不完全匹配的 trait 項目精煉必須附帶項目上的 `#[refine]` 屬性。[^refine-edition]

基於歷史原因，在 Rust 2021 及更早版本中，我們允許以下功能的有效精煉不需要 `#[refine]` 屬性。然而，沒有此屬性，呼叫者無法使用任何精煉；效果將如同直接複製了 trait API。

* 生命週期
* Where 子句
* 引數位置的 impl Trait
* 生命週期
* Where 子句

[^refine-edition]: 取決於本 RFC 中未解決問題的結果，未來版本也可能是這種情況。

### 防止未來的歧義

本 RFC 建立了一項政策：每當 trait 實作中關聯項目的簽名*被允許與* trait 中的簽名不同時，該簽名中的資訊應該可被使用該實作的程式碼所使用。

本 RFC 特別不指定涉及 trait 的新語言功能*應該*在可能的地方允許精煉的 impl。語言可以選擇不接受該功能的精煉實作簽名。這應該逐案決定。

### RFC 2316

[RFC 2316][safe_unsafe] 被本 RFC 修訂，要求在不安全 trait 方法的安全實作上使用 `#[refine]`。

### 與其他功能的互動

#### 隱含限制

當[隱含限制][implied bounds]穩定化時，有效精煉的規則將根據上述斜體文字進行修改。

#### 特化

[特化][Specialization]允許 trait impl 重疊。每當兩個 trait impl 重疊時，必須根據特化 RFC 中列出的規則決定其中一個優先。優先的 impl 中的每個項目必須是重疊 impl 中對應項目的有效精煉。

[specialization]: https://rust-lang.github.io/rfcs/1210-impl-specialization.html

#### 泛型關聯型別

這些功能大多不會互動。然而，值得注意的是，目前泛型關聯型別[要求在 trait 定義上添加額外的限制][87479]，如果實作可能需要這些限制的話。此功能將允許不需要這些限制的實作省略它們，並從其型別的介面中移除該要求。

[87479]: https://github.com/rust-lang/rust/issues/87479

#### `const` 多型

我們可能希望允許實作在其方法上添加 `const`。這引發了一個問題：我們是否希望 trait 的_預設_方法也變成 `const`。例如：

```rust
impl Iterator for Foo {
    const fn next(&mut self) -> ...
}
```

`nth` 方法是否也應該被視為 `const fn`？

#### 方法分派

當有多個具有相同名稱但 `self` 型別不同的候選者時，[方法分派規則][method dispatch rules]可能會令人困惑。對 `impl Trait` 回傳型別的精煉可能會透過添加新的方法分派候選者而與此互動。請參閱[此評論][resolution-comment]中的範例。

方法分派規則可以在未來版本中改進，例如要求呼叫者在這些情況下消除所要呼叫方法的歧義。

[method dispatch rules]: https://doc.rust-lang.org/stable/reference/expressions/method-call-expr.html
[resolution-comment]: https://github.com/rust-lang/rfcs/pull/3245#issuecomment-1105959958

#### 不可滿足的 trait 成員

目前我們[要求具有不可滿足 `where` 子句的 trait 成員必須被實作][2829]。這導致在 impl 中丟棄不可滿足的限制（一種精煉形式），並在某些情況下依賴該項目永遠不會被使用的屬性。請參閱[此評論][unsat-comment]中的範例。本 RFC 將放寬該屬性。

任何程式碼為了正確性而依賴這種不可使用性屬性都應被視為錯誤，儘管在某些情況下可能需要 panic。

我們應該另外解決這個問題並允許實作者省略這類項目，但這超出了本 RFC 的範圍。

[2829]: https://github.com/rust-lang/rfcs/issues/2829
[unsat-comment]: https://github.com/rust-lang/rfcs/pull/3245#issuecomment-1120097693

## 缺點
[drawbacks]: #drawbacks

### 意外穩定化

對於函式庫作者而言，此功能可能造成更精煉的 API 被*意外*穩定化的情況。在穩定化之前，我們需要累積一些使用此功能的經驗，以確定是否適合在沒有標註的情況下允許精煉的 impl。

### 複雜性

整體而言，我們認為本 RFC 透過改善語言的一致性和彈性來降低複雜性。然而，本 RFC 提出了幾點可被視為增加語言複雜性的事項：

#### 向 Rust 參考文件添加文字

需要向參考文件添加文字的部分原因是，參考文件未指定什麼使得 trait 實作中的項目是有效的。目前允許某些種類的偏離並「忽略」其中一些的行為在任何地方都沒有被規範，而描述它可能同樣冗長。

#### 型別被允許對同一個 trait 擁有不同的 API

使用者可能透過在某個型別中看到某個 trait API 的使用方式而形成印象，然後驚訝地發現該用法並不能推廣到該 trait 的所有實作。

然而，在呼叫位置上，*trait* API 正在被使用（相對於固有 API，不同型別之間可能完全不同）這件事很少是顯而易見的。唯一顯而易見的地方是在泛型函式中，它通常只能存取原始 trait API。

### 重構
[Refactoring]: #refactoring

當一個 trait API 被某型別精煉時，該型別的使用者可能在不知不覺中依賴了該 API 的精煉細節。當他們試圖重構程式碼以對該型別進行泛型化時，這可能會帶來驚訝。

這個問題的一般形式並非精煉 impl 所特有。使程式碼泛型化總是會失去型別資訊（這正是目的），且通常需要你調整實作中的一些細節來補償。此功能會增加另一個可能發生這種情況的地方。使用在 trait 中定義的常數或方法，即使該 trait 在你的泛型限制中，也可能不夠——你的非泛型程式碼可能依賴了該項目的精煉面向。

在某些情況下，使用者可能意識到自己依賴了具體型別的太多細節，因此不想使程式碼泛型化，或需要重構它使其更通用。在其他情況下，他們可能希望添加額外的限制，使程式碼無需重大修改即可泛型化。

這個問題可以透過為精煉項目添加新的限制方式來解決或緩解，但這超出了本 RFC 的範圍且尚未完全設計。它們在下面的[限制精煉項目][Bounding refined items]中有所描述。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

本 RFC 試圖在範圍上保持最小化，同時完成其改善 Rust 一致性的既定目標。它旨在以使 Rust 更易學習、更易使用的方式來達成這一目標。

### 不做任何改變

不做任何改變會保持現狀，如[動機][Motivation]章節所示，現狀是令人困惑且不一致的。允許使用者撰寫實際上對呼叫端程式碼不可見的函式簽名違反了最小驚訝原則。盡早開始從這種狀態過渡比晚過渡好，以使未來的版本遷移不那麼具有破壞性。

### 要求實作使用與 trait 完全相同的 API

我們可以透過在目前版本中以警告來禁止「休眠精煉」（如本 RFC 所提議），並在未來版本中將其設為錯誤，來降低混淆的可能性。這種方法比本 RFC 中的方法更保守。然而，它讓 Rust 處於允許某些種類的精煉（如不安全方法的安全 impl）但不允許其他種類的狀態，而沒有明確的理由。

雖然我們可以無限期推遲是否允許此功能的問題，但我們認為允許此類精煉將使 Rust 更易學習、更易使用。

### 允許在 impl 項目以外的層級使用 `#[refine]`

我們可以允許在函式簽名的個別面向（如回傳型別、where 子句或引數型別）上使用 `#[refine]`。這將允許使用者更精確地限定精煉範圍，並確保他們沒有精煉該函式簽名的其他面向。然而，API 精煉不太可能是如此大的陷阱以至於需要這種精確的範圍限定。

另一個方向是，我們可以允許在 impl 本身上使用 `#[refine]`。這將在 impl 一次精煉多個項目時減少重複。目前不清楚這種需求是否足夠頻繁以證明其合理性。

## 先前技術
[prior-art]: #prior-art

### Java 協變回傳型別

如果你在 Java 中覆寫一個方法，回傳型別可以是原始型別的任何子型別。在該型別上呼叫該方法時，你會看到子型別。

### Auto trait

此處一個相關的先前技術是回傳位置 `impl Trait` 的 [auto trait 洩漏][auto-leakage]。目前函式庫作者可能在不知不覺中穩定化其回傳型別的 auto trait。與本提案不同的是，沒有對應於已穩定 API 表面的語法。

[auto-leakage]: https://rust-lang.github.io/rfcs/1522-conservative-impl-trait.html#oibit-transparency

## 未解決的問題
[unresolved-questions]: #unresolved-questions

### 在未來版本中是否應該要求 `#[refine]`？

如[缺點][Drawbacks]中所討論的，此功能可能導致函式庫作者意外發布他們並不打算穩定化的精煉 API。我們可以透過要求實作內的任何精煉項目上使用 `#[refine]` 屬性來防止這種情況。

有三個主要選項：

* `#[refine]` _始終必要_——impl 要承諾精煉介面就必須使用此屬性。在下一個版本中，我們可以使撰寫沒有 `#[refine]` 屬性的精煉介面成為硬性錯誤，以減少混淆。
* `#[refine]` 在下一個版本中是_建議的_。精煉介面在未來版本中始終有效，但如果未使用 `#[refine]`，我們會發出警告或預設拒絕的 lint。
* `#[refine]` 在下一個版本中是_不建議的_。精煉介面在未來版本中始終有效，完全不需要任何標註。

對 crates.io 上目前「休眠精煉」的發生頻率進行分析，以及從中取樣看有多少看起來是意外的、有多少看起來像 crate 作者可能有意公開的擴展 API，這將會很有幫助。

## 未來的可能性
[future-possibilities]: #future-possibilities

### Trait 中的回傳位置 `impl Trait`

精煉 impl 的一個動機使用案例是 trait 中的回傳位置 impl trait，這尚未成為已接受的 Rust 功能。你可以在[較早的 RFC](https://github.com/rust-lang/rfcs/pull/3193) 中找到有關此功能的更多詳細資訊。其用法在本 RFC 開頭的[範例][guide-level-explanation]中有所展示。

本 RFC 旨在獨立存在，但它也與該提案配合良好。

#### 與關聯型別的等價性

此功能的一個吸引人之處在於它可以被去糖化為回傳關聯型別的函式。

```rust
trait Foo {
    fn get_state(&self) -> impl Debug;
}

// Desugars to something like this:
trait Foo {
    type Foo = impl Debug;
    fn get_state(&self) -> Self::Foo;
}
```

如果 trait 使用關聯型別，實作者將能夠為這些型別指定具體值，並讓其使用者依賴它。

```rust
impl Foo for () {
    type Foo = String;
    fn get_state(&self) -> Self::Foo { "empty state".to_string() }
}

let _: String = ().foo();
```

有了精煉 impl，我們可以說這種去糖化是等價的，因為回傳位置 impl trait 將為實作者提供與關聯型別相同的彈性。

### 限制精煉項目
[Bounding refined items]: #bounding-refined-items

如[重構][Refactoring]缺點章節所述，在使現有程式碼泛型化時，使用者可能會遇到對 trait 本身未指定的具體型別精煉面向的依賴。在這種情況下，使用者可能希望添加額外的限制，使程式碼無需重大修改即可泛型化。

這個問題對於關聯型別已經存在，但可以為其添加限制。這暗示了幾種解決此問題的方法。

#### 新種類的限制

我們可以使對 trait API 所有可精煉面向添加限制成為可能。

我們很可能已經會希望允許限制方法的回傳型別：

```rust
trait Trait {
    fn foo() -> impl Clone;
}

fn take_foo<T: Foo>(_: T) where T::foo: Copy { ... }
```

這種需求出現在 `async`（例如需要限制 future 回傳型別為 `Send`）和像 `-> impl Iterator` 這樣需要額外屬性的情況中。提供這些限制的機制可能可以擴展到限制方法所接受的_引數_型別。

目前沒有辦法限制常數的型別。添加一種方法是可能的，但由於常數只允許子型別精煉（即生命週期比 trait 所要求的更長的型別），這種情況在實務中不太可能經常出現。

#### 退回到關聯型別

如上所述，關聯型別可以有限制，無論是對其確切值還是與其他 trait：

```rust
fn foo<T: Iterator<Item = u32>>(_: T) { ... }
fn bar<T: Iterator>(_: T) where T::Item: Clone { ... }
```

因為關聯型別是最靈活的選項，**我們可能希望使向 trait 添加關聯型別成為向後相容的操作**。例如，給定以下 trait：

```rust
trait Trait {
    fn foo() -> impl Clone;
}
```

我們希望能夠重構為類似這樣的形式：

```rust
trait Trait {
    type Foo: Clone;
    fn foo() -> Self::Foo;
}
```

至少需要以下幾點：

1. 當關聯型別的值可以被推斷時，不要求實作指定它們。例如：
   ```rust
   trait Trait {
       type Foo;
       fn foo() -> Foo;
   }

   impl Trait for () {
       fn foo() -> usize;
       // `type Foo = usize;` is not needed,
       // since it can be inferred from the above.
   }
   ```
1. 允許添加關聯型別而不破壞現有的 `dyn` 用法。例如，假設我們支援了帶有動態分派的回傳位置 `impl Trait`。使用[關聯型別預設值][associated type defaults]和型別別名 `impl Trait`，你可以寫：
   ```rust
   trait Trait {
       type Foo: Clone = impl Clone;
       fn foo() -> Foo;
   }
   ```
   並允許 `dyn Trait` 表示 `dyn Trait<Foo = impl Clone>`。

[associated type defaults]: https://github.com/rust-lang/rust/issues/29661

### 添加泛型參數

本 RFC 允許實作者將回傳位置的 `impl Trait` 替換為具體型別。相反地，有時希望將引數從具體型別*泛化*為 `impl Trait` 或新的泛型參數。

```rust
fn one_a(input: String) {}
fn one_b(input: impl Display) {}
```

更一般地，精煉介面的一種方式是透過引入新的泛型來泛化它。例如，以下是一些「未精煉」API `a` 及其精煉版本 `b` 的配對。

```rust
fn two_a(input: String) {}
fn two_b<T: Debug = String>(input: T) {}

fn three_a<'a>(&'a i32, &'a i32) {}
fn three_b<'a, 'b>(&'a i32, &'b i32) {}
```

可能也希望將省略的生命週期轉為生命週期參數以便命名：

```rust
fn four_a(&self) -> &str {}
fn four_b<'a>(&'a self) -> &'a str {}
```

本提案不允許向 trait 函式添加泛型參數，無論這些參數是命名的還是透過引數位置的 `impl Trait` 隱式建立的。原則上，兩種情況都可以運作，只要命名參數有預設值。然而，實作這一點可能會為編譯器引入複雜性。我們將是否應該允許這一點的問題留在本 RFC 的範圍之外。
