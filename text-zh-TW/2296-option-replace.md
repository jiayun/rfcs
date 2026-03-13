> 本文為 [RFC 2296](https://rust-lang.github.io/rfcs/2296-option-replace.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `option-replace`
- Start Date: 2017-01-16
- RFC PR: [rust-lang/rfcs#2296](https://github.com/rust-lang/rfcs/pull/2296)
- Rust Issue: [rust-lang/rust#51998](https://github.com/rust-lang/rust/issues/51998)

## 摘要
[summary]: #summary

本 RFC 提議新增 `Option::replace` 以補全 `Option::take` 方法，它會將 option 中的實際值替換為參數所給定的 `Some` 值，並回傳舊值（若存在），且不會對任一值進行反初始化。

## 動機
[motivation]: #motivation

你可以將 `Option` 視為一種容器，而其他容器已經有這類就地替換值的方法，例如 [HashMap::replace](https://doc.rust-lang.org/std/collections/struct.HashSet.html#method.replace) 方法。

你要如何替換 `Option` 中的值？你可以使用 `mem::replace`，但僅僅為了這個目的而匯入 `mem` 模組實在相當不便。為何不新增一個實用的方法來做這件事呢？

這是已存在的 `Option::take` 方法的對稱操作。

## 詳細設計
[design]: #detailed-design

此方法將會被新增到 `core::option::Option` 型別的實作中：

```rust
use core::mem::replace;

impl<T> Option<T> {
    // ...

    pub fn replace(&mut self, value: T) -> Option<T> {
        mem::replace(self, Some(value))
    }
}
```

## 缺點
[drawbacks]: #drawbacks

這會使標準函式庫的大小微幅增加。

新增此方法可能會是一個破壞性變更，在 `Option` enum 上已經有同名 `replace` 方法被實作的情況下（例如，一個定義了 `replace` 方法的 Trait 已被實作在 `Option` 型別上）。

此方法的行為可能會被誤解為：僅在變體為 `Some` 時更新 `Option`，若為 `None` 則不做任何事。這樣的另一種方法也可能存在，並可命名為 `map_in_place` 或 `modify`，目前 Rust 標準函式庫中尚無具備此類行為的方法。

## 替代方案
[alternatives]: #alternatives

- 不使用 `replace` 這個名稱，改用 `give`，以與現有的 `take` 方法形成對稱。
- 直接使用 `mem::replace`。

## 未解決的問題
[unresolved]: #unresolved-questions

無。
