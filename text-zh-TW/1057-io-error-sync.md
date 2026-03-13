> 本文為 [RFC 1057](https://rust-lang.github.io/rfcs/1057-io-error-sync.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `io_error_sync`
- Start Date: 2015-04-11
- RFC PR: [rust-lang/rfcs#1057](https://github.com/rust-lang/rfcs/pull/1057)
- Rust Issue: [rust-lang/rust#24133](https://github.com/rust-lang/rust/pull/24133)

## 摘要

透過要求任何被包裝的自訂錯誤除了符合 `error::Error + Send` 之外，也必須符合 `Sync`，為 `io::Error` 加上 `Sync` 約束。

## 動機

為 `io::Error` 加上 `Sync` 約束有三個主要好處：

* 包含 `io::Error` 的值將能夠是 `Sync`
* 或許更重要的是，`io::Error` 將能夠被存放在 `Arc` 中
* 藉由上述能力，可以建立一個可複製的包裝器，以 `Arc` 共享 `io::Error`，來模擬以前能夠複製 `io::Error` 的舊行為。

## 詳細設計

目前唯一阻礙 `io::Error` 成為 `Sync` 的，是被包裝的自訂錯誤型別 `Box<error::Error+Send>`。將其改為 `Box<error::Error+Send+Sync>`，並為 `io::Error::new()` 加上 `Sync` 約束，就足以讓 `io::Error` 成為 `Sync`。此外，負責轉換至 `Box<error::Error+Send>` 的相關 `convert::From` 實作也會被更新，改為轉換至 `Box<error::Error+Send+Sync>`。

## 缺點

這項變更唯一的缺點，是符合 `error::Error` 且為 `Send` 但非 `Sync` 的型別，將無法再被包裝進 `io::Error`。目前不清楚標準函式庫中是否有任何型別會受到影響。瀏覽 `error::Error` 的[實作者列表][impls]後，以下是所有可能受影響的型別：

* `io::IntoInnerError`：此型別只有在底層緩衝寫入器實例為 `Sync` 時才是 `Sync`。我無法確定，但我不認為我們有任何只有 `Send` 而非 `Sync` 的寫入器。此外，這個型別有一個 `From` 實作，即使寫入器不是 `Send`，也能將其轉換為 `io::Error`。
* `sync::mpsc::SendError`：此型別只有在被包裝的值 `T` 為 `Sync` 時才是 `Sync`。這對 `Send` 當然同樣成立。我不確定是否有人依賴將 `SendError` 包裝進 `io::Error` 的能力。
* `sync::mpsc::TrySendError`：與 `SendError` 情況相同。
* `sync::PoisonError`：此型別由於包裝了不是 `Send` 的互斥鎖守衛（例如 `sync::MutexGuard`），已經無法與 `io::Error` 相容。
* `sync::TryLockError`：與 `PoisonError` 情況相同。

因此真正的問題只剩下 `sync::mpsc::SendError`。如果有人依賴將其轉換為 `io::Error` 的能力，可以新增一個 `From` 實作，使其回傳一個與包裝 `SendError` 無法區分的 `io::Error`。

[impls]: http://doc.rust-lang.org/nightly/std/error/trait.Error.html

## 替代方案

不進行此變更。若不為 `io::Error` 加上 `Sync` 約束，`io::Error` 將無法被存放在 `Arc` 中，而包含 `io::Error` 的型別也無法成為 `Sync`。

我們也應該考慮是否要更進一步，將 `io::Error` 的內部實作從 `Box` 改為 `Arc`。這樣做能讓我們恢復 `io::Error` 的 `Clone` 實作。

## 未解決的問題

我們是否應該為 `SendError` 加上 `From` 實作？在 Rust 專案中，沒有任何程式碼依賴將 `SendError` 轉換為 `io::Error` 的能力，我傾向認為不太可能有人依賴這一點，但我不確定是否有任何第三方 crate 會受到影響。
