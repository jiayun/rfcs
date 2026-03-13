> 本文為 [RFC 2592](https://rust-lang.github.io/rfcs/2592-futures.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`futures_api`
- 開始日期：2018-11-09
- RFC PR：[rust-lang/rfcs#2592](https://github.com/rust-lang/rfcs/pull/2592)
- Rust Issue：[rust-lang/rust#59113](https://github.com/rust-lang/rust/issues/59113)

## 摘要
[summary]: #summary

本 RFC 提議穩定化用於[第一級 `async`/`await` 語法][companion RFC]的函式庫元件。具體而言，將穩定化以下內容：

- `std` 層級任務系統的所有 API，即 `std::task::*`。
- 核心 `Future` API，即 `core::future::Future` 和 `std::future::Future`。

本 RFC *不*提議穩定化任何 `async`/`await` 語法本身，這將在單獨的步驟中提議。本 RFC 也不涵蓋 `Pin` API 的穩定化，該部分[已在其他地方提議](https://github.com/rust-lang/rust/issues/55766)。

這是[先前 futures RFC](https://github.com/rust-lang/rfcs/pull/2418) 的修訂精簡版本，該 RFC 在 nightly 上獲得更多經驗之前被推遲了。

[pin]: https://github.com/rust-lang/rfcs/pull/2349
[companion RFC]: https://github.com/rust-lang/rfcs/pull/2394

## 動機
[motivation]: #motivation

### 為什麼要在 `std` 中加入 `Future`？

本 RFC 的核心動機是穩定化 `async`/`await` 語法的支援機制。語法本身的動機在（已合併的）[companion RFC] 中說明，還有一篇[部落格文章](https://aturon.github.io/tech/2018/04/24/async-borrowing/)更詳細地闡述了它的重要性。

與閉包一樣，`async` 語法涉及產生一個實作關鍵 trait 的匿名型別：`Future`。因為 `async`/`await` 需要語言層級的支援，底層的 trait 也必須是標準函式庫的一部分。因此，本 RFC 的目標是穩定化這個 `Future` trait 及其依賴的型別。這是我們在能夠穩定化 `async`/`await` 本身之前需要完成的最後一步。

### 這一步如何融入整體藍圖？

`async`/`await` 語法是 Rust 中最受期待的功能之一，將對生態系統產生重大影響。它以及本文描述的 API 自 2018 年 5 月下旬起就在 nightly 上可用，並已被大量使用。

穩定化 futures API 這部分設計使得函式庫更容易同時在穩定版 Rust 上運作，*並且*在 nightly 上無縫支援 `async`/`await` 的使用。這也讓我們能夠對 API 部分完成設計討論，並專注於 `async` 語法在穩定化之前剩餘的幾個問題。

## 歷史背景

提議穩定化的 API 有著悠久的歷史：

- `Future` trait 始於 futures crate；[0.1 版本](https://aturon.github.io/tech/2016/08/11/futures/)於 2016 年 8 月發布。該版本確立了任務/輪詢模型的核心理念，以及此處保留的 API 的許多其他方面。0.1 系列繼續在 Rust 生態系統和生產系統中被大量使用。

- 2018 年初，隨著 `async`/`await` 的開發工作展開，futures 團隊建立了 RFC 流程並撰寫了[數個 RFC](https://github.com/rust-lang-nursery/futures-rfcs/pulls?q=is%3Apr+is%3Aclosed)，根據社群長期以來的回饋對核心 API 進行修訂。這些 RFC 最終產生了一個 [0.2 版本](https://aturon.github.io/tech/2018/02/27/futures-0-2-RC/)，於四月[發布](https://aturon.github.io/tech/2018/04/06/futures2/)。

- 在同一時期，@withoutboats 對支援在 `async` 區塊內借用的 pinning API 的工作[完成了](https://boats.gitlab.io/blog/post/2018-04-06-async-await-final/)。[pinning API](https://github.com/rust-lang/rfcs/pull/2349) 是一個重大突破，使得在*不*使核心 future API 變為 unsafe 的情況下支援跨 yield 點借用成為可能。

- 2018 年 4 月，一對 RFC 正式提議了 `async`/`await` 語法以及對 futures API 的進一步修訂（以利用 pinning API）；後者經歷了多次修訂，包括一個[全新的 RFC](https://github.com/rust-lang/rfcs/pull/2418)。最終，[語法 RFC 被合併](https://github.com/rust-lang/rfcs/pull/2394#issuecomment-387550523)（五月），而 API RFC 被關閉，[基於理解](https://github.com/rust-lang/rfcs/pull/2418#issuecomment-415841459)進一步的設計迭代將在 nightly 上進行，隨後會有一個穩定化 RFC：就是這一個！

- 這些 API 於五月底[進入了 `std`](https://github.com/rust-lang/rust/pull/51263)。

- 此後，語法、`std` API 和 futures 0.3 crate 隨著我們對 API 獲得更多經驗而共同演進。推動這些經驗的一個主要驅動力是 Google 的 Fuchsia 專案，該專案在作業系統環境中大規模使用了*所有*這些功能。

- 最近的修訂是在八月，涉及[一些見解](https://boats.gitlab.io/blog/post/rethinking-pin/)，關於如何使 `Pin` API 更加簡潔。這些 API 已被[提議穩定化](https://github.com/rust-lang/rust/issues/55766)，[它們作為 `self` 型別的使用](https://github.com/rust-lang/rust/issues/55786)也是如此。

- 有多個相容層可用於同時使用 futures 0.1 和 0.3。這很重要，因為它允許對現有生產程式碼進行*漸進式*遷移。

自最初的 futures 0.3 版本發布以來，除了上述改進之外，核心 `Future` trait 和任務系統的變化相對較少。實際的 `Future` trait 基本上保持了四月時的樣子。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

`Future` trait 表示一個*非同步*且惰性的計算，它最終可能產生一個最終值，但不必為此阻塞當前執行緒。

Future 可以透過 `async` 區塊或 `async` 函式來建構，例如：

```rust
async fn read_frame(socket: &TcpStream) -> Result<Frame, io::Error> { ... }
```

這個 `async` 函式被呼叫時，會產生一個表示從給定 socket 讀取 frame 完成的 future。該函式簽名等同於：

```rust
fn read_frame<'sock>(socket: &'sock TcpStream)
    -> impl Future<Output = Result<Frame, io::Error>> + 'sock;
```

其他 async 函式可以 *await* 這個 future；完整細節請參閱 [companion RFC]。

除了 `async fn` 定義之外，future 還可以使用轉接器來建構，就像 `Iterator` 一樣。最初這些轉接器將完全在「樹外」提供，但最終它們將進入標準函式庫。

最終，非同步計算以*任務*的形式執行，任務類似於輕量級執行緒。*執行器*提供從產生 `()` 的 `Future` 建立任務的能力。執行器會 pin 住 `Future` 並在它為其建立的任務內 `poll` 它直到完成。

執行器的實作以協作方式排程它所擁有的任務。使用一個或多個作業系統執行緒取決於執行器的實作，以及可以並行生成多少任務。某些執行器實作可能只能驅動單一 `Future` 到完成，而其他執行器可以提供動態接受新的 `Future` 並在任務中驅動到完成的能力。

本 RFC 不包含任何執行器的定義。它僅以 API 的形式定義了執行器、任務和 `Future` 之間的互動，這些 API 允許任務請求再次被排程。`task` 模組提供了這些 API，它們在手動實作 `Future` 或執行器時是必需的。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### `core::task` 模組

Rust 中非同步計算的基本機制是*任務*，它們是輕量級的執行緒；許多任務可以協作地排程到單一作業系統執行緒上。

為了執行這種協作排程，我們使用了一種有時被稱為「彈跳床」(trampoline) 的技術。當一個任務原本需要阻塞等待某個事件時，它會儲存一個允許它稍後再次被排程的物件，然後*返回*給正在執行它的執行器，而執行器接著可以執行另一個任務。後續的喚醒會將任務放回執行器的就緒任務佇列中，就像作業系統中的執行緒排程器一樣。

嘗試完成一個任務（或其中的非同步值）被稱為*輪詢*，並且總是返回一個 `Poll` 值：

```rust
/// Indicates whether a value is available, or if the current task has been
/// scheduled for later wake-up instead.
#[derive(Copy, Clone, Debug, PartialEq)]
pub enum Poll<T> {
    /// Represents that a value is immediately ready.
    Ready(T),

    /// Represents that a value is not ready yet.
    ///
    /// When a function returns `Pending`, the function *must* also
    /// ensure that the current task is scheduled to be awoken when
    /// progress can be made.
    Pending,
}
```

當一個任務返回 `Poll::Ready` 時，執行器知道該任務已完成，可以被丟棄。

#### 喚醒

如果一個 future 在執行期間無法直接被履行並返回 `Pending`，它需要一種方式在稍後通知執行器它需要再次被輪詢以取得進展。

此功能透過一組 `Waker` 型別提供。

`Waker` 是作為參數傳遞給 `Future::poll` 呼叫的物件，可以被那些 `Future` 的實作儲存。每當一個 `Future` 需要再次被輪詢時，它可以使用 waker 的 `wake` 方法來通知執行器，擁有該 `Future` 的任務應該再次被排程和執行。

本 RFC 定義了一個具體的 `Waker` 型別，`Future` 和非同步函式的實作者將與之互動。此型別定義了一個 `wake(&self)` 方法，用於排程與 `Waker` 關聯的任務再次被輪詢。

任務再次被排程的機制取決於驅動該任務的執行器。喚醒執行器的可能方式包括：
- 如果執行器阻塞在條件變數上，則需要通知該條件變數。
- 如果執行器阻塞在像 `select` 這樣的系統呼叫上，可能需要透過像 `write` 到管道這樣的系統呼叫來喚醒它。
- 如果執行器的執行緒被停放 (parked)，喚醒呼叫需要取消停放 (unpark) 它。

為了允許執行器實作自訂喚醒行為，`Waker` 型別包含一個名為 `RawWaker` 的型別，它由一個指向自訂可喚醒物件的指標和一個虛擬函式指標表 (vtable) 的參考組成，該表提供了 `clone`、`wake` 和 `drop` 底層可喚醒物件的函式。

選擇這種機制而非 trait 物件，是因為它允許更靈活的記憶體管理方案。`RawWaker` 可以純粹基於全域函式和狀態來實作，也可以基於參考計數物件，或以其他方式來實作。此策略還使得提供不同的 vtable 函式更加容易，這些函式會執行不同的行為，儘管參考的是相同的底層可喚醒物件型別。

這些 `Waker` 型別之間的關係在以下定義中概述：

```rust
/// A `RawWaker` allows the implementor of a task executor to create a `Waker`
/// which provides customized wakeup behavior.
///
/// It consists of a data pointer and a virtual function pointer table (vtable) that
/// customizes the behavior of the `RawWaker`.
#[derive(PartialEq)]
pub struct RawWaker {
    /// A data pointer, which can be used to store arbitrary data as required
    /// by the executor. This could be e.g. a type-erased pointer to an `Arc`
    /// that is associated with the task.
    /// The value of this field gets passed to all functions that are part of
    /// the vtable as first parameter.
    pub data: *const (),
    /// Virtual function pointer table that customizes the behavior of this waker.
    pub vtable: &'static RawWakerVTable,
}

/// A virtual function pointer table (vtable) that specifies the behavior
/// of a `RawWaker`.
///
/// The pointer passed to all functions inside the vtable is the `data` pointer
/// from the enclosing `RawWaker` object.
#[derive(PartialEq, Copy, Clone)]
pub struct RawWakerVTable {
    /// This function will be called when the `RawWaker` gets cloned, e.g. when
    /// the `Waker` in which the `RawWaker` is stored gets cloned.
    ///
    /// The implementation of this function must retain all resources that are
    /// required for this additional instance of a `RawWaker` and associated
    /// task. Calling `wake` on the resulting `RawWaker` should result in a wakeup
    /// of the same task that would have been awoken by the original `RawWaker`.
    pub clone: unsafe fn(*const ()) -> RawWaker,

    /// This function will be called when `wake` is called on the `Waker`.
    /// It must wake up the task associated with this `RawWaker`.
    pub wake: unsafe fn(*const ()),

    /// This function gets called when a `RawWaker` gets dropped.
    ///
    /// The implementation of this function must make sure to release any
    /// resources that are associated with this instance of a `RawWaker` and
    /// associated task.
    pub drop_fn: unsafe fn(*const ()),
}

/// A `Waker` is a handle for waking up a task by notifying its executor that it
/// is ready to be run.
///
/// This handle encapsulates a `RawWaker` instance, which defines the
/// executor-specific wakeup behavior.
///
/// Implements `Clone`, `Send`, and `Sync`.
pub struct Waker {
    waker: RawWaker,
}

impl Waker {
    /// Wake up the task associated with this `Waker`.
    pub fn wake(&self) {
        // The actual wakeup call is delegated through a virtual function call
        // to the implementation which is defined by the executor.
        unsafe { (self.waker.vtable.wake)(self.waker.data) }
    }

    /// Returns whether or not this `Waker` and other `Waker` have awaken the same task.
    ///
    /// This function works on a best-effort basis, and may return false even
    /// when the `Waker`s would awaken the same task. However, if this function
    /// returns `true`, it is guaranteed that the `Waker`s will awaken the same task.
    ///
    /// This function is primarily used for optimization purposes.
    pub fn will_wake(&self, other: &Waker) -> bool {
        self.waker == other.waker
    }

    /// Creates a new `Waker` from `RawWaker`.
    ///
    /// The method cannot check whether `RawWaker` fulfills the required API
    /// contract to make it usable for `Waker` and is therefore unsafe.
    pub unsafe fn new_unchecked(waker: RawWaker) -> Waker {
        Waker {
            waker: waker,
        }
    }
}

impl Clone for Waker {
    fn clone(&self) -> Self {
        Waker {
            waker: unsafe { (self.waker.vtable.clone)(self.waker.data) },
        }
    }
}

impl Drop for Waker {
    fn drop(&mut self) {
        unsafe { (self.waker.vtable.drop_fn)(self.waker.data) }
    }
}
```

`Waker` 必須滿足以下要求：
- 它們必須是可複製的。
- 如果一個 `Waker` 的所有實例都已被丟棄，且其關聯的任務已被驅動到完成，則為該任務配置的所有資源都必須已被釋放。
- 即使關聯的任務已經被驅動到完成，在 `Waker` 上呼叫 `wake()` 也必須是安全的。
- `Waker::wake()` 必須能夠喚醒執行器，即使它是從任意執行緒呼叫的。

因此，建立 `RawWaker` 實例的執行器必須確保所有這些要求都被滿足。

### `core::future` 模組

有了上述所有任務基礎設施，定義 `Future` 就很直接了：

```rust
pub trait Future {
    /// The type of value produced on completion.
    type Output;

    /// Attempt to resolve the future to a final value, registering
    /// the current task for wakeup if the value is not yet available.
    ///
    /// # Return value
    ///
    /// This function returns:
    ///
    /// - [`Poll::Pending`] if the future is not ready yet
    /// - [`Poll::Ready(val)`] with the result `val` of this future if it
    ///   finished successfully.
    ///
    /// Once a future has finished, clients should not `poll` it again.
    ///
    /// When a future is not ready yet, `poll` returns `Poll::Pending` and
    /// stores a clone of the [`Waker`] to be woken once the future can
    /// make progress. For example, a future waiting for a socket to become
    /// readable would call `.clone()` on the [`Waker`] and store it.
    /// When a signal arrives elsewhere indicating that the socket is readable,
    /// `[Waker::wake]` is called and the socket future's task is awoken.
    /// Once a task has been woken up, it should attempt to `poll` the future
    /// again, which may or may not produce a final value.
    ///
    /// Note that on multiple calls to `poll`, only the most recent
    /// [`Waker`] passed to `poll` should be scheduled to receive a
    /// wakeup.
    ///
    /// # Runtime characteristics
    ///
    /// Futures alone are *inert*; they must be *actively* `poll`ed to make
    /// progress, meaning that each time the current task is woken up, it should
    /// actively re-`poll` pending futures that it still has an interest in.
    ///
    /// The `poll` function is not called repeatedly in a tight loop-- instead,
    /// it should only be called when the future indicates that it is ready to
    /// make progress (by calling `wake()`). If you're familiar with the
    /// `poll(2)` or `select(2)` syscalls on Unix it's worth noting that futures
    /// typically do *not* suffer the same problems of "all wakeups must poll
    /// all events"; they are more like `epoll(4)`.
    ///
    /// An implementation of `poll` should strive to return quickly, and must
    /// *never* block. Returning quickly prevents unnecessarily clogging up
    /// threads or event loops. If it is known ahead of time that a call to
    /// `poll` may end up taking awhile, the work should be offloaded to a
    /// thread pool (or something similar) to ensure that `poll` can return
    /// quickly.
    ///
    /// # Panics
    ///
    /// Once a future has completed (returned `Ready` from `poll`),
    /// then any future calls to `poll` may panic, block forever, or otherwise
    /// cause bad behavior. The `Future` trait itself provides no guarantees
    /// about the behavior of `poll` after a future has completed.
    ///
    /// [`Poll::Pending`]: ../task/enum.Poll.html#variant.Pending
    /// [`Poll::Ready(val)`]: ../task/enum.Poll.html#variant.Ready
    /// [`Waker`]: ../task/struct.Waker.html
    /// [`Waker::wake`]: ../task/struct.Waker.html#method.wake
    fn poll(self: Pin<&mut Self>, waker: &Waker) -> Poll<Self::Output>;
}
```

這裡的大部分說明與我們已經對任務系統所述的內容一致。唯一的轉折是使用了 `Pin`，這使得在對 `poll` 的不同呼叫之間保持借用的資料成為可能（即「跨 yield 點借用」）。pinning 的機制在[引入它的 RFC](https://github.com/rust-lang/rfcs/pull/2349) 和[關於最新修訂的部落格文章](https://boats.gitlab.io/blog/post/rethinking-pin/)中有說明。

### 與 futures 0.1 的關係

上述歷史背景章節中概述的各種討論涵蓋了從 futures 0.1 到這些 API 的路徑。但簡而言之，有三個主要變化：

- 使用 `Pin<&mut self>` 而非僅僅 `&mut self`，這對於支援 `async` 區塊內的借用是必要的。`Unpin` 標記 trait 可以在手動撰寫 future 時恢復類似 futures 0.1 的人體工學和安全性。

- 從 `Future` 中移除*內建*錯誤，改為讓 future 在可能失敗時返回 `Result`。futures 0.3 crate 提供了一個 `TryFuture` trait，它內建了 `Result`，以在處理產生 `Result` 的 future 時提供更好的人體工學。移除錯誤型別在先前的討論串中已經討論過，但最重要的理由是為 `async fn` 提供正交的、可組合的語意，使其映射一般的 `fn`，而非*也*內建一種特定的錯誤處理風格。

- 明確傳遞 `Waker`，而非將其存放在執行緒區域儲存中。這自 futures 0.1 發布以來一直是一個激烈爭論的議題，本 RFC 並不打算重新審議它，但總結來說，主要優點是 (1) 在使用手動 future（相對於 `async` 區塊）時，更容易看出哪裡需要環境任務，以及 (2) `no_std` 相容性顯著更順暢。

為了彌合 futures 0.1 和 0.3 之間的差距，有多個相容性墊片，包括 futures crate 本身內建的一個，您只需使用 `.compat()` 組合器即可在兩者之間切換。這些相容層使得能夠順暢地將現有生態系統與新的 futures API 搭配使用，並使大型程式碼庫的漸進式轉換成為可能。

## 理由、缺點與替代方案

本 RFC 是自 1.0 以來提議對 `std` 的最重大新增之一。它讓我們承諾在標準函式庫中包含特定的任務和輪詢模型，並將我們綁定到 `Pin`。

到目前為止，我們已經能夠將任務/輪詢模型推進到 Rust 希望佔據的幾乎每個領域，主要的缺點基本上是缺乏 async/await 語法（以及它[支援的借用](https://aturon.github.io/tech/2018/04/24/async-borrowing/)）。

本 RFC 不打算提供對源自 futures crate 的任務模型的完整介紹。設計理由和替代方案的更完整說明可以在以下兩篇部落格文章中找到：

- [Rust 中的零成本 futures](https://aturon.github.io/tech/2016/08/11/futures/)
- [為 Rust 設計 futures](https://aturon.github.io/tech/2016/09/07/futures-design/)

總結而言，futures 的主要替代模型是基於回呼的方法，該方法在發現當前方法之前曾被嘗試了數月。根據我們的經驗，回呼方法在 Rust 中有幾個缺點：

- 它幾乎在所有地方都強制配置記憶體，因此與 no_std 不相容。
- 它使得正確處理取消變得*極其*困難，而使用提議的模型，取消就只是「drop」。
- 主觀而言，組合器程式碼相當複雜，而使用基於任務的模型，事情很快就能順利就緒。

整體 async/await 專案的一些額外背景和理由可在 [companion RFC] 中找到。

在本節的其餘部分，我們將深入探討本 RFC 與 futures 0.2 不同的具體 API 設計問題。

### 移除內建錯誤的理由、缺點與替代方案

在主要 trait 中移除內建錯誤型別有多種原因：

- **改善型別檢查和推斷**。錯誤型別是目前使用 futures 組合器時最大的痛點之一，無論是在嘗試讓不同型別匹配，還是在程式碼無法產生錯誤時導致的推斷失敗方面。需要明確的是，當 `async` 語法可用時，許多這些問題會變得不那麼突出。

- **非同步函式**。如果我們保留內建錯誤型別，`async fn` 應該如何運作就不太清楚了：它是否應該始終要求返回型別為 `Result`？如果不是，當返回非 `Result` 型別時會發生什麼？

- **組合器清晰度**。根據組合器是否依賴錯誤來拆分它們可以釐清語意。這對 stream *尤其*重要，因為錯誤處理是常見的困惑來源。

- **正交性**。一般而言，產生和處理錯誤與核心輪詢機制是可分離的，所以在其他條件相同的情況下，遵循 Rust 的一般設計原則，透過與 `Result` *組合*來處理錯誤似乎是好的做法。

話雖如此，對於錯誤密集的程式碼，即使有 `TryFuture`，也有實際的缺點：

- 需要額外的 import（如果程式碼匯入 futures prelude 則可以避免，也許我們可以更積極地鼓勵這一點）。

- 由一個 trait 來*限定*但*實作*另一個 trait 可能會令人困惑。

本 RFC 中的錯誤處理部分與其他部分是可分離的，因此主要的替代方案是保留內建的錯誤型別。

### 核心 trait 設計的理由、缺點與替代方案（關於 `Pin`）

撇開錯誤處理（它是正交的，在上面已討論過），本 RFC 中另一個主要項目是將核心輪詢方法改為使用 `Pin`，以及它與 `Unpin`/手動撰寫的 future 的關係。在 RFC 討論過程中，我們基本上確定了三種主要方法：

- **單一核心 trait**。這是 RFC 主文中採取的方法：只有一個核心 `Future` trait，它在 `Pin<&mut Self>` 上運作。另外還有一個 `poll_unpin` 輔助函式，用於在手動實作中處理 `Unpin` future。

- **兩個核心 trait**。我們可以提供兩個 trait，例如 `MoveFuture` 和 `Future`，其中一個在 `&mut self` 上運作，另一個在 `Pin<&mut Self>` 上運作。這使得可以繼續以 futures 0.2 風格撰寫程式碼，即無需匯入 `Pin`/`Unpin` 或以其他方式提及 pin。一個關鍵要求是互操作的需求，使得 `MoveFuture` 可以在任何需要 `Future` 的地方使用。至少有兩種方式可以實現這種互操作：

  - 透過為 `T: MoveFuture` 提供 `Future` 的一攬子實作 (blanket impl)。此方法目前會阻塞一些*其他*期望的實作（特別是關於 `Box` 和 `&mut`），但問題看起來不是根本性的。

  - 透過子 trait 關係，使得 `T: Future` 基本上被定義為 `for<'a> Pin<&mut 'a T>: MoveFuture` 的別名。不幸的是，這種「更高階」的 trait 關係在當前 trait 系統中運作不佳，且此方法也使手動實作 `Future` 時更加複雜，收益相對較少。

本 RFC 採取的「單一核心 trait」方法的缺點是，在手動撰寫可移動 future 時的人體工學影響：您現在需要匯入 `Pin` 和 `Unpin`，呼叫 `poll_unpin`，並為您的型別實作 `Unpin`。這些都相當機械化，但很煩人。`Pin` 人體工學的改善可能會消除其中一些問題，但仍有許多開放的問題。

另一方面，兩個 trait 的方法也有缺點。如果我們*同時*移除錯誤型別，就會出現組合爆炸，因為我們最終需要每個 trait 的 `Try` 變體（這也延伸到相關的 trait，如 `Stream`）。更廣泛地說，使用單一 trait 的方法，`Unpin` 充當一種「獨立旋鈕」，可以與其他關注點正交地應用；而使用兩個 trait 的方法，它被「混入」了。兩種兩 trait 方法目前都遇到了編譯器限制，儘管這當然不應該被作為決定性因素。

**本 RFC 選擇單一 trait 方法的主要原因是它是保守的、向前相容的選項，並且已在實踐中證明了自己**。可以在未來任何時候新增 `MoveFuture` 以及一攬子實作。因此，從本 RFC 提議的單一 `Future` trait 開始，在我們獲取經驗的同時保持最大的選擇開放性。

### 喚醒設計的理由、缺點與替代方案（`Waker`）

先前的迭代版本包含了一個單獨的喚醒型別 `LocalWaker`，它是 `!Send + !Sync` 的，可以用來實作最佳化的執行器行為，而無需原子參考計數或原子喚醒。然而，在實踐中，透過使用執行緒區域喚醒佇列、攜帶 ID 而非指向喚醒物件的指標、以及追蹤執行器 ID 或執行緒 ID 來執行執行時斷言（確保 `Waker` 沒有被跨執行緒傳送），相同的最佳化也是可以實現的。舉一個簡單的例子，一個沒有任何原子操作的單執行緒鎖定執行器可以如下實作：

```rust
struct Executor {
    // map from task id (usize) to task
    tasks: Slab<Task>,
    // list of woken tasks to poll
    work_queue: VecDeque<usize>,
}

thread_local! {
  pub static EXECUTOR: RefCell<Option<Executor>> = ...;
}

static VTABLE: &RawWakerVTable = &RawWakerVTable {
    clone: |data: *const ()| RawWaker { data, vtable: VTABLE, },
    wake: |data: *const ()| EXECUTOR.borrow_mut().as_mut().expect(...).work_queue.push(data as usize),
    drop,
};
```

雖然此解決方案提供的錯誤訊息不如 `LocalWaker` 方法好（因為它只能在 `wake` 在錯誤的執行緒上發生時才能 panic，而非在 `LocalWaker` 被轉換為 `Waker` 時就 panic），但它透過消除 `LocalWaker` 和 `Waker` 型別的重複，大幅簡化了面向使用者的 API。

在實踐中，Rust 生態系統中最常見的執行器可能會繼續是多執行緒相容的（正如今天一樣），因此最佳化此情境的人體工學優先於更專門化情境中更好的錯誤訊息。

## 先前技術
[prior-art]: #prior-art

在 async/await 標記法和以 futures（又名 promises）作為基礎方面都有大量的先前技術。提議的 futures API 特別受到 Scala 的 futures 的影響，並且在提供的轉接器方面與多種其他語言的 API 大致相似。

本 RFC 中模型更獨特的地方在於使用任務而非回呼。RFC 作者不知道其他 *futures* 函式庫使用此技術，但它在函數式程式設計中是一種相當知名的技術。最近的一個例子，請參閱[這篇論文](https://www.microsoft.com/en-us/research/wp-content/uploads/2011/01/monad-par.pdf)，關於 Haskell 中的平行處理。本 RFC 中似乎可能是新的想法，是將「彈跳床」技術與明確的、開放式的任務/喚醒模型融合在一起。

## 未解決的問題
[unresolved]: #unresolved-questions

目前沒有。
