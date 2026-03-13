> 本文為 [RFC 1598](https://rust-lang.github.io/rfcs/1598-generic_associated_types.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：generic_associated_types
- 開始日期：2016-04-29
- RFC PR：[rust-lang/rfcs#1598](https://github.com/rust-lang/rfcs/pull/1598)
- Rust Issue：[rust-lang/rust#44265](https://github.com/rust-lang/rust/issues/44265)

## 摘要
[summary]: #summary

允許型別建構子與特徵關聯。這是朝向一個更通用的功能——通常被稱為「高階類型」——邁出的漸進式一步，而高階類型經常被 Rust 使用者列為高度期望的功能。這個特定功能（關聯型別建構子）解決了高階類型最常見的使用場景之一，相較於其他形式的高階多型，它是對型別系統相對簡單的擴展，並且與未來可能引入的更複雜形式的高階多型是向前相容的。

## 動機
[motivation]: #motivation

請考慮以下特徵作為代表性的動機範例：

```rust
trait StreamingIterator {
    type Item<'a>;
    fn next<'a>(&'a mut self) -> Option<Self::Item<'a>>;
}
```

這個特徵非常有用——它允許一種迭代器，其產出的值的生命週期與傳入 `next` 的參考的生命週期綁定。一個特別明顯的使用場景是對向量的迭代器，每次迭代產出重疊的可變子切片。使用標準的 `Iterator` 介面，這樣的實作是無效的，因為每個切片都需要存在與迭代器一樣長的時間，而不是與 `next` 發起的借用一樣長的時間。

這個特徵在目前的 Rust 中無法表達，因為它依賴於一種高階多型。本 RFC 將擴展 Rust 以包含這種特定形式的高階多型，在此稱為關聯型別建構子。這個功能有許多應用，但主要的應用與 `StreamingIterator` 特徵相同：定義產出的型別具有與接收者型別的局部借用綁定的生命週期的特徵。

## 詳細設計
[design]: #detailed-design

### 背景：什麼是 kindedness？

「高階類型」是一個模糊的術語，將多個語言功能混為一談，這可能是不準確的。作為背景，本 RFC 包含了對 kind 和 kindedness 概念的簡要概述。Kind 通常被稱為「型別的型別」，這正是那種只有已經理解所解釋內容的人才能理解的無用描述。相反，讓我們嘗試透過與型別的類比來理解 kind。

在一個良好型別化的語言中，每個表達式都有一個型別。許多表達式具有有時被稱為「基礎型別」的型別，這些型別是語言的原始型別，不能用其他型別來描述。在 Rust 中，`bool`、`i64`、`usize` 和 `char` 都是基礎型別的突出範例。相比之下，還有一些型別是由其他型別組合而成的——函式就是一個好例子。考慮這個簡單的函式：

```rust
fn not(x: bool) -> bool {
   !x
}
```

`not` 的型別是 `bool -> bool`（抱歉使用了與 Rust 不同的語法）。請注意，這與 `not(true)` 的型別不同，後者是 `bool`。這個差異對於理解高階 kindedness 很重要。

在 kind 的分析中，所有這些型別——`bool`、`char`、`bool -> bool` 等等——都具有 kind `type`。每個型別都具有 kind `type`。然而，`type` 是一個基礎 kind，就像 `bool` 是一個基礎型別一樣，並且存在具有更複雜 kind 的項，例如 `type -> type`。這種 kind 的一個範例是 `Vec`，它接受一個型別作為參數並求值為一個型別。`Vec` 的 kind 與 `Vec<i32>` 的 kind（即 `type`）之間的差異，類似於 `not` 的型別與 `not(true)` 之間的差異。請注意，`Vec<T>` 的 kind 是 `type`，就像 `Vec<i32>` 一樣：即使 `T` 是一個型別參數，`Vec` 仍然被應用於一個型別，就像 `not(x)` 的型別仍然是 `bool`，即使 `x` 是一個變數。

Rust 一個相對不常見的特點是它有_兩個_基礎 kind，而許多處理高階 kindedness 的語言只有基礎 kind `type`。Rust 的另一個基礎 kind 是生命週期參數。如果你有一個像 `Foo<'a>` 這樣的型別，`Foo` 的 kind 是 `lifetime -> type`。

高階 kind 的項當然也可以接受多個引數。`Result` 的 kind 是 `type, type -> type`。對於 `vec::Iter<'a, T>`，`vec::Iter` 的 kind 是 `lifetime, type -> type`。

高階 kind 的項通常被稱為「型別運算子」；求值為型別的型別運算子被稱為「型別建構子」。還有其他求值為其他型別運算子的型別運算子，甚至還有高階型別運算子，它們以型別運算子作為引數（所以它們的 kind 類似 `(type -> type) -> type`）。本 RFC 不涉及這麼特殊的內容。

具體而言，本 RFC 的目標是允許型別建構子與特徵關聯，就像你目前可以將函式、型別和常數與特徵關聯一樣。其他涉及型別建構子的多型形式，例如為型別建構子而非型別實作特徵，不在本 RFC 的範圍內。

### 關聯型別建構子的功能

#### 宣告與指派關聯型別建構子

本 RFC 提議一種非常簡單的語法來定義關聯型別建構子，它看起來很像為型別建構子建立別名的語法。使用這種語法的目標是避免為尚不理解高階 kindedness 的使用者設置障礙。

```rust
trait StreamingIterator {
   type Item<'a>;
}
```

很明顯 `Item` 關聯項目是一個型別建構子，而非型別，因為它附帶了一個型別參數。

關聯型別建構子可以被約束，就像關聯型別一樣：

```rust
trait Iterable {
    type Item<'a>;
    type Iter<'a>: Iterator<Item = Self::Item<'a>>;

    fn iter<'a>(&'a self) -> Self::Iter<'a>;
}
```

這個約束應用於型別建構子的「輸出」，參數被視為高階參數。也就是說，上述約束大致等同於對特徵新增此約束：

```rust
for<'a> Self::Iter<'a>: Iterator<Item = Self::Item<'a>>
```

在 impl 中指派關聯型別建構子的語法與指派關聯型別非常相似：

```rust
impl<T> StreamingIterator for StreamIterMut<T> {
    type Item<'a> = &'a mut [T];
    ...
}
```

#### 使用關聯型別建構子來建構型別

一旦特徵具有關聯型別建構子，它就可以應用於任何在作用域內的參數或具體項。這可以在特徵的主體內部和外部完成，使用的語法類似於使用關聯型別的語法。以下是一些範例：

```rust
trait StreamingIterator {
    type Item<'a>;
    // Applying the lifetime parameter `'a` to `Self::Item` inside the trait.
    fn next<'a>(&'a self) -> Option<Self::Item<'a>>;
}

struct Foo<T: StreamingIterator> {
    // Applying a concrete lifetime to the constructor outside the trait.
    bar: <T as StreamingIterator>::Item<'static>;
}
```

關聯型別建構子也可以用來建構其他型別建構子：

```rust
trait Foo {
    type Bar<'a, 'b>;
}

trait Baz {
    type Quux<'a>;
}

impl<T> Baz for T where T: Foo {
    type Quux<'a> = <T as Foo>::Bar<'a, 'static>;
}
```

最後，關聯型別建構子中的生命週期可以像其他型別建構子一樣被省略。考慮生命週期省略後，`StreamingIterator` 的完整定義是：

```rust
trait StreamingIterator {
    type Item<'a>;
    fn next(&mut self) -> Option<Self::Item>;
}
```

#### 在約束中使用關聯型別建構子

使用者可以透過 HRTB 以特徵的關聯型別建構子所建構的型別來約束參數。型別相等約束和此類特徵約束都是有效的：

```rust
fn foo<T: for<'a> StreamingIterator<Item<'a>=&'a [i32]>>(iter: T) { ... }

fn foo<T>(iter: T) where T: StreamingIterator, for<'a> T::Item<'a>: Display { ... }
```

本 RFC 不提議允許對型別建構子本身進行任何形式的約束，無論是相等約束還是特徵約束（特徵約束當然也是不可能的）。

### 型別引數的關聯型別建構子

本 RFC 中的所有範例都聚焦在生命週期引數的關聯型別建構子，然而，本 RFC 也提議新增型別引數的 ATC：

```rust
trait Foo {
    type Bar<T>;
}
```

本 RFC **不**提議將 HRTB 擴展為接受型別引數，這使得它們的表達能力不如理想。這樣的擴展是期望的，但超出了本 RFC 的範圍。

型別引數可以使用「family」模式來編碼其他形式的高階多型。例如，使用 `PointerFamily` 特徵，你可以對 `Arc` 和 `Rc` 進行抽象：

```rust
trait PointerFamily {
    type Pointer<T>: Deref<Target = T>;
    fn new<T>(value: T) -> Self::Pointer<T>;
}

struct ArcFamily;

impl PointerFamily for ArcFamily {
    type Pointer<T> = Arc<T>;
    fn new<T>(value: T) -> Self::Pointer<T> {
        Arc::new(value)
    }
}

struct RcFamily;

impl PointerFamily for RcFamily {
    type Pointer<T> = Rc<T>;
    fn new<T>(value: T) -> Self::Pointer<T> {
        Rc::new(value)
    }
}

struct Foo<P: PointerFamily> {
    bar: P::Pointer<String>,
}
```

### 約束和 where 子句的求值

#### 關聯型別建構子上的約束

關聯型別建構子上的約束被視為特徵本身的高階約束。這使得它們的行為與一般關聯型別上的約束行為一致。例如：

```rust
trait Foo {
    type Assoc<'a>: Trait<'a>;
}
```

等同於：

```rust
trait Foo where for<'a> Self::Assoc<'a>: Trait<'a> {
    type Assoc<'a>;
}
```

#### 關聯型別上的 `where` 子句

相比之下，關聯型別上的 where 子句引入的約束必須在每次使用關聯型別時被證明。例如：

```rust
trait Foo {
    type Assoc where Self: Sized;
}
```

每次呼叫 `<T as Foo>::Assoc` 都需要證明 `T: Sized`，而不是由 impl 在其他情況下需要證明該約束。

（@nikomatsakis 認為 where 子句在關聯型別建構子上特別需要，以處理某些情況下的生命週期良好形式性。確切的細節不在本 RFC 中描述，因為它們將在實作過程中更完整地浮現。）

### 在其他高階多型之前僅實作此功能的好處

此功能並非完整的高階多型，也不允許在 Haskell 中如此流行的抽象形式，但它確實提供了大多數 Rust 特有的高階多型使用場景，例如串流迭代器和集合特徵。它可能也是對大多數使用者最容易理解的功能，不需要理解高階 kindedness 就能直觀地理解。

此功能有幾個棘手的實作挑戰，但避免了其他高階多型所需的所有這些功能：

* 定義高階 kind 的特徵
* 為型別運算子實作高階 kind 的特徵
* 高階型別運算子
* 受高階 kind 特徵約束的型別運算子參數
* 型別運算子參數應用於給定的型別或型別參數

### 提議語法的優勢

提議語法的優勢在於它利用了已存在的語法。型別建構子在 Rust 中已經可以使用相同的語法來建立別名，雖然型別別名在型別解析中不扮演多型角色，但對使用者來說它們看起來與關聯型別非常相似。這種語法的目標是讓許多使用者能夠使用具有關聯型別建構子的型別，甚至不需要意識到這與一個叫做高階 kindedness 的型別系統功能有關。

## 如何教授此概念
[how-we-teach-this]: #how-we-teach-this

本 RFC 使用「關聯型別建構子」這個術語，這已成為 Rust 社群中討論此功能的標準方式。這不是一個非常易於理解的概念框架；特別是「型別建構子」這個術語是來自型別理論的晦澀術語，不能期望大多數使用者熟悉。

在接受本 RFC 後，我們應該（盡快）開始將此概念簡稱為「泛型關聯型別」。如今，關聯型別不能是泛型的；在本 RFC 之後，這將成為可能。與其將此作為一個獨立的功能來教授，不如將其作為關聯型別的進階使用場景來教授。

像「family 特徵」這樣的模式也應該以某種方式教授，可能在書中，也可能只是透過部落格文章等補充性文件形式。

這也可能會增加使用者需要使用高階特徵約束的頻率；我們將需要在教授和使 HRTB 易於教授方面投入額外的努力。

## 缺點
[drawbacks]: #drawbacks

### 增加語言複雜性

這將為語言增加一個相當複雜的功能——能夠多型地解析型別建構子，並且需要對型別系統進行若干擴展，使實作更加複雜。

此外，雖然語法設計的目的是使此功能易於學習，但它也使使用者更可能在意指其他東西時意外使用它，類似於 `impl .. for Trait` 和 `impl<T> .. for T where T: Trait` 之間的混淆。例如：

```rust
// The user means this
trait Foo<'a> {
    type Bar: 'a;
}

// But they write this
trait Foo<'a> {
    type Bar<'a>;
}
```

### 不是完整的「高階類型」

這並沒有新增人們談論高階類型時想要的所有功能。例如，它不能實現像 `Monad` 這樣的特徵。有些人可能更傾向於一次實作所有這些功能。然而，此功能與其他形式的高階多型是向前相容的，並且不會以任何方式阻止它們的實作。事實上，它透過解決一些也將影響其他形式高階 kindedness 的實作細節（例如部分應用）來為之鋪路。

### 語法與其他形式的高階多型不同

雖然提議的語法與關聯型別和型別別名的語法非常相似，但其他形式的高階多型可能無法使用類似的語法。因此，用來定義關聯型別建構子的語法可能與用來例如為型別建構子實作特徵的語法非常不同。

然而，用於這些其他形式高階多型的語法將取決於它們具體啟用的功能。要設計一種與未知功能一致的語法是很困難的。

## 替代方案
[alternatives]: #alternatives

### 更強力地推動 HRTB 而不使用關聯型別建構子

一個替代方案是更強力地推動 HRTB，可能引入一些省略規則使其更易於使用。

目前，`StreamingIterator` 的一個近似可以這樣定義：

```rust
trait StreamingIterator<'a> {
   type Item: 'a;
   fn next(&'a self) -> Option<Self::Item>;
}
```

然後你可以用 `T: for<'a> StreamingIterator<'a>` 來約束型別，以避免生命週期參數感染所有 `StreamingIterator` 出現的地方。

然而，這只能部分防止 `StreamingIterator` 的感染性，只允許關聯型別建構子能表達的部分型別，而且總的來說是一種繞過限制的變通方法，而非等效的替代方案。

### 對 ATC 施加限制

通常被稱為「完整高階多型」的是允許將型別建構子作為其他型別建構子的輸入參數——換句話說，就是高階型別建構子。沒有任何限制的情況下，多參數高階型別建構子對型別推斷造成嚴重問題。

例如，如果你正在嘗試推斷型別，並且你知道你有一個形式為 `type, type -> Result<(), io::Error>` 的建構子，在沒有任何限制的情況下，很難確定這個建構子是 `(), io::Error -> Result<(), io::Error>` 還是 `io::Error, () -> Result<(), io::Error>`。

因此，具有一等高階多型的語言傾向於對這些高階 kind 的項施加限制，例如 Haskell 的柯里化規則。

如果 Rust 要採用高階型別建構子，它需要對其能接收的型別建構子的種類施加類似的限制。但關聯型別建構子作為一種別名，本質上遮蔽了具體型別建構子的實際結構。換句話說，如果我們想能夠將 ATC 用作高階型別建構子的引數，我們需要對*所有* ATC 施加這些限制。

我們有一份我們認為必要且充分的限制清單；更多背景可以在 nmatsakis 的[這篇部落格文章](http://smallcultfollowing.com/babysteps/blog/2016/11/09/associated-type-constructors-part-4-unifying-atc-and-hkt/)中找到：

* ATC 的每個引數都必須被應用
* 它們必須以與 ATC 中出現的相同順序被應用
* 它們必須恰好被應用一次
* 它們必須是建構子最左邊的引數

這些限制相當嚴格；已經有幾個我們已知的 ATC 應用會受到此限制的阻礙，例如為 `HashMap` 定義 `Iterable`（其項目 `(&'a K, &'a V)` 將生命週期應用了兩次）。

因此，我們決定**不**對所有 ATC 應用這些限制。這意味著如果高階型別建構子最終被加入語言，它們將無法接受抽象的 ATC 作為引數。然而，可以透過使用滿足限制的新型別來繞過這個問題，例如：

```rust
struct IterItem<'a, I: Iterable>(I::Item<'a>);
```

## 未解決的問題
[unresolved]: #unresolved-questions
