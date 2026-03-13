> 本文為 [RFC 2836](https://rust-lang.github.io/rfcs/2836-project-asm.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`project-inline-asm`
- 開始日期：2019-12-07
- RFC PR：[rust-lang/rfcs#2836](https://github.com/rust-lang/rfcs/pull/2836)
- Rust Issue：[rust-lang/rust#29722](https://github.com/rust-lang/rust/issues/29722)

## 摘要
[summary]: #summary

建立一個[專案小組][project group]，目的是設計後續的 RFC，以擴展語言來支援 Rust 程式碼中的 inline assembly。

## 動機
[motivation]: #motivation

在系統程式設計中，某些任務需要降到組合語言層級來處理。主要原因是為了效能、精確的時序控制，以及底層硬體存取。使用 inline assembly 來達成這些目的有時很方便，有時則是為了避免函式呼叫開銷而必須如此。

目前在 nightly Rust 中可用的 inline assembler 語法非常臨時性。它僅提供了對 LLVM IR 中 inline assembly 語法的薄包裝。為了穩定化，一個更友善的語法——能適用於各種後端實作——是更可取的。

## 專案小組詳情

[儲存庫][asm project]

[Zulip 頻道][zulip]

初始指導者：

* [Amanieu (Amanieu d'Antras)](https://github.com/Amanieu)

語言團隊聯絡人：

* [joshtriplett (Josh Triplett)](https://github.com/joshtriplett)

## 章程
[charter]: #charter

asm 專案小組的主要目標是設計並實作一個 `asm!` 巨集，使用我們認為可以維護、易於撰寫且能夠穩定化的語法。

專案小組還有以下額外目標：
* 為現有不穩定 `asm!` 巨集的使用者提供遷移路徑。
* 確保所選的 `asm!` 語法可移植到不同的編譯器後端，例如 LLVM、GCC 等。
* 在不原生支援 inline assembly 的編譯器後端（例如 [Cranelift][cranelift]）上提供備援實作。
* 初期支援大多數主要架構（x86、ARM、RISC-V），並打算在未來擴展到其他架構。

專案小組也打算以較低的優先順序處理以下次要的未來目標：
* 支援模組層級組合語言（`global_asm!`）。
* 支援裸函式（`#[naked]`）。

[asm project]: https://github.com/rust-lang/project-inline-asm
[zulip]: https://rust-lang.zulipchat.com/#narrow/stream/216763-project-inline-asm
[cranelift]: https://github.com/CraneStation/cranelift/issues/444
[project group]: https://github.com/rust-lang/wg-governance/blob/master/draft-rfcs/working-group-terminology.md
