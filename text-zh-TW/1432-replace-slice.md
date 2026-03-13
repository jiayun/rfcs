> 本文為 [RFC 1432](https://rust-lang.github.io/rfcs/1432-replace-slice.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: splice
- Start Date: 2015-12-28
- RFC PR: [rust-lang/rfcs#1432](https://github.com/rust-lang/rfcs/pull/1432)
- Rust Issue: [rust-lang/rust#32310](https://github.com/rust-lang/rust/issues/32310)

## 摘要
[summary]: #summary

為 `Vec<T>` 和 `String` 新增一個 `splice` 方法，用以移除一個範圍內的元素，
並在原地以給定的值序列取代之。
新序列的長度不必與其取代的範圍相同。
在 `Vec` 的情況下，此方法會回傳一個被移出元素的迭代器，類似 `drain`。


## 動機
[motivation]: #motivation

這個操作的實作若非很慢，就是很危險。

慢的方式是使用 `Vec::drain`，再反覆呼叫 `Vec::insert`。
後者需要二次方時間：
被取代範圍之後可能有很多元素，每次都會被移動一個偏移量，
且可能需要移動很多次，每個新元素都移動一次。

危險的方式詳述如下，只需線性時間，
但涉及以 `std::ptr::copy` 不安全地移動泛型值。
這是非簡單的 `unsafe` 程式碼，其中的 bug 可能導致元素被 double-drop
或暴露未初始化的元素。
（或對 `String` 而言，破壞 UTF-8 不變條件。）
因此，有一個共享且經過仔細審查的實作是有益的，
而不是讓每個潛在的使用者自行處理。

雖然它可以作為 crates.io 上的外部 crate，
但這個操作足夠通用，我認為它應屬於標準函式庫，
類似於 `Vec::drain`。

## 詳細設計
[design]: #detailed-design

以下是一個範例實作。

提案是使用固有方法（inherent methods）而非擴充特徵（extension traits）。
（使用特徵是為了讓這個範例能在 `std` 之外進行測試，
並在下方「未解決問題」中指出一個要點。）

```rust
#![feature(collections, collections_range, str_char)]

extern crate collections;

use collections::range::RangeArgument;
use std::ptr;

trait VecSplice<T> {
    fn splice<R, I>(&mut self, range: R, iterable: I) -> Splice<I>
    where R: RangeArgument<usize>, I: IntoIterator<Item=T>;
}

impl<T> VecSplice<T> for Vec<T> {
    fn splice<R, I>(&mut self, range: R, iterable: I) -> Splice<I>
    where R: RangeArgument<usize>, I: IntoIterator<Item=T>
    {
        unimplemented!() // FIXME: Fill in when exact semantics are decided.
    }
}

struct Splice<I: IntoIterator> {
    vec: &mut Vec<I::Item>,
    range: Range<usize>
    iter: I::IntoIter,
    // FIXME: Fill in when exact semantics are decided.
}

impl<I: IntoIterator> Iterator for Splice<I> {
    type Item = I::Item;
    fn next(&mut self) -> Option<Self::Item> {
        unimplemented!() // FIXME: Fill in when exact semantics are decided.
    }
}

impl<I: IntoIterator> Drop for Splice<I> {
    fn drop(&mut self) {
        unimplemented!() // FIXME: Fill in when exact semantics are decided.
    }
}

trait StringSplice {
    fn splice<R>(&mut self, range: R, s: &str) where R: RangeArgument<usize>;
}

impl StringSplice for String {
    fn splice<R>(&mut self, range: R, s: &str) where R: RangeArgument<usize> {
        if let Some(&start) = range.start() {
            assert!(self.is_char_boundary(start));
        }
        if let Some(&end) = range.end() {
            assert!(self.is_char_boundary(end));
        }
        unsafe {
            self.as_mut_vec()
        }.splice(range, s.bytes())
    }
}

#[test]
fn it_works() {
    let mut v = vec![1, 2, 3, 4, 5];
    v.splice(2..4, [10, 11, 12].iter().cloned());
    assert_eq!(v, &[1, 2, 10, 11, 12, 5]);
    v.splice(1..3, Some(20));
    assert_eq!(v, &[1, 20, 11, 12, 5]);
    let mut s = "Hello, world!".to_owned();
    s.splice(7.., "世界!");
    assert_eq!(s, "Hello, 世界!");
}

#[test]
#[should_panic]
fn char_boundary() {
    let mut s = "Hello, 世界!".to_owned();
    s.splice(..8, "")
}
```

向量中範圍之後的元素，首先會被移動一個偏移量，
該偏移量等於 `Iterator::size_hint` 的下界減去範圍的長度。
接著，根據迭代器的實際長度：

* 若與下界相同，則完成。
* 若小於下界（表示下界有誤），元素會再移動一次。
* 若大於下界，多出的迭代器項目會被收集到一個臨時的 `Vec` 中，
  以確切得知數量，之後的元素也會再移動一次。

## 缺點
[drawbacks]: #drawbacks

與任何對 `std` 的新增相同：
並非每個程式都需要它，而標準函式庫的增長有維護成本。

## 替代方案
[alternatives]: #alternatives

* 維持現狀：讓每個需要此功能的人自行以慢的方式或危險的方式實作。
* 在 crates.io 上發布一個 crate。
  個別 crate 往往不易被發現，
  因此這種情況與維持現狀相比不會有太大差異。

## 未解決問題
[unresolved]: #unresolved-questions

* 輸入迭代器應在每次呼叫 `Splice::next` 時逐步消耗，
  還是只在 `Splice::drop` 時消耗？

* 如果能夠在 `Vec::splice` 中直接使用切片，
  而不需要明確地寫出 `.iter().cloned()`，那會很方便。
  這可以透過與 `Extend` 特徵相同的技巧實現
  （[RFC 839](https://github.com/rust-lang/rfcs/blob/master/text/0839-embrace-extend-extinguish.md)）：
  同時接受 `&T` 的迭代器和 `T` 的迭代器：

  ```rust
  impl<'a, T: 'a> VecSplice<&'a T> for Vec<T> where T: Copy {
      fn splice<R, I>(&mut self, range: R, iterable: I)
      where R: RangeArgument<usize>, I: IntoIterator<Item=&'a T>
      {
          self.splice(range, iterable.into_iter().cloned())
      }
  }
  ```

  然而，此技巧無法在固有方法（而非特徵）中使用。
  （順帶一提，在 RFC 839 之前，`Extend` 使用特徵而非固有方法的動機是什麼？）

* 若一致性規則和向後相容性允許，
  可以透過多載或使其更為泛型，
  將此功能新增至 `Vec::insert` 和 `String::insert`。
  這可能需要為 `usize` 實作 `RangeArgument`，
  表示一個空範圍，
  不過對 `Vec::drain` 而言（`RangeArgument` 的另一個使用者），
  長度為 1 的範圍或許更合理。
