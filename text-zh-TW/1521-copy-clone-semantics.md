> 本文為 [RFC 1521](https://rust-lang.github.io/rfcs/1521-copy-clone-semantics.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2016-03-01
- RFC PR: [rust-lang/rfcs#1521](https://github.com/rust-lang/rfcs/pull/1521)
- Rust Issue: [rust-lang/rust#33416](https://github.com/rust-lang/rust/issues/33416)

## 摘要
[summary]: #summary

隨著特化（specialization）即將到來，我們需要討論 `<T as Clone>::clone() where T: Copy` 的語意。

一般來說，Rust 有一個不成文的規則：對一個 `Copy` 型別進行 `clone` 等同於對該型別進行 `memcpy`；然而，這個事實並沒有被記錄在任何地方。這個事實應該被寫在 `Clone` trait 的文件中，就像 `T: Eq` 應該實作 `a == b == c == a` 規則一樣。

## 動機
[motivation]: #motivation

目前，`Vec::clone()` 的實作方式是建立一個新的 `Vec`，然後將所有元素從舊的逐一 clone 到新的。這在除錯模式下很慢，而且不一定總是能被最佳化（雖然通常會被最佳化）。特化將允許我們在 `T: Copy` 的情況下，直接將舊 `Vec` 的值 `memcpy` 到新 `Vec`。然而，如果我們不明確指定這一點，我們將無法這樣做，而是只能逐一遍歷每個值。

`Clone::clone == ptr::read for T: Copy` 一直是既定的意圖；參見 [issue #23790][issue-copy]：「讓 `Clone` 成為 `Copy` 的 supertrait 確實很合理——`Copy` 是 `Clone` 的一種精煉，基本上 `memcpy` 就足夠了。」這個想法在接受 [rfc #0839][rfc-extend] 時也是隱含的，其中「因為 `Copy: Clone`，未來如果需求足夠高，向上升級為 `Clone` 將是向後相容的。」

## 詳細設計
[design]: #detailed-design

指定當 `T: Copy, t: &T` 時，`<T as Clone>::clone(t)` 應等同於 `ptr::read(t)`。不遵守此規定的實作*不應*導致未定義行為；`Clone` 不是一個 `unsafe trait`。

同時在 `Clone` trait 的文件中加入類似以下的句子：

「如果 `T: Copy`、`x: T` 且 `y: &T`，則 `let x = y.clone();` 等同於 `let x = *y;`。手動實作必須小心維護這個性質。」

## 缺點
[drawbacks]: #drawbacks

嚴格來說這是一個破壞性變更，不過它破壞的是本來就不正確的程式碼。

## 替代方案
[alternatives]: #alternatives

替代方案是，針對我們想要以這種方式特化的每個型別和函式，分別記錄這一點。這就是我們在 `clone_from_slice` 上最初採取的做法。

## 未解決的問題
[unresolved]: #unresolved-questions

確切的措辭應該是什麼。

[issue-copy]: https://github.com/rust-lang/rust/issues/23790
[rfc-extend]: https://github.com/rust-lang/rfcs/blob/master/text/0839-embrace-extend-extinguish.md
