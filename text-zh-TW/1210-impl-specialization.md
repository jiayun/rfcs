> 本文為 [RFC 1210](https://rust-lang.github.io/rfcs/1210-impl-specialization.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：specialization（特化）
- 開始日期：2015-06-17
- RFC PR：[rust-lang/rfcs#1210](https://github.com/rust-lang/rfcs/pull/1210)
- Rust Issue：[rust-lang/rust#31844](https://github.com/rust-lang/rust/issues/31844)

## 摘要

本 RFC 提出了一項*特化*設計，允許多個 `impl` 區塊適用於相同的型別／特徵，只要其中一個區塊明顯「更具體」。在重疊的情況下，會使用更具體的 `impl` 區塊。此處提出的設計也支援根據涉及型別的具體資訊來精煉預設特徵實作。

整體而言，這項對特徵系統相對較小的擴展帶來了效能和程式碼重用方面的好處，並且為主要基於特徵系統的「高效繼承」方案奠定了基礎（在即將發佈的配套 RFC 中描述）。

## 動機

特化沿著幾個不同的軸帶來好處：

* **效能**：特化擴展了「零成本抽象」的範圍，因為特化的 impl 可以為抽象的特定、具體情況提供自訂的高效能程式碼。

* **重用**：此處提出的設計也支援在給定涉及型別的細節後，精煉特徵的預設（但不完整的）實作。

* **奠基**：此設計為透過特徵系統支援[「高效繼承」](https://internals.rust-lang.org/t/summary-of-efficient-inheritance-rfcs/494)奠定了基礎。

以下各小節將更詳細地探討每項動機。

### 效能

特化最簡單且最長期的動機是效能。

舉一個非常簡單的例子，假設我們新增一個用於多載 `+=` 運算子的特徵：

```rust
trait AddAssign<Rhs=Self> {
    fn add_assign(&mut self, rhs: Rhs);
}
```

很容易想要為任何同時具備 `Clone` 和 `Add` 的型別提供一個 impl：

```rust
impl<R, T: Add<R> + Clone> AddAssign<R> for T {
    fn add_assign(&mut self, rhs: R) {
        let tmp = self.clone() + rhs;
        *self = tmp;
    }
}
```

這個 impl 特別好，因為它意味著你經常不需要同時約束 `Add` 和 `AddAssign`；通常 `Add` 就足以給你兩個運算子。

然而，在今天的 Rust 中，這樣的 impl 將排除任何更特化的實作，例如避免呼叫 `clone` 的實作。這意味著在簡單抽象和程式碼重用與效能之間存在張力。特化透過允許全面實作和更具體的實作共存來解決這種張力，盡可能使用特化的實作（從而保證最大效能）。

更廣泛地說，今天的特徵已經可以在 Rust 中提供靜態分派，但它們仍然可能施加抽象稅。例如，考慮 `Extend` 特徵：

```rust
pub trait Extend<A> {
    fn extend<T>(&mut self, iterable: T) where T: IntoIterator<Item=A>;
}
```

實作該特徵的集合能夠從任意迭代器插入資料。今天，這意味著實作除了知道它的引數 `iterable` 可以被轉換為迭代器之外，不能假設任何其他事情。這意味著程式碼必須透過反覆呼叫 `next` 並逐一插入元素來工作。

但在特定情況下，例如用切片擴展向量，可以實現更有效率的實作——而最佳化器並不總是能夠自動產生它。在這種情況下，特化可以用來兩全其美：保留 `extend` 的抽象，同時為特定情況提供自訂程式碼。

本 RFC 中的設計依賴於多個重疊的特徵 impl，因此要利用 `Extend` 我們需要做一些重構：

```rust
pub trait Extend<A, T: IntoIterator<Item=A>> {
    fn extend(&mut self, iterable: T);
}

// The generic implementation
impl<A, T> Extend<A, T> for Vec<A> where T: IntoIterator<Item=A> {
    // the `default` qualifier allows this method to be specialized below
    default fn extend(&mut self, iterable: T) {
        ... // implementation using push (like today's extend)
    }
}

// A specialized implementation for slices
impl<'a, A> Extend<A, &'a [A]> for Vec<A> {
    fn extend(&mut self, iterable: &'a [A]) {
        ... // implementation using ptr::write (like push_all)
    }
}
```

其他種類的特化也是可能的，包括使用標記特徵（marker trait）如：

```rust
unsafe trait TrustedSizeHint {}
```

可以讓最佳化適用於比切片更廣泛的型別集合，但仍然比 `T: IntoIterator` 更具體。

### 重用

今天特徵中的預設方法相當有限：它們只能假設特徵本身提供的 `where` 子句，而且沒有辦法提供依賴更具體型別資訊的條件式或精煉預設值。

例如，考慮一個不同的 `+` 和 `+=` 多載設計，使它們總是一起被多載：

```rust
trait Add<Rhs=Self> {
    type Output;
    fn add(self, rhs: Rhs) -> Self::Output;
    fn add_assign(&mut self, rhs: Rhs);
}
```

在這種情況下，沒有自然的方式來提供 `add_assign` 的預設實作，因為我們不想將 `Add` 特徵限制為 `Clone` 資料。

本 RFC 中的特化設計也允許 *default impl*，它可以提供特化的預設值而不需要實際提供完整的特徵實作：

```rust
// the `default` qualifier here means (1) not all items are implied
// and (2) those that are can be further specialized
default impl<T: Clone, Rhs> Add<Rhs> for T {
    fn add_assign(&mut self, rhs: Rhs) {
        let tmp = self.clone() + rhs;
        *self = tmp;
    }
}
```

這個 default impl *不*意味著 `Add` 已為所有 `Clone` 資料實作，而只是當你確實 impl `Add` 且 `Self: Clone` 時，可以省略 `add_assign`：

```rust
#[derive(Copy, Clone)]
struct Complex {
    // ...
}

impl Add<Complex> for Complex {
    type Output = Complex;
    fn add(self, rhs: Complex) {
        // ...
    }
    // no fn add_assign necessary
}
```

精煉預設值的一個特別好的案例來自特徵層次結構：你有時可以使用子特徵的方法來改進預設的父特徵方法。例如，考慮 `size_hint` 和 `ExactSizeIterator` 之間的關係：

```rust
default impl<T> Iterator for T where T: ExactSizeIterator {
    fn size_hint(&self) -> (usize, Option<usize>) {
        (self.len(), Some(self.len()))
    }
}
```

### 支援高效繼承

最後，特化可以被視為一種繼承形式，因為在全面實作中定義的方法可以被更特化的 impl 以細粒度的方式覆寫。正如我們將看到的，這個類比是特化設計的有用指導。但它不僅如此：此處提出的特化設計是專門為了支援「高效繼承」方案（如[此處](https://internals.rust-lang.org/t/summary-of-efficient-inheritance-rfcs/494)討論的那些）而量身訂做的，而不需要新增一個完全獨立的繼承機制。

支撐此設計的關鍵洞察是，像 C++ 和 Java 這樣的語言中的虛擬方法定義實際上包含兩個不同的機制：虛擬分派（也稱為「晚期繫結」）和實作繼承。這兩個機制可以被分離並獨立處理；本 RFC 包含一個與虛擬分派不同的「實作繼承」機制，在許多其他情境中也很有用。但它可以與正交的虛擬分派機制很好地結合，為許多先前 RFC 所針對的「高效繼承」目標提供完整的方案。

作者正在準備一份配套 RFC，展示如何透過對語言相對較小的進一步擴展來實現這一點。但應該說的是，*本* RFC 中的設計獨立於其配套 RFC 有充分的動機。

## 詳細設計

有相當多的內容要涵蓋，所以我們將從以直觀術語進行的基本概述開始，然後更正式地檢視規範。

在最簡單的層面上，特化是關於允許 impl 區塊之間的重疊，只要對於落入重疊區域的任何型別，總是有一個明確的「勝出者」。例如：

```rust
impl<T> Debug for T where T: Display {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        <Self as Display>::fmt(self, f)
    }
}

impl Debug for String {
    fn fmt(&self, f: &mut Formatter) -> Result {
        try!(write!(f, "\""));
        for c in self.chars().flat_map(|c| c.escape_default()) {
            try!(write!(f, "{}", c));
        }
        write!(f, "\"")
    }
}
```

這對 impl 的概念是，你可以放心地知道*任何*實作 `Display` 的型別也會透過合理的預設值實作 `Debug`，但在有需要時可以繼續提供更具體的 `Debug` 實作。特別是，直覺是 `Self` 型別為 `String` 在某種程度上比 `T where T: Display`「更具體」或「更具象」。

詳細設計的大部分旨在使這個直覺更加精確。但首先，我們需要探討當你以任何形式引入特化時會出現的一些問題。

### 風險：與型別檢查的互動

考慮以下這個有點奇怪的重疊 impl 範例：

```rust
trait Example {
    type Output;
    fn generate(self) -> Self::Output;
}

impl<T> Example for T {
    type Output = Box<T>;
    fn generate(self) -> Box<T> { Box::new(self) }
}

impl Example for bool {
    type Output = bool;
    fn generate(self) -> bool { self }
}
```

這裡需要注意的關鍵點是關聯型別的差異：全面實作使用 `Box<T>`，而 `bool` 的 impl 只使用 `bool`。如果我們編寫一些使用上述 impl 的程式碼，我們會陷入麻煩：

```rust
fn trouble<T>(t: T) -> Box<T> {
    Example::generate(t)
}

fn weaponize() -> bool {
    let b: Box<bool> = trouble(true);
    *b
}
```

發生了什麼？當型別檢查 `trouble` 時，編譯器有一個一無所知的型別 `T`，並看到嘗試透過 `Example::generate(t)` 使用 `Example` 特徵。由於全面實作，這種使用 `Example` 是被允許的——但更進一步，全面實作中找到的關聯型別現在可以直接使用，因此在 `trouble` 中 `<T as Example>::Output` 被認為是 `Box<T>`，允許 `trouble` 通過型別檢查。但在*單態化*期間，`weaponize` 實際上會產生一個返回布林值的程式碼版本，然後嘗試解引用該布林值。換句話說，型別檢查器看到的與程式碼生成看到的不同。糟糕。

那到底哪裡出了問題？鑑於全面實作，編譯器假設所有 `T` 都滿足 `T: Example` 應該是沒問題的。但*同時*假設關聯型別將是全面實作中給出的那些，這明顯是有問題的。因此，「顯而易見的」解決方案是透過阻止 `trouble` 假設 `<T as Example>::Output` 是 `Box<T>` 來在 `trouble` 中產生型別錯誤。

不幸的是，這個解決方案行不通。首先，這將是一個破壞性變更，因為以下程式碼在今天*確實*可以編譯：

```rust
trait Example {
    type Output;
    fn generate(self) -> Self::Output;
}

impl<T> Example for T {
    type Output = Box<T>;
    fn generate(self) -> Box<T> { Box::new(self) }
}

fn trouble<T>(t: T) -> Box<T> {
    Example::generate(t)
}
```

而且確實有些情況下這種模式很重要。舉一個例子，考慮切片迭代器的以下 impl：

```rust
impl<'a, T> Iterator for Iter<'a, T> {
    type Item = &'a T;
    // ...
}
```

下游程式碼必須能夠假設 `<Iter<'a, T> as Iterator>::Item` 就是 `&'a T`，無論 `'a` 和 `T` 是什麼，這是必不可少的。

此外，說編譯器可以在*不使用*特化時做出這種假設也行不通，因為我們想允許下游 crate 新增特化的 impl。我們需要預先知道。

另一個可能性是簡單地禁止關聯型別的特化。但上面描述的問題不僅限於關聯型別。特徵中的每個函式／方法都有一個實作閉包型別的隱式關聯型別，關於全面實作的類似錯誤假設也可能出現在那裡。然而，它們是否可以被武器化並不完全清楚。（話雖如此，先只穩定函式／方法的特化，等到關聯型別特化的強烈使用案例出現後再穩定它，可能是合理的。）

本 RFC 提出的解決方案是將特徵中項目的特化視為逐項*選擇加入*，在下一節中描述。

### `default` 關鍵字

許多允許在某些層次結構中精煉行為的靜態型別語言也提供了用來表示是否允許這樣做的方式：

- C++ 需要 `virtual` 關鍵字來允許子類別覆寫方法。現代 C++ 也支援 `final` 和 `override` 限定符。

- C# 在定義時需要 `virtual` 關鍵字，在覆寫現有方法時需要 `override`。

- Java 預設使方法為虛擬的，但支援 `final` 作為退出選項。

為什麼要有這些限定符？覆寫實作在某種程度上是「遠距操作」。這意味著實際被執行的程式碼在例如定義類別時並不明顯；它可以在其他地方定義的子類別中改變。要求限定符是一種表示這種非本地變更正在發生的方式，這樣你就知道需要更全面地查看才能理解類別的實際行為。

雖然 impl 特化不直接涉及虛擬分派，但它與繼承密切相關，而且它允許一定程度的「遠距操作」（正如我們將看到的，受一致性規則的制約）。因此我們可以直接借鑑這些先前的設計。

本 RFC 提出了類似 C++ 的「預設 final」語意，與今天的 Rust 向後相容，這意味著以下重疊 impl 是被禁止的：

```rust
impl<T> Example for T {
    type Output = Box<T>;
    fn generate(self) -> Box<T> { Box::new(self) }
}

impl Example for bool {
    type Output = bool;
    fn generate(self) -> bool { self }
}
```

這些 impl 的錯誤在於第一個 impl 隱式地定義了其項目的「final」版本，因此不允許在進一步的特化中被精煉。

如果你想允許某個項目的特化，你可以透過 `default` 限定符*在 impl 區塊內*來做到：

```rust
impl<T> Example for T {
    default type Output = Box<T>;
    default fn generate(self) -> Box<T> { Box::new(self) }
}

impl Example for bool {
    type Output = bool;
    fn generate(self) -> bool { self }
}
```

因此，當你試圖理解將要執行什麼程式碼時，如果你看到一個適用於某個型別的 impl 且相關項目*未*被標記為 `default`，你就知道你看到的定義就是將要適用的。另一方面，如果項目被標記為 `default`，你需要掃描是否有其他可能適用於你的型別的 impl。下面描述的一致性規則有助於在實務中限制此搜尋的範圍。

這個設計最佳化了對何時允許特化的細粒度控制。值得暫停片刻，考慮一些關於設計的替代方案和問題：

- **為什麼在 impl 而不是特徵上標記 `default`？** 有幾個原因讓 `default` 在 impl 層級上適用。首先，特徵從根本上是*介面*，而 `default` 實際上是關於*實作*的。其次，正如我們將看到的，能夠「封閉」某個特化途徑同時保持其他途徑開放是有用的；在特徵層級上做是全有或全無的選擇。

- **為什麼在項目而不是整個 impl 上標記 `default`？** 同樣，這主要是關於粒度；能夠固定 impl 的一部分同時讓其他部分開放進行特化是有用的。此外，雖然本 RFC 不提議這樣做，但我們可以稍後輕鬆新增一個簡寫，其中 `default impl Trait for Type` 是對 impl 中所有項目新增 `default` 的語法糖。

- **`default` 會不會與預設方法混淆？** 會！但是有用地混淆：正如我們將看到的，在本 RFC 的設計中，今天的預設方法成為明天特化的語法糖。

最後，`default` 如何幫助解決上述風險？很簡單：來自全面實作的關聯型別如果被標記為 `default`，必須被「不透明地」處理。也就是說，如果你寫了這些 impl：

```rust
impl<T> Example for T {
    default type Output = Box<T>;
    default fn generate(self) -> Box<T> { Box::new(self) }
}

impl Example for bool {
    type Output = bool;
    fn generate(self) -> bool { self }
}
```

那麼函式 `trouble` 將無法通過型別檢查：

```rust
fn trouble<T>(t: T) -> Box<T> {
    Example::generate(t)
}
```

錯誤在於 `<T as Example>::Output` 不再正規化為 `Box<T>`，因為適用的全面實作將該型別標記為 `default`。`default` 是選擇加入的這一事實使得此行為向後相容。

此解決方案的主要缺點是：

- **API 演進**。對關聯型別新增 `default` 會*移除*一些能力，這使其成為公開 API 的破壞性變更。（原則上，這對於函式／方法也可能是正確的，但那裡的破壞至多是理論上的。）然而，鑑於到目前為止討論的設計限制，這似乎是任何簡單、向後相容設計的不可避免的方面。

- **冗長**。特徵系統的某些用法可能會導致大量輸入 `default`。本 RFC 採取保守的方法，在細粒度層級引入關鍵字，但為未來在需要時新增簡寫（如撰寫 `default impl ...`）留下空間。

### 重疊 impl 與特化

#### 什麼是重疊？

今天的 Rust 不允許 impl 之間有任何「重疊」。直覺上，這意味著你不能撰寫兩個可能適用於相同「輸入」型別的特徵 impl。（輸入型別是 `Self` 或特徵的型別參數。）為了發生重疊，輸入型別必須能夠「統一」，這意味著有某種方法實例化所涉及的任何型別參數，使得輸入型別相同。以下是一些範例：

```rust
trait Foo {}

// No overlap: String and Vec<u8> cannot unify.
impl Foo for String {}
impl Foo for Vec<u8> {}

// No overlap: Vec<u16> and Vec<u8> cannot unify because u16 and u8 cannot unify.
impl Foo for Vec<u16> {}
impl Foo for Vec<u8> {}

// Overlap: T can be instantiated to String.
impl<T> Foo for T {}
impl Foo for String {}

// Overlap: Vec<T> and Vec<u8> can unify because T can be instantiated to u8.
impl<T> Foo for Vec<T> {}
impl Foo for Vec<u8>

// No overlap: String and Vec<T> cannot unify, no matter what T is.
impl Foo for String {}
impl<T> Foo for Vec<T> {}

// Overlap: for any T that is Clone, both impls apply.
impl<T> Foo for Vec<T> where T: Clone {}
impl<T> Foo for Vec<T> {}

// No overlap: implicitly, T: Sized, and since !Foo: Sized, you cannot instantiate T with it.
impl<T> Foo for Box<T> {}
impl Foo for Box<Foo> {}

trait Trait1 {}
trait Trait2 {}

// Overlap: nothing prevents a T such that T: Trait1 + Trait2.
impl<T: Trait1> Foo for T {}
impl<T: Trait2> Foo for T {}

trait Trait3 {}
trait Trait4: Trait3 {}

// Overlap: any T: Trait4 is covered by both impls.
impl<T: Trait3> Foo for T {}
impl<T: Trait4> Foo for T {}

trait Bar<T> {}

// No overlap: *all* input types must unify for overlap to happen.
impl Bar<u8> for u8 {}
impl Bar<u16> for u8 {}

// No overlap: *all* input types must unify for overlap to happen.
impl<T> Bar<u8> for T {}
impl<T> Bar<u16> for T {}

// No overlap: no way to instantiate T such that T == u8 and T == u16.
impl<T> Bar<T> for T {}
impl Bar<u16> for u8 {}

// Overlap: instantiate U as T.
impl<T> Bar<T> for T {}
impl<T, U> Bar<T> for U {}

// No overlap: no way to instantiate T such that T == &'a T.
impl<T> Bar<T> for T {}
impl<'a, T> Bar<&'a T> for T {}

// Overlap: instantiate T = &'a U.
impl<T> Bar<T> for T {}
impl<'a, T, U> Bar<T> for &'a U where U: Bar<T> {}
```

#### 允許重疊

特化的目標是允許重疊的 impl，但不能簡單地允許*所有*重疊。必須有辦法決定對於給定的輸入型別集合，使用兩個重疊 impl 中的哪一個。決定規則越簡單和直觀，撰寫和推理程式碼就越容易——而且由於分派已經相當複雜，簡單性在這裡是高優先級的。另一方面，設計應該盡可能支援更多的動機使用案例。

我們用於特化的基本直覺是一個 impl 比它所重疊的另一個「更具體」的概念。在將此直覺轉化為規則之前，讓我們回顧先前的重疊範例，並決定其中哪個（如果有的話）impl 在直覺上更具體。**請注意，由於我們省略了 impl 的主體，你不會看到在實務中對較不特化的 impl 所需的 `default` 關鍵字。**

```rust
trait Foo {}

// Overlap: T can be instantiated to String.
impl<T> Foo for T {}
impl Foo for String {}          // String is more specific than T

// Overlap: Vec<T> and Vec<u8> can unify because T can be instantiated to u8.
impl<T> Foo for Vec<T> {}
impl Foo for Vec<u8>            // Vec<u8> is more specific than Vec<T>

// Overlap: for any T that is Clone, both impls apply.
impl<T> Foo for Vec<T>          // "Vec<T> where T: Clone" is more specific than "Vec<T> for any T"
    where T: Clone {}
impl<T> Foo for Vec<T> {}

trait Trait1 {}
trait Trait2 {}

// Overlap: nothing prevents a T such that T: Trait1 + Trait2
impl<T: Trait1> Foo for T {}    // Neither is more specific;
impl<T: Trait2> Foo for T {}    // there's no relationship between the traits here

trait Trait3 {}
trait Trait4: Trait3 {}

// Overlap: any T: Trait4 is covered by both impls.
impl<T: Trait3> Foo for T {}
impl<T: Trait4> Foo for T {}    // T: Trait4 is more specific than T: Trait3

trait Bar<T> {}

// Overlap: instantiate U as T.
impl<T> Bar<T> for T {}         // More specific since both input types are identical
impl<T, U> Bar<T> for U {}

// Overlap: instantiate T = &'a U.
impl<T> Bar<T> for T {}         // Neither is more specific
impl<'a, T, U> Bar<T> for &'a U
    where U: Bar<T> {}
```

這裡的模式是什麼？

- 具體型別比型別變數更具體，例如：
  - `String` 比 `T` 更具體
  - `Vec<u8>` 比 `Vec<T>` 更具體
- 更多約束導致更具體的 impl，例如：
  - `T: Clone` 比 `T` 更具體
  - `Bar<T> for T` 比 `Bar<T> for U` 更具體
- 不相關的約束沒有貢獻，例如：
  - `T: Trait1` 和 `T: Trait2` 都不比對方更具體。

對於許多目的，上述簡單模式足以處理特化。但為了提供規範，我們需要一種更通用、更正式的方式來決定優先順序；我們接下來將給出一個。

#### 定義優先規則

一個 impl 區塊 `I` 基本上包含兩部分與特化相關的資訊：

- 一組型別變數，如 `impl<T, U> Bar<T> for U` 中的 `T, U`。
  - 我們稱之為 `I.vars`。
- 一組 where 子句，如 `impl<T: Clone> Foo for Vec<T>` 中的 `T: Clone`。
  - 我們稱之為 `I.wc`。

我們將在 impl 區塊之間定義一個*特化關係* `<=`，使得 `I <= J` 意味著 impl 區塊 `I` 「至少與」impl 區塊 `J` 一樣具體。（如果你想從「大小」的角度來理解，你可以想像 `I` 適用的型別集合不比 `J` 適用的大。）

如果 `I <= J` 且 `!(J <= I)`，我們說 `I < J`。在這種情況下，`I` 比 `J` *更特化*。

為了確保特化是一致的，我們將確保對於任何兩個重疊的 impl `I` 和 `J`，有 `I < J` 或 `J < I`。也就是說，其中一個必須真正比另一個更具體。特化選擇此順序中「最小的」impl——而新的重疊規則確保在適用於給定輸入型別集合的那些 impl 中有唯一的最小 impl。

更廣泛地說，雖然 `<=` 不是給定特徵的*所有* impl 上的全序，但它將是所有相互重疊的任何 impl 集合上的全序，這是我們確定使用哪個 impl 所需的全部。

這種方法的一個好處是，如果存在重疊但沒有交集 impl，編譯器可以告訴程式設計師*需要撰寫哪個 impl* 來消除重疊部分的歧義。

我們將從抽象／高階的表述開始，然後透過引入一系列構建區塊逐步建構一個用於決定特化的演算法。

##### 抽象表述

回顧一下，特徵的[輸入型別](https://github.com/aturon/rfcs/blob/associated-items/active/0000-associated-items.md)是 `Self` 型別和所有特徵型別參數。所以以下 impl 有輸入型別 `bool`、`u8` 和 `String`：

```rust
trait Baz<X, Y> { .. }
// impl I
impl Baz<bool, u8> for String { .. }
```

如果你把這些輸入型別看作一個元組 `(bool, u8, String)`，你可以把每個特徵 impl `I` 看作確定一個遵守 `I` 的 where 子句的輸入型別元組的集合 `apply(I)`。上面的 impl 只是單元素集合 `apply(I) = { (bool, u8, String) }`。這是一個更有趣的案例：

```rust
// impl J
impl<T, U> Baz<T, u8> for U where T: Clone { .. }
```

它給出集合 `apply(J) = { (T, u8, U) | T: Clone }`。

兩個 impl `I` 和 `J` 重疊，如果 `apply(I)` 和 `apply(J)` 有交集。

**我們現在可以抽象地定義特化順序**：`I <= J` 如果 `apply(I)` 是 `apply(J)` 的子集。

這對上面的兩個集合是成立的：

```
apply(I) = { (bool, u8, String) }
  is a strict subset of
apply(J) = { (T, u8, U) | T: Clone }
```

以下是更多範例。

**透過 where 子句**：

```rust
// impl I
// apply(I) = { T | T a type }
impl<T> Foo for T {}

// impl J
// apply(J) = { T | T: Clone }
impl<T> Foo for T where T: Clone {}

// J < I
```

**透過型別結構**：

```rust
// impl I
// apply(I) = { (T, U) | T, U types }
impl<T, U> Bar<T> for U {}

// impl J
// apply(J) = { (T, T) | T a type }
impl<T> Bar<T> for T {}

// J < I
```

相同的推理可以應用於我們之前看到的所有範例，鼓勵讀者自行嘗試。我們將在此檢視一個更微妙的案例：

```rust
// impl I
// apply(I) = { (T, T) | T any type }
impl<T> Bar<T> for T {}

// impl J
// apply(J) = { (T, &'a U) | U: Bar<T>, 'a any lifetime }
impl<'a, T, U> Bar<T> for &'a U where U: Bar<T> {}
```

結論是 `apply(I)` 和 `apply(J)` 有交集，但兩者都不包含另一個。因此，根據本 RFC 的設計，這兩個 impl 不被允許共存。（我們將在 RFC 末尾重新審視此限制。）

##### 演算法表述

本節其餘部分的目標是將上述抽象的 `<=` 定義轉化為更接近演算法的東西，與 Rust 編譯器中的現有機制相連結。我們將從以有效「內聯」`apply` 的方式重新表述 `<=` 開始：

`I <= J` 如果：

- 對於實例化 `I.vars` 的任何方式，存在某種實例化 `J.vars` 的方式使得 `Self` 型別和特徵型別參數匹配。

- 對於此 `I.vars` 的實例化，如果你假設 `I.wc` 成立，你可以證明 `J.wc`。

事實證明，編譯器已經很擅長回答這些問題，透過「統一」和「Skolem 化」，我們接下來會看到。

###### 統一：解型別方程式

統一是 Rust 編譯器中型別推斷和許多其他機制的主力。你可以把它想成一種解包含變數的型別方程式的方法。例如，考慮以下情況：

```rust
fn use_vec<T>(v: Vec<T>) { .. }

fn caller() {
    let v = vec![0u8, 1u8];
    use_vec(v);
}
```

編譯器最終需要推斷在 `caller` 中的呼叫中 `use_vec` 的 `T` 應該使用什麼型別，已知實際引數的型別是 `Vec<u8>`。你可以將其框架為統一問題：解方程式 `Vec<T> = Vec<u8>`。很簡單：`T = u8`！

有些方程式無法求解。例如，如果我們改為寫：

```rust
fn caller() {
    let s = "hello";
    use_vec(s);
}
```

我們最終會等式化 `Vec<T> = &str`。沒有 `T` 的選擇能使該方程式成立。型別錯誤！

統一通常涉及同時解一系列型別之間的方程式，但它不像高中代數；所涉及的方程式都有 `type1 = type2` 的有限形式。

統一與本 RFC 直接相關的一個方面是確定兩個 impl 何時「重疊」：粗略地說，如果每對輸入型別可以同時被統一，它們就重疊。例如：

```rust
// No overlap: String and bool do not unify
impl Foo for String { .. }
impl Foo for bool { .. }

// Overlap: String and T unify
impl Foo for String { .. }
impl<T> Foo for T { .. }

// Overlap: T = U, T = V is trivially solvable
impl<T> Bar<T> for T { .. }
impl<U, V> Bar<U> for V { .. }

// No overlap: T = u8, T = bool not solvable
impl<T> Bar<T> for T { .. }
impl Bar<u8> for bool { .. }
```

注意*具體型別*和*型別變數*在統一中的工作方式不同。當 `T`、`U` 和 `V` 是變數時，說 `T = U`、`T = V` 是可解的是沒問題的：我們可以透過將所有三個變數實例化為相同型別來使 impl 重疊。但要求例如 `String = bool` 會失敗，因為這些是具體型別，不是變數。（在代數中也是如此；考慮 `2 = 3` 無法求解，但 `x = y` 和 `y = z` 可以。）這個區別可能看起來很明顯，但我們接下來將看到如何以一種微妙的方式利用它。

###### Skolem 化：提出全稱／存在問題

我們已經將 `<=` 重新表述為一個「對所有，存在」問題：

- 對於實例化 `I.vars` 的任何方式，存在某種實例化 `J.vars` 的方式使得 `Self` 型別和特徵型別參數匹配。

例如：

```rust
// impl I
impl<T> Bar<T> for T {}

// impl J
impl<U,V> Bar<U> for V {}
```

對於 `T` 的任何選擇，都可以選擇一個 `U` 和 `V` 使兩個 impl 匹配——只需選擇 `U = T` 和 `V = T`。但反過來是不可能的：如果 `U` 和 `V` 不同（比如 `String` 和 `bool`），那麼沒有 `T` 的選擇能使兩個 impl 匹配。

這感覺類似於統一問題，事實證明我們可以使用一個聽起來很嚇人的技巧——稱為「Skolem 化」——用統一來解決它。

基本上，「Skolem 化」一個型別變數就是把它*當作具體型別*對待。所以如果 `U` 和 `V` 被 Skolem 化，那麼 `U = V` 是不可解的，就像 `String = bool` 不可解一樣。這非常適合捕捉我們想要形式化的「對 I.vars 的任何實例化」部分。

有了這個工具，我們可以用以下方式進一步重新表述 `<=` 的「對所有，存在」部分：

- 在 Skolem 化 `I.vars` 之後，可以統一 `I` 和 `J`。

注意，透過 Skolem 化的成功統一給出的答案與不 Skolem 化統一的答案相同。

###### 演算法版本

對上述兩個 impl 執行統一的一個結果是，我們可以用一組型別變數來理解兩個 impl 標頭。例如：

```rust
// Before unification:
impl<T> Bar<T> for T where T: Clone { .. }
impl<U, V> Bar<U> for Vec<V> where V: Debug { .. }

// After unification:
// T = Vec<W>
// U = Vec<W>
// V = W
impl<W> Bar<Vec<W>> for Vec<W> where Vec<W>: Clone { .. }
impl<W> Bar<Vec<W>> for Vec<W> where W: Debug { .. }
```

透過用一組型別參數來表達一切，就可以做比較 `where` 子句這樣的事情，這是我們最終重新表述 `<=` 所需的最後一塊拼圖，我們可以直接實作它。

把它們放在一起，我們說 `I <= J` 如果：

- 在 Skolem 化 `I.vars` 之後，可以統一 `I` 和 `J`。
- 在結果統一下，`I.wc` 蘊含 `J.wc`

讓我們再看幾個範例來看看這是如何運作的：

```rust
trait Trait1 {}
trait Trait2 {}

// Overlap: nothing prevents a T such that T: Trait1 + Trait2
impl<T: Trait1> Foo for T {}    // Neither is more specific;
impl<T: Trait2> Foo for T {}    // there's no relationship between the traits here
```

在以任一方向比較這兩個 impl 時，我們通過了統一，必須嘗試證明一個 where 子句蘊含另一個。但 `T: Trait1` 不蘊含 `T: Trait2`，反之亦然，所以兩個 impl 都不比另一個更具體。由於 impl 確實重疊，會報告歧義錯誤。

另一方面：

```rust
trait Trait3 {}
trait Trait4: Trait3 {}

// Overlap: any T: Trait4 is covered by both impls.
impl<T: Trait3> Foo for T {}
impl<T: Trait4> Foo for T {}    // T: Trait4 is more specific than T: Trait3
```

這裡，由於 `T: Trait4` 蘊含 `T: Trait3` 但反之不成立，我們得到

```rust
impl<T: Trait4> Foo for T    <    impl<T: Trait3> Foo for T
```

###### 關鍵屬性

記住，對於每對 impl `I`、`J`，編譯器將檢查以下恰好一個成立：

- `I` 和 `J` 不重疊（統一檢查），否則
- `I < J`，否則
- `J < I`

也回顧一下，如果存在重疊但沒有交集 impl，編譯器可以告訴程式設計師*需要撰寫哪個 impl* 來消除重疊部分的歧義。

由於 `I <= J` 最終歸結為子集關係，我們免費得到很多好的屬性（例如，遞移性：如果 `I <= J <= K` 則 `I <= K`）。結合上面的編譯器檢查，我們知道在單態化時，過濾到適用於某些具體輸入型別的 impl 後，在特化順序中總是有一個唯一的、最小的 impl。（特別是，如果多個 impl 適用於具體輸入型別，這些 impl 必須重疊。）

有各種實作策略可以避免在單態化期間重新計算順序，但我們不會在本 RFC 中深入這些細節。

#### 對一致性的影響

一致性規則確保在單態化程式碼時，關於使用哪個 impl 永遠不會有歧義。今天，這些規則由前面描述的簡單重疊檢查和「孤兒」檢查組成，後者限制了允許 impl 出現的 crate（「孤兒」指的是在既不定義特徵也不定義其適用型別的 crate 中的 impl）。孤兒檢查特別需要，以確保在連結 crate 時不會意外產生重疊。

本 RFC 中的設計大幅修改了重疊檢查，如上所述，但不提議對孤兒規則做任何更改（在[一篇部落格文章](http://smallcultfollowing.com/babysteps/blog/2015/01/14/little-orphan-impls/)中有描述）。基本上，對重疊檢查的更改似乎不會改變孤兒 impl 可能造成問題的情況。稍加思考就能明白為什麼：如果兩個兄弟 crate 彼此不知道對方的存在，就沒有辦法讓它們各自提供一個與對方重疊的 impl，同時確保其中一個 impl 在重疊區域中比另一個更具體。

#### 與生命週期的互動

特徵系統設計中的一個硬約束是*分派不能依賴生命週期資訊*。特別是，我們既不能也不應該允許基於生命週期的特化：

- 我們不能，因為當編譯器去實際生成程式碼（「trans」）時，生命週期資訊已被擦除——所以我們不知道哪些特化可以健全地適用。

- 我們不應該，因為生命週期推斷很微妙，經常會導致反直覺的結果。例如，你可能很容易得不到 `'static`，即使它適用，因為推斷選擇的是匹配其他約束的最小生命週期。

更具體地說，以下是一些不應該被允許的場景：

```rust
// Not allowed: trans doesn't know if T: 'static:
trait Bad1 {}
impl<T> Bad1 for T {}
impl<T: 'static> Bad1 for T {}

// Not allowed: trans doesn't know if two refs have equal lifetimes:
trait Bad2<U> {}
impl<T, U> Bad2<U> for T {}
impl<'a, T, U> Bad2<&'b U> for &'a T {}
```

但僅僅*命名*一個必須存在的生命週期，而不*約束*它，是可以的：

```rust
// Allowed: specializes based on being *any* reference, regardless of lifetime
trait Good {}
impl<T> Good for T {}
impl<'a, T> Good for &'a T {}
```

此外，只要生命週期約束不是特化的一部分，它們出現是可以的：

```rust
// Allowed: *all* impls impose the 'static requirement; the dispatch is happening
// purely based on `Clone`
trait MustBeStatic {}
impl<T: 'static> MustBeStatic for T {}
impl<T: 'static + Clone> MustBeStatic for T {}
```

##### 深入兔子洞

不幸的是，我們不能輕易地排除不可取的依賴生命週期的特化，因為它們可以「隱藏」在看起來無害的特徵約束後面，甚至跨越 crate：

```rust
////////////////////////////////////////////////////////////////////////////////
// Crate marker
////////////////////////////////////////////////////////////////////////////////

trait Marker {}
impl Marker for u32 {}

////////////////////////////////////////////////////////////////////////////////
// Crate foo
////////////////////////////////////////////////////////////////////////////////

extern crate marker;

trait Foo {
    fn foo(&self);
}

impl<T> Foo for T {
    default fn foo(&self) {
        println!("Default impl");
    }
}

impl<T: marker::Marker> Foo for T {
    fn foo(&self) {
        println!("Marker impl");
    }
}

////////////////////////////////////////////////////////////////////////////////
// Crate bar
////////////////////////////////////////////////////////////////////////////////

extern crate marker;

pub struct Bar<T>(T);
impl<T: 'static> marker::Marker for Bar<T> {}

////////////////////////////////////////////////////////////////////////////////
// Crate client
////////////////////////////////////////////////////////////////////////////////

extern crate foo;
extern crate bar;

fn main() {
    // prints: Marker impl
    0u32.foo();

    // prints: ???
    // the relevant specialization depends on the 'static lifetime
    bar::Bar("Activate the marker!").foo();
}
```

這裡的問題是，所有 crate 單獨看起來都完全無害。`marker`、`bar` 和 `client` 中的程式碼在今天是被接受的。只有當這些 crate 被組合在一起時才會出現問題——你最終得到一個基於 `'static` 生命週期的特化。而 `client` crate 甚至可能不知道 `marker` crate 的存在。

如果我們把這種情況作為硬錯誤，我們很容易陷入一個場景，即將原本不相關的 crate 組合在一起是*不可能的*。

##### 提案：先斬後奏，而非先問再做

那我們該怎麼做？似乎基本上有兩條路：

1. 在你可以撰寫的 impl 上盡量寬容，然後在分派中簡單地忽略生命週期資訊。當這種情況發生時我們可以產生警告，儘管在上面這樣的案例中，它可能在討論客戶端甚至不知道的特徵。這裡的假設是這些「遺漏的特化」將極其罕見，所以最好不要對所有人施加負擔來排除它們。

2. 以某種方式嘗試阻止你撰寫看起來基於生命週期分派的 impl。最可能的方式是以某種方式將特徵標記為「依賴生命週期的」。如果一個特徵依賴生命週期，它可以有對生命週期敏感的 impl（如僅適用於 `'static` 資料的 impl），但它不能在撰寫另一個特徵的特化 impl 時使用。

方法 (2) 的缺點是它是所有特徵作者必須考慮的額外旋鈕。該方法在替代方案部分中有更詳細的描述。

本 RFC 提議的是遵循方法 (1)，至少在最初的實驗階段。這是獲得特化經驗並了解依賴生命週期的特化在實務中意外出現程度的最簡單方式。如果它們確實很少見，那麼透過 lint 來捕捉它們似乎比強迫整個特徵世界被明確地一分為二要好得多。

首先，此 lint 應該預設為錯誤；我們希望在任何穩定化之前獲得有關此情況發生頻率的回饋。

###### 這對程式設計師意味著什麼

最終，「在特化中忽略生命週期」方法的目標是減少要處理的旋鈕數量。程式設計師可以自由地使用生命週期約束和特化。

當然，問題在於當兩者一起使用時，你可能會得到令人驚訝的分派結果：

```rust
trait Foo {
    fn foo(&self);
}

impl<T> Foo for T {
    default fn foo(&self) {
        println!("Default impl");
    }
}

impl Foo for &'static str {
    fn foo(&self) {
        println!("Static string slice: {}", self);
    }
}

fn main() {
    // prints "Default impl", but generates a lint saying that
    // a specialization was missed due to lifetime dependence.
    "Hello, world!".foo();
}
```

特化拒絕考慮第二個 impl，因為它施加了更一般的 impl 中不存在的生命週期約束。在我們需要生成程式碼時，我們不知道這些約束是否成立，而且由於區域推斷的方式，我們不想依賴它們。但我們透過 lint 提醒程式設計師這正在發生。

附註：對於這種簡單的 crate 內案例，我們可以考慮更積極地處理 impl 本身，捕捉到 `&'static str` 的 impl 永遠不會被使用，並拒絕編譯它。

在我們之前看到的更複雜的多 crate 範例中，這一行

```rust
bar::Bar("Activate the marker!").foo();
```

同樣會印出 `Default impl` 並產生警告。在這種情況下，警告可能很難讓 `client` crate 的作者理解，因為與特化相關的特徵——`marker::Marker`——屬於一個甚至沒有被 `client` 匯入的 crate。儘管如此，這種方法似乎比替代方案（在替代方案中討論）更友好。

##### 在分派中忽略生命週期的演算法

雖然方法 (1) 可能看起來簡單，但在處理以下情況時有一些微妙之處：

```rust
trait Foo { ... }
impl<T: 'static> Foo for T { ... }
impl<T: 'static + Clone> Foo for T { ... }
```

在這種「在特化中忽略生命週期」的方法中，我們仍然希望上述特化能夠工作，因為特化族群中的*所有* impl 都施加了相同的生命週期約束。這裡的分派純粹取決於 `T: Clone` 與否。這與以下情況形成對比：

```rust
trait Foo { ... }
impl<T> Foo for T { ... }
impl<T: 'static + Clone> Foo for T { ... }
```

其中 impl 之間的差異包括一個非平凡的生命週期約束（`T` 上的 `'static` 約束）。第二個 impl 實際上應該是死程式碼：我們永遠不應該優先選擇它而非第一個 impl 來分派，因為這取決於在 trans 中不可用的生命週期資訊（而且由於區域推斷的工作方式，我們通常不想依賴它）。我們反而會對它發出 lint（可能預設為錯誤）。

那麼，我們如何區分這兩種場景？

- 首先，我們正常評估 impl，篩選出適用 impl 的列表。

- 然後，我們嘗試確定特化。對於任何一對適用的 impl `Parent` 和 `Child`（其中 `Child` 特化 `Parent`），我們做以下事情：

  - 將 `Parent` 的所有 where 子句作為假設引入

  - 嘗試使用這些假設證明 `Child` 確實適用。**關鍵是**，我們在特殊模式下做此測試：生命週期約束只在 (1) 遵循一般良構性或 (2) 直接從 `Parent` 假設的情況下才被認為成立。也就是說，`Child` 中 `T: 'static` 的約束必須遵循某些基本型別假設（如型別 `&'static T`）或 `Parent` 中的類似子句。

  - 如果無法在這些更嚴格的條件下證明 `Child` impl 成立，那麼我們就發現了一個依賴生命週期的特化，並可以觸發 lint。

  - 否則，特化是有效的。

讓我們對上面的兩個範例執行此操作。

**範例 1**

```rust
trait Foo { ... }
impl<T: 'static> Foo for T { ... }
impl<T: 'static + Clone> Foo for T { ... }
```

這裡，如果我們認為兩個 impl 都適用，我們首先假設 `T: 'static` 成立，然後評估 `T: 'static` 和 `T: Clone` 是否成立。第一個評估從我們的假設中平凡地成功。第二個取決於 `T`，正如你所預期的。

**範例 2**

```rust
trait Foo { ... }
impl<T> Foo for T { ... }
impl<T: 'static + Clone> Foo for T { ... }
```

這裡，如果我們認為兩個 impl 都適用，我們從沒有假設開始，然後評估 `T: 'static` 和 `T: Clone`。我們將無法證明前者，因為它是一個依賴生命週期的述詞，而且我們沒有任何立即產生它的假設。

這應該可以擴展到不太明顯的案例，例如使用 `T: Any` 而不是 `T: 'static`——因為在嘗試證明 `T: Any` 時，我們會發現需要證明 `T: 'static`，然後我們最終會使用與上面相同的邏輯。它也適用於以下這樣的案例：

```rust
trait SometimesDep {}

impl SometimesDep for i32 {}
impl<T: 'static> SometimesDep for T {}

trait Spec {}
impl<T> Spec for T {}
impl<T: SometimesDep> Spec for T {}
```

對 `i32` 使用 `Spec` 不會觸發 lint，因為特化在沒有任何生命週期約束的情況下就是合理的。

### Default impl

特化的一個有趣結果是 impl 不需要（而且事實上有時*不能*）提供特徵指定的所有項目。當然，對於特徵中有預設值的項目，情況已經是這樣了——但正如我們將看到的，該機制可以被視為使用特化的一種方式。

讓我們從一個簡單的範例開始：

```rust
trait MyTrait {
    fn foo(&self);
    fn bar(&self);
}

impl<T: Clone> MyTrait for T {
    default fn foo(&self) { ... }
    default fn bar(&self) { ... }
}

impl MyTrait for String {
    fn bar(&self) { ... }
}
```

這裡，我們承認全面實作已經為兩個方法提供了定義，所以 `String` 的 impl 可以選擇只重用 `foo` 的早期定義。這是選擇 `default` 關鍵字的原因之一。從這個角度看，在特化 impl 中定義的項目是對重疊全面實作中項目的可選覆寫。

而且，事實上，如果我們以不同方式撰寫全面實作，我們可以*強制* `String` 的 impl 省略 `foo`：

```rust
impl<T: Clone> MyTrait for T {
    // now `foo` is "final"
    fn foo(&self) { ... }

    default fn bar(&self) { ... }
}
```

能夠省略被全面實作覆蓋的項目意味著特化接近於提供特徵中預設項目的更細粒度版本——其中預設值可以隨著對特徵輸入型別了解的增加而變得越來越精煉（如動機部分所述）。但要完全實現這個目標，我們需要另一個要素：*全面*實作本身能夠省略某些項目。我們透過在 `impl` 層級使用 `default` 關鍵字來實現這一點：

```rust
trait Add<Rhs=Self> {
    type Output;
    fn add(self, rhs: Rhs) -> Self::Output;
    fn add_assign(&mut self, rhs: Rhs);
}

default impl<T: Clone, Rhs> Add<Rhs> for T {
    fn add_assign(&mut self, rhs: Rhs) {
        let tmp = self.clone() + rhs;
        *self = tmp;
    }
}
```

後續 `Self: Clone` 的重疊 `Add` impl 可以選擇省略 `add_assign`，從上面的部分 impl「繼承」它。

這裡的關鍵點是，正如關鍵字所暗示的，`partial` impl 可能是不完整的：從上面的程式碼中，你*不能*假設對於任何 `T: Clone` 都有 `T: Add<T>`，因為沒有提供這樣的完整 impl。

特徵中的預設項目只是 default 全面實作的語法糖：

```rust
trait Iterator {
    type Item;
    fn next(&mut self) -> Option<Self::Item>;

    fn size_hint(&self) -> (usize, Option<usize>) {
        (0, None)
    }
    // ...
}

// desugars to:

trait Iterator {
    type Item;
    fn next(&mut self) -> Option<Self::Item>;
    fn size_hint(&self) -> (usize, Option<usize>);
    // ...
}

default impl<T> Iterator for T {
    fn size_hint(&self) -> (usize, Option<usize>) {
        (0, None)
    }
    // ...
}
```

Default impl 有些類似於物件導向語言中的抽象基底類別；它們提供完整具體實作所需材料的一部分（但不是全部），因此支援程式碼重用但不能被具體使用。

注意 `default impl` 和特徵中預設項目的語意是兩者都隱式標記為 `default`——也就是說，兩者都被視為可特化的。這個選擇給出了一個一致的心智模型：當你選擇*不*採用預設值，而是提供自己的定義時，你實際上是在覆寫／特化該程式碼。（換句話說，你可以把 default impl 想成抽象基底類別。）

設計中有幾個重要的細節需要確定。本 RFC 提議從保守的方法開始，對 default impl 應用與完整 impl 相同的一般重疊規則。這確保了在提供後續完整 impl 時總是有明確的定義可用。不過，可以放寬此約束，允許 default impl 之間的*任意*重疊，然後要求每當完整 impl 與它們重疊時，*對於每個項目*，要麼有一個唯一的「最具體」default impl 適用，要麼完整 impl 為該項目提供自己的定義。這種放寬的方法更靈活，可能更容易使用，並且可以支援更多的程式碼重用——但它也更複雜，而且可以向後相容地新增到所提議的保守方法之上。

### 限制

特化的一個常見動機是更廣泛的「表達力」，特別是提供比今天更多的特徵實作集合。

例如，標準庫目前包含一個用於「as 風格」轉換的 `AsRef` 特徵：

```rust
pub trait AsRef<T> where T: ?Sized {
    fn as_ref(&self) -> &T;
}
```

目前，還有一個全面實作如下：

```rust
impl<'a, T: ?Sized, U: ?Sized> AsRef<U> for &'a T where T: AsRef<U> {
    fn as_ref(&self) -> &U {
        <T as AsRef<U>>::as_ref(*self)
    }
}
```

它允許這些轉換「提升」到引用之上，這對於使許多標準庫 API 符合人體工程學又很重要。

另一方面，我們也想提供以下非常簡單的全面實作：

```rust
impl<'a, T: ?Sized> AsRef<T> for T {
    fn as_ref(&self) -> &T {
        self
    }
}
```

然而，當前的一致性規則阻止同時擁有這兩個 impl，因為它們原則上可以重疊：

```rust
AsRef<&'a T> for &'a T where T: AsRef<&'a T>
```

另一個範例來自 `Option` 型別，它目前提供了兩個方法用於在 `None` 情況下提供預設值的展開：

```rust
impl<T> Option<T> {
    fn unwrap_or(self, def: T) -> T { ... }
    fn unwrap_or_else<F>(self, f: F) -> T where F: FnOnce() -> T { .. }
}
```

`unwrap_or` 方法更符合人體工程學，但在預設值計算成本高昂的情況下 `unwrap_or_else` 更有效率。最初的[集合改革 RFC](https://github.com/rust-lang/rfcs/pull/235) 提出了一個 `ByNeed` 特徵，在無裝箱閉包（unboxed closures）推出後變得不可行：

```rust
trait ByNeed<T> {
    fn compute(self) -> T;
}

impl<T> ByNeed<T> for T {
    fn compute(self) -> T {
        self
    }
}

impl<F, T> ByNeed<T> for F where F: FnOnce() -> T {
    fn compute(self) -> T {
        self()
    }
}

impl<T> Option<T> {
    fn unwrap_or<U>(self, def: U) where U: ByNeed<T> { ... }
    ...
}
```

這個特徵代表任何可以按需產生 `T` 的值。但上述 impl 在今天的 Rust 中編譯失敗，因為它們重疊：考慮 `ByNeed<F> for F` 其中 `F: FnOnce() -> F`。

還有一些特徵層次結構中子特徵完全涵蓋了父特徵的功能。例如，考慮 `PartialOrd` 和 `Ord`：

```rust
trait PartialOrd<Rhs: ?Sized = Self>: PartialEq<Rhs> {
    fn partial_cmp(&self, other: &Rhs) -> Option<Ordering>;
}

trait Ord: Eq + PartialOrd<Self> {
    fn cmp(&self, other: &Self) -> Ordering;
}
```

在這種情況下，必須同時提供 `Ord` 和 `PartialOrd` 的 impl 有點煩人，因為後者可以從前者平凡地推導出來。所以你可能想要這樣的 impl：

```rust
impl<T> PartialOrd<T> for T where T: Ord {
    fn partial_cmp(&self, other: &T) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}
```

但這個全面實作會與許多其他用於「提升」`PartialOrd` 和 `Ord` impl 到各種型別建構子（如引用和元組）上的 impl 衝突，例如：

```rust
impl<'a, A: ?Sized> Ord for &'a A where A: Ord {
    fn cmp(&self, other: & &'a A) -> Ordering { Ord::cmp(*self, *other) }
}

impl<'a, 'b, A: ?Sized, B: ?Sized> PartialOrd<&'b B> for &'a A where A: PartialOrd<B> {
    fn partial_cmp(&self, other: &&'b B) -> Option<Ordering> {
        PartialOrd::partial_cmp(*self, *other)
    }
```

它們重疊的情況歸結為：

```rust
PartialOrd<&'a T> for &'a T where &'a T: Ord
PartialOrd<&'a T> for &'a T where T: PartialOrd
```

且兩個 where 子句之間沒有蘊含關係。

還有許多類似的範例。

不幸的是，這些範例*都不被*本 RFC 修訂後的重疊規則所允許，因為在這些案例中，沒有一個 impl 完全是另一個的「子集」；重疊總是部分的。

無法處理這些案例是很可惜的，但好處是特化規則非常直觀，只接受非常明確的案例。替代方案部分描述了一些不太直觀但確實能處理上述案例的不同規則。

如果我們允許上面描述的「放寬」部分 impl，至少可以使用該機制來避免在大多數情況下直接提供定義。（所以如果你有 `T: Ord`，你可以撰寫 `impl PartialOrd for T {}`。）

### 可能的擴展

值得簡要提及幾個可以在特化之上考慮新增的機制。

#### 固有 impl

長期以來的慣例是，固有 impl 可以被視為特殊的匿名特徵，它們：

- 自動在作用域中；
- 比普通特徵具有更高的分派優先級。

如果你把每個固有項目看作隱式定義和實作自己的特徵，這個概念最容易理解，這樣你就可以處理以下範例：

```rust
struct Foo<T> { .. }

impl<T> Foo<T> {
    fn foo(&self) { .. }
}

impl<T: Clone> Foo<T> {
    fn bar(&self) { .. }
}
```

在這個範例中，每個固有項目的可用性取決於不同的 `where` 子句。一個合理的「脫糖」將是：

```rust
#[inherent] // an imaginary attribute turning on the "special" treatment of inherent impls
trait Foo_foo<T> {
    fn foo(&self);
}

#[inherent]
trait Foo_bar<T> {
    fn bar(&self);
}

impl<T> Foo_foo<T> for Foo<T> {
    fn foo(&self) { .. }
}

impl<T: Clone> Foo_bar<T> for Foo<T> {
    fn bar(&self) { .. }
}
```

基於這個概念，自然期望特化也適用於固有 impl，例如：

```rust
impl<T, I> Vec<T> where I: IntoIterator<Item = T> {
    default fn extend(iter: I) { .. }
}

impl<T> Vec<T> {
    fn extend(slice: &[T]) { .. }
}
```

我們可以允許在固有 impl 層級進行這樣的特化。語意將根據上面的慣例脫糖來定義。

（注意：這個範例是有目的地選擇的：可以使用固有 impl 層級的特化來避免重構動機部分中描述的 `Extend` 特徵。）

附錄中有更多關於這個概念的細節。

#### Super

繼續特化和繼承之間的類比，可以想像一個類似 `super` 的機制來存取和重用較不特化的實作，用於定義更特化的實作。雖然作為本 RFC 的一部分對此機制沒有強烈需求，但值得確認特化方法至少與 `super` 相容。

幸運的是，確實如此。如果我們把 `super` 理解為「與此重疊的最具體 impl」，那麼這個問題總是有唯一答案的，因為所有重疊的 impl 在特化方面都是相互全序的。

#### 擴展 HRTB

在動機中，我們提到了利用特化需要重構 `Extend` 特徵。可以透過在固有 impl 上使用特化（並讓特徵 impl 委託給固有 impl）來解決這個需求，但這當然有點笨拙。

供參考，以下是重構：

```rust
// Current definition
pub trait Extend<A> {
    fn extend<T>(&mut self, iterable: T) where T: IntoIterator<Item=A>;
}

// Refactored definition
pub trait Extend<A, T: IntoIterator<Item=A>> {
    fn extend(&mut self, iterable: T);
}
```

這種重構的一個問題是你*失去*了表達型別 `T` 可被*任意迭代器*擴展的能力，因為 `Extend` 特徵的每次使用都必須精確地說明支援哪個迭代器。但這整個練習的重點是為任何迭代器提供一個全面的 `Extend` impl，然後稍後進行特化。

這指向一個長期存在的限制：特徵系統可以要求任意數量的特定 impl 存在，但不能要求全面實作存在——*除了*在生命週期的有限情況下，高階特徵約束允許你這樣做：

```rust
trait Trait { .. }
impl<'a> Trait for &'a MyType { .. }

fn use_all<T>(t: T) where for<'a> &'a T: Trait { .. }
```

我們可以擴展此機制以涵蓋型別參數，這樣你就可以寫：

```rust
fn needs_extend_all<T>(t: T) where for<I: IntoIterator<Item=u8>> T: Extend<u8, I> { .. }
```

這樣的機制超出了本 RFC 的範圍。

#### 精煉關聯型別上的約束

使用 `default` 的設計使得關聯型別的特化是全有或全無的，但偶爾有用的是能夠表示所有進一步的特化將至少保證關聯型別上的一些額外特徵約束。這對於「高效繼承」使用案例特別相關。如果需要，這樣的機制可能可以稍後新增。

## 缺點

許多較次要的權衡已在全文中詳細討論。我們將在此聚焦於大局。

與許多新語言功能一樣，本提案最明顯的缺點是增加了語言的複雜性——特別是考慮到特徵系統現有的複雜性。部分因為這個原因，RFC 在設計中盡可能偏向簡單。

設計中在一定程度上減輕其複雜性的一個方面是它完全是選擇加入的：你必須在 impl 中撰寫 `default` 才能使該項目的特化成為可能。這意味著我們對現有程式碼的所有推理方式仍然有效。當你確實選擇加入特化時，特化規則的「明顯性」應該意味著一眼就能看出兩個 impl 中哪個會被優先選擇。

另一方面，這個設計的簡單性有其自身的缺點：

- 你必須提取特徵參數來啟用特化，如上面的 `Extend` 範例。當然，這種提取可以隱藏在額外的特徵後面，使得最終使用者介面保持慣用風格。RFC 提到了幾種處理此限制的其他擴展方式——透過使用固有項目特化，或透過最終泛化 HRTB。

- 你不能使用特化來處理一些更「奇特」的重疊案例，如上面限制部分所述。這是一個刻意的權衡，偏好簡單規則而非最大表達力。

最後，如果我們把想要在 Rust 中至少作為程式設計模式支援某種形式的「高效繼承」視為既定事實，那麼能夠使用特化來實現這一點，同時獲得它的所有好處，是一個淨簡化器。當然，完整的故事取決於即將發佈的配套 RFC。

## 替代方案

### 特化的替代方案

特化的主要替代方案是基於負向約束的方法，如在[早期 RFC](https://github.com/rust-lang/rfcs/pull/586) 中概述的。負向約束使得能夠處理本提案無法處理的許多範例（限制部分中的那些）。但負向約束本質上也是*封閉的*：它們使得在定義特徵時預先執行一定量的特化成為可能，但不容易支援下游 crate 進一步特化特徵 impl。

### 替代特化設計

#### 「格」規則

本 RFC 提出的規則本質上是說重疊的 impl 必須形成*鏈*，其中每個都嚴格地比上一個更具體。

這種方法可以推廣到*格*，其中允許 impl 之間的部分重疊，只要有一個額外的 impl 精確覆蓋重疊區域（交集）。這樣的推廣可以支援限制部分中提到的所有範例。轉向格規則是向後相容的。

不幸的是，格規則（或者真的，超出所提議的鏈規則的任何推廣）與我們的生命週期策略遇到了一個棘手的問題。考慮以下：

```rust
trait Foo {}
impl<T, U> Foo for (T, U) where T: 'static {}
impl<T, U> Foo for (T, U) where U: 'static {}
impl<T, U> Foo for (T, U) where T: 'static, U: 'static {}
```

問題是，如果我們讓這種情況通過型別檢查，到實際在 trans 中生成程式碼時，*沒有可能的 impl 可選*。也就是說，我們沒有足夠的資訊來特化，但我們也不知道哪個（重疊的）未特化 impl 實際適用。我們可以透過讓「依賴生命週期的特化」lint 對此類交集 impl 發出硬錯誤來解決此問題，但這意味著某些組合將完全不被允許（而且如前所述，這些組合可能涉及程式設計師甚至不知道的特徵、型別和 impl）。

格規則所處理的限制對於特化的主要目標（如動機中所述）是相當次要的，而且由於格規則可以稍後新增，RFC 目前堅持使用簡單的鏈規則。

#### 明確排序

另一個可能更容易接受的替代方案是採用本 RFC 中提出的特化規則，但有其他方式在該規則無法解決時指定優先順序——也許透過明確的優先級編號。這類機制通常是非組合性的，但由於孤兒規則，它至少是 crate 本地的問題。與上面的替代規則一樣，如果需要可以向後相容地新增，因為它只啟用新案例。

#### 單一非預設勝出

@pnkfelix 建議了以下規則，允許重疊只要有唯一的非預設項目。

> 對於任何給定的基於型別的查找，要麼：
>
>  0. 沒有結果（錯誤）
>
>  1. 只有一個查找結果，在這種情況下我們完成了（無論它是否被標記為 default），
>
>  2. 有一組帶有 default 的非空結果，其中恰好一個結果是非 default 的——那麼那個非 default 的結果就是答案，
>     *或者*
>
>  3. 有一組帶有 default 的非空結果，其中 0 個或 >1 個結果是非 default 的（這是一個錯誤）。

此規則可以說比本 RFC 提出的規則更簡單，並且可以容納我們在全文中展示的範例。它也能支援本 RFC 無法處理的一些案例，因為 default／非 default 的區別可以用於在子集排序失敗時指定 impl 之間的排序。因此，它與本 RFC 的主要提案不是向前相容的。

缺點是：

- 由於實際分派發生在單態化時，錯誤產生得很晚，而且只在使用點而不是 impl 點。這使特徵更接近 C++ 模板的方向。

- 它不太可擴展／可組合：此替代設計迫使「特化層次結構」是扁平的，特別是排除了多層逐漸特化的全面實作。

### 生命週期的替代處理

本 RFC 提出了對生命週期的*放任自流*方法：我們讓你撰寫任何你喜歡的 impl，然後在某些被忽略的情況下警告你，因為特化純粹基於生命週期。

主要的替代方法是在兩種特徵之間做出更「有原則的」區分：可以用作特化約束的特徵，和其 impl 可以依賴生命週期的特徵。具體來說：

```rust
#[lifetime_dependent]
trait Foo {}

// Only allowed to use 'static here because of the lifetime_dependent attribute
impl Foo for &'static str {}

trait Bar { fn bar(&self); }
impl<T> Bar for T {
    // Have to use `default` here to allow specialization
    default fn bar(&self) {}
}

// CANNOT write the following impl, because `Foo` is lifetime_dependent
// and Bar is not.
//
// NOTE: this is what I mean by *using* a trait in specialization;
// we are trying to say a specialization applies when T: Foo holds
impl<T: Foo> Bar for T {
    fn bar(&self) { ... }
}

// CANNOT write the following impl, because `Bar` is not lifetime_dependent
impl Bar for &'static str {
    fn bar(&self) { ... }
}
```

這種方法有幾個缺點：

* 它迫使特徵作者為他們撰寫的每個特徵考慮一個相當微妙的旋鈕，在兩種形式的表達力之間做出選擇並據此劃分世界。特徵系統最不需要的就是另一個旋鈕。

* 更糟的是，在任一方向上改變旋鈕都是破壞性變更：

    * 如果特徵獲得了 `lifetime_dependent` 屬性，使用它來特化的不同特徵的任何 impl 都會變得非法。

    * 如果特徵失去了其 `lifetime_dependent` 屬性，該特徵的任何依賴生命週期的 impl 都會變得非法。

* 它阻礙了 `std` 中某些現有特徵的特化。

對於最後一點，考慮 `From`（它與 `Into` 綁定在一起）。在 `std` 中，我們有以下重要的「裝箱」impl：

```rust
impl<'a, E: Error + 'a> From<E> for Box<Error + 'a>
```

此 impl 將需要 `From`（因此也需要 `Into`）被標記為 `lifetime_dependent`。但這些特徵很可能被用來描述特化（例如，一個在 `T: Into<MyType>` 時適用的 impl）。

似乎也沒有辦法將此類 impl 視為與生命週期無關，因為有以下範例：

```rust
// If we consider this innocent...
trait Tie {}
impl<'a, T: 'a> Tie for (T, &'a u8)

// ... we get into trouble here
trait Foo {}
impl<'a, T> Foo for (T, &'a u8)
impl<'a, T> Foo for (T, &'a u8) where (T, &'a u8): Tie
```

總而言之，提議的*放任自流*方法在實務中似乎是更好的選擇，但只有使用該功能的經驗才能確定。

## 未解決的問題

RFC 討論和原型中的所有問題都已解決。

## 附錄

### 關於固有 impl 的更多細節

特化固有 impl 的一個棘手方面是，由於沒有明確的特徵定義，所以沒有每個固有項目定義必須匹配的通用簽名。以上面的 `Vec` 為例，注意 `extend` 的兩個簽名表面上看起來不同，雖然很明顯第一個 impl 是兩者中更通用的。

使用非常簡單的概念脫糖是可行的：每個項目脫糖為一個不同的特徵，例如每個引數和回傳型別都有型別參數。所有具體型別資訊然後從脫糖為 impl 區塊中浮現。因此，例如：

```
impl<T, I> Vec<T> where I: IntoIterator<Item = T> {
    default fn extend(iter: I) { .. }
}

impl<T> Vec<T> {
    fn extend(slice: &[T]) { .. }
}

// Desugars to:

trait Vec_extend<Arg, Result> {
    fn extend(Arg) -> Result;
}

impl<T, I> Vec_extend<I, ()> for Vec<T> where I: IntoIterator<Item = T> {
    default fn extend(iter: I) { .. }
}

impl<T> Vec_extend<&[T], ()> for Vec<T> {
    fn extend(slice: &[T]) { .. }
}
```

給定名稱的所有項目必須脫糖為相同的特徵，這意味著引數數量在給定 `Self` 型別的所有 impl 區塊中必須一致。此外，我們要求*所有 impl 區塊都重疊*（意味著有一個最通用的 impl）。沒有這些約束，我們將隱式允許基於參數數量和型別簽名的完整多載。至少目前，我們希望將多載限制為特徵系統的明確使用，如同今天一樣。

這個「脫糖」語意的好處是允許固有項目特化，並且也使固有 impl 真的只是隱式特徵成為*事實*——統一兩種形式的分派。注意這是一個破壞性變更，因為以下範例在今天（令人驚訝地！）是被允許的：

```rust
struct Foo<A, B>(A, B);

impl<A> Foo<A,A> {
    fn foo(&self, _: u32) {}
}

impl<A,B> Foo<A,B> {
    fn foo(&self, _: bool) {}
}

fn use_foo<A, B>(f: Foo<A,B>) {
    f.foo(true)
}
```

正如在[其他地方](https://internals.rust-lang.org/t/pre-rfc-adjust-default-object-bounds/2199/)提議的，這個「破壞性變更」可以透過一個即使在穩定化後也必須使用的功能標誌來提供（以選擇加入固有 impl 的特化）；完整的細節將取決於對 [RFC 1122](https://github.com/rust-lang/rfcs/pull/1122) 的待定修訂。
