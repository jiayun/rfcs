> 本文為 [RFC 2089](https://rust-lang.github.io/rfcs/2089-implied-bounds.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `implied_bounds`
- Start Date: 2017-07-28
- RFC PR: [rust-lang/rfcs#2089](https://github.com/rust-lang/rfcs/pull/2089)
- Rust Issue: [rust-lang/rust#44491](https://github.com/rust-lang/rust/issues/44491)

## 摘要
[summary]: #summary

消除函式和實作上「多餘」的約束，這些約束可以從輸入型別和其他 trait 約束中推導而來。例如，在以下簡單程式中，impl 將不再需要約束，因為它可以從 `Foo<T>` 型別推導出來：

```rust
struct Foo<T: Debug> { .. }
impl<T: Debug> Foo<T> {
  //    ^^^^^ this bound is redundant
  ...
}
```
因此，只需撰寫 `impl<T> Foo<T> { ... }` 即可。我們目前支援生命週期約束、超 trait 和投影的隱含約束。我們提議將此擴展到 trait 和型別上的所有 where 子句，如同先前在[此處][niko]討論的內容。

## 動機
[motivation]: #motivation

### 型別

讓我們取一個標準函式庫中 trait 約束實際上是在型別上表達的範例 (註1)。
```rust
pub enum Cow<'a, B: ?Sized + 'a>
    where B: ToOwned
{
    Borrowed(&'a B),
    Owned(<B as ToOwned>::Owned),
}
```
`ToOwned` 約束必須到處攜帶：
```rust
impl<'a, B: ?Sized> Cow<'a, B>
    where B: ToOwned
{
    ...
}

impl<'a, B: ?Sized> Clone for Cow<'a, B>
    where B: ToOwned
{
    ...
}

impl<'a, B: ?Sized> Eq for Cow<'a, B: Eq>
    where B: ToOwned
{
    ...
}
```
即使你實際上並不在意 `ToOwned` 所隱含的語意：
```rust
    fn panic_if_not_borrowed<'a, B>(cow: Cow<'a, B>) -> &'a B
//      where B: ToOwned
    {
        match cow {
            Cow::Borrowed(b) => b,
            Cow::Owned(_) => panic!(),
        }
    }
//  ^ the trait `std::borrow::ToOwned` is not implemented for `B`
```
然而我們知道的是，如果 `Cow<'a, B>` 是良構的（well-formed），那麼 `B` *必須* 實作 `ToOwned`。我們會說這樣的約束是由 `Cow<'a, B>` 的良構性所*隱含*的。

目前，impl 和函式必須證明它們的引數是良構的。在本提案下，它們會*假設*引數是良構的，將證明良構性的責任留給呼叫者。因此我們可以在前面的範例中移除 `B: ToOwned` 約束。

除了減少重複的約束之外，這也能更清楚地區分一個型別需要哪些約束才能良構，以及一個 `fn` 或 `impl` 實際上還需要哪些額外約束：

```rust
struct Set<K> where K: Hash + Eq { ... }

fn only_clonable_set<K: Hash + Eq + Clone>(set: Set<K>) { ... }

// VS

fn only_clonable_set<K: Clone>(set: Set<K>) { ... }
```

此外，我們已經支援型別上的隱含生命週期約束：
```rust
pub struct DebugStruct<'a, 'b> where 'b: 'a {
    fmt: &'a mut fmt::Formatter<'b>,
    ...
}

pub fn debug_struct_new<'a, 'b>(fmt: &'a mut fmt::Formatter<'b>, name: &str) -> DebugStruct<'a, 'b>
//  where 'b: 'a
//  ^^^^^^^^^^^^  this is not needed
{
    /* inside here: assume that `'b: 'a` */
}
```
本 RFC 提議將這類邏輯擴展到超越這些特殊情況，並統一地用於 trait 約束和生命週期約束。

註1：實際上標準函式庫中只有少數型別有約束，例如 `HashSet<T>` 沒有在型別宣告上放 `T: Hash + Eq`，而是放在 impl 宣告上。是否應該偏好在型別或 impl 上放約束是相關的議題，但超出本 RFC 的範圍。

### Trait

Trait 目前也支援某些形式的隱含約束，即超 trait 約束：
```rust
// Equivalent to `trait Foo where Self: From<Bar>`.
trait Foo: From<Bar> { }

pub fn from_bar<T: Foo>(bar: Bar) -> T {
    // `T: From<Bar>` is implied by `T: Foo`.
    T::from(bar)
}
```
以及投影上的約束：
```rust
// Equivalent to `trait Foo where Self::Item: Eq`.
trait Foo {
    type Item: Eq;
}

fn only_eq<T: Eq>() { }

fn foo<T: Foo>() {
    // `T::Item: Eq` is implied by `T: Foo`.
    only_eq::<T::Item>()
}
```
然而，以下範例無法編譯：
```rust
    trait Foo<U> where U: Eq { }

    fn only_eq<U: Eq>() { }

    fn foo<U, T: Foo<U>>() {
        only_eq::<U>()
    }
//  ^ the trait `std::cmp::Eq` is not implemented for `U`
```
我們同樣提議統一支援 trait 定義上所有 where 子句的隱含約束。

## 使用者指南
[guide]: #guide

當你在型別上宣告約束時，只要該型別出現在簽名或 impl 標頭中，你就不需要在撰寫 impl 和函式時重複這些約束：
```rust
struct Set<T> where T: Hash + Eq {
    ...
}

impl<T> Set<T> {
    // You can rely on the fact that `T: Hash + Eq` inside here.
    ...
}

impl<T> Clone for Set<T> where T: Clone {
    // Same here, and you can also rely on the `T: Clone` bound of course.
    ...
}

fn only_eq<U: Eq>() { }

fn use_my_set<T>(arg: Set<T>) {
    // We know that `T: Eq` because we have a `Set<T>` as an argument, and there already is a
    // `T: Eq` bound on the declaration of `Set`.
    only_eq::<T>();
}

// This also works for the return type: no need to repeat bounds.
fn return_a_set<T>() -> Set<T> {
    Set::new()
}
```

生命週期約束也受支援（這在今天已經是如此）：
```rust
struct MyStruct<'a, 'b> where 'b: 'a {
    reference: &'a &'b i32,
}

fn use_my_struct<'a, 'b>(arg: MyStruct<'a, 'b>) {
    // No need to repeat `where 'b: 'a`, it is assumed.
}
```

然而，如果型別沒有出現在函式簽名或 impl 標頭中，你仍然需要明確撰寫約束：
```rust
// `Set<T>` does not appear in the fn signature: we need to explicitly write the bounds.
fn declare_a_set<T: Hash + Eq>() {
    let set = Set::<T>::new();
}
```

同樣地，只要你知道 trait 參考成立，你就不需要重複寫在 trait 宣告上的約束：
```rust
trait Foo where Bar: Into<Self> {
    ...
}

fn into_foo<T: Foo>(bar: Bar) -> T {
    // We know that `T: Foo` holds so given the trait declaration, we know that `Bar: Into<T>`.
    bar.into()
}
```

注意這是可傳遞的：
```rust
trait Foo { }
trait Bar where Self: Foo { }
trait Baz where Self: Bar { }

fn only_foo<T: Foo>() { }

fn use_baz<T: Baz>() {
    // We know that `T: Baz`, hence we know that `T: Bar`, hence we know that `T: Foo`.
    only_foo::<T>()
}
```

這也適用於關聯型別上的約束：
```rust
trait Foo {
    type Item: Debug;
}

fn debug_foo<U, T: Foo<Item = U>>(arg: U) {
    // We know that `<T as Foo>::Item` implements `Debug` because of the trait declaration.
    // Moreover, we know that `<T as Foo>::Item` is `U`.
    // Hence, we know that `U` implements `Debug`.
    println!("{:?}", arg);

    /* do something else with `T` and `U`... */
}
```

## 參考級說明
[reference]: #reference

這是完整的詳細設計，你可能不需要閱讀所有內容。這個設計在某種程度上已經在 [Chalk](https://github.com/nikomatsakis/chalk) 上進行了實驗。目前的設計是由 issue [#12] 所驅動的，閱讀它有助於理解為什麼我們*需要*如下所述地展開 where 子句。

我們將使用 [RFC 1214] 的文法來詳述規則：
```
T = scalar (i32, u32, ...)              // Boring stuff
  | X                                   // Type variable
  | Id<P0, ..., Pn>                     // Nominal type (struct, enum)
  | &r T                                // Reference (mut doesn't matter here)
  | O0 + ... + On + r                   // Object type
  | [T]                                 // Slice type
  | for<r...> fn(T1, ..., Tn) -> T0     // Function pointer
  | <P0 as Trait<P1, ..., Pn>>::Id      // Projection
P = r                                   // Region name
  | T                                   // Type
O = for<r...> TraitId<P1, ..., Pn>      // Object type fragment
r = 'x                                  // Region name
```

我們將使用 [RFC 1214] 相同的記法，以集合 `R = <r0, ..., rn>` 表示目前綁定的生命週期集合。

### 良構性規則
基本上，我們說某個東西（型別或 trait 參考）是良構的，如果宣告在其上的約束被滿足，*不論其參數的良構性*：這是與 [RFC 1214] 的主要差異。

我們將寫作：
* `WF(T: Trait)` 表示 trait 參考 `T: Trait` 是良構的
* `WF(T)` 表示對型別 `T` 的參考是良構的

#### **Trait 參考**
我們從 trait 參考的良構性開始。重要的是我們區分 `T: Trait` 和 `WF(T: Trait)`。前者意味著已找到 `T` 的 impl，後者意味著 `T` 滿足 trait `Trait` 上的約束。

我們也將考慮一個 `Expanded` 函式，它如下應用於 where 子句：
```
Expanded((T: Trait)) = { (T: Trait), WF(T: Trait) }
Expanded((T: Trait<Item = U>)) = { (T: Trait<Item = U>), WF(T: Trait) }
Expanded(OtherWhereClause) = { OtherWhereClause }
```
我們自然地擴展 `Expanded` 使其應用於有限的 where 子句集合：
```
Expanded({ WhereClause1, ..., WhereClauseN }) = Union(Expanded(WhereClause1), ..., Expanded(WhereClauseN))
```
使用者撰寫的***每個 where 子句***都會透過 `Expanded` 函式展開。這意味著以下 impl：
```rust
impl<T, U> Into<T> for U where T: From<U> { ... }
```
將產生以下規則：
```
 T: From<U>, WF(T: From<U>)
--------------------------------------------------
 U: Into<T>
```

現在讓我們看看 trait 參考良構的實際規則：
```
WfTraitReference:
  C = Expanded(WhereClauses(TraitId))   // the conditions declared on TraitId must hold...
  R, r... ⊢ [P0, ..., Pn] C             // ...after substituting parameters, of course
  --------------------------------------------------
  R ⊢ WF(for<r...> P0: TraitId<P1, ..., Pn>)
```

以下是一個範例：
```rust
// `WF(Self: SuperTrait)` holds.
trait SuperTrait { }

// `WF(Self: Trait)` holds if `Self: SuperTrait`, `WF(Self: Supertrait)`.
trait Trait: SuperTrait { }

// `i32: Trait` holds but not `WF(i32: Trait)`.
// This would be flagged as an error.
impl Trait for i32 { }

// Both `f32: Trait` and `WF(f32: Trait)` hold.
impl SuperTrait for f32 { }
impl Trait for f32 { }
```

#### **型別**

型別的良構性規則如下：
```
WfScalar:
  --------------------------------------------------
  R ⊢ WF(scalar)

WfFn:                              // an fn pointer is always WF since it only carries parameters
  --------------------------------------------------
  R ⊢ WF(for<r...> fn(T1, ..., Tn) -> T0)

WfObject:
  rᵢ = union of implied region bounds from Oi
  ∀i. rᵢ: r
  --------------------------------------------------
  R ⊢ WF(O0 + ... + On + r)

WfObjectFragment:
  TraitId is object safe
  --------------------------------------------------
  R ⊢ WF(for<r...> TraitId<P1, ..., Pn>)

WfTuple:
  ∀i<n. R ⊢ Ti: Sized              // the *last* field may be unsized
  --------------------------------------------------
  R ⊢ WF((T1, ... ,Tn))

WfNominalType:
  C = Expanded(WhereClauses(Id))   // the conditions declared on Id must hold...
  R ⊢ [P1, ..., Pn] C              // ...after substituting parameters, of course
  --------------------------------------------------
  R ⊢ WF(Id<P1, ..., Pn>)

WfReference:
  R ⊢ T: 'x                        // T must outlive 'x
  --------------------------------------------------
  R ⊢ WF(&'x T)

WfSlice:
  R ⊢ T: Sized
  --------------------------------------------------
  R ⊢ WF([T])

WfProjection:
  R ⊢ P0: Trait<P1, ..., Pn>       // the trait reference holds
  R ⊢ WF(P0: Trait<P1, ..., Pn>)   // the trait reference is well-formed
  --------------------------------------------------
  R ⊢ WF(<P0 as Trait<P1, ..., Pn>>::Id)
```
再次使用上面的 `SuperTrait` 和 `Trait`，以下是一個範例：
```rust
// `WF(Struct<T>)` holds if `T: Trait`, `WF(T: Trait)`.
struct Struct<T> where T: Trait {
    field: T,
}

// `WF(Struct<i32>)` would not hold since `WF(i32: Trait)` doesn't.
// But `WF(Struct<f32>)` does hold.
```

### 反向規則
這是本 RFC 的核心要素。就本質而言，良構性規則是「若且唯若」的規則。因此我們為每個相關的 WF 規則新增反向規則：
```
ReverseWfTraitReferenceᵢ
  // Substitute parameters
  { WhereClause1, ..., WhereClauseN } = [P0, ..., Pn] Expanded(WhereClauses(TraitId))
  R ⊢ WF(for<r...> P0: TraitId<P1, ..., Pn>)
  --------------------------------------------------
  R, r... ⊢ WhereClauseᵢ

ReverseWfTupleᵢ, i < n:
  R ⊢ WF((T1, ..., Tn))
  --------------------------------------------------
  R ⊢ Ti: Sized   // not very useful since this bound is often implicit

ReverseWfNominalTypeᵢ:
  // Substitute parameters
  { WhereClause1, ..., WhereClauseN } = [P1, ..., Pn] Expanded(WhereClauses(id))
  R ⊢ WF(Id<P1, ..., Pn>)
  --------------------------------------------------
  R ⊢ WhereClauseᵢ

ReverseWfReference:
  R ⊢ WF(&'x T)
  --------------------------------------------------
  R ⊢ T: 'x

ReverseWfSlice:
  R ⊢ WF([T])
  --------------------------------------------------
  R ⊢ T: Sized    // same as above
```

注意我們為所有***展開後的*** where 子句新增反向規則，這意味著給定：
```rust
// Expands to `trait Foo where Self: Bar, WF(Self: Bar)`
trait Bar where Self: Foo { }
```
我們有兩條反向規則：
```
WF(T: Bar)
--------------------------------------------------
T: Foo

WF(T: Bar)
--------------------------------------------------
WF(T: Foo)
```

**備註**：反向規則包含型別宣告上的隱含 `Sized` 約束。然而，它們不包含（明確的）`?Sized` 約束，因為那些不是*真正的* trait 約束，而只是一種停用隱含 `Sized` 約束的方式。

### 輸入型別
我們定義型別的輸入型別這個概念。基本上，輸入型別指的是從參考特定型別可存取的所有型別。例如，一個函式會假設其引數的輸入型別是良構的，因此在該函式的主體中，我們將能夠借助前述的反向規則來推導隱含約束。

我們將以 `InputTypes` 表示將型別對應到其輸入型別的函式，定義如下：
```
// Scalar
InputTypes(scalar) = { scalar }

// Type variable
InputTypes(X) = { X }

// Region name
InputTypes(r) = { }

// Reference
InputTypes(&r T) = Union({ &r T }, InputTypes(T))

// Slice type
InputTypes([T]) = Union({ [T] }, InputTypes(T))

// Nominal type
InputTypes(Id<P0, ..., Pn>) = Union({ Id<P0, ..., Pn> }, InputTypes(P0), ..., InputTypes(Pn))

// Object type
InputTypes(O0 + ... + On + r) = Union({ O0 + ... + On + r }, InputTypes(O0), ..., InputTypes(On))

// Object type fragment
InputTypes(for<r...> TraitId<P1, ..., Pn>) = { for<r...> TraitId<P1, ..., Pn> }

// Function pointer
InputTypes(for<r...> fn(T1, ..., Tn) -> T0) = { for<r...> fn(T1, ..., Tn) -> T0 }

// Projection
InputTypes(<P0 as Trait<P1, ..., Pn>>::Id) = Union(
    { <P0 as Trait<P1, ..., Pn>>::Id },
    InputTypes(P0),
    InputTypes(P1),
    ...,
    InputTypes(Pn)
)
```

注意高階型別（函式、物件型別片段）除了自身之外不攜帶其他輸入型別。這是因為它們*本身*是不可使用的，在某個時候必須以低階方式使用它們（例如呼叫函式），因此會依賴普通型別的 `InputTypes`。

### 假設與檢查良構性
這是另一個核心要素：如何使用反向規則。基本上，函式和 impl 會假設其輸入型別是良構的，且（展開後的）where 子句成立。

#### **函式**
給定一個函式宣告：
```rust
fn F<r..., X1, ..., Xn>(arg1: T1, ..., argm: Tm) -> T0 where WhereClause1, ..., WhereClausek {
    /* body of the function inside here */
}
```
我們在 `F` 的主體內依賴以下假設：
* `Expanded({ WhereClause1, ..., WhereClausek })`
* 對所有 `T ∈ Union(InputTypes(T0), InputTypes(T1), ..., InputTypes(Tm))`，`WF(T)` 成立
* 對所有 `i`，`WF(Xi)` 成立

注意我們假設回傳型別 `T0` 的輸入型別也是良構的。

有了這些假設，函式必須能夠證明其主體中出現的所有東西都是良構的（例如主體中出現的每個型別、投影等）。

此外，`F` 的呼叫者必須在替換參數後證明 `F` 上的 where 子句成立。

**備註**：注意我們假設型別變數 `Xi` 對所有 `i` 都是良構的。這樣，型別變數在良構性方面不需要特殊處理。參見下方範例。

範例：

```rust
trait Bar { }
trait Foo where Box<Self>: Bar { }

fn only_bar<T: Bar>() { }

fn foo<T: Foo>() {
    // Inside the body, we have to prove `WF(T)`, `WF(Box<T>)`, and `Box<T>: Bar`.
    // Because we assume that `WF(T: Foo)`, we indeed have `Box<T>: Bar`.
    only_bar::<Box<T>>()
}

fn main() {
    // We have to prove `WF(i32)`, `i32: Foo`.
    foo::<i32>();
}
```

```rust
/// Illustrate remark 2: no need for a special treatment for type variables.

struct Set<K: Hash> { ... }

fn two_variables<T, U>() { }

fn one_variable<T: Hash>() {
    // We have to prove `WF(T)`, `WF(Set<T>)`. `WF(T)` trivially holds because of the assumption
    // made by the function `one_variable`. `WF(Set<T>)` holds because of the `T: Hash` bound.
    two_variables<T, Set<T>>()
}

fn main() {
    // We have to prove `WF(i32)`.
    one_variable::<i32>();
}
```

```rust
/// Illustrate "inner" input types and transitivity

trait Bar where Box<Self>: Eq { }
trait Baz: Bar { }

struct Struct<T: Baz> { ... }

fn only_eq<T: Eq>() { }

fn dummy<T>(arg: Option<Struct<T>>) {
    /* do something with arg */

    // Since `Struct<T>` is an input type, we assume that `WF(Struct<T>)` hence `WF(T: Baz)`
    // hence `WF(T: Bar)` hence `Box<T>: Eq`
    only_eq::<Box<T>>()
}
```

#### **Trait 實作**
給定一個 trait impl：
```rust
impl<r..., X1, ..., Xn> Trait<r'..., T1, ..., Tn> for T0 where WhereClause1, ..., WhereClausek {
    // body of the impl inside here

    type Assoc = AssocTyValue;

    /* ... */
}
```
我們在 impl 的主體內依賴以下假設：
* `Expanded({ WhereClause1, ..., WhereClausek })`
* 對所有 `T ∈ Union(InputTypes(T0), InputTypes(T1), ..., InputTypes(Tn))`，`WF(T)` 成立
* 對所有 `i`，`WF(Xi)` 成立

基於這些假設，impl 宣告必須證明 `WF(T0: Trait<r'..., T1, ..., Tn>)` 以及對所有 `T ∈ InputTypes(AssocTyValue)` 證明 `WF(T)` 成立。注意關聯函式可以被視為（高階的）關聯型別，但由於函式指標總是良構的且除了自身之外不攜帶其他輸入型別，所以這沒有問題。

關聯函式會做出其正常假設加上 impl 所做的假設集合。在關聯函式內部需要證明的事項與一般函式沒有不同。

注意在從型別中投影時，由於 `WfProjection` 規則，必須自動證明 trait 參考成立。

範例：

```rust
struct Set<K: Hash> { ... }

trait Foo where Self: Clone {
    fn foo();
}

fn only_hash<T: Hash>() { }

impl<K: Clone> Foo for Set<K> {
    // Inside here: we assume `WF(Set<K>)`, `K: Clone`, `WF(K: Clone)`, `WF(K)`.
    // Also, we must prove `WF(Set<K>: Foo)`.

    fn foo() {
        only_hash::<K>()
    }
}
```

```rust
struct Set<K: Hash> { ... }

trait Foo {
    type Item;
}

// We need an explicit `K: Hash` bound in order to prove that the associated type value `Set<K>` is WF.
impl<K: Hash> Foo for K {
    type Item = Set<K>;
}
```

```rust
trait Foo {
    type Item;
}

impl<T> Foo for T where T: Clone {
    type Item = f32;
}

fn foo<T: Foo>(arg: T) {
    // We must prove `WF(<T as Foo>::Item)` hence prove that `T: Foo`: ok this is in our assumptions.
    let a = <T as Foo>::Item;
}

fn bar<T: Clone>(arg: T) {
    // We must prove `WF(<T as Foo>::Item)` hence prove that `T: Foo`: ok, use the impl.
    let a = <T as Foo>::Item;
}
```

#### **固有實作**
給定一個固有 impl：
```rust
impl<r..., X1, ..., Xn> SelfTy where WhereClause1, ..., WhereClausek {
    /* body of the impl inside here */
}
```
我們在 impl 的主體內依賴以下假設：
* `Expanded({ WhereClause1, ..., WhereClausek })`
* 對所有 `T ∈ InputTypes(SelfTy)`，`WF(T)` 成立
* 對所有 `i`，`WF(Xi)` 成立

方法會做出其正常假設加上 impl 所做的假設集合。在方法內部需要證明的事項與一般函式沒有不同。

方法的呼叫者除了呼叫一般函式的要求外，還必須證明定義在 impl 上的 where 子句成立。

### 證明輸入型別的良構性
[proving-wf-input-types]: #proving-well-formedness-for-input-types

讀者可能會注意到，我們只以惰性的方式（例如在函式主體內部）證明輸入型別的良構性。這意味著如果我們有一個函式：
```rust
struct Set<K: Hash> { ... }
struct NotHash;

fn foo(arg: Set<NotHash>) { ... }
```
那麼在有人實際嘗試呼叫 `foo` 之前不會捕獲到錯誤。impl 也是一樣：
```rust
impl Set<NotHash> { ... }
```
錯誤在有人實際使用 `Set<NotHash>` 之前不會被捕獲。

其想法是，當遇到一個 fn/trait impl/固有 impl 時，取回出現在簽名/標頭中的所有輸入型別，對於每個輸入型別 `T`，執行以下操作：取回由宣告所綁定的型別變數 `X1, ..., Xn`，並在空環境中（以 Chalk 的術語）詢問 `∃X1, ..., ∃Xn; WF(T)` 是否成立。如果存在量詞沒有可能的替換，則輸出警告。

範例：
```rust
struct Set<K: Hash> { ... }

// `NotHash` is local to this crate, so we know that there exists no `T`
// such that `NotHash<T>: Hash`.
struct NotHash<T> { ... }

// Warning: `foo` cannot be called whatever the value of `T`
fn foo<T>(arg: Set<NotHash<T>>) { ... }
```

### 循環偵測
在 Chalk 中，這種設計經常導致證明樹中的循環。範例：
```rust
trait Foo { }
// `WF(Self: Foo)` holds.

impl Foo for u8 { }

// Expanded to `trait Bar where Self: Foo, WF(Self: Foo)`
trait Bar where Self: Foo { }

// WF rule:
// `WF(Self: Bar)` holds if `Self: Foo`, `WF(Self: Foo)`.

// Reverse WF rules:
// `Self: Foo` holds if `WF(Self: Bar)`
// `WF(Self: Foo)` holds if `WF(Self: Bar)`
```
現在假設我們在詢問 `u8: Foo` 是否成立。以下分支存在於證明樹中：
`u8: Foo` 成立如果 `WF(u8: Bar)` 成立如果 `u8: Foo` 成立。

我*認為* rustc 目前會有正確的行為：直接忽略這個分支，因為它只會導致同義反覆的規則 `(u8: Foo) if (u8: Foo)`。

在 Chalk 中，我們有基於表格化（tabling）的更精密循環偵測策略，基本上使我們能夠正確回答「多個解」，而不是像簡單的*遇循環即報錯*策略那樣回答「唯一解」。rustc 是否需要這樣的機制？

## 缺點
[drawbacks]: #drawbacks

* 型別上的隱含約束可能讓人感覺像是「隱性約束」（儘管它們並不是：型別出現在函式簽名/impl 標頭中，所以它是自我說明的）。
* 從結構體移除約束變成了破壞性變更（注意：對於函式和 trait 來說，這已經可能是這種情況了）。

## 理由與替代方案
[alternatives]: #alternatives

### 在良構性規則中包含參數

針對本設計的特定議題：與其在良構性檢查中忽略參數，我們可以包含它們，並新增形如「如果 `WF(Struct<T>)` 成立則 `WF(T)` 成立」的反向規則。從理論的角度來看，這會與目前的設計有相同的效果，且會避免整個 `InputTypes` 的東西。然而，在 Chalk 中的實作揭示了一些棘手的問題。以 Chalk 風格撰寫，假設我們有如下規則：
```
WF(Struct<T>) :- WF(T)
WF(T) :- WF(Struct<T>)
```
那麼嘗試證明 `WF(i32)` 會在證明樹中產生無限分支 `WF(i32) :- WF(Struct<i32>) :- WF(Struct<Struct<i32>>) :- ...`，這很難（至少我們認為如此）被忽略。

### Trait 別名

Trait 別名提供了一種分解重複約束的方式（[RFC 1733]），這對於型別上的約束特別有用，但它無法克服 trait 上隱含約束的限制（`where Bar: Into<Self>` 範例就是一個很好的例子）。

### 限制隱含約束的作用範圍

這些方案本質上是試圖解決從型別上移除約束時的破壞性變更問題：
* 不為型別推導隱含約束
* 將型別的隱含約束使用限制在當前 crate 內
* 僅在 impl 主體中推導隱含約束
* 兩個不同的特性門（feature-gate），一個用於 trait 上的隱含約束，另一個用於型別

## 未解決的問題
[unresolved]: #unresolved-questions

* 我們是否應該嘗試將隱含約束的範圍限制為 crate 本地（或模組本地等）？
* @nikomatsakis 在[此處][niko]指出隱含約束可能與目前的推導規則產生不良交互。

[#12]: https://github.com/nikomatsakis/chalk/issues/12

[RFC 1214]: https://github.com/rust-lang/rfcs/blob/master/text/1214-projections-lifetimes-and-wf.md

[RFC 1733]: https://github.com/rust-lang/rfcs/blob/master/text/1733-trait-alias.md

[niko]: https://internals.rust-lang.org/t/lang-team-minutes-implied-bounds/4905
