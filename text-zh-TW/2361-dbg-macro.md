> 本文為 [RFC 2361](https://rust-lang.github.io/rfcs/2361-dbg-macro.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `dbg_macro`
- Start Date: 2018-03-13
- RFC PR: [rust-lang/rfcs#2361](https://github.com/rust-lang/rfcs/pull/2361)
- Rust Issue: [rust-lang/rust#54306](https://github.com/rust-lang/rust/issues/54306)

## 摘要
[summary]: #summary

在 prelude 中加入一個 `dbg!($expr)` 巨集（因此不需要額外引入），
它會在回傳引數之前，印出該引數及一些中繼資訊（原始碼位置與字串化結果）。

這是針對 [RFC 2173](https://github.com/rust-lang/rfcs/pull/2173) 的一個更簡潔且更具主見的替代提案。


## 動機
[motivation]: #motivation

有時候除錯器可能不具備足夠的 Rust 專屬支援來檢視某些資料
（例如呼叫 Rust 方法），或者除錯器可能不方便使用，甚至根本無法使用。
在目前的 Rust 中，可以透過以下方式進行「`printf` 除錯」：

```rust
println!("{:?}", expr);
```

本 RFC 改善了以下幾個面向：

* `"{:?}",` 這部分是樣板程式碼，不容易記住，甚至不容易正確輸入。
* 如果要檢視的運算式是更大運算式的一部分，
  就必須將它複製一份（這可能帶來副作用或額外的運算成本），
  或者抽取到一個 `let` 綁定中，增加了樣板程式碼。
* 當多個運算式在程式的不同位置被印出，
  而格式化結果本身（例如一個普通的整數）
  無法指示正在印出的是哪個值時，
  可能需要加入一些區別資訊。
  例如：`println!("foo = {:?}", x.foo());`

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

若要在執行時期檢視某個運算式的值，
可以將它包裹在 `dbg!` 巨集中，將該值連同原始碼位置和原始碼文字印出到 `STDERR`：

```rust
fn foo(n: usize) {
    if let Some(_) = dbg!(n.checked_sub(4)) {
        /*…*/
    }
}

foo(3)
```

這會將以下內容印出到 `STDERR`：

```
[example.rs:2] n.checked_sub(4) = None
```

另一個範例是 `factorial`，我們可以這樣進行除錯：

```rust
fn factorial(n: u32) -> u32 {
    if dbg!(n <= 1) {
        dbg!(1)
    } else {
        dbg!(n * factorial(n - 1))
    }
}

fn main() {
    dbg!(factorial(4));
}
```

在 playground 中執行這個程式，會將以下內容印出到 `STDERR`：

```
[src/main.rs:1] n <= 1 = false
[src/main.rs:1] n <= 1 = false
[src/main.rs:1] n <= 1 = false
[src/main.rs:1] n <= 1 = true
[src/main.rs:2] 1 = 1
[src/main.rs:4] n * factorial(n - 1) = 2
[src/main.rs:4] n * factorial(n - 1) = 6
[src/main.rs:4] n * factorial(n - 1) = 24
[src/main.rs:9] factorial(4) = 24
```

使用 `dbg!` 需要運算式的型別實作 `std::fmt::Debug` trait。

### Move 語意

`dbg!(x)` 巨集會 move 值 `x` 並取得其所有權，
除非 `x` 的型別實作了 `Copy`，且會原封不動地回傳 `x`。
如果你想保留值的所有權，
可以改用 `dbg!(&x)` 來借用 `x`。

### 不穩定的輸出格式

此巨集印出的確切輸出格式不應被依賴，且未來可能會變更。


## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

以下巨集會被加入 `src/libstd/macros.rs`，
並附上基於本 RFC [指南層級說明][guide-level-explanation]的文件註解。

```rust
#[macro_export]
macro_rules! dbg {
    ($expr:expr) => {
        match $expr {
            expr => {
                // The exact formatting here is not stable and may change in the future.
                eprintln!("[{}:{}] {} = {:#?}", file!(), line!(), stringify!($expr), &expr);
                expr
            }
        }
    }
}
```

使用 `match` 而非 `let` 的做法與 `assert_eq!` 的實作類似。
這會[影響暫時值的生命週期](
https://stackoverflow.com/questions/48732263/why-is-rusts-assert-eq-implemented-using-a-match#comment84465322_48732525)。

## 缺點
[drawbacks]: #drawbacks

將項目加入 prelude 應謹慎行事。
不過，函式庫總是可以定義同名的巨集來遮蔽這個巨集。

## 理由與替代方案
[alternatives]: #alternatives

[RFC 2173] 提供了一個更複雜的替代方案，提供更多控制能力，但也更為複雜。
本 RFC 的設計目標是更簡潔，因此更適合納入標準函式庫。

### 替代方案：調整格式化方式

格式化的任何細節都可以調整。例如，該使用 `{:#?}` 還是 `{:?}`？

### 一個不提供輸出控制的簡單巨集

本 RFC 不提供使用者對印出內容的精確控制。
這是因為此巨集的使用意圖是在少數幾次執行後就被移除。
如果需要更多控制，例如在發布給終端使用者的應用程式中記錄日誌，
仍可使用 `println!` 或 `log` crate 等其他選項。

### 接受單一運算式而非多個

如果巨集接受多個運算式（回傳一個 tuple），
就會產生單一運算式該如何處理的問題。
回傳單值 tuple `($expr,)` 可能出乎意料，
但*不*這樣做會在新增項目時造成巨集行為的不連續性。
只接受單一運算式時，
使用者仍然可以傳入 tuple 運算式或多次呼叫巨集。

### 在輸出中包含 `file!()`

在擁有多個檔案的大型專案中，
要判斷輸出的來源會變得相當困難。
因此包含 `file!()` 對除錯非常有幫助。
然而，它在 [playground](https://play.rust-lang.org) 上不太實用，
但這個例外是可以接受的。

### 包含行號

其理由與 `file!()` 類似。對於大型檔案，
若沒有 `line!()` 也會難以定位輸出的來源。

### 排除欄號

最可能的情況是每行只會出現一個 `dbg!(expr)` 呼叫。
其餘的情況可能發生在處理二元運算子時，例如：
`dbg!(x) + dbg!(y) + dbg!(z)`，或者傳遞多個引數給函式 / 方法呼叫。
然而，由於巨集會印出 `stringify!(expr)`，
使用者可以清楚地看到是該行的哪個運算式產生了該值。
唯一的例外是同一個運算式被使用多次，且
關鍵在於副作用改變了各次呼叫之間的值。
這種情境可能不常見。
此外，即使在這種情況下，也可以透過視覺上的順序來區分各次呼叫，
因為一個在前，另一個在後。

排除 `column!()` 的另一個原因是我們希望保持巨集的簡潔，因此
只保留對除錯最有幫助的必要部分。

然而，`column!()` 在視覺上並不太干擾，
因為它使用的是水平螢幕空間而非垂直螢幕空間，
這仍可能是保留它的好理由。
儘管如此，這個論點不足以保留 `column!()`，
因此**本 RFC 不會包含它**。

### 包含 `stringify!(expr)`

如同在 `column!()` 的理由中所討論的，
`stringify!(expr)` 改善了外觀相似的運算式的可讀性。

另一個主要動機是，當輸出很多時，
或者短期記憶中沒有全部的原始碼時，
將印出的輸出與你撰寫的邏輯關聯起來會變得困難。
有了 `stringify!`，你可以輕鬆看到左側如何化簡為右側。
這使得推理程式的執行軌跡以及事情為何如此發生變得更加容易。
有效追蹤的能力可以大幅提升除錯的便利性和速度。

### 回傳所給定的值

此巨集的一個目標是盡可能少地干擾使用者的工作流程。
巨集應該配合使用者，而非反過來。
回傳所給定的值，亦即 `dbg!(expr) == expr`
且 `typeof(expr) == typeof(dbg!(expr))`，正好實現了這一點。

為了展示撰寫流程如何被保留，考慮以下起始程式碼：

```rust
let c = fun(a) + fun(b);
let y = self.first().second();
```

現在，你想要檢視 `fun(a)` 和 `fun(b)` 的求值結果。
但你想避免經歷以下麻煩步驟：

1. 將 `fun(a)` 和 `fun(b)` 儲存到變數中
2. 印出該變數
3. 在運算式中使用它，寫成 `let c = fa + fb;`。

同樣的邏輯也適用於檢視 `self.first()` 的中間狀態。
你可以簡單地這樣做，而不必經歷那些麻煩：

```rust
let c = dbg!(fun(a)) + dbg!(fun(b));
let y = dbg!(self.first()).second();
```

這樣的修改幅度小得多，在除錯程式碼時對流程的干擾也更少。

### 在 `cfg!(debug_assertions)` 停用時保留輸出

當 `cfg!(debug_assertions)` 為 false 時，
可以停用印出以降低 release 建置的執行期成本。
然而，如果 `dbg!` 的使用在發布到正式環境前就被移除，這個成本就不相關了，
在正式環境中 `log` 等 crate 可能更為適合，
而且比起輕鬆調查僅在最佳化時才出現的 bug，這個成本被認為不那麼重要。
這類 bug [確實會發生](https://github.com/servo/servo/issues/19519)，而且可能很難除錯。

### 應使用 `STDERR` 而非 `STDOUT` 作為輸出串流

使用 `dbg!` 印出的訊息通常不是錯誤，
這是改用 `STDOUT` 的一個理由。
然而，`STDERR` 經常被用作額外訊息的第二通道。
這種 `STDERR` 的用法常發生在 `STDOUT` 承載某些資料，而你不能將隨機訊息混入其中的時候。

如果我們考慮像 `ripgrep` 這樣的程式，
在 `rg some_word < input_file > matching_lines` 的情況下，假設性的 `dbg!` 使用應該印到哪裡？
應該出現在終端機上還是在 `matching_lines` 檔案中？
顯然在這種情況下前者才是正確的。

### 對 `dbg!(lit);` 輸出 `lit = lit` 而非 `lit`

等號左側沒有提供新資訊，因此可能是多餘的干擾。
另一方面，它可能為非字面值形式（如 `a = 42`）帶來對稱感。
保留 `5 = 5` 也更具一致性。
無論如何，由於此巨集刻意保持簡潔，
對諸如移除 `lit = ` 這樣的調整空間有限。
基於這些原因，尤其是最後一點，採用 `lit = lit` 的輸出格式。

## 先前技術
[prior-art]: #prior-art

許多語言都有像 `print foo` 一樣簡潔的建構。

一些範例包括：
+ [Haskell](http://hackage.haskell.org/package/base-4.10.1.0/docs/Prelude.html#v:print)
+ [python](https://docs.python.org/2/library/pprint.html)
+ [PHP](http://php.net/manual/en/function.print-r.php)

[`traceShowId`]: http://hackage.haskell.org/package/base-4.10.1.0/docs/Debug-Trace.html#v:traceShowId

`dbg!(expr)` 中回傳輸入 `expr` 的具體構想是受到 Haskell 的 [`traceShowId`] 啟發。

## 未解決的問題
[unresolved]: #unresolved-questions

無止盡的 bikeshedding。
