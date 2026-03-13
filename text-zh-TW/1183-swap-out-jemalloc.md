> 本文為 [RFC 1183](https://rust-lang.github.io/rfcs/1183-swap-out-jemalloc.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `allocator`
- Start Date: 2015-06-27
- RFC PR: [rust-lang/rfcs#1183](https://github.com/rust-lang/rfcs/pull/1183)
- Rust Issue: [rust-lang/rust#27389](https://github.com/rust-lang/rust/issues/27389)

## 摘要

為編譯器新增覆蓋預設記憶體配置器的支援，允許在 Rust 程式中使用不同的配置器作為預設值。此外，也將動態函式庫和靜態函式庫的預設配置器從 jemalloc 切換為使用系統的 malloc。

*注意：* 本 RFC 已被 [RFC 1974][] 取代。

## 動機

請注意，這個問題[過去曾被大量討論][babysteps]，本 RFC 的核心內容來自 Niko 的文章。

[babysteps]: http://smallcultfollowing.com/babysteps/blog/2014/11/14/allocators-in-rust/

目前所有 Rust 程式預設都使用 jemalloc 作為配置器，因為它是一個相當合理的預設選擇——通常比系統預設配置器快得多。然而，當要將 Rust 程式碼嵌入其他執行環境時，這就不太理想了。使用 jemalloc 意味著 Rust 會使用一個配置器，而宿主應用程式（例如 Ruby、Firefox 等）則會使用另一個獨立的配置器。在同一個行程中有兩個配置器通常會降低效能，且不建議這樣做，因此 Rust 工具鏈需要提供一種方式來設定配置器。

除了完全使用不同的配置器之外，部分 Rust 程式可能只想對記憶體配置操作加以監測，或嵌入額外的功能（例如記憶體追蹤統計）。目前這相當困難，而自訂的配置方案將可滿足此需求。

## 詳細設計

高層次設計可以在[這份 gist][gist] 中找到，但本 RFC 旨在進一步闡述這個想法，讓編譯器實作的面貌更加具體。這一節有一份[範例實作][impl]可供參考。

[gist]: https://gist.github.com/alexcrichton/41c6aad500e56f49abda
[impl]: https://github.com/alexcrichton/rust/tree/less-jemalloc

### 高層次設計

本 RFC 的設計從宏觀角度（以下稱為「高層次」）來看，[先前已概述][gist]如下：

1. 定義一組對應到 `alloc::heap` 中所規定 API 的符號。`liballoc` 函式庫將直接呼叫這些符號。請注意，這意味著每個符號都會接收配置大小等資訊。
2. 建立兩個實作這些配置相關函式的墊片函式庫。每個墊片以靜態函式庫的形式隨編譯器一起發布。其中一個墊片會重新導向到系統配置器，另一個則會打包一份 jemalloc 的建置版本，並透過 Rust 墊片重新導向到 jemalloc。
3. 中間產物（rlib）不會解析這個依賴，它們只是留待後續處理。
4. 在產生「最終產物」時，rustc 預設會連結兩種墊片之一：
    * 若產生的是靜態函式庫（staticlib）或動態函式庫（dylib），則連結系統墊片。
    * 若產生的是執行檔且所有依賴都是 rlib，則連結 jemalloc 墊片。

最終的連結步驟是可選的，若有需要，可以在此時連結任何符合規範的配置器。

### 新屬性

將為編譯器新增兩個**不穩定**的屬性：

* `#![needs_allocator]` 表示一個函式庫需要「配置符號」才能成功連結。此屬性將附加到 `liballoc`，其他函式庫不需要標記此屬性。此外，大多數 crate 不需要擔心這個屬性，因為它們會間接連結到 liballoc。
* `#![allocator]` 表示一個 crate 是配置器 crate。目前也用於將 FFI 函式標記為「配置函式」，以便利用更多 LLVM 優化。

所有實作 Rust 配置 API 的 crate 都必須以 `#![allocator]` 標記，才能被正確識別和處理。

### 新 Crate

將在標準發行版中新增兩個**不穩定**的 crate：

* `alloc_system` 是一個標有 `#![allocator]` 的 crate，會將配置請求重新導向到系統配置器。
* `alloc_jemalloc` 是另一個配置器 crate，會打包一份靜態的 jemalloc 副本，並將配置重新導向到它。

這兩個 crate 都可以手動連結使用，但在穩定版 Rust 中一開始不會開放使用。

### 配置函式

每個標有 `#![allocator]` 的 crate 都應提供 Rust 所使用的完整配置函式集，定義如下：

```rust
extern {
    fn __rust_allocate(size: usize, align: usize) -> *mut u8;
    fn __rust_deallocate(ptr: *mut u8, old_size: usize, align: usize);
    fn __rust_reallocate(ptr: *mut u8, old_size: usize, size: usize,
                         align: usize) -> *mut u8;
    fn __rust_reallocate_inplace(ptr: *mut u8, old_size: usize, size: usize,
                                 align: usize) -> usize;
    fn __rust_usable_size(size: usize, align: usize) -> usize;
}
```

所有這些符號的確切 API 均視為**不穩定**（因此有前綴 `__`）。目前這與 `liballoc` 的預期一致。編譯器目前不會對 `#![allocator]` crate 進行型別檢查，以確保這些符號已定義且具有正確的簽名。

另請注意，若要在 Rust crate 中定義上述 API，其形式大致如下：

```rust
#[no_mangle]
pub extern fn __rust_allocate(size: usize, align: usize) -> *mut u8 {
    /* ... */
}
```

### `#![allocator]` 的限制

配置器 crate（即標有 `#![allocator]` 的 crate）不允許間接依賴標有 `#![needs_allocator]` 的 crate。這樣做會引入循環依賴，難以連結，且極有可能導致無限遞迴。

編譯器也不會立即驗證標有 `#![allocator]` 的 crate 是否確實定義了適當的配置 API；反之，若一個 crate 定義了配置 API，編譯器也不會驗證它是否標有 `#![allocator]`。這意味著 `#![allocator]` 對編譯器的唯一作用，是發出不應連結預設配置器的訊號。

### 預設配置器規格

目標規格（target specifications）將擴充兩個鍵值：`lib_allocation_crate` 和 `exe_allocation_crate`，分別描述各目標平台這兩類產物的預設配置器 crate。編譯器預設將所有目標的兩種情境都導向 `alloc_system`，但在 OSX、Bitrig、DragonFly、FreeBSD、Linux、OpenBSD 和 GNU Windows 上的執行檔將使用 `alloc_jemalloc`。值得注意的是，MSVC **不**會預設對執行檔使用 jemalloc（目前我們未在 MSVC 上建置 jemalloc）。

### 注入配置器

如前所述，編譯器會在必要時將配置器注入到當前的編譯中。然而，編譯器無法盲目地這樣做，因為這很容易導致連結錯誤（或更糟的情況：出現兩個配置器），因此它會採用一些啟發式方法，只在必要時才注入配置器。編譯器對任何特定編譯所採取的步驟如下：

* 若依賴圖中沒有任何 crate 標有 `#![needs_allocator]`，則編譯器不注入配置器。
* 若僅產生 rlib，則不注入配置器。
* 若有任何標有 `#[allocator]` 的 crate 已被明確連結（例如透過直接或間接的 `extern crate` 陳述式），則不注入配置器。
* 若明確連結了兩個配置器，則產生錯誤。
* 若僅產生執行檔，則注入目標的 `exe_allocation_crate` 值；否則注入 `lib_allocation_crate`。

編譯器也會記錄被注入的 crate 是已注入的，以便後續編譯知道 rlib 在執行期實際上不需要那個被注入的 crate（從而允許覆蓋它）。

### 實際使用中的配置器

大多數以 Rust 撰寫的函式庫完全不會與本 RFC 所提出的方案互動，因為它們不會明確連結配置器，且通常編譯為 rlib。若有 Rust 動態函式庫被用作依賴，其原有的配置器選擇會在 crate 圖中傳播，但這種情況很少發生（除了編譯器本身，它將繼續使用 jemalloc）。

嵌入到其他執行環境的 crate 作者，預設將開始使用系統配置器，無需任何額外標注。若他們希望將 Rust 的記憶體配置導向與宿主應用程式相同的來源，可以撰寫一個 crate 並將其連結進來。

最後，配置器的提供者只需提供一個 crate 即可，然後應用程式和 / 或函式庫可以像平常一樣依賴它，從而明確使用該配置器。

## 缺點

本 RFC 為編譯器和標準發行版新增了相當大量的 API 表面積，但這些 API 都可以以 `#[unstable]` 的形式引入，因此我們可以慢慢穩定化，或許只會隨著時間推移穩定化其中的一部分。

配置器 crate 無法連結到標準函式庫（或 libcollections）這一限制，可能對定義配置器的人機工程學造成一定程度的影響，但配置器本來就是一類非常小眾的函式庫，無論如何最終都會自行定義資料結構。

crates.io 上的函式庫可能會不小心連結到某個配置器，卻實際上沒有使用其任何特定 API（除了標準配置符號之外），從而迫使間接依賴者在不知情的情況下使用該配置器。

本 RFC 未規定透過命令列替換配置器的能力，而這確實是可行的，有時比直接修改原始碼更為方便。

定義了配置器 API（例如定義了相關符號），卻忘記加上 `#![allocator]` 標注，可能導致編譯器最終連結兩個配置器，進而造成難以除錯的連結錯誤。

## 替代方案

可以將編譯器對配置器的了解大幅簡化，改用編譯器旗標來開關注入功能，然後由應用程式負責在旗標關閉時定義必要的符號。然而，本 RFC 目前的實作並不被認為過於侵入性，而「一切都只是 crate」的優點似乎值得編譯器承擔這些微小的複雜性。

許多名稱（例如 `alloc_system`）都有多種替代方案，屬性和函式的命名或許可以遵循更強的慣例。

## 未解決的問題

這樣做是否能讓 jemalloc 在 Linux 上建置時不加前綴？這將使我們能夠把 LLVM 的記憶體配置導向 jemalloc，那會相當不錯！

BSD 類系統是否應該預設使用 Rust 的 jemalloc？它們當中許多都將 jemalloc 作為系統配置器，甚至支援我們從 jemalloc 使用的特殊 API。

## 接受後的更新

*注意：* 本 RFC 已被 [RFC 1974][] 取代。

[RFC 1974]: https://github.com/rust-lang/rfcs/blob/master/text/1974-global-allocators.md
