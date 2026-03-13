> 本文為 [RFC 2093](https://rust-lang.github.io/rfcs/2093-infer-outlives.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`infer_outlives`
- 開始日期：2017-08-02
- RFC PR：[rust-lang/rfcs#2093](https://github.com/rust-lang/rfcs/pull/2093)
- Rust Issue：[rust-lang/rust#44493](https://github.com/rust-lang/rust/issues/44493)

## 摘要
[summary]: #summary

移除 struct 上明確標註 `T: 'x` 的需求。我們將根據 struct 的欄位來推導這些要求是否存在。簡而言之，如果 struct 直接或間接包含一個帶有生命週期 `'x` 的 `T` 參考，我們就會推導出 `T: 'x` 是一個必要條件：

```rust
struct Foo<'x, T> {
  // inferred: `T: 'x`
  field: &'x T
}
```

明確標註仍然可以作為一個選項，用於控制 trait object 的生命週期預設值，以及單純為了向後相容。

## 動機
[motivation]: #motivation

現今，當你撰寫包含參考的泛型 struct 定義時，這些 struct 需要 `T: 'a` 形式的 where 子句：

```rust
struct SharedRef<'a, T>
  where T: 'a // <-- currently required
{
  data: &'a T
}
```

這些子句被稱為 *outlives 要求*，下一節（「背景」）會更詳細地說明它們在語意上的含義。**本 RFC 的首要目標是透過推導來使這些 `where T: 'a` 標註變得不必要。**

根據經驗，這些標註並不被廣泛理解。最常見的做法是等到編譯器要求你加上這些 where 子句時才去添加。這當然很煩人，但這些標註也讓程式碼變得雜亂，並加深了人們對 Rust 複雜度的印象。

有經驗的 Rust 使用者可能已經注意到，編譯器在其他情境中已經執行了類似的推導。特別是在函式定義或 impl 中，很少需要 outlives 要求。這是因為一種稱為 *implied bounds*（隱含約束）的機制（在下一節中也有更詳細的說明），它允許函式（或 impl）根據其參數類型（或輸入類型）來推導 outlives 要求：

```rust
fn foo<'a, T>(r: SharedRef<'a, T>) {
  // Gets to assume that `T: 'a` holds, because it is a requirement
  // of the parameter type `SharedRef<'a, T>`.
}
```

本 RFC 提出了一種在 struct 上也能推導 outlives 要求的機制。這並非 implied bounds 系統的延伸；一般而言，struct 的欄位類型不被視為 struct 定義的「輸入」，因此 implied bounds 不適用。實際上，我們試圖推導的標註正是用來驅動 implied bounds 系統的。為了在 struct 上推導這些 outlives 要求，我們將使用一種類似於 [variance 推導][variance inference] 的專門化不動點推導。

[variance inference]: https://github.com/rust-lang/rfcs/blob/master/text/0738-variance.md

還有一個相對冷門的地方會用到明確的生命週期標註：trait object 生命週期預設值（[RFC 599][]）。這方面的互動在下方的指南級說明中討論。

[RFC 599]: https://github.com/rust-lang/rfcs/blob/master/text/0599-default-object-bound.md

### 背景：現今的 outlives 要求

[RFC 34][] 建立了目前關於「outlives 要求」的規則。具體而言，為了使參考類型 `&'a T` 是「well formed」（合法的），編譯器必須知道類型 `T`「outlives」生命週期 `'a`——意即類型 `T` 中包含的所有參考在生命週期 `'a` 期間都必須是有效的。例如，類型 `i32` outlives 任何生命週期，包括 `'static`，因為它完全不包含參考。（Outlives 規則後來被 [RFC 1214][] 調整為更具語法性質。）

[RFC 34]: https://github.com/nikomatsakis/rfcs/blob/master/text/0034-bounded-type-parameters.md
[RFC 1214]: https://github.com/rust-lang/rfcs/blob/master/text/1214-projections-lifetimes-and-wf.md

在實務上，這意味著在 Rust 中，當你定義一個包含泛型類型參考或其他參考的參考的 struct 時，你需要為該 struct 類型加上各種 where 子句才能被視為合法。例如，考慮以下（目前不合法的）struct `SharedRef`：

```rust
struct SharedRef<'a, T> {
  data: &'a T
}
```

一般而言，要使 struct 定義合法，其欄位類型必須僅根據 struct 的 where 子句就能被確認為 well-formed。在此例中，欄位 `data` 的類型是 `&'a T`——要使其 well-formed，我們必須知道 `T: 'a` 成立。由於我們不知道 `T` 是什麼，我們要求在 struct 標頭加上 where 子句來斷言 `T: 'a` 必須成立：

```rust
struct SharedRef<'a, T>
  where T: 'a // currently required...
{
  data: &'a T // ...so that we know that this field's type is well-formed
}
```

原則上，泛型函式或 impl 也需要類似的 where 子句來確保其參數或輸入是 well-formed 的。然而，你可能已經注意到，事實並非如此。例如，以下函式照寫即合法：

```rust
fn foo<'a, T>(x: &'a T) {
  ..
}
```

這是因為 Rust 支援 **implied bounds**——特別是，每個函式和 impl 都**假定**其輸入的類型是 well-formed 的。在此例中，由於 `foo` 可以假定 `&'a T` 是 well-formed 的，它也可以推導出 `T: 'a` 必定成立，因此我們不需要 where 子句來斷言此事實。（目前，implied bounds 僅用於生命週期要求；待定的 [RFC 2089] 提議將此機制擴展到其他類型的約束。）

[RFC 2089]: https://github.com/rust-lang/rfcs/pull/2089

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

本 RFC 不引入任何新概念——而是（大致上）移除了主動意識到 outlives 要求的需要。特別是，編譯器將代替程式設計師推導 `T: 'a` 要求。因此，我們在前一節看到的 `SharedRef` struct 將不需要任何標註即可被接受：

```rust
struct SharedRef<'a, T> {
    r: &'a T
}
```

編譯器會推導出 `T: 'a` 必須成立才能使類型 `SharedRef<'a, T>` 合法。在某些情況下，要求可能透過多個 struct 來推導。因此，對於下面的 struct `Indirect`，我們也會推導出 `T: 'a` 是必要的，因為 `Indirect` 包含一個 `SharedRef<'a, T>`：

```rust
struct Indirect<'a, T> {
  r: SharedRef<'a, T>
}
```

### 仍然需要明確標註的情況

明確的 outlives 標註主要在以下情況仍然需要：生命週期和類型組合在關聯類型的值中，但不在 impl 的輸入類型之一中。例如：

```
trait MakeRef<'a> {
  type Type;
}

impl<'a, T> MakeRef<'a> for Vec<T>
  where T: 'a // still required
{
  type Type = &'a T;
}
```

在此例中，impl 有兩個輸入——生命週期 `'a` 和類型 `Vec<T>`（注意 `'a` 和 `T` 是 impl 的參數；輸入來自被實作的 trait 的參數）。這兩個輸入都不要求 `T: 'a`。因此，當我們嘗試將關聯類型的值指定為 `&'a T` 時，我們仍然需要一個 where 子句來推導 `T: 'a` 必須成立。

接著，如果這個關聯類型被用在 struct 中，也需要 where 子句。正如我們將在參考級說明中看到的，這是因為推導不考慮關聯類型正規化的結果，但這形成了一個相對簡單的規則——在存在像上面這樣的 impl 時需要明確的 where 子句：

```rust
struct Foo<'a, T>
  where T: 'a // still required, not inferred from `field`
{
  field: <Vec<T> as MakeRef<'a>>::Type
}
```

就目前演算法的框架而言，寫在 trait 上的 outlives 要求也必須明確傳播；然而，這通常已經作為現有約束的一部分：

```rust
trait Trait<'a> where Self: 'a {
  type Type;
}

struct Foo<'a, T>
  where T: Trait<'a> // implies `T: 'a` already, so no error
{
  r: <T as Trait<'a>>::Type // requires that `T: 'a` to be WF
}
```

### Trait object 生命週期預設值

[RFC 599][]（後來由 [RFC 1156] 修訂）規定了 trait object 類型的預設值規則。通常，作為 struct 參數出現的 trait object 類型會被賦予隱含約束 `'static`；因此 `Box<Debug>` 預設為 `Box<Debug + 'static>`。然而，trait object 的參考預設會被賦予該參考的生命週期；因此 `&'a Debug` 預設為 `&'a (Debug + 'a)`。

包含明確 `T: 'a` where 子句的 struct，則使用給定的生命週期 `'a` 作為 trait object 的預設值。因此，給定如下的 struct 定義：

```rust
struct Ref<'a, T> where T: 'a + ?Sized { .. }
```

類型 `Ref<'x, Debug>` 預設為 `Ref<'x, Debug + 'x>` 而非 `Ref<'x, Debug + 'static>`。實際上，`where T: 'a` 宣告充當一種信號，表示 `Ref` 的行為像是一個「對 `T` 的參考」。

本 RFC 不改變這些預設值規則。特別是，這些預設值在 where 子句推導發生**之前**就已套用，因此不受推導結果的影響。Trait object 預設值因此需要在 struct 上有明確的 `where T: 'a` 宣告；事實上，這類明確宣告可以被視為主要是為了告知 trait object 生命週期預設值而存在，因為在其他情況下通常不需要它們。

[RFC 1156]: https://github.com/rust-lang/rfcs/blob/master/text/1156-adjust-default-object-bounds.md

### 遠端錯誤，及其被認為不太可能的原因

最初，我們避免在 struct 類型上推導 `T: 'a` 標註，部分原因是擔心「遠端」錯誤訊息，即很難看出 outlives 要求的來源。例如，考慮這樣的設定：

```rust
struct Indirect<'a, T> {
  field: Direct<'a, T>
}

struct Direct<'a, T> {
  field: &'a T
}
```

這裡，這兩個 struct 都要求 `T: 'a`，但這個要求沒有被明確寫出。如果你可以看到 `Direct` 的完整定義，那麼這個要求來自 `&'a T` 類型可能是顯而易見的，但要為 `Indirect` 發現這一點則需要深入查看它所參考的所有類型的定義。

原則上，這種錯誤可能發生，但有很多理由相信「遠端錯誤」在實務上不會成為問題：

- 推導約束的方式確保了被給予（例如，作為參數）現有 `Indirect` 或 `Direct` 值的程式碼已經能夠假定所需的 outlives 關係成立。
- 建立 `Indirect` 或 `Direct` 值的程式碼也必須建立在 `Direct` 中找到的 `&'a T` 參考，而建立*該*參考只有在 `T: 'a` 時才是合法的。

換句話說，回想一下你撰寫 Rust 程式碼的經驗：你有多常遇到需要在**struct 定義之外**撰寫 `where T: 'a` 或 `where 'a: 'b` 才能解決的錯誤？至少以作者的經驗來說，這種錯誤相當少見。

儘管如此，遠端錯誤*仍然可能*發生，通常是圍繞 impl 和關聯類型值，如前一節所述。例如，以下 impl 無法編譯：

```rust
trait MakeRef<'a> {
  type Type;
}

impl<'a, T> MakeRef<'a> for Vec<T> {
  type Type = Indirect<'a, T>;
}
```

這裡，由於類型 `Indirect<'a, T>` 的關係，我們會缺少一個 `T: 'a` 的 where 子句，就像我們在前一節中看到的一樣。在這種情況下，調整錯誤訊息的措辭可以幫助使原因更加清晰。類似於 auto trait，這個想法是幫助追蹤導致 `T: 'a` 要求的路徑，代使用者找出原因：

```
error[E0309]: the type `T` may not live long enough
 --> src/main.rs:6:3
   |
 6 |   type Type = Indirect<'a, T>;
   |   ^^^^^^^^^^^^^^^^^^^^^^^^^^^^ the type `Indirect<'a, T>` requires that `T: 'a`
   |
   = note: `Indirect<'a, T>` requires that `T: 'a` because it contains a field of type `Direct<'a, T>`
   = note: `Direct<'a, T>` requires that `T: 'a` because it contains a field of type `&'a T`
```

### 對語意化版本的影響

由於 implied bounds 規則，目前移除 `where T: 'a` 標註可能是一個破壞性變更。在本 RFC 之後，規則變得更為微妙：移除一個標註仍然可能是破壞性變更（即使它會被推導出來），因為 trait object 規則的關係；但同時，添加或移除 `&'a T` 類型的欄位可能會影響推導結果，因此也可能是破壞性變更。舉例來說，考慮如下的 struct：

```rust
struct Iter<'a, T> {
  vec: &'a Vec<T> // Implies: `T: 'a`
}
```

現在想像一個以 `Iter` 作為引數的函式：

```rust
fn foo<'a, T>(iter: Iter<'a, T>) { .. }
```

在本 RFC 下，此函式可以因其參數類型的 implied bounds 而假定 `T: 'a`。但如果 `Iter<'a, T>` 被修改為（例如）移除欄位 `vec`，那麼它可能不再要求 `T: 'a` 成立，因此 `foo()` 也不再擁有 `T: 'a` 的隱含約束。

這種情況被認為不太可能發生：通常，如果一個 struct 有生命週期參數（如 `Iter` struct），那麼它包含（或可能包含）借用參考這一事實對其運作方式是相當根本的。如果該借用參考被完全移除，那麼 struct 的 API 很可能會以其他不相容的方式改變，因為這意味著 struct 現在取得了它以前借用的資料的所有權（或者擁有比以前更少的資料存取權）。

**注意：** 這不是私有欄位類型的變更會導致下游錯誤的唯一情況：引入 object 類型可能會抑制 `Send` 和 `Sync` 等 auto trait。它們的共同點在於都與 Rust 的記憶體安全檢查密切相關。人們普遍認為平行化是反封裝的，因為要知道兩段程式碼是否可以平行執行，你必須知道它們存取了什麼資料，但為了最強的封裝性，你希望隱藏這個事實。記憶體安全有類似的特性：為了保證參考始終有效，我們需要知道它們出現在哪裡，即使它們深深嵌套在 struct 層次結構中。緩解這類微妙的語意化版本問題的最佳方式可能是擁有一個能偵測並警告不相容變更的工具。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

其意圖是讓 outlives 推導在編譯器管線中與 variance 推導同時進行。特別是，這是在我們已經能夠從 HIR 建構「語意」或「內部」類型之後的階段（因此我們不必以純語法的方式定義推導）。然而，這仍然是相對早期的階段，所以我們希望避免做像求解 trait 這樣的事情。如同 variance 推導，新的推導是一個迭代演算法，持續推導額外的要求直到達到不動點。

對於使用者宣告的每個 struct，我們將推導一組隱含的 outlives 標註。這些標註採取以下幾種形式之一：

- `'a: 'b`——兩個生命週期（通常是 trait 的參數）被要求其中一個 outlives 另一個
- `T: 'a`——trait 的類型參數 `T` 被要求 outlives 生命週期 `'a`，該生命週期是 trait 的參數或 `'static`
- `<T as Trait<..>>::Item: 'a`——關聯類型的值被要求 outlives 生命週期 `'a`，該生命週期是 trait 的參數或 `'static`（這裡 `T` 代表任意類型）。

我們將為每個 struct `S` 推導一個最小的標註集合 `A[S]`。此集合必須滿足由以下演算法推導出的約束。

首先，如果 struct 包含符合上述形式的 where 子句 `C`，那麼我們加入約束 `C in A[S]`。例如，在以下 struct 中：

```rust
struct Foo<'a, T> where T: 'a { .. }
```

我們會加入約束 `(T: 'a) in A[S]`。

接著，對於 struct `S` 中每個類型為 `T_f` 的欄位 `f`，我們推導出使 `T_f` well-formed 所需的每個 outlives 要求，並要求這些要求被包含在 `A[S]` 中。**這是在未正規化的類型 `T_f` 上進行的。** 這些規則可以從 [RFC 1214][] 中給出的推導規則相當直接地推導出來。我們不會給出規則的完整列舉，只描述演算法的概要：

- 包含參考類型如 `&'a T` 的欄位自然要求 `T: 'a` 必須被滿足（這裡 `T` 代表「某個類型」而不一定是類型參數；例如，`&'a &'b i32` 會導致 outlives 要求 `'b: 'a`）。
- 對 struct 的參考如 `Foo<'a, T>` 也可能需要 outlives 要求。這是透過在替換其參數後檢查 `A[Foo]` 的（目前）值來確定的。
- 對於關聯類型參考如 `<T as BarTrait<'a>>::Type`，我們不嘗試正規化，而僅檢查 `T` 是否 well-formed。
  - 這部分是展望未來，在這個階段，我們可能還不知道是從哪個 trait 進行投影（在目前的編譯器實作中，我們已經知道了）。
  - 注意我們不會在 trait 上推導額外的要求，我們只使用使用者給定的值。
  - 更進一步注意，在 impl 上宣告的 where 子句在此處永遠不相關。

推導完成後，作為 `A` 一部分推導出的隱含 outlives 要求在此階段之後的所有方面都成為 struct 的 predicate 的一部分。

注意推導不是「完備的」——即，它不保證能找到最終所需的所有 outlives 要求（特別是，它找不到那些通過正規化產生的要求）。此外，它只涵蓋 outlives 要求，而不涵蓋其他類型的 well-formedness 規則（例如，像 `T: Eq` 這樣的 trait 要求）。因此，在推導完成後，我們仍然像今天一樣檢查每個類型是否 well-formed，但推導出的 outlives 要求會在作用域內。

### 範例 1：一個參考

最簡單的範例是 struct 中直接包含一個參考類型：

```rust
struct Foo<'a, T> {
  bar: &'a [T]
}
```

這裡，參考類型要求 `[T]: 'a`，而這又在 `T: 'a` 時成立。因此我們會建立一個單一約束，即 `(T: 'a) in A[Foo]`。

### 範例 2：投影

在某些情況下，outlives 要求不是 `T: 'a` 的形式，如此範例：

```rust
struct Foo<'a, T: Iterator> {
  bar: &'a T::Item
}
```

這裡，要求將是 `<T as Iterator>::Item: 'a`。

### 範例 3：明確的 where 子句

在某些情況下，我們可能有來自明確 where 子句而非欄位類型的約束，如以下範例：

```rust
struct Foo<'b, U> {
  bar: Bar<'b, U>
}

struct Bar<'a, T> where T: 'a {
  x: &'a (),
  y: T
}
```

這裡，`Bar` 以 where 子句 `T: 'a` 宣告。這導致了約束 `(T: 'a) in A[Bar]`。`Foo` 則要求 `Bar<'b, U>` 的任何 outlives 要求都被滿足，因此有規則 `('a => 'b, T => U) (A[Bar]) <= A[Foo]`。最小解為：

- `A[Foo] = (U: 'b)`
- `A[Bar] = (T: 'a)`

這意味著我們會為 `Foo` 推導出一個隱含的 outlives 要求 `U: 'b`；對於 `Bar`，我們會推導出 `T: 'a`，但那已經被明確宣告了。

### 範例 4：正規化或其缺失

讓我們重新審視 where 子句來自 impl 的情況：

```rust
trait MakeRef<'a> {
  type Type;
}

impl<'a, T> MakeRef<'a> for Vec<T>
  where T: 'a
{
  type Type = &'a T;
}

struct Foo<'a, T> { // Results in an error
  foo: <Vec<T> as MakeRef<'a>::Type
}
```

這裡，對於 struct `Foo<'a, T>`，我們實際上不會為其 where 子句集合建立任何約束，因此我們會推導出一個空集合。這是因為我們遇到了欄位類型 `<Vec<T> as MakeRef<'a>>::Type`，在這種情況下我們忽略 trait 參考本身，只要求 `Vec<T>` 是 well-formed 的，而這不會產生任何 outlives 要求，因為它不包含參考。

現在，當我們去檢查 `Foo` 的完整 well-formedness 規則時，會得到一個錯誤——這是因為在該上下文中，我們會嘗試正規化關聯類型參考，但由於我們沒有任何聲明 `T: 'a` 的 where 子句（而 impl 需要它），因此會失敗。

### 範例 5：多個區域

有時 outlives 關係可以在多個區域之間推導，而不僅是類型參數。考慮以下情況：

```rust
struct Foo<'a,'b,T> {
    x: &'a &'b T
}
```

這裡，類型 `&'a &'b T` 的 WF 規則要求：

- `'b: 'a` 成立，因為外層參考；以及
- `T: 'b` 成立，因為內層參考。

## 缺點
[drawbacks]: #drawbacks

主要缺點已在指南級說明中深入涵蓋，該節也說明了為什麼它們不被認為是重大問題：

- 遠端錯誤
  - 可以透過更好的說明來有效緩解
- 移除欄位可能影響語意化版本相容性
  - 被認為在實務上不太可能頻繁發生
  - 變更欄位類型影響語意化版本相容性已經是既有事實
  - 類似語意化版本的工具可以幫助緩解

## 理由與替代方案
[alternatives]: #alternatives

自然地，我們可以選擇維持現狀，繼續要求 struct 上的 outlives 標註。然而，假設我們確實希望移除它們，主要的替代方案是考慮在各方面比本 RFC 走得*更遠*。

我們可以嘗試為 impl 也推導 outlives 要求，從而消除最後一個需要 `T: 'a` 要求的地方。然而，這會在實作中引入複雜性——為了將要求從 impl 傳播到 struct，我們必須能夠進行關聯類型正規化，因此需要求解 trait，但我們必須在知道每個 struct 的完整 WF 要求之前就做到這一點。目前的設計避免了這種複雜性。

## 未解決的問題
[unresolved]: #unresolved-questions

無。
