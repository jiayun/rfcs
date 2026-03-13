> 本文為 [RFC 1651](https://rust-lang.github.io/rfcs/1651-movecell.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: move_cell
- Start Date: 2016-06-15
- RFC PR: [rust-lang/rfcs#1651](https://github.com/rust-lang/rfcs/pull/1651)
- Rust Issue: [rust-lang/rust#39264](https://github.com/rust-lang/rust/issues/39264)

## 摘要
[summary]: #summary

擴展 `Cell` 以支援非 `Copy` 型別。

## 動機
[motivation]: #motivation

此功能允許對非 `Copy` 型別進行安全的內部可變性操作，而無需 `RefCell` 參考計數的額外開銷。

`Cell` 的核心概念是提供一個基礎建構區塊，以安全地支援內部可變性。這必須在維持 Rust 對可變參考的別名規則下完成。與 `RefCell` 透過參考計數在執行期強制執行不同，`Cell` 透過靜態地禁止對 cell 中所含資料的任何參考（無論可變或不可變）來達成此目的。

雖然目前的實作僅支援 `Copy` 型別，但維持 Rust 的別名不變式實際上並不需要這項限制。唯一受影響的 API 是 `get` 函式，其設計上本來就只能用於 `Copy` 型別。

## 詳細設計
[design]: #detailed-design

```rust
impl<T> Cell<T> {
    fn set(&self, val: T);
    fn replace(&self, val: T) -> T;
    fn into_inner(self) -> T;
}

impl<T: Copy> Cell<T> {
    fn get(&self) -> T;
}

impl<T: Default> Cell<T> {
    fn take(&self) -> T;
}
```

`get` 方法予以保留，但僅適用於 `T: Copy` 的情況。

`set` 方法適用於所有 `T`。其實作需要透過呼叫 `replace` 並丟棄回傳值來完成。直接在原處丟棄舊值是不健全的，因為 `Drop` 實作會持有 cell 內容的可變參考。

新增了 `into_inner` 和 `replace` 方法，即使 `T` 不是 `Copy`，也能讀取 cell 中的值。`get` 方法無法使用，因為 cell 必須始終包含一個有效的值。

最後，新增了 `take` 方法，其等同於 `self.replace(Default::default())`。

## 缺點
[drawbacks]: #drawbacks

這使得 `Cell` 型別變得更加複雜。

`Cell` 只能對 `Copy` 型別衍生 `Eq` 和 `Ord` 等 trait，因為無法以非破壞性的方式讀取非 `Copy` `Cell` 的內容。

## 替代方案
[alternatives]: #alternatives

替代方案是使用 crates.io 上的 `MoveCell` 型別，它提供相同的功能。

## 未解決的問題
[unresolved]: #unresolved-questions

無
