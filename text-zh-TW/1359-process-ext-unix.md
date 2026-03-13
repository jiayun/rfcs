> 本文為 [RFC 1359](https://rust-lang.github.io/rfcs/1359-process-ext-unix.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `process_exec`
- Start Date: 2015-11-09
- RFC PR: [rust-lang/rfcs#1359](https://github.com/rust-lang/rfcs/pull/1359)
- Rust Issue: [rust-lang/rust#31398](https://github.com/rust-lang/rust/issues/31398)

## 摘要
[summary]: #summary

在 `std::os::unix::process::CommandExt` 特徵中新增兩個方法，以提供在 Unix 上產生行程時更多的控制能力，具體如下：

```rust
fn exec(&mut self) -> io::Error;
fn before_exec<F>(&mut self, f: F) -> &mut Self
    where F: FnOnce() -> io::Result<()> + Send + Sync + 'static;
```

## 動機
[motivation]: #motivation

儘管標準函式庫在 Unix 上產生行程的實作相當複雜，但遺憾的是，它無法提供與手動呼叫 `fork` 和 `exec` 相同的靈活性。例如，以下使用情境無法透過 `Command` API 實現：

* 無法在不呼叫 `fork` 的情況下單獨呼叫 `exec` 函式。在 Unix 上，這樣做往往很有用——可以避免產生子行程，或在 `exec` 前的程式碼是某種 shim 的情況下提高可除錯性。
* 若有需要，可在 fork/exec 之間執行其他特殊函式。例如，標準函式庫中一些擬議的擴充功能包括[處理控制終端機][tty]或處理[會話領導者][session]。理論上，任意程式碼都可以在這兩個系統呼叫之間執行，而標準函式庫不一定總能提供合適的抽象。

[tty]: https://github.com/rust-lang/rust/pull/28982
[session]: https://github.com/rust-lang/rust/pull/26470

請注意，由於 Windows 的標準 API 中沒有 `fork` 或 `exec` 系統呼叫的等效物，這兩項功能在 Windows 上均無法實現，因此它們被特別提議為 Unix 擴充特徵上的方法。

## 詳細設計
[design]: #detailed-design

以下兩個方法將被新增至 `std::os::unix::process::CommandExt` 特徵：

```rust
/// Performs all the required setup by this `Command`, followed by calling the
/// `execvp` syscall.
///
/// On success this function will not return, and otherwise it will return an
/// error indicating why the exec (or another part of the setup of the
/// `Command`) failed.
///
/// Note that the process may be in a "broken state" if this function returns in
/// error. For example the working directory, environment variables, signal
/// handling settings, various user/group information, or aspects of stdio
/// file descriptors may have changed. If a "transactional spawn" is required to
/// gracefully handle errors it is recommended to use the cross-platform `spawn`
/// instead.
fn exec(&mut self) -> io::Error;

/// Schedules a closure to be run just before the `exec` function is invoked.
///
/// This closure will be run in the context of the child process after the
/// `fork` and other aspects such as the stdio file descriptors and working
/// directory have successfully been changed. Note that this is often a very
/// constrained environment where normal operations like `malloc` or acquiring a
/// mutex are not guaranteed to work (due to other threads perhaps still running
/// when the `fork` was run).
///
/// The closure is allowed to return an I/O error whose OS error code will be
/// communicated back to the parent and returned as an error from when the spawn
/// was requested.
///
/// Multiple closures can be registered and they will be called in order of
/// their registration. If a closure returns `Err` then no further closures will
/// be called and the spawn operation will immediately return with a failure.
fn before_exec<F>(&mut self, f: F) -> &mut Self
    where F: FnOnce() -> io::Result<()> + Send + Sync + 'static;
```

`exec` 函式相對簡單，基本上就是整個產生行程操作去掉 `fork` 的部分。若未另行設定，stdio 控制代碼預設將被繼承。請注意，若設定為 `piped`，最終很可能只會在某個檔案描述符上留下一個損壞的管道半端。

`before_exec` 函式具有額外嚴格的邊界，以維持 `Command` 型別所擁有的相同特性（尤其是 `Send`、`Sync` 和 `'static`）。此外，此函式也會在所有其他設定完成後才執行，以確保函式庫在某些情況下無需手動重新實作 `Command` 上的其他操作，就能加以利用。

## 缺點
[drawbacks]: #drawbacks

此變更可能對 `Command` 造成破壞性變更，因為它將不再預設實作所有標記特徵（由於其中包含閉包特徵物件）。雖然常見的標記特徵在此已處理，但仍可能有一些在外部被使用的特徵因此受到影響。

許多最初可能透過 `before_exec` 實現的功能，實際上最好直接在標準函式庫中實作為函式。許多操作在各 Unix 系統間都是通用的，並不夠小眾，不適合長期留在標準函式庫之外。

## 替代方案
[alternatives]: #alternatives

與其強化 `Command`，該型別也可以改為提供存取器來訪問其所包含的所有設定。這樣一來，此類功能就可以先在 crates.io 上構建，而無需一開始就要求內建於標準函式庫中。不過請注意，無論如何，這最終可能仍會進入標準函式庫。

## 未解決的問題
[unresolved]: #unresolved-questions

* 是否適合在 `exec` 之前才執行回呼？還是應該在 stdio 等標準設定執行之前就執行？
* 是否能為 `exec` 函式提供「交易語義」，使其可以安全地從錯誤中恢復？或許值得提供部分交易語義，其形式為「只要所有 stdio 都被繼承，就可以從錯誤中恢復」。
