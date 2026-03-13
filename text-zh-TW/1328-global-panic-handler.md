> 本文為 [RFC 1328](https://rust-lang.github.io/rfcs/1328-global-panic-handler.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `panic_handler`
- Start Date: 2015-10-08
- RFC PR: [rust-lang/rfcs#1328](https://github.com/rust-lang/rfcs/pull/1328)
- Rust Issue: [rust-lang/rust#30449](https://github.com/rust-lang/rust/issues/30449)

## 摘要

當 Rust 中的執行緒發生 panic 時，解開執行時期（unwinding runtime）目前會向標準錯誤輸出一則訊息，內容包含 panic 的參數以及 panic 發生位置對應的檔名和行號。本 RFC 提出一種機制，允許使用者程式碼以自訂處理器取代此邏輯，並在解開（unwinding）開始前執行。

## 動機

預設行為並不總是適合所有程式：

* 具有命令列介面的程式不希望輸出被隨機的 panic 訊息所污染。
* 使用日誌框架的程式可能希望將 panic 訊息路由至該系統，以便與其他事件一樣進行處理。
* 具有圖形使用者介面的程式可能完全沒有附加標準錯誤，並希望在執行緒發生 panic 時收到通知，以便向使用者顯示內部錯誤對話框。

標準函式庫[先前支援](https://doc.rust-lang.org/1.3.0/std/rt/unwind/fn.register.html)（在不穩定程式碼中）注冊一組 panic 處理器。此 API 存在若干問題：

* 該系統支援數量固定但未指定的處理器，且處理器一旦加入後永遠無法取消注冊。
* 回呼（callback）是原始函式指標，而非閉包。
* 處理器會在巢狀 panic 時被呼叫，若處理器本身發生 panic，則會導致堆疊溢位（stack overflow）。
* 回呼的規格要求直接接收 panic 訊息、檔名和行號。這將阻止我們在未來添加更多功能，例如存取回溯（backtrace）資訊。此外，所有 panic 都包含檔名和行號會造成一定程度的二進位膨脹（binary bloat），我們可能希望在未來提供某種途徑允許省略這些值。

## 詳細設計

將建立一個新模組 `std::panic`，並提供 panic 處理 API：

```rust
/// Unregisters the current panic handler, returning it.
///
/// If no custom handler is registered, the default handler will be returned.
///
/// # Panics
///
/// Panics if called from a panicking thread. Note that this will be a nested
/// panic and therefore abort the process.
pub fn take_handler() -> Box<Fn(&PanicInfo) + 'static + Sync + Send> { ... }

/// Registers a custom panic handler, replacing any that was previously
/// registered.
///
/// # Panics
///
/// Panics if called from a panicking thread. Note that this will be a nested
/// panic and therefore abort the process.
pub fn set_handler<F>(handler: F) where F: Fn(&PanicInfo) + 'static + Sync + Send { ... }

/// A struct providing information about a panic.
pub struct PanicInfo { ... }

impl PanicInfo {
    /// Returns the payload associated with the panic.
    ///
    /// This will commonly, but not always, be a `&'static str` or `String`.
    pub fn payload(&self) -> &Any + Send { ... }

    /// Returns information about the location from which the panic originated,
    /// if available.
    pub fn location(&self) -> Option<Location> { ... }
}

/// A struct containing information about the location of a panic.
pub struct Location<'a> { ... }

impl<'a> Location<'a> {
    /// Returns the name of the source file from which the panic originated.
    pub fn file(&self) -> &str { ... }

    /// Returns the line number from which the panic originated.
    pub fn line(&self) -> u32 { ... }
}
```

當 panic 發生時，但在解開開始之前，執行時期將呼叫已注冊的 panic 處理器。處理器回傳後，執行時期將解開該執行緒。若一個執行緒在 panic 過程中再次發生 panic（「雙重 panic」），則 panic 處理器將*不會*被呼叫，且行程（process）將中止。請注意，執行緒在 panic 處理器執行期間被視為正在 panic，因此從 panic 處理器發起的 panic 將導致雙重 panic。

`take_handler` 方法的存在是為了允許處理器透過閉包捕獲前一個處理器並呼叫它來實現「鏈式」呼叫：

```rust
let old_handler = panic::take_handler();
panic::set_handler(move |info| {
    println!("uh oh!");
    old_handler(info);
});
```

這顯然是一個存在競爭條件（race condition）的操作，但作為單一全域資源，全域 panic 處理器應僅由應用程式調整，最可能是在啟動過程的早期。

`set_handler` 和 `take_handler` 的實作必須謹慎同步，以確保處理器在另一個執行緒中執行時不會被替換。這可以以類似於 [`log` crate 所使用的方式](https://github.com/rust-lang-nursery/log/blob/aa8618c840dd88b27c487c9fc9571d89751583f3/src/lib.rs)來完成。`take_handler` 和 `set_handler` 將等待直到沒有其他執行緒正在執行 panic 處理器，此時它們將以原子方式適當地交換處理器。

請注意，`location` 在目前的實作中始終會回傳 `Some`。它回傳 `Option` 是為了應對未來可能對 panic 系統進行的變更，這些變更將允許 crate 在編譯時移除位置元資料以最小化二進位大小。

### 先前技術

C++ 有一個 [`std::set_terminate`](http://www.cplusplus.com/reference/exception/set_terminate/) 函式，用於為未捕獲的例外狀況（exception）注冊處理器，並回傳舊的處理器。該處理器不接受任何參數。

Python 將未捕獲的例外狀況傳遞給全域處理器 [`sys.excepthook`](https://docs.python.org/2/library/sys.html#sys.excepthook)，該處理器可由使用者程式碼設定。

在 Java 中，未捕獲的例外狀況[可以由](http://docs.oracle.com/javase/7/docs/api/java/lang/Thread.html#setUncaughtExceptionHandler(java.lang.Thread.UncaughtExceptionHandler))注冊在個別 `Thread` 上的處理器、`Thread` 的 `ThreadGroup`，以及全域注冊的處理器來處理。這些處理器會收到觸發處理器的 `Throwable`。

## 缺點

我們為與 panic 互動所添加的基礎設施越多，就越容易將 panic 用作更正常的控制流程的一部分。

## 替代方案

Panic 處理器可以在 panic 執行緒解開之後執行，而非之前。這或許是更直觀的安排，並允許 `catch_panic` 阻止 panic 處理器執行。然而，在解開之前執行處理器可讓它們存取更多上下文，例如獲取堆疊追蹤（stack trace）的能力。

`PanicInfo::location` 可以拆分為 `PanicInfo::file` 和 `PanicInfo::line`，以縮減 API 大小，但這將要求處理器處理奇特的情況，例如有行號但沒有檔名的情況。

[RFC 1100](https://github.com/rust-lang/rfcs/pull/1100) 提出了一個基於執行緒本地（thread-local）處理器的 API。雖然在每個執行緒基礎上注冊自訂處理器有合理的使用案例，但自訂處理器的大多數常見用途都希望讓單一套行為涵蓋行程中的所有執行緒。被迫記住在程式中每個衍生的執行緒都注冊一個處理器既繁瑣又容易出錯，而且在許多情況下，對於在作者無法控制的函式庫中衍生的執行緒，甚至根本不可能做到。

雖然超出本 RFC 的範圍，但未來的擴充可以以直接的方式在此處提出的全域處理器之上添加執行緒本地處理器。

實作可以透過修改 API 來儲存，並讓 `take_logger` 回傳 `Arc<Fn(&PanicInfo) + 'static + Sync + Send>` 或裸函式指標（bare function pointer）來簡化。然而，這似乎是一個稍微奇特的 API，而且上述提出的實作應該不會複雜到足以證明該變更的必要性。

## 未解決的問題

目前沒有。
