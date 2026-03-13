> 本文為 [RFC 0139](https://rust-lang.github.io/rfcs/0139-remove-cross-borrowing-entirely.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-06-25
- RFC PR：[rust-lang/rfcs#139](https://github.com/rust-lang/rfcs/pull/139)
- Rust Issue：[rust-lang/rust#10504](https://github.com/rust-lang/rust/issues/10504)

## 摘要

從語言中移除 `Box<T>` 到 `&T` 的強制轉換。

## 動機

`Box<T>` 到 `&T` 的強制轉換無法被使用者自定義的智慧指標複製，且已被發現很少使用 [1]。我們已在 RFC 33 中移除了 `Box<T>` 到 `&mut T` 的強制轉換。

## 詳細設計

應移除 `Box<T>` 到 `&T` 的強制轉換。

請注意，接受 `&self` 的方法仍然可以在 `Box<T>` 型別的值上呼叫，而不需要任何特殊的參考或解參考操作。這是因為自動解參考（auto-deref）和自動參考（auto-ref）的語意共同作用使其運作：型別在一次自動解參考後再經過一次自動參考即可統一。

## 缺點

從 `Box<T>` 借用為 `&T` 可能很方便。

## 替代方案

不這樣做的影響是強制轉換將會保留。

## 未解決的問題

無。

[1]: https://github.com/rust-lang/rust/pull/15171
