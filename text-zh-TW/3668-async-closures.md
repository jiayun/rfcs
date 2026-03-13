> 本文為 [RFC 3668](https://rust-lang.github.io/rfcs/3668-async-closures.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`async_closure`[^rework][^plural]
[^rework]: 本 RFC 重新制定了 [RFC 2394] 中的「async closures」章節
[^plural]: 原始功能名稱未使用複數形式，雖然使用複數更為正確，但此時可能已來不及更改。
- 開始日期：2024-06-25
- RFC PR：[rust-lang/rfcs#3668](https://github.com/rust-lang/rfcs/pull/3668)
- 追蹤 Issue：[rust-lang/rust#62290](https://github.com/rust-lang/rust/issues/62290)

[RFC 2394]: https://rust-lang.github.io/rfcs/2394-async_await.html#async--closures

## 摘要
[summary]: #summary

本 RFC 為 `Fn` 系列 trait bound 新增 `async` bound 修飾符。此組合目前會被解糖為一組不穩定的 `AsyncFn{,Mut,Once}` trait，平行於現有的 `Fn{,Mut,Once}` trait。

這些 trait 讓使用者能夠表達具有高階排名（higher-ranked）的 async 可呼叫型別 bound，並允許 async 閉包回傳從閉包捕獲值中借用的 future。

本 RFC 同時將這些 trait 與 `async || {}` 閉包語法連結起來，如同 [RFC 2394][] 中最初規劃的，並確認了第一級 async 閉包語法的必要性。

[RFC 2394]: (https://rust-lang.github.io/rfcs/2394-async_await.html#async--closures)

## 動機
[motivation]: #motivation

使用者在撰寫使用閉包和 `Fn` trait bound 的 async 程式碼時，會遇到兩個主要的陷阱：

- 無法表達高階排名的 async 函式簽名。
- 閉包無法回傳從閉包捕獲值中借用的 future。

我們將在下面的章節中分別討論這兩個問題。

### 無法表達高階排名的 async 函式簽名

使用者經常使用 `Fn()` trait bound 來撰寫更函式化的程式碼，並透過將特定邏輯抽取為回呼函式來減少程式碼重複。當將這些慣用法改寫為 async Rust 時，使用者會發現他們需要將 `Fn()` trait bound[^alloc] 拆分為兩個，以因應 `async` 區塊和 async 函式會回傳匿名 future 的事實。例如：
[^alloc]: 或是回傳一個具體的 future 型別，例如 `F: Fn() -> Pin<Box<dyn Future<Output = T>>>`。

```rust
async fn for_each_city<F, Fut>(mut f: F)
where
    F: for<'c> FnMut(&'c str) -> Fut,
    Fut: Future<Output = ()>,
{
    for x in ["New York", "London", "Tokyo"] {
        f(x).await;
    }
}
```

然而，當他們嘗試呼叫此程式碼時，使用者常常會遇到神秘的高階排名生命週期錯誤，例如：

```rust
async fn do_something(city_name: &str) { todo!() }

async fn main() {
    for_each_city(do_something).await;
}
```

```
error: implementation of `FnMut` is not general enough
  --> src/main.rs
   |
   |     for_each_city(do_something);
   |     ^^^^^^^^^^^^^^^^^^^^^^^^^^^ implementation of `FnMut` is not general enough
   |
   = note: `for<'a> fn(&'a str) -> impl Future<Output = ()> {do_something}` must implement `FnMut<(&str,)>`
   = note: ...but it actually implements `FnMut<(&'0 str,)>`, for some specific lifetime `'0`
```

這是因為 `Fut` 泛型參數的型別是由呼叫者在 `main` 中選擇的，它無法參考 `FnMut` trait bound 中的高階排名生命週期 `for<'c>`，但呼叫 `do_something` 所產生的匿名 future 確實捕獲了一個泛型生命週期參數，而且*必須*捕獲它才能使用 `&str` 引數。

### 閉包無法回傳從其捕獲值中借用的 future

當使用者想要*呼叫*一個接受 async 回呼引數的函式時，他們通常會使用 `|| async {}`（一個回傳匿名 future 的閉包），因為閉包可以從本地環境捕獲狀態，且語法簡潔。

然而，使用者很快就會遇到一個限制：他們無法在 async 區塊中以參考方式使用任何閉包的捕獲值。例如：

```rust
async fn parent_country(city_name: &str) -> String { todo!() }

async fn main() {
    // Collect the country names of each city in our list.
    let mut countries = vec![];
    for_each_city(|city_name| async {
        countries.push(parent_country(city_name).await);
    })
}
```

```
error: captured variable cannot escape `FnMut` closure body
  --> src/main.rs
   |
   |       let mut countries = vec![];
   |           ------------- variable defined here
   |       for_each_city(|city_name| async {
   |  _____________________________-_^
   | |                             |
   | |                             inferred to be a `FnMut` closure
   | |         countries.push(parent_country(city_name).await);
   | |         --------- variable captured here
   | |     }).await;
   | |_____^ returns an `async` block that contains a reference to a captured variable, which then escapes the closure body
   |
   = note: `FnMut` closures only have access to their captured variables while they are executing...
   = note: ...therefore, they cannot allow references to captured variables to escape
```

閉包回傳的 future 無法參考閉包的任何捕獲值，這個限制使得 `|| async {}` 在今天幾乎無法使用，除非例如複製資料並將 async 區塊宣告為 `move`。

為了讓這個功能正常運作，`FnMut` trait 需要是[「lending」](https://smallcultfollowing.com/babysteps/blog/2023/05/09/giving-lending-and-async-closures/#async-closures-are-a-lending-pattern)的；然而，實作通用 lending 閉包存在[複雜性](https://hackmd.io/@compiler-errors/async-closures#Lending-closures-are-not-typically-FnOnce)。

## 指引層級說明

（**注意**：關於 `async Fn*` 與 `AsyncFn*` 語法的命名，請參見[命名阻塞議題](#我們如何稱呼這個-trait)。本 RFC 使用 `async Fn` 語法來表示 trait bound，以避免重複說明兩種不同的提議語法，但語法仍是一個未決問題。）

就像你可以撰寫接受閉包的函式一樣，你也可以撰寫接受 async 閉包的函式：

```rust
async fn takes_async_closure(f: impl async Fn(u64)) {
    f(0).await;
    f(1).await;
}

takes_async_closure(async |i| {
    core::future::ready(i).await;
    println!("done with {i}.");
});
```

我們建議使用者撰寫 `async Fn()`/`async FnMut()`/`async FnOnce()` 以及 `async ||` 來表示 async 閉包。這比回傳 future 的閉包更為靈活，原因在本 RFC 其他部分有說明。

Async 閉包的行為與閉包類似，且可以指定其簽名的部分內容：

```rust
// They can have arguments annotated with types:
let arg = async |x: i32| { async_add(x, 1).await };

// They can have their return types annotated:
let ret = async || -> Vec<Id> { async_iterator.collect().await };

// They can be higher-ranked:
let hr = async |x: &str| { do_something(x).await };

// They can capture values by move:
let s = String::from("hello, world");
let c = async move || { do_something(&s).await };
```

當被呼叫時，它們會回傳一個對應於閉包主體（尚未執行）的匿名 future 型別。這些可以像任何其他 future 一樣被 await。

`async Fn` trait bound 語法可以在任何允許 trait bound 的地方使用，例如：

```rust
/// In return-position impl trait:
fn closure() -> impl async Fn() { async || {} }

/// In trait bounds:
trait Foo<F>: Sized
where
    F: async Fn()
{
    fn new(f: F) -> Self;
}

/// in GATs:
trait Gat {
    type AsyncHasher<T>: async Fn(T) -> i32;
}
```

## 詳細說明

### `AsyncFn*`

本 RFC 首先引入一系列 `AsyncFn` trait，用以展示 async 閉包的 lending 行為。這些 trait 的設計意圖是保持不穩定狀態，不可命名或實作，就像 `Fn` trait 一樣。儘管如此，我們將描述這些 trait 的細節，以解釋它們所啟用的面向使用者的功能。

這些 trait 的定義如下（省略 `rustc_` 屬性和 `"rust-call"` ABI）：


> [!NOTE]
> 我們省略了一些關於 `"rust-call"` 呼叫慣例以及 `Args` 參數被強制為元組的細節。

```rust
/// An async-aware version of the [`FnOnce`](crate::ops::FnOnce) trait.
///
/// All `async fn` and functions returning futures implement this trait.
pub trait AsyncFnOnce<Args> {
    /// Future returned by [`AsyncFnOnce::async_call_once`].
    type CallOnceFuture: Future<Output = Self::Output>;

    /// Output type of the called closure's future.
    type Output;

    /// Call the [`AsyncFnOnce`], returning a future which may move out of the called closure.
    fn async_call_once(self, args: Args) -> Self::CallOnceFuture;
}

/// An async-aware version of the [`FnMut`](crate::ops::FnMut) trait.
///
/// All `async fn` and functions returning futures implement this trait.
pub trait AsyncFnMut<Args>: AsyncFnOnce<Args> {
    /// Future returned by [`AsyncFnMut::async_call_mut`] and [`AsyncFn::async_call`].
    type CallRefFuture<'a>: Future<Output = Self::Output>
    where
        Self: 'a;

    /// Call the [`AsyncFnMut`], returning a future which may borrow from the called closure.
    fn async_call_mut(&mut self, args: Args) -> Self::CallRefFuture<'_>;
}

/// An async-aware version of the [`Fn`](crate::ops::Fn) trait.
///
/// All `async fn` and functions returning futures implement this trait.
pub trait AsyncFn<Args>: AsyncFnMut<Args> {
    /// Call the [`AsyncFn`], returning a future which may borrow from the called closure.
    fn async_call(&self, args: Args) -> Self::CallRefFuture<'_>;
}
```

### `AsyncFn*` trait 的關聯型別不可命名

與目前 `Fn*` trait 的情況不同，本 RFC 將 `AsyncFn*` trait 的關聯型別保留為實作細節，這些型別不會作為本 RFC 所指定的穩定介面的一部分而可被命名。

也就是說，使用現有的 `FnOnce` trait，我們今天可以在穩定版 Rust 中這樣撰寫：

```rust
fn foo<F, T>()
where
    F: FnOnce() -> T,
    F::Output: Send, //~ OK
{
}
```

（我們在 [#34365](https://github.com/rust-lang/rust/pull/34365) 中決定允許這樣做。）

然而，本 RFC 將上述 trait 的關聯型別保留為實作細節，因此以下程式碼無法運作：

```rust
fn foo<F, T>()
where
    F: async FnOnce() -> T,
    F::Output: Send,
    //~^ ERROR use of unstable library feature
    F::CallOnceFuture: Send,
    //~^ ERROR use of unstable library feature
{
}
```

### `Fn()` trait bound 上的 `async` bound 修飾符

（**注意**：請參見[命名阻塞議題](#我們如何稱呼這個-trait)，這反映出這仍是一個未決問題。重申阻塞議題：在本 RFC 中，我們通常將 async trait bound 的面向使用者語義命名為 `async Fn*`，而我們使用 `AsyncFn*` 這個名稱來表示 trait 實作的內部細節，以展示 lending 行為。）

上述指定的 `AsyncFn*` trait 可以透過在 `Fn` trait bound 上使用新的 `async` bound 修飾符來命名。也就是說，`async Fn*() -> T` 在 bound 中會被解糖為 `AsyncFn*() -> T`，其中 `Fn*` 是三種現有函式 trait 中的一種：`Fn`/`FnMut`/`FnOnce`。

本 RFC 指定了對文法中 _TraitBound_ 非終結符號的修改：

> **<sup>語法</sup>**
> _TraitBound_ :
> &nbsp;&nbsp;&nbsp;&nbsp;`async`<sup>?</sup> `?`<sup>?</sup> _ForLifetimes_<sup>?</sup> _TypePath_\
> &nbsp;&nbsp;| `(` `async`<sup>?</sup> `?`<sup>?</sup> _ForLifetimes_<sup>?</sup> _TypePath_ `)`

**注意**：文法指定任何 `for<'a>` 高階排名生命週期出現在 `?` trait 極性*之後*。這看起來不一致，但應該獨立於本 RFC 進行修改。關於如何處理 `?`、`for<'a>` 和 `async` 的排序問題，或者我們是否要將 `async` trait 分離為自己的產生規則以強制正確的 `for<'a> async` 排序，存在一個未決問題。

由於文法不區分括號化和角括號泛型在 `_TypePath_` 中的使用，`async` 作為 trait bound 修飾符將在*解析*時被所有 trait bound **接受**，但如果它沒有附加到括號化的 `Fn()` trait bound 上，將在展開*後*被編譯器**拒絕**。同樣地，`async` 和 `?` 的組合在語法上有效但語義上無效，將在展開後被編譯器拒絕。

使用者可以在所有允許 trait bound 的位置撰寫 `async Fn*() -> T` trait bound，例如：

```rust
fn test(f: F) where F: async Fn() -> i32 {}

fn apit(f: impl async Fn() -> i32) {}

trait Tr {
    type Callable: async Fn() -> i32;
}

// Allowed syntactically; not currently object-safe:
let _: Box<dyn async Fn()> = todo!();
```

### `async Fn*()` 何時被實作？

所有目前穩定的可呼叫型別（即閉包、函式項目、函式指標和 `dyn Fn*` trait 物件）在實作了 `Fn*() -> Fut`（對於某些輸出型別 `Fut`）且 `Fut` 實作了 `Future<Output = T>` 的情況下，會自動實作 `async Fn*() -> T`。

這是為了確保 `async Fn*()` trait bound 與現有回傳 future 的可呼叫型別具有最大相容性，例如 async 函式項目和回傳 boxed future 的閉包。Async 閉包也會實作 `async Fn*()`，但它們與此 trait 的關係在 RFC 後面有詳細說明——特別是 `CallRefFuture` 和 `CallOnceFuture` 關聯型別之間的關係。

這些實作是內建的，但可以概念上理解為：

```rust
impl<F, Args, Fut, T> AsyncFnOnce<Args> for F
where
    F: FnOnce<A, Output = Fut>,
    Fut: Future<Output = T>,
{
    type Output = T;
    type CallOnceFuture = Fut;

    fn async_call_once(self, args: Args) -> Self::CallOnceFuture {
        FnOnce::call_once(self, args)
    }
}
```

`AsyncFnMut` 和 `AsyncFn` 也類似，分別需要對應的 `FnMut` 和 `Fn` trait bound。

**注意**：這目前只適用於*具體*的可呼叫型別——例如，`impl Fn() -> impl Future<Output = ()>` 不會實作 `impl async Fn()`，因為這些 blanket impl 在現實中並不存在。這在未來可能會放寬。使用者可以透過將其型別包裝在 async 閉包中並呼叫它來解決此問題。

這些實作是內建的原因是因為使用 blanket impl 會導致與 async 閉包的內建 `AsyncFn*` 實作產生重疊，而 async 閉包必須有不同的實作以支援自借用（self-borrowing）的 future。

一些今天已實作 `async Fn()` 的穩定型別包括，例如：

```rust
// Async functions:
async fn foo() {}

// Functions that return a concrete future type:
fn foo() -> Pin<Box<dyn Future<Output = ()>>> { Box::pin(async {}) }

// Closures that return an async block:
let c = || async {};
```

值得注意的是，我們現在可以表達高階排名的 async 回呼 bound：

```rust
// We could also use APIT: `mut f: impl async FnMut(&str)`.
async fn for_each_city<F>(mut f: F)
where
    F: async FnMut(&str),
//     ...which is sugar for:
//  F: for<'a> async FnMut(&'a str),
{
    for x in ["New York", "London", "Tokyo"] {
        f(x).await;
    }
}

async fn increment_city_population_db_query(city_name: &str) { todo!() }

async fn main() {
    // Works for `async fn` that is higher-ranked.
    for_each_city(increment_city_population_db_query).await;
}
```

### Async 閉包

Async 閉包最初在 [RFC 2394][] 中被規範。本 RFC 不影響其語法，但制定了它們如何與 `AsyncFn*` trait 互動的新規則。

與 async 函式一樣，async 閉包會回傳執行閉包主體中程式碼的 future。與閉包一樣，如果在主體中提及了周圍環境的變數，它們可以捕獲這些變數。每個變數以允許的最寬鬆捕獲模式被捕獲，且此捕獲分析通常遵循與閉包相同的規則，包括根據 [RFC 2229](https://rust-lang.github.io/rfcs/2229-capture-disjoint-fields.html) 允許不相交捕獲。

#### Async 閉包允許自借用

然而，由於 async 閉包回傳 future 而不是直接執行其主體，對應於主體的 future 必須*自身*捕獲閉包的所有捕獲值。這些值以允許的最寬鬆捕獲模式被捕獲，這（除非捕獲值是以 by-value 方式消耗的）需要從閉包本身借用。

例如：

```rust
let vec: Vec<String> = vec![];

let closure = async || {
    vec.push(ready(String::from("")).await);
};
```

閉包以某個 `&'closure mut Vec<String>` 捕獲 `vec`，其存活直到閉包被丟棄。然後每次呼叫閉包都會重新借用該可變參考 `&'call mut Vec<String>`，其存活直到 future 被丟棄（例如被 `await`）。

另一個範例：

```rust
let string: String = "Hello, world".into();

let closure = async move || {
    ready(&string).await;
};
```

閉包被標記為 `move`，這意味著它以*值*取得 string 的所有權。然而，如果 future 也從閉包*取得* string 的所有權，那麼閉包就只能被呼叫一次。這不是問題，因為根據閉包主體中 `string` 的使用方式，future 只需要取得它的參考就可以呼叫 `ready`。因此，future 捕獲 `&'call String`，其生命週期存活直到 future 被丟棄。

#### 閉包種類分析

與一般閉包類似，async 閉包總是實作 `AsyncFnOnce`。如果它們不移動任何捕獲值，則額外實作 `AsyncFnMut`；如果它們額外不修改其捕獲值，則實作 `AsyncFn`。

Async 閉包無條件地實作（非 async 的）`FnOnce` trait。如果它們不移動、不修改其捕獲值，且 future 不從閉包借用任何資料，則實作 `FnMut` 和 `Fn`。如果被借用的資料是閉包所擁有的或借用是可變的，則 future 會從閉包借用資料。

例如：

```rust
let s = String::from("hello, world");
// Implements `async Fn()` along with `FnMut` and `Fn`
// because it can copy the `&String` that it captures.
let _ = async || {
    println!("{s}");
};

let s = String::from("hello, world");
// Implements `async Fn()` but not `FnMut` or `Fn` because
// it moves and owns a value of type `String`, and therefore
// the future it returns needs to take a pointer to data
// owned by the closure.
let _ = async move || {
    println!("{s}");
};

let mut s = String::from("hello, world");
// Implements `async FnMut()` but not `FnMut` or `Fn`
// because it needs to reborrow a mutable pointer to `s`.
let _ = async move || {
    s.push('!');
};
```

#### 關於 `AsyncFnOnce` 實作的細節，`CallOnceFuture` 與 `CallRefFuture`

從使用者的角度來看，如果他們有一個 `async FnMut` 閉包，那麼他們應該能夠以與 `async FnOnce` 閉包統一的方式「只呼叫它一次」。這是因為 `FnOnce` 對被呼叫者來說被視為比 `FnMut` 限制更少，而我們在 `async Fn*` trait bound 中保留了這個區別。

如果閉包被推斷為 `async Fn` 或 `async FnMut`，那麼編譯器需要為閉包合成一個 `async FnOnce` 實作，該實作回傳一個不從閉包借用任何捕獲值，而是將這些捕獲值*移動*到 future 中的 future。合成一個由 `async FnOnce` 回傳的不同 future 是必要的，因為該 trait 在呼叫時會*消耗*閉包（從方法簽名中的 `self` 接收者型別可以看出），這意味著自借用的 future 將會有指向已丟棄資料的參考。這是一個有趣的問題，在 [compiler-errors 撰寫的關於 async 閉包的部落格文章][blog post]中有更詳細的描述。

這反映在不穩定的 trait 實作中，`AsyncFnOnce::CallOnceFuture` 是與 `AsyncFnMut::CallRefFuture` 不同的型別。後者是泛型關聯型別（GAT），因為它支援被呼叫的 async 閉包的自借用，而前者不是，因為它必須擁有 async 閉包主體中提及的所有捕獲值。

例如：

```rust
let s = String::from("hello, world");

let closure = async move || {
    ready(&s);
};
// At this point, `s` is moved out of.  However, the
// allocation for `s` is still live.  It just lives as a
// captured field in `closure`.

// Manually call `AsyncFnOnce` -- this isn't stable since
// `AsyncFnOnce` isn't stable, but it's useful for the demo.
let fut = AsyncFnOnce::call_once(closure, ());
// At this point, `closure` is dropped.  However, the
// allocation for `s` is still live.  It now lives as a
// captured field in `fut`.

fut.await;
// After the future is awaited, it's dropped.  At that
// point, the allocation for `s` is dropped.
```

就編譯器實作而言，雖然這些是不同的 future，但它們仍然有相同的 `Output` 型別（換句話說，它們的 future await 後得到相同的型別），而且對於具有 `async Fn*` 實作的型別，兩種 future 型別的*執行方式*相同，因為它們執行相同的 future 主體。它們只在捕獲值上不同。鑑於使用者通常不關心具體的 future 型別本身，而只關心其最終的輸出型別，且兩個 future 都是完全匿名的，透過 `async_call_mut` 與 `async_call_once` 呼叫 `async FnMut` 時使用不同 future 的事實，除了病態範例外是不可察覺的。

### 與回傳型別記號的互動，命名呼叫所回傳的 future

使用 `async Fn() -> T` trait bound 時，除了知道呼叫 async 閉包回傳的是一個 `Future` 且 await 該 future 會回傳 `T` 之外，我們不知道任何其他資訊。

這並不總是足夠的，例如，如果你想將一個 future 生成到另一個執行緒上：

```rust
async fn foo(x: impl async Fn(&str)) -> Result<()> {
    tokio::spawn(x("hello, world")).await
}
```

```
error[E0277]: cannot be sent between threads safely
   --> src/lib.rs
    |
    |     tokio::spawn(x("hello, world")).await
    |     ------------ ^^^^^^^^^^^^^^^^^ cannot be sent between threads safely
    |     |
    |     required by a bound introduced by this call
```

隨著 RTN（回傳型別記號）[RFC 3654](https://github.com/rust-lang/rfcs/pull/3654) 的接受，本 RFC 指定使用者將被允許對同時受 `async Fn()` 約束的型別參數新增類似 RTN 的 bound。具體而言，此 bound 會展開以同時約束 `CallOnceFuture` 和 `CallRefFuture`（如果後者存在的話）：

```rust
async fn foo(x: F) -> Result<()>
where
    F: async Fn(&str) -> Result<()>,
    // The future from calling `F` is `Send` and `'static`.
    F(..): Send + 'static,
    // Which expands to two bounds:
    // `for<'a> <F as AsyncFnMut>::CallRefFuture<'a>: Send`
    // `<F as AsyncFnOnce>::CallOnceFuture: Send`
    // the latter is only if `F` is bounded with `async Fn` or `async FnMut`.
{
    tokio::spawn(x("hello, world")).await
}
```

此 bound 僅在有對應的 `async Fn*()` trait bound 時才有效。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為什麼我們需要一組新的 `AsyncFn*` trait？

如動機章節所示，我們需要一組*lending* 的 trait 來表示從閉包捕獲值借用的 future。這在[一篇關於 async 閉包的部落格文章][blog post]中有更詳細的描述。

[blog post]: https://hackmd.io/@compiler-errors/async-closures

從技術上來說，我們只需要在 `Fn*` trait 的階層中新增 `LendingFn` 和 `LendingFnMut` 來支援 async 閉包自借用模式的具體細節，這將使我們擁有如下的 trait 階層：

```mermaid
flowchart LR

Fn
FnMut
FnOnce
LendingFn
LendingFnMut

Fn -- isa --> FnMut
FnMut -- isa --> FnOnce

LendingFn -- isa --> LendingFnMut

Fn -- isa --> LendingFn
FnMut -- isa --> LendingFnMut
```

在此情況下，`async Fn()` 將被解糖為 `LendingFnMut` trait bound 和 `FnOnce` trait bound，如下：

```rust
where F: async Fn() -> i32

// is

where F: for<'s> LendingFn<LendingOutput<'s>: Future<Output = i32>> + FnOnce<Output: Future<Output = i32>>
```

然而，有一些具體的技術實作細節限制了我們在編譯器中以人體工學方式使用 `LendingFn` 的能力。這些與以下問題有關：

- 閉包簽名推斷。
- 高階排名 trait bound 的限制。
- 錯誤訊息的不足。

這些限制，加上底層 trait 不應影響 async 閉包和 async `Fn` trait bound 的使用者體驗這一事實，使我們目前選擇了 `AsyncFn*`。為確保我們最終能遷移到這些更通用的 trait，我們將精確的 `AsyncFn*` trait 定義（包括關聯型別）保留為實作細節。

### 為什麼我們不能只使用 `|| async {}`？

`async ||` 與 `async fn` 類似，且有一種直覺的、第一級的方式來宣告 future 的回傳型別：

```rust
let c = async || -> i32 { 0 };
```

目前沒有方法在回傳 future 的閉包中標註 future 的回傳型別：

```rust
let c = || -> /* ??? */ async { 0 };
```

我們可以重新使用 `impl Future` 來讓使用者能夠在這個位置標註閉包回傳的 future 型別，但這需要賦予 `impl Trait` 又一個微妙不同的含義，因為 async 閉包在以 by-ref 或 by-move 方式被呼叫時會回傳*不同*的型別。

這也會有微妙的限制，例如：

```rust
// Easy to reanalyze as an async closure.
let _ = || async { do_stuff().await };

// Not possible to reanalyze as an async closure without a lot more work.
let _ = || {
    let fut = async { do_stuff().await };
    fut
};
```

### 為什麼不用 `F: AsyncFn() -> T`，直接命名 `AsyncFn*`？

（**注意**：請參見[命名阻塞議題](#我們如何稱呼這個-trait)，這反映出這仍是一個未決問題。）

重新使用 `async` 關鍵字讓使用者能夠透過類比來理解 `async Fn() -> T` trait bound 的功能，因為他們已經知道在某個 `fn foo() -> T` 前面加上 `async` 會使其回傳 `impl Future<Output = T>` 而非型別 `T`。

### 為什麼我們甚至需要 `AsyncFnOnce`？

我們可以將 `async FnOnce() -> T` 直接解糖為 `FnOnce<(), Output: Future<Output = T>>`。對於一個實作細節來說，這似乎過於複雜，因為使用者永遠不應該關心 `AsyncFnOnce` trait bound *背後*的東西。

### 為什麼我們建議 `AsyncFnOnce::Output` 型別保持不穩定，不像 `FnOnce::Output`？

如上所述，`FnOnce::Output` 在 [#34365](https://github.com/rust-lang/rust/pull/34365) 中被穩定化，作為修復一個 bug 時避免破壞生態系統程式碼的替代方案，該 bug 是在「型別相依」的關聯型別路徑（例如未以 trait 限定的 `T::Output`）中偵測不穩定關聯項目的使用。這允許在穩定版上撰寫以下程式碼：

```rust
fn foo<F, T>()
where
    F: FnOnce() -> T,
    F::Output: Send, //~ OK
{
}
```

然而，該關聯型別的穩定化實際上並未啟用新的表達能力，`FnOnce::Output` 只是作為一個已可命名的現有型別的型別別名。

這是因為與其他定義了 `Output` 關聯型別的 `std::ops::*` trait（例如 `Add`）相比，`Fn*` trait bound 的獨特之處在於 `FnOnce::Output` 的關聯型別總是由括號化泛型語法所限制。換句話說，給定 `F: Fn*() -> T`，`F::Output` 總是可以被某個型別 `T` 替換，因為 `T` 是完成括號化 trait bound 語法所必需的[^higher]。這樣一來，透過 `Output` 關聯型別命名一個型別並不比直接命名該型別更通用或更靈活：

[^higher]: 事實上，`::Output` 語法甚至不能讓高階排名 `Fn` trait bound 的回傳型別更容易命名：https://godbolt.org/z/1rTGhfr9x

```rust
fn foo<F, T>()
where
    F: FnOnce() -> T,
    F::Output: Send,
    // Should just be rewritten like:
    T: Send,
{
}
```

暴露 `AsyncFnOnce` 的 `Output` 型別會使最終遷移到其他 `async Fn*` 解糖方式變得更加複雜。例如，如果 `AsyncFnOnce` 被 trait 別名取代為 `FnOnce`，可能會改變 `Output` 的含義，使得需要擴展語言或在編譯器中加入 hack 來保留其含義。

鑑於將 `Output` 關聯型別保持為不穩定並不會顯著影響表達能力，我們預期不會在 async 閉包同時穩定化此關聯型別，且該關聯型別的穩定化報告應該說明它如何影響未來改變 `async Fn*` 解糖方式的可能性。

## 缺點
[drawbacks]: #drawbacks

### 使用者可能會混淆而寫出 `|| async {}` 而非 `async || {}`

使用者可能會困惑應該寫 `|| async {}` 還是 `async || {}`。`async || {}` 在 lending 方面具有額外的「超能力」，如果他們反轉順序，可能會導致使用者遇到不必要的錯誤。

我們應該能夠偵測到使用者寫了 `|| async {}` 且隨後遇到借用檢查器問題的情況，並給出有用的錯誤訊息來移動 `async` 關鍵字。我們也可以在*確實*通過編譯的程式碼中對 `|| async {}` 發出 lint 警告，因為它的表達能力不如 `async || {}`。

### 使用者可能會寫 `F: Fn() -> Fut, Fut: Future<Output = T>` 而非 `F: async Fn() -> T`

如果使用者嘗試以「舊式」trait bound 用兩個泛型參數 `F: Fn() -> Fut` 和 `Fut: Future<Output = T>` 來撰寫，也會發生類似的問題。例如：

```rust
async fn for_each_city<F, Fut>(cb: F)
where
    F: Fn(&str) -> Fut,
    Fut: Future<Output = ()>,
{
    for x in ["New York", "London", "Tokyo"] {
        cb(x).await;
    }
}
```

這有兩個原因是有問題的：

1. 雖然 `Fn` trait bound 可以是高階排名的，但回傳的 future 不能是，因為我們需要推斷單一型別參數替換以使 `Future` bound 成立。
2. 在這種情況下，async 閉包沒有辦法是 lending 的，因此閉包的表達能力受到限制。

我們同樣可以實作一個 lint 來偵測使用者撰寫這些兩部分 bound 的情況，並建議他們改為撰寫單一的 `async Fn() -> T` bound。這伴隨著移除函式簽名中型別參數的一般注意事項，例如 semver 不相容性（因為型別參數可能會被 turbofish 使用）。然而，當使用者設計新的 API 時，他們在想要泛化一個回傳 future 的閉包時，應該總是選擇 `async Fn` trait bound。

### 缺少解糖

無法直接命名呼叫某個泛型 `T: async Fn()` 所回傳的 future。這意味著例如無法轉換 `futures-rs` 的 [`StreamExt::then` 組合器](https://docs.rs/futures/0.3.30/futures/stream/trait.StreamExt.html#method.then)，因為輸出 future 在組合器回傳的 [`Then`](https://docs.rs/futures-util/0.3.30/src/futures_util/stream/stream/then.rs.html#19) 定義中被參考。

例如，考慮一個允許在 future 下映射 stream 的 `Then` 組合器：

```rust
pub struct Then<St, F, Fut, U>
where
    St: Stream,
    F: async FnMut(St::Item) -> Fut::Output,
    Fut: Future,
{
    stream: St,
    fun: F,
    future: Option</* how do we name this future type? */>,

}
```

這裡的第一個問題是 RTN [RFC 3654](https://github.com/rust-lang/rfcs/pull/3654) 指出 RTN 只允許在 *trait bound* 位置使用，因此我們不能在型別位置（如此 struct 欄位中）使用它來命名回傳的 future，除非有進一步的設計工作。

其次，即使我們可以直接命名 `CallRefFuture` 型別，我們仍然需要一個生命週期來填入 GAT。概念上，future 存活於處理 stream 中單一元素的暫時期間，這無法用生命週期引數來表示。我們需要某種 `'unsafe` 或 unsafe binder 型別。

修復這個問題是我們有興趣在近期追求的後續目標。關於在 struct 位置命名 future 型別的設計工作可以在本 RFC 所暴露的內容之上額外完成，且與如何在 struct 欄位和其他非推斷型別位置中使用 RTN 的更大問題相關。

## 先前技術
[prior-art]: #prior-art

[RFC 2394] 在非常高的層次上描述了 async 閉包，並表示使用者很可能最終會需要這個功能。本 RFC 確認了這個預測。

## 未解決問題
[unresolved-questions]: #unresolved-questions

### 我們如何稱呼這個 trait？

關於應該將 bound 稱為 `T: AsyncFn()` 還是 `T: async Fn()`，存在一些討論。如上所述，對於 `async Fn()` 是否是我們想要承諾用來命名這些 bound 的語法，尚未達成完全共識，但為了將 `async Fn` 是面向使用者的 trait 系列這一事實與 `AsyncFn` 是實作細節的 trait 解耦，本 RFC 分別命名它們。

### `? for<'a>` 及其與 `async` 的互動

目前在 nightly 上，我們將 `async` trait bound 修飾符與 `?`（稱為極性）一起解析在 `for<'a>` 生命週期繫結器*之前*。這可能應該被修正，使繫結器出現在 trait 的*外部*，如下：

```
where T: for<'a> async ?Trait
```

（這在語義上無效但語法上有效。）這目前在 [rust-lang/rust#127054](https://github.com/rust-lang/rust/pull/127054) 中被提議，應在穩定化之前決定，且穩定化報告可以重新確認 `for<'a>` 和 `async` 的正確排序。

### `async || {}` 在哪些地方與 `|| async {}` 不完全向後相容

Async 閉包的穩定化報告應徹底記錄任何將 `|| async {}` 改寫為 `async || {}` 會導致錯誤的情況，因為這些將成為採用 async 閉包的陷阱。

一個預測的不足之處可能是由於閉包簽名推斷的極端情況和[前一章節](#使用者可能會寫-f-fn---fut-fut-futureoutput--t-而非-f-async-fn---t)中提到的 pre-async-closure trait bound。這不一定是阻塞因素，因為隨著生態系統遷移到 `async Fn()` 風格的 trait bound，閉包簽名推斷將會恢復。

## 未來可能性
[future-possibilities]: #future-possibilities

### `gen Fn()`、`async gen Fn()`

其他類協程修飾符的存在，例如 `gen`（[RFC 3513](https://rust-lang.github.io/rfcs/3513-gen-blocks.html)）和 `async gen`，表明我們也應該考慮在閉包和 `Fn()` trait bound 中支援它們。

這應該不難支援，且我們可以透過遷移到通用的 `LendingFn*` trait 來進一步統一這些。這有一些實作上的考量，但從長期來看應該是可行的。

### 在任意 trait 上使用 `async` bound 修飾符

之前有過關於在任意 trait 上允許 `async` trait bound 的討論，可能基於 `?async` maybe-async 泛型系統。

本 RFC 既不要求實作這個更通用的語言擴展，也不一定排除這最終成為可能，因為 `AsyncFn*` 仍然是不穩定且不可實作的。

### 使 `async Fn()` 成為 object-safe

未來應進行工作使 `async Fn()` 成為 object-safe，以便可以在 `Box` 等中使用。例如：

```rust
let handlers: HashMap<Id, Box<dyn async Fn()>> = todo!();
```

這項工作很可能採取與使 trait 中的 `async fn` 成為 object-safe 類似的方法，因為主要問題是如何「擦除」async 閉包或可呼叫型別所回傳的 future，而每個 trait 的實作都不同。

### 將底層定義改為使用 `LendingFn*`

如上所述，`async Fn*()` trait bound 可以被調整為解糖為 `LendingFn*` + `FnOnce` trait bound，使用關聯型別 bound 如下：

```rust
where F: async Fn() -> i32

// desugars to

where F: for<'s> LendingFn<LendingOutput<'s>: Future<Output = i32>> + FnOnce<Output: Future<Output = i32>>
```

這應該可以在不影響現有程式碼的情況下完成，但仍然受到高階排名 trait bound 在 [GATs](https://blog.rust-lang.org/2022/10/28/gats-stabilization.html#when-gats-go-wrong---a-few-current-bugs-and-limitations) 方面改進的阻塞。任何沿著這些方向的變更都保持為實作細節，除非我們另外決定穩定化 `AsyncFn*` trait 更多面向使用者的部分，而這不太可能很快發生。
