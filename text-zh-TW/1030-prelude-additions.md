> 本文為 [RFC 1030](https://rust-lang.github.io/rfcs/1030-prelude-additions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: NA
- Start Date: 2015-04-03
- RFC PR: [rust-lang/rfcs#1030](https://github.com/rust-lang/rfcs/pull/1030)
- Rust Issue: [rust-lang/rust#24538](https://github.com/rust-lang/rust/issues/24538)

## 摘要

將 `Default`、`IntoIterator` 和 `ToOwned` trait 加入 prelude。

## 動機

每個 trait 各有其獨立的動機：

* 對於 `Default`，由於現在可以撰寫 `MyType::default()`（歸功於 UFCS），人體工學已大幅改善。得益於此改進，現在更有理由推廣此 trait 的廣泛使用。

* 對於 `IntoIterator`，將其提升至 prelude 後，便可廢棄固有的 `into_iter` 方法以及直接匯出的迭代器型別，轉而使用該 trait（目前是多餘的）。

* 對於 `ToOwned`，將其提升至 prelude 後，將提供一種統一且慣用的方式來取得資料的擁有副本（包括從 `str` 轉為 `String`，這是 `Clone` 無法做到的）。

## 詳細設計

* 將 `Default`、`IntoIterator` 和 `ToOwned` trait 加入 prelude。

* 廢棄固有的 `into_iter` 方法。

* 最終廢棄模組層級的 `IntoIter` 型別（例如 `vec` 中的）；這可能需要等到可以撰寫 `Vec<T>::IntoIter` 而非 `<Vec<T> as IntoIterator>::IntoIter` 時才進行。

## 缺點

主要的缺點是 prelude 項目會佔用一定的命名空間（特別是方法命名空間）。然而，這些都是 `std` 中重要的核心 trait，意味著這些方法名稱在實際上已經很不可能被其他地方使用。

嚴格來說，新增 prelude 項目是一項破壞性變更，但如上所述，這極不可能造成實際的破壞。無論如何，這可以在 1.0 之前登陸。

## 替代方案

無。

## 未解決的問題

`IntoIter` 型別廢棄的確切時程。

是否有其他 trait 或型別應在 1.0 之前提升？
