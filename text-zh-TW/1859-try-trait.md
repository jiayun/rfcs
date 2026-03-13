> 本文為 [RFC 1859](https://rust-lang.github.io/rfcs/1859-try-trait.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`try_trait`
- 開始日期：2017-01-19
- RFC PR：[rust-lang/rfcs#1859](https://github.com/rust-lang/rfcs/pull/1859)
- Rust Issue：[rust-lang/rust#31436](https://github.com/rust-lang/rust/issues/31436)

## 摘要
[summary]: #summary

引入一個 `Try` 特徵，用於自訂 `?` 運算子應用於 Result 以外型別時的行為。

## 動機
[motivation]: #motivation

### 將 `?` 用於 Result 以外的型別

`?` 運算子在處理 `Result` 時非常實用，但它實際上適用於任何一種短路運算。正如 `try_opt!` 巨集的存在與流行所證實的，在處理 `Option` 值和其他型別時，經常會發現類似的模式。考慮以下[來自 rustfmt](https://github.com/rust-lang-nursery/rustfmt/blob/29e89136957b9eedf54255c8059f8a51fbd82a68/src/expr.rs#L294-L295) 的兩行程式碼：

```rust
let lhs_budget = try_opt!(width.checked_sub(prefix.len() + infix.len()));
let rhs_budget = try_opt!(width.checked_sub(suffix.len()));
```

本 RFC 的總體目標是允許使用 `?` 運算子來撰寫這類程式碼：

```rust
let lhs_budget = width.checked_sub(prefix.len() + infix.len())?;
let rhs_budget = width.checked_sub(suffix.len())?;
```

自然地，這具有 `?` 相對於 `try!` 一開始就擁有的所有優勢：

- 後綴表示法，允許更流暢的 API；
- 簡潔，但顯而易見。

然而，有一些需要解決的矛盾。我們不想將 `?` 的行為硬編碼為 `Result` 和 `Option`，而是希望做出更具擴展性的設計。例如，使用 `futures` crate 定義的 future 通常會回傳以下三種值之一：

- 成功的結果；
- 「尚未準備好」的值，表示呼叫者應稍後再試；
- 一個錯誤。

處理 future 的程式碼通常只想在回傳成功結果時才繼續執行。「尚未準備好」的值以及錯誤應該傳播給呼叫者。[futures 中使用的 `try_ready!` 巨集](https://github.com/alexcrichton/futures-rs/blob/4b027f4ac668e5024baeb51ad7146652df0b4380/src/poll.rs#L6)就是這方面的例子。如果這個三態值被寫成一個列舉：

```rust
enum Poll<T, E> {
    Ready(T),
    NotReady,
    Error(E),
}
```

那麼就可以將像 `try_ready!(self.stream.poll())` 這樣的程式碼替換為 `self.stream.poll()?`。

（目前，futures crate 中的 `Poll` 型別定義不同，但 [alexcrichton 表示](https://github.com/rust-lang/rfcs/issues/1718#issuecomment-273323992)，事實上原始設計*確實*使用了像 `Poll` 這樣的 `enum`，後來為了與現有的 `try!` 巨集更相容而做了更改，因此可以改回與本 RFC 更一致的設計。）

### 支援互相轉換，但要謹慎

現有的 `try!` 巨集和 `?` 運算子已經允許有限的型別轉換，特別是在錯誤情況下。也就是說，如果你對一個 `Result<T, E>` 型別的值使用 `?`，外層函式可以有其他回傳型別 `Result<U, F>`，只要錯誤型別透過 `From` 特徵相關聯（`F: From<E>`）。其概念是，如果發生錯誤，我們最終會回傳 `F::from(err)`，其中 `err` 是實際的錯誤。這被用於（例如）將函式中可能發生的各種錯誤「向上轉型」為一個共同的錯誤型別（例如 `Box<Error>`）。

在某些情況下，能夠更自由地進行轉換會很有用。同時，在某些情況下，允許型別之間的互相轉換是合理的。例如，[一個函式庫可能希望允許將 `Result<T, HttpError>` 轉換為 `HttpResponse`](https://github.com/rust-lang/rfcs/issues/1718#issuecomment-241631468)（或反過來）。或者，在上面給出的 futures 範例中，我們可能希望對 `Poll` 值使用 `?`，並在本身回傳 `Poll` 的函式中使用：

```rust
fn foo() -> Poll<T, E> {
    let x = bar()?; // propagate error case
}
```

我們可能也希望做同樣的事，但在回傳 `Result` 的函式中：

```rust
fn foo() -> Result<T, E> {
    let x = bar()?; // propagate error case
}
```

然而，我們希望確保這種互相轉換是*有意為之的*。特別是，`Result` 在語意上通常用來表示「未處理的錯誤」，因此如果 `?` 被用來將錯誤情況轉換為「非錯誤」型別（例如 `Option`），使用者有可能不小心忽略錯誤情況。為了降低這種風險，我們在這種情況下採用了某些慣例（見下文），以幫助確保不會發生「意外的」互相轉換。

## 詳細設計
[design]: #detailed-design

### Playground

注意：如果你想要實驗，[這個 Rust playground 連結](https://play.rust-lang.org/?gist=9ef8effa0c1c81bc8bb8dccb07505c54&version=stable&backtrace=0)包含了本文中定義的特徵和 impl。

### 語法解糖與 `Try` 特徵

`?` 運算子的語法解糖更改為以下形式，其中 `Try` 指的是即將介紹的新特徵：

```rust
match Try::into_result(expr) {
    Ok(v) => v,

    // here, the `return` presumes that there is
    // no `catch` in scope:
    Err(e) => return Try::from_error(From::from(e)),
}
```

如果在作用域中有 `catch`，語法解糖大致相同，只是不會回傳，而是帶著 `e` 作為錯誤值跳出 `catch`。

這個定義參照了一個 `Try` 特徵。這個特徵定義在 `libcore` 的 `ops` 模組中；它也映射到 `std::ops`。`Try` 特徵定義如下：

```rust
trait Try {
    type Ok;
    type Error;

    /// Applies the "?" operator. A return of `Ok(t)` means that the
    /// execution should continue normally, and the result of `?` is the
    /// value `t`. A return of `Err(e)` means that execution should branch
    /// to the innermost enclosing `catch`, or return from the function.
    ///
    /// If an `Err(e)` result is returned, the value `e` will be "wrapped"
    /// in the return type of the enclosing scope (which must itself implement
    /// `Try`). Specifically, the value `X::from_error(From::from(e))`
    /// is returned, where `X` is the return type of the enclosing function.
    fn into_result(self) -> Result<Self::Ok, Self::Error>;

    /// Wrap an error value to construct the composite result. For example,
    /// `Result::Err(x)` and `Result::from_error(x)` are equivalent.
    fn from_error(v: Self::Error) -> Self;

    /// Wrap an OK value to construct the composite result. For example,
    /// `Result::Ok(x)` and `Result::from_ok(x)` are equivalent.
    ///
    /// *The following function has an anticipated use, but is not used
    /// in this RFC. It is included because we would not want to stabilize
    /// the trait without including it.*
    fn from_ok(v: Self::Ok) -> Self;
}
```

### 初始 impl

libcore 也會為以下型別定義以下 impl。

**Result**

`Result` 型別包含如下 impl：

```rust
impl<T,E> Try for Result<T, E> {
    type Ok = T;
    type Error = E;

    fn into_result(self) -> Self {
        self
    }

    fn from_ok(v: T) -> Self {
        Ok(v)
    }

    fn from_error(v: E) -> Self {
        Err(v)
    }
}
```

這個 impl 允許 `?` 運算子以與目前相同的方式用於 Result。

**Option**

`Option` 型別包含如下 impl：

```rust
mod option {
    pub struct Missing;

    impl<T> Try for Option<T>  {
        type Ok = T;
        type Error = Missing;

        fn into_result(self) -> Result<T, Missing> {
            self.ok_or(Missing)
        }

        fn from_ok(v: T) -> Self {
            Some(v)
        }

        fn from_error(_: Missing) -> Self {
            None
        }
    }
}
```

注意此處使用了 `Missing` 型別，這是 `Option` 專用的，而不是像 `()` 這樣的通用型別。這是為了降低意外將 `Result` 轉換為 `Option` 的風險。具體來說，我們只允許從 `Result<T, Missing>` 轉換為 `Option<T>`。其概念是，如果使用 `Missing` 型別作為錯誤，那就表示這個錯誤可以透過將值轉換為 `Option` 來「處理」。（這個理由最初[由 Aaron Turon 在一則評論中解釋](https://github.com/rust-lang/rfcs/pull/1859#issuecomment-282091865)。）

建議在為沒有 `#[must_use]` 屬性的型別（或者更語意化地說，不代表「未處理錯誤」的型別）實作 `Try` 時，使用像 `Missing` 這樣的專用型別。

### 與型別推導的互動

支援更多型別使用 `?` 運算子可能會對型別推導造成一些限制。特別是，如果 `?` 只對 `Result` 型別的值有效（就像舊的 `try!` 巨集那樣），那麼 `x?` 會強制 `x` 的型別為 `Result`。在像 `vec.iter().map(|e| ...).collect()?` 這樣的表達式中，這可能很重要，因為 `collect()` 函式的行為取決於它回傳的型別。在舊的 `try!` 巨集時代，`collect()` 會被強制回傳 `Result<_, _>` —— 但 `?` 則留下了更多可能性。

這意味著 `collect()` 的呼叫者必須使用 `try!`，或者撰寫明確的型別標註，像這樣：

```rust
vec.iter().map(|e| ...).collect::<Result<_, _>>()?
```

另一個問題（在 `try!` 中也會發生）源於使用 `From` 來互相轉換錯誤。這意味著巢狀使用 `?` [往往沒有足夠的約束讓推導做出決定](https://internals.rust-lang.org/t/pre-rfc-fold-ok-is-composable-internal-iteration/4434/23)。問題在於巢狀使用 `?` 實際上會回傳類似 `From::from(From::from(err))` 的東西 —— 但只有起始點（`err`）和最終型別受到約束。中間型別則不受約束。目前不清楚如何在不引入某種推導回退機制的情況下解決這個問題，這似乎與本 RFC 無關。

## 如何教授
[how-we-teach-this]: #how-we-teach-this

### 在何處以及如何記錄文件

本 RFC 提議擴展一個現有的運算子，以允許相同的通用短路模式用於更多型別。在最初教授 `?` 運算子時，最好堅持使用 `Result` 的範例，以避免混淆問題。然而，在那個時候我們也可以提到 `?` 可以被重載，並提供一個連結到更完整的文件，展示 `?` 如何應用於 `Option`，然後解釋語法解糖以及如何實作自己的 impl。

參考文件自然需要更新以包含新的特徵。Rust 書籍和 Rust by Example 應該擴展以涵蓋 `?` 運算子在各種型別上的使用。

一個重要的注意事項是，我們應該發布指南，說明何時適合引入一個特殊的錯誤型別（類似於本 RFC 中包含的 `option::Missing` 型別）來配合 `?` 使用。如前所述，經驗法則應該是：當為一個在語意上不表示未處理錯誤的型別（即 `#[must_use]` 屬性不適用的型別）實作 `Try` 時，應該使用特殊的錯誤型別。

### 錯誤訊息

另一個重要因素是當 `?` 用在回傳型別不適合的函式中時的錯誤訊息。目前這種情況下的錯誤訊息相當晦澀，直接參照了 `Carrier` 特徵。更好的訊息應該考慮各種可能的情況。

**來源型別未實作 Try。** 如果 `?` 應用於一個未實作 `Try` 特徵的值（對任何回傳型別），我們可以給出如下訊息：

> `?` 無法應用於 `Foo` 型別的值

**回傳型別未實作 Try。** 否則，如果函式的回傳型別未實作 `Try`，我們可以報告如下（在此情況下，假設一個回傳 `()` 的函式）：

> 無法在回傳 `()` 的函式中使用 `?` 運算子

或者如果我們想要更嚴格地正確：

> `?` 無法在回傳 `()` 的函式中應用於 `Result<T, Box<Error>>`

此時，我們可能可以提出建議，例如「考慮將回傳型別改為 `Result<(), Box<Error>>`」。

但要注意，如果 `?` 是在特徵方法的 impl 中、在 `main()` 中，或在使用者無法自由更改型別簽名的其他上下文中使用的（取決於 [RFC 1937](https://github.com/rust-lang/rfcs/pull/1937)），那麼我們不應該做出這個建議。在當前 crate 中定義的特徵的 impl 情況下，我們可以考慮建議使用者更改特徵的定義。

**錯誤無法互相轉換。** 最後，如果回傳型別 `R` 確實實作了 `Try`，但無法從產生的錯誤構造 `R` 型別的值（例如，函式回傳 `Option<T>`，但 `?` 被應用於 `Result<T, ()>`），那麼我們可以改為報告如下：

> `?` 無法在回傳 `Option<T>` 的函式中應用於 `Result<T, Box<Error>>`

這最後一部分可能很棘手，因為錯誤可能出於以下兩個原因之一：

- 缺少 `From` impl，可能是一個疏忽；
- `Try` 的 impl 是有意限制的，就像 `Option` 的情況。

我們可能可以透過提供如下標籤來幫助使用者診斷：

```rust
22 | fn foo(...) -> Option<T> {
   |                --------- requires an error of type `option::Missing`
   |     write!(foo, ...)?;
   |     ^^^^^^^^^^^^^^^^^ produces an error of type `io::Error`
   | }
```

**考慮建議使用 catch。** 特別是在回傳型別無法更改的上下文中，但也可能在其他上下文中，建議使用者如何捕捉錯誤是合理的。一旦 `catch` 穩定化，這可以簡單到說「考慮引入一個 `catch`，或將回傳型別改為……」。在沒有 `catch` 的情況下，我們必須建議引入一個 `match` 區塊。

**擴展錯誤訊息文字。** 在擴展錯誤訊息中，對於那些回傳型別無法輕易更改的情況，我們可以考慮建議將可能出錯的部分重構為一個輔助函式，大致遵循以下模式：

```rust
fn inner_main() -> Result<(), HLError> {
    let args = parse_cmdline()?;
    // all the real work here
}

fn main() {
    process::exit(match inner_main() {
        Ok(_) => 0,
        Err(ref e) => {
            writeln!(io::stderr(), "{}", e).unwrap();
            1
        }
    });
}
```

**實作注意事項：** 如果 `?` 不是在從 AST 降低到 HIR 時進行語法解糖，而是在從 HIR 降低到 MIR 時進行，這可能有助於改善錯誤訊息；不過，使用來源標註可能就足夠了。

## 缺點
[drawbacks]: #drawbacks

支援更多型別的一個缺點是型別推導變得更困難。這是因為像 `x?` 這樣的表達式不再意味著 `x` 的型別是 `Result`。

此外還存在 Result 或其他「必須使用」的值被意外轉換為其他型別的風險。這透過使用像 `option::Missing` 這樣的新型別（而不是像 `()` 這樣的通用型別）來降低。

## 替代方案
[alternatives]: #alternatives

### 「本質論」方法

當本 RFC 最初被提出時，`Try` 特徵看起來相當不同：

```rust
trait Try<E> {
    type Success;
    fn try(self) -> Result<Self::Success, E>;
}
```

在這個版本中，`Try::try()` 會轉換為一個解包的「成功」值，或一個要傳播的錯誤值。這允許轉換考慮上下文（即，從 `Foo` 轉換為 `Bar` 的方式可能與從 `Foo` 轉換為 `Baz` 的方式不同）。

這被更改為採用目前的「還原論」方法，在這種方法中，所有值*首先*以與上下文無關的方式互相轉換為 OK/Error 值，然後再使用 `from_error` 互相轉換以匹配上下文。更改的原因大致如下：

- 產生的特徵感覺更簡單、更直接。它也以簡單的方式支援 `from_ok`。
- 依賴上下文的行為有可能相當令人驚訝。
- 使用像 `option::Missing` 這樣的特定型別，降低了促使原始設計的主要顧慮（避免過於寬鬆的互相轉換）。
- `From` 特徵的使用現在是 `?` 語法解糖的一部分，因此在所有型別之間普遍受支援，這很好。
- 與孤兒規則的互動變得更好。例如，使用本質論替代方案，人們可能希望有一個允許在產出 `Poll` 的函式中回傳 `Result` 的特徵。這需要一個像 `impl<T,E> Try<Poll<T,E>> for Result<T, E>` 這樣的 impl，但這個 impl 違反了孤兒規則。

### 在高階型別上實作的特徵

希望避免 `Result` 和 `Option` 之間「自由互相轉換」，似乎暗示 `Carrier` 特徵應該以某種形式定義在高階型別（或泛型關聯型別）之上。這種設計最明顯的缺點是，Rust 目前既不提供高階型別也不提供任何等效的東西，因此我們必須等待該設計工作完成。但事實也證明，HKT [並不特別適合這個問題](https://github.com/rust-lang/rust/pull/35056#issuecomment-240129923)。首先，考慮 `Try` 特徵上的 `Self` 參數必須具有什麼「kind」。如果我們要在 `Option` 上實作 `Try`，它大概具有 kind `type -> type`，但我們也希望在 `Result` 上實作 `Try`，它具有 kind `type -> type -> type`。甚至有人談論為像 `bool` 這樣的簡單型別實作 `Try`，它只有 kind `type`。更一般地說，遇到的問題與 [Simon Peyton-Jones 在嘗試使用 HKT 建模集合時描述的問題](https://www.microsoft.com/en-us/research/wp-content/uploads/1997/01/multi.pdf)相當類似：我們希望 `Try` 特徵能在大量場景中被實作。其中一些，像是將 `Result<T,E>` 轉換為 `Result<U,F>`，允許成功值和錯誤值的型別都被更改，儘管不是任意的（特別是受 `From` 特徵約束）。其他的，像是將 `Option<T>` 轉換為 `Option<U>`，只允許成功值的型別更改，而另一些（像是將 `bool` 轉換為 `bool`）則不允許任一型別更改。

### 特徵的命名

對於這個特徵已經提出了許多名稱。最初的名稱是 `Carrier`，因為實作型別是錯誤值的「載體」。另一個提議的替代名稱是 `QuestionMark`，以 `?` 運算子命名。然而，普遍的共識似乎是，由於 Rust 的運算子重載特徵傾向於以運算子執行的*操作*命名（例如 `Add` 而不是 `Plus`，`Deref` 而不是 `Star` 或 `Asterisk`），因此將特徵命名為 `Try` 更為合適，這似乎是該操作的最佳名稱。

## 未解決的問題
[unresolved]: #unresolved-questions

無。
