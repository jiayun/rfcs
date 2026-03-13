> 本文為 [RFC 1653](https://rust-lang.github.io/rfcs/1653-assert_ne.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：Assert Not Equals 巨集（`assert_ne`）
- 開始日期：(2016-06-17)
- RFC PR：[rust-lang/rfcs#1653](https://github.com/rust-lang/rfcs/pull/1653)
- Rust Issue：[rust-lang/rust#35073](https://github.com/rust-lang/rust/issues/35073)

## 摘要
[summary]: #summary

`assert_ne` 是一個接受 2 個引數的巨集，當兩者相等時會觸發 panic。它的運作方式和實作與 `assert_eq` 完全相同，作為其互補功能。本提案也包含 `debug_assert_ne`，對應 `debug_assert_eq`。

## 動機
[motivation]: #motivation

此功能除了其他原因之外，使測試更具可讀性和一致性，因為它是 `assert_eq` 的互補。它提供與 `assert_eq` 相同風格的 panic 訊息，省去了自行撰寫的需要。

## 詳細設計
[design]: #detailed-design

此功能的設計和實作與 `assert_eq` 完全相同。

以下是定義：

```rust
macro_rules! assert_ne {
    ($left:expr , $right:expr) => ({
        match (&$left, &$right) {
            (left_val, right_val) => {
                if *left_val == *right_val {
                    panic!("assertion failed: `(left != right)` \
                           (left: `{:?}`, right: `{:?}`)", left_val, right_val)
                }
            }
        }
    })
}
```

搭配 `debug_assert_ne`（類似於 `debug_assert_eq`）：

```rust
macro_rules! debug_assert_ne {
    ($($arg:tt)*) => (if cfg!(debug_assertions) { assert_ne!($($arg)*); })
}
```

## 缺點
[drawbacks]: #drawbacks

任何對標準函式庫的新增都需要永久維護，因此值得衡量其維護成本與附加價值。鑑於它與 `assert_eq` 非常相似，我認為此缺點的影響很低。

## 替代方案
[alternatives]: #alternatives

另一種做法是使用者自行實作此功能，或使用我發布的 `assert_ne` crate。

## 未解決的問題
[unresolved]: #unresolved-questions

目前沒有。
