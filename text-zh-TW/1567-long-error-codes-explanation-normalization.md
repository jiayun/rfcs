> 本文為 [RFC 1567](https://rust-lang.github.io/rfcs/1567-long-error-codes-explanation-normalization.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2016-01-04
- RFC PR: [rust-lang/rfcs#1567](https://github.com/rust-lang/rfcs/pull/1567)
- Rust Issue: N/A

## 摘要

Rust 提供了詳細的錯誤訊息，用來說明每個錯誤的具體內容。我們已經撰寫了許多這類說明，這是好事，但它們的撰寫風格各異，這就不太好了。本 RFC 旨在透過提供一份模板來修正這種不一致性，讓這些長篇錯誤說明有所依循。

## 動機

長篇錯誤碼說明是 Rust 中非常重要的一部分。對於錯誤原因的解釋有助於理解問題，深受各技術等級的 Rust 開發者歡迎。提供一個統一的模板，對於想要撰寫說明的人以及閱讀說明的人而言都是必要的。

## 詳細設計

以下是我的提案：

### 錯誤描述

提供更詳細的錯誤訊息。例如：

```rust
extern crate a;
extern crate b as a;
```

我們會收到 `E0259` 錯誤碼，訊息為「此模組中已匯入了名為 `a` 的外部 crate」，而錯誤說明則是：「為外部 crate 選擇的名稱與已匯入至目前模組的另一個外部 crate 產生衝突。」

### 最小範例

提供一個直接跟在「錯誤描述」後面的錯誤程式碼範例。此錯誤範例將有助於「如何修正問題」的說明。讓範例盡可能簡單非常重要，這樣讀者才能理解錯誤的意涵。應在發生錯誤的同一行加上錯誤註解。範例：

```rust
type X = u32<i32>; // error: type parameters are not allowed on this type
```

如果錯誤註解太長而無法容納在 80 欄以內，請像這樣拆分，使下一行的起始位置與前一行相同：

```rust
type X = u32<'static>; // error: lifetime parameters are not allowed on
                       //        this type
```

如果範例程式碼太長而無法有效撰寫註解，請將註解放在範例程式碼的前一行：

```rust
// error: lifetime parameters are not allowed on this type
fn super_long_function_name_and_thats_problematic() {}
```

當然，如果註解太長，拆分規則依然適用。

### 錯誤說明

提供完整的說明，解釋「__為何__會發生此錯誤」，以及一些關於__如何__修正的提示。如有需要，可使用額外的程式碼片段來輔助說明。

### 如何修正問題

本節將展示如何修正先前在「最小範例」中看到的錯誤，並附上說明修正方式的註解。

### 補充資訊

一些可能對使用者有用的細節，讓我們再看一次 `E0109` 的範例。在最後，補充說明如下：「請注意，列舉變體建構子的型別參數應放在變體之後，而非列舉之後（應為 `Option::None::<u32>`，而非 `Option::<u32>::None`）。」這提供了更多資訊，雖然與錯誤沒有直接關聯，但可能有助於使用者避免再犯另一個錯誤。

### 模板

總結來說，模板如下所示：

```rust
E000: r##"
[Error description]

Example of erroneous code:

\```compile_fail
[Minimal example]
\```

[Error explanation]

\```
[How to fix the problem]
\```

[Optional Additional information]
```

現在讓我們看一個完整的範例：

> E0409: r##"
> An "or" pattern was used where the variable bindings are not consistently bound
> across patterns.
>
> Example of erroneous code:
>
> ```compile_fail
> let x = (0, 2);
> match x {
>     (0, ref y) | (y, 0) => { /* use y */} // error: variable `y` is bound with
>                                           //        different mode in pattern #2
>                                           //        than in pattern #1
>     _ => ()
> }
> ```
>
> Here, `y` is bound by-value in one case and by-reference in the other.
>
> To fix this error, just use the same mode in both cases.
> Generally using `ref` or `ref mut` where not already used will fix this:
>
> ```ignore
> let x = (0, 2);
> match x {
>     (0, ref y) | (ref y, 0) => { /* use y */}
>     _ => ()
> }
> ```
>
> Alternatively, split the pattern:
>
> ```
> let x = (0, 2);
> match x {
>     (y, 0) => { /* use y */ }
>     (0, ref y) => { /* use y */}
>     _ => ()
> }
> ```
> "##,

## 缺點

這將使貢獻稍微複雜一些，因為有規則需要遵循，而目前並沒有這類規則。

## 替代方案

不要讓錯誤碼說明遵循共同模板。

## 未解決的問題

無。
