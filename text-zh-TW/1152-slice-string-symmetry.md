> 本文為 [RFC 1152](https://rust-lang.github.io/rfcs/1152-slice-string-symmetry.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `slice_string_symmetry`
- Start Date: 2015-06-06
- RFC PR: [rust-lang/rfcs#1152](https://github.com/rust-lang/rfcs/pull/1152)
- Rust Issue: [rust-lang/rust#26697](https://github.com/rust-lang/rust/issues/26697)

## 摘要

將一些已存在於切片上的方法新增至字串。具體而言，應新增以下方法：

- `str::into_string`
- `String::into_boxed_str`

## 動機

概念上，字串與切片是相似的型別。由於兩者的相似性，許多方法已在這兩個型別之間共用。然而，並非所有方法都在這兩個型別之間共用，即使其中許多方法是可以共用的。這有些出乎意料且不一致。因此，本 RFC 提議透過為字串新增一些方法來彌補這一點，使這兩個型別的可用方法趨於一致。

具體而言，目前要建構一個 `Box<str>` 非常困難，而透過使用 `Vec::into_boxed_slice` 來建立一個 `Box<[T]>` 則相當簡單。本 RFC 提議一種透過轉換 `String` 來建立 `Box<str>` 的方式。

## 詳細設計

將以下方法新增至 `str`，預計作為固有方法：

- `into_string(self: Box<str>) -> String`：將 `self` 回傳為 `String`。這等同於 `[T]` 的 `into_vec`。

將以下方法新增至 `String` 作為固有方法：

- `into_boxed_str(self) -> Box<str>`：將 `self` 回傳為 `Box<str>`，如有需要會重新配置記憶體以裁切多餘的容量。這是提供安全建立 `Box<str>` 方式所必需的。這等同於 `Vec<T>` 的 `into_boxed_slice`。


## 缺點

目前沒有。

## 替代方案

- 本 RFC 的原始版本包含了一些額外的方法：
  - `str::chunks(&self, n: usize) -> Chunks`：回傳一個迭代器，每次產出字串中 `n` 個*字元*（非位元組）為一組。迭代器元素型別：`&str`。

  - `str::windows(&self, n: usize) -> Windows`：回傳一個遍歷所有長度為 `n` 個字元的連續視窗的迭代器。迭代器元素型別：`&str`。

    此方法與 `str::chunks` 在沒有適當處理字素簇的情況下並不實用，因此已從 RFC 中移除。

  - `<[T]>::subslice_offset(&self, inner: &[T]) -> usize`：回傳內部切片相對於外部切片的偏移量（以元素為單位）。若 `inner` 不包含在 `self` 內則會 panic。

    `str::subslice_offset` 尚未穩定且其實用性存疑，因此此方法已從 RFC 中移除。


## 未解決的問題

無。
