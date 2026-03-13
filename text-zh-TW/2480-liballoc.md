> 本文為 [RFC 2480](https://rust-lang.github.io/rfcs/2480-liballoc.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `liballoc`
- Start Date: 2018-06-14
- RFC PR: [rust-lang/rfcs#2480](https://github.com/rust-lang/rfcs/pull/2480)
- Rust Issue: [rust-lang/rust#27783](https://github.com/rust-lang/rust/issues/27783)

## 摘要
[summary]: #summary

穩定化 `alloc` crate。

此 crate 提供標準函式庫中需要全域配置器（allocator）的功能子集（不同於 `core` crate），以及配置錯誤處理器（allocation error handler），但不包含其他作業系統功能（不同於 `std` crate）。


## 動機
[motivation]: #motivation

### 背景：`no_std`

在某些環境中 `std` crate 不可用：完全沒有作業系統的微控制器、核心空間（kernel-space）程式碼等。`#![no_std]` 屬性允許 crate 不隱式連結 `std`，改為使用 `core`，僅包含不具執行期依賴的功能子集。

### 帶有配置器的 `no_std`

`core` crate 甚至不假設堆積記憶體（heap memory）的存在，因此排除了像 `Vec<T>` 這樣的標準函式庫型別。然而，有些環境確實擁有堆積記憶體配置器（可能以 `malloc` 和 `free` C 函式的形式），即使它們沒有檔案、執行緒或任何可以稱為作業系統或核心的東西。也可以在 [Rust 函式庫中定義一個][wee-alloc]，最終由固定大小的靜態位元組陣列支援。

一個介於「完整的 `std`」和「僅有 `core`」之間的標準函式庫中間子集，可以服務於這類環境。

[wee-alloc]: https://github.com/rustwasm/wee_alloc

### 函式庫

2018 年有一個[協同推動][coordinated push]，致力於讓 `no_std` 應用程式與 Stable Rust 相容。截至撰寫本文時，這項工作尚未全部完成。例如，[`#[panic_implementation]`][panic-impl] 是 `no_std` 所需的，但仍不穩定。因此看起來這個 RFC 似乎沒有解鎖任何新功能，因為 `no_std` 應用程式無論如何仍需使用 Nightly。

[coordinated push]: https://github.com/rust-lang-nursery/embedded-wg/issues/42
[panic-impl]: https://github.com/rust-lang/rust/issues/44489

直接的影響可以在函式庫生態系統中找到。今日許多通用函式庫與 Stable Rust 相容，也有潛在使用者要求它們與 `no_std` 環境相容。

對於本質上是關於使用例如 TCP socket 或執行緒的函式庫，這可能不可行。

對於恰好只使用 `std` 中同時也存在於 `core` 的部分的函式庫（且願意承諾持續如此），這相對容易：在 crate 中加入 `#![no_std]`，並將路徑中的 `std::` 改為 `core::`。

而這裡同樣存在中間情況：一個函式庫需要 `Vec<T>` 或其他涉及堆積記憶體的東西，但不需要 `std` 中不在 `core` 裡的其他部分。今日，為了不失去與 Stable 的相容性，這樣的函式庫需要將 `no_std` 相容性設為選擇性的 feature flag：

```rust
#![no_std]

#[cfg(feature = "no_std")] extern crate alloc;
#[cfg(not(feature = "no_std"))] extern crate std as alloc;

use alloc::vec::Vec;
```

但發布一個使用不穩定功能的函式庫——即使是選擇性的——帶有一個期望，即當這些功能改變時會被及時更新。有些維護者不願意承諾這一點。

透過這個 RFC，函式庫的程式碼可以簡化為：

```rust
#![no_std]

extern crate alloc;

use alloc::vec::Vec;
```

……而且更重要的是，維護者可以仰賴 Rust 專案所做的穩定性承諾。


## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

### 對於函式庫

在 crate 中使用 `#![no_std]` 時，該 crate 不會隱式依賴 `std`，而是依賴 `core`。例如：

```diff
-use std::cell::RefCell;
+use core::cell::RefCell;
```

需要記憶體配置器的 API 在 `core` 中不可用。為了使用它們，`no_std` Rust 程式碼必須明確依賴 `alloc` crate：

```rust
#[macro_use] extern crate alloc;

use core::cell::RefCell;
use alloc::rc::Rc;
```

注意：`#[macro_use]` 會匯入 [`vec!`] 和 [`format!`] 巨集。

[`vec!`]: https://doc.rust-lang.org/alloc/macro.vec.html
[`format!`]: https://doc.rust-lang.org/alloc/macro.format.html

與 `std` 和 `core` 一樣，這個依賴不需要在 `Cargo.toml` 中宣告，因為 `alloc` 是標準函式庫的一部分，隨 Rust 一起發行。

`#![no_std]` crate 的隱式 prelude（自動進入作用域的項目集合）不假設 `alloc` crate 的存在，不同於預設的 prelude。因此這類 crate 可能需要明確匯入該 prelude 或特定項目。例如：

```rust
use alloc::prelude::*;

// 或

use alloc::string::ToString;
use alloc::vec::Vec;
```

### 對於程式¹

[¹] ……以及依賴圖的其他根節點，例如 `staticlib`。

與 `core` 相比，`alloc` crate 有兩個額外的要求：

* 一個全域堆積記憶體配置器。

* 一個配置錯誤處理器（不允許回傳）。例如，當配置器無法配置記憶體時，`Vec::push`（其自身的 API 是不可失敗的）會呼叫此處理器。

`std` 提供了這兩者。因此只要 `std` 存在於依賴圖中，即使圖中某些 crate 使用 `alloc` 而不使用 `std`，也不需要其他東西。

如果 `std` 不存在，則需要在依賴圖中的某處（不一定是根 crate）明確定義它們。

* [`#[global_allocator]` 屬性][global_allocator]，用於實作 `GlobalAlloc` trait 的型別的 `static` 項目上，定義全域配置器。它在 Rust 1.28 中已穩定。

* [追蹤 issue #51540] 提議了 `#[alloc_error_handler]` 屬性，用於簽名為 `fn foo(_: Layout) -> !` 的函式。截至撰寫本文時，此屬性已實作但尚未穩定。

[global_allocator]: https://doc.rust-lang.org/nightly/std/alloc/#the-global_allocator-attribute
[Tracking issue #51540]: https://github.com/rust-lang/rust/issues/51540


## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

`alloc` crate 已經存在（標記為不穩定），且其中每個公開 API 都已在 `std` 中可用。

除了 `alloc::prelude` 模組之外，自 [PR #51569] 起，模組結構是 `std` 的子集：每個以 `alloc::` 開頭的路徑在將該前綴替換為 `std::` 後仍然有效且指向相同項目（假設兩個 crate 都可用）。

此 RFC 提議的具體變更為：

* 穩定化 `extern crate alloc;`（即在 `src/liballoc/lib.rs` 頂部附近將 `#![unstable]` 改為 `#![stable]`）。

* 穩定化 `alloc::prelude` 模組及其內容（僅為已穩定項目的重新匯出）。

* 穩定化此 crate 所做的要求恰好不多不少就是上述的兩個：提供全域配置器和配置錯誤處理器。

  [提供配置錯誤處理器][Tracking issue #51540]的確切機制不在此 RFC 的穩定化範圍內。

  特別是，此 RFC 提議隨機性來源*不是* `alloc` crate 可以提出的要求。這與 [PR #51846] 的提議相反，意味著 `std::collections::hash_map::RandomState` 無法移入 `alloc`。

[追蹤 issue #27783] 追蹤「`std` 門面（facade）」：內容被重新匯出到 `std` 中但也獨立存在的 crate。其他此類 crate 已被移動、合併或穩定化，使得 `alloc` 是唯一剩餘的不穩定 crate。因此 #27783 可以作為此 RFC 的追蹤 issue，並在實作完成後關閉。

[PR #51569]: https://github.com/rust-lang/rust/pull/51569
[PR #51846]: https://github.com/rust-lang/rust/pull/51846
[Tracking issue #27783]: https://github.com/rust-lang/rust/issues/27783
[追蹤 issue #27783]: https://github.com/rust-lang/rust/issues/27783


標準函式庫的結構因此為：

* `core`：（幾乎）沒有執行期依賴，每個 Rust crate 都預期依賴它。
* `alloc`：需要全域記憶體配置器，透過 `#[global_allocator]` 屬性指定或由 `std` crate 提供。
* `std`：重新匯出 `core` 和 `alloc` 的內容，使非 `no_std` crate 不需要關心這三個 crate 之間的歸屬。依賴各種作業系統功能，如檔案、執行緒等。
* `proc-macro`：依賴編譯器的部分功能，通常僅在建置時使用（在程序巨集 crate 或 Cargo build script 中）。



## 缺點
[drawbacks]: #drawbacks

[追蹤 issue #27783] 是 `alloc` crate 以及歷史上一些其他 crate 的追蹤 issue。雖然我找不到太多相關討論，但我相信它至今一直保持不穩定，是因為對於在無限時間和資源下標準函式庫最終期望的 crate 結構存在不確定性。

特別是，我們是否應該有一個單一 crate，配合某種機制來選擇性地停用或啟用該 crate 的某些元件，取決於目標環境中可用的執行期依賴？在那個世界裡，`no_std` 屬性和 `std` 以外的標準函式庫 crate 將不再必要。

透過穩定化 `alloc` crate，我們承諾讓它及其公開 API「永遠」存在。


## 理由與替代方案
[alternatives]: #alternatives

### 單一 crate 標準函式庫

`core` 和 `no_std` 屬性已經穩定，因此在某種意義上，對於上述「純粹」版本的願景——`std` 真的是唯一存在的標準函式庫 crate——已經為時已晚。

將標準函式庫重新整合為一個 crate 可能仍然是[可取的][desirable]，而且可能仍然可行。`core` crate 可以用一組 `pub use` 重新匯出來替換，以維持與現有使用者的相容性。無論 `core` 最終的狀態如何，我們都可以對 `alloc` 做同樣的事。上述的 [PR #51569] 也希望使這更容易。

雖然我們希望保留這種可能性，但在撰寫本文時，並沒有在近期實作標準函式庫 crate 統一的具體計劃。因此，此 RFC 的唯一替代方案似乎是讓 `no_std` 的堆積配置在可預見的未來繼續處於不穩定的模糊狀態。

[desirable]: https://aturon.github.io/2018/02/06/portability-vision/#the-vision

### 要求隨機性

[PR #51569] 提議將隨機性來源加入 `alloc` crate 的其他要求中。這將允許將 `std::collections::hash_map::RandomState` 以及因此 `HashMap`（其以 `RandomState` 作為預設型別參數）移入 `alloc`。

此 RFC 選擇不這樣做，因為這會使得在隨機性來源不易取得的環境中難以使用例如 `Vec<T>`。

我希望語言最終能夠讓 `HashMap` 在 `alloc` 中不帶預設 hasher 型別參數，而在 `std` 中保持其目前的預設值。

雖然我不一定贊成繼續增加標準函式庫中 crate 的數量，但 `no_std` 中 `HashMap` 的另一個解決方案可能是另一個中間 crate，依賴 `alloc` 並加入隨機性來源的要求。

此外，透過此 RFC，應該可以讓 https://crates.io/crates/hashmap_core 與 Stable Rust 相容。該 crate 的缺點是，雖然基於相同程式碼的副本，但它在型別系統中是與 `std::collections::HashMap` 不相容的不同型別。


## 先前技術
[prior-art]: #prior-art

我不知道其他程式語言中有類似 `no_std` 的機制。

[Newlib] 是一個用於通常沒有作業系統的「嵌入式」系統的 C 函式庫。它無條件地透過 `malloc` 和相關函式提供記憶體配置器。

[Newlib]: https://sourceware.org/newlib/


## 未解決的問題
[unresolved]: #unresolved-questions

* 我是否在 [PR #51569] 中遺漏了什麼，使得 `alloc` 不是 `std` 的子集？歡迎其他人再次確認。

* 在穩定化之前是否應該重新命名此 crate？它並不獨佔記憶體配置相關的 API，因為 `core::alloc` 模組也存在。真正表徵它的是假設全域配置器可用。曾提議 `global_alloc` 這個名稱。（雖然此 crate 不僅包含全域配置器本身。）

* ~`alloc::prelude` 模組是否應該移至 `alloc::prelude::v1`？這將使 `alloc` 模組結構毫無例外地成為 `std` 的子集。然而，由於此 prelude 不是自動插入的，我們不太可能有第二個版本。在這個意義上，它更接近 `std::io::prelude` 而非 `std::prelude::v1`。~ 已在 [PR #58933] 中完成。

* 除了作為 `std` 的子集之外，`alloc` crate（本身）是否應該是 `core` 的超集？也就是說，它是否應該重新匯出 `core` 中定義的所有內容？參見 [PR #58175]，其提議在 `alloc::sync` 中重新匯出 `core::sync::atomic`。

[PR #58933]: https://github.com/rust-lang/rust/pull/58933
[PR #58175]: https://github.com/rust-lang/rust/pull/58175
