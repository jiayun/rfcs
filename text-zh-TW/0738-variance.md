> 本文為 [RFC 0738](https://rust-lang.github.io/rfcs/0738-variance.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-12-19
- RFC PR：[rust-lang/rfcs#738](https://github.com/rust-lang/rfcs/pull/738)
- Rust Issue：[rust-lang/rust#22212](https://github.com/rust-lang/rust/issues/22212)

## 摘要

- 使用推論來決定輸入型別參數的*變異數*。
- 將未受約束的型別/生命週期參數視為錯誤。
- 改造變異數標記，使其更直覺且數量更少。
  事實上，只有兩個：`PhantomData` 和 `PhantomFn`。
- 將 `PhantomData` 的概念整合到其他自動化編譯器分析中，
  特別是 OIBIT，否則它可能被誤導而產生不正確的結果。

## 動機

### 為什麼變異數是好的

目前，所有型別參數都是不變的。這在生命週期方面可能會造成問題。一個特別常見的問題範例出現在 `Option` 的使用上。以下是一個簡單的例子。考慮這個包含兩個參照的結構體：

```
struct List<'l> {
    field1: &'l int,
    field2: &'l int,
}

fn foo(field1: &int, field2: &int) {
    let list = List { field1: field1, field2: field2 };
    ...
}

fn main() { }
```

這裡函式 `foo` 接受兩個具有不同生命週期的參照。變數 `list` 最終會以兩者的交集生命週期（大概是 `foo` 的函式本體）來實例化。這是好的。

如果我們修改這個程式，使其中一個參照變成可選的，我們會發現它出現編譯錯誤：

```
struct List<'l> {
    field1: &'l int,
    field2: Option<&'l int>,
}

fn foo(field1: &int, field2: Option<&int>) {
    let list = List { field1: field1, field2: field2 };
        // 錯誤：無法推論出適當的生命週期
    ...
}

fn main() { }
```

原因在於 `Option` 對其引數型別是*不變*的，這意味著 `field1` 和 `field2` 的生命週期必須*完全*匹配。僅有共同子集是不夠的。這並不好。

### 什麼是變異數

[變異數][v]是一個通用概念，出現在所有結合了子型別和泛型型別的語言中。然而，因為在 Rust 中所有的子型別關係都與生命週期參數的使用有關，Rust 以一種非常特定的方式使用變異數。基本上，變異數是一種判定，決定何時可以對生命週期進行近似處理（根據上下文，使其變大或變小）。

讓我舉幾個例子來嘗試闡明變異數是如何運作的。考慮這個簡單的結構體 `Context`：

```rust
struct Context<'data> {
    data: &'data u32,
    ...
}
```

這裡 `Context` 結構體有一個生命週期參數 `data`，代表它所參照的某些資料的生命週期。現在讓我們假設資料的生命週期是某個我們稱為 `'x` 的生命週期。如果我們有一個型別為 `Context<'x>` 的上下文 `cx`，那麼（例如）在需要 `Context<'y>` 型別值的地方傳遞 `cx` 是可以的，只要 `'x : 'y`（「`'x` 活得比 `'y` 久」）。也就是說，可以將 `'x` 近似為一個較短的生命週期如 `'y`。這是合理的，因為透過將 `'x` 改為 `'y`，我們只是假裝資料的生命週期比實際的更短，這不會造成任何危害。以下是一個範例：

```rust
fn approx_context<'long,'short>(t: &Context<'long>, data: &'short Data)
    where 'long : 'short
{
    // 這裡我們將 'long 近似為 'short，但這是完全安全的。
    let u: &Context<'short> = t;
    do_something(u, data)
}

fn do_something<'x>(t: &Context<'x>, data: &'x Data) {
   ...
}
```

這種情況在 Rust 中傳統上被稱為「逆變」，儘管有人（相當有說服力地）認為[「協變」是更好的術語][391]。無論如何，本 RFC 通常在公開暴露的 API 和語言部分中放棄了「變異數」術語，使這成為一個無關緊要的問題（然而在本 RFC 中，我將繼續稱可以縮短的生命週期為「逆變」，因為這是我們過去使用的術語）。

[391]: https://github.com/rust-lang/rfcs/issues/391

接下來讓我們考慮一個具有內部可變性的結構體：

```rust
struct Table<'arg> {
    cell: Cell<&'arg Foo>
}
```

在 `Table` 的情況下，編譯器對生命週期 `'arg` 進行任何近似都是不安全的。這是因為 `'arg` 出現在可變位置（`Cell` 的內部）。讓我展示如果我們確實允許 `'arg` 被近似會發生什麼：

```rust
fn innocent<'long>(t: &Table<'long>) {
    {
        let foo: Foo = ..;
        evil(t, &foo);
    }
    t.cell.get() // 讀取已被銷毀的 `foo`
}

fn evil<'long,'short>(t: &Table<'long>, s: &'short Foo)
    where 'long : 'short
{
    // 以下賦值是不合法的，但如果允許近似就會合法
    let u: &Table<'short> = t;
    u.cell.set(s);
}
```

這裡函式 `evil()` 將 `t.cell` 的內容改為指向生命週期比 `t` 原本更短的資料。這是不好的，因為呼叫者仍然持有舊的型別（`Table<'long>`）且不知道已經插入了生命週期較短的資料。（這傳統上被稱為「不變」。）

最後，有些情況下可以將生命週期變*長*，但不能變短。這出現在（例如）`fn(&'a u8)` 這樣的型別中，它可以安全地被視為 `fn(&'static u8)`。

[v]: http://en.wikipedia.org/wiki/Covariance_and_contravariance_%28computer_science%29

### 為什麼變異數應該被推論

實際上，生命週期參數已經有變異數的概念，而且這個變異數是完全推論出來的。事實上，型別參數的正確變異數*也*正在被推論，我們只是大部分忽略了它。（它並非完全被忽略；它會影響生命週期的變異數。）

我們選擇推論而非宣告的主要原因是，變異數是相當棘手的事情。大多數時候，必須去思考它是很煩人的，因為它是純機械性的。今天在 Rust 中它不時出現的主要原因（具體來說，在上述範例中）是因為我們*忽略*了推論的結果，而只是讓所有東西都是不變的。

但事實上還有另一個偏好推論的原因。當手動指定變異數時，很容易將那些手動規格弄錯。後面有一個作者犯了這種錯誤的例子，但使用本 RFC 中描述的機制來引導推論實際上得到了正確的解決方案。

### 邊角情況：未使用的參數和僅在不安全程式碼中使用的參數

不幸的是，變異數推論只有在型別參數實際上被*使用*時才有效。否則，就沒有資料可供依據。你可能認為參數總是會被使用，但事實並非如此。特別是，有些型別具有「幻影」型別或生命週期參數，它們並未在型別本體中使用。這通常發生在不安全程式碼中：

    struct Items<'vec, T> { // 未使用的生命週期參數 'vec
        x: *mut T
    }

    struct AtomicPtr<T> { // 未使用的型別參數 T
        data: AtomicUint  // 實際上代表一個原子可變的 *mut T
    }

由於這些參數未被使用，推論可以合理地得出 `AtomicPtr<int>` 和 `AtomicPtr<uint>` 是可互換的結論：畢竟沒有型別為 `T` 的欄位，那麼它的值是什麼又有什麼差別呢？這是不好的（事實上，我們今天對於生命週期確實有這種行為，這是一個常見的錯誤來源）。

為了避免這個風險，本 RFC 提議將變異數未受約束的型別或生命週期參數視為錯誤。幾乎在所有情況下，正確的做法是移除有問題的參數或插入一個*標記型別*。標記型別基本上是告知推論引擎假裝型別參數以特定方式被使用。它們將在下一節中討論。

### 改造標記型別

#### UnsafeCell 型別

如同今天一樣，`UnsafeCell<T>` 型別為 `rustc` 所熟知，且對其型別參數 `T` 始終被視為不變的。

#### 幻影資料

本 RFC 提議用單一型別 `PhantomData` 取代現有的標記型別（`CovariantType`、`ContravariantLifetime` 等）：

```rust
// 表示邏輯上存在但型別系統無法看到的型別 `T` 的資料。
// 此型別對 `T` 是協變的。
struct PhantomData<T>;
```

`PhantomData` 的實例用於表示邏輯上存在但型別系統無法看到的資料。`PhantomData` 對其型別參數 `T` 是協變的。以下是標準函式庫中 `PhantomData` 的一些使用範例：

```rust
struct AtomicPtr<T> {
    data: AtomicUint,

    // 表現得就像我們可以觸及一個 `*mut T` 以影響變異數。
    // 這將使 `AtomicPtr` 對 `T` 是*不變*的（因為 `T` 出現在
    // `mut` 修飾符之下）。
    marker: PhantomData<*mut T>,
}

pub struct Items<'a, T: 'a> {
    ptr: *const T,
    end: *const T,

    // 表現得就像我們可以觸及一個生命週期為 `'a` 的切片 `[T]`。
    // 對 `T` 產生協變，對 `'a` 產生適當的變異數
    //（使用 rfcs#391 的定義來說是協變）。
    marker: marker::PhantomData<&'a [T]>,
}
```

注意 `PhantomData` 可以根據需要產生協變、不變或逆變：

```rust
PhantomData<T>         // 協變
PhantomData<*mut T>    // 不變，但請參閱「未解決的問題」
PhantomData<Cell<T>>   // 不變
PhantomData<fn(T)>     // 逆變
```

更好的是，使用者不需要真正理解協變、不變或逆變這些術語，只需準確地建模型別系統應該假裝存在的資料類型即可。

**幻影資料的其他用途。** 事實證明，幻影資料是其他編譯器分析的重要概念。一個例子是 OIBIT 分析，它透過遞迴檢查結構體和列舉的欄位來決定某些 trait（如 `Send` 和 `Sync`）是否被實作。OIBIT 應該將幻影資料視為與一般欄位相同。另一個例子是正在進行的移除 `#[unsafe_dtor]` 註解的工作，這也有時需要類似性質的遞迴分析。

#### 幻影函式

標記型別 `PhantomData` 的一個限制是它無法用於約束出現在 trait 上的未使用參數。考慮以下範例：

```rust
trait Dummy<T> { /* T 在這裡從未被使用！ */ }
```

通常，trait 型別參數的變異數會根據它在 trait 方法中出現的位置來決定：但在這個情況下沒有方法。因此，我們引入兩個特殊的 trait，可以用來產生變異數。類似於 `PhantomData`，這些 trait 代表邏輯上存在但實際上不存在的介面部分：

    // 表現得就像有一個方法 `fn foo(A) -> R`。對 A 產生逆變，
    // 對 R 產生協變。
    trait PhantomFn<A,R>;

這些 trait 應該出現在 supertrait 列表中。例如，`Dummy` trait 可以修改如下：

```rust
trait Dummy<T> : PhantomFn() -> T { }
```

如你所見，`()` 標記法也可以與 `PhantomFn` 一起使用。

#### 指定標記 trait

除了幻影函式之外，還有一個便利的 trait `MarkerTrait`，旨在作為指定型別集合的 trait 的 supertrait。這些 trait 通常沒有方法，因此沒有對 `Self` 的實際使用。內建邊界就是一個好例子：

```rust
trait Copy : MarkerTrait { }
trait Sized : MarkerTrait { }
unsafe trait Send : MarkerTrait { }
unsafe trait Sync : MarkerTrait { }
```

`MarkerTrait` 不是語言內建的，也不被編譯器特別理解，它只是封裝了一個常見的模式。它的實作如下：

```rust
trait MarkerTrait for Sized? : PhantomFn(Self) -> bool { }
impl<Sized? T> MarkerTrait for T { }
```

直覺上，`MarkerTrait` 繼承 `PhantomFn(Self)` 是因為它「就好像」trait 是這樣定義的：

```rust
trait Copy {
    fn is_copyable(&self) -> bool { true }
}
```

這裡，型別參數 `Self` 出現在引數位置，這是逆變的。

**為什麼是逆變？** 要了解為什麼逆變是正確的，你必須考慮 `Self` 對標記 trait 而言是逆變意味著什麼。這意味著如果我有 `T : Copy` 的證據，那麼如果 `U <: T`，我可以用它作為 `U : Copy` 的證據。更形式化地說：

    (T : Copy) <: (U : Copy)   // 我可以在需要 `U:Copy` 的地方使用 `T:Copy`...
    U <: T                     // ...只要 `U <: T`

更直覺地說，這意味著如果一個型別 `T` 實作了該標記，那麼它所有的子型別也必須實作該標記。

因為在 Rust 中子型別完全與生命週期綁定，而大多數標記 trait 與生命週期正交，所以你在這裡做什麼選擇實際上很少有影響。但想像一下我們有一個要求 `'static` 的標記 trait（如今天的 `Send`，雖然這可能會改變）。如果我們讓標記 trait 對 `Self` 是協變的，那麼 `&'static Foo : Send` 可以被用作 `&'x Foo : Send` 對任意 `'x` 的證據，因為 `&'static Foo <: &'x Foo`：

    (&'static Foo : Send) <: (&'x Foo : Send) // 如果是協變的話...
    &'static Foo <: &'x Foo                   // ...我們會得到錯誤的關係

*有趣的小故事：作者曾一度認為協變才是正確的。直到嘗試將期望的行為表述為函式時，我才意識到我搞反了，並很快找到了上面給出的反例。這讓我確信，用資料和函式來表達變異數比直接推導正確結果更加可靠。*

## 詳細設計

大部分的詳細設計已在動機一節中涵蓋。

### 所需變更摘要

- 使用變異數結果來影響名義型別（結構體、列舉）的子型別關係。
- 對 trait 的輸出型別參數使用變異數。
- trait 的輸入型別參數被視為不變的。
- 變異數對 impl 或 fn 上的型別參數沒有影響；
  它們在每次使用時都會被重新實例化。
- 如果推論未找到某個型別或生命週期參數的任何使用，*且*該參數未在某個 where 子句的關聯型別繫結中受到約束，則回報錯誤。

這些變更已大部分被實作。你可以在 [nikomatsakis 的儲存庫中的此分支][b]查看結果及其對標準函式庫的影響。不過請注意，截至撰寫本文時，程式碼在某些方面與本 RFC 略有出入（這顯然會盡快修正）。

[b]: https://github.com/nikomatsakis/rust/tree/variance-3

### 變異數推論演算法

我不會在此深入探討我們使用的推論演算法。它基於 Altidor 等人發表於 PLDI'11 的論文 ["Taming the Wildcards: Combining Definition- and Use-Site Variance"][taming] 的第 4 節。在[程式碼中][the code]也有相當詳細的（希望只是略微過時的）描述。

[taming]: http://people.cs.umass.edu/~yannis/variance-pldi11.pdf
[the code]: https://github.com/nikomatsakis/rust/blob/variance-3/src/librustc_typeck/variance.rs#L11-L205

### 雙變會產生錯誤

與今天的一個重大變更是，如果我們對任何型別或生命週期參數計算出雙變的變異數結果，我們將回報一個硬性錯誤。錯誤訊息會明確建議適當使用 `PhantomData` 或 `PhantomFn` 標記：

    type parameter `T` is never used; either remove it, or use a
    marker such as `std::kinds::marker::PhantomData`"

目標是盡可能具體地幫助使用者。幻影標記上的文件也應有助於引導使用者做出正確的選擇（能夠輕鬆地將文件附加到標記型別上，實際上是我們採用標記型別的主要因素）。

### 關聯型別的規則

唯一的例外是當此型別參數實際上是由宣告在該型別上的 where 子句所隱含的輸出。作為為什麼這個區分很重要的範例，考慮這裡宣告的 `Map` 型別：

```rust
struct Map<A,B,I,F>
where I : Iterator<Item=A>, F : FnMut(A) -> B
{
    iter: I,
    fn: F,
}
```

型別 `A` 和 `B` 都無法從 `Map` 內部宣告的欄位觸及，因此它們的變異數推論結果為雙變。然而，它們仍然是受約束的。在參數 `A` 的情況下，其值由型別 `I` 決定，而 `B` 由型別 `F` 決定（注意 [RFC 587][587] 將 `FnMut` 的回傳型別設為關聯型別）。

用於決定型別參數是否由其他型別參數隱含的分析，與 [RFC 447][447] 中指定的相同。

[447]: https://github.com/rust-lang/rfcs/blob/master/text/0447-no-unused-impl-parameters.md#detailed-design
[587]: https://github.com/rust-lang/rfcs/blob/master/text/0587-fn-return-should-be-an-associated-type.md

## 未來可能性

**使幻影資料和函式更加一等。** 我未來會考慮的一件事是將幻影資料和函式更深入地整合到語言中以改善可用性。這個想法是新增一個 phantom 關鍵字，然後允許在結構體和 trait 中分別明確宣告幻影欄位和函式：

```rust
// 不再寫成
struct Foo<T> {
    pointer: *mut u8,
    _marker: PhantomData<T>
}
trait MarkerTrait : PhantomFn(Self) {
}

// 而是寫成：
struct Foo<T> {
    pointer: *mut u8,
    phantom T
}
trait MarkerTrait {
    phantom fn(Self);
}
```

幻影欄位在建立型別實例時不需要指定，且（因為是匿名的）永遠無法被命名。它們的存在僅僅是為了輔助分析。這將大大改善幻影標記的可用性。

## 替代方案

**當型別或生命週期參數未使用時預設為特定的變異數。** 先前的 RFC 倡導這種方法，主要是因為標記被認為使用起來很煩人。然而，經過一些討論，似乎更謹慎的做法是做出較小的變更並保留明確的宣告。影響這個決定的一些因素：

- 幻影資料對於其他分析（如 OIBIT）的重要性。
- 許多未使用的生命週期參數（以及一些未使用的型別參數）實際上是完全不必要的。預設為特定的變異數無法幫助識別這些情況（儘管更好的死碼 lint 可能可以）。
- 除了不變之外，沒有一個預設值總是正確的，而不變通常又太強了。
- 幻影型別參數本來就相對罕見。

**移除變異數推論並使用完全明確的宣告。** 變異數推論是我們在型別宣告之間進行非局部推論的罕見情況。使用明確的宣告可能看起來更一致。然而，變異數宣告眾所周知地難以理解。我們無法想出一組合適的關鍵字或其他系統，讓人覺得足夠輕量。此外，與幻影資料和函式方法相比，明確註解更容易出錯（參見標記 trait 一節中的範例）。

## 未解決的問題

有一個重要的未解決問題：處理 `*mut` 指標的正確方式。最近揭示了雖然目前對 `*mut T` 的處理是正確的，但它在實務中經常產生過於保守的推論結果。目前推論將 `*mut T` 視為對 `T` 不變的：這是正確且健全的，因為 `*mut` 代表可別名的可變資料，而 `*mut T` 的子型別關係是 `*mut T <: *mut U 若且唯若 T=U`。

然而，在實務中，`*mut` 指標經常被用來構建安全的抽象，而這些抽象的 API 實際上並不允許別名突變。例子包括 `Vec`、`Rc`、`HashMap` 等等。在所有這些情況下，正確的變異數是協變——但由於對 `*mut` 的保守處理，所有這些型別都被推論為不變的結果。

這個問題的完整解決方案似乎有兩個部分。首先，為了方便和抽象，我們本來就不應該在原始的 `*mut` 指標上構建安全抽象。我們應該在標準函式庫中有幾個方便的新型別，如 `ptr::Unique`，它們也可以幫助處理 OIBIT 條件和 `NonZero` 最佳化。在我的分支中，我使用了現有的（但不穩定的）型別 `ptr::Unique` 作為主要角色，它基本上是一種「不安全的 box」。`Unique` 應該確保它對其引數是協變的。

然而，這引發了如何在底層實作 `Unique` 以及一般如何處理 `*mut T` 的問題。有幾種選項：

1. 改變 `*mut` 使其行為像 `*const`。不幸的是，這意味著引入共享可變性的抽象有責任為此添加幻影資料，類似於 `PhantomData<*const Cell<T>>`。這似乎不直觀且不自然。

2. 重寫安全抽象以使用 `*const`（甚至 `usize`）代替 `*mut`，僅在有 `&mut self` 方法時才轉型為 `*mut`。這可能是最保守的選項。

3. 改變變異數以完全忽略 `*mut` 的被參照型別。新增一個 lint 來偵測具有 `*mut T` 型別的型別，並要求某種明確的標記來涵蓋 `T`。這可能是最明確的選項。與選項 1 一樣，它造成了變異數計算和子型別關係分歧的奇怪情況。

目前我傾向於選項 2。
