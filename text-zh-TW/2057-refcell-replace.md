> 本文為 [RFC 2057](https://rust-lang.github.io/rfcs/2057-refcell-replace.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: refcell-replace
- Start Date: 2017-06-09
- RFC PR: [rust-lang/rfcs#2057](https://github.com/rust-lang/rfcs/pull/2057)
- Rust Issue: [rust-lang/rust#43570](https://github.com/rust-lang/rust/issues/43570)

## 摘要
[summary]: #summary

為 `RefCell` 新增專用方法，用於替換和交換其內容。
這些函式在 `RefCell` 目前已被借用時會發生 panic，
但在其他情況下，其行為與 `Cell` 上對應的方法完全一致。

## 動機
[motivation]: #motivation

此提案主要解決的問題是，手動進行替換操作時，程式碼看起來像這樣：

```rust
let old_version = replace(&mut *some_refcell.borrow_mut(), new_version);
```

人因工程計畫中最重要的一環，就是減少像 `&mut *` 這樣的「型別俄羅斯方塊」。

此外，這個使用情境在普通的 `Cell` 上看起來遠比在 `RefCell` 上簡潔，這顯得有些奇怪——
儘管普通的 `Cell` 嚴格來說是抽象能力更弱的型別。
通常大家會將 `RefCell` 解釋為 `Cell` 的超集，
但 `RefCell` 實際上並沒有像 `Cell` 那樣無縫地提供所有相同功能。

## 詳細設計
[design]: #detailed-design

```rust
impl<T> RefCell<T> {
  pub fn replace(&self, t: T) -> T {
      mem::replace(&mut *self.borrow_mut(), t)
  }
  pub fn swap(&self, other: &Self) {
      mem::swap(&mut *self.borrow_mut(), &mut *other.borrow_mut())
  }
}
```

## 如何教導此功能
[how-we-teach-this]: #how-we-teach-this

此提案最好的一點在於，它維護了 `Cell` 與 `RefCell` 背後的一貫說法：

> `RefCell` 支援 `Cell` 所有的功能。但它有執行期開銷，
> 且可能會發生 panic。

## 缺點
[drawbacks]: #drawbacks

視我們希望開發者如何使用 `RefCell` 而定，
此 RFC 可能會移除刻意設計的語法障礙（syntactic vinegar）。
例如，若 `RefCell` 用於保護一個計數器：

```rust
let counter_ref = counter.borrow_mut();
*counter_ref += 1;
do_some_work();
*counter_ref -= 1;
```

在這種情況下，若 `do_some_work()` 嘗試修改 `counter`，就會發生 panic。
由於 Rust 傾向於重視明確性而非隱含性，正是因為這樣才能浮現出潛在的錯誤，
下面這段程式碼在概念上更加危險：

```rust
counter.replace(counter.replace(0) + 1);
do_some_work();
counter.replace(counter.replace(0) - 1);
```

此外，我們正在為一個核心型別新增更多特定函式，
這在文件撰寫和維護方面都需要付出代價。

## 替代方案
[alternatives]: #alternatives

除了直接手寫重新借用（reborrow）之外，
這些函式也可以放在一個獨立的 crate 中，透過擴充 trait 的方式提供。
然而，這和一般兩行的小型函式庫有著相同的缺點：

  * 可發現性（discoverability）往往較低。
  * 會對程式碼審查（auditing）造成負擔。
  * 新增一個 import 和一行 toml 設定的麻煩程度，與直接寫重新借用差不多。

另一個替代方案，就消除重新借用而言，
是修改語言本身，讓它隱含地執行重新借用。
這個替代方案在適用範圍上要廣泛得多，
但也會對語言的其他部分產生連鎖影響。
而且它仍然無法解決 `Cell` 與 `RefCell` 之間的不對稱問題。

## 未解決的問題
[unresolved]: #unresolved-questions

我們是否應該新增 `RefCell::get()` 和 `RefCell::set()`？
使用 `borrow(mut)` 加上 `clone` 的等效版本並不算太繁瑣，
因為所有重新借用都是隱含進行的（`clone` 是一個方法），
但這樣做將使我們完全邁向「`RefCell` 作為 `Cell` 超集」的目標。
