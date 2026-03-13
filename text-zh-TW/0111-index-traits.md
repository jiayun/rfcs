> 本文為 [RFC 0111](https://rust-lang.github.io/rfcs/0111-index-traits.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-06-09
- RFC PR：[rust-lang/rfcs#111](https://github.com/rust-lang/rfcs/pull/111)
- Rust Issue：[rust-lang/rust#6515](https://github.com/rust-lang/rust/issues/6515)

## 摘要

`Index` 應該被拆分為 `Index` 和 `IndexMut`。

## 動機

目前，`Index` trait 不適合大多數陣列索引任務。slice 的功能無法透過它來複製，因此新的 `Vec` 必須使用 `.get()` 和 `.get_mut()` 方法。

此外，這只是遵循已經實作一段時間的 `Deref`/`DerefMut` 拆分模式。

## 詳細設計

我們將 `Index` 拆分為兩個 trait（借鑑自 @nikomatsakis）：

    // self[element] -- 如果作為 rvalue 使用，結果會隱式解參考
    trait Index<E,R> {
        fn index<'a>(&'a self, element: &E) -> &'a R;
    }

    // &mut self[element] -- 當作為可變 lvalue 使用時
    trait IndexMut<E,R> {
        fn index_mut<'a>(&'a mut self, element: &E) -> &'a mut R;
    }

## 缺點

* 語言項目的數量會增加。

* 此設計不支援從類似 vector 的物件中移出值。這可以在之後向後相容地加入。

* 此設計不支援雜湊表，因為沒有賦值運算子。這可以在之後向後相容地加入。

## 替代方案

不這樣做的影響是 `[]` 語法將無法用於 `Vec`。

## 未解決的問題

據我所知沒有。
