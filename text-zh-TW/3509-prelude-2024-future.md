> 本文為 [RFC 3509](https://rust-lang.github.io/rfcs/3509-prelude-2024-future.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `prelude_2024_future`
- Start Date: 2023-10-05
- RFC PR: [rust-lang/rfcs#3509](https://github.com/rust-lang/rfcs/pull/3509)
- Rust Issue: [rust-lang/rust#121042](https://github.com/rust-lang/rust/issues/121042)

## 摘要
[summary]: #summary

本 RFC 描述將 `Future` 與 `IntoFuture` trait 納入 2024 edition prelude 的提案。

## 動機
[motivation]: #motivation

當 `async fn` 被解語法糖（desugared）後，會產生一個簽名為 `impl Future` 的匿名型別。若要使用此型別，我們必須先能夠「命名」它，而這只有在 `Future` trait 處於作用域內時才能做到。目前這有些不方便，因為需要手動匯入 `std::future::Future`。

在撰寫接受 `Future` 的操作時，`IntoFuture` 也會經常出現。將 `IntoFuture` 加入 prelude，便可以輕鬆地呼叫 `.into_future()` 以橋接只接受 `Future` 的程式碼與提供 `IntoFuture` 實作的程式碼，同時也讓撰寫接受任何 `IntoFuture` 實作的新程式碼變得更加容易。

這兩個 trait 普遍有用、經常出現、不會與任何事物衝突，且若加入 prelude 也不會產生任何令人意外的行為。大多數其他控制流效果的具體化形式，其對應的型別與 trait 都已包含在 prelude 中。為了支援迭代，prelude 中同時包含了 `Iterator` 與 `IntoIterator` trait。為了支援可失敗性（fallibility），prelude 中同時包含了 `Option` 與 `Result`。本 RFC 提議以相同方式同時納入 `Future` 與 `IntoFuture`。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

在 Rust 2024 中，你可以命名並使用 `Future` 與 `IntoFuture` trait，而無需明確匯入它們，因為它們已出現在 Rust 2024 prelude 中。例如，你可以撰寫一個接受或回傳 `impl Future` 的函式，或一個接受任何 `impl IntoFuture` 的函式。讓我們從一個接受 `impl IntoFuture` 的範例開始：

```rust
use std::future::IntoFuture;

async fn meow(phrase: impl IntoFuture<Output = String>) {
    println!("{}, meow", phrase.await);
}
```

在 Rust 2021 edition 中，此程式碼需要明確匯入 `IntoFuture` trait。遷移至 2024 edition 後，`IntoFuture` trait 的匯入將由 prelude 負責處理，程式碼可以移除明確的匯入：

```rust
async fn meow(phrase: impl IntoFuture<Output = String>) {
    println!("{}, meow", phrase.await);
}
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 提議將 `Future` 與 `IntoFuture` 一同納入 2024 prelude。`std` 中的 prelude 會重新匯出 `core` 中的 prelude。因此我們只需修改 `core` 中的 prelude，將其變更為同時包含 `Future` 與 `IntoFuture`：

```rust
// core::prelude::rust_2024
mod rust_2024 {
    pub use crate::future::Future;
    pub use crate::future::IntoFuture;
    pub use super::rust_2021::*;
}
```

## 取捨
[tradeoffs]: #tradeoffs

標準函式庫中 `Future` 與 `IntoFuture` 的定義被視為「標準定義（canonical）」：在 Rust 生態系中不存在廣泛使用的替代定義。單純將這兩個 trait 置於作用域內，不太可能導致任何問題，唯一可能察覺到的結果是撰寫非同步程式碼時所需的工夫略微減少。

## 原理與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 在 2024 年納入 `Future`，在 2027 年重新考慮 `IntoFuture`

本 RFC 採取的可以稱為「基於系統的視角（systems-based perspective）」。我們主張，`Future` 與 `IntoFuture` trait 之所以符合納入 prelude 的核心資格，在於它們與語言的根本關聯性。類似於 `Iterator` 與 `Result` 對應到核心控制流效果，`Future` 與 `IntoFuture` 亦然。

然而，對於什麼應該納入 prelude，也可以採用不同的判斷標準。一個例子是可以稱為「基於功績的視角（merit-based perspective）」的方式。從這個視角來看，項目只有在跨越某個使用量門檻後才具備納入資格。從這個視角來看，`Future` trait 可能符合資格，因為它已被廣泛使用；但 `IntoFuture` 可能不符合，因為它是一個較新、使用量較少的 trait。

這兩種視角也可以應用於其他情境。假設我們終於能夠穩定化 `Try` trait；這是否應該納入後續的 prelude？從基於系統的視角來看，答案是「是」，因為它是一種能夠命名型別的基本操作。從基於功績的視角來看，答案可能是「否」，因為它將是一個使用量有限的新 trait。但一旦其使用量足夠，或許會被重新考慮。

我們認為，若某個選擇的優點同時伴隨著顯著缺點，則採用基於功績的視角是合理的。但如本 RFC「取捨」一節所述，似乎並不存在任何有意義的缺點。因此，以 trait 與語言的關係作為評估基礎，而非以其使用量多寡，似乎是更好的做法。

## 先前藝術
[prior-art]: #prior-art

### Rust 2021 edition 的新增項目

Rust 2021 edition 新增了三個 trait：

- `FromIterator` — 從迭代器轉換為某型別
- `TryFrom` — 可失敗的轉換
- `TryInto` — 可失敗的轉換（反向）

這三個 trait 都代表 Rust 中的基本操作。這是對早期 edition 中其他基本操作（例如 `Try`、`Into` 和 `IntoIterator`）的自然補充。我認為 `Future` 與 `IntoFuture` 與 Rust 語言的關聯性，與 `TryFrom` 或 `FromIterator` 相比毫不遜色，甚至更為根本。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

目前沒有。

## 未來可能性
[future-possibilities]: #future-possibilities

### 在未來 prelude 中納入 `Try`

正如本 RFC「替代方案與原理」一節所述，若將本 RFC 所使用的相同推理套用於 `Try` trait，則一旦穩定化，`Try` trait 與語言的根本關聯性將使其具備在未來某個 edition 的 prelude 中納入的資格。
