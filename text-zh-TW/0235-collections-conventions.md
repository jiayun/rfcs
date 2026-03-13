> 本文為 [RFC 0235](https://rust-lang.github.io/rfcs/0235-collections-conventions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-10-29
- RFC PR #: [rust-lang/rfcs#235](https://github.com/rust-lang/rfcs/pull/235)
- Rust Issue #: [rust-lang/rust#18424](https://github.com/rust-lang/rust/issues/18424)

## 摘要

這是一份結合了*慣例規範*與*函式庫穩定化*的 RFC。目標是為 `std::collections` 建立一套命名與簽章慣例。

RFC 的主要組成部分包括：

* 移除 `collections` 中的大多數特徵。

* 解決「equiv」問題的一般性提案，並改善 `MaybeOwned`。

* 按需傳值（by-need values）與述詞（predicates）的多載模式。

* 朝向 `Iterable` 特徵的初步、向前相容步驟。

* 跨各種集合的一致性 API 慣例。

*感謝 @Gankro，他幫助收集 API 資訊並完成了此提案部分內容的初步整理。*

## 動機

此 RFC 旨在改善 `std::collections` 模組的設計，以準備進行 API 穩定化。以下各小節列出了若干需要解決的問題。

### 集合特徵

`collections` 模組定義了若干特徵：

* Collection
* Mutable
* MutableSeq
* Deque
* Map、MutableMap
* Set、MutableSet

目前的特徵設計存在若干問題：

* 最重要的問題：特徵未提供 `iter` 等迭代器方法。若沒有高階型別（higher-kinded types），就無法以簡潔的方式做到這一點，如 RFC 在下文中詳細說明。

* 可變與不可變特徵之間的拆分，對現有的集合而言動機不足。

* 這些特徵中定義的方法，與實作它們的具體集合所提供的方法組相比，顯得相對貧乏。

### API 分歧

儘管有目前的集合特徵，各種具體集合的 API 仍出現分歧；整體設計不夠一致，且存在許多不一致之處。

其中一個特別的問題是缺乏清晰的 API 設計指導原則。本 RFC 在過程中提出了若干原則。

### 為 `Vec` 和 `String` 提供切片 API

`String` 和 `Vec` 型別各自提供了字串與向量切片方法的有限子集，但如此限制 API 並無明確理由。目前，開發者不得不寫出諸如 `some_str.as_slice().contains(...)` 這樣的程式碼，既不符合人體工學，也不直觀。

### `Equiv` 問題

還有一個與切片相關的更微妙問題。使用擁有所有權的 `String` 鍵的 `HashMap` 很常見，但像查詢這樣的自然 API 並不好用：

```rust
fn find(&self, k: &K) -> Option<&V>
```

問題在於，由於 `K` 將是 `String`，`find` 函式要求一個 `&String` 值——而開發者通常希望使用更靈活的 `&str` 切片。特別是，使用字串字面量呼叫 `find` 需要寫成：

```rust
map.find(&"some literal".to_string())
```

這不符合人體工學，而且為了獲得某種意義上已經存在的借用，需要額外的記憶體配置。

目前的 `HashMap` API 透過提供一組額外的方法來解決此問題，這些方法使用了一個通用的「等價」概念，可以比較不同型別的值：

```rust
pub trait Equiv<T> {
    fn equiv(&self, other: &T) -> bool;
}

impl Equiv<str> for String {
    fn equiv(&self, other: &str) -> bool {
        self.as_slice() == other
    }
}

fn find_equiv<Q: Hash<S> + Equiv<K>>(&self, k: &Q) -> Option<&V>
```

這種方法有幾個缺點：

* 它需要為每個接受鍵參考的方法提供重複的 `_equiv` 變體。（這個缺點可能可以透過
  [多重分派（multidispatch）](https://github.com/rust-lang/rfcs/pull/195)來緩解。）

* 其正確性依賴於等價值產生相同的雜湊值，而這一點無法被檢查。

* 以 `String` 為鍵的雜湊映射非常常見，因此新手很可能會直接碰壁。首先，`find` 無法以預期方式工作。但 `find_equiv` 的簽章比 `find` 更難理解，而且它能解決問題這一點並不顯而易見。

* 它對 `HashMap` 而言是正確的 API，但對 `TreeMap` 等其他結構則無幫助，後者需要 `Ord` 的類似方案。

`TreeMap` API 目前以完全不同的方式處理此問題：

```rust
/// Returns the value for which f(key) returns Equal.
/// f is invoked with current key and guides tree navigation.
/// That means f should be aware of natural ordering of the tree.
fn find_with(&self, f: |&K| -> Ordering) -> Option<&V>
```

除了不夠方便（無法寫出 `map.find_with("some literal")`）之外，這個函式還會按照一種可能與樹的實際排序毫無關聯的順序來遍歷樹。

### `MaybeOwned`

有時一個函式事先不知道自己是否需要或產生某份資料的擁有所有權的副本，還是借用就夠了。一個典型的例子是 `from_utf8_lossy` 函式：

```rust
fn from_utf8_lossy<'a>(v: &'a [u8]) -> MaybeOwned<'a>
```

如果輸入是正確的 utf8 編碼，此函式將回傳一個字串切片——無需任何記憶體配置。但如果輸入含有無效的 utf8 字元，函式會配置一個新的 `String` 並插入 utf8「替換字元」。因此，回傳型別是一個 `enum`：

```rust
pub enum MaybeOwned<'a> {
    Slice(&'a str),
    Owned(String),
}
```

此介面使得只在必要時才進行記憶體配置成為可能，但 `MaybeOwned` 型別（及相關機制）有些特設化——且僅適用於 `String`/`str`。如果能有一個可跨多種型別使用的統一「可能擁有」抽象，會更理想。

### `Iterable`

`collections` 模組中一個常被請求的功能是 `Iterable` 特徵，用於表示「可以被迭代的值」。主要有兩個動機：

* *抽象化*。目前，你可以寫一個接受單一 `Iterator` 的函式，但無法寫一個接受容器並對其多次迭代的函式（可能帶有不同的可變性層級）。`Iterable` 特徵可以實現這一點。

* *人體工學*。你可以寫：

  ```rust
  for v in some_vec { ... }
  ```

  而不是：

  ```rust
  for v in some_vec.iter() { ... }
  ```

  以及 `consume_iter(some_vec)` 而不是 `consume_iter(some_vec.iter())`。

## 詳細設計

### 目前的集合

`std` 中目前可用的具體集合大致分為三類：

* 序列（Sequences）
    * Vec
    * String
    * Slices
    * Bitv
    * DList
    * RingBuf
    * PriorityQueue

* 集合（Sets）
    * HashSet
    * TreeSet
    * TrieSet
    * EnumSet
    * BitvSet

* 映射（Maps）
    * HashMap
    * TreeMap
    * TrieMap
    * LruCache
    * SmallIntMap

本 RFC 的主要目標是為每一組集合建立清晰且一致的 API。

在深入細節之前，應對這些集合進行一項高層次的變更。`PriorityQueue` 集合應重新命名為 `BinaryHeap`，遵循具體集合以其實作策略命名、而非以其所實作的抽象語義命名的慣例。我們最終可能希望 `PriorityQueue` 成為一個*特徵*，由多個具體集合實作。

`LruCache` 也可以基於類似的原因重新命名（它在實作中使用了 `HashMap`）。不過，其實作實際上對底層映射是泛型的，因此從長遠來看（隨著 HKT 和其他語言變更），`LruCache` 應該為底層映射添加一個型別參數，預設為 `HashMap`。

### 設計原則

* *以 `Iterator` 為中心*。`Iterator` 特徵是 Rust 集合函式庫的一大優勢。由於許多 API 都能產生迭代器，新增一個消耗迭代器的 API 非常強大——反之亦然。此外，迭代器效率很高，因為你可以鏈結多層修改而無需具體化中間結果。因此，在可能的情況下，集合 API 應努力與迭代器協同工作。

  特別是，一些現有的便利方法為了效能或人體工學原因而避開了迭代器。我們應該改善迭代器的人體工學和效能，使這些額外的便利方法不再必要，並讓*所有*集合都能從中受益。

* *最小化方法變體*。目前某些集合 API 的一個問題是方法變體的激增。例如，`HashMap` 就包含了*七個*以 `find` 開頭的方法！雖然每個方法都有其動機，但整體 API 可能令人困惑，尤其是對新手而言。

  在可能的情況下，我們應利用特徵系統，或找到其他抽象方式，以減少對方法變體的需求，同時保留其人體工學性和功能性。

* *保守主義*。新增 API 比移除 API 容易。本 RFC 對集合 API 的內容採取相當保守的立場。一般而言，API 應由各種使用情境清楚地驗證其必要性，無論是為了表達力、效能還是人體工學。

### 移除特徵

本 RFC 對集合特徵提出了一個相當激進的做法：與其改革它們，不如目前將它們全部移除。

與固有方法不同，特徵是「永久的」：對特徵幾乎沒有向後相容的修改方式。因此，對於像集合這樣基礎性的東西，謹慎行事、花時間把特徵設計好，是明智之舉。

#### 缺少迭代器方法

特別是，目前的特徵有一個明顯*錯誤*的地方：儘管 `iter` 等方法對於在 Rust 中使用集合至關重要，但特徵並未提供這些標準方法。遺憾的是，這個缺口是由於語言的不足所致，使得直接在特徵中定義迭代器方法變得不可能：

```rust
trait Iter {
    type A;
    type I: Iterator<&'a A>;    // what is the lifetime here?
    fn iter<'a>(&'a self) -> I; // and how to connect it to self?
}
```

問題在於，實作此特徵時，`iter` 的回傳型別 `I` 應取決於 self 的*生命週期*。例如，`Vec` 中對應的方法如下所示：

```rust
impl<T> Vec<T> {
    fn iter(&'a self) -> Items<'a, T> { ... }
}
```

這意味著，給定一個 `Vec<T>`，迭代並不對應單一型別 `Items<T>`——而是一個*型別族*，每個輸入生命週期對應一個型別。換句話說，`Iter` 中的關聯型別 `I` 需要是「高階的」：不只是單一型別，而是一個型別族：

```rust
trait Iter {
    type A;
    type I<'a>: Iterator<&'a A>;
    fn iter<'a>(&self) -> I<'a>;
}
```

在這種情況下，`I` 是以生命週期參數化的，但在其他情況下（如 `map`），關聯型別需要以型別參數化。

一般而言，這種高階型別（HKTs）是 Rust 中被高度請求的功能。但高階型別的設計和實作本身就是一項重大投入。

HKT 也將允許對智慧指標型別進行參數化，這在集合的上下文中有許多潛在的使用案例。

因此，本 RFC 的目標是在目前沒有 HKT 的情況下盡力而為，同時允許在 HKT 被添加時能夠優雅地遷移。

#### 持久化/不可變集合

目前集合特徵的另一個問題是可變與不可變版本之間的拆分。從長遠來看，我們可能希望提供*持久化*集合（允許非破壞性的「更新」，建立與舊集合共享大部分資料的新集合）。

然而，持久化集合 API 在 Rust 中尚未得到充分探索；在積累更多經驗之前，倉促地確定一組特徵是不明智的。

#### 移除的缺點

移除特徵而不提供替代方案有兩個主要缺點：

1. 無法再編寫使用泛型在某「種」集合（如 `Map`）上操作的程式碼。

2. 更難確保集合共享通用 API。

對於第（1）點，首先，如果 API 足夠一致，那麼從 `TreeMap` 切換到 `HashMap` 之類的轉換，只需修改很少幾行程式碼就能完成。其次，目前泛型程式設計非常有限，原因是無法進行迭代。最後，泛型集合程式設計是一個龐大的設計空間（在 C++ 中有很多先例），我們應該花時間積累各種具體集合的使用經驗，再確定設計。

對於第（2）點，首先，如下所述，目前的特徵已無法保持 API 的一致性。其次，本 RFC 就是解藥：我們事先為具體集合建立清晰的慣例和 API，並在這些基礎上穩定化，這將使日後新增特徵變得容易。

#### 為何不保留特徵並標記為「實驗性」？

移除的替代方案是保留特徵，但將其標記為實驗性，意圖以後進行根本性的修改。

這種策略相對於移除（考慮到上述論點）並沒有太多好處，但如果人們開始大量使用這些特徵，則有使其成為「事實上穩定」的風險。

### 解決 `_equiv` 和 `MaybeOwned` 問題

導致 `_equiv` 方法出現的基本問題是：

* `&String` 和 `&str` 並非相同型別。
* `&str` 型別更靈活，因此使用更廣泛。
* 為泛型型別 `T` 編寫的、接受參考 `&T` 的程式碼，在 `T` 被實例化為 `String` 時將不適用。

`&Vec<T>` 和 `&[T]` 的情況類似，隨著 DST 和自訂切片型別的出現，同樣的問題也會在其他地方出現。

#### `Borrow` 特徵

本 RFC 提議使用一個*特徵* `Borrow` 來以泛型方式連接借用資料與擁有所有權的資料：

```rust
/// A trait for borrowing.
trait Borrow<Sized? B> {
    /// Immutably borrow from an owned value.
    fn borrow(&self) -> &B;

    /// Mutably borrow from an owned value.
    fn borrow_mut(&mut self) -> &mut B;
}

// The Sized bound means that this impl does not overlap with the impls below.
impl<T: Sized> Borrow<T> for T {
    fn borrow(a: &T) -> &T {
        a
    }
    fn borrow_mut(a: &mut T) -> &mut T {
        a
    }
}

impl Borrow<str> for String {
    fn borrow(s: &String) -> &str {
        s.as_slice()
    }
    fn borrow_mut(s: &mut String) -> &mut str {
        s.as_mut_slice()
    }
}

impl<T> Borrow<[T]> for Vec<T> {
    fn borrow(s: &Vec<T>) -> &[T] {
        s.as_slice()
    }
    fn borrow_mut(s: &mut Vec<T>) -> &mut [T] {
        s.as_mut_slice()
    }
}
```

*（注意：感謝 @epdtry [提出此變體](https://github.com/rust-lang/rfcs/pull/235#issuecomment-55337168)！原始提案列在[替代方案](#variants-of-borrow)中。）*

設計的首要目標是允許對非切片型別的*通用* `impl`（上面第一個 `impl`）。此通用 `impl` 確保所有新的有大小（sized）、可克隆型別都能自動借用；只有新的*無大小*型別（rare）才需要新的 `impl`。初始 impl 上的 `Sized` 約束意味著我們可以自由地為無大小型別（如 `str` 和 `[T]`）新增 impl，而不會違反連貫性（coherence）。

由於通用 `impl` 的存在，`Borrow` 特徵在大多數情況下可以被忽略——只有在實際使用時才需要關注，如下所述。

#### 使用 `Borrow` 取代 `_equiv` 方法

有了 `Borrow` 特徵，我們可以透過要求映射鍵滿足 `Borrow` 來消除 `_equiv` 方法變體：

```rust
impl<K,V> HashMap<K,V> where K: Hash + Eq {
    fn find<Q>(&self, k: &Q) -> &V where K: Borrow<Q>, Q: Hash + Eq { ... }
    fn contains_key<Q>(&self, k: &Q) -> bool where K: Borrow<Q>, Q: Hash + Eq { ... }
    fn insert(&mut self, k: K, v: V) -> Option<V> { ... }

    ...
}
```

此方法相對於 `_equiv` 的優點：

* `Borrow` 特徵捕捉了擁有所有權的資料結構與其參考及切片之間的借用關係——一勞永逸。這意味著它可以用於*任何*需要對「借用」資料進行泛型程式設計的場合。特別是，單一特徵同時適用於 `HashMap` 和 `TreeMap`，也應適用於其他類型的資料結構。它還有助於通用化 `MaybeOwned`，原因類似（見下文）。

  一個*非常重要*的結果是，使用 `Borrow` 的映射方法有可能被放入一個通用 `Map` 特徵，由 `HashMap`、`TreeMap` 等實作。雖然我們現在不打算這樣做，但我們絕對希望以後這樣做。

* 使用 `HashMap<String, T>` 時，所有基本方法如 `find`、`contains_key` 和 `insert` 都能「直接使用」，無需考慮 `&String` 與 `&str` 的問題。

* 不需要單獨的 `_equiv` 方法變體。（不過，這可以透過
  [多重分派](https://github.com/rust-lang/rfcs/pull/195)提供通用 `Equiv` 實作來解決。）

另一方面，此方法保留了 `_equiv` 的一些缺點：

* `find` 和 `contains_key` 等方法的簽章比目前的簽章更複雜。有兩個反駁意見。首先，隨著時間的推移，`Borrow` 特徵可能會成為眾所周知的概念，因此簽章看起來不會完全陌生。其次，也許比簽章更重要的是，在 `HashMap<String, T>` 上使用 `find` 時，各種方法參數能如預期般正常工作。

* API 不保證「連貫性」：擁有所有權的鍵和借用的鍵的 `Hash` 和 `Eq`（或 `TreeMap` 的 `Ord`）實作可能不同，破壞資料結構的鍵不變量。這在 `_equiv` 中也是如此。

[替代方案節](#variants-of-borrow)包含了不受這些缺點影響的 `Borrow` 變體，但該變體有其自身的缺點。

#### 寫入時克隆（`Cow`）指標

`Borrow` 特徵的一個附帶好處是，我們可以提供一個更通用的 `MaybeOwned` 版本，作為「寫入時克隆」智慧指標：

```rust
/// A generalization of Clone.
trait FromBorrow<Sized? B>: Borrow<B> {
    fn from_borrow(b: &B) -> Self;
}

/// A clone-on-write smart pointer
pub enum Cow<'a, T, B> where T: FromBorrow<B> {
    Shared(&'a B),
    Owned(T)
}

impl<'a, T, B> Cow<'a, T, B> where T: FromBorrow<B> {
    pub fn new(shared: &'a B) -> Cow<'a, T, B> {
        Shared(shared)
    }

    pub fn new_owned(owned: T) -> Cow<'static, T, B> {
        Owned(owned)
    }

    pub fn is_owned(&self) -> bool {
        match *self {
            Owned(_) => true,
            Shared(_) => false
        }
    }

    pub fn to_owned_mut(&mut self) -> &mut T {
        match *self {
            Shared(shared) => {
                *self = Owned(FromBorrow::from_borrow(shared));
                self.to_owned_mut()
            }
            Owned(ref mut owned) => owned
        }
    }

    pub fn into_owned(self) -> T {
        match self {
            Shared(shared) => FromBorrow::from_borrow(shared),
            Owned(owned) => owned
        }
    }
}

impl<'a, T, B> Deref<B> for Cow<'a, T, B> where T: FromBorrow<B>  {
    fn deref(&self) -> &B {
        match *self {
            Shared(shared) => shared,
            Owned(ref owned) => owned.borrow()
        }
    }
}

impl<'a, T, B> DerefMut<B> for Cow<'a, T, B> where T: FromBorrow<B> {
    fn deref_mut(&mut self) -> &mut B {
        self.to_owned_mut().borrow_mut()
    }
}
```

型別 `Cow<'a, String, str>` 大致等同於今日的 `MaybeOwned<'a>`（`Cow<'a, Vec<T>, [T]>` 則對應 `MaybeOwnedVector<'a, T>`）。

透過實作 `Deref` 和 `DerefMut`，`Cow` 型別充當智慧指標——但特別的是，`mut` 變體在被指向的值目前不被擁有時，實際上會*克隆*它。這就是「寫入時克隆」的意涵。

設計上有一個小問題：`&mut str` 用處不大，而 `&mut String` 則有用（例如，它允許擴展字串）。另一方面，`Deref` 和 `DerefMut` 必須解引用到*相同*的底層型別，而為了讓 `Deref` 不需要克隆，它必須回傳 `&str` 值。

因此，`Cow` 指標提供了一個單獨的 `to_owned_mut` 方法，回傳對型別*擁有所有權版本*的可變參考。

注意，在不使用 `into_owned` 的情況下，`Cow` 指標本身可能被某個其他資料結構擁有（也許作為集合的一部分），並且會在內部追蹤是否有可用的擁有副本。

總體而言，本 RFC 提議按上述方式引入 `Borrow` 和 `Cow`，並棄用 `MaybeOwned` 和 `MaybeOwnedVector`。集合的 API 變更在[下文](#the-apis)討論。

### `IntoIterator`（與 `Iterable`）

如[前文](#iterable)所述，某種形式的 `Iterable` 特徵在表達力和人體工學方面都是理想的。不幸的是，完整的 `Iterable` 特徵由於與[集合特徵](#lack-of-iterator-methods)類似的原因，需要 HKT。然而，我們可以以向前相容的方式部分實現其目標。

特別地，以下兩個特徵可以正常工作（使用[關聯項目](https://github.com/rust-lang/rfcs/pull/195)）：

```rust
trait Iterator {
    type A;
    fn next(&mut self) -> Option<A>;
    ...
}

trait IntoIterator {
    type A;
    type I: Iterator<A = A>;

    fn into_iter(self) -> I;
}
```

由於 `IntoIterator` 消耗 `self`，生命週期不是問題。

我們可能會想定義如下的特徵：

```rust
trait Iterable<'a> {
    type A;
    type I: Iterator<&'a A>;

    fn iter(&'a self) -> I;
}
```

（沿著[早期 RFC](https://github.com/rust-lang/rfcs/pull/17) 所提議的路線。）

上述 `Iterable` 的問題是它預先鎖定了特定的生命週期。但在許多情況下，所需的生命週期甚至無法預先命名：

```rust
fn iter_through_rc<I>(c: Rc<I>) where I: Iterable<?> {
    // the lifetime of the borrow is established here,
    // so cannot even be named in the function signature
    for x in c.iter() {
        // ...
    }
}
```

為了讓這種範例工作，你需要能夠表達類似以下的東西：

```rust
where <'a> I: Iterable<'a>
```

即，`I` 對*每個*生命週期 `'a` 都實作 `Iterable`。雖然這樣的功能可以添加到 `where` 子句中，但 HKT 解決方案無疑更加簡潔。

幸運的是，我們可以魚與熊掌兼得。本 RFC 提議上述 `IntoIterator` 特徵，以及以下通用 `impl`：

```rust
impl<I: Iterator> IntoIterator for I {
    type A = I::A;
    type I = I;
    fn into_iter(self) -> I {
        self
    }
}
```

這意味著接受 `IntoIterator` 嚴格來說比接受 `Iterator` 更靈活。注意，在其他語言（如 Java）中，迭代器並不可迭代（iterable），因為後者意味著無限次迭代。但因為 `IntoIterator` 消耗 `self`，它只產生一次迭代，所以沒有問題。

對於單獨的集合，可以在集合及其借用上分別實作 `IntoIterator`：

```rust
impl<T> IntoIterator for Vec<T> {
    type A = T;
    type I = MoveItems<T>;
    fn into_iter(self) -> MoveItems<T> { ... }
}

impl<'a, T> IntoIterator for &'a Vec<T> {
    type A = &'a T;
    type I = Items<'a, T>;
    fn into_iter(self) -> Items<'a, T> { ... }
}

impl<'a, T> IntoIterator for &'a mut Vec<T> {
    type A = &'a mut T;
    type I = ItemsMut<'a, T>;
    fn into_iter(self) -> ItemsMut<'a, T> { ... }
}
```

如果/當 HKT 在以後被加入，我們可以添加一個 `Iterable` 特徵和如下通用 `impl`：

```rust
// the HKT version
trait Iterable {
    type A;
    type I<'a>: Iterator<&'a A>;
    fn iter<'a>(&'a self) -> I<'a>;
}

impl<'a, C: Iterable> IntoIterator for &'a C {
    type A = &'a C::A;
    type I = C::I<'a>;
    fn into_iter(self) -> I {
        self.iter()
    }
}
```

這提供了一條清晰的遷移路徑：一旦 `Vec` 實作 `Iterable`，就可以丟棄借用向量的 `IntoIterator` `impl`，因為它們將被通用實作所覆蓋。不應有任何程式碼被破壞。

同樣地，如果我們新增了上面提到的「通用」`where` 子句功能，它可以用於處理 `iter_through_rc` 範例中的嵌入生命週期；並且如果之後添加了 HKT 版本的 `Iterable`，由於 `IntoIterator` 提議的通用 `impl`，該 `where` 子句可以改為使用 `Iterable`，同樣不會破壞現有程式碼。

#### `IntoIterator` 的好處

今日引入 `IntoIterator` 能帶來什麼好處？

本 RFC 提議 `for` 迴圈應使用 `IntoIterator` 而不是 `Iterator`。由於對任何 `Iterator` 都有通用 `impl` 的 `IntoIterator`，這不是破壞性的變更。但是，根據上述 `Vec` 的 `IntoIterator` `impl`，我們將能夠寫出：

```rust
let v: Vec<Foo> = ...

for x in &v { ... }     // iterate over &Foo
for x in &mut v { ... } // iterate over &mut Foo
for x in v { ... }      // iterate over Foo
```

同樣地，目前接受切片或迭代器的方法可以改為接受 `IntoIterator`，立即變得更通用、更符合人體工學。

一般而言，`IntoIterator` 將允許我們今日就朝向更以 `Iterator` 為中心的 API，並以與明日的 HKT 相容的方式進行。

#### 額外方法

`Iterable` 特徵的另一個典型需求是提供方法的預設版本，這些方法基本上是在容器上重新匯出迭代器方法（見[早期 RFC](https://github.com/rust-lang/rfcs/pull/17)）。通常這些方法會透過參考迭代器（即 `iter` 方法）而非移動迭代器來工作。

使用上述提案中的設計可以添加這些方法，但有一些缺點。例如，`Vec::map` 應該產生一個迭代器，還是一個新向量？後者在泛型情況下是可能的，但只有使用 HKT 才行。（見[此討論](https://github.com/rust-lang/rfcs/pull/17#issuecomment-43817453)。）

本 RFC 只提議透過 `IntoIterator` 新增以下方法，作為常見模式的便利：

```rust
trait IterCloned {
    type A;
    type I: Iterator<A>;
    fn iter_cloned(self) -> I;
}

impl<'a, T, I: IntoIterator> IterCloned for I where I::A = &'a T {
    type A = T;
    type I = ClonedItems<I>;
    fn into_iter(self) -> I { ... }
}
```

（`iter_cloned` 方法將有助於減少集合中方法變體的數量，如下所示）。

我們將把其他方法的引入留給後續 RFC。值得注意的是，這些方法可以等到我們透過 HKT 引入 `Iterable` 特徵後再引入，且不會破壞向後相容性。

### 最小化變體：`ByNeed` 和 `Predicate` 特徵

有幾種方法在其最通用的形式下接受閉包，但對於這些方法，提供接受更簡單資料的便利變體很常見：

* *按需傳值*。例如，考慮 `Option` 中的 `unwrap_or` 和 `unwrap_or_else` 方法：

  ```rust
  fn unwrap_or(self, def: T) -> T
  fn unwrap_or_else(self, f: || -> T) -> T
  ```

  `unwrap_or_else` 方法是最通用的：它調用閉包來計算預設值，*僅當 `self` 為 `None` 時*。當預設值計算代價高昂時，這種按需方法很有幫助。但通常預設值代價低廉，而閉包有些麻煩，所以 `unwrap_or` 提供了一個便利的包裝器。

* *接受述詞*。例如，`contains` 方法經常（不一致地！）以兩種變體出現：

  ```rust
  fn contains(&self, elem: &T) -> bool; // where T: PartialEq
  fn contains_fn(&self, pred: |&T| -> bool) -> bool;
  ```

  同樣，`contains_fn` 版本更通用，但當元素型別可以比較相等時，提供一個專門的變體以避免寫出明確的閉包是方便的。

事實上，使用[多重分派](https://github.com/rust-lang/rfcs/pull/195)，可以使用一個*特徵*透過多載來表達這些變體：

```rust
trait ByNeed<T> {
    fn compute(self) -> T;
}

impl<T> ByNeed<T> for T {
    fn compute(self) -> T {
        self
    }
}

// Due to multidispatch, this impl does NOT overlap with the above one
impl<T> ByNeed<T> for || -> T {
    fn compute(self) -> T {
        self()
    }
}

impl<T> Option<T> {
    fn unwrap_or<U>(self, def: U) where U: ByNeed<T> { ... }
    ...
}
```

```rust
trait Predicate<T> {
    fn check(&self, &T) -> bool;
}

impl<T: Eq> Predicate<T> for &T {
    fn check(&self, t: &T) -> bool {
        *self == t
    }
}

impl<T> Predicate<T> for |&T| -> bool {
    fn check(&self, t: &T) -> bool {
        (*self)(t)
    }
}

impl<T> Vec<T> {
    fn contains<P>(&self, pred: P) where P: Predicate<T> { ... }
    ...
}
```

由於這兩種模式在整個 `std` 中特別常見，本 RFC 提議添加上述兩個特徵，並使用它們來減少方法變體的數量。

特別地，字串切片上的某些方法目前使用 `CharEq`，它類似於 `Predicate<char>`：

```rust
pub trait CharEq {
    fn matches(&mut self, char) -> bool;
    fn only_ascii(&self) -> bool;
}
```

差異在於 `only_ascii` 方法，它用於在述詞只對 ASCII 範圍內的字元成立時，優化某些操作。

為了在連接到 `Predicate` 的同時保持這些優化，本 RFC 提議對 `CharEq` 進行如下重組：

```rust
pub trait CharPredicate: Predicate<char> {
    fn only_ascii(&self) -> bool {
        false
    }
}
```

#### 為何不利用未裝箱閉包？

一個自然的問題是：為何不使用未裝箱閉包的特徵來達到類似的效果？例如，你可以想像為任何 `T: PartialEq` 編寫 `Fn(&T) -> bool` 的通用 `impl`，這將允許 `PartialEq` 值在任何請求述詞閉包的地方使用。

問題是這些通用 `impl` 往往會產生衝突。特別是，*任何*型別 `T` 都可以實作 `Fn() -> T`，而那個單一的通用 `impl` 將阻止任何其他 `impl`（至少，假設未裝箱閉包特徵將參數和回傳型別視為關聯（輸出）型別）。

此外，明確使用 `Predicate` 等特徵使預期語義更加清晰，多載也不那麼令人驚訝。

### API

現在我們將深入探討各種具體集合的詳細 API。這些 API 通常以表格形式給出，將跨多個集合的通用 API 分組在一起。在編寫這些函式簽章時：

* 我們將假設 `Vec`、`BinaryHeap`、`DList` 和 `RingBuf` 的型別參數為 `T`；對於 `String` 上的 API，我們也使用此參數，應將其理解為 `char`。

* 我們將假設 `HashMap` 和 `TreeMap` 的型別參數為 `K: Borrow` 和 `V`；對於 `TrieMap` 和 `SmallIntMap`，`K` 假設為 `uint`。

* 我們將假設 `HashSet` 和 `TreeSet` 的型別參數為 `K: Borrow`；對於 `BitvSet`，假設為 `uint`。

我們將首先以表格形式概述最廣泛的 API，以便輕鬆比較不同類型集合的名稱和簽章。然後我們將重點介紹特定類別集合的一些 API——例如集合（sets）和映射（maps）。最後，我們將簡要討論特定具體集合專有的 API。

#### 建構

所有集合都應支援靜態函式：

```rust
fn new() -> Self
```

以建立集合的空版本；建構函式可以接受設定集合所需的參數，例如 `LruCache` 的容量。

某些集合還支援預先提供容量的單獨建構函式；這些將在[下文](#capacity-management)討論。

##### `FromIterator` 特徵

所有集合都應實作 `FromIterator` 特徵：

```rust
pub trait FromIterator {
    type A:
    fn from_iter<T>(T) -> Self where T: IntoIterator<A = A>;
}
```

注意，這與今日的 `FromIterator` 不同之處在於它消耗 `IntoIterator` 而不是 `Iterator`。如[上文](#intoiterator-and-iterable)所述，這個選擇嚴格來說更通用，且不會破壞任何現有程式碼。

此建構函式使用迭代器的內容初始化集合。對於映射，迭代器遍歷鍵/值對，語義等同於按順序插入這些對；如果鍵重複，則最後一個值留在映射中。

#### 插入

下表給出了向各種具體集合插入項目的方法：

操作 | 集合
--------- | -----------
`fn push(&mut self, T)`         | `Vec`、`BinaryHeap`、`String`
`fn push_front(&mut self, T)`   | `DList`、`RingBuf`
`fn push_back(&mut self, T)`    | `DList`、`RingBuf`
`fn insert(&mut self, uint, T)` | `Vec`、`RingBuf`、`String`
`fn insert(&mut self, K::Owned) -> bool` | `HashSet`、`TreeSet`、`TrieSet`、`BitvSet`
`fn insert(&mut self, K::Owned, V) -> Option<V>`    | `HashMap`、`TreeMap`、`TrieMap`、`SmallIntMap`
`fn append(&mut self, Self)`        | `DList`
`fn prepend(&mut self, Self)`        | `DList`

與目前情況相比有幾個變更：

* `DList` 和 `RingBuf` 資料結構不再提供 `push`，而是提供 `push_front` 和 `push_back`。這個變更基於（1）將它們視為雙端佇列（deques）以及（2）不對「前端」或「後端」給予優先地位。

* 映射上的 `insert` 方法回傳先前與鍵關聯的值（如果有的話）。以前，這個功能由 `swap` 方法提供，現已被刪除（合併了不必要的方法變體）。

除了這些變更之外，許多插入方法將被棄用（例如 `Vec` 上的 `append` 和 `append_one` 方法）。這些將在下文「專門操作」[節](#specialized-operations)中進一步討論。

##### `Extend` 特徵（前稱：`Extendable`）

除了上述標準插入操作外，*所有*集合將實作 `Extend` 特徵。此特徵以前稱為 `Extendable`，但一般來說，我們[傾向於避免](http://aturon.github.io/style/naming/README.html) `-able` 後綴，而是使用動詞（或特別是特徵提供的關鍵方法）來命名特徵。

`Extend` 特徵允許從任意迭代器插入資料到集合中，定義如下：

```rust
pub trait Extend: FromIterator {
    fn extend<T>(&mut self, T) where T: IntoIterator<A = Self::A>;
}
```

與 `FromIterator` 一樣，此特徵已被修改為接受 `IntoIterator` 值。

#### 刪除

下表給出了從各種具體集合移除項目的方法：

操作 | 集合
--------- | -----------
`fn clear(&mut self)` | *all*
`fn pop(&mut self) -> Option<T>` | `Vec`、`BinaryHeap`、`String`
`fn pop_front(&mut self) -> Option<T>` | `DList`、`RingBuf`
`fn pop_back(&mut self) -> Option<T>` | `DList`、`RingBuf`
`fn remove(&mut self, uint) -> Option<T>` | `Vec`、`RingBuf`、`String`
`fn remove(&mut self, &K) -> bool` | `HashSet`、`TreeSet`、`TrieSet`、`BitvSet`
`fn remove(&mut self, &K) -> Option<V>` | `HashMap`、`TreeMap`、`TrieMap`、`SmallIntMap`
`fn truncate(&mut self, len: uint)` | `Vec`、`String`、`Bitv`、`DList`、`RingBuf`
`fn retain<P>(&mut self, f: P) where P: Predicate<T>` | `Vec`、`DList`、`RingBuf`
`fn dedup(&mut self)` | `Vec`、`DList`、`RingBuf` where `T: PartialEq`

與目前 API 相比有一些差異：

* `DList` 和 `RingBuf` 資料結構不再提供 `pop`，而是提供 `pop_front` 和 `pop_back`——與 `push` 方法類似。

* 映射上的 `remove` 方法回傳先前與鍵關聯的值（如果有的話）。以前，這個功能由單獨的 `pop` 方法提供，現已被刪除（合併了不必要的方法變體）。

* `retain` 方法接受 `Predicate`。

* `truncate`、`retain` 和 `dedup` 方法提供的範圍更廣。

同樣，一些更專門的方法在此不作討論；見下文「專門操作」[節](#specialized-operations)。

#### 檢查/修改

下表給出了集合中現有項目的檢查和修改方法：

操作 | 集合
--------- | -----------
`fn len(&self) -> uint` | *all*
`fn is_empty(&self) -> bool` | *all*
`fn get(&self, uint) -> Option<&T>` | `[T]`、`Vec`、`RingBuf`
`fn get_mut(&mut self, uint) -> Option<&mut T>` | `[T]`、`Vec`、`RingBuf`
`fn get(&self, &K) -> Option<&V>` | `HashMap`、`TreeMap`、`TrieMap`、`SmallIntMap`
`fn get_mut(&mut self, &K) -> Option<&mut V>` | `HashMap`、`TreeMap`、`TrieMap`、`SmallIntMap`
`fn contains<P>(&self, P) where P: Predicate<T>` | `[T]`、`str`、`Vec`、`String`、`DList`、`RingBuf`、`BinaryHeap`
`fn contains(&self, &K) -> bool` | `HashSet`、`TreeSet`、`TrieSet`、`EnumSet`
`fn contains_key(&self, &K) -> bool` | `HashMap`、`TreeMap`、`TrieMap`、`SmallIntMap`

與目前 API 相比最大的變更是：

* `find` 和 `find_mut` 方法已重新命名為 `get` 和 `get_mut`。此外，所有 `get` 方法回傳 `Option` 值，不會調用 `fail!`。這是下一節（關於 `Index` 特徵）中描述的通用慣例的一部分。

* `contains` 方法提供的範圍更廣。

* 不再有 `find_copy` 的等效方法（應稱為 `find_clone`）。相反，我們提議為 `T: Clone` 的 `Option<&'a T>` 型別添加以下方法：

  ```rust
  fn cloned(self) -> Option<T> {
      self.map(|x| x.clone())
  }
  ```

  這樣 `some_map.find_copy(key)` 將改寫為 `some_map.find(key).cloned()`。這個方法鏈稍長，但更清晰，並允許我們省略 `_copy` 變體。此外，`Option` 的*所有*使用者都能從這個新的便利方法中受益。

##### `Index` 特徵

`Index` 和 `IndexMut` 特徵提供像 `v[0]` 這樣的索引記號：

```rust
pub trait Index {
    type Index;
    type Result;
    fn index(&'a self, index: &Index) -> &'a Result;
}

pub trait IndexMut {
    type Index;
    type Result;
    fn index_mut(&'a mut self, index: &Index) -> &'a mut Result;
}
```

這些特徵將為以下型別實作：`[T]`、`Vec`、`RingBuf`、`HashMap`、`TreeMap`、`TrieMap`、`SmallIntMap`。

作為通用慣例，`Index` 特徵的實作在索引無效（越界或找不到鍵）時將*使任務失敗*；因此它們將直接回傳對值的參考。任何實作 `Index`（或 `IndexMut`）的集合都應提供一個 `get` 方法（或 `get_mut`）作為不失敗的變體，回傳 `Option` 值。

這使我們能夠保持索引記號盡可能簡潔，同時仍提供方便的不失敗變體（可用於檢查索引有效性）。

#### 迭代

每個集合都應提供標準的三個迭代方法：

```rust
fn iter(&'a self) -> Items<'a>;
fn iter_mut(&'a mut self) -> ItemsMut<'a>;
fn into_iter(self) -> ItemsMove;
```

特別是在集合型別和（可變的）對它的參考上實作 `IntoIterator` 特徵。

#### 容量管理

許多集合具有某種「容量」概念，可以是固定的、顯式增長的或隱式增長的：

- 無容量/固定容量：`DList`、`TreeMap`、`TreeSet`、`TrieMap`、`TrieSet`、切片、`EnumSet`
- 顯式增長：`LruCache`
- 隱式增長：`Vec`、`RingBuf`、`HashMap`、`HashSet`、`BitvSet`、`BinaryHeap`

可增長的集合提供容量管理函式，如下所示。

##### 顯式增長

對於顯式增長的集合，普通建構函式（`new`）接受一個容量參數。容量可以在以後被檢查或更新，如下所示：

```rust
fn capacity(&self) -> uint
fn set_capacity(&mut self, capacity: uint)
```

（注意，這將 `LruCache::change_capacity` 重新命名為 `set_capacity`，即設定方法的主流風格。）

##### 隱式增長

對於隱式增長的集合，普通建構函式（`new`）不接受容量，但有一個明確的 `with_capacity` 建構函式，以及其他用於後續處理容量的函式：

```rust
fn with_capacity(uint) -> Self
fn capacity(&self) -> uint
fn reserve(&mut self, additional: uint)
fn reserve_exact(&mut self, additional: uint)
fn shrink_to_fit(&mut self)
```

與目前 API 相比有一些重要變更：

* `reserve` 和 `reserve_exact` 方法現在接受*額外*需要預留的空間作為參數，而非最終所需的容量，因為這種用法要常見得多。`reserve` 函式可能會比請求增長更多的容量，以確保攤銷，而 `reserve_exact` 將恰好預留所請求的額外容量。`reserve_additional` 方法已被棄用。

* `with_capacity` 建構函式*不*接受任何額外的參數，以保持與 `new` 的一致性。這個變更特別影響 `Bitv`。

##### 有界迭代器

某些映射（如 `TreeMap`）目前提供從給定鍵開始（稱為 `lower_bound`）和給定鍵以上（稱為 `upper_bound`）的條目的專門迭代器，以及 `_mut` 變體。雖然這些功能很有價值，但名稱不夠清晰，因此本 RFC 提議以下替代 API（感謝 [@Gankro 的建議](https://github.com/rust-lang/rfcs/pull/235#issuecomment-55512788)）：

```rust
Bound<T> {
    /// An inclusive bound
    Included(T),

    /// An exclusive bound
    Excluded(T),

    Unbounded,
}

/// Creates a double-ended iterator over a sub-range of the collection's items,
/// starting at min, and ending at max. If min is `Unbounded`, then it will
/// be treated as "negative infinity", and if max is `Unbounded`, then it will
/// be treated as "positive infinity". Thus range(Unbounded, Unbounded) will yield
/// the whole collection.
fn range(&self, min: Bound<&T>, max: Bound<&T>) -> RangedItems<'a, T>;

fn range_mut(&self, min: Bound<&T>, max: Bound<&T>) -> RangedItemsMut<'a, T>;
```

這些迭代器應為任何具有有序鍵的映射提供（`TreeMap`、`TrieMap` 和 `SmallIntMap`）。

此外，對於有序鍵的集合，應提供類似的方法（`TreeSet`、`TrieSet`、`BitvSet`）。

#### 集合操作

##### 比較

所有集合都應提供以下方法，與今日一樣：

```rust
fn is_disjoint(&self, other: &Self) -> bool;
fn is_subset(&self, other: &Self) -> bool;
fn is_superset(&self, other: &Self) -> bool;
```

##### 組合

集合也可以使用標準操作進行組合——聯集、交集、差集和對稱差集（互斥或）。今日的 API 如下所示：

```rust
fn union<'a>(&'a self, other: &'a Self) -> I;
fn intersection<'a>(&'a self, other: &'a Self) -> I;
fn difference<'a>(&'a self, other: &'a Self) -> I;
fn symmetric_difference<'a>(&'a self, other: &'a Self) -> I;
```

其中 `I` 型別是依具體集合而異的鍵迭代器。使用這些迭代器可以避免在不需要時具體化中間集合；`collect` 方法可以在需要時用來建立集合。本 RFC 提議保留這些名稱，遵循迭代器慣例的 [RFC](https://github.com/rust-lang/rfcs/pull/344)。

集合也應實作來自 `std::ops` 的 `BitOr`、`BitAnd`、`BitXor` 和 `Sub` 特徵，允許使用多載記號 `|`、`&`、`|^` 和 `-` 來操作集合。這些等同於調用對應的 `iter_` 方法然後呼叫 `collect`，但對某些集合（特別是 `BitvSet`），更高效的直接實作是可能的。

不幸的是，我們目前還沒有對應 `|=`、`&=` 等操作的特徵組，但在某些情況下，就地更新可能更高效。目前，`BitvSet` 是唯一提供這類操作的具體集合：

```rust
fn union_with(&mut self, other: &BitvSet)
fn intersect_with(&mut self, other: &BitvSet)
fn difference_with(&mut self, other: &BitvSet)
fn symmetric_difference_with(&mut self, other: &BitvSet)
```

本 RFC 暫不處理命名問題：不提議新的名稱集。理想情況下，我們會在單獨的 RFC 中添加像 `|=` 這樣的操作，並將其慣例性地用於集合。如果不這樣做，我們將在 `BitvSet` 穩定化過程中選擇備用名稱。

#### 映射操作

##### 組合方法

`HashMap` 型別目前提供了一套令人眼花繚亂的 `find`/`insert` 變體：

```rust
fn find_or_insert(&mut self, k: K, v: V) -> &mut V
fn find_or_insert_with<'a>(&'a mut self, k: K, f: |&K| -> V) -> &'a mut V
fn insert_or_update_with<'a>(&'a mut self, k: K, v: V, f: |&K, &mut V|) -> &'a mut V
fn find_with_or_insert_with<'a, A>(&'a mut self, k: K, a: A, found: |&K, &mut V, A|, not_found: |&K, A| -> V) -> &'a mut V
```

這些方法用於將查詢和插入/更新操作結合在一起，從而避免額外的查詢步驟。然而，目前的方法變體組合似乎過於複雜。

隊列中有[另一個 RFC](https://github.com/rust-lang/rfcs/pull/216) 以非常好的方式解決此問題，本 RFC 將此問題推遲給那個 RFC。

##### 鍵和值迭代器

除了標準迭代器外，映射應提供按參考的鍵和值的便利迭代器：

```rust
fn keys(&'a self) -> Keys<'a, K>
fn values(&'a self) -> Values<'a, V>
```

雖然這些迭代器可以很容易地透過主要的 `iter` 方法定義，但它們使用頻率足夠高，值得提供便利方法。

#### 專門操作

許多具體集合提供上述之外的專門操作。這些將主要透過 API 穩定化過程來處理（專注於局部 API 問題，而非通用慣例），但以下幾個廣泛的要點也在此討論。

##### 將 `Vec` 和 `String` 與切片關聯

本 RFC 的一個目標是在 `Vec` 和 `String` 上提供（可變）切片上的所有方法。有幾種方法可以實現這一點，因此具體提議是讓 `Vec<T>` 實作 `Deref<[T]>` 和 `DerefMut<[T]>`，讓 `String` 實作 `Deref<str>`。這將自動允許從向量和字串調用所有切片方法，並允許寫出 `&*v` 而不是 `v.as_slice()`。

在此方案中，`Vec` 和 `String` 實際上是圍繞對應切片型別的「智慧指標」。雖然乍看之下有些違反直覺，但這個視角實際上相當有道理，尤其是與 DST 結合使用時。

（最初不確定此策略是否與方法解析規則相容，但計劃中的解析規則應能正常工作。）

##### `String` API

`String` API 的關鍵困難之一是字串使用 utf8 編碼，而某些操作只有在位元組層級工作時（從而考慮此編碼）才高效。

作為通用原則，我們將把 API 朝向以下慣例移動：索引相關操作始終以位元組為單位工作，其他操作預設處理字元（但在適當情況下，可以為在其他粒度工作提供後綴變體）。

##### `DList`

`DList` 型別提供了若干專門方法：

```rust
swap_remove, insert_when, insert_ordered, merge, rotate_forward and rotate_backward
```

在穩定化 `DList` API 之前，我們將嘗試簡化其 API 介面，可能透過使用[集合視圖 RFC](https://github.com/rust-lang/rfcs/pull/216) 中的想法。

#### 透過迭代器最小化方法變體

##### 透過 `FromIterator` 分區

我們可以朝向迭代器的一個地方是向量和切片上的 `partition` 和 `partitioned` 函式：

```rust
// on Vec<T>
fn partition(self, f: |&T| -> bool) -> (Vec<T>, Vec<T>);

// on [T] where T: Clone
fn partitioned(&self, f: |&T| -> bool) -> (Vec<T>, Vec<T>);
```

這兩個函式根據一個「分區」函式（說明應將元素放入哪個向量）將向量/切片轉換為一對向量。`partition` 變體透過移動向量的元素來工作，而 `partitioned` 則克隆元素。

這樣的 API 有幾個不理想的方面：

* 它特定於向量/切片，儘管原則上來源和目標容器都可以更通用。

* 必須為擁有所有權與克隆公開兩個變體，這有些不理想。

本 RFC 提議以下替代設計：

```rust
pub enum Either<T, U> {
    pub Left(T),
    pub Right(U),
}

impl<A, B> FromIterator for (A, B) where A: Extend, B: Extend {
    fn from_iter<I>(mut iter: I) -> (A, B) where I: IntoIterator<Either<T, U>> {
        let mut left: A = FromIterator::from_iter(None::<T>);
        let mut right: B = FromIterator::from_iter(None::<U>);

        for item in iter {
            match item {
                Left(t) => left.extend(Some(t)),
                Right(u) => right.extend(Some(u)),
            }
        }
        (left, right)
    }
}

trait Iterator {
    ...
    fn partition(self, |&A| -> bool) -> Partitioned<A> { ... }
}

// where Partitioned<A>: Iterator<A = Either<A, A>>
```

此設計大幅通用化了分區功能，允許與任意集合和迭代器一起使用，同時消除了按參考和按值的區別。

使用此設計，你有：

```rust
// The following two lines are equivalent:
let (u, w) = v.partition(f);
let (u, w): (Vec<T>, Vec<T>) = v.into_iter().partition(f).collect();

// The following two lines are equivalent:
let (u, w) = v.as_slice().partitioned(f);
let (u, w): (Vec<T>, Vec<T>) = v.iter_cloned().partition(f).collect();
```

有一些額外的冗長，主要是由於 `collect` 的型別注解，但 API 更加靈活，因為分區的資料現在可以收集到其他集合中（甚至是不同的集合）。此外，分區支援*任何*迭代器。

##### 移除 `from_elem`、`from_fn`、`grow` 和 `grow_fn` 方法

向量和某些其他集合提供如下的建構函式和增長函式：

```rust
fn from_elem(length: uint, value: T) -> Vec<T>
fn from_fn(length: uint, op: |uint| -> T) -> Vec<T>
fn grow(&mut self, n: uint, value: &T)
fn grow_fn(&mut self, n: uint, f: |uint| -> T)
```

這些額外的變體很容易透過迭代器去掉，本 RFC 提議這樣做。

`iter` 模組已包含一個 `Repeat` 迭代器；本 RFC 提議在 `iter` 中添加一個自由函式 `repeat` 作為 `iter::Repeat::new` 的便利方式。

有了這些，我們有：

```rust
// Equivalent:
let v = Vec::from_elem(n, a);
let v = Vec::from_iter(repeat(a).take(n));

// Equivalent:
let v = Vec::from_fn(n, f);
let v = Vec::from_iter(range(0, n).map(f));

// Equivalent:
v.grow(n, a);
v.extend(repeat(a).take(n));

// Equivalent:
v.grow_fn(n, f);
v.extend(range(0, n).map(f));
```

雖然這些替代方案稍長，但人體工學的一個重要方面是*記憶性*：透過更加強調迭代器，程式設計師將很快學習迭代器 API 並將其運用自如，而記住像 `grow_fn` 這樣的特設方法變體則更加困難。

##### 長期：移除 `push_all` 和 `push_all_move`

向量上的 `push_all` 和 `push_all_move` 方法是原則上可以透過迭代器處理的更多 API 變體：

```rust
// The following are *semantically* equivalent
v.push_all(some_slice);
v.extend(some_slice.iter_cloned());

// The following are *semantically* equivalent
v.push_all_move(some_vec);
v.extend(some_vec);
```

但是，目前 `push_all` 和 `push_all_move` 方法可以依賴被推入容器的*確切*大小，以消除邊界檢查。我們目前沒有辦法「信任」迭代器上的 `len` 等方法以消除邊界檢查。一個單獨的 RFC 將引入「可信賴」方法的概念，這應該支援這種優化並允許我們棄用 `push_all` 和 `push_all_move` 變體。（這在 1.0 之前不太可能發生，所以這些方法可能仍然以「實驗性」狀態包含，且可能使用不同的名稱。）

## 替代方案

### `Borrow` 與 `Equiv` 問題

#### `Borrow` 的變體

`Borrow` 的原始版本稍微更微妙：

```rust
/// A trait for borrowing.
/// If `T: Borrow` then `&T` represents data borrowed from `T::Owned`.
trait Borrow for Sized? {
    /// The type being borrowed from.
    type Owned;

    /// Immutably borrow from an owned value.
    fn borrow(&Owned) -> &Self;

    /// Mutably borrow from an owned value.
    fn borrow_mut(&mut Owned) -> &mut Self;
}

trait ToOwned: Borrow {
    /// Produce a new owned value, usually by cloning.
    fn to_owned(&self) -> Owned;
}

impl<A: Sized> Borrow for A {
    type Owned = A;
    fn borrow(a: &A) -> &A {
        a
    }
    fn borrow_mut(a: &mut A) -> &mut A {
        a
    }
}

impl<A: Clone> ToOwned for A {
    fn to_owned(&self) -> A {
        self.clone()
    }
}

impl Borrow for str {
    type Owned = String;
    fn borrow(s: &String) -> &str {
        s.as_slice()
    }
    fn borrow_mut(s: &mut String) -> &mut str {
        s.as_mut_slice()
    }
}

impl ToOwned for str {
    fn to_owned(&self) -> String {
        self.to_string()
    }
}

impl<T> Borrow for [T] {
    type Owned = Vec<T>;
    fn borrow(s: &Vec<T>) -> &[T] {
        s.as_slice()
    }
    fn borrow_mut(s: &mut Vec<T>) -> &mut [T] {
        s.as_mut_slice()
    }
}

impl<T> ToOwned for [T] {
    fn to_owned(&self) -> Vec<T> {
        self.to_vec()
    }
}

impl<K,V> HashMap<K,V> where K: Borrow + Hash + Eq {
    fn find(&self, k: &K) -> &V { ... }
    fn insert(&mut self, k: K::Owned, v: V) -> Option<V> { ... }
    ...
}

pub enum Cow<'a, T> where T: ToOwned {
    Shared(&'a T),
    Owned(T::Owned)
}
```

這種方法將 `Borrow` 直接與借用的資料綁定，並使用關聯型別來*唯一確定*對應的擁有所有權的資料型別。

對於字串鍵，我們將使用 `HashMap<str, V>`。然後，`find` 方法將接受 `&str` 鍵參數，而 `insert` 將接受擁有所有權的 `String`。另一方面，對於某些其他型別 `Foo`，`HashMap<Foo, V>` 的 `find` 將接受 `&Foo`，`insert` 將接受 `Foo`。（更多關於所有權選擇的討論見[替代方案節](#ownership-management-for-keys)。）

**此替代方案的優點**：

* 與目前的 `_equiv` 或 `find_with` 方法，或本 RFC 中的提案不同，此方法保證了雜湊或排序的連貫性。例如，上述 `HashMap` 要求 `K`（借用的鍵型別）是 `Hash`，並透過先從擁有所有權的鍵借用來產生雜湊。

* 與本 RFC 中的提案不同，映射方法的簽章*非常簡單*——本質上與目前的 `find`、`insert` 等方法相同。

* 與本 RFC 中的提案一樣，只有一個 `Borrow` 特徵，因此之後可以在 `Map` 特徵上標準化並包含這些 API。使用 `Borrow` 的這種替代形式，特徵可以做得稍微更簡單，但兩種情況下都能提供；詳見[這些](https://github.com/rust-lang/rfcs/pull/235#issuecomment-55976755)[評論](https://github.com/rust-lang/rfcs/pull/235#issuecomment-56070223)。

* `Cow` 資料型別比 RFC 提案中更簡單，因為它不需要擁有所有權資料的型別參數。

**此替代方案的缺點**：

* 使用 `HashMap<str, T>` 而不是 `HashMap<String, T>` 相當微妙。也就是說，如果你嘗試以「顯然」的方式使用映射，你將無法使用字串切片進行查詢，而這正是本 RFC 試圖實現的目標。`Cow` 也同樣如此。

* 設計比 RFC 中的設計靈活性稍低，因為（1）每個借用型別對應的擁有型別是固定的，以及（2）你不能在不同型別使用多種借用型別進行查詢（例如，有時使用 `&String`，有時使用 `&str`）。另一方面，這些限制保證了雜湊/相等/比較的連貫性。

* 這種 `Borrow` 版本，從借用映射到擁有所有權的資料，直覺上有些不太自然。

總體而言，RFC 中提案的方法似乎更好，因為以顯而易見的方式使用映射 API 預設能夠正常工作。

#### `HashMapKey` 特徵及其同類

解決 `_equiv` 問題的一個早期提案在[關聯項目 RFC](https://github.com/rust-lang/rfcs/pull/195) 中給出：

```rust
trait HashMapKey : Clone + Hash + Eq {
    type Query: Hash = Self;
    fn compare(&self, other: &Query) -> bool { self == other }
    fn query_to_key(q: &Query) -> Self { q.clone() };
}

impl HashMapKey for String {
    type Query = str;
    fn compare(&self, other: &str) -> bool {
        self.as_slice() == other
    }
    fn query_to_key(q: &str) -> String {
        q.into_string()
    }
}

impl<K,V> HashMap<K,V> where K: HashMapKey {
    fn find(&self, q: &K::Query) -> &V { ... }
}
```

然而，這個解決方案有幾個缺點：

* 它需要為不同種類的映射分別設立特徵——一個用於 `HashMap`，一個用於 `TreeMap`，等等。

* 它需要在給定的鍵上實作特徵，而不提供通用實作。由於不同映射需要不同的特徵，很容易想象你想用作鍵的外部套件型別沒有實作鍵特徵，迫使你使用新型別（newtype）包裝。

* 它對 `MaybeOwned` 問題沒有幫助。

#### Daniel Micay 的解法

@strcat 有一個 [PR](https://github.com/rust-lang/rust/pull/16713)，使得例如將 `&str` 強制轉換為 `&String` 值成為可能。

這對 `_equiv` 問題提供了一些幫助，因為 `_equiv` 方法可能可以被省略。然而，有一些缺點：

* 使用帶字串鍵的映射仍然稍微更冗長：

  ```rust
  map.find("some static string".as_string()) // with the hack
  map.find("some static string")             // with this RFC
  ```

* 此解決方案專門針對字串和向量，不一定支援使用者定義的無大小型別或切片。

* 它對 `MaybeOwned` 問題沒有幫助。

* 它揭示了切片和擁有所有權值的參考之間的一些表示互動，我們可能不想承諾或揭露。

### 關於 `IntoIterator`

#### `for` 迴圈的處理

`for x in v` 會移動 `v` 中的元素，而 `for x in v.iter()` 產生參考，這可能有點令人驚訝。另一方面，移動幾乎在 Rust 中的所有地方都是預設行為，而使用提案中的方法，你可以使用 `&` 和 `&mut` 輕鬆選擇其他形式的迭代。

（更多缺點見 [@huon 的評論](https://github.com/rust-lang/rfcs/pull/235/files#r17697796)。）

不幸的是，讓 `for` 預設使用按參考迭代器有點棘手。問題是迭代器是 `IntoIterator`，但它不是 `Iterable`（或我們所稱的按參考特徵）。為什麼？因為 `IntoIterator` 給你一個只能使用*一次*的迭代器，而 `Iterable` 允許你多次請求迭代器。

如果 `for` 要求 `Iterable`，那麼 `for x in v.iter()` 和 `for x in v.iter_mut()` 將停止工作——我們必須找到其他方法。這可能是可行的，但並不明顯。

#### 輸入與輸出型別參數

`IntoIterator` 設計的一個重要方面是元素型別是關聯型別，*而不是*輸入型別。

這是一個權衡：

* 使其成為關聯型別意味著 `for` 範例有效，因為 `Self` 的型別唯一確定了迭代的元素型別，有助於型別推斷。

* 使其成為輸入型別將放棄這些好處，但會允許一些額外的靈活性。例如，你可以為在 `&A` 上的迭代器實作 `IntoIterator<A>`（當 `A` 被克隆時），從而*隱式地*在需要時克隆以使所有權工作（並省去對 `iter_cloned` 的需求）。然而，我們通常遠離這種隱式魔法，*尤其是*當它可能涉及像克隆這樣的隱藏代價時，所以本 RFC 中給出的更明確的設計似乎是最好的。

## 缺點

設計上的權衡已在行文中討論。

## 未解決的問題

### 未解決的慣例/API

如[上文](#combinations)所述，本 RFC 未解決就地更新集合的集合操作應如何命名的問題。

它同樣未解決僅出現在單一具體集合中的 API。這些將主要透過 API 穩定化過程來處理，除非提出根本性的變更。

最後，透過 `IntoIterator` API 提供的額外方法留待將來考慮。

### 強制轉換

使用 `Borrow` 特徵，可能可以安全地添加自動切片的強制轉換：

```
  If T: Borrow:
    coerce  &'a T::Owned      to  &'a T
    coerce  &'a mut T::Owned  to  &'a mut T
```

對於有大小的型別，此強制轉換被*強制*為平凡的，因此唯一會涉及執行使用者程式碼的情況是無大小的值。

關於這類強制轉換的通用說明將留給[後續 RFC](https://github.com/rust-lang/rfcs/pull/241)。
