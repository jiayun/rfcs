> 本文為 [RFC 1513](https://rust-lang.github.io/rfcs/1513-less-unwinding.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `panic_runtime`
- Start Date: 2016-02-25
- RFC PR: [rust-lang/rfcs#1513](https://github.com/rust-lang/rfcs/pull/1513)
- Rust Issue: [rust-lang/rust#32837](https://github.com/rust-lang/rust/issues/32837)

## 摘要
[summary]: #summary

將 panic 實作為中止（abort）的功能穩定化。

* 將 `-Z no-landing-pads` 旗標以 `-C panic=strategy` 的名稱穩定化
* 實作數個類似自訂記憶體配置器的不穩定功能，以便在最終產品生成前替換 panic 的實作。
* 在 Cargo 的 `[profile.dev]` 中新增選項，用於設定 panic 的實作方式。

## 動機
[motivation]: #motivation

Rust 中的 panic 長期以來都是以能夠在特定邊界（例如執行緒邊界）被捕捉的方式實作。這對於隔離 Rust 程式碼中的失敗非常有用，例如：

* 伺服器可以避免關閉整個行程，而只需關閉單一請求。
* 嵌入式 Rust 函式庫可以避免關閉整個行程，而改以優雅的方式通知呼叫者發生了內部邏輯錯誤。
* Rust 應用程式可以從各種元件中隔離失敗。其中的經典範例是 Servo 可以為解碼失敗的圖片顯示「紅色 X」，而不是中止整個瀏覽器或終止整個頁面。

雖然這些都是可恢復 panic 有用的範例，但許多應用程式在恢復 panic 時並不理想，或不會帶來任何生產力：

* 使用 `Result` 進行錯誤處理的 Rust 應用程式通常使用 `panic!` 來表示致命錯誤，在這種情況下*應該*關閉行程。
* 許多應用程式根本無法從內部斷言失敗中恢復，因此不必嘗試恢復。
* 為了實作可恢復的 panic，編譯器和標準函式庫使用了一種稱為堆疊展開（stack unwinding）的方法。然而，編譯器必須生成程式碼來支援這種展開，這會花費程式碼生成和最佳化的時間。
* 低階應用程式通常根本不使用展開，因為沒有堆疊展開器（例如作業系統核心）。

> **注意**：作為停用額外程式碼生成所帶來的編譯時間和物件大小節省的參考，將 Cargo 作為函式庫編譯快了 11%（從 18 秒降至 16 秒），大小減少了 13%（從 15MB 降至 13MB）。相當可觀的提升！

總體而言，恢復 panic 的能力是需要在應用程式層級而非語言層級決定的事情。目前編譯器不支援以穩定的方式將 panic 轉換為行程中止，而本 RFC 的目的就是新增這樣一個途徑。

然而，對於這樣一個重要的程式碼生成選項（例如例外是否可以被捕捉），很容易陷入將混合編譯模式的函式庫連結在一起的情況，導致奇怪或未知的錯誤。本 RFC 提出了一個類似自訂記憶體配置器設計的方案來緩解這種情況。

## 詳細設計
[design]: #detailed-design

本 RFC 的主要目標是開發一套管理希望停用展開功能之 crate 的工作流程。本 RFC 旨在為這些 crate 如何與整個生態系統互動提供完整的願景。這個設計的大部分將類似於[自訂記憶體配置器 RFC][custom-allocators]。

[custom-allocators]: https://github.com/rust-lang/rfcs/blob/master/text/1183-swap-out-jemalloc.md

### 高層設計

本節作為本 RFC 所提出設計的高層概覽。連結的小節提供了每個步驟更完整的說明。

* 編譯器將有一個[新的穩定旗標](#new-compiler-flags)，`-C panic`，用於設定展開相關程式碼的生成方式。
* 將在編譯器中新增[兩個新的不穩定屬性](#panic-attributes)：`#![needs_panic_runtime]` 和 `#![panic_runtime]`。標準函式庫需要一個執行期，並且會延遲連結到帶有 `#![panic_runtime]` 的 crate。
* 帶有 `#![panic_runtime]` 標籤的[兩個不穩定 crate](#panic-crates) 將作為 panic 的執行期實作進行發布，分別是 `panic_abort` 和 `panic_unwind` crate。前者將把所有 panic 轉換為行程中止，而後者則與今天一樣透過系統堆疊展開器實作展開。
* [Cargo 將獲得](#cargo-changes)在 `[profile.foo]` 區段中的一個新 `panic` 選項，以指示該設定檔應如何編譯 panic 支援。

### 新的編譯器旗標

此設計的第一個元件是為編譯器提供一個**穩定的**旗標，用於設定 panic 相關程式碼的生成方式。這將以如下形式穩定化：

```
$ rustc -C help

Available codegen options:

    ...
    -C             panic=val -- strategy to compile in for panic related code
    ...
```

目前將支援兩種策略：

* `unwind` - 這是編譯器今天透過 `invoke` LLVM 指令預設實作的方式。
* `abort` - 這將實作今天 `-Z no-landing-pads` 所做的事情，即停用 `invoke` 指令並在所有地方改用 `call`。

如果未指定，此程式碼生成選項將預設為 `unwind`（即今天的行為），並且該值將被編碼到 crate 的元資料中。此選項在設計時考慮到了可擴展性，以便在我們未來實作某些功能時支援更多 panic 策略（基於回傳值的展開至少是另一種可能的選項）。

### Panic 屬性

與[自訂記憶體配置器][allocator-attributes]非常相似，將在編譯器中新增兩個**不穩定的** crate 屬性：

[allocator-attributes]: https://github.com/rust-lang/rfcs/blob/master/text/1183-swap-out-jemalloc.md#new-attributes

* `#![needs_panic_runtime]` - 表示此 crate 需要「panic 執行期」才能正確連結。這將附加到標準函式庫，不打算附加到任何其他 crate。
* `#![panic_runtime]` - 表示此 crate 是 panic 的執行期實作。

與記憶體配置器一樣，編譯器對這些屬性施加了一些限制：

* 任何 crate 的有向無環圖（DAG）中最多只能包含一個 `#![panic_runtime]` 的實例。
* 從帶有 `#![needs_panic_runtime]` 標籤的 crate 到帶有 `#![panic_runtime]` 標籤的 crate 之間會建立隱式依賴邊。與往常一樣，不允許迴圈（例如，panic 執行期不能依賴 libstd）。
* 包含帶有 `#![needs_panic_runtime]` 標籤之 crate 的完整產物必須包含一個 panic 執行期。這包括可執行檔、動態函式庫和靜態函式庫。如果沒有明確連結 panic 執行期，則編譯器將選擇適當的執行期注入。
* 最後，編譯器將確保 panic 執行期和編譯模式不會不匹配。對於最終產品（不是 rlib 的輸出），panic 執行期的 `-C panic` 模式必須與最終產品本身相符。如果 panic 模式為 `abort`，則不執行其他驗證，否則 DAG 中的所有 crate 必須具有相同的 `-C panic` 值。

這些限制的目的是解決在切換 panic 策略時出現的一些問題。例如，使用中止 panic 的 crate 就不必連結到展開的執行期支援，或者 rustc 將禁止意外混合 panic 策略。

本 RFC 不會詳細說明 panic 執行期的實際 API。這些新屬性將是不穩定的，因此 API 本身也將是不穩定的。然而，可以說的是，就像自訂記憶體配置器一樣，panic 執行期將實作一些對需要 panic 執行期之 crate 已知的公開 `extern` 符號，這就是它們溝通和連結的方式。

### Panic Crate

將為每個目標平台的發行版新增兩個**不穩定的**新 crate：

* `panic_unwind` - 這是從標準函式庫中提取的當前 panic 實作。它將使用與所有當前平台上已實作的相同堆疊展開機制。
* `panic_abort` - 這是 panic 的新實作，將簡單地把展開轉換為行程中止。此 crate 不需要任何執行期支援。

編譯器將假定這些 crate 會針對每個也發布了標準函式庫的平台進行發布（即帶有 `#![needs_panic_runtime]` 的 crate）。

### 編譯器預設值

編譯器將附帶一些預設值，這些預設值會影響 Rust 程式中 panic 執行期的選擇方式。具體來說：

* `-C panic` 選項將預設為**unwind**，與今天相同。
* libtest crate 將明確連結到 `panic_unwind`。libtest 實作的測試執行器依賴於將 panic 等同於失敗，如果將 panic 轉換為中止，則無法運作。
* 如果沒有明確選擇 panic 執行期，編譯器將採用以下邏輯來決定注入哪個 panic 執行期：

  1. 如果 DAG 中的任何 crate 使用 `-C panic=abort` 編譯，則將注入 `panic_abort`。
  2. 如果 DAG 中的所有 crate 都使用 `-C panic=unwind` 編譯，則注入 `panic_unwind`。

### Cargo 變更

為了向 Cargo 專案匯出這個新功能，將在清單的 `[profile]` 區段中新增一個新選項：

```toml
[profile.dev]
panic = 'unwind'
```

這將使 Cargo 為 crate 圖中的所有 `rustc` 呼叫傳遞 `-C panic=unwind`。但是，Cargo 將具有特殊知識，即對於 `cargo test`，它不能傳遞 `-C panic=abort`。

## 缺點
[drawbacks]: #drawbacks

* 自訂記憶體配置器的實作在編譯器中並非易事，而本 RFC 的大部分內容本質上是相同的事情。可能可以利用類似的基礎設施來降低實作複雜度，但這對於一個相對次要的選項來說，無疑是對編譯器的一個重大變更。然而，反對意見是，以有原則的方式停用展開提供了更高品質的錯誤訊息，防止了錯誤情況，並為今天許多 Rust 使用者提供了立即的好處。

* 標準函式庫的二進位發行版不會從現在的狀態改變。換句話說，標準函式庫（以及像 libcore 這樣的依賴 crate）將使用 `-C panic=unwind` 編譯。這為最終停用展開的應用程式引入了額外程式碼膨脹或錯過最佳化的機會。然而，發行版*遠遠*更容易，因為只有一份標準函式庫，我們不必依賴任何其他形式的基礎設施。

* 這代表了記憶體配置器開始引入的 `#![needs_foo]` 和 `#![foo]` 風格系統的擴散。這可能表明了標準函式庫的更深層次需求，或者顯示了標準函式庫中的策略需要改變。如果標準函式庫是一個 crates.io 的 crate，它可以說應透過 Cargo 功能來支援這些選項，但沒有這個選項，這是為標準函式庫實作這些開關的最佳方式嗎？

## 替代方案
[alternatives]: #alternatives

* 目前，本 RFC 允許在 crate 圖中混合多個 panic 執行期，只要實際的執行期是使用 `-C panic=abort` 編譯的。這樣做主要是為了立即從 `-C panic=abort` 中獲益，即使我們發布的標準函式庫仍然會編譯包含展開支援（使用 `-C panic=unwind` 編譯）。然而，在不遠的將來，我們可能已準備好發布使用不同設定檔編譯的多份標準函式庫二進位副本。我們可能能夠代表編譯器收緊這個限制，要求 DAG 中的所有 crate 具有相同的 `-C panic` 編譯模式，但不幸的是，從我們預編譯的 nightly 版本的使用者來看，實作此 RFC 不會帶來立即的好處。

  此替代方案另外也可以被視為一個缺點。目前尚不清楚未來的 libstd 發行機制將是什麼樣子，以及本 RFC 如何與之互動。透過編譯器開關或 Cargo 設定檔選項穩定化停用展開，可能最終無法與我們追求發布多個標準函式庫的策略良好配合。

* 我們可以不使用本 RFC 中的 panic 執行期支援，而是發布兩份不同的標準函式庫副本，其中一份簡單地將 panic 轉換為中止而不是展開。不幸的是，這對 Cargo 或編譯器來說非常難以追蹤，以確保 panic 轉換方式的程式碼生成選項在 crate 圖的其餘部分中傳播。此外，可能很容易混淆不同 panic 策略的 crate。

## 未解決的問題
[unresolved]: #unresolved-questions

* 展開的一種可能實作方式是透過基於回傳值的旗標。本 RFC 的大部分內容設計時都打算支援任意的展開實作，但目前尚不清楚它是否過於偏向 panic 要麼是展開要麼是中止。

* Cargo 目前的實作意味著設定檔選項的簡單實作將導致在指定 `panic = 'abort'` 的專案中，`cargo build` 和 `cargo test` 之間重新編譯。這可以接受嗎？Cargo 是否應該快取 crate 的兩份副本？
