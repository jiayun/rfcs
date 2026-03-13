> 本文為 [RFC 0509](https://rust-lang.github.io/rfcs/0509-collections-reform-part-2.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-12-18
- RFC PR: [rust-lang/rfcs#509](https://github.com/rust-lang/rfcs/pull/509)
- Rust Issue: [rust-lang/rust#19986](https://github.com/rust-lang/rust/issues/19986)

## 摘要

本 RFC 補充了集合改革的細節。具體而言，[前一篇 RFC][part1] 聚焦於一般慣例與模式，本 RFC 則聚焦於具體 API，並修正了實作 [第一部分][part1] 過程中發現的錯誤。其中部分變更已實作完成，僅需正式批准。

## 動機

集合改革穩定了「標準」介面，但仍有許多細節需要釐清。

## 詳細設計

### 各集合的命運：

* 穩定：Vec、RingBuf、HashMap、HashSet、BTreeMap、BTreeSet、DList、BinaryHeap
* 不穩定：Bitv、BitvSet、VecMap
* 移至 [collect-rs](https://github.com/Gankro/collect-rs/) 孵化：
EnumSet、bitflags!、LruCache、TreeMap、TreeSet、TrieMap、TrieSet

穩定的集合擁有紮實的實作、維護良好的 API，且並非瑣碎、而是基礎且明顯有用的。

不穩定的集合實際上處於「試用觀察期」。它們尚可，但在永久納入標準函式庫之前，需要更多的關注與考量。Bitv 特別需要 IndexGet *和* IndexSet，才能擁有*正確*的 API。

被移出的集合狀況不佳。EnumSet 過於奇特且瑣碎，bitflags 使用起來不方便，LruCache 用途過於小眾。而 Tree\* 和 Trie\* 已經腐化太久，且沒有人明確站出來維護它們。它們的程式碼令人擔憂，API 也已過時。它們的功能已能合理地透過 HashMap 或 BTreeMap 獲得。

當然，也可以不移出，而是將它們標記為 `experimental`，但那或許比廢棄*更糟糕*，因為這意味著只有選擇使用 Rust nightly 的人才能使用這些集合。這樣的話，這些集合就能透過 cargo 生態系對所有人開放。將它們放入 `collect-rs` 也讓它們有機會從網路效應和積極實驗中受益。如果它們在那裡蓬勃發展，日後仍有可能回歸標準函式庫。

### 新增以下方法：

* 對所有集合
```
/// 將 `other` 的所有元素移入 `Self`，並令 `other` 為空。
pub fn append(&mut self, other: &mut Self)
```

集合對自身瞭若指掌，因此能比任何更通用的機制更有效率地移動資料。Vec 可以安全地信任自身的容量和長度宣告。DList 和 TreeMap 也能重用節點，避免分配記憶體。

此方法採用傳參考而非傳值，有幾個原因：第一，這增加了對稱性（不需要有所有權）。第二，對於以陣列為基礎的結構，這允許重用 `other` 的容量。在讓 `other` 保持有效方面，這不應有太大的開銷，因為幾乎所有集合在必要時建立空版本基本上都是無操作（通常只需要將幾個字的記憶體歸零）。作者所知道的唯一例外是 BTree（根節點預先分配以避免 Option）。

* 對 DList、Vec、RingBuf、BitV：
```
/// 在給定索引處將集合分成兩個。原因與 `append` 類似。
pub fn split_off(&mut self, at: uint) -> Self;
```

* 對所有其他「已排序」集合
```
/// 在給定鍵處將集合分成兩個。回傳給定鍵之後的所有內容，包含該鍵。
pub fn split_off<B: Borrow<K>>(&mut self, at: B) -> Self;
```

理由與 `append` 類似，但或許更加必要，因為沒有*其他*機制能像這樣有效率地移動集合的整個子範圍。`into_iterator` 會消耗整個集合，而使用 `remove` 方法會做大量不必要的工作。例如，對於 `Vec`，使用 `pop` 和 `push` 會涉及許多長度變更、邊界檢查、unwrap，最終產生一個*反轉的* Vec。

* 對 BitvSet、VecMap：

```
/// 為在給定集合中索引 `len - 1` 處插入元素預留容量。
/// 集合可能預留更多空間以避免頻繁重新分配。
pub fn reserve_len(&mut self, len: uint)

/// 為在給定集合中索引 `len - 1` 處插入元素預留最小容量。
pub fn reserve_len_exact(&mut self, len: uint)
```

這兩個集合的「容量」與它們持有的元素數量並沒有強烈關聯，而是與儲存元素的最大索引有關。詳細討論請參見勘誤與替代方案。

* 對 Ringbuf：
```
/// 取得兩個覆蓋 RingBuf 整個範圍的切片。
/// 第二個切片可能為空。否則，它從第一個切片*之後*繼續。
pub fn as_slices(&'a self) -> (&'a [T], &'a [T])
```

這為將 RingBuf 視為切片提供了一定程度的支援。不幸的是，RingBuf 可能已繞環，使得這變得不可能。其他設計請參見替代方案。

此功能有一個實作在 rust-lang/rust#19903。

* 對 Vec：
```
/// 原地調整 `Vec` 的大小，使 `len()` 等於 `new_len`。
///
/// 根據 `new_len` 是否大於 `len()` 的當前值，分別呼叫 `grow()` 或 `truncate()`。
pub fn resize(&mut self, new_len: uint, value: T) where T: Clone
```

這實際上可以在樹外基於當前的 Vec API 輕鬆實作，但它被頻繁請求。

* 對 Vec、RingBuf、BinaryHeap、HashMap 和 HashSet：
```
/// 清除容器，以迭代器形式回傳其擁有的內容，但保留已分配的記憶體供重用。
pub fn drain(&mut self) -> Drain<T>;
```

這提供了一種按值從集合中取出元素的方式，而不需要釋放集合本身的儲存空間。

此功能有一個部分實作在 rust-lang/rust#19946。

==============
### 棄用

* `Vec::from_fn(n, f)` 改用 `(0..n).map(f).collect()`
* `Vec::from_elem(n, v)` 改用 `repeat(v).take(n).collect()`
* `Vec::grow` 改用 `extend(repeat(v).take(n))`
* `Vec::grow_fn` 改用 `extend((0..n).map(f))`
* `dlist::ListInsertion` 改用迭代器上的固有方法

==============

### 雜項穩定化：

* 將 `BinaryHeap::top` 重新命名為 `BinaryHeap::peek`。`peek` 比 `top` 更清晰，且已在我們的 API 中的其他地方使用。

* `Bitv::get`、`Bitv::set`，其中 `set` 在越界時 panic，`get` 回傳 Option。`set` 可能需要等待 IndexSet 實現（參見替代方案）。

* 將 SmallIntMap 重新命名為 VecMap。（已完成）

* 穩定化 `front`/`back`/`front_mut`/`back_mut`，用於查看 Deque 兩端。

* 明確規定 HashMap 的迭代器在各次迭代之間是非確定性的。這將允許例如將 `next_back` 實作為 `next`，降低程式碼複雜性。此規定未來可以向後相容地撤銷，但反過來則不行。

* 將 `Vec` 從 `std::vec` 移至 `std::collections::vec`。

* 穩定化 RingBuf::swap

==============

### 第一部分的澄清與勘誤

* 並非每個集合都能實作每種迭代器。本 RFC 希望澄清：迭代器的實作應以「盡力而為」的方式，為集合實作合理的部分。

* Bitv 被標記為具有*明確*的增長容量語義，但實際上它是隱式增長。它與 Vec 具有相同的語義。

* BitvSet 和 VecMap 屬於第*四*種容量類別，這並非基於包含的元素數量，而是基於儲存的最大索引。本 RFC 提議將此命名為*最大增長*。

* `reserve(x)` 應明確地為 `x + len()` 個元素預留空間，而不是例如 `x + capacity()` 個元素。

* 容量方法應基於「盡力而為」的模型：

    * `capacity()` 可被視為在發生調整大小之前可插入元素數量的*下界*。插入更多元素是可以接受的。如果發生高度退化的行為，集合也可能在達到容量之前隨機調整大小。這與 HashMap 有關，由於它使用整數乘法，無法精確計算其「真實」容量。如果發生長串碰撞，它也可能提前調整大小。請注意，Vec 應對容量的精確度做出*明確*的保證，因為這對於 `unsafe` 的使用很重要。

    * `reserve_exact` 可能被集合自身的需求所覆蓋（例如，許多集合需要與 2 的冪相關的容量以進行快速模算術）。分配器也可能給集合比它請求的更多空間，在這種情況下，它不妨使用那個空間。它仍然會給你至少你所請求的容量。

    * `shrink_to_fit` 可能不會縮小到真正的最小大小，原因與 `reserve_exact` 類似。

    * `reserve` 和 `reserve_exact` 都不能被可靠地用來產生特定的容量。最多你能保證會有你所要求的數量的空間。即使如此，`capacity` 本身也可能由於其自身的模糊性而回傳較小的數字。

==============

### Entry API V2.0

舊的 Entry API：
```
impl Map<K, V> {
    fn entry<'a>(&'a mut self, key: K) -> Entry<'a, K, V>
}

pub enum Entry<'a, K: 'a, V: 'a> {
    Occupied(OccupiedEntry<'a, K, V>),
    Vacant(VacantEntry<'a, K, V>),
}

impl<'a, K, V> VacantEntry<'a, K, V> {
    fn set(self, value: V) -> &'a mut V
}

impl<'a, K, V> OccupiedEntry<'a, K, V> {
    fn get(&self) -> &V
    fn get_mut(&mut self) -> &mut V
    fn into_mut(self) -> &'a mut V
    fn set(&mut self, value: V) -> V
    fn take(self) -> V
}
```

根據回饋和集合改革的落地，本 RFC 提議以下新 API：

```
impl Map<K, V> {
    fn entry<'a, O: ToOwned<K>>(&'a mut self, key: &O) -> Entry<'a, O, V>
}

pub enum Entry<'a, O: 'a, V: 'a> {
    Occupied(OccupiedEntry<'a, O, V>),
    Vacant(VacantEntry<'a, O, V>),
}

impl Entry<'a, O: 'a, V:'a> {
    fn get(self) -> Result<&'a mut V, VacantEntry<'a, O, V>>
}

impl<'a, K, V> VacantEntry<'a, K, V> {
    fn insert(self, value: V) -> &'a mut V
}

impl<'a, K, V> OccupiedEntry<'a, K, V> {
    fn get(&self) -> &V
    fn get_mut(&mut self) -> &mut V
    fn into_mut(self) -> &'a mut V
    fn insert(&mut self, value: V) -> V
    fn remove(self) -> V
}
```

以 Deref 取代 get/get_mut 只是一個不錯的人體工學改進。將 `set` 和 `take` 重新命名為 `insert` 和 `remove`，使 API 與其他集合 API 更一致，並更清楚地表達它們的行為。Entry 本身的便利方法讓它使用起來更友好，允許以下寫法 `map.entry(key).get().or_else(|vacant| vacant.insert(Vec::new()))`。

此 API 應在 1.0 版本穩定化，但 Entry 本身的 impl 除外。

## 替代方案

### Entry 上的特徵與固有實作

如提議的 Entry API 會將 Entry 及其兩個變體留給各集合自行定義。我們也可以改為讓具體的 VacantEntry/OccupiedEntry 實作者實作一個特徵。這將允許 Entry 被提升到集合的根部，並統一實作工具函式，同時在使用多個集合時只需要一個 import。這*確實*需要導入特徵，除非我們能得到固有特徵實作。

這些特徵當然可以在日後引入。

==============

### Entry 上 ToOwned 的替代方案

Entry API 目前在按值傳遞鍵的情況下有些浪費。例如，如果 `HashMap<String, _>` 的使用者恰好有一個他們不介意失去的 String，他們無法按值將 String 傳遞給 Map。他們必須按參考傳遞，然後讓它被複製（clone）。

一種解決方案是將界定（bound）改為 IntoCow。這可能有一些執行期開銷，但它應該會被插入本身的成本所淹沒，並且在按值的情況下是明顯的改進。

另一個替代方案是 *IntoOwned* 特徵，其簽名為 `(self) -> Owned`，而不是當前 ToOwned 的 `(&self) -> Owned`。IntoOwned 更接近我們實際上為 Entry 鍵所需的語義，因為我們在轉換後並不關心保留它們。這將允許我們根據需要分派到無操作或完整複製。此特徵也適用於 CoW 型別，以及我們當前所有對該型別的使用。然而，FromBorrow 和 IntoOwned 之間的關係目前難以用我們的型別系統表達，因為它必須例如為 `&str` 而非 `str` 實作。IntoOwned 也因為 where 子句中目前缺乏負界定（negative bounds），而難以與 ToOwned「完全」共存。也就是說，我們會希望有一個 IntoOwned 對 ToOwned 的全面 impl，但這由於一致性（coherence）的原因無法正確表達。

本 RFC 不提議這兩種設計中的任何一種，而是選擇保守的 ToOwned，待我們對型別系統有更好的認識後，再考慮「升級」為 IntoOwned、IntoCow 或其他方案。

==============

### 不穩定化 `Bitv::set`

我們可以等待 IndexSet，或讓 `set` 回傳 Result。`set` 確實與 IndexSet 實作是多餘的，而我們不喜歡提供多餘的 API。另一方面，只有 `get` 卻沒有 `set` 感覺有點奇怪。

==============

### `reserve_index` 與 `reserve_len`

`reserve_len` 主要是針對 BitvSet 和 VecMap 而設，這兩個集合的容量語義主要基於它們設定的最大索引，而非它們包含的元素數量。此設計是因為它與 `with_capacity` 等效，以及為將其添加到其他集合（如 `Vec` 或 `RingBuf`）做未來規劃。

然而，也可以選擇 `reserve_index`，它與 `reserve_len` 實際上是相同的方法，但相差一個差異。也就是說，`reserve_len(x) == reserve_index(x - 1)`。這更接近意圖（讓我能使用索引 `7`），但與 `capacity` 有棘手的差一錯誤（off-by-one）。

或者，`reserve_len` 也可以直接稱為 `reserve_capacity`。

==============

### RingBuf `as_slice`

針對此使用案例，考慮了其他設計：

```
/// 嘗試取得一個覆蓋 RingBuf 中所有元素的切片，但在元素不連續的情況下，
/// 可能不得不回傳兩個切片。
pub fn as_slice(&'a self) -> RingBufSlice<'a, T>

enum RingBufSlice<'a, T> {
    Contiguous(&'a [T]),
    Split((&'a [T], &'a [T])),
}
```

```
/// 取得一個覆蓋 RingBuf 中所有元素的切片。這可能需要移動所有元素才能實現。
pub fn to_slice(&mut self) -> &[T]
```

最終選定的方案是最簡單的。特別是，使用列舉並沒有太大幫助，因為大多數程式碼在連續的情況下無論如何都會建立一個空切片以避免程式碼重複。

## 未解決的問題

`reserve_index` 與 `reserve_len`，以及 `Ringbuf::as_slice` 是兩個主要的未解決問題。

[part1]: https://github.com/rust-lang/rfcs/blob/master/text/0235-collections-conventions.md
