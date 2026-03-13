> 本文為 [RFC 3216](https://rust-lang.github.io/rfcs/3216-closure-lifetime-binder.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `closure_lifetime_binder`
- Start Date: 2022-01-06
- RFC PR: [rust-lang/rfcs#3216](https://github.com/rust-lang/rfcs/pull/3216)
- Rust Issue: [rust-lang/rust#97362](https://github.com/rust-lang/rust/issues/97362)


本 RFC 經歷了 pre-RFC 階段，詳見 <https://internals.rust-lang.org/t/pre-rfc-allow-for-a-syntax-with-closures-for-explicit-higher-ranked-lifetimes/15888>

## 摘要

允許透過 `for<'a> |arg: &'a u8| { ... }` 明確指定閉包的生命週期。這將始終產生一個 higher-ranked 閉包，能夠接受*任意*生命週期（如同 `fn bar<'a>(val: &'a u8) {}`）。未使用 `for<'a>` 語法定義的閉包保持其目前的行為：生命週期將被推斷為某個區域範圍（透過推斷變數）或 higher-ranked 生命週期。

## 動機

目前有幾個關於閉包生命週期的未解決 issue（https://github.com/rust-lang/rust/issues/91966 和 https://github.com/rust-lang/rust/issues/41078），這些都源於型別推斷錯誤地選擇了 higher-ranked 生命週期或區域生命週期。

這可以透過以下案例來說明：

1. 我們推斷出 higher-ranked 區域（`for<'a> fn(&'a u8)`），但實際上我們想要的是某個特定的（區域）範圍。這發生在以下程式碼中：

```rust
fn main () {
    let mut fields: Vec<&str> = Vec::new();
    let pusher = |a: &str| fields.push(a);
}
```

會產生以下錯誤：

```
error[E0521]: borrowed data escapes outside of closure
 --> src/main.rs:3:28
  |
2 |     let mut fields: Vec<&str> = Vec::new();
  |         ---------- `fields` declared here, outside of the closure body
3 |     let pusher = |a: &str| fields.push(a);
  |                   -        ^^^^^^^^^^^^^^ `a` escapes the closure body here
  |                   |
  |                   `a` is a reference that is only valid in the closure body
```

問題在於 `Vec<&str>` 並非 higher-ranked，因此我們只能推入某個特定生命週期 `'0` 的 `&'0 str`。而 `pusher` 閉包的簽名要求它接受*任意*生命週期，這導致了編譯器錯誤。

2. 我們推斷出某個特定區域，但實際上我們想要的是 higher-ranked 區域。這發生在以下程式碼中：

```rust
use std::cell::Cell;

fn main() {
    let static_cell: Cell<&'static u8> = Cell::new(&25);
    let closure = |s| {};
    closure(static_cell);
    let val = 30;
    let short_cell: Cell<&u8> = Cell::new(&val);
    closure(short_cell);
}
```

上述程式碼使用 `Cell` 來強制不變性（invariance），否則區域子型別化（region subtyping）會讓這個範例即使沒有 higher-ranked 區域也能運作。上述程式碼會產生以下錯誤：

```
error[E0597]: `val` does not live long enough
  --> src/main.rs:8:43
   |
4  |     let static_cell: Cell<&'static u8> = Cell::new(&25);
   |                      ----------------- type annotation requires that `val` is borrowed for `'static`
...
8  |     let short_cell: Cell<&u8> = Cell::new(&val);
   |                                           ^^^^ borrowed value does not live long enough
9  |     closure(short_cell);
10 | }
   | - `val` dropped here while still borrowed
```

在這裡，閉包被推斷為 `|s: Cell<&'static u8>|`，因此無法接受某個較短生命週期 `&'0` 的 `Cell<&'0 u8>`。我們真正想要的是 `for<'a> |s: Cell<&'a u8>|`，讓閉包能夠接受兩個 `Cell`。

或許有可能建立一個「理想的」閉包生命週期推斷演算法，始終能正確地在 higher-ranked 生命週期和區域生命週期之間做出選擇。然而，即使我們實作了這樣的演算法，閉包生命週期的行為對大多數使用者來說可能仍然是不透明的。透過允許使用者明確「展開」閉包，我們可以更容易地教導閉包的運作方式。使用者也可以利用 `for<>` 語法明確表示某個閉包是 higher-ranked 的——就像他們可以明確提供參數和回傳型別的型別註解一樣——以提高程式碼的可讀性。

此外，Rust 編譯器目前接受以下 trait 實作（未來可能在沒有任何警告的情況下接受）：

```rust
trait Trait {}
impl<T> Trait for fn(&T) { }
impl<T> Trait for fn(T) { }
```

參見 https://github.com/rust-lang/rust/pull/72493#issuecomment-633307151

這些實作之所以被接受，是因為 `for<'a> fn(&'a T)` 和 `fn(T)` 是不同的型別。雖然這不*直接*適用於閉包，但閉包*可以*被轉換為函式指標，而根據是否包含 higher-ranked 生命週期參數，會套用不同的 `Trait` 實作。因此，編譯器推斷的閉包生命週期最終可能影響執行時期執行的程式碼（前提是使用者插入了必要的轉換到正確的函式指標型別）。雖然這確實是一個不常見的情況，但它凸顯了生命週期的微妙之處。允許更大程度地控制閉包生命週期的決定方式，將使使用者能夠在這類不常見的情況下更好地理解和控制其程式碼的行為。

## 指南級說明

撰寫閉包時，你通常會利用型別推斷來避免明確指定型別。例如：

```rust
fn func(_: impl Fn(&i32) -> &i32) {}

fn main() {
    func(|arg| { arg });
}
```

在這裡，`arg` 的型別會被推斷為 `&i32`，回傳型別也是 `&i32`。我們可以明確地寫出來：

```rust
fn func(_: impl Fn(&i32) -> &i32) {}

fn main() {
    func(|arg: &i32| -> &i32 { arg });
}
```

注意我們*省略*了 `&i32` 中的生命週期。當生命週期以這種方式撰寫時，Rust 會根據其用途推斷其值。

在這個案例中，我們的閉包需要能夠接受具有*任意*生命週期的 `&i32`。這是因為我們的閉包需要實作 `Fn(&i32) -> &i32`——這是 `for<'a> Fn(&'a i32) -> &'a i32` 的語法糖。

我們可以透過以下方式明確表示：

```rust
fn func(_: impl Fn(&i32) -> &i32) {}

fn main() {
    func(for<'a> |arg: &'a i32| -> &'a i32 { arg });
}
```

這向編譯器和使用者表明，此閉包可以接受具有*任意*生命週期的 `&i32`，並回傳具有相同生命週期的 `&i32`。

然而，有些情況下閉包*無法*接受任意生命週期——它只能接受某個特定的生命週期。考慮以下程式碼：

```rust
fn main() {
    let mut values: Vec<&bool> = Vec::new();
    let first = true;
    values.push(&first);

    let mut closure = |value| values.push(value);
    let second = false;
    closure(&second);
}
```

在這段程式碼中，`closure` 接受一個 `&bool` 並將其推入 `values`。然而，`closure` *無法*接受具有*任意*生命週期的 `&bool`——它只能處理某個特定的生命週期。為了理解這一點，考慮對程式稍作修改：

```rust
fn main() {
    let mut values: Vec<&bool> = Vec::new();
    let first = true;
    values.push(&first);

    let mut closure = |value| values.push(value);
    { // 新增了這個作用域
        let second = false;
        closure(&second);
    } // 作用域在此結束，導致 `second` 被丟棄
    println!("Values: {:?}", values);
}
```

這段程式無法編譯：

```
error[E0597]: `second` does not live long enough
  --> src/main.rs:9:17
   |
9  |         closure(&second);
   |                 ^^^^^^^ borrowed value does not live long enough
10 |     }
   |     - `second` dropped here while still borrowed
11 |     println!("Values: {:?}", values);
   |                              ------ borrow later used here
```

這是因為 `closure` 只能接受生命週期至少與 `values` 一樣長的 `&bool`。如果這段程式碼能夠編譯（也就是說，如果 `closure` 可以接受具有與 `&second` 相關聯的較短生命週期的 `&bool`），那麼 `values` 最終會包含一個指向已釋放的堆疊變數 `second` 的參考。

由於 `closure` 無法接受*任意*生命週期，因此它不能寫成 `for<'a> |value: &'a bool| values.push(value)`。很自然地會問——我們*如何*能為 `value: &bool` 寫出明確的生命週期？

遺憾的是，Rust 目前不允許明確寫出這種閉包的簽名。相反地，你必須依賴型別推斷為你選擇正確的生命週期。

## 參考級說明

我們現在允許閉包以 `for<'a .. 'z>` 前綴撰寫，其中 `'a .. 'z` 是以逗號分隔的零個或多個生命週期序列。其語法的解析方式與函式指標型別 `for<'a .. 'z> fn(&'a u8, &'b u8) -> &'a u8` 中的 `for<'a .. 'z>` 完全相同。
這可以搭配或不搭配 `move` 關鍵字使用：

`for<'a .. 'z> |arg1, arg2, ..., argN| { ... }`
`for<'a .. 'z> move |arg1, arg2, ..., argN| { ... }`

使用此語法時，以 `for<>` 繫結器指定的任何生命週期都會始終被視為 higher-ranked，無論我們在型別推斷過程中發現的任何其他提示。也就是說，形式為 `for<'a, 'b> |first: &'a u8, second: &'b bool| -> &'b bool` 的閉包將具有以下形式的編譯器生成實作：

```rust
impl<'a, 'b> FnOnce(&'a u8, &'b bool) -> &'b bool for [closure type] { ... }
```

使用此語法要求閉包簽名必須完全指定，不得有省略的生命週期或隱式型別推斷變數。例如，以下所有閉包都**無法**編譯：

```rust
for<'a> |elided: &u8, specified: &'a bool| -> () {}; // Compiler error: lifetime in &u8 not specified
for<'b> || {}; // Compiler error: return type not specified
for<'c> |elided_type| -> &'c bool { elided_type }; // Compiler error: type of `elided_type` not specified
for<> || {}; // Compiler error: return type not specified
```

此限制使我們能夠避免指定在具有明確 `for<>` 的閉包中，省略的生命週期應如何處理。我們未來可能會解除此限制。

此外，此語法目前與 async 閉包不相容：

```rust
for<'a> async |arg: &'a u8| -> () {}; // Compare error: `for<>` syntax cannot be used with async closures
for<'a> async move |arg: &'a u8| -> () {}; // Compare error: `for<>` syntax cannot be used with async closures
```

此限制未來可能會被解除，但需要考慮此功能與 `async` 展開之間的交互影響。

## 缺點

這略微增加了語言和編譯器實作的複雜度。然而，所引入的語法（`for<'a>`）已經可以在 trait bound 和函式指標型別中使用，因此我們並未在語言中引入任何新概念。

先前，我們僅允許在「型別」位置使用 `for<>` 語法：函式指標（`for<'a> fn(&'a u8)`）和 higher-ranked trait bound（`where for<'a> T: MyTrait<'a>`）。本 RFC 要求在「表達式」位置也支援 `for<>` 語法（`for<'a> |&'a u8| { ... }`）。
處理 Rust 語法解析的 crate（例如 `syn`）需要更新以支援此功能。

在解析表達式位置的 `for <` 時存在歧義：它可能是：
1. 使用完全限定路徑作為模式的 `for` 迴圈開頭：`for <MyType as MyTrait>::Assoc { field1, field2 } in my_iter { }`
2. higher-ranked 閉包的泛型開頭：`for<'a> |my_arg: &'a u8| { .. }`

然而，解析 `impl <` 時也存在相同類型的歧義：它可能是：
1. 完全限定路徑：`impl <MyType as MyTrait>::Assoc { ... }`
1. `impl` 項目的泛型開頭：`impl<T> MyTrait for T { ... }`

我們將以處理 `impl <` 歧義的相同方式來處理消歧義（執行額外的前瞻來判斷是哪種情況）。

在其初始形式中，此功能的用途可能有限——它只能用於所有生命週期都是 higher-ranked 的閉包，阻止使用型別省略，且不提供明確指示*非* higher-ranked 生命週期的方式。然而，此提案已被明確設計為與此類擴充向前相容。它代表了朝向更好地控制閉包簽名的一小步，（希望是）無爭議的一步。

## 理由與替代方案

* 我們可以使用 `for<>` 以外的語法來繫結生命週期——然而，此語法已在使用中，且在此處的含義與其在其他允許使用的位置中相同。
* 我們可以允許在閉包簽名中混合省略和明確的生命週期——例如 `for<'a> |first: &'a u8, second: &bool|`。然而，這將迫使我們在以下幾個選項中選擇 `second: &bool` 的解釋方式：

1. `&bool` 中的生命週期繼續像沒有 `for<'a>` 時一樣被推斷，可能或可能不會成為 higher-ranked。
2. `&bool` 中的生命週期始終是*非* higher-ranked 的（我們建立一個區域推斷變數）。這將允許解決相反方向的閉包推斷問題（一個區域在不應該是 higher-ranked 時被推斷為 higher-ranked）。
3. 將簽名完全視為在函式定義中出現時的處理方式（例如 `fn my_fn<'a>(first: &'a u8, second: &bool) { ... }`）。這將在閉包和函式簽名之間提供一致性，但會抑制閉包特有的區域推斷變數行為。

我們最多只能選擇其中一個選項。透過完全禁止此模稜兩可的情況，我們可以讓使用者開始實驗（有限的）`for<>` 閉包語法，之後再決定如何（或是否）明確指示非 higher-ranked 區域。

* 我們可以嘗試設計一個「完美」或「理想」的閉包區域推斷演算法，始終能正確地在 higher-ranked 和非 higher-ranked 區域之間做出選擇，從而消除使用者明確指定的需要。即使這是可能且容易實作的，允許閉包被明確展開用於教學目的仍有其價值。目前：函式定義、函式指標和 higher-ranked trait bound（例如 `Fn(&u8)`）都可以（大部分）手動展開其生命週期——然而，閉包不支援此功能。
* 我們可以什麼都不做，接受閉包區域推斷的現狀。鑑於實際上已有相當多的使用者遇到問題，這意味著保留 Rust 語言中一個相當顯著的瑕疵。

## 先前技術

我先前在 Zulip 上討論過這個主題：https://rust-lang.zulipchat.com/#narrow/stream/213817-t-lang/topic/Explicit.20closure.20lifetimes

`for<>` 語法用於函式指標（`for<'a> fn(&'a u8)`）和 higher-ranked trait bound（`fn bar<T>() where for<'a> T: Foo<'a> {}`）

據我所知，沒有任何語言有類似 Rust 的 higher-ranked 和非 higher-ranked 生命週期之間的區別，更不用說與閉包/lambda 型別推斷的交互了。

## 未解決的問題

目前沒有

## 未來可能性

我們可以允許明確指示某個生命週期為*非* higher-ranked。`'_` 生命週期可以在閉包中被賦予特殊含義——例如，`for<'a> |first: &'a u8, second: &'_ bool| {}` 可以用來表示一個閉包，它接受具有任意生命週期的 `&u8`，以及具有某個特定生命週期的 `&bool`。然而，我們已經接受 `|second: &'_ bool| {}` 作為閉包，因此這需要在存在 `for<>` 繫結器時改變 `&'_` 的行為。

### 附錄：Late-bound 區域、early-bound 區域和區域變數


我們需要考慮閉包的三「種」生命週期：

1. Late-bound 生命週期（也稱為 higher-ranked 生命週期）。這些生命週期
   可以使用 `for<>` 語法在函式指標中撰寫（例如 `for<'a> fn(&'a u8) -> &'a u8`）。
   當生命週期在函式引數中使用且沒有任何其他「限制」（見下文）時，對應的函式指標型別將具有 late-bound 生命週期。例如，函式 `fn bar<'a>(val: &'a u8) {}` 可以被轉換為函式指標型別 `for<'a> fn(&'a u8)`
2. Early-bound 生命週期。當生命週期以某種方式被「約束」，使我們無法用 `for<>` 繫結器寫出必要的 bound 時，生命週期就會變成 early-bound。例如，函式 `fn foo<'a>(&'a u8) where &'a u8: MyTrait<'a> {}` 將具有 early-bound 生命週期 `'a`，因為我們無法寫出像 `for<'a> fn(&'a u8) where &'a u8: MyTrait<'a>` 這樣具有「higher-ranked bound」的函式指標
3. 區域變數。這對應於外圍函式本體中的某個特定區域，使用者無法明確命名。其確切區域由編譯器根據閉包的使用方式推斷。例如：

```rust
fn main() {
    let mut values: Vec<&bool> = Vec::new();
    let first = true;
    values.push(&first);

    let mut closure = |value| values.push(value);
    let second = false;
    closure(&second);
}
```


在這裡，儲存在變數 `closure` 中的閉包接受一個型別為 `&'0 bool` 的引數，其中 `'0` 是某個區域變數。此閉包*無法*接受具有*任意*生命週期的 `&bool`——只能接受至少與 `'0` 一樣長的生命週期。

本 RFC 僅關注 higher-ranked（late-bound）生命週期和區域變數。

參見 https://rustc-dev-guide.rust-lang.org/early-late-bound.html#early-and-late-bound-variables 和 https://rust-lang.github.io/rfcs/0387-higher-ranked-trait-bounds.html#distinguishing-early-vs-late-bound-lifetimes-in-impls 以獲得更多關於 early-bound 與 late-bound 區域的討論。
