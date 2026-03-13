> 本文為 [RFC 1434](https://rust-lang.github.io/rfcs/1434-contains-method-for-ranges.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `contains_method`
- Start Date: 2015-12-28
- RFC PR: [rust-lang/rfcs#1434](https://github.com/rust-lang/rfcs/pull/1434)
- Rust Issue: [rust-lang/rust#32311](https://github.com/rust-lang/rust/issues/32311)

## 摘要
[summary]: #summary

為 `Range`、`RangeFrom` 和 `RangeTo` 實作 `contains()` 方法，用於檢查某個數值是否在該範圍內。

請注意，替代方案與主要提案同樣重要。

## 動機
[motivation]: #motivation

此提案的動機很單純：能夠撰寫更簡潔、更具表達力的程式碼。這個 RFC 在不引入語法糖的情況下達到相同效果。

## 詳細設計
[design]: #detailed-design

為 `Range`、`RangeFrom` 和 `RangeTo` 實作 `contains()` 方法。此方法將檢查某個數值是否在該範圍的邊界內，並根據範圍所定義的條件回傳一個布林值。

實作如下（放置於 libcore 中，並由 libstd 重新匯出）：

```rust
use core::ops::{Range, RangeTo, RangeFrom};

impl<Idx> Range<Idx> where Idx: PartialOrd<Idx> {
    fn contains(&self, item: Idx) -> bool {
        self.start <= item && self.end > item
    }
}

impl<Idx> RangeTo<Idx> where Idx: PartialOrd<Idx> {
    fn contains(&self, item: Idx) -> bool {
        self.end > item
    }
}

impl<Idx> RangeFrom<Idx> where Idx: PartialOrd<Idx> {
    fn contains(&self, item: Idx) -> bool {
        self.start <= item
    }
}

```

## 缺點
[drawbacks]: #drawbacks

缺乏泛型支援（請參閱替代方案）。

## 替代方案
[alternatives]: #alternatives

### 新增 `Contains` trait

此 trait 提供 `.contains()` 方法，並為所有範圍型別實作它。

### 新增 `.contains<I: PartialEq<Self::Item>>(i: I)` 迭代器方法

此方法回傳一個布林值，告知迭代器是否包含作為參數傳入的項目。透過方法特化，可以達到與本 RFC 所提議方法相同的效能。

相較於僅傳入閉包並與 `any()` 方法比較項目，此方案更具靈活性，且能提供更好的效能（得益於特化機制）。

### 讓 `.any()` 對新 trait 進行泛型化

將此 trait 命名為 `ItemPattern<Item>`。此 trait 為 `Item` 和 `FnMut(Item) -> bool` 實作。這在某種程度上類似於 `std::str::pattern::Pattern`。

接著讓 `.any()` 對此 trait 進行泛型化（`T: ItemPattern<Self::Item>`），以允許 `any()` 接受 `Self::Item` 並在迭代器中搜尋該特定值。

此方案無法達到與其他提案相同的效能。

## 未解決問題
[unresolved]: #unresolved-questions

無。
