> 本文為 [RFC 3678](https://rust-lang.github.io/rfcs/3678-final.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `final`
- Start Date: 2024-07-20
- RFC PR: [rust-lang/rfcs#3678](https://github.com/rust-lang/rfcs/pull/3678)
- Rust Issue: [rust-lang/rust#131179](https://github.com/rust-lang/rust/issues/131179)

## 摘要
[summary]: #summary

支援使用現有的未使用關鍵字 `final`，來限制特徵（trait）內個別方法的實作。

## 動機
[motivation]: #motivation

在定義特徵時，特徵可以提供帶有預設實作的可選方法，這些方法會在特徵的每個實作上都可使用。然而，特徵的實作者仍然可以為這些方法提供自己的實作。在某些情況下，特徵不希望允許實作有所差異，而是希望保證所有特徵的實作都使用完全相同的方法實作。例如，這可能是正確性所必需的假設前提。

本 RFC 允許限制特徵方法的實作。

此機制也有助於類似標記（marker）的特徵提供不可實作的方法，使實作者只需選擇是否提供該特徵，而無需決定如何實作它；特徵本身則提供所有方法的實作。

標準函式庫中一個受益於此的特徵範例：`Error::type_id`，迄今仍不穩定，因為覆寫它是不安全的。本 RFC 允許穩定化該方法，讓使用者可以呼叫它，同時不允許重新實作它。

另一個例子是 `Read::read_buf_exact` 方法。將其標記為 `final` 可讓呼叫者依賴其實作的正確性，同時保持該函式的安全呼叫性。若無此機制，使用 `unsafe` 程式碼的呼叫者必須防範 `read_buf_exact` 實作不正確的可能性（例如回傳 `Ok(())` 但未填充緩衝區），以避免未定義行為（UB）。

## 說明
[explanation]: #explanation

在定義特徵時，定義可以為方法或關聯函式加上標記，以限制特徵的實作是否可以定義它們。例如：

```rust
trait MyTrait: Display {
    final fn method(&self) {
        println!("MyTrait::method: {self}");
    }
}
```

標記為 `final` 的方法或關聯函式必須具有預設主體（body）。

在實作特徵時，若實作嘗試定義任何標記為 `final` 的方法或關聯函式，編譯器將發出錯誤，並提示刪除該實作。

在其他所有方面，`final` 方法或關聯函式的行為與任何其他方法或關聯函式完全相同，可以照常呼叫：

```rust
fn takes_mytrait(m: &impl MyTrait) {
    m.method();
}
```

請注意，在某些情況下，若唯一的實作無法從單態化（monomorphization）中獲益，編譯器可能選擇不將 `final` 方法放入特徵的虛擬函式表（vtable）中。

請注意，移除 `final` 限制是一個相容性變更。（移除預設實作仍然是破壞性變更。）

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

在執行期，`final fn` 的行為與 `fn` 完全相同。

移除 `final` 可能是非破壞性變更。（但若 `final` 是為了防止健全性問題而阻止實作，則需要額外注意。）

新增 `final` 是破壞性變更，除非該特徵已不允許第三方實作（例如透過封閉特徵（sealed trait））。

在編譯期，在特徵中宣告為 `final fn` 的方法必須提供主體，且不能在任何 `impl` 中被覆寫，即使是同一個 crate 或模組中的 `impl` 也不例外。

`final fn` 不能與 `default fn` 組合使用。

`final` 僅允許用於特徵定義中。`final` 不允許用於 `impl` 或其項目、非特徵函式或 `extern` 區塊。

`final fn` 永遠不會阻止特徵具備 `dyn` 相容性；只要所有非 `final` 方法都支援 `dyn` 相容性，特徵就可以保持 `dyn` 相容。這也意味著 `final fn` 始終可以在 `dyn Trait` 上呼叫，即使相同的方法作為非 `final` 的 `fn` 時不具備 `dyn` 相容性。

## 缺點
[drawbacks]: #drawbacks

如同任何語言功能，這會增加語言的表面積。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

除了此方案之外，或作為替代，我們可以允許為 `Trait` 設立固有 `impl` 區塊（例如不帶 `for Type` 的 `impl Trait { ... }`）。現今人們偶爾已會撰寫 `impl dyn Trait` 區塊，因為 `dyn Trait` 是一種型別且支援固有 `impl` 區塊；此變更將允許透過刪除 `dyn` 來泛化這類區塊。這有可能對新使用者造成概念上的複雜性或困惑，並可能影響診斷訊息的品質。（它在 Rust 2015 中也曾具有一種意義：與現在 `impl dyn Trait` 相同的意義。）然而，它將提供正交性，以及一個有趣的概念模型。

我們可以使用 [RFC 3323](https://rust-lang.github.io/rfcs/3323-restrictions.html) 中的 `impl(visibility)` 語法，而非使用 `final`。這將提供更大的彈性（例如允許在 crate 內覆寫方法但不允許在 crate 外覆寫），並與 RFC 3323 的其他用法保持一致。另一方面，這種彈性將以額外的複雜性為代價。如有需要，我們可以在未來為更通用的情況新增此語法；詳見未來可能性章節。

我們可以使用 `#[final]` 而非 `final`。此概念與其他語言中的「final」方法有些相似，且我們已保留了 `final` 關鍵字，因此可以使用屬性或關鍵字兩者之一。

可以透過在具有通用實作（blanket implementation）的擴充特徵（extension trait）中放置額外方法，來繞過缺少此功能的問題。然而，這是使用者可見的 API 差異：使用者必須匯入擴充特徵，並使用擴充特徵的方法而非基礎特徵的方法。

## 先前技術
[prior-art]: #prior-art

此功能類似於 Java 或 C++ 中的 `final` 方法。

它也類似於 C# 中的 `sealed`，其中 `sealed class` 是無法從中衍生的類別，而基礎類別可以在方法上使用 `sealed` 來表示衍生類別無法 `override` 它。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

目前無。

## 未來可能性
[future-possibilities]: #future-possibilities

`final` 方法不需要出現在特徵的虛擬函式表中。然而，若方法具備 `dyn` 相容性，且能從單態化中獲益，我們可以選擇性地將其放入特徵的虛擬函式表，或許可提供明確的選項來執行此操作。

我們可以允許在 `#[marker]` 特徵上使用 `final fn` 方法，目前 `#[marker]` 特徵不允許有任何方法（因為它們不能允許不同的 `impl` 有不同的實作）。

如替代方案章節所述，我們可以允許為 `Trait` 設立固有 `impl` 區塊（例如不帶 `for Type` 的 `impl Trait { ... }`）。現今人們偶爾已會撰寫 `impl dyn Trait` 區塊，因為 `dyn Trait` 是一種型別且支援固有 `impl` 區塊；此變更將允許透過刪除 `dyn` 來泛化這類區塊。

在評估 `impl Trait { ... }` 區塊等可能的未來語法時，我們應考慮：
- 我們希望向使用者呈現的概念模型
- 是否預期使用者會因此語法在 Rust 2015 中的舊有意義而感到困惑（在從 `Trait` 改為 `dyn Trait` 來撰寫特徵物件之前）
- 對診斷訊息品質的任何影響
- 額外語法是否會增加過多的實作複雜性
- 我們希望從允許透過刪除 `dyn` 來泛化 `impl dyn Trait` 區塊中獲得多少好處

我們可以使用 [RFC 3323](https://rust-lang.github.io/rfcs/3323-restrictions.html) 中定義的限制機制來增加額外彈性，使用類似 `impl(crate)` 的語法，以限制在 crate 外部實作方法或關聯函式，同時允許在 crate 內部實作。（`impl(self)` 或任何其他可見性同理。）

理論上，我們也可以允許對關聯常數和型別使用 `final` 限制。若實作起來簡單，應同時為所有可出現在特徵中的項目實作；若實作困難，則應優先處理方法。

我們可以支援某種語法（例如 `impl(unsafe)`），使方法可以安全呼叫，但覆寫它是不安全的。這將允許實作受到信任，使不安全程式碼可以依賴它，而無需防範錯誤的實作。

我們可以將此與穩定性標記整合，以穩定化呼叫方法，但保持*實作*它的不穩定性。
