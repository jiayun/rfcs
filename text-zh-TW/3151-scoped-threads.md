> 本文為 [RFC 3151](https://rust-lang.github.io/rfcs/3151-scoped-threads.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: scoped_threads
- Start Date: 2019-02-26
- RFC PR: [rust-lang/rfcs#3151](https://github.com/rust-lang/rfcs/pull/3151)
- Rust Issue: [rust-lang/rust#93203](https://github.com/rust-lang/rust/issues/93203)

## 摘要
[summary]: #summary

在標準函式庫中加入 scoped threads，允許產生的執行緒從父執行緒借用變數。

範例：

```rust
let var = String::from("foo");

thread::scope(|s| {
    s.spawn(|_| println!("borrowed from thread #1: {}", var));
    s.spawn(|_| println!("borrowed from thread #2: {}", var));
});
```

## 動機
[motivation]: #motivation

在 Rust 1.0 發布之前，我們曾有
[`thread::scoped()`](https://docs.rs/thread-scoped/1.0.2/thread_scoped/)，用途與 scoped threads 相同，但後來發現它存在健全性問題，可能導致 use-after-free，因此被移除了。這個歷史事件被稱為
[leakpocalypse](http://cglab.ca/~abeinges/blah/everyone-poops/)。

幸運的是，舊的 scoped threads 可以透過依賴閉包而非 guard 來確保產生的執行緒自動 join 來修復。但我們當時對於將 scoped threads 納入 Rust 1.0 並不完全放心，因此決定它們應該先存在於外部 crate 中，未來再有機會回到標準函式庫。
從那時起已經過了四年，而未來就是現在。

[Crossbeam](https://docs.rs/crossbeam/0.7.1/crossbeam/thread/index.html)
中的 scoped threads 經過多年的經驗已趨成熟，如今我們有了一個足夠穩固的設計，可以提升到標準函式庫中。

更多內容請參閱[理由與替代方案](#理由與替代方案)章節。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

執行緒產生的「hello world」可能看起來像這樣：

```rust
let greeting = String::from("Hello world!");

let handle = thread::spawn(move || {
    println!("thread #1 says: {}", greeting);
});

handle.join().unwrap();
```

現在讓我們嘗試產生兩個使用相同 greeting 的執行緒。
不幸的是，我們必須 clone 它，因為
[`thread::spawn()`](https://doc.rust-lang.org/std/thread/fn.spawn.html)
有 `F: 'static` 的要求，代表執行緒無法借用區域變數：

```rust
let greeting = String::from("Hello world!");

let handle1 = thread::spawn({
    let greeting = greeting.clone();
    move || {
        println!("thread #1 says: {}", greeting);
    }
});

let handle2 = thread::spawn(move || {
    println!("thread #2 says: {}", greeting);
});

handle1.join().unwrap();
handle2.join().unwrap();
```

Scoped threads 來救場了！透過開啟一個新的 `thread::scope()` 區塊，
我們可以向編譯器證明在這個 scope 內產生的所有執行緒也都會在 scope 內結束：

```rust
let greeting = String::from("Hello world!");

thread::scope(|s| {
    let handle1 = s.spawn(|_| {
        println!("thread #1 says: {}", greeting);
    });

    let handle2 = s.spawn(|_| {
        println!("thread #2 says: {}", greeting);
    });

    handle1.join().unwrap();
    handle2.join().unwrap();
});
```

這代表存在於 scope 外部的變數可以毫無問題地被借用！

現在我們不再需要手動 join 執行緒了，因為所有未 join 的執行緒會在 scope 結束時自動 join：

```rust
let greeting = String::from("Hello world!");

thread::scope(|s| {
    s.spawn(|_| {
        println!("thread #1 says: {}", greeting);
    });

    s.spawn(|_| {
        println!("thread #2 says: {}", greeting);
    });
});
```

當以這種方式利用自動 join 時，請注意如果任何自動 join 的執行緒發生了 panic，`thread::scope()` 也會 panic。

你可能已經注意到，scoped threads 現在接受一個參數，它只是另一個對 `s` 的參考。由於 `s` 存在於 scope 內部，我們無法直接借用它。請改用傳入的參數來產生巢狀執行緒：

```rust
thread::scope(|s| {
    s.spawn(|s| {
        s.spawn(|_| {
            println!("I belong to the same `thread::scope()` as my parent thread")
        });
    });
});
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

我們在 `std::thread` 模組中加入兩個新型別：

```rust
struct Scope<'env> {}
struct ScopedJoinHandle<'scope, T> {}
```

生命週期 `'env` 代表 scope 外部的環境，而 `'scope` 代表 scope 本身。更精確地說，scope 外部的一切都比 `'env` 活得更久，而 `'scope` 比 scope 內部的一切都活得更久。生命週期關係為：

```
'variables_outside: 'env: 'scope: 'variables_inside
```

接下來，我們需要 `scope()` 和 `spawn()` 函式：

```rust
fn scope<'env, F, T>(f: F) -> T
where
    F: FnOnce(&Scope<'env>) -> T;

impl<'env> Scope<'env> {
    fn spawn<'scope, F, T>(&'scope self, f: F) -> ScopedJoinHandle<'scope, T>
    where
        F: FnOnce(&Scope<'env>) -> T + Send + 'env,
        T: Send + 'env;
}
```

這就是 scoped threads 的要點。

現在我們只需要再加兩樣東西就能讓 API 完整。首先，`ScopedJoinHandle` 等同於 `JoinHandle` 但綁定到 `'scope` 生命週期，因此它會有相同的方法。其次，thread builder 需要能夠在 scope 內產生執行緒：

```rust
impl<'scope, T> ScopedJoinHandle<'scope, T> {
    fn join(self) -> Result<T>;
    fn thread(&self) -> &Thread;
}

impl Builder {
    fn spawn_scoped<'scope, 'env, F, T>(
        self,
        &'scope Scope<'env>,
        f: F,
    ) -> io::Result<ScopedJoinHandle<'scope, T>>
    where
        F: FnOnce(&Scope<'env>) -> T + Send + 'env,
        T: Send + 'env;
}
```

## 缺點
[drawbacks]: #drawbacks

主要的缺點是 scoped threads 會讓標準函式庫稍微變大一些。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

* 讓 scoped threads 留在外部 crate 中。

  將它們放入標準函式庫有幾個優勢：

  * 這是一個非常常見且實用的工具，非常適合學習、測試和探索性程式設計。每個學習 Rust 的人在某個時刻都會遇到借用與執行緒的交互。有一個非常重要的教訓需要傳達：執行緒*確實*可以借用區域變數，但標準函式庫並沒有反映這一點。

  * 有些人可能會說我們應該完全不鼓勵使用執行緒，改為引導人們使用像 Rayon 和 Tokio 這樣的 executor。但即便如此，`thread::spawn()` 要求 `F: 'static` 且無法繞過這一點，仍然感覺像是標準函式庫中缺少的一塊。

  * 正確實作 scoped threads 非常棘手，因此由標準函式庫提供一個可靠的解決方案是好事。

  * 官方文件和書籍中有許多範例可以透過 scoped threads 來簡化。

  * Scoped threads 通常是比 `thread::spawn()` 更好的預設選擇，因為它們確保產生的執行緒被 join 且不會意外地「洩漏」。這在單元測試中有時是個問題，如果單元測試產生執行緒卻忘了 join，「懸置」的執行緒會不斷累積。

  * 使用者不斷在 IRC 和論壇上詢問 scoped threads。將它們作為 `std::thread` 中的「官方推薦」模式對所有人都有益。

* 從 `scope` 回傳一個包含所有捕獲 panic 的 `Result`。

  * 這很快就會變得複雜，因為可能有多個執行緒發生 panic。回傳一個 `Vec` 或其他 panic 集合並不總是最有用的介面，而且通常是不必要的。明確地對 `ScopedJoinHandle` 使用 `.join()` 來處理 panic 是最靈活且最有效率的方式，如果使用者想要處理它們的話。

* 不要將 `&Scope` 參數傳給執行緒。

  * `scope.spawn(|| ..)` 而非 `scope.spawn(|scope| ..)` 的寫法，如果你想在該閉包內使用 scope，就需要 `move` 關鍵字（`scope.spawn(move || ..)`），這會變得不好用。


## 先前技術
[prior-art]: #prior-art

Crossbeam 自 Rust 1.0 以來就有
[scoped threads](https://docs.rs/crossbeam/0.7.1/crossbeam/thread/index.html)。

Crossbeam 的 scoped threads 經歷了兩種設計。舊的設計來自 `thread::scoped()` 被移除的時期，當時我們想要一個適用於 Rust 1.0 時代的健全替代方案。新的設計來自去年的大幅重構：

* 舊版：https://docs.rs/crossbeam/0.2.12/crossbeam/fn.scope.html
* 新版：https://docs.rs/crossbeam/0.7.1/crossbeam/fn.scope.html

舊版與新版 scoped threads 之間有幾個差異：

1. `scope()` 現在會傳播子執行緒中未處理的 panic。
    在舊版設計中，panic 會被靜默忽略。
    使用者仍然可以透過手動操作 `ScopedJoinHandle` 來處理 panic。

2. 傳給 `Scope::spawn()` 的閉包現在接受一個 `&Scope<'env>` 參數，允許產生巢狀執行緒，這在舊版設計中是不可能的。
   Rayon 也類似地將參考傳給子任務。

3. 我們移除了 `Scope::defer()`，因為它並不實用、有 bug，而且行為不直觀。

4. `ScopedJoinHandle` 加入了 `'scope` 參數化，以防止它逃離 scope。

Rayon 也有 [scopes](https://docs.rs/rayon/1.0.3/rayon/struct.Scope.html)，但它們在不同的抽象層級上運作——Rayon 產生的是任務而非執行緒。它的 API 與本 RFC 提議的相同。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

這個概念是否能擴展到 async？會有行為或 API 上的差異嗎？

## 未來的可能性
[future-possibilities]: #future-possibilities

未來，我們也可以像 Rayon 一樣擁有一個能產生 scoped 任務的 thread pool。
