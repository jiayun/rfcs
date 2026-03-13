> 本文為 [RFC 3391](https://rust-lang.github.io/rfcs/3391-result_ffi_guarantees.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## RFC: result_ffi_guarantees

- Feature Name: `result_ffi_guarantees`
- Start Date: 2023-02-15
- RFC PR: [rust-lang/rfcs#3391](https://github.com/rust-lang/rfcs/pull/3391)
- Rust Issue: [rust-lang/rust#110503](https://github.com/rust-lang/rust/issues/110503)

## Summary
[summary]: #summary

本 RFC 為將 `core` 中的「非零」資料型別包裝於 `Option` 或 `Result` 時，提供了具體的記憶體佈局與 ABI 保證。這使得這些資料型別可以直接用於 FFI，取代資料的原始形式（例如：使用 `Result<(), NonZeroI32>` 而非 `i32`）。

## Motivation
[motivation]: #motivation

Rust 經常需要與外部程式碼互動。然而，外部函式的型別簽章通常不支援 Rust 豐富的型別系統。特定的函式輸入與輸出往往僅以 0（或 null）作為哨兵值，程式設計師必須自行記住這種情況何時發生。

雖然「原始綁定」函式庫通常會搭配「高階包裝」函式庫（例如：`windows-sys`/`windows`，或 `sdl2-sys`/`sdl2` 等），但仍然需要有人撰寫那些直接使用外部函式的包裝函式庫。讓 Rust 程式設計師能在外部函式中使用更詳細的型別，可以使他們的工作更輕鬆。

## Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

我不確定如何撰寫比「參考」部分更簡單的「指南」部分，而「參考」部分本身已經相當簡短了。

## Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

當以下兩種 `core` 型別之一：

* `Option<T>`
* `Result<T, E>`，其中 `T` 或 `E` 滿足以下所有條件：
  * 是對齊為 1 的零大小型別（「1-ZST」）。
  * 沒有任何欄位。
  * 不具有 `#[non_exhaustive]` 屬性。

與非零或非 null 的型別組合時（請參閱下表），該組合與資料的原始形式具有相同的記憶體佈局（大小與對齊）以及相同的 ABI。

| 組合型別範例 | 原始型別 |
|:-|:-|
| `Result<NonNull<T>, ()>` | `*mut T` |
| `Result<&T, ()>` | `&T` |
| `Result<&mut T, ()>` | `&mut T` |
| `Result<fn(), ()>` | `fn()` |
| `Result<NonZeroI8, ()>` | `i8` |
| `Result<NonZeroI16, ()>` | `i16` |
| `Result<NonZeroI32, ()>` | `i32` |
| `Result<NonZeroI64, ()>` | `i64` |
| `Result<NonZeroI128, ()>` | `i128` |
| `Result<NonZeroIsize, ()>` | `isize` |
| `Result<NonZeroU8, ()>` | `u8` |
| `Result<NonZeroU16, ()>` | `u16` |
| `Result<NonZeroU32, ()>` | `u32` |
| `Result<NonZeroU64, ()>` | `u64` |
| `Result<NonZeroU128, ()>` | `u128` |
| `Result<NonZeroUsize, ()>` | `usize` |

* 雖然上表中 `fn()` 只列出一次，但此規則適用於所有 `fn` 型別（無論 ABI、參數和回傳型別為何）。

為了簡化，上表僅使用 `Result<_, ()>`，但交換 `T` 與 `E` 的型別，或改用 `Option<T>`，同樣有效。
改變的是所隱含的語義：
* `Result<NonZeroI32, ()>` 表示「非零的成功值」
* `Result<(), NonZeroI32>` 表示「非零的錯誤值」
* `Option<NonZeroI32>` 表示「存在一個非零值」
* 它們在 FFI 中傳遞時，行為都如同 `i32`。

對於特定的 FFI 函式簽章應該使用哪種型別，仍然取決於該函式本身。
Rust 無法替你解決這個部分。
然而，一旦你決定了要使用的型別，編譯器的一般型別檢查就能在程式碼的其他地方引導你。

## Drawbacks
[drawbacks]: #drawbacks

* 當型別採用利基最佳化（niche-optimized）時，編譯器在判別值計算與模式匹配最佳化方面的彈性會降低。

## Rationale and alternatives
[rationale-and-alternatives]: #rationale-and-alternatives

永遠可以選擇*不*強化語言的保證。

## Prior art
[prior-art]: #prior-art

編譯器已支援 `Option` 與特定非零型別的組合，本 RFC 主要是擴展了保證支援的清單。

## Unresolved questions
[unresolved-questions]: #unresolved-questions

目前沒有。

## Future possibilities
[future-possibilities]: #future-possibilities

* 此機制可擴展以包含 [ControlFlow](https://doc.rust-lang.org/nightly/core/ops/enum.ControlFlow.html) 與 [Poll](https://doc.rust-lang.org/nightly/core/task/enum.Poll.html)。
* 未來可進一步擴展至*所有*類似的列舉。然而，若沒有明確的方式可選擇加入特殊的記憶體佈局與 ABI 保證（例如：某個 trait 或屬性），這對函式庫作者而言將成為另一個語義版本控制的隱患。本 RFC 刻意限制範疇，以避免陷入無謂的細節爭論。
