> 本文為 [RFC 0131](https://rust-lang.github.io/rfcs/0131-target-specification.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-06-18
- RFC PR: [rust-lang/rfcs#131](https://github.com/rust-lang/rfcs/pull/131)
- Rust Issue: [rust-lang/rust#16093](https://github.com/rust-lang/rust/issues/16093)

## 摘要

*注意：* 本 RFC 討論 `rustc` 的行為，而非任何語言本身的變更。

修改目標規格（target specification）的處理方式，使其對非預期的使用情境更具彈性。此外，新增對目標三元組（target triple）中「unknown」OS 的支援，提供一組適用於裸機（bare-metal）情境的最小目標規格。

## 動機

Rust 的重要使用情境之一是嵌入式系統、作業系統，或其他「裸機」軟體開發。目前，我們仍依賴 LLVM 的 split-stack 序言（prologue）來確保堆疊安全。在某些情況下，支援 LLVM 啟用此功能所需的條件（在 x86 上，需要特定的執行緒本地儲存設定）是不可能或不可取的。此外，將 `rustc` 移植到新平台需要修改編譯器，手動新增一個新的作業系統。

## 詳細設計

目標三元組由三個以連字號分隔的字串組成，末尾可選地附加第四個以連字號開頭的字串。第一個是架構，第二個是「廠商」（vendor），第三個是作業系統類型，可選的第四個是環境類型。理論上，這精確地指定了所產生的二進位檔案能夠在哪個平台上執行。這一切不由我們決定，而是由 LLVM 和其他工具決定。在裸機或類似環境中，基本上不存在作業系統，為了處理這種情況，目標三元組中引入了「unknown」的概念。當作業系統為「unknown」時，不假設存在任何執行期環境（包括動態連結、執行緒/執行緒本地儲存、IO 等）。

與其針對特殊處理列出特定目標，不如引入一個通用機制來指定目標三元組的某些特性。圍繞此規格重新設計目標的處理方式，包括內建目標。擴展 `--target` 旗標以接受目標規格的檔案名稱。目標規格旗標及其含義的表格如下：

* `data-layout`：所使用的 [LLVM 資料佈局](http://llvm.org/docs/LangRef.html#data-layout)。主要為了完整性而納入；修改此項不太可能被使用。
* `link-args`：無條件傳遞給連結器的引數。
* `cpu`：目標所使用的預設 CPU，可透過 `-C target-cpu` 覆蓋。
* `features`：預設啟用的目標功能，可透過 `-C target-features` 增補。
* `dynamic-linking-available`：是否允許 `dylib` crate 類型。
* `split-stacks-supported`：是否有執行期支援，使 LLVM 的 split stack 序言能如預期運作。
* `llvm-target`：傳遞給 LLVM 的目標。
* `relocation-model`：預設使用的重定位模型（relocation model）。
* `target_endian`、`target_word_size`：指定對應 `cfg` 變數所使用的字串。
* `code-model`：傳遞給 LLVM 的程式碼模型，可透過 `-C code-model` 覆蓋。
* `no-redzone`：停用任何堆疊紅區（stack redzone）的使用，可透過 `-C no-redzone` 覆蓋。

與其硬編碼每個目標的特定行為集合而沒有任何逸出手段，編譯器在決定如何為給定目標建置時也會使用此機制。處理流程如下：

1. 在內部映射表中查找目標三元組，若存在則載入該設定。若失敗，檢查目標名稱是否作為檔案存在，並嘗試載入。若檔案不存在，則在 `RUST_TARGET_PATH`（一個以冒號分隔的目錄清單）中查找 `<target>.json`。
2. 若指定了 `-C linker`，則使用它取代目標所指定的連結器。
3. 若給定了 `-C link-args`，則將其新增至目標所指定的連結引數。
4. 若指定了 `-C target-cpu`，則以其取代目標的 `cpu`。
5. 若指定了 `-C target-feature`，則將其新增至目標所指定的功能。
6. 若指定了 `-C relocation-model`，則以其取代目標的 `relocation-model`。
7. 若指定了 `-C code-model`，則以其取代目標的 `code-model`。
8. 若指定了 `-C no-redzone`，則以 true 取代目標的 `no-redzone`。

接著在編譯期間，這些資訊會在適當的位置使用，而非對列出所有已識別作業系統的枚舉進行比對。`target_os`、`target_family` 和 `target_arch` 等 `cfg` 變數將從傳遞給 rustc 的 `--target` 中提取。

## 缺點

增加了複雜度。然而，這非常靈活，讓人們能夠*極其輕鬆地*在新的或非標準目標上使用 Rust，而無需修改編譯器。rustc 是我所知道的唯一一個能夠做到這一點的編譯器。

## 替代方案

一個較不全面的方法是僅允許以 per-crate 為基礎停用 split stacks。另一個解決方案是新增一系列目標 `<arch>-unknown-unknown`，省略上述所有複雜性，但不允許輕鬆地擴展到新目標。
