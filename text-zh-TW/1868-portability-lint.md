> 本文為 [RFC 1868](https://rust-lang.github.io/rfcs/1868-portability-lint.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: nonportable
- Start Date: 2016-11-15
- RFC PR: [rust-lang/rfcs#1868](https://github.com/rust-lang/rfcs/pull/1868)
- Rust Issue: [rust-lang/rust#41619](https://github.com/rust-lang/rust/issues/41619)

## 摘要
[summary]: #summary

長久以來，社群一直希望在標準函式庫中增加更多平台特定和架構特定的 API，並為受限環境提供標準函式庫的子集。與此同時，我們也希望保留 Rust 程式碼預設具有可攜性的特性。

本 RFC 提出一種新的**可攜性 lint**，在這兩種需求之間取得平衡。此 lint 建立在現有的 `cfg` 系統之上，使用涉及 `cfg` 的 API 時會產生警告，除非明確承認其可攜性影響。

此 lint 的目標是讓現有的 `std::os` 模組過時，允許擴充（以及子集化）標準函式庫，並在整個生態系統中提供更深入的可攜性檢查。

## 動機
[motivation]: #motivation

### 背景：可攜性與標準函式庫

標準函式庫的目標之一是提供硬體和系統服務的介面。在此過程中，我們希望兼顧幾個相互競爭的原則：

- Rust 應為系統服務提供符合人體工學且高效的 API。
- Rust 應預設鼓勵可攜性。
- Rust 應提供對底層系統服務的零成本存取。
- Rust 應可在各種情境下使用，包括資源受限的環境和核心環境。

我們大致上以下列方式在這些原則之間取得平衡：

- 我們確定了一組「主流」平台，包含執行 Windows、Linux 或 macOS 的 32 位元和 64 位元機器。「預設可攜性」因此更具體地意味著*對主流平台的*可攜性。

- 我們呈現了一個符合人體工學的主要 API 介面，可在這些主流平台上移植（參見 `std::{fs, net, env, process, sync}` 等）。

- 我們*同時*也透過 `std::os` 模組提供對底層或 OS 特定服務的獨立存取。此模組中的 API 主要是用來擴充跨平台 API 的 trait，尤其可以暴露其 OS 層級的表示。這些 API 需要明確從 `std::os` 匯入，為踏出保證的主流平台可攜性提供了一道小小的「減速帶」。

- 最後，對於在底層和嵌入式情境中工作，我們穩定了 `libcore`——`libstd` 的子集，排除所有 OS 服務和記憶體配置，但*仍然*做出一些硬體假設（例如關於原子操作和浮點數支援）。

### 現狀的問題

上述策略在 Rust 1.0 發布後的第一年對我們相當有效，但它愈來愈阻礙我們希望進行的改進。即使對於它所涵蓋的需求，也在幾個方面並非最佳解決方案。

**`std::os` 的問題**：

* `std::os` 模組的子模組對應於一個 OS 類型的階層。例如，有一個 `unix` 子模組適用於多個作業系統，但也有一個 `linux` 子模組包含 Linux 特定的擴充。這樣的組織方式有幾個問題。最重要的是，對於如何使用模組階層來組織像[固定大小原子類型][more-atomics]這樣的功能，完全不清楚——可用的類型根據 CPU 家族以細粒度方式變化；[SIMD] 則更為複雜。但即使只是針對作業系統，隨著我們獲得愈來愈多 API，某些 API 僅在特定*版本*的作業系統上可用，組織成階層也變得困難。

* 使用 `std::os` 的「減速帶」很小且容易被忽略；它只是一個看起來和其他任何匯入一樣的 `import`。此外，它對 `std` 之外的生態系統沒有任何幫助。沒有簡單的方法可以判斷你所依賴的 crate 是否與 `std` 具有相同程度的可攜性，而 `os` 子模組的模式在更廣泛的生態系統中也並未真正流行起來。

* 平台特定的 API 沒有存在於「自然的位置」。大多數 `std::os` 透過擴充 trait 來增強標準基本類型的功能。例如 `std::os::unix::io::AsRawFd` 是一個帶有 `as_raw_fd` 方法的 trait（用於提取檔案描述符）。然而，如果忽略 Windows，人們可能期望此 API 直接作為 `File`、`TcpStream` 等類型的方法存在。因此，強制程式碼存在於 `std::os` 中對人體工學和可發現性都有一定的成本。對於添加更多原子類型或 SIMD 等功能而言，這個問題更為嚴重。

**`libcore`/facade 的問題**：

* 嵌入式函式庫通常希望永遠不使用標準函式庫中在記憶體配置失敗時會中止的函數（例如 `Vec::push`）。我們希望為這些函式庫提供一些使用和互通標準集合類型的方式，但只能存取替代 API 介面（例如透過擴充 trait 提供的 `try_push` 方法）。目前不清楚如何在現有的 [facade] 設置下做到這一點。

* 核心和嵌入式環境通常希望[禁用浮點數][no floats]，但浮點數類型目前被視為基本類型並隨附在 `libcore` 中。

* 有些平台如 emscripten，標準函式庫的大部分雖然存在可供使用，但像 `std::thread` 這樣的 API 無法實作。目前這些函數在使用時只會 panic，但如果是編譯器錯誤會更好。

* 我們希望為 `std` 和 `core` 提供越來越多的子集，移除如原子操作等硬體功能，甚至可能支援 16 位元架構。但同樣，不清楚如何在 [facade] 模型中實現這一點，而不引入龐大且難以管理的 crate 集合。

[more-atomics]: https://github.com/rust-lang/rfcs/pull/1543
[unix sockets]: https://github.com/rust-lang/rfcs/pull/1479
[SIMD]: https://github.com/rust-lang/rfcs/pull/1199
[no floats]: https://github.com/rust-lang/rfcs/pull/1596
[facade]: https://github.com/rust-lang/rfcs/pull/40

### 我們的可攜性目標是什麼？

退一步從現狀的具體問題來看，**值得思考對 Rust 而言「可攜」意味著什麼，以及實際可以達成什麼**。我們不應只針對標準函式庫提出這個問題，也應針對整個 Rust 函式庫生態系統。

本 RFC 的前提是，函式庫大致上有三種所需的可攜性等級。按可攜性由低到高排列：

- **平台特定**。這些函式庫的基本目的依賴於特定平台，對這些函式庫而言可攜性毫無意義。例如 `libc` crate、winapi crate，以及為特定嵌入式裝置設計的 crate。

- **主流可攜性**。大多數函式庫將可攜性視為次要考量，特別是不希望為了最大化可攜性而犧牲生產力。另一方面，這些函式庫通常不使用晦澀的平台功能，在常用平台上運作通常不會太困難。

- **最大可攜性**。在某些情況下，函式庫作者有動力追求更高程度的可攜性，例如讓其程式碼在 `no_std` 生態系統中運作。視函式庫而定，這可能需要大量工作。

這裡存在一個根本的取捨。一方面，我們希望 Rust 函式庫盡可能具有可攜性。另一方面，達到*最大*可攜性對函式庫作者來說可能是很大的負擔。我們迄今為止的方法是如上所述識別「主流平台假設」，並*引導*程式碼預設在所有主流平台上運作；按照慣例，這種可攜性是 crates.io 上函式庫的預設期望。本 RFC 以更深入的方式將這種方法正式化。

一個重要的要點：雖然我們可以期望追求可攜性的函式庫作者在各種目標平台上測試其程式碼，但我們無法對一般函式庫做出這種假設。換句話說，**如果我們想引導所有 Rust 程式碼至少達到主流可攜性，我們需要以一種不需要為所有主流情境實際編譯和測試的方式來做到這一點**。

## 詳細設計
[design]: #detailed-design

### 基本概念

我們想解決的核心問題是：

- 我們希望在非主流 API 的自然位置提供它們，例如直接作為標準函式庫類型的固有方法。

- 我們希望在使用這些 API 之前有某種「減速帶」，讓使用者意識到他們可能正在放棄主流可攜性。

- 我們希望在*不需要*在缺少該 API 的平台上進行測試的情況下完成這一點。

核心思想是必須編寫 `cfg` 本身就是一個足夠的減速帶，因為它明確說明了程式碼正在做出什麼平台假設。但目前，你不必*在* `cfg` 內部才能呼叫標記了 `cfg` 的東西。

讓我們以一個具體的例子來說明：`as_raw_fd` 方法。我們希望將此 API 作為檔案等類型的固有方法提供。但它並非「主流」API；它只在 Unix 上運作。如果你嘗試使用它並在 Windows 上編譯你的程式碼，你會立即發現問題，因為由於 `cfg`，該 API 將無法使用。但如果你只在 Linux 上測試，你可能永遠不會注意到，因為該 API 在那裡是可用的。

**本 RFC 的基本思想是在現有的 `cfg` 系統之上提供一個額外的檢查層，以避免因恰好在某個目標平台上編譯而*意外*使用 API**。此檢查透過新的**可攜性 lint** 執行，當呼叫標記了 `cfg` 的 API 時會發出警告，除非你明確承認了可攜性的影響。我們稍後將說明如何做到這一點。

回到我們的例子，我們希望在 `File` 上定義如下方法：

```rust
impl File {
    #[cfg(unix)]
    fn as_raw_fd(&self) -> RawFd { ... }

    #[cfg(windows)]
    fn as_raw_handle(&self) -> RawHandle { ... }
}
```

如果你嘗試在 Unix 上編譯時呼叫 `as_raw_fd`，你會從可攜性 lint 收到警告，說明你正在呼叫一個無法在所有主流平台上使用的 API。基本上有三種回應方式（所有方式都會消除警告）：

- 在發現這會降低可攜性後，決定不使用該 API。

- 決定使用該 API，將使用它的函數也放在 `cfg(unix)` 內（這將標記該函數為 Unix 特定）。

- 決定*以跨平台方式*使用該 API，例如提供相同功能的 Windows 版本。在這種情況下，你使用 `allow` 來允許該 lint，明確承認你的程式碼可能涉及平台特定的 API，但聲稱當前 `cfg` 的所有平台都已處理。（有關可能做更多檢查的擴充，請參見附錄。）

以程式碼表示，我們會有：

```rust
////////////////////////////////////////////////////////////////////////////////
// The code we might have written initially:
////////////////////////////////////////////////////////////////////////////////

fn unlabeled() {
    // Would generate a warning: calling a `unix`-only API while only
    // assuming a mainstream platform
    let fd = File::open("foo.txt").unwrap().as_raw_fd();
}

////////////////////////////////////////////////////////////////////////////////
// Code that opts into platform-specificness:
////////////////////////////////////////////////////////////////////////////////

#[cfg(unix)]
fn foo() {
    // No warning: we're within code that assumes `unix`
    let fd = File::open("foo.txt").unwrap().as_raw_fd();
}

#[cfg(windows)]
fn foo() {
    // No warning: we're within code that assumes `windows`
    let handle = File::open("foo.txt").unwrap().as_raw_handle();
}

#[cfg(linux)]
fn linux_only() {
    // No warning: we're within code that assumes `linux`, which implies `unix`
    let fd = File::open("foo.txt").unwrap().as_raw_fd();
}

////////////////////////////////////////////////////////////////////////////////
// Code that provides a cross-platform abstraction
////////////////////////////////////////////////////////////////////////////////

// No `cfg` label here; it's a cross-platform function, which we claim
// via the `allow`
#[allow(nonportable)]
fn cross_platform() {
    // invoke an item with a more restrictive `cfg`
    foo()
}
```

與許多 lint 一樣，可攜性 lint 是*盡力而為*的：不需要提供關於可攜性的嚴格保證。然而，本 RFC 描述了一個合理的實作路徑，應能涵蓋絕大多數情況。

請注意，此 lint 只會檢查在當前平台上實際編譯的程式碼，因此以下程式碼在 `unix` 上編譯時不會產生警告：

```rust
pub fn mycrate_function() {
    // ...
}

#[cfg(windows)]
pub fn windows_specific_mycrate_function() {
    // this call should warn since it makes an additional assumption
    windows_more_specific_mycrate_function();
}

#[cfg(all(windows, target_pointer_width = "64"))]
pub fn windows_more_specific_mycrate_function() {
    // ...
}
```

然而，任何這種「遺漏的可攜性問題」只有在已經使用 `cfg` 的情況下才有可能發生，這意味著「減速帶」已經通過了。

有了這個概覽，讓我們深入了解細節。

### Lint 的定義

此 lint 的結構類似於類型和效果系統：粗略地說，標記了特定 `cfg` 假設的項目只能在做出相同 `cfg` 假設的程式碼中使用。

更精確地說，每個項目都有一個*可攜性*，由所有詞法巢狀的 `cfg` 使用組成。如果有多個 `cfg` 使用，可攜性取其*合取*（conjunction）：

```rust
#[cfg(unix)]
mod foo {
    #[cfg(target_pointer_width = "32")]
    fn bar() {
        // the portability of `bar` is `all(unix, target_pointer_width = "32")`
    }
}
```

可攜性只考慮內建的 `cfg` 屬性（如 `target_os`），*不*包括 Cargo features（在 lint 的目的下，這些被視為自動為真）。

然後可以在高層次上直接定義該 lint：它遍歷項目定義，並檢查項目的可攜性是否*比它引用或呼叫的項目的可攜性更窄*。例如，上述的 `bar` 可以呼叫可攜性為 `unix` 和/或 `target_pointer_width = "32"` 的項目，但不能呼叫可攜性為 `linux` 的項目。

然而，要完全定義此 lint，我們需要更詳細地說明「更窄」的含義，以及如何確定被引用項目的可攜性。

#### 比較可攜性

**什麼叫做可攜性更窄？** 一般來說，可攜性是一個邏輯運算式，在 `unix` 等基本運算式之上使用 `all`、`any`、`not` 運算子。如果 `P` 作為邏輯公式*蘊涵* `Q`，則可攜性 `P` 比可攜性 `Q` 更窄。

一般而言，比較兩個可攜性等同於求解 SAT，這是一個 NP 完全問題——對於一個 lint 來說是令人擔憂的前景！然而，請注意，最壞情況的執行時間在*變數數量*（即基本 `cfg` 約束）上是指數級的，而非子句數量/複雜度，而且大多數比較應只涉及非常少量的變數。我們可能可以用一個簡單的 SAT 實作，加上一些針對我們用例的最佳化。在極端情況下，也有許多眾所周知的技術可以有效地求解 SAT，即使對於現實世界使用中出現的非常大的例子也是如此。

##### 公理

可攜性比較的另一個方面是 `unix` 和 `linux` 等之間的關係。從邏輯角度來說，我們希望假設 `linux` 蘊涵 `unix`，例如。

我們將比較的基本可攜性都是*內建的*（因為我們不包含 Cargo features）。因此求解器可以內建許多關於這些可攜性的假設。最終結果是，以下程式碼應通過 lint：

```rust
#[cfg(unix)]
fn unix_only() { .. }

#[cfg(linux)]
fn linux_only() {
    // permitted since `linux` implies `unix`
    unix_only()
}
```

當然，實務上基本可攜性是鍵值對（如 `target_os = "unix"`）。本 RFC 提議將*所有*鍵視為多重映射，也就是說，為了簡單起見，不引入像 `nand(target_os = "unix", target_os = "windows")` 這樣的假設；實務中 `cfg` 的使用不會產生這種無意義的情況。然而，這些蘊涵如何被指定的精確細節——以及需要哪些蘊涵——作為需要透過實際經驗確定的實作細節而留待後續處理。

#### 確定被引用項目的可攜性

**如何確定被引用項目的可攜性？** lint 將把項目解析到其定義，並使用該定義的可攜性，這將記錄在元資料中。然而，對於 trait 項目的情況，這將涉及嘗試將呼叫解析到特定的 impl，以查找該 impl 的可攜性。我們可以設置 trait 選擇以產生所選 impl 的可攜性資訊，這將讓我們能夠捕獲以下情況：

```rust
trait Foo {
    fn foo();
}

struct MyType;

#[cfg(unix)]
impl Foo for MyType {
    fn foo() { .. }
}

fn use_foo<T: Foo>() {
    T::foo()
}

fn invoke() {
    // invokes a `cfg(unix)` item via a generic function, but we can catch it
    // when checking that `MyType: Foo`, since selection will say that we need
    // our context to imply `unix`
    use_foo::<MyType>();
}
```

### `std` 的規劃

有了這些基本機制，讓我們概述如何將它們應用於標準函式庫以達成我們的初始目標。本 RFC 的這一部分不應視為規範性的；最終確定如何設置標準函式庫留給實作決定。

#### 主流平台

「主流平台」將透過一個名為 `std` 的新基本 `cfg` 模式來表示。這是**所有 crate 的預設可攜性**，除非選擇退出（請參見下文「子集化 `std`」）。同樣，`std` 中的大多數項目最初將以 `std` 可攜性等級匯出（但請參見下文的子集）。這兩個事實加在一起意味著現有的 `std` 使用將繼續運作而不會發出任何警告。

#### 擴充 `std`

有了上述設置，處理像 `as_raw_fd` 這樣的 API 對 `std` 的擴充就很直接了。特別是，我們可以寫：

```rust
impl File {
    #[cfg(unix)]
    fn as_raw_fd(&self) -> RawFd { ... }

    #[cfg(windows)]
    fn as_raw_handle(&self) -> RawHandle { ... }
}
```

`as_raw_fd` 的可攜性將是 `all(std, unix)`。因此，任何使用 `as_raw_fd` 的程式碼都需要特別在 `unix` 上下文中。

因此，我們可以棄用 `std::os` 模組，改用這些就地 API。這樣做利用了我們使用可攜性 *lint* 的事實：這些新的固有方法將遮蔽 `std::os` 中現有的方法，並可能產生新的警告，但這被認為是可接受的變更。畢竟，依賴項上的 lint 會自動被上限限制，而且 lint 不會阻止程式碼編譯——並且可以被靜音。

對於像額外原子操作或 SIMD 這樣的硬體功能，我們可以使用 `target_feature` cfg 鍵來標記 API——這無論如何都必須這樣做，但也將為 lint 做正確的事情。

簡而言之，對於擴充，基本上什麼都不需要做。你只需在其自然位置添加 API，使用其自然的 `cfg`，一切都會正常運作。

#### 子集化 `std`

那麼 `std` 的子集呢？

**我們想解決什麼用例？** 回到前面討論的可攜性目標，子集化 `std` 的目標主要是幫助想要*最大可攜性*的人。對於這個用例，你應該退出主流平台，然後*白名單*你需要的各種功能，從而幫助你使用所需的最小假設集合。

**退出主流平台**。要退出 `std` 平台，你只需對你的 *crate* 定義應用 `cfg`。該 `cfg` 的假設將構成 crate 的基準。

**將 `std` 劃分為可白名單的功能**。當我們想提供 `std` 的子集時，我們可以引入一組新的目標功能，大致如下：

- 每種整數大小
- 每種浮點數大小
- 每種原子操作大小
- 記憶體配置
- OS 設施
  - env
  - fs
  - net
  - process
  - thread
  - rng

**要引入這些功能，我們需要將 `std` 中的 API 從標記為 `#[cfg(std)]` 改為標記為特定功能**，例如：

```rust
// previously: #[cfg(std)]
#[cfg(target_feature = "thread")]
mod thread;

// previously: #[cfg(std)]
#[cfg(target_feature = "fs")]
mod fs;
```

以此類推。然後我們可以設置公理，使 `std` *蘊涵*所有這些功能。這樣，以預設可攜性等級編寫的現有程式碼在使用標準函式庫時不會產生警告。一般來說，我們可以劃分出越來越細粒度的子集，在之前的粗粒度功能和新子集之間設置蘊涵關係。

另一方面，追求最大可攜性的函式庫作者應該退出 `cfg(std)`，並盡量少使用 `cfg`，只有在確定真正需要時才將功能添加到其白名單中，或對其進行抽象（例如，只有在可用時才使用執行緒進行並行處理）。

### 建議的推出方案

`std` 中最迫切的問題是擴充的需求，而非子集化，因此我們應從那裡開始。擴充所需的 `cfg` 完全直接，並將允許我們獲得使用 lint 的經驗。

之後，我們可以開始探索 `std` 的子集，這可能需要一些更深思熟慮的設計來找到正確的粒度。

## 缺點
[drawbacks]: #drawbacks

本 RFC 的方法有幾個潛在缺點：

* 它為 Rust 的可攜性增加了相當程度的教條主義。
* 它不能提供嚴格的保證。
* 由於使用了 SAT 求解，可能會造成編譯器效能問題。

它是一個 lint 的事實對前兩點有些幫助；使用 `std` 作為預設可攜性等級也應該對教條主義有很大幫助。

關於 SAT 求解的擔憂較難緩解；在任一方向都沒有太多具體的證據。但它又是一個 lint 可以幫助的地方：如果在實踐中確實出現病理情況，我們可能可以簡單地跳過檢查。無論如何，在我們嘗試之前很難知道應該有多擔心。

雖然它是一個 lint 給了我們更多的實驗空間，但它也是一個可能在整個生態系統中產生廣泛警告的 lint，因此我們需要謹慎行事。

## 替代方案
[alternatives]: #alternatives

主要的替代方案是：

- **放棄鼓勵「預設可攜性」**，改為使用今天的 `cfg` 系統在其自然位置落地 API。這肯定是成本較低的方式。它與實作建議的 lint 也是*向前相容的*，因此我們應該討論在 lint 實作之前就在 `cfg` 下落地 API 的可能性。

- **使用不那麼精確的檢查策略。** 特別是，與其嘗試以詳細的項目層級方式比較可攜性，我們可能只需要某種 crate 層級的「選擇加入」。這可以採取承認「此程式碼做出了超出主流平台的假設」的形式，或者可能列出程式碼允許做出的特定 `cfg` 假設。當然，缺點是你得到的幫助來確保你的 API 在適當位置正確標記會少很多。

## 如何教授這個概念
[how-we-teach-this]: #how-we-teach-this

對於僅使用函式庫的人，此功能透過產生警告「自我教導」。這些警告應清楚說明如何修復問題，並理想地提供更詳細描述系統的擴充錯誤資訊。

對於函式庫作者，`cfg` 和 `match_cfg` 的文件將解釋對 lint 的影響，並透過幾個例子說明實踐中出現的情境。

## 未解決的問題
[unresolved]: #unresolved-questions

### 對 `cfg` 本身的擴充

如果我們允許 `cfg` 超越簡單的鍵值對，例如談論範圍，我們需要在 lint 中以某種方式容納這一點。一個合理的方法是使用類似 SMT 求解的東西，它除了基本的 SAT 問題之外，還包含對順序約束等的推理。

### 外部函式庫

對於像 `libc` 這樣目前涉及複雜 `cfg` 使用的函式庫，規劃尚不清楚。在落地 RFC 之前，我們應該對如何處理這些情況有些想法。

### 標準函式庫

本提案在多大程度上消除了對 `std` facade 的需求？是否有可能棄用 `libcore`，改用「子集化 `std`」的方法？

### Cargo features

是否以及如何將此方法擴展到處理 Cargo features，目前尚不清楚。特別是，features 是按 crate 命名空間的，因此今天沒有辦法使用 `cfg` 系統來談論上游的 features。

## 附錄：可能的擴充

### `match_cfg`

本 RFC 的原始版本更為廣泛，提出了一個 `match_cfg` 巨集，提供一些額外的檢查。

`match_cfg` 巨集接受一系列 `cfg` 模式，後接 `=>` 和一個運算式。其語法和語意類似於 `match`。然而，在檢查可攜性時有一些特殊考慮：

* 當進入 `match_cfg` 的一個分支時，該分支根據包含分支模式的可攜性進行檢查。

* `match_cfg` 本身的可攜性被理解為 `any(p1, ..., p_n)`，其中 `match_cfg` 的模式是 `p1` 到 `p_n`。

因此，例如，以下程式碼將通過 lint：

```rust
#[cfg(windows)]
fn windows_only() { .. }

#[cfg(unix)]
fn unix_only() { .. }

#[cfg(any(windows, unix))]
fn portable() {
    // the expression here has portability `any(windows, unix)`
    match_cfg! {
        windows => {
            // allowed because we are within a scope with
            // portability `all(any(windows, unix), windows)`
            windows_only()
        }
        unix => {
            // allowed because we are within a scope with
            // portability `all(any(windows, unix), unix)`
            unix_only()
        }
    }
}
```

如果你有一個涵蓋*所有*情況的 `match_case`（如 `windows` 和 `not(windows)`），則它對其上下文*不*施加任何可攜性約束。

然而，經過更多的思考，這個擴充似乎不那麼值得：雖然它提供了一些額外的檢查，但事實仍然是只有當前啟用的 `cfg` 才會被完整檢查，因此你得到的額外保證有些混合。此外，明確編寫按平台劃分的程式碼，但忘記了你希望涵蓋的某個平台，這也是一個罕見（也許不存在）的錯誤。

然而，我們可以在任何時候以向後相容的方式添加 `match_cfg`。
