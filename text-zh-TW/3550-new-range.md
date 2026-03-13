> 本文為 [RFC 3550](https://rust-lang.github.io/rfcs/3550-new-range.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`new_range`
- 開始日期：2023-12-18
- RFC PR：[rust-lang/rfcs#3550](https://github.com/rust-lang/rfcs/pull/3550)
- 追蹤 Issue：[rust-lang/rust#123741](https://github.com/rust-lang/rust/issues/123741)

## 摘要
[summary]: #summary

在 Edition 2024 中，將範圍運算子 `a..b`、`a..` 和 `a..=b` 改為解析至新的型別 `std::range::Range`、`std::range::RangeFrom` 和 `std::range::RangeInclusive`。這些新型別將不會實作 `Iterator`，而是實作 `Copy` 和 `IntoIterator`。

## 動機
[motivation]: #motivation

目前的可迭代範圍型別（[`Range`]、[`RangeFrom`]、[`RangeInclusive`]）直接實作了 `Iterator`。現在普遍認為這是一個錯誤，因為這使得在這些型別上實作 `Copy` 變得危險，原因在於這兩個 trait 之間的交互方式。

```rust
for x in it.take(3) {  // a *copy* of the iterator is used here
    // ..
}

match it.next() {  // the original iterator (not advanced) is used here
    // ..
}
```

[`Range`]: https://doc.rust-lang.org/stable/core/ops/struct.Range.html
[`RangeFrom`]: https://doc.rust-lang.org/stable/core/ops/struct.RangeFrom.html
[`RangeInclusive`]: https://doc.rust-lang.org/stable/core/ops/struct.RangeInclusive.html

然而，出於多種原因，對 `Copy` 範圍型別有相當大的需求：
- 更符合人體工學地使用，無需明確的 `.clone()` 或重複撰寫 `a..b` 語法
- 用於 `Copy` 型別中（目前人們透過使用元組來解決此問題）

另一個主要動機是 `RangeInclusive` 額外的大小開銷。它使用一個額外的 `bool` 欄位來追蹤上界是否已被迭代器產出，但當該型別不被用作迭代器時，這個額外的大小是無用的。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

Rust 有幾種不同的「範圍」語法，包括以下幾種：

- `a..b` 表示從 `a`（包含）到 `b`（不包含）的範圍。它解析為型別 `std::range::Range`。
  `Range` 的迭代器會以步長 1 從 `a`（包含）產出值到 `b`（不包含）。

- `a..=b` 表示從 `a`（包含）到 `b`（包含）的範圍。它解析為型別 `std::range::RangeInclusive`。
  `RangeInclusive` 的迭代器會以步長 1 從 `a`（包含）產出值到 `b`（包含）。

- `a..` 表示從 `a`（包含）且無上界的範圍。它解析為型別 `std::range::RangeFrom`。
  `RangeFrom` 的迭代器會從 `a` 開始以步長 1 遞增地產出值。

這些型別實作了 `IntoIterator` trait，使其可以直接在 `for` 迴圈中使用：
```rust
for n in 0..5 {
    // `n` = 0, 1, 2, 3, 4
}
```

所有範圍型別在其邊界為 `Copy` 時也是 `Copy` 的，方便重複使用：
```rust
let range = 0..5;

if a_slice[range].contains(x) {
    // ...
}
if b_slice[range].contains(y) {
    // ...
}
```

為了便利性，範圍型別上提供了幾個常用的 `Iterator` 方法作為固有函式：
```rust
for n in (1..).map(|x| x * 2) {
    // n = 2, 4, 6, 8, 10, ...
}
for n in (0..5).rev() {
    // n = 4, 3, 2, 1, 0
}
```

### 舊版範圍型別

在 2024 之前的 Rust 版次中，`a..b`、`a..=b` 和 `a..` 解析為一組不同的型別（現位於 `std::range::legacy`）。這些舊版範圍型別不實作 `Copy`，且直接實作 `Iterator`（而非 `IntoIterator`）。

這意味著任何 `Iterator` 方法都可以直接在這些範圍型別上呼叫：
```rust
let mut range = 0..5;
assert_eq!(range.next(), Some(0));
range.for_each(|n| {
    // n = 1, 2, 3, 4
});
```

提供了 `From` 實作，用於從新範圍型別轉換為舊版範圍型別。

#### 遷移
[migrating]: #migrating

在許多情況下，完全不需要進行任何變更。包括大多數預期接受 `RangeBounds` 或 `IntoIterator` 的地方：
```rust
pub fn takes_range(range: impl std::ops::RangeBounds<usize>) { ... }
takes_range(0..5); // No changes necessary

pub fn takes_iter(range: impl IntoIterator<usize>) { ... }
takes_iter(0..5); // No changes necessary
```

以及大多數直接在範圍上使用 `Iterator` 方法的地方：
```rust
for n in (0..5).rev() { ... } // No changes necessary
for n in (0..5).map(|x| x * 2) { ... } // No changes necessary
```

在其他情況下，`cargo fix --edition` 會根據需要插入 `.into_iter()`：

```rust
pub fn takes_iter(range: impl Iterator<usize>) { ... }
takes_iter((0..5).into_iter()); // Add `.into_iter()`

// Before
(0..5).for_each(...);
// After
(0..5).into_iter().for_each(...); // Add `.into_iter()`

// Before
let mut range = 0..5;
assert_eq!(range.next(), Some(0));
range.for_each(|n| {
    // n = 1, 2, 3, 4
});
// After
let mut range = (0..5).into_iter();
assert_eq!(range.next(), Some(0));
range.for_each(|n| {
    // n = 1, 2, 3, 4
});
```

或者退而轉換為舊版型別：

```rust
// Before
pub fn takes_range(range: std::ops::Range<usize>) { ... }
takes_range(0..5);
// After
pub fn takes_range(range: std::range::legacy::Range<usize>) { ... }
takes_range((0..5).into());
```

### 函式庫遷移

有些函式庫在其公開介面中使用了範圍型別。要在這類函式庫中使用新的範圍型別，使用者需要加入明確的轉換。

為了減少明確轉換的負擔，函式庫應進行以下向後相容的變更：

- 將函式參數從舊版 `Range*` 型別改為 `impl Into<Range*>`
  或在適用的情況下使用 `impl RangeBounds<_>`

```rust
// Before
pub fn takes_range(range: std::ops::Range<usize>) { ... }

// After
pub fn takes_range(range: impl Into<std::range::legacy::Range<usize>>) { ... }
// Or
pub fn takes_range(range: impl std::ops::RangeBounds<usize>) { ... }
```

- 將假設 `Range*: Iterator` 的 trait bound 改為使用 `IntoIterator`
  這是完全向後相容的，歸功於[通用的 `impl<I: Iterator> IntoIterator for I`](https://doc.rust-lang.org/stable/std/iter/trait.IntoIterator.html#impl-IntoIterator-for-I)

```rust
pub struct Wrapper<T> {
    range: Range<T>
};

// Before
impl<T> IntoIterator for Wrapper<T>
where Range<T>: Iterator
{
    type Item = <Range<T> as Iterator>::Item;
    type IntoIter = Range<T>;

    fn into_iter(self) -> Self::IntoIter {
        self.range
    }
}
// After
impl<T> IntoIterator for Wrapper<T>
where Range<T>: IntoIterator
{
    type Item = <Range<T> as IntoIterator>::Item;
    type IntoIter = <Range<T> as IntoIterator>::IntoIter;

    fn into_iter(self) -> Self::IntoIter {
        self.range.into_iter()
    }
}
```

- 當你的函式庫實作了涉及範圍的 trait（例如 `std::ops::Index`）時，為新的範圍型別加入實作

```rust
// Before
use std::ops::{Index, Range};
impl Index<Range<usize>> for Bar { ... }

// After
use std::ops::{Index, Range};
impl Index<Range<usize>> for Bar { ... }
impl Index<std::range::Range<usize>> for Bar { ... }
```

**注意**
- 這些函式庫的變更應在該函式庫的*使用者*過渡到新版次時進行
- 這些變更不要求函式庫本身過渡到新版次

### 診斷訊息

目前有大量的教學材料假設範圍型別實作了 `Iterator`。如果使用者參考了這些過時的材料，編譯器錯誤應引導他們找到新的解決方案。

```
error[E0599]: `Range<usize>` is not an iterator
 --> src/main.rs:4:7
  |
4 |     a.sum()
  |       ^^^ `Range<usize>` is not an iterator
  |
  = note: the Edition 2024 range types implement `IntoIterator`, not `Iterator`
  = help: convert to an iterator first: `a.into_iter().sum()`
  = note: the following trait bounds were not satisfied:
          `Range<usize>: Iterator`
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

**注意：**本 RFC 中的確切名稱和模組路徑僅供示範之用，可在提案被接受後由 _T-libs-api_ 最終確定。

僅為目前的 `Range`、`RangeFrom` 和 `RangeInclusive` 新增替代型別。

Reference 中的[**範圍運算式**頁面](https://doc.rust-lang.org/reference/expressions/range-expr.html)將變更為如下內容

> ### Edition 2024 及之後
>
> `..` 和 `..=` 運算子將建構 `std::range::Range`（或 `core::range::Range`）變體之一的物件，依照下表：
>
> | 產生式                 | 語法          | 型別                         | 範圍                  |
> |------------------------|---------------|------------------------------|-----------------------|
> | _RangeExpr_            | start`..`end  | std::range::Range            | start &le; x &lt; end |
> | _RangeFromExpr_        | start`..`     | std::range::RangeFrom        | start &le; x          |
> | _RangeToExpr_          | `..`end       | std::range::RangeTo          |            x &lt; end |
> | _RangeFullExpr_        | `..`          | std::range::RangeFull        |            -          |
> | _RangeInclusiveExpr_   | start`..=`end | std::range::RangeInclusive   | start &le; x &le; end |
> | _RangeToInclusiveExpr_ | `..=`end      | std::range::RangeToInclusive |            x &le; end |
>
> **注意：**雖然 `std::ops::RangeTo`、`std::ops::RangeFull` 和 `std::ops::RangeToInclusive` 分別是 `std::range::RangeTo`、`std::range::RangeFull` 和 `std::ops::Range::RangeToInclusive` 的重新匯出，但 `std::ops::Range`、`std::ops::RangeFrom` 和 `std::ops::RangeInclusive` 是 `std::range::legacy::` 下型別的重新匯出（而非直接位於 `std::range::` 下的型別），這是為了向後相容。
>
> 範例：
>
> ```rust
> 1..2;   // std::range::Range
> 3..;    // std::range::RangeFrom
> ..4;    // std::range::RangeTo
> ..;     // std::range::RangeFull
> 5..=6;  // std::range::RangeInclusive
> ..=7;   // std::range::RangeToInclusive
> ```
>
> 以下運算式是等價的。
>
> ```rust
> let x = std::range::Range {start: 0, end: 10};
> let y = 0..10;
>
> assert_eq!(x, y);
> ```
>
> ### Edition 2024 之前
>
> `..` 和 `..=` 運算子將建構 `std::range::legacy::Range`（或 `core::range::legacy::Range`）變體之一的物件，依照下表：
>
> | 產生式                 | 語法          | 型別                         | 範圍                  |
> |------------------------|---------------|------------------------------|-----------------------|
> | _RangeExpr_            | start`..`end  | std::range::legacy::Range            | start &le; x &lt; end |
> | _RangeFromExpr_        | start`..`     | std::range::legacy::RangeFrom        | start &le; x          |
> | _RangeToExpr_          | `..`end       | std::range::RangeTo          |            x &lt; end |
> | _RangeFullExpr_        | `..`          | std::range::RangeFull        |            -          |
> | _RangeInclusiveExpr_   | start`..=`end | std::range::legacy::RangeInclusive   | start &le; x &le; end |
> | _RangeToInclusiveExpr_ | `..=`end      | std::range::RangeToInclusive |            x &le; end |
>
> **注意：**`std::ops::Range`、`std::ops::RangeFrom` 和 `std::ops::RangeInclusive` 分別是 `std::range::legacy::` 下對應型別的重新匯出。`std::ops::RangeTo`、`std::ops::RangeFull` 和 `std::ops::RangeToInclusive` 分別是 `std::range::` 下對應型別的重新匯出。
>
> 範例：
>
> ```rust
> 1..2;   // std::range::legacy::Range
> 3..;    // std::range::legacy::RangeFrom
> ..4;    // std::range::RangeTo
> ..;     // std::range::RangeFull
> 5..=6;  // std::range::legacy::RangeInclusive
> ..=7;   // std::range::RangeToInclusive
> ```
>
> 以下運算式是等價的。
>
> ```rust
> let x = std::range::legacy::Range {start: 0, end: 10};
> let y = std::ops::Range {start: 0, end: 10};
> let z = 0..10;
>
> assert_eq!(x, y);
> assert_eq!(x, z);
> ```

### 新路徑

目前沒有語言層級的支援來依據版次解析路徑，因此這些型別必須繼續可透過其目前的路徑存取。然而，它們的標準路徑將變更為位於 `std::range::legacy` 下：

- `std::ops::Range` 將是 `std::range::legacy::Range` 的重新匯出
- `std::ops::RangeFrom` 將是 `std::range::legacy::RangeFrom` 的重新匯出
- `std::ops::RangeInclusive` 將是 `std::range::legacy::RangeFrom` 的重新匯出

為了不破壞現有的文件連結，重新匯出必須保持 `doc(inline)`。

替代型別將位於 `range` 下：

- `std::range::Range` 將是 `std::range::legacy::Range` 的 Edition 2024 替代型別
- `std::range::RangeFrom` 將是 `std::range::legacy::RangeFrom` 的 Edition 2024 替代型別
- `std::range::RangeInclusive` 將是 `std::range::legacy::RangeFrom` 的 Edition 2024 替代型別

`RangeFull`、`RangeTo` 和 `RangeToInclusive` 型別將保持不變。但為了一致性，它們的標準路徑將變更為位於 `range` 下：

- `std::ops::RangeFull` 將是 `std::range::RangeFull` 的重新匯出
- `std::ops::RangeTo` 將是 `std::range::RangeTo` 的重新匯出
- `std::ops::RangeToInclusive` 將是 `std::range::RangeToInclusive` 的重新匯出

### 迭代器型別

因為三個新型別將直接實作 `IntoIterator`，它們需要三個新的對應 `IntoIter` 型別：

- `std::range::IterRange` 將是 `<range::Range<_> as IntoIterator>::IntoIter`
- `std::range::IterRangeFrom` 將是 `<range::RangeFrom<_> as IntoIterator>::IntoIter`
- `std::range::IterRangeInclusive` 將是 `<range::RangeInclusive<_> as IntoIterator>::IntoIter`

這些迭代器型別將實作與舊版範圍型別相同的迭代器 trait（`DoubleEndedIterator`、`FusedIterator` 等），但有以下例外：
- `std::range::IterRange` 將不會對 `u32` 或 `i32` 實作 `ExactSizeIterator`
- `std::range::IterRangeInclusive` 將不會對 `u16` 或 `i16` 實作 `ExactSizeIterator`

舊版範圍型別上的那些 `ExactSizeIterator` 實作[已知是不正確的](https://github.com/rust-lang/rust/blob/495203bf61efabecc2c460be38e1eb0f9952601b/library/core/src/iter/range.rs#L903-L936)。

這些迭代器型別應各自提供一個關聯函式，用於取回剩餘的範圍：

```rust
impl<Idx> IterRange<Idx> {
    pub fn remainder(self) -> Range<Idx>;
}
impl<Idx> IterRangeFrom<Idx> {
    pub fn remainder(self) -> RangeFrom<Idx>;
}
impl<Idx> IterRangeInclusive<Idx> {
    // `None` if the iterator was exhausted
    pub fn remainder(self) -> Option<RangeInclusive<Idx>>;
}
```

### 變更的結構與 API

`std::range::Range` 和 `std::range::RangeFrom` 將與現有型別具有相同的結構，使用公開欄位表示邊界。然而，`std::range::RangeInclusive` 將會變更：
- `start` 和 `end` 將改為公開欄位
- `exhausted` 欄位將完全移除

這使得新的 `RangeInclusive` 與 `Range` 大小相同。

所有三個新型別將具有與舊版型別相同的 trait 實作，但有以下例外：
- 不實作 `Iterator`
- 直接實作 `IntoIterator`（當 `Idx: Step` 時）
- 實作 `Copy`（當 `Idx: Copy` 時）

以下新舊型別之間的轉換將被實作：
```rust
impl<Idx> From<range::Range<Idx>> for range::legacy::Range<Idx>
impl<Idx> From<range::RangeFrom<Idx>> for range::legacy::RangeFrom<Idx>
impl<Idx> From<range::RangeInclusive<Idx>> for range::legacy::RangeInclusive<Idx>

impl<Idx> From<range::legacy::Range<Idx>> for range::Range<Idx>
impl<Idx> From<range::legacy::RangeFrom<Idx>> for range::RangeFrom<Idx>
// Fallible because legacy RangeInclusive can be exhausted
impl<Idx> TryFrom<range::legacy::RangeInclusive<Idx>> for range::RangeInclusive<Idx>
```

新型別應具有固有方法來對應最常見的 `Iterator` 方法使用方式。`map` 和 `rev` 是最低要求；我們將確切的方法集合留待提案被接受後由 _T-libs-api_ 最終確定。

```rust
impl<Idx> Range<Idx> {
    /// Shorthand for `.into_iter().map(...)`
    pub fn map<B, F>(self, f: F) -> iter::Map<<Self as IntoIterator>::IntoIter, F>
    where
        Self: IntoIterator,
        F: FnMut(Idx) -> B,
    {
        self.into_iter().map(f)
    }

    /// Shorthand for `.into_iter().rev()`
    pub fn rev(self) -> iter::Rev<<Self as IntoIterator>::IntoIter>
    where
        Self: IntoIterator,
        <Self as IntoIterator>::IntoIter: DoubleEndedIterator,
    {
        self.into_iter().rev()
    }
}
```

## 缺點
[drawbacks]: #drawbacks

此變更有可能在生態系中造成大量的連鎖變動。連鎖變動主要來自兩個方面：
- 假設範圍為 `Iterator` 的地方
- 涉及範圍的 trait 實作，例如 `Index<legacy::Range<_>>`

即使在較舊的版次上，也需要進行變更以支援新的範圍型別。具體內容請參見[遷移章節](#migrating)。

### 假設範圍為 `Iterator`

這在生態系中並不少見。例如，[`rustc-rayon`](https://github.com/pitaj/rustc-rayon/commit/e76e554512ce25abb48f4118576ede5d7a457918) 和 [`quote`](https://github.com/pitaj/quote/commit/44feebf0594b255a511ff20890a7acbf4d6aeed1) 在實驗期間都需要修補。

### `impl Index<Range<_>> for X`

[針對此模式的 Github 搜尋](https://github.com/search?type=code&q=language%3Arust+NOT+is%3Afork+%28%22Index%3CRange%3C%22+OR+%22Index%3Cops%3A%3ARange%3C%22+OR+%22Index%3Cstd%3A%3Aops%3A%3ARange%3C%22+OR+%22Index%3Ccore%3A%3Aops%3A%3ARange%3C%22+OR+%22Index%3CRangeInclusive%3C%22+OR+%22Index%3Cops%3A%3ARangeInclusive%3C%22+OR+%22Index%3Cstd%3A%3Aops%3A%3ARangeInclusive%3C%22+OR+%22Index%3Ccore%3A%3Aops%3A%3ARangeInclusive%3C%22+OR+%22Index%3CRangeFrom%3C%22+OR+%22Index%3Cops%3A%3ARangeFrom%3C%22+OR+%22Index%3Cstd%3A%3Aops%3A%3ARangeFrom%3C%22+OR+%22Index%3Ccore%3A%3Aops%3A%3ARangeFrom%3C%22%29)得到 784 個檔案，幾乎全部都是真正的匹配結果。很難說其中有多少是已發佈的函式庫，但這確實表明此變更可能產生重大影響。

### 緩解措施

為了緩解這些缺點，我們建議盡快引入並穩定化新型別的最小可行版本，遠在 Edition 2024 發佈之前（甚至在語法功能的實作完成之前）。這將給函式庫時間發佈支援新範圍型別的更新。

一些使用者可能依賴在 Edition 2024 之前未更新的函式庫。這些使用者不必只能接受在程式碼中加入明確轉換。他們也可以選擇繼續使用先前的版次。

## 原理與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 直接在現有型別上實作 `Copy`

`Copy` 迭代器是一個很大的陷阱。[2015 年已決定從所有迭代器中移除 `Copy`](https://github.com/rust-lang/rust/pull/21809)，這個決定不太可能被撤銷。

話雖如此，有幾種可能的方案：
- 精密的 lint 來捕捉迭代器被有問題地複製的情況
- 語言或函式庫功能，允許 `Copy` 結構體擁有某些非 `Copy` 的欄位
- 在這些範圍型別上特化 `IntoIterator`，並在使用 `Iterator` 實作時發出 lint 警告

這些方法都無法解決以下嚴重問題：
- `RangeInclusive` 作為範圍用途時不必要的額外大小
- 不正確的 `ExactSizeIterator` 實作

### 將新型別命名為 `Range` 以外的名稱

我們可以選擇以 `Range` 以外的名稱引入這些新型別。一些被提議的替代名稱：
- Interval
- Span
- Bounds

我們認為保留 `Range` 命名是最佳選擇，原因如下：
- 已有實作 `Copy` 但不實作 `Iterator` 的 `Range*` 型別不會被此變更影響
- 大量使用 `Range` 命名的舊版教學材料和程式碼
- 最好與語法名稱一致（[「range expressions」](https://doc.rust-lang.org/reference/expressions/range-expr.html)）

### 使用舊版範圍型別作為新範圍型別的迭代器

我們可以選擇讓 `new_range.into_iter()` 解析為舊版範圍型別。這將減少我們需要加入標準函式庫的新型別數量。

但舊版範圍型別的 API 表面比標準函式庫中其他 `Iterator` 大得多，後者通常只實作各種迭代器 trait，可能再加上一個 `remainder` 方法。具體來說，標準函式庫中沒有任何迭代器型別具有公開欄位。也沒有任何迭代器實作 `PartialEq`、`Eq`、`Hash`、`Index` 或 `IndexMut`。

`RangeInclusive` 尤其需要在相等性、雜湊和索引方面格外小心，因為它可以被耗盡。透過從其迭代器移除這些實作，我們可以完全防止這種誤用。

支持新型別的最有力論點之一是 `Range<u32 | i32>` 和 `RangeInclusive<u16 | i16>` 的不正確 `ExactSizeIterator` 實作。如果引入新的迭代器型別，這些可以被排除。

最後，新增這些迭代器型別的成本極低，因為我們已經在為範圍本身新增一組新型別了。

### 固有 `map` 應映射邊界，而非回傳迭代器

有人認為固有 `map` 不應回傳迭代器。有些人說他們可能預期它會個別映射每個邊界（`(1..11).map(|x| x*2)` -> `2..22`）。其他人則說這些方法應該回傳 `IntoIterator` 型別。

然而，讓它們回傳迭代器有許多好處：
- 與現有行為一致
- 減少程式碼變動
- 作為其他迭代器方法的入口點

新增這些便利方法不太可能造成困惑，因為這個模式已經非常普遍（如果有的話，情況恰恰相反）。再者，根據函式簽名很容易看出發生了什麼，文件化也很簡單。

改變 `(1..11).map(...)` 的含義是一個巨大的風險。有大量現有的程式碼、文件等以 `Iterator` 的意義使用它。讓它在不同版次之間做完全不同的事情會非常令人困惑，尤其是對新手而言。特別是在許多情況下它可能會靜默地改變含義：

```rust
// Edition 2021
for n in (1..11).map(|n| n*2) {
    // n = 2, 4, 6, ...., 16, 18, 20
}
// Edition 2024?
for n in (1..11).map(|n| n*2) {
    // n = 2, 3, 4, 5, 6, 7, ...., 15, 16, 17, 18, 19, 20, 21
}
```

如果有映射邊界的方法需求，應以不同的名稱新增，例如 `map_bounds`，甚至可以作為 `RangeBounds` 上的方法。

### 隱式轉換（強制轉型）

本提案特意避免涉及任何形式的隱式轉換。新增從新型別到舊版型別的強制轉型會有一些好處：

- 自動遷移到 Edition 2024 時避免明確轉換
- 幾乎不需要（甚至完全不需要）函式庫變更來支援新型別

強制轉型將有效地消除本 RFC 的主要缺點。然而，新增隱式轉換本身也有嚴重的缺點：

- 使程式碼更難推理
- 進一步模糊語言和函式庫之間的界線
- 影響型別推導

在此特定情境中，強制轉型還需要在 trait 解析期間被考慮才能發揮顯著作用，而目前在其他情況下（如 deref 強制轉型）並未這樣做。

#### 範圍字面值

我們可以將範圍運算式視為一種字面值，並僅在範圍語法的位置將其「強制轉型」為舊版範圍型別。類似於整數字面值，具體型別將根據上下文選擇，就像 `4` 可以用在任何預期任何整數型別的地方一樣。

這與強制轉型相比缺點較少，但兩種方法都為編譯器實作增加了很大的成本。

考慮到需要變更的函式庫相對較少、必要時新增明確轉換的容易程度，以及使用者可以在等待函式庫支援的同時繼續使用先前版次的選項，我們認為兩種方法的缺點都不值得。

## 先前技術
[prior-art]: #prior-art

[copy-range](https://docs.rs/copy-range) crate 提供了與此處提議相似的型別。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

### 生態系衝擊

我們必須在穩定化之前考慮此變更對生態系的影響。

- 我們如何適當地記錄和執行生態系的過渡？
- 將此變更傳播到整個生態系需要多少時間？
- 我們對生態系的滲透程度滿意到什麼程度？
- 在進行語言層級的變更之前，我們需要多少時間來使用穩定的函式庫型別？
- 希望維持特定 MSRV 的函式庫怎麼辦？
- 考慮到所有的緩解措施（診斷訊息、遷移和 lint，但不包括語言層級的變更），生態系的衝擊程度是否可接受？
- 對新函式庫的期望是什麼？它們應該繼續支援兩組範圍型別，還是僅支援新的？
- 新的 Rust 使用者是否需要因為下游使用者的程式碼而了解較舊的版次？

### API

我們將以下事項留待本提案被接受且穩定化之前，由 **libs-api** 團隊決定：

- 新範圍型別上從 `Iterator` 複製的固有方法集合
- 確切的模組路徑和型別名稱
  + 新型別是否應位於 `std::ops::range::` 下？
  + `IterRange`、`IterRangeInclusive` 還是只用 `Iter`、`IterInclusive`？或者 `RangeIter`、`RangeInclusiveIter`...？
- 其他與範圍相關的項目（如 `RangeBounds`）是否也應移至 `range` 模組下？
- `RangeFrom` 是否真的應該實作 `IntoIterator`，還是應該要求明確的 `.iter()` 呼叫？將其用作迭代器[可能是個陷阱](https://github.com/rust-lang/libs-team/issues/304)，通常人們想要的是 `start..=MAX`。此外，這與不實作 `IntoIterator` 的 `RangeTo` 不一致。
- 是否應該有一種方式來取得就地修改範圍的迭代器，而非透過值取得範圍？這將允許像 `range.by_ref().next()` 這樣的操作。
- 是否應該有一個從舊版到新版 `RangeInclusive` 的無誤轉換？
```rust
impl<Idx> From<legacy::RangeInclusive<Idx>> for RangeInclusive<Idx> {
    // How do we handle the `exhausted` case, set `end < start`?
}
```

## 未來的可能性
[future-possibilities]: #future-possibilities

- 隱藏或棄用直接位於 `ops` 下的範圍相關項目（不破壞現有連結或在先前版次上觸發棄用警告）。
- `RangeTo(Inclusive)::rev()` 回傳迭代器？
- `IterRangeInclusive` 可以在邊界未佔滿索引型別完整值域的情況下進行最佳化：

```rust
enum IterRangeInclusiveImpl<Idx> {
    // Used when `end < Idx::MAX`
    // Works like `start..(end + 1)`
    Exclusive { start: Idx, end: Idx },
    // Used when `end == Idx::MAX && start > Idx::MIN`
    // Works like `((start - 1)..end).map(|i| i + 1)`
    ExclusiveOffset { start: Idx, end: Idx },
    // Only used when `start == Idx::MIN` and `end == Idx::MAX`
    // Works like `start..=end` does now
    // No need for `exhausted` flag, uses `start < end` instead
    Inclusive { start: Idx, end: Idx },
}

pub struct IterRangeInclusive<Idx> {
    inner: IterRangeInclusiveImpl<Idx>,
}
```

[playground](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=dc5a5009cd311a86d54d258a8471cf88)
