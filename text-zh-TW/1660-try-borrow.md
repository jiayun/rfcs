> 本文為 [RFC 1660](https://rust-lang.github.io/rfcs/1660-try-borrow.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `try_borrow`
- Start Date: 2016-06-27
- RFC PR: [rust-lang/rfcs#1660](https://github.com/rust-lang/rfcs/pull/1660)
- Rust Issue: [rust-lang/rust#35070](https://github.com/rust-lang/rust/issues/35070)

## 摘要
[summary]: #summary

在 `RefCell<T>` 上引入不會 panic 的借用方法。

## 動機
[motivation]: #motivation

每當某些東西是從使用者輸入建構出來的，例如節點為 `RefCell<T>` 值的圖，避免在錯誤輸入時發生 panic 就至關重要。在這種情況下，避免因循環輸入導致 panic 的唯一方法，就是提供一種能條件式借用儲存格內容的方式。

## 詳細設計
[design]: #detailed-design

```rust
/// Returned when `RefCell::try_borrow` fails.
pub struct BorrowError { _inner: () }

/// Returned when `RefCell::try_borrow_mut` fails.
pub struct BorrowMutError { _inner: () }

impl RefCell<T> {
    /// Tries to immutably borrows the value. This returns `Err(_)` if the cell
    /// was already borrowed mutably.
    pub fn try_borrow(&self) -> Result<Ref<T>, BorrowError> { ... }

    /// Tries to mutably borrows the value. This returns `Err(_)` if the cell
    /// was already borrowed.
    pub fn try_borrow_mut(&self) -> Result<RefMut<T>, BorrowMutError> { ... }
}
```

## 缺點
[drawbacks]: #drawbacks

這偏離了可失敗／不可失敗的慣例——該慣例主張避免為同一個操作同時提供會 panic 和不會 panic 的方法。

## 替代方案
[alternatives]: #alternatives

另一種方案是提供一個 `borrow_state` 方法，回傳儲存格借用旗標的狀態，即：

```rust
pub enum BorrowState {
    Reading,
    Writing,
    Unused,
}

impl<T> RefCell<T> {
    pub fn borrow_state(&self) -> BorrowState { ... }
}
```

請參閱此功能的 [Rust 追蹤 issue](https://github.com/rust-lang/rust/issues/27733)。

## 未解決的問題
[unresolved]: #unresolved-questions

目前沒有未解決的問題。
