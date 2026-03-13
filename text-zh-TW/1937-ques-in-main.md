> 本文為 [RFC 1937](https://rust-lang.github.io/rfcs/1937-ques-in-main.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: ques_in_main
- Start Date: 2017-02-22
- RFC PR: [rust-lang/rfcs#1937](https://github.com/rust-lang/rfcs/pull/1937)
- Rust Issue: [rust-lang/rust#43301](https://github.com/rust-lang/rust/issues/43301)

## 摘要
[summary]: #summary

允許在 `main`、`#[test]` 函式及 doctest 中使用 `?` 運算子。

為了實現這一點，這些函式的回傳型別從 `()` 泛化為一個新的 trait，暫時稱為 `Termination`。libstd 會為部分型別實作此 trait（詳見[下方清單](#standard-impls-of-termination)，部分待定）；應用程式若有需要，也可以自行提供實作。

rustc 不會對函式簽名加入任何魔法。若要在 `main` 或 `#[test]` 函式中使用 `?`，必須自行撰寫 `-> Result<(), ErrorT>`（或其他適當型別）。起初，任何想使用 `?` 的 doctest 也需要自行撰寫隱藏的函式標頭，但最終（詳見下方的[部署計畫](#deployment-plan)）預設的 doctest 範本將會調整，使大多數情況下不再需要這樣做。

[Pre-RFC 討論][pre-rfc]。[先前的 RFC issue][old-issue]。

[pre-rfc]: https://internals.rust-lang.org/t/rfc-mentoring-opportunity-permit-in-main/4600
[old-issue]: https://github.com/rust-lang/rfcs/issues/1176

## 動機
[motivation]: #motivation

目前無法在 `main` 中使用 `?`，因為 `main` 的回傳型別必須是 `()`。這對語言的新使用者來說是一個陷阱，也使「小規模程式設計」變得更複雜。例如，考慮 [Rust Book 中 CSV 解析範例][csv-example] 的一個版本（為求簡短，我省略了部分命令列解析程式碼和 Row 型別的定義）：

``` rust
fn main() {
    let argv = env::args();
    let _ = argv.next();
    let data_path = argv.next().unwrap();
    let city = argv.next().unwrap();

    let file = File::open(data_path).unwrap();
    let mut rdr = csv::Reader::from_reader(file);

    for row in rdr.decode::<Row>() {
        let row = row.unwrap();

        if row.city == city {
            println!("{}, {}: {:?}",
                row.city, row.country,
                row.population.expect("population count"));
        }
    }
}
```

Rust Book 以此作為示範「如何_正確地_處理錯誤」的起點，也就是不使用 `unwrap` 和 `expect`。但假設這是一個供個人使用的程式，你之所以用 Rust 撰寫，只是因為需要處理龐大的資料檔案，而高階腳本語言太慢。你並不特別_在意_正確的錯誤處理，只是想用最少的程式設計工作來完成任務。你希望不必記住這是 `main` 而無法使用 `?`。你想改寫成這樣：

``` rust
fn main() -> Result<(), Box<Error>> {
    let argv = env::args();
    let _ = argv.next();
    let data_path = argv.next()?;
    let city = argv.next()?;

    let file = File::open(data_path)?;
    let mut rdr = csv::Reader::from_reader(file);

    for row in rdr.decode::<Row>() {
        let row = row?;

        if row.city == city {
            println!("{}, {}: {:?}",
                row.city, row.country, row.population?);
        }
    }
    Ok(())
}
```

（需要完全說清楚的是，這並非要_減少_必須撰寫的錯誤處理樣板程式碼；而只是讓 `main` 中的寫法與其他函式相同。）

基於同樣的原因，doctest 和 `#[test]` 函式也無法使用 `?`。對於 `#[test]` 函式來說，這只是不便，和 `main` 的情況一樣，但對於 doctest 來說則是重大問題，因為 doctest 不僅要測試功能，還應展示一般的使用方式。以[標準函式庫中的一個範例][to-socket-addrs]為例：

``` rust
use std::net::UdpSocket;
let port = 12345;
let mut udp_s = UdpSocket::bind(("127.0.0.1", port)).unwrap(); // XXX
udp_s.send_to(&[7], (ip, 23451)).unwrap(); // XXX
```

標記 `XXX` 的那幾行必須使用 `unwrap`，因為 doctest 是 `main` 函式的主體，但在一般使用情境下，它們應該這樣撰寫：

``` rust
let mut udp_s = UdpSocket::bind(("127.0.0.1", port))?;
udp_s.send_to(&[7], (ip, 23451))?;
```

而這正是文件_應該_呈現的內容。文件撰寫者可以透過加入隱藏的自訂 `main` 程式碼來解決這個問題，但他們不應該需要這樣做。

此外，`main` 回傳 `()` 意味著設計為從 Unix shell 或類似環境呼叫的短暫程式，必須包含額外的樣板程式碼才能符合這些環境的慣例，且必須忽略 [`process::exit`][process-exit] 文件中關於解構子無法執行的嚴重警告。（特別是，人們可能會擔心下方的程式不會正確地刷新並關閉 `io::stdout`，和/或無法偵測 `io::stdout` 上延遲的寫入失敗。）一種典型的寫法是：

``` rust
fn inner_main() -> Result<(), ErrorT> {
    // ... stuff which may fail ...
    Ok(())
}

fn main() -> () {
    use std::process::exit;
    use libc::{EXIT_SUCCESS, EXIT_FAILURE};

    exit(match inner_main() {
        Ok(_) => EXIT_SUCCESS,

        Err(ref err) => {
            let progname = get_program_name();
            eprintln!("{}: {}\n", progname, err);

            EXIT_FAILURE
        }
    })
}
```

泛化 `main` 和測試函式的回傳型別可以解決這些問題。

[csv-example]: https://doc.rust-lang.org/book/error-handling.html#case-study-a-program-to-read-population-data
[to-socket-addrs]: https://doc.rust-lang.org/std/net/trait.ToSocketAddrs.html
[process-exit]: https://doc.rust-lang.org/std/process/fn.exit.html

## 詳細設計
[design]: #detailed-design

這個新功能的設計目標，按重要性遞減排列如下：

1. `?` 運算子應可在 `main`、`#[test]` 函式和 doctest 中使用。這意味著這些函式現在需要回傳比 `()` 更豐富的值。
1. 現有的 `fn main() -> ()` 程式碼不應損壞。
1. 在 hosted 環境中，從 `main` 回傳的錯誤_不應_觸發 panic，與語言的一般原則一致：panic 只用於程式錯誤（bug）。
1. 我們應把握這個機會，提升與平台行程終止慣例的一致性。這些慣例通常包括：將「結束狀態碼」傳遞給外部環境的能力、該狀態碼含義的慣例，以及當程式因系統錯誤而失敗時應產生診斷訊息的預期。然而，對於不在乎這些細節的人，我們不應使事情變得更複雜。

目標 1 規定 `main` 的新回傳型別將是 `Result<T, E>`（某些 T 和 E）。為了盡量減少想在 `main` 中開始使用 `?` 的現有程式碼所需的變更，T 應可以是 `()`，但該位置上的其他型別也可能有意義。E 的適當 bound 目前不明確；對於至少 `Error`、`Debug` 和 `Display` 都有合理的論點。本提案選擇 `Display`，主要是因為應用程式錯誤型別不必實作 `Error`。

為了在達成目標 1 的同時達成目標 2，`main` 的回傳型別必須允許因程式而異。這可以透過讓 `start` lang item 對 `()` 和 `Result<(), E>` 都實作的 trait 進行泛型化來處理（[如下所述](#changes-to-lang-start)），doctest 和 `#[test]` 函式也同理。

目標 3 和 4 在很大程度上是實作品質的問題；在程式設計師可見的介面層面，不關心這些細節的人，可透過不破壞現有程式碼（目標 2）以及消除 `main` 與其他函式不同的一個方面（目標 1）來獲得良好服務。

### `Termination` trait
[the-termination-trait]: #the-termination-trait

當 `main` 回傳非平凡的值時，執行環境需要了解兩件事：要印出什麼錯誤訊息（如果有的話），以及要傳遞給 `std::process::exit` 的值。這些自然地封裝在一個 trait 中，我們暫時稱之為 `Termination`，其簽名如下：

``` rust
trait Termination {
    fn report(self) -> i32;
}
```

`report` 是一個只呼叫一次的函式；它會消耗 self。執行環境保證在 `main` 回傳後呼叫此函式，但呼叫時仍可安全地使用 `eprintln!` 或 `io::stderr()` 來印出錯誤訊息。`report` _不一定_要印出錯誤訊息，若不印出，則不會有任何輸出。它回傳的值將被傳遞給 `std::process::exit`，且至少應傳達成功或失敗的概念。回傳型別為 `i32` 以符合 [std::process::exit][]（其可能呼叫 C 函式庫的 `exit` 原語），但（如 `process::exit` 的文件所述）在「大多數類 Unix」作業系統上，此值只有低 8 位元是有效的。

[std::process::exit]: https://doc.rust-lang.org/std/process/fn.exit.html

### Termination 的標準實作
[standard-impls-of-termination]: #standard-impls-of-termination

libstd 至少會加入以下 `Termination` 的實作。（以下程式碼範例使用常數 `EXIT_SUCCESS` 和 `EXIT_FAILURE` 作說明；關於實際數值應為何，請[見下方討論](#values-used-for-success-and-failure)。）前兩個對本提案至關重要：

``` rust
impl Termination for () {
    fn report(self) -> i32 { EXIT_SUCCESS }
}
```

這保持了向下相容性：所有現有程式（使用 `fn main() -> ()`）仍然滿足新的要求（實際上等同於 `fn main() -> impl Termination`，雖然本提案並不實際依賴 impl-trait 回傳型別）。

``` rust
impl<T: Termination, E: Display> Termination for Result<T, E> {
    fn report(self) -> i32 {
        match self {
            Ok(val) => val.report(),
            Err(ref err) => {
                print_diagnostics_for_error(err);
                EXIT_FAILURE
            }
        }
    }
}
```

這使得在 `main` 中使用 `?` 成為可能。型別 bound 比最低要求稍微通用一些：在 `Ok` 位置，我們接受任何滿足 `Termination` 的型別，而不僅僅是 `()`。這是因為，在存在應用程式自訂 `Termination` 實作的情況下，若 `fn main() -> FooT` 可接受但 `fn main() -> Result<FooT, ErrT>` 不行（或反之），會令人感到意外。在 `Err` 側，任何可顯示的型別皆可接受，但其值不影響結束狀態碼；這是因為若明顯的錯誤回傳可以產生成功的結束狀態碼，會令人感到意外。（此限制日後可以放寬。）

請注意，如果 T 是 `Display`，則 `Box<T>` 也是 `Display`，因此不需要對 `Box<Error>` 進行特殊處理。

另外兩個實作並非絕對必要，但對具體已知的使用場景很有價值：

``` rust
impl Termination for ! {
    fn report(self) -> i32 { unreachable!(); }
}
```

這使得打算永久執行的程式可以更具自我說明性：`fn main() -> !` 將滿足 main 回傳型別的 bound。libstd 中可能不需要有此實作的程式碼，因為 `-> !` 已滿足 `-> ()`，但它應出現在參考手冊中，讓人們知道可以這樣做，並且包含此程式碼作為防範措施，以防某個 `main` 儘管聲明不會回傳，卻以某種方式回傳了。

``` rust
impl Termination for bool {
    fn report(self) -> i32 {
        if (self) { EXIT_SUCCESS } else { EXIT_FAILURE }
    }
}
```

此實作允許程式在_不_印出任何診斷訊息的情況下，透過從 `main` 回傳適當的值來向外部環境產生成功和失敗條件，同時也可使用 `?` 來回報_應該_印出診斷訊息的錯誤條件。它的設計對象是那些自行處理幾乎所有錯誤訊息印出工作的進階程式，而不是自行呼叫 `process::exit`。

`print_diagnostics_for_error` 的詳細行為未做規定，但保證會將包含所傳遞物件的 `Display` 文字的診斷訊息寫入 `io::stderr`，且不會無條件呼叫 `panic!`。當傳遞的物件同時實作了 `Error` 和 `Display` 時，若存在 `cause` 鏈，應依序追蹤（這可能需要為 `Result<_, Error>` 提供單獨的 `Termination` 實作，但這只是實作細節）。

### `lang_start` 的變更
[changes-to-lang-start]: #changes-to-lang-start

`start` "lang item"（呼叫 `main` 的函式）接受 `main` 的位址作為引數。其簽名目前為：

``` rust
#[lang = "start"]
fn lang_start(main: *const u8, argc: isize, argv: *const *const u8) -> isize
```

它需要變成泛型，類似於：

``` rust
#[lang = "start"]
fn lang_start<T: Termination>
    (main: fn() -> T, argc: isize, argv: *const *const u8) -> !
```

（注意：目前的 `isize` 回傳型別是不正確的。就現狀而言，正確的回傳型別應是 `libc::c_int`。我們可以藉由要求 `lang_start` 自行呼叫 `process::exit` 或等效函式來迴避這整個問題；這也向不依賴 C 執行環境的目標邁進一步。）

典型「hosted」環境的實作將類似於：

``` rust
#[lang = "start"]
fn lang_start<T: Termination>
    (main: fn() -> T, argc: isize, argv: *const *const u8) -> !
{
    use panic;
    use sys;
    use sys_common;
    use sys_common::thread_info;
    use thread::Thread;

    sys::init();

    sys::process::exit(unsafe {
        let main_guard = sys::thread::guard::init();
        sys::stack_overflow::init();

        // Next, set up the current Thread with the guard information we just
        // created. Note that this isn't necessary in general for new threads,
        // but we just do this to name the main thread and to give it correct
        // info about the stack bounds.
        let thread = Thread::new(Some("main".to_owned()));
        thread_info::set(main_guard, thread);

        // Store our args if necessary in a squirreled away location
        sys::args::init(argc, argv);

        // Let's run some code!
        let exitcode = panic::catch_unwind(|| main().report())
            .unwrap_or(101);

        sys_common::cleanup();
        exitcode
    });
}
```

### doctest 的變更
[changes-to-doctests]: #changes-to-doctests

簡單的 doctest 構成一個 `main` 函式的主體，因此只需對 rustdoc 進行小幅修改：當 `maketest` 判斷需要為 `main` 插入函式標頭時，它現在將輸出：

``` rust
fn main () -> Result<(), ErrorT> {
   ...
   Ok(())
}
```

`ErrorT` 的具體值將在[部署期間](#deployment-plan)確定。這個標頭對於沒有任何 `?` 用法的函式主體也能正確運作，因此 rustdoc 不需要解析每個函式主體；它可以無條件地使用此標頭。

若 doctest 自行指定了 `main` 的函式標頭（可見或不可見），則程式設計師有責任為其提供適當的型別簽名，就像一般的 `main` 一樣。

### `#[test]` 測試執行環境的變更
[changes-to-the-test-harness]: #changes-to-the-test-harness

具有豐富回傳值的測試函式，其適當語意是直觀的：呼叫回傳值上的 `report` 方法。若 `report` 回傳非零值，則測試失敗。（可選地，遵循 Automake 的慣例，結束碼 77 表示「此測試在此環境中無法有意義地執行」。）

對測試執行環境的必要變更較為複雜，因為它支援六種不同的測試函式型別簽名：

``` rust
pub enum TestFn {
    StaticTestFn(fn()),
    StaticBenchFn(fn(&mut Bencher)),
    StaticMetricFn(fn(&mut MetricMap)),
    DynTestFn(Box<FnBox<()>>),
    DynMetricFn(Box<for<'a> FnBox<&'a mut MetricMap>>),
    DynBenchFn(Box<TDynBenchFn + 'static>),
}
```

所有這些都需要泛化，以允許任何實作 `Termination` 的回傳型別。同時，仍然需要能夠將 `TestFn` 實例放入靜態陣列中。

對於靜態情況，我們可以透過內建巨集生成包裝函式來完全避免修改測試執行環境。例如，給定：

``` rust
#[test]
fn test_the_thing() -> Result<(), io::Error> {
    let state = setup_the_thing()?; // expected to succeed
    do_the_thing(&state)?;          // expected to succeed
}

#[bench]
fn bench_the_thing(b: &mut Bencher) -> Result<(), io::Error> {
    let state = setup_the_thing()?;
    b.iter(|| {
        let rv = do_the_thing(&state);
        assert!(rv.is_ok(), "do_the_thing returned {:?}", rv);
    });
}
```

巨集展開後會得到：

``` rust
fn test_the_thing_inner() -> Result<(), io::Error> {
    let state = setup_the_thing()?; // expected to succeed
    do_the_thing(&state)?;          // expected to succeed
}

#[test]
fn test_the_thing() -> () {
    let rv = test_the_thing_inner();
    assert_eq!(rv.report(), 0);
}

fn bench_the_thing_inner(b: &mut Bencher) -> Result<(), io::Error> {
    let state = setup_the_thing()?;
    b.iter(|| {
        let rv = do_the_thing(&state);
        assert!(rv.is_ok(), "do_the_thing returned {:?}", rv);
    });
}

#[bench]
fn bench_the_thing(b: &mut Bencher) -> () {
    let rv = bench_the_thing_inner();
    assert_eq!(rv.report(), 0);
}
```

`StaticMetricFn` 同理（未顯示範例，因為我在標準函式庫中找不到任何實際_使用_ `MetricMap` 的案例，所以不知道使用方式為何）。

我們無法為動態測試合成這樣的包裝函式。我們可以使用 trait 物件讓執行環境呼叫 `Termination::report`：例如，假設 `runtest::run` 回傳一個 `Termination` 型別，我們會得到類似於：

``` rust
pub fn make_test_closure(config: &Config, testpaths: &TestPaths)
        -> test::TestFn {
    let config = config.clone();
    let testpaths = testpaths.clone();
    test::DynTestFn(Box::new(move |()| -> Box<Termination> {
       Box::new(runtest::run(config, &testpaths))
    }))
}
```

但這並不比直接在閉包內部檢查結果好多少：

``` rust
pub fn make_test_closure(config: &Config, testpaths: &TestPaths)
        -> test::TestFn {
    let config = config.clone();
    let testpaths = testpaths.clone();
    test::DynTestFn(Box::new(move |()| {
       let rv = runtest::run(config, &testpaths);
       assert_eq(rv.report(), 0);
    }))
}
```

考慮到動態測試沒有文件說明且很少使用（我在標準函式庫中能找到的唯一案例是作為 libtest 本身內部的轉接機制，以及 compiletest 執行環境），我認為目前最合理的做法是不支援動態測試的豐富回傳值。

### nostd 環境中的 `main`
[main-in-nostd-environments]: #main-in-nostd-environments

部分 no-std 環境確實有「行程執行後結束」的概念，但沒有「結束狀態碼」的概念。在這種情況下，`process::exit` 可能已經忽略其引數，因此 `main` 和 `start` lang item 不需要變更。同樣地，在沒有「錯誤訊息」概念的環境中，`io::stderr()` 可能已經指向位元桶（bit bucket），因此 `report` 函式可以繼續使用 `eprintln!`。

還有一些環境中，[從 `main` 回傳本身就構成_錯誤_][divergent-main]。例如，如果你正在實作作業系統核心，可能根本無處可返回。此時你希望 `main` 回傳 `!` 以外的任何東西都是編譯期錯誤。如果一切實作正確，這類環境應能透過省略所有標準 `Termination` 實作（除了 `!` 的實作之外）來達到這個效果。也許還應有一個編譯器勾點，讓這類環境能拒絕讓你自行實作 `Termination`。

[divergent-main]: https://internals.rust-lang.org/t/allowing-for-main-to-be-divergent-in-embedded-environments/4717

### 標準 Termination 實作所使用的 `EXIT_SUCCESS` 和 `EXIT_FAILURE` 值
[values-used-for-success-and-failure]: #values-used-for-success-and-failure

C 標準只規定 `0`、`EXIT_SUCCESS` 和 `EXIT_FAILURE` 作為 [`exit`][exit.3] 原語的引數。它不要求 `EXIT_SUCCESS` 為零，但要求 `exit(0)` 與 `exit(EXIT_SUCCESS)` 具有相同的_效果_。POSIX 要求 `EXIT_SUCCESS` 為零，我所知道的唯一一個 `EXIT_SUCCESS` _不是_零的歷史 C 實作是 VAX/VMS，這對 Rust 來說可能不是一個相關的可攜性目標。`EXIT_FAILURE` 只要求（C 中隱含地，POSIX 中明確地）為非零。它_通常_是 1；我沒有進行過徹底的調查，以確認它是否曾經是其他值。

在 Unix 和 Windows 生態系統中，有幾種半相互衝突的慣例，為特定的非零結束碼賦予含義。在標準函式庫中加入對這些慣例的一些支援可能是有意義的（例如，提供與 [`sysexits.h`][sysexits] 相同常數的模組），但這超出了本 RFC 的範圍。在本 RFC 的脈絡下，_重要的_是讓 `Termination` 的標準實作不妨礙任何想使用這些慣例的程式。因此，我提議所有標準實作的 `report` 函式應使用 0 表示成功，2 表示失敗。（重要的是不要使用 1，儘管 `EXIT_FAILURE` 通常是 1，因為某些現有程式（特別是 [`grep`][grep.1]）給 1 賦予了特定含義；據我所知，2 在任何地方都沒有特定含義。）

[exit.3]: http://www.cplusplus.com/reference/cstdlib/exit/
[sysexits]: https://www.freebsd.org/cgi/man.cgi?query=sysexits
[grep.1]: http://pubs.opengroup.org/onlinepubs/9699919799/utilities/grep.html

## 部署計畫
[deployment-plan]: #deployment-plan

這是一個複雜的功能；它需要兩個大致正交的功能開關和一個多階段的部署序列。

第一個功能開關是 `#![feature(rich_main_return)]`，必須啟用才能撰寫回傳 `()` 以外型別的 main 函式、測試函式或 doctest。這不是一般的不穩定功能標注；它與 lint 檢查更為相似，可能需要以此方式實作。這個功能可能在初始實作後的一兩個版本內就能穩定下來。

第二個功能開關是 `#![feature(termination_trait)]`，必須啟用才能_明確_使用 `Termination` trait，無論是撰寫新的實作，還是直接呼叫 `report`。然而，僅僅從 main、測試函式等回傳豐富的值並_不_需要啟用此功能開關（因為呼叫 `report` 的程式碼在標準函式庫中）。我_認為_這是在 `Termination` 上加入一般不穩定功能標注的語意，並在標準函式庫內部適當地使用此標注。此功能在 `rich_main_return` 功能穩定後至少應等待一個完整版本才穩定，因為它有更複雜的向下相容性影響，而且使用頻率不高，需要更多時間積累經驗。

除了這些功能開關之外，rustdoc 最初不會改變其 `main` 的範本。若要在 doctest 中使用 `?`，起初必須讓 doctest 自行指定函式標頭。例如，[「動機」小節](#motivation)中的 `ToSocketAddrs` 範例最初需要撰寫成：

``` rust
/// # #![feature(rich_main_return)]
/// # fn main() -> Result<(), io::Error> {
/// use std::net::UdpSocket;
/// let port = 12345;
/// let mut udp_s = UdpSocket::bind(("127.0.0.1", port))?;
/// udp_s.send_to(&[7], (ip, 23451))?;
/// # Ok(())
/// # }
```

在足夠多的 doctest 更新之後，我們可以調查它們，以了解 doctest main 最合適的預設函式簽名是什麼，只有到那時才應更改 rustdoc 的範本。（理想情況下，這應與 `rich_main_return` 穩定同步發生，但可能需要等更長時間，取決於人們更改其 doctest 的積極程度。）

## 如何教學
[how-we-teach-this]: #how-we-teach-this

這應該與 `?` 運算子和錯誤處理一起教學。libstd 中的標準 `Termination` 實作意味著可能失敗的簡單程式不需要做任何特殊處理。

``` rust
fn main() -> Result<(), io::Error> {
    let mut stdin = io::stdin();
    let mut raw_stdout = io::stdout();
    let mut stdout = raw_stdout.lock();
    for line in stdin.lock().lines() {
        stdout.write(line?.trim().as_bytes())?;
        stdout.write(b"\n")?;
    }
    stdout.flush()
}
```

關心其錯誤訊息確切結構的程式仍然需要主要在 `main` 中進行錯誤回報。回到 [CSV 解析範例][csv-example]，「專業版」的程式可能看起來像這樣（假設 `AppError` 定義涉及的所有樣板程式碼就在螢幕上方；同時假設 `impl Termination for bool` 已可用）：

``` rust
struct Args {
    progname: String,
    data_path: PathBuf,
    city: String
}

fn parse_args() -> Result<Args, AppError> {
    let argv = env::args_os();
    let progname = argv.next().into_string()?;
    let data_path = PathBuf::from(argv.next());
    let city = argv.next().into_string()?;
    if let Some(_) = argv.next() {
        return Err(UsageError("too many arguments"));
    }
    Ok(Args { progname, data_path, city })
}

fn process(city: &String, data_path: &Path) -> Result<Args, AppError> {
    let file = File::open(args.data_path)?;
    let mut rdr = csv::Reader::from_reader(file);

    for row in rdr.decode::<Row>() {
        let row = row?;

        if row.city == city {
            println!("{}, {}: {:?}",
                row.city, row.country, row.population?);
        }
    }
}

fn main() -> bool {
    match parse_args() {
        Err(err) => {
            eprintln!("{}", err);
            false
        },
        Ok(args) => {
            match process(&args.city, &args.data_path) {
                Err(err) => {
                    eprintln!("{}: {}: {}",
                              args.progname, args.data_path, err);
                    false
                },
                Ok(_) => true
            }
        }
    }
}
```

詳細的錯誤處理教學可以從快速且不精緻的版本逐步建立至此。請注意，這裡並沒有在 main 中使用 `?`，但_確實_使用了泛化的 `main` 回傳值。`catch` 區塊功能（[RFC #243][rfc243] 的一部分，與 `?` 一起；[issue #39849][issue39849]）很可能可以縮短這個 `main`，和/或將 `parse_args` 和 `process` 內聯回去。

教學範例應在教學到解釋為何 `panic!` 和 `unwrap` 不適用於「一般錯誤」之前，仍以 `fn main() -> ()` 作為開頭。`Termination` trait 也應在此時說明，以闡明_如何_將 `main` 回傳的 `Result` 轉變為錯誤訊息和結束狀態碼，但作為大多數程式不需要直接處理的事物。

一旦 doctest 的預設範本更改後，doctest 範例就可以自由使用 `?` 而無需任何額外的樣板程式碼，但涉及 `?` 的 `#[test]` 範例將需要調整其樣板程式碼。

[rfc243]: https://github.com/rust-lang/rfcs/blob/master/text/0243-trait-based-exception-handling.md
[issue39849]: https://github.com/rust-lang/rust/issues/39849

## 缺點
[drawbacks]: #drawbacks

泛化 `main` 的回傳型別會使 libstd 和/或編譯器變得更複雜。它也為完全的語言新手在學習錯誤處理時增加了一件需要記住的事。另一方面，從其他語言轉來 Rust 的人，可能會發現這比現狀_更不_令人意外。

## 替代方案
[alternatives]: #alternatives

什麼都不做；繼續忍受這個陷阱、遵循平台慣例所需的額外樣板程式碼，以及人們因為 `panic!` 比較省事而用它來回報普通錯誤的情況。「範本專案」（例如 [quickstart][]）意味著不需要手動撰寫所有樣板程式碼，但它仍然存在。

[quickstart]: https://github.com/rusttemplates/quickstart

## 未解決的問題
[unresolved]: #unresolved-questions

我們需要決定新 trait 的名稱。pre-RFC 討論串中提出的名稱有 `Terminate`（我覺得還可以，但改為 `Termination` 因為值 trait 應為名詞），以及 `Fallible`（感覺太過泛泛，但如果有其他用途的話或許可以？）。相關地，`Termination` 在現有標準函式庫中可能有其他用途，但我目前想不到任何一個。（Thread join 在 [pre-RFC][pre-rfc] 中被提及，但它已可中繼任何 `Send` 的型別，所以我看不出在那裡有什麼附加價值。）

我們可能在部署過程中發現需要更多的 `Termination` 實作。rustdoc 的預設 `main` 範本應使用什麼型別的問題，明確推遲至部署期間決定。

本提案的某些元件可能屬於 libcore，但請注意 `start` lang item 不在 libcore 中。將部分內容從 libstd 移至 libcore 應該不成問題，這可以留待日後進行。

如果能找到方法在_動態_測試執行環境測試中啟用 `?` 的使用，那就太好了，但我認為這不是緊迫的問題。

本 RFC 中的所有程式碼範例都需要審查其正確性和慣用法的適當性。

## 相關提案
[related-proposals]: #related-proposals

本提案原本包含對 `process::ExitStatus` 的變更，旨在使其可作為 `main` 的回傳型別。這部分現已獨立出來成為自己的 [pre-RFC][exit-status-pre]，以便我們在不阻礙本專案的情況下，有充裕的時間處理超越 C 的簡單成功/失敗二元對立所涉及的可攜性問題。

有一個待決提案要[泛化 `?`][try-trait]（另見 RFC issues [#1718][rfc-i1718] 和 [#1859][rfc-i1859]）；我認為它與本提案大致上是正交的，但我們應確保它們不衝突，也應確認是否需要更多 `Termination` 的實作才能使它們良好地協作。

還有一個待決提案，旨在透過[自動將函式末端的回傳值包裝在 `Ok` 中][autowrap-return]來改善使用 `?` 的函式之人體工學；它與本提案相容，但並非必要，也不會造成衝突。

[exit-status-pre]: https://internals.rust-lang.org/t/mini-pre-rfc-redesigning-process-exitstatus/5426
[try-trait]: https://github.com/nikomatsakis/rfcs/blob/try-trait/text/0000-try-trait.md
[rfc-i1718]: https://github.com/rust-lang/rfcs/issues/1718
[rfc-i1859]: https://github.com/rust-lang/rfcs/issues/1859
[autowrap-return]: https://internals.rust-lang.org/t/pre-rfc-throwing-functions/5419
