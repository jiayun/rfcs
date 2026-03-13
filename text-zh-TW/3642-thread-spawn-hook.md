> 本文為 [RFC 3642](https://rust-lang.github.io/rfcs/3642-thread-spawn-hook.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `thread_spawn_hook`
- Start Date: 2024-05-22
- RFC PR: [rust-lang/rfcs#3642](https://github.com/rust-lang/rfcs/pull/3642)
- Rust Issue: [rust-lang/rust#132951](https://github.com/rust-lang/rust/issues/132951)

## 摘要

新增 `std::thread::add_spawn_hook`，用於為新產生的執行緒註冊鉤子（hook）。
這將有效地為我們提供「繼承執行緒本地變數」的功能，這是一個被廣泛要求的特性。

```rust
thread_local! {
    static MY_THREAD_LOCAL: Cell<u32> = Cell::new(0);
}

std::thread::add_spawn_hook(|_| {
    // Get the value of X in the spawning thread.
    let value = MY_THREAD_LOCAL.get();

    // Set the value of X in the newly spawned thread.
    move || MY_THREAD_LOCAL.set(value)
});
```

## 動機

執行緒本地變數（thread local variables）常被用於具有範疇的「全域」狀態。
舉例來說，一個測試框架可能會將目前單元測試的狀態或名稱儲存在執行緒本地變數中，
以便在同一個行程（process）中平行執行多個測試。

然而，當一個單元測試產生新執行緒時，這些資訊將無法跨執行緒保留，這造成了問題。

解決方案似乎是「繼承執行緒本地變數」：由新執行緒自動繼承的執行緒本地變數。

然而，要為執行緒本地變數加上這個特性並不容易。
執行緒本地變數是惰性初始化的。而在初始化時，父執行緒可能已經消失，
使得沒有可供繼承的值。
此外，即使父執行緒仍然存活，也沒有辦法在不造成競態條件（race condition）的情況下
存取父執行緒中的值。

允許在產生執行緒時執行鉤子，可以對執行緒本地變數的「繼承」方式進行精確控制。
可以直接 `clone()` 它們，也可以為其加入額外資訊，
甚至可以將相關資訊加入某個（全域）資料結構。

舉例來說，不只是自訂測試框架能在產生的執行緒之間持續追蹤單元測試狀態，
日誌／除錯／追蹤函式庫也可以追蹤哪個執行緒產生了哪個執行緒，
從而為使用者提供更有用的資訊。

## 公開介面

新增鉤子的方式：

```rust
// In std::thread:

/// Registers a function to run for every newly thread spawned.
///
/// The hook is executed in the parent thread, and returns a function
/// that will be executed in the new thread.
///
/// The hook is called with the `Thread` handle for the new thread.
///
/// The hook will only be added for the current thread and is inherited by the threads it spawns.
/// In other words, adding a hook has no effect on already running threads (other than the current
/// thread) and the threads they might spawn in the future.
///
/// The hooks will run in order, starting with the most recently added.
///
/// # Usage
///
/// ```
/// std::thread::add_spawn_hook(|_| {
///     ..; // This will run in the parent (spawning) thread.
///     move || {
///         ..; // This will run it the child (spawned) thread.
///     }
/// });
/// ```
///
/// # Example
///
/// A spawn hook can be used to "inherit" a thread local from the parent thread:
///
/// ```
/// use std::cell::Cell;
///
/// thread_local! {
///     static X: Cell<u32> = Cell::new(0);
/// }
///
/// // This needs to be done once in the main thread before spawning any threads.
/// std::thread::add_spawn_hook(|_| {
///     // Get the value of X in the spawning thread.
///     let value = X.get();
///     // Set the value of X in the newly spawned thread.
///     move || X.set(value)
/// });
///
/// X.set(123);
///
/// std::thread::spawn(|| {
///     assert_eq!(X.get(), 123);
/// }).join().unwrap();
/// ```
pub fn add_spawn_hook<F, G>(hook: F)
where
    F: 'static + Send + Sync + Fn(&Thread) -> G,
    G: 'static + Send + FnOnce();
```

以及在產生執行緒時選擇退出鉤子的方式：

```rust
// In std::thread:

impl Builder {
    /// Disables running and inheriting [spawn hooks](add_spawn_hook).
    ///
    /// Use this if the parent thread is in no way relevant for the child thread.
    /// For example, when lazily spawning threads for a thread pool.
    pub fn no_hooks(mut self) -> Builder;
}
```

## 實作

實作方式是一個*執行緒本地*的鉤子鏈結串列，由新產生的執行緒繼承。
這意味著新增鉤子只會影響目前執行緒以及其所有（直接和間接的）未來子執行緒，
不會全域地影響所有已在執行的執行緒。

產生執行緒的函式，例如 `std::thread::spawn`，最終會呼叫 `spawn_unchecked_`，
該函式會在父執行緒中執行鉤子——在子執行緒的 `Thread` 物件建立之後，
但在子執行緒實際產生之前。產生的 `FnOnce` 物件會被儲存並傳遞給子執行緒，
子執行緒將在繼續執行其主函式之前逐一執行它們。

## 缺點

- 實作需要為每個鉤子分配記憶體（以將其儲存在鉤子串列中），
  並且每次執行鉤子時也需要分配記憶體（以儲存產生的閉包）。

- 想要使用繼承執行緒本地變數的函式庫，必須在全域範圍內（例如在 `main` 函式開頭）
  註冊一個鉤子，並需要追蹤其鉤子是否已被新增。

- 如果執行緒是透過例如直接呼叫 pthread 產生的，繞過了 Rust 標準函式庫，
  則鉤子將不會被執行。
  （然而，libtest 中的輸出擷取已經是這種情況：
  當執行緒不是由 libstd 產生時，它無法跨執行緒運作。）

## 理由與替代方案

### 全域效果與執行緒本地效果

與 libc 的 `atexit()` 具有全域效果不同，`add_spawn_hook` 具有執行緒本地效果。

這意味著新增鉤子只會影響目前執行緒以及其所有（直接和間接的）未來子執行緒。
換句話說，新增鉤子對已在執行的執行緒（目前執行緒除外）及其未來可能產生的執行緒沒有影響。

另一種方案是擁有一組全域鉤子，影響任何現有或未來執行緒上所有新產生的執行緒。

兩者的實作都相對簡單且高效（只要不提供移除鉤子的選項）。

全域行為在此 RFC 的早期版本中被提出，
但函式庫 API 團隊表達了對探索「更局部」解決方案的偏好。

然而，「詞法上局部」的解決方案似乎僅對範疇執行緒（scoped threads）可行，
因為執行緒可以比其父執行緒存活更長，然後再產生更多執行緒。

執行緒本地效果（影響所有未來的子執行緒）似乎是我們在此能達到的最「局部」行為。

### 只能新增，無法移除

只有 `add_spawn_hook` 而沒有 `remove_spawn_hook`，
讓事情保持簡單，不需要透過某個識別符（handle 或名稱）來識別特定鉤子。

如果鉤子只需要有條件地執行，可以使用 `if` 陳述式。

如果不需要執行或繼承任何鉤子，可以使用 `Builder::no_hooks`。

### 產生時需要儲存空間

由於鉤子先在父執行緒上執行，再產生子執行緒，
那些鉤子的結果（要在子執行緒中執行的函式）需要被儲存。
這將需要堆積（heap）分配（雖然也許可以針對小型物件進行最佳化，
在一定大小限制內將其儲存在堆疊上）。

另一種不需要儲存空間的替代介面是可行的，但有其缺點。
這樣的介面會先產生子執行緒，再執行鉤子，
並允許鉤子在子執行緒繼續執行主函式之前，在其上執行一個閉包。大致如下：

```rust
std::thread::add_spawn_hook(|child| {
    // Get the value on the parent thread.
    let value = MY_THREAD_LOCAL.get();
    // Set the value on the child thread.
    child.exec(|| MY_THREAD_LOCAL.set(value));
});
```

這可以在不進行記憶體分配的情況下實作，
因為子執行緒執行的函式現在可以從父執行緒借用（borrow）。

然而，這意味著父執行緒必須阻塞，直到子執行緒被產生，
並且每個鉤子在兩個執行緒上都完成後才能繼續，
這將大幅降低執行緒建立的速度。

考量到產生一個執行緒本身就涉及多次記憶體分配和系統呼叫，
為了以顯著代價換取減少一次額外分配，似乎並不划算。

### 簽名中使用 `impl` 與 `dyn`

另一種替代介面可以使用 `dyn` 而非泛型，如下所示：

```rust
pub fn add_spawn_hook<F, G>(
    hook: Box<dyn Send + Sync + Fn(&Thread) -> Box<dyn FnOnce() + Send>>
);
```

然而，這主要帶來的是缺點：它要求使用者在幾個地方撰寫 `Box::new`，
並且阻止我們日後實作某些最佳化技巧，例如為多個鉤子結果使用單一記憶體分配。

### 一般函式與語言特性

就像 `std::panic::set_hook` 一樣，`std::thread::add_spawn_hook` 只是一個普通函式。

另一種方案是擁有某種特殊屬性，例如 `#[thread_spawn_hook]`，
類似於 `no_std` 程式中的 `#[panic_handler]`，或者利用潛在的未來
[全域註冊特性](https://github.com/rust-lang/rust/issues/125119)。

雖然這些做法在 `no_std` 的世界中可能合理，但產生執行緒（如同 panic 鉤子）
是一個僅限於 `std` 的功能，在這裡我們可以使用全域狀態和記憶體分配。

這種方法唯一潛在的優點可能是略微減少額外負擔，
但這個潛在的額外負擔與產生執行緒的整體成本相比微不足道。

缺點則相當多，包括：限制鉤子能做的事情和回傳值、需要巨集或特殊語法來註冊鉤子、
動態連結的潛在問題、額外的實作複雜性，以及可能需要等待語言特性的到來。

## 未解決的問題

- 鉤子的回傳值是否應該是 `Option`，以應對鉤子不需要在子執行緒中執行任何程式碼的情況？

- 鉤子是否應該能夠存取或配置子執行緒的更多資訊？例如設定其堆疊大小。
  （請注意，可以在之後由子執行緒變更的設定，例如執行緒名稱，
  已經可以透過在子執行緒上執行的程式碼中直接設定來達成。）

## 未來的可能性

- 在 libtest 中使用此功能進行輸出擷取（取代目前在 libstd 中具有特殊硬式編碼支援的實作）。

## 相關歷史

- 我當初撰寫 [RFC 3184 「執行緒本地 Cell 方法」](https://github.com/rust-lang/rfcs/pull/3184)
  的最初原因，是為了簡化執行緒產生鉤子（我當時正在試驗此功能）。
  沒有那個 RFC，執行緒產生鉤子的寫法會像是
  `let v = X.with(|x| x.get()); || X.with(|x| x.set(v))`，
  而不是簡潔的 `let v = X.get(); || X.set(v)`，
  這在人體工學上差了許多（而且行為也有細微差異）。
  這就是為什麼我等到那個 RFC 被合併並穩定化之後，才著手撰寫本 RFC。
