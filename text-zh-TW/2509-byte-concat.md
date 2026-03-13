> 本文為 [RFC 2509](https://rust-lang.github.io/rfcs/2509-byte-concat.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：concat_bytes
- 開始日期：2018-07-31
- RFC PR：[#2509](https://github.com/rust-lang/rfcs/pull/2509)
- Rust Issue：[#87555](https://github.com/rust-lang/rust/issues/87555)

## 摘要
[summary]: #summary

新增一個巨集 `concat_bytes!()`，用於將位元組序列串接成一個 `u8` 陣列，就像 `concat!()` 目前對 `str` 字面值所做的那樣。

## 動機
[motivation]: #motivation

`concat!()` 可以方便地在編譯期從 `str`、`bool`、數值和 `char` 字面值建立 `str` 字面值。本 RFC 為 `[u8]` 而非 `str` 新增了等效的功能。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

`concat_bytes!()` 巨集將字面值串接為一個位元組字串字面值（型別為 `&[u8; N]` 的運算式）。支援以下字面值型別作為輸入：

- 位元組字串字面值（`b"..."`）
- 位元組字面值（`b'b'`）
- 數值陣列字面值——如果任何字面值超出 `u8` 範圍，將會產生編譯期錯誤：

  ```
  error: cannot concatenate a non-`u8` literal in a byte string literal
    --> $FILE:XX:YY
     |
  XX |     concat_bytes!([300, 1, 2, 256], b"val");
     |                    ^^^        ^^^ this value is larger than `255`
     |                    |
     |                    this value is larger than `255`
  ```

例如，`concat_bytes!(42, b"va", b'l', [1, 2])` 會求值為 `[42, 118, 97, 108, 1, 2]`。

## 缺點
[drawbacks]: #drawbacks

目前沒有已知的缺點。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

可以改為修改 `concat!` 使其有時產生位元組字面值而非字串字面值，就像本 RFC 之前的版本所提議的那樣。但這會使得確保正確的輸出型別變得困難——使用者必須使用像是加入虛擬的 `b""` 參數這樣的技巧來強制輸出位元組字面值。

本 RFC 的早期版本曾提議支援陣列外的整數字面值，但該提議被否決了，因為這會使 `byte_concat!(123, b"\n")` 的輸出與等效的 `concat!` 呼叫不一致。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 是否應該支援額外的字面值型別？位元組字串字面值基本上與位元組切片參考相同，因此支援它們可能也是合理的（除了 `[0, 1, 2]` 外也支援 `&[0, 1, 2]`）。
- 如何處理字串和字元字面值？可以支援將其底層 UTF-8 表示進行串接，或是直接拒絕。
