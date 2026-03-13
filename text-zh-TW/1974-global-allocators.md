> 本文為 [RFC 1974](https://rust-lang.github.io/rfcs/1974-global-allocators.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `allocator`
- Start Date: 2017-02-04
- RFC PR: [rust-lang/rfcs#1974](https://github.com/rust-lang/rfcs/pull/1974)
- Rust Issue: [rust-lang/rust#27389](https://github.com/rust-lang/rust/issues/27389)

## 摘要
[summary]: #summary

全面改造全域配置器 API，使其走向穩定化，並在功能穩定後將預設配置器切換為系統配置器。

本 RFC 是對前一版 [RFC 1183][] 的精煉。

[RFC 1183]: https://github.com/rust-lang/rfcs/blob/master/text/1183-swap-out-jemalloc.md

## 動機
[motivation]: #motivation

### 目前的 API

不穩定的 `allocator` 功能讓開發者能夠選擇程式中使用的全域配置器。一個 crate 透過 `#![allocator]` 標註來宣告自己是配置器，並以特定的 `#[no_mangle]` 名稱和 C ABI 宣告一系列配置函式。若要覆蓋預設的全域配置器，crate 只需透過 `extern crate` 引入一個配置器即可。

目前的做法有幾個問題：

C 風格的 ABI 容易出錯——沒有任何機制確保函式簽章正確，若遺漏某個函式，該錯誤會在連結器而非編譯器階段才被捕捉到。

配置器有一些狀態，而在目前的 API 下，這些狀態被迫成為真正的全域狀態，因為單純的函式無法攜帶狀態。

由於配置器一旦被引入 crate 圖中就會自動被選用，組合多個配置器會相當麻煩。舉例來說，若想建立一個能記錄活躍配置統計資訊、或在配置周圍加上填充以嘗試偵測不安全程式碼中緩衝區溢位的配置器，目前的做法是必須將底層配置器拆成兩個 crate，一個包含所有功能，另一個標記為 `#![allocator]`。

### jemalloc

Rust 的預設配置器歷史上一直是 jemalloc。雖然 jemalloc 對某些配置密集型工作流程相比特定系統配置器有顯著的效能提升，但它也帶來了不少問題。例如，它在 Windows 上有死鎖問題、無法與 Valgrind 配合使用、會為二進位檔增加約 300KB 的大小，並在 macOS 10.12 上造成當機。詳情請見[此留言][]。因此，它已在許多目標平台上被停用，包括所有 Windows 平台。雖然確實有些情境適合使用 jemalloc，但這個決定應該由開發者來做，而非編譯器。系統配置器是更合理、更符合預期的預設選擇。

透過第三方 crate 讓使用者選擇使用 jemalloc，也能為依賴 jemalloc 的程式碼開啟存取該函式庫其他功能的大門，例如追蹤、arena 釘選以及診斷輸出轉儲。

[此留言]: https://github.com/rust-lang/rust/issues/36963#issuecomment-252029017

## 詳細設計
[design]: #detailed-design

### 定義配置器

全域配置器將使用 [RFC 1398][] 中定義的 `Allocator` 特徵。不過，`Allocator` 的方法接受 `&mut self`，因為它是為搭配個別集合使用而設計的。由於這個配置器是跨執行緒的全域配置器，我們無法對它取 `&mut self` 參照。因此，不是為配置器型別本身實作 `Allocator`，而是為配置器的共享參照實作它。這有點奇特，但類似於 `File` 的 `Read` 和 `Write` 實作方式。

```rust
pub struct Jemalloc;

impl<'a> Allocator for &'a Jemalloc {
    // ...
}
```

[RFC 1398]: https://github.com/rust-lang/rfcs/blob/master/text/1398-kinds-of-allocators.md

### 使用配置器

`alloc::heap` 模組將包含以下幾個項目：

```rust
/// Defined in RFC 1398
pub struct Layout { ... }

/// Defined in RFC 1398
pub unsafe trait Allocator { ... }

/// An `Allocator` which uses the system allocator.
///
/// This uses `malloc`/`free` on Unix systems, and `HeapAlloc`/`HeapFree` on
/// Windows, for example.
pub struct System;

unsafe impl Allocator for System { ... }

unsafe impl<'a> Allocator for &'a System { ... }

/// An `Allocator` which uses the configured global allocator.
///
/// The global allocator is selected by defining a static instance of the
/// allocator and annotating it with `#[global_allocator]`. Only one global
/// allocator can be defined in a crate graph.
///
/// # Note
///
/// For technical reasons, only non-generic methods of the `Allocator` trait
/// will be forwarded to the selected global allocator in the current
/// implementation.
pub struct Heap;

unsafe impl Allocator for Heap { ... }

unsafe impl<'a> Allocator for &'a Heap { ... }
```

這個模組將被重新匯出為 `std::alloc`，這將是它最終穩定化的位置。`alloc` crate 目前不在本提案的穩定化範圍之內。

設定全域配置器的範例：

```rust
extern crate my_allocator;

use my_allocator::{MyAllocator, MY_ALLOCATOR_INIT};

#[global_allocator]
static ALLOCATOR: MyAllocator = MY_ALLOCATOR_INIT;

fn main() {
    ...
}
```

注意，`ALLOCATOR` 仍然是一個普通的靜態值——它可以像任何其他靜態值一樣使用。

現有的 `alloc_system` 和 `alloc_jemalloc` crate 可能會被棄用並最終移除。`alloc_system` crate 由標準函式庫中的 `SystemAllocator` 結構體取代，而 `alloc_jemalloc` crate 則將在 crates.io 上提供。`alloc_jemalloc` crate 大概會長這樣：

```rust
pub struct Jemalloc;

unsafe impl Allocator for Jemalloc {
    // ...
}

unsafe impl<'a> Allocator for &'a Jemalloc {
    // ...
}
```

本 RFC 暫不提議切換各平台的預設配置器。不過，假設一切順利，在 crates.io 上的 jemalloc 穩定且可用之後，各平台從 jemalloc 預設過渡時，預設值可能會被定義為 `System`。

編譯器也將不再禁止定義配置器實作的 crate 與 `alloc` crate 本身之間的循環依賴。這個限制是目前實作遺留下來的產物，只是為了繞過連結錯誤，即 liballoc rlib 參照了「配置器 crate」中定義的符號。有了本 RFC，編譯器對 ABI 和連結有更大的控制權，這個限制因此不再必要。

## 如何教導這個概念
[how-we-teach-this]: #how-we-teach-this

全域配置器的選擇是一個相對進階的主題——系統配置器對大多數使用情境已經足夠。這是開發者在必要時可用來針對程式特定工作負載進行最佳化的新工具。

應該強調的是，在大多數情況下，「終端」crate（即 bin、cdylib 或 staticlib crate）應該是唯一負責選擇全域配置器的地方。函式庫應對全域配置器保持中立，除非它們是專門為增強特定配置器的功能而設計的。

定義配置器是更進階的主題，應該放在 _Nomicon_ 中介紹。

[RFC 1398]: https://github.com/rust-lang/rfcs/pull/1398

## 缺點
[drawbacks]: #drawbacks

放棄 jemalloc 預設值將使某些程式的效能退步，直到它們手動選擇回那個配置器為止，這可能在社群中引發為何事情突然變慢的困惑。

依賴為型別的參照實作特徵是不太理想的做法。這相當奇特，對許多 Rust 開發者而言也不熟悉。許多全域配置器是零大小的，因為它們的狀態存在於 Rust 結構體之外，但配置器的參照將佔用 4 或 8 個位元組。如果開發者希望在個別集合中將全域配置器當作「普通」配置器使用，配置器的作者可能需要實作 `Allocator` 兩次——分別為型別本身和型別的參照。雖然可以讓一個轉發到另一個，但這仍然是在理想情況下不需要做的額外工作。

理論上，可以有一個通用實作 `impl<'a, T> Allocator for T where &'a T: Allocator`，但編譯器目前不幸地無法處理這個情況。

`Allocator` 特徵定義了一些具有泛型引數的函式。它們純粹是便利函式，但如果全域配置器覆蓋了它們，當透過 `Heap` 型別使用時，自訂的實作將不會被呼叫。這可能令人感到困惑。

## 替代方案
[alternatives]: #alternatives

我們可以定義一個獨立的 `GlobalAllocator` 特徵，其方法接受 `&self`，以避免為參照實作的奇特需求。不過這確實需要將 `Allocator` 的部分或全部 API 介面和文件複製到第二個只在接收者型別上有差異的特徵中。

`GlobalAllocator` 特徵也可以負責單純回傳一個實作 `Allocator` 的型別。這避免了其他方案中的重複或為參照實作的奇特問題，但在沒有 HKT（高階型別）的情況下無法以合理的方式定義，而且這是一層有些奇怪的間接層。

## 未解決的問題
[unresolved]: #unresolved-questions

`System` 和 `Heap` 是否是 `std::heap` 中兩個 `Allocator` 實作的正確名稱？

`std::heap` 是否也應該提供轉發到全域配置器的自由函式？
