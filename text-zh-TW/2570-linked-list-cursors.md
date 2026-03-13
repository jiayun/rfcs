> 本文為 [RFC 2570](https://rust-lang.github.io/rfcs/2570-linked-list-cursors.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `linked_list_cursors`
- Start Date: 2018-10-14
- RFC PR: [rust-lang/rfcs#2570](https://github.com/rust-lang/rfcs/pull/2570)
- Rust Issue: [rust-lang/rust#58533](https://github.com/rust-lang/rust/issues/58533)

## 摘要
[summary]: #summary

鏈結串列的許多優勢在於，一旦到達目標元素，大多數操作（插入、刪除、分割、拼接等）都可以在常數時間內完成。為了充分利用這一點，可以建立一個 `Cursor` 介面來高效率地編輯鏈結串列。此外，諸如 `IterMut` 變更等不穩定的擴充功能將被移除。

## 動機
[motivation]: #motivation

引自《Programming Rust》：
> 截至 Rust 1.12，Rust 的 `LinkedList` 型別沒有提供從串列中移除一段元素或在串列特定位置插入元素的方法。這個 API 看起來並不完整。

這兩個問題都已修正，但採用了不同且不相容的方式。移除一段元素可透過不穩定的 `drain_filter` API 實現，而在串列特定位置插入元素則可透過 `linked_list_extras` 對 `IterMut` 的擴充功能來實現。

這促使我們需要一個標準介面來插入和刪除鏈結串列中的元素。實作這一功能的高效方式是使用「游標（cursor）」。游標代表集合中一個可以前後移動的位置，有點類似 `DoubleEndedIterator`。然而，可變游標還能在其所在位置編輯集合。

可變游標能以常數時間插入和刪除元素，以及在其所在位置插入和分割串列。這將有助於簡化 `IterMut` API，並實現一個完整的 `LinkedList`。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

游標介面提供了兩種新型別：`Cursor` 和 `CursorMut`。建立方式與迭代器相同。

使用 `Cursor` 可以在串列中前後移動並取得當前元素。使用 `CursorMut` 可以前後移動並取得元素的可變參考，同時還能在當前元素前後插入和刪除元素（以及執行多種串列操作，如分割和拼接）。

讓我們來看看這些在哪些場景下最為實用。

### 範例

這個介面在插入和刪除操作同時使用時最為有幫助。

例如，假設你有一個鏈結串列，想要移除所有滿足特定斷言的元素，並以另一個元素取代它們。使用舊介面，你必須分開執行插入和刪除，或多次分割串列。使用游標介面，你可以這樣做：

``` rust
fn remove_replace<T, P, F>(list: &mut LinkedList<T>, p: P, f: F)
    where P: Fn(&T) -> bool, F: Fn(T) -> T
{
    let mut cursor = list.cursor_front_mut();
    // move to the first element, if it exists
    loop {
        let should_replace = match cursor.peek_next() {
            Some(element) => p(element),
            None => break,
        };
        if should_replace {
            let old_element = cursor.remove_current().unwrap();
            cursor.insert_after(f(old_element));
        }
        cursor.move_next();
    }
}
```

這也可以使用迭代器來完成。你可以將串列轉換為迭代器，對其執行操作再收集起來。這種方式更簡單，但仍然需要許多不必要的記憶體配置。

另一個範例，考慮之前使用 `IterMut` 擴充功能的程式碼：
``` rust
fn main() {
    let mut list: LinkedList<_> = (0..10).collect();
    let mut iter = list.iter_mut();
    while let Some(x) = iter.next() {
        if x >= 5 {
            break;
        }
    }
    iter.insert_next(12);
}
```
幾乎可以逐字改寫成 `CursorMut`：
``` rust
fn main() {
    let mut list: LinkedList<_> = (0..10).collect();
    let mut cursor = list.cursor_front_mut() {
    while let Some(x) = cursor.peek_next() {
        if x >= 5 {
            break;
        }
        cursor.move_next();
    }
    cursor.insert_after(12);
}
```
總體而言，游標介面並非完成任務最簡便的方式。然而，它提供了一個基礎 API，可以在此之上構建更複雜的功能。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

取得游標的方式與取得迭代器完全相同。回傳的游標會指向「空」元素，也就是說，如果你取得一個元素並呼叫 `current`，你會收到 `None`。
``` rust
/// Provides a cursor to the first element of the list.
pub fn cursor_front(&self) -> Cursor<T>;

/// Provides a mutable cursor to the first element of the list.
pub fn cursor_front_mut(&mut self) -> CursorMut<T>;

/// Provides a cursor to the last element of the list.
pub fn cursor_back(&self) -> Cursor<T>;

/// Provides a mutable cursor to the last element of the list.
pub fn cursor_back_mut(&mut self) -> CursorMut<T>;
```

這些將提供以下介面：

``` rust
impl<'list, T> Cursor<'list, T> {
    /// Returns the cursor position index within the `LinkedList`.
    pub fn index(&self) -> Option<usize>;

    /// Move to the subsequent element of the list if it exists or the empty
    /// element
    pub fn move_next(&mut self);
    /// Move to the previous element of the list
    pub fn move_prev(&mut self);

    /// Get the current element
    pub fn current(&self) -> Option<&'list T>;
    /// Get the following element
    pub fn peek_next(&self) -> Option<&'list T>;
    /// Get the previous element
    pub fn peek_prev(&self) -> Option<&'list T>;
}

impl<'list T> CursorMut<'list, T> {
    /// Returns the cursor position index within the `LinkedList`.
    pub fn index(&self) -> Option<usize>;

    /// Move to the subsequent element of the list if it exists or the empty
    /// element
    pub fn move_next(&mut self);
    /// Move to the previous element of the list
    pub fn move_prev(&mut self);

    /// Get the current element
    pub fn current(&mut self) -> Option<&mut T>;
    /// Get the next element
    pub fn peek_next(&mut self) -> Option<&mut T>;
    /// Get the previous element
    pub fn peek_prev(&mut self) -> Option<&mut T>;

    /// Get an immutable cursor at the current element
    pub fn as_cursor<'cm>(&'cm self) -> Cursor<'cm, T>;

    // Now the list editing operations

    /// Insert `item` after the cursor
    pub fn insert_after(&mut self, item: T);
    /// Insert `item` before the cursor
    pub fn insert_before(&mut self, item: T);

    /// Remove the current item. The new current item is the item following the
    /// removed one.
    pub fn remove_current(&mut self) -> Option<T>;

    /// Insert `list` between the current element and the next
    pub fn splice_after(&mut self, list: LinkedList<T>);
    /// Insert `list` between the previous element and current
    pub fn splice_before(&mut self, list: LinkedList<T>);

    /// Split the list in two after the current element
    /// The returned list consists of all elements following the current one.
    pub fn split_after(&mut self) -> LinkedList<T>;
    /// Split the list in two before the current element
    pub fn split_before(&mut self) -> LinkedList<T>;
}
```
我們應當仔細考量這個介面中的生命週期。`Cursor` 和 `CursorMut` 都在其 `LinkedList` 的資料上操作，這就是為什麼它們都持有 `'list` 標註的原因。

其建構子的生命週期省略是正確的，因為
```rust
pub fn cursor_front(&self) -> Cursor<T>
```
會展開為
```rust
pub fn cursor_front<'list>(&'list self) -> Cursor<'list, T>
```
這正是我們所期望的。（`CursorMut` 同理）。

由於 `Cursor` 無法修改其串列，`current`、`peek_next` 和 `peek_prev` 的存活時間都與 `'list` 一樣長。然而，在 `CursorMut` 中，我們必須注意讓這些方法進行借用，否則可能會產生對同一元素的多個可變參考。

唯一另一個生命週期標註是在 `as_cursor` 中。在這種情況下，回傳的 `Cursor` 必須借用其產生它的 `CursorMut`，否則就有可能同時取得對同一元素的可變和不可變參考。

這個介面引發的一個問題是：當游標在串列的最後一個元素上呼叫 `move_next`，或游標為空時（或在開頭呼叫 `move_prev`）會發生什麼。一個簡單的解決方式是讓游標環繞回串列的空元素。你可以讓 `move` 回傳一個 `bool` 來使介面更複雜，但這是不必要的，因為 `current` 就足以判斷迭代器是否到達串列末端。

這個新介面帶來的一個重大影響是，它完全涵蓋了現有 `Iter` 和 `IterMut` API 的所有功能。因此，在 `linked_list_extras` 功能中新增至 `IterMut` 的以下兩個方法應被移除或棄用：
- `IterMut::insert_next`
- `IterMut::peek_next`

其餘的迭代器方法是穩定的，應該保持不動（但請參閱下方的注解）。

## 缺點
[drawbacks]: #drawbacks

游標介面相當笨拙，雖然它允許高效率的程式碼，但在許多使用場景之外可能並不實用。

游標介面最大的問題之一是它暴露了與迭代器完全相同（甚至更多）的介面，這導致了不必要的程式碼重複。然而，迭代器的目的似乎是簡單、抽象且易於使用，而非高效率的修改，因此游標和迭代器應在不同場合使用。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

有幾種替代方案：

1. 將游標實作為擴充 `Iterator` 的特徵（參見下方的游標 pseudo-rfc）

由於游標只是迭代器的擴充，將它們建立為特徵在某種程度上是合理的。然而，我看到幾個原因說明這並非最佳選擇。

首先，游標的運作方式與現有的 `Iterator` 擴充（如 `DoubleEndedIterator`）不同。在 `DoubleEndedIterator` 中，如果先呼叫 `next_back` 再呼叫 `next`，不應回傳相同的值，因此與游標不同，`DoubleEndedIterator` 並不會在集合中來回移動。

此外，雖然 `Iterator` 是許多集合的通用介面，但 `Cursor` 非常專屬於鏈結串列。在其他集合（如 `Vec`）中，游標並不合理。因此，當一個特徵只會在一個地方使用時，建立它的意義不大。

2. 使用 `IterMut` 鏈結串列擴充功能

插入功能已透過 `linked_list_extras` 功能新增至 `IterMut`。許多這類功能同樣可以加入其中。但這樣會讓 `IterMut` 充斥著許多與迭代無關的方法（如刪除、分割等）。將這些功能明確放在自己的型別中是合理的，而這個型別就是 `CursorMut`。

3. 完全不建立游標

游標能做的一切都已經可以做到，只是有時效率較低。高效率的程式碼可以透過頻繁分割鏈結串列來編寫，雖然這是一種複雜的做法，但使用場景的稀少性或許可以作為維持現狀的理由。

## 現有技術
[prior-art]: #prior-art

- [cursors pseudo-rfc](https://internals.rust-lang.org/t/pseudo-rfc-cursors-reversible-iterators/386/18)

這篇 Rust 內部討論文章描述了建立游標的早期嘗試。由於撰寫時語言處於不同的狀態（1.0 之前），細節已有所變化。但這篇文章描述了幾種不同的游標建立方法及其發展方向。

- Java 風格的迭代器

Java（及其他語言）嘗試透過在迭代器中新增 `remove` 函式來解決這個問題。然而，我認為這種方法不是 Rust 的最佳選擇（即使是對於 `LinkedList` 中特定的 `IterMut`），因為它偏離了迭代器的預期行為。

- [linked list extras issue](https://github.com/rust-lang/rust/issues/27794)

issue tracker 上關於如何透過修改 `IterMut` 來管理這個問題的討論。共識似乎是現有方案並不完整，並建議建立新的 `Cursor` 和 `CursorMut` 型別。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 這個介面將如何與迭代器互動？

我們是否會同時保留 `Iter` 和 `Cursor` 型別？是否用其中一個實作另一個？我認為它們應該是不同的東西，但也有理由將它們整合在一起。

- 僅限於鏈結串列？

我們是否應該為更多集合實作這個功能？對於樹和陣列等其他集合來說，這可能有意義，但設計需要重新修改。
