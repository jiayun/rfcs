> 本文為 [RFC 0501](https://rust-lang.github.io/rfcs/0501-consistent_no_prelude_attributes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-12-06
- RFC PR: [rust-lang/rfcs#501](https://github.com/rust-lang/rfcs/pull/501)
- Rust Issue: [rust-lang/rust#20561](https://github.com/rust-lang/rust/issues/20561)

## 摘要

透過將 `#![no_implicit_prelude]` 重新命名為 `#![no_prelude]`，並使其僅作用於當前模組，來統一 `#![no_std]` 與 `#![no_implicit_prelude]` 屬性的名稱與行為。

## 動機

目前，Rust 會在 crate 根目錄自動插入隱式的 `extern crate std;`，可透過 `#[no_std]` 屬性停用此行為。

它也會在每個模組中自動插入隱式的 `use std::prelude::*;`，可透過 `#[no_implicit_prelude]` 屬性停用此行為。

最後，若使用了 `#[no_std]`，所有模組也會自動不匯入 prelude，因此在這些情況下不需要使用 `#[no_implicit_prelude]` 屬性。

然而，後者屬性在兩方面與前者不一致：

- 命名上，它冗餘地包含了「implicit」這個詞
- 語義上，它作用於當前模組**以及所有子模組**

最後一點令人感到意外，因為通常一個模組是否包含某個匯入，並不會影響子模組是否也包含該匯入。因此，你會期望一個停用隱式匯入的屬性同樣只作用於該模組。

這個行為在某些已屬罕見的情況下也會造成阻礙——當你想要停用 prelude 但仍連結至 std 的時候。

舉例來說，作者在嘗試原型化 `Iterator` trait 的變體時，發現了 `#[no_implicit_prelude]` 的這個行為，導致程式碼看起來像這樣：

```rust
mod my_iter {
    #![no_implicit_prelude]

    trait Iterator<T> { /* ... */ }

    mod adapters {
        /* Tries to access the existing prelude, and fails to resolve */
    }
}
```

雖然這類使用情境可以透過在子模組中要求明確的 `use std::prelude::*;` 來解決，但讓屬性的行為符合預期似乎才是更好的結果。

當然，對於希望在整個模組子樹中停用 prelude 的情況，現在需要在每個模組中都加上 `#[no_prelude]` 屬性——但這與一般的匯入行為是一致的。

## 詳細設計

需要修改 `libsyntax`，使其同時接受 `no_implicit_prelude` 和 `no_prelude` 兩個屬性名稱。接著需要修改屬性對 AST 的影響，使其不再深層移除所有匯入，並修正所有因此產生的問題，以便讓新語義能夠完成自舉（bootstrap）。

然後需要建立一個快照，並將主要程式碼庫和使用者程式碼中所有使用 `#[no_implicit_prelude]` 的地方改為 `#[no_prelude]`。

最後，舊的屬性名稱應發出棄用警告，並在適當時機予以移除。

## 缺點

- 這個屬性本身就是一個罕見的使用情境，因此投入在此的任何工作都會分散對更重要的穩定化工作的注意力。

## 替代方案

- 保持現有行為
- 完全移除 `#[no_implicit_prelude]` 屬性，改為強制使用者將 `#[no_std]` 與 `extern crate std;` 及 `use std::prelude::*;` 搭配使用
- 更廣泛地泛化 prelude，允許自訂 prelude，這可能會取代本 RFC 中的屬性
