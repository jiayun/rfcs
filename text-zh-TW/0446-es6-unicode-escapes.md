> 本文為 [RFC 0446](https://rust-lang.github.io/rfcs/0446-es6-unicode-escapes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-05
- RFC PR: [rust-lang/rfcs#446](https://github.com/rust-lang/rfcs/pull/446)
- Rust Issue: [rust-lang/rust#19739](https://github.com/rust-lang/rust/issues/19739)

## 摘要

移除 `\u203D` 與 `\U0001F4A9` 這兩種 Unicode 字串跳脫語法，並改以
[ECMAScript 6 風格](https://mathiasbynens.be/notes/javascript-escapes#unicode-code-point)
的 `\u{1F4A9}` 跳脫語法取而代之。

## 動機

`\u` 後接四個十六進位數字的語法，源自 Unicode 仍為 16 位元編碼、只涵蓋到 U+FFFF 的年代。
當 Unicode 擴充至 U+10FFFF 時，`\U` 後接八個十六進位數字的語法被當作權宜之計加入，
但四位數或八位數在現今看來都顯得沒有特別的意義。

兩種語法含義相同，卻只適用於不同的數值範圍，這樣的設計既不一致又顯得任意。
本提案將兩者統一成一種語法，且此語法在 ECMAScript（即 JavaScript）中已有先例。

## 詳細設計

就 [The Rust Reference](http://doc.rust-lang.org/reference.html#character-and-string-literals)
中的語法而言，將：

```
unicode_escape : 'u' hex_digit 4
               | 'U' hex_digit 8 ;
```

替換為：

```
unicode_escape : 'u' '{' hex_digit+ 6 '}'
```

也就是說，`\u{` 後接一到六個十六進位數字，再以 `}` 結尾。

其餘行為則保持不變。

### 遷移策略

為了能從舊有的 `\uDDDD` 與 `\UDDDDDDDD` 語法平穩過渡到新的 `\u{DDDDD}` 語法，
此功能應分階段導入：

* 第一階段：新增對 `\u{DDDDD}` 新語法的支援，同時保留對 `\uDDDD` 與 `\UDDDDDDDD` 的既有支援。

* 第二階段：對出現 `\uDDDD` 與 `\UDDDDDDDD` 的地方發出警告，並將所有函式庫程式碼改用 `\u{DDDDD}` 新語法。

* 第三階段：完全移除舊語法的支援（最好在不同於第二階段加入警告的發行版本中進行）。

## 缺點

* 這是一個破壞性變更，手動更新程式碼相當繁瑣。
  不過，此更新非常機械化，我們可以提供腳本來自動化處理。
* 格式化樣板已使用大括號。
  同一個字串中出現多對含義截然不同的大括號，可能會造成困惑：
  `format!("\u{e8}_{e8}", e8 = "é")` 的結果會是 `"è_é"`。
  不過，覆寫字元的用法是有先例的：
  `\` 在 Rust 詞法分析器的字串處理和正規表達式中，都可以作為跳脫序列的起始字元。

## 替代方案

* 維持現狀：不更改跳脫語法。
* 新增 `\u{…}` 新語法，同時保留現有的 `\u` 與 `\U` 語法。
  ES 6 就是這樣做的，但那只是為了維持與 ES 5 的相容性。
  我們在 1.0 之前並沒有這樣的限制。

## 未解決的問題

目前尚無。
