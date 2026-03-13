> 本文為 [RFC 1548](https://rust-lang.github.io/rfcs/1548-global-asm.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: global_asm
- Start Date: 2016-03-18
- RFC PR: [rust-lang/rfcs#1548](https://github.com/rust-lang/rfcs/pull/1548)
- Rust Issue: [rust-lang/rust#35119](https://github.com/rust-lang/rust/issues/35119)

## 摘要
[summary]: #summary

本 RFC 透過新增 `global_asm!` 巨集，公開 LLVM 對[模組層級內嵌組合語言](http://llvm.org/docs/LangRef.html#module-level-inline-assembly)的支援。語法非常簡單：只需傳入一個包含組合語言程式碼的字串字面值。

範例：
```rust
global_asm!(r#"
.globl my_asm_func
my_asm_func:
    ret
"#);

extern {
    fn my_asm_func();
}
```

## 動機
[motivation]: #motivation

此功能主要有兩個使用情境。第一個是它允許函式完全以組合語言撰寫，這大幅減少了對 `naked` 屬性的需求。這主要適用於使用自訂呼叫慣例的函式，例如中斷處理程式。

另一個重要的使用情境是，它允許在 Rust 模組中使用外部組合語言檔案，而不需要在建置系統中使用特殊技巧：

```rust
global_asm!(include_str!("my_asm_file.s"));
```

組合語言檔案也可以透過 `build.rs` 進行預處理或產生（例如使用 C 預處理器），輸出檔案會放在 Cargo 的輸出目錄中：

```rust
global_asm!(include_str!(concat!(env!("OUT_DIR"), "/preprocessed_asm.s")));
```

## 詳細設計
[design]: #detailed-design

請參閱上述描述，沒有太多需要補充的。此巨集會直接對應到 LLVM 的 `module asm`。

## 缺點
[drawbacks]: #drawbacks

與 `asm!` 相同，此功能依賴 LLVM 的內建組譯器。

## 替代方案
[alternatives]: #alternatives

目前引入外部組合語言的方式是在 `build.rs` 中使用 gcc 編譯組合語言檔案，並將它們作為靜態函式庫連結到 Rust 程式中。

另一個適用於完全以組合語言撰寫的函式的替代方案是新增 [`#[naked]` 函式屬性](https://github.com/rust-lang/rfcs/pull/1201)。

## 未解決的問題
[unresolved]: #unresolved-questions

無
