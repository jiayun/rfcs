> 本文為 [RFC 3185](https://rust-lang.github.io/rfcs/3185-static-async-fn-in-trait.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## 特徵中的靜態 async fn

- Feature Name: `async_fn_in_trait`
- Start Date: 2021-10-13
- RFC PR: [rust-lang/rfcs#3185](https://github.com/rust-lang/rfcs/pull/3185)
- Rust Issue: [rust-lang/rust#91611](https://github.com/rust-lang/rust/issues/91611)

## 摘要
[summary]: #summary

支援可透過靜態分派呼叫的特徵中 `async fn`。這些函式將被解糖為匿名關聯型別。

## 動機
[motivation]: #motivation

Async/await 讓使用者能比以往更輕鬆地撰寫非同步程式碼。然而，它與其他讓 Rust 成為優秀語言的核心語言特性（如特徵）配合得不太好。

在本 RFC 中，我們將開始整合這兩項特性，並消除自 async/await 穩定（距今近 3 年）以來 async Rust 使用者一直在繞過的一個問題。

## 使用者指南說明
[guide-level-explanation]: #guide-level-explanation

你可以在特徵和特徵實作中撰寫 `async fn`。例如：

```rust
trait Service {
    async fn request(&self, key: i32) -> Response;
}

struct MyService {
    db: Database
}

impl Service for MyService {
    async fn request(&self, key: i32) -> Response {
        Response {
            contents: self.db.query(key).await.to_string()
        }
    }
}
```

這對於撰寫泛型非同步程式碼非常有用。

目前，若在特徵中使用 `async fn`，該特徵就不是 `dyn` 安全的。如果你需要將動態分派與非同步函式結合使用，可以使用 [`async-trait`] crate。我們預期未來會擴充語言來支援這個使用情境。

請注意，若特徵中的函式撰寫為 `async fn`，在你實作該特徵時也必須將其撰寫為 `async fn`。對於上述特徵，你不能這樣寫：

```rust
impl Service for MyService {
    fn request(&self, key: i32) -> impl Future<Output = Response> {
        async move {
            ...
        }
    }
}
```

這樣做會產生「expected async fn」錯誤。若基於某些原因需要這樣做，可以在特徵中使用關聯型別：

```rust
trait Service {
    type RequestFut<'a>: Future<Output = Response>
    where
        Self: 'a;
    fn request(&self, key: i32) -> RequestFut;
}

impl Service for MyService {
    type RequestFut<'a> = impl Future + 'a
    where
        Self: 'a;
    fn request<'a>(&'a self, key: i32) -> RequestFut<'a> {
        async move { ... }
    }
}
```

注意，在實作中我們將關聯型別的值設為 `impl Future`，因為 async 區塊會產生無法命名的不透明型別。該關聯型別也對生命週期 `'a` 是泛型的，這讓它能捕獲呼叫者傳入的 `&'a self` 參考。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 新語法

我們將 `async fn` 語法糖引入特徵和實作中。文法不需要任何修改，因為 Rust 文法已支援此構造，但非同步函式會在編譯器的後續階段產生編譯錯誤。

```rust
trait Example {
    async fn method(&self);
}

impl Example for ExampleType {
    async fn method(&self);
}
```

### 語意規則

當特徵或特徵實作中存在非同步函式時……

#### 特徵不被視為 dyn 安全

這項限制預期將在未來的 RFC 中解除。

#### 特徵及其實作都必須使用 `async` 語法

在特徵中使用非同步函式，而在實作中使用「解糖」形式的函式，是不合法的。

### 等效解糖

#### 特徵

特徵中的非同步函式會解糖為回傳泛型關聯型別（GAT）的關聯函式：

* 就像[一般非同步函式](https://rust-lang.github.io/rfcs/2394-async_await.html#lifetime-capture-in-the-anonymous-future)一樣，GAT 對出現在 fn 上的每個泛型參數都有一個泛型參數，以及隱式生命週期參數。
* GAT 擁有出現在 `fn` 上的完整 where 子句集合，包括任何隱含的約束。
* GAT 是「匿名的」，意即其名稱是一個無法直接參照的內部符號。（在範例中，我們將使用 `$` 來表示這個名稱。）


```rust
trait Example {
    async fn method<P0..Pn>(&self)
    where
        WC0..WCn;
}

// Becomes:

trait Example {
    type $<'me, P0..Pn>: Future<Output = ()>
    where
        WC0..WCn, // Explicit where clauses
        Self: 'me; // Implied bound from `&self` parameter

    fn method<P0..Pn>(&self) -> Self::$<'_, P0..Pn>
    where
        WC0..WCn;
}
```

實作中的 `async fn` 解糖方式與[現有非同步函式](https://doc.rust-lang.org/reference/items/functions.html#async-functions)的方式大致相同，但有些微差異：

* 關聯型別 `$` 的值等於一個 `impl Future` 型別，而非 `impl Future` 作為函式的回傳型別
* 函式回傳 `Self::$<...>`，附帶所有適當的泛型參數

其餘解糖方式相同。函式的主體變為一個 `async move { ... }` 區塊，該區塊同時 (a) 捕獲所有參數，以及 (b) 包含主體運算式。

```rust
impl Example for ExampleType {
    async fn method<P0..Pn>(&self) {
        ...
    }
}

impl Example for ExampleType {
    type $<'me, P0..Pn> = impl Future<Output = ()> + 'me
    where
        WC0..WCn, // Explicit where clauses
        Self: 'me; // Implied bound from `&self` parameter

    fn method<P0..Pn>(&self) -> Self::$<'_, P0..Pn> {
        async move { ... }
    }
}
```

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為什麼我們現在要新增這個 RFC？

這個 RFC 代表我們目前可以為 async/await 新增的最不具爭議性的擴充。之前未能新增是因為編譯器的限制，而這些限制現已解除——也就是對[泛型關聯型別][gat]和[型別別名 Impl Trait][tait]的支援。

[gat]: https://github.com/rust-lang/generic-associated-types-initiative
[tait]: https://github.com/rust-lang/rust/issues/63063

### 為什麼結果特徵不是 dyn 安全的？

支援 async fn 和 dyn 是個複雜的話題——你可以在非同步基礎評估文件的 [dyn traits](https://rust-lang.github.io/async-fundamentals-initiative/evaluation/challenges/dyn_traits.html) 頁面上閱讀詳細資訊。

### 我們可以稍後再新增 dyn 支援嗎？

可以，本 RFC 中沒有任何內容阻止我們讓包含非同步函式的特徵成為 dyn 安全的，前提是我們能克服設計空間中固有的障礙。

### 使用者目前在使用什麼，為什麼我們不直接採用那個方法？

生態系統中的使用者透過 [async-trait] 過程宏來解決這個特性缺乏支援的問題，它解糖為 `Box<dyn Future>` 而非匿名關聯型別。這樣做的缺點是要求使用者使用 `Box<dyn>`，以及其帶來的所有[效能影響]，這讓某些使用情境受到限制。對於像 [embassy](https://github.com/embassy-rs/embassy) 這樣旨在支援「no-std」生態系統的使用者來說，這也不適合。

[async-trait]: https://github.com/dtolnay/async-trait
[效能影響]: https://rust-lang.github.io/wg-async-foundations/vision/submitted_stories/status_quo/barbara_benchmarks_async_trait.html

### 一旦這個 RFC 落地，還有人會使用 async-trait crate 嗎？

async-trait crate 在這個 RFC 之後仍然有用，因為它讓特徵保持 `dyn` 安全。這是當前設計的一項限制，我們計畫在未來解決。

## 先前藝術
[prior-art]: #prior-art

### `async-trait` crate

在特徵中使用 `async fn` 最常見的方式是使用 [`async-trait`] crate。這個 crate 採取與本 RFC 中描述的不同方法。非同步函式被轉換為回傳 `Box<dyn Future>` 的普通特徵函式，而不是使用關聯型別。這意味著結果特徵是 dyn 安全的，並且避免了對泛型關聯型別的依賴，但也有兩個缺點：

* 每次特徵函式呼叫都需要一次 box 分配；雖然這通常不是大問題，但對某些應用程式來說可能是禁止性的。
* 要求特徵預先聲明結果的 future 是否為 `Send`。[`async-trait`] crate 預設為 `Send`，使用者撰寫 `#[async_trait(?Send)]` 來停用此預設值。

由於本 RFC 中的非同步函式支援意味著特徵不是 dyn 安全的，我們預期它不會完全取代 `#[async_trait]` crate 的使用場景。

[`async-trait`]: https://crates.io/crates/async-trait

### real-async-trait crate

[`real-async-trait`] 將 `async fn` 降級為使用 GAT 和 impl Trait，大致如本 RFC 所述。

[`real-async-trait`]: https://crates.io/crates/real-async-trait

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 無。

## 未來可能性
[future-possibilities]: #future-possibilities

### Dyn 相容性

讓特徵成為 dyn 安全不是破壞性變更。我們預期讓含有非同步函式的特徵成為 dyn 安全，但這樣做需要克服一些有趣的挑戰，如[非同步基礎評估文件][eval]中所述。

### 特徵中的 Impl trait

[impl trait 倡議]預期提議「特徵中的 impl trait」（參見[說明文件](https://rust-lang.github.io/impl-trait-initiative/explainer/rpit_trait.html)以獲取簡短摘要）。本 RFC 與提議的設計相容。

### 允許語法糖形式和解糖形式

在目前的提案中，特徵中的 `async fn` 必須使用 `async fn` 來實作。不允許使用解糖形式，這可能阻礙實作在回傳 future 之前在呼叫時執行一些工作。對於函式庫作者來說，在語法糖形式和解糖形式之間切換也是不向下相容的。

一旦特徵中的 impl trait 獲得支援，我們就可以根據該特性重新定義特徵中 `async fn` 的解糖方式（類似於獨立函式的 `async fn` 解糖方式）。這提供了一條清晰的路徑，允許解糖形式與 `async fn` 形式互換使用。換句話說，你應該能夠撰寫以下內容：

```rust
trait Example {
    async fn method(&self);
}

impl Example for ExampleType {
    fn method(&self) -> impl Future<Output = ()> + '_ {}
}
```

特徵在語法糖形式和解糖形式之間的切換也可以做到向下相容。

### 命名回傳 future 型別的能力

本 RFC 未提議任何命名 `async fn` 結果 future 的方式。這預期將在 [impl trait 倡議]的未來 RFC 中涵蓋；你可以在說明文件中閱讀更多關於[提議設計](https://rust-lang.github.io/impl-trait-initiative/explainer/rpit_names.html)的內容。

[eval]: https://rust-lang.github.io/async-fundamentals-initiative/evaluation.html
[impl trait 倡議]: https://rust-lang.github.io/impl-trait-initiative/
