> 本文為 [RFC 0184](https://rust-lang.github.io/rfcs/0184-tuple-accessors.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-07-24
- RFC PR #：https://github.com/rust-lang/rfcs/pull/184
- Rust Issue #：https://github.com/rust-lang/rust/issues/16950

## 摘要

新增簡單的語法來存取元組（tuple）與元組結構體（tuple struct）中的值，並置於功能閘門（feature gate）之後。

## 動機

目前存取元組與元組結構體的欄位非常痛苦——只能依賴模式匹配（pattern-matching）來提取值。這個問題嚴重到標準函式庫中建立了十二個 trait（`core::tuple::Tuple*`）來簡化元組值的存取，為此新增了 `.valN()`、`.refN()` 和 `.mutN()` 方法來提供幫助。但這並不是一個好的解決方案——它要求這些 trait 在標準函式庫中實作，而非語言本身，且使用時必須匯入這些 trait。整體而言這通常不是問題，因為大多數時候會匯入 `std::prelude::*`，但這仍然是一個權宜之計，並非真正解決問題的方案。它也只支援長度最多為十二的元組，雖然這通常不是問題，但更突顯了目前情況有多糟糕。

## 詳細設計

新增 `<expr>.<integer>` 形式的語法，用於存取元組與元組結構體中的值。此語法（及其提供的功能）僅在啟用 `tuple_indexing` 功能閘門時才允許使用。當在使用 `.` 存取欄位時，原本預期欄位名稱或方法名稱的位置出現無後綴的整數字面值時，就會識別此語法。因為解析器預期的是整數而非浮點數，所以像 `expr.0.1` 這樣的運算式會產生語法錯誤（因為 `0.1` 會被視為單一 token）。

元組/元組結構體的欄位存取行為與存取一般結構體上的具名欄位相同：

```rust
// With tuple struct
struct Foo(int, int);
let mut foo = Foo(3, -15);
foo.0 = 5;
assert_eq!(foo.0, 5);

// With normal struct
struct Foo2 { _0: int, _1: int }
let mut foo2 = Foo2 { _0: 3, _1: -15 };
foo2._0 = 5;
assert_eq!(foo2._0, 5);
```

實際上，元組或元組結構體的欄位就是一個以整數為名稱的普通具名欄位。

## 缺點

這增加了並非嚴格必要的額外複雜度。

## 替代方案

維持現狀。建議使用具有具名欄位的結構體，或建議使用模式匹配來提取值。如果確實需要提取元組的個別欄位，可以改用 `TupleN` trait，並且可能可以為元組結構體新增類似 `#[deriving(Tuple3)]` 的功能。

## 未解決的問題

無。
