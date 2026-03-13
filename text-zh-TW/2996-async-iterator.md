> 本文為 [RFC 2996](https://rust-lang.github.io/rfcs/2996-async-iterator.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `async_iterator`
- Start Date: 2020-09-29
- RFC PR: [rust-lang/rfcs#2996](https://github.com/rust-lang/rfcs/pull/2996)
- Rust Issue: [rust-lang/rust#79024](https://github.com/rust-lang/rust/issues/79024)

## 摘要
[summary]: #summary

將 `AsyncIterator` 特徵引入標準函式庫，使用來自 `futures` 的設計。將 `futures-core` crate 中的 `Stream` 特徵定義（由 `futures` crate 以 pub-use 方式重新匯出）重新導向至標準函式庫中的 `AsyncIterator` 特徵。

## 動機
[motivation]: #motivation

非同步迭代器是核心的非同步抽象概念。其行為類似於 `Iterator`，但並非在每次產出項目之間阻塞，而是允許其他任務在等待期間執行。

使用者目前可以透過 [futures](https://crates.io/crates/futures) crate 中定義的 `Stream` 特徵來實現此功能。然而，我們希望以 `AsyncIterator` 的名稱將 `Stream` 加入標準函式庫。

將 `AsyncIterator` 納入標準函式庫可以明確該特徵的穩定性保證。例如，若 [Tokio](https://tokio.rs/) 希望宣告 [5 年穩定期](http://smallcultfollowing.com/babysteps/blog/2020/02/11/async-interview-6-eliza-weisman/#communicating-stability)，將 `AsyncIterator` 特徵放入標準函式庫意味著無需擔憂該特徵在此期間發生變更（[參考來源](http://smallcultfollowing.com/babysteps/blog/2019/12/23/async-interview-3-carl-lerche/#what-should-we-do-next-stabilize-stream)）。

### 目前使用非同步迭代器的 crate 範例

#### async-h1

* [async-h1](https://docs.rs/async-h1) 的伺服器實作在迴圈中接收由 `TcpListener` 產生的 `TcpStream` 實例。

#### async-sse

* [async-sse](https://docs.rs/async-sse/) 將傳入的緩衝區解析為訊息的非同步迭代器。

### 為何需要共用特徵？

我們最終希望提供專用語法來處理非同步迭代器，這需要一個共用特徵。這包含用於產生非同步迭代器的特徵，以及用於消費非同步迭代器的特徵。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

「非同步迭代器」是 [iterator] 的非同步版本。

`Iterator` 特徵包含一個 `next` 方法，用於計算並回傳序列中的下一個項目。`AsyncIterator` 特徵包含 `poll_next` 方法，用於協助定義非同步迭代器。未來我們應加入 `next` 方法，以便在消費和操作非同步迭代器時使用（請參閱本 RFC 後段的[未來可能性][future-possibilities]章節）。

### poll_next 方法

在實作 `AsyncIterator` 時，使用者需定義 `poll_next` 方法。`poll_next` 方法用於詢問下一個項目是否已準備就緒。若已就緒，則回傳該項目；否則，`poll_next` 將回傳 [`Poll::Pending`]。

就像 [`Future`] 一樣，回傳 [`Poll::Pending`] 意味著非同步迭代器已安排在資料準備就緒時重新喚醒目前任務。

[iterator]: https://doc.rust-lang.org/std/iter/trait.Iterator.html
[`Future`]: https://doc.rust-lang.org/std/future/trait.Future.html
[`Poll::Pending`]: https://doc.rust-lang.org/std/task/enum.Poll.html#variant.Pending

```rust
// 定義於 std::async_iter 模組
pub trait AsyncIterator {
    // 核心項目：
    type Item;
    fn poll_next(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Option<Self::Item>>;

    // 可選的最佳化提示，與迭代器相同：
    #[inline]
    fn size_hint(&self) -> (usize, Option<usize>) {
        (0, None)
    }
}
```

`poll_next` 的參數與 [`Future::poll`] 方法相同：

* `self` 必須是固定引用，這既確保對非同步迭代器的唯一存取，也確保非同步迭代器本身不會移動。固定（Pinning）允許非同步迭代器在暫停時將指標儲存至自身，這在某個時間點支援生成器語法時將是必要的。
* [context] `cx` 定義了目前任務的細節。特別是，它提供了對任務 [`Waker`] 的存取，讓任務得以在資料準備就緒後重新喚醒。

[`Future::poll`]: https://doc.rust-lang.org/std/future/trait.Future.html#tymethod.poll
[pinned]: https://doc.rust-lang.org/std/pin/struct.Pin.html
[context]: https://doc.rust-lang.org/std/task/struct.Context.html
[`Waker`]: https://doc.rust-lang.org/std/task/struct.Waker.html

#### 用法

使用者可以如下建立非同步迭代器（範例取自 @yoshuawuyts 的[實作 pull request](https://github.com/rust-lang/rust/pull/79023)）。

建立非同步迭代器涉及兩個步驟：建立一個 `struct` 來保存非同步迭代器的狀態，然後為該 `struct` 實作 `AsyncIterator`。

讓我們建立一個名為 `Counter` 的非同步迭代器，它從 `1` 數到 `5`：

```rust
#![feature(async_iterator)]
# use core::async_iter::AsyncIterator;
# use core::task::{Context, Poll};
# use core::pin::Pin;

// 首先，建立結構體：

/// 一個從一數到五的非同步迭代器
struct Counter {
    count: usize,
}

// 我們希望計數從一開始，所以新增一個 new() 方法以便使用。
// 這並非嚴格必要，但很方便。注意我們將
// `count` 初始化為零，原因將在下方 `poll_next()` 的實作中說明。
impl Counter {
    fn new() -> Counter {
        Counter { count: 0 }
    }
}

// 接著，為 `Counter` 實作 `AsyncIterator`：

impl AsyncIterator for Counter {
    // 我們將用 usize 計數
    type Item = usize;

    // poll_next() 是唯一必須實作的方法
    fn poll_next(mut self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Option<Self::Item>> {
        // 遞增計數。這就是為何我們從零開始。
        self.count += 1;

        // 檢查是否已完成計數。
        if self.count < 6 {
            Poll::Ready(Some(self.count))
        } else {
            Poll::Ready(None)
        }
    }
}
```

### 初始實作

以下是一些簡單的「橋接」實作：

```rust
impl<S> AsyncIterator for Box<S>
where
    S: AsyncIterator + Unpin + ?Sized,
{
    type Item = <S as AsyncIterator>::Item
}

impl<S> AsyncIterator for &mut S
where
    S: AsyncIterator + Unpin + ?Sized,
{
    type Item = <S as AsyncIterator>::Item;
}

impl<S, T> AsyncIterator for Pin<P>
where
    P: DerefMut<Target=T> + Unpin,
    T: AsyncIterator,
{
    type Item = <T as AsyncIterator>::Item;
}

impl<S> AsyncIterator for AssertUnwindSafe<S>
where
    S: AsyncIterator,
{
    type Item = <S as AsyncIterator>::Item;
}
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

本章節詳述設計各方面的細節及其背後的緣由。

### `AsyncIterator` 在標準函式庫中的位置？

`AsyncIterator` 將位於 `core::async_iter` 模組，並以 `std::async_iter` 重新匯出。

它也可能位於其他地方，但此設計遵循 `core::future` 的模式。

### 為何使用 `poll` 方法？

非同步迭代器特徵的另一種設計是定義一個非同步 `next` 方法的特徵：

```rust
trait AsyncIterator {
    type Item;

    async fn next(&mut self) -> Option<Self::Item>;
}
```

不幸的是，特徵中的非同步方法目前尚不支援，且在加入之前[還有許多挑戰需要解決](https://rust-lang.github.io/wg-async-foundations/design_notes/async_fn_in_traits.html)。

此外，目前尚不清楚如何讓包含非同步函式的特徵具備 `dyn` 安全性，而能夠傳遞 `dyn AsyncIterator` 值而無需對使用它們的函式進行單態化，這一點非常重要。

使用 `poll` 確實意味著撰寫非同步迭代器的實作會更加困難。這個問題的長期解決方案在[未來可能性][future-possibilities]章節中討論，也就是專用的[生成器語法]。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 非同步迭代器應放在哪裡？

如上所述，`core::async_iter` 類比於 `core::future`。但是，我們是否要找尋其他命名方案，以便隨著未來添加 io 特徵或通道等功能時能夠擴展？

### 命名

在考慮如何命名特徵和相關概念時，有兩個選項：

- __`Stream`：__ 在 `futures-rs`、各執行時期，以及大部分非同步生態系中已有先例。
- __`AsyncIterator`：__ 遵循生態系中在其他特徵的非同步版本前加上 `Async` 前綴的模式。例如，[`AsyncRead`](https://docs.rs/futures-io/latest/futures_io/trait.AsyncRead.html) 是 [`Read`](https://doc.rust-lang.org/std/io/trait.Read.html) 的非同步版本。

我們最終選擇 `AsyncIterator` 而非 `Stream`，有以下幾個原因：

1. 它在非同步和非非同步的 Rust 之間提供了一致性。在現有特徵的非同步版本前加上 `Async` 前綴有助於可發現性，並教導 API 之間的關聯方式。例如，在本 RFC 中我們將 `AsyncIterator` 描述為「`Iterator` 的非同步版本」。
2. 「stream」這個詞在計算領域有相當成熟的含義：它通常指一種重複產出資料的型別。`Iterator`、`Read` 和 `Write` 等特徵通常被稱為「串流（streams）」或「串流處理（streaming）」。將單一特徵命名為 `Stream` 可能會引起混淆，因為它並非唯一進行串流處理的特徵。
3. `std::net::TcpStream` 事實上並未實作 `Stream`，儘管其名稱暗示它可能會。在生態系中，`TcpStream` 的非同步版本也沒有：使用的是 `Async{Read,Write}`。這可能會造成困惑。

此外，其他語言中也有使用「iterator」/「async iterator」命名方案的先例：

- JavaScript：[`Symbol.Iterator`](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Symbol/iterator) 和 [`Symbol.AsyncIterator`](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Symbol/asyncIterator)
- C#：[`IEnumerable`](https://docs.microsoft.com/en-us/dotnet/api/system.collections.generic.ienumerable-1?view=net-5.0) 和 [`IAsyncEnumerable`](https://docs.microsoft.com/en-us/archive/msdn-magazine/2019/november/csharp-iterating-with-async-enumerables-in-csharp-8)
- Python：[`__iter__`](https://wiki.python.org/moin/Iterator) 和 [`__aiter__`](https://www.python.org/dev/peps/pep-0525/)
- Swift：[`Sequence`](https://developer.apple.com/documentation/swift/sequence) 和 [`AsyncSequence`](https://github.com/apple/swift-evolution/blob/main/proposals/0298-asyncsequence.md)

儘管在許多方面更為清晰，`AsyncIterator` 這個名稱在簡潔性上輸給了 `Stream`。`AsyncIterator` / `async_iter` / 「async iterator」在各種使用情境下都比 `stream` 更長。

此外，Rust 生態系已有多年使用 `Stream` 來描述「非同步迭代器」概念的歷史。但我們預期，隨著 `AsyncIterator` 成為指稱「非同步迭代器」的公認術語，使用「stream」術語的歷史優勢將隨時間降低。

整體而言，儘管存在一些缺點，我們認為 `AsyncIterator` 這個名稱明顯優於 `Stream`。

## 未來可能性
[future-possibilities]: #future-possibilities

### next 方法

雖然使用者將能夠依照本 RFC 的定義實作 `AsyncIterator`，但他們在核心函式庫中將沒有辦法與之互動。一旦我們找到以物件安全的方式實作的方法，應在 `AsyncIterator` 特徵中或其他地方加入 `next` 方法。

`Iterator` 特徵包含 `next` 方法，用於計算並回傳序列中的下一個項目。我們也應為 `AsyncIterator` 實作類似的 `next` 方法，參考 [futures-util crate 中的實作](https://docs.rs/futures-util/0.3.5/src/futures_util/stream/stream/next.rs.html#10-12)。

核心的 `poll_next` 方法不夠人性化；它不讓你直接迭代非同步迭代器所產出的項目。因此，我們納入一些不依賴任何不穩定功能的最小便利方法，例如 `next`。

正如 @yoshuawuyts 在其[將 `core::stream::Stream` 加入標準函式庫的 pull request](https://github.com/rust-lang/rust/pull/79023) 中所述：

與 `Iterator` 不同，`AsyncIterator` 區分了在實作 `AsyncIterator` 時使用的 `poll_next` 方法，以及在消費非同步迭代器時使用的 `next` 方法。`AsyncIterator` 的消費者只需考慮 `next`，呼叫時會回傳一個產出 `Option<Item>` 的 future。

`next` 回傳的 future 在有元素時將產出 `Some(Item)`，一旦所有元素都耗盡，將產出 `None` 以表示迭代結束。如果我們在等待某個非同步操作解析，future 將等待直到非同步迭代器準備好再次產出。

如 [`Future` 文件](https://doc.rust-lang.org/stable/std/future/trait.Future.html)中所定義：

Once a future has completed (returned Ready from poll), calling its poll method again may panic, block forever, or cause other kinds of problems; the Future trait places no requirements on the effects of such a call. However, as the poll method is not marked unsafe, Rust's usual rules apply: calls must never cause undefined behavior (memory corruption, incorrect use of unsafe functions, or the like), regardless of the future's state.

這與 `Future` 特徵類似。`Future::poll` 方法很少直接呼叫，它幾乎總是用於實作其他 Future。與 future 的互動是透過 `async/await` 完成的。

我們需要類似 `next()` 方法的東西，才能在 `async` 區塊或函式中直接迭代非同步迭代器。它本質上是從 `AsyncIterator` 到 `Future` 的轉接器。

這將允許使用者等待一個 future：

```rust
while let Some(v) = async_iter.next().await {

}
```

我們也可以考慮加入 `try_next` 方法，讓使用者能夠撰寫：

```rust
while let Some(x) = s.try_next().await?
```

但這也可以寫成：

```rust
while let Some(x) = s.next().await.transpose()?
```

#### 更多使用範例

使用在名為 `Counter` 的結構體上實作 `AsyncIterator` 的範例，使用者將如下與非同步迭代器互動：

```rust
let mut counter = Counter::new();

let x = counter.next().await.unwrap();
println!("{}", x);

let x = counter.next().await.unwrap();
println!("{}", x);

let x = counter.next().await.unwrap();
println!("{}", x);

let x = counter.next().await.unwrap();
println!("{}", x);

let x = counter.next().await.unwrap();
println!("{}", x);
#
}
```

這將逐行印出 `1` 到 `5`。

本 RFC 的早期草稿規定了在 `AsyncIterator` 特徵上實作 `next` 方法。不幸的是，如[此評論](https://github.com/rust-lang/rust/pull/79023#discussion_r547425181)所述，這使得非同步迭代器不具物件安全性。需要更多實驗——在加入核心之前，它可能需要作為不穩定的語言功能進行更多測試。

### 更多便利方法

`Iterator` 特徵也定義了許多有用的組合子，例如 `map`。本提案的 `AsyncIterator` 特徵不包含任何此類便利功能。它們改為透過擴充特徵提供，例如 [`futures`] crate 提供的 [`AsyncIteratorExt`] 特徵。

[`AsyncIteratorExt`]: https://docs.rs/futures/0.3.5/futures/stream/trait.AsyncIteratorExt.html
[`futures`]: https://crates.io/crates/futures

我們選擇排除組合子的原因是，其中許多需要存取非同步閉包。在撰寫本文時，非同步閉包仍不穩定，且在加入之前還有許多[待解決的設計問題]。因此，我們決定透過穩定核心特徵來推進非同步迭代器特徵的進展，並留待日後再處理以組合子擴充的問題。

[待解決的設計問題]: https://rust-lang.github.io/wg-async-foundations/design_docs/async_closures.html

此路徑確實帶有一些風險。加入組合子方法可能導致現有程式碼因方法解析的歧義而停止編譯。我們過去在嘗試從 `itertools` 遷移迭代器輔助方法時，也曾遇到相同的問題。

雖然此類破壞在技術上符合我們的語意版本指引，但顯然最好能夠避免，或至少盡力減輕其影響。一個選項是擴展語言，允許方法解析在現有程式碼中「優先選用」擴充特徵，或許可作為版本遷移的一部分。

設計此類遷移功能超出本 RFC 的範圍。

### IntoAsyncIterator / FromAsyncIterator 特徵

#### IntoAsyncIterator

**迭代器**

迭代器有一個 `IntoIterator`，用於在 `for` 迴圈中將其他型別的項目轉換為迭代器。

```rust
pub trait IntoIterator where
    <Self::IntoIter as Iterator>::Item == Self::Item,
{
    type Item;

    type IntoIter: Iterator;

    fn into_iter(self) -> Self::IntoIter;
}
```

範例取自 Rust 文件中關於 [for 迴圈與 into_iter](https://doc.rust-lang.org/std/iter/index.html#for-loops-and-intoiterator) 的說明。

* `for x in iter` 使用 `impl IntoIterator for T`

```rust
let values = vec![1, 2, 3, 4, 5];

for x in values {
    println!("{}", x);
}
```

解語法糖後：

```rust
let values = vec![1, 2, 3, 4, 5];
{
    let result = match IntoIterator::into_iter(values) {
        mut iter => loop {
            let next;
            match iter.next() {
                Some(val) => next = val,
                None => break,
            };
            let x = next;
            let () = { println!("{}", x); };
        },
    };
    result
}
```
* `for x in &iter` 使用 `impl IntoIterator for &T`
* `for x in &mut iter` 使用 `impl IntoIterator for &mut T`

**非同步迭代器**

我們可能希望為 `AsyncIterator` 建立類似的特徵。`IntoAsyncIterator` 特徵將提供一種將某物轉換為 `AsyncIterator` 的方式。

此特徵可能如下所示：

```rust
pub trait IntoAsyncIterator
where
    <Self::IntoAsyncIterator as AsyncIterator>::Item == Self::Item,
{
    type Item;

    type IntoAsyncIterator: AsyncIterator;

    fn into_async_iter(self) -> Self::IntoAsyncIterator;
}
```

此特徵（如 @taiki-e 在[本 RFC 草稿的一則評論](https://github.com/rust-lang/wg-async-foundations/pull/15/files#r449880986)中所述）使得結合[非同步迭代器](https://github.com/taiki-e/futures-async-stream)撰寫串流變得容易。例如：

```rust
type S(usize);

impl IntoAsyncIterator for S {
    type Item = usize;
    type IntoAsyncIterator: impl AsyncIterator<Item = Self::Item>;

    fn into_async_iter(self) -> Self::IntoAsyncIterator {
        #[stream]
        async move {
            for i in 0..self.0 {
                yield i;
            }
        }
    }
}
```

#### FromAsyncIterator

**迭代器**

迭代器有一個 `FromIterator`，用於將迭代器轉換為另一種型別。

```rust
pub trait FromIterator<A> {

    fn from_iter<T>(iter: T) -> Self
    where
        T: IntoIterator<Item = A>;
}
```

值得注意的是，此特徵很少直接使用，通常是透過 Iterator 的 `collect` 方法間接使用（[來源](https://doc.rust-lang.org/std/iter/trait.FromIterator.html)）。

```rust
pub trait Iterator {
    fn collect<B>(self) -> B
    where
        B: FromIterator<Self::Item>,
    { ... }
}
```

範例取自 Rust 文件中關於 [iter 和 collect](https://doc.rust-lang.org/std/iter/trait.Iterator.html#method.collect) 的說明。


```rust
let a = [1, 2, 3];

let doubled: Vec<i32> = a.iter()
                         .map(|&x| x * 2)
                         .collect();

```

**非同步迭代器**

我們可能希望為 `AsyncIterator` 建立類似的特徵。`FromAsyncIterator` 特徵將提供一種將 `AsyncIterator` 轉換為另一種型別的方式。

此特徵可能如下所示：

```rust
pub trait FromAsyncIterator<A> {
    async fn from_async_iter<T>(iter: T) -> Self
    where
        T: IntoAsyncIterator<Item = A>;
}
```

我們也可以為 `AsyncIterator` 加入 `collect` 方法。

```rust
pub trait AsyncIterator {
    async fn collect<B>(self) -> B
    where
        B: FromAsyncIterator<Self::Item>,
    { ... }
}
```

在起草本 RFC 時，曾有[討論](https://github.com/rust-lang/wg-async-foundations/pull/15#discussion_r451182595)關於是否要為所有 `T: FromIterator` 的型別實作 `from_async_iter`。`FromAsyncIterator` 或許比 `FromIterator` 更為通用，因為等待點允許暫停當前函式的執行，但並非必須。因此，許多（如果不是全部）現有的 `FromIterator` 實作也適用於 `FromAsyncIterator`。雖然這將是未來討論的好議題，但不在本 RFC 的範圍之內。

### 將迭代器轉換為非同步迭代器

如果使用者希望將迭代器轉換為非同步迭代器，他們可能無法使用 `IntoAsyncIterator`，因為 `Iterator` 的毯毯式實作（blanket impl）可能與他們希望撰寫的更具體實作衝突。擁有一個接受 `impl Iterator<Item = T>` 並回傳 `impl AsyncIterator<Item = T>` 的函式將非常有幫助。

[async-std](https://github.com/async-rs/async-std) crate 有 [stream::from_iter](https://docs.rs/async-std/1.6.5/async_std/stream/fn.from_iter.html)。[futures-rs](https://github.com/rust-lang/futures-rs) crate 有 [stream::iter](https://docs.rs/futures/0.3.5/futures/stream/fn.iter.html)。一旦我們在標準函式庫中公開 `AsyncIterator`，這兩種方法都可行。

加入此功能超出本 RFC 的範圍，但一旦 `AsyncIterator` 進入標準函式庫，這是我們應重新審視的事項。

### 其他特徵

最終，我們可能也希望加入部分（如果不是全部）對 `Iterator` 有用的特徵列表。

[async_std::stream](https://docs.rs/async-std/1.6.0/async_std/stream/index.html) 為 [std::iter](https://doc.rust-lang.org/std/iter/) 中的特徵建立了幾個非同步對應版本。這些包括：

* DoubleEndedAsyncIterator：能夠從兩端產出元素的非同步迭代器。
* ExactSizeAsyncIterator：知道其確切長度的非同步迭代器。
* Extend：以非同步迭代器的內容擴充集合。
* FromAsyncIterator：從 `AsyncIterator` 轉換。
* FusedAsyncIterator：耗盡後始終繼續產出 `None` 的非同步迭代器。
* IntoAsyncIterator：轉換為 `AsyncIterator`。
* Product：代表可透過相乘非同步迭代器元素建立的型別之特徵。
* AsyncIterator：值的非同步串流。
* Sum：代表可透過加總非同步迭代器建立的型別之特徵。

如前幾節所述，加入這些特徵的遷移工作超出本 RFC 的範圍。

### 非同步迭代語法

目前，如果有人希望迭代 `futures` crate 中定義的 `AsyncIterator`，他們無法使用 `for` 迴圈，必須改用 `while let` 以及 `next/try_next`。

我們可能希望擴展 `for` 迴圈，使其也能用於非同步迭代器。

```rust
#[async]
for elem in iter { ... }
```

使用 `while let` 語法的困難之一是需要固定（pin）。獲取非同步迭代器所有權的 `for` 迴圈語法可以為你自動處理固定。

我們可能不希望在不同時啟用並行/並發處理的情況下，讓序列處理變得「太容易」，因為人們經常需要並行/並發處理。其中一個挑戰是並行處理不會自然地允許提前回傳和其他複雜的控制流。我們可以加入 `par_async_iter()` 方法，類似於 [Rayon](https://github.com/rayon-rs/rayon) 的 `par_iter()`。

設計此擴展超出本 RFC 的範圍。但今天可以使用程序宏（procedural macros）進行原型設計。

### 「借用」非同步迭代器

關於借用非同步迭代器（也稱為附著式非同步迭代器）已有大量討論。

#### 定義

[來源](https://smallcultfollowing.com/babysteps/blog/2019/12/10/async-interview-2-cramertj-part-2/#the-need-for-streaming-streams-and-iterators)


在**借用**非同步迭代器（也稱為「附著式」非同步迭代器）中，`AsyncIterator` 回傳的 `Item` 可能是從 `self` 借用的。它只能在 `self` 引用仍然有效時使用。

在**非借用**非同步迭代器（也稱為「分離式」非同步迭代器）中，`AsyncIterator` 回傳的 `Item` 與 `self` 是「分離的」。這意味著它可以獨立於 `self` 進行儲存和移動。

本 RFC 不涵蓋借用非同步迭代器的加入（透過本 RFC 實作的非同步迭代器均為非借用非同步迭代器）。借用非同步迭代器依賴[泛型關聯型別（Generic Associated Types）](https://rust-lang.github.io/rfcs/1598-generic_associated_types.html)，而該功能在本 RFC 撰寫時尚未穩定。

我們現在可以將 `AsyncIterator` 特徵加入標準函式庫，並延遲加入借用與非借用兩種非同步迭代器之間的區分。這樣做的優點是允許我們幾乎「原樣」從 `futures` 複製 `AsyncIterator` 特徵。

這樣做的缺點是，消費非同步迭代器的函式首先會被撰寫為與 `AsyncIterator` 配合，之後可能必須重寫以與 `LendingAsyncIterator` 配合。

#### 目前的 AsyncIterator 特徵

```rust
pub trait AsyncIterator {
    type Item;

    fn poll_next(self: Pin<&mut Self>, cx: &mut Context<'_>) -> Poll<Option<Self::Item>>;

    #[inline]
    fn size_hint(&self) -> (usize, Option<usize>) {
        (0, None)
    }
}
```

此特徵與 `Iterator` 一樣，始終將每個項目的所有權回傳給呼叫者。這提供了靈活性——例如能夠派生 future 以並行處理每個項目。

#### 潛在的借用 AsyncIterator 特徵

```rust
trait LendingAsyncIterator<'s> {
    type Item<'a> where 's: 'a;

    fn poll_next<'a>(
        self: Pin<&'a mut Self>,
        cx: &mut Context<'_>,
    ) -> Poll<Option<Self::Item<'a>>>;
}

impl<S> LendingAsyncIterator for S
where
    S: AsyncIterator,
{
    type Item<'_> = S::Item;

    fn poll_next<'s>(
        self: Pin<&'s mut Self>,
        cx: &mut Context<'_>,
    ) -> Poll<Option<Self::Item<'s>>> {
        AsyncIterator::poll_next(self, cx)
    }
}
```

這是一個「轉換」特徵，使得任何實作 `AsyncIterator` 的型別也能實作 `LendingAsyncIterator`。

此特徵涵蓋了重複使用內部緩衝區的情況。這對消費者而言靈活性較低，但效率可能更高。型別可以在需要重複使用內部緩衝區時實作 `LendingAsyncIterator`，在不需要時實作 `AsyncIterator`。兩者都有其存在的空間。

我們也需要為迭代器追求相同的設計——無論是透過加入兩個特徵還是一個帶有舊特徵「轉換」的新特徵。

這也引出了一個問題：我們是否應允許反向轉換——如果每個非借用非同步迭代器都能變成借用的，那麼_某些_借用非同步迭代器是否應能變成非借用的？

**一致性**

上述實作存在一個問題。以目前的 Rust 語言，我們無法乾淨地將 `impl AsyncIterator` 轉換為 `impl LendingAsyncIterator`，因為存在一致性衝突。

如果你有其他實作，例如：

```rust
impl<T> AsyncIterator for Box<T> where T: AsyncIterator
```

以及

```rust
impl<T> LendingAsyncIterator for Box<T> where T: LendingAsyncIterator
```

對於 `Box<impl AsyncIterator>` 存在一致性衝突，因此推測它將無法通過一致性規則。

[這裡提供了更多範例](https://play.rust-lang.org/?version=stable&mode=debug&edition=2018&gist=a667a7560f8dc97ab82a780e27dfc9eb)。

解決此問題需要明確的「包裝」步驟或某種語言擴展。

需要注意的是，這同樣適用於 `Iterator`，並非 `AsyncIterator` 特有的問題。

我們最終可能希望在 Rust 語言中提供超特徵（super trait）關係

```rust
trait AsyncIterator: LendingAsyncIterator
```

這將允許我們利用 `default impl`。

借用/非借用非同步迭代器的這些使用案例需要更多思考，這也是為何它超出本特定 RFC 範圍的部分原因。

### 生成器語法
[generator syntax]: #generator-syntax

未來，我們可能希望引入一種新形式的函式——在迭代器中使用 `gen fn`，在非同步程式碼中使用 `async gen fn`，可以包含 `yield` 陳述式。呼叫此類函式將為同步和非同步分別產出 `impl Iterator` 或 `impl AsyncIterator`。給定一個「附著式」或「借用式」非同步迭代器，生成器可以產出對區域變數的引用。給定一個「分離式」或「擁有式」非同步迭代器，生成器可以產出擁有的值或從呼叫者借用的值。

#### 在迭代器中

```rust
gen fn foo() -> Value {
    yield value;
}
```

解語法糖後，這將產生如下函式：

```rust
fn foo() -> impl Iterator<Item = Value>
```

#### 在非同步程式碼中

```rust
async gen fn foo() -> Value
```

解語法糖後將產生如下函式：

```rust
fn foo() -> impl AsyncIterator<Item = Value>
```

如果我們先引入 `-> impl AsyncIterator`，未來將必須允許 `LendingAsyncIterator`。此外，如果我們之後引入 `LendingAsyncIterator`，我們必須弄清楚如何無縫地將 `LendingAsyncIterator` 轉換為 `AsyncIterator`。

#### 迭代器生成器與非同步生成器的差異

我們希望 `AsyncIterator` 和 `Iterator` 盡可能類比地運作，包括與生成器搭配使用時。然而，在目前的設計中，兩者之間存在一些關鍵差異。

考慮 `Iterator` 的核心 `next` 方法：

```rust
pub trait Iterator {
    type Item;

    fn next(&mut self) -> Option<Self::Item>;
}
```

`Iterator` 的核心 `next` 方法不需要固定。為了讓 `gen fn` 與 `Iterator` 生態系配合運作，必須有某種初始固定步驟將其結果轉換為迭代器。這將比較棘手，因為除了裝箱之外，你無法回傳固定的值。

一般形式將是：

```rust
gen_fn().pin_somehow().adapter1().adapter2()
```

對於非同步迭代器，核心介面_是_固定的，因此固定發生在最後一刻。

一般形式將是：

```rust
async_gen_fn().adapter1().adapter2().pin_somehow()
```

像非同步迭代器那樣在最後固定，讓你能夠建立並回傳那些轉接器，然後在最後應用固定。這可能是更有效率的設定，並暗示為了擁有產生迭代器的 `gen fn`，我們需要潛在地禁止借用產出，或實作某種 `PinnedIterator` 特徵，可以通過固定「適配」為迭代器。

例如：

```rust
trait PinIterator {
    type Item;
}
impl<I: PinIterator, P: Deref<Target = I> + DerefMut> Iterator for Pin<P> {
    fn next(&mut self) -> Self::Item { self.as_mut().next() }
}

// 這很好..但會導致我們的組合子產生名稱解析歧義 😬
default impl<T: Iterator> PinIterator for T { .. }
```

固定也適用於 `AsyncRead`/`AsyncWrite` 的設計，目前即使沒有明確計畫使用生成器型語法來實作它們，也使用了 `Pin`。非同步化簽名目前被理解為：固定接收者 + context 參數 + 回傳 `Poll`。

`Iterator` 和 `AsyncIterator` 之間的另一個關鍵差異是，future 最終會被傳遞給某個執行器 API（如 `spawn`），該 API 期望 `'static` 的 future。為了實現這一點，future 包含所需的所有狀態，引用都是該狀態的內部引用。迭代器幾乎從不被消費它們的 API 要求是 `'static` 的。

固定確實有些令人困惑——非同步生成器需要固定而迭代器生成器不需要，使用者在使用非同步生成器時可能覺得自己在以不自然的方式撰寫程式碼。這需要在未來提案生成器時進一步討論。

#### 在 `gen fn` 中禁止自我借用生成器

另一個選項是讓 `gen fn` 回傳的生成器始終是 `Unpin` 的，這樣使用者就不必考慮固定問題，除非他們已經處於非同步上下文中。

本著實驗精神，boats 撰寫了 [propane] crate。此 crate 包含一個 `#[propane] fn`，它將函式簽名修改為回傳 `impl Iterator` 並允許你 `yield`。非非同步版本使用（僅限 nightly 的）生成器，這些生成器是非 `static` 的，禁止自我借用。換句話說，你不能在 `yield` 之間持有對堆疊上某物的引用。

這仍應允許在 `for` 迴圈內部產出，只要該 `for` 迴圈迭代的是借用的輸入，而不是堆疊框架擁有的東西。

[propane]: https://github.com/withoutboats/propane

進一步設計生成器函式超出本 RFC 的範圍。
