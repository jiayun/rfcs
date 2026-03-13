> 本文為 [RFC 3349](https://rust-lang.github.io/rfcs/3349-mixed-utf8-literals.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `mixed_utf8_literals`
- Start Date: 2022-11-15
- RFC PR: [rust-lang/rfcs#3349](https://github.com/rust-lang/rfcs/pull/3349)
- Tracking Issue: [rust-lang/rust#116907](https://github.com/rust-lang/rust/issues/116907)

## 摘要
[summary]: #summary

放寬對字串、字元、位元組字串及位元組字面值中允許使用的字元與跳脫碼的限制。

最重要的是，這意味著我們在 `"…"` 和 `b"…"` 字面值中接受完全相同的字元與跳脫碼。也就是說：

- 允許在位元組字串字面值中使用 Unicode 字元，包括 `\u{…}` 跳脫碼，並以 UTF-8 編碼。例如 `b"hello\xff我叫\u{1F980}"`
- 同時允許在一般字串字面值中使用非 ASCII 的 `\x…` 跳脫碼，只要它們是有效的 UTF-8。例如 `"\xf0\x9f\xa6\x80"`

## 動機
[motivation]: #motivation

位元組字串（`[u8]`）在語義上是一般（UTF-8）字串（`str`）的嚴格超集，但 Rust 的位元組字串字面值目前並非一般字串字面值的超集：它們拒絕非 ASCII 字元和 `\u{…}` 跳脫碼。

```
error: non-ASCII character in byte constant
 --> src/main.rs:2:16
  |
2 |     b"hello\xff你\u{597d}"
  |                ^^ byte constant must be ASCII
  |

error: unicode escape in byte string
 --> src/main.rs:2:17
  |
2 |     b"hello\xff你\u{597d}"
  |                  ^^^^^^^^ unicode escape in byte string
  |
```

這在處理「約定為 UTF-8」的字串時可能令人困擾，例如使用熱門的 [`bstr` crate](https://docs.rs/bstr/latest/bstr/)。舉例來說，目前沒有方便的方式來撰寫像 `b"hello\xff你好"` 這樣的字面值。

允許在兩種字串字面值中使用所有字元和所有已知跳脫碼，能降低語言的複雜度。我們將不再需要針對[不同字面值類型使用不同的跳脫碼](https://doc.rust-lang.org/reference/tokens.html#characters-and-strings)，只需要求一般字串字面值必須是有效的 UTF-8 即可。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

一般字串字面值（`""` 和 `r""`）必須是有效的 UTF-8。例如，有效的字串有 `"abc"`、`"🦀"`、`"\u{1F980}"` 和 `"\xf0\x9f\xa6\x80"`。然而 `"\xff"` 是無效的，因為它不是有效的 UTF-8。

位元組字串字面值（`b""` 和 `br""`）可以包含非 ASCII 字元和 Unicode 跳脫碼（`\u{…}`），這些內容將以 UTF-8 編碼儲存。

`char` 型別不儲存 UTF-8，因此雖然 `'\u{1F980}'` 是有效的，但嘗試以 UTF-8 方式編碼為 `'\xf0\x9f\xa6\x80'` 則不被接受。在字元字面值（`''`）中，`\x` 只能用於 0 到 0x7F 之間的值。

同樣地，在位元組字面值（`b''`）中，`\u` 只能用於 0 到 0x7F 之間的值，因為只有這些碼位能無歧義地以單一位元組表示。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

[Rust Reference 中的「字元與字串」章節](https://doc.rust-lang.org/reference/tokens.html#characters-and-strings)更新為以下表格：

|                 | 範例        | 字元        | 跳脫碼                    | 驗證                     |
|-----------------|-------------|-------------|---------------------------|--------------------------|
| 字元            | 'H'         | 全部 Unicode | ASCII、Unicode            | 有效的 Unicode 碼位      |
| 字串            | "hello"     | 全部 Unicode | ASCII、高位元組、Unicode  | 有效的 UTF-8             |
| 原始字串        | r#"hello"#  | 全部 Unicode | -                         | 有效的 UTF-8             |
| 位元組          | b'H'        | 全部 ASCII  | ASCII、高位元組           | -                        |
| 位元組字串      | b"hello"    | 全部 Unicode | ASCII、高位元組、Unicode  | -                        |
| 原始位元組字串  | br#"hello"# | 全部 Unicode | -                         | -                        |

跳脫碼的定義如下：

- ASCII：`\'`、`\"`、`\n`、`\r`、`\t`、`\\`、`\0`、`\u{0}` 到 `\u{7F}`、`\x00` 到 `\x7F`
- Unicode：`\u{80}` 及以上。
- 高位元組：`\x80` 到 `\xFF`

與之前相比，語法分析器應開始接受：
- `b""` 和 `br""` 字面值中的 Unicode 字元（將以 UTF-8 編碼），
- `""` 字面值中的所有 `\x` 跳脫碼，
- `b""` 字面值中的所有 `\u` 跳脫碼（將以 UTF-8 編碼），以及
- `b''` 字面值中的 ASCII `\u` 跳脫碼。

一般字串字面值（`""`）之後會檢查是否為有效的 UTF-8（在語法分析期間或之後的某個時間點，詳見未來可能性）。

## 缺點
[drawbacks]: #drawbacks

使用者可能會不小心寫成 `\xf0` 而非 `\u{f0}`。然而，對於一般字串字面值來說，這在幾乎所有情況下都會導致錯誤，因為單獨使用 `\xf0` 並不是有效的 UTF-8。

## 替代方案
[alternatives]: #alternatives

- 只擴展 `b""`（即接受 `b"🦀"`），但仍不接受一般字串字面值中的非 ASCII `\x`（即繼續拒絕 `"\xf0\x9f\xa6\x80"`）。

- 穩定化 `concat_bytes!()` 並要求將 `"hello\xff你好"` 改寫為 `concat_bytes!(b"hello\xff", "你好")`（假設我們擴展該巨集以接受位元組字串字面值與一般字串字面值的混合）。

## 先前技術
[prior-art]: #prior-art

- C 和 C++ 的做法相同（假設使用 UTF-8 字元集）。
- [The `bstr` crate](https://docs.rs/bstr/latest/bstr/)
- Python 和 Javascript 的做法不同：`\xff` 意味著 `\u{ff}`，因為它們的字串行為類似 UTF-32 或 UTF-16 而非 UTF-8（另外，Python 的位元組字串將 `\u` 視為 `'\\', 'u'` 兩個字元，不會產生任何警告或錯誤）。

## 未解決問題
[unresolved-questions]: #unresolved-questions

- `concat!("\xf0\x9f", "\xa6\x80")` 應該可以運作嗎？（各個字串字面值本身並非有效的 UTF-8，但拼接之後就是有效的 UTF-8。）

  （我不在意。我想我們應該採用最容易實作的方式。）

## 未來可能性
[future-possibilities]: #future-possibilities

- 將 UTF-8 驗證推遲到更晚的階段，使得巨集可以接受含有無效 UTF-8 的字面值。例如 `cstr!("\xff")`。

  - 如果這樣做，我們也可以決定接受所有跳脫碼，甚至未知的跳脫碼，以允許像 `some_macro!("\a\b\c")` 這樣的寫法（語法分析器只需要識別 `\"`）。

- 更新 `concat!()` 巨集以接受 `b""` 字串，並且不再隱式地將整數轉換為字串，使得 `concat!(b"", $x, b"\0")` 變得可用（這需要透過 edition 來完成）。
