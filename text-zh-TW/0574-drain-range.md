> 本文為 [RFC 0574](https://rust-lang.github.io/rfcs/0574-drain-range.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-12
- RFC PR #: https://github.com/rust-lang/rfcs/pull/574
- Rust Issue #: https://github.com/rust-lang/rust/issues/23055

## 摘要

以接受範圍參數的方法取代 `Vec::drain`，並新增具有類似功能的 `String::drain`。

## 動機

允許範圍參數在功能上嚴格強於目前的版本。例如，以下是透過假想的 `drain_range` 方法實作某些 `Vec` 方法的示範：

```rust
fn truncate(x: &mut Vec<u8>, len: usize) {
    if len <= x.len() {
        x.drain_range(len..);
    }
}

fn remove(x: &mut Vec<u8>, index: usize) -> u8 {
    x.drain_range(index).next().unwrap()
}

fn pop(x: &mut Vec<u8>) -> Option<u8> {
    match x.len() {
        0 => None,
        n => x.drain_range(n-1).next()
    }
}

fn drain(x: &mut Vec<u8>) -> DrainRange<u8> {
    x.drain_range(0..)
}

fn clear(x: &mut Vec<u8>) {
    x.drain_range(0..);
}
```

在啟用最佳化的情況下，這些方法所產生的程式碼執行速度將與目前版本相同。（它們不應以這種方式實作。）

特別是，此方法允許使用者以 `O(Vec::len)` 的時間複雜度從向量中移除一個切片，而非 `O(Slice::len * Vec::len)`。

## 詳細設計

移除 `Vec::drain` 並新增以下方法：

```rust
/// Creates a draining iterator that clears the specified range in the Vec and
/// iterates over the removed items from start to end.
///
/// # Panics
///
/// Panics if the range is decreasing or if the upper bound is larger than the
/// length of the vector.
pub fn drain<T: Trait>(&mut self, range: T) -> /* ... */;
```

其中 `Trait` 是某個 trait，至少為 `Range<usize>`、`RangeTo<usize>`、`RangeFrom<usize>`、`FullRange` 和 `usize` 實作。

回傳值的確切型別將在實作期間決定，且可能依賴於 `T`，也可能不依賴。

新增 `String::drain`：

```rust
/// Creates a draining iterator that clears the specified range in the String
/// and iterates over the characters contained in the range.
///
/// # Panics
///
/// Panics if the range is decreasing, if the upper bound is larger than the
/// length of the String, or if the start and the end of the range don't lie on
/// character boundaries.
pub fn drain<T: Trait>(&mut self, range: T) -> /* ... */;
```

其中 `Trait` 及回傳值與上述相同，但不必是同一個。

## 缺點

- 函式簽名與其他集合型別不同。
- 從簽名上無法清楚看出可以使用 `..` 來取得原本的行為。
- Trait 的文件將連結到 `std::ops` 模組，但其中的型別與 `N..M` 語法之間的關係並不立即明顯。
- 這些問題中的部分可以透過完善的函式文件來緩解。
