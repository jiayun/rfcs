> 本文為 [RFC 1257](https://rust-lang.github.io/rfcs/1257-drain-range-2.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: drain-range
- Start Date: 2015-08-14
- RFC PR: [rust-lang/rfcs#1257](https://github.com/rust-lang/rfcs/pull/1257)
- Rust Issue: [rust-lang/rust#27711](https://github.com/rust-lang/rust/issues/27711)

## 摘要

在各集合類型上，視情況分別實作 `.drain(range)` 與 `.drain()`。

## 動機

`drain` 方法及其排空迭代器（draining iterator）的用途，是從集合中批次移除元素，透過迭代器以值的方式取得這些元素，同時集合本身保留其已分配的記憶體（如適用）。

帶有範圍參數的 `drain` 變體是 `drain` 的一般化形式，可針對集合中的某個子範圍進行操作，例如從向量中移除某個索引範圍內的元素。

因此，`drain` 既可用於消耗集合中的全部或部分元素，而不消耗集合本身。帶範圍的 `drain` 允許批次移除元素，其效率高於其他任何安全 API。

## 詳細設計

- 為所有序列型集合實作 `.drain(a..b)`，其中 `a` 與 `b` 為索引值。
- 為其他集合實作 `.drain()`，其效果等同於 `.drain(..)` （排空整個集合）。
- 帶範圍的 drain 接受所有範圍類型，目前包括 `..`、`a..`、`..b`、`a..b`，且當閉合範圍（"closed ranges"）實作後，drain 也將支援包含結尾的範圍。
- Drain 會移除範圍內的所有元素。
- Drain 回傳一個迭代器，以值的方式產生被移除的項目。
- 無論你是否迭代排空迭代器，drain 都會移除整個範圍內的元素。
- 在可能的情況下，drain 會保留集合的容量（capacity）。

### 各集合類型

`Vec` 與 `String` 已具備帶範圍的 drain，因此已完整實作。

`HashMap` 與 `HashSet` 已具備 `.drain()`，因此已完整實作；這些集合的元素沒有有意義的順序。

`BinaryHeap` 已具備 `.drain()`，且如同其他迭代器一樣，不保證特定的排列順序。因此此集合已完整實作。

下列集合需要更新實作：

`VecDeque` 應與 `Vec` 相同，針對索引範圍實作 `.drain(range)`。

`LinkedList` 應針對索引範圍實作 `.drain(range)`。如同其他序列類型，這是一個 `O(n)` 的操作，且 `LinkedList` 已有其他帶索引的方法（`.split_off()`）。

### `BTreeMap` 與 `BTreeSet`

`BTreeMap` 已有帶範圍的迭代器 `.range(a, b)`，而 `BTreeMap` 與 `BTreeSet` 的 `drain` 應與 `range` 方法的參數完全一致。此部分將另行處理。

### 穩定化

下列項目可按現狀穩定化：

- `HashMap::drain`
- `HashSet::drain`
- `BinaryHeap::drain`

下列項目可穩定化，但其參數所使用的特徵（trait）尚未穩定：

- `Vec::drain`
- `String::drain`

下列項目在修改後將走向穩定化：

- `VecDeque::drain`

## 缺點

- 各集合類型在是否使用範圍參數呼叫 drain 上存在不一致（`Vec` 使用範圍，`HashMap` 不使用）。
- 目前沒有對應 drain 方法的特徵（trait）。

## 替代方案

- 為 drain 方法定義一個特徵，讓所有集合類型實作它。這將強制所有集合使用單一參數（一個範圍）來呼叫 drain 方法。

- 為 `Vec` 提供 `.splice(range, iterator)` 而非 `.drain(range)`：

  ```rust
  fn splice<R, I>(&mut self, range: R, iter: I) -> Splice<T>
      where R: RangeArgument, I: IntoIterator<T>
  ```

  若 `.splice()` 方法既能回傳被替換元素的迭代器，又能消耗一個迭代器（長度任意）來替換已移除的範圍，則它涵蓋了 drain 的功能。

- RFC #574 提議接受單一索引（對映射而言是單一鍵）或範圍作為帶範圍 drain 的參數，因此另一個替代方案是採用此做法。然而，單一索引的情況顯得格格不入，且撰寫一個只涵蓋單一索引的範圍也很容易。

- 使用 `.remove_range(a..b)` 而非 `.drain(a..b)` 作為方法名稱。由於此方法同時具有兩個功能——移除一個範圍並將該範圍作為迭代器產生——任何一個功能都可以作為命名依據。這個替代名稱在我詢問的 Rust 開發者中並不受歡迎（不過他們已習慣 `drain` 在 Rust 語境中的含義）。

- 提供不帶參數的 `.drain()`，並將帶範圍的 drain 拆分為獨立的方法名稱，在適用處作為 `drain` 的補充實作。

- 不在 `drain` 中支援閉合範圍。

- `BinaryHeap::drain` 可以按排序順序排空堆積。主要提案為任意順序，以與現有的 `BinaryHeap` 迭代器保持一致。

## 未解決的問題

- `BTreeMap` API 的具體形式在此未予解決。
- 閉合範圍是否會用於 `drain` API？
