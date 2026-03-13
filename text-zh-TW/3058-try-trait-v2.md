> 本文為 [RFC 3058](https://rust-lang.github.io/rfcs/3058-try-trait-v2.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: try_trait_v2
- Start Date: 2020-12-12
- RFC PR: [rust-lang/rfcs#3058](https://github.com/rust-lang/rfcs/pull/3058)
- Rust Issue: [rust-lang/rust#84277](https://github.com/rust-lang/rust/issues/84277)

## 摘要
[summary]: #summary

以新的設計取代 [RFC #1859, `try_trait`](https://rust-lang.github.io/rfcs/1859-try-trait.html)，重新設計目前不穩定的 [`Try` 特徵](https://doc.rust-lang.org/nightly/std/ops/trait.Try.html)及 `?` 運算子的對應脫糖（desugaring）。

新設計支援所有*有意的*互相轉換（interconversion）。它提議移除*意外的*互相轉換，因為 crater 測試已證明這是可行的，但也包含了一個替代方案，可以在需要時作為低維護成本的版本機制來支援它們。

*這是[前瞻性的](#未來可能性)，以便與其他功能相容，例如 [`try {}`](https://doc.rust-lang.org/nightly/unstable-book/language-features/try-blocks.html) 區塊、[`yeet e`](https://twitter.com/josh_triplett/status/1248658754976927750) 運算式或 [`Iterator::try_find`](https://github.com/rust-lang/rust/issues/63178)，但這些功能的狀態**不會**受到本 RFC 的影響。*

## 動機
[motivation]: #motivation

前一個 RFC 的動機仍然適用（支援更多型別，以及受限制的互相轉換）。然而，自前一個 RFC 以來有了新的資訊，使人們希望採用不同的方法。

- 使用「error」（錯誤）術語對於該特徵的其他潛在實作來說並不合適。
- 前一個 RFC 控制互相轉換的機制被證明無效，因為型別推斷意味著人們會無意間進行轉換。
- `From` 是否應該成為_所有_型別的 `?` 脫糖的一部分，已不再明確。它既更加靈活——使推斷變得困難——又更加受限——尤其是在沒有特化（specialization）的情況下——而這並非總是所期望的。
- 追蹤 issue 中的一份[經驗報告](https://github.com/rust-lang/rust/issues/42327#issuecomment-366840247)提到，在常見情況下需要建立殘留型別是很煩人的。

本 RFC 提出一個_混合_上次考慮的兩個主要方案的解決方案。

- 如同_簡約主義_方法，本 RFC 提議一個無參數的特徵，帶有一個「ok」部分的_關聯_型別，使得 `?` 運算子對一個值產生的型別始終相同。
- 如同[_本質主義_方法](https://github.com/rust-lang/rfcs/blob/master/text/1859-try-trait.md#the-essentialist-approach)，本 RFC 提議一個帶有「error」部分的_泛型_參數的特徵，使得不同的型別可以被消費。

<!--
Why are we doing this? What use cases does it support? What is the expected outcome?
-->

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### `ops::ControlFlow` 型別

這是一個簡單的列舉：
```rust
enum ControlFlow<B, C = ()> {
    /// Exit the operation without running subsequent phases.
    Break(B),
    /// Move on to the next phase of the operation as normal.
    Continue(C),
}
```

它的用途是公開那些（如圖的遍歷或訪問者）你希望使用者能夠選擇是否提前退出的事物。使用列舉比單純使用 bool 更清楚——`false` 到底是什麼意思？——而且[允許攜帶一個值](https://github.com/rust-lang/rust/pull/78779#pullrequestreview-524885131)（如果需要的話）。

例如，你可以用它來公開一個簡單的樹中序遍歷，讓呼叫者在需要時提前退出：
```rust
impl<T> TreeNode<T> {
    fn traverse_inorder<B>(&self, mut f: impl FnMut(&T) -> ControlFlow<B>) -> ControlFlow<B> {
        if let Some(left) = &self.left {
            left.traverse_inorder(&mut f)?;
        }
        f(&self.value)?;
        if let Some(right) = &self.right {
            right.traverse_inorder(&mut f)?;
        }
        ControlFlow::Continue(())
    }
}
```
<!-- https://play.rust-lang.org/?version=nightly&mode=debug&edition=2018&gist=286ac85c43e5bf242b5431b4f6f63386 -->

現在，你*可以*用 `Result<(), B>` 來寫同樣的東西。但那會要求傳入的閉包使用 `Err(value)` 來提前退出遍歷，當退出是因為成功找到了正在尋找的值時，這可能造成認知上的不協調。使用 `ControlFlow::Break(value)` 可以避免這種偏見，就像 `loop` 中的 `break val` 本身並不意味著成功或失敗一樣。

### `Try` 特徵

`ops::Try` 特徵描述了一個型別在與 `?` 運算子一起使用時的行為，就像 `ops::Add` 特徵描述了與 `+` 運算子一起使用時的行為一樣。

其核心是，`?` 運算子是關於將一個型別拆分為它的兩個部分：

- *輸出*（output），將從 `?` 運算式回傳，程式會繼續使用它，以及
- *殘留*（residual），將回傳給呼叫端的程式碼，作為從正常流程中的提前退出。

（Oxford 對 residual 的定義是「在其他東西被減去或扣除之後剩餘的量」，因此在此使用。）

`Try` 特徵也有從其任一部分重建型別的功能。這在建立函式的最終回傳值時是必要的，無論是在 `?` 中還是在泛型於多個實作 `Try` 的型別的方法中。

以下是幾個實作 `Try` 的標準型別的快速概覽、它們對應的輸出和殘留型別，以及在它們之間轉換的函式。
（完整細節稍後會提供；目前的目標只是先獲得大致的概念。）

```text
+-------------+                             +-------------------+                          +-------------------+
| Try::Output |                             |      Try Type     |                          |   Try::Residual   |
+-------------+   Try::branch is Continue   +-------------------+   Try::branch is Break   +-------------------+
|      T      |  <------------------------  |   Result<T, E>    |  --------------------->  |   Result<!, E>    |
|      T      |                             |     Option<T>     |                          |     Option<!>     |
|      C      |  ------------------------>  | ControlFlow<B, C> |  <---------------------  | ControlFlow<B, !> |
+-------------+      Try::from_output       +-------------------+    Try::from_residual    +-------------------+
```

如果你之前用過 `?`-on-`Result`，那個輸出型別可能不令人意外。因為它是直接從運算子產出的，所以沒有太多選擇。

然而，殘留型別更為有趣。使用 `?` 的程式碼不會直接看到它們——它們的使用隱藏在脫糖中——所以有更多的可能性。那麼，為什麼我們要使用這些特定的殘留型別呢？

最重要的是，這為每個型別家族（`Result`、`Option`、`ControlFlow`）提供了各自*不同的*殘留型別。這避免了不同型別之間不受限制的*互相轉換*，即在同一個方法中任意混合它們的能力。例如，就像前面遍歷的範例一樣，僅僅因為 `ControlFlow::Break` 也是一個提前退出，並不意味著它應該被允許被視為 `Result::Err`——它在概念上可能是一個成功。所以透過給 `ControlFlow<X, _>` 和 `Result<_, X>` 不同的殘留型別，在回傳 `Result` 的方法中對 `ControlFlow` 使用 `?` 運算子就會成為一個編譯錯誤，反之亦然。（也有方法可以在特定的型別對之間允許所需的互相轉換。）

> 🏗️ 給熟悉前一個 RFC 的讀者的說明 🏗️
>
> 這是最關鍵的語意差異。結構上，這個特徵的定義與前一個非常相似——仍然有一個方法將型別拆分為兩個關聯型別之間的辨別聯合，以及從它們重建的建構子。但透過在殘留型別中保留「result-ness」或「option-ness」，它提供了以前不可能的額外互相轉換控制。除此之外的變更相對較小，通常是為了配合這一點的重新排列或為了改變特徵中使用的詞彙的重新命名。

使用 `!` 只是建立那些殘留型別的一種方便且高效的方式。對使用者來說也很好，不需要理解額外的型別。就是同樣的「它不可能是那個」模式，這也在 `TryFrom` 中使用，例如 `i32::try_from(10_u8)` 產生 `Result<i32, !>`，因為這是一個加寬轉換，不可能失敗。注意這裡的 `!` 沒有什麼特殊之處——任何無人居住的 `enum` 都可以正常運作。


### 錯誤轉換如何運作

[The Book 提到的](https://doc.rust-lang.org/stable/book/ch09-02-recoverable-errors-with-result.html#a-shortcut-for-propagating-errors-the--operator)一件事是，`?` 中的錯誤值會呼叫 `From::from`，以從一種錯誤型別轉換為另一種。

前一節實際上對你撒了一點小謊：涉及的特徵有*兩個*，而不僅僅是一個。`from_residual` 方法在 `FromResidual` 上，它是泛型的，以便 `Result` 的實作可以添加額外的轉換。具體來說，該特徵如下所示：

```rust
trait FromResidual<Residual = <Self as Try>::Residual> {
    fn from_residual(r: Residual) -> Self;
}
```

在我們展示程式碼的同時，以下是 `Try` 特徵的確切定義：

```rust
trait Try: FromResidual {
    type Output;
    type Residual;
    fn branch(self) -> ControlFlow<Self::Residual, Self::Output>;
    fn from_output(o: Self::Output) -> Self;
}
```

它是一個超特徵這件事讓我不覺得那個小謊有什麼不好：每個 `T: Try` *總是*有一個從 `T::Residual` 到 `T` 的 `from_residual` 函式。只是有些型別可能提供更多。

以下是 `Result` 如何實作 `FromResidual` 來進行錯誤轉換的：
```rust
impl<T, E, F: From<E>> FromResidual<Result<!, E>> for Result<T, F> {
    fn from_residual(x: Result<!, E>) -> Self {
        match x {
            Err(e) => Err(From::from(e)),
        }
    }
}
```

但 `Option` 不需要做任何花俏的事，所以只有一個簡單的實作，利用了預設參數：

```rust
impl<T> FromResidual for Option<T> {
    fn from_residual(x: Self::Residual) -> Self {
        match x {
            None => None,
        }
    }
}
```

在你自己的型別中，由你決定多少自由度是適當的。你甚至可以透過定義從其他家族的殘留型別的實作來啟用互相轉換。但只支援你自己的一個殘留型別也是可以的。

> 🏗️ 給熟悉前一個 RFC 的讀者的說明 🏗️
>
> 這是另一個顯著的差異：`From::from` 由特徵實作決定，而不是脫糖的一部分。


### 為非泛型型別實作 `Try`

標準函式庫中的範例都是泛型的，所以它們是很好的泛型範例，但非泛型的實作也是可能的。

假設我們正在將一些 C 程式碼遷移到 Rust，它仍然使用常見的「零表示成功；非零表示錯誤」的模式。也許我們使用這樣一個簡單的型別來保持 ABI 相容性：
```rust
#[derive(Debug, Copy, Clone, Eq, PartialEq)]
#[repr(transparent)]
pub struct ResultCode(pub i32);
impl ResultCode {
    const SUCCESS: Self = ResultCode(0);
}
```

我們可以為該型別實作 `Try`，在不改變錯誤模型的情況下簡化程式碼。

首先，我們需要一個殘留型別。我們可以讓它成為一個簡單的新型別（newtype），而且方便的是，有一個型別正好具有這個值不能持有的 niche。這只在脫糖中使用，所以我們可以讓它保持不透明——除了我們自己，沒有人需要建立或檢查它。
```rust
use std::num::NonZeroI32;
pub struct ResultCodeResidual(NonZeroI32);
```

有了它，實作這些特徵就很直接了。`NonZeroI32` 的建構子甚至正好在 `Try::branch` 中做了我們需要的檢查：
```rust
impl Try for ResultCode {
    type Output = ();
    type Residual = ResultCodeResidual;
    fn branch(self) -> ControlFlow<Self::Residual> {
        match NonZeroI32::new(self.0) {
            Some(r) => ControlFlow::Break(ResultCodeResidual(r)),
            None => ControlFlow::Continue(()),
        }
    }
    fn from_output((): ()) -> Self {
        ResultCode::SUCCESS
    }
}

impl FromResidual for ResultCode {
    fn from_residual(r: ResultCodeResidual) -> Self {
        ResultCode(r.0.into())
    }
}
```

附帶一提：作為一個好處，在殘留中使用 `NonZero` 型別意味著 `<ResultCode as Try>::branch` 在當前 nightly 上[編譯為一個 nop](https://rust.godbolt.org/z/GxeYax)。感謝列舉佈局最佳化！

這對於保持其他尚未遷移的 C 程式碼所期望的介面來說都很好，如果我們想的話甚至可以在 `no_std` 下運作。但同時，讓其他使用它的 *Rust* 程式碼可以選擇將東西轉換為帶有更詳細錯誤的 `Result` 也可能很好。

為了說明目的，我們將使用這個錯誤型別：
```rust
#[derive(Debug, Clone)]
pub struct FancyError(String);
```

（一個真正的錯誤型別可能會更複雜且有更好的名稱，但這對我們這裡的需要來說足夠了——它更大且需要非核心的東西才能運作。）

我們可以透過以下的實作允許在回傳 `Result` 的方法中對 `ResultCode` 使用 `?`：
```rust
impl<T, E: From<FancyError>> FromResidual<ResultCodeResidual> for Result<T, E> {
    fn from_residual(r: ResultCodeResidual) -> Self {
        Err(FancyError(format!("Something fancy about {} at {:?}", r.0, std::time::SystemTime::now())).into())
    }
}
```

*本節中不同錯誤策略之間的拆分受 [`windows-rs`](https://github.com/microsoft/windows-rs) 啟發，它同時擁有 [`ErrorCode`](https://microsoft.github.io/windows-docs-rs/doc/bindings/windows/struct.ErrorCode.html)——一個 `u32` 的簡單新型別——和 [`Error`](https://microsoft.github.io/windows-docs-rs/doc/bindings/windows/struct.Error.html)——一個更豐富的型別，可以捕獲堆疊追蹤、具有 `Error` 特徵實作，並可以攜帶額外的除錯資訊——其中前者可以轉換為後者。*


### 在泛型程式碼中使用這些特徵

`Iterator::try_fold` 已經穩定可呼叫（但尚不能實作）一段時間了。為了說明本 RFC 中特徵的流程，讓我們實作我們自己的版本。

作為提醒，一個不會失敗的 fold 版本大致如下：
```rust
fn simple_fold<A, T>(
    iter: impl Iterator<Item = T>,
    mut accum: A,
    mut f: impl FnMut(A, T) -> A,
) -> A {
    for x in iter {
        accum = f(accum, x);
    }
    accum
}
```

所以不是讓 `f` 只回傳一個 `A`，我們需要它回傳某個在「不短路」路徑中產生 `A` 的其他型別。方便的是，那也是我們需要從函式回傳的型別。

讓我們為那個型別添加一個新的泛型參數 `R`，並將它限定為我們想要的輸出型別：
```rust
fn simple_try_fold_1<A, T, R: Try<Output = A>>(
    iter: impl Iterator<Item = T>,
    mut accum: A,
    mut f: impl FnMut(A, T) -> R,
) -> R {
    todo!()
}
```

`Try` 也是我們需要的特徵，用來從 `f` 的回傳值取得更新後的累加器，以及在我們成功遍歷整個迭代器後回傳結果：
```rust
fn simple_try_fold_2<A, T, R: Try<Output = A>>(
    iter: impl Iterator<Item = T>,
    mut accum: A,
    mut f: impl FnMut(A, T) -> R,
) -> R {
    for x in iter {
        let cf = f(accum, x).branch();
        match cf {
            ControlFlow::Continue(a) => accum = a,
            ControlFlow::Break(_) => todo!(),
        }
    }
    R::from_output(accum)
}
```

我們還需要 `FromResidual::from_residual` 將殘留轉回原始型別。但因為它是 `Try` 的超特徵，我們不需要在約束中提及它。所有實作 `Try` 的型別都可以從它們對應的殘留重建，所以我們直接呼叫它：
```rust
pub fn simple_try_fold_3<A, T, R: Try<Output = A>>(
    iter: impl Iterator<Item = T>,
    mut accum: A,
    mut f: impl FnMut(A, T) -> R,
) -> R {
    for x in iter {
        let cf = f(accum, x).branch();
        match cf {
            ControlFlow::Continue(a) => accum = a,
            ControlFlow::Break(r) => return R::from_residual(r),
        }
    }
    R::from_output(accum)
}
```

但這個「呼叫 `branch`，然後 `match` 它，如果是 `Break` 就 `return`」正是 `?` 運算子內部發生的事情。所以與其手動做這一切，我們可以直接使用 `?`：
```rust
fn simple_try_fold<A, T, R: Try<Output = A>>(
    iter: impl Iterator<Item = T>,
    mut accum: A,
    mut f: impl FnMut(A, T) -> R,
) -> R {
    for x in iter {
        accum = f(accum, x)?;
    }
    R::from_output(accum)
}
```


<!--
Explain the proposal as if it was already included in the language and you were teaching it to another Rust programmer. That generally means:

- Introducing new named concepts.
- Explaining the feature largely in terms of examples.
- Explaining how Rust programmers should *think* about the feature, and how it should impact the way they use Rust. It should explain the impact as concretely as possible.
- If applicable, provide sample error messages, deprecation warnings, or migration guidance.
- If applicable, describe the differences between teaching this to existing Rust programmers and new Rust programmers.

For implementation-oriented RFCs (e.g. for compiler internals), this section should focus on how compiler contributors should think about the change, and give examples of its concrete impact. For policy RFCs, this section should provide an example-driven introduction to the policy, and explain its impact in concrete terms.
-->

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### `ops::ControlFlow`

```rust
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ControlFlow<B, C = ()> {
    /// Exit the operation without running subsequent phases.
    Break(B),
    /// Move on to the next phase of the operation as normal.
    Continue(C),
}
```

### 特徵

```rust
pub trait Try: FromResidual {
    /// The type of the value consumed or produced when not short-circuiting.
    type Output;

    /// A type that "colours" the short-circuit value so it can stay associated
    /// with the type constructor from which it came.
    type Residual;

    /// Used in `try{}` blocks to wrap the result of the block.
    fn from_output(x: Self::Output) -> Self;

    /// Determine whether to short-circuit (by returning `ControlFlow::Break`)
    /// or continue executing (by returning `ControlFlow::Continue`).
    fn branch(self) -> ControlFlow<Self::Residual, Self::Output>;
}

pub trait FromResidual<Residual = <Self as Try>::Residual> {
    /// Recreate the type implementing `Try` from a related residual
    fn from_residual(x: Residual) -> Self;
}
```

### 預期的規則

放入什麼就取出什麼：
- `<T as Try>::from_output(x).branch()` ⇒ `ControlFlow::Continue(x)`（即 `try { x }?` ⇒ `x`）
- `<T as Try>::from_residual(x).branch()` ⇒ `ControlFlow::Break(x)`（可能類似於 `try { yeet e }` ⇒ `Err(e)`，見未來可能性）

你可以重建你拆分的東西：
- `match x.branch() { ControlFlow::Break(r) => Try::from_residual(r), ControlFlow::Continue(v) => Try::from_output(v) }` ⇒ `x`（即 `try { x? }` ⇒ `x`）

### `?` 的脫糖

之前 `x?` 的脫糖是

```rust
match Try::into_result(x) {
    Ok(v) => v,
    Err(e) => return Try::from_error(From::from(e)),
}
```

新的脫糖非常類似：

```rust
match Try::branch(x) {
    ControlFlow::Continue(v) => v,
    ControlFlow::Break(r) => return FromResidual::from_residual(r),
}
```

關鍵差異在於轉換（例如 `From::from`）留給實作決定，而不是強制寫在脫糖中。

### 標準實作

#### `Result`

```rust
impl<T, E> ops::Try for Result<T, E> {
    type Output = T;
    type Residual = Result<!, E>;

    #[inline]
    fn from_output(c: T) -> Self {
        Ok(c)
    }

    #[inline]
    fn branch(self) -> ControlFlow<Self::Residual, T> {
        match self {
            Ok(c) => ControlFlow::Continue(c),
            Err(e) => ControlFlow::Break(Err(e)),
        }
    }
}

impl<T, E, F: From<E>> ops::FromResidual<Result<!, E>> for Result<T, F> {
    fn from_residual(x: Result<!, E>) -> Self {
        match x {
            Err(e) => Err(From::from(e)),
        }
    }
}
```

#### `Option`

```rust
impl<T> ops::Try for Option<T> {
    type Output = T;
    type Residual = Option<!>;

    #[inline]
    fn from_output(c: T) -> Self {
        Some(c)
    }

    #[inline]
    fn branch(self) -> ControlFlow<Self::Residual, T> {
        match self {
            Some(c) => ControlFlow::Continue(c),
            None => ControlFlow::Break(None),
        }
    }
}

impl<T> ops::FromResidual for Option<T> {
    fn from_residual(x: <Self as ops::Try>::Residual) -> Self {
        match x {
            None => None,
        }
    }
}
```

#### `Poll`

這些重用了 `Result` 的殘留型別，因此 `Poll` 和 `Result` 之間的互相轉換不需要額外的 `FromResidual` 實作就可以允許。

```rust
impl<T, E> ops::Try for Poll<Result<T, E>> {
    type Output = Poll<T>;
    type Residual = <Result<T, E> as ops::Try>::Residual;

    fn from_output(c: Self::Output) -> Self {
        c.map(Ok)
    }

    fn branch(self) -> ControlFlow<Self::Residual, Self::Output> {
        match self {
            Poll::Ready(Ok(x)) => ControlFlow::Continue(Poll::Ready(x)),
            Poll::Ready(Err(e)) => ControlFlow::Break(Err(e)),
            Poll::Pending => ControlFlow::Continue(Poll::Pending),
        }
    }
}

impl<T, E, F: From<E>> ops::FromResidual<Result<!, E>> for Poll<Result<T, F>> {
    fn from_residual(x: Result<!, E>) -> Self {
        match x {
            Err(e) => Poll::Ready(Err(From::from(e))),
        }
    }
}
```

```rust
impl<T, E> ops::Try for Poll<Option<Result<T, E>>> {
    type Output = Poll<Option<T>>;
    type Residual = <Result<T, E> as ops::Try>::Residual;

    fn from_output(c: Self::Output) -> Self {
        c.map(|x| x.map(Ok))
    }

    fn branch(self) -> ControlFlow<Self::Residual, Self::Output> {
        match self {
            Poll::Ready(Some(Ok(x))) => ControlFlow::Continue(Poll::Ready(Some(x))),
            Poll::Ready(Some(Err(e))) => ControlFlow::Break(Err(e)),
            Poll::Ready(None) => ControlFlow::Continue(Poll::Ready(None)),
            Poll::Pending => ControlFlow::Continue(Poll::Pending),
        }
    }
}

impl<T, E, F: From<E>> ops::FromResidual<Result<!, E>> for Poll<Option<Result<T, F>>> {
    fn from_residual(x: Result<!, E>) -> Self {
        match x {
            Err(e) => Poll::Ready(Some(Err(From::from(e)))),
        }
    }
}
```

#### `ControlFlow`

```rust
impl<B, C> ops::Try for ControlFlow<B, C> {
    type Output = C;
    type Residual = ControlFlow<B, !>;

    fn from_output(c: C) -> Self {
        ControlFlow::Continue(c)
    }

    fn branch(self) -> ControlFlow<Self::Residual, C> {
        match self {
            ControlFlow::Continue(c) => ControlFlow::Continue(c),
            ControlFlow::Break(b) => ControlFlow::Break(ControlFlow::Break(b)),
        }
    }
}

impl<B, C> ops::FromResidual for ControlFlow<B, C> {
    fn from_residual(x: <Self as ops::Try>::Residual) -> Self {
        match x {
            ControlFlow::Break(r) => ControlFlow::Break(r),
        }
    }
}
```

### 在 `Iterator` 中的使用

`try_fold` 的預設實作已經只使用 `?` 和 `try{}`，所以不會改變。唯一的差異是約束中關聯型別的名稱：
```rust
fn try_fold<B, F, R>(&mut self, init: B, mut f: F) -> R
where
    Self: Sized,
    F: FnMut(B, Self::Item) -> R,
    R: Try<Output = B>,
{
    let mut accum = init;
    while let Some(x) = self.next() {
        accum = f(accum, x)?;
    }
    try { accum }
}
```

<!--
This is the technical portion of the RFC. Explain the design in sufficient detail that:

- Its interaction with other features is clear.
- It is reasonably clear how the feature would be implemented.
- Corner cases are dissected by example.

The section should return to the examples given in the previous section, and explain more fully how the detailed proposal makes those examples work.
-->

## 缺點
[drawbacks]: #drawbacks

- 雖然這處理了一個已知的意外穩定化，但可能存在其他未知的因素會使這在滿足 Rust 嚴格的穩定性保證的同時無法實現。
- 與上次考慮的兩個替代方案相比，這種方法的額外複雜性可能不值得。
- 這是該領域的第四次設計嘗試，所以它也可能不是正確的。
- 與所有可重載的運算子一樣，使用者可能會用它來做一些奇怪的事情。
- 在需要大量互相轉換的情況下，這需要更多的實作。
- 將 `From::from` 從脫糖移到實作中意味著那些確實需要它的實作更加複雜。

<!--
Why should we *not* do this?
-->

## 理由和替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為什麼 `ControlFlow` 值得引入

前一個 RFC 討論了擁有這樣一個型別，但最終決定為脫糖定義一個新型別不值得，而只使用了 `Result`。

本 RFC 使用了一個新型別，因為已經有一個[存在於 nightly 中](https://doc.rust-lang.org/nightly/std/ops/enum.ControlFlow.html)，在 [`control_flow_enum` 功能閘門](https://github.com/rust-lang/rust/issues/75744)下。它正在[函式庫](https://github.com/rust-lang/rust/blob/fd34606ddf02d1e9364e459b373a6ad665c3d8a4/library/core/src/iter/traits/iterator.rs#L2239-L2252)和[編譯器](https://github.com/rust-lang/rust/blob/c609b2eaf323186a1167ec1a9ffa69a7d4a5b1b9/compiler/rustc_middle/src/ty/fold.rs#L184-L206)中使用，證明它在脫糖之外也有用處，所以脫糖也可以使用它以增加清晰度。也有[生態系統的變更在等待類似的東西](https://github.com/rust-itertools/itertools/issues/469#issuecomment-677729589)，所以這不僅僅是編譯器內部的需要。

### `ControlFlow` 的方法

在 nightly 上有[各種方法](https://doc.rust-lang.org/nightly/std/ops/enum.ControlFlow.html#implementations)可用於 `ControlFlow`。然而，特徵的穩定化不需要它們中的任何一個，所以它們被排除在本 RFC 之外。它們可以在之後由 libs 團隊考慮。

如果需要的話，有一組基本的簡單方法可以被包含進來：
```rust
impl<B, C> ControlFlow<B, C> {
    fn is_break(&self) -> bool;
    fn is_continue(&self) -> bool;
    fn break_value(self) -> Option<B>;
    fn continue_value(self) -> Option<C>;
}
```

### `ControlFlow` 的特徵

`ControlFlow` 在行為明顯的地方派生了各種特徵。然而，它沒有派生 `PartialOrd`/`Ord`。它們被排除了，因為不清楚在變體之間哪種順序（如果有的話）是有意義的。

對於 `Option`，`None < Some(_)`，但對於 `Result`，`Ok(_) < Err(_)`。因此 `ControlFlow` 沒有一個與兩種型別的同構都一致的定義。

不實作它也讓我們可以自由地更改定義中變體的順序，以防這樣做可以讓我們最佳化 `?` 運算子。（對於類似的先前實驗，見 [PR #49499](https://github.com/rust-lang/rust/pull/49499)。）

### `ControlFlow` 變體的命名

這些變體被賦予這些名稱，是因為當用於 `Iterator::try_fold` 或 `Iterator::try_for_each` 時，它們與對應的關鍵字具有相同的用途。

<!-- https://play.rust-lang.org/?version=nightly&mode=debug&edition=2018&gist=f10bc2eab9db91273601c9e806989f7e -->
例如，這個（確實有些刻意的）迴圈
```rust
let mut sum = 0;
for x in iter {
    if x % 2 == 0 { continue }
    sum += x;
    if sum > 100 { break }
    continue
}
```
可以寫成
```rust
let mut sum = 0;
iter.try_for_each(|x| {
    if x % 2 == 0 { return ControlFlow::Continue(()) }
    sum += x;
    if sum > 100 { return ControlFlow::Break(()) }
    ControlFlow::Continue(())
});
```
（當然，一般不會在 `for` 迴圈的結尾使用 `continue` 關鍵字，但我在這裡包含它是為了強調，即使是區塊最後的運算式 `ControlFlow::Continue(())` 最終也像關鍵字一樣運作。）

### 為什麼 `ControlFlow` 有 `C = ()`

最終成為 `ControlFlow` 的型別最初在 2017 年作為[僅供內部使用的型別 `LoopState`](https://github.com/rust-lang/rust/commit/b32267f2c1344d37c4aa30eccd5a9ab77642b3e6#diff-6f95fa6b66f447d11bb7507f832027237ee240310c159c74495a2363c82e76d7R357-R376) 被加入，用於使 `Iterator` 中的一些預設實作更易讀。它沒有型別參數預設值。

2020 年的 [Issue #75744](https://github.com/rust-lang/rust/issues/75744) 開始了將其公開的過程，源自於一個[觀察](https://github.com/rust-itertools/itertools/issues/469)：`Iterator::try_fold` 不是已棄用的 `Itertools::fold_while` 的好替代品，因為使用 `Err` 來表示概念上的成功使得程式碼難以閱讀。

編譯器實際上當時在 `librustc_data_structures` 中有[自己版本的型別](https://github.com/rust-lang/rust/blob/515c9fa505e18a65d7f61bc3e9eb833b79a68618/src/librustc_data_structures/graph/iterate/mod.rs#L91-L94)：
```rust
pub enum ControlFlow<T> {
    Break(T),
    Continue,
}
```

編譯器被遷移到新公開的型別，這啟發了 [MCP#374](https://github.com/rust-lang/compiler-team/issues/374) 的建立，即 TypeVisitor: use ops::ControlFlow instead of bool。那次的經驗導致在 [PR#76614](https://github.com/rust-lang/rust/pull/76614) 中翻轉了型別參數——這也幫助了 `Iterator` 中的原始使用情境，像 `find` 的預設實作也需要 `C = ()`。這些成功促成了 [MCP#383](https://github.com/rust-lang/compiler-team/issues/383)，即 TypeVisitor: do not hard-code a `ControlFlow<()>` result，讓訪問者使用 `ControlFlow<Self::BreakTy>`。

作為 `C = ()` 特別常見的額外軼事，[Hytak 在 Discord 上提到以下內容](https://discord.com/channels/530598289813536771/530603542138847242/807920021728264193)，回應看到本 RFC 的草稿：

> i didn't read your proposal in depth, but this reminds me of a recursive search function i experimented with a few days ago. It used a Result type as output, where Err(value) meant that it found the value and Ok(()) meant that it didn't find the value. That way i could use the `?` to exit early

所以當思考 `ControlFlow` 時，通常最好不要把它想成 `Result`，而是想成一個短路另一個變體的 `Option`。雖然它*可以*傳遞一個 `Continue` 值，但在實踐中這似乎是相當不常見的用法。

### 這在上次被考慮過嗎？

有趣的是，RFC #1859 的一個[早期版本](https://github.com/rust-lang/rfcs/blob/f89568b1fe5db4d01c4668e0d334d4a5abb023d8/text/0000-try-trait.md#using-an-associated-type-for-the-success-value)_確實_提到了一個雙特徵的解決方案，像這裡一樣拆分「ok 的關聯型別」和「error 的泛型型別」。它不再出現在合併的版本中。推測起來，它可能因為人們認為僅為關聯型別增加一個額外特徵不值得而不受歡迎。

然而，目前對解決方案的期望比當時那個版本 RFC 中包含的要求更多。值得注意的是，穩定的 `Iterator::try_fold` 方法依賴於能夠從累加器建立 `Try` 型別。在帶有關聯型別的特徵上包含這樣一個建構子有助於使那個獨立的特徵提供價值。

此外，ok-wrapping 在 [#70941](https://github.com/rust-lang/rust/issues/70941) 中被決定，它需要這樣一個建構子，使其變得[「更具吸引力」](https://github.com/rust-lang/rust/issues/42327#issuecomment-379882998)。

### 為什麼不把輸出設為泛型型別？

讓型別資訊可以雙向流過 `?` 是有幫助的。

- 在正向方向，不需要上下文型別意味著 `println!("{}", x?)` 可以運作，而不需要型別標註。（`?` 對同一型別總是產生相同型別也更少令人困惑。）
- 在反向方向，它允許像 `let x: i32 = s.parse()?;` 這樣的程式碼從標註推斷請求的型別，而不需要再次指定。

類似的情境也存在於 `try` 中，儘管它們尚未穩定：

- `let y: anyhow::Result<_> = try { x };` 不需要重複 `x` 的型別。
- `let x: i16 = { 4 };` 對不會失敗的程式碼有效，所以為了一致性，`let x: anyhow::Result<i16> = try { 4 };` 也應該有效（而不是將字面量預設為 `i32` 然後失敗）。

### 為什麼 `FromResidual` 接受泛型型別？

最簡單的情況是，已經穩定的錯誤轉換需要在脫糖的錯誤路徑中_某處_有一個泛型。在 RFC #1859 的實作中，那個泛型來自於脫糖中使用 `From::from`。

然而，在嘗試將 `Try` 用於「提前退出是一個錯誤」以外的情境中的更多經驗表明，*強制*將此用於所有東西是不適當的。例如，`ControlFlow` 寧願不要它，原因與 `return` 和 `break`-from-`loop` 不隱式呼叫它相同。`Option` 可能不在乎，因為它只會被應用於 `None`⇒`None`，但這並不算是一個熱情的認可。

但即使對於錯誤路徑，強制 `From` 也會造成問題，特別是因為它的 identity impl。例如，[`anyhow`](https://lib.rs/crates/anyhow) 的 `Error` 型別沒有實作 `std::error::Error`，因為那會阻止它從任何 `E: std::error::Error` 型別進行 `From` 轉換。libs 下的[錯誤處理專案小組](https://blog.rust-lang.org/inside-rust/2020/09/18/error-handling-wg-announcement.html)已經使用實作本 RFC 的原型工具鏈進行了實驗，並對擺脫這個限制後可能出現的可能性[感到興奮](https://rust-lang.zulipchat.com/#narrow/stream/257204-project-error-handling/topic/separating.20From.3CE.3A.20Error.3E.20from.20Box.3Cdyn.20Error.3E)：

> my mind is exploding, the possibility of all error types implementing error the way they actually should has such massive implications for the rest of the error reporting stuff we've been working on

作為額外好處，將轉換（如果有的話）移入 `FromResidual` 實作可能實際上會加速編譯器——更簡單的脫糖意味著產生更少的 HIR，因此之後的所有工作都更少（至少到 LLVM 最佳化之前）。`serde` crate 有[自己的巨集](https://github.com/serde-rs/serde/blob/b0c99ed761d638f2ca2f0437522e6c35ad254d93/serde_derive/src/try.rs#L3-L6)用於錯誤傳播，它省略了 `From` 轉換，因為他們看到了「顯著的改進」。

### 為什麼不合併 `Try` 和 `FromResidual`？

本 RFC 將它們視為概念上相同的特徵——這裡沒有提議實作 `FromResidual<_>` 而不同時實作 `Try` 的型別——所以人們可能會想為什麼不把它們合併成一個 `Try<R>`。畢竟，這似乎可以消除關聯型別和泛型型別之間的重複，類似於
```rust
trait Try<Residual> {
    type Output;
    fn branch(self) -> ControlFlow<Residual, Self::Output>;
    fn from_residual(r: Residual) -> Self;
    fn from_output(x: Self::Output) -> Self;
}
```

然而，這在技術上給了太多自由。看看錯誤傳播的情況，它最終會呼叫 `Try<?R1>::branch` 和 `Try<?R2>::from_residual`。對於 `Result` 的實作，其中那些推斷變數通過 `From` 傳遞，沒有辦法選擇它們應該是什麼，類似於 `.into().into()` 無法編譯。即使在脫糖之外，這也會使 `Try::from_output(x)` 不再有效，因為編譯器會（正確地）堅持要求指定所需的殘留型別。

而且即使對人類來說，這種自由也不一定有幫助。雖然任何特徵都可以被奇怪地實作，但 RFC #1859 中一個好的部分（本 RFC 希望保留的）是，不需要知道上下文資訊就能理解 `?` 產出什麼。而任何將 `branch` 放在泛型特徵上的設計都意味著 `?` 可能根據那個泛型型別參數回傳不同的東西——除非關聯型別被拆分到一個單獨的特徵中，但那只是重新開啟了「為什麼它們是不同的特徵」的對話，而沒有解決其他問題。

### `?` 相關特徵和關聯型別的命名

本 RFC 引入了*殘留*概念，因為在指南部分有一個名稱來討論是有幫助的。（一個早期版本可能不夠清楚，部分原因可能是不命名就很難討論某個東西。）但 `fn branch(self) -> ControlFlow<Self::Residual, Self::Output>` 的 API 不一定是顯而易見的。

一個不同的方案可能對人們更清楚。例如，透過使用 `fn branch(self) -> ControlFlow<Self::Break, Self::Continue>` 來匹配變體名稱有一些優雅之處。或者可能有更具描述性的名稱，如 `KeepGoing`/`ShortCircuit`。

作為草圖，其中一個替代方案可能看起來像這樣：
```rust
trait Try: FromBreak {
    type Break;
    type Continue;
    fn branch(self) -> ControlFlow<Self::Break, Self::Continue>;
    fn from_continue(c: Self::Continue) -> Self;
}
trait FromBreak<B = <Self as Try>::Break> {
    fn from_break(b: B) -> Self;
}
```

然而，「無聊的」`Output` 名稱確實有一個優勢，就是不需要記住一個特殊的名稱，因為它與其他運算子特徵相同。（作為先例，即使有人可能會認為 `Add::Sum` 或 `Div::Quotient` 在某種意義上更「正確」，它們仍是 `Add::Output` 和 `Div::Output`。）

> ℹ 根據 T-libs 的回饋，這作為 RFC 的未解決問題，留待在 nightly 中解決。

### 進一步拆分 `Try`

本 RFC 鼓勵整體地看待 `Try` 型別，視其為支援所有三個核心操作的東西，並期望它們之間有規則。

這不一定是應該走的方向。它可能不同，就像沒有保證 `Add` 和 `AddAssign` 一致運作，也沒有保證 `Add` 和 `Sub` 互為逆運算一樣。

值得注意的是，本提案在同一個特徵上同時有一個*引入*規則（`Try::from_output`）和一個*消除*規則（`Try::branch`），在 [Gentzen 意義](https://en.wikipedia.org/wiki/Natural_deduction#Introduction_and_elimination)上。這意味著實作者需要同時支援兩者，這可能會限制可以使用 `?`（以及 `try` 和 `yeet`）的型別集合。

這裡一個未知的問題是，這對任何 FFI 情境是否重要。通常錯誤 API 成對出現（如 Win32 的 [`GetLastError`](https://docs.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-getlasterror) 和 [`SetLastError`](https://docs.microsoft.com/en-us/windows/win32/api/errhandlingapi/nf-errhandlingapi-setlasterror)），但有些函式庫可能只發出它們而不允許更新為自訂值。目前不清楚這樣的東西是否會想要在某個 ZST 上公開為 `?`（因此需要拆分特徵才能運作），還是將這些東西載入到支援 `?` 的型別中就足夠了，在那裡支援 `from_residual` 會很簡單。

在純 Rust 中，人們也可以想像允許*引入*規則但不允許*消除*規則可能有趣的型別。使用 `try` 區塊，人們可能可以有類似這樣的東西
```rust
let _: IgnoreAllErrors = try {
    foo()?;
    bar()?;
    qux()?;
};
```
透過允許從任何 `Result<_, _>::Residual` 進行 `from_residual`，以及從 `()` 進行 `from_output` 來運作。在這樣的型別上，允許對結果使用 `?` 並沒有真正的*用處*，但同時提供它也不是什麼負擔。

目前提案中的拆分，雖然是出於其他原因，但允許一個小版本的這種做法：可以添加像 `impl FromResidual<Result<!, !>> for ()` 這樣的實作，這將允許像 `u64::try_from(123_u16)?` 這樣的程式碼即使在回傳 unit 的方法中也能運作。然而，這有許多問題，例如只支援 `-> ()` 而不支援像 `-> i32` 這樣的其他東西（人們可能也期望它能運作），而且如果沒有某種形式的特化，它不能是一個泛型實作，因為它會與 `Result` 上所需的實作衝突。即使它確實有效，也不清楚在這裡允許 `?` 是否是最清楚的選項——其他選項[如 `Result<T, !>` 上的 `always_ok` 方法](https://github.com/rust-lang/rfcs/issues/1723)可能更好。

這種靈活性的另一個缺點是特徵的結構會更加複雜。

最簡單的拆分方式是將每個方法移到自己的特徵中，
```rust
trait Branch {
    type Output;
    type Residual;
    fn branch(self) -> ControlFlow<Self::Residual, Self::Output>;
}
trait FromOutput {
    type Output;
    fn from_output(x: Self::Output) -> Self;
}
trait FromResidual<R> {
    fn from_residual(x: R) -> Self;
}
```
但這失去了一個所需的性質，即對於*同時*實作兩者的型別，由 `?` 回傳的和由 `try` 期望的型別是匹配的。

修復這個問題的一種方式是為那個關聯型別添加另一個特徵，也許是這樣的
```rust
trait TryBase {
    type Output;
}
trait Branch: TryBase {
    type Residual;
    fn branch(self) -> ControlFlow<Self::Residual, Self::Output>;
}
trait FromOutput: TryBase {
    fn from_output(x: Self::Output) -> Self;
}
trait FromResidual<R> {
    fn from_residual(x: R) -> Self;
}

```

但這仍然失去了簡單情況（如 `try_fold`）中使用較簡單的 `R: Try` 約束的簡潔性。（而且事實上，所有允許型別獨立選擇它們的設計都有這個問題。）這可能意味著也需要添加另一個項目，一個特徵別名來以「通常的」方式將所有東西重新綁定在一起。也許它看起來會像這樣：
```rust
trait Try = Branch + FromOutput + FromResidual<<Self as Branch>::Residual>;
```

這裡可能也有有用的中間設計。也許上面的 `IgnoreAllErrors` 範例暗示*引入*本身是合理的，但*消除*應該要求兩者都被支援。這也是對不會失敗的函式中的 `?` 有意義的方向：`()?????` 能編譯是絕對不可取的，但所有回傳型別最終支援像 `T: FromResidual<!>` 這樣的東西可能是可以的。

> ℹ 根據 T-libs 的回饋，這作為 RFC 的未解決問題，留待在 nightly 中解決。

### 為什麼「殘留」型別比「錯誤」型別更好

最重要的是，對於任何在其「輸出型別」上泛型的型別，使用無人居住的型別很容易產生殘留型別。這對 `Option` 有效——不需要 `NoneError` 殘留型別——也對經驗報告中的 `StrandFail<T>` 型別有效。而且由於列舉佈局最佳化，這樣做沒有空間開銷：`Option<!>` 是一個 ZST，而 `Result<!, E>` 不比 `E` 本身大。所以大多數時候不需要定義任何額外的東西。

在那些*確實*需要單獨型別的情況下，建立殘留型別仍然更容易，因為它們是暫時的，因此可以是不透明的：使用者在任何時候都不需要對殘留型別做任何事情，除了將它轉換回已知的 `Try` 型別。這與之前的設計不同，在那裡限制較少的互相轉換意味著任何東西都可以透過 `Result` 公開。這導致了一些請求，[例如讓 `NoneError` 實作 `Error`](https://github.com/rust-lang/rust/issues/46871#issuecomment-618186642)，鑑於實例在 `Result` 中被公開，這些請求是完全可以理解的。由於殘留型別永遠不會這樣被公開，它們只需要實作 `FromResidual`（以及可能的 `Debug`）就可以了，使它們的定義和維護成本很低。

### `!` 的使用

本 RFC 使用 `!` 以求簡潔。如果 `!` 尚未穩定化，使用 `convert::Infallible` 也同樣可以運作，儘管實作中需要更多的 match 分支。（例如，`Option::from_residual` 需要 `Some(c) => match c {}`。）

### 為什麼 `FromResidual` 是超特徵

對於 `try_fold` 的實作來說，只需要提及較簡單的 `Try` 名稱更好。它作為子特徵意味著只需要基本情境的程式碼可以只約束 `Try`，並知道 `from_output` 和 `from_residual` 都可用。

### `FromResidual` 的預設 `Residual`

這裡提供的預設是為了使基本情況簡單。它意味著在實作特徵時，簡單的情況（如 `Option` 中的）不需要考慮它——類似於你可以 `impl Add for Foo` 用於同質情況，即使那個特徵也有一個泛型參數。

### `FromResidual::from_residual` vs `Residual::into_try`

這兩個方向都可以運作。確實，在起草本 RFC 的早期實驗中，在殘留的必要特徵上有一個方法來建立實作 `Try` 的型別（不僅僅是關聯型別）。然而，一旦 `from_residual` 被添加，那個方法就被移除了，因為它不再必要，然後整個特徵被移到了未來工作中以縮小 RFC 範圍，因為它對於基本的 `?`/`try_fold` 功能是不必要的。

`FromResidual::from_residual` 方向的一個主要優勢是，在允許其他東西被轉換為正在定義的新型別方面，它在一致性（coherence）上更加靈活。這確實付出了在允許新型別被轉換為其他東西方面更高限制的代價，但重用殘留也可以用於那個情境。

將已知的殘留轉換為泛型 `Try` 型別似乎是不可能的（除非它是無人居住的），但消費任意殘留可以運作——想像類似這樣的東西
```rust
impl<R: std::fmt::Debug> FromResidual<R> for LogAndIgnoreErrors {
    fn from_residual(h: H) -> Self {
        dbg!(h);
        Self
    }
}
```
（不是說那一定是個好主意——它可能*太*泛型了。本 RFC 絕對不是為標準函式庫提議這樣做。）

而且，撇開一致性的影響不談，兩邊之間的一個主要差異是目標型別通常被明確寫出（在回傳型別中），而來源型別（進入 `?` 的）通常是某個被呼叫函式的結果。所以將任何行為擴展放在程式碼中更容易看到的型別上是更可取的。

### 我們能不能直接移除意外的互相轉換？

這取決於我們如何解讀關於破壞性變更的規則。

對[原型實作的 crater 測試](https://github.com/rust-lang/rust/pull/82322#issuecomment-792299734)發現有些人正在這樣做。PR 已經被發送到壞掉的地方，一般都同意移除混合改善了程式碼：

> Definitely a good change.

> Thanks for spotting that, that was indeed a confusing mix

然而另一個實例在一個已被放棄的專案中，其儲存庫已被歸檔，所以不會被修復。當然，如果它發生了 3 次，在野外可能還有更多的實例。

有趣的模式歸結為這樣：

```rust
.map(|v| Ok(something_returning_option(v)?))
```

這意味著它在 `Option` 上使用 `?`，但閉包最終回傳 `Result<_, NoneError>`，而不需要命名該型別，因為特徵解析發現它是唯一的可能性。在重構期間意外發生這種情況似乎是合理的。然而，這也意味著這個破壞可以被視為「允許的」推斷變更，而且假設性地，額外的實作可能在未來使其變得模糊。（這就像正常的 `AsRef` 破壞一樣，而且符合「有一種寫法在之前和之後都可以運作」的模式，儘管在這種情況下消除歧義的形式需要命名一個不穩定的型別。）

因此本 RFC 提議移除意外的互相轉換。

#### 與意外互相轉換的相容性（如果需要的話）

如果出現某些情況需要支援它們，以下方法可以運作。

這將採用多步驟方法：
- 添加一個新的永不穩定的 `FromResidualLegacy` 特徵
- 有一個涵蓋性實作使得使用者只與 `FromResidual` 互動
- 為意外的互相轉換添加實作
- 在脫糖中使用 `FromResidualLegacy`，[也許只用於舊版本](https://github.com/scottmcm/rust/commit/do-or-do-not-edition)

這使它們不會在穩定版的特徵系統中可見，因為 `FromResidual`（唯一會被穩定化或甚至可被提及的形式）不會包含它們。

```rust
mod sadness {
    use super::*;

    /// This includes all of the [`ops::FromResidual`] conversions, but
    /// also adds the two interconversions that work in 2015 & 2018.
    /// It will never be stable.
    pub trait FromResidualLegacy<R> {
        fn from_residual_legacy(r: R) -> Self;
    }

    impl<T: ops::FromResidual<R>, R> FromResidualLegacy<R> for T {
        fn from_residual_legacy(r: R) -> Self {
            <Self as ops::FromResidual<R>>::from_residual(r)
        }
    }

    /// This is a remnant of the old `NoneError` which is never going to be stabilized.
    /// It's here as a snapshot of an oversight that allowed this to work in the past,
    /// so we're stuck supporting it even though we'd really rather not.
    /// This will never be stabilized; use [`Option::ok_or`] to mix `Option` and `Result`.
    #[derive(Clone, Copy, PartialEq, PartialOrd, Eq, Ord, Debug, Hash)]
    pub struct LegacyNoneError;

    impl<T, E> ops::FromResidual<Option<!>> for Result<T, E>
    where
        E: From<LegacyNoneError>,
    {
        fn from_residual(x: Option<!>) -> Self {
            match x {
                None => Err(From::from(LegacyNoneError)),
            }
        }
    }


    #[unstable(feature = "try_trait_v2", issue = "42327")]
    impl<T> FromResidualLegacy<Result<!, LegacyNoneError>> for Option<T>
    {
        fn from_residual_legacy(_: Result<!, LegacyNoneError>) -> Self {
            None
        }
    }
}
```


<!--
- Why is this design the best in the space of possible designs?
- What other designs have been considered and what is the rationale for not choosing them?
- What is the impact of not doing this?
-->

## 先前技術
[prior-art]: #prior-art

先前在 nightly 上使用的方法
- 最初的 [`Carrier` 特徵](https://doc.rust-lang.org/1.16.0/core/ops/trait.Carrier.html)
- 下一個設計使用的 [`Try` 特徵](https://doc.rust-lang.org/1.32.0/core/ops/trait.Try.html)（與這裡的不同）

這絕對是*單子*（monadic）的。可以為 `Maybe` 單子定義基本的單子操作如下
```rust
use std::ops::Try;

fn monad_unit<T: Try>(x: <T as Try>::Ok) -> T {
    T::from_output(x)
}

fn monad_bind<T1: Try<Residual = R>, T2: Try<Residual = R>, R>(mx: T1, f: impl FnOnce(<T1 as Try>::Ok) -> T2) -> T2 {
    let x = mx?;
    f(x)
}

fn main() {
    let mx: Option<i32> = monad_unit(1);
    let my = monad_bind(mx, |x| Some(x + 1));
    let mz = monad_bind(my, |x| Some(-x));
    assert_eq!(mz, Some(-2));
}
```

然而，[如 boats 對 `async.await` 所描述的](https://twitter.com/withoutboats/status/1027702535707090944)，直接使用單子並不太適合 Rust。`?` 脫糖為 `return`（而不是閉包）與其他控制流建構（如 `break` 和 `continue`）更好地混合在一起，這些建構不能通過閉包運作。而且雖然上面的定義對 `Option` 運作良好，但它們不允許已經在 `Result` 上穩定的錯誤轉換，所以任何基於單子的 `?` 實作無論如何都不能成為正常的單子結構。

<!--
Discuss prior art, both the good and the bad, in relation to this proposal.
A few examples of what this can include are:

- For language, library, cargo, tools, and compiler proposals: Does this feature exist in other programming languages and what experience have their community had?
- For community proposals: Is this done by some other community and what were their experiences with it?
- For other teams: What lessons can we learn from what other communities have done here?
- Papers: Are there any published papers or great posts that discuss this? If you have some relevant papers to refer to, this can serve as a more detailed theoretical background.

This section is intended to encourage you as an author to think about the lessons from other languages, provide readers of your RFC with a fuller picture.
If there is no prior art, that is fine - your ideas are interesting to us whether they are brand new or if it is an adaptation from other languages.

Note that while precedent set by other languages is some motivation, it does not on its own motivate an RFC.
Please also take into consideration that rust sometimes intentionally diverges from common language features.
-->

## 未解決問題
[unresolved-questions]: #unresolved-questions

來自 T-libs 的待在 nightly 中解決的問題：
- [ ] `Try` 應該在關聯型別/特徵中使用什麼詞彙？Output+residual、continue+break，還是完全不同的東西？
- [ ] 像這裡概述的那樣將兩個特徵緊密綁定在一起是否可以，還是應該進一步拆分它們以允許只能建立或只能解構的型別？

### 實作和穩定化排序

- `ControlFlow` 已經在 nightly 中實作了。
- 特徵和脫糖可以立即進入 nightly。
- 這將允許考慮 `ControlFlow` 的穩定化，因為新的脫糖將防止穩定化任何不需要的互相轉換。
- Beta 測試可能會導致報告要求在舊版本中將意外的互相轉換加回去，因為有 crater 看不到的程式碼。
- 然後未解決的命名和結構問題需要在 `Try` 穩定化之前解決。

<!--
- What parts of the design do you expect to resolve through the RFC process before this gets merged?
- What parts of the design do you expect to resolve through the implementation of this feature before stabilization?
- What related issues do you consider out of scope for this RFC that could be addressed in the future independently of the solution that comes out of this RFC?
-->


## 未來可能性
[future-possibilities]: #future-possibilities

雖然本 RFC 中沒有直接使用，但特定的殘留型別可以用來定義一個共享該殘留的型別「家族」。

例如，可以定義這樣一個特徵：
```rust
pub trait GetCorrespondingTryType<TryOutputType>: Sized {
    /// The type from the original type constructor that also has this residual type,
    /// but has the specified Output type.
    type TryType: Try<Output = TryOutputType, Residual = Self>;
}
```

並配合這些簡單的實作：
```rust
impl<T> GetCorrespondingTryType<T> for Option<!> {
    type TryType = Option<T>;
}

impl<C, B> ops::GetCorrespondingTryType<C> for ControlFlow<B, !> {
    type TryType = ControlFlow<B, C>;
}
```

從而允許程式碼將任何想要的值放入同一家族中適當的型別。

這可以被認為是 `Try` 關聯型別的型別層級逆運算：`Try` 把它們拆開，而這把它們重新組合。

（為什麼不使用泛型關聯型別（GATs）來寫？因為它允許實作只使用特定型別，或使用泛型但有約束的型別。使用它的任何東西都可以只約束到那個方法所需的特定型別。）

本 RFC 的早期版本包含了這樣的特徵，但在寫作時穩定的情境不需要它。此外，一些實驗證明在 `Try` 中有一個要求它的約束（類似 `where Self::Residual: GetCorrespondingTryType<Self::Output>`）實際上對不穩定的情境也沒有幫助，所以沒有必要將它包含在 RFC 的規範部分中。

### `try_find` 的可能性

各種函式庫方法，如陣列的 `try_map`（[PR #79713](https://github.com/rust-lang/rust/pull/79713#issuecomment-739075171)），希望能夠做類似 HKT 的事情來產生它們的結果型別。例如，`Iterator::try_find` 希望能夠從回傳 `Foo<bool>` 的斷言中回傳 `Foo<Option<Item>>`。

這可以透過以下的實作來完成：
```rust
fn try_find<F, R>(
    &mut self,
    f: F,
) -> <R::Residual as ops::GetCorrespondingTryType<Option<Self::Item>>>::TryType
where
    Self: Sized,
    F: FnMut(&Self::Item) -> R,
    R: ops::Try<Output = bool>,
    R::Residual: ops::GetCorrespondingTryType<Option<Self::Item>>,
{
    #[inline]
    fn check<F, T, R>(mut f: F) -> impl FnMut((), T) -> ControlFlow<Result<T, R::Residual>>
    where
        F: FnMut(&T) -> R,
        R: Try<Output = bool>,
    {
        move |(), x| match f(&x).branch() {
            ControlFlow::Continue(false) => ControlFlow::Continue(()),
            ControlFlow::Continue(true) => ControlFlow::Break(Ok(x)),
            ControlFlow::Break(r) => ControlFlow::Break(Err(r)),
        }
    }

    match self.try_fold((), check(f)) {
        ControlFlow::Continue(()) => Try::from_output(None),
        ControlFlow::Break(Ok(x)) => Try::from_output(Some(x)),
        ControlFlow::Break(Err(r)) => <_>::from_residual(r),
    }
}
```

類似地，它可以允許 `Try` 自動提供適當的 `map` 方法：
```rust
fn map<T>(self, f: impl FnOnce(Self::Output) -> T) -> <Self::Residual as GetCorrespondingTryType<T>>::TryType
where
    Self::Residual: GetCorrespondingTryType<T>,
{
    match self.branch() {
        ControlFlow::Continue(c) => Try::from_output(f(c)),
        ControlFlow::Break(r) => FromResidual::from_residual(r),
    }
}

```

### `try{}` 的可能性

[try 區塊](https://doc.rust-lang.org/nightly/unstable-book/language-features/try-blocks.html)在 nightly 中實作的一個核心問題是，它們需要其上下文型別是已知的。

也就是說，以下程式碼永遠無法編譯，無論 `x` 和 `y` 的型別是什麼：
```rust
let _ = try {
    foo(x?);
    bar(y?);
    z
};
```

這在穩定版上通常不是問題，因為 `?` 通常從其函式獲得上下文型別，但在閉包中仍然可能發生。

但有了類似 `GetCorrespondingTryType` 的東西，一種替代的脫糖變得可用，它利用了殘留型別如何保留原始值的「result-ness」（或 whatever-ness）。這可能會將上面的區塊轉變為類似以下的東西：
```rust
fn helper<C, R: GetCorrespondingTryType<C>>(r: R) -> <R as GetCorrespondingTryType<C>>::TryType
{
    FromResidual::from_residual(h)
}

'block: {
    foo(match Try::branch(x) {
        ControlFlow::Continue(c) => c,
        ControlFlow::Break(r) => break 'block helper(r),
    });
    bar(match Try::branch(y) {
        ControlFlow::Continue(c) => c,
        ControlFlow::Break(r) => break 'block helper(r),
    });
    Try::from_output(z)
}
```
（尚未測試推斷引擎是否足夠聰明以僅憑此就能選擇適當的 `C`——`Output` 關聯型別被約束為具有匹配泛型參數的 `Continue` 型別，而那個 `Continue` 型別需要匹配 `z` 的型別，所以是可能的。但希望這傳達了這個想法，即使實際的實作可能需要更具體地引入型別變數或其他東西。）

這樣只要殘留的 `TryType` 匹配就可以編譯。例如，[rustc 中的這些用法](https://github.com/rust-lang/rust/blob/7cf205610e1310897f43b35713a42459e8b40c64/compiler/rustc_codegen_ssa/src/back/linker.rs#L529-L573)就不需要額外的標註就能運作。

當然，這不會涵蓋所有情況。例如，它不會與任何需要錯誤轉換的東西一起運作，但在那些情況下標註也是不可避免的——沒有合理的方式讓編譯器選擇所有錯誤都可轉換到的「唯一」型別。

所以未來的 RFC 可以定義一種方式（語法、程式碼檢查、啟發式，誰知道）來選擇哪種脫糖最好。（作為一個草案提議，可以說 `try { ... }` 使用「同一家族」脫糖，而 `try as anyhow::Result<_> { ... }` 使用上下文脫糖。）然而本 RFC 拒絕討論那些可能性。

*注意 nightly 中的 `?` 脫糖已經根據它是否在 `try {}` 內部（因為它需要 block-break 而不是 `return`）而不同，所以讓它稍微更加不同不應該有過多的實作成本。*

### `yeet` 的可能性

如前所述，本 RFC 既不定義也不提議 `yeet` 運算子。然而，就像前一個設計可以用其 `Try::from_error` 來支援一樣，重要的是這個設計足以支援它。

*`yeet` 是 `throw`/`fail`/`raise`/等的[避免自行車棚](https://twitter.com/josh_triplett/status/1248658754976927750)名稱，使用它是因為它肯定不會成為最終的關鍵字。*

因為這個「殘留」設計攜帶了「result-ness」或「option-ness」或類似的東西，這意味著脫糖有兩種可能性。

- 它可以直接接受殘留型別，所以 `yeet e` 會直接脫糖為 `FromResidual::from_residual(e)`。
- 它可以將參數放入一個特殊的殘留型別，所以 `yeet e` 會脫糖為類似 `FromResidual::from_residual(Yeeted(e))` 的東西。

這些有各種影響——如 `yeet None`/`yeet`、`yeet Err(ErrorKind::NotFound)`/`yeet ErrorKind::NotFound.into()` 等——但值得慶幸的是本 RFC 不需要討論那些。（也請不要在 GitHub 評論中這樣做，以保持焦點，但如果你受到啟發，可以隨時在 IRLO 或 Zulip 上開始一個討論串。）

<!--
Think about what the natural extension and evolution of your proposal would
be and how it would affect the language and project as a whole in a holistic
way. Try to use this section as a tool to more fully consider all possible
interactions with the project and language in your proposal.
Also consider how this all fits into the roadmap for the project
and of the relevant sub-team.

This is also a good place to "dump ideas", if they are out of scope for the
RFC you are writing but otherwise related.

If you have tried and cannot think of any future possibilities,
you may simply state that you cannot think of anything.

Note that having something written down in the future-possibilities section
is not a reason to accept the current or a future RFC; such notes should be
in the section on motivation or rationale in this or subsequent RFCs.
The section merely provides additional information.
-->
