> 本文為 [RFC 3425](https://rust-lang.github.io/rfcs/3425-return-position-impl-trait-in-traits.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：return_position_impl_trait_in_traits
- 開始日期：2023-04-27
- RFC PR：[rust-lang/rfcs#3425](https://github.com/rust-lang/rfcs/pull/3425)
- Rust Issue：[rust-lang/rust#91611](https://github.com/rust-lang/rust/issues/91611)
- 倡議：[impl trait 倡議](https://github.com/rust-lang/impl-trait-initiative)

## 摘要
[summary]: #summary

* 允許在 trait 和 trait impl 中的函式回傳位置使用 `impl Trait`。
* 允許在 trait 和 trait impl 中使用 `async fn`，並可與其等價的 `impl Trait` 去糖形式互換使用。
* 允許 trait impl 透過 `#[refine]` 為 `impl Trait` 回傳型別添加額外的 bound 或使用具體型別。[^refine]

## 動機
[motivation]: #motivation

`impl Trait` 語法目前在 Rust 語言的多個位置被接受，意思是「某個實作了 `Trait` 的型別」（概述請參閱 impl trait 倡議的[說明文件][explainer]）。對於函式引數，`impl Trait` [等同於泛型參數][apit]，並且在所有類型的函式中都被接受（自由函式、固有 impl、trait 和 trait impl）。

在回傳位置，`impl Trait` [對應於一個其值由推導決定的不透明型別][rpit]。這對於回傳無法命名的型別是必要的，例如由閉包和 `async` 區塊建立的型別，同時也是避免命名複雜型別（如巢狀迭代器）的便利方式。在回傳位置，`impl Trait` 目前僅在自由函式和固有 impl 中被接受。本 RFC 將此支援擴展到 trait 和 trait impl。

[explainer]: https://rust-lang.github.io/impl-trait-initiative/explainer.html
[apit]: https://rust-lang.github.io/impl-trait-initiative/explainer/apit.html
[rpit]: https://rust-lang.github.io/impl-trait-initiative/explainer/rpit.html

### 使用情境範例

在 trait 函式中使用 `-> impl Trait` 的情境與其在其他上下文中的使用類似：trait 經常希望回傳「某個型別」而不指定確切的型別。作為一個簡單的範例（我們將在整個 RFC 中使用此範例），考慮 `NewIntoIterator` trait，這是現有 `IntoIterator` 的一個變體，使用 `impl Iterator` 作為回傳型別：

```rust
trait NewIntoIterator {
    type Item;
    fn into_iter(self) -> impl Iterator<Item = Self::Item>;
}
```

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

*本節假設讀者熟悉[回傳位置 impl trait 的基本語意][rpit]。*

當你在 trait 定義或 trait impl 中的函式回傳型別使用 `impl Trait` 時，其意圖是相同的：實作此 trait 的 impl 回傳「某個實作了 `Trait` 的型別」，而 trait 的使用者只能依賴這一點。

<!--然而，實現此效果的去糖與回傳位置 impl trait 的其他情況看起來有些不同。這是因為我們不能去糖為外層模組中的型別別名；我們需要去糖為關聯型別（實際上就是 trait 中的型別別名）。-->

考慮以下 trait：

```rust
trait IntoNumIterator {
    fn into_int_iter(self) -> impl Iterator<Item = u32>;
}
```

其語意類似於在外層 trait 中引入一個新的關聯型別；

```rust
trait IntoNumIterator { // 去糖後
    type IntoNumIter: Iterator<Item = u32>;
    fn into_int_iter(self) -> Self::IntoNumIter;
}
```

然而，使用 `-> impl Trait` 時，不存在使用者可以命名的關聯型別。

預設情況下，像 `IntoNumIterator` 這樣的 trait 的 impl 也必須在回傳位置使用 `impl Trait`。

```rust
impl IntoNumIterator for Vec<u32> {
    fn into_int_iter(self) -> impl Iterator<Item = u32> {
        self.into_iter()
    }
}
```

不過，它可以透過 `#[refine]` 給出更具體的型別：[^refine]

```rust
impl IntoNumIterator for Vec<u32> {
    #[refine]
    fn into_int_iter(self) -> impl Iterator<Item = u32> + ExactSizeIterator {
        self.into_iter()
    }

    // ..或者甚至..

    #[refine]
    fn into_int_iter(self) -> std::vec::IntoIter<u32> {
        self.into_iter()
    }
}
```

此 impl 的使用者便可以依賴精煉後的回傳型別，前提是編譯器能夠證明確實使用了此特定 impl。相反地，在此範例中，對 trait 進行泛型使用的程式碼只能依賴回傳型別實作了 `Iterator<Item = u32>` 這一事實。

### async fn 去糖

`async fn` 總是被去糖為一個回傳 `-> impl Future` 的普通函式。在 trait 中使用時，`async fn` 語法可以與 trait 和 trait impl 中等價的去糖形式互換使用：

```rust
trait UsesAsyncFn {
    // 等價於：
    // fn do_something(&self) -> impl Future<Output = ()> + '_;
    async fn do_something(&self);
}

// 可以！
impl UsesAsyncFn for MyType {
    fn do_something(&self) -> impl Future<Output = ()> + '_ {
        async {}
    }
}
```
```rust
trait UsesDesugaredFn {
    // 等價於：
    // async fn do_something(&self);
    fn do_something(&self) -> impl Future<Output = ()> + '_;
}

// 也可以！
impl UsesDesugaredFn for MyType {
    async fn do_something(&self) {}
}
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### Trait 的等價去糖

每個出現在 trait 函式回傳型別中的 `-> impl Trait` 標記，實際上會被去糖為一個匿名關聯型別。在本 RFC 中，我們在展示去糖和類似內容時使用佔位名稱 `$`。

以一個簡單的範例為起點，考慮以下內容（更複雜的範例隨後說明）：

```rust
trait NewIntoIterator {
    type Item;
    fn into_iter(self) -> impl Iterator<Item = Self::Item>;
}

// 變成

trait NewIntoIterator {
    type Item;

    type $: Iterator<Item = Self::Item>;

    fn into_iter(self) -> <Self as NewIntoIterator>::$;
}
```

### Trait impl 的等價去糖

每個出現在 trait impl 函式回傳型別中的 `impl Trait` 標記，會被去糖為 trait 中定義的相同匿名關聯型別 `$` 以及一個回傳它的函式。此關聯型別 `$` 的值是一個 `impl Trait`。

```rust
impl NewIntoIterator for Vec<u32> {
    type Item = u32;

    fn into_iter(self) -> impl Iterator<Item = Self::Item> {
        self.into_iter()
    }
}

// 變成

impl NewIntoIterator for Vec<u32> {
    type Item = u32;

    type $ = impl Iterator<Item = Self::Item>;

    fn into_iter(self) -> <Self as NewIntoIterator>::$ {
        self.into_iter()
    }
}
```

此去糖對 trait 的預設方法同樣適用。

### 泛型參數的作用域規則

我們說一個泛型參數對於 `impl Trait` 型別是「在作用域內」的，如果實際揭露的型別允許命名該參數。回傳位置 `impl Trait` 在 trait 中的作用域規則與[回傳位置 `impl Trait` 的一般規則][scoping]相同：所有型別和 const 參數被視為在作用域內，而生命週期參數僅在直接出現於 `impl Trait` 型別中時才被視為在作用域內。

形式上，給定一個 trait 方法，其回傳型別為 `-> impl A + ... + Z`，以及該 trait 的一個實作，該實作的隱藏型別允許參考：

* 具體型別、常數運算式和 `'static`
* 任何在作用域內的泛型型別和 const 參數，包括：
    * impl 上的型別和 const 參數
    * 方法上的顯式型別和 const 參數
    * 方法上的隱式型別參數（引數位置的 `impl Trait` 型別）
* 出現在 `impl A + ... + Z` 型別中任何位置的生命週期參數，包括省略的生命週期

[scoping]: https://rust-lang.github.io/rfcs/1951-expand-impl-trait.html#scoping-for-type-and-lifetime-parameters

不在作用域內的生命週期參數仍可透過作用域內的某個型別參數被間接命名。

_注意_：「捕獲」一詞有時作為「在作用域內」的替代用語。

在去糖時，從方法捕獲的參數會反映為 `$` 關聯型別上的泛型參數。此外，`$` 關聯型別會將方法上宣告的 where 子句帶入作用域，但排除那些參考未被捕獲參數的子句。

此轉換與應用於其他形式的 `-> impl Trait` 的轉換完全相同，只是它應用於關聯型別而非頂層型別別名。

範例：

```rust
trait RefIterator for Vec<u32> {
    type Item<'me>
    where
        Self: 'me;

    fn iter<'a>(&'a self) -> impl Iterator<Item = Self:Item<'a>>;
}

// 因為 'a 在 bound 中被命名，所以它被捕獲。
// `RefIterator` 因此變成：

trait RefIterator for Vec<u32> {
    type Item<'me>
    where
        Self: 'me;

    type $<'a>: impl Iterator<Item = Self::Item<'a>>
    where
        Self: 'a; // 從函式推導的 bound

    fn iter<'a>(&'a self) -> Self::$<'a>;
}
```

### Impl 的有效性約束

給定一個 trait 方法，其中 `impl Trait` 出現在回傳位置，

```rust
trait Trait {
    fn method() -> impl T_0 + ... + T_m;
}
```

其中 `T_0 + ... + T_m` 是 bound，對於該 trait 的任何 impl 要有效，必須滿足以下條件：

* 對應 impl 方法中命名的回傳型別必須實作 trait 中指定的所有 bound `T_0 + ... + T_m`。
    * 這必須僅使用簽名中的資訊來證明，但如果 impl 使用 `impl Trait` 語法作為回傳型別，則適用通常的 auto trait 洩漏規則。
* impl 方法必須具有 `#[refine]`，[^refine] 或者
    * impl 必須使用 `impl Trait` 語法來命名對應的型別，且
    * trait 中的回傳型別必須實作 impl 回傳型別中指定的所有 bound `I_0 + ... + I_n`。（結合第一個外層要點，我們可以說 trait 中的 bound 和 impl 中的 bound 互相蘊含。）

[^refine]: `#[refine]` 是在 [RFC 3245: 精煉的 trait 實作](https://rust-lang.github.io/rfcs/3245-refined-impls.html)中新增的。此功能尚未穩定。本 RFC 中需要使用 `#[refine]` 的範例在該功能穩定之前將無法運作。

```rust
trait NewIntoIterator {
    type Item;
    fn into_iter(self) -> impl Iterator<Item = Self::Item>;
}

// 可以：
impl NewIntoIterator for Vec<u32> {
    type Item = u32;
    fn into_iter(self) -> impl Iterator<Item = u32> {
        self.into_iter()
    }
}

// 可以：
impl NewIntoIterator for Vec<u32> {
    type Item = u32;
    #[refine]
    fn into_iter(self) -> impl Iterator<Item = u32> + DoubleEndedIterator {
        self.into_iter()
    }
}

// 可以：
impl NewIntoIterator for Vec<u32> {
    type Item = u32;
    #[refine]
    fn into_iter(self) -> std::vec::IntoIter<u32> {
        self.into_iter()
    }
}

// 不行（需要 `#[refine]`）：
impl NewIntoIterator for Vec<u32> {
    type Item = u32;
    fn into_iter(self) -> std::vec::IntoIter<u32> {
        self.into_iter()
    }
}
```

此外，在 impl 中使用 `-> impl Trait` 標記僅在 trait 也使用該標記時才合法。impl 中每個 `impl Trait` 的出現必須與 trait 中一個 `impl Trait` 的出現統一。

```rust
trait Trait {
    fn foo() -> i32;
    fn bar() -> impl Sized;
}

impl Trait for () {
    // 不行
    fn foo() -> impl Sized { 0 }

    // 不行
    fn bar() -> Result<impl Sized, impl Sized> { Ok::<(), ()>(()) }
}
```

auto trait 洩漏的一個有趣結果是，trait 可以在其回傳型別的 bound 中指定一個 auto trait，但 impl 不必在其簽名中_重複_該 auto trait，只要其回傳型別確實實作了所要求的 bound。例如：

```rust
/// 將 `self` 轉換為一個始終是 `Send` 的迭代器。
trait IntoSendIterator {
    type Item;
    fn into_iter(self) -> impl Iterator<Item = Self::Item> + Send;
}

// 可以（簽名完全匹配）：
impl IntoSendIterator for Vec<u32> {
    type Item = u32;
    fn into_iter(self) -> impl Iterator<Item = u32> + Send {
        self.into_iter()
    }
}

// 可以（auto trait 會洩漏，所以這裡不需要加 `+ Send`）：
impl IntoSendIterator for Vec<u32> {
    type Item = u32;
    fn into_iter(self) -> impl Iterator<Item = u32> {
        self.into_iter()
    }
}

// 可以：
impl<T: Send> IntoSendIterator for Vec<T> {
    //  ^^^^ 我們的迭代器需要這個才能是 Send！
    type Item = T;
    fn into_iter(self) -> impl Iterator<Item = T> {
        self.into_iter()
    }
}

// 不行（回傳的迭代器未知是否為 `Send`）：
impl<T> IntoSendIterator for Vec<T> {
    type Item = T;
    fn into_iter(self) -> impl Iterator<Item = T> {
        self.into_iter()
    }
}
```

#### 與 trait 中 `async fn` 的互動

本 RFC 修改了「trait 中的靜態 async fn」RFC，使得 trait 中的 async fn 可以透過回傳 `impl Future<Output = ...>` 的實作來滿足，只要回傳位置的 impl trait 型別與 async fn 的去糖 impl trait 按照上述相同規則匹配即可。

```rust
trait Trait {
  async fn async_fn(&self);

  async fn async_fn_refined(&self);
}

impl Trait for MyType {
  fn async_fn(&self) -> impl Future<Output = ()> + '_ { .. }

  #[refine]
  fn async_fn_refined(&self) -> BoxFuture<'_, ()> { .. }
}
```

類似地，trait 中等價的 `-> impl Future` 簽名可以透過在該 trait 的 impl 中使用 `async fn` 來滿足。

### `impl Trait` 允許出現的合法位置

`impl Trait` 可以出現在 trait 方法回傳型別中的所有位置，與其在自由函式中的位置相同。

例如，trait 中回傳位置的 impl trait 可以巢狀在關聯型別的 bound 中：

```rust
trait Nested {
    fn deref(&self) -> impl Deref<Target = impl Display> + '_;
}

// 去糖為：

trait Nested {
    type $1<'a>: Deref<Target = Self::$2> + 'a;

    type $2: Display;

    fn deref(&self) -> Self::$1<'_>;
}
```

它也可以在泛型型別的型別引數位置使用，包括元組：

```rust
trait Foo {
    fn bar(&self) -> (impl Debug, impl Debug);
}

// 去糖為：

trait Foo {
    type $1: Debug;
    type $2: Debug;

    fn bar(&self) -> (Self::$1, Self::$2);
}
```

但遵循回傳位置 impl trait 允許位置的相同規則，它不允許巢狀在 trait 泛型中：

``` rust
trait Nested {
    fn deref(&self) -> impl AsRef<impl Sized>; // ❌
}
```

### Dyn 安全性

首先，使用 `-> impl Trait` 的 trait 將不被視為 dyn 安全的，*除非該方法具有 `where Self: Sized` bound*。這是因為 dyn 型別目前要求所有關聯型別都必須被命名，而 `$` 型別無法被命名。另一個原因是 `impl Trait` 的值通常是特定 impl 獨有的型別，所以即使 `$` 型別*可以*被命名，指定其值也會失去 `dyn` 型別的意義，因為它實際上會識別出動態型別。

另一方面，如果方法具有 `where Self: Sized` bound，該方法將不存在於 `dyn Trait` 上，因此不會有需要命名的型別。

#### Trait 中 `async fn` 的 dyn 安全性

本 RFC 修改了「trait 中的靜態 async fn」RFC，允許具有 `async fn` 的 trait 在方法具有 `where Self: Sized` bound 時是 dyn 安全的。這與 `async fn foo()` 去糖為 `fn foo() -> impl Future` 的方式一致。

## 缺點
[drawbacks]: #drawbacks

本節討論目前設計的已知缺點，以及（如適用）未來緩解這些缺點的計劃。

### 無法從 impl Trait 遷移

在本 RFC 中，如果你在 trait 定義中使用 `-> impl Trait`，則無法在不更改所有 impl 的情況下「遷移離開」。換言之，我們無法將：

```rust
trait NewIntoIterator {
    type Item;
    fn into_iter(self) -> impl Iterator<Item = Self::Item>;
}
```

演進為

```rust
trait NewIntoIterator {
    type Item;
    type IntoIter: Iterator<Item = Self::Item>;
    fn into_iter(self) -> Self::IntoIter;
}
```

而不破壞你的 trait 的語意化版本相容性。[未來可能性](#future-possibilities)一節討論了解決此問題的一種方式，即允許 impl 省略可從函式回傳型別推導出其值的關聯型別定義。

### Trait 的使用者無法命名產生的關聯型別，限制了擴展性

[正如 @Gankra 在先前 RFC 的評論中指出的][gankra]，傳統的 `IntoIterator` trait 允許 trait 的使用者命名產生的迭代器型別並施加額外的 bound：

[gankra]: https://github.com/rust-lang/rfcs/pull/3193#issuecomment-965505149

```rust
fn is_palindrome<Iter, T>(iterable: Iter) -> bool
where
    Iter: IntoIterator<Item = T>,
    Iter::IntoIter: DoubleEndedIterator,
    T: Eq;
```

然而，本 RFC 中用作範例的 `NewIntoIterator` trait 不支援這種用法，因為使用者無法命名 `IntoIter` 型別（而且，如前一節所述，使用者也無法遷移到具名關聯型別！）。同樣的問題也適用於 trait 中的 async 函式，它們有時希望能夠[為產生的 future 添加 `Send` bound](https://rust-lang.github.io/async-fundamentals-initiative/evaluation/challenges/bounding_futures.html)。

[未來可能性](#future-possibilities)一節討論了一個計劃中的擴展，以支援命名 impl trait 回傳的型別，這可以克服使用者面臨的此限制。

### 與 `async fn` 作用域規則的差異

`async fn` 在上述作用域規則方面的行為與回傳位置 `impl Trait` [略有不同][ref-async-captures]。它將_所有_生命週期參數視為在回傳的 future 的作用域內。

[ref-async-captures]: https://doc.rust-lang.org/reference/items/functions.html#async-functions

在只有一個生命週期在作用域內的情況下（通常用於 `self`），我們上面展示的去糖是完全等價的：

```rust
trait Trait {
    async fn async_fn(&self);
}

impl Trait for MyType {
    fn async_fn(&self) -> impl Future<Output = ()> + '_ { .. }
}
```

值得花一點時間討論_為什麼_這能運作。這裡的 `+ '_` 語法做了兩件事：

1. 它將 `self` 借用的生命週期帶入回傳型別的作用域。
2. 它承諾回傳型別的存活時間將超過 `self` 的借用。

實際上，第二點不是 `async fn` 去糖的一部分，但這並不重要：我們已經可以推論出，因為我們的回傳型別只有一個生命週期在作用域內，它必定比該生命週期存活更久。[^OutlivesProjectionComponents]

[^OutlivesProjectionComponents]: 畢竟，回傳型別不可能參考任何比它被允許參考的那一個生命週期*更短*的生命週期。此行為在 [RFC 1214](https://rust-lang.github.io/rfcs/1214-projections-lifetimes-and-wf.html#outlives-for-projections) 中被指定為 `OutlivesProjectionComponents` 規則。注意這只在沒有型別參數在作用域內時才有效。

然而，當有多個生命週期時，撰寫等價的去糖變得困難。

```rust
trait Trait {
    async fn async_fn(&self, num: &u32);
}
```

我們可能會想添加另一個 outlives bound：

```rust
impl Trait for MyType {
    fn async_fn<'b>(&self, num: &'b u32) -> impl Future<Output = ()> + '_ + 'b { .. }
}
```

但此簽名實際上承諾了比原始 trait 更多的東西，並且需要 `#[refine]`。`async fn` 的去糖允許回傳的 future 命名兩個生命週期，但不承諾它*比兩個生命週期都存活更久*。[^intersection]

[^intersection]: 技術上來說，我們可以推論回傳的 future 比所有命名生命週期的*交集*存活更久。換言之，當 future 被允許命名的所有生命週期都有效時，我們可以推論 future 也必定有效。但在本 RFC 撰寫時，Rust 沒有交集生命週期的語法。

繞過此問題的一種方法是將生命週期「合併」在一起：

```rust
impl Trait for MyType {
    fn async_fn<'a>(&'a self, num: &'a u32) -> impl Future<Output = ()> + 'a { .. }
}
```

在大多數情況下，[^lifetime-collapse]型別系統實際上將這些簽名視為等價的。這意味著現在應該可以用 RPITIT 撰寫此 trait，並在未來遷移到 async fn。在它們不等價的一般情況下，可以用一個小技巧撰寫等價的去糖：

[^lifetime-collapse]: 兩個生命週期都必須是[後期繫結][late-bound]的，而且型別檢查器必須能夠選擇一個是所有輸入生命週期交集的生命週期，當兩者都是[協變][covariant]或都是逆變時就是如此。原因在[此評論](https://github.com/rust-lang/rust/issues/32330#issuecomment-202536977)中有更詳細的描述。實務上等價性可以[使用編譯器驗證](https://play.rust-lang.org/?version=nightly&mode=debug&edition=2021&gist=56faadfc236bb9acfb4af1b51a214a79)。（注意在撰寫本文時，nightly 編譯器中的一個 bug 阻止了它接受此範例。）

[late-bound]: https://rust-lang.github.io/rfcs/0387-higher-ranked-trait-bounds.html#distinguishing-early-vs-late-bound-lifetimes-in-impls
[covariant]: https://doc.rust-lang.org/reference/subtyping.html#variance

```rust
trait Trait {
    async fn async_fn(&self, num_ref: &mut &u32);
    //                                     ^^^^
    // 此內層參考的生命週期是不變的！
}

impl Trait for MyType {
    // 假設我們不想在這裡使用 `async fn`。
    // 在此情況下我們不能使用 `+ 'a` 語法，
    // 所以我們使用 `Captures` 將生命週期帶入作用域。
    fn async_fn<'a, 'b>(&'a self, num_ref: &'a mut &'b u32)
    -> impl Future<Output = ()> + Captures<(&'a (), &'b ())> { .. }
}

trait Captures<T> {}
impl<T, U> Captures<T> for U {}
```

注意 `Captures` trait 完全不做任何承諾；它唯一的目的是提供一個地方讓你命名希望在回傳型別作用域內的生命週期參數。

此差異是預先存在的，但值得在本 RFC 中強調其對採用此功能的影響。如果我們先穩定此功能，人們將使用它來模擬 trait 中的 `async fn`。需要注意不要為想要日後遷移到 `async fn` 的 trait 建立前向相容性風險。對於處於這種情況的人來說，最佳策略可能是使用 nightly 編譯器模擬這樣的遷移。

我們保留是否將這兩個功能一起穩定的問題。未來我們可以提供更好的語法來處理這些情況，或完全消除作用域規則的差異。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 對於 trait 中的 `-> impl Trait`，auto trait 洩漏是否仍會發生？

是的，只要編譯器有足夠的型別資訊來確定你使用的是哪個 impl。換言之，給定一個 trait 函式 `SomeTrait::foo`，如果你呼叫函式 `<T as SomeTrait>::foo()`，其中 self 型別是某個泛型參數 `T`，那麼編譯器並不真正知道使用的是哪個 impl，因此不會發生 auto trait 洩漏。但如果你呼叫 `<u32 as SomeTrait>::foo()`，那麼編譯器可以解析到特定的 impl，從而解析到特定的 [impl trait 型別別名][tait]，auto trait 洩漏會正常發生。

[tait]: https://rust-lang.github.io/impl-trait-initiative/explainer/tait.html

### Trait 能否從具名關聯型別遷移到 `impl Trait`？

不能相容地遷移，因為它們將不再有具名關聯型別。「未來方向」一節討論了允許使用者明確為建立的關聯型別命名的可能性，這將啟用此使用情境。

### Trait 能否從 `impl Trait` 遷移到具名關聯型別？

一般來說可以，但所有 impl 都必須重寫以包含關聯型別的定義。在許多情況下，還需要某種形式的型別別名 impl trait（或關聯型別值中的 impl trait）。

例如，如果我們將動機中的 `IntoNumIterator` trait 改為使用顯式關聯型別..

```rust
trait IntoNumIterator {
    type IntIter: Iterator<Item = u32>;
    fn into_iter(self) -> Self::IntIter;
}
```

...那麼像這樣的 impl...

```rust
impl IntoNumIterator for MyType {
    fn into_int_iter(self) -> impl Iterator<Item = u32> {
        (0..self.len()).map(|x| x * 2)
    }
}
```

...將無法編譯，因為它們沒有指定 `IntIter` 關聯型別的值。而且，由於此型別嵌入了閉包型別，在沒有 `impl Trait` 標記的情況下無法表達此型別的值。

### 是否有任何方法可以使從 `impl Trait` 到具名關聯型別的遷移成為相容的？

可能有！曾有提案允許出現在函式回傳型別中的關聯型別的值從函式宣告中推導。因此，使用前一個問題的範例，`IntoNumIterator` 的 impl 可以根據 `into_int_iter` 的回傳型別推導 `IntIter` 的值。這可能是個好主意，但不在本 RFC 的提案範圍內。

### 使用隱式定義的關聯型別如何？

曾考慮的一個替代方案是使用具名關聯型別而非匿名的 `$` 型別。名稱可以透過將「snake_case」方法轉換為「CamelCase」來衍生。這有一個優點，即 trait 的使用者可以按名稱參考回傳型別。

我們決定不採用此提案：

* 透過轉換為 CamelCase 來引入名稱感覺令人意外且不優雅。
* 其他類型函式中的回傳位置 impl Trait 不會為回傳型別引入任何名稱，所以這不是類比的。
* 我們希望允許 `-> impl Trait` 方法與動態分派一起使用（見[未來可能性][future-possibilities]）。`dyn` 型別通常要求命名 trait 的所有關聯型別。這對於此功能來說是不可取的，因此這些關聯型別與其他具名關聯型別不一致。

需要引入一個機制來命名使用 `-> impl Trait` 的函式的回傳型別；我們計劃引入第二個 RFC 來統一解決所有類型函式的此需求。

作為向後相容性的注意事項，具名關聯型別可能可以在之後引入，儘管使用者總有可能已經引入了同名的關聯型別。

### 使用普通的關聯型別如何？

讓使用者能夠撰寫顯式的 `type Foo = impl Bar;` 已經作為 `type_alias_impl_trait` 功能的一部分涵蓋，該功能在撰寫本文時尚未穩定，它代表了 Rust 語言在 trait 內外的一個擴展。本 RFC 是關於使 trait 方法與普通自由函式和固有方法保持一致。

以下是你會想使用顯式關聯型別的不同情境：

1. 該型別對 trait 至關重要，值得被命名。
1. 你想讓使用者能夠在不使用 `#[refine]` 的情況下使用具體型別。
1. 你想讓 trait 的泛型使用者能夠指定特定型別，而不僅僅是為其施加 bound。
1. 你想讓使用者能夠輕鬆命名和限制型別，而不需使用（待 RFC 的）特殊語法來命名型別。
1. 你希望 trait 今天就能與動態分派一起使用。
1. 未來，你希望關聯型別被指定為 `dyn Trait` 的一部分，而不是自己使用動態分派。

使用我們假設的 `NewIntoIterator` 範例，對於 `IntoIter` 型別，大多數情況都不滿足：

1. 雖然 `Item` 型別對 trait 使用者來說非常重要，但特定的迭代器型別 `IntoIter` 通常不是。
1. impl 的具體型別可能有用也可能沒用，但通常重要的是使用者可以使用的特定額外 bound，如 `ExactSizeIterator`。使用 `#[refine]` 來明確選擇公開這些（或完全具體的型別）並不會過於繁瑣。
1. 接受 `impl IntoIterator` 的函式很少會指定特定的迭代器型別；例如，很少會看到這樣的函式：
   ```rust
   fn iterate_over_anything_as_long_as_it_is_vec<T>(
       vec: impl IntoIterator<IntoIter = std::vec::IntoIter<T>, Item = T>
   )
   ```
1. 透過添加額外的 bound 如 `DoubleEndedIterator` 來限制迭代器是有用的，但對於 `IntoIterator` 來說不是常見情況。因此，在需要的情況下使用（合理人性化的）特殊語法應該不會過於繁瑣。
1. 將 `IntoIterator` 與動態分派一起使用會令人驚訝；更常見的做法是使用靜態分派呼叫 `.into_iter()`，然後將結果迭代器傳遞給使用動態分派的函式。
1. 如果我們確實將 `IntoIterator` 與動態分派一起使用，結果迭代器使用動態分派是最有意義的。

因此，如果我們今天撰寫 `IntoIterator`，它可能會使用回傳位置的 `-> impl Trait` 而非顯式的 `IntoIter` 型別。

`Iterator::Item` 則不同：因為 `Item` 對於 `Iterator` 的核心定義如此重要，而且將 item 設為不透明型別很少有意義，它將保持為顯式的關聯型別。

## 先前技術

### 函式庫 trait 應該遷移使用 `impl Trait` 嗎？

可能，但不一定。在 trait 中使用 `impl Trait` 會對參考這些 trait 的泛型程式碼施加一些限制。雖然 `impl Trait` 在內部會去糖為一個關聯型別，但該關聯型別是匿名的，無法被使用者直接參考，這阻止了他們為其施加 bound 或在結構體宣告中命名它。這類似於自由和固有函式中的 `-> impl Trait`，它也回傳一個無法直接命名的匿名型別。正如在那些情況下一樣，這可能意味著廣泛使用的函式庫應該避免使用 `-> impl Trait`，而偏好使用顯式的具名關聯型別，至少在某些「未來可能性」完成之前是如此。然而，此決定最好逐案做出：真正的問題是 trait 中命名的 bound 是否足夠，或者使用者是否希望施加額外的 bound。例如在像 `IntoIterator` 這樣的 trait 中，常見的需求是用額外的 trait（如 `ExactLenIterator`）來限制結果迭代器。但如果 trait 回傳 `-> impl Debug`，此顧慮可能不適用。
[prior-art]: #prior-art

有許多 crate 手動或使用程序巨集進行此類去糖。一個值得注意的範例是 [real-async-trait](https://crates.io/crates/real-async-trait)。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 我們是否應該將此功能與 `async fn` 一起穩定，以減輕撰寫與其去糖不前向相容的 trait 的風險？（見[缺點][drawbacks]。）
- [#112194: RPITIT 允許命名任何在作用域內的生命週期參數，不同於固有 RPIT 方法](https://github.com/rust-lang/rust/issues/112194)的解決方案
- 我們是否應該將 `impl Trait` 的合法位置限制為可以使用即將推出的功能（如回傳型別標記（RTN））命名的位置？（見[此評論](https://github.com/rust-lang/rfcs/pull/3425#pullrequestreview-1467880633)的範例。）

## 未來可能性
[future-possibilities]: #future-possibilities

### 命名回傳型別

本 RFC 不包含讓泛型程式碼命名或限制 `-> impl Trait` 回傳型別的結果的方式。這意味著，例如，對於動機中介紹的 `IntoNumIterator` trait，不可能撰寫一個接受 `T: IntoNumIterator` 並回傳 `ExactLenIterator` 的函式；對於 async 函式，最常見的需求是希望接受一個回傳 `Send` future 的 async 函式的程式碼。我們預期未來的 RFC 將解決這些使用情境。

### 動態分派

類似地，我們預期會引入語言擴展來解決 `-> impl Trait` 型別無法與動態分派一起使用的問題。async fn 也需要這些機制。在 [async 基礎倡議](https://rust-lang.github.io/async-fundamentals-initiative/evaluation/challenges/dyn_traits.html)的「挑戰」頁面上可以找到對這些挑戰的良好總結。

### 遷移到關聯型別

可以引入一個機制，允許使用者從 `impl Trait` 遷移到具名關聯型別。

現有的 trait 使用者不會為新的關聯型別指定關聯型別 bound，現有的 trait 實作者也不會指定型別。這可以透過[關聯型別預設值](https://github.com/rust-lang/rfcs/blob/master/text/2532-associated-type-defaults.md)來解決。因此，給定像 `NewIntoIterator` 這樣的 trait，我們可以選擇為迭代器引入一個關聯型別，如下：

```rust
// 又變回舊的了！
trait NewIntoIterator {
    type Item;
    type IntoIter = impl Iterator<Item = Self::Item>;
    fn into_iter(self) -> Self::IntoIter;
}
```

唯一剩下的問題是 `#[refine]`。如果現有的實作精煉了 RPITIT 方法的回傳值，我們需要現有的 `#[refine]` 屬性代替關聯型別預設值的覆寫。

無論我們決定什麼規則來使其運作，都會與一些正在進行的關於 `type_alias_impl_trait` 上 `#[defines]` 或 `#[defined_by]` 屬性提案的討論互動。因此，我們將此細節留給未來的 RFC。

### 在精煉中添加新的 `impl Trait` 出現

我們可能想要允許以下模式：

```rust
trait Trait {
    fn test() -> impl Sized;
}

impl Trait for () {
    #[refine]
    fn test() -> Result<impl Sized, impl Sized> { Ok::<(), ()>(()) }
}
```

那麼 trait impl 中 `impl Trait` 的使用就不一定對應於 trait 中 `impl Trait` 的使用。
