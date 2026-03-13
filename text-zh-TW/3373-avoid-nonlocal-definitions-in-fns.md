> 本文為 [RFC 3373](https://rust-lang.github.io/rfcs/3373-avoid-nonlocal-definitions-in-fns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2022-01-19
- RFC PR: [rust-lang/rfcs#3373](https://github.com/rust-lang/rfcs/pull/3373)
- Tracking Issue: [rust-lang/rust#120363](https://github.com/rust-lang/rust/issues/120363)

## 摘要
[summary]: #summary

新增一個預設警告的 lint，用於偵測函式或運算式內部定義了在函式或運算式外部可見的方法或 trait 實作的項目。考慮在 Rust 2024 版將該 lint 提升為預設拒絕，並在 2027 年評估是否改為硬性錯誤。

## 動機
[motivation]: #motivation

目前，用於交叉參照使用與定義的工具（例如 IDE）必須在所有函式本體及其他包含運算式的項目內部進行搜尋，以找出可能對應到另一個函式中使用位置的定義，否則就只能完全不進行這類定義的交叉參照。

人工進行此類使用與定義的交叉參照時，同樣可能會感到困惑。

這項變更有助於讓人們縮小搜尋範圍，避免在其他函式或項目內部尋找定義，同時不遺漏任何相關定義。若未來我們能在後續的 Rust 版次中完全禁止此類用法，工具也將能夠依賴這一保證。

## 說明
[explanation]: #explanation

以下類型的項目稱為「包含運算式的項目」，可以包含運算式，包括其他項目的定義：
- 函式
- 閉包
- 賦值給 `static` 項目或非匿名 `const` 項目的值
- 賦值給 `enum` 變體的判別值

Rust 將對下列所有情況發出預設警告的 lint：
- 巢狀於包含運算式的項目內部的項目（無論巢狀層級深淺），不得定義 `impl Type` 區塊，除非該 `Type` 同樣巢狀於相同的包含運算式的項目內部。
- 巢狀於包含運算式的項目內部的項目（無論巢狀層級深淺），不得定義 `impl Trait for Type`，除非該 `Trait` 或 `Type` 其中之一同樣巢狀於相同的包含運算式的項目內部。
- 巢狀於包含運算式的項目內部的項目（無論巢狀層級深淺），不得定義在包含運算式的項目外部可見的匯出巨集（例如使用 `#[macro_export]`）。

在未來的版次中，我們可能考慮將此 lint 改為預設拒絕，或最終改為硬性錯誤。在此之前，我們將評估其對生態系統和現有使用案例的影響。

此 lint 被視為附加於 `impl` 區塊的 `impl` token，或巨集定義的 `macro_rules!` token 上。

## 缺點
[drawbacks]: #drawbacks

部分現有程式碼使用了這種模式，因此需要遷移至不同的模式。特別是，這種模式可能出現在巨集生成的程式碼中，或由 rustdoc 等工具生成的程式碼中。這項變更將要求此類程式碼和工具進行重構以符合新的要求。

## 先前技藝
[prior-art]: #prior-art

Rust 設計的其他方面也嘗試實現局部推理並避免全域推理，包括不推斷函式簽名，以及不讓函式本體影響簽名中 `impl Trait` 使用的非不透明屬性，而不在簽名中反映這些屬性。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

我們需要進行一次 crater 執行，以了解這種模式在現有程式碼中有多普遍。

我們是否也應該標記匿名 `const` 項目中的這些定義，或是這樣做會產生不必要的警告？

## 未來的可能性
[future-possibilities]: #future-possibilities

若未來 Rust 提供了「獨立 `derive`」機制（例如將 `derive Trait for Type` 作為與 `Type` 分離的獨立定義），則該機制產生的 `impl` 也將受到相同要求的約束。
