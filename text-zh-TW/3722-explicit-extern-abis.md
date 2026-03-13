> 本文為 [RFC 3722](https://rust-lang.github.io/rfcs/3722-explicit-extern-abis.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `explicit_extern_abis`
- Start Date: 2024-10-30
- RFC PR: [rust-lang/rfcs#3722](https://github.com/rust-lang/rfcs/pull/3722)
- Tracking Issue: [rust-lang/rust#134986](https://github.com/rust-lang/rust/issues/134986)

## 摘要

在新版次中，禁止使用未指定明確 ABI 的 `extern`。請改用 `extern "C"`（或其他 ABI），而非單獨使用 `extern`。

```diff
- extern { … }
+ extern "C" { … }

- extern fn foo() { … }
+ extern "C" fn foo() { … }
```

## 動機

起初，`"C"` 作為 `extern` 的預設值是相當合理的選擇。
然而，隨著在 Rust 中新增其他 ABI 的工作持續推進，`"C"` 是否應永遠保持為預設值已不再顯而易見。

透過明確指定 ABI，可以更清楚地表明 `"C"` 只是眾多可能選項之一，而非外部函式的「標準」方式。
移除預設值讓新 ABI 能以與 `"C"` 同等的地位加入。

目前，「extern」、「FFI」和「C」在 Rust 中某種程度上被交替使用。舉例來說，當在 `extern` 函式中使用 `String` 時，診斷訊息如下：

```
warning: `extern` fn uses type `String`, which is not FFI-safe
 --> src/main.rs:1:16
  |
1 | extern fn a(s: String) {}
  |                ^^^^^^ not FFI-safe
  |
  = help: consider adding a `#[repr(C)]` or `#[repr(transparent)]` attribute to this struct
  = note: this struct has unspecified layout
  = note: `#[warn(improper_ctypes_definitions)]` on by default
```

若未來有另一個 ABI 支援 `String`，此錯誤訊息應更清楚地說明：問題不在於 `String` 不支援 FFI，而是 `"C"` ABI 不支援 `String`。
如果原始碼中實際存在 `"C"` 這個 token 可以指向，這樣的訊息就能更加直觀。例如：

```
warning: `extern` fn uses type `String`, which is not supported by the "C" ABI
 --> src/main.rs:1:16
  |
1 | extern "C" fn a(s: String) {}
  |        ---         ^^^^^^ String type not supported by this ABI
  |         |
  |         the "C" ABI does not support this type
```

這也能更清楚地表明，將 `"C"` 換成另一個 ABI 或許是可行的選擇。

## 入門級說明

在前一版次中，未指定明確 ABI 的 `extern` 等同於 `extern "C"`。
在新版次中，未指定 ABI 而直接使用 `extern` 將視為錯誤。
必須明確撰寫 `extern "C"`。

## 自動遷移

自動遷移（用於 `cargo fix --edition`）非常簡單：若 `extern` 後未指定 ABI，則插入 `"C"`。

## 缺點

- 這是一個破壞性變更，必須在新版次中進行。

## 先前藝術

此提案最早於 2015 年 Rust 1.0 發布前在 [RFC 697](https://github.com/rust-lang/rfcs/pull/697) 中提出。
當時未被接受，因為 `"C"` 看起來是唯一合理的預設值。
後來因其為不相容於舊版的變更而被關閉，且當時版次機制尚未發明。

## 未解決的問題

- ~~我們應在哪個版次進行此變更？~~
  - 2024 版次已來不及：https://github.com/rust-lang/rfcs/pull/3722#issuecomment-2447333966
- ~~我們是否應在前一版次中對未指定明確 ABI 的 `extern` 發出警告？~~
   - 是的，透過獨立的 FCP：https://github.com/rust-lang/rfcs/pull/3722#issuecomment-2447719047

## 未來可能性

未來，我們可能希望新增一個新的預設 ABI。
舉例來說，若 `extern "stable-rust-abi"` 成為現實，且從 Rust 動態連結 Rust 變得非常普遍，那麼在未指定 ABI 的情況下撰寫 `extern fn` 時，將其設為預設值或許是合理的。
然而，這是另一個獨立的討論；也可能永遠不再設有預設 ABI 才是合理的做法。
