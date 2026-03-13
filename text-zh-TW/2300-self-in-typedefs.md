> 本文為 [RFC 2300](https://rust-lang.github.io/rfcs/2300-self-in-typedefs.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `self_in_typedefs`
- Start Date: 2018-01-17
- RFC PR: [rust-lang/rfcs#2300](https://github.com/rust-lang/rfcs/pull/2300)
- Rust Issue: [rust-lang/rust#49303](https://github.com/rust-lang/rust/issues/49303)

## 摘要
[summary]: #summary

特殊識別符 `Self` 現在可以在 `struct`、`enum` 和 `union` 型別定義中使用。一個簡單的 `struct` 範例如下：

```rust
enum List<T>
where
    Self: PartialOrd<Self> // <-- 注意這裡使用 `Self` 而非 `List<T>`
{
    Nil,
    Cons(T, Box<Self>) // <-- 還有這裡。
}
```

## 動機
[motivation]: #motivation

### 消除例外情況，讓語言更一致

上下文識別符 `Self` 已經可以在型別上下文中使用，例如定義某個型別的關聯型別，以及 `impl` 中的泛型參數：

```rust
trait Foo<T = Self> {
    type Bar;

    fn wibble<U>() where Self: Sized;
}

struct Quux;

impl Foo<Self> for Quux {
    type Bar = Self;

    fn wibble<U>() where Self: Sized {}
}
```

但目前在型別定義的欄位和 `where` 子句中都無法這樣使用。這使得語言在型別位置的允許規則上不如預期地一致。

### 最小驚訝原則

無論是語言新手還是資深使用者，都合理地認為在型別定義中使用 `Self` 應該是可行的。使用者可能產生這種預期，是因為 `Self` 在其他需要型別的地方已經可以運作。如果使用者嘗試在今天使用 `Self`，就會失敗，打破使用者對語言語意的直覺。避免這種挫折感可以減少新手在使用語言時遇到的摩擦，也讓社群能夠將精力集中在更重要的問題上。

### 透過更小的編輯距離提升人機工程學

當你有包含許多變體和泛型型別的複雜遞迴 `enum`，並且想要重新命名型別參數或型別本身時，如果不需要修改變體欄位中提及該型別的地方，就能讓重命名和重構工作更容易。IDE 在某種程度上可以協助處理這件事，但你不一定總是有這樣的 IDE。即便有，使用 `Self` 的可讀性也優於在變體和欄位中重複型別名稱，因為它是一個可以特別醒目標示的視覺提示。

### 鼓勵使用描述性名稱的型別、型別變數以及更泛型的程式碼

讓型別定義中使用更長的型別名稱和更多泛型參數變得更簡單、更符合人機工程學，也可以鼓勵對型別和型別變數使用更具描述性的識別符，並鼓勵整體上寫出更多泛型程式碼。

## 指引級說明
[guide-level-explanation]: #guide-level-explanation

[An Obligatory Public Service Announcement]: http://cglab.ca/~abeinges/blah/too-many-lists/book/#an-obligatory-public-service-announcement

> [必要的公共服務公告][An Obligatory Public Service Announcement]：閱讀本 RFC 時，請記住這些串列只是範例。
> **請務必考慮是否真的需要使用鏈結串列！**

我們將透過幾個範例來說明在本 RFC 下可以做什麼，以及不能做什麼。

### 簡單範例

讓我們來看一個簡單的 `u8` cons 串列。在本 RFC 之前，你必須這樣寫：

```rust
enum U8List {
    Nil,
    Cons(u8, Box<U8List>)
}
```

但有了本 RFC，你現在可以改寫成：

```rust
enum U8List {
    Nil,
    Cons(u8, Box<Self>) // <-- 注意這裡的 'Self'
}
```

如果你在沒有本 RFC 的情況下使用 `Self` 來寫這個範例，編譯器會回應：

```
error[E0411]: cannot find type `Self` in this scope
 --> src/main.rs:3:18
  |
3 |     Cons(u8, Box<Self>) // <-- Notice 'Self' here
  |                  ^^^^ `Self` is only available in traits and impls
```

有了本 RFC，編譯器就不會再這樣回應了。

這種使用 `Self` 的新寫法，可以視為字面上展開（desugar）為前面範例的寫法。這也適用於遞迴的泛型型別（非零元型別建構器）。

### 帶有泛型型別參數

繼續以 cons 串列為例，讓我們看看如何用本 RFC 重寫經典的鏈結串列範例。

我們從以下開始：

```rust
enum List<T> {
    Nil,
    Cons(T, Box<List<T>>)
}
```

有了本 RFC，上面的程式碼可以重寫為：

```rust
enum List<T> {
    Nil,
    Cons(T, Box<Self>) // <-- 注意這裡的 'Self'
}
```

特別注意我們對 `U8List` 和 `List<T>` 都只使用了 `Self`。這適用於任意數量參數的型別，包括有生命週期參數化的型別。

### 帶有生命週期的範例

以下的 cons 串列可以看到一個例子：

```rust
enum StackList<'a, T: 'a> {
    Nil,
    Cons(T, &'a StackList<'a, T>)
}
```

用本 RFC 重寫為：

```rust
enum StackList<'a, T: 'a> {
    Nil,
    Cons(T, &'a Self) // <-- 依然只使用 'Self'
}
```

### 結構體與聯合體

你也可以在 `struct` 中使用 `Self`，例如：

```rust
struct NonEmptyList<T> {
    head: T,
    tail: Option<Box<NonEmptyList<T>>>,
}
```

用本 RFC 寫成：

```rust
struct NonEmptyList<T> {
    head: T,
    tail: Option<Box<Self>>,
}
```

這同樣適用於 `union`。

### `where` 子句

在今天的 Rust 中，可以定義這樣的型別：

```rust
struct Foo<T>
where
    Foo<T>: SomeTrait
{
    // 一些欄位..
}
```

並且透過一些 `impl`：

```rust
trait SomeTrait { ... }

impl SomeTrait for Foo<u32> { ... }
impl SomeTrait for Foo<String> { ... }
```

這個慣用寫法限制了型別參數 `T` 的可用型別，同時避免定義一個用來約束 `T` 的輔助 trait `Auxiliary`，就像：

```rust
struct Foo<T: Auxiliary> {
    // 一些欄位..
}
```

你也可以在 `where` 子句的約束右側使用該型別，例如：

```rust
struct Bar<T>
where
    T: PartialEq<Bar<T>>
{
    // 一些欄位..
}
```

有了本 RFC，你現在可以將 `Foo<T>` 和 `Bar<T>` 重新定義為：

```rust
struct Foo<T>
where
    Self: SomeTrait // <-- 注意 `Self`！
{
    // 一些欄位..
}

struct Bar<T>
where
    T: PartialEq<Self> // <-- 注意 `Self`！
{
    // 一些欄位..
}
```

這使得涉及 `Self` 的約束更加清晰。

### `Self` **不能**使用的情況

考慮以下小型表達式語言：

```rust
trait Ty { type Repr: ::std::fmt::Debug; }

#[derive(Debug)]
struct Int;
impl Ty for Int { type Repr = usize; }

#[derive(Debug)]
struct Bool;
impl Ty for Bool { type Repr = bool; }

#[derive(Debug)]
enum Expr<T: Ty> {
    Lit(T::Repr),
    Add(Box<Expr<Int>>, Box<Expr<Int>>),
    If(Box<Expr<Bool>>, Box<Expr<T>>, Box<Expr<T>>),
}

fn main() {
    let expr: Expr<Int> =
        Expr::If(
            Box::new(Expr::Lit(true)),
            Box::new(Expr::Lit(1)),
            Box::new(Expr::Add(
                Box::new(Expr::Lit(1)),
                Box::new(Expr::Lit(1))
            ))
        );
    println!("{:#?}", expr);
}
```

你可能會想用這種寫法：

```rust
#[derive(Debug)]
enum Expr<T: Ty> {
    Lit(T::Repr),
    Add(Box<Self>, Box<Self>),
    If(Box<Self>, Box<Self>, Box<Self>),
}
```

但這樣你改變了 `Expr` 的語意定義。語意改變的原因在於，在這個上下文中 `Self` 並不等同於 `Expr<Int>` 或 `Expr<Bool>`。編譯器在展開此上下文中的 `Self` 時，會直接將 `Self` 替換為它在 `Expr<T: Ty>` 中看到的內容（移除所有約束）。

你最多可以透過將 `Expr<T>` 的定義改為以下方式來使用 `Self`：

```rust
#[derive(Debug)]
enum Expr<T: Ty> {
    Lit(T::Repr),
    Add(Box<Expr<Int>>, Box<Expr<Int>>),
    If(Box<Expr<Bool>>, Box<Self>, Box<Self>),
}
```

### 無限大小的型別

考慮以下範例：

```rust
enum List<T> {
    Nil,
    Cons(T, List<T>)
}
```

如果今天嘗試編譯它，編譯器會回應：

```
error[E0072]: recursive type `List` has infinite size
 --> src/main.rs:1:1
  |
1 | enum List<T> {
  | ^^^^^^^^^^^^ recursive type has infinite size
2 |     Nil,
3 |     Cons(T, List<T>)
  |             -------- recursive without indirection
  |
  = help: insert indirection (e.g., a `Box`, `Rc`, or `&`) at some point to make `List` representable
```

如果我們使用本 RFC 引入的語法：

```rust
enum List<T> {
    Nil,
    Cons(T, Self)
}
```

仍然會得到錯誤，因為[構造無限大小的型別在根本上是不可能的][E0072]。但錯誤訊息會使用你所寫的 `Self` 而非 `List<T>`，如下所示：

[E0072]: https://doc.rust-lang.org/error-index.html#E0072

```
error[E0072]: recursive type `List` has infinite size
 --> src/main.rs:1:1
  |
1 | enum List<T> {
  | ^^^^^^^^^^^^ recursive type has infinite size
2 |     Nil,
3 |     Cons(T, Self)
  |             ----- recursive without indirection
  |
  = help: insert indirection (e.g., a `Box`, `Rc`, or `&`) at some point to make `List` representable
```

### 教授本 RFC 的內容

[LRWETMLL]: http://cglab.ca/~abeinges/blah/too-many-lists/book/first-layout.html

在談論和教授 Rust 中的遞迴型別時，由於現在可以使用 `Self`，應該在介紹這些型別的同時一併教授在此上下文中使用 `Self` 的能力。可以引入這一點的範例之一是 [*《Learning Rust With Entirely Too Many Linked Lists》*指南][LRWETMLL]。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

識別符 `Self` 現在可以在 `struct`、`union` 的欄位以及 `enum` 的變體中的型別上下文中使用。識別符 `Self` 也可以作為 `where` 子句中約束的左側，以及 `where` 子句右側 trait 約束的型別引數。

### 展開（Desugaring）

當編譯器在上述位置的型別上下文中遇到 `Self` 時，會將其替換為型別定義的標頭，但事先移除泛型參數上的所有約束。

舉例來說，以下的 cons 串列：

```rust
enum StackList<'a, T: 'a + InterestingTrait> {
    Nil,
    Cons(T, &'a Self)
}
```

展開為：

```rust
enum StackList<'a, T: 'a + InterestingTrait> {
    Nil,
    Cons(T, &'a StackList<'a, T>)
}
```

特別注意，原始碼**不會**展開為：

```rust
enum StackList<'a, T: 'a + InterestingTrait> {
    Nil,
    Cons(T, &'a StackList<'a, T: 'a + InterestingTrait>)
}
```

`where` 約束中 `Self` 的範例為：

```rust
struct Foo<T>
where
    Self: PartialEq<Self>
{
    // 一些欄位..
}
```

展開為：

```rust
struct Foo<T>
where
    Foo<T>: PartialEq<Foo<T>>
{
    // 一些欄位..
}
```

[RFC 2102]: https://github.com/rust-lang/rfcs/pull/2102

### 與 [RFC 2102] 的關係以及 `Self` 所指的對象

需要注意的是，`Self` 永遠指向頂層型別，而不是內部未命名的 `struct` 或 `union`，因為那些是未命名的。具體來說，*Self 永遠應用於最內層可命名的型別*。在型別定義中，這等價於：*Self 永遠應用於頂層型別*。

### 錯誤訊息

當使用 `Self` 來建構無限型別時，例如：

```rust
enum List<T> {
    Nil,
    Cons(T, Self)
}
```

編譯器會發出 `E0072` 錯誤：

```
error[E0072]: recursive type `List` has infinite size
 --> src/main.rs:1:1
  |
1 | enum List<T> {
  | ^^^^^^^^^^^^ recursive type has infinite size
2 |     Nil,
3 |     Cons(T, Self)
  |             ----- recursive without indirection
  |
  = help: insert indirection (e.g., a `Box`, `Rc`, or `&`) at some point to make `List` representable
```

特別注意第 `3` 行使用的是 `Self` 而非 `List<T>`。

### 與其他 RFC 的關係

本 RFC 擴展了 [RFC 593] 和 [RFC 1647] 關於關鍵字 `Self` 允許使用位置的規定。

[RFC 593]: 0593-forbid-Self-definitions.md
[RFC 1647]: 1647-allow-self-in-where-clauses.md

## 缺點
[drawbacks]: #drawbacks

有些人可能會認為我們不應該有多種方式做同一件事，並且這引入了新語法，從而使表層語言更加複雜。然而，本 RFC 同樣可以說是簡化了表層語言，因為它消除了例外情況，尤其是在使用者的心智模型中。

在型別定義中使用 `Self` 會讓在 AST 中搜尋某個模式出現的所有位置變得更困難。

## 理由與替代方案
[alternatives]: #alternatives

這個特定設計的理由很直接——使用其他關鍵字將是不經濟的、令人困惑的且不一致的。

### `Self` 所指對象的一致性

如同在[參考級說明][reference-level-explanation]中所解釋的，我們說：
> *Self 永遠應用於最內層可命名的型別*。

我們透過檢視幾個不同情況及其共同點來得出這個結論。

#### 現行 Rust - `impl` 中的遮蔽

首先，讓我們看看 `impl` 中的遮蔽（shadowing）。

```rust
fn main() { Foo {}.foo(); }

#[derive(Debug)]
struct Foo;

impl Foo {
    fn foo(&self) {
        // 印出 "Foo"，即最內層型別。
        println!("{:?}", Self {});

        #[derive(Debug)]
        struct Bar;

        impl Bar {
            fn bar(&self) {
                // 印出 "Bar"，在此上下文中同樣是最內層型別。
                println!("{:?}", Self {});
            }
        }
        Bar {}.bar();
    }
}
```

讓我們也考慮 trait impl 而非固有 impl：

```rust
impl Trait for Foo {
    fn foo(&self) {
        impl Trait for Bar {
            // Self 在這裡被遮蔽了...
        }
    }
}
```

我們可以看到結論在兩個範例中都成立。

#### 與 [RFC 2102] 的關係

讓我們考慮 [RFC 2102] 中的一個修改範例：

```rust
#[repr(C)]
struct S {
    a: u32,
    _: union {
        b: Box<Self>,
        c: f32,
    },
    d: u64,
}
```

在這個範例中，內部 union 是無法命名的，因此 `Self` 指向唯一可命名的引入型別 `S`。所以結論成立。

#### `impl` 內部的型別定義

如果未來我們決定允許在 `impl` 內部定義型別，例如：

```rust
impl Trait for Foo {
    struct Bar {
        head: u8,
        tail: Option<Box<Self>>,
    }
}
```

作為以下語法的語法糖：

```rust
enum _Bar {
    head: u8,
    tail: Option<Box<Self>>,
}
impl Trait for Foo {
    type Bar = _Bar;
}
```

在展開後的範例中，我們可以看到 `Self` 唯一可能的意義是指向 `_Bar` 而非 `Foo`。為了與展開形式保持一致，語法糖變體應該具有相同的意義，因此 `Self` 在那裡指向 `Bar`。

現在讓我們考慮另一種可能的語法：

```rust
impl Trait for Foo {
    type Bar = struct /* 這裡沒有識別符 */ {
        outer: Option<Box<Self>>,
        inner: Option<Box<Self::Item>>,
    }
}
```

特別注意這裡在關鍵字 `struct` 後面沒有識別符。因此，合理地說，賦值給關聯型別 `Bar` 的這個 `struct` 不能直接以 `Bar` 命名。相反，使用者必須用 `Self::Bar` 來限定 `Bar`。有鑑於此，我們得出以下解讀：

```rust
impl Trait for Foo {
    type Bar = struct /* 這裡沒有識別符 */ {
        outer: Option<Box<Foo>>,
        inner: Option<Box<Foo::Bar>>,
    }
}
```

#### 結論

我們現在已經檢視了幾個情況，並看到 `Self` 的意義在所有情況中確實是一致的，也與今天 Rust 中的意義一致。

### 什麼都不做

本 RFC 所提議的變更的一個替代方案是根本不實作這些變更。然而，這樣做的缺點是無法提升人機工程學，並使語言的一致性低於本可達到的水準。不改善這裡的人機工程學在處理有長名稱和/或多個泛型參數的「遞迴」型別時可能特別成問題，也可能鼓勵開發者使用描述性較差的型別名稱，並讓程式碼的泛型化程度低於應有的水準。

### 內部作用域型別別名

另一個替代方案是允許使用者在型別定義內部指定型別別名，並使用該定義中指定的任何泛型參數。例如：

```rust
enum Tree<T> {
    type S = Box<Tree<T>>;

    Nil,
    Node(T, S, S),
}
```

而非：

```rust
enum Tree<T> {
    Nil,
    Node(T, Box<Self>, Box<Self>),
}
```

[generic associated types]: https://github.com/rust-lang/rfcs/blob/master/text/1598-generic_associated_types.md

在處理*[泛型關聯型別][generic associated types]（GATs）*時，我們可以寫成：

```rust
enum Tree<T, P: PointerFamily> {
    type S = P::Pointer<Tree<T>>;

    Nil,
    Node(T, S, S),
}
```

而非：

```rust
enum Tree<T, P: PointerFamily> {
    Nil,
    Node(T, P::Pointer<Tree<T>>, P::Pointer<Tree<T>>),
}
```

如我們所見，這種方法和替代方案相比本 RFC 所提議的更為靈活，特別是在 GATs 的情況下。然而，這個替代方案需要引入和教授更多概念，相比之下本 RFC 更多地建立在使用者已有的知識基礎上。在過去，混合使用 `;` 和 `,` 也曾引起爭議。這個替代方案也帶來了一些問題，例如型別別名是否應該允許在變體之前或之後。

對於更簡單的情況，例如第一個樹的範例，使用 `Self` 也更具可讀性，因為它是一個特殊構造，可以以更醒目的方式進行語法高亮。此外，雖然有些使用者預期 `Self` 已經可以運作（如[動機][motivation]中所討論的），但據本 RFC 作者所知，還沒有人提出對這個替代方案已經可以運作的預期。

此外，內部作用域型別別名在語法上如何與 `where` 約束配合也不清楚。

嚴格來說，這個特定的替代方案與本 RFC 並不衝突，因為兩者在技術上都可以支援。這個替代方案應該被視為有趣的未來工作，但目前更傾向於採用更保守的方法。

## 未解決的問題
[unresolved]: #unresolved-questions

+ 如果我們允許在 impl 中直接宣告型別（例如作為關聯型別的值），這種語法會產生歧義。我們是否希望支援這種情況？如果是的話，應如何一致地解決歧義？在理由部分討論了一種**可能**的解讀和一致解決歧義的方式。
