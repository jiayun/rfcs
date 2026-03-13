> 本文為 [RFC 1123](https://rust-lang.github.io/rfcs/1123-str-split-at.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `str_split_at`
- Start Date: 2015-05-17
- RFC PR: [rust-lang/rfcs#1123](https://github.com/rust-lang/rfcs/pull/1123)
- Rust Issue: [rust-lang/rust#25839](https://github.com/rust-lang/rust/pull/25839)

## 概要

在 `str` 上引入方法 `split_at(&self, mid: usize) -> (&str, &str)`，
以便像對 `[T]` 那樣將切片一分為二。

## 動機

新增 `split_at` 是為了將 `[T]` 上的同名方法以符合 `str` 語意的形式提供出來。

習慣了 `[T]` 的使用者，甚至可能理所當然地期望 `str` 也有 `split_at`。

這是一個實作顯而易見的簡單方法，但在手動處理字串分割時能提供相當的便利性——我們已有豐富的工具支援此類操作（例如回傳第一個匹配位元組偏移量的 `find` 方法）。

使用 `split_at` 可以減少重複的邊界檢查，因為它適合累積使用，每次分割出一段。

此功能由 [rust-lang/rust#18063][freq] 提出需求。

[freq]: https://github.com/rust-lang/rust/issues/18063

## 詳細設計

在 `str` 上引入方法 `split_at(&self, mid: usize) -> (&str, &str)`，將切片一分為二。

`mid` 是從字串起始位置算起的位元組偏移量，且必須落在字元邊界上。`0` 與 `self.len()` 均為合法的分割點。

`split_at` 在可能的情況下將作為 `str` 的固有方法（inherent method），並可從 libcore 及其上層使用。

以下是一個可運作的實作，以 trait 形式呈現，僅供說明，並可作為自訂擴充進行測試：

```rust
trait SplitAt {
    fn split_at(&self, mid: usize) -> (&Self, &Self);
}

impl SplitAt for str {
    /// Divide one string slice into two at an index.
    ///
    /// The index `mid` is a byte offset from the start of the string
    /// that must be on a character boundary.
    ///
    /// Return slices `&self[..mid]` and `&self[mid..]`.
    ///
    /// # Panics
    ///
    /// Panics if `mid` is beyond the last character of the string,
    /// or if it is not on a character boundary.
    ///
    /// # Examples
    /// ```
    /// let s = "Löwe 老虎 Léopard";
    /// let first_space = s.find(' ').unwrap_or(s.len());
    /// let (a, b) = s.split_at(first_space);
    ///
    /// assert_eq!(a, "Löwe");
    /// assert_eq!(b, " 老虎 Léopard");
    /// ```
    fn split_at(&self, mid: usize) -> (&str, &str) {
        (&self[..mid], &self[mid..])
    }
}
```

`split_at` 使用位元組偏移量（又稱位元組索引），以與切片操作及 `find`、`char_indices` 等查詢方法和迭代器所使用的偏移量保持一致。位元組偏移量是我們用來支援字串切片高效操作的標準輕量位置標記。

目前 `split_at_mut` 的實作對 `str` 而言並不適用。

## 缺點

* `split_at` 在以下情況會 panic：1) 索引超出範圍；2) 索引不在字元邊界上。
* 可能與其他 `str` 方法（如 `.split()`）造成命名混淆。
* 根據我們持續演進的 API 演進與語意化版本控制指引，這屬於破壞性變更，但影響（非常）輕微。新增方法是我們預期能夠做到的事。（參見 [RFC PR #1105][pr1105]）。

[pr1105]: https://github.com/rust-lang/rfcs/pull/1105

## 替代方案

* 建議使用其他分割方法，例如 split 迭代器。
* 繼續直接撰寫 `(&foo[..mid], &foo[mid..])`。

## 未解決的問題

* *無*
