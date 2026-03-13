> 本文為 [RFC 0439](https://rust-lang.github.io/rfcs/0439-cmp-ops-reform.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-03
- RFC PR: [rust-lang/rfcs#439](https://github.com/rust-lang/rfcs/pull/439)
- Rust Issue: [rust-lang/rfcs#19148](https://github.com/rust-lang/rust/issues/19148)

## 摘要

本 RFC 針對 1.0 前的準備工作，提出了對 `cmp` 和 `ops` 模組的若干設計改進。推動這些改進的動力，除了穩定化的需求之外，還在於我們新增了幾項重要的語言特性（例如多重分派），這些特性對設計有很大的影響。重點摘要如下：

* 讓基本的一元和二元運算子以傳值方式運作，並使用關聯型別。
* 將比較運算子一般化，使其能夠跨不同型別運作；移除 `Equiv`。
* 重構切片記法，改用*範圍記法*，使特殊特徵不再是必要的。
* 新增 `IndexSet` 以更好地支援映射（map）。
* 全面釐清所有權語意。

## 動機

運算子和比較特徵（trait）扮演著雙重角色：它們既是編譯器已知的語言項目（lang item），也是需要被穩定化的函式庫 API。

雖然這些特徵一直相當穩定，但語言本身近來發生了很多變化，包括加入多重分派（multidispatch）、關聯型別（associated types），以及方法解析（method resolution）的變化（尤其是圍繞智慧指標的部分）。這些都是影響特徵最佳設計的因素。

既然這些語言特性在 1.0 時的運作方式已經相當清晰，我們就有足夠的資訊來對比較和運算子特徵的建構做出最終決定。這正是本 RFC 所要達成的目標。

## 詳細設計

`cmp` 和 `ops` 中的特徵可以分為幾個類別，為了便於管理，本 RFC 分別討論各個類別：

* 基本運算子：
  * 一元：`Neg`、`Not`
  * 二元：`Add`、`Sub`、`Mul`、`Div`、`Rem`、`Shl`、`Shr`、`BitAnd`、`BitOr`、`BitXor`
* 比較：`PartialEq`、`PartialOrd`、`Eq`、`Ord`、`Equiv`
* 索引與切片：`Index`、`IndexMut`、`Slice`、`SliceMut`
* 特殊特徵：`Deref`、`DerefMut`、`Drop`、`Fn`、`FnMut`、`FnOnce`

### 基本運算子

基本運算子包含算術和位元記法，涵蓋一元和二元運算子。

#### 現有設計

以下是兩個基本運算子特徵的範例，分別為一元和二元：

```rust
pub trait Not<Result> {
    fn not(&self) -> Result;
}

pub trait Add<Rhs, Result> {
    fn add(&self, rhs: &Rhs) -> Result;
}
```

其餘運算子遵循相同的模式。請注意，`self` 和 `rhs` 是以參考（reference）方式傳遞，編譯器會為運算元*隱式*地引入 `&`。

這些特徵也將 `Result` 作為[*輸入*](https://github.com/rust-lang/rfcs/pull/195)型別。

#### 提議設計

本 RFC 提議將 `Result` 改為關聯（輸出）型別，並讓特徵以傳值方式運作：

```rust
pub trait Not {
    type Result;
    fn not(self) -> Result;
}

pub trait Add<Rhs = Self> {
    type Result;
    fn add(self, rhs: Rhs) -> Result;
}
```

將 `Result` 改為關聯型別的理由很直接：它應該由 `Self` 和其他輸入型別唯一確定，將其設為關聯型別對型別推斷更有利，在型別約束（bound）中使用這些特徵時也更為簡潔。

讓這些特徵以傳值方式運作，是受到像 `DList` 串接這類使用情境的啟發——在這種情境中，你可能希望運算子在產生輸出時真正消耗（consume）運算元（例如將兩個串列焊接在一起）。

這也意味著編譯器不必為運算元引入隱式的 `&`，從而使使用這些運算子時的所有權語意更加清晰。

幸運的是，這樣做並不會損失表達能力，因為你總是可以在參考型別上實作特徵。然而，對於那些*確實*需要以參考方式傳遞的型別，人機工程學（ergonomics）上會有些微損失，因為你可能需要用 `&` 明確地借用運算元。但好處是所有權語意變得更加清晰：它們更接近一般的函式參數。

透過將 `Rhs` 保留為特徵的輸入型別，你可以透過[多重分派](https://github.com/rust-lang/rfcs/pull/195)對兩個運算元的型別進行多載。透過將 `Rhs` 預設為 `Self`，[未來](https://github.com/rust-lang/rfcs/pull/213)將可以直接寫 `T: Add` 作為 `T: Add<T>` 的簡寫，這是最常見的情況。

範例：

```rust
// Copy 型別的基本設定：
impl Add<uint> for uint {
    type Result = uint;
    fn add(self, rhs: uint) -> uint { ... }
}

// 對 Rhs 進行多載：
impl Add<uint> for Complex {
    type Result = Complex;
    fn add(self, rhs: uint) -> Complex { ... }
}

impl Add<Complex> for Complex {
    type Result = Complex;
    fn add(self, rhs: Complex) -> Complex { ... }
}

// 恢復傳參考語意：
impl<'a, 'b> Add<&'a str> for &'b str {
    type Result = String;
    fn add(self, rhs: &'a str) -> String { ... }
}
```

### 比較特徵

比較特徵為 `==` 和 `>` 等運算子提供多載。

#### 現有設計

比較是微妙的，因為某些型別（特別是 `f32` 和 `f64`）實際上無法提供完整的等價關係或全序關係。因此，現有設計將比較特徵分為「部分」變體（不保證完整等價關係/排序）和「全序」變體（繼承自部分變體，但提供更強的語意保證）。浮點型別實作部分變體，而運算子也委託給它們。但某些集合型別要求例如全序關係而非部分排序：

```rust
pub trait PartialEq {
    fn eq(&self, other: &Self) -> bool;

    fn ne(&self, other: &Self) -> bool { !self.eq(other) }
}

pub trait Eq: PartialEq {}

pub trait PartialOrd: PartialEq {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering>;
    fn lt(&self, other: &Self) -> bool { .. }
    fn le(&self, other: &Self) -> bool { .. }
    fn gt(&self, other: &Self) -> bool { .. }
    fn ge(&self, other: &Self) -> bool { .. }
}

pub trait Ord: Eq + PartialOrd {
    fn cmp(&self, other: &Self) -> Ordering;
}

pub trait Equiv<T> {
    fn equiv(&self, other: &T) -> bool;
}
```

此外，還有一個 `Equiv` 特徵，可用於比較*不同*型別的值是否相等，但不對應任何運算子語法糖。（它的引入部分是為了解決映射 API 中的一些問題，而這些問題現在已以不同的方式解決。）

比較特徵都以參考方式運作，編譯器會插入隱式的 `&` 以提升人機工程學體驗。

#### 提議設計

本 RFC 提議大致遵循相同的設計策略，但移除 `Equiv`，並透過多重分派對特徵進行一般化：

```rust
pub trait PartialEq<Rhs = Self> {
    fn eq(&self, other: &Rhs) -> bool;

    fn ne(&self, other: &Rhs) -> bool { !self.eq(other) }
}

pub trait Eq<Rhs = Self>: PartialEq<Rhs> {}

pub trait PartialOrd<Rhs = Self>: PartialEq<Rhs> {
    fn partial_cmp(&self, other: &Rhs) -> Option<Ordering>;
    fn lt(&self, other: &Rhs) -> bool { .. }
    fn le(&self, other: &Rhs) -> bool { .. }
    fn gt(&self, other: &Rhs) -> bool { .. }
    fn ge(&self, other: &Rhs) -> bool { .. }
}

pub trait Ord<Rhs = Self>: Eq<Rhs> + PartialOrd<Rhs> {
    fn cmp(&self, other: &Rhs) -> Ordering;
}
```

由於使用了預設值，這種一般化不會損失任何人機工程學體驗。然而，它使得*可以*多載 `==` 等記法來比較不同型別，而無需明確的型別轉換。（我們在 `std` 中究竟提供*哪些*多載，將取決於 API 穩定化的討論。）例如，這種更通用的設計將使我們能夠以比較記法取代 `iter::order` 子模組。

這個設計有個缺點：實作或派生（derive）`Eq`/`Ord` 時有些繁瑣，而這是最常見的情況。我們可能可以改進例如 `#[deriving(Ord)]`，使其自動派生 `PartialOrd`。關於更激進的設計，請參見「替代方案」一節（以及目前不可行的原因）。

### 索引與切片

有幾個特徵支援 `[]` 記法用於索引和切片。

#### 現有設計：

現有設計如下：

```rust
pub trait Index<Index, Sized? Result> {
    fn index<'a>(&'a self, index: &Index) -> &'a Result;
}

pub trait IndexMut<Index, Result> {
    fn index_mut<'a>(&'a mut self, index: &Index) -> &'a mut Result;
}

pub trait Slice<Idx, Sized? Result> for Sized? {
    fn as_slice_<'a>(&'a self) -> &'a Result;
    fn slice_from_or_fail<'a>(&'a self, from: &Idx) -> &'a Result;
    fn slice_to_or_fail<'a>(&'a self, to: &Idx) -> &'a Result;
    fn slice_or_fail<'a>(&'a self, from: &Idx, to: &Idx) -> &'a Result;
}

// SliceMut 類似...
```

索引和切片特徵的運作方式略有不同。對於 `Index`/`IndexMut`，回傳值會被*隱式*解參考，使得像 `v[i] = 3` 這樣的記法有意義。如果你想取得實際的參考，通常需要明確使用 `&`，例如 `&v[i]` 或 `&mut v[i]`（編譯器根據上下文決定使用 `Index` 還是 `IndexMut`）。這遵循了 C 語言的記法傳統。

另一方面，切片記法*不*自動解參考，因此需要特殊的 `mut` 標記：`v[mut 1..]`。

對於這兩個特徵，索引本身都是以參考方式傳遞的，編譯器會自動引入 `&`（所以你寫 `v[3]` 而不是 `v[&3]`）。

#### 提議設計

本 RFC 提議將切片設計重構為更模組化的元件，這作為副產品，將使切片自動解參考其結果（與索引保持一致）。後者是可取的，因為 `&mut v[1..]` 比 `v[mut 1..]` 更符合語言的其他慣例（也使借用語意更加明確）。

##### 索引的修訂

在新設計中，索引特徵以傳值方式接受索引，編譯器不再引入隱式的 `&`。這遵循了與上述 `Add` 相同的設計，原因也大致相同。這意味著在使用具有 `String` 鍵的映射時，將可以寫 `map["key"]` 而非 `map[*"key"]`，並且仍然可以寫 `v[3]` 用於向量。此外，`Result` 成為關聯型別，同樣遵循上述相同的設計：

```rust
pub trait Index<Idx> for Sized?  {
    type Sized? Result;
    fn index<'a>(&'a self, index: Idx) -> &'a Result;
}

pub trait IndexMut<Idx> for Sized? {
    type Sized? Result;
    fn index_mut<'a>(&'a mut self, index: Idx) -> &'a mut Result;
}
```

此外，本 RFC 提議另一個特徵 `IndexSet`，用於 `expr[i] = expr`：

```rust
pub trait IndexSet<Idx> {
    type Val;
    fn index_set<'a>(&'a mut self, index: Idx, val: Val);
}
```

（這個想法借鑒自 [@sfackler 的早期 RFC](https://github.com/rust-lang/rfcs/pull/159/files)。）

這個特徵的動機在於 `map["key"] = val` 這類情況，它應該對應到一個*插入*操作，而非可變查詢。以今日的設定，如果 "key" 不在映射中，該運算式將會發生 panic。

當然，`IndexSet` 和 `IndexMut` 有所重疊，因為 `expr[i] = expr` 可以用兩者之一來解讀。某些型別可能只實作 `IndexSet` 而不實作 `IndexMut`（例如，如果產生內部參考沒有意義的情況）。但對於同時提供兩者的型別，編譯器將使用 `IndexSet` 來解讀 `expr[i] = expr` 語法。（你仍然可以透過改寫為 `* &mut expr[i] = expr` 來使用 `IndexMut`，但這種情況可能極為罕見。）

##### 切片的修訂

切片記法的變更更為激進：本 RFC 提議完全移除切片特徵！替代方案是引入*範圍記法*，並在其上多載索引。

現有的切片記法允許你寫 `v[i..j]`、`v[i..]`、`v[..j]` 和 `v[]`。處理前三種情況的想法是加入以下語法脫糖（desugaring）：

```rust
i..j  ==>  Range(i, j)
i..   ==>  RangeFrom(i)
..j   ==>  RangeTo(j)

where

struct Range<Idx>(Idx, Idx);
struct RangeFrom<Idx>(Idx);
struct RangeTo<Idx>(Idx);
```

然後，若要實作切片記法，只需對 `Range`、`RangeFrom` 和 `RangeTo` 索引型別實作 `Index`/`IndexMut` 即可。

這樣可以減少特殊特徵和機制的數量。它使索引和切片更加一致（因為兩者都將隱式解參考其結果）；你將寫 `&mut v[1..]` 來取得可變切片。它也為範圍記法的其他用途打開了大門：

```
for x in 1..100 { ... }
```

因為重構後的設計更加模組化。

那麼 `v[]` 記法呢？提議是將其脫糖為 `v[FullRange]`，其中 `struct FullRange;`。

請注意，`..` 在文法中已有幾處使用，特別是固定長度陣列和函式式記錄更新（functional record update）。前者在型別層面使用，後者不會產生歧義：`Foo { a: x, .. bar}` 因為 `.. bar` 部分永遠不會被解析為運算式。

### 特殊特徵

最後，有幾個「特殊」特徵以超越基本運算子多載的方式與編譯器掛鉤。

#### `Deref` 和 `DerefMut`

`Deref` 和 `DerefMut` 特徵用於多載解參考，通常用於智慧指標。

現有特徵如下：

```rust
pub trait Deref<Sized? Result> {
    fn deref<'a>(&'a self) -> &'a Result;
}
```

但 `Result` 型別應改為關聯型別，規定一個智慧指標只能解參考到單一的其他型別（這對於圍繞解參考的推斷和其他機制也是必要的）：

```rust
pub trait Deref {
    type Sized? Result;
    fn deref<'a>(&'a self) -> &'a Result;
}
```

#### `Drop`

本 RFC 不對 `Drop` 特徵提出任何修改。

#### 閉包特徵

本 RFC 不對閉包特徵提出任何修改。現有設計如下：

```rust
pub trait Fn<Args, Result> {
    fn call(&self, args: Args) -> Result;
}
```

鑑於多重分派的運作方式，將 `Args` 和 `Result` 都保留為輸入型別是安全且更具彈性的（這意味著自定義實作可以對兩者進行多載）。特別是，這些特徵的語法糖無論如何都需要寫出所有這些型別。

這些特徵在 1.0 時*不應*被公開為 `#[stable]`，這意味著你將無法從[穩定版發布頻道](http://blog.rust-lang.org/2014/10/30/Stability.html)直接實作或使用它們。原因有幾個。其一，在用這些特徵作為約束時，通常希望使用語法糖 `Fn (T, U) -> V`，而這將是穩定的。保持特徵本身不穩定，讓我們有空間在未來修改其定義以支援[可變引數泛型（variadic generics）](https://github.com/rust-lang/rfcs/issues/376)。

## 缺點

主要缺點是實作上述內容需要一些時間，而這正是我們目前非常缺乏的資源。然而，穩定化 `cmp` 和 `ops` 一直是計畫的一部分，且必須在 1.0 前完成。

## 替代方案

### 比較特徵

我們可以對比較特徵追求更激進的修改：不讓 `PartialOrd` 成為 `Ord` 的超特徵（super trait），而是為所有 `T: Ord` 提供一個覆蓋性的 `PartialOrd` `impl`。不幸的是，這個設計在處理像元組（tuple）這樣的型別時會遇到問題——元組希望在所有元素都實作 `PartialOrd` 和 `Ord` 時，自身也實作這兩個特徵：你最終會得到重疊的 `PartialOrd` `impl`。雖然可以繞過這個問題，但代價是需要額外的語言特性（例如「負向約束（negative bounds）」——使 `impl` 僅在某些條件*不*成立時才適用的能力）。

由於這些其他修改不太可能在 1.0 前完成，本 RFC 採取了更保守的方式。

### 切片

我們可能想要放棄 `[]` 記法。這種記法的引入是為了改善人機工程學（從 `foo(v.as_slice())` 簡化為 `foo(v[])`），但現在[集合改革](https://github.com/rust-lang/rfcs/pull/235)已開始落地，我們可以改用 `foo(&*v)`。如果我們還有[解參考強制轉換（deref coercions）](https://github.com/rust-lang/rfcs/pull/241)，那就只需寫 `foo(&v)` 即可。

雖然 `&*v` 記法比 `v.as_slice()` 更具人機工程學，但對於語言的初學者來說，它也是一種令人望而生畏的記法，而他們很可能很快就會遇到這種情況。

本 RFC 作者認為，我們要嘛保留 `[]` 記法，要嘛提供解參考強制轉換，讓你只需說 `&v`。

## 未解決的問題

從長遠來看，我們應該支援像 `+=` 這樣的運算子多載，其實作通常比脫糖為 `+` 和 `=` 更有效率。然而，這可以向後相容地添加，並不會顯著阻礙函式庫穩定化，因此本 RFC 將其考量推遲到日後。
