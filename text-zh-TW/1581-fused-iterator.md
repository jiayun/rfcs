> 本文為 [RFC 1581](https://rust-lang.github.io/rfcs/1581-fused-iterator.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: fused
- Start Date: 2016-04-15
- RFC PR: [rust-lang/rfcs#1581](https://github.com/rust-lang/rfcs/pull/1581)
- Rust Issue: [rust-lang/rust#35602](https://github.com/rust-lang/rust/issues/35602)

## 摘要
[summary]: #summary

在 `std::iter` 中新增一個標記特徵（marker trait）`FusedIterator`，並在 `Fuse<I>` 以及適用的迭代器與配接器上實作它。透過實作 `FusedIterator`，一個迭代器承諾其行為等同於呼叫過 `Iterator::fuse()` 之後的狀態（即在回傳一次 `None` 後，永遠回傳 `None`）。接著，將 `Fuse<I>` 特化為：若 `I` 實作了 `FusedIterator`，則 `Fuse<I>` 為一個無操作（no-op）。

## 動機
[motivation]: #motivation

迭代器在回傳一次 `None` 之後，允許回傳任意值。然而，若能假設迭代器在此之後持續回傳 `None`，某些演算法和配接器的實作將會更為簡便。因此，`Fuse` 和 `Iterator::fuse` 應運而生。遺憾的是，`Fuse` 迭代器配接器引入了明顯的額外開銷。此外，許多迭代器（標準函式庫中大多數，甚至所有的迭代器）本身已如同被融合（fused）一般運作（這被視為「有禮貌的」行為）。因此，若能僅在必要時才承擔 `Fuse` 的開銷，將會是個好做法。

微型基準測試：

```text
test fuse          ... bench:         200 ns/iter (+/- 13)
test fuse_fuse     ... bench:         250 ns/iter (+/- 10)
test myfuse        ... bench:          48 ns/iter (+/- 4)
test myfuse_myfuse ... bench:          48 ns/iter (+/- 3)
test range         ... bench:          48 ns/iter (+/- 2)
```

```rust
#![feature(test, specialization)]
extern crate test;

use std::ops::Range;

#[derive(Clone, Debug)]
#[must_use = "iterator adaptors are lazy and do nothing unless consumed"]
pub struct Fuse<I> {
    iter: I,
    done: bool
}

pub trait FusedIterator: Iterator {}

trait IterExt: Iterator + Sized {
    fn myfuse(self) -> Fuse<Self> {
        Fuse {
            iter: self,
            done: false,
        }
    }
}

impl<I> FusedIterator for Fuse<I> where Fuse<I>: Iterator {}
impl<T> FusedIterator for Range<T> where Range<T>: Iterator {}

impl<T: Iterator> IterExt for T {}

impl<I> Iterator for Fuse<I> where I: Iterator {
    type Item = <I as Iterator>::Item;

    #[inline]
    default fn next(&mut self) -> Option<<I as Iterator>::Item> {
        if self.done {
            None
        } else {
            let next = self.iter.next();
            self.done = next.is_none();
            next
        }
    }
}

impl<I> Iterator for Fuse<I> where I: FusedIterator {
    #[inline]
    fn next(&mut self) -> Option<<I as Iterator>::Item> {
        self.iter.next()
    }
}

impl<I> ExactSizeIterator for Fuse<I> where I: ExactSizeIterator {}

#[bench]
fn myfuse(b: &mut test::Bencher) {
    b.iter(|| {
        for i in (0..100).myfuse() {
            test::black_box(i);
        }
    })
}

#[bench]
fn myfuse_myfuse(b: &mut test::Bencher) {
    b.iter(|| {
        for i in (0..100).myfuse().myfuse() {
            test::black_box(i);
        }
    });
}


#[bench]
fn fuse(b: &mut test::Bencher) {
    b.iter(|| {
        for i in (0..100).fuse() {
            test::black_box(i);
        }
    })
}

#[bench]
fn fuse_fuse(b: &mut test::Bencher) {
    b.iter(|| {
        for i in (0..100).fuse().fuse() {
            test::black_box(i);
        }
    });
}

#[bench]
fn range(b: &mut test::Bencher) {
    b.iter(|| {
        for i in (0..100) {
            test::black_box(i);
        }
    })
}
```

## 詳細設計
[design]: #detailed-design

```
trait FusedIterator: Iterator {}

impl<I: Iterator> FusedIterator for Fuse<I> {}

impl<A> FusedIterator for Range<A> {}
// ...and for most std/core iterators...


// Existing implementation of Fuse repeated for convenience
pub struct Fuse<I> {
    iterator: I,
    done: bool,
}

impl<I> Iterator for Fuse<I> where I: Iterator {
    type Item = I::Item;

    #[inline]
    fn next(&mut self) -> Self::Item {
        if self.done {
            None
        } else {
            let next = self.iterator.next();
            self.done = next.is_none();
            next
        }
    }
}

// Then, specialize Fuse...
impl<I> Iterator for Fuse<I> where I: FusedIterator {
    type Item = I::Item;

    #[inline]
    fn next(&mut self) -> Self::Item {
        // Ignore the done flag and pass through.
        // Note: this means that the done flag should *never* be exposed to the
        // user.
        self.iterator.next()
    }
}

```

## 缺點
[drawbacks]: #drawbacks

1. 又多了一個特殊的迭代器特徵。
2. 在無操作的 `Fuse` 配接器上存在一個無用的 `done` 旗標。
3. `Fuse` 本來就不常被使用。不過，我認為它應該被更廣泛地使用，只是大家在撰寫程式碼時比較隨意。我希望讓不需要 `Fuse` 時使用它毫無成本，能鼓勵大家在該用的時候確實使用它。
4. 這個特徵將實作者鎖定於遵循 `FusedIterator` 的規格；移除 `FusedIterator` 的實作將是一個破壞性變更。這排除了未來可能利用「迭代器在第一次回傳 `None` 後行為未定義」這一事實所做的優化。


## 替代方案

### 不做任何事

在少數確實需要使用融合迭代器的場合，直接承擔其額外開銷。

### IntoFused

使用關聯型別（對已提供融合保證的迭代器，將其設定為 `Self`）以及 `IntoFused` 特徵：

```rust
#![feature(specialization)]
use std::iter::Fuse;

trait FusedIterator: Iterator {}

trait IntoFused: Iterator + Sized {
    type Fused: Iterator<Item = Self::Item>;
    fn into_fused(self) -> Self::Fused;
}

impl<T> IntoFused for T where T: Iterator {
    default type Fused = Fuse<Self>;
    default fn into_fused(self) -> Self::Fused {
        // Currently complains about a mismatched type but I think that's a
        // specialization bug.
        self.fuse()
    }
}

impl<T> IntoFused for T where T: FusedIterator {
    type Fused = Self;

    fn into_fused(self) -> Self::Fused {
        self
    }
}
```

目前，這段程式碼實際上無法編譯，因為 Rust 認為關聯型別 `Fused` 可以獨立於 `into_fuse` 函式進行特化。

雖然這個方法消除了無操作 `Fuse` 包裝器的記憶體開銷，但它增加了複雜度，需要作為獨立的特徵來實作（因為新增關聯型別是破壞性變更），且無法用於優化 `Iterator::fuse` 回傳的迭代器（使用者必須主動呼叫 `IntoFused::into_fused`）。

### 關聯型別

若我們新增「以 `Self: Sized` 為條件的關聯型別」功能，我認為可以在不造成破壞性變更的情況下新增它們（關聯型別只需要在 DST 上完整指定）。若是如此（在修正上述特化中的錯誤之後），我們可以採用以下做法：

```rust
trait Iterator {
    type Item;
    type Fuse: Iterator<Item=Self::Item> where Self: Sized = Fuse<Self>;
    fn fuse(self) -> Self::Fuse where Self: Sized {
        Fuse {
            done: false,
            iter: self,
        }
    }
    // ...
}
```

然而，修改一個迭代器以利用此特性將是一個破壞性變更。

## 未解決的問題
[unresolved]: #unresolved-questions

這個特徵是否應該是 `unsafe` 的？我想不到任何通用的不安全程式碼會依賴 `FusedIterator` 所提供的保證。

~~此外，有一種方式可以在不引入無用 `done` 布林值的情況下實作特化版 `Fuse` 結構體。不幸的是，這種方式非常凌亂。我認為目前這不值得這樣做，且未來始終可以修正，因為這不會改變 `FusedIterator` 特徵本身。~~ 已解決：若不移除 `done` 布林值，`Fuse` 將會具有不變性（invariant）。
