> 本文為 [RFC 2532](https://rust-lang.github.io/rfcs/2532-associated-type-defaults.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `associated_type_defaults`
- Start Date: 2018-08-27
- RFC PR: [rust-lang/rfcs#2532](https://github.com/rust-lang/rfcs/pull/2532)
- Rust Issue: [rust-lang/rust#29661](https://github.com/rust-lang/rust/issues/29661)

## 摘要
[summary]: #summary

[RFC 192]: https://github.com/rust-lang/rfcs/blob/master/text/0195-associated-items.md#defaults

[解決][changes]關聯型別預設值的設計，
該功能最初在 [RFC 192] 中引入，
使得提供的方法和其他項目不得假定型別預設值。
這同樣適用於特化中的 `default`。
最後，`dyn Trait` 將會假定提供的預設值，並允許省略這些預設值。

## 動機
[motivation]: #motivation

如同在[背景][background]中所討論以及[摘要][summary]中所提到的，
關聯型別預設值是在 [RFC 192] 中引入的。
這些預設值之所以有價值，有以下幾個原因：

1. 你已經可以為 `const` 和 `fn` 提供預設值。
   允許 `type` 擁有預設值增加了語言的一致性和統一性，
   從而減少使用者的意外。

2. 特徵中的關聯 `type` 預設值簡化了文法，
   使得特徵的文法更加符合 `impl` 的文法。
   此外，這使得特徵更加符合 `type` 別名。

以下幾點也在 [RFC 192] 中提到過，但我們在此進一步展開：

3. 最值得注意的是，型別預設值允許你提供更符合人體工學的 API。

   [proptest]: https://altsysrq.github.io/rustdoc/proptest/latest/proptest/arbitrary/trait.Arbitrary.html

   例如，我們可以將 [proptest] 的 API 改為：

   ```rust
   trait Arbitrary: Sized + fmt::Debug {
       type Parameters: Default = ();

       fn arbitrary_with(args: Self::Parameters) -> Self::Strategy;

       fn arbitrary() -> Self::Strategy {
           Self::arbitrary_with(Default::default())
       }

       type Strategy: Strategy<Value = Self>;
   }
   ```

   能夠說 `Parameters` 的預設值是 `()` 意味著，
   對這個細節不感興趣的使用者可以直接忽略
   `Parameters` 的指定。

   無法擁有預設值導致無法提供同時 a) 簡單易用，且 b) 靈活／可自訂的 API。
   透過允許預設值，我們可以魚與熊掌兼得，
   同時實現 a) 和 b)。

4. 型別預設值也有助於 API 演進。
   考慮一個類似上面 `Arbitrary` 的情況；
   API 最初可能是：

   ```rust
   trait Arbitrary: Sized + fmt::Debug {
       fn arbitrary() -> Self::Strategy;

       type Strategy: Strategy<Value = Self>;
   }
   ```

   搭配一個實作：

   ```rust
   impl Arbitrary for usize {
       fn arbitrary() -> Self::Strategy { 0..100 }

       type Strategy = Range<usize>;
   }
   ```

   透過允許預設值，我們可以在不破壞任何消費者的情況下過渡到更靈活的 API，只需要寫：

   ```rust
   trait Arbitrary: Sized + fmt::Debug {
       type Parameters: Default = ();

       fn arbitrary() -> Self::Strategy {
           Self::arbitrary_with(Default::default())
       }

       fn arbitrary_with(_: Self::Parameters) -> Self::Strategy {
           Self::arbitrary()
           // This co-recursive definition will blow the stack.
           // However; since we can assume that previous implementors
           // actually provided a definition for `arbitrary` that
           // can't possibly reference `arbitrary_with`, we are OK.
           // You would only run into trouble for new implementations;
           // but that can be dealt with in documentation.
       }

       type Strategy: Strategy<Value = Self>;
   }
   ```

   `Arbitrary for usize` 的實作即使在變更後*仍然有效*。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### 背景與現狀
[background]: #background-and-the-status-quo

讓我們考慮一個具有關聯型別和另一個項目的簡單特徵 (1)：

```rust
trait Foo {
    type Bar;

    const QUUX: Self::Bar;

    fn wibble(x: Self::Bar) -> u8;
}
```

自 [RFC 192] 以來，
Rust 已經能夠為關聯型別指定預設型別，如 (2) 所示：

```rust
#![feature(associated_type_defaults)]

trait Foo {
    type Bar = u8;

    const QUUX: Self::Bar = 42u8;

    fn wibble(x: Self::Bar) -> u8 { x }
}
```

然而，與 [RFC 192] 所指定的（會允許 (2)）不同，
目前的實作會拒絕 (2) 並產生以下錯誤訊息 (3)：

```rust
error[E0308]: mismatched types
 --> src/lib.rs:6:29
  |
6 |     const QUUX: Self::Bar = 42u8;
  |                             ^^^^ expected associated type, found u8
  |
  = note: expected type `<Self as Foo>::Bar`
             found type `u8`

error[E0308]: mismatched types
 --> src/lib.rs:8:37
  |
8 |     fn wibble(x: Self::Bar) -> u8 { x }
  |                                --   ^ expected u8, found associated type
  |                                |
  |                                expected `u8` because of return type
  |
  = note: expected type `u8`
             found type `<Self as Foo>::Bar`
```

編譯器拒絕程式碼片段 (2) 是為了保持型別系統的健全性。
必須拒絕它，因為使用者可能會寫 (4)：

```rust
struct Bar { ... }

impl Foo for Bar {
    type Bar = Vec<u8>;
}
```

給定程式碼片段 (4)，`Self::Bar` 將被求值為 `Vec<u8>`，
因此這就是 `<Bar as Foo>::QUUX` 的型別。
然而，我們並沒有給常數一個不同的值，
所以它必須是 `42u8`，其型別為 `u8`。
因此，我們在型別系統中達到了一個不一致：
`<Bar as Foo>::QUUX` 的值是 `42u8`，但型別卻是 `Vec<u8>`。
所以我們可以接受 (4) 中定義的 `impl Foo for Bar`，
或者 (2) 中定義的 `Foo`，但不能*同時*接受兩者。

[RFC 192] 透過拒絕該實作來解決這個困境，
並堅持如果你覆寫了*一個*關聯型別，
那麼你必須覆寫*所有*其他有預設值的項目。
或者用它自己的話來說：

> + 如果特徵實作者覆寫了任何預設關聯型別，
>   他們也必須覆寫所有預設的函式和方法。
> + 否則，特徵實作者可以選擇性地覆寫個別的
>   預設方法/函式，就像今天一樣。

同時，如同我們在上面的錯誤訊息 (3) 中所見，
目前的實作採取了另一種方法：接受
`impl Foo for Bar` (4) 但不接受 (2) 中 `Foo` 的定義。

### 本 RFC 中的變更
[changes]: #changes-in-this-rfc

在本 RFC 中，我們將 [RFC 192] 中的方法改為目前已實作的方法。
因此，你仍然會收到上述的錯誤訊息，
而且你將能夠提供關聯型別預設值。

[specialization]: https://github.com/rust-lang/rfcs/pull/1210

關於[特化][specialization]，行為是相同的。
也就是說，如果你寫 (5)：

```rust
#![feature(specialization)]

trait Foo {
    type Bar;

    fn quux(x: Self::Bar) -> u8;
}

struct Wibble<T>;

impl<T> Foo for Wibble<T> {
    default type Bar = u8;

    default fn quux(x: Self::Bar) -> u8 { x }
}
```

編譯器會拒絕這段程式碼，因為你不被允許假定
`x: u8`，就像之前一樣。原因與我們在[背景][background]中之前討論的大致相同。

[current_impl_diverge]: https://play.rust-lang.org/?gist=30e01d77f7045359e30c7d3f3144e984&version=nightly&mode=debug&edition=2015

本提案與目前實作不同的一個地方是
關於[以下範例][current_impl_diverge] (6)：

```rust
#![feature(associated_type_defaults)]

trait Foo {
    type Bar = usize;

    fn baz(x: Self::Bar) -> usize;
}

impl<T> Foo for Vec<T> {
    fn baz(x: Self::Bar) -> usize { x }
}
```

在目前的實作中，(6) 被拒絕是因為編譯器不會
讓你假定 `x` 的型別是 `usize`。但在本提案中，你會被
允許做這個假定。允許這一點不是問題，因為 `Foo for Vec<T>`
無法進一步特化，因為實作中的 `Bar` 並沒有被標記為 `default`。

#### 特徵物件

本 RFC 相較於目前實作的另一個不同之處是
關於特徵物件。目前，如果你寫 (7)：

```rust
trait Foo {
    type Bar = u8;
    fn method(&self) -> Self::Bar;
}

type Alpha = Box<dyn Foo>;
```

編譯器會以 (8) 拒絕它：

```rust
error[E0191]: the value of the associated type `Bar` (from the trait `Foo`) must be specified
 --> src/lib.rs:8:17
  |
4 |     type Bar = u8;
  |     -------------- `Bar` defined here
...
8 | type Alpha = Box<dyn Foo>;
  |                  ^^^^^^^ associated type `Bar` must be specified
```

然而在本 RFC 下，(8) 中的錯誤將消失，(7) 將被*接受*。
也就是說，`Box<dyn Foo>` 被視為等同於 `Box<dyn Foo<Bar = u8>>`。

如果我們稍微複雜化情況，引入另一個關聯 `type`
`Baz`，它在預設值中引用了 `Bar`，編譯器仍然讓我們
省略指定預設值 (9)：

```rust
trait Foo {
    type Bar = u8;
    type Baz = Vec<Self::Bar>;

    fn method(&self) -> (Self::Bar, Self::Baz);
}

type Alpha = Box<dyn Foo>;
//               -------
//               Same as: `dyn Foo<Bar = u8, Baz = Vec<u8>>`.

type Beta = Box<dyn Foo<Bar = u16>>;
//              ------------------
//              Same as: `dyn Foo<Bar = u16, Baz = Vec<u16>>`.
```

注意在 `Beta` 中，`Bar` 被指定了但 `Baz` 沒有。
編譯器可以推斷 `Baz` 是 `Vec<u16>`，因為 `Self::Bar = u16` 且
`Baz = Vec<Self::Bar>`。

透過這些變更，
我們認為關聯型別預設值的設計已經*定案*。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

本提案不對 Rust 的動態語義和文法做任何變更。

### 靜態語義

本節取代 [RFC 192] 中關於關聯型別預設值的部分。

關聯型別可以在特徵定義中被指定一個預設型別：

```rust
trait Foo {
    type Bar = $default_type;

    $other_items
}
```

`$other_items` 中任何有提供定義的項目，
只能假定 `Self::Bar` 的型別是 `Self::Bar`。
它們*不得*假定 `Self::Bar` 的底層型別是 `$default_type`。
這個特性對於型別系統的健全性至關重要。

當特徵定義中存在關聯型別預設值時，
在該特徵的實作中不需要指定它。
如果特徵的實作沒有讓該關聯型別可供特化，
則 `$default_type` 可以在實作中指定的其他項目中被假定。
如果實作確實讓關聯型別可供進一步特化，
則實作中的其他定義不得假定關聯型別的給定底層指定型別，
而只能假定它是 `Self::TheAssociatedType`。

這一般適用於特徵內部的任何項目。
你只能假定項目的簽名，而不能假定任何提供的定義，
在其他項目的提供定義中。
例如，這意味著你不能在特徵定義中
其他有提供定義的項目裡假定關聯 `const` 項目的值。

#### 與 `dyn Trait<...>` 的互動

+ 令 `σ` 表示一個良構型別。
+ 令 `L` 表示一個良構生命週期。
+ 令 `X` 指代一個物件安全的特徵。
  + 令 `k` 表示 `X` 中生命週期參數的數量。
  + 令 `l` 表示 `X` 中型別參數的數量。
  + 令 `m`（其中 `0 ≤ m ≤ l`）表示 `X` 中
    沒有指定預設值的型別參數的數量。
  + 令 `A` 表示 `X` 中的關聯型別集合。
  + 令 `o = |A|`。
  + 令 `D`（其中 `D ⊆ A`）表示 `X` 中有預設值的關聯型別集合。
  + 令 `E = A \ D`。

則在以下形式的型別中（其中 `m ≤ n ≤ l`）：

```rust
dyn X<
  L0, .., Lk,
  σ0, .. σn,
  A0 = σ_{n + 1}, .., Ao = σ_{n + o}
>
```

`E` 中的關聯型別必須在 `A0, .., Ao` 中被繫結，
而 `D` 中的關聯型別可以選擇性地省略（即省略零個、部分或全部）。

當推斷 `D` 中被省略的投影型別時，
`D` 中型別的指定預設值中的投影將使用
`A0, .., Ao` 中的型別，而非 `D` 中指定的預設值。例如，如果給定：

```rust
trait X {
    type A0 = u8;
    type A1 = Vec<Self::A0>;
}
```

則型別 `dyn X<A0 = u16>` 被推斷為 `dyn X<A0 = u16, A1 = Vec<u16>>`，
而非 `dyn X<A0 = u16, A1 = Vec<u8>>`。

#### 與 `existential type` 的互動

[RFC 2071]: https://github.com/rust-lang/rfcs/blob/master/text/2071-impl-trait-existential-types.md#reference-existential-types

[RFC 2071] 定義了一個構造 `existential type Foo: Bar;`，它可以用在
關聯型別中，並產生一個不透明型別。這意味著名義上的
型別身份在某些上下文中被隱藏，只有 `Bar` 在外延上
是已知的型別資訊，因此只提供 `Bar` 的操作。
這個構造在對話中有時寫成 `type Foo = impl Bar;`。

[RFC 1210]: https://github.com/rust-lang/rfcs/blob/master/text/1210-impl-specialization.md#default-impls

關於本 RFC，特徵定義內部 `type Assoc = impl Bar;`
的語義（其中 `Assoc` 是關聯型別的名稱），
被理解為如 [RFC 1210] 中討論的 `default impl ..` 的含義。
具體來說，這意味著給定：

```rust
trait Foo {
    type Assoc = impl Bar;

    ...
}
```

`Assoc` 的底層型別對於所有沒有變更 `Assoc` 預設值的實作
保持不變。同樣適用於特化。
關於型別不透明性，它與 `existential type` 相同。

## 缺點
[drawbacks]: #drawbacks

本提案的主要缺點是：

1. 如果你有一些實作中通常需要寫 `default { .. }`，
   因為你需要在提供的方法中假定關聯型別預設值的型別，
   那麼本 RFC 中提議的解決方案就不那麼符合人體工學。

   然而，本 RFC 認為這種需求會比較少見，
   而且巢狀機制或其他類似的想法將足以
   滿足此類情況的人體工學需求。這在下面會進一步討論。

## 理由和替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 替代方案

主要的替代方案是保留 [RFC 192] 中的行為，使得
你可以在提供的方法中假定關聯型別預設值的型別。
如同在[缺點][drawbacks]一節中所提到的，
這對於某些型別的 API 會很有用。
然而，比起其他用途，關聯型別預設值更可能
被用作程式碼重用的機制。
因此，我們認為本 RFC 中的方法更符合人體工學。

另一個替代機制是以某種方式追蹤哪些方法依賴
哪些關聯型別以及常數。
然而，我們在歷史上一直強烈傾向於在簽名中明確
地表達這些事情，避免推斷它們。
關於語義化版本控制，這種方法也可能對
套件作者及其依賴者造成意外，因為一眼之下可能
很難判斷依賴關係是什麼。
這反過來降低了程式碼的可維護性和可讀性。

### 與關聯 `const` 的一致性

考慮以下來自穩定版 Rust 的有效範例：

```rust
trait Foo {
    const BAR: usize = 1;

    fn baz() { println!("Hi I'm baz."); }
}

impl Foo for () {
    fn baz() { println!("Hi I'm () baz."); }
}
```

正如我們所見，你被允許覆寫 `baz` 但保留 `BAR` 的預設值。
這與本 RFC 中的行為一致，因為它具有相同的
特性：*「如果你覆寫了一個，不需要覆寫所有項目」*。

任何程式語言的一致性和統一性對於使其易於學習
以及消除使用者的意外邊角情況和注意事項至關重要。
透過保持一致性（如上所示），我們可以降低關聯型別預設值
對複雜度預算造成的成本。

### 覆寫所有項目不符合人體工學

我們已經在某種程度上討論了這一點。
另一個需要考慮的點是，Rust 程式碼經常包含像
`Iterator` 和 `Future` 這樣的特徵，它們有很多提供的方法但只有少量的關聯型別。
雖然這些特定的特徵可能不會從關聯型別預設值中受益，
但許多其他特徵（例如在[動機][motivation]中定義的 `Arbitrary`）會受益。

### 透過 `dyn Trait` 中的推斷實現真正的 API 演進

雖然 `impl Trait` 不會將關聯型別預設值納入考慮，
但 `dyn trait` 會。這看起來可能不一致。然而，這是由這些構造之間
固有的語義差異，以及在[動機][motivation]中設定的
促進 API 演進的目標所決定的。

作為說明，考慮 `Iterator`：

```rust
trait Iterator {
    type Item;

    ...
}
```

目前，你可以寫：

```rust
fn foo() -> impl Iterator { 0..1 }
```

而當 `foo` 被呼叫時，你對 `Item` 一無所知。

然而，你不能寫：

```rust
fn bar() -> Box<dyn Iterator> { Box::new(0..1) }
```

因為關聯型別 `Item` 沒有被指定。

在 `bar` 中，`Item` 的型別是未知的，所以編譯器不知道如何
生成虛擬函式表。結果是，會發出一個錯誤：

```rust
L | fn bar() -> Box<dyn Iterator> { Box::new(0..1) }
    |                 ^^^^^^^^^^^^ missing associated type `Item` value
```

如果我們為 `Item` 引入一個預設值：

```rust
    type Item = ();
```

那麼在本 RFC 下 `bar` 將變為合法，因此嚴格來說比今天接受更多的程式碼。

同時，如果 `impl Iterator` 意味著 `impl Iterator<Item = ()>`，
這將對現有使用 `impl Iterator` 的程式碼施加更強的要求，
因此對 `Iterator` 的使用者來說將是一個破壞性變更。

對 `Iterator` 來說，為 `Item` 引入預設值並不會有幫助。
然而，就 API 演進而言，價值不在於為特徵的
現有關聯型別指定預設值。而是在於能夠添加關聯型別
而不破壞依賴的套件。

由於添加關聯型別到 `Trait` 時可能會破壞 `dyn Trait<..>`，
為了真正實現 API 演進，預設值必須被納入考慮，
並且對於 `dyn Trait` 來說必須是可推斷的。`impl Trait` 則相反。
為了促進 API 演進，不應對 `impl Trait` 施加更強的要求，
因此預設值不應被納入考慮。

## 先例
[prior-art]: #prior-art

### Haskell

[associated type defaults]: https://www.microsoft.com/en-us/research/wp-content/uploads/2005/01/at-syns.pdf

由於 Rust 的特徵是型別類別的一種形式，
我們自然會從最初引入它們的地方尋找先例。
那個語言，也就是 Haskell，
允許使用者指定[關聯型別預設值][associated type defaults]。
例如，我們可以寫出以下合法的程式：

```haskell
{-# LANGUAGE TypeFamilies #-}

class Foo x where
  type Bar x :: *
  -- A default:
  type Bar x = Int

  -- Provided method:
  baz :: x -> Bar x -> Int
  baz _ _ = 0

data Quux = Quux

instance Foo Quux where
  baz _ y = y
```

如同本提案，我們可以在上面的程式碼片段中假定 `y :: Int`。

在這種情況下，我們並沒有在 `class` 中假定 `Bar x` 與 `Int` 統一。
讓我們現在嘗試做這個假定：

```haskell
{-# LANGUAGE TypeFamilies #-}

class Foo x where
  type Bar x :: *
  -- A default:
  type Bar x = Int

  -- Provided method:
  baz :: x -> Bar x -> Int
  baz _ barX = barX
```

這個程式碼片段會產生一個型別檢查錯誤（在 GHC 8.0.1 上測試）：

```
main.hs:11:16: error:
    • Couldn't match expected type 'Int' with actual type 'Bar x'
    • In the expression: barX
      In an equation for 'baz': baz _ barX = barX
    • Relevant bindings include
        barX :: Bar x (bound at main.hs:11:9)
        baz :: x -> Bar x -> Int (bound at main.hs:11:3)
<interactive>:3:1: error:
```

這裡需要注意的是：
> Couldn't match expected type '`Int`' with actual type '`Bar x`'

我們可以清楚地看到型別檢查器*不*允許我們假定
`Int` 和 `Bar x` 是相同的型別。
這與本 RFC 提議的方法一致。

據我們所知，Haskell 沒有任何像 `default { .. }` 這樣的機制
來改變這個行為。推測起來，這是因為 Haskell
保持了參數多態性因而缺少特化，所以 `default { .. }`
（如同在[未來可能性][future-possibilities]中建議的）
可能不值得引入。

### Idris

[idris_interface]: http://docs.idris-lang.org/en/latest/tutorial/interfaces.html
[coherence]: http://blog.ezyang.com/2014/07/type-classes-confluence-coherence-global-uniqueness/

Idris 有一個它稱為 [`interface`][idris_interface] 的概念。
這些類似於 Haskell 中的型別類別，進而類似於 Rust 中的特徵。
然而，與 Haskell 和 Rust 不同，這些 `interface` 不具備
[一致性][coherence]的特性，將允許同一個介面的多個實作。

由於 Idris 是一種具有全頻譜依值型別的語言，
它不區分項和型別，相反，型別就是項。
因此，實際上並沒有一個稱為「關聯型別」的獨立概念。
然而，`interface` 可以要求提供某些定義，
而這包括型別。例如，我們可以寫：

```idris
interface Iterator self where
    item : Type
    next : self -> Maybe (self, item)

implementation Iterator (List a) where
    item = a
    next [] = Nothing
    next (x :: xs) = Just (xs, x)
```

如同在 Haskell 中，在 Idris 中，介面中的函式或值可以被給定一個
預設定義。例如，以下是一個有效的程式：

```idris
interface Foo x where
    bar : Type
    bar = Bool

    baz : x -> bar

implementation Foo Int where
    baz x = x == 0
```

然而，如果我們在 `interface` 中為 `baz` 提供一個假定
`bar` 的預設值 `Bool` 的預設定義，如以下範例：

```idris
interface Foo x where
    bar : Type
    bar = Bool

    baz : x -> bar
    baz _ = True
```

那麼我們會遇到一個錯誤：

```
Type checking .\foo.idr
foo.idr:6:13-16:
  |
6 |     baz _ = True
  |             ~~~~
When checking right hand side of Main.default#baz with expected type
        bar x _

Type mismatch between
        Bool (Type of True)
and
        bar x _ (Expected type)
```

這裡的行為與 Haskell 和本 RFC 提議的完全一致。

### C++

在 C++ 中，可以提供關聯型別並對它們進行特化。
這在以下範例中展示：

```cpp
#include <iostream>
#include <string>

template<typename T> struct wrap {};

template<typename T> struct foo { // Unspecialized.
    using bar = int;

    bar make_a_bar() { return 0; };
};

template<typename T> struct foo<wrap<T>> { // Partial specialization.
    using bar = std::string;

    bar make_a_bar() { return std::string("hello world"); };
};

int main() {
    foo<void> a_foo;
    std::cout << a_foo.make_a_bar() << std::endl;

    foo<wrap<void>> b_foo;
    std::cout << b_foo.make_a_bar() << std::endl;
}
```

你會注意到 C++ 允許我們在基礎範本類別和特化中
都假定 `bar` 等於底層型別。
這是因為你不能在不特化整個類別的情況下特化類別的任何部分。
它等同於一個原子性的 `default { .. }` 區塊。

### Swift

[swift_assoc]: https://docs.swift.org/swift-book/LanguageGuide/Generics.html

Swift 是一種具有[關聯型別][swift_assoc]和預設值但
沒有方法的提供定義的語言。
作為範例，我們可以寫：

```swift
protocol Foo {
    associatedtype Bar = Int

    func append() -> Bar
}

struct Quux: Foo {
    func baz() -> Bar {
        return 1
    }
}
```

然而，我們不能寫：

```swift
protocol Foo {
    associatedtype Bar = Int

    func append() -> Bar { return 0 }
}
```

這會產生：

```
main.swift:4:23: error: protocol methods may not have bodies
    func baz() -> Bar { return 0 }
```

### Scala

另一種允許這類型別投影及其預設值的語言是 Scala。
雖然 Scala 不像 Rust 和 Haskell 那樣具有型別類別，
但它有一個稱為 `trait` 的概念，可以比作一種
不一致的「型別類別」系統。例如，我們可以寫：

```scala
trait Foo {
    type Bar = Int

    def baz(x: Bar): Int = x
}

class Quux extends Foo {
    override type Bar = Int
    override def baz(x: Bar): Int = x
}
```

這裡有一些有趣的事情值得注意：

1. 我們被允許為 `Bar` 指定一個預設型別 `Int`。

2. 可以為 `baz` 提供預設定義。

3. 這個預設定義可以假定為 `Bar` 給定的預設值。

4. 然而，我們*必須*明確說明我們正在覆寫 `baz`。

5. 如果我們將 `override type Bar` 的定義改為 `Double`，
   Scala 編譯器會拒絕它。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

### 1. 預設值的適用性何時需要被證明？

考慮一個定義如下的特徵 `Foo<T>`：

```rust
trait Foo<T> {
    type Bar: Clone = Vec<T>;
}
```

我們也假設以下 `Clone` 的實作：

```rust
impl<T: Clone> Clone for Vec<T> { ... }
```

要證明 `Vec<T>: Clone`，我們必須證明 `T: Clone`。
然而，`Foo<T>` 並沒有說 `T: Clone`，所以它的定義是否有效？
如果 `Vec<T>` 的適用性在 `Foo<T>` 定義處被檢查 (1)，
那麼我們不知道 `T: Clone`，因此定義必須被拒絕。
要讓編譯器接受 `Foo<T>`，我們必須寫：

```rust
trait Foo<T: Clone> {
    type Bar: Clone = Vec<T>;
}
```

現在可以證明 `T: Clone`，所以 `Vec<T>: Clone`，這正是所要求的。

如果改為在實作中檢查預設值的適用性 (2)，
那麼在 `Foo<T>` 的定義中不需要證明 `Vec<T>: Clone`，
因此 `Foo<T>` 會通過型別檢查。結果是，可以寫出以下程式碼：

```rust
#[derive(Copy, Clone)]
struct A;

struct B;

impl Foo<A> for B {}
```

因為 `Vec<A>: Clone` 成立。

使用條件 (2) 比 (1) 嚴格接受更多的程式。
如果我們強制執行 (1) 而非 (2)，可能會有有用的程式被拒絕。
然而，這也是更保守的選擇，允許我們在必要時轉向 (2)。
由於目前不清楚哪種解決方案最好，
這個問題留為未解決。

### 2. 循環在何處被檢查？

[playground]: https://play.rust-lang.org/?version=nightly&mode=debug&edition=2018&gist=e823eea5e7ecba5da78cff225e0adaf9

考慮一個程式*（[playground]）*：

```rust
#![feature(associated_type_defaults)]

trait A {
    type B = Self::C; // B defaults to C,
    type C = Self::B; // C defaults to B, and we have a cycle!
}

impl A for () {}

fn _foo() {
    let _x: <() as A>::B;
}

// Removing this function will make the example compile.
fn main() {
    let _x: <() as A>::B;
}
```

目前，這會導致崩潰。這需要被修復。
最遲到 `impl A for () {}` 應該就是一個錯誤。

```rust
trait A {
    type B = Self::C;
    type C = Self::B;
}

impl A for () {} // This OK but shouldn't be.
```

如果循環在 `impl A for ()` 中被檢查，那麼寫出以下程式碼是有效的：

```rust
trait A {
    type B = Self::C;
    type C = Self::B;
}

impl A for () {
    type B = u8; // The cycle is broken!
}
```

或者，循環可以在 `A` 的定義中被檢查。
這與前面問題 (1) 中的類似。

## 未來可能性
[future-possibilities]: #future-possibilities

本 RFC 中的這個章節原本是提案的一部分。為了提供
提案中考慮事項的背景，在此記錄。

### 摘要

[引入][default_groups] `default { .. }` 群組的概念，
用於特徵及其實作中，可用來引入原子性的特化單元
（如果群組中的任何東西被特化，所有都必須被特化）。
這些群組可以被巢狀，形成一棵[團的樹][tree of cliques]。

### 動機

#### `default { .. }` 群組的動機

最後，因為我們在本 RFC 中對關聯型別預設值的工作方式
做了[變更][changes]，需要一個新機制來彌補這些變更造成的
表達能力損失。這個機制在
[`default { .. }` 群組][default_groups]一節中描述，如同摘要中所暗示的。

這些群組不僅保留了 [RFC 192] 帶來的表達能力，
還擴展了能力，使得使用者可以細粒度地控制哪些東西可以
以及不可以一起被覆寫。此外，這些群組允許使用者在保持
健全性的前提下，在其他項目中假定型別預設值的定義。

其他項目假定關聯型別預設值的例子包括：

[issue#29661]: https://github.com/rust-lang/rust/issues/29661

[comment174527854]: https://github.com/rust-lang/rust/issues/29661#issuecomment-174527854
[comment280944035]:https://github.com/rust-lang/rust/issues/29661#issuecomment-280944035

1. 一個[預設方法][comment174527854]，其
   [回傳型別是關聯型別：][comment280944035]

   ```rust
   /// "Callbacks" for a push-based parser
   trait Sink {
       fn handle_foo(&mut self, ...);

       default {
           type Output = Self;

           // OK to assume what `Output` really is because any overriding
           // must override both `Output` and `finish`.
           fn finish(self) -> Self::Output { self }
       }
   }
   ```

2. 在 [rust-lang/rust#29661][issue#29661] 中還有很多其他範例。

[issue#31844]: https://github.com/rust-lang/rust/issues/31844

3. 其他 `default { .. }` 有用的範例可以在
   [特化][specialization]的[追蹤 issue][issue#31844] 中找到：

   + <https://github.com/rust-lang/rust/issues/31844#issuecomment-198853202>

     你可以在[這裡](https://github.com/rust-lang/rust/issues/31844#issuecomment-249355377)看到 `default { .. }` 的使用。

   + <https://github.com/rust-lang/rust/issues/31844#issuecomment-230093545>
   + <https://github.com/rust-lang/rust/issues/31844#issuecomment-247867693>
   + <https://github.com/rust-lang/rust/issues/31844#issuecomment-263175793>
   + <https://github.com/rust-lang/rust/issues/31844#issuecomment-279350986>

[`std::remove_reference`]: http://www.cplusplus.com/reference/type_traits/remove_reference/

4. 編碼更強大的 [`std::remove_reference`]

   我們可以編碼 C++ 的 `remove_reference` 構造的更強大版本，
   它允許你遞迴地取得參考型別的基礎型別。
   沒有預設群組時，我們可以像這樣存取基礎型別：

   ```rust
   trait RemoveRef {
       type WithoutRef;
   }

   impl<T> RemoveRef for T {
       default type WithoutRef = T;
   }

   impl<'a, T: RemoveRef> RemoveRef for &'a T {
       type WithoutRef = T::WithoutRef;
   }
   ```

   然而，我們沒有任何方法可以傳遞性地解參考到
   `&Self::WithoutRef`。有了預設群組，我們可以透過以下方式獲得這個能力：

   ```rust
   trait RemoveRef {
       type WithoutRef;
       fn single_ref(&self) -> &Self::WithoutRef;
   }

   impl<T> RemoveRef for T {
       default {
           type WithoutRef = T;

           fn single_ref(&self) -> &Self::WithoutRef {
               // We can assume that `T == Self::WithoutRef`.
               self
           }
       }
   }

   impl<'a, T: RemoveRef> RemoveRef for &'a T {
       type WithoutRef = T::WithoutRef;

       fn single_ref(&self) -> &Self::WithoutRef {
           // We can assume that `T::WithoutRef == Self::WithoutRef`.
           T::single_ref(*self)
       }
   }
   ```

   然後我們可以繼續寫出像這樣的東西：

   ```rust
   fn do_stuff(recv: impl RemoveRef<WithoutRef: MyTrait>) {
       recv.single_ref().my_method();
   }
   ```

### 指南級說明

#### `default` 特化群組
[default_groups]: #default-specialization-groups

注意：重疊的實作（其中一個比另一個更具體）
需要實際的[特化][specialization]支援。

現在，你可能在想：——*「好吧，如果我__確實__需要在提供的方法中
假定我的預設關聯型別是我所說的那樣，
那我該怎麼辦？」*。別擔心；我們已經為你準備好了。

為了能夠在程式碼片段 (2) 和 (5) 中假定 `Self::Bar` 確實是 `u8`，
你從此可以使用 `default { .. }` 將關聯項目分組成原子性的
特化單元。這意味著如果 `default { .. }` 中的一個項目
在實作中被覆寫，那麼所有項目都必須被覆寫。範例 (7)：

```rust
struct Country(&'static str);

struct LangSec { papers: usize }
struct CategoryTheory { papers: usize }

trait ComputerScientist {
    default {
        type Details = Country;
        const THE_DETAILS: Self::Details = Country("Scotland"); // OK!
        fn papers(details: Self::Details) -> u8 { 19 } // OK!
    }
}

// https://en.wikipedia.org/wiki/Emily_Riehl
struct EmilyRiehl;

// https://www.cis.upenn.edu/~sweirich/
struct StephanieWeirich;

// http://www.cse.chalmers.se/~andrei/
struct AndreiSabelfeld;

// https://en.wikipedia.org/wiki/Conor_McBride
struct ConorMcBride;

impl ComputerScientist for EmilyRiehl {
    type Details = CategoryTheory;

    // ERROR! You must override THE_DETAILS and papers.
}

impl ComputerScientist for StephanieWeirich {
    const THE_DETAILS: Country = Country("USA");
    fn papers(details: Self::Details) -> u8 { 86 }

    // ERROR! You must override Details.
}

impl ComputerScientist for AndreiSabelfeld {
    type Details = LangSec;
    const THE_DETAILS: Self::Details = LangSec { papers: 90 };
    fn papers(details: Self::Details) -> u8 { details.papers }

    // OK! We have overridden all items in the group.
}

impl ComputerScientist for ConorMcBride {
    // OK! We have not overridden anything in the group.
}
```

你也可以在實作中使用 `default { .. }`。
當你這樣做時，群組中的所有東西自動變為可覆寫。
對於群組外的項目，你可以假定它們的簽名，
但不能假定給定的預設定義。範例：

```rust
trait Fruit {
    type Details;
    fn foo();
    fn bar();
    fn baz();
}

struct Citrus<S> { species: S }
struct Orange<V> { variety: V }
struct Blood;
struct Common;

impl<S> Fruit for Citrus<S> {
    default {
        type Details = bool;
        fn foo() {
            let _: Self::Details = true; // OK!
        }
        fn bar() {
            let _: Self::Details = true; // OK!
        }
    }

    fn baz() { // Removing this item here causes an error.
        let _: Self::Details = true;
        // ERROR! You may not assume that `Self::Details == bool` here.
    }
}

impl<V> Fruit for Citrus<Orange<V>> {
    default {
        type Details = u8;
        fn foo() {
            let _: Self::Details = 42u8; // OK!
        }
    }

    fn bar() { // Removing this item here causes an error.
        let _: Self::Details = true;
        // ERROR! You may not assume that `Self::Details == bool` here,
        // even tho we specified that in `Fruit for Citrus<S>`.
        let _: Self::Details = 22u8;
        // ERROR! Can't assume that it's u8 either!
    }
}

impl Fruit for Citrus<Orange<Common>> {
    default {
        type Details = f32;
        fn foo() {
            let _: Self::Details = 1.0f32; // OK!
        }
    }
}

impl Fruit for Citrus<Orange<Blood>> {
    default {
        type Details = f32;
    }

    fn foo() {
        let _: Self::Details = 1.0f32;
        // ERROR! Can't assume it is f32.
    }
}
```

到目前為止，我們的範例總是包含一個關聯型別。
然而，這不是一個要求。
我們也可以將關聯 `const` 和 `fn` 分組在一起，或者只分組 `fn`。
範例：

```rust
trait Foo {
    default {
        const BAR: usize = 3;

        fn baz() -> [u8; Self::BAR] {
            [1, 2, 3]
        }
    }
}

trait Quux {
    default {
        fn wibble() {
            ...
        }

        fn wobble() {
            ...
        }

        // For whatever reason; The crate author has found it imperative
        // that `wibble` and `wobble` always be defined together.
    }
}
```

##### 案例研究
[case study]: #case-study

[RFC 2500]: https://github.com/rust-lang/rfcs/pull/2500

一個預設群組可以用來提供更符合人體工學的 API 的例子是
改進 [RFC 2500]。該 RFC 提議了以下 API：

```rust
trait Needle<H: Haystack>: Sized {
    type Searcher: Searcher<H::Target>;
    fn into_searcher(self) -> Self::Searcher;

    type Consumer: Consumer<H::Target>;
    fn into_consumer(self) -> Self::Consumer;
}
```

然而，事實證明通常 `Consumer` 和 `Searcher` 是
相同的底層型別。因此，我們想要讓使用者省去一些不必要的工作，
讓他們在實作中省略部分所需的定義。

人們可能會想到我們會這樣寫：

```rust
trait Needle<H: Haystack>: Sized {
    type Searcher: Searcher<H::Target>;
    fn into_searcher(self) -> Self::Searcher;

    default {
        type Consumer: Consumer<H::Target> = Self::Searcher;
        fn into_consumer(self) -> Self::Consumer { self.into_searcher() }
    }
}
```

然而，關聯型別 `Searcher` 不一定實作了
`Consumer<H::Target>`。因此，上面的定義不會通過型別檢查。

不過，我們可以透過稍微改寫來編碼上面的構造，
使用 [RFC 1210] 中的部分實作概念：

```rust
default impl<H: Haystack> Needle for T
where Self::Searcher: Consumer<H::Target> {
    default {
        type Consumer = Self::Searcher;
        fn into_consumer(self) -> Self::Consumer { self.into_searcher() }
    }
}
```

現在我們已經確保了 `Self::Searcher` 是一個 `Consumer<H::Target>`，
因此上面的定義將通過型別檢查。
這樣做之後，API 變得更符合人體工學，因為我們可以
讓使用者用一半的要求來定義 `Needle<H>` 的實例。

##### `default fn foo() { .. }` 是語法糖

在關聯型別預設值的[變更][changes]一節中，
程式碼片段 (5) 實際上間接地引入了一種特殊形式的預設群組，
即「單元素群組」。也就是說，當我們寫：

```rust
impl<T> Foo for Wibble<T> {
    default type Bar = u8;

    default fn quux(x: Self::Bar) -> u8 { x }
}
```

這實際上是以下的語法糖：

```rust
impl<T> Foo for Wibble<T> {
    default {
        type Bar = u8;
    }

    default {
        fn quux(x: Self::Bar) -> u8 { x }
    }
}
```

我們可以看到這些是等價的，因為在[特化][specialization] RFC 中，
`default fn` 的語義是 `fn` 可以在更具體的
實作中被覆寫。有了這些單元素群組，你可以在同一群組中的
所有其他項目中假定 `Bar` 的主體；但恰好
在群組中沒有其他項目。

##### 巢狀與團的樹
[tree of cliques]: #nesting-and-a-tree-of-cliques

在摘要中，我們暗示了群組可以被巢狀的概念。
然而，到目前為止我們還沒有看到這種巢狀的範例。
本 RFC 允許你這樣做。例如，你可以寫：

```rust
trait Foo {
    default {
        type Bar = usize;

        fn alpha() -> Self::Bar {
            0 // OK! In the same group, so we may assume `Self::Bar == usize`.
        }

        // OK; we can rely on `Self::Bar == usize`.
        default const BETA: Self::Bar = 3;

        default fn gamma() -> [Self::Bar; 4] {
            // OK; we can depend on the underlying type of `Self::Bar`.
            [9usize, 8, 7, 6]
        }

        /// This is rejected:
        default fn delta() -> [Self::Bar; Self::BETA] {
            // ERROR! we may not rely on not on `Self::BETA`'s value because
            // `Self::BETA` is a sibling of `Self::gamma` which is not in the
            // same group and is not an ancestor either.
            [9usize, 8, 7]
        }

        // But this is accepted:
        default fn delta() -> [Self::Bar; 3] {
            // OK; we can depend on `Self::Bar == usize`.
            [9, 8, 7]
        }

        default {
            // OK; we can still depend on `Self::Bar == usize`.
            const EPSILON: Self::Bar = 2;

            fn zeta() -> [Self::Bar; Self::Epsilon] {
                // OK; We can assume the value of `Self::EPSILON` because it
                // is a sibling in the same group. We may also assume that
                // `Self::Bar == usize` because it is an ancestor.
                [42usize, 24]
            }
        }
    }
}

struct Eta;
struct Theta;
struct Iota;

impl Foo for Eta {
    // We can override `gamma` without overriding anything else because
    // `gamma` is the sole member of its sub-group. Note in particular
    // that we don't have to override `alpha`.
    fn gamma() -> [Self::Bar; 4] {
        [43, 42, 41, 40]
    }
}

impl Bar for Theta {
    // Since `EPSILON` and `zeta` are in the same group; we must override
    // them together. However, we still don't have to override anything
    // in ancestral groups.
    const EPSILON: Self::Bar = 0;

    fn zeta() -> [Self::Bar; Self::Epsilon] {
        []
    }
}

impl Bar for Iota {
    // We have overridden `Bar` which is in the root group.
    // Since all other items are descendants of the same group as `Bar` is in,
    // they are allowed to depend on what `Bar` is.
    type Bar = u8;

    ... // Definitions for all the other items elided for brevity.
}
```

[clique]: https://en.wikipedia.org/wiki/Clique_(graph_theory)

在圖論中，圖中的一組頂點，其中每對不同的頂點
都由唯一的邊連接，稱為形成一個[團][clique]。
上面的程式碼片段編碼的是這類團的樹。換句話說，
我們可以將程式碼片段視覺化為：

```
                            ┏━━━━━━━━━━━━━━━━━┓
                            ┃ + type Bar      ┃
              ┏━━━━━━━━━━━━━┃ + fn alpha      ┃━━━━━━━━━━━━━━┓
              ┃             ┗━━━━━━━━━━━━━━━━━┛              ┃
              ┃               ┃             ┃                ┃
              ┃               ┃             ┃                ┃
              ▼               ▼             ▼                ▼
┏━━━━━━━━━━━━━━━┓    ┏━━━━━━━━━━━━━┓    ┏━━━━━━━━━━━━━┓    ┏━━━━━━━━━━━━━━━━━┓
┃ + const Beta  ┃    ┃ + fn gamma  ┃    ┃ + fn delta  ┃    ┃ + const EPSILON ┃
┗━━━━━━━━━━━━━━━┛    ┗━━━━━━━━━━━━━┛    ┗━━━━━━━━━━━━━┛    ┃ + fn zeta       ┃
                                                           ┗━━━━━━━━━━━━━━━━━┛
```

請特別注意，同一群組中的項目可以依賴彼此的定義，
以及祖先項目（樹中往上）的定義。
對於你必須覆寫的內容，反向蘊含成立：如果你覆寫了群組中的一個項目，
你必須覆寫該群組中的所有項目以及所有子群組中的項目（遞迴地）。
如同之前，這些限制的存在是為了保持型別系統的健全性。

巢狀群組主要預期用於以下場景：有一個關聯型別，
你想為它定義一個預設值，加上一堆需要依賴
該關聯型別定義的函式。
這是 API 演進的一個好機制，因為你可以引入
一個新的關聯型別，在提供的方法中依賴它，但仍然不會
造成破壞性變更。

### 參考級說明

#### 文法
[grammar]: #grammar

本節中未在此處定義的產生式取自
[parser-lalr.y](https://github.com/rust-lang/rust/blob/master/src/grammar/parser-lalr.y)。

給定：

```
trait_item : maybe_outer_attrs trait_item_leaf ;

trait_item_leaf
: trait_const
| trait_type
| trait_method
| item_macro
;

trait_const
: CONST ident maybe_ty_ascription maybe_const_default ';'
;

trait_type : TYPE ty_param ';' ;

trait_method : method_prefix method_common ';' | method_prefix method_provided ;
method_prefix : maybe_unsafe | CONST maybe_unsafe | maybe_unsafe EXTERN maybe_abi ;
method_provided : method_common inner_attrs_and_block ;
method_common
: FN ident generic_params fn_decl_with_self_allow_anon_params maybe_where_clause
;
```

產生式 `trait_item` 被改為：

```
trait_item : maybe_outer_attrs trait_item_def ;

trait_item_def
: trait_default_group
| trait_default_singleton
| trait_const
| trait_type
| trait_method
| item_macro
;

trait_default_singleton : DEFAULT trait_item ;
trait_default_group : DEFAULT '{' trait_item* '}' ;

trait_type : TYPE ty_param ('=' ty_sum)? ';' ;
```

給定：

```
impl_item : attrs_and_vis impl_item_leaf ;
impl_item_leaf
: item_macro
| maybe_default impl_method
| maybe_default impl_const
| maybe_default impl_type
;

impl_const : item_const ;
impl_type : TYPE ident generic_params '=' ty_sum ';' ;
impl_method : method_prefix method_common ;

method_common
: FN ident generic_params fn_decl_with_self maybe_where_clause inner_attrs_and_block
;
```

產生式 `impl_item` 被改為：

```
impl_item : attrs_and_vis impl_item_def ;
impl_item_def
: impl_default_singleton
| impl_default_group
| item_macro
| impl_method
| impl_const
| impl_type
;

impl_default_singleton : DEFAULT impl_item ;
impl_default_group : DEFAULT '{' impl_item* '}' ;
```

注意，關聯型別預設值由於 [RFC 192] 已經在文法中了，
但我們仍然在此處的文法中指定了它們。

另外注意，`default default fn ..` 以及 `default default { .. }` 是
文法故意識別的，以使巨集作者的工作更輕鬆，
即使 `default default ..` 永遠不應該被直接撰寫。

#### 去糖化

在巨集展開之後，無論在哪裡出現 `trait_default_singleton` 產生式，
它在所有方面都被視為——除了錯誤報告（留給
Rust 的實作決定）——並被去糖化為 `DEFAULT '{' trait_item '}'`。
同樣適用於 `impl_default_singleton`。
換句話說：`default fn f() {}` 被去糖化為 `default { fn f() {} }`。

#### 語義和型別檢查

##### 語法上的語義限制

根據[文法][grammar]，剖析器將接受 `default { .. }` 內部
沒有主體的項目。然而，這樣的項目稍後會在型別檢查期間被拒絕。
剖析器也將接受 `default { .. }` 上的可見性修飾符
（例如 `pub default { .. }`）。然而，這樣的可見性修飾符也會
被型別檢查器拒絕。

##### 特化群組

特徵的實作以及特徵本身現在可以
包含*「特化預設群組」*（以下簡稱：*「群組」*），
如[文法][grammar]所定義。

一個群組形成一個[團][clique]，被視為一個*原子性的特化單元*，
其中每個項目都可以被特化/覆寫。

群組可以包含其他群組——這樣的群組被稱為
*「巢狀群組」*，可以任意深度地巢狀。
不在任何群組中的項目被稱為*深度 `0`*。
直接定義在特徵或 `impl` 定義頂層群組中的項目
被稱為*深度 `1`*。
在一個*深度 `1`* 群組中包含的群組中的項目是*深度 `2`*。
如果一個項目巢狀在 `k` 個群組中，它的深度是 *`k`*。

一個群組及其子群組形成一棵*團的樹*。
給定一個群組 `$g`，其項目為 `$x_1, .. $x_n`，`$g` 中的項目 `$x_j`
可以假定 `$x_i, ∀ i ∈ { 1..n }` 的定義，以及
`$f` 中任何項目的定義，其中 `$f` 是 `$g` 的祖先（樹中往上）。
相反地，`$g` 中的項目不能假定 `$g` 的後代群組 `$h_i` 中
項目的定義，也不能假定根本不在群組中的項目
或不是 `$g` 祖先的群組中的項目的定義。

如果一個 `impl` 區塊覆寫了 `$g` 中的一個項目 `$x_j`，
它也必須覆寫 `$g` 中的所有 `$x_i`（其中 `i ≠ j`），以及
`$g` 的後代群組 `$h_i` 中的所有項目（樹中往下）。
否則，項目不需要被覆寫。

例如，你可以寫：

```rust
trait Foo {
    default {
        type Bar = u8;
        fn baz() {
            let _: Self::Bar = 1u8;
        }

        default {
            const SIZE: usize = 3;
            fn quux() {
                let_: [Self::Bar; Self::SIZE] = [1u8, 2u8, 3u8];
            }
        }
    }
}

impl Foo for () {
    type Bar = Vec<u8>;
    fn baz() {}
    const SIZE: usize = 5;
    fn quux() {}
}
```

#### 對冗餘 `default` 的 lint

當在原始碼中（但不是作為巨集展開的結果），
出現以下任何情況時，將發出一個預設為警告的 lint（`redundant_default`）：

```rust
    default default $item
//  ^^^^^^^ warning: Redundant `default`
//          hint: remove `default`.

    default default {
//  ^^^^^^^ warning: Redundant `default`
//          hint: remove `default`.
        ...
    }

    default {
        ...

        default $item
//      ^^^^^^^ warning: Redundant `default`
//              hint: remove `default`.

        ...
    }
```

### 缺點

本提案的主要缺點是：

1. 引入了 `default { .. }`，增加了語言的複雜度。

   然而，應該注意的是 `default` 標記已經被
   特化和 `default impl` 所接受使用。
   因此，語法只是部分新的。

### 理由和替代方案

#### 替代方案

人們可能會考慮像 `default(Bar, BAZ) { .. }` 這樣的機制，
以給予更多自由度來編碼可能的依賴圖。
然而，在實踐中，我們相信本 RFC 中提議的*團的樹*方法
對於實際應用來說應該綽綽有餘。

#### `default { .. }` 語法輕量

當你確實需要在提供的方法中假定關聯型別的底層預設值時，
`default { .. }` 提供了一種比較上
並*不是那麼*沉重的語法。

此外，當你想要說多個項目是可覆寫的時候，
`default { .. }` 比在每個項目上指定 `default` 提供更少的重複。
因此，我們認為這個語法是符合人體工學的。

最後，`default { .. }` 運作良好，允許使用者對
什麼可以和不可以被假定以及什麼必須一起被特化有很好的控制。
分組機制的組合性也很好，如同在
[討論它的章節][default_groups]中所見。

#### 團的樹是熟悉的

*「可以依賴」*規則類似於用來判斷
模組樹中的非 `pub` 項目是否可存取的規則。
熟悉度是限制複雜度成本的好工具。

#### 方法沒有特殊待遇

在本 RFC 中，我們沒有給方法任何特殊待遇。
我們可以這樣做，允許方法假定關聯型別的底層型別，
並且仍然可以被覆寫而不必覆寫型別。
然而，這可能會導致*語義破壞*，因為 `fn` 的細節
可能與關聯型別的定義相關聯。
當這些細節改變時，改變關聯型別可能也是明智的。
預設群組給使用者一個機制來強制這樣的決定。

### 未來工作

#### `default { .. }` 群組上的 `where` 子句

從我們的[案例研究][case study]中，我們注意到我們必須從
特徵定義離開，進入一個獨立的 `default impl..` 來處理
`Self::Searcher: Consumer<H::Target>` 的條件性。然而，恢復
`default { .. }` 在特徵定義內部提供的局部性的一個方法是
意識到我們可以在群組上附加一個可選的 `where` 子句。
這將允許我們寫：

```rust
trait Needle<H: Haystack>: Sized {
    type Searcher: Searcher<H::Target>;
    fn into_searcher(self) -> Self::Searcher;

    default where
        Self::Searcher: Consume<H::Target>
    {
        type Consumer: Consumer<H::Target> = Self::Searcher;
        fn into_consumer(self) -> Self::Consumer { self.into_searcher() }
    }
}
```

這個程式碼片段中的預設值將等同於在[案例研究][case study]中
提到的 `default impl..` 程式碼片段。

這個 `default where $bounds` 構造應該能夠
涵蓋只有一個 `default impl..` 的常見情況，
但提供相對更好的局部推理能力。

然而，我們在此階段不提議這一點，因為目前不清楚
`default impl..` 在實踐中會有多常見。
