> 本文為 [RFC 0195](https://rust-lang.github.io/rfcs/0195-associated-items.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-08-04
- RFC PR #：[rust-lang/rfcs#195](https://github.com/rust-lang/rfcs/pull/195)
- Rust Issue #：[rust-lang/rust#17307](https://github.com/rust-lang/rust/issues/17307)

## 摘要

本 RFC 為特徵擴充了*關聯項目*，使泛型程式設計更加方便、可擴展且強大。具體而言，特徵將包含一組方法，以及：

* 關聯函式（已存在，即「靜態」函式）
* 關聯常數
* 關聯型別
* 關聯生命週期

這些新增功能使得將一組相關的型別、函式和常數整合到單一套件中變得更加容易。

本 RFC 同時提供了*多重分派*特徵的機制，其中 `impl` 的選擇基於多個型別。關聯項目與此的關聯將在下方的詳細文本中說明。

*注意：本 RFC 最初在 RFC 246 引入 const 與 static 項目的區別之前就已被接受。文本已更新以澄清將新增的是關聯常數而非靜態項目，並提供關聯常數初始實作限制的摘要。除了該修改之外，本提案未曾更改以反映較新的 Rust 功能或語法。*

## 動機

關聯項目有助於處理的典型範例是像圖（graph）這樣的資料結構，至少涉及三個型別：節點、邊和圖本身。

在今日的 Rust 中，要將圖捕捉為泛型特徵，你必須將與圖相關聯的額外型別作為*參數*：

```rust
trait Graph<N, E> {
    fn has_edge(&self, &N, &N) -> bool;
    ...
}
```

節點和邊的型別是參數這一事實令人困惑，因為任何具體的圖型別都與*唯一*的節點和邊型別相關聯。這也很不方便，因為使用泛型圖的程式碼同樣被迫參數化，即使並非所有型別都相關：

```rust
fn distance<N, E, G: Graph<N, E>>(graph: &G, start: &N, end: &N) -> uint { ... }
```

透過關聯型別，圖特徵可以明確表示節點和邊的型別由每個 `impl` 決定：

```rust
trait Graph {
    type N;
    type E;
    fn has_edge(&self, &N, &N) -> bool;
}
```

而使用者可以一次性地對所有型別進行抽象，透過圖型別來引用它們：

```rust
fn distance<G: Graph>(graph: &G, start: &G::N, end: &G::N) -> uint { ... }
```

以下小節將進一步闡述上述關聯項目的優點，以及其他一些好處。

### 關聯型別：泛型的工程效益

如上方的圖範例所示，關聯*型別*本身並不增加特徵的表達力，因為你總是可以用額外的特徵型別參數來替代。然而，關聯型別提供了幾項工程效益：

* **可讀性和可擴展性**

  關聯型別使得一次性對整個型別族群進行抽象成為可能，而不必分別命名每一個。這提高了泛型程式碼的可讀性（如上方的 `distance` 函式）。它也使泛型更具「可擴展性」：特徵可以包含額外的關聯型別，而不會對不關心這些型別的使用者施加額外負擔。

  相比之下，在今日的 Rust 中，為特徵新增額外的泛型參數通常感覺是非常「重量級」的舉動。

* **易於重構/演進**

  因為特徵的使用者不必分別對其關聯型別進行參數化，新的關聯型別可以在不破壞所有現有使用者程式碼的情況下新增。

  相比之下，在今日的 Rust 中，關聯型別只能透過為特徵新增更多型別參數來增加，這會破壞所有提及該特徵的程式碼。

### 更清晰的特徵匹配

特徵的型別參數可以是「輸入」或「輸出」：

* **輸入**。「輸入」型別參數用於*決定*使用哪個 `impl`。

* **輸出**。「輸出」型別參數由 `impl` *唯一決定*，但在選擇 `impl` 時不起作用。

輸入和輸出型別在型別推導和特徵一致性規則中扮演重要角色，稍後會更詳細地描述。

在絕大多數現有的函式庫中，唯一的輸入型別是實作特徵的 `Self` 型別，而所有其他特徵型別參數都是輸出。例如，特徵 `Iterator<A>` 接受一個型別參數 `A` 來表示正在迭代的元素，但此型別總是由實作該特徵的具體 `Self` 型別（例如 `Items<u8>`）決定：`A` 通常是輸出。

額外的輸入型別參數對於像二元運算子這樣的情況很有用，你可能希望 `impl` 取決於*兩個*引數的型別。例如，你可能想要一個特徵：

```rust
trait Add<Rhs, Sum> {
    fn add(&self, rhs: &Rhs) -> Sum;
}
```

將 `Self` 和 `Rhs` 型別視為輸入，而 `Sum` 型別視為輸出（因為它由引數型別唯一決定）。這將允許 `impl` 依據 `Rhs` 型別而變化，即使 `Self` 型別相同：

```rust
impl Add<int, int> for int { ... }
impl Add<Complex, Complex> for int { ... }
```

今日的 Rust 並未對特徵的輸入和輸出型別參數做出清楚的區分。如果你嘗試提供上述兩個 `impl`，你會收到類似以下的錯誤：

```
error: conflicting implementations for trait `Add`
```

本 RFC 透過以下方式釐清特徵匹配：

* 將所有特徵型別參數視為*輸入*型別，以及
* 提供關聯型別，即*輸出*型別。

在此設計中，`Add` 特徵將以如下方式撰寫和實作：

```rust
// Self and Rhs are *inputs*
trait Add<Rhs> {
    type Sum; // Sum is an *output*
    fn add(&self, &Rhs) -> Sum;
}

impl Add<int> for int {
    type Sum = int;
    fn add(&self, rhs: &int) -> int { ... }
}

impl Add<Complex> for int {
    type Sum = Complex;
    fn add(&self, rhs: &Complex) -> Complex { ... }
}
```

透過這種方法，像 `trait Add<Rhs> { ... }` 這樣的特徵宣告實際上定義了一個特徵*族群*，每個 `Rhs` 的選擇對應一個。然後可以為此族群的每個成員提供不同的 `impl`。

### 表達力

關聯型別、生命週期和函式已經可以在今日的 Rust 中表達，儘管這樣做很不方便（如上所述）。

但關聯*常數*無法用今日的特徵來表達。

例如，今日的 Rust 包含各種數值特徵，包括 `Float`，目前必須將常數作為靜態函式公開：

```rust
trait Float {
    fn nan() -> Self;
    fn infinity() -> Self;
    fn neg_infinity() -> Self;
    fn neg_zero() -> Self;
    fn pi() -> Self;
    fn two_pi() -> Self;
    ...
}
```

因為這些函式不能在常數運算式中使用，浮點型別的模組*還*會將一組獨立的常數以 const 的形式匯出，而不使用特徵。

關聯常數將允許常數直接存在於特徵上：

```rust
trait Float {
    const NAN: Self;
    const INFINITY: Self;
    const NEG_INFINITY: Self;
    const NEG_ZERO: Self;
    const PI: Self;
    const TWO_PI: Self;
    ...
}
```

### 為什麼是現在？

撇開上述動機不談，為什麼*現在*（即 1.0 之前）新增關聯型別很重要，可能並不明顯。本質上有兩個原因。

首先，這裡提出的設計*不是*向後相容的，因為它重新解讀了特徵型別參數作為特徵匹配的輸入。輸入/輸出的區分對一致性規則、型別推導和解析有多項影響，這些都在 RFC 後文中描述。

當然，也許可以給出一個稍微不那麼理想的設計，在其中可以在不改變現有特徵型別參數解讀的情況下，稍後新增關聯型別。例如，型別參數可以被明確標記為輸入，否則假定為輸出。但這將是不幸的，因為關聯型別*也*是輸出——使得語言有兩種方式來指定特徵的輸出型別。

但第二個原因是為了函式庫穩定化過程：

* 由於現有的大多數特徵型別參數用法都是打算作為輸出的，它們實際上應該是關聯型別。按照目前的狀態對這些 API 做出承諾，有可能使函式庫鎖定在一個一旦關聯項目被新增就會顯得過時的設計中。同樣，這種風險可能可以透過不同的、向後相容的關聯項目設計來減輕，但代價是語言本身的冗餘。

* 二元運算子特徵（例如 `Add`）應該是多重分派的。似乎不可能以一種將來能支援轉移到多重分派的方式*現在*穩定它們。

* 在目前的函式庫中有一些棘手的問題，例如 `HashMap` 中累積的 `_equiv` 方法，可以使用關聯項目來解決。（有關此具體範例的更多資訊，請參見下方的「預設值」。）其他範例包括用於錯誤傳播和轉換的特徵（將在未來的 RFC 中涵蓋）。新增這些特徵將改善我們 1.0 函式庫 API 的品質和一致性。

## 詳細設計

### 特徵標頭

特徵標頭根據以下文法撰寫：

```
TRAIT_HEADER =
  'trait' IDENT [ '<' INPUT_PARAMS '>' ] [ ':' BOUNDS ] [ WHERE_CLAUSE ]

INPUT_PARAMS = INPUT_PARAM { ',' INPUT_PARAM }* [ ',' ]
INPUT_PARAM  = IDENT [ ':' BOUNDS ]

BOUNDS = BOUND { '+' BOUND }* [ '+' ]
BOUND  = IDENT [ '<' ARGS '>' ]

ARGS   = INPUT_ARGS
       | OUTPUT_CONSTRAINTS
       | INPUT_ARGS ',' OUTPUT_CONSTRAINTS

INPUT_ARGS = TYPE { ',' TYPE }*

OUTPUT_CONSTRAINTS = OUTPUT_CONSTRAINT { ',' OUTPUT_CONSTRAINT }*
OUTPUT_CONSTRAINT  = IDENT '=' TYPE
```

**注意**：`WHERE_CLAUSE` 和 `BOUND` 的文法在下方「約束關聯型別」小節中有詳細說明。

特徵的所有型別參數都被視為輸入，可用於選擇 `impl`；概念上，每個不同的型別實例化產生一個不同的特徵。更多細節在「輸入/輸出型別區分」章節中給出。

### 特徵主體：定義關聯項目

特徵主體被擴展以包含三種新的項目：常數、型別和生命週期：

```
TRAIT = TRAIT_HEADER '{' TRAIT_ITEM* '}'
TRAIT_ITEM =
  ... <existing productions>
  | 'const' IDENT ':' TYPE [ '=' CONST_EXP ] ';'
  | 'type' IDENT [ ':' BOUNDS ] [ WHERE_CLAUSE ] [ '=' TYPE ] ';'
  | 'lifetime' LIFETIME_IDENT ';'
```

特徵已經支援關聯函式，這些函式之前被稱為「靜態」函式。

關聯型別上的 `BOUNDS` 和 `WHERE_CLAUSE` 對特徵的實作者而言是*義務*，對特徵的使用者而言是*假設*：

```rust
trait Graph {
    type N: Show + Hash;
    type E: Show + Hash;
    ...
}

impl Graph for MyGraph {
    // Both MyNode and MyEdge must implement Show and Hash
    type N = MyNode;
    type E = MyEdge;
    ...
}

fn print_nodes<G: Graph>(g: &G) {
    // here, can assume G::N implements Show
    ...
}
```

#### 關聯型別的命名空間/遮蔽

關聯型別可以與作用域中現有的型別同名，*但*不能與特徵的型別參數同名：

```rust
struct Foo { ... }

trait Bar<Input> {
    type Foo; // this is allowed
    fn into_foo(self) -> Foo; // this refers to the trait's Foo

    type Input; // this is NOT allowed
}
```

透過不允許輸入和輸出型別之間的名稱衝突，保留了稍後允許以下語法的可能性：

```rust
Bar<Input=u8, Foo=uint>
```

其中輸入和輸出參數都以名稱來約束。而且，輸入/輸出名稱衝突本來就沒有用處。

在像上面 `Foo` 這樣的名稱衝突情況下，如果特徵因為某些原因需要引用外部的 `Foo`，它總是可以透過在特徵外部使用 `type` 別名來實現。

#### 預設值

注意，關聯常數和型別都允許預設值，就像特徵方法和函式可以提供預設值一樣。

預設值既作為程式碼重用機制，也作為擴展特徵中包含的項目而不破壞該特徵所有現有實作者的一種方式。

然而，關聯型別的預設值提出了一個有趣的問題：預設方法能否假設預設型別？換言之，以下是否被允許？

```rust
trait ContainerKey : Clone + Hash + Eq {
    type Query: Hash = Self;
    fn compare(&self, other: &Query) -> bool { self == other }
    fn query_to_key(q: &Query) -> Self { q.clone() };
}

impl ContainerKey for String {
    type Query = str;
    fn compare(&self, other: &str) -> bool {
        self.as_slice() == other
    }
    fn query_to_key(q: &str) -> String {
        q.into_string()
    }
}

impl<K,V> HashMap<K,V> where K: ContainerKey {
    fn find(&self, q: &K::Query) -> &V { ... }
}
```

在此範例中，`ContainerKey` 特徵用於將一個「`Query`」型別（用於查詢）與一個擁有所有權的鍵型別關聯起來。這解決了 `HashMap` 中棘手的「equiv」問題，其中雜湊表的鍵是 `String`，但你想用 `&str` 值而非 `&String` 值來索引雜湊表，即你希望以下程式碼能運作：

```rust
// H: HashMap<String, SomeType>
H.find("some literal")
```

而不必寫成

```rust
H.find(&"some literal".to_string())`
```

目前的解決方案涉及用 `_equiv` 方法複製 API 介面，這些方法使用了有些微妙的 `Equiv` 特徵，但關聯型別的方法使得提供一個涵蓋相同使用情境的簡單、單一 API 變得容易。

`ContainerKey` 的預設值只是假設擁有所有權的鍵和查詢鍵型別是相同的，但預設方法必須假設預設關聯型別才能運作。

為了使這能夠運作，實作 `ContainerKey` 的人*不能*在覆寫預設 `Query` 型別的同時保留預設方法，因為那些方法可能不再通過型別檢查。

我們用一種非常簡單的方式處理這個問題：

* 如果特徵實作者覆寫了任何預設的關聯型別，他們也必須覆寫*所有*預設的函式和方法。

* 否則，特徵實作者可以選擇性地覆寫個別的預設方法/函式，就像今天一樣。

### 特徵實作

特徵 `impl` 語法與之前大致相同，除了允許 const、type 和 lifetime 項目：

```
IMPL_ITEM =
  ... <existing productions>
  | 'const' IDENT ':' TYPE '=' CONST_EXP ';'
  | 'type' IDENT' '=' 'TYPE' ';'
  | 'lifetime' LIFETIME_IDENT '=' LIFETIME_REFERENCE ';'
```

任何 `type` 實作必須滿足對應特徵項目中的所有限定和 where 子句。

### 引用關聯項目

關聯項目透過路徑引用。運算式路徑文法已作為 [UFCS](https://github.com/rust-lang/rfcs/pull/132) 的一部分更新，但為了容納關聯型別和生命週期，我們也需要更新型別路徑文法。

完整文法如下：

```
EXP_PATH
  = EXP_ID_SEGMENT { '::' EXP_ID_SEGMENT }*
  | TYPE_SEGMENT { '::' EXP_ID_SEGMENT }+
  | IMPL_SEGMENT { '::' EXP_ID_SEGMENT }+
EXP_ID_SEGMENT   = ID [ '::' '<' TYPE { ',' TYPE }* '>' ]

TY_PATH
  = TY_ID_SEGMENT { '::' TY_ID_SEGMENT }*
  | TYPE_SEGMENT { '::' TY_ID_SEGMENT }*
  | IMPL_SEGMENT { '::' TY_ID_SEGMENT }+

TYPE_SEGMENT = '<' TYPE '>'
IMPL_SEGMENT = '<' TYPE 'as' TRAIT_REFERENCE '>'
TRAIT_REFERENCE = ID [ '<' TYPE { ',' TYPE * '>' ]
```

以下是一些路徑範例，以及它們可能引用的對象：

```rust
// Expression paths ///////////////////////////////////////////////////////////////

a::b::c         // reference to a function `c` in module `a::b`
a::<T1, T2>     // the function `a` instantiated with type arguments `T1`, `T2`
Vec::<T>::new   // reference to the function `new` associated with `Vec<T>`
<Vec<T> as SomeTrait>::some_fn
                // reference to the function `some_fn` associated with `SomeTrait`,
                //   as implemented by `Vec<T>`
T::size_of      // the function `size_of` associated with the type or trait `T`
<T>::size_of    // the function `size_of` associated with `T` _viewed as a type_
<T as SizeOf>::size_of
                // the function `size_of` associated with `T`'s impl of `SizeOf`

// Type paths /////////////////////////////////////////////////////////////////////

a::b::C         // reference to a type `C` in module `a::b`
A<T1, T2>       // type A instantiated with type arguments `T1`, `T2`
Vec<T>::Iter    // reference to the type `Iter` associated with `Vec<T>
<Vec<T> as SomeTrait>::SomeType
                // reference to the type `SomeType` associated with `SomeTrait`,
                //   as implemented by `Vec<T>`
```

#### 引用項目的方式

接下來，我們將更詳細地說明每種路徑的含義。

為了方便討論，假設我們定義了如下的特徵：

```rust
trait Container {
    type E;
    fn empty() -> Self;
    fn insert(&mut self, E);
    fn contains(&self, &E) -> bool where E: PartialEq;
    ...
}

impl<T> Container for Vec<T> {
    type E = T;
    fn empty() -> Vec<T> { Vec::new() }
    ...
}
```

##### 透過 `ID_SEGMENT` 前綴

###### 當前綴解析為型別時

取得關聯項目最常見的方式是透過具有特徵限定的型別參數：

```rust
fn pick<C: Container>(c: &C) -> Option<&C::E> { ... }

fn mk_with_two<C>() -> C where C: Container, C::E = uint {
    let mut cont = C::empty();  // reference to associated function
    cont.insert(0);
    cont.insert(1);
    cont
}
```

要使這些引用有效，型別參數必須已知實作了相關的特徵：

```rust
// Knowledge via bounds
fn pick<C: Container>(c: &C) -> Option<&C::E> { ... }

// ... or equivalently,  where clause
fn pick<C>(c: &C) -> Option<&C::E> where C: Container { ... }

// Knowledge via ambient constraints
struct TwoContainers<C1: Container, C2: Container>(C1, C2);
impl<C1: Container, C2: Container> TwoContainers<C1, C2> {
    fn pick_one(&self) -> Option<&C1::E> { ... }
    fn pick_other(&self) -> Option<&C2::E> { ... }
}
```

注意 `Vec<T>::E` 和 `Vec::<T>::empty` 分別也是有效的型別和函式引用。

對於像 `C::E` 或 `Vec<T>::E` 這樣的情況，路徑以本身解析為*型別*的 `ID_SEGMENT` 前綴開始：`C` 和 `Vec<T>` 都是型別。一般而言，路徑 `PREFIX::REST_OF_PATH` 中的 `PREFIX` 若解析為型別，則等同於使用 `TYPE_SEGMENT` 前綴 `<PREFIX>::REST_OF_PATH`。因此，例如以下寫法都是等價的：

```rust
fn pick<C: Container>(c: &C) -> Option<&C::E> { ... }
fn pick<C: Container>(c: &C) -> Option<&<C>::E> { ... }
fn pick<C: Container>(c: &C) -> Option<&<<C>::E>> { ... }
```

`TYPE_SEGMENT` 前綴的行為在下一小節中描述。

###### 當前綴解析為特徵時

然而，`ID_SEGMENT` 前綴有可能解析為*特徵*而非型別。在這種情況下，`ID_SEGMENT` 的行為與 `TYPE_SEGMENT` 的不同之處如下：

```rust
// a reference Container::insert is roughly equivalent to:
fn trait_insert<C: Container>(c: &C, e: C::E);

// a reference <Container>::insert is roughly equivalent to:
fn object_insert<E>(c: &Container<E=E>, e: E);
```

也就是說，如果 `PREFIX` 是一個解析為特徵 `Trait` 的 `ID_SEGMENT`：

* 路徑 `PREFIX::REST` 解析為在 `Trait` 中定義的項目/路徑 `REST`，同時將實作該特徵的型別視為型別參數。

* 路徑 `<PREFIX>::REST` 將 `PREFIX` 視為（DST 風格的）*型別*，因此只能與特徵物件一起使用。詳情請參閱 [UFCS RFC](https://github.com/rust-lang/rfcs/pull/132)。

注意像 `Container::E` 這樣的路徑，雖然在文法上有效，但會解析失敗，因為無法判斷使用哪個 `impl`。然而，像 `Container::empty` 這樣的路徑會解析為一個大致等同於以下的函式：

```rust
fn trait_empty<C: Container>() -> C;
```

##### 透過 `TYPE_SEGMENT` 前綴

> 以下文本與 [UFCS RFC](https://github.com/rust-lang/rfcs/pull/132) *略有不同*。

當路徑以 `TYPE_SEGMENT` 開頭時，它是一個型別相對路徑。如果這是完整的路徑（例如 `<int>`），則該路徑解析為指定的型別。如果路徑繼續（例如 `<int>::size_of`），則下一個區段使用以下程序來解析。該程序旨在模仿方法查找，因此方法查找的任何更改也可能改變此查找的細節。

給定路徑 `<T>::m::...`：

1. 搜尋定義在 `T` 上的固有 impl 的成員（如果有的話），名稱為 `m`。如果找到任何，路徑解析為該項目。

2. 否則，令 `IN_SCOPE_TRAITS` 為在作用域中且包含名為 `m` 的成員的特徵集合：
   - 令 `IMPLEMENTED_TRAITS` 為 `IN_SCOPE_TRAITS` 中存在可能適用於 `T` 的實作的那些特徵。
     - 在 `T` 包含型別推導變數的情況下可能存在歧義。
   - 如果 `IMPLEMENTED_TRAITS` 不是單元素集合，報告歧義錯誤。否則，令 `TRAIT` 為 `IMPLEMENTED_TRAITS` 的成員。
   - 如果 `TRAIT` 對 `T` 的實作有歧義，報告歧義錯誤並要求更多型別資訊。
   - 否則，將路徑改寫為 `<T as Trait>::m::...` 並繼續。

##### 透過 `IMPL_SEGMENT` 前綴

> 以下文本與 [UFCS RFC](https://github.com/rust-lang/rfcs/pull/132) *有些不同*。

當路徑以 `IMPL_SEGMENT` 開頭時，它是對從特徵定義的項目的引用。注意這樣的路徑必須總是有一個後續成員 `m`（也就是說，`<T as Trait>` 不是一個完整的路徑，但 `<T as Trait>::m` 是）。

要解析該路徑，首先搜尋 `Trait` 對 `T` 的適用實作。如果找不到實作——或結果有歧義——則報告錯誤。注意當 `T` 是型別參數時，限定 `T: Trait` 保證存在這樣的實作，但不計入歧義判斷。

否則，將路徑解析為具有替換 `Self => T` 的特徵成員並繼續。

這個看似直接的演算法有一些微妙的後果，如以下範例所示：

```rust
trait Foo {
    type T;
    fn as_T(&self) -> &T;
}

// A blanket impl for any Show type T
impl<T: Show> Foo for T {
    type T = T;
    fn as_T(&self) -> &T { self }
}

fn bounded<U: Foo>(u: U) where U::T: Show {
    // Here, we just constrain the associated type directly
    println!("{}", u.as_T())
}

fn blanket<U: Show>(u: U) {
    // the blanket impl applies to U, so we know that `U: Foo` and
    // <U as Foo>::T = U (and, of course, U: Show)
    println!("{}", u.as_T())
}

fn not_allowed<U: Foo>(u: U) {
    // this will not compile, since <U as Trait>::T is not known to
    // implement Show
    println!("{}", u.as_T())
}
```

此範例包含三個使用關聯型別的泛型函式；前兩個將通過型別檢查，而第三個不會。

* 第一個情況 `bounded`，直接在其他方面抽象的關聯型別 `U::T` 上放置 `Show` 約束。因此，即使不知道 `Foo` 對 `U` 的具體實作，也允許假設 `U::T: Show`。

* 第二個情況 `blanket`，在型別 `U` 上放置 `Show` 約束，這意味著即使我們不知道 `U` 將是什麼*具體*型別，全面（blanket）`impl` 的 `Foo` 仍然適用。這一事實還意味著，我們可以精確計算關聯型別 `U::T` 將是什麼，並知道它將滿足 `Show`。一致性保證全面 `impl` 是唯一可能適用於 `U` 的。（有關此點的更深入討論，請參見「未解決問題」下的「impl 特化」章節。）

* 第三個情況僅假設 `U: Foo`，因此對關聯型別 `U::T` 一無所知。特別是，函式無法假設 `U::T: Show`。

解析規則還以直觀的方式與型別參數的實例化互動。例如：

```rust
trait Graph {
    type N;
    type E;
    ...
}

impl Graph for MyGraph {
    type N = MyNode;
    type E = MyEdge;
    ...
}

fn pick_node<G: Graph>(t: &G) -> &G::N {
    // the type G::N is abstract here
    ...
}

let G = MyGraph::new();
...
pick_node(G) // has type: <MyGraph as Graph>::N = MyNode
```

假設沒有 `Graph` 的全面實作，`pick_node` 函式對關聯型別 `G::N` 一無所知。然而，使用特定具體圖型別實例化它的*呼叫者*也會知道從函式返回的值的具體型別——在這裡是 `MyNode`。

### `trait` 和 `impl` 項目的作用域

關聯型別經常在特徵的方法和關聯函式的簽名中被引用，直接引用它們是自然且方便的。

換言之，寫成這樣：

```rust
trait Graph {
    type N;
    type E;
    fn has_edge(&self, &N, &N) -> bool;
    ...
}
```

比寫成這樣更吸引人：

```rust
trait Graph {
    type N;
    type E;
    fn has_edge(&self, &Self::N, &Self::N) -> bool;
    ...
}
```

本 RFC 提議將 `trait` 和 `impl` 主體（包括固有的和用於特徵的）以與 `mod` 主體相同的方式處理：所有正在定義的項目都在作用域中。特別是，方法以 UFCS 風格的函式形式在作用域中：

```rust
trait Foo {
    type AssocType;
    lifetime 'assoc_lifetime;
    const ASSOC_CONST: uint;
    fn assoc_fn() -> Self;

    // Note: 'assoc_lifetime and AssocType in scope:
    fn method(&self, Self) -> &'assoc_lifetime AssocType;

    fn default_method(&self) -> uint {
        // method in scope UFCS-style, assoc_fn in scope
        let _ = method(self, assoc_fn());
        ASSOC_CONST // in scope
    }
}

// Same scoping rules for impls, including inherent impls:
struct Bar;
impl Bar {
    fn foo(&self) { ... }
    fn bar(&self) {
        foo(self); // foo in scope UFCS-style
        ...
    }
}
```

然而，來自超級特徵的項目*不*在作用域中。更多細節請參見[下方關於超級特徵的討論](#super-traits)。

這些作用域規則特別為關聯型別提供了良好的人因工程，並為可以包含項目的語言結構（如特徵、impl 和模組）提供了一致的作用域模型。從長遠來看，我們也應該探索特徵項目的匯入，即 `use Trait::some_method`，但這超出了本 RFC 的範圍。

注意，根據本提案，關聯型別/生命週期*不*在特徵標頭上的可選 `where` 子句的作用域中。例如：

```rust
trait Foo<Input>
    // type parameters in scope, but associated types are not:
    where Bar<Input, Self::Output>: Encodable {

    type Output;
    ...
}
```

這種設定比允許特徵標頭直接引用特徵主體中定義的項目更為直觀。

同樣值得注意的是，*特徵層級*的 `where` 子句永遠不需要用於約束關聯型別，因為關聯型別也有 `where` 子句。因此，上面的範例可以（也應該）改寫如下：

```rust
trait Foo<Input> {
    type Output where Bar<Input, Output>: Encodable;
    ...
}
```

### 約束關聯型別

關聯型別不被視為特徵的參數，但在某些情況下，函式會想要以某種方式約束關聯型別。例如，如動機章節所述，`Iterator` 特徵應將元素型別視為輸出：

```rust
trait Iterator {
    type A;
    fn next(&mut self) -> Option<A>;
    ...
}
```

對於泛型地使用迭代器的程式碼，不需要約束此型別：

```rust
fn collect_into_vec<I: Iterator>(iter: I) -> Vec<I::A> { ... }
```

但其他程式碼可能對元素型別有要求：

* 它實作某些特徵（限定）。
* 它與特定型別統一。

這些要求可以透過 `where` 子句施加：

```rust
fn print_iter<I>(iter: I) where I: Iterator, I::A: Show { ... }
fn sum_uints<I>(iter: I) where I: Iterator, I::A = uint { ... }
```

此外，等式約束有一個簡寫形式：

```rust
fn sum_uints<I: Iterator<A = uint>>(iter: I) { ... }
```

一般而言，像這樣的特徵：

```rust
trait Foo<Input1, Input2> {
    type Output1;
    type Output2;
    lifetime 'a;
    const C: bool;
    ...
}
```

可以在限定中這樣寫：

```
T: Foo<I1, I2>
T: Foo<I1, I2, Output1 = O1>
T: Foo<I1, I2, Output2 = O2>
T: Foo<I1, I2, Output1 = O1, Output2 = O2>
T: Foo<I1, I2, Output1 = O1, 'a = 'b, Output2 = O2>
T: Foo<I1, I2, Output1 = O1, 'a = 'b, C = true, Output2 = O2>
```

輸出約束必須在所有輸入引數之後，但可以以任何順序出現。

注意，在*型別*或*限定*中引用特徵時允許輸出約束，但在 `IMPL_SEGMENT` 路徑中不允許：

* 作為型別：`fn foo(obj: Box<Iterator<A = uint>>` 是允許的。
* 在限定中：`fn foo<I: Iterator<A = uint>>(iter: I)` 是允許的。
* 在 `IMPL_SEGMENT` 中：`<I as Iterator<A = uint>>::next` *不*被允許。

不在 `IMPL_SEGMENT` 中允許輸出約束的原因是，這樣的路徑是對已經確定的特徵實作的引用——在引用時對實作施加額外約束沒有意義。

輸出約束在使用特徵限定時是方便的簡寫，但對於特徵物件來說是*必需的*，我們接下來會討論。

### 特徵物件

使用特徵物件時，`Self` 型別被「擦除」，因此實作該特徵的不同型別可以在同一個特徵物件型別下使用：

```rust
impl Show for Foo { ... }
impl Show for Bar { ... }

fn make_vec() -> Vec<Box<Show>> {
    let f = Foo { ... };
    let b = Bar { ... };
    let mut v = Vec::new();
    v.push(box f as Box<Show>);
    v.push(box b as Box<Show>);
    v
}
```

擦除 `Self` 的一個後果是，使用 `Self` 型別作為引數或返回值的方法不能在特徵物件上使用，因為對於不同的 `Self` 選擇，它們的型別會不同。

在本 RFC 提出的模型中，特徵除了 `Self` 之外還有額外的輸入參數，以及可能依賴於所有輸入參數而變化的關聯型別。這引出了一個問題：這些型別中的哪些（如果有的話）在特徵物件中被擦除？

我們在這裡採用的方法是最簡單且最保守的：當將特徵用作*型別*（即作為特徵物件）時，*所有*輸入和輸出型別都必須作為型別的一部分提供。換言之，*只有* `Self` 型別被擦除，所有其他型別在特徵物件型別中是靜態指定的。

再次考慮以下範例：

```rust
trait Foo<Input1, Input2> {
    type Output1;
    type Output2;
    lifetime 'a;
    const C: bool;
    ...
}
```

與靜態特徵限定不同——它們不必指定任何關聯型別、生命週期或常數（但必須指定輸入型別）——特徵物件型別必須指定所有型別：

```rust
fn consume_foo<T: Foo<I1, I2>>(t: T) // this is valid
fn consume_obj(t: Box<Foo<I1, I2>>)  // this is NOT valid

// but this IS valid:
fn consume_obj(t: Box<Foo<I1, I2, Output1 = O2, Output2 = O2, 'a = 'static, C = true>>)
```

在此設計中，顯然沒有非 `Self` 型別作為特徵物件的一部分被擦除。但它留下了稍後放寬此限制的空間：在此設計下不被允許的特徵物件型別可以在某個後續設計中賦予含義。

### 固有關聯項目

所有關聯項目也可以在固有 `impl` 中使用，因此如下的定義是被允許的：

```rust
struct MyGraph { ... }
struct MyNode { ... }
struct MyEdge { ... }

impl MyGraph {
    type N = MyNode;
    type E = MyEdge;

    // Note: associated types in scope, just as with trait bodies
    fn has_edge(&self, &N, &N) -> bool {
        ...
    }
    ...
}
```

固有關聯項目的引用方式類似於特徵關聯項目：

```rust
fn distance(g: &MyGraph, from: &MyGraph::N, to: &MyGraph::N) -> uint { ... }
```

然而，注意輸出約束對固有輸出沒有意義：

```rust
// This is *not* a legal type:
MyGraph<N = SomeNodeType>
```

### 輸入/輸出型別區分

在設計引用某些未知型別的特徵時，你現在可以選擇將該型別作為輸入參數，或將其指定為輸出關聯型別。這個決定有什麼影響？

#### 一致性影響

輸入型別用於決定哪個 `impl` 匹配，即使對於相同的 `Self` 型別也是如此：

```rust
trait Iterable1<A> {
    type I: Iterator<A>;
    fn iter(self) -> I;
}

// These impls have distinct input types, so are allowed
impl Iterable1<u8> for Foo { ... }
impl Iterable1<char> for Foo { ... }

trait Iterable2 {
    type A;
    type I: Iterator<A>;
    fn iter(self) -> I;
}

// These impls apply to a common input (Foo), so are NOT allowed
impl Iterable2 for Foo { ... }
impl Iterable2 for Foo { ... }
```

更正式地說，*一致性*屬性修訂如下：

- 給定一個特徵及其所有型別參數的值（輸入，包括 `Self`），最多只有一個適用的 `impl`。

在[特徵改革 RFC](https://github.com/rust-lang/rfcs/pull/48) 中，一致性透過維護另外兩個關鍵屬性來保證，修訂如下：

*孤兒檢查*：每個實作必須滿足以下條件之一：

1. 被實作的特徵（如果有的話）必須定義在當前 crate 中。
2. 至少一個輸入型別參數（包括但不一定是 `Self`）必須符合以下文法，其中 `C` 是在當前 crate 中定義的 struct 或 enum：

       T = C
         | [T]
         | [T, ..n]
         | &T
         | &mut T
         | ~T
         | (..., T, ...)
         | X<..., T, ...> where X is not bivariant with respect to T

*重疊實例*：沒有兩個實作可以用相同的輸入型別參數集合進行實例化。

更多關於這些屬性的討論，請參見[特徵改革 RFC](https://github.com/rust-lang/rfcs/pull/48)。

#### 型別推導影響

最後，*輸出*型別參數可以在基於輸入型別參數有匹配的 `impl` 時立即被推導/解析。由於上述一致性屬性，最多只能有一個。

另一方面，即使只有一個適用的 `impl`，型別推導也*不*允許從中推導輸入型別參數。此限制使得確保 *crate 串接*成為可能：新增另一個 crate 可能會為給定的特徵新增 `impl`，如果型別推導依賴於此類 `impl` 的不存在，匯入一個 crate 可能會破壞現有程式碼。

在實務中，這些推導好處可能相當有價值。例如，在本 RFC 開頭給出的 `Add` 特徵中，一旦輸入型別已知，`Sum` 輸出型別就立即可知，這可以避免需要型別標註。

### 限制

這裡提出的關聯項目的主要限制特別是關於關聯*型別*。你可能會想寫一個像以下這樣的特徵：

```rust
trait Iterable {
    type A;
    type I: Iterator<&'a A>; // what is the lifetime here?
    fn iter<'a>(&'a self) -> I;  // and how to connect it to self?
}
```

問題在於，實作這個特徵時，`iter` 的返回型別 `I` 通常必須依賴於 self 的*生命週期*。例如，`Vec` 中對應的方法看起來像這樣：

```rust
impl<T> Vec<T> {
    fn iter(&'a self) -> Items<'a, T> { ... }
}
```

這意味著，給定一個 `Vec<T>`，不存在用於迭代的*單一*型別 `Items<T>`——而是存在一個型別*族群*，每個輸入生命週期對應一個。換言之，`Iterable` 中的關聯型別 `I` 需要是「高階的」：不僅是單一型別，而是一個族群：

```rust
trait Iterable {
    type A;
    type I<'a>: Iterator<&'a A>;
    fn iter<'a>(&self) -> I<'a>;
}
```

在這種情況下，`I` 由生命週期參數化，但在其他情況下（如 `map`），關聯型別需要由型別參數化。

一般而言，這種高階型別（HKTs）是 Rust 中被大量請求的功能，它們將擴展關聯型別的適用範圍。但高階型別的設計和實作本身就是一項重大投入。本 RFC 的觀點是，關聯項目帶來了穩定我們現有特徵（並新增一些關鍵特徵）所需的最重要變更，而 HKTs 將允許我們在未來定義重要的特徵，但對於 1.0 而言並非必要。

#### 編碼高階型別

話雖如此，值得指出的是，高階型別的變體可以在這裡提出的系統中進行編碼。

例如，上面的 `Iterable` 範例可以用以下有些迂迴的風格來撰寫：

```rust
trait IterableOwned {
    type A;
    type I: Iterator<A>;
    fn iter_owned(self) -> I;
}

trait Iterable {
    fn iter<'a>(&'a self) -> <&'a Self>::I where &'a Self: IterableOwned {
        IterableOwned::iter_owned(self)
    }
}
```

這裡的想法是定義一個特徵，以 HKTs 的參數作為輸入型別/生命週期參數。在這種情況下，特徵實作在型別 `&'a Self` 上，其中包含了生命週期參數。

事實上，我們可以將此技術推廣到編碼任意 HKTs：

```rust
// The kind * -> *
trait TypeToType<Input> {
    type Output;
}
type Apply<Name, Elt> where Name: TypeToType<Elt> = Name::Output;

struct Vec_;
struct DList_;

impl<T> TypeToType<T> for Vec_ {
    type Output = Vec<T>;
}

impl<T> TypeToType<T> for DList_ {
    type Output = DList<T>;
}

trait Mappable
{
    type E;
    type HKT where Apply<HKT, E> = Self;

    fn map<F>(self, f: E -> F) -> Apply<HKT, F>;
}
```

雖然上述內容展示了關聯型別和 `where` 子句的多功能性，但作為在 `libstd` 中使用的方式，它可能太過 hack 而不可行。

#### 泛型程式碼中的關聯常數

如果關聯常數的值取決於型別參數（包括 `Self`），它就不能在常數運算式中使用。此限制幾乎肯定會在未來被解除，但這引出了超出本 RFC 範圍的問題。

## 分階段實施

關聯生命週期可能在 1.0 的時間框架內不是必要的。雖然我們目前有一些按生命週期參數化的特徵，但其中大多數在 DST 落地後就可以消除。

另一方面，一旦關聯型別已經實作，關聯生命週期的實作可能是微不足道的。

## 其他互動

### 與隱含限定的互動

作為[隱含限定](http://smallcultfollowing.com/babysteps/blog/2014/07/06/implied-bounds/)概念的一部分，可能希望將以下寫法：

```rust
fn pick_node<G>(g: &G) -> &<G as Graph>::N
```

視為以下的語法糖：

```rust
fn pick_node<G: Graph>(g: &G) -> &<G as Graph>::N
```

但此功能可以稍後作為通用隱含限定 RFC 的一部分輕鬆新增。

### 前瞻：`impl` 的特化

在未來，我們可能希望放寬「重疊實例」規則，以便可以提供「全面」的特徵實作，然後針對特定型別進行「特化」。例如：

```rust
trait Sliceable {
    type Slice;
    // note: not using &self here to avoid need for HKT
    fn as_slice(self) -> Slice;
}

impl<'a, T> Sliceable for &'a T {
    type Slice = &'a T;
    fn as_slice(self) -> &'a T { self }
}

impl<'a, T> Sliceable for &'a Vec<T> {
    type Slice = &'a [T];
    fn as_slice(self) -> &'a [T] { self.as_slice() }
}
```

但接下來有一個困難的問題：

```
fn dice<A>(a: &A) -> &A::Slice where &A: Sliceable {
    a // is this allowed?
}
```

在這裡，全面和特化的實作提供了不相容的關聯型別。當泛型地使用特徵時，我們可以假設關聯型別是什麼？如果我們假設它是全面的那個，型別可能在單態化期間（特化生效時）發生改變！

本 RFC *確實*允許泛型程式碼「看到」由全面實作提供的關聯型別，所以這是一個潛在問題。

我們建議的策略如下。如果在將來某個時候我們希望新增特化，特徵將必須*明確選擇加入*。對於這樣的特徵，我們*不*會允許泛型程式碼「看到」全面實作的關聯型別；相反，輸出型別只有在所有輸入型別都是具體已知時才可見。此方法與本 RFC 向後相容，而且可能在任何情況下都是一個好主意。

## 替代方案

### 透過元組型別的多重分派

本 RFC 透過使特徵型別參數成為匹配的輸入，關聯型別成為輸出，來釐清特徵匹配。

一個更激進的替代方案是*移除特徵的型別參數*，改為透過獨立的多重分派機制來支援多個輸入型別。

在此設計中，`Add` 特徵將以如下方式撰寫和實作：

```rust
// Lhs and Rhs are *inputs*
trait Add for (Lhs, Rhs) {
    type Sum; // Sum is an *output*
    fn add(&Lhs, &Rhs) -> Sum;
}

impl Add for (int, int) {
    type Sum = int;
    fn add(left: &int, right: &int) -> int { ... }
}

impl Add for (int, Complex) {
    type Sum = Complex;
    fn add(left: &int, right: &Complex) -> Complex { ... }
}
```

特徵定義中的 `for` 語法用於多重分派特徵，這裡表示 `impl` 必須是對分別綁定到 `Lhs` 和 `Rhs` 的型別對。`add` 函式可以用 UFCS 風格呼叫，寫成：

```rust
Add::add(some_int, some_complex)
```

*元組方法的優點*：

- 它不強制區分 `Self` 和其他輸入型別，這在某些情況下（包括像 `Add` 這樣的二元運算子）可能是人為的。

- 使得無需指定特徵即可指定輸入型別成為可能：`<(A, B)>::Sum` 而非 `<A as Add<B>>::Sum`。

*元組方法的缺點*：

- 當你*確實*需要方法而非函式時，它更為痛苦。

- 在限定中使用時需要 `where` 子句：`where (A, B): Trait` 而非 `A: Trait<B>`。

- 它給出了兩種撰寫單一分派的方式：要麼不用 `for`，要麼用帶有單元素元組的 `for`。

- 單一/多重分派特徵之間有某種不協調的區別，使後者感覺像是「附加上去的」。

- 元組語法作為其型別的綁定器是不尋常的，而 `Trait<A, B>` 語法則不是。

- 相關地，特徵的泛型語法基於語言中泛型的其他用途可以立即被理解（一個特徵族群），而元組表示法則獨立存在。

- 對於特徵物件的故事不太清晰（儘管在本 RFC 中 `Self` 是唯一被擦除的輸入型別這一事實可能看起來有些武斷）。

綜合來看，基於泛型的方法似乎更適合語言設計，尤其是在其與方法和物件系統的互動方面。

### 向後相容版本

另一個替代方案是允許特徵型別參數既可以是輸入也可以是輸出，用關鍵字 `in` 標記輸入：

```rust
trait Add<in Rhs, Sum> {
    fn add(&Lhs, &Rhs) -> Sum;
}
```

這將提供一種現在就新增多重分派的方式，然後在稍後新增關聯項目而不造成破壞。如果此外，輸出型別必須在所有輸入型別之後，甚至可能在稍後將像上面 `Sum` 這樣的輸出型別參數遷移為關聯型別。

這也許是一個合理的備案，但同時引入一個乾淨的設計同時包含多重分派和關聯項目似乎更好。

## 未解決問題

### 超級特徵

本 RFC 很大程度上忽略了超級特徵。

目前，超級特徵的實作將它們等同於約束 `Self` 的 `where` 子句，本 RFC 不提議改變這一點。然而，後續的 RFC 應該澄清這是超級特徵的預期語義。

注意，這種對超級特徵的處理，特別是與提議的作用域規則一致，後者不將超級特徵的項目帶入子特徵主體的作用域中；它們必須透過 `Self::item_name` 來存取。

### `where` 子句中的等式約束

本 RFC 允許對關聯型別的型別等式約束，但不為 `where` 子句提出類似的功能。這將是後續 RFC 的主題。

### 同一特徵的多重特徵物件限定

這裡的設計使得可以撰寫多次提及同一特徵但具有不同輸入的限定或特徵物件：

```rust
fn mulit_add<T: Add<int> + Add<Complex>>(t: T) -> T { ... }
fn mulit_add_obj(t: Box<Add<int> + Add<Complex>>) -> Box<Add<int> + Add<Complex>> { ... }
```

這似乎是一個潛在有用的功能，對限定來說應該沒有問題，但可能對虛擬函式表有影響，使其對特徵物件產生問題。是否允許這樣的特徵組合可能取決於尚不清楚的實作考量。

### match 模式中的泛型關聯常數

允許在 match 模式中使用依賴於型別參數的常數似乎是可取的，但不清楚如何在仍然檢查 match 分支的窮盡性和可達性的同時做到這一點。最有可能這需要新的 where 子句形式來約束關聯常數值。

目前，我們只是暫時擱置這個問題。

### 陣列大小中的泛型關聯常數

能夠在泛型程式碼中使用特徵關聯常數將是有用的。

```rust
// Shouldn't this be OK?
const ALIAS_N: usize = <T>::N;
let x: [u8; <T>::N] = [0u8; ALIAS_N];
// Or...
let x: [u8; T::N + 1] = [0u8; T::N + 1];
```

然而，這會造成一些問題。在型別檢查中，我們需要證明泛型對任何 `T` 都有效，以下情況我們該怎麼辦？

```rust
let x: [u8; T::N + T::N] = [0u8; 2 * T::N];
```

我們希望至少處理一些明顯的情況（例如證明 `T::N == T::N`），但不嘗試證明關於算術的任意陳述。如何做到這一點的問題被延後處理。
