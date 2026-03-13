> 本文為 [RFC 1135](https://rust-lang.github.io/rfcs/1135-raw-pointer-comparisons.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: raw-pointer-comparisons
- Start Date: 2015-05-27
- RFC PR: [rust-lang/rfcs#1135](https://github.com/rust-lang/rfcs/pull/1135)
- Rust Issue: [rust-lang/rust#28235](https://github.com/rust-lang/rust/issues/28236)

## 摘要

允許相同型別的胖原始指標（fat raw pointer）進行相等性比較，但不允許排序比較。

## 動機

目前，胖原始指標無法透過 PartialEq 或 PartialOrd 進行比較（目前這會導致 ICE）。我認為像胖原始指標這樣的原始型別應該以某種方式實作相等性比較。

然而，除非我們將 vtable 位址納入考量，否則似乎沒有合理的方式來對胖原始指標進行排序，而這相當奇怪。

## 詳細設計

為胖原始指標實作 PartialEq/Eq，定義為同時比較 unsize-info 和位址。這意味著以下為真：

```Rust
    &s as &fmt::Debug as *const _ == &s as &fmt::Debug as *const _ // of course
    &s.first_field as &fmt::Debug as *const _
        != &s as &fmt::Debug as *const _ // these are *different* (one
	                                 // prints only the first field,
					 // the other prints all fields).
```

但是
```Rust
    &s.first_field as &fmt::Debug as *const _ as *const () ==
        &s as &fmt::Debug as *const _ as *const () // addresses are equal
```

## 缺點

排序比較對於將胖原始指標放入基於排序的資料結構（例如 BinaryTree）可能是有用的。

## 替代方案

@nrc 建議在所有瘦原始指標（thin raw pointer）和所有胖原始指標之間實作異質比較。我不喜歡這個方案，因為不同 trait 的胖原始指標之間的相等性在大多數情況下為 false（除非其中一個 trait 是另一個的 supertrait，且/或唯一的差異在於自由生命週期），而且你總是可以透過將兩個指標轉型為共同型別來進行比較。

也可以實作排序，以 unsize -> addr 的字典序或 addr -> unsize 的字典序進行排序。

## 未解決的問題

如果要採用排序，應該採用什麼形式的排序？
