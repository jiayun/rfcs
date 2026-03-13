> 本文為 [RFC 2394](https://rust-lang.github.io/rfcs/2394-async_await.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: async_await
- Start Date: 2018-03-30
- RFC PR: [rust-lang/rfcs#2394](https://github.com/rust-lang/rfcs/pull/2394)
- Rust Issues:
  - [rust-lang/rust#50547](https://github.com/rust-lang/rust/issues/50547)
  - [rust-lang/rust#62290](https://github.com/rust-lang/rust/issues/62290) - #!feature(async_closure)

## 摘要
[summary]: #summary

新增 async 與 await 語法，使撰寫操作 Future 的程式碼更加符合人因工程。

本 RFC 有一份[配套 RFC](2592-futures.md)，用於在 libstd 和 libcore 中加入一個小型的 futures API。

## 動機
[motivation]: #motivation

高效能網路服務經常使用非同步 IO 而非阻塞式 IO，因為在處理大量並行連線時，非同步 IO 更容易達到最佳效能。Rust 在網路服務領域已有一定程度的採用，我們希望繼續支持這些使用者——並讓更多使用者願意採用——透過讓在 Rust 中撰寫非同步網路服務變得更加便利。

Rust 中非同步 IO 的發展經歷了多個階段。在 1.0 之前，我們曾嘗試在語言中內建綠色執行緒執行環境。然而，這被證明過於固執己見——因為它影響了每一個用 Rust 撰寫的程式——因此在 1.0 之前不久就被移除了。1.0 之後，非同步 IO 最初圍繞 mio 函式庫發展，它提供了 Linux、Mac OS 和 Windows 非同步 IO 基礎元件的跨平台抽象。2016 年中，futures crate 的引入產生了重大影響，為非同步操作提供了一個方便的共用抽象。tokio 函式庫提供了基於 mio 的事件迴圈，可以執行使用 futures 介面實作的程式碼。

在累積了 futures 生態系的經驗和使用者回饋之後，我們發現了某些人因工程上的挑戰。使用需要跨越 await 點共用的狀態極為不便——需要使用 Arc 或 join 鏈式呼叫——雖然組合子通常比手動撰寫 Future 更符合人因工程，但它們仍然經常導致巢狀和鏈式回呼的混亂組合。

幸運的是，Future 抽象非常適合與一種在許多支援非同步 IO 的語言中已經普及的語法糖搭配使用——即 async 和 await 關鍵字。簡而言之，非同步函式回傳一個 Future，而非在呼叫時立即求值。在函式內部，可以使用 await 表達式來等待其他 Future，這會在 Future 被輪詢期間讓出控制權。從使用者的角度來看，他們可以像寫同步程式碼一樣使用 async/await，只需要為函式和呼叫加上標註即可。

Async/await 和 futures 可以成為非同步性和並行性的強大抽象，在非同步 IO 領域之外也很可能有應用場景。我們目前的使用案例通常與非同步 IO 相關，但透過引入一級語法和 libstd 支援，我們相信更多不直接與非同步 IO 相關的 async/await 使用案例也會蓬勃發展。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

### 非同步函式

函式可以使用 `async` 關鍵字標註，使其成為「非同步函式」：

```rust
async fn function(argument: &str) -> usize {
     // ...
}
```

非同步函式的運作方式與一般函式不同。當非同步函式被呼叫時，它不會立即進入函式主體。相反地，它會求值為一個實作了 `Future` 的匿名型別。當該 Future 被輪詢時，函式會執行到下一個 `await` 或回傳點為止（請參閱下一節的 await 語法）。

非同步函式是一種延遲計算——在你開始輪詢函式回傳的 Future 之前，函式主體中的任何內容都不會實際執行。例如：

```rust
async fn print_async() {
     println!("Hello from print_async")
}

fn main() {
     let future = print_async();
     println!("Hello from main");
     futures::executor::block_on(future);
}
```

這會先印出 `"Hello from main"`，然後才印出 `"Hello from print_async"`。

`async fn foo(args..) -> T` 是一個型別為 `fn(args..) -> impl Future<Output = T>` 的函式。回傳型別是由編譯器產生的匿名型別。

#### `async ||` 閉包

除了函式之外，async 也可以應用於閉包。如同非同步函式，非同步閉包的回傳型別是 `impl Future<Output = T>` 而非 `T`。當你呼叫該閉包時，它會立即回傳一個 Future 而不會執行任何主體（就像非同步函式一樣）。

```rust
fn main() {
    let closure = async || {
         println!("Hello from async closure.");
    };
    println!("Hello from main");
    let future = closure();
    println!("Hello from main again");
    futures::block_on(future);
}
```

這會先印出兩個 "Hello from main" 訊息，然後才印出 "Hello from async closure."。

`async` 閉包可以使用 `move` 標註來取得它們所捕獲變數的所有權。

### `async` 區塊

你可以使用 `async` 區塊直接以表達式建立一個 Future：

```rust
let my_future = async {
    println!("Hello from an async block");
};
```

這種形式幾乎等同於立即呼叫的 `async` 閉包。也就是說：

```rust
async { /* body */ }

// 等同於

(async || { /* body */ })()
```

不同之處在於 `body` 中不允許 `return`、`break` 和 `continue` 等控制流構造（除非它們出現在新的控制流上下文中，例如閉包或迴圈）。`?` 運算子和提前回傳在 async 區塊中的運作方式尚未確定（請參閱未解決問題）。

與 `async` 閉包一樣，`async` 區塊可以使用 `move` 標註來取得它們所捕獲變數的所有權。

### `await!` 編譯器內建巨集

編譯器新增了一個名為 `await!` 的內建巨集。`await!` 可用於「暫停」Future 的計算，將控制權讓回給呼叫者。`await!` 接受任何實作了 `IntoFuture` 的表達式，並求值為該 Future 的項目型別的值。

```rust
// future: impl Future<Output = usize>
let n = await!(future);
```

await 的展開會反覆對其接收到的 Future 呼叫 `poll`，當回傳 `Poll::Pending` 時讓出函式的控制權，最終在回傳 `Poll::Ready` 時求值為項目的值。

`await!` 只能在非同步函式、閉包或區塊內部使用。在這些上下文之外使用它是一個錯誤。

（`await!` 是一個編譯器內建巨集，以便為日後決定其確切語法留下空間。更多資訊請參閱未解決問題一節。）

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 關鍵字

`async` 和 `await` 都成為關鍵字，受 2018 版本閘控。

### `async` 函式、閉包和區塊的回傳型別

非同步函式的回傳型別是由編譯器產生的唯一匿名型別，類似於閉包的型別。你可以把這個型別想像成一個 enum，其中每個變體對應函式的一個「讓出點」——函式的開頭、await 表達式以及每個 return。每個變體儲存了從該讓出點恢復控制所需的狀態。

當函式被呼叫時，這個匿名型別以其初始狀態回傳，其中包含了該函式的所有引數。

#### 特徵約束

匿名回傳型別實作了 `Future`，以回傳型別作為其 `Item`。輪詢它會推進函式的狀態，在遇到 `await` 點時回傳 `Pending`，在遇到 `return` 點時回傳帶有項目的 `Ready`。在它已經回傳 `Ready` 一次之後再嘗試輪詢它會導致 panic。

匿名回傳型別對 `Unpin` 特徵有一個反向實作——即 `impl !Unpin`。這是因為該 Future 可能有內部參照，意味著它永遠不能被移動。

### 匿名 Future 中的生命週期捕獲

此函式的所有輸入生命週期都被捕獲在非同步函式回傳的 Future 中，因為它在初始狀態（以及可能的後續狀態）中儲存了函式的所有引數。也就是說，給定一個這樣的函式：

```rust
async fn foo(arg: &str) -> usize { ... }
```

它具有等效的型別簽名：

```rust
fn foo<'a>(arg: &'a str) -> impl Future<Output = usize> + 'a { ... }
```

這與 `impl Trait` 的預設行為不同，後者不會捕獲生命週期。這是回傳型別使用 `T` 而非 `impl Future<Output = T>` 的一個重要原因。

#### 「初始化」模式

一個有時會出現的模式是 Future 有一個應在建構期間執行的「初始化」步驟。這在處理資料轉換和臨時借用時很有用。因為非同步函式在你輪詢它之前不會開始求值，而且它會捕獲其引數的生命週期，所以這個模式無法直接用 `async fn` 來表達。

一個選擇是撰寫一個回傳 `impl Future` 的函式，使用一個立即求值的閉包：

```rust
// only arg1's lifetime is captured in the returned future
fn foo<'a>(arg1: &'a str, arg2: &str) -> impl Future<Output = usize> + 'a {
    // do some initialization using arg2

    // closure which is evaluated immediately
    async move {
         // asynchronous portion of the function
    }
}
```

### await 的展開

`await!` 內建巨集大致展開為：

```rust
let mut future = IntoFuture::into_future($expression);
let mut pin = unsafe { Pin::new_unchecked(&mut future) };
loop {
    match Future::poll(Pin::borrow(&mut pin), &mut ctx) {
          Poll::Ready(item) => break item,
          Poll::Pending     => yield,
    }
}
```

這不是字面上的展開，因為 `yield` 概念無法在 `async` 函式的表面語法中表達。這就是為什麼 `await!` 是一個編譯器內建巨集而非實際的巨集。

### `async` 和 `move` 的順序

非同步閉包和區塊可以使用 `move` 標註來取得它們所捕獲變數的所有權。關鍵字的順序固定為 `async move`。只允許一種排列順序，以避免對順序是否影響語意產生混淆。

```rust
async move {
    // body
}
```

## 缺點
[drawbacks]: #drawbacks

在 Rust 中新增 async/await 語法是對語言的重大變更——可以說是自 1.0 以來最重要的新增功能之一。雖然我們從最小的功能集開始，但從長遠來看，它所暗示的功能集也會隨之增長（請參閱未解決問題一節）。如此重大的新增不應輕率為之，必須有充分的動機。

我們相信，符合人因工程的非同步 IO 解決方案對 Rust 作為撰寫高效能網路服務語言的成功至關重要，這也是我們 2018 年的目標之一。基於 Future 特徵的 async/await 語法是在近期達成該目標最快速且風險最低的途徑。

本 RFC 連同其配套函式庫 RFC，比我們作為專案之前所做的承諾要堅定得多，對 futures 和 async/await 做出了更明確的承諾。如果在穩定化這些功能之後我們決定改弦更張，代價將相當高昂。由於此功能已存在，新增替代的非同步程式設計機制將更加昂貴。然而，鑑於我們對 futures 的經驗，我們有信心這是正確的前進方向。

我們所做的一些較小決策也有其缺點。例如，使用「內部」回傳型別和「外部」回傳型別之間存在取捨。我們也可以有一種不同的非同步函式求值模型，在其中它們會立即求值到第一個 await 點。我們在每個問題上所做的決定都在 RFC 的相應章節中加以說明。

## 理由和替代方案
[alternatives]: #alternatives

本節包含本 RFC 所拒絕（而非僅僅推遲）的替代設計決策。

### 回傳型別（`T` 而非 `impl Future<Output = T>`）

非同步函式的回傳型別是一個有點複雜的問題。對於 async fn 的回傳型別有兩種不同的觀點：「內部」回傳型別——你用 `return` 關鍵字回傳的型別；以及「外部」回傳型別——你呼叫函式時函式回傳的型別。

大多數具有 async fn 的靜態型別語言在函式簽名中顯示「外部」回傳型別。本 RFC 提議改為在函式簽名中顯示「內部」回傳型別。這既有優點也有缺點。

#### 生命週期省略問題

如前所述，回傳的 Future 會捕獲所有輸入生命週期。預設情況下，`impl Trait` 不會捕獲任何生命週期。要準確反映外部回傳型別，就有必要消除生命週期省略：

```rust
async fn foo<'ret, 'a: 'ret, 'b: 'ret>(x: &'a i32, y: &'b i32) -> impl Future<Output = i32> + 'ret {
     *x + *y
}
```

這會非常不符合人因工程，使 async 變得既不那麼好用，也更難以學習。這個問題在決定偏好回傳內部型別時具有重要分量。

我們可以讓它回傳 `impl Future`，但讓 `async fn` 的回傳型別的生命週期捕獲行為與其他函式不同；這似乎比顯示內部型別更糟。

#### 多型回傳（對我們而言不是因素）

根據 C# 開發者的說法，回傳 `Task<T>`（他們的「外部型別」）的一個主要因素是他們希望非同步函式能夠回傳 `Task` 以外的型別。我們沒有這方面的迫切使用案例：

1. 在 futures 的 0.2 分支中，`Future` 和 `StableFuture` 之間存在區分。然而，這個區分是人為的，只是因為物件安全的自訂 self 型別在穩定版上尚不可用。
2. 目前的 `#[async]` 巨集有一個 `(boxed)` 變體。我們傾向於讓非同步函式始終不裝箱，只在呼叫端明確進行裝箱。該屬性變體的動機是為了支援物件安全特徵中的非同步方法。這是支援物件安全特徵中的 `impl Trait`（可能透過在物件情況下裝箱回傳型別）的特殊情況，這是我們獨立於 async fn 之外就想要的功能。
3. 有人提議我們支援回傳串流的 `async fn`。然而，這意味著內部函式的語意在回傳 Future 和串流之間會有顯著差異。如未解決問題一節所討論的，基於產生器和非同步產生器的解決方案似乎更有前景。

基於這些原因，我們認為從多型性的角度沒有充分的理由回傳外部型別。

#### 可學習性／文件取捨

從可學習性的角度來看，外部和內部回傳型別各有支持的論點。支持外部回傳型別最有說服力的論點之一是文件：當你閱讀自動產生的 API 文件時，你一定會看到作為呼叫者你得到的是什麼。相比之下，使用內部回傳型別可以更容易理解如何撰寫非同步函式，因為回傳型別與你 `return` 的表達式型別之間存在對應關係。

Rustdoc 可以用幾種方式處理使用內部回傳型別的非同步函式，使它們更容易理解。至少我們應該確保在文件中包含 `async` 標註，這樣理解非同步標記的使用者就知道該函式會回傳一個 Future。我們也可以執行其他轉換（可能是可選的）來顯示函式的外部簽名。如何處理非同步函式的 API 文件仍是一個未解決的問題。

### 內建語法而非使用產生器中的巨集

另一個替代方案是專注於穩定化程序巨集和產生器，而非引入非同步函式的內建語法。非同步函式可以被建模為讓出 `()` 的產生器。

從長遠來看，我們相信我們會需要非同步函式的專用語法，因為它更符合人因工程，而且使用案例夠有說服力和重要到足以證明其合理性（類似於——例如——有內建的 for 迴圈和 if 語句而非用巨集編譯為迴圈和 match 語句）。鑑於此，唯一的問題是暫時使用產生器是否能比現在引入非同步函式更快地達到穩定化。

使用展開為產生器的巨集似乎不太可能導致更快的穩定化。產生器可以表達更廣泛的可能性，也有更多的開放問題——包括語法和語意上的。這甚至還沒有涉及穩定化更多程序巨集的開放問題。因此，我們相信穩定化最小的內建 async/await 功能比嘗試穩定化產生器和程序巨集更為快捷。

### 僅基於產生器的 `async`

另一種替代設計是讓非同步函式*成為*建立產生器的語法。在這個設計中，我們會這樣撰寫產生器：

```rust
async fn foo(arg: Arg) -> Return yield Yield
```

return 和 yield 都是可選的，預設為 `()`。讓出 `()` 的 async fn 會實作 `Future`，使用 blanket impl。回傳 `()` 的 async fn 會實作 `Iterator`。

這種方法的問題在於它無法優雅地處理 `Stream`，因為 Stream 需要讓出 `Poll<Option<T>>`。在讓出 `()` 以外的值的 async fn 內部（這包括串流）`await` 如何運作是不清楚的。因此，「矩陣」方法——即我們為產生器函式、非同步函式和非同步產生器函式分別提供獨立語法——似乎是更有前景的方法。

### 「熱」非同步函式

如本 RFC 所提議的，所有非同步函式會立即回傳，完全不執行其主體。如上所述，這對於有立即「初始化」步驟的使用案例不太方便——這些使用案例需要使用末端 async 區塊，例如。

一個替代方案是讓非同步函式立即求值到第一個 `await` 為止，保存到那時為止的狀態。這個實作會相當複雜——它們需要在 `await` 內部有一個額外的讓出點，在輪詢被等待的 Future 之前，且取決於該 await 是否為 Future 主體中的第一個 await。

Rust 的 Future 和其他語言的 Future 之間的根本差異在於，Rust 的 Future 除非被輪詢否則不會做任何事。整個系統都建構在這個基礎上：例如，取消就是丟棄 Future，正是因為這個原因。相比之下，在其他語言中，呼叫一個 async fn 會啟動一個立即開始執行的 Future。這個差異也延伸到 `async fn` 和 `async` 區塊，其中回傳的 Future 必須被*主動輪詢*才能推進。允許部分的、急切的執行很可能導致顯著的混淆和錯誤。

從使用者的角度來看，這也很複雜——主體的哪一部分何時被求值取決於它是否出現在所有 `await` 語句之前（這些語句可能是巨集產生的）。使用末端 async 區塊提供了一個更清晰的機制來區分具有初始化步驟的 Future 中立即求值和非同步求值的部分。

### 使用 async/await 而非替代的非同步系統

最後一個——也是最極端的——替代方案是放棄 futures 和 async/await 作為 Rust 中非同步程式設計的機制，轉而採用不同的範式。被建議的方案包括通用的效果系統、monad 和 do 表示法、綠色執行緒以及有堆疊的協程。

雖然理論上 Rust 有可能支援 async/await 之外的某種泛化，但這個領域還沒有足夠的研究來支援近期實作。鑑於我們 2018 年的目標——強調交付——async/await 語法（一個在許多語言中廣泛使用的概念，且與我們現有的非同步 IO 函式庫良好互動）是在 Rust 演進的這個階段最合理的實作選擇。

### async 區塊與 async 閉包

如正文所述，`async` 區塊和 `async` 閉包密切相關，大致可以互相表達：

```rust
// almost equivalent
async { ... }
(async || { ... })()

// almost equivalent
async |..| { ... }
|..| async { ... }
```

我們可以考慮只保留其中一種構造。然而：

- 為了與 `async fn` 保持一致性，有充分的理由保留 `async ||`；這種閉包在建構服務等高階構造中經常很有用。

- 有充分的理由保留 `async` 區塊：RFC 正文中提到的初始化模式，以及它提供了一種更直接／原始的方式來建構 Future。

本 RFC 提議從一開始就包含這兩種構造，因為我們似乎不可避免地會需要它們，但我們隨時可以在穩定化之前重新考慮這個問題。

## 先前技術
[prior-art]: #prior-art

許多其他語言都有使用 async/await 語法來處理非同步操作的先例——值得注意的例子包括 C#、JavaScript 和 Python。

目前主流的非同步程式設計有三種範式：

- async 和 await 表示法。
- 隱式的並行執行環境，通常稱為「綠色執行緒」，例如通訊循序程序（如 Go）或 actor 模型（如 Erlang）。
- 對惰性求值程式碼的 monad 轉換，例如 do 表示法（如 Haskell）。

Async/await 是 Rust 最有說服力的模型，因為它與所有權和借用良好互動（不像基於 monad 的系統），而且它使我們能夠擁有完全基於函式庫的非同步模型（不像綠色執行緒）。

我們處理 async/await 的方式與大多數其他靜態型別語言（如 C#）不同的一點是，我們選擇了顯示「內部」回傳型別而非外部回傳型別。如替代方案一節所討論的，Rust 的特定上下文（生命週期省略、此處不需要回傳型別多型）使這種偏離有充分的動機。

## 未解決問題
[unresolved]: #unresolved-questions

本節包含已被推遲、未包含在本初始 RFC 中的設計擴展。

### `await` 表達式的最終語法

雖然本 RFC 提議 `await` 作為內建巨集，但我們希望有朝一日它能成為普通的控制流構造。關於這一點的未解決問題是如何處理其優先順序，以及是否需要某種形式的分隔符號。

特別是，`await` 與 `?` 有一個有趣的交互作用。擁有一個會求值為 `Result` 的 Future 是非常常見的，使用者接下來會想要對其應用 `?`。這意味著 await 應該比 `?` 有更緊的優先順序，這樣模式才會如使用者所期望地運作。然而，因為它引入了一個空格，看起來並不像是你會得到的優先順序：

```
await future?
```

有幾種可能的解決方案：

1. 要求某種形式的分隔符號，可能是大括號或小括號或兩者皆可，這樣看起來會更符合預期——`await { future }?`——但這相當嘈雜。
2. 將優先順序定義為顯而易見但不太方便的優先順序，要求使用者寫 `(await future)?`——這對使用者來說似乎非常令人驚訝。
3. 將優先順序定義為不太方便的優先順序——這似乎和另一種優先順序一樣令人驚訝。
4. 引入特殊語法來處理多重應用，例如 `await? future`——這本身也很不尋常。

這作為未解決問題保留，以尋找另一種解決方案或決定哪種方案最不糟。

### `for await` 和處理串流

另一個暫時排除在 RFC 之外的擴展是使用 for 迴圈處理串流的能力。可以想像一個像 `for await` 的構造，它接受 `IntoStream` 而非 `IntoIterator`：

```rust
for await value in stream {
    println!("{}", value);
}
```

這被排除在初始 RFC 之外，以避免必須在標準函式庫中穩定化 `Stream` 的定義（以使本 RFC 的配套 RFC 盡可能精簡）。

### 產生器和串流

未來，我們可能也想要能夠定義求值為串流而非 Future 的非同步函式。我們提議透過產生器來處理這個使用案例。產生器可以求值為一種迭代器，而非同步產生器可以求值為一種串流。

例如（使用可能會變更的語法）：

```rust
// Returns an iterator of i32
fn foo(mut x: i32) yield i32 {
     while x > 0 {
          yield x;
          x -= 2;
     }
}

// Returns a stream of i32
async fn foo(io: &AsyncRead) yield i32 {
    async for line in io.lines() {
        yield line.unwrap().parse().unwrap();
    }
}
```

### 實作 `Unpin` 的非同步函式

如本 RFC 所提議的，所有非同步函式都不實作 `Unpin`，使得將它們從 `Pin` 中移出是不安全的。這允許它們包含跨越讓出點的參照。

我們也可以透過一個標註，對非同步函式進行型別檢查以確認它不包含任何跨越讓出點的參照，從而允許它實作 `Unpin`。啟用此功能的標註目前暫不指定。

### async 區塊中的 `?` 運算子和控制流構造

本 RFC 不提議 `?` 運算子和 `return`、`break`、`continue` 等控制流構造在 async 區塊中應如何運作。

曾討論過 async 區塊應作為 `?` 運算子的邊界。這將使它們適用於可失敗的 IO：

```rust
let reader: AsyncRead = ...;
async {
    let foo = await!(reader.read_to_end())?;
    Ok(foo.parse().unwrap_or(0))
}: impl Future<Output = io::Result<u32>>
```

此外，也曾討論過允許使用 `break` 從 async 區塊中提前回傳：

```rust
async {
    if true { break "foo" }
}
```

使用 `break` 關鍵字而非 `return` 可以有利於表明它適用於 async 區塊而非其外圍函式。另一方面，這會引入與使用 `return` 關鍵字的閉包和 async 閉包之間的差異。
