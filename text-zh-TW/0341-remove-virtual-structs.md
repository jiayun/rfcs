> 本文為 [RFC 0341](https://rust-lang.github.io/rfcs/0341-remove-virtual-structs.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-09-30
- RFC PR：[rust-lang/rfcs#341](https://github.com/rust-lang/rfcs/pull/341)
- Rust Issue：[rust-lang/rust#17861](https://github.com/rust-lang/rust/issues/17861)

## 摘要

移除目前受 feature gate 限制的「virtual struct」（又稱 struct 繼承）功能。

## 動機

Virtual struct 是在 RFC 流程建立之前，作為實驗性功能加入的，用於在定義新 struct 時繼承另一個 struct 的欄位。

該功能自引入以來一直處於 feature gate 之後。

移除此功能的理由如下：

1. 此功能很可能會被更通用的機制取代，以滿足處理 DOM、AST 等階層結構的需求。相關近期討論請參閱[此篇文章](http://discuss.rust-lang.org/t/summary-of-efficient-inheritance-rfcs/494/43)。

2. 實作存在一些 bug 且不完整，且該功能缺乏完善的文件。

3. 儘管它受 feature gate 限制，保留此功能仍然是一項維護負擔。

## 詳細設計

移除 virtual struct 的實作與 feature gate。

保留 `virtual` 關鍵字作為保留字，以供未來可能使用。

## 缺點

語言將不再提供任何內建機制來避免 struct 欄位的重複。在加入更通用的機制之前，巨集（macro）提供了合理的替代方案。

## 未解決的問題

目前沒有已知的未解決問題。
