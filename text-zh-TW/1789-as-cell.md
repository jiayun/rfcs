> 本文為 [RFC 1789](https://rust-lang.github.io/rfcs/1789-as-cell.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: as_cell
- Start Date: 2016-11-13
- RFC PR: [rust-lang/rfcs#1789](https://github.com/rust-lang/rfcs/pull/1789)
- Rust Issue: [rust-lang/rust#43038](https://github.com/rust-lang/rust/issues/43038)

## 摘要
[summary]: #summary

- 修改 `Cell<T>` 以允許 `T: ?Sized`。
- 保證 `T` 與 `Cell<T>` 具有相同的記憶體佈局。
- 透過標準函式庫啟用以下轉換：
  - `&mut T -> &Cell<T> where T: ?Sized`
  - `&Cell<[T]> -> &[Cell<T>]`

> 注意：https://github.com/rust-lang/rfcs/pull/1651 最近已被接受，
> 因此不再需要 `T: Copy` 的限制。

## 動機
[motivation]: #motivation

Rust 的迭代器提供了一種安全、快速的方式來遍歷集合，同時避免額外的邊界檢查。

然而，由於借用檢查器的限制，當我們嘗試在對同一資料結構進行元素修改的同時擁有多個迭代器時，就會遇到問題。

對於許多處理整數、浮點數或類似基本資料型別的低階演算法來說，這樣的需求並不罕見。

例如，某個演算法可能需要...

- 對每個元素，存取其他每個元素。
- 對每個元素，存取在其前後若干個位置的元素。

目前對於此類演算法的解決方案是退回到 C 風格的 for 迴圈與索引，如下所示...

```rust

let v: Vec<i32> = ...;

// 範例 1
for i in 0..v.len() {
    for j in 0..v.len() {
        v[j] = f(v[i], v[j]);
    }
}

// 範例 2
for i in n..v.len() {
    v[i] = g(v[i - n]);
}

```

...但這會重新引入潛在的邊界檢查開銷。

另一種替代方案（在不改變實際演算法的前提下），是使用內部可變性，以便在對資料有重疊共享視圖的情況下仍能安全地進行修改：

```rust
let v: Vec<Cell<i32>> = ...;

// 範例 1
for i in &v {
    for j in &v {
        j.set(f(i.get(), j.get()));
    }
}

// 範例 2
for (i, j) in v[n..].iter().zip(&v) {
    i.set(g(g.get()));
}

```

這樣做的優點是既能進行無邊界檢查的迭代，也允許別名引用，但同時也有一些限制，使其無法普遍適用，具體包括：

- 需要修改包含資料的資料結構定義（這並非總是可行，因為它可能來自外部程式碼）。
- 喪失了直接提供 `&T` 和 `&mut T` 引用的能力。

本 RFC 提出了一種在可使用 `Cell<T>` 的情況下解決上述問題的方法：向標準函式庫引入簡單的轉換函式，使得能夠從可變借用的 `T` 建立共享借用的 `Cell<T>`。

這樣一來，原始資料結構可以保持不變，同時允許在需要時臨時採用 `Cell` API。
以 `Cell::from_mut_slice(&mut [T]) -> &[Cell<T>]` 為例，前述範例可以改寫如下：

```rust
let mut v: Vec<i32> = ...;

// 轉換可變借用
let v_slice: &[Cell<T>] = Cell::from_mut_slice(&mut v);

// 範例 1
for i in v_slice {
    for j in v_slice {
        j.set(f(i.get(), j.get()));
    }
}

// 範例 2
for (i, j) in v_slice[n..].iter().zip(v_slice) {
    i.set(g(g.get()));
}

```

## 詳細設計
[design]: #detailed-design

### 語言層面

本提案的核心是將 `&T` 轉換為 `&Cell<T>` 的能力，為了使其安全，__需要保證 `T` 和 `Cell<T>` 具有相同的記憶體佈局__，並且不存在因將不含 `UnsafeCell` 的型別引用視為含有 `UnsafeCell` 的型別引用而產生的程式碼生成問題。

就作者所知，這兩點應該已經隱含地來自 `Cell` 的語義以及 Rust/LLVM 的別名概念：

- `Cell` 是基於對 `T` 進行記憶體複製的安全內部可變性，因此不需要額外的欄位或填充。
- `&mut T -> &U` 是一種子借用，它會在其存活期間阻止對原始 `&mut T` 的存取，因此不存在別名。

### 標準函式庫

#### `from_mut`

我們向 cell API 新增一個建構子，啟用 `&mut T -> &Cell<T>` 轉換，其實作等同於對兩個指標進行 `transmute()`：

```rust
impl<T> Cell<T> {
    fn from_mut<'a>(t: &'a mut T) -> &'a Cell<T> {
        unsafe {
            &*(t as *mut T as *const Cell<T>)
        }
    }
}
```

未來也可以透過 `AsRef`、`Into` 或 `From` 的實作來提供此功能。

#### 不定大小的 `Cell<T>`

我們擴充 `Cell<T>` 以允許 `T: ?Sized`，並將所有相容的方法移至限制較少的 impl 區塊中：

```rust
pub struct Cell<T: ?Sized> {
    value: UnsafeCell<T>,
}

impl<T: ?Sized> Cell<T> {
    pub fn as_ptr(&self) -> *mut T;
    pub fn get_mut(&mut self) -> &mut T;
    pub fn from_mut(value: &mut T) -> &Cell<T>;
}
```

這純粹是為了啟用下面的 cell 切片功能，對任何現有程式碼應無其他影響。

#### Cell 切片

我們啟用從 `&Cell<[T]>` 到 `&[Cell<T>]` 的轉換。乍看之下這似乎違反了 `Cell` 的「不提供內部引用」API，但實際上是安全的：

- 切片代表一組相鄰的元素。因此，若 `&mut T -> &Cell<T>` 是合法的，則 `&mut [T] -> &[Cell<T>]` 也同樣成立。`&mut [T] -> &Cell<[T]>` 透過代換可從 `&mut T -> &Cell<T>` 推導出來，所以 `&Cell<[T]> <-> &[Cell<T>]` 必然有效。
- `Cell<T>` 的 API 是透過單執行緒記憶體複製來允許內部可變性。由於記憶體複製只是複製組成某型別的所有位元，因此無論是透過 `&Cell<[T]>` 對切片的所有元素執行記憶體複製，還是透過 `&Cell<T>` 對單個元素執行記憶體複製，效果是相同的。
- 還可以換個角度來看：如果我們對 `&mut [T]` 的每個元素建立 `&mut T`，然後將每個轉換為 `&Cell<T>`，它們的位址可以「拼接」回一個 `&[Cell<T>]`。

為了方便使用，我們透過為 `Cell<[T]>` 實作 `Index` 來公開這個轉換：

```rust
impl<T> Index<RangeFull> for Cell<[T]> {
    type Output = [Cell<T>];

    fn index(&self, _: RangeFull) -> &[Cell<T>] {
        unsafe {
            &*(self as *const Cell<[T]> as *const [Cell<T>])
        }
    }
}

impl<T> Index<Range<usize>> for Cell<[T]> {
    type Output = [Cell<T>];

    fn index(&self, idx: Range<usize>) -> &[Cell<T>] {
        &self[..][idx]
    }
}

impl<T> Index<RangeFrom<usize>> for Cell<[T]> {
    type Output = [Cell<T>];

    fn index(&self, idx: RangeFrom<usize>) -> &[Cell<T>] {
        &self[..][idx]
    }
}

impl<T> Index<RangeTo<usize>> for Cell<[T]> {
    type Output = [Cell<T>];

    fn index(&self, idx: RangeTo<usize>) -> &[Cell<T>] {
        &self[..][idx]
    }
}

impl<T> Index<usize> for Cell<[T]> {
    type Output = Cell<T>;

    fn index(&self, idx: usize) -> &Cell<T> {
        &self[..][idx]
    }
}
```

使用這些功能，動機一節中的範例可以改寫如下：

```rust
let mut v: Vec<i32> = ...;

// 轉換可變借用
let v_slice: &[Cell<T>] = &Cell::from_mut(&mut v[..])[..];

// 範例 1
for i in v_slice {
    for j in v_slice {
        j.set(f(i.get(), j.get()));
    }
}

// 範例 2
for (i, j) in v_slice[n..].iter().zip(v_slice) {
    i.set(g(g.get()));
}

```

### 可能的擴充

本提案僅涵蓋基本情況 `&mut T -> &Cell<T>` 以及對 `[T]` 的簡易擴充，但理論上這種轉換可以適用於許多「高層次可變引用」型別，例如可變迭代器（目標是透過此方式使其可複製）。

參見 https://play.rust-lang.org/?gist=d012cebf462841887323185cff8ccbcc&version=stable&backtrace=0 以取得範例實作及更複雜的使用案例，以及 https://crates.io/crates/alias 以瞭解一個提供這些功能的現有 crate。

## 如何教學
[how-we-teach-this]: #how-we-teach-this

> 哪些名稱和術語最適合描述這些概念？為什麼？
> 這個想法最好如何呈現——作為現有 Rust 模式的延伸，還是作為全新的概念？

這個 API 可以描述為「臨時採用內部可變性」。它是對 `Cell<T>` 現有用法的更靈活延伸，因為若你對 `Cell<T>` 有可變存取權，`Cell<T>` 就不再需要存在於原始位置。

> 接受此提案是否會改變在任何層面上教導 Rust 新使用者的方式？
> 應該如何向現有的 Rust 使用者介紹和教導這個功能？

就目前而言，這個 API 只是提供了一些便利的轉換函式。儘管如此，透過合法化 `&mut T -> &Cell<T>` 轉換，有潛力對資料結構存取器的提供方式帶來重大改變：

在現今的 Rust 中，通常有三種不同的方式：
- 從 `T` 開始並回傳 `U` 的所有權存取。
- 從 `&T` 開始並回傳 `&U` 的共享借用存取。
- 從 `&mut T` 開始並回傳 `&mut U` 的可變借用存取。

有了這項改變，在許多情況下可以新增第四種存取器：

- 從 `&mut T` 開始並回傳 `&Cell<U>` 的共享借用 cell 存取。

例如，現今存在：

- `Vec<T> -> std::vec::IntoIter<T>`，回傳 `T` 值，且可複製。
- `&[T] -> std::slice::Iter<T>`，回傳 `&T` 值，因進行共享借用而可複製。
- `&mut [T] -> std::slice::IterMut<T>`，回傳 `&mut T` 值，因進行可變借用而不可複製。

然後我們可以新增第四種迭代器：

- `&mut [T] -> std::slice::CellIter<T>`，回傳 `&Cell<T>` 值，因進行共享借用而可複製。

因此，我們有可能改變教導「所有權三規則」的方式，將其改為「所有權四規則」。

> 這需要對《Rust 參考手冊》、《Rust 程式設計語言》和/或《Rust by Example》進行哪些補充或修改？

- 參考手冊應說明 `&mut T -> &Cell<T>` 轉換，或更具體地說，`&mut T -> &UnsafeCell<T>` 轉換是合法的。
- 書籍在談及內部可變性時可以使用此處引入的 API，並以其作為「臨時採用」的範例。
- Rust by Example 可以提供一些此 API 有用的基本範例情境，例如動機一節中提到的那些。

## 缺點
[drawbacks]: #drawbacks

> 為什麼我們*不*應該這樣做？

- 增加了 `Cell` API 的複雜度。
- `T` -> `Cell<T>` 的 transmute 相容性保證可能不是一個值得提供的保證。

## 替代方案
[alternatives]: #alternatives

### 移除 cell 切片

除了在 `Cell` 中允許不定大小型別並新增 `Index` 實作，也可以只提供一個 `&mut [T] -> &[Cell<T>]` 轉換函式：

```rust
impl<T> Cell<T> {
    /// [...]

    fn from_mut_slice<'a>(t: &'a mut [T]) -> &'a [Cell<T>] {
        unsafe {
            &*(t as *mut [T] as *const [Cell<T>])
        }
    }
}
```

用法：

```rust
let mut v: Vec<i32> = ...;

// 轉換可變借用
let v_slice: &[Cell<T>] = Cell::from_mut_slice(&mut v);

// 範例 1
for i in v_slice {
    for j in v_slice {
        j.set(f(i.get(), j.get()));
    }
}

// 範例 2
for (i, j) in v_slice[n..].iter().zip(v_slice) {
    i.set(g(g.get()));
}
```

這比 `&mut [T] -> &Cell<[T]> -> &[Cell<T>]` 的分步轉換模組化程度更低，但本質上提供了相同的 API。

### 僅保留語言層面的保證

這種轉換可以被保證為正確的，但不由 std 本身提供。這可以為像 [alias](https://crates.io/crates/alias) 這樣的外部實作提供合法性依據。

### 不提供任何保證

若無法提供這種轉換的安全保證，程式碼就必須像今天一樣使用直接索引，要麼承擔可能的邊界檢查開銷，要麼使用 unsafe 程式碼來避免它們。

### 用 `Deref` 取代 `Index` 實作

不使用 `Index` 實作，只提供以下 `Deref` 實作：

```rust
impl<T> Deref for Cell<[T]> {
    type Target = [Cell<T>];

    fn deref(&self) -> &[Cell<T>] {
        unsafe {
            &*(self as *const Cell<[T]> as *const [Cell<T>])
        }
    }
}
```

優點：

- 由於 deref 強制轉換和自動 deref，可以自動進行轉換。
- 減少冗餘，不需要重複 `[T]` 的切片實作。

缺點：

- `Cell<[T]> -> [Cell<T>]` 的轉換似乎不是 `Deref` 的良好使用案例，因為 `Cell<[T]>` 並非智慧指標。

### 轉換為 `&mut Cell<T>` 而非 `&Cell<T>`

沒有任何使 `&mut T -> &Cell<T>` 轉換安全的理由會阻止 `&mut T -> &mut Cell<T>` 也是安全的，而且後者可以輕易轉換為 `&Cell<T>`，同時還允許可變存取——例如呼叫 `Cell::as_mut()` 進行反向轉換。

類似地，也可以有一種方式將 `&mut [Cell<T>]` 轉換回 `&mut [T]`。

然而，這似乎並不真正有用，因為使用此 API 的唯一理由是利用共享的內部可變性。

### 以不同方式公開這些函式

除了作為 `Cell` 的建構子，也可以只在 `std::cell` 中提供獨立函式：

```rust
fn ref_as_cell<T>(t: &mut T) -> &Cell<T> {
    unsafe {
        &*(t as *mut T as *const Cell<T>)
    }
}

fn cell_slice<T>(t: &Cell<[T]>) -> &[Cell<T>] {
    unsafe {
        &*(t as *const Cell<[T]> as *const [Cell<T>])
    }
}
```

在另一個極端，若這個功能最終被廣泛使用，我們可以透過專用特徵來提供這些轉換，可能放入 prelude，或使用 std 一致性技巧直接在 `&mut T` 和 `&mut [T]` 上實作：

```rust
trait AsCell {
    type Cell;
    fn as_cell(self) -> Self::Cell;
}

impl<'a, T> AsCell for &'a mut T {
    type Cell = &'a Cell<T>;
    fn as_cell(self) -> Self::Cell {
        unsafe {
            &*(self as *mut T as *const Cell<T>)
        }
    }
}
```

但考慮到向指標類型新增方法的問題，這種方法總體上可能不是個好主意（參見 `Rc` 和 `Arc` 的情況）。

## 未解決的問題
[unresolved]: #unresolved-questions

目前沒有。
