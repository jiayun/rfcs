> 本文為 [RFC 3654](https://rust-lang.github.io/rfcs/3654-return-type-notation.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## 邊界與 where 子句中的回傳型別標記法（RTN）

- Feature Name: `return_type_notation`
- Start Date: 2024-06-04
- RFC PR: [rust-lang/rfcs#3654](https://github.com/rust-lang/rfcs/pull/3654)
- Tracking Issue: [rust-lang/rust#109417](https://github.com/rust-lang/rust/issues/109417)

## 摘要
[summary]: #summary

回傳型別標記法（Return type notation，RTN）提供了一種方式來參照或限制特徵方法所回傳的型別。新的邊界看起來像 `T: Trait<method(..): Send>` 或 `T::method(..): Send`。主要的使用場景是為特徵中 `async fn` 和 `-> impl Future` 函式所回傳的 future 加上如 `Send` 之類的邊界，但它們也適用於任何以回傳位置 impl trait 定義的特徵函式（例如 `where T: Factory<widgets(..): DoubleEndedIterator>` 也是合法的）。

本 RFC 提出一種新的型別寫法 `<T as Trait>::method(..)`（或簡寫為 `T::method(..)`）。RTN 指的是「在 `T` 上呼叫 `method` 時所回傳的型別」。

為了讓本 RFC 保持聚焦，它僅涵蓋 RTN 作為邊界或 where 子句中 `Self` 型別的用法。預期在接受本 RFC 之後，我們將逐步擴展 RTN 的用法到其他位置，如[未來可能性](#future-possibilities)中所述。作為一個值得注意的例子，在結構體欄位型別中支援 RTN 將允許建構儲存特徵 `-> impl Trait` 方法呼叫結果的型別，使它們[更適合在公開 API 中使用](https://rust-lang.github.io/api-guidelines/future-proofing.html)。

本 RFC 允許的 RTN 用法範例包括：

* `where <T as Trait>::method(..): Send`
    * （基本語法）
* `where T: Trait<method(..): Send>`
    * （使用（最近穩定化的）[關聯型別邊界](https://github.com/rust-lang/rust/issues/52662)的基本語法糖衣）
* `where T::method(..): Send`
    * （由編譯器推斷 `Trait` 的語法糖衣）
* `dyn Trait<method(..): Send>`
    * （`dyn` 型別接受邊界列表）
* `impl Trait<method(..): Send>`
    * （`impl` 型別也是如此）

## 動機
[motivation]: #motivation

Rust 現在支援特徵中的 async fn 和 `-> impl Trait`（分別縮寫為 AFIT 和 RPITIT），但我們目前缺乏讓使用者對這些函式回傳的值宣告額外邊界的能力。這通常被稱為 [Send 邊界問題][sbp]，因為最突出的表現是無法要求 `async fn` 回傳 `Send` future，但它實際上比 async fn 和 `Send` 特徵更為廣泛（如下所述）。

[sbp]: https://smallcultfollowing.com/babysteps/blog/2023/02/01/async-trait-send-bounds-part-1-intro/

### [Send 邊界問題][sbp]阻礙了可互通的非同步生態系

要建立可互通的非同步生態系，我們需要能夠撰寫單一的特徵定義，可以跨所有風格的非同步執行器使用（工作竊取、每執行緒一核心、單執行緒、嵌入式等）。這類特徵的一個例子是 `tower` crate 中的 `Service` 特徵，它定義了一個可以處理 `Request` 並產生某個 `Response` 的泛型「服務」。[目前的 `Service` 特徵](https://docs.rs/tower/latest/tower/trait.Service.html)是用自訂的 `poll` 方法和明確使用 `Pin` 來定義的，但目標是能夠像這樣定義 `Service`：

```rust
trait Service<Request> {
    type Response;

    // Invoke the service.
    async fn call(&self, req: Request) -> Self::Response;
}
```

這個 `Service` 特徵可以用來定義對任何服務進行操作的泛型中介軟體。例如，我們可以撰寫一個 `LogService` 來包裝任何服務並將日誌輸出到 stderr：

```rust
pub struct LogService<S>(S);

impl<S, R> Service<R> for LogService<S>
where
    S: Service<R>,
    R: Debug,
{
    type Response = S::Response;

    async fn call(&self, request: R) -> S::Response {
        eprintln!("{request:?}");
        self.0.call(request).await
    }
}
```
#### 這個定義目前只在某些執行器中有效

如上所示定義 `Service` 在每執行緒一核心或單執行緒執行器中運作良好，這些執行器中被生成的任務不會在執行緒之間移動。但在工作竊取執行器（例如預設的 Tokio 執行器，所有被生成的 future 都必須是 `Send`）中可能會遇到編譯錯誤。考慮以下範例：

```rust
async fn spawn_call<S>(service: S) -> S::Response
where
    S: Service<(), Response: Send> + Send + 'static,
{
    tokio::spawn(async move {
        service.call(()).await // <--- Error
    }).await
}
```

這段程式碼[無法編譯][pgservice]，因為呼叫 `S::call(..)` 所回傳的 future 不確定是 `Send`：

[pgservice]: https://play.rust-lang.org/?version=nightly&mode=debug&edition=2021&gist=cc756422487005c51b65a9e53df2a7b9

```
error: future cannot be sent between threads safely
   --> src/lib.rs:6:5
    |
6   | /     tokio::spawn(async move {
7   | |         service.call(()).await // <--- Error
8   | |     }).await.unwrap()
    | |______^ future created by async block is not `Send`
    |
    = help: within `{async block@src/lib.rs:6:18: 8:6}`, the trait `Send` is not implemented for `impl Future<Output = <S as Service<()>>::Response>`, which is required by `{async block@src/lib.rs:6:18: 8:6}: Send`
note: future is not `Send` as it awaits another future which is not `Send`
   --> src/lib.rs:7:9
    |
7   |         service.call(()).await // <--- Error
    |         ^^^^^^^^^^^^^^^^ await occurs here on type `impl Future<Output = <S as Service<()>>::Response>`, which is not `Send`
```

目前唯一能讓這段程式碼編譯的方式是修改 `Service` 特徵定義，使其*總是*回傳 `Send` future，如下所示（事實上如果你[在 playground 上嘗試上面的範例][pgservice]，你會看到編譯器建議類似這樣的修改）：

```rust
trait SendService<Request>: Send {
    type Response;

    // Invoke the service.
    fn call(
        &self,
        req: Request,
    ) -> impl Future<Output = Self::Response> + Send;
}
```

但這個 `SendService` 特徵對於工作竊取設定之外的使用來說太嚴格了。這讓像我們之前看到的 `LogService` 結構體這樣的泛型中介軟體陷入困境：它們應該使用 `Service` 還是 `SendService`？實際上，我們想要一個單一的 `Service` 特徵，可以在兩種情境中使用。

### 與 `IntoIterator` 類似問題的比較

將這種情況與 Rust 中其他地方出現的類似場景進行比較是有用的，例如關聯型別。想像一個接受 `I: IntoIterator` 的函式，並希望在另一個執行緒中使用回傳的迭代器：

```rust
fn into_iter_example<I: IntoIterator>(i: I) {
    let iter = i.into_iter();
    std::thread::spawn(move || {
        iter.next(); // <-- Error!
    });
}
```

這段程式碼同樣[無法編譯][pgintoiter]：

[pgintoiter]: https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=ce95a4a98ce2dc3edd6ef6b1e49533c4


```
error[E0277]: `<I as IntoIterator>::IntoIter` cannot be sent between threads safely
   --> src/lib.rs:3:24
    |
3   |       std::thread::spawn(move || {
    |       ------------------ ^------
    |       |                  |
    |  _____|__________________within this `{closure@src/lib.rs:3:24: 3:31}`
    | |     |
    | |     required by a bound introduced by this call
4   | |         iter.next();
5   | |     });
    | |_____^ `<I as IntoIterator>::IntoIter` cannot be sent between threads safely
...
help: consider further restricting the associated type
    |
1   | fn into_iter_example<I: IntoIterator>(i: I)
    |   where <I as IntoIterator>::IntoIter: Send {
    |
```

有兩種方式可以讓函式 `into_iter_example` 編譯：

1. 修改 `IntoIterator` 特徵，要求目標迭代器型別*總是* `Send`
2. 修改函式，加入 where 子句 `I::IntoIter: Send`。

第一個選項較不靈活但更方便；對於像 `IntoIterator` 這樣在許多場景中使用的高度泛型特徵來說是不適當的。對於只在狹窄情境中使用的應用程式或函式庫特定的 crate 來說則是可以的。回顧編譯器的錯誤訊息，你可以看到額外的 where 子句正是它所建議的。

這就是挑戰所在：**Rust 目前沒有辦法為 `async fn` 回傳的 future（或特徵中 `-> impl Trait` 方法的結果）撰寫等同於 `where I::IntoIter: Send` 的東西。**這造成了第一個 `Service` 範例（只能透過修改特徵來解決）和 `IntoIterator`（可以透過修改特徵或在函式加入 where 子句來解決，取決於哪種更合適）之間的差距。

### 回傳型別標記法（RTN）允許對 AFIT 和 RPITIT 的回傳型別進行限制，彌補了這個差距

本 RFC 提出的核心功能是能夠撰寫一個邊界來限制 AFIT/RPITIT 特徵方法的回傳型別。這允許修改 `spawn_call` 定義，要求 `call()` 回傳 `Send` future：

```rust
async fn spawn_call<S>(service: S) -> S::Response
where
    S: Service<
        (),
        Response: Send,
        // "The method `call` returns a `Send` future."
        call(..): Send,
    > + Send + 'static,
{
    tokio::spawn(async move {
        service.call(()).await // <--- OK!
    }).await
}
```

本 RFC 中提案的一個變體已經實作完成，所以你可以[在 playground 上嘗試這個範例並看到它能運作](https://play.rust-lang.org/?version=nightly&mode=debug&edition=2021&gist=46ba0640607762280ae2380ff0167edf)。

### RTN 的用途不僅限於 `Send` 邊界

RTN 的用途不僅限於 `Send` 邊界。例如，考慮 `Factory` 特徵，它包含一個回傳 `impl Iterator` 的方法：

```rust
trait Factory {
    fn widgets(&self) -> impl Iterator<Item = Widget>;
}
```

現在想像有許多 `Factory` 實作，但只有部分回傳支援 `DoubleEndedIterator` 的迭代器。利用 RTN，我們可以撰寫一個「反向工廠」，它恰好可以用於那些實例（[playground](https://play.rust-lang.org/?version=nightly&mode=debug&edition=2021&gist=6d45f55355188001ea6499314ce30b4b)）：

```rust
struct ReverseWidgets<F: Factory<widgets(..): DoubleEndedIterator>> {
    factory: F,
}

impl<F> Factory for ReverseWidgets<F>
where
    F: Factory<widgets(..): DoubleEndedIterator>,
{
    fn widgets(&self) -> impl Iterator<Item = Widget> {
        self.factory.widgets().rev()
        //                     ^^^ requires that the iterator be double-ended
    }
}
```

### RTN 支援方便的特徵別名

非同步工作小組進行了數個[案例研究][case studies]來測試 RTN 的實用性。我們發現 RTN 對於實際使用 async fn 非常重要，但我們也發現單獨使用 RTN 在具有許多方法的特徵中可能很冗長。

我們預期大多數野外使用者會定義「特徵別名」來表示特徵中所有方法都是 `Send` 的情況（可能還有其他特徵）。（rust-lang 支援的）[trait-variant][] crate 可以自動化這個過程。例如，以下程式碼建立了一個 `SendService` 別名，它會自動被任何 `T: Service` 且 `T: Send` 且 `T::call(..): Send` 的型別實作：

[case studies]: https://rust-lang.github.io/async-fundamentals-initiative/evaluation/case-studies.html
[trait-variant]: https://github.com/rust-lang/impl-trait-utils

```rust
#[trait_variant::make(SendService: Send)]
//                    -----------  ----
//                    |            |
//        name of the trait alias  |
//                                 |
//                    additional bound that must be met
//                    by async or `-> impl Trait` methods
trait Service<Request> {
    type Response;

    // Invoke the service.
    async fn call(&self, req: Request) -> Self::Response;
}
```

此巨集的展開使用 RTN 來建立一個特徵，它同時（1）隱含一個方法回傳 `Send` future 的 `Service` 以及（2）自動為所有方法是 `Send` 的 `Service` 型別實作（一旦[真正的特徵別名](https://github.com/rust-lang/rust/issues/41517)穩定化後，這個展開可以修改以使用它們）：

```rust
trait SendService<R>:   // a `SendService` is...
    Service<            // ...a `Service`...
        R,
        call(..): Send, // ...where `call` returns
                        // a `Send` future...
    > +
    Send                // ...and which is itself `Send`.
{}

impl<S, R> SendService<R> for S
where
    S: Send + Service<R, call(..): Send>,
{}
```

函式 `spawn_call` 接著可以如下撰寫：

```rust
async fn spawn_call<S>(service: S) -> S::Response
where
    S: SendService<(), Response: Send> + 'static,
    // ^^^^^^^^^^^ use the alias
{
    tokio::spawn(async move {
        service.call(()).await // <--- OK!
    }).await
}
```

這個特徵別名設定意味著使用者（和像 `LogService` 這樣的中介軟體）**總是**為 `Service` 撰寫實作。消費服務的函式可以選擇使用 `SendService`，如果它們需要 `Send` 邊界。沒有 RTN 的話，最好的做法是有兩個不同的特徵，這迫使像 `LogService` 這樣的中介軟體選擇實作哪一個（如前所述）。

（本 RFC 不是在提倡特定的命名慣例。我們使用 `Service` 和 `SendService` 來清楚表明有一個基礎特徵，在其上加入額外的邊界。對於 Tower 特別來說，根據與 Tokio 團隊的討論，最可能的最終設定是將基礎特徵命名為 `LocalService`，而 `Send` 變體簡稱為 `Service`；這意味著使用者會總是實作 `LocalService`。[未來方向](#future-directions)包含一些使 `LocalService`/`Service` 慣例對使用者更透明的方式。）

### 預期使用模式：常見情況用「特徵別名」，例外用明確的 RTN

我們的預期是大多數特徵會使用 `trait_variant` 來定義像 `SendService` 這樣的特徵別名。這為特徵消費者提供了最佳體驗，因為他們可以方便地一次限制特徵中的所有方法。

然而，即使這樣的別名存在，有時候特徵消費者可能不想使用它們。考慮像 `Backend` 這樣的特徵：

```rust
#[trait_variant::make(SendBackend: Send)]
trait Backend {
    async fn get(&self, key: Key) -> Value;
    async fn put(&self, key: Key, value: Value);
}
```

雖然 `SendBackend` 在大多數時候可能很方便，但對於只呼叫 `get` 或 `put` 其中之一的函式來說，它也比必要的更嚴格。現在考慮兩個後端型別 `B1` 和 `B2`，其中 `B1` 總是回傳 `Send` future，但 `B2` 只有 `B2::put(..)` 操作是 `Send`，因為 `B2::get(..)` 使用 `Rc` 進行快取。在這種情況下，帶有 `Backend<put(..): Send>` 這樣邊界的泛型函式可以同時用於 `B1` 和 `B2`。

### 設計公理

* **特徵定義中使用最少的邊界，消費者套用他們需要的邊界。** Rust 的典型模式是特徵具有最少的邊界（例如 `IntoIterator` 只宣告其 `IntoIter` 型別是一個 `Iterator`），然後由消費者在需要時套用額外的邊界（例如 `IntoIter: DoubleEndedIterator`）。這產生了廣泛可重用的特徵。
* **就寫 "async fn"。** 我們希望只需撰寫 `async fn foo(&self)` 就能產生最大程度可重用的特徵（就像今天它產生最大程度可重用的自由函式一樣）；「最佳實踐」的特徵定義應該仍然容易閱讀，且不應限制特徵的消費者或未來用途。
* **同時支援 async fn 和 `-> impl Trait`。** 最迫切的使用者需求是 async fn 的 send 邊界，但我們想加入一個基本元素，它也能解決 `-> impl Trait` 方法的限制（無論是在特徵中還是最終在特徵之外）。

## 導覽級說明
[guide-level explanation]: #guide-level-explanation

非同步函式可以有多種使用方式。最常見的配置是使用*工作竊取*設定，其中被生成的任務可能在執行緒之間遷移。在這種情況下，所有 future 都必須是 `Send` 以確保遷移是安全的。但許多應用程式偏好使用*每執行緒一核心*設定，其中任務一旦被生成就不會移動到另一個執行緒（一個重要的特例是整個應用程式在單一執行緒上執行，這在嵌入式環境中很常見，但也出現在例如 Google 的 Fuchsia 作業系統中）。

在大多數情況下，今天的非同步函式不會明確宣告它們是否是 `Send`。相反地，當一個 future `F` 被生成到多執行緒執行器上時，編譯器會判斷它是否實作了 `Send`。只要 `F` 來自一個只呼叫其他 `async fn` 的 `async fn`，編譯器就可以分析完整的可能執行範圍。但有一些限制，特別是圍繞對 async 特徵方法的呼叫，例如 `f.method()`。如果 `f` 的型別是泛型型別或 `dyn` 特徵，編譯器無法判斷會使用哪個實作，因此無法分析函式本體來確認它是否是 `Send`。這可能導致編譯錯誤。

### 範例：`HealthCheck` 和 `SendHealthCheck`

對於 future 可能是也可能不是 `Send` 的特徵，建議的模式是利用（rust-lang 提供的）`trait_variant` crate，它可以自動宣告特徵的兩個版本。預設特徵 `HealthCheck` 從每個方法回傳一個 future；別名 `SendHealthCheck` 用於表示所有 future 都已知是 `Send` 的情況：

```rust
#[trait_variant::make(SendHealthCheck: Send)]
trait HealthCheck {
    async fn check(&mut self, server: &Server) -> bool;

    async fn shutdown(&mut self, server: &Server);
}
```

### 大多數程式碼可以直接參照 `HealthCheck`

`HealthCheck` 特徵現在可以正常實作。這包括像 `DummyCheck` 這樣的情況，其中回傳的 future 總是 `Send`：

```rust
struct DummyCheck;

impl HealthCheck for DummyCheck {
    async fn check(&mut self, server: &Server) -> bool {
        true
    }

    async fn shutdown(&mut self, server: &Server) {}
}
```

但也包括像 `LogCheck` 這樣的情況，它在且僅在其泛型型別參數回傳 `Send` future 時才回傳 `Send` future：

```rust
struct LogCheck<HC: HealthCheck> {
    hc: HC,
}

impl<HC: HealthCheck> HealthCheck for LogCheck<HC> {
    async fn check(&mut self, server: &Server) -> bool {
        self.hc.check(server).await
    }

    async fn shutdown(&mut self, server: &Server) {
        self.hc.shutdown(server).await
    }
}
```

### 需要 `Send` 的泛型程式碼可以使用 `SendHealthCheck`

在撰寫生成任務的泛型函式時，呼叫非同步函式可能導致編譯失敗：

```rust
fn start_health_check<HC>(health_check: H, server: Server)
where
    HC: HealthCheck + Send + 'static,
{
    tokio::spawn(async move {
        while health_check.check(&server).await {
            //             ----- Error: Returned future must
            //             be Send because this code runs.
            tokio::time::sleep(Duration::from_secs(1)).await;
        }

        emit_failure_log(&server).await;

        server.shutdown().await;
        //     ----- Error: Returned future must be Send
        //           because this code runs.
    });
}
```

問題是 `tokio::spawn` 需要一個 `Send` future，但 `health_check.check` 回傳的 future 不保證是 `Send`。為了解決這個問題，回想 `HealthCheck` 特徵也使用了 `trait_variant::make` 巨集來建立一個別名 `SendHealthCheck`，要求所有 future 都是 `Send`：

```rust
#[trait_variant::make(SendHealthCheck: Send)]
trait HealthCheck {...}
```

因此你可以將 `HC: HealthCheck` 邊界改為 `HC: SendHealthCheck`，這個別名要求其所有 future 都是 `Send`：

```rust
fn start_health_check<HC>(health_check: H, server: Server)
where
    HC: SendHealthCheck + 'static,
{
    ...
}
```

### 限制特定方法

像 `SendHealthCheck` 這樣的特徵別名要求特徵中所有 async 方法都回傳 `Send` future。有時候這太嚴格了。例如，以下函式生成一個任務來關閉伺服器：

```rust
fn spawn_shutdown<HC>(health_check: H, server: Server)
where
    HC: SendHealthCheck + 'static,
    //  --------------- stricter than necessary
{
    tokio::spawn(async move {
        server.shutdown().await;
    });
}
```

因為 `spawn_shutdown` 只呼叫 `shutdown`，使用 `SendHealthCheck` 比必要的更嚴格。可能有一些型別的 `check` 方法不回傳 `Send` future 但 `shutdown` 回傳。在這種情況下，你可以撰寫一個專門適用於 `shutdown()` 方法回傳的 future 的邊界，如下所示：

```rust
fn spawn_shutdown<HC>(health_check: H, server: Server)
where
    HC: HealthCheck<shutdown(..): Send> + Send + 'static,
    //              ------------------ "just right"
{
    tokio::spawn(async move {
        server.shutdown().await;
    });
}
```

`shutdown(..)` 標記法的作用就像一個關聯型別，參照方法的回傳型別。邊界 `HC: HealthCheck<shutdown(..): Send>` 表示 `shutdown` 方法，無論給予什麼引數，都會回傳一個 `Send` future。這些邊界不一定要寫在 `HealthCheck` 特徵中，也可以如下撰寫：

```rust
fn spawn_shutdown<HC>(health_check: H, server: Server)
where
    HC: HealthCheck + Send + 'static,
    HC::shutdown(..): Send,
```

### 指南與最佳實踐

#### 撰寫非同步特徵

定義非同步特徵（具有 async 函式的特徵）時，最佳實踐是使用 `trait_variant` crate 定義一個「send 變體」：

```rust
#[trait_variant::make(SendMyTrait: Send)]
trait MyTrait {
    async fn method1(&self);
    async fn method2(&self);
}
```

以這種方式定義「send 別名」對你的特徵使用者有以下優點：

* 參照 `T: SendMyTrait` 比使用 RTN 更短（如果有多個函式的話）
    * （相比於 `T: Send + Mytrait<method1(..): Send, method2(..): Send>`）
* 參照 `T: SendMyTrait` 更具前向相容性：
    * 如果你為特徵新增一個新方法（帶有預設實作），所有 send 別名的使用者都能呼叫這個新方法。而指名個別方法的使用者則不行（反過來說）

但以這種方式定義「send 別名」也帶來了義務：

* 如果你為特徵新增一個新的預設方法，它必須是「Send 保持的」（意味著如果其他函式回傳 `Send` future，它也會是 `Send`）。
    * *為什麼？*如果有一個現存函式對某些型別 `T` 要求 `T: SendMyTrait`，那麼即使 `MyTrait` 增加了新的（有預設值的）方法，這個條件也必須繼續成立，否則你就會破壞下游客戶端。
    * 反過來說，如果你不定義別名，你可以新增不是 Send 的預設方法。這不會破壞下游 crate，但它們也無法使用這些方法。

#### 使用非同步特徵

當使用定義了可傳送別名 `SendMyTrait` 的特徵 `MyTrait` 時……

* 直接實作 `MyTrait`。如果適當的話，你的型別會自動實作 `SendMyTrait`。
* 優先使用 `T: SendMyTrait` 而非更明確的、逐方法的邊界如 `T: MyTrait<method1(..): Send, method2(..): Send>`，*除非你特別想「退出」要求某個特定方法是 `Send`。*
    * 使用別名更短，但它也意味著如果特徵增加了新的預設方法，它們會預設包含在別名中，允許你呼叫它們。

## 參考級說明
[reference-level explanation]: #reference-level-explanation

### 背景與執行範例

#### `Widgets` 特徵

在本節中，我們將使用 `Widgets` 特徵作為簡單的執行範例。

```rust
trait Widgets {
    fn widgets(&self) -> impl Iterator<Item = Widget>;
}
```

#### 背景：脫糖為關聯型別

依據 [RFC 3425][]，出現在 `Widgets` 和 `Log` 中的回傳位置 `impl Trait` 型別由編譯器脫糖為泛型關聯型別，大致如下：

[RFC 3425]: https://github.com/rust-lang/rfcs/pull/3425

```rust
trait Widgets { // desugared
    type $Widgets<'a>: Iterator<Item = u32>;
    fn widgets(&self) -> Self::$Widgets<'_>;
}
```

這些脫糖不會暴露給使用者，因此關聯型別 `$Widgets` 和 `$Log` 不能直接命名，但我們會用它來定義回傳型別標記法的語意。

### 文法

#### 回傳型別標記法

回傳型別標記法大致如下擴展型別文法，其中 `?` 表示可選的非終端符號，`,*` 表示逗號分隔的列表。這些變更允許 `where T::method(..): Send`。

```ebnf
Type = i32
     | u32
     | ...
     | Type "::" AssociatedTypeName
     | "<" Type as TraitName Generics? ">" "::" AssociatedTypeName
     | ...
     | Type "::" MethodName "(" ".." ")" // <--- new
     | "<" Type as TraitName Generics? ">" "::" MethodName "(" ".." ")" // <--- new

Generics = "<" Generic,* ">"
Generic = Type | Lifetime | ...
```

範例：給定本節前面定義的 `Widgets` 特徵……

* `T::widgets(..)` 是一個合法的 RTN，參照「以任何引數呼叫 `widgets`」
* `<T as Widgets>::widgets(..)` 是一個合法的 RTN，參照「以任何引數呼叫 `widgets`」

為了支援 `Fn` 特徵邊界的 `()` 標記法（例如 `T: Fn(u8)`），Rust 文法已經允許 `T::method_name(T0, T1)` 被解析為型別（[範例](https://play.rust-lang.org/?version=nightly&mode=debug&edition=2021&gist=354ec7908a44619145d2ce8d5296a4a2)），但這些範例會在後續階段產生編譯器錯誤。本 RFC 要求它們被解讀為 RTN 型別。

#### 關聯型別邊界

[關聯型別邊界](https://github.com/rust-lang/rust/issues/52662)是一個最近穩定化的功能，允許使用 `T: Trait<Type: Foo>` 來限制關聯型別 `T::Type`。這些特徵參照的文法被擴展以支援此位置的 RTN 標記法：

```ebnf
TraitRef = TraitName "<" Generic,* AssociatedBound ">"

AssociatedBound = Identifier "=" Generic
                | Identifier ":" TraitRef // (from RFC #2289)
                | Identifier "(" ".." ")" ":" TraitRef // <--- new
```

範例：給定本節前面定義的 `Widgets` 特徵……

* `T: Widgets<widgets(..): Send>` 是一個合法的關聯型別邊界

RTN 邊界在內部被脫糖為獨立 where 子句中的 RTN，例如 `where T: Widgets<widgets(..): Send>` 變為 `where <T as Widgets>::widgets(..): Send`。在本節中我們不再進一步討論它們。

### RTN 可以使用的位置（目前）

雖然 RTN 型別擴展了型別文法，編譯器不會允許它們出現在所有位置。目前支援 RTN 的位置包括：

* 作為獨立型別，RTN 只能作為 where 子句的 `Self` 型別使用，例如 `where W::widgets(..): Send`。
* 作為關聯型別邊界，RTN 可以在關聯型別邊界出現的地方使用，例如：
    * `trait SendWidgets: Widgets<widgets(..): Send>`
    * `fn foo<W: Widgets<widgets(..): Send>>()`
    * `dyn Widgets<widgets(..): Send>`
    * `impl Widgets<widgets(..): Send>`

> *非規範性說明：*目前允許的位置集合對應於方法上的泛型（例如 `widgets(..)`）可以轉換為高階特徵邊界的位置，如下一節所述。我們預期[未來的 RFC](#future-possibilities) 會擴展 RTN 可以出現的位置。這些 RFC 將詳細說明如何管理這些函式中的泛型參數。預期行為通常會與「`'_` 會做什麼」一致。例如，`let w: W::widgets(..) = ...` 將等同於 `let w: W::$Widgets<'_> = ...`。

### 轉換為高階特徵邊界

RTN 型別中指名的方法可能具有泛型參數（例如 `fn widgets<'a>(&'a self)` 有一個生命週期參數 `'a`）。因為本 RFC 中 RTN 的位置限於 where 子句和特徵邊界，這些參數總是可以被捕獲在 `for` 中以形成[高階特徵邊界](https://rust-lang.github.io/rfcs/0387-higher-ranked-trait-bounds.html)。

語意由以下範例說明，這些範例將對 `widgets(..)` 的參照脫糖為前面描述的（泛型）關聯型別 `$Widgets<'_>`：

* `<T as Widgets>::widgets(..): Send`
    * `where for<'a> <T as Widgets>::$Widgets<'a>: Send`
* `T: Widgets<widgets(..): Send`
    * 等同於 `where T: Widgets<for<'a> $Widgets<'a>: Send>`
* `impl Widgets<widgets(..): Send>`
    * `impl for<'a> Widgets<$Widgets<'a>: Send>`
* `dyn Widgets<widgets(..): Send`
    * `dyn for<'a> Widgets<$Widgets<'a>: Send>`
    * 但請注意 async fn 和 RPITIT 尚未支援 dyn 安全；這是前瞻性的。

雖然以上所有範例都使用生命週期，但有正在進行的工作來支援對型別泛型的高階特徵邊界，預期 RTN 將在可能的情況下擴展以支援泛型型別和常數。

#### 實作方式

以上範例說明了語意，但沒有清楚說明 RTN 如何在編譯器中實作。像 `widgets(..)` 這樣的 RTN 邊界在內部透過統一（unification）來實作。為了讓本 RFC 聚焦於 RTN 對使用者的感受，我們將詳細描述推遲到參考資料和未來的穩定化報告。

### RTN 僅適用於 AFIT 和 RPITIT 方法

雖然概念上 RTN 可以用於任何特徵方法，我們選擇將其使用限制在 `async fn` 和其他直接回傳 `-> impl Trait` 的方法。這個限制可以在我們獲得更多經驗後解除。

* RTN 可以參照以下範例：
    * `async fn method(&self)`
    * `fn method(&self) -> impl Iterator<Item = u32>`
* RTN 目前不可參照以下範例：
    * `fn method(&self) -> u32`
    * `fn method(&self) -> Option<impl Iterator<Item = u32>>`

## 缺點
[drawbacks]: #drawbacks

### 關於 future 型別與 await 後型別的混淆

撰寫非同步函式時，future 是隱含的：

```rust
trait HealthCheck {
    async fn check(&mut self, server: Server);
}
```

`HC::check(..)` 參照的是一個 future 而非 await 後產生的 `()` 型別，這可能令人困惑。然而這與運算式是一致的（即 `let c = hc.check(..)` 會產生一個 future，而非結果）。

### 基於當前方法定義自動實作 `Send`

非同步函式的實作會自動暴露它們是否是 `Send`，限制了它們未來的（語意版本相容的）演進。例如，以下實作……

```rust
impl HealthCheck for MyType {
    async fn check(&mut self, server: Server) {
        return;
    }
}
```

……未來無法修改為在內部參照 `Rc`。這與普通函式不同，普通函式可以暫時性地新增對 `Rc` 的參照而不會有問題。

然而，`Send` 要求限制了非同步函式內部可以參照的值這件事並不新鮮，也不特定於特徵函式。它是現有先例的結果：

* 非同步函式脫糖為回傳 `impl Future` 值。
* 值根據其內容自動成為 `Send`。

## 理由與替代方案
[rationale and alternatives]: #rationale-and-alternatives

### 不這樣做的影響是什麼？

非同步工作小組進行了[五個案例研究][cs]，圍繞特徵中非同步函式的使用，涵蓋以下場景的用法：

[cs]: https://rust-lang.github.io/async-fundamentals-initiative/evaluation/case-studies.html

* AWS SDK 中的配置和參數化，例如提供泛型憑證提供者（[連結][awssdkcs]）；
* 重新定義 `tower` 中的 `Service` 特徵（[連結][towercs]）；
* Google 開發的 Fuchsia Netstack3 socket 處理器中的用法（[連結][fuchsiacs]）；
* 微軟內部應用程式中的用法（[連結][msftcs]）；
* 嵌入式執行時 [`embassy`] 中的用法，它針對沒有作業系統的簡單處理器（[連結][embassycs]）。

[`embassy`]: https://github.com/embassy-rs/embassy
[awssdkcs]: https://rust-lang.github.io/async-fundamentals-initiative/evaluation/case-studies/builder-provider-api.html
[fuchsiacs]: https://rust-lang.github.io/async-fundamentals-initiative/evaluation/case-studies/socket-handler.html
[towercs]: https://rust-lang.github.io/async-fundamentals-initiative/evaluation/case-studies/tower.html
[msftcs]: https://rust-lang.github.io/async-fundamentals-initiative/evaluation/case-studies/microsoft.html
[embassycs]: https://rust-lang.github.io/async-fundamentals-initiative/evaluation/case-studies/embassy.html

我們發現所有這些關鍵使用案例都需要一種處理 send 邊界的方式，只有兩個例外：

* `embassy`，整個程序是單執行緒的（因此 `Send` 不重要），
* Fuchsia，開發者起初以為他們需要 `Send` 邊界，但最終發現他們能夠重構，使得 spawn 不會發生在泛型程式碼中（[相關章節的連結](https://rust-lang.github.io/async-fundamentals-initiative/evaluation/case-studies/socket-handler.html#send-bound-limitation)）。

由此我們得出結論：提供特徵中的非同步函式而沒有*某種*「send 邊界問題」的解決方案，意味著它對大多數 Rust 開發者來說是不可用的。Fuchsia 的案例也提供了證據，即使存在變通方法，它們對 Rust 開發者來說也不明顯。

對於上述大多數案例，本 RFC 中描述的回傳型別標記法運作良好。主要例外是微軟的應用程式，其中包含一個具有許多方法的特徵。自進行此研究以來，我們已開發了 [trait-variant][] crate，因此有了定義「send 別名」的能力，如本 RFC 中所述，這解決了此人體工學差距。

### 你如何確定這個特定設計的？

本 RFC 的目標是提供一個

* **靈活的基本元素**，可以支援許多使用案例（包括建構別名）
* 並且**足夠符合人體工學**，在需要時可直接使用。

單獨的基本元素並不能滿足所有需求，因為它不能解決建立別名的需求，但它提供了讓 `#[trait_variant::make]` 程序巨集作為穩定 crate 撰寫的手段；未來提供更符合人體工學的語法——例如[特徵轉換器](#why-not-send-trait-transformers)——用於「所有 async 函式回傳 send future」可能是值得的。

### 靈活性有用的案例是什麼？

相比於總是限制每個方法的別名，RTN 可以用來

* 限制個別方法
* 為 `Send` 以外的特徵引入邊界。

如[動機中所述](#bounding-specific-methods)，限制個別方法允許更大的重用。對於只使用特徵中部分方法的函式，RTN 可以用來建立「最大可重用」的簽名。

### 考慮過哪些其他語法選項？

語言團隊舉行了一次設計會議[審查 RTN 語法選項](https://hackmd.io/@rust-lang-team/ByUojGAn6)，並詳細涵蓋了每個選項的優缺點。該文件還包含詳細的[評估和建議](https://hackmd.io/KPRLXXmISoWgX38alWUEnA?view#Evaluation-and-recommendation)。

該文件審查了以下整體設計：

| 選項 | 邊界 |
| --- | --- |
| StatusQuo | `D: Database<items(): DoubleEndedIterator>` |
| DotDot | `D: Database<items(..): DoubleEndedIterator>` |
| Return | `D: Database<items::return: DoubleEndedIterator>` |
| Output | `D: Database<items::Output: DoubleEndedIterator>` |
| Fn | `D: Database<fn items(): DoubleEndedIterator>` |
| FnDotDot | `D: Database<fn items(..): DoubleEndedIterator>` |
| FnReturn | `D: Database<fn items::return: DoubleEndedIterator>` |
| FnOutput | `D: Database<fn items::Output: DoubleEndedIterator>` |

我們在此簡要回顧主要論點：

* "StatusQuo"：`D: Database<items(): DoubleEndedIterator>`
    * 這個標記法更簡潔，感覺不那麼沈重。然而，我們預期使用者主要會使用別名；而且，這個語法對許多使用者來說「感覺」令人驚訝，因為 Rust 傾向使用 `..` 來表示省略的項目。這裡最大的顧慮是潛在的未來衝突。如果我們（a）擴展標記法允許指定引數型別（[如未來可能性一節中所述](#future-possibilities)）並且（b）支援某種可變參數引數，那麼 `D::items()` 最自然地表示「沒有引數」。
* "Return"：`D: Database<items::return: DoubleEndedIterator>`
    * 這個標記法避免了看起來像函式呼叫。許多團隊成員認為它過於密集且難以閱讀。雖然意圖看起來更像關聯型別，但使用小寫關鍵字仍然使它感覺像是新東西。該語法不支援未來擴展（例如指定引數型別的值）。
* "Output"：`D: Database<items::Output: DoubleEndedIterator>`（詳見[此部落格文章](https://smallcultfollowing.com/babysteps/blog/2023/06/12/higher-ranked-projections-send-bound-problem-part-4/)）
    * 這個方案重用了關聯型別，但由於函式和 future 特徵都定義了 `Output` 關聯型別，因此有可能混淆此標記法是指「被回傳的 future」還是「future 的結果」。
* "FnDotDot" 及其朋友們：`D: Database<fn items(..): DoubleEndedIterator>`
    * 這個標記法被認為太接近 `fn` 指標型別，特別是在獨立的 where 子句中。

### 為什麼不使用 `typeof`，那不是更通用嗎？

編譯器目前支援 `typeof` 操作作為實驗性功能（從未通過 RFC）。其概念是 `typeof <expr>` 會型別檢查 `expr` 並求值為該運算式的結果型別。因此 `typeof 22_i32` 等同於 `i32`，而 `typeof x` 等同於該上下文中 `x` 的型別（或如果作用域中沒有識別符 `x` 則為錯誤）。

看起來 `typeof` 可以以類似 RTN 的方式使用，但實際上它明顯更複雜。考慮我們的第一個範例 `HealthCheck` 特徵：

```rust
trait HealthCheck {
    async fn check(&mut self, server: Server);
}
```

以及一個限制它的函式

```rust
fn start_health_check<H>(health_check: H, server: Server)
where
    H: HealthCheck + Send + 'static,
    H::check(..): Send, // <--- How would we write this with `typeof`?
```

要用 `typeof` 撰寫上述內容，你會做類似這樣的事

```rust
fn dummy<T>() -> T { panic!() }

fn start_health_check<H>(health_check: H, server: Server)
where
    H: HealthCheck + Send + 'static,
    for<'a> typeof H::check(
        dummy::<&'a mut H>(),
        dummy::<Server>(),
    ): Send,
```

或者，可以撰寫類似這樣的東西

```rust
fn start_health_check<H>(health_check: H, server: Server)
where
    H: HealthCheck + Send + 'static,
    typeof {
        let hc: &'a mut H;
        let s: Server;
        H::check(hc, s)
    }: Send,
```

注意我們必須提供一個可呼叫的運算式（即使它永遠不會執行），所以我們不能直接談論提供給 `H::check` 的引數型別，而是必須使用 `dummy` 函式來產生我們想要的型別的假值，或引入虛擬的 let 綁定變數。

顯然，`typeof` 本身不符合我們追求的「對簡單案例足夠符合人體工學以供使用」門檻。但它也是一個強大得多的功能，引入了*大量*的複雜性。我們能夠在幾天內實作 RTN 的最小版本，證明它相對自然地融入了編譯器架構和現有的特徵系統。相比之下，整合 `typeof` 會更加複雜。首先，我們需要在新的上下文中（例如在 where 子句中）大規模執行型別檢查器，以便將 `typeof H::check(x, y)` 這樣的型別正規化為它代表的最終型別。

使用 `typeof`，人們也會期望能夠自由參照區域變數和參數。這會將 Rust 完全帶入依賴型別，因為可以有一個變數其型別是 `typeof x.method_call()` 這樣的東西，這顯然依賴於 `x` 的型別。這不是不可能考慮的事情——事實上如果我們選擇允許命名閉包或其他區域變數，RTN 的某些擴展也會如此——但要釐清這些是一大堆工作。

最後，雖然 `typeof` 顯然是一個更通用的功能，但那種通用性的動機並不清楚。我們心中的主要使用案例由 RTN 更自然且直接地處理。要證明 `typeof` 的合理性，我們需要有堅實的使用案例理由。

### 為什麼不讓*所有* future 都是 `Send`？

`#[async_trait]` 巨集透過強制特徵預先宣告它是否需要 send 來解決 send 邊界問題。這是 async-trait 使用的脫糖所要求的。對許多使用者來說，這是一個不錯的解決方案，因為他們總是使用可傳送的 future。但有一群重要的使用者不想要 send 邊界，要麼因為他們在嵌入式環境中，要麼因為他們使用每執行緒一核心架構。廣泛使用的 tokio 執行時，例如，可以配置為使用工作竊取（需要 `Send` future）或作為單執行緒執行器（不需要）。`glommio` 執行器不需要 future 的 `Send` 邊界，因為它從不在執行緒之間移動任務。Fuchsia 專案在其執行時中廣泛使用單執行緒執行器，因此它們不需要 `Send` 邊界。`embassy` 執行時針對只有單處理器且不需要 `Send` 邊界的嵌入式環境。所有這些環境都會因要求 send 邊界的預設值而處於不利地位。

我們在 async-trait 方面的設計目標之一是支援核心互通特徵，用於讀取、寫入、HTTP 等。這些特徵的全部意義在於可跨多個執行時使用。如果這些特徵強制 `Send` 邊界，那將是不必要的限制，會導致不需要 Send 的執行時使用者避免使用它們。如果特徵不強制 `Send` 邊界，它們將不相容於工作竊取執行時（最流行的選擇），除非有某種額外功能來「選擇加入」需要 send 邊界——這正是 RTN 想要彌合的差距。

### 為什麼不建立一個代表回傳型別的關聯型別？

在我們的設計工作早期，我們預期簡單地在特徵內建立一個關聯型別來代表回傳型別。例如這個特徵：

```rust
trait Factory {
    fn widgets(&self) -> impl Iterator<Item = Widget>;
}
```

可能被脫糖如下：

```rust
trait Factory {
    type widgets<'a>: Iterator<Item = Widget>; // <--- implicitly introduced
    fn widgets(&self) -> Self::widgets<'_>;
}
```

這意味著使用者可以在 `F::widgets` 上撰寫邊界來限制 `widgets` 的回傳型別

```rust
fn use_factory<F>()
where
    F: Factory,
    for<'a> F::widgets<'a>: Send,
{}
```

我們在這個設計中遇到了一些問題。

#### 如果名稱是隱含的，應該使用什麼名稱？

這個提案最直接的問題是試圖決定使用什麼名稱。

使用 `Widgets`（大寫）感覺很任意，在 Rust 中沒有自動以不同大小寫慣例建立名稱的先例。

使用與方法相同的名稱（`widgets`）會產生一個不遵循 Rust 命名慣例的關聯型別。它還引入了潛在的遮蔽衝突，因為今天允許方法和關聯型別具有相同的名稱：

```rust
trait Example {
    type method;
    fn method();
}
```

#### 為什麼不使用明確的名稱？

為了解決隱含名稱的挑戰，我們可以允許人們明確標註名稱：

```rust
trait Factory {
    #[associated_return_type(Widgets)]
    fn widgets(&self) -> impl Iterator<Item = Widget>;
}
```

然而，這有一些缺點：

1. 它違反了我們的設計公理，即人們應該能夠「就寫 `async fn`」。
   現在為了最大化重用，特徵主體需要額外的標註。
2. 這意味著特徵作者必須記得加入這樣的標註，否則他們的消費者在使用特徵時會受到限制。
   特徵作者應該預期會收到一連串的 PR，為他們特徵中幾乎每個 `async fn` 加入此標註。

#### 這個關聯型別應該有什麼泛型參數？

無論如何命名，函式應該有什麼泛型型別參數集合並不明顯。在我們的範例中，只有一個單一的生命週期，但在其他情況下，函式可以有大量的隱含參數。這發生在匿名生命週期以及引數位置 impl Trait 中。到目前為止，我們避免承諾明確指定那些隱含參數的特定順序或方式，但脫糖為（使用者可見的）泛型關聯型別將迫使我們做出承諾。範例：

```rust
trait Consumer {
    fn consume_elements(&mut self, context: &Context, widgets: &mut impl Iterator<Item = Widget>);
}
```

`consume_elements` 應該有多少泛型型別參數，順序是什麼？至少有三個匿名生命週期被提及，和一個匿名型別參數（`impl Iterator`），但這不足以回答問題。首先，在沒有看到 `Context` 和 `Widget` 的定義之前，我們不知道它們是否有生命週期參數（雖然不鼓勵，但 Rust 允許你在函式宣告中省略結構體的生命週期參數）。其次，我們看到的所有生命週期參數都出現在「變異」位置，因此我們可以只用一個單一的 GAT 參數（更簡單）。但如果（例如）`Context` 被定義為如下：

```rust
struct Context<'a> {
    x: &'a mut Vec<&'a u32>
}
```

那麼函式會需要一個獨立的 `Context` 生命週期參數。在這裡承諾特定規則限制了我們作為語言設計者，但它也要求對編譯器及其脫糖有深入的理解才能成功使用和解釋。

### 為什麼不使用代表零大小方法型別的具名關聯型別？

在前一個問題中，我們提到 Rust 中的每個函式都有一個與之關聯的唯一零大小型別，包括方法。一個自然的脫糖可能是引入一個代表方法型別本身的關聯型別。然後可以使用 `Output` 關聯型別來談論回傳型別。給定我們之前看到的 `Factory` 特徵：

```rust
trait Factory {
    fn widgets(&self) -> impl Iterator<Item = Widget>;
}
```

可以像這樣接受「任何 widgets 迭代器可傳送的工廠」：

```rust
fn use_factory<F>()
where
    F: Factory,
    for<'a> F::widgets<'a>::Output: Send,
    //      --------------  ------
    //      type of the     return type
    //      method
{}
```

這個方法有一種吸引人的通用性，它開啟了一些有趣的可能性。例如，可以考慮一個 `Const` 特徵，由所有 `const fn` 的函式型別實作（在 withoutboats 的 [const as an auto trait][caa] 部落格文章中討論）。使用者可以撰寫 `for<'a> F::widgets<'a>: Const` 來宣告該方法是 const 方法。然而，對於常見情況來說相當不符合人體工學。它也不能與關聯型別邊界標記法良好組合——即，我們是否會寫類似 `F: Factory<widgets::Output: Send>` 的東西？

為了解決人體工學問題，我們對這個未來方向的探索最終提出了某種參照 `Output` 型別的語法糖衣——例如，能夠撰寫 `F::widgets(..): Send`。但那正是本 RFC 提出的！事實上，在 RFC 的[未來可能性][future possibilities]一節中，我們討論了給予使用者某種方式來命名 `widgets` 方法本身的型別，而不僅僅是其回傳型別的可能性。

那為什麼不從這個更通用的方法開始，如果我們認為它可能是有用的擴展？首先，它是否有用並不確定。我們不需要解決「const as an auto trait」的問題就能解決 send 邊界問題。其次，這個方法遭受了前一個問題中提到的一些複雜性，例如需要為匿名生命週期或 impl trait 參數指定引數順序，以及必須處理可能遮蔽所需名稱的現有特徵。由於缺乏強烈動機來擁有這種通用性，很難決定如何解決這些問題，因為我們確實不知道這種更通用的形式會在何處/何時使用。

[caa]: https://without.boats/blog/const-as-an-auto-trait/

### 為什麼不讓 `trait_variant` crate 變成魔法？

有了 RTN，`#[trait_variant::make]` 巨集可以在「使用者空間」中定義。也可以將它建構到標準函式庫中，透過編譯器內建函式「魔法般地」定義。這仍然允許定義可跨所有執行器使用的非同步特徵（大致以我們建議的方式），但它有幾個缺點。首先，它讓標準函式庫更特殊，這違背了 Rust 的目標。其次，它涵蓋的使用案例遠少於 RTN：它不能用來表達特定哪些方法必須是 `Send`，也不能用於特徵作者沒有「預先設想」的特徵。

### 為什麼不用 Send 特徵轉換器？

[特徵轉換器][Trait transformers]是一個關於在特徵邊界上使用「修飾符」來產生特徵衍生版本的提案。例如，`T: async Iterator` 可能意味著「T 實作了 `Iterator` 的一個版本，其中 `next` 函式是 `async` 的」。按照這個想法，可以想像 `T: Send HealthCheck` 意味著「實作 `HealthCheck` 的一個版本，其中每個 async fn 都回傳 `Send` future」。這個想法是管理具有許多 async 函式的特徵的符合人體工學方式，如[微軟案例研究中出現的](https://rust-lang.github.io/async-fundamentals-initiative/evaluation/case-studies/microsoft.html#send-bounds)。

[Trait transformers]: https://smallcultfollowing.com/babysteps/blog/2023/03/03/trait-transformers-send-bounds-part-3/

特徵轉換器在實踐中可能比 RTN 更符合人體工學，因為它們可以輕鬆容納具有許多 async 函式的特徵。然而，它們較不靈活，因為目前的想法只能編碼你想要為所有 async 函式的回傳型別加入相同 auto trait 的情況，而 RTN 可以用來編碼各種模式，如[導覽級說明][guide-level explanation]中所述。此外，特徵轉換器是比 RTN 更根本的 Rust 擴展，它們的設計與我們是否應該有其他種類的轉換器（如 `async` 或 `const`）的問題糾纏在一起。最好給予探索時間，直到我們對動機和使用案例有更好的把握，以便避免今天以未來可能不想要的方式約束自己。相比之下，很難想像一個我們不想要*某種*方式來約束或參照特徵中個別方法回傳型別的未來。

## 先前技術
[prior-art]: #prior-art

### C++

C++ 有 [`decltype`](https://en.cppreference.com/w/cpp/language/decltype) 運算式，分別給出運算式的型別和宣告的型別。一些編譯器（例如 GCC）也支援 [`typeof`](https://gcc.gnu.org/onlinedocs/gcc/Typeof.html)。[缺點][drawbacks]一節列出了我們認為 `typeof` 不適合作為我們建構基礎的原因。

## 未解決的問題
[unresolved questions]: #unresolved-questions

### 將 `T::foo(..)` 標記法穩定化為獨立型別是否會與 `-> ()` 簡寫產生令人困惑的不一致？

與普通的關聯型別不同，本 RFC 不允許指定方法回傳型別的特徵邊界，只允許對該回傳型別施加邊界。rpjohnst 建議我們可能想支援 `T: Trait<method(..) -> T>` 這樣的語法，也許結合指定的引數型別。他們進一步指出，允許 `T::method(..)` 作為獨立型別可能被視為不一致，因為 `fn foo()` 通常是 `-> ()` 的簡寫。然而，*不*支援 `T::method(..)` 作為獨立型別也可能被視為不一致，因為通常 `T: Trait<Bar: Send>` 和 `T::Bar: Send` 是等價的。在穩定化「關聯型別位置」語法之前，我們應該確保我們對此感到安心。


## 未來可能性
[future possibilities]: #future-possibilities

### 實作特徵別名

特別參照 `Service` 特徵，Tokio 開發者表達了偏好將「基礎特徵」命名為 `LocalService` 並將「可傳送別名」稱為 `Service` 的意願。這反映了 Tokio 預設使用工作竊取執行器的方式。這個制定可以用 `trait_variant` 如此完成

```rust
#[trait_variant::make(Service: Send)]
trait LocalService<R> {
    type Response;

    async fn call(&self, request: R) -> Self::Response;
}
```

然而，它帶有使用者必須實作 `LocalService` 因而必須意識到脫糖的缺點。如果使用者可以選擇實作 `Service`，然後（這樣做）有效地斷言他們所有的 async 函式*總是* `Send`，那會更好。這在今天是不可能的，因為 `trait-variant` 是用一個全面實作和超級特徵來模擬特徵別名功能的；這是因為真正的特徵別名功能尚未穩定。[RFC 3437][] 提出了一個使特徵別名可實作的擴展。接受 [RFC 3437][] 和穩定化特徵別名的結合將使這些別名對使用者更友好。

[RFC 3437]: https://github.com/rust-lang/rfcs/pull/3437

### 允許 RTN 用於更多函式

RTN 目前限於特徵中的 `async fn` 和 `-> impl Trait` 方法。但同樣的語法也可以用於任何方法以及自由函式（例如 `foo(..)` 可能參照 `fn foo()` 的回傳型別）。一個支援起來具有挑戰性的領域是閉包回傳型別的 RTN，因為這會引入依賴型別的元素，使型別檢查器變得複雜（例如如果 `let y: x(..)` 意味著 `y` 是呼叫閉包 `x`（另一個區域變數）所回傳的型別）。

### 為引數型別指定值

我們到目前為止使用的 `T::method(..): Send` 標記法意味著「`method(..)` 的回傳型別是 `Send`，無論你提供什麼引數」。我們可以擴展此標記法以允許明確指定引數型別。例如，考慮以下 `capture` 方法，它接受一個型別為 `input` 的參數：

```rust
trait Capture {
    async fn capture<T>(&mut self, input: T) -> Option<T>;
}
```

現在考慮一個用 `i32` 值呼叫 `capture` 的函式：

```rust
async fn capture_i32<C: Capture>(mut c: C) {
    c.capture(22_i32);
}
```

現在想像我們想在另一個執行緒上呼叫 `capture`，因此我們需要一個 where 子句來表明 `capture` 回傳的 future 是 `Send`：

```rust
async fn capture_i32<C: Capture + Send + 'static>(mut c: C)
where
    /* where-clause for C::check() needed here! */
{
    workstealing_runtime::spawn(async move {
        c.capture(22_i32);
    })
}
```

我們可以有多種方式撰寫此 where 子句，精確度各有不同……

* `where C::capture(..): Send` ——這表示 `C::capture()` 對任何可能的參數集合都會回傳 `Send` 值
* `where C::capture(&mut C, i32): Send` ——這表示 `C::capture()` 在特別以 `&mut C`（用於 `self` 參數）和 `i32` 呼叫時會回傳 `Send` 值
* `where for<'a> C::capture(&'a mut C, i32): Send` ——與前一條規則相同，但明確寫出高階的 `'a`
* `where C::capture::<i32>(..): Send` ——這表示 `C::capture()` 對任何可能的參數集合都會回傳 `Send` 值，但其 `T` 參數明確設為 `i32`
* `where C::capture::<i32>(&mut C, i32): Send` ——這表示 `C::capture()` 在其 `T` 參數為 `i32` 時會回傳 `Send` 值
* `where for<'a> C::capture::<i32>(&'a mut C, i32): Send` ——與前一條規則相同，但明確寫出高階的 `'a`

RTN 的可能規則如下：

* 參數型別：
    * 如果參數型別指定為 `..`（例如 `C::check(..)` 或 `C::check::<i32>(..)`），則 where 子句適用於任何可能的引數型別
    * 如果給出了參數型別，則 where 子句適用於那些特定的引數型別
        * 使用 `C::check(..)` 標記法時，`self` 型別必須明確給出，就像在函式呼叫中一樣（例如 `let x = C::check(a, b)`）
        * 省略的生命週期（例如 `C::check(&mut Self, i32)`）會被轉換為涵蓋 where 子句的高階生命週期（例如 `for<'a> C::check(&'a mut Self, i32)`）
* Turbofish：
    * 如果不使用 turbofish，則 where 子句適用於型別參數的任何可能值
    * 如果使用 turbofish，則型別參數的值被明確指定

### 在更多位置支援 RTN

為了控制範圍，本 RFC 僅描述 RTN 型別作為 where 子句的 self 型別時的工作方式。然而，RTN 的一個優點是它們可以擴展到在更多位置使用。這將解決自 `-> impl Trait`（因此也包括 `async fn`）在 [RFC 1522](./1522-conservative-impl-trait.md) 中引入以來就存在的差距，即沒有辦法明確命名此類函式的回傳型別。這反過來意味著給定一個函式如 `fn odd_integers() -> impl Iterator<Item = u32>`，無法命名被回傳的迭代器型別。對於自由函式，今天的最佳實踐是使用具名的回傳型別；一旦[型別別名 impl trait](./2071-impl-trait-type-alias.md) 穩定化後，那也會是一個選項。但對於出現在特徵中的非同步函式來說，這兩者都不實用。

本 RFC 中指定的 RTN 可以相對容易地擴展到任何接受 `'_` 的位置出現。例如：

```rust
trait DataFactory {
    async fn load(&self) -> Data;
}

fn load_data<D: DataFactory>(data_factory: D) {
    let load_future: D::load(..) = data_factory.load();
    //               -------
    //   Expands to `D::load(&'_ D)` -- in this context,
    //   `'_` means that the compiler will infer a suitable
    //   value.
    await_future(load_future);
}

fn await_future<D: DataFactory>(load_future: D::load(..)) -> Data {
    //                                       -------
    //                      As above, expands to `D::load(&'_ D)`, which
    //                      means "for some `_`".
    argument.await
}
```

然而，使用 RTN 最有用的位置可能是結構體欄位，而在該位置我們不接受 `'_`。因此我們必須支援在 RTN 中指定引數的型別。這將使撰寫包裝透過某些特徵方法回傳的 future 的結構體成為可能：

```rust
struct Wrap<'a, D: DataFactory> {
    load_future: D::load(&'a D), // the future returned by `D::load`.
}
```

### Dyn 支援

我們預期未來會使具有 async 函式和 RPITIT 的特徵支援 dyn 安全。RTN 設計的一個好處是它繼續隱藏定義 async 函式回傳值的關聯型別的存在和精確值。這意味著給定 `HealthCheck`，我們可以稍後將 `<dyn HealthCheck>::check(..)` 的 future 型別定義為任何東西。

### 命名方法的零大小型別

Rust 中的每個函式和方法 `f` 都有一個對應的零大小型別，唯一標識 `f`。RTN 標記法 `T::check(..)` 參照的是 `check` 的回傳值；可以想像 `T::check`（不帶括號）可以用來參照 `check` 本身的型別。在這種情況下，`T::check(..)` 可以被視為 `<T::check as Fn<_>>::Output` 的簡寫。
