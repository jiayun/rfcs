> 本文為 [RFC 2843](https://rust-lang.github.io/rfcs/2843-llvm-asm.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `llvm_asm`
- Start Date: 2019-12-31
- RFC PR: [rust-lang/rfcs#2843](https://github.com/rust-lang/rfcs/pull/2843)
- Rust Issue: [rust-lang/rust#70173](https://github.com/rust-lang/rust/issues/70173)

## 摘要
[summary]: #summary

棄用現有的 `asm!` 巨集，並提供一個名為 `llvm_asm!` 的相同替代版本。功能閘門也從 `asm` 更名為 `llvm_asm`。

與 `asm!` 不同，`llvm_asm!` 並不打算成為穩定版本的一部分。

## 動機
[motivation]: #motivation

此變更釋放了 `asm!` 巨集，使其可以用於由行內組合語言專案小組設計的新版 `asm!` 巨集，同時讓現有的 `asm!` 使用者能夠輕鬆地維持其程式碼的正常運作。

此外，在 nightly 版本中提供一個行內組合語言的實作，對於新版 `asm!` 巨集尚未支援的架構也可能很有用。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

Rust 團隊目前正在重新設計 `asm!` 巨集。您應該將程式碼中所有的 `asm!` 替換為 `llvm_asm!`，以避免在新版 `asm!` 巨集實作完成時發生程式碼中斷。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

編譯器內部所有對 `asm!` 的參照都將改為參照 `llvm_asm!`。`asm!` 將成為一個簡單的（已棄用的）`macro_rules!`，並重新導向至 `llvm_asm!`。棄用警告將通知使用者 `asm!` 的語意在未來將會改變，並邀請他們改用 `llvm_asm!`。`llvm_asm!` 巨集將受 `llvm_asm` 功能閘門的保護。

## 缺點
[drawbacks]: #drawbacks

此變更可能需要使用者修改兩次程式碼：第一次改為 `llvm_asm!`，待新版 `asm!` 巨集實作完成後再次修改。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

我們可以跳過棄用期，在實作新版 `asm!` 巨集的同時直接進行更名。然而，這樣做必然會在沒有任何過渡期的情況下，一次性中斷大量使用 nightly Rust 的程式碼。

## 先前技術
[prior-art]: #prior-art

D 程式語言也支援兩種形式的行內組合語言。[第一種][d-asm]提供了用於行內組合語言的嵌入式 DSL，允許直接存取作用域內的變數且不需要使用 clobber 宣告，但僅適用於 x86 和 x86_64。[第二種][d-llvm-asm]是 LLVM 內部行內組合語言語法的原始介面，適用於所有架構，但僅限於 LDC 後端。

[d-asm]: https://dlang.org/spec/iasm.html
[d-llvm-asm]: https://wiki.dlang.org/LDC_inline_assembly_expressions

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無

## 未來可能性
[future-possibilities]: #future-possibilities

當[新版 `asm!` 巨集][inline-asm-rfc]實作完成後，它將取代目前的版本。這將對尚未將程式碼遷移至 `llvm_asm!` 的使用者造成中斷。由於運算元分隔符號將從 `:` 改為 `,`，預期不會發生無聲的錯誤編譯，這樣可以確保任何現有的 `asm!` 呼叫在使用新版 `asm!` 巨集時都會以語法錯誤失敗。

[inline-asm-rfc]: https://github.com/rust-lang/rfcs/pull/2873
