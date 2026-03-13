> 本文為 [RFC 0135](https://rust-lang.github.io/rfcs/0135-where.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-09-30
- RFC PR #：https://github.com/rust-lang/rfcs/pull/135
- Rust Issue #：https://github.com/rust-lang/rust/issues/17657

## 摘要

新增 `where` 子句，提供更具表達力的方式來指定特徵參數約束。`where` 子句出現在泛型項目（例如 impl 或結構體定義）的宣告之後，並指定一系列約束，這些約束必須在相關型別參數的精確值確定後被證明成立。現有的約束語法將保留為 where 子句的語法糖。

因此，舉例來說，`HashMap` 的 `impl` 可以從這樣：

    impl<K:Hash+Eq,V> HashMap<K, V>
    {
        ..
    }

改為以下形式：

    impl<K,V> HashMap<K, V>
        where K : Hash + Eq
    {
        ..
    }

完整語法可在詳細設計中找到。

## 動機

概括來說，目前的約束語法無法擴展到複雜的情況。引入 `where` 子句是一個簡單的擴展，能賦予我們更多表達能力。特別是，它將允許我們將運算子特徵重構為方便的多重分派形式（例如，使使用者定義的數學型別可以與 `int` 相加，反之亦然）。（同樣值得指出的是，至少在 #5527 合併之後，實作 where 子句將是非常少量的工作。）

以下是目前約束語法的限制列表，這些限制透過 `where` 語法得以克服：

- **它無法表達型別參數以外的約束。**
  因此，如果你有一個泛型函式的型別參數 `T`，你可以寫 `T:MyTrait` 來宣告 `T` 必須實作 `MyTrait`，但你不能寫 `Option<T> : MyTrait` 或 `(int, T) : MyTrait`。這些形式較少需要，但仍然很重要。

- **它與關聯型別配合不佳。** 這是因為沒有空間來指定關聯型別的值。其他語言使用 `where` 子句（或類似的機制）來達成此目的。

- **它實在很難閱讀。** 經驗表明，隨著約束數量的增長，目前的語法變得難以閱讀和格式化。

讓我們詳細檢視每種情況。

### 約束的表達力不足

目前約束只能宣告在型別參數上。但有些情況下，人們希望宣告的約束不是在型別參數本身，而是在包含型別參數的型別上。

#### 部分泛型化的型別

當你想要撰寫型別部分已知的函式，並讓這些函式與完全泛型化的函式互動時，就會出現這種情況。為了解釋這個狀況，讓我們看看一些改編自 rustc 的程式碼。

假設我有一個以值型別 `V` 和鍵型別 `K` 參數化的表。還有兩個特徵 `Value` 和 `Key`，描述鍵和值。此外，每種鍵型別都連結到一個特定的值：

    struct Table<V:Value, K:Key<V>> { ... }
    trait Key<V:Value> { ... }
    trait Value { ... }

現在，假設我想撰寫一些程式碼，操作所有值為某個 `T` 的 `Option<T>` 的鍵：

    fn example<T,K:Key<Option<T>>>(table: &Table<Option<T>, K>) { ... }

這看起來合理，但這段程式碼不會編譯。問題在於編譯器需要知道值型別實作了 `Value`，但這裡的值型別是 `Option<T>`。所以我們需要宣告 `Option<T> : Value`，但我們做不到。

有一些變通方法。我可以寫一個新的特徵 `OptionalValue`：

    trait OptionalValue<T> {
        fn as_option<'a>(&'a self) -> &'a Option<T>; // identity fn
    }

然後我可以把範例寫成：

    fn example<T,O:OptionalValue<T>,K:Key<O>>(table: &Table<O, K>) { ... }

但這使得我的範例函式——本來就有點複雜——變得相當晦澀。

#### 多重分派特徵

另一個遇到類似問題的場景是*多重分派特徵*（在 Haskell 中稱為多參數型別類別）。多重分派特徵的概念是能夠根據多個型別（通常但不一定是兩個）來選擇 impl，而不僅僅是像最常見情況那樣基於一個型別。

多重分派很少需要，因為*絕大多數*特徵都由單一型別所表徵。但當你需要它時，你是真的需要。標準函式庫中出現的一個例子是二元運算子的特徵，如 `+`。今天，`Add` 特徵僅使用單一分派定義（如下）：

```
pub trait Add<Rhs,Sum> {
    fn add(&self, rhs: &Rhs) -> Sum;
}
```

因此表達式 `a + b` 是 `Add::add(&a, &b)` 的語法糖。由於我們特徵系統的運作方式，這意味著只有左側的型別（`Self` 參數）會被用來選擇 impl。右側的型別（`Rhs`）以及它們的和的型別（`Sum`）被定義為特徵參數，它們總是特徵匹配的*輸出*：也就是說，它們由 impl 指定，不會被用來選擇使用哪個 impl。

這種設定意味著加法不如我們希望的那樣可擴展。例如，標準函式庫包含了此特徵對整數和其他內建型別的實作：

```
impl Add<int,int> for int { ... }
impl Add<f32,f32> for f32 { ... }
```

當我們考慮一個假設的使用者函式庫如何整合時，這種設定的限制就變得明顯了。假設一個函式庫 L 定義了一個代表複數的型別 `Complex`：

```
struct Complex { ... }
```

自然地，應該可以將複數和整數相加。由於複數加法是可交換的，應該可以寫 `1 + c` 和 `c + 1`。因此可能會嘗試以下 impl：

```
impl Add<int,Complex> for Complex { ... }     // 1. Complex + int
impl Add<Complex,Complex> for int { ... }     // 2. int + Complex
impl Add<Complex,Complex> for Complex { ... } // 3. Complex + Complex
```

然而，由於一致性規則，這種設定不會起作用。實際上有三個錯誤。第一個是 `Complex` 定義了兩個 `Add` 的 impl（1 和 3）。第二個是 `int` 定義了兩個 `Add` 的 impl（標準函式庫中的那個和 2）。最後一個錯誤是 impl 2 違反了孤兒規則，因為型別 `int` 不是在當前 crate 中定義的。

這不是一個新問題。物件導向語言因其專注於單一分派，長期以來在處理二元運算子方面有困難。一個常見的解決方案是雙重分派，這是一種笨拙但有效的模式，其中沒有型別直接實作 `Add`。相反，我們引入「間接」特徵，使得例如 `int` 可以與任何實作 `AddToInt` 的東西相加，依此類推。這不是我偏好的解決方案，所以我不會詳細描述它，而是請讀者參考[這篇部落格文章][bp]，其中描述了它的運作方式。

雙重分派的替代方案是在元組型別 `(LHS, RHS)` 上定義 `Add`，而非在單一值上。假設 `Add` 特徵定義如下：

    trait Add<Sum> {
        fn add(self) -> Sum;
    }

    impl Add<int> for (int, int) {
        fn add(self) -> int {
            let (x, y) = self;
            x + y
        }
    }

現在表達式 `a + b` 將是 `Add::add((a, b))` 的語法糖。這個小改變有幾個有趣的影響。首先，函式庫 L 可以輕鬆地擴展 `Add` 以涵蓋複數：

```
impl Add<Complex> for (Complex, int)     { ... }
impl Add<Complex> for (int, Complex)     { ... }
impl Add<Complex> for (Complex, Complex) { ... }
```

這些 impl 不違反一致性規則，因為它們都應用於不同的型別。此外，它們都不違反孤兒規則，因為每個都是包含至少一個函式庫本地型別的元組。

這種 `Add` 模式的一個缺點是，在特徵定義中無法單獨引用左側或右側的型別；我們只能使用型別 `Self` 來引用兩種型別的元組。在下方的*討論*部分，我將介紹一個擴展的「多重分派」模式來解決這個特定問題。

然而還有另一個問題是 where 子句有助於解決的。假設我們希望定義一個遞增複數的函式：

    fn increment(c: Complex) -> Complex {
        1 + c
    }

這個函式相當泛用，所以也許我們想將它泛化為適用於任何可以與 int 相加的東西。我們將使用在元組上實作的新版 `Add` 特徵：

    fn increment<T:...>(c: T) -> T {
        1 + c
    }

此時我們遇到了問題。`T` 應該給什麼約束？我們想寫類似 `(int, T) : Add<T>` 的東西——也就是說，`Add` 對元組 `(int, T)` 實作了，且和的型別為 `T`。但我們寫不出來，因為目前的約束語法太有限了。

where 子句給了我們答案。我們可以這樣寫一個泛型版本的 `increment`：

    fn increment<T>(c: T) -> T
        where (int, T) : Add<T>
    {
        1 + c
    }

### 關聯型別

關聯型別在 Rust 中究竟會以什麼形式出現尚不明確，但[有充分的文獻記載][comparison]指出，我們目前以型別參數裝飾特徵的設計，擴展性不佳。（對於好奇的讀者，有[幾][part1][篇][part2][部落格文章][pnkfelix]探討了關聯型別在 Rust 方面的設計空間。）

關聯型別的高層摘要是，我們可以將像 `Iterator` 這樣的泛型特徵：

    trait Iterator<E> {
        fn next(&mut self) -> Option<E>;
    }

替換為型別參數作為 `Iterator` 特徵「成員」的版本：

    trait Iterator {
        type E;

        fn next(&mut self) -> Option<E>;
    }

這個語法變更有助於突顯：對於任何給定的型別，型別 `E` 由 impl *固定*，因此可以被視為特徵的成員（或輸出）。隨著關聯型別數量的增長，它也能更好地擴展。

這個設計的一個挑戰是，不清楚如何轉換像以下這樣的函式：

    fn sum<I:Iterator<int>>(i: I) -> int {
        ...
    }

使用關聯型別後，引用 `Iterator<int>` 不再有效，因為特徵 `Iterator` 沒有型別參數了。

這個問題的常見解決方案是使用 where 子句：

    fn sum<I:Iterator>(i: I) -> int
      where I::E == int
    {
        ...
    }

我們也可以透過像 `&Iterator<where E=int>` 這樣的語法將 where 子句用於物件型別（雖然有些冗長）。

### 可讀性

在撰寫高度泛型的程式碼時，常常會有大量參數和大量約束。以下是從 `rustc` 中提取的一個範例函式：

    fn set_var_to_merged_bounds<T:Clone + InferStr + LatticeValue,
                                V:Clone+Eq+ToStr+Vid+UnifyVid<Bounds<T>>>(
                                &self,
                                v_id: V,
                                a: &Bounds<T>,
                                b: &Bounds<T>,
                                rank: uint)
                                -> ures;

像這樣的定義非常難以閱讀（甚至很難知道該如何*格式化*這樣的定義）。

使用 `where` 子句允許將約束與型別參數列表分開：

    fn set_var_to_merged_bounds<T,V>(&self,
                                     v_id: V,
                                     a: &Bounds<T>,
                                     b: &Bounds<T>,
                                     rank: uint)
                                     -> ures
        where T:Clone,         // 可以使用個別子句……
              T:InferStr,
              T:LatticeValue,
              V:Clone+Eq+ToStr+Vid+UnifyVid<Bounds<T>>, // ……或使用 `+`
    {
        ..
    }

這有助於將函式簽名與函式對其型別的額外要求分開。

容我暫時跳出 RFC 的「非個人語氣」，我個人發現在撰寫泛型程式碼時，先專注於型別和簽名，稍後再處理約束是很有幫助的。where 子句有助於區分這些關注點。當然，每個人的感受可能不同。- nmatsakis

## 詳細設計

### where 子句可以出現在哪裡？

where 子句可以加到任何可以用型別/生命週期參數參數化的東西上，但特徵方法定義除外：`impl` 宣告、`fn` 宣告，以及 `trait` 和 `struct` 定義。它們出現的形式如下：

    impl Foo<A,B>
        where ...
    { }

    impl Foo<A,B> for C
        where ...
    { }

    impl Foo<A,B> for C
    {
        fn foo<A,B> -> C
            where ...
        { }
    }

    fn foo<A,B> -> C
        where ...
    { }

    struct Foo<A,B>
        where ...
    { }

    trait Foo<A,B> : C
        where ...
    { }

#### where 子句（尚）不能出現在特徵方法上

注意特徵方法定義被特意排除在上述列表之外。原因是在特徵方法上包含 where 子句會引發關於實作該特徵意味著什麼的有趣問題。使用 where 子句，就有可能定義不一定適用於所有實作的方法。我們打算啟用此功能，但這值得另一份 RFC 來深入探討細節。

### where 子句語法

`where` 子句的語法如下（BNF）：

    WHERE = 'where' BOUND { ',' BOUND } [,]
    BOUND = TYPE ':' TRAIT { '+' TRAIT } [+]
    TRAIT = Id [ '<' [ TYPE { ',' TYPE } [,] ] '>' ]
    TYPE  = ... (與現今相同的型別語法)

### 語意

where 子句的含義相當直觀。where 子句中的每個約束必須在替換參數型別後由呼叫者證明成立。

一個有趣的情況涉及平凡的 where 子句，其中自身型別不引用任何型別參數，例如：

    fn foo()
        where int : Eq
    { ... }

像這樣的 where 子句被視為錯誤。它們沒有特別的意義，因為被呼叫者已知所有涉及的型別。這是一個保守的選擇：如果我們發現確實需要為它們賦予特定的詮釋，我們隨時可以在之後使它們合法。

## 缺點

此 RFC 引入了兩種宣告約束的方式。

## 替代方案

**移除現有的特徵約束。** 我決定不這樣做，一方面是為了避免破壞大量現有程式碼，另一方面是因為現有語法在大多數時候是方便的。

**在型別參數列表中嵌入 where 子句。** 一個被提議的替代語法是在型別參數列表中嵌入類似 where 的子句。因此 `increment()` 範例

    fn increment<T>(c: T) -> T
        where () : Add<int,T,T>
    {
        1 + c
    }

將變成類似：

    fn increment<T, ():Add<int,T,T>>(c: T) -> T
    {
        1 + c
    }

不幸的是這有些歧義，因為像 `T:Eq` 這樣的約束可以被解讀為宣告一個型別參數 `T`，也可以被解讀為要求（已存在的）型別 `T` 實作 `Eq` 的條件。

**使用冒號而非關鍵字。** 在 type state 時代有這方面的先例。不幸的是，由於超特徵列表的關係，它不適用於特徵，而且使用 `:` 作為特徵約束分隔符看起來也不好：

    fn increment<T>(c: T) -> T
        : () : Add<int,T,T>
    {
        1 + c
    }

[bp]: http://smallcultfollowing.com/babysteps/blog/2012/10/04/refining-traits-slash-impls/
[comparison]: http://citeseerx.ist.psu.edu/viewdoc/summary?doi=10.1.1.110.122
[pnkfelix]: http://blog.pnkfx.org/blog/2013/04/22/designing-syntax-for-associated-items-in-rust/#background
[part1]: http://www.smallcultfollowing.com/babysteps/blog/2013/04/02/associated-items/
[part2]: http://www.smallcultfollowing.com/babysteps/blog/2013/04/03/associated-items-continued/
