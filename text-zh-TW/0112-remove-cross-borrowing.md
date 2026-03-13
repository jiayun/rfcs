> 本文為 [RFC 0112](https://rust-lang.github.io/rfcs/0112-remove-cross-borrowing.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-06-09
- RFC PR：[rust-lang/rfcs#112](https://github.com/rust-lang/rfcs/pull/112)
- Rust Issue：[rust-lang/rust#10504](https://github.com/rust-lang/rust/issues/10504)

## 摘要

從語言中移除 `Box<T>` 到 `&mut T` 的強制轉換。

## 動機

目前，`Box<T>` 到 `&mut T` 的強制轉換可能是一個隱患，因為它可能導致意料之外的可變操作。

## 詳細設計

應移除 `Box<T>` 與 `&mut T` 之間的強制轉換。

請注意，接受 `&mut self` 的方法仍然可以在 `Box<T>` 型別的值上呼叫，無需任何特殊的參考或解參考操作。這是因為自動解參考（auto-deref）和自動參考（auto-ref）的語意共同作用使其可行：型別在經過一次自動解參考再加上一次自動參考後即可統一。

## 缺點

從 `Box<T>` 借用為 `&mut T` 可能很方便。

## 替代方案

一個替代方案是同時移除 `&T` 的強制轉換，但由於其便利性而決定不這麼做。

不採取此變更的影響是該強制轉換將繼續存在。

## 未解決的問題

無。
