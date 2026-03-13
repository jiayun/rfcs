> 本文為 [RFC 2033](https://rust-lang.github.io/rfcs/2033-experimental-coroutines.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `coroutines`
- Start Date: 2017-06-15
- RFC PR: [rust-lang/rfcs#2033](https://github.com/rust-lang/rfcs/pull/2033)
- Rust Issue: [rust-lang/rust#43122](https://github.com/rust-lang/rust/issues/43122)

## 摘要
[summary]: #summary

這是一個**實驗性 RFC**，旨在為語言新增一項功能——協程（coroutines，也常被稱為產生器 generators）。本 RFC 預期是相對輕量且避免細節爭論的，因為未來會有另一份獨立的 RFC 來處理此語言功能的穩定化。此處的目的是確保每個人都認同將協程/產生器加入 Rust 編譯器並在 nightly 頻道上提供使用的*整體構想*。

## 動機
[motivation]: #motivation

Rust 2017 路線圖的目標之一是[「Rust 應該具備撰寫穩健、大規模伺服器的良好條件」][goal]。一項[近期調查][survey]顯示，達成穩健、大規模伺服器的最大阻礙是非同步 I/O（futures/Tokio 等）的人體工學使用方式。具體來說，就是缺乏 async/await 語法。如今在處理非同步 I/O 時，async/await 之類的語法基本上是事實標準，特別是在 C#、JS 和 Python 等語言中。將這樣的功能加入 Rust 將大幅提升伺服器端的生產力，並在 2017 路線圖目標上取得重大進展——因為最大的痛點之一，即建立和回傳 future，應該要像撰寫阻塞式程式碼一樣自然。

[goal]: https://github.com/rust-lang/rfcs/blob/master/text/1774-roadmap-2017.md#rust-should-be-well-equipped-for-writing-robust-high-scale-servers
[survey]: https://users.rust-lang.org/t/what-does-rust-need-today-for-server-workloads/11114

有了 async/await 的目標後，下一個問題是我們究竟該如何實作？要在此取得進展，我們需要回答兩個主要的子問題：

* async/await 的實際語法是什麼？我們應該在語言中使用新的關鍵字，還是改用語法擴充？

* 用 async/await 建立的 future 如何支援暫停？基本上，當你在等待某個子 future 完成時，async/await 語法建立的 future 如何回到堆疊上層並支援回來繼續執行？

本實驗性 RFC 主要聚焦於第二個問題，但在深入探討更多動機之前，先回顧一下 async/await 的預期語法可能是值得的。

### Async/await 語法

目前的計畫是**尚不為 Rust 新增關鍵字**來支援 async/await。這樣做有許多原因，但最重要的原因之一是靈活性。它讓我們能更快速地穩定化功能，也能更快速地實驗。

在沒有關鍵字的情況下，計畫是使用巨集來實作 async/await，包括程序式巨集和 `macro_rules!` 風格。我們應該能夠利用[程序式巨集][pmac]來提供接近原生的體驗。請注意，程序式巨集目前僅在 nightly 頻道上可用，這代表「穩定版 async/await」必須等待程序式巨集（或至少一小部分）穩定化。

[pmac]: https://github.com/rust-lang/rfcs/blob/master/text/1566-proc-macros.md

有了這個考量，async/await 的預期語法是：

```rust
#[async]
fn print_lines() -> io::Result<()> {
    let addr = "127.0.0.1:8080".parse().unwrap();
    let tcp = await!(TcpStream::connect(&addr))?;
    let io = BufReader::new(tcp);

    #[async]
    for line in io.lines() {
        println!("{}", line);
    }

    Ok(())
}
```

此處值得注意的部分有：

* `#[async]` 是你用來標記函式為「此函式回傳一個 future」的方式。它透過 `proc_macro_attribute` 指令實作，讓我們能將函式改為實際回傳 future 而非 `Result`。

* `await!` 可在 `#[async]` 函式內使用，用來阻塞等待一個 future。這裡的 `TcpStream::connect` 函式可以理解為回傳一個已連線 TCP 串流的 future，而 `await!` 會阻塞 `print_lines` 函式的執行，直到它變為可用。請注意後面的 `?` 會像現在的 `?` 一樣傳播錯誤。

* 最後，我們可以實作更多好東西，例如 `#[async]` `for` 迴圈，它們操作 `futures` crate 中的 `Stream` trait。你也可以想像像 `async!` 區塊這樣的功能，類似於 `?` 的 `catch`。

這個語法的設計意圖是盡可能讓現有的 Rust 程式設計師感到熟悉，並盡可能少地干擾控制流程。為此，所需要做的只是將可能會阻塞的函式（即回傳 future 的函式）標記為 `#[async]`，然後在內部需要阻塞時使用 `await!`。

另一個關鍵細節是 async/await 暴露的 API 非常精簡！你會注意到本 RFC 是一個協程的實驗性 RFC，但我們在語法上完全沒有提到協程！這是一個刻意的設計決策，以保持 `#[async]` 和 `await!` 的實作盡可能靈活。

### 在 async/await 中暫停

有了大致的語法概念後，下一個問題是我們實際上如何暫停這些 future？上面的函式將會被展開為：

```rust
fn print_lines() -> impl Future<Item = (), Error = io::Error> {
    // ...
}
```

這代表我們需要*以某種方式*建立一個 `Future`。如果用現今的組合子來撰寫，我們可能會將其展開為：

```rust
fn print_lines() -> impl Future<Item = (), Error = io::Error> {
    lazy(|| {
        let addr = "127.0.0.1:8080".parse().unwrap();
        TcpStream::connect(&addr).and_then(|tcp| {
            let io = BufReader::new(tcp);

            io.lines().for_each(|line| {
                println!("{}", line);
                Ok(())
            })
        })
    })
}
```

不幸的是，這個轉換（轉譯為組合子）實際上相當困難，而且它實際上不如我們期望的那樣最佳化！不過我們可以從中看到一些關於預期語意的重要觀察：

* 呼叫 `print_lines` 時，它實際上不會做任何事。它立即回傳一個 future，在此案例中透過 [`lazy`] 建立。
* 當第一次呼叫 `Future::poll` 時，它會建立 `addr` 然後呼叫 `TcpStream::connect`。後續對 `Future::poll` 的呼叫將委派給 `TcpStream::connect` 回傳的 future。
* 在我們連線成功後（`connect` future 解析完成），我們繼續用更多組合子執行，阻塞等待從 socket 讀取的每一行。

[`lazy`]: https://docs.rs/futures/0.1.14/futures/future/fn.lazy.html

上述展開的一個主要好處是沒有隱式的記憶體配置。像 `lazy`、`and_then` 和 `for_each` 這樣的組合子不會增加那種開銷。然而，一個問題是這裡有一堆巢狀的狀態機（每個組合子都是自己的狀態機）。這代表我們的記憶體表示可能比實際需要的更大，且遍歷需要一些時間。最後，這對 `#[async]` 的實作來說也非常困難！在不尋常的控制流程下，如何實作所有的範式是不清楚的。

在我們繼續探討下面的最終方案之前，值得指出的是，產生 future 的一個流行解決方案是利用綠色執行緒的概念來完全跳過這個問題。使用綠色執行緒，你可以透過簡單地進行上下文切換來暫停一個執行緒，而且不需要產生狀態等，因為配置的堆疊會隱式地保存所有這些狀態。雖然這確實解決了我們「如何轉譯 `#[async]` 函式」的問題，但不幸的是它違反了 Rust 的一般主題——「零成本抽象」，因為額外配置的堆疊可能相當昂貴。

到目前為止，我們有了不錯的語法和大致（雖然困難）的方式來將 `#[async]` 函式轉譯成 future。我們也因為成本問題排除了傳統解決方案如綠色執行緒，所以我們只需要一種方式來輕鬆建立組合子原本模擬的最佳狀態機。

### 狀態機作為「無堆疊協程」

到目前為止，我們其實還沒怎麼提到協程，而這畢竟是本 RFC 的目的！然而，上述動機的意圖是為*為什麼要協程？*提供一個有力的論證。不過，到了這裡，本 RFC 將主要做很多概略性的說明。可以說，編譯器中「無堆疊協程」的功能正是為了產生我們前面想要手寫的狀態機，從而解決了我們的問題！

然而，協程比 future 本身的層級要低一些。無堆疊協程功能不僅可以用於 future，還可以用於其他語言原語如疊代器。因此，讓我們看看原始 `#[async]` 函式的假設性轉譯可能是什麼樣子。請記住，這不是語法的規格說明，只是我們如何撰寫上述程式碼的一種假設性可能。

```rust
fn print_lines() -> impl Future<Item = (), Error = io::Error> {
    CoroutineToFuture(|| {
        let addr = "127.0.0.1:8080".parse().unwrap();
        let tcp = {
            let mut future = TcpStream::connect(&addr);
            loop {
                match future.poll() {
                    Ok(Async::Ready(e)) => break Ok(e),
                    Ok(Async::NotReady) => yield,
                    Err(e) => break Err(e),
                }
            }
        }?;

        let io = BufReader::new(tcp);

        let mut stream = io.lines();
        loop {
            let line = {
                match stream.poll()? {
                    Async::Ready(Some(e)) => e,
                    Async::Ready(None) => break,
                    Async::NotReady => {
                        yield;
                        continue
                    }
                }
            };
            println!("{}", line);
        }

        Ok(())
    })
}
```

這裡最顯著的新增是使用 `yield` 關鍵字。這些被插入以告知編譯器協程應該暫停以便稍後恢復。這裡的暫停恰好發生在 future 本身處於 `NotReady` 狀態時。不過請注意，我們並不是直接操作 future（我們操作的是協程！）。這引出了這個有趣的 `CoroutineToFuture`，它可能看起來像這樣：

```rust
struct CoroutineToFuture<T>(T);

impl<T: Coroutine> Future for CoroutineToFuture {
    type Item = T::Item;
    type Error = T::Error;

    fn poll(&mut self) -> Poll<T::Item, T::Error> {
        match Coroutine::resume(&mut self.0) {
            CoroutineStatus::Return(Ok(result)) => Ok(Async::Ready(result)),
            CoroutineStatus::Return(Err(e)) => Err(e),
            CoroutineStatus::Yield => Ok(Async::NotReady),
        }
    }
}
```

請注意這裡省略了一些細節，但基本概念是我們可以透過一個小型的轉接結構，相當容易地將所有協程轉換為 future。

正如你到此可能已經看出的，我們現在已經解決了程式碼產生的問題！從 `#[async]` 到協程的最後這個轉換，比上面的轉譯要直接得多，而且事實上[已經被實作了][futures-await]。

[futures-await]: https://github.com/alexcrichton/futures-await

為了重新整理我們目前的進展，以下是一些重點：

* Rust 2017 路線圖的目標之一是推動 Rust 在伺服器端的使用。
* 此目標的一個主要部分是為 Rust 實作搭配 future 的 async/await 語法。
* async/await 語法有一個相對直接的語法定義（借鑑自其他語言），使用程序式巨集。
* 程序式巨集本身可以透過使用*無堆疊協程*來產生最佳化的 future。

換句話說：如果編譯器將無堆疊協程實作為一項功能，我們就實現了 async/await 語法！

### 無堆疊協程的特性

到了這裡，我們在討論無堆疊協程時將開始減少對伺服器和非同步 I/O 的強調。不過，將它們作為協程的動機記在心中仍然很重要，因為它們引導了編譯器中協程的設計約束。

概括而言，編譯器中的無堆疊協程將以如下方式實作：

* 沒有隱式的記憶體配置
* 協程由編譯器在內部轉譯為狀態機
* 標準函式庫具有支援協程語言功能所需的 trait/型別。

除此之外，目前沒有太多其他的約束。請注意，async/await 的一個關鍵特性是**無堆疊協程的語法並沒有那麼重要**。換句話說，協程的實作細節實際上不會透過上面的 `#[async]` 和 `await!` 定義暴露出來。它們純粹操作 `Future`，只是在內部使用協程。這代表如果我們都能大致同意 async/await，就不需要為協程的細節爭論和延遲。任何協程的實作都應該能輕鬆適應 async/await 語法。

## 詳細設計
[design]: #detailed-design

好的，希望現在我們都很期待將協程加入編譯器，這樣我們就可以開始在 nightly 頻道上體驗 async/await。然而，本 RFC 明確是一個**實驗性 RFC**，不打算作為穩定化的參考。無堆疊協程不打算在沒有另一份 RFC 的情況下成為 Rust 的穩定功能。然而，由於協程是如此龐大的功能，在 nightly 頻道上測試該功能和收集使用資料是必要的，這意味著我們需要在編譯器中實現一些東西！

本 RFC 與之前的 [RFC 1823] 和 [RFC 1832] 不同之處在於，這個詳細設計章節將大部分不包含產生器的實作細節。這是刻意為之，以避免對協程相關的各種語法細節進行爭論。雖然這些對協程的穩定化至關重要，但如前所述，這些功能對 async/await 的「表面穩定性」是無關的，可以在我們對協程有更多經驗後再決定。

換句話說，本 RFC 的意圖是強調這一點：**我們將專注於透過程序式巨集和協程來新增 async/await**。穩定化的驅動因素是 async/await 在真實世界中的高影響力使用場景，而零成本 future 將是後續工作的整體主題。

然而，值得簡要提及無堆疊協程概念的一些高層級設計目標：

* 協程應該與 libcore 相容。也就是說，它們不應該需要任何類似記憶體配置、intrinsic 等的執行時期支援。
* 因此，協程將大致編譯為一個狀態機，在恢復時向前推進。每當協程 yield 時，它會將自身留在一個可以稍後從 yield 陳述式恢復的狀態。
* 協程的運作方式應該類似於閉包，允許捕獲變數且不強加動態分派成本。每個協程將被獨立編譯（單態化），就像現今閉包的方式一樣。
* 協程還應該支援某種在自身內外傳遞引數的方法。例如，在 yield 時，協程應該能夠 yield 一個值。此外，在恢復時，協程可能希望要求在恢復時傳入一個值。

[RFC 1823]: https://github.com/rust-lang/rfcs/pull/1823
[RFC 1832]: https://github.com/rust-lang/rfcs/pull/1832

作為參考，@Zoxc 已在一個 [rustc 的 fork][fork] 中實作了產生器，這是在動機章節中對 `#[async]` 巨集進行實驗的關鍵踏腳石。這個實作可能最終會成為編譯器中協程的最初實作，但即便如此，它仍可能隨時間改變。

[fork]: https://github.com/Zoxc/rust/tree/gen

一個重要的注意事項是，我們還沒有很多實驗性 RFC 的經驗，所以這個流程對我們來說仍然相對較新！我們希望本 RFC 是較為輕量的，並且能更快地通過 RFC 流程，因為其落地的影響比新增一個穩定語言功能要小得多。

儘管如此，也有一個期望是盡早思考語言功能會遇到的邊界情況，並計畫在事前就準備好一套參考測試套件。沿著這個方向，本 RFC 提出了一份伴隨任何協程初始實作的測試清單。最後，本 RFC 也提出了一份與協程相關的未解答問題清單，這些問題在穩定化之前可能需要被考慮。

##### 開放問題——協程

* 協程的精確語法是什麼？
* 協程在語法上和功能上是如何建構的？
* 與協程相關的 trait 長什麼樣？
* 「coroutine」是最好的名稱嗎？
* 協程是否足以實作疊代器？
* 諸如「協程 trait」、`Future` trait 和 `Iterator` 等各種 trait 如何互動？一致性是否要求存在「包裝結構」的實例？

##### 開放問題——async/await

* 使用語法擴充是否會被認為是在建立一種「子語言」？async/await 的使用在 Rust 中是否感覺自然？
* 在非同步函式的簽名中你確切會寫什麼？你會提到 future 的面向嗎？
* 能否用類似的語法建立 `Stream` 的實作？async/await 搭配協程是否太侷限於 future？

##### 測試——基本用法

* 完全不 yield 而立即回傳結果的協程
* yield 一次然後回傳結果的協程
* 建立一個捕獲值的協程，然後回傳它
* 在一次 yield 後回傳一個捕獲的值
* 協程的銷毀會丟棄被捕獲的變數
* 建立一個協程、不執行它、然後丟棄它
* 協程在捕獲的變數方面像閉包一樣是 `Send` 和 `Sync` 的
* 在一個執行緒上建立協程，在另一個執行緒上執行它

##### 測試——基本編譯失敗

* 協程不能捕獲在協程本身被銷毀之前就被銷毀的資料。
* 捕獲非 `Send` 資料的協程不是 `Send` 的

##### 測試——有趣的控制流程

* 在 `for` 迴圈內 yield 指定次數
* 在 `if` 的一個分支 yield 但另一個不（兩個分支都要測試）
* 在 `for` 迴圈內的 `if` 的一個分支 yield
* 在 `if` 的條件運算式內 yield

##### 測試——panic 安全性

* 在協程中 panic 不會導致一切崩潰
* 恢復一個已 panic 的協程是記憶體安全的
* panic 會正確丟棄區域變數

##### 測試——除錯資訊

* 在 yield 點前後檢查變數能正常運作
* 在 yield 點前後設定中斷點能正常運作

隨時歡迎更多測試建議！

## 如何教學
[how-we-teach-this]: #how-we-teach-this

協程不是，也不會因為本 RFC 而成為穩定的語言功能。它們主要設計為透過 async/await 表示法使用，否則是透明的。因此，目前沒有在 Rust 中教學協程的具體計畫。然而，在穩定化之前必須制定此類計畫。

僅限 nightly 的文件將作為 unstable book 的一部分提供，介紹協程的基本用法和功能，但它可能不會是詳盡的或目前最佳的協程學習資源。

## 缺點
[drawbacks]: #drawbacks

協程本身對編譯器來說是一項重大功能。如果該功能最終未能成功推行，這會帶來維護負擔，而且設計上也可能相當困難。然而，一般認為協程在 future 和 async/await 表示法方面極有可能成功推行，並且很可能會作為穩定的編譯器功能凝聚共識。

## 替代方案
[alternatives]: #alternatives

由於這是一個實驗性 RFC，此處列出的替代方案更多是針對動機而非功能本身的替代方案。沿著這個方向，你可以想像相當多種替代方案來達成本 RFC 所針對的 2017 路線圖目標。在[原始 RFC 討論串][rfc]上有相當多的討論，但一些重點替代方案包括：

* 「有堆疊協程」又稱綠色執行緒。然而，這個策略已在 Rust 的歷史版本中被徹底探索過。Rust 很久以前就有綠色執行緒和 libgreen，後來達成了應該移除它們的共識。這種方法有許多取捨，但可以肯定地說，我們在歷史上確實獲得了大量的實驗和經驗證據！

* 使用者模式排程是另一種沿著綠色執行緒路線的可能性。不幸的是，這並非在所有主流作業系統（Linux/Mac/Windows）中都有實作，因此目前不是一個可行的替代方案。

* [「可恢復運算式」][cpp]是 C++ 中的一個提案，試圖處理 async/await 的一些「傳染性」問題，但目前不清楚它如何適用於 Rust 或有多容易應用。

[rfc]: https://github.com/rust-lang/rfcs/pull/2033
[cpp]: http://www.open-std.org/jtc1/sc22/wg21/docs/papers/2015/p0114r0.pdf

總體而言，雖然有許多替代方案，但最合理的方案已經有了大量的實驗和經驗證據（綠色執行緒/有堆疊協程）。對於次可行的替代方案（無堆疊協程），我們還沒有太多經驗。因此，我們認為現在是時候探索和實驗 M:N 執行緒的替代方案——無堆疊協程，並繼續推進 2017 路線圖目標。

關於探索 async/await 與替代方案的更多背景，也可以在 [RFC 討論串上的一則評論][comment]中找到。

[comment]: https://github.com/rust-lang/rfcs/pull/2033#issuecomment-309603972

## 未解決的問題
[unresolved]: #unresolved-questions

實驗性 RFC 的精確語意、時機和程序仍有些不確定。作為實驗性 RFC 的一部分需要決定哪些問題，與「正式 RFC」需要決定的問題之間的界線可能不太清楚。不過，我們希望能隨著進展逐步改善這個流程！
