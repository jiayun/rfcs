> 本文為 [RFC 0534](https://rust-lang.github.io/rfcs/0534-deriving2derive.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-19-19
- RFC PR：[534](https://github.com/rust-lang/rfcs/pull/534)
- Rust Issue：[20362](https://github.com/rust-lang/rust/issues/20362)

## 摘要

將 `#[deriving(Foo)]` 語法擴展重新命名為 `#[derive(Foo)]`。

## 動機

不同於我們其他以動詞為基礎的屬性名稱，「deriving」是唯一使用現在分詞形式的。按照慣例，我們的屬性偏好使用「warn」而非「warning」、「inline」而非「inlining」、「test」而非「testing」，以此類推。我們也有避免使用現在分詞的整體趨勢，例如 `Encoding` 被改為 `Encode`。

此外，它打起來更短，這在沒有隱式 Copy 實作的世界中非常重要。

最後，容我主觀地說，`derive(Thing1, Thing2)` 讀起來就是比 `deriving(Thing1, Thing2)` 更好。

## 詳細設計

將 `deriving` 屬性重新命名為 `derive`。這應該是一個非常簡單的尋找與取代操作。

## 缺點

全世界的分詞將會哀悼它們在這個前途光明的年輕語言中失去唯一的立足之地。
