> 本文為 [RFC 0079](https://rust-lang.github.io/rfcs/0079-undefined-struct-layout.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-05-17
- RFC PR: [rust-lang/rfcs#79](https://github.com/rust-lang/rfcs/pull/79)
- Rust Issue: [rust-lang/rust#14309](https://github.com/rust-lang/rust/issues/14309)

## 摘要

預設情況下，讓結構體（struct）與列舉（enum）一樣具有未指定的記憶體佈局，以利最佳化。使用 `#[repr(C)]` 之類的屬性來公開與 C 相容的佈局。

## 動機

結構體（struct）的成員在記憶體中永遠按照宣告順序排列，例如：

```rust
struct A {
    x: u8,
    y: u64,
    z: i8,
    w: i64,
}
```

會將 `u8` 放在記憶體的第一位，接著是 `u64`、`i8`，最後是 `i64`。由於各型別的對齊要求，通常需要插入填充位元組（padding）以確保成員從適當對齊的位址開始。因此，上述結構體的大小並非 `1 + 8 + 1 + 8 == 18` 位元組，而是 `1 + 7 + 8 + 1 + 7 + 8 == 32` 位元組，其實際佈局如下：

```rust
#[packed] // no automatically inserted padding
struct AFull {
    x: u8,
    _padding1: [u8, .. 7],
    y: u64,
    z: i8,
    _padding2: [u8, .. 7],
    w: i64
}
```

若將欄位重新排序為：

```rust
struct B {
    y: u64,
    w: i64,

    x: u8,
    i: i8
}
```

則該結構體（嚴格來說）只需要 18 位元組（但 `u64` 的對齊要求使其實際佔用 24 位元組）。

未定義的佈局確實可以帶來一些潛在的安全性改進，例如隨機化結構體欄位順序，但這可以透過一個語法擴充（syntax extension）輕鬆實現，直接在 AST 層面對結構體的欄位重新排序。話雖如此，能夠自動對程式中所有結構體進行隨機化排列、或在測試時進行隨機化，實際上是對程式碼（尤其是 `unsafe` 程式碼）進行模糊測試（fuzzing），這或許是有益的。

值得注意的是，Rust 的 `enum` 已經具有未定義的佈局，並提供 `#[repr]` 屬性來更精確地控制佈局（具體而言是選擇判別值的大小）。

## 缺點

對於打算用於 FFI 的結構體，若忘記加上 `#[repr(C)]`，可能會導致令人意外的錯誤和崩潰。目前已有一個 lint 用於檢查沒有 `#[repr(...)]` 屬性的 `enum` 在 FFI 中的使用，因此可以將此 lint 擴展至涵蓋結構體。

預設採用未指定（或不相容於 C）的佈局，會使與 C 的互動稍微複雜一些。一個特別麻煩的情況是：將來自上游函式庫、且沒有 `repr(C)` 屬性的結構體傳遞給 C。這種情況與上游函式庫的型別缺少核心特徵（trait）的實作（例如，若想將其作為雜湊表的鍵，卻缺少 `Hash` 的實作）頗為相似。

如果結構體有一個已指定但不相容於 C 的佈局，*且*你能控制 C 介面，情況會稍好一些，因為你可以手動調整 C 定義中的欄位順序以符合 Rust 的排列方式。

話雖如此，這種情境需要同時滿足：

- 需要將 Rust 結構體傳入 C/FFI 程式碼，且該 FFI 程式碼實際上需要使用結構體中的內容，而不只是將其透傳（例如，傳回 Rust 回呼函式中）。
- 該 Rust 結構體是由上游定義且不在你的控制範圍內，並非為與 C 程式碼互動而設計。
- 該 C/FFI 程式碼是由非原廠商設計，或本就不是為與該 Rust 結構體互動而設計（否則這就是廠商函式庫的錯誤，即 Rust 結構體無法合理地傳入 C）。

## 詳細設計

像這樣的結構體宣告：

```rust
struct Foo {
    x: T,
    y: U,
    ...
}
```

沒有固定的佈局，也就是說，編譯器可以自行選擇偏好的欄位排列順序。

固定的佈局可透過 `#[repr]` 屬性來指定：

```rust
#[repr(C)]
struct Foo {
    x: T,
    y: U,
    ...
}
```

這將強制結構體按照 C 語言中等效定義的方式進行佈局。

對於在相關 FFI 定義中使用非 `repr(C)` 結構體的情況，將會有一個 lint 進行警告，例如：

```rust
struct UnspecifiedLayout {
   // ...
}

#[repr(C)]
struct CLayout {
   // ...
}


extern {
    fn foo(x: UnspecifiedLayout); // warning: use of non-FFI-safe struct in extern declaration

    fn bar(x: CLayout); // no warning
}

extern "C" fn foo(x: UnspecifiedLayout) { } // warning: use of non-FFI-safe struct in function with C abi.
```

## 替代方案

- 讓非 C 佈局改為採用選擇性啟用（opt-in）的方式，透過 `#[repr(smallest)]` 和 `#[repr(random)]`（或類似屬性）來指定。
- 讓佈局有明確定義，但不依照宣告順序（類似 Java(?)），例如從最大欄位到最小欄位排列，使 `u8` 欄位排在最後，`[u8, .. 1000000]` 欄位排在最前面。`#[repr]` 屬性仍可用於選擇按宣告順序排列的佈局。

## 未解決的問題

- 這與動態函式庫的二進位相容性如何互動？
- 這與 DST（動態大小型別）如何互動？DST 要求某些欄位必須位於結構體末尾（是否只要永遠將未定大小的欄位排在最後？即在單態化（monomorphisation）之後，若某欄位原本被標記為 `Sized?`，則它必須排在最後）。
