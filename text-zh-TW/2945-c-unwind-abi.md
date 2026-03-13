> 本文為 [RFC 2945](https://rust-lang.github.io/rfcs/2945-c-unwind-abi.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`"C-unwind" ABI`
- 開始日期：2019-04-03
- RFC PR：[rust-lang/rfcs#2945](https://github.com/rust-lang/rfcs/pull/2945)
- Rust Issue：[rust-lang/rust#74990](https://github.com/rust-lang/rust/issues/74990)
- 專案小組：[FFI-unwind][project-group]

[project-group]: https://github.com/rust-lang/project-ffi-unwind

## 摘要
[summary]: #摘要

我們引入一個新的 ABI 字串 `"C-unwind"`，以允許從其他語言（例如 C++）unwind 至 Rust 框架，以及從 Rust unwind 至其他語言。

此外，我們為有限數量的先前未定義的情況定義了行為，這些情況發生在 unwind 操作到達具有非 `"Rust"`、非 `"C-unwind"` ABI 的 Rust 函式邊界時。

作為此規格的一部分，我們引入了[「Plain Old Frame」(POF)][POF-definition] 這個術語。這些是沒有待執行的解構子且可以被輕易釋放的框架。

本 RFC 未定義在被外部例外 unwind 的 Rust 框架中 `catch_unwind` 的行為。這是[專案小組][project-group]希望在未來 RFC 中指定的內容；因此，它目前是「待定」的（請參閱[「未解決的問題」][unresolved-questions]）。

## 動機
[motivation]: #動機

有些 Rust 專案需要跨語言 unwinding 來提供其所需的功能。一個主要的範例是 Wasm 直譯器，包括 Lucet 和 Wasmer 專案。

也有一些現有的 Rust crate（特別是對 `libpng` 和 `libjpeg` C 函式庫的包裝器）會跨 C 框架進行 `panic`。此類 unwinding 的安全性依賴於 Rust 的 unwinding 機制與 GCC、LLVM 和 MSVC 中的原生例外機制之間的相容性。儘管使用了相容的 unwinding 機制，目前的 `rustc` 實作假設 `extern "C"` 函式不能 unwind，這允許 LLVM 以此類 unwinding 構成未定義行為的假設進行最佳化。

此功能的需求先前已在其他 RFC 中討論過，包括 [#2699][rfc-2699] 和 [#2753][rfc-2753]。

### 關鍵設計目標

如[此篇 Inside Rust 部落格文章][inside-rust-requirements]所述，我們對任何跨語言 unwinding 設計有幾個要求。

[「關鍵設計目標分析」][analysis-of-design-goals]章節分析了目前的設計如何滿足這些限制條件。

* **從 `panic=unwind` 切換到 `panic=abort` 不能導致未定義行為：** 我們希望確保從 `panic=unwind` 切換到 `panic=abort` 永遠不會產生未定義行為（相對於 `panic=unwind`），即使依賴的函式庫觸發了 panic 或外部例外也是如此。
* **使用 `panic=abort` 進行最佳化：** 當使用 `panic=abort` 時，我們希望盡可能多地啟用程式碼大小最佳化。這意味著我們不應該必須產生 unwinding 表或其他此類結構，至少在大多數情況下是如此。
* **保留在使用 Rust ABI 時更改 Rust panic 傳播方式的能力：** 目前，Rust panic 使用原生 unwinding 機制傳播，但我們希望保留更改此機制的自由。
* **允許 Rust panic 穿越外部框架：** 一些專案希望能夠讓 Rust panic 穿越外部框架進行傳播。這些框架可能會也可能不會使用原生 unwinding 機制註冊自己的解構子。
* **允許外部例外穿越 Rust 框架傳播：** 同樣地，我們希望讓 C++ 程式碼（或其他語言）能夠拋出例外，這些例外將穿越 Rust 框架傳播，「如同」它們是 Rust panic 一樣（即執行解構子，或在 `unwind=abort` 的情況下中止程式）。
* **啟用使用 `longjmp` 的錯誤處理：**
  如上所述，一些現有的 Rust 函式庫依賴於跨 Rust 框架 `longjmp` 的能力來與 Ruby、Lua 和其他 C API 互操作。`longjmp` 穿越 Rust 框架的行為未被指定或保證是安全的；然而，在目前的 `rustc` 實作中，它[是安全的][longjmp-pr]。在 Windows 上，`longjmp` 是以一種稱為[「強制 unwinding」][forced-unwinding]的 unwinding 形式實作的，因此任何關於強制 unwinding 跨 FFI 邊界行為的規格都應該與[未來的 RFC][unresolved-questions] 前向相容，該 RFC 將提供一種明確定義的方式來與基於 longjmp 的 API 互操作。
* **不更改 `libc` crate 中函式的 ABI：** 一些 `libc` 函式可能會呼叫 `pthread_exit`，它在 GNU libc 實作中使用了[一種 unwinding 形式][forced-unwinding]。此類函式必須能安全地使用現有的 `"C"` ABI，因為更改這些函式的型別將是一個破壞性變更。

[inside-rust-requirements]: https://blog.rust-lang.org/inside-rust/2020/02/27/ffi-unwind-design-meeting.html#requirements-for-any-cross-language-unwinding-specification
[longjmp-pr]: https://github.com/rust-lang/rust/pull/48572

## 指南層級說明
[guide-level-explanation]: #指南層級說明

當宣告可能 unwind 的外部函式時，例如 C++ 函式庫的進入點，請使用 `extern "C-unwind"` 而非 `extern "C"`：

```
extern "C-unwind" {
  fn may_throw();
}
```

呼叫可能 unwind 的外部函式的 Rust 函式應使用預設的 Rust ABI（可以用 `extern "Rust"` 明確指定）或 `"C-unwind"` ABI：

```
extern "C-unwind" fn can_unwind() {
  may_throw();
}
```

使用 `"C-unwind"` ABI 將 Rust 框架「夾」在另一種語言（例如 C++）的框架之間，允許在被呼叫方框架中由另一種語言發起的例外穿越中間的 Rust 框架，然後在呼叫方框架中被捕獲。也就是說，C++ 例外可以被拋出，透過 `extern "C-unwind"` 函式宣告跨入 Rust，安全地 unwind Rust 框架，然後透過 Rust `"C-unwind"` 函式定義跨回 C++（在那裡它可以被捕獲）。

反過來，支援原生 unwinding 機制的語言（例如 C++）也可以被「夾」在 Rust 框架之間，使得 Rust `panic` 可以安全地 unwind C++ 框架，前提是 Rust 程式碼使用 `"C-unwind"` 宣告了 C++ 進入點和 Rust 進入點。

### 其他 `unwind` ABI 字串

因為 `C` ABI 並非適用於所有使用情境，我們也引入了這些 `unwind` ABI 字串，它們與其非 `unwind` 變體的唯一差異在於允許 unwinding，語義與 `"C-unwind"` 相同：

* `"system-unwind"` - 在所有平台上可用
* `"stdcall-unwind"` 和 `"thiscall-unwind"` - 僅在支援 `"stdcall"` 和 `"thiscall"` 的平台上可用

更多現有 ABI 字串的 `unwind` 變體可能會以相同的語義被引入，無需額外的 RFC。

### 「Plain Old Frame」
[POF-definition]: #plain-old-frames

「POF」，即「Plain Old Frame」，定義為可以被輕易釋放的框架：從 POF 返回或 unwind 不會導致任何可觀察的副作用。這意味著 POF 不包含任何待執行的解構子（存活的 `Drop` 物件）或 `catch_unwind` 呼叫。

此術語有意仿照 [C++ 的「Plain Old Data」型別][cpp-POD-definition]，這些型別在其他要求之外，具有可輕易解構的特性（其解構子不會導致任何可觀察的副作用，且可作為最佳化被省略）。

包含待執行的解構子或 `catch_unwind` 呼叫的 Rust 框架稱為非 POF。

請注意，非 POF 在對應函式執行期間可能會_變成_ POF，例如當所有 `Drop` 物件被移出作用域，或者其唯一的 `catch_unwind` 呼叫位於不會被執行的程式碼路徑中。下一節提供了一個範例。

[cpp-POD-definition]: https://en.cppreference.com/w/cpp/named_req/PODType

### 強制 unwinding
[forced-unwinding]: #強制-unwinding

這是一種用於在 Windows 上實作 `longjmp` 和在 `glibc` 中實作 `pthread_exit` 的特殊 unwinding。[此篇 Inside Rust 部落格文章][inside-rust-forced]提供了簡要說明。本 RFC 將強制 unwinding 與其他類型的外部 unwinding 區分開來。

由於使用強制 unwinding 實作的語言功能和函式庫函式在某些平台上使用其他機制，Rust 程式碼不能依賴強制 unwinding 來呼叫解構子（對 `Drop` 型別呼叫 `drop`）。換句話說，在一個平台上的強制 unwind 操作會在其他平台上直接釋放 Rust 框架而不進行真正的 unwinding。

本 RFC 指定，無論平台或 ABI 字串（`"C"` 或 `"C-unwind"`）為何，任何可能依賴強制 unwinding 的平台功能，如果跨越非 [POF][POF-definition]，都將始終被視為未定義行為。然而，僅跨越 POF 是使強制 unwinding 安全的必要條件但非充分條件，目前我們不指定任何安全的強制 unwinding 形式；我們將在[未來的 RFC][unresolved-questions] 中指定。

[inside-rust-forced]: https://blog.rust-lang.org/inside-rust/2020/02/27/ffi-unwind-design-meeting.html#forced-unwinding

### 現有 ABI 字串行為的變更
[extern-c-behavior]: #現有-abi-字串行為的變更

在本 RFC 之前，任何跨越 `extern "C"` 邊界的 unwinding 操作，無論是從使用 `extern "C"` 定義的 Rust 函式「逃逸」的 `panic!`，還是透過使用 `extern "C"` 宣告的進入點從另一種語言進入 Rust，都會導致未定義行為。

本 RFC 保留了大部分未定義行為，但有一個例外：在 `panic=unwind` 執行期間，如果 `panic!` 本來會從使用 `extern "C"` 定義的函式「逃逸」，它將導致 `abort`。

此變更將套用於 `"Rust"` 以外的所有 ABI 字串，例如 `"system"`。

### 與 `panic=abort` 的互動

如果非強制的外部 unwind 會透過 `extern "C-unwind"` ABI 邊界進入 Rust 框架，但 Rust 程式碼是以 `panic=abort` 編譯的，則 unwind 將被捕獲且程序將被中止。

反之，從另一種語言透過使用 `extern "C"` 宣告的 FFI 進入點進行的非強制 unwinding 至 Rust 始終是未定義行為，且不保證在 `panic=abort` 下會導致程式中止。然而，如[下方][abi-boundaries-and-forced-unwinding]所述，在除錯模式下編譯時，編譯器可能能夠保證在此情況下中止。

`panic=abort` 對強制 unwinding 的行為不會產生影響。

## 參考層級說明
[reference-level-explanation]: #參考層級說明

### ABI 邊界與非強制 unwinding
[abi-boundaries-and-forced-unwinding]: #abi-邊界與非強制-unwinding

此表格顯示 unwinding 操作到達每種 ABI 邊界（函式宣告或定義）時的行為。「UB」代表未定義行為。`"C"` 類 ABI 指的是 `"C"` 本身以及相關的 ABI，例如 `"system"`。

| panic 執行期    | ABI          | `panic`-unwind                        | 非強制外部 unwind |
| -------------- | ------------ | ------------------------------------- | ----------------------- |
| `panic=unwind` | `"C-unwind"` | unwind                                | unwind                  |
| `panic=unwind` | `"C"` 類     | abort                                 | UB                      |
| `panic=abort`  | `"C-unwind"` | `panic!` 中止                          | abort                   |
| `panic=abort`  | `"C"` 類     | `panic!` 中止（不發生 unwinding）        | UB                      |

在除錯模式下，編譯器可以插入程式碼來捕獲 `extern "C"` 邊界處的 unwind 嘗試並 `abort`；這將提供一種安全的方式來發現（並修復）此類 UB 的實例。

### 框架釋放與強制 unwinding

Rust 框架與釋放框架的 C 函式（即可能在特定平台上使用強制 unwinding 的函式）之間的互動，與 panic 執行期、ABI 或平台無關。

* **當釋放 Rust 非 POF 時：** 這是明確的未定義行為。
* **當釋放 Rust [POF][POF-definition] 時：** 目前，這未被指定，必須被視為未定義行為。然而，我們確實計畫在[未來的 RFC][unresolved-questions] 中指定使用 `longjmp` 或 `pthread_exit` 安全釋放 POF 的方式。

### 額外限制
[additional-limitations]: #額外限制

為了限制本 RFC 的範圍，施加了以下限制：

* 使用不同 ABI 的函式或函式指標之間未定義子型別關係。
* `"C"` 和 `"C-unwind"` 之間未定義強制轉換。
* 如[摘要][summary]中所述，如果包含待執行 `catch_unwind` 呼叫的 Rust 框架被外部例外 unwind，目前其行為是未定義的。
* 非同步例外（例如 Windows 上的 SEH）中斷 Rust 程式碼的行為未被定義。

這些可能會在[未來的 RFC][future-possibilities] 中解決。

## 缺點
[drawbacks]: #缺點

強制 unwinding 在[非 POF][POF-definition] 間被視為普遍不安全的，但在某些平台上它理論上可以是明確定義的。然而，如[上方](forced-unwind)所述，這將使未定義行為在不同平台間不一致，這是不可取的。

此設計對現有程式碼庫（如[上方][motivation]所述）施加了一些負擔，需要更改其 `extern` 標註以使用新的 ABI。

`"C"` 和 `"C-unwind"` 分開的 ABI 可能使介面設計更加困難，特別是因為本 RFC [延後了][unresolved-questions]引入使用不同 ABI 的函式型別之間的強制轉換。相反地，一個可以與 C++（或任何其他可能拋出例外的語言）「直接運作」的單一 ABI 會比兩個分開的 ABI 更容易學習和使用。

本 RFC 保留了 `"Rust"` ABI（所有未明確指定 ABI 字串的函式的預設值）與其他現有 ABI 之間的既有不一致性：沒有不含 `unwind` 一詞的 ABI 字串會允許 unwinding，除了 `"Rust"` ABI，它會允許 unwinding，但僅在以 `panic=unwind` 編譯時。透過允許其他 ABI 預設可以 unwind（並可能引入新的 `"C-unwind"` ABI 或類似 C++ `noexcept` 的標註來明確禁止 unwinding），使其他 ABI 與 `"Rust"` ABI 保持一致，也會是一個更安全的預設值，因為它會防止與可能拋出例外的外部函式庫互動時出現未定義行為。

## 理由與替代方案
[rationale-and-alternatives]: #理由與替代方案

### 與語言團隊討論的其他提案
[alternatives]: #與語言團隊討論的其他提案

已深入討論了兩種其他潛在設計；它們在[此篇 Inside Rust 部落格文章][inside-rust-proposals]中有說明。本 RFC 中的設計在該文章中被稱為「選項 2」。

該部落格文章中的「選項 1」與目前提案的唯一差異在於 `panic=abort` 下強制 unwind 跨越 `"C-unwind"` 邊界時的行為。在目前的提案下，此類 unwind 是被允許的，使得 `longjmp` 和 `pthread_exit` 在所有平台上無論 panic 執行期如何，都能以 `"C"` 和 `"C-unwind"` ABI「正常」運作。如果[非 POF][POF-definition] 被 unwind，這將導致未定義行為。然而在「選項 1」下，所有外部 unwinding，無論強制或非強制，在 `panic=abort` 下都會在 `"C-unwind"` 邊界被捕獲，且程序會被中止。這使 `longjmp` 和 `pthread_exit` 在某些平台上具有令人意外的行為，但避免了目前提案中導致未定義行為的那個原因。

部落格文章中的另一個提案「選項 3」則截然不同。在該提案中，外部例外被允許跨越 `extern "C"` 邊界，且不引入新的 ABI。

[inside-rust-proposals]: https://blog.rust-lang.org/inside-rust/2020/02/27/ffi-unwind-design-meeting.html#three-specific-proposals

### 採用目前提案的理由
[rationale]: #採用目前提案的理由

我們偏好目前提案的理由如下：

* 引入新的 ABI 使對跨語言例外處理的依賴更加明確。
* `panic=abort` 可以安全地與 `extern "C-unwind"` 一起使用（除了不當使用的強制 unwinding 外沒有未定義行為），但 `extern "C"` 有更多最佳化潛力（省略著陸墊）。擁有兩個 ABI 將此選擇權交到使用者手中。
  * 單一 ABI 提案（「選項 3」）導致任何進入 Rust 的外部例外在 `panic=abort` 下都具有未定義行為，而目前的提案不允許 `panic=abort` 執行期對在 `panic=unwind` 下行為明確定義的程式引入未定義行為。
  * 此最佳化可以透過單一 ABI 搭配表示函式不能 unwind 的函式屬性（類似 C++ 的 `noexcept`）來實現。此類屬性[已在 nightly Rust 中可用][nightly-attributes]。然而，Rust 尚不支援函式指標的屬性，因此在該功能被加入之前，沒有辦法使用屬性來表示函式指標是否會 unwind。
* 此設計對替代 `panic!` 實作具有更簡單的前向相容性。任何明確定義的跨語言 unwinding 都需要墊片來在 Rust unwinding 機制和原生提供的機制之間進行轉換。在此提案中，只有 `"C-unwind"` 邊界需要墊片。

### 關鍵設計目標分析
[analysis-of-design-goals]: #關鍵設計目標分析

本節重新檢視關鍵設計目標，以評估所提出的設計如何滿足這些目標。

#### 從 `panic=unwind` 切換到 `panic=abort` 不能導致 UB

此限制已被滿足：

* 跨越 "C" 邊界的 unwinding 無論使用 `panic=unwind` 或 `panic=abort` 都是 UB。
* 跨越 "C-unwind" 邊界的 unwinding 始終是已定義的，但如果使用 `panic=abort` 則定義為中止。
* 強制例外的行為不受 panic 模式影響。

#### 使用 panic=abort 進行最佳化

使用此提案，編譯器**幾乎總是**能夠在使用 panic=abort 時減少與 unwinding 相關的開銷。唯一的例外是呼叫 "C-unwind" ABI 仍然需要某種最小的著陸墊來觸發中止。預期只有極少數函式會使用 "C-unwind" 邊界，除非它們確實打算 unwind——而在這種情況下，這些函式很可能已經在使用 panic=unwind，所以預期在實踐中不會有太大差異。

#### 保留在使用 Rust ABI 時更改 Rust panic 傳播方式的能力

此限制已被滿足。然而，如果我們要將 Rust panic 改為與原生 ABI 所使用的機制不同的機制，則需要一個轉換步驟，在 "C-unwind" ABI 邊界處在 Rust panic 和外部例外之間進行互相轉換。

#### 允許 Rust panic 穿越外部框架

此限制已被滿足。

#### 允許外部例外穿越 Rust 框架傳播

此限制已被部分滿足：外部例外相對於 `catch_unwind` 的行為目前是未定義的，留待未來工作處理。

#### 啟用使用 `longjmp` 的錯誤處理

此限制已被[延後][unresolved-questions]。

#### 不更改 `libc` crate 中函式的 ABI

此限制已被[延後][unresolved-questions]。

## 先前技術
[prior-art]: #先前技術

C++ 在規格上沒有「外部」例外或底層例外機制的概念。然而，在實務上，C++ 例外機制是編譯器使用的「原生」unwinding 機制。

在 Microsoft 平台上，使用 MSVC 時，C++ 和 C 程式碼的 unwinding 始終被支援；這與[上方][alternatives]提到的 [Inside Rust 文章][inside-rust-proposals]中描述的「選項 3」非常相似。

在其他平台上，GCC、LLVM 及任何相關的編譯器提供了一個旗標 `-fexceptions`，用於明確確保堆疊框架無論正在編譯的語言為何都具有 unwinding 支援。相反地，`-fno-exceptions` 即使從 C++ 也移除了 unwinding 支援。這與 Rust 的 `panic=unwind` 和 `panic=abort` 對 `panic!` unwind 的運作方式有些類似，而在「選項 3」提案下，外部例外的行為也會類似。然而在目前的提案中，此類外部例外支援不會在 `panic=unwind` 下預設啟用，而是需要新的 `"C-unwind"` ABI。

### nightly Rust 上的屬性與先前的 RFC
[nightly-attributes]: #nightly-rust-上的屬性與先前的-rfc

目前，nightly Rust 提供了 `#[unwind(allowed)]` 和 `#[unwind(abort)]` 屬性，允許使用者在 `panic` 到達 `extern "C"` 函式邊界時選擇一個明確定義的行為。這些屬性的穩定化有[一個追蹤 issue][attributes-tracking-issue]，但關於這是否為最佳方法的大部分討論發生在兩個 RFC PR 討論串中，[#2699][rfc-2699] 和 [#2753][rfc-2753]。

屬性方法被認為不足，原因如下：

* 目前，Rust 不支援函式指標上的屬性。這在未來可能會改變，但在那之前，屬性無法提供任何方式來區分可能 unwind 的函式指標和保證不會 unwind 的函式指標。假設沒有函式指標可以 unwind 是不可行的，因為這嚴重限制了跨 FFI unwinding 的實用性。相反地，假設所有 `extern "C"` 函式指標都可能 unwind 與 `extern "C"` 函式的不可 unwind 預設值不一致。
* 在函式呼叫邊界兩側存在相容的 unwind 機制是該呼叫的二進位介面的一部分，因此 ABI 字串作為語言語法的一部分比函式屬性更適合用來指示 unwinding 可能發生。
* 函式 unwind 的能力必須是型別系統的一部分，以確保不能 unwind 的呼叫者不會呼叫可以 unwind 的函式。雖然屬性有時是函式型別的一部分，但函式的 ABI 字串始終是其型別的一部分，因此我們沒有向型別系統引入任何新元素。

[attributes-tracking-issue]: https://github.com/rust-lang/rust/issues/58760
[rfc-2699]: https://github.com/rust-lang/rfcs/pull/2699
[rfc-2753]: https://github.com/rust-lang/rfcs/pull/2753

### 關於穿越 `extern "C"` 邊界 unwinding 的早期討論

如[上方][motivation]所述，`extern "C"` 函式 unwind 目前是未定義行為。如[此 issue][abort-unwind-issue] 所記錄，語言團隊長期以來一直打算讓 `panic!` 在穿越 `extern "C"` 邊界時導致執行期中止而非 unwind（目前的提案[也指定了][extern-c-behavior]這一點）。

unwind 時中止的行為在 [1.24 版][1.24-release]中被穩定化，並在 [1.24.1 版][1.24.1-release]中被還原；團隊原本計畫在 1.33 版[再次穩定化][1.33-stabilization]，但最終[決定不這樣做][1.33-discussion]。[discourse 上][discourse-thread]的社群討論主要關注缺乏任何穩定的語言功能來允許跨 FFI 邊界的 unwinding，這促成了在能夠引入此類功能之前阻止重新穩定化 unwind 時中止行為的決定。

[abort-unwind-issue]: https://github.com/rust-lang/rust/issues/52652
[1.24-release]: https://blog.rust-lang.org/2018/02/15/Rust-1.24.html#other-good-stuff
[1.24.1-release]: https://blog.rust-lang.org/2018/03/01/Rust-1.24.1.html#do-not-abort-when-unwinding-through-ffi
[1.33-stabilization]: https://github.com/rust-lang/rust/pull/55982
[1.33-discussion]: https://github.com/rust-lang/rust/issues/58794
[discourse-thread]: https://internals.rust-lang.org/t/unwinding-through-ffi-after-rust-1-33/9521?u=batmanaod

## 未解決的問題
[unresolved-questions]: #未解決的問題

當外部例外遇到 `catch_unwind` 時的行為目前是[未定義的][reference-level-explanation]。我們希望為此情況提供一個明確定義的行為，這可能是讓例外未被捕獲地通過，或者捕獲部分或所有外部例外。

我們也希望指定在何種條件下 `longjmp` 和 `pthread_exit` 可以安全地釋放 Rust 框架。本 RFC 指定以此方式釋放的框架[必須是 POF][reference-level-explanation]。然而，此條件僅為確保明確定義行為的必要條件而非充分條件。

在本 RFC 的脈絡中以及 [FFI-unwind 專案小組][project-group]成員的討論中，這類我們計畫在未來 RFC 中定義的形式上未定義行為被稱為「待定行為」。

## 未來的可能性
[future-possibilities]: #未來的可能性

[FFI-unwind 專案小組][project-group]打算至少保持活躍直到所有[「待定行為」][unresolved-questions]被定義。我們也可能在未來的 RFC 中解決目前提案的部分或全部[限制][additional-limitations]。

我們可能希望提供更多與外部例外互動的方式。例如，可能可以提供一種方式讓 Rust 捕獲 C++ 例外並從另一個執行緒重新拋出它們。此類機制可能會被整合到 `catch_unwind` 的功能中，或作為單獨的語言或標準函式庫功能提供。

`"C-unwind"` 函式型別（例如函式指標）與其他 ABI 之間的強制轉換不在本 RFC 的範圍內。然而，它們對於 API 設計可能是不可或缺的，因此我們計畫在未來的 RFC 中提供。

如[上方][rationale]所述，如果 Rust 更改其 unwind 機制，將需要墊片。
