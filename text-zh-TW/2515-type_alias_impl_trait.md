> 本文為 [RFC 2515](https://rust-lang.github.io/rfcs/2515-type_alias_impl_trait.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`type_alias_impl_trait`
- 開始日期：2018-08-03
- RFC PR：[rust-lang/rfcs#2515](https://github.com/rust-lang/rfcs/pull/2515)
- Rust Issue：[rust-lang/rust#63063](https://github.com/rust-lang/rust/issues/63063)

## 摘要
[summary]: #summary

允許型別別名和關聯型別使用 `impl Trait`，取代原型的 `existential type`，作為宣告不透明型別、唯一推斷型別的型別別名和關聯型別的方式。

## 動機
[motivation]: #motivation

[RFC 2071](https://github.com/rust-lang/rfcs/blob/master/text/2071-impl-trait-existential-types.md) 描述了一種定義滿足特定約束的不透明型別的方法（在 RFC 2071 及其他地方稱為*存在型別*）。它保留了該功能確切具體語法的問題，選擇使用佔位語法 `existential type`。自那時起，對於如何以型別推斷（而非存在量化型別）重新表述 `impl Trait` 已經有了更清晰的認識，這也為利用現有且熟悉的 `impl Trait` 語法所提出的具體語法提供了新的動機。

本質上，本 RFC 提議以下語法：

```rust
type Foo = impl Bar;
```

應以與以下語法相同的語意實作：

```rust
existential type Foo: Bar;
```

既作為型別別名的語法，也作為關聯型別的語法，並且移除現有的佔位語法。

此外，本 RFC 提議一種策略，將 `impl Trait` 周圍的術語從存在型別的型別理論術語過渡到型別推斷術語，以降低該功能的認知複雜度。

### 語意論證
目前，每次出現的 `impl Trait` 服務於兩個互補的功能目的。
1. 它定義了一個不透明型別 `T`（即，一個隱藏了精確標識的新型別）滿足（特徵）約束。
2. 它根據出現位置推斷 `T` 的精確型別（必須滿足 `T` 的約束）。

因此，以下程式碼：

```rust
fn foo() -> impl Bar {
    // return some type implementing `Bar`
}
```

在功能上等同於：

```rust
struct __foo_return(/* some inferred type (2) */); // (1)

fn foo() -> __foo_return {
    // return some type implementing `Bar` wrapped in `__foo_return` (3)
}
```

產生的型別 `__foo_return` 不會被暴露：它會從任何有效型別自動建構（如 `(3)` 所示）。

請注意，為了使型別推斷支援引數位置的 `impl Trait`（它可以是多型的，就像泛型參數一樣），這裡使用的推斷實際上是一種更具表達力的型別推斷形式，類似於 ML 風格的 let 多型性。在此，函式型別的推斷可能會產生額外的泛型參數，特別是與引數位置的 `impl Trait` 出現相關的參數。

RFC 2071 提議了一個新的構造，用於宣告行為類似 `impl Trait` 但實際型別不被隱藏的型別（即，暴露上述 `__foo_return` 的方法），以便在函式引數和回傳型別以外的位置（例如，在模組層級）使用這些型別。

如果從存在量化型別的角度來論證 `impl Trait` 的語意，這個新構造是一個合理的解決方案，因為將 `impl Trait` 重新用於此目的會引入與存在量詞作用域的額外不一致性。（更多細節參見[此處](https://varkor.github.io/blog/2018/07/03/existential-types-in-rust.html)。）

然而，如果我們僅使用型別推斷來論證 `impl Trait` 的語意（如上述第 2 點，下文詳述），那麼我們可以一致地將 `impl Trait` 重新用於 `existential type` 的目的，從而實現更統一的語法和更低的學習認知門檻。

這裡，我們定義語法：

```rust
type Foo = impl Bar;
```

來表示一個產生型別的型別別名：

```rust
struct __Foo_alias(/* some inferred type */);
type Foo = __Foo_alias;
```

這在功能上與 `existential type` 完全相同，但與 `impl Trait` 保持一致，因為原始產生的型別在技術上仍然是隱藏的（通過型別別名暴露）。

#### 在函式簽名中為 `impl Trait` 建立別名
請注意，雖然上述型別別名不是上下文相關的，但它可以用來為回傳位置中任何現有的 `impl Trait` 建立別名，因為它所代表的型別是推斷出來的。

```rust
fn foo() -> impl Bar {
    // return some type implementing `Bar`
}
```

可以替換為：

```rust
type Baz = impl Bar;

fn foo() -> Baz {
    // return some type implementing `Bar`
}
```

然而，如果函式是參數化的，可能需要為型別別名新增顯式參數（因為回傳型別在函式泛型參數的作用域內，而型別別名則不在）。

在多個位置使用 `Baz` 會約束所有推斷型別的出現必須相同，就像 `existential type` 一樣。

請注意，我們可以使用 Rust 中已有的功能來描述型別別名語法，而不需要引入任何新的構造。

### 可學習性論證

#### 降低技術和理論複雜度
作為一個相對較近穩定的功能，目前還沒有太多（官方）關於 `impl Trait` 的文件。除了各種 RFC 討論串和內部討論外，`impl Trait` [在一篇部落格文章中有描述](https://blog.rust-lang.org/2018/05/10/Rust-1.26.html)，也在 [Rust 2018 版本指南](https://rust-lang-nursery.github.io/edition-guide/2018/transitioning/traits/impl-trait.html)中有說明。版本指南主要從使用案例的角度直觀地描述 `impl Trait`。不過，它包含以下內容：

> `impl Trait` 在引數位置是全稱的（全稱量化型別）。同時，`impl Trait` 在回傳位置是存在的（存在量化型別）。

[這是不正確的](https://varkor.github.io/blog/2018/07/03/existential-types-in-rust.html#confusion-2-return-position-impl-trait-vs-argument-position-impl-trait)（儘管很微妙）：事實上，引數位置和回傳位置 `impl Trait` 之間的區別在於它們存在量詞的作用域。這種（可以理解的）錯誤非常普遍，而且不止這一個（記錄該功能的人也遺漏了這一點，這表明了圍繞此心智模型的問題）。問題源於對「存在型別」是什麼的理解不足——這完全不令人意外：存在型別是一個技術性的型別理論概念，在型別理論之外並不常見（不像全稱量化型別那樣）。在關於 Rust 中存在型別的討論中，這類混淆是普遍存在的。

在任何不統一 `impl Trait` 在各個位置含義的模型中，這些技術性的解釋可能會出現，因為它們提供了非同質地處理 `impl Trait` 的原始動機。從這個角度來看，從文件和解釋的角度統一 `impl Trait` 的用法是有價值的，這樣這類問題就不會出現。那麼我們就有能力完全從存在量化型別的話題中轉移出來。

#### 自然的語法
在僅用型別推斷（或不太正式的等效解釋）解釋了 `impl Trait` 之後，這裡提出的語法是唯一自然的語法。事實上，在討論這裡的語法時，許多人對這個語法曾經被質疑表示驚訝（通常來自那些從功能行為的直覺來思考 `impl Trait` 的人，而不是從存在型別的角度思考）。

偶爾提出的論點：這個語法使型別別名（或其使用）在某種程度上是上下文相關的，也被上述解釋所解決。事實上，`impl Trait` 型別別名的每次使用都指向同一個型別。這個論點[在**缺點**中進一步詳細闡述和回應](#drawbacks)。

以下章節提供了一個文件風格的 `impl Trait` 入門解釋，為這裡提出的型別別名語法提供論證。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

[改編自 [Rust 2018 版本指南](https://rust-lang-nursery.github.io/edition-guide/2018/transitioning/traits/impl-trait.html#more-details)。]

`impl Trait` 提供了一種指定具有特定約束的未命名具體型別的方式。目前你可以在三個地方使用它（未來版本的 Rust 將會擴展：更多細節參見[追蹤 issue](https://github.com/rust-lang/rust/issues/34511)）：
- 引數位置
- 回傳位置
- 型別別名

```rust
trait Trait {}

// Argument-position
fn foo(arg: impl Trait) {
    // ...
}

// Return-position
fn bar() -> impl Trait {
    // ...
}

// Type alias
type Baz = impl Trait;
```

### `impl Trait` 如何運作？
每當你在三個位置中的任何一個寫下 `impl Trait`，你就是在說你有*某個型別*實作了 `Trait`，但你不想暴露更多的資訊。實作 `Trait` 的具體型別將被隱藏，但你仍然可以把該型別當作它實作了 `Trait` 來使用：呼叫特徵方法等等。

編譯器將推斷具體型別，但其他程式碼將無法利用這一事實。這很容易描述，但根據使用位置的不同，它的表現會略有不同，所以讓我們來看一些範例。

### 引數位置
```rust
trait Trait {}

fn foo(arg: impl Trait) {
    // ...
}
```

這裡，我們表示 `foo` 接受一個型別實作了 `Trait` 的引數，但我們不會確切說明它是什麼。因此，呼叫者可以傳入任何型別的值，只要它實作了 `Trait`。

你可能注意到這聽起來很像泛型參數。事實上，在功能上，在引數位置使用 `impl Trait` 幾乎與泛型參數完全相同。

```rust
fn foo(arg: impl Trait) {
    // ...
}

// is almost the same as:

fn foo<T: Trait>(arg: T) {
    // ...
}
```

唯一的區別是你無法對第一種定義使用 turbo-fish 語法（因為 turbo-fish 語法只適用於顯式泛型參數）。因此，值得注意的是，在 `impl Trait` 和泛型參數之間切換可能會對你的程式碼使用者構成破壞性變更。

### 回傳位置
```rust
trait Trait {}

impl Trait for i32 {}

fn bar() -> impl Trait {
    5
}
```

使用 `impl Trait` 作為回傳型別更加有用，因為它使我們能夠做到以前做不到的事情。在這個範例中，`bar` 回傳某個未指定的型別：它只聲明該型別實作了 `Trait`。在函式內部，我們可以回傳任何符合的型別，但從呼叫者的角度來看，他們只知道該型別實作了該特徵。

這對兩件事特別有用：
- 隱藏（可能複雜的）實作細節
- 指向以前無法命名的型別，例如閉包

[在此，我們也會提供一個更實用的範例，如 [Rust 2018 版本指南](https://rust-lang-nursery.github.io/edition-guide/2018/transitioning/traits/impl-trait.html#impl-trait-and-closures)。]

### 型別別名
```rust
trait Trait {}

type Baz = impl Trait;
```

`impl Trait` 型別別名對於宣告受特徵約束但具體型別應作為隱藏實作細節的型別很有用。我們可以用它來代替前面範例中回傳位置的 `impl Trait`。

```rust
trait Trait {}

type Baz = impl Trait;

// The same as `fn bar() -> impl Baz`
fn bar() -> Baz {
    // ...
}
```

然而，如果我們在多個位置使用 `Baz`，我們就約束了 `Baz` 所指向的具體型別必須相同，因此我們得到一個我們知道在所有地方都相同且滿足特定約束的型別，但其具體型別是隱藏的。這在你想隱藏實作細節的函式庫中很有用。

```rust
trait Trait {}

type Baz = impl Trait;

impl Trait for u8 {}

fn foo() -> Baz {
    let x: u8;
    // ...
    x
}

fn bar(x: Baz, y: Baz) {
    // ...
}

struct Foo {
    a: Baz,
    b: (Baz, Baz),
}
```

在這個範例中，`Baz` 所指向的具體型別保證在 `Baz` 出現的任何地方都相同。

請注意，使用 `Baz` 作為引數型別與引數位置的 `impl Trait` 是*不同的*，因為 `Baz` 指向一個唯一的型別，而引數位置 `impl Trait` 的具體型別由呼叫者決定。

```rust
trait Trait {}

type Baz = impl Trait;

fn foo(x: Baz) {
    // ...
}

// is *not* the same as:

fn foo(x: impl Trait) {
    // ...
}
```

就像任何其他型別別名一樣，我們可以使用 `impl Trait` 來指定特徵的關聯型別，如以下範例所示。

```rust
trait Trait {
    type Assoc;
}

struct Foo {}

impl Trait for Foo {
    type Assoc = impl Debug;
}
```

這裡，任何使用 `Foo` 的程式碼都知道 `Foo::Assoc` 實作了 `Debug`，但不知道它的具體型別。

[最終，我們也會描述 `impl Trait` 在 `let`、`const` 和 `static` 綁定中的使用，但由於它們尚未實作且功能與回傳型別 `impl Trait` 相同，因此此處未包含。]

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

自 RFC 2071 被接受以來，`existential type` 的初始實作[已經完成](https://github.com/rust-lang/rust/pull/52024)。本 RFC 會將 `existential type` 的語法從：

```rust
existential type Foo: Bar;
```

替換為：

```rust
type Foo = impl Bar;
```

此外，現在允許在型別別名或關聯型別中出現多個 `impl Trait`，其中每個出現都被脫糖為一個單獨的推斷型別。例如，以下別名：

```rust
type Foo = Arc<impl Iterator<Item = impl Debug>>;
```

會被脫糖為等同於：

```rust
existential type _0: Debug;
existential type _1: Iterator<Item = _0>;
type Foo = Arc<_1>;
```

此外，在記錄 `impl Trait` 時，對該功能的解釋將避免型別理論術語（特別是「存在型別」），而偏好使用型別推斷的語言（如果確實需要任何技術性描述的話）。

`impl Trait` 型別別名可以像任何其他型別別名一樣包含泛型參數。型別別名必須包含與其具體型別相同的型別參數，除了在作用域中隱式捕獲的那些（詳見 [RFC 2071](https://github.com/rust-lang/rfcs/blob/master/text/2071-impl-trait-existential-types.md)）。

```rust
// `impl Trait` type aliases may contain type parameters...
#[derive(Debug)]
struct DebugWrapper<T: Debug>(T);

type Foo<T> = impl Debug;

fn get_foo<T: Debug>(x: T) -> Foo<T> { DebugWrapper(x) }

// ...and lifetime parameters (and so on).
#[derive(Debug)]
struct UnitRefWrapper<'a>(&'a ());

type Bar<'a> = impl Debug;

fn get_bar<'a>(y: &'a ()) -> Bar<'a> { UnitRefWrapper(y) }
```

## 缺點
[drawbacks]: #drawbacks

這個功能已經在佔位語法下被接受，因此不這樣做的唯一理由是從人體工學和一致性的角度選擇了另一種更好的語法。

關於此處提議的型別別名語法有一個經常在討論中被提出的批評，涉及引用透明性。

考慮以下程式碼：

```rust
fn foo() -> impl Trait { /* ... */ }
fn bar() -> impl Trait { /* ... */ }
```

一個之前沒有接觸過 `impl Trait` 的使用者可能會認為兩個函式的回傳型別是相同的（因為語法上它們是相同的）。然而，因為每次出現的 `impl Trait` 都定義了一個新型別，所以回傳型別可能是不同的。

這是 `impl Trait`（以及任何其他根據上下文決定型別的語法）固有的問題，因此 `impl Trait` 型別別名也有相同的注意事項。

一個不了解 `impl Trait` 行為的使用者可能會嘗試將這個範例重構為以下形式：

```rust
type SharedImplTrait = impl Trait;

fn foo() -> SharedImplTrait { /* ... */ }
fn bar() -> SharedImplTrait { /* ... */ }
```

這顯然與使用者的意圖不同，因為這裡 `SharedImplTrait` 被推斷為一個單一型別，由 `foo` 和 `bar` 共享。

然而，這個問題特別在於 `impl Trait` 的行為，而不是型別別名，型別別名的行為並未改變。特別注意，在本 RFC 之後，對於任何型別別名：

```rust
type Alias = /* ... */;
```

`Alias` 的所有使用仍然指向同一個唯一型別。潛在的混淆在於所有的 `impl Trait` 使用是否指向同一個唯一型別（當然，答案是否定的）。

對引數或回傳位置 `impl Trait` 本質的誤解，可能會導致對型別別名中 `impl Trait` 角色的類似混淆，反之亦然。通過清楚地教授 `impl Trait` 的行為，我們應該能夠消除大部分這些概念上的困難。

由於我們將一致地教授 `impl Trait`（即同時教授引數位置、回傳位置和型別別名的 `impl Trait`），已經理解 `impl Trait` 的使用者不太可能對 `impl Trait` 型別別名感到困惑。（而且，參考文件中的範例將清楚地說明這一點。）

## 理由和替代方案
[rationale-and-alternatives]: #rationale-and-alternatives
這裡提出的型別別名語法的論證歸結為兩個關鍵動機：
- 一致性
- 最小性

理想情況下，語言應該提供盡可能小的表面積。新的關鍵字或構造會增加語言的認知複雜度，要求使用者查閱更多概念或閱讀更大的指南來理解他們閱讀和想要撰寫的程式碼。如果可以在現有語法和概念中為語言添加新的能力，這通常會增加內聚性。

這裡提出的語法是現有 `impl Trait` 語法的自然延伸，我們認為，如果使用者在看到引數位置和回傳位置的 `impl Trait` 之後遇到它，其含義將立即明瞭。另一方面，新的關鍵字或語法將要求使用者進一步調查並引發更多問題：
- 「為什麼我不能在這裡使用 `impl Trait`？」
- 「`impl Trait` 和 X 之間有什麼區別？」

使用不同的語法，然後試圖論證 `impl Trait` 和某個新功能之間的差異，似乎很可能會引導到關於存在型別的對話中，而這幾乎總是對理解沒有幫助的。

`type Foo = impl Bar;` 還有一個額外的好處，就是它很容易搜尋，並且可以與 `impl Trait` 的其他用法的文件一起出現。

`existential type` 語法的目的是作為佔位符，所以我們最終需要為這個功能選擇一個語法。為什麼這是最佳語法（考慮到 Rust 中現有的語法）的論證已包含在整個 RFC 中。

其他常見的替代方案是：
- `type Foo: Bar;`，這與關聯型別存在完全且令人困惑的不一致性。雖然表面上它們可以看起來類似於存在型別，因為它們是「某個型別存在[將被提供]」的宣告，但它們與型別參數更為相關（型別參數也宣告「某個型別存在將被提供」），儘管是具有 [Haskell 風格函式相依性](https://wiki.haskell.org/Functional_dependencies)的型別參數。這肯定會導致混淆，因為使用者會疑惑為什麼兩個語法完全相同的功能最終行為如此不同。
- 某些其他新語法，用於宣告一個行為方式與 `existential type` 相同的新型別。雖然新語法不會不一致，但它不會是最小的，因為我們可以使用現有語法（`impl Trait`）來實現該功能。更重要的是，如果這裡提出的語法*沒有*與這個新語法一起新增，這將導致與 `impl Trait` 的不一致性。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無
