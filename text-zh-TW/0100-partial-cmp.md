> 本文為 [RFC 0100](https://rust-lang.github.io/rfcs/0100-partial-cmp.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-06-01
- RFC PR: [rust-lang/rfcs#100](https://github.com/rust-lang/rfcs/pull/100)
- Rust Issue: [rust-lang/rust#14987](https://github.com/rust-lang/rust/issues/14987)

## 摘要

為 `PartialOrd` 新增一個 `partial_cmp` 方法，類似於 `Ord` 中的 `cmp`。

## 動機

`Ord::cmp` 方法在處理有序值時非常有用。當需要確定兩個值之間的確切排序關係時，`cmp` 比分別計算 `a > b` 和 `a < b` 更有效率，也讓程式碼更加清晰。

我認為在偏序（partial ordering）的情況下，`cmp` 的等價方法甚至更為重要。我發現非常容易不小心做出只在全序（total order）情況下成立的假設（例如 `!(a < b) => a >= b`）。明確地對比較結果進行模式配對，有助於防止這類假設悄悄滲入。

此外，目前預設實作的設定方式有些奇怪，因為*偏*相等特徵中的實作假定了*全*相等。這導致目前對沒有全序的型別不正確地實作 `PartialOrd` 變得更容易。如果 `PartialOrd` 以類似[此](https://gist.github.com/alexcrichton/10945968)提案的方式從 `Ord` 中分離出來，`PartialOrd` 的預設實作將需要移除，而對特徵的實作則需要四個重複的必要方法實作。

## 詳細設計

為 `PartialOrd` 新增一個方法，並修改其他方法的預設實作：

```rust
pub trait PartialOrd {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering>;

    fn lt(&self, other: &Self) -> bool {
        match self.partial_cmp(other) {
            Some(Less) => true,
            _ => false,
        }
    }

    fn le(&self, other: &Self) -> bool {
        match self.partial_cmp(other) {
            Some(Less) | Some(Equal) => true,
            _ => false,
        }
    }

    fn gt(&self, other: &Self) -> bool {
        match self.partial_cmp(other) {
            Some(Greater) => true,
            _ => false,
        }
    }

    fn ge(&self, other: &Self) -> bool {
        match self.partial_cmp(other) {
            Some(Greater) | Some(Equal) => true,
            _ => false,
        }
    }
}
```

由於幾乎所有有序型別都具有全序，`partial_cmp` 的實作在大多數情況下是很直觀的：

```rust
impl PartialOrd for Foo {
    fn partial_cmp(&self, other: &Self) -> Option<Ordering> {
        Some(self.cmp(other))
    }
}
```

如果 RFC #48 或類似的提案被接受並實作，這可以自動完成。

## 缺點

這確實為 `PartialOrd` 增加了一些複雜性。此外，較常用的方法（如 `lt` 等）若其實作呼叫了 `partial_ord`，可能會比通常情況下更耗費效能。

## 替代方案

我們可以反轉預設實作，以 `lt` 和 `gt` 為基礎提供 `partial_cmp` 的預設實作。這在目前的 Rust 中可能會稍微簡化一些事情，但它使得預設實作的效率低於應有的水準。如上所述，一旦目前規劃的 `cmp` 改革完成後，實作 `PartialOrd` 也需要更多工作。

`partial_cmp` 可以直接命名為 `cmp`，但似乎需要先實作 UFCS 才能使其可行。

## 未解決的問題

我們可能也想為 `PartialEq` 新增類似的功能。不過我不確定該怎麼命名（也許是 `partial_eq`？）：

```rust
// I don't feel great about these variant names, but `Equal` is already taken
// by `Ordering` which is in the same module.
pub enum Equality {
    AreEqual,
    AreUnequal,
}

pub trait PartialEq {
    fn partial_eq(&self, other: &Self) -> Option<Equality>;

    fn eq(&self, other: &Self) -> bool {
        match self.partial_eq(other) {
            Some(AreEqual) => true,
            _ => false,
        }
    }

    fn neq(&self, other: &Self) -> bool {
        match self.partial_eq(other) {
            Some(AreUnequal) => true,
            _ => false,
        }
    }
}
```
