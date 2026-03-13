> 本文為 [RFC 1552](https://rust-lang.github.io/rfcs/1552-contains-method-for-various-collections.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `contains_method_for_various_collections`
- Start Date: 2016-03-16
- RFC PR: [rust-lang/rfcs#1552](https://github.com/rust-lang/rfcs/pull/1552)
- Rust Issue: [rust-lang/rust#32630](https://github.com/rust-lang/rust/issues/32630)

## 摘要
[summary]: #summary

為 `VecDeque` 和 `LinkedList` 新增 `contains` 方法，用以檢查集合中是否包含指定元素。

## 動機
[motivation]: #motivation

切片型別 `[T]` 已有 `contains` 方法，`Vec` 也透過 `Deref` 繼承了此方法，但目前沒有簡便的方式來檢查 `VecDeque` 或 `LinkedList` 是否包含特定元素。目前最簡短的做法如下：

```rust
vec_deque.iter().any(|e| e == item)
```

雖然這樣寫並不算冗長，但新增 `contains` 方法有以下優點：

- `contains` 這個名稱能清楚表達程式設計師的意圖……
- ……因此更符合慣用語法
- 寫法已是最簡短
- 習慣在 `Vec` 上呼叫 `contains` 的程式設計師，會對 `VecDeque` 或 `LinkedList` 沒有此方法感到困惑

## 詳細設計
[design]: #detailed-design

在 `std::collections::VecDeque` 中新增以下方法：

```rust
impl<T> VecDeque<T> {
    /// Returns `true` if the `VecDeque` contains an element equal to the
    /// given value.
    pub fn contains(&self, x: &T) -> bool
        where T: PartialEq<T>
    {
        // implementation with a result equivalent to the result
        // of `self.iter().any(|e| e == x)`
    }
}
```

在 `std::collections::LinkedList` 中新增以下方法：

```rust
impl<T> LinkedList<T> {
    /// Returns `true` if the `LinkedList` contains an element equal to the
    /// given value.
    pub fn contains(&self, x: &T) -> bool
        where T: PartialEq<T>
    {
        // implementation with a result equivalent to the result
        // of `self.iter().any(|e| e == x)`
    }
}
```

新增的方法初期應標記為不穩定（unstable），待日後再行穩定化。

## 缺點
[drawbacks]: #drawbacks

增加更多方法顯然會提升標準函式庫的複雜度，但此 RFC 所帶來的增幅相當微小。

雖然 `VecDeque::contains` 的效能應與 `[T]::contains` 相當（或接近），但由於鏈結串列對快取不友善的特性，`LinkedList::contains` 的速度可能會慢上許多。提供一個簡短且便利的方法，可能導致使用者在不了解上述問題的情況下過度使用。

## 替代方案
[alternatives]: #alternatives

有幾個替代方案：

- 僅新增 `VecDeque::contains`，不新增 `LinkedList::contains`
- 不做任何變更，因為從技術上來說，相同的功能已可透過迭代器實現
- 同時新增 `BinaryHeap::contains`，因為在某些使用情境下也可能很方便

## 待解問題
[unresolved]: #unresolved-questions

目前沒有。
