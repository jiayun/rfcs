> 本文為 [RFC 1733](https://rust-lang.github.io/rfcs/1733-trait-alias.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: Trait alias
- Start Date: 2016-08-31
- RFC PR: [rust-lang/rfcs#1733](https://github.com/rust-lang/rfcs/pull/1733)
- Rust Issue: [rust-lang/rust#41517](https://github.com/rust-lang/rust/issues/41517)

## 摘要
[summary]: #summary

Trait 可以透過 `trait TraitAlias = …;` 語法來建立別名。目前等號右側是一個約束（bound）——可以是單一 trait、以 `+` 組合的多個 trait 和生命週期。如有需要，也可以為 *trait 別名* 加上型別參數和生命週期。

## 動機
[motivation]: #motivation

### 第一個動機：`impl`

有時候，某些 trait 會帶有參數來定義。例如：

```rust
pub trait Foo<T> {
  // ...
}
```

在*泛型* crate 中定義 trait 並在*後端* crate 中實作它們是很常見的做法，其中 `T` 模板參數會被替換為*後端*型別。

```rust
// in the backend crate
pub struct Backend;

impl Foo<Backend> for i32 {
  // ...
}
```

想要使用該 crate 的使用者必須同時從泛型 crate 匯出 trait `Foo` *以及*從後端 crate 匯出後端單例型別。相反地，我們希望能將後端單例型別隱藏在 crate 內部。第一個嘗試是為我們的後端建立一個新的 trait：

```rust
pub trait FooBackend: Foo<Backend> {
  // ...
}

fn use_foo<A>(_: A) where A: FooBackend {}
```

如果你嘗試傳入一個實作了 `Foo<Backend>` 的物件，這不會成功，因為它並沒有實作 `FooBackend`。不過，我們可以透過以下的通用 `impl` 來讓它運作：

```rust
impl<T> FooBackend for T where T: Foo<Backend> {}
```

有了這個，現在可以將實作了 `Foo<Backend>` 的物件傳給期望 `FooBackend` 的函式。然而，impl 區塊呢？如果我們只實作 `FooBackend` 會發生什麼事？嗯，我們做不到，因為該 trait 明確要求我們必須實作 `Foo<Backend>`。我們在這裡遇到了問題。問題在於，儘管在 `trait bound` 層級上 `Foo<Backend>` 和 `FooBackend` 之間存在相容性，但在 `impl` 層級上則不然，所以我們只能實作 `Foo<Backend>`——這也會因為上面的通用實作而提供 `FooBackend` 的實作。

### 第二個範例：符合人體工學的集合與消除樣板程式碼

另一個範例是關聯型別。以下面這個[來自 tokio 的 trait](https://docs.rs/tokio-service/0.1.0/tokio_service/trait.Service.html) 為例：

```rust
pub trait Service {
  type Request;
  type Response;
  type Error;
  type Future: Future<Item=Self::Response, Error=Self::Error>;
  fn call(&self, req: Self::Request) -> Self::Future;
}
```

如果能為 `Service` 中非常常見的關聯型別組合建立一些別名以消除樣板程式碼，那就太好了。

```rust
Service<Request = http::Request, Response = http::Response, Error = http::Error>;
```

上面的 trait 是一個 http 服務 trait，其中只剩下關聯型別 `Future` 需要被實作。這樣的別名會非常有吸引力，因為它可以避免在使用處——trait 約束甚至 trait 實作中——複製整個 `Service` trait。消除這種惱人的樣板程式碼對語言來說絕對是一大優勢，也可能是最有趣的使用案例之一。

## 詳細設計
[design]: #detailed-design

### 語法

#### 宣告

宣告 *trait 別名* 的語法為：

```rust
trait TraitAlias = Trait;
```

也提供了使用標準 `+` 語法來為多個 trait 組合建立別名：

```rust
trait DebugDefault = Debug + Default;
```

如有需要，可以選擇性地提供 `where` 子句來表達*約束*：

```rust
trait DebugDefault = Debug where Self: Default; // same as the example above
```

此外，也可以只使用 `where` 子句，而將 trait 列表留空：

```rust
trait DebugDefault = where Self: Debug + Default;
```

也可以部分綁定等號右側的關聯型別：

```rust
trait IntoIntIterator = IntoIterator<Item=i32>;
```

這會使 `IntoIntIterator` 保留一個*自由參數* `IntoIter`，且應該以與一般 trait 綁定關聯型別相同的方式來綁定：

```rust
fn foo<I>(int_iter: I) where I: IntoIntIterator<IntoIter = std::slice::Iter<i32>> {}
```

Trait 別名可以像 trait 本身一樣，對型別和生命週期進行參數化：

```rust
trait LifetimeParametric<'a> = Iterator<Item=Cow<'a, [i32]>>;`

trait TypeParametric<T> = Iterator<Item=Cow<'static, [T]>>;
```

---

具體而言，新增的文法以非正式表示法如下：

```
ATTRIBUTE* VISIBILITY? trait IDENTIFIER(<GENERIC_PARAMS>)? = GENERIC_BOUNDS (where PREDICATES)?;
```

`GENERIC_BOUNDS` 是由零個或多個 trait 和生命週期以 `+` 分隔的列表，與目前型別參數的約束語法相同，而 `PREDICATES` 是以逗號分隔的零個或多個述詞列表，就像其他 `where` 子句一樣。
`GENERIC_PARAMS` 是以逗號分隔的零個或多個生命週期和型別參數列表，可帶有可選的約束，就像其他泛型定義一樣。

### 使用語意

你不能直接 `impl` 一個 trait 別名，但可以將它們用作*約束*、*trait 物件*和 *impl Trait*。

----

嘗試以非等價的型別覆蓋先前已指定的等價約束是一個錯誤。例如：

```rust
trait SharableIterator = Iterator + Sync;
trait IntIterator = Iterator<Item=i32>;

fn quux1<T: SharableIterator<Item=f64>>(...) { ... } // ok
fn quux2<T: IntIterator<Item=i32>>(...) { ... } // ok (perhaps subject to lint warning)
fn quux3<T: IntIterator<Item=f64>>(...) { ... } // ERROR: `Item` already constrained

trait FloIterator = IntIterator<Item=f64>; // ERROR: `Item` already constrained
```

---

當使用 trait 別名作為 trait 物件時，它在替換為實際 trait 之*後*受物件安全性限制約束。這意味著：

1. 它包含一個物件安全的 trait，可選地加上一個生命週期，以及零個或多個以下其他約束：`Send`、`Sync`（也就是說，`trait Show = Display + Debug;` 不會是物件安全的）；
2. 該 trait 的所有關聯型別都需要被指定；
3. `where` 子句（如果有的話）只包含對 `Self` 的約束。

一些範例：

```rust
trait Sink = Sync;
trait ShareableIterator = Iterator + Sync;
trait PrintableIterator = Iterator<Item=i32> + Display;
trait IntIterator = Iterator<Item=i32>;

fn foo1<T: ShareableIterator>(...) { ... } // ok
fn foo2<T: ShareableIterator<Item=i32>>(...) { ... } // ok
fn bar1(x: Box<ShareableIterator>) { ... } // ERROR: associated type not specified
fn bar2(x: Box<ShareableIterator<Item=i32>>) { ... } // ok
fn bar3(x: Box<PrintableIterator>) { ... } // ERROR: too many traits (*)
fn bar4(x: Box<IntIterator + Sink + 'static>) { ... } // ok (*)
```

標記 `(*)` 的行假設 [#24010](https://github.com/rust-lang/rust/issues/24010) 已修復。

#### 模糊的約束

如果 trait 別名中有多個關聯型別具有相同的名稱，則嘗試透過 trait 別名約束該關聯型別會產生靜態錯誤（「模糊的關聯型別」）。例如：

```rust
trait Foo { type Assoc; }
trait Bar { type Assoc; } // same name!

// This works:
trait FooBar1 = Foo<Assoc = String> + Bar<Assoc = i32>;

// This does not work:
trait FooBar2 = Foo + Bar;
fn badness<T: FooBar2<Assoc = String>>() { } // ERROR: ambiguous associated type

// Here are ways to workaround the above error:
fn better1<T: FooBar2 + Foo<Assoc = String>>() { } // (leaves Bar::Assoc unconstrained)
fn better2<T: FooBar2 + Foo<Assoc = String> + Bar<Assoc = i32>>() { } // constrains both
```

## 教學
[teaching]: #teaching

[Trait](https://doc.rust-lang.org/book/traits.html) 顯然是一個重要的先決條件。Trait 別名可以在該章節的末尾介紹。

概念上，*trait 別名*是一種語法捷徑，用於描述一個或多個 trait。本質上，*trait 別名*可在有限的場合中使用：

- 作為*約束*：與 *trait* 完全相同，*trait 別名*可以用來約束型別（型別參數列表、where 子句）
- 作為 *trait 物件*：與 *trait* 相同，*trait 別名*可以用作 *trait 物件*，前提是它符合物件安全性限制（參見上方[語意](#semantics)章節）
- 在 [`impl Trait`](https://github.com/rust-lang/rfcs/blob/master/text/1522-conservative-impl-trait.md) 中使用

應針對以上三種情況分別展示範例：

### 作為約束

```rust
trait StringIterator = Iterator<Item=String>;

fn iterate<SI>(si: SI) where SI: StringIterator {} // used as bound
```

### 作為 trait 物件

```rust
fn iterate_object(si: &StringIterator) {} // used as trait object
```

### 在 `impl Trait` 中使用

```rust
fn string_iterator_debug() -> impl Debug + StringIterator {} // used in an impl Trait
```

如上所示，*trait 別名*可以替換關聯型別。它不必替換所有的關聯型別。在這種情況下，*trait 別名*是不完整的，你必須傳入剩餘的關聯型別。以 [tokio 案例](#second-example-ergonomic-collections-and-scrapping-boilerplate)為例：

```rust
pub trait Service {
  type Request;
  type Response;
  type Error;
  type Future: Future<Item=Self::Response, Error=Self::Error>;
  fn call(&self, req: Self::Request) -> Self::Future;
}

trait HttpService = Service<Request = http::Request, Response = http::Response, Error = http::Error>;

trait MyHttpService = HttpService<Future = MyFuture>; // assume MyFuture exists and fulfills the rules to be used in here
```

## 缺點
[drawbacks]: #drawbacks

- 為語言增加了另一個語法構造。

- `trait TraitAlias = Trait` 語法需要在剖析器中進行前瞻（lookahead），以區分 trait 和 trait 別名。

## 替代方案
[alternatives]: #alternatives

### 我們應該使用 `type` 而非 `trait` 作為關鍵字嗎？

`type Foo = Bar;` 已經建立了一個可作為 trait 物件使用的別名 `Foo`。

如果我們使用 `type` 作為關鍵字，這意味著 `Foo` 也可以用作約束。如果我們如 RFC 本文所提議使用 `trait`，那麼 `type Foo = Bar;` 和 `trait Foo = Bar;` *都*會建立物件型別的別名，但只有後者才能建立可用作約束的別名，這是一個令人困惑的冗餘。

然而，這混淆了型別和 trait 的概念——它們是不同的——並且允許像 `type Foo = Rc<i32> + f32;` 這樣無意義的語法通過剖析。

### 父 trait 與通用 `impl`

可以建立一個衍生自要建立別名的 trait 的新 trait，並提供通用 `impl`：

```rust
trait Foo {}

trait FooFakeAlias: Foo {}

impl<T> Foo for T where T: FooFakeAlias {}
```

這只適用於 trait 物件和 trait 約束。你不能直接實作 `FooFakeAlias`，因為你需要先實作 `Foo`——因此，如果你能實作 `Foo`，你其實不需要 `FooFakeAlias`。

目前對於此處描述的 impl 問題沒有替代方案。

### `ConstraintKinds`

類似於 GHC 的 `ConstraintKinds`，我們可以將整個述詞宣告為具體化的約束列表，而非建立一組父 trait 和述詞的別名。語法大致為 `constraint Foo<T> = T: Bar, Vec<T>: Baz;`，使用方式為 `fn quux<T>(...) where Foo<T> { ... }`（即直接替換）。trait 物件的使用方式尚不明確。

### 僅包含 `where` 子句的語法

目前的 RFC 指定可以只使用 `where` 子句，而將 trait 列表留空：

```rust
trait DebugDefault = where Self: Debug + Default;
```

這是此構造可用的眾多語法之一。替代方案包括：

 * `trait DebugDefault where Self: Debug + Default;`（此方案曾被[考慮但被捨棄](https://github.com/rust-lang/rfcs/pull/1733#issuecomment-257993316)，因為[它看起來](https://github.com/rust-lang/rfcs/pull/1733#issuecomment-258495468)太像新的 trait 定義）
 * `trait DebugDefault = _ where Self: Debug + Default;`（此方案曾被[考慮後移除](https://github.com/rust-lang/rfcs/pull/1733/commits/88d3074957276c7201147fc625f18e0ebcecc1b9#diff-ae27a1a8d977f731e67823349151bed5L116)，因為它[技術上是不必要的](https://github.com/rust-lang/rfcs/pull/1733#issuecomment-284252196)）
 * `trait DebugDefault = Self where Self: Debug + Default;`（與前一案例類似，但未經正式討論）

## 未解決的問題
[unresolved]: #unresolved-questions

### 僅包含生命週期的 trait 別名

這令人困擾。考慮：

```rust
trait Static = 'static;

fn foo<T>(t: T) where T: Static {}
```

這樣的別名是合法的。然而，我對此宣告的實際意義感到擔憂——亦即，使用 `trait` 關鍵字來定義*生命週期*的別名似乎是一個錯誤的設計選擇，而且似乎不太一致。

如果我們選擇另一個關鍵字，例如 `constraint`，我會比較不擔心，而且它會開啟更多可能性——參見上方 `ConstraintKinds` 替代方案的討論。

### 使用 trait 別名時需要重複哪些約束？

[RFC 1927](https://github.com/rust-lang/rfcs/pull/1927) 打算改變 trait 在這方面的規則，而我們可能希望 trait 別名的規則與之相同，以避免混淆。

`constraint` 替代方案可以迴避此問題。

### 在 trait 別名的型別變數宣告中的約束如何處理？

```rust
trait Foo<T: Bar> = PartialEq<T>;
```

`PartialEq` 沒有父 trait `Bar`，但我們透過 trait 別名添加了一個。這樣的功能行為是什麼？一種可能的脫糖（desugaring）為：

```rust
trait Foo<T> = where Self: PartialEq<T>, T: Bar;
```

[Issue 21903](https://github.com/rust-lang/rust/issues/21903) 解釋了型別別名中的相同問題。

**注意：以下提案如何？**

當使用 trait 別名作為約束時，你不能對輸入參數添加額外的約束，如以下所示：

```rust
trait Foo<T: Bar> = PartialEq<T>;
```

此處，`T` 添加了一個 `Bar` 約束。現在考慮：

```rust
trait Bar<T> = PartialEq<T: Bar>;
```

目前，我們對這種情況沒有適當的理解，因為在兩種情況下我們都在添加約束，而我們不知道如何區分*前置條件*和*隱含條件*。也就是說，這個添加的 `Bar` 約束是 `T` 必須滿足才能使 trait 別名成立的約束，還是 trait 別名本身所添加的約束？為了區分，考慮：

```rust
trait BarPrecond<T> where T: Bar = PartialEq<T>;
trait BarImplic<T> = PartialEq<T> where T: Bar;
trait BarImpossible<T> where T: Bar = PartialEq<T> where T: Bar;
```

`BarPrecond` 會要求使用處的程式碼滿足約束，如下所示：

```rust
fn foo<A, T>() where A: BarPrecond<T>, T: Bar {}
```

`BarImplic` 會給予我們 `T: Bar`：

```rust
fn foo<A, T>() where A: BarImplic<T> {
  // T: Bar because given by BarImplic<T>
}
```

`BarImpossible` 不會編譯，因為我們試圖同時對相同的約束表達前置條件和隱含條件。然而，對同一個參數同時擁有前置條件和隱含條件是可能的：

```rust
trait BarBoth<T> where T: Bar = PartialEq<T> where T: Debug;

fn foo<A, T>() where A: BarBoth<T>, T: Bar {
  // T: Debug because given by BarBoth
}
```
