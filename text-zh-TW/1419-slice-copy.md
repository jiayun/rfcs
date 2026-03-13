> 本文為 [RFC 1419](https://rust-lang.github.io/rfcs/1419-slice-copy.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: slice\_copy\_from
- Start Date: 2015-12-20
- RFC PR: [rust-lang/rfcs#1419](https://github.com/rust-lang/rfcs/pull/1419)
- Rust Issue: [rust-lang/rust#31755](https://github.com/rust-lang/rust/issues/31755)

## 摘要
[summary]: #summary

從一個 slice 安全地 `memcpy` 到另一個相同型別與長度的 slice。

## 動機
[motivation]: #motivation

目前，從一個非 `u8` 的 slice 快速複製到另一個 slice 的唯一方法是使用迴圈，或是像 `std::ptr::copy_nonoverlapping` 這樣的 unsafe 方法。本提案讓我們能夠為 `Copy` 型別保證使用 `memcpy`，而且是安全的。

## 詳細設計
[design]: #detailed-design

在 Primitive Type `slice` 上新增一個方法。

```rust
impl<T> [T] where T: Copy {
    pub fn copy_from_slice(&mut self, src: &[T]);
}
```

`copy_from_slice` 會斷言 `src.len() == self.len()`，然後從 `src` 將成員 `memcpy` 到 `self` 中。呼叫 `copy_from_slice` 在語意上等同於一次 `memcpy`。在呼叫 `copy_from_slice` 之後，`self` 應該具有與 `src` 完全相同的成員。

## 缺點
[drawbacks]: #drawbacks

在 `slice` 上新增一個方法。

## 替代方案
[alternatives]: #alternatives

`copy_from_slice` 可以改名為 `copy_to`，並將參數順序對調。這將遵循 `ptr::copy_nonoverlapping` 的順序，而非 `dst = src` 或 `.clone_from_slice()` 的順序。

`copy_from_slice` 可以只在 `dst.len() < src.len()` 時才 panic。這與先前的做法相同，但我們也會失去未初始化 slice 將被完全初始化的保證。

`copy_from_slice` 可以是一個自由函式，就像本文件初稿中那樣。然而，將其作為方法獲得了壓倒性的支持。

`copy_from_slice` 可以不被合併，而是將 `clone_from_slice` 在 `T: Copy` 的情況下特化為 `memcpy`。不過，我認為擁有一個專門的函式來做這件事是好的，它明確斷言 `T: Copy`。

## 未解決的問題
[unresolved]: #unresolved-questions

據我所知，沒有。
