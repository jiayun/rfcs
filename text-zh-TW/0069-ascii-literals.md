> 本文為 [RFC 0069](https://rust-lang.github.io/rfcs/0069-ascii-literals.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-05-05
- RFC PR: [rust-lang/rfcs#69](https://github.com/rust-lang/rfcs/pull/69)
- Rust Issue: [rust-lang/rust#14646](https://github.com/rust-lang/rust/issues/14646)

## 摘要

在語言中加入 ASCII 位元組字面值與 ASCII 位元組字串字面值，
類似現有的（Unicode）字元與字串字面值。
在 RFC 流程建立之前，此議題曾在 [#4334](https://github.com/mozilla/rust/issues/4334) 中討論過。


## 動機

處理文字的程式通常應使用 Unicode，在 Rust 中以 `str` 和 `char` 型別表示。
然而在某些情況下，程式可能需要處理整體上無法解讀為 Unicode 的位元組，
但其中仍包含相容 ASCII 的部分。

例如，HTTP 協定最初定義為 Latin-1，
但在實際使用中，同一個請求或回應的不同部分可能使用不同的編碼。
PDF 檔案格式主要是 ASCII，
但也可以包含 UTF-16 字串和原始二進位資料。

Python 至少有先例，它同時支援 Unicode 字串與位元組字串。


## 缺點

語言會變得稍微複雜，
不過這些複雜度應僅限於解析器。


## 詳細設計

使用[參考手冊](http://static.rust-lang.org/doc/master/rust.html#character-and-string-literals)中的術語：

擴充運算式與模式的語法，加入型別為 `u8` 的位元組字面值，
以及型別為 `&'static [u8]`（或 DST 之後的 `[u8]`）的位元組字串字面值。
它們與現有的字元和字串字面值相同，但有以下差異：

* 前綴為 `b`（代表「binary」，即二進位），以與字元字面值區別。
  這類似於原始字串的 `r` 前綴。
* 字面值主體中未跳脫的碼點必須在 ASCII 範圍內：U+0000 到 U+007F。
* 不允許使用 `'\x5c' 'u' hex_digit 4` 和 `'\x5c' 'U' hex_digit 8` 跳脫序列。
* `'\x5c' 'x' hex_digit 2` 跳脫序列表示單一位元組而非碼點。
  （這是表示非 ASCII 位元組的唯一方式。）

範例：`b'A' == 65u8`、`b'\t' == 9u8`、`b'\xFF' == 0xFFu8`、
`b"A\t\xFF" == [65u8, 9, 0xFF]`

假設 `buffer` 的型別為 `&[u8]`
```rust
match buffer[i] {
    b'a' .. b'z' => { /* ... */ }
    c => { /* ... */ }
}
```


## 替代方案

維持現狀：模式必須使用數值字面值表示 ASCII 值，
或（對單一位元組而非位元組字串）轉型為 char

```rust
match buffer[i] {
    c @ 0x61 .. 0x7A => { /* ... */ }
    c => { /* ... */ }
}
match buffer[i] as char {
    // `c` 的型別是錯誤的！
    c @ 'a' .. 'z' => { /* ... */ }
    c => { /* ... */ }
}
```

另一個選項是修改語法，使巨集（例如
[`bytes!()`](http://static.rust-lang.org/doc/master/std/macros/builtin/macro.bytes.html)）
可以在模式中使用，並新增 `byte!()` 巨集：

```rust
match buffer[i] {
    c @ byte!('a') .. byte!('z') => { /* ... */ }
    c => { /* ... */ }
}q
```

此 RFC 是為了使語法與 Python 對齊，
但也可能有許多變體，例如使用不同的前綴（也許用 `a` 代表 ASCII），
或改用後綴（也許像整數字面值一樣使用 `u8`）。

語法中的碼點可以編碼為 UTF-8，
而非對應到相同數值的位元組，
但在處理位元組時假設 UTF-8 並不總是適當的。

另見 [#4334](https://github.com/mozilla/rust/issues/4334) 中的先前討論。


## 未解決的問題

是否應該有「原始位元組字串」字面值？
例如 `pdf_file.write(rb"<< /Title (FizzBuzz \(Part one\)) >>")`

是否應該禁止控制字元（U+0000 到 U+001F）出現在語法中？
這應該在所有種類的字面值中保持一致。

是否應該移除 `bytes!()` 巨集，改用此功能取代？
