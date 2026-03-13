> 本文為 [RFC 2316](https://rust-lang.github.io/rfcs/2316-safe-unsafe-trait-methods.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: safe_unsafe_trait_methods
- Start Date: 2018-01-30
- RFC PR: [rust-lang/rfcs#2316](https://github.com/rust-lang/rfcs/pull/2316)
- Rust Issue: [rust-lang/rust#87919](https://github.com/rust-lang/rust/issues/87919)

## 摘要
[summary]: #summary

本 RFC 允許對 `unsafe` 特徵方法提供安全的實作。
`impl` 可以在不將方法標記為 `unsafe` 的情況下，實作含有 `unsafe` 方法的特徵。
這被稱為對該方法在 `impl` 中的*過度約束（overconstraining）*。當特徵的 `unsafe`
方法在某個已知為安全的特定型別上被呼叫時，該呼叫不需要 `unsafe` 區塊。

## 動機
[motivation]: #motivation

定義中包含 unsafe 方法的特徵，允許其實作將方法定義為 unsafe。安全方法可以在其內部使用
`unsafe { .. }` 區塊，因此安全方法與 `unsafe` 方法都可以在內部使用 unsafe 程式碼。

安全方法與 unsafe 方法之間的主要差異，與安全函式和 unsafe 函式之間的差異相同。也就是說，
以其他安全方法所產生的輸入和狀態來呼叫安全方法，絕對不會導致記憶體不安全；而呼叫標記為
`unsafe` 的方法則可能導致此類不安全。因此，`unsafe` 方法的呼叫端有責任履行特徵文件（合約）
中所定義的一組不變條件。

Rust 的安全部分構成了一個 unsafe Rust 的子集語言。因此，在 unsafe 上下文中使用安全子集
始終是被允許的。然而，目前語言並未完全認可這一點，因為即使 `impl` 中方法本體未使用任何
unsafe 程式碼，`unsafe` 特徵方法在 `impl` 中仍必須標記為 `unsafe`。目前可以透過在其他
地方定義一個安全的獨立函式或固有方法，然後單純委派給該函式或方法來解決這個問題。然而，
這種解法有兩個問題。

### 1. 不必要的複雜性與不良的人因工程

當 `unsafe` 方法不依賴任何 unsafe 不變條件時，它仍必須標記為 `unsafe`。將方法標記為
`unsafe` 會增加程式碼審查時所需的審查量。必須格外注意以確保函式的使用是正確的。此外，
在 `unsafe` 方法內部使用 `unsafe` 函式並不需要 `unsafe` 區塊，因此方法實作本身也需要
額外的審查。

避免這種情況的方法之一是將方法的內部拆分為一個獨立的安全函式。建立一個只在單一地方使用
的獨立函式相當繁瑣，而且不利於將 `unsafe` 保持在最小範圍。編輯距離也因此有所增加。

### 2. `unsafe` 方法的 `impl` 可能不需要任何 `unsafe` 不變條件

對於該特定型別所實作的特徵方法，你知道它只有安全的實作且實際上不需要 `unsafe`，卻無法
在安全上下文中使用。這會促使在該上下文中使用 `unsafe { .. }` 區塊，這是令人遺憾的，
因為編譯器本可以得知該方法對那個特定型別而言確實是安全的。

### 總結

本 RFC 所提出的變更旨在提升人因工程，並鼓勵將 `unsafe` 保持在最小範圍。藉此，可以對
正確性做出些微的推進。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

具體來說，本 RFC 將允許如下所示的情境：

### *過度約束（Overconstraining）*

首先考慮一個含有一個或多個 unsafe 方法的特徵。為簡化起見，我們考慮只有一個方法的情況，如下：

```rust
trait Foo {
    unsafe fn foo_computation(&self) -> u8;
}
```

你現在定義一個型別：

```rust
struct Bar;
```

並像這樣為 `Bar` 實作 `Foo`：

```rust
impl Foo for Bar {
    // unsafe <-- Not necessary anymore.
    fn foo_computation(&self) -> u8 { 0 }
}
```

在本 RFC 之前，你會得到以下錯誤訊息：

```
error[E0053]: method `foo_computation` has an incompatible type for trait
  --> src/main.rs:11:5
   |
4  |     unsafe fn foo_computation(&self) -> u8;
   |     --------------------------------------- type in trait
...
11 |     fn foo_computation(&self) -> u8 { 0 }
   |     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^ expected unsafe fn, found normal fn
   |
   = note: expected type `unsafe fn(&Bar) -> u8`
              found type `fn(&Bar) -> u8`
```

但在實作本 RFC 之後，此情況將不再產生錯誤。

這種放棄（限制）特徵提供給你的能力（例如依賴呼叫端維護的不變條件以保證記憶體安全的能力）
的一般方法，稱為*過度約束（overconstraining）*。

### 利用*過度約束（overconstraining）*

你現在想要對 `Bar` 使用 `.foo_computation()`，並按如下方式進行：

```rust
fn main() {
    // unsafe { <-- no unsafe needed!

    let bar = Bar;
    let val = bar.foo_computation();

    // other stuff..

    // }
}
```

這是被允許的，因為雖然 `foo_computation` 是 `Foo` 所規定的 `unsafe` 方法，但編譯器知道
對於特定的具體型別 `Bar`，它被定義為安全的，因此可以在安全上下文中呼叫。

### 關於 API 穩定性與破壞性變更

但請注意，在安全上下文中能夠呼叫*過度約束*方法（不需要 `unsafe`），意味著如果該型別是
公開 API 的一部分，稍後引入 `unsafe` 將是一個破壞性變更。

### 泛型型別的實作

考慮標準函式庫中定義如下的 `Result<T, E>` 型別：

```rust
pub enum Result<T, E> {
    Ok(T),
    Err(E),
}
```

現在讓我們不使用 `unsafe` 來為 `Result<T, E>` 實作 `Foo`：

```rust
impl<T, E> Foo for Result<T, E> {
    fn foo_computation(&self) -> u8 {
        // Let's assume the implementation does something interesting..
        match *self {
            Ok(_) => 0,
            Err(_) => 1,
        }
    }
}
```

由於 `Result<T, E>` 在其 `Foo` 的實作中未使用 `unsafe`，你仍然可以像上面所示，在安全
上下文中使用 `my_result.foo_computation()`。

### 建議

如果你不打算為公開 API 中特定型別的特徵實作引入 `unsafe`，你應該避免將 `fn` 標記為
`unsafe`。如果該型別是你的 crate 內部使用的，你應該從此不再將其標記為 `unsafe`，除非
有需要。如果之後需求改變，你隨時可以將內部型別的實作標記為 `unsafe`。

諸如 `clippy` 之類的工具最好能針對不必要的 `unsafe` 使用發出 lint 警告，以促進減少
不必要的 `unsafe`。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

假設一個 `trait` 定義了一些標記為 `unsafe` 的 `fn`，該特徵針對某型別的 `impl` 可以
選擇不將那些 `fn` 標記為 `unsafe`，在這種情況下，該 `impl` 中那些 `fn` 的本體將以
安全方式進行型別檢查，而非以 `unsafe` 方式。Rust 編譯器將追蹤方法是以安全還是 `unsafe`
方式實作的。

當在安全上下文中呼叫某型別的特徵方法時，型別檢查器會為特定已知的具體型別解析 `impl`。
如果所解析的 `impl` 在實作所呼叫的方法時沒有 `unsafe` 標記，編譯器將允許該呼叫。
否則，編譯器將發出錯誤，因為它無法保證該實作被標記為安全。

對於帶有含 unsafe 方法的特徵之型別參數特徵約束 `T: Trait`，在 `T` 上呼叫 `Trait` 中
任何標記為 `unsafe` 的方法，只有在 `unsafe` 上下文中（例如 `unsafe fn` 或 `unsafe { .. }`
區塊內）才被允許。

## 缺點
[drawbacks]: #drawbacks

雖然這沒有引入額外的語法，但它使語言的規則集對編譯器和語言使用者都更加複雜。在這種情況下，
最大的額外複雜性可能在於編譯器方面，因為需要保留額外的狀態來檢查方法在 `impl` 中是否
被標記為安全或 `unsafe`。

## 理由與替代方案
[alternatives]: #alternatives

[RFC 2237]: https://github.com/rust-lang/rfcs/pull/2237

本 RFC 的設計目標是保持語言與潛在的未來效果多型（effects-polymorphism）特性的相容性。
特別考慮了 [RFC 2237] 的討論與設計。未發現與該 RFC 有任何問題。

沒有考慮其他替代方案。不實作任何 RFC 所提出的變更始終是顯而易見的替代選項。對於本 RFC，
不接受它的影響將是保留[動機][motivation]中所說明的問題。

## 未解決的問題
[unresolved]: #unresolved-questions

目前沒有未解決的問題。
