> 本文為 [RFC 2351](https://rust-lang.github.io/rfcs/2351-is-sorted.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `is_sorted`
- Start Date: 2018-02-24
- RFC PR: [rust-lang/rfcs#2351](https://github.com/rust-lang/rfcs/pull/2351)
- Rust Issue: [rust-lang/rust#53485](https://github.com/rust-lang/rust/issues/53485)

## 摘要
[summary]: #summary

為 `[T]` 新增 `is_sorted`、`is_sorted_by` 和 `is_sorted_by_key` 方法；為 `Iterator` 新增 `is_sorted` 和 `is_sorted_by` 方法。

## 動機
[motivation]: #motivation

在許多情況下，我們需要檢查一個元素序列是否已排序。最重要的使用場景可能是**單元測試**和**前置/後置條件檢查**。

Rust 標準函式庫中缺少 `is_sorted()` 函式，導致[無數程式設計師自行實作](https://github.com/search?l=Rust&q=%22fn+is_sorted%22&type=Code&utf8=%E2%9C%93)。雖然可以用 iterator 寫出一行式的解法（例如 `(0..arr.len() - 1).all(|i| arr[i] <= arr[i + 1])`¹），但在撰寫*和*閱讀程式碼時仍然是不必要的心智負擔。

在[主要程式碼倉庫中的對應 issue](https://github.com/rust-lang/rust/issues/44370)（以下引用了其中一些留言）中，所有人似乎都同意基本前提：我們需要這樣的函式。

在標準函式庫中提供 `is_sorted()` 及相關方法將能：
- 避免人們花時間撰寫自己的版本，
- 透過清楚展示作者意圖來改善程式碼的可讀性，
- 鼓勵撰寫更多單元測試和/或前置/後置條件檢查。

此函式實用性的另一個證明是許多其他語言的標準函式庫都有收錄：
C++ 的 [`std::is_sorted`](http://en.cppreference.com/w/cpp/algorithm/is_sorted)、
Go 的 [`sort.IsSorted`](https://golang.org/pkg/sort/#IsSorted)、
D 的 [`std.algorithm.sorting.is_sorted`](https://dlang.org/library/std/algorithm/sorting/is_sorted.html)
等等。（有趣的是，許多（大多數）較高階的程式語言——如 Ruby、Javascript、Java、Haskell 和 Python——似乎缺少這樣的函式。）

¹ 在本 RFC 的初始版本中，這段程式碼片段包含一個 bug（使用 `<` 而非 `<=`）。這個微妙的錯誤經常發生：在本 RFC 中、[在本 RFC 的討論串中](https://github.com/rust-lang/rfcs/pull/2351#issuecomment-370126518)、在[這個 StackOverflow 回答中](https://stackoverflow.com/posts/51272639/revisions)以及許多其他地方。因此，避免這個常見 bug 是新增 `is_sorted()` 的另一個好理由。

### 透過 SIMD 實作快速版本

最後，對於許多常見型別，可以透過 SIMD 指令實作 `is_sorted`，這能顯著提升速度。不太可能有很多程式設計師會花時間自己撰寫 SIMD 程式碼，因此如果這項相當困難的實作工作在標準函式庫中完成，所有人都能受益。



## 指南級說明
[guide-level-explanation]: #guide-level-explanation

以下是 `Iterator` 兩個新方法以及 `[T]::is_sorted_by_key` 的可能文件：

> ```rust
> fn is_sorted(self) -> bool
> where
>     Self::Item: PartialOrd,
> ```
> 檢查此 iterator 的元素是否已排序。
>
> 也就是說，對於每個元素 `a` 及其後續元素 `b`，必須滿足 `a <= b`。如果 iterator 恰好產生零個或一個元素，則回傳 `true`。
>
> 請注意，如果 `Self::Item` 僅實作 `PartialOrd` 而非 `Ord`，上述定義意味著如果任何兩個連續項目不可比較，此函式將回傳 `false`。
>
> ### 範例
>
> ```rust
> assert!([1, 2, 2, 9].iter().is_sorted());
> assert!(![1, 3, 2, 4).iter().is_sorted());
> assert!([0].iter().is_sorted());
> assert!(std::iter::empty::<i32>().is_sorted());
> assert!(![0.0, 1.0, std::f32::NAN].iter().is_sorted());
> ```
> ---
>
> ```rust
> fn is_sorted_by<F>(self, compare: F) -> bool
> where
>     F: FnMut(&Self::Item, &Self::Item) -> Option<Ordering>,
> ```
> 使用給定的比較函式檢查此 iterator 的元素是否已排序。
>
> 此函式不使用 `PartialOrd::partial_cmp`，而是使用給定的 `compare` 函式來決定兩個元素的順序。除此之外，它等同於 `is_sorted`；更多資訊請參閱其文件。
>
> ---
>
> （*適用於 `[T]`*）
>
> ```rust
> fn is_sorted_by_key<F, K>(&self, f: F) -> bool
> where
>     F: FnMut(&T) -> K,
>     K: PartialOrd,
> ```
> 使用給定的鍵提取函式檢查此 slice 的元素是否已排序。
>
> 此函式不直接比較 slice 的元素，而是比較由 `f` 所決定的元素的鍵。除此之外，它等同於 `is_sorted`；更多資訊請參閱其文件。
>
> ### 範例
>
> ```rust
> assert!(["c", "bb", "aaa"].is_sorted_by_key(|s| s.len()));
> assert!(![-2i32, -1, 0, 3].is_sorted_by_key(|n| n.abs()));
> ```

`[T]::is_sorted` 和 `[T]::is_sorted_by` 的方法將具有與上方所示類似的文件。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 提議為 `[T]`（slice）和 `Iterator` 新增以下方法：

```rust
impl<T> [T] {
    fn is_sorted(&self) -> bool
    where
        T: PartialOrd,
    { ... }

    fn is_sorted_by<F>(&self, compare: F) -> bool
    where
        F: FnMut(&T, &T) -> Option<Ordering>,
    { ... }

    fn is_sorted_by_key<F, K>(&self, f: F) -> bool
    where
        F: FnMut(&T) -> K,
        K: PartialOrd,
    { ... }
}

trait Iterator {
    fn is_sorted(self) -> bool
    where
        Self::Item: PartialOrd,
    { ... }

    fn is_sorted_by<F>(mut self, compare: F) -> bool
    where
        F: FnMut(&Self::Item, &Self::Item) -> Option<Ordering>,
    { ... }
}
```

除了上述變更外，新增到 `[T]` 的三個方法也應加入 `core::slice::SliceExt`，因為它們不需要堆積配置。

重申前一節的精確語意：這些方法在且僅在對每個元素 `a` 及其後續元素 `b`，條件 `a <= b` 成立時回傳 `true`。對於零個或一個元素的 slice/iterator，回傳 `true`。對於實作了 `PartialOrd` 但未實作 `Ord` 的元素，如果任何兩個連續元素不可比較，函式會回傳 `false`（這是上述 `a <= b` 條件的隱含結果）。

範例實作可在[此處](https://play.rust-lang.org/?gist=431ff42fe8ba5980fcf9250c8bc4492b&version=stable)找到。


## 缺點
[drawbacks]: #drawbacks

這會稍微增加標準函式庫的大小。

## 理由與替代方案
[alternatives]: #alternatives

### 僅為 `Iterator` 新增方法，不為 `[T]` 新增
如果不直接為 slice 定義 `is_sorted()`，仍然可以透過 `iter()` 取得 iterator 來輕鬆測試 slice 是否已排序。因此，不需要寫 `v.is_sorted()`，而是寫 `v.iter().is_sorted()`。

由於 `PartialOrd` 的 blanket impl 為所有 `PartialOrd` 型別的參考實作了 `PartialOrd`，這對 `is_sorted()` 始終有效。對於 `is_sorted_by`，這會在閉包參數中引入額外的參考（即 `v.iter().is_sorted_by(|a, b| ...))` 其中 `a` 和 `b` 為 `&&T`）。

雖然這兩個不便之處不是致命問題，但能直接在 slice（及所有 `Deref<Target=[T]>` 型別）上呼叫這三個方法，對許多程式設計師來說可能更為理想（尤其考慮到類 slice 資料結構的普及性，如 `Vec<T>`）。此外，`sort` 方法及其相關方法是定義在 slice 上的，因此人們可能也會期望在那裡找到 `is_sorted()` 方法。


### 也為其他資料結構（如 `LinkedList`）新增這三個方法
為標準函式庫中的每個資料結構新增這些方法會產生大量重複程式碼。理想情況下，我們應該有一個代表序列型資料結構的 trait，並僅為該 trait 新增 `is_sorted` 及相關方法。目前我們沒有這樣的 trait；因此 `Iterator` 是次佳選擇。基於上述原因（普及性和 `sort()`），slice 值得特別對待。


### `Iterator::while_sorted`、`is_sorted_until`、`sorted_prefix`、`num_sorted`⋯⋯
[在主要程式碼倉庫的 issue 中](https://github.com/rust-lang/rust/issues/44370)，有人提出了關於完全消耗 iterator 的顧慮。一些替代方案，例如 [`while_sorted`](https://github.com/rust-lang/rust/issues/44370#issuecomment-327873139)，曾被建議過。然而，消耗 iterator 既不罕見也不是問題。`count()`、`max()` 等許多方法也會消耗 iterator。[一則留言](https://github.com/rust-lang/rust/issues/44370#issuecomment-344516366)提到：

> 我對 Iterator 上的等效方法持些許懷疑態度，因為回傳值似乎不具可操作性——你不會在發現 iterator 尚未排序後去「排序」它。在真實程式碼中，有哪些不涉及對 slice 進行疊代的使用場景？

如上所述，`Iterator` 是代表序列型資料結構的 trait 的次佳選擇。因此，要檢查 `LinkedList`、`VecDeque` 或其他序列型資料結構是否已排序，只需呼叫 `collection.iter().is_sorted()`。這很可能是 `Iterator` 的 `is_sorted` 方法的主要用途。此外，像 `if v.is_sorted() { v.sort(); }` 這樣的程式碼並不太實用：`sort()` 對已排序的陣列本身就以 O(n) 執行。

像 `is_sorted_until` 這樣的建議也不太實用：可以輕鬆取得子 slice 或 iterator 的一部分（透過 `.take()`）並對該部分呼叫 `is_sorted()`。


## 未解決問題
[unresolved]: #unresolved-questions


### 是否也應為 `Iterator` 新增 `is_sorted_by_key`？

本 RFC 提議僅為 `[T]` 新增 `is_sorted_by_key`，而不為 `Iterator` 新增。後者的新增不太實用，因為可以輕鬆透過呼叫 `.map(...).is_sorted()` 來達到與 `.is_sorted_by_key(...)` 相同的效果。不過，為了一致性和易用性，仍可能值得納入該函式。標準函式庫已經包含許多排序相關函式，所有這些函式都有三種風格：*原始*、`_by` 和 `_by_key`。到現在，程式設計師可能會期望也有 `is_sorted_by_key`。


### 改為新增 `std::cmp::is_sorted`

如[此處](https://github.com/rust-lang/rust/issues/44370#issuecomment-345495831)所建議，也可以將此自由函式（加上 `_by` 和 `_by_key` 版本）新增到 `std::cmp`：

```rust
fn is_sorted<C>(collection: C) -> bool
where
    C: IntoIterator,
    C::Item: Ord,
```

這可以被視為更好的設計，因為它避免了哪些資料結構應該擁有 `is_sorted` 方法的問題。然而，它可能有較難被發現以及較不方便（需要長路徑或 import）的缺點。


### 要求 `Ord` 而非僅 `PartialOrd`

如本 RFC 所提議，`is_sorted` 僅要求其元素實作 `PartialOrd`。如果遇到兩個不可比較的元素，則回傳 `false`。這可能是為部分可排序元素定義此函式的唯一實用方式。

雖然能對僅包含部分可排序元素（如浮點數）的 slice 呼叫 `is_sorted()` 很方便，但我們可能想使用更強的 `Ord` 約束：

- 首先，對大多數程式設計師來說，此函式對部分排序元素的定義可能不是*立即*清楚的（不過文件應足以作為說明）。
- 其次，能對某物呼叫 `is_sorted` 可能會讓大多數程式設計師認為，對同一物呼叫 `sort` 也是可能的。`is_sorted` 和 `sort` 有不同的約束因此可能導致混淆。
- 最後，`is_sorted_by` 函式目前使用一個回傳 `Option<Ordering>` 的閉包。這與 `sort_by` 的閉包不同，且在大多數情況下看起來比必要的更複雜。
