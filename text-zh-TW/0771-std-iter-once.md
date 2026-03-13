> 本文為 [RFC 0771](https://rust-lang.github.io/rfcs/0771-std-iter-once.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2015-01-30
- RFC PR：[rust-lang/rfcs#771](https://github.com/rust-lang/rfcs/pull/771)
- Rust Issue：[rust-lang/rust#24443](https://github.com/rust-lang/rust/issues/24443)

## 摘要

在 `std::iter` 中加入 `once` 函式，用來建構一個只產出給定值一次的疊代器；以及一個 `empty` 函式，用來建構一個不產出任何值的疊代器。

## 動機

這是使用疊代器時常見的需求。目前有很多做法可以達成，但大多不夠人體工學、無法適用於所有型別（例如需要 Copy/Clone），或兩者兼具。`once` 和 `empty` 易於實作、易於使用，也易於理解。

## 詳細設計

`once` 會回傳一個新的結構體 `std::iter::Once<T>`，實作 `Iterator<T>`。在內部，`Once<T>` 只是 `std::option::IntoIter<T>` 的 newtype 包裝。因此 `once` 的實際內容非常簡單：

```rust
pub struct Once<T>(std::option::IntoIter<T>);

pub fn once<T>(x: T) -> Once<T> {
	Once(
		Some(x).into_iter()
	)
}
```

`empty` 也類似：

```rust
pub struct Empty<T>(std::option::IntoIter<T>);

pub fn empty<T>(x: T) -> Empty<T> {
	Empty(
		None.into_iter()
	)
}
```

這些包裝結構體的存在是為了允許未來進行向後相容的變更，並隱藏實作細節。

## 缺點

雖然程式碼量極少，但仍然會帶來測試、維護等成本。

目前已經可以透過 `Some(x).into_iter()`、`std::iter::repeat(x).take(1)`（適用於 `x: Clone`）、`vec![x].into_iter()`，以及各種使用 `iterate` 的組合方式來達成……

`Once` 結構體在技術上並非必要。

## 替代方案

已經有許多替代方案——`Option::into_iter()`、`iterate`……

可以不使用 `Once` 結構體，改用 `std::option::IntoIter`。

## 未解決的問題

`once` 這個名稱自然有不少討論空間。`one_time`？`repeat_once`？

回傳 `&T`/`&mut T` 的 `once` 版本是否值得提供？
