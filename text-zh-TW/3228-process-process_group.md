> 本文為 [RFC 3228](https://rust-lang.github.io/rfcs/3228-process-process_group.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `process_set_process_group`
- Start Date: 2022-02-02
- RFC PR: [rust-lang/rfcs#3228](https://github.com/rust-lang/rfcs/pull/3228)
- Rust Issue: [rust-lang/rust#93857](https://github.com/rust-lang/rust/issues/93857)

## 摘要
[summary]: #summary

在 `std::os::unix::process::CommandExt` 上新增 `process_group` 方法，允許在子行程中設定行程群組 ID（即呼叫 `setpgid`），讓使用者能夠在設定行程群組的同時，仍能利用 `posix_spawn` 的快速路徑。

## 動機
[motivation]: #motivation

Unix 行程建立程式碼有兩條路徑：一條是使用 `posix_spawn` 的快速路徑，另一條是使用 `fork` 和 `exec` 的慢速路徑。

兩種 API 之間的效能差異已被證實相當顯著：

https://github.com/rust-lang/rust/commit/8fe61546696b626ecf68ef838d5d82e393719e80

目前，使用者可以透過以下方式為所建立的命令設定行程群組：

```
let pre_exec = || nix::unistd::setpgid( ... );
unsafe {
    cmd.pre_exec(pre_exec)
};
```

這個做法由於使用了 `pre_exec`，會強制走慢速路徑。

然而，`posix_spawn` 支援設定行程群組（`posix_spawnattr_setpgroup`）。本 RFC 提議將該功能公開，讓使用者能夠在不強制走慢速路徑的情況下設定行程群組 ID。

## 入門說明
[guide-level-explanation]: #guide-level-explanation

`std::os::unix::process::CommandExt::process_group` 讓你能夠設定子行程的行程群組 ID。這會在子行程中轉換為一次 `setpgid` 呼叫。

## 參考說明
[reference-level-explanation]: #reference-level-explanation

所需的變更如下：

- 在 `CommandExt` 上公開一個 `process_group` 方法，接受 PID 作為參數。
- 在快速路徑中新增對 `posix_spawnattr_setpgroup` 的呼叫。
- 在慢速路徑中新增對 `setpgid` 的呼叫。

## 缺點
[drawbacks]: #drawbacks

這會稍微擴展 `CommandExt` 的 API 表面。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

- 對於 `fork` 速度足夠快或呼叫頻率不高的程式，使用 `pre_exec` 是一個可行的替代方案。
- 不使用 `std::process`，改為自行實作，也是一個替代方案。但這會破壞與其他函式庫（例如 Tokio 的 `tokio::process::Command`）的互通性，而後者目前可以使用標準函式庫的 `Command` 來建立。

## 先前技術
[prior-art]: #prior-art

此處主要的先前技術，是 `CommandExt` 上所有其他現有的呼叫，它們同樣對應到 `posix_spawn` 的參數設定，例如設定群組、訊號遮罩、目前工作目錄、開啟的管線等。

## 未解決問題
[unresolved-questions]: #unresolved-questions

- 目前無已知問題。

## 未來可能性
[future-possibilities]: #future-possibilities

還有一些其他 `posix_spawn` 選項尚未支援，例如 `setsid`（這是 GNU 的擴充功能）。這些選項或許也值得納入考量。
