> 本文為 [RFC 1492](https://rust-lang.github.io/rfcs/1492-dotdot-in-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: dotdot_in_patterns
- Start Date: 2016-02-06
- RFC PR: [rust-lang/rfcs#1492](https://github.com/rust-lang/rfcs/pull/1492)
- Rust Issue: [rust-lang/rust#33627](https://github.com/rust-lang/rust/issues/33627)

## 摘要
[summary]: #summary

允許在更多情境中使用 `..` 模式片段。

## 動機
[motivation]: #motivation

模式片段 `..` 可在某些模式中用來表示列表情境中的多個元素。然而，在這類情境中使用時並非總能編譯成功。人們可能期望能夠用 `V(x, ..)` 或 `V(.., z)` 這樣的模式來配對 `V(u8, u8, u8)` 這類 tuple 變體，但編譯器目前在接受非常類似的 `V(..)` 的同時，卻拒絕了這類模式。

本 RFC 旨在「完善」此功能，使其在所有可能的列表情境中都能正常運作，讓語言更加便利且一致。

## 詳細設計
[design]: #detailed-design

讓我們列出語言中目前所有包含子模式列表的模式：

```
// 結構體模式。
S { field1, field2, ..., fieldN }

// Tuple 結構體模式。
S(field1, field2, ..., fieldN)

// Tuple 模式。
(field1, field2, ..., fieldN)

// 切片模式。
[elem1, elem2, ..., elemN]
```
在上述所有模式中，除結構體模式外，欄位/元素的位置都是有意義的。

現在列出目前允許使用 `..` 模式片段的所有情境：
```
// 結構體模式，最後一個位置。
S { subpat1, subpat2, .. }

// Tuple 結構體模式，最後且唯一的位置，不允許額外的子模式。
S(..)

// 切片模式，最後一個位置。
[subpat1, subpat2, ..]
// 切片模式，第一個位置。
[.., subpatN-1, subpatN]
// 切片模式，任何其他位置。
[subpat1, .., subpatN]
// 切片模式，以上任一情況加上子切片綁定。
// （此綁定實際上並非綁定，而是另一個綁定到子列表的模式，但這對我們的討論並不重要。）
[subpat1, binding.., subpatN]
```
顯然有些情境遺漏了，讓我們填補這些缺失的部分。

```
// 結構體模式，最後一個位置。
S { subpat1, subpat2, .. }
// **不提議**：結構體模式，任意位置。
// 由於命名結構體的欄位不具位置性，將 `..` 放在約定位置（最後一個）以外的地方，
// 或放在子列表綁定中，本質上沒有意義，
// 因此我們不提議擴展結構體模式。
S { subpat1, .., subpatN }
// **不提議**：帶綁定的結構體模式
S { subpat1, binding.., subpatN }

// Tuple 結構體模式，最後且唯一的位置，不允許額外的子模式。
S(..)
// **新增**：Tuple 結構體模式，任意位置。
S(subpat1, subpat2, ..)
S(.., subpatN-1, subpatN)
S(subpat1, .., subpatN)
// **不提議**：帶綁定的結構體模式
S(subpat1, binding.., subpatN)

// **新增**：Tuple 模式，任意位置。
(subpat1, subpat2, ..)
(.., subpatN-1, subpatN)
(subpat1, .., subpatN)
// **不提議**：帶綁定的 Tuple 模式
(subpat1, binding.., subpatN)
```

本 RFC 不涵蓋切片模式，但以下提供語法供參考：

```
// 切片模式，最後一個位置。
[subpat1, subpat2, ..]
// 切片模式，第一個位置。
[.., subpatN-1, subpatN]
// 切片模式，任何其他位置。
[subpat1, .., subpatN]
// 切片模式，以上任一情況加上子切片綁定。
// 允許 ref 綁定，切片和子切片的記憶體佈局始終相容。
[subpat1, binding.., subpatN]
```

與現有的切片模式和結構體模式類比，`..` 在最後一個位置後不允許加上尾隨逗號。

本 RFC 並非至關重要，可以分階段推出，例如先推出裸 `..`，之後再推出帶子列表綁定的 `..`。

## 缺點
[drawbacks]: #drawbacks

無。

## 替代方案
[alternatives]: #alternatives

完全不允許在 tuple 和 tuple 結構體中使用子列表綁定。

## 未解決問題
[unresolved]: #unresolved-questions

子列表綁定語法與可能的獨佔範圍模式 `begin .. end`/`begin..`/`..end` 存在衝突。此問題在切片模式中已存在，必須獨立於 `..` 的擴展來解決。本 RFC 僅沿用切片模式已有的相同語法。
