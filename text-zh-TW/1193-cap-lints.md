> 本文為 [RFC 1193](https://rust-lang.github.io/rfcs/1193-cap-lints.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2015-07-07
- RFC PR: [rust-lang/rfcs#1193](https://github.com/rust-lang/rfcs/pull/1193)
- Rust Issue: [rust-lang/rust#27259](https://github.com/rust-lang/rust/issues/27259)

## 摘要

新增一個編譯器旗標 `--cap-lints`，用於設定整個 crate 的最大 lint 等級（且無法被覆蓋）。Cargo 在編譯程式碼時，將會對所有上游依賴傳遞 `--cap-lints allow`。

## 動機

> 注意：本 RFC 對應 issue [#1029][issue]

目前，對編譯器中任何 lint 的修改，嚴格來說都屬於破壞性變更。所有 crate 皆可在頂層加上 `#![deny(warnings)]`，使任何新警告變成編譯錯誤。這意味著若未來版本的 Rust 開始產生新警告，可能導致某些先前能正常編譯的程式碼無法編譯（即破壞性變更）。

然而，我們非常希望能夠修改 lint。例如 [rust-lang/rust#26473][pr] 更新了 `missing_docs` lint，使其也能檢查 `const` 項目上缺少的文件說明。這最終因為生態系統中某些 crate 使用了 `#![deny(missing_docs)]`，而[造成部分 crate 損壞][term-pr]。

[issue]: https://github.com/rust-lang/rfcs/issues/1029
[pr]: https://github.com/rust-lang/rust/pull/26473
[term-pr]: https://github.com/rust-lang/term/pull/34

本 RFC 所提議的機制，旨在提供一種方式來編譯上游依賴，使其能夠應對編譯器標準 lint 行為的變更。新的 lint 警告或錯誤永遠不會代表記憶體安全問題（否則它就應該是真正的錯誤），因此忽略任何先前未出現的新警告實例應是安全的。

## 詳細設計

本 RFC 提議兩項主要變更，其中第一項是新增一個編譯器旗標：

```
    --cap-lints LEVEL   設定本次編譯的最大 lint 等級，無法被其他旗標或屬性覆蓋。
```

例如，當傳入 `--cap-lints allow` 時，所有 `#[warn]`、`#[deny]` 及 `#[forbid]` 的設定均會被忽略。但若傳入 `--cap-lints warn`，則只有 `deny` 和 `forbid` 指令會被忽略。

`LEVEL` 可接受的值為 `allow`、`warn`、`deny` 或 `forbid`。

第二項提議的變更是讓 Cargo 對所有上游依賴傳遞 `--cap-lints allow`。Cargo 目前已對所有上游依賴傳遞 `-A warnings`（預設允許所有警告），因此這項變更只是進一步保證上游依賴不會觸發任何 lint。

結合這兩項變更，現在即可以向後相容的方式修改編譯器中的 lint。對現有 lint 的修改所產生的新警告將不會被觸發，新增的 lint 也會被完全抑制——**僅針對上游依賴**。

### Cargo 向後相容性

此旗標將是 Cargo 傳遞給編譯器的第一個非 1.0 旗標。這意味著 Cargo 將無法再驅動 1.0 的編譯器，而只能驅動具有 `--cap-lints` 旗標的 1.N+ 編譯器。為了處理這個差異，Cargo 將偵測 `--cap-lints` 是否為有效的編譯器旗標。

Cargo 目前已執行 `rustc -vV` 來取得編譯器資訊（例如一個對 Cargo 不透明的「唯一字串」），今後改為向編譯器傳遞 `rustc -vV --cap-lints allow`。這可讓 Cargo 同時偵測該旗標是否有效，並取得版本字串。若此命令失敗但 `rustc -vV` 成功，則 Cargo 將回退至舊有行為，繼續傳遞 `-A warnings`。

## 缺點

本 RFC 為編譯器命令列新增了一個相對冷僻的選項 `--cap-lints`，擴大了其介面範圍。這個選項幾乎只會由 Cargo 傳遞，因此讓它出現在這裡略顯多餘。

某些 crate 可能無意間透過 lint 依賴記憶體安全性，或者非常不希望 lint 被關閉。例如，若對某個新 lint 的修改產生了更多警告，導致上游依賴無法編譯，這可能代表一個嚴重的錯誤，提示該依賴需要更新。然而此機制會強制編譯成功，從而掩蓋這個問題。不過這種使用情境似乎相對罕見，而且 lint 或許也不是確保 crate 安全性的最佳方式。

Cargo 未來或許會增加相關設定，讓使用者*不*預設傳遞此旗標（例如改回預設傳遞 `-Awarnings`），這又是一次 API 介面範圍的擴展。

## 替代方案

* 對 lint 的修改或新增可被視為不向後相容的變更。
* `-A` 旗標的含義可被重新詮釋為「此設定無法被覆蓋」。
* 可以引入一個新的「元 lint」來代表最大上限，例如 `-A everything`。這在語義上與 `-A foo` 有足夠的差異，因此似乎值得新增一個旗標。

## 未解決的問題

目前無。
