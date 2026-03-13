> 本文為 [RFC 2226](https://rust-lang.github.io/rfcs/2226-fmt-debug-hex.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: fmt-debug-hex
- Start Date: 2017-11-24
- RFC PR: [rust-lang/rfcs#2226](https://github.com/rust-lang/rfcs/pull/2226)
- Rust Issue: [rust-lang/rust#48584](https://github.com/rust-lang/rust/issues/48584)

## 摘要
[summary]: #summary

新增支援在 `fmt::Debug` 特徵中將整數格式化為十六進位，包括整數出現在較大型別內部的情況。

```rust
println!("{:02X?}", b"AZaz\0")
```
```
[41, 5A, 61, 7A, 00]
```

## 動機
[motivation]: #motivation

有時候組成整數的位元比其純數值更具意義。例如，以 `u32` 編碼、每通道 8 位元的 RGBA 顏色，以 `00CC44FF` 顯示比 `13387007` 更易理解。

`std::fmt::UpperHex` 和 `std::fmt::LowerHex` 特徵透過格式化字串中的 `{:X}` 和 `{:x}` 提供十六進位格式化，但它們只為純整數型別實作，並未為切片等可能包含整數的其他型別實作。

`std::fmt::Debug` 特徵（搭配 `{:?}` 使用）的設計目的是以「面向程式設計師的除錯情境」進行格式化。它可以被派生（derive），且對大多數型別而言建議這樣做。

本 RFC 提議補足以下組合中缺失的部分：

* 主要面向終端使用者的輸出（`Display`）v.s. 面向程式設計師的輸出（`Debug`）
* 以十進位顯示數字 v.s. 以十六進位顯示數字

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

在 `format!` 和 `println!` 等巨集的格式化字串中，用於選擇小寫或大寫十六進位的格式化參數 `x` 或 `X`，現在可以與選擇 `Debug` 特徵的 `?` 組合使用。

例如，`format!("{:X?}", [65280].first())` 回傳 `Some(FF00)`。

這也可以與其他格式化參數組合。例如，`format!("{:02X?}", b"AZaz\0")` 會將每個位元組補零至兩位十六進位數字，並回傳 `[41, 5A, 61, 7A, 00]`。

回傳 `Vec<u32>` 的 API 可以像這樣測試：

```rust
let return_value = foo(bar);
let expected = &[ /* ... */ ][..];
assert!(return_value == expected, "{:08X?} != {:08X?}", return_value, expected);
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 格式化字串

格式化字串的語法[以文法規格說明](https://doc.rust-lang.org/std/fmt/#syntax)，目前如下：

```
format_string := <text> [ maybe-format <text> ] *
maybe-format := '{' '{' | '}' '}' | <format>
format := '{' [ argument ] [ ':' format_spec ] '}'
argument := integer | identifier

format_spec := [[fill]align][sign]['#']['0'][width]['.' precision][type]
fill := character
align := '<' | '^' | '>'
sign := '+' | '-'
width := count
precision := count | '*'
type := identifier | ''
count := parameter | integer
parameter := argument '$'
```

本 RFC 在 *type* 之前新增一個選用的 *radix*（基數）：

```
format_spec := [[fill]align][sign]['#']['0'][width]['.' precision][radix][type]
radix: 'x' | 'X'
```

### `Formatter` API

請注意，`x` 和 `X` 已是合法的 *type*。它們只有在 type 為 `?` 時才會被解釋為基數，因為將它們與其他 type 組合並無意義。

此基數透過 `std::fmt::Formatter` 的兩個額外方法間接公開：

```rust
impl<'a> Formatter<'a> {
    // ...

    /// 根據基數與型別：16、10、8 或 2。
    ///
    /// 這在 `Debug` 的實作中最為有用，
    /// 因為特徵本身並不隱含基數。
    fn number_radix(&self) -> u32

    /// 對 `X` 或 `E` 回傳 true
    ///
    /// 這在 `Debug` 的實作中最為有用，
    /// 因為特徵本身並不隱含大小寫。
    fn number_uppercase(&self) -> bool
}
```

雖然基數與型別在格式化字串文法中是分開的，但在這個新 API 中它們被刻意合併處理。

### `Debug` 實作

原始整數型別 `{u,i}{8,16,32,64,128,size}` 的 `Debug` 實作被修改為：根據 `formatter.number_radix()` 和 `formatter.number_uppercase()` 的值，改為委派給 `LowerHex` 或 `UpperHex`，而非 `Display`。*alternate* `#` 旗標會被忽略，因為它對於 `Debug` 已有另外的含義：`0x` 前綴*不會*被加入。

自 Rust 1.22 起，使用 `Formatter::debug_*` 方法的實作在格式化鍵值/元素時不會轉發 *width* 等格式化參數。讓這些參數能被正確轉發，對本 RFC 的實用性至關重要。此問題已由 [PR #46233](https://github.com/rust-lang/rust/pull/46233) 修正。

## 缺點
[drawbacks]: #drawbacks

`Debug` 特徵中的十六進位旗標，表面上與 `LowerHex` 和 `UpperHex` 特徵重複。若這些特徵尚未穩定，我們或許可以考慮更統一的設計。

## 理由與替代方案
[alternatives]: #alternatives

實作 `LowerHex` 和 `UpperHex` 曾在 [PR #44751](https://github.com/rust-lang/rust/pull/44751) 中被提議並遭到拒絕。

現狀是：原本可以寫成單行的除錯或測試程式碼，必須透過手動實作 `Debug` 和/或串接多個字串格式化運算式的結果來完成。

## 未解決的問題
[unresolved]: #unresolved-questions

* 是否應擴展至八進位和二進位（即 `{:o?}` 和 `{:b?}`）？其他格式化型別／特徵是否也應如此？
* 新 `Formatter` API 的詳細設計
