> 本文為 [RFC 2091](https://rust-lang.github.io/rfcs/2091-inline-semantic.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `track_caller`
- Start Date: 2017-07-31
- RFC PR: [rust-lang/rfcs#2091](https://github.com/rust-lang/rfcs/pull/2091)
- Rust Issue: [rust-lang/rust#47809](https://github.com/rust-lang/rust/issues/47809)

----

## 摘要
[summary]: #summary

透過以下變更，在 `{Option, Result}::{unwrap, expect}` 的 panic 中啟用精確的呼叫者位置回報：

1. 支援 `#[track_caller]` 函式屬性，保證函式可以存取呼叫者資訊。
2. 新增內建函式 `caller_location()`（安全包裝：`Location::caller()`）來取得呼叫者的原始碼位置。

範例：

```rust
#![feature(track_caller)]
use std::panic::Location;

#[track_caller]
fn unwrap(self) -> T {
    panic!("{}: oh no", Location::caller());
}

let n: Option<u32> = None;
let m = n.unwrap();
```

<!-- TOC updateOnSave:false -->

- [摘要](#summary)
- [動機](#motivation)
- [導覽級說明](#guide-level-explanation)
    - [讓我們重新實作 `unwrap()`](#lets-reimplement-unwrap)
    - [追蹤呼叫者](#track-the-caller)
    - [Location 型別](#location-type)
    - [追蹤器的傳播](#propagation-of-tracker)
    - [為何使用隱式呼叫者位置](#why-do-we-use-implicit-caller-location)
- [參考級說明](#reference-level-explanation)
    - [會 panic 的標準函式調查](#survey-of-panicking-standard-functions)
    - [程序式屬性巨集](#procedural-attribute-macro)
    - [重新導向（MIR 內聯）](#redirection-mir-inlining)
    - [標準函式庫](#standard-libraries)
    - [「我的錯」vs「你的錯」](#my-fault-vs-your-fault)
    - [位置細節控制](#location-detail-control)
- [缺點](#drawbacks)
    - [程式碼膨脹](#code-bloat)
    - [狹窄的解決範圍](#narrow-solution-scope)
    - [令人困惑的作用域規則](#confusing-scoping-rule)
- [理由與替代方案](#rationale-and-alternatives)
    - [理由](#rationale)
    - [替代方案](#alternatives)
        - [🚲 各種命名 🚲](#-name-of-everything-)
        - [使用 ABI 取代屬性](#using-an-abi-instead-of-an-attribute)
        - [重新利用 `file!()`、`line!()`、`column!()`](#repurposing-file-line-column)
        - [內聯 MIR](#inline-mir)
        - [預設函式引數](#default-function-arguments)
        - [語義內聯](#semantic-inlining)
        - [契約式設計](#design-by-contract)
    - [不可行的替代方案](#non-viable-alternatives)
        - [巨集](#macros)
        - [回溯](#backtrace)
        - [`SourceContext` 泛型參數](#sourcecontext-generic-parameter)
- [未解決的問題](#unresolved-questions)

<!-- /TOC -->

## 動機
[motivation]: #motivation

眾所周知，`unwrap()` 回報的錯誤訊息毫無用處：

```text
thread 'main' panicked at 'called `Option::unwrap()` on a `None` value', /checkout/src/libcore/option.rs:335
note: Run with `RUST_BACKTRACE=1` for a backtrace.
```

已有許多討論（[a]、[b]、[c]）希望 `unwrap()` 及相關函式能提供更好的資訊來定位 panic。[RFC 1669] 嘗試透過在標準函式庫中引入 `unwrap!(x)` 巨集來解決此問題，但由於 `x.unwrap()` 的慣例已根深蒂固而被關閉。

本 RFC 在不要求使用者採用新慣例的情況下，將行號資訊引入 `unwrap()`，也就是說，使用者應該能在不修改任何原始碼的情況下看到精確的位置。

## 導覽級說明
[guide-level-explanation]: #guide-level-explanation

### 讓我們重新實作 `unwrap()`

`unwrap()` 和 `expect()` 是 `Option` 和 `Result` 上的兩個方法，常用於當你*確信*它們包含成功值並想要提取時。

```rust
// 1.rs
use std::env::args;
fn main() {
    println!("args[1] = {}", args().nth(1).unwrap());
    println!("args[2] = {}", args().nth(2).unwrap());
    println!("args[3] = {}", args().nth(3).unwrap());
}
```

如果假設是錯誤的，它們會 panic 並告訴你遇到了非預期的錯誤。

```text
$ ./1
thread 'main' panicked at 'called `Option::unwrap()` on a `None` value', 1.rs:4:29
note: Run with `RUST_BACKTRACE=1` for a backtrace.

$ ./1 arg1
args[1] = arg1
thread 'main' panicked at 'called `Option::unwrap()` on a `None` value', 1.rs:5:29
note: Run with `RUST_BACKTRACE=1` for a backtrace.

$ ./1 arg1 arg2
args[1] = arg1
args[2] = arg2
thread 'main' panicked at 'called `Option::unwrap()` on a `None` value', 1.rs:6:29
note: Run with `RUST_BACKTRACE=1` for a backtrace.

$ ./1 arg1 arg2 arg3
args[1] = arg1
args[2] = arg2
args[3] = arg3
```

假設你對這些內建函式不滿意，例如你想要提供替代的錯誤訊息：

```rust
// 2.rs
use std::env::args;
pub fn my_unwrap<T>(input: Option<T>) -> T {
    match input {
        Some(t) => t,
        None => panic!("nothing to see here, move along"),
    }
}
fn main() {
    println!("args[1] = {}", my_unwrap(args().nth(1)));
    println!("args[2] = {}", my_unwrap(args().nth(2)));
    println!("args[3] = {}", my_unwrap(args().nth(3)));
}
```

然而，這個簡單的實作只會回報 `my_unwrap` 內部發生的 panic。這相當沒用，因為做出錯誤假設的是 `my_unwrap` 的呼叫者！

```text
$ ./2
thread 'main' panicked at 'nothing to see here, move along', 2.rs:5:16
note: Run with `RUST_BACKTRACE=1` for a backtrace.

$ ./2 arg1
args[1] = arg1
thread 'main' panicked at 'nothing to see here, move along', 2.rs:5:16
note: Run with `RUST_BACKTRACE=1` for a backtrace.

$ ./2 arg1 arg2
args[1] = arg1
args[2] = arg2
thread 'main' panicked at 'nothing to see here, move along', 2.rs:5:16
note: Run with `RUST_BACKTRACE=1` for a backtrace.

$ ./2 arg1 arg2 arg3
args[1] = arg1
args[2] = arg2
args[3] = arg3
```

最簡單的解法需要使用者提供 `file!()`、`line!()` 和 `column!()`。稍微更符合人體工學的解法是將 `my_unwrap` 改為巨集，讓這些常數可以自動提供。

```rust
pub fn my_unwrap_at_source_location<T>(input: Option<T>, file: &str, line: u32, column: u32) -> T {
    match input {
        Some(t) => t,
        None => panic!("nothing to see at {}:{}:{}, move along", file, line, column),
    }
}

macro_rules! my_unwrap {
    ($input:expr) => {
        my_unwrap_at_source_location($input, file!(), line!(), column!())
    }
}
println!("args[1] = {}", my_unwrap!(args().nth(1)));
//                                ^ tell user to add an `!`.
...
```

如果你已經發布了擁有數千名使用者的 `my_unwrap` crate，並且想要維持 API 穩定性怎麼辦？在 Rust 1.XX 之前，內建的 `unwrap()` 也有同樣的問題！

### 追蹤呼叫者

`my_unwrap!` 巨集能運作的原因是它每次被使用時都會複製貼上整個巨集定義的內容。

```rust
println!("args[1] = {}", my_unwrap!(args().nth(1)));
println!("args[2] = {}", my_unwrap!(args().nth(2)));
...

// is equivalent to:

println!("args[1] = {}", my_unwrap(args().nth(1), file!(), line!(), column!()));
println!("args[1] = {}", my_unwrap(args().nth(2), file!(), line!(), column!()));
...
```

如果我們能指示編譯器自動填入檔案、行號和欄號呢？Rust 1.YY 正是為此引入了 `#[track_caller]` 屬性：

```rust
// 3.rs
#![feature(track_caller)]
use std::env::args;
#[track_caller]  // <-- Just add this!
pub fn my_unwrap<T>(input: Option<T>) -> T {
    match input {
        Some(t) => t,
        None => panic!("nothing to see here, move along"),
    }
}
fn main() {
    println!("args[1] = {}", my_unwrap(args().nth(1)));
    println!("args[2] = {}", my_unwrap(args().nth(2)));
    println!("args[3] = {}", my_unwrap(args().nth(3)));
}
```

現在我們已經真正重現了內建 `unwrap()` 的實作方式。

```text
$ ./3
thread 'main' panicked at 'nothing to see here, move along', 3.rs:12:29
note: Run with `RUST_BACKTRACE=1` for a backtrace.

$ ./3 arg1
args[1] = arg1
thread 'main' panicked at 'nothing to see here, move along', 3.rs:13:29
note: Run with `RUST_BACKTRACE=1` for a backtrace.

$ ./3 arg1 arg2
args[1] = arg1
args[2] = arg2
thread 'main' panicked at 'nothing to see here, move along', 3.rs:14:29
note: Run with `RUST_BACKTRACE=1` for a backtrace.

$ ./3 arg1 arg2 arg3
args[1] = arg1
args[2] = arg2
args[3] = arg3
```

`#[track_caller]` 是上一節所見方法的自動化版本。該屬性會將 `my_unwrap` 複製到一個新函式 `my_unwrap_at_source_location`，該函式接受呼叫者的位置作為額外引數。該屬性同時指示編譯器在看到 `my_unwrap(x)` 時將其替換為 `my_unwrap_at_source_location(x, file!(), line!(), column!())`（某種程度上）。這讓我們能在維持穩定性保證的同時，讓使用者只需重新編譯即可獲得新行為。

### Location 型別

讓我們增強 `my_unwrap`，使其在 panic 前也將訊息記錄到日誌檔。我們需要將呼叫者的位置作為一個值取得。這可以透過 `Location::caller()` 方法來支援：

```rust
use std::panic::Location;
#[track_caller]
pub fn my_unwrap<T>(input: Option<T>) -> T {
    match input {
        Some(t) => t,
        None => {
            let location = Location::caller();
            println!("unwrapping a None from {}:{}", location.file(), location.line());
            panic!("nothing to see here, move along")
        }
    }
}
```

### 追蹤器的傳播

當你的 `#[track_caller]` 函式呼叫另一個 `#[track_caller]` 函式時，呼叫者位置會向下傳播：

```rust
use std::panic::Location;
#[track_caller]
pub fn my_get_index<T>(input: &[T], index: usize) -> &T {
    my_unwrap(input.get(index))        // line 4
}
indirectly_unwrap(None);    // line 6
```

當你執行這段程式碼時，panic 會指向第 6 行（原始呼叫者），而不是第 4 行（`my_get_index` 呼叫 `my_unwrap` 的地方）。當函式庫函式被標記為 `#[track_caller]` 時，預期該函式很短，且不含任何邏輯錯誤。這使我們能在失敗時始終追蹤到呼叫者。

如果確實需要指向本地位置的 panic，你可以透過將程式碼包裝在無法追蹤呼叫者的閉包中來解決：

```rust
#[track_caller]
pub fn my_get_index<T>(input: &[T], index: usize) -> &T {
    (|| {
        my_unwrap(input.get(index))
    })()
}
```

### 為何使用隱式呼叫者位置

如果你正在同時學習 Rust 和其他語言，你可能會好奇 Rust 為何以如此奇特的方式取得呼叫者資訊。有兩個限制迫使我們採用此解決方案：

1. 對堆疊回溯的程式化存取通常用於 Python 和 Java 等直譯式或執行期負擔較重的語言。然而，堆疊回溯不適合作為 Rust 等系統語言的唯一解決方案，因為最佳化通常會折疊多層函式呼叫。在某些嵌入式系統中，回溯甚至可能不可用！

2. 使用預設函式引數配合一般引數的解決方案通常用於不執行高於陳述式層級推斷的語言，例如 Swift 和 C#。Rust（目前）不支援預設函式引數或函式多載，因為它們會干擾型別推斷，因此這類解決方案被排除。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 會 panic 的標準函式調查

許多標準函式可能會 panic。這些被分為三類，取決於它們是否應該接收呼叫者資訊（儘管有相關的內聯成本）。

函式清單並非詳盡無遺，只包含文件中有「Panics」段落的函式。

1. **必須具備。** 這些函式被設計用來產生 panic，或者使用頻率極高，以至於指出 panic 發生在它們之中通常不提供有用的資訊。

    | 函式 | Panic 條件 |
    |:---------|:----------------|
    | `Option::expect` | self 為 None |
    | `Option::unwrap` | self 為 None |
    | `Result::expect_err` | self 為 Ok |
    | `Result::expect` | self 為 Err |
    | `Result::unwrap_err` | self 為 Ok |
    | `Result::unwrap` | self 為 Err |
    | `[T]::index_mut` | 範圍超出界限 |
    | `[T]::index` | 範圍超出界限 |
    | `BTreeMap::index` | 鍵未找到 |
    | `HashMap::index` | 鍵未找到 |
    | `str::index_mut` | 範圍超出界限或不在字元邊界上 |
    | `str::index` | 範圍超出界限或不在字元邊界上 |
    | `VecDeque::index_mut` | 索引超出界限 |
    | `VecDeque::index` | 索引超出界限 |

2. **有的話很好。** 這些函式不常使用，或者 panic 條件相當罕見。通常 panic 資訊包含足夠的線索來修復錯誤，不需要回溯。內聯它們會在沒有太多好處的情況下使二進位檔大小膨脹。

    <details><summary>第 2 類函式清單</summary>

    | 函式 | Panic 條件 |
    |:---------|:----------------|
    | `std::env::args` | 非 UTF-8 值 |
    | `std::env::set_var` | 無效的鍵或值 |
    | `std::env::vars` | 非 UTF-8 值 |
    | `std::thread::spawn` | 作業系統建立執行緒失敗 |
    | `[T]::clone_from_slice` | 切片長度不同 |
    | `[T]::copy_from_slice` | 切片長度不同 |
    | `[T]::rotate` | 索引超出界限 |
    | `[T]::split_at_mut` | 索引超出界限 |
    | `[T]::swap` | 索引超出界限
    | `BinaryHeap::reserve_exact` | 容量溢位 |
    | `BinaryHeap::reserve` | 容量溢位 |
    | `Duration::new` | 算術溢位 |
    | `HashMap::reserve` | 容量溢位 |
    | `HashSet::reserve` | 容量溢位 |
    | `i32::overflowing_div` | 除數為零 |
    | `i32::overflowing_rem` | 除數為零 |
    | `i32::wrapping_div` | 除數為零 |
    | `i32::wrapping_rem` | 除數為零 |
    | `Instance::duration_since` | 時間倒流 |
    | `Instance::elapsed` | 時間倒流 |
    | `Iterator::count` | 迭代器極長 |
    | `Iterator::enumerate` | 迭代器極長 |
    | `Iterator::position` | 迭代器極長 |
    | `Iterator::product` | debug 建置中算術溢位 |
    | `Iterator::sum` | debug 建置中算術溢位 |
    | `LinkedList::split_off` | 索引超出界限 |
    | `LocalKey::with` | TLS 已被銷毀 |
    | `RawVec::double_in_place` | 容量溢位 |
    | `RawVec::double` | 容量溢位 |
    | `RawVec::reserve_exact` | 容量溢位 |
    | `RawVec::reserve_in_place` | 容量溢位 |
    | `RawVec::reserve` | 容量溢位 |
    | `RawVec::shrink_to_fit` | 給定量大於目前容量 |
    | `RawVec::with_capacity` | 容量溢位 |
    | `RefCell::borrow_mut` | 已有借用或可變借用處於活動狀態 |
    | `RefCell::borrow` | 已有可變借用處於活動狀態 |
    | `str::split_at_mut` | 範圍超出界限或不在字元邊界上 |
    | `str::split_at` | 範圍超出界限或不在字元邊界上 |
    | `String::drain` | 範圍超出界限或不在字元邊界上 |
    | `String::insert_str` | 索引超出界限或不在字元邊界上 |
    | `String::insert` | 索引超出界限或不在字元邊界上 |
    | `String::remove` | 索引超出界限或不在字元邊界上 |
    | `String::reserve_exact` | 容量溢位 |
    | `String::reserve` | 容量溢位 |
    | `String::splice` | 範圍超出界限或不在字元邊界上 |
    | `String::split_off` | 索引超出界限或不在字元邊界上 |
    | `String::truncate` | 不在字元邊界上 |
    | `Vec::append` | 容量溢位 |
    | `Vec::drain` | 範圍超出界限 |
    | `Vec::insert` | 索引超出界限 |
    | `Vec::push` | 容量溢位 |
    | `Vec::remove` | 索引超出界限 |
    | `Vec::reserve_exact` | 容量溢位 |
    | `Vec::reserve` | 容量溢位 |
    | `Vec::splice` | 範圍超出界限 |
    | `Vec::split_off` | 索引超出界限 |
    | `Vec::swap_remove` | 索引超出界限 |
    | `VecDeque::append` | 容量溢位 |
    | `VecDeque::drain` | 範圍超出界限 |
    | `VecDeque::insert` | 索引超出界限 |
    | `VecDeque::reserve_exact` | 容量溢位 |
    | `VecDeque::reserve` | 容量溢位 |
    | `VecDeque::split_off` | 索引超出界限 |
    | `VecDeque::swap` | 索引超出界限 |
    | `VecDeque::with_capacity` | 容量溢位 |

    </details>

3. **不需要。** 這些函式的 panic 表示愚蠢的程式設計師錯誤，且 panic 本身包含足夠的線索讓程式設計師找出錯誤來源。

    <details><summary>第 3 類函式清單</summary>

    | 函式 | Panic 條件 |
    |:---------|:----------------|
    | `std::atomic::fence` | 使用無效的原子排序 |
    | `std::char::from_digit` | 基數不在 `2 ..= 36` 範圍內 |
    | `std::env::remove_var` | 無效的鍵 |
    | `std::format!` | `fmt` 方法回傳 Err |
    | `std::panicking::set_hook` | 在 panic 中的執行緒呼叫 |
    | `std::panicking::take_hook` | 在 panic 中的執行緒呼叫 |
    | `[T]::chunks_mut` | chunk 大小 == 0 |
    | `[T]::chunks` | chunk 大小 == 0 |
    | `[T]::windows` | 視窗大小 == 0 |
    | `AtomicUsize::compare_exchange_weak` | 使用無效的原子排序 |
    | `AtomicUsize::compare_exchange` | 使用無效的原子排序 |
    | `AtomicUsize::load` | 使用無效的原子排序 |
    | `AtomicUsize::store` | 使用無效的原子排序 |
    | `BorrowRef::clone` | 借用計數溢位，參見 [issue 33880] |
    | `BTreeMap::range_mut` | 範圍結尾在範圍開頭之前 |
    | `BTreeMap::range` | 範圍結尾在範圍開頭之前 |
    | `char::encode_utf16` | dst 緩衝區小於 `[u16; 2]` |
    | `char::encode_utf8` | dst 緩衝區小於 `[u8; 4]` |
    | `char::is_digit` | 基數不在 `2 ..= 36` 範圍內 |
    | `char::to_digit` | 基數不在 `2 ..= 36` 範圍內 |
    | `compiler_fence` | 使用無效的原子排序 |
    | `Condvar::wait` | 在多個不同的 mutex 上等待 |
    | `Display::to_string` | `fmt` 方法回傳 Err |
    | `ExactSizeIterator::len` | size_hint 實作不正確 |
    | `i32::from_str_radix` | 基數不在 `2 ..= 36` 範圍內 |
    | `Iterator::step_by` | step == 0 |

    </details>

本 RFC 僅建議將 `#[track_caller]` 屬性加到 `unwrap` 和 `expect` 函式上。`index` 和 `index_mut` 函式也應該擁有它，但目前因為尚未研究如何在單態化之後插入轉換，所以暫時延後。

### 程序式屬性巨集

`#[track_caller]` 屬性會在 AST 和 MIR 層級修改函式，而不觸及型別檢查（HIR 層級）或低階 LLVM 傳遞。

它首先會將函式主體包裝在閉包中，然後呼叫它：

```rust
#[track_caller]
fn foo<C>(x: A, y: B, z: C) -> R {
    bar(x, y)
}

// will become:

#[rustc_implicit_caller_location]
#[inline]
fn foo<C>(x: A, y: B, z: C) -> R {
    std::ops::FnOnce::call_once(move |__location| {
        bar(x, y)
    }, (unsafe { std::intrinsics::caller_location() },))
}
```

這是為了將函式分成兩部分：函式 `foo` 本身，以及其中的閉包 `foo::{{closure}}`。（技術上來說：據我所知，這是在 HIR 層級建立兩個 `DefId` 最簡單的方法。）

`foo` 的函式簽名保持不變，因此型別檢查可以正常進行。該屬性將被替換為 `#[rustc_implicit_caller_location]`，以讓編譯器內部繼續特殊處理它。加入 `#[inline]` 是為了讓外部 crate 能透過 `foo` 看到 `foo::{{closure}}`。

閉包 `foo::{{closure}}` 是一個正式的函式，因此編譯器可以直接寫入對 `foo::{{closure}}` 的呼叫，跳過 `foo`。從不同位置對 `foo` 的多次呼叫可以透過直接呼叫 `foo::{{closure}}` 來完成，而不是每次都複製函式主體，這會導致二進位檔大小膨脹。

內建函式 `caller_location()` 是一個佔位符，當直接呼叫 `foo::{{closure}}` 時，它會被替換為實際的呼叫者位置。

目前 `foo::{{closure}}` 無法繼承定義在主函式上的屬性。為防止 ABI 相關問題，將 `#[naked]` 或 `extern "ABI"` 與 `#[rustc_implicit_caller_location]` 一起使用應該引發錯誤。

### 重新導向（MIR 內聯）

在所有型別檢查和驗證完成後，我們現在可以注入呼叫者位置。這是透過將所有對 `foo` 的呼叫重新導向到 `foo::{{closure}}` 來完成的。

```rust
_r = call foo(_1, _2, _3) -> 'bb1;

// will become:

_c = call std::intrinsics::caller_location() -> 'bbt;
'bbt:
_r = call foo::{{closure}} (&[closure: x: _1, y: _2], _c) -> 'bb1;
```

我們會根據 `foo` 被呼叫的位置進一步替換 `caller_location()` 內建函式。如果它是從一般函式呼叫的，它會被替換為呼叫位置的位置：

```rust
// for ordinary functions,

_c = call std::intrinsics::caller_location() -> 'bbt;

// will become:

_c = Location { file: file!(), line: line!(), column: column!() };
goto -> 'bbt;
```

如果它是從 `#[rustc_implicit_caller_location]` 的閉包（例如 `foo::{{closure}}`）呼叫的，內建函式會被替換為閉包引數 `__location`，使呼叫者位置可以直接傳播。

```rust
// for #[rustc_implicit_caller_location] closures,

_c = call std::intrinsics::caller_location() -> 'bbt;

// will become:

_c = __location;
goto -> 'bbt;
```

這些步驟與內聯非常相似，因此第一個概念驗證是直接作為 MIR 內聯器的變體（但作為獨立的傳遞）來實作的。這也意味著重新導向傳遞目前承受了 MIR 內聯器的所有缺點，即：

* 位置不會被傳播到發散函式（`fn() -> !`）中，因為目前尚不支援內聯它們。

* MIR 傳遞在單態化*之前*執行，這意味著 `#[track_caller]` 目前**無法**用於 trait 項目：

```rust
trait Trait {
    fn unwrap(&self);
}
impl Trait for u64 {
    #[track_caller] //~ ERROR: `#[track_caller]` is not supported for trait items yet.
    fn unwrap(&self) {}
}
```

要支援 trait 項目，重新導向傳遞必須作為後單態化 MIR 傳遞（目前尚不存在）來執行，或轉換為在解析後提供的查詢，或一個能提取呼叫者原始碼位置的自訂 LLVM 內聯傳遞。這導致 `Index` trait 目前還無法擁有 `#[track_caller]`。

我們無法將 impl 解析方法駭入前單態化 MIR 傳遞中，因為存在深度巢狀的函式，例如：

```rust
f1::<u32>();

fn f1<T: Trait>() { f2::<T>(); }
fn f2<T: Trait>() { f3::<T>(); }
fn f3<T: Trait>() { f4::<T>(); }
...
fn f100<T: Trait>() {
    T::unwrap(); // No one will know T is u32 before monomophization.
}
```

目前重新導向傳遞總是在內聯傳遞之前執行。如果重新導向傳遞在一般 MIR 內聯傳遞之後執行，一般 MIR 內聯器必須將 `#[rustc_implicit_caller_location]` 視為 `#[inline(never)]`。

閉包 `foo::{{closure}}` 必須在重新導向傳遞之前永遠不被內聯。

當 `#[rustc_implicit_caller_location]` 函式被動態呼叫時，不會發生內聯，因此無法取得呼叫者的位置。目前這會回報函式宣告的位置。由於向後相容性，必須允許取得此類函式的位址。（如果存在後單態化 MIR 傳遞，透過 trait 物件呼叫方法將是另一個不帶呼叫者位置呼叫 `#[rustc_implicit_caller_location]` 函式的情況。）

```rust
let f: fn(Option<u32>) -> u32 = Option::unwrap;
let g: fn(Option<u32>) -> u32 = Option::unwrap;
assert!(f == g); // This must remain `true`.
f(None);
g(None); // The effect of these two calls must be the same.
```

### 標準函式庫

`caller_location()` 內建函式回傳 `Location` 結構，該結構編碼了呼叫位置的檔案、行號和欄號。這與現有的型別 `std::panic::Location` 共用相同的結構。因此，該型別被提升為 lang-item，並移至 `core::panicking::Location`。它從 `libstd` 重新匯出。

由於 `#[track_caller]` 的實作方式，我們可以提供 `caller_location()` 內建函式的安全包裝：

```rust
impl<'a> Location<'a> {
    #[track_caller]
    pub fn caller() -> Location<'static> {
        unsafe {
            ::intrinsics::caller_location()
        }
    }
}
```

`panic!` 巨集被修改為使用 `Location::caller()`（或直接使用內建函式），使其能在 `#[track_caller]` 內回報呼叫者位置。

```rust
macro_rules! panic {
    ($msg:expr) => {
        let loc = $crate::panicking::Location::caller();
        $crate::panicking::panic(&($msg, loc.file(), loc.line(), loc.column()))
    };
    ...
}
```

實際上，現在 `core::panicking::panic_fmt` 直接接受 `Location` 而非元組會更自然，因此應該考慮更改它們的簽名，但這超出了本 RFC 的範圍。

`panic!` 經常在 `#[track_caller]` 函式之外使用。在這些情況下，`caller_location()` 內建函式會在所有 MIR 傳遞中保持不變地傳入 trans。作為備用方案，該內建函式會在 trans 期間展開為 `Location { file: file!(), line: line!(), col: column!() }`。

### 「我的錯」vs「你的錯」

在 `#[track_caller]` 函式中，我們預期所有 panic 都歸咎於呼叫者（因此有此屬性名稱）。然而，有時程式碼的 panic 不是因為呼叫者，而是實作本身的問題。區分「我的錯」（實作錯誤）和「你的錯」（呼叫者違反 API 要求）可能很重要。舉例來說：

```rust
use std::collections::HashMap;
use std::hash::Hash;

fn count_slices<T: Hash + Eq>(array: &[T], window: usize) -> HashMap<&[T], usize> {
    if !(0 < window && window <= array.len()) {
        panic!("invalid window size");
        // ^ triggering this panic is "your fault"
    }
    let mut result = HashMap::new();
    for w in array.windows(window) {
        if let Some(r) = result.get_mut(w) {
            *r += 1;
        } else {
            panic!("why??");
            // ^ triggering this panic is "my fault"
            //   (yes this code is wrong and entry API should be used)
        }
    }

    result
}
```

一個簡單的解決方案是將「我的錯」panic 和「你的錯」panic 分開為兩個，但由於[宣告式巨集 1.0 是立即穩定的][insta-stable]，本 RFC 傾向於將引入任何新的公開巨集延後到「Macros 2.0」落地之後，屆時穩定性和作用域會得到更好的處理。

作為比較，Swift 語言確實[在語義上區分這兩種 panic][swift-panics]。「你的錯」的那種稱為 `precondition`，而「我的錯」的那種稱為 `assert`，不過它們不處理呼叫者位置，實際上它們相當於 Rust 的 `assert!` 和 `debug_assert!`。儘管如此，這也表明我們仍然可以相應地將現有的 panic 巨集分為「我的錯」和「你的錯」兩個陣營：
* 肯定是「我的錯」（使用實際位置）：`debug_assert!` 及相關巨集、`unreachable!`、`unimplemented!`
* 可能是「你的錯」（傳播呼叫者位置）：`assert!` 及相關巨集、`panic!`

問題是，呼叫 `unwrap()`、`expect()` 和 `x[y]`（`index()`）應該是「我的錯」還是「你的錯」？讓我們看看現有的 `index()` 方法實作：
```rust
// Vec::index
fn index(&self, index: usize) -> &T {
    &(**self)[index]
}

// BTreeMap::index
fn index(&self, key: &Q) -> &V {
    self.get(key).expect("no entry found for key")
}

// Wtf8::index
fn index(&self, range: ops::RangeFrom<usize>) -> &Wtf8 {
    // is_code_point_boundary checks that the index is in [0, .len()]
    if is_code_point_boundary(self, range.start) {
        unsafe { slice_unchecked(self, range.start, self.len()) }
    } else {
        slice_error_fail(self, range.start, self.len())
    }
}
```

如果它們都加上 `#[track_caller]`，`x[y]`、`expect()` 和 `slice_error_fail()` 都應該回報「你的錯」，即呼叫者位置應該向下游傳播。這確實意味著目前預設的呼叫者位置傳播更為常見。這也意味著開發過程中發生的「我的錯」可能變得更難發現。這可以透過 `RUST_BACKTRACE=1` 來解決，或透過分成兩個函式來迂迴處理：

```rust
use std::collections::HashMap;
use std::hash::Hash;

#[track_caller]
fn count_slices<T: Hash + Eq>(array: &[T], window: usize) -> HashMap<&[T], usize> {
    if !(0 < window && window <= array.len()) {
        panic!("invalid window size");  // <-- your fault
    }
    (|| {
        let mut result = HashMap::new();
        for w in array.windows(window) {
            if let Some(r) = result.get_mut(w) {
                *r += 1;
            } else {
                panic!("why??"); // <-- my fault (caller propagation can't go into closures)
            }
        }
        result
    })()
}
```

無論如何，將一切視為「你的錯」會鼓勵 `#[track_caller]` 函式應該短小，這與本 RFC 中的[「必須具備」清單](#survey-of-panicking-standard-functions)一致。因此本 RFC 將繼續倡導隱式傳播呼叫者位置。

[insta-stable]: https://github.com/rust-lang/rust/pull/39229#issuecomment-274348420
[swift-panics]: https://stackoverflow.com/questions/29673027/difference-between-precondition-and-assert-in-swift

### 位置細節控制

一個不穩定的旗標 `-Z location-detail` 被加入 `rustc`，用以控制使用 `caller_location()` 時會發出多少實際細節。使用者可以分別切換 `file`、`line` 和 `column`，例如編譯時使用：

```sh
rustc -Zlocation-detail=line
```

只有行號會是真實的。檔案和欄號將始終是虛擬值，例如：

    thread 'main' panicked at 'error message', <redacted>:192:0

## 缺點
[drawbacks]: #drawbacks

### 程式碼膨脹

先前，所有對 `unwrap()` 和 `expect()` 的呼叫都指向相同的位置。因此，panic 分支只需要重用一個指向單一全域元組的指標。

在本 RFC 實作後，panic 分支需要配置空間來儲存不同的呼叫者位置，因此每個 `unwrap()`/`expect()` 的指令數量會增加。

最佳化器將失去合併所有跳轉到 panic 分支的機會。在本 RFC 之前，LLVM 會將 `a.unwrap() + b.unwrap()` 最佳化為類似：

```rust
if (a.tag != SOME || b.tag != SOME) {
    panic(&("called `Option::unwrap()` on a `None` value", "src/libcore/option.rs", 335, 20));
}
a.value_of_some + b.value_of_some
```

在本 RFC 之後，LLVM 只能將其降低為：

```rust
if (a.tag != SOME) {
    panic(&("called `Option::unwrap()` on a `None` value", "1.rs", 1, 1));
}
if (b.tag != SOME) {
    panic(&("called `Option::unwrap()` on a `None` value", "1.rs", 1, 14));
}
a.value_of_some + b.value_of_some
```

可以使用 `-Z location-detail` 來獲得舊的最佳化行為。

### 狹窄的解決範圍

`#[track_caller]` 僅在解決「取得呼叫者位置」問題上有用。僅為此問題引入一個全新的功能似乎很浪費。

[預設函式引數](#default-function-arguments)是此問題的另一個可能解決方案，但應用範圍更廣。

### 令人困惑的作用域規則

常數、靜態變數和閉包是獨立的 MIR 項目，這意味著以下標記的位置將*不會*獲得呼叫者位置：

```rust
#[track_caller]
fn foo() {
    static S: Location = Location::caller(); // will get actual location instead
    let f = || Location::caller();   // will get actual location instead
    Location::caller(); // this one will get caller location
}
```

這令人困惑，但如果我們不支援這點，我們將需要兩個 `panic!` 巨集，這不是更好的解決方案。

Clippy 可以提供一個 lint 來警告在 `#[track_caller]` 之外使用 `Location::caller()`。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 理由

本 RFC 嘗試遵守以下限制：

1. **精確的呼叫者位置**。常見會 panic 的標準函式庫函式將回報使用者呼叫它們的原始碼位置。原始碼位置絕不應指向標準函式庫內部。這類函式的例子包括 `Option::unwrap` 和 `HashMap::index`。

2. **原始碼相容性**。使用者永遠不需要修改現有的原始碼即可受益於改善的精確度。

3. **除錯資訊獨立性**。即使在剝除除錯資訊後（這在已發布的軟體中非常常見），仍可回報精確的呼叫者位置。

4. **介面獨立性**。trait 的實作應該能夠決定是否接受呼叫者資訊；不應該要求 trait 本身來強制它。它不應影響函式的簽名。這是規則 2 的延伸，因為 `Index` trait 涉及 `HashMap::index`。`Index` 的穩定性必須被維護，例如它應保持物件安全，現有實作不應被迫接受呼叫者位置。

限制 4「介面獨立性」目前因缺乏後單態化 MIR 傳遞而未實作，但將 `#[track_caller]` 實作為語言功能遵循此限制。

### 替代方案

#### 🚲 各種命名 🚲

* `#[track_caller]` 是否是準確的描述？
* 我們應該將 `std::panic::Location` 移入 `core`，還是只用 3 元組來表示位置？注意前者在 [RFC 2070] 中被倡導。
* `Location::caller()` 的命名是否恰當？

#### 使用 ABI 取代屬性

```rust
pub extern "implicit-caller-location" fn my_unwrap() {
    panic!("oh no");
}
```

相較於屬性，ABI 是一種更自然的方式來告知型別檢查後的步驟有關隱式參數，這由 `extern "rust-call"` ABI 開創。然而，建立新的 ABI 也會更改函式的型別，導致以下陳述式失敗：

```rust
let f: fn(Option<u32>) -> u32 = Option::unwrap;
//~^ ERROR: [E0308]: mismatched types
```

要使其通過需要支援將 `extern "implicit-caller-location" fn` 指標隱式轉型為一般函式指標。此外，ABI 不夠強大，無法隱式插入參數，使其競爭力不如直接使用屬性。

#### 重新利用 `file!()`、`line!()`、`column!()`

我們可以改變 `file!()`、`line!()` 和 `column!()` 的意義，使它們在重新導向（MIR 或 trans 傳遞）之後才轉換為真正的常數，而不是在巨集展開（AST 傳遞）時就提早轉換。在 `#[track_caller]` 函式內，這些巨集的行為如同本 RFC 的 `caller_location()`。缺點是使用這些巨集在編譯期（例如在 `include!(file!())` 內）和執行期會有不同的值。

#### 內聯 MIR

作為 [RFC 1669 的替代方案][inline_mir]引入，我們可以提供一個完整的內聯 MIR 巨集 `mir!`（類似內聯組合語言），而不是 `caller_location()` 內建函式：

```rust
#[track_caller]
fn unwrap(self) -> T {
    let file: &'static str;
    let line: u32;
    let column: u32;
    unsafe {
        mir! {
            StorageLive(file);
            file = const $CallerFile;
            StorageLive(line);
            line = const $CallerLine;
            StorageLive(column);
            column = const $CallerColumn;
            goto -> 'c;
        }
    }
    'c: {
        panic!("{}:{}:{}: oh no", file, line, column);
    }
}
```

`mir!` 在此情境中的問題是殺雞用牛刀。`mir!` 是一個非常通用的機制，需要穩定化 MIR 語法並考慮與周圍程式碼的交互。此外，`#[track_caller]` 本身仍然存在，而魔法常數 `$CallerFile` 等仍然是魔法的。

#### 預設函式引數

假設這透過實作 [RFC issue 323] 來解決。

```rust
fn unwrap(file: &'static str = file!(), line: u32 = line!(), column: u32 = column!()) -> T {
    panic!("{}:{}:{}: oh no", file, line, column);
}
```

預設引數曾是更好的呼叫者位置問題的有力競爭者，因為這通常是其他語言解決此問題的方式。

| 語言 | 語法 |
|:---------|:-------|
| [Swift] | `func unwrap(file: String = #file, line: Int = #line) -> T` |
| [D] | `T unwrap(string file = __FILE__, size_t line = __LINE__)` |
| [C#] 5+ | `T Unwrap([CallerFilePath] string file = "<n/a>", [CallerLineNumber] int line = 0)` |
| [Haskell] with GHC | `unwrap :: (?callstack :: CallStack) => Maybe t -> t` |
| [C++] with GCC 4.8+ | `T unwrap(const char* file = __builtin_FILE(), int line = __builtin_LINE())` |

一個天真的解法會違反限制 4「介面獨立性」：將 `file, line, column` 引數加到 `index()` 會改變其簽名。如果將此納入考慮，這可以被解決。

```rust
impl<'a, K, Q, V> Index<&'a Q> for BTreeMap<K, V>
where
    K: Ord + Borrow<Q>,
    Q: Ord + ?Sized,
{
    type Output = V;

    // This should satisfy the trait even if the trait specifies
    // `fn index(&self, idx: Idx) -> &Self::Output`
    #[inline]
    fn index(&self, key: &Q, file: &'static str = file!(), line: u32 = line!(), column: u32 = column!()) -> &V {
        self.get(key).expect("no entry found for key", file, line, column)
    }
}
```

如果未來的預設引數提案將此納入考慮，這可以被解決。但同樣地，這個功能本身將會是龐大且具爭議的。

#### 語義內聯

將 `#[track_caller]` 視為與非常強力的 `#[inline(always)]` 相同。這消除了程序式巨集傳遞。這是本 RFC 第一版中建議的方法，因為目標函式（`unwrap`、`expect`、`index`）只有幾行長。然而，它遭到社群的反對，因為：

1. 內聯使除錯變得困難。
2. 它不適用於遞迴函式。
3. 人們確實想要將該屬性應用於長函式。
4. 「語義內聯」和傳統內聯的預期用法差異很大，繼續稱之為內聯可能會讓初學者困惑。

因此 RFC 被改為目前的形式，而內聯傳遞現在僅被描述為實作細節。

#### 契約式設計

這是在調查[「我的錯」vs「你的錯」](#my-fault-vs-your-fault)的差異時受到啟發的。我們融入了[契約式設計][design-by-contract]（DbC）的理念，指定「你的錯」是一種契約違反。前置條件作為函式簽名的一部分列出，例如：

```rust
// declaration
extern {
    #[precondition(fd >= 0, "invalid file descriptor {}", fd)]
    fn close_fd(fd: c_int);
}

// declaration + definition
#[precondition(option.is_some(), "Trying to unwrap None")]
fn unwrap<T>(option: Option<T>) -> T {
    match option {
        Some(t) => t,
        None => unsafe { std::mem::unchecked_unreachable() },
    }
}
```

出現在 `#[precondition]` 屬性中的程式碼應該被複製到呼叫者端，因此當前置條件被違反時，它們可以取得呼叫者的位置。

特化應該被視為子型別化，其中前置條件可以被*弱化*：

```rust
trait Foo {
    #[precondition(condition_1)]
    fn foo();
}

impl<T: Debug> Foo for T {
    #[precondition(condition_2a)]
    #[precondition(condition_2b)]
    default fn foo() { ... }
}

impl Foo for u32 {
    #[precondition(condition_3)]
    fn foo() { ... }
}

assert!(condition_3 || (condition_2a && condition_2b) || condition_1);
// ^ automatically inserted when the following is called...
<u32 as Foo>::foo();
```

在 Rust 1.0 之前，有 [`hoare`] 編譯器外掛，使用類似的語法引入 DbC。然而，條件是在函式內部展開的，因此斷言不會以呼叫者的位置失敗。一個適當的解決方案會類似於本 RFC 所提出的。

[design-by-contract]: https://en.wikipedia.org/wiki/Design_by_contract
[`hoare`]: https://crates.io/crates/hoare

### 不可行的替代方案

許多替代方案之前已被提出，但未能滿足[理由](#rationale)子段落中列出的限制，因此在本 RFC 中*不*應被視為可行的替代方案，至少目前是如此。

#### 巨集

[RFC 1669] 中引入的 `unwrap!()` 巨集允許使用者寫 `unwrap!(x)` 來取代 `x.unwrap()`。

類似的解決方案是引入一個 `loc!()` 巨集，展開為 `concat!(file!(), ":", line!(), ":", column!())`，讓使用者寫 `x.expect(loc!())` 來取代 `x.unwrap()`。

甚至有 [`better_unwrap` crate](https://github.com/abonander/better_unwraps) 透過程序式屬性自動重寫模組內所有的 `unwrap()` 和 `expect()` 來提供呼叫者位置。

所有這些都不可行，因為它們要求使用者主動更改原始碼，從而違反了限制 2「原始碼相容性」，~~除非我們願意從巨集中去掉 `!`~~。

所有型別檢查前的重寫都容易受到影響不相關型別（具有 `unwrap()` 方法的型別）的誤報失敗。型別檢查後的重寫與本 RFC 沒有不同。

#### 回溯

當提供除錯資訊（Linux 上的 DWARF 段落/檔案、Windows 上的 `*.pdb` 檔案、macOS 上的 `*.dSYM` 資料夾）時，程式能夠獲得每個位址的原始碼位置。此解決方案常用於 Python、Java 和 [Go] 等執行期負擔較重的語言。

然而，對於 Rust：

* 在 release 模式下通常不提供除錯資訊。

    特別是，`cargo` 預設在 release 模式下停用除錯符號（此預設當然可以更改）。`rustc` 本身在 CI 中以 release 模式測試和發布，因此在 release 模式下取得可用的位置是一個真實的問題（另見 [RFC 1417] 了解為何在官方發行版中被停用）。

    即使產生了除錯符號，除錯符號通常也不會散發給最終使用者，這意味著錯誤報告將只包含數值位址。這可以被視為一個好處，因為實作細節不會被暴露，但如何提交/分析錯誤報告超出了本 RFC 的範圍。

* 目前有多個問題阻止我們依賴除錯資訊。

    問題 [24346]（*回溯在非 Linux 平台上不包含檔案和行號*）和 [42295]（*panic 時回溯緩慢*）仍未完全修復。即使在除錯資訊被正確處理之後，如果我們決定不暴露完整的堆疊追蹤，我們可能仍需要重新開啟拉取請求 [40264]（*在回溯展開時忽略更多框架*）。

    這些訊號表明，如果我們想要現在解決 unwrap/expect 問題，除錯資訊的支援還不夠可靠。

這些缺點是限制 3「除錯資訊獨立性」被加入動機的主要原因。

（基於除錯資訊的堆疊追蹤提案可在 [RFC 2154] 中找到。）

#### `SourceContext` 泛型參數

作為 [RFC 1669 的替代方案][source_context]引入，靈感來自 GHC 的隱式參數：

```rust
fn unwrap<C: SourceContext = CallerSourceContext>(self) -> T {
    panic!("{}: oh no", C::default());
}
```

`CallerSourceContext` lang item 會指示編譯器在每次實例化 `unwrap()` 時建立一個實作 `SourceContext` 的新型別。

不幸的是，這違反了限制 4「介面獨立性」。此解決方案無法應用於 `HashMap::index`，因為這需要更改已穩定化的 `index()` 方法簽名。應用此解決方案的方法也會失去物件安全性。

如果我們基於 [RFC 2000]（*const generics*）的解決方案也存在同樣的缺點。

## 未解決的問題
[unresolved]: #unresolved-questions

* 如果我們想要支援將 `#[track_caller]` 加到 trait 方法上，重新導向傳遞/查詢/其他東西應該放在單態化之後，而不是之前。目前 RFC 作為未來防護措施，簡單地禁止將 `#[track_caller]` 應用於 trait 方法。

* 應該支援發散函式。

* 閉包 `foo::{{closure}}` 應該繼承大多數應用於函式 `foo` 的屬性，特別是 `#[inline]`、`#[cold]`、`#[naked]` 以及 ABI。目前程序式巨集看不到這些屬性，也沒有辦法將這些屬性應用於閉包。因此，`#[rustc_implicit_caller_location]` 目前會拒絕 `#[naked]` 和 ABI，並讓 `#[inline]` 和 `#[cold]` 變成無作用。沒有語義上的原因導致這些不能使用。

[RFC 1669]: https://github.com/rust-lang/rfcs/pull/1669
[24346]: https://github.com/rust-lang/rust/issues/24346
[42295]: https://github.com/rust-lang/rust/issues/42295
[issue 33880]: https://github.com/rust-lang/rust/issues/33880
[RFC issue 1744]: https://github.com/rust-lang/rfcs/issues/1744
[RFC issue 323]: https://github.com/rust-lang/rfcs/issues/323
[RFC 2070]: https://github.com/rust-lang/rfcs/pull/2070
[RFC 2000]: https://github.com/rust-lang/rfcs/pull/2000
[40264]: https://github.com/rust-lang/rust/issues/40264
[RFC 1417]: https://github.com/rust-lang/rfcs/issues/1417
[RFC 2154]: https://github.com/rust-lang/rfcs/pull/2154

[a]: https://internals.rust-lang.org/t/rfrfc-better-option-result-error-messages/2904
[b]: https://internals.rust-lang.org/t/line-info-for-unwrap-expect/3753
[c]: https://internals.rust-lang.org/t/better-panic-location-reporting-for-unwrap-and-friends/5042

[source_context]: https://github.com/rust-lang/rfcs/pull/1669#issuecomment-231896669
[inline_mir]: https://github.com/rust-lang/rfcs/pull/1669#issuecomment-231031865
[Swift]: https://developer.apple.com/swift/blog/?id=15
[D]: https://dlang.org/spec/traits.html#specialkeywords
[C#]: https://docs.microsoft.com/en-us/dotnet/csharp/programming-guide/concepts/caller-information
[Haskell]: https://ghc.haskell.org/trac/ghc/wiki/ExplicitCallStack/ImplicitLocations
[Go]: https://golang.org/pkg/runtime/#Caller
[C++]: https://gcc.gnu.org/onlinedocs/gcc/Other-Builtins.html#index-_005f_005fbuiltin_005fLINE

[inlining]: https://en.wikipedia.org/wiki/Inline_expansion
