> 本文為 [RFC 1983](https://rust-lang.github.io/rfcs/1983-nursery-deprecation.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2017-04-26
- RFC PR: [rust-lang/rfcs#1983](https://github.com/rust-lang/rfcs/pull/1983)
- Rust Issue: N/A

## 摘要
[summary]: #summary

修訂 [RFC 1242]，要求在從 rust-lang-nursery 棄用 crate 時需經過 RFC 程序。

[RFC 1242]: https://github.com/rust-lang/rfcs/blob/master/text/1242-rust-lang-crates.md

## 動機
[motivation]: #motivation

目前 nursery 中有許多被大量使用者依賴的 crate，這可從 crates.io 的下載次數（在缺乏更好的人氣指標的情況下）得到佐證：

| Nursery crate | 下載次數 |
| ------------- | --------- |
| bitflags      |    3,156k |
| rand          |    2,615k |
| log           |    2,417k |
| lazy-static   |    2,108k |
| tempdir       |      934k |
| uuid          |      759k |
| glob          |      467k |
| net2          |      452k |
| getopts       |      452k |
| rustfmt       |       80k |
| simd          |       14k |

（數據截至 2017-04-26）

[RFC 1242] 目前規定：

> libs 子團隊可以隨時棄用 nursery crate

當然，我們可以信任 libs 團隊在做出此類決定時會謹慎考量。然而，考量到許多 nursery crate 已被 Rust 生態系統中大量專案所依賴，在未經公開討論的情況下突然棄用，似乎與 Rust 強調穩定性和社群參與的理念相悖。讓整個 Rust 社群參與這些決策，能夠帶來 RFC 程序的諸多好處，例如提高能見度、廣納不同觀點，以及增加透明度。

## 詳細設計
[design]: #detailed-design

本次修訂的確切內容以對本 PR 中 RFC 的更動形式呈現。
[查看修訂後的文字](1242-rust-lang-crates.md)。

## 如何推廣此做法
[how-we-teach-this]: #how-we-teach-this

N/A

## 缺點
[drawbacks]: #drawbacks

要求透過 RFC 才能棄用 crate，可能會在 crate 維護方面給函式庫子團隊帶來不必要的負擔。然而，如 [RFC 1242] 所述，這並非重大承諾。

若有人認為之後因必須走 RFC 程序而難以撤回決定，可能會阻礙 crate 被納入 nursery。另一方面，若能獲得廣泛共識，RFC 通常不會帶來太大的程序負擔；而若無法達成共識，或許代表現在棄用該 nursery crate 為時過早。

## 替代方案
[alternatives]: #alternatives

不更改流程，讓函式庫子團隊自行決定 nursery crate 的棄用事宜。

## 未解決的問題
[unresolved]: #unresolved-questions

目前尚無。
