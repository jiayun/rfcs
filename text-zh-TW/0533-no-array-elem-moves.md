> 本文為 [RFC 0533](https://rust-lang.github.io/rfcs/0533-no-array-elem-moves.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-12-19
- RFC PR: [rust-lang/rfcs#533](https://github.com/rust-lang/rfcs/pull/533)
- Rust Issue: [rust-lang/rust#21963](https://github.com/rust-lang/rust/issues/21963)

## 摘要

為了準備即將到來的 [非歸零動態 drop][non-zeroing dynamic drop] 實作，移除對以下功能的支援：

* 將個別元素移入*未初始化*的固定大小陣列，以及

* 將個別元素從固定大小陣列 `[T; n]` 中移出
  （複製和借用此類元素仍然允許）。

[non-zeroing dynamic drop]: https://github.com/rust-lang/rfcs/pull/320

## 動機

如果我們想在移除自動記憶體歸零與 drop 旗標的同時，繼續支援動態 drop，那麼我們需要：(1.) 採用潛在複雜的程式碼生成策略，以支援僅有*部分*元素已初始化的陣列（如 [RFC PR 320 的未解決問題][unresolved questions for RFC PR 320]中所討論），或者 (2.) 移除在安全程式碼中構建此類陣列的支援。

[unresolved questions for RFC PR 320]: https://github.com/pnkfelix/rfcs/blob/6288739c584ee6830aa0f79f983c5e762269c562/active/0000-nonzeroing-dynamic-drop.md#how-to-handle-moves-out-of-arrayindex_expr

本 RFC 提議採取第二種做法。

預期相對少數的函式庫需要支援從固定大小陣列中移出元素（而能利用對未初始化陣列的個別元素進行初始化的函式庫更是少之又少，因為支援此功能幾乎可以肯定並非語言設計的初衷）。因此，從語言中移除此功能所帶來的負擔相對較小。

## 詳細設計

若運算式 `e` 的型別為 `[T; n]` 且 `T` 未實作 `Copy`，則在右值位置使用 `e[i]` 將是不合法的。

若運算式 `e` 的型別為 `[T; n]`，在控制流中 `e` 尚未初始化的位置，運算式 `e[i] = <expr>` 將被視為不合法。

請注意，覆寫已初始化陣列中的元素：`e[i] = <expr>` 如同今日，*仍然*合法。這將繼續在將 `<expr>` 的結果移入之前，先 drop 被覆寫的元素。

另請注意，提議的變更對解構綁定的語義沒有影響；即 `fn([a, b, c]: [Elem; 3]) { ... }` 將繼續如同今日般正常運作。

原型實作已發布於 [Rust PR 21930]。

[Rust PR 21930]: https://github.com/rust-lang/rust/pull/21930

## 缺點

* 採用本 RFC 是基於一個尚未實作的假設性優化而對語言引入限制（儘管其支援分析的大部分基礎工作已完成）。

另外，如 [RFC PR 320 的評論串][comment thread from RFC PR 320]中所述：

[comment thread from RFC PR 320]: https://github.com/rust-lang/rfcs/pull/320#issuecomment-59533551

* 我們支援從 n 元組中移出單一元素，「類比來說」我們也應該支援從 `[T; n]` 中移出
  （請注意，在某些情況下，仍然可以透過解構綁定從 `[T; n]` 中移出元素）。

* 能夠撰寫這樣的程式碼是件好事：
  ```rust
  fn grab_random_from(actions: [Action; 5]) -> Action { actions[rand_index()] }
  ```
  要在目前表達這件事，必須改用 clone()（或傳入一個 `Vec` 並進行一些元素交換）。


## 替代方案

我們可以維持現狀；如 [RFC PR 320 的評論串][comment thread from RFC PR 320]中所討論，即使保留此功能，也存在支援非歸零 drop 的假設性程式碼生成策略。

## 未解決問題

無
