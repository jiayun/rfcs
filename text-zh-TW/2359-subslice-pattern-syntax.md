> 本文為 [RFC 2359](https://rust-lang.github.io/rfcs/2359-subslice-pattern-syntax.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `slice_patterns`
- Start Date: 2018-03-08
- RFC PR: [rust-lang/rfcs#2359](https://github.com/rust-lang/rfcs/pull/2359)
- Rust Issue: [rust-lang/rust#62254](https://github.com/rust-lang/rust/issues/62254)

## 摘要
[summary]: #summary

允許使用語法 `..` 配對子切片（sub-slice）和子陣列（sub-array）。
可以使用 `<IDENT> @ ..` 語法將變數綁定到子切片模式所配對的運算式，類似於現有的 `<IDENT> @ <PAT>` 語法，例如：

```rust
// Binding a sub-array:
let [x, y @ .., z] = [1, 2, 3, 4]; // `y: [i32, 2] = [2, 3]`

// Binding a sub-slice:
let [x, y @ .., z]: &[u8] = &[1, 2, 3, 4]; // `y: &[i32] = &[2, 3]`
```

## 動機
[motivation]: #motivation

### 一般動機
含子切片的切片模式（slice pattern）穩定化目前受阻於尚未確定這些子切片的語法。
本 RFC 提出一個用於穩定化的語法。

### 特定語法的動機

#### 簡寫形式：`..`

這個形式在結構體模式（struct pattern）、元組結構體模式（tuple struct pattern）和元組模式（tuple pattern）中已經以「列表的剩餘部分」之意義使用，因此將其用於切片模式也是合乎邏輯的。
事實上，在不穩定的 Rust 中，`..` 以此意義使用的歷史遠早於 1.0。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

子切片和子陣列可以使用 `..` 進行配對，而 `<IDENT> @ ..` 可用於將這些子切片和子陣列綁定到一個識別符（identifier）。

```rust
// Matching slices using `ref` and `ref mut`patterns:
let mut v = vec![1, 2, 3];
match v[..] {
    [1, ref subslice @ .., 4] => assert_eq!(subslice.len(), 1), // typeof(subslice) == &[i32]
    [5, ref subslice @ ..] => assert_eq!(subslice.len(), 2), // typeof(subslice) == &[i32]
    [ref subslice @ .., 6] => assert_eq!(subslice.len(), 2), // typeof(subslice) == &[i32]
    [x, .., y] => assert!(v.len() >= 2),
    [..] => {} // Always matches
}
match v[..] {
    [1, ref mut subslice @ .., 4] => assert_eq!(subslice.len(), 1), // typeof(subslice) == &mut [i32]
    [5, ref mut subslice @ ..] => assert_eq!(subslice.len(), 2), // typeof(subslice) == &mut [i32]
    [ref mut subslice @ .., 6] => assert_eq!(subslice.len(), 2), // typeof(subslice) == &mut [i32]
    [x, .., y] => assert!(v.len() >= 2),
    [..] => {} // Always matches
}

// Matching slices using default-binding-modes:
let mut v = vec![1, 2, 3];
match &v[..] {
    [1, subslice @ .., 4] => assert_eq!(subslice.len(), 1), // typeof(subslice) == &[i32]
    [5, subslice @ ..] => assert_eq!(subslice.len(), 2), // typeof(subslice) == &[i32]
    [subslice @ .., 6] => assert_eq!(subslice.len(), 2), // typeof(subslice) == &[i32]
    [x, .., y] => assert!(v.len() >= 2),
    [..] => {} // Always matches
}
match &mut v[..] {
    [1, subslice @ .., 4] => assert_eq!(subslice.len(), 1), // typeof(subslice) == &mut [i32]
    [5, subslice @ ..] => assert_eq!(subslice.len(), 2), // typeof(subslice) == &mut [i32]
    [subslice @ .., 6] => assert_eq!(subslice.len(), 2), // typeof(subslice) == &mut [i32]
    [x, .., y] => assert!(v.len() >= 2),
    [..] => {} // Always matches
}

// Matching slices by value (error):
let mut v = vec![1, 2, 3];
match v[..] {
    [x @ ..] => {} // ERROR cannot move out of type `[i32]`, a non-copy slice
}

// Matching arrays by-value and by reference (explicitly or using default-binding-modes):
let mut v = [1, 2, 3];
match v {
  [1, subarray @ .., 3] => assert_eq!(subarray, [2]), // typeof(subarray) == [i32; 1]
  [5, subarray @ ..] => has_type::<[i32; 2]>(subarray), // typeof(subarray) == [i32; 2]
  [subarray @ .., 6] => has_type::<[i32, 2]>(subarray), // typeof(subarray) == [i32; 2]
  [x, .., y] => has_type::<i32>(x),
  [..] => {},
}
match v {
  [1, ref subarray @ .., 3] => assert_eq!(subarray, [2]), // typeof(subarray) == &[i32; 1]
  [5, ref subarray @ ..] => has_type::<&[i32; 2]>(subarray), // typeof(subarray) == &[i32; 2]
  [ref subarray @ .., 6] => has_type::<&[i32, 2]>(subarray), // typeof(subarray) == &[i32; 2]
  [x, .., y] => has_type::<&i32>(x),
  [..] => {},
}
match &mut v {
  [1, subarray @ .., 3] => assert_eq!(subarray, [2]), // typeof(subarray) == &mut [i32; 1]
  [5, subarray @ ..] => has_type::<&mut [i32; 2]>(subarray), // typeof(subarray) == &mut [i32; 2]
  [subarray @ .., 6] => has_type::<&mut [i32, 2]>(subarray), // typeof(subarray) == &mut [i32; 2]
  [x, .., y] => has_type::<&mut i32>(x),
  [..] => {},
}
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

`..` 可作為模式片段（pattern fragment），用於配對子切片和子陣列。

此片段的語法為：
```
SUBSLICE = .. | BINDING @ ..
BINDING = ref? mut? IDENT
```

子切片片段以與 `..` 片段融入穩定元組模式語法相同的方式，融入完整的子切片語法（關於允許的子切片數量、尾隨逗號等）。

`@` 可用於將 `..` 的結果綁定到一個識別符。

`..` 被視為「非參考模式（non-reference-pattern）」，用於決定預設綁定模式（default-binding-modes），因此當用於配對切片或陣列的參考（reference）或可變參考（mutable reference）的子段時，會將綁定模式轉換為 by-`ref` 或 by-`ref mut`。

當用於配對非參考切片（`[u8]`）時，`x @ ..` 會嘗試按值（by-value）綁定，這將因從非複製（non-copy）型別 `[u8]` 移動而失敗。

`..` 不是完整的模式語法，而是切片、元組和元組結構體模式語法的一部分。特別是，`..` 不被 `pat` 巨集配對器（macro matcher）所接受。`BINDING @ ..` 也不是完整的模式語法，而是切片模式語法的一部分，因此同樣不被 `pat` 巨集配對器接受。

## 缺點
[drawbacks]: #drawbacks

目前未知。

## 理由與替代方案
[alternatives]: #alternatives

可以有從 `..` 衍生的更複雜語法，它們使用額外的符號來避免與範圍（range）的歧義，例如
[`..PAT..`](https://github.com/rust-lang/rust/issues/23121#issuecomment-301485132)、或
[`.. @ PAT`](https://github.com/rust-lang/rust/issues/23121#issuecomment-280920062)、或
[`PAT @ ..`](https://github.com/rust-lang/rust/issues/23121#issuecomment-280906823)，或其他類似的替代方案。
我們拒絕這些語法，因為它們只在使用尚不存在的功能的人為案例中帶來好處，而在一般情況下只會增加符號噪音。

更激進的語法變更無法保持與 `..` 的一致性，例如
[`[1, 2, 3, 4] ++ ref v`](https://github.com/rust-lang/rust/issues/23121#issuecomment-289220169)。

### `..PAT` 或 `PAT..`

如果 `..` 以「配對子切片（`>=0` 個元素）並忽略它」的意義使用，那麼合理地預期「配對子切片到一個模式」的語法應該是 `..` 的某種變體。
最簡單的兩種變體是 `..PAT` 和 `PAT..`。

#### 歧義

問題在於這些語法與半開放範圍 `..END` 和 `BEGIN..` 以及完整範圍 `..` 存在歧義。
準確地說，此類範圍目前在模式中不被支援，但未來可能會被支援。

語法上的歧義本身並不是壞事。我們每天都在 `a + b * c` 這樣的運算式中見到它。重要的是預設情況下能合理地消除歧義，並在預設消歧結果不正確時有辦法以另一種方式對運算元進行分組。
在切片模式的情況下，子切片解釋似乎更有可能，所以我們可以將其作為預設值。
目前對在模式中實作半開放範圍的需求非常少
（參見 https://github.com/rust-lang/rfcs/issues/947），但如果未來實作了它們，它們也將能夠在切片模式中使用，但可能需要使用最近實作的
[括號模式](https://github.com/rust-lang/rust/pull/48500)（`[a, (..end)]`）進行明確分組，或明確寫出起始邊界（`[a, 0 .. end]`）。
我們也可以做出*一些*消歧努力，例如，將 `..LITERAL` 解釋為範圍，因為 `LITERAL` 永遠無法配對子切片。時間會告訴我們這樣的努力是否必要。

如果/當半開放範圍在模式中被支援時，為了更好的未來相容性，我們可以決定在元組和元組結構體中也保留 `..PAT` 作為「列表的剩餘部分」，並避免在這些位置將其解釋為範圍模式。

請注意，與無界範圍在運算式中使用（`..`）的歧義，已經存在於變體 `Variant(..)` 和元組 `(a, b, ..)` 模式中，但 `..` 語法在模式中以範圍意義使用的可能性不大，因為它複製了萬用字元模式 `_` 的功能。

### `..PAT` 與 `PAT..` 的比較

Rust 最初使用語法 `..PAT` 作為子切片模式。
2014 年，語法由 [RFC 202](https://github.com/rust-lang/rfcs/pull/202) 更改為 `PAT..`。
該 RFC 在合併前幾乎沒有討論，其動機也已不再相關，因為陣列現在使用 `[T; N]` 語法，而非舊 Rust 中使用的 `[T, ..N]`。

本 RFC 最初提議切換回 `..PAT`。
切換的一些理由是：
- 與運算式的對稱性。
模式背後的一般思想之一是，用模式解構的語法與用運算式構造的語法相同（如果可能的話）。
在運算式中，我們已經有了「列表的剩餘部分」意義的東西——結構體運算式中的函數式記錄更新（functional record update）`S { field1, field2, ..remaining_fields }`。
現在我們可以在模式中使用 `S { field1, field1, .. }`，但無法將剩餘欄位作為一個整體綁定（例如，通過即時建立新的結構體型別）。可以想像，在 Rust 2030 中我們會有這樣的能力，並且合理地預期它使用與運算式對稱的語法 `..remaining_fields`。切片模式與之保持一致將是有益的。
拋開推測，即使結構體運算式中的 `..remaining_fields` 和切片模式中的 `..subslice` 並非完全相同的東西，它們也足夠相似，值得已然保持對稱。
- 簡單的消歧。
當我們解析切片模式並看到 `..` 時，我們立即知道它是一個子切片，並可以將後續符號解析為模式（除非它們是 `,` 或 `]`，那麼它只是 `..`，不附帶模式）。
使用 `PAT..` 時，我們需要先消耗模式，但該模式可能是一個 `RANGE_BEGIN..` 範圍模式，這意味著我們消耗了太多，需要以某種方式重新解釋已解析的符號。這可能可以做到，但這是我們希望盡可能避免的麻煩。

本 RFC 不再包含添加 `..PAT` 或 `PAT..` 的內容。
目前提議的變更是對模式的最小化添加（切片的 `..`），其已以其他形式存在（例如元組），並且可以很好地推廣到對子元組的模式配對，例如 `let (a, b @ .., c) = (1, 2, 3, 4);`。

此外，`@` 與切片配對中允許的模式型別（僅識別符）更為一致，而 `PAT..`/`..PAT` 則暗示能夠編寫例如 `..(1, x)` 或 `..SomeStruct { x }` 之類的子模式，這是不可能的，因為所產生的綁定變數不構成切片（因為它們分散在記憶體中）。

## 先前技術
[prior-art]: #prior-art

其他一些語言，如 Haskell（`first_elem : rest_of_the_list`）、Scala 或 F#（`first_elem :: rest_of_the_list`）具有列表/陣列模式，但它們的語法選擇與 Rust 的一般風格相當不同。

模式中的「列表的剩餘部分」曾在
[RFC 1492](https://github.com/rust-lang/rfcs/pull/1492) 中討論過。

## 未解決的問題
[unresolved]: #unresolved-questions

目前未知。

## 未來可能性
[future-possibilities]: #future-possibilities

將 `..` 轉變為在任何模式位置（包括巨集中的 `pat` 配對器）在語法上被接受的完整模式語法，但在切片和元組模式之外在語義上被拒絕。
