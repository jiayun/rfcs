> 本文為 [RFC 0601](https://rust-lang.github.io/rfcs/0601-replace-be-with-become.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2015-01-20
- RFC PR：[rust-lang/rfcs#601](https://github.com/rust-lang/rfcs/pull/601)
- Rust Issue：[rust-lang/rust#22141](https://github.com/rust-lang/rust/issues/22141)

## 摘要

將 `be` 保留關鍵字重新命名為 `become`。

## 動機

為了以向後相容的方式支援保證尾呼叫（guaranteed tail calls），需要保留一個關鍵字。目前為此目的保留的關鍵字是 `be`，但在舊的保證尾呼叫 [RFC](https://github.com/rust-lang/rfcs/pull/81) 中曾提出 `become` 作為替代方案，該 RFC 目前已被推遲，並在 [PR#271](https://github.com/rust-lang/rfcs/issues/271) 中追蹤。

`become` 關鍵字的一些優點：
 - 它更清楚地表達了其含義（「此函式變為（become）該函式」）
 - 其語法帶來更好的程式碼對齊效果（`become` 的長度與 `return` 完全相同）

預期的結果是使用者將無法使用 `become` 作為識別符號，確保它可供未來的語言擴充使用。

本 RFC 並非關於實作尾呼叫消除（tail call elimination），而僅僅是關於 `be` 關鍵字是否應被替換為 `become`。

## 詳細設計

將 `be` 保留字重新命名為 `become`。這是一個非常簡單的尋找與取代操作。

## 缺點

某些程式碼可能正在使用 `become` 作為識別符號。

## 替代方案

主要的替代方案是維持現狀，即保留 `be` 關鍵字以向後相容的方式支援保證尾呼叫。使用 `become` 作為尾呼叫的關鍵字將不具向後相容性，因為它會引入一個新的關鍵字，而該關鍵字可能已在有效的程式碼中被使用。

另一個選項是新增 `become` 關鍵字，但不移除 `be`。這與目前的提案有相同的缺點（可能會破壞現有程式碼），但它也能保證 `become` 關鍵字在未來可用。

## 未解決的問題

