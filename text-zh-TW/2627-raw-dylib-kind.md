> 本文為 [RFC 2627](https://rust-lang.github.io/rfcs/2627-raw-dylib-kind.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `raw_dylib_kind`
- Start Date: 2019-01-22
- RFC PR: [rust-lang/rfcs#2627](https://github.com/rust-lang/rfcs/pull/2627)
- Rust Issue: [rust-lang/rust#58713](https://github.com/rust-lang/rust/issues/58713)

## 摘要
[summary]: #summary

擴充 `#[link]` 屬性，新增一個用於 Windows 的 `kind="raw-dylib"` 種類，為附加的 `extern` 區塊中的項目產生 idata 節區，使其可以在不連結匯入函式庫的情況下進行連結。同時新增 `#[link_ordinal]` 屬性，用於指定實際上以序號（ordinal）形式匯出的符號。

## 動機
[motivation]: #motivation

[dll]: https://en.wikipedia.org/wiki/Dynamic-link_library

傳統上，若要連結 [dll]，程式必須實際連結到匯入函式庫（import library）。例如，若要依賴 `kernel32.dll` 中的某些符號，程式需要連結到 `kernel32.lib`。然而，這要求正確的匯入函式庫必須可供連結使用，而對於僅以 dll 形式發布的第三方函式庫，建立匯入函式庫可能相當困難，尤其是 `lib.exe` 無法為 `stdcall` 符號建立匯入函式庫。

然而，此功能真正的優勢在於：符號將*保證*來自指定的 dll。目前，連結是一個非常棘手的過程，若多個函式庫提供相同的符號，連結器會選擇其中一個來提供該符號，而使用者幾乎無法控制這個選擇。使用 `kind="raw-dylib"` 後，使用者可以確保符號來自指定的 dll。

有時，一個 crate 可能確切知道它想連結的 dll，但最終連結的匯入函式庫卻是未知的。特別是 Windows SDK 提供的 `d3dcompiler.lib` 可能會連結到數個不同版本的 d3dcompiler dll，取決於使用者安裝的 Windows SDK 版本。`kind="raw-dylib"` 可以讓 `winapi` 連結到特定版本的 dll，並確保符號對應正確版本。

這也可以讓 `winapi` 不再需要為 `pc-windows-gnu` 目標捆綁匯入函式庫，為使用者節省頻寬和磁碟空間。

## 指南層次的說明
[guide-level-explanation]: #guide-level-explanation

當嘗試連結 Windows dll 時，`dylib` 種類有時可能不適用，此時可以改用 `kind="raw-dylib"`。`kind="raw-dylib"` 的核心要求是 dll 必須具有穩定的 ABI。以下是使用 `kind="raw-dylib"` 的一些合理情境：

* 你已對為含有 `stdcall` 函式的 dll 建立匯入函式庫感到不耐煩。
* 你陷入了連結地獄，多個匯入函式庫提供相同的符號，但來自不同的 dll。
* 你確切知道需要從哪個 dll 取得符號，但不知道匯入函式庫會給你哪個版本的 dll。
* 你是 `winapi` 的維護者。

以下是使用範例：

```rust
#[cfg(windows)]
#[link(name = "kernel32.dll", kind = "raw-dylib")]
#[allow(non_snake_case)]
extern "system" {
    fn GetStdHandle(nStdHandle: u32) -> *mut u8;
}
```

某些符號只能以序號形式從 dll 匯出，此時可以使用 `#[link_ordinal(..)]`：

```rust
#[cfg(windows)]
#[link(name = "ws2_32.dll", kind = "raw-dylib")]
#[allow(non_snake_case)]
extern "system" {
    #[link_ordinal(116)]
    fn WSACleanup() -> i32;
}
```

## 參考層次的說明
[reference-level-explanation]: #reference-level-explanation

新增一個 `#[link_ordinal]` 屬性，接受單一個無後綴的整數值，例如 `#[link_ordinal(116)]`。它只能在使用 `kind="raw-dylib"` 的 extern 區塊中的符號上指定。

為 `link` 屬性的 `kind` 屬性新增可能的值 `raw-dylib`。當指定此種類時，`name` 必須明確包含副檔名。此外，對於關聯 extern 區塊中的所有項目，Rust 將*保留*符號的名稱修飾（mangle），而非使用未修飾的符號。Rust 會產生一個 idata 節區，將*已修飾*的符號對應到指定 dll 中的符號。idata 節區所對應的 dll 符號取決於該項目上指定的屬性：

* 若指定了 `#[link_ordinal]`，idata 節區將把已修飾的符號對應到 dll 中指定的序號。
* 若指定了 `#[link_name]`，idata 節區將把已修飾的符號對應到 dll 中指定的名稱，不添加任何呼叫慣例裝飾（calling convention decoration）。若需要呼叫慣例裝飾，必須在 `#[link_name]` 屬性的值中明確指定。
* 若同時指定了 `#[link_ordinal]` 和 `#[link_name]`，將產生錯誤。
* 若 `#[link_ordinal]` 和 `#[link_name]` 都未指定，idata 節區將把已修飾的符號對應到 dll 中其未修飾的等效符號。未修飾的符號將*不會*帶有呼叫慣例裝飾。
* 若指定了 `#[no_mangle]`，將產生錯誤。

[idata section]: https://docs.microsoft.com/en-us/windows/desktop/debug/pe-format#the-idata-section
[import libraries]: https://docs.microsoft.com/en-us/windows/desktop/debug/pe-format#import-library-format

所產生的 [idata section] 等同於 [import libraries] 中的 idata 節區，應能讓連結器產生相同的程式碼。

## 缺點
[drawbacks]: #drawbacks

透過新的 `kind` 和用於指定序號的新屬性，增加了語言的複雜性。

## 理由與替代方案
[alternatives]: #alternatives

本 RFC 提案允許完全控制從 dll 連結符號，語法盡可能接近現有的 extern 區塊。

目前除了維持現狀之外，尚無已知的替代方案。

## 先前技術
[prior-art]: #prior-art

許多非原生語言具有從 dll 匯入符號的能力，但這使用的是語言執行時期（runtime）的動態載入，與此處提案的方式不同。

Delphi 是一種原生語言，具有在不使用匯入函式庫的情況下從 dll 匯入符號的能力。

## 未解決的問題
[unresolved]: #unresolved-questions

是否存在未解決的問題，本身就是一個未解決的問題。

## 未來的可能性
[future-possibilities]: #future-possibilities

* 有了本 RFC 所描述的功能，我們將更接近為 Windows 建立完全獨立的純 Rust 目標平台，不依賴任何外部函式庫（除了對系統函式庫執行時期依賴這個明顯且不可避免的情況），從而實現輕鬆安裝和輕鬆交叉編譯。
    * 若果真如此，我們將不再需要假裝 pc-windows-gnu 工具鏈是獨立的，也能完全停止捆綁 MinGW 位元組，改為使用使用者自己的 MinGW 安裝，從而解決一批問題，例如 [rust-lang/rust#53454](https://github.com/rust-lang/rust/issues/53454)。
    * 同樣地，有了那個純 Rust 目標，使用者將不再抱怨為了連結 Rust 二進位檔而必須安裝數 GB 的 VC++。
* 此功能未來的擴充可能是選擇性地延遲載入此類外部函式，因為 Rust 自然具備執行此操作所需的所有資訊。這將允許使用者使用可能不存在的函式，並能為較舊版本撰寫回退程式碼。
* 另一個未來擴充是將此功能擴展到其他平台上的共享函式庫，因為它們也能從更精確的連結控制中獲益。例如，在 Linux 和其他使用 ELF 共享函式庫的平台上，編譯器將為指定的共享函式庫名稱產生一個 ELF `NEEDED` 條目，並為每個宣告的函式產生一個未定義符號。（在 ELF 平台上，使用 `link_ordinal` 屬性將產生錯誤。）在此類平台上，`link_name` 屬性也可以指定包含符號版本的符號名稱，包括 `@@`。
    * 然而，Windows 應是優先目標，釐清其他平台支援的細節**不應**阻礙此功能在 Windows 上的實作與穩定化。
