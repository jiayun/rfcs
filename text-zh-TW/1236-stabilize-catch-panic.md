> 本文為 [RFC 1236](https://rust-lang.github.io/rfcs/1236-stabilize-catch-panic.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `recover`
- Start Date: 2015-07-24
- RFC PR: [rust-lang/rfcs#1236](https://github.com/rust-lang/rfcs/pull/1236)
- Rust Issue: [rust-lang/rust#27719](https://github.com/rust-lang/rust/issues/27719)

## 摘要

將 `std::thread::catch_panic` 移至 `std::panic::recover`，並以新的 `PanicSafe` 標記特徵取代閉包參數上的 `Send + 'static` 限制。

## 動機

在今日穩定版的 Rust 中，無法在造成 panic 的執行緒上捕獲 panic。然而，有許多情況下這是正確性的必要條件，或是建構實用抽象層的必要手段：

* 目前定義讓 Rust 程式的 panic 跨越 FFI 邊界是未定義行為。例如，若 C 呼叫 Rust 而 Rust 發生 panic，這就是未定義行為。能夠捕獲 panic 將允許以 Rust 撰寫 C API，而不會有中斷所嵌入之行程的風險。

* 執行緒池等抽象層希望能捕獲正在執行之任務的 panic，而非讓執行緒被撕毀（並需要重新建立新執行緒）。

穩定化 `catch_panic` 函式將能實現這兩個使用情境，但我們也來看看目前這個函式的簽名：

```rust
fn catch_panic<F, R>(f: F) -> thread::Result<R>
    where F: FnOnce() -> R + Send + 'static
```

此函式將執行閉包 `f`，若其發生 panic 則回傳 `Err(Box<Any>)`。若閉包未發生 panic，則回傳 `Ok(val)`，其中 `val` 是閉包的回傳值。然而，閉包僅限於捕獲 `Send` 且 `'static` 的資料。這些限制可能過於嚴格，且由於執行緒區域儲存體 [它們可以被規避][tls-subvert]，使得它們的目的不甚明確。本 RFC 也提議移除這些限制。

[tls-subvert]: https://github.com/rust-lang/rust/issues/25662

歷史上，Rust 刻意迴避進入捕獲 panic 的情境，主要是因為一個通常稱為「例外安全性」的問題。為了進一步理解穩定化及放寬限制的動機，讓我們回顧何謂例外安全性，以及它對 Rust 的意義。

## 背景：何謂例外安全性？

具有例外機制的語言有一個特性：若拋出例外，函式可以「提前回傳」。雖然明確拋出例外時相對容易推理，但當被呼叫的程式碼拋出例外時——尤其是當那段程式碼事先未知時——就可能出現問題。若程式碼在其呼叫的函式拋出例外時仍能正確運作，則該程式碼具備**例外安全性**。

「拋出例外可能導致錯誤」這個概念聽起來有些陌生，因此深入探討其原因很有幫助。與例外安全性相關的錯誤由兩個關鍵組成要素構成：

1. 資料結構的不變式（invariant）遭到破壞。
2. 這個被破壞的不變式在之後被觀察到。

例外控制流程常常加劇了破壞不變式的第一個問題。例如，許多資料結構具有若干不變式，這些不變式在執行期動態維護以確保正確性，而型別的常式可能暫時破壞這些不變式，並在函式回傳前修復。然而，若在此中間期間拋出例外，被破壞的不變式可能意外地暴露出來。

第二個要素——觀察到被破壞的不變式——在面對例外時有時很困難，但語言通常提供構造來啟用此類觀察。兩種主要方式是類似 finally 區塊的東西（在正常或例外回傳時執行的程式碼）或直接捕獲例外。在這兩種情況下，之後執行且能存取原始資料結構的程式碼都將看到被破壞的不變式。

既然我們更清楚地理解了例外可能如何導致錯誤（例如，程式碼如何「不具例外安全性」），讓我們看看如何讓程式碼具備例外安全性。要具備例外安全性，程式碼需要在其依賴的不變式遭到破壞時，做好應對例外拋出的準備，例如：

* 程式碼可以被審核，以確保它只呼叫靜態上已知不會拋出例外的函式。
* 區域「清理」處理器可以被放置在堆疊上，以在函式正常或例外回傳時恢復不變式。這可以通過某些語言中的 finally 區塊或其他語言中的解構子來實現。
* 例外可以被區域捕獲以執行清理，然後可能重新拋出例外。

綜合以上所述，我們已識別出透過例外可能出現的問題（不變式被破壞然後被觀察到），以及防止此情況發生的方法。在 C++ 等語言中，這意味著我們在面對例外時可以保持記憶體安全；在 Java 等語言中，我們可以確保邏輯不變式得到維護。有了這些背景知識，讓我們看看這些如何適用於 Rust。

## 背景：Rust 中的例外安全性是什麼？

> 注意：本節描述未實作本 RFC 時的 Rust 現狀

到目前為止，我們一直在談論例外和例外安全性，但從 Rust 的角度來看，我們可以直接以 panic 和 panic 安全性來取代。Rust 中的 panic 目前本質上是以底層的 C++ 例外來實作。因此，**例外安全性是今日 Rust 程式碼需要處理的問題**。

Rust 中需要處理 panic 的主要例子之一是 unsafe 程式碼。讓我們看看一個相關的例子：

```rust
pub fn push_ten_more<T: Clone>(v: &mut Vec<T>, t: T) {
    unsafe {
        v.reserve(10);
        let len = v.len();
        v.set_len(len + 10);
        for i in 0..10 {
            ptr::write(v.as_mut_ptr().offset(len + i), t.clone());
        }
    }
}
```

雖然這段程式碼看起來可能是正確的，但它實際上不具記憶體安全性。`Vec` 有一個內部不變式：其前 `len` 個元素在任何時候都可以安全地被丟棄。上面的函式藉由呼叫 `set_len` 暫時破壞了這個不變式（接下來的 10 個元素未初始化）。如果型別 `T` 的 `clone` 方法發生 panic，這個被破壞的不變式將從函式中逃脫。被破壞的 `Vec` 在其解構子執行期間被觀察到，最終導致記憶體不安全。

重要的是要記住，Rust 中的 panic 安全性不僅限於記憶體安全。*邏輯不變式*在執行期保持正確往往同樣關鍵，而在 Rust 中破壞邏輯不變式並不需要任何 `unsafe` 程式碼。然而在實踐中，由於 Rust 的設計，這類錯誤很少被觀察到：

* Rust 不暴露未初始化的記憶體
* Panic 無法在執行緒中被捕獲
* 跨執行緒的資料在 panic 時預設會被毒化（poisoned）
* 慣用的 Rust 必須明確選擇跨邊界的額外共享（例如 `RefCell`）
* 解構子在安全程式碼中相對少見且不複雜

這些緩解措施都針對例外不安全性的*第二個*面向：觀察到被破壞的不變式。有了這些手段，結果就是**安全的 Rust 程式碼大體上可以忽略例外安全性的顧慮**。話雖如此，這並不意味著安全的 Rust 程式碼*永遠*可以忽略例外安全性問題。有若干方法可以規避上述的緩解策略：

1. 當跨執行緒毒化資料時，可以使用解毒劑來存取被毒化的資料。具體來說，[`PoisonError` 型別][pet] 允許安全地存取被毒化的資訊。
2. 具有內部可變性的單執行緒型別，例如 `RefCell`，允許跨堆疊框架（stack frame）共享資料，使得被破壞的不變式最終可能被觀察到。
3. 當執行緒發生 panic 時，其堆疊變數的解構子會在執行緒展開（unwind）時執行。解構子可能存取在堆疊較低處也可存取的資料（例如通過 `RefCell` 或 `Rc`），而這些資料具有被破壞的不變式，解構子可能因此觀察到這一點。

[pet]: http://doc.rust-lang.org/std/sync/struct.PoisonError.html

但這些「規避方式」都超出了正常、慣用、安全的 Rust 程式碼範疇，因此它們都作為「提醒」，表示 panic 安全性可能是個問題。因此，在實踐中，Rust 程式設計師對例外安全性的擔憂遠少於擁有完整例外機制的語言。

儘管存在這些規避 Rust 預設緩解措施的方法，Rust 例外安全性的一個關鍵部分是：**安全程式碼永遠不會導致記憶體不安全**，無論是否發生 panic。作為 panic 一部分所觸發的記憶體不安全，都可以追溯到某個 `unsafe` 區塊。

有了這些背景知識，現在讓我們深入探討本 RFC 的核心內容。

## 詳細設計

本 RFC 提議的核心變更是將 `std::thread::catch_panic` 移至新的 `std::panic` 模組，並將函式重新命名為 `recover`。此外，閉包參數上的 `Send + 'static` 限制將被新的特徵 `PanicSafe` 取代，將簽名修改為：

```rust
fn recover<F: FnOnce() -> R + PanicSafe, R>(f: F) -> thread::Result<R>
```

在分析這個新簽名之前，讓我們看看這個新的 `PanicSafe` 特徵。

### `PanicSafe` 標記特徵

如動機一節所討論，閉包參數上目前的 `Send + 'static` 限制對於常見使用情境過於嚴格，但它們可以作為「減速帶」（類似互斥鎖的毒化機制），加入 Rust 預設處理 panic 的緩解策略庫中。

這個標記特徵的目的是識別不需要擔心例外安全性的模式，並預設允許它們。在例外安全性*可能*受到關注的情況下，則需要明確的標記才能允許使用。換句話說，這個標記特徵的作用類似於「有針對性的 `unsafe` 區塊」。

對於實作細節，以下項目將被加入到 `std::panic` 模組中：

```rust
pub trait PanicSafe {}
impl PanicSafe for .. {}

impl<'a, T> !PanicSafe for &'a mut T {}
impl<'a, T: NoUnsafeCell> PanicSafe for &'a T {}
impl<T> PanicSafe for Mutex<T> {}

pub trait NoUnsafeCell {}
impl NoUnsafeCell for .. {}
impl<T> !NoUnsafeCell for UnsafeCell<T> {}

pub struct AssertPanicSafe<T>(pub T);
impl<T> PanicSafe for AssertPanicSafe<T> {}

impl<T> Deref for AssertPanicSafe<T> {
    type Target = T;
    fn deref(&self) -> &T { &self.0 }
}
impl<T> DerefMut for AssertPanicSafe<T> {
    fn deref_mut(&mut self) -> &mut T { &mut self.0 }
}
```

讓我們逐一詳細檢視每個項目：

* `impl PanicSafe for .. {}` - 這使此特徵成為標記特徵，意味著只要其組成部分實作了該特徵，所有型別預設都會實作該特徵。
* `impl<T> !PanicSafe for &mut T {}` - 這表示在處理可變參考時，需要處理例外安全性。考慮 `recover` 函式，這意味著指標可能在區塊內被修改，但一旦退出，資料可能處於或可能不處於無效狀態。
* `impl<T: NoUnsafeCell> PanicSafe for &T {}` - 與上述 `&mut T` 的實作類似，此處的目的是強調資料可以跨越 `recover` 邊界被修改的點。如果 `&T` 不包含 `UnsafeCell`，則不可能進行任何修改，允許是安全的。
* `impl<T> PanicSafe for Mutex<T> {}` - 由於互斥鎖預設被毒化，它們被認為是例外安全的。
* `pub struct AssertPanicSafe<T>(pub T);` - 這是例外安全性的「選擇退出」結構。將某物包裝在此型別中，表示斷言它是例外安全的，不應在跨越 `recover` 邊界時發出警告。否則，此型別的行為就像 `T` 一樣。

#### 使用範例

`PanicSafe` 限制唯一的消費者是閉包型別參數上的 `recover` 函式，這意味著*環境*需要是例外安全的。就錯誤訊息而言，這會導致編譯器針對每個被捕獲的變數發出錯誤，以表明它是否例外安全地跨越邊界共享。

另一個關鍵設計面向是，`PanicSafe` 或 `AssertPanicSafe` 的使用不需要 `unsafe` 程式碼。如上所述，panic 安全性不會在其他安全的程式碼中直接導致記憶體安全問題。

在 `recover` 的正常使用中，`PanicSafe` 和 `AssertPanicSafe` 都不應該需要明確提及。例如，在定義 FFI 函式時：

```rust
#[no_mangle]
pub extern fn called_from_c(ptr: *const c_char, num: i32) -> i32 {
    let result = panic::recover(|| {
        let s = unsafe { CStr::from_ptr(ptr) };
        println!("{}: {}", s, num);
    });
    match result {
        Ok(..) => 0,
        Err(..) => 1,
    }
}
```

此外，如果 FFI 函式改用普通的 Rust 型別，也完全不需要提及 `AssertPanicSafe`：

```rust
#[no_mangle]
pub extern fn called_from_c(ptr: &i32) -> i32 {
    let result = panic::recover(|| {
        println!("{}", *ptr);
    });
    match result {
        Ok(..) => 0,
        Err(..) => 1,
    }
}
```

然而，如果傳入的型別被標記為不具例外安全性，則可以使用 `AssertPanicSafe` 包裝器來使用 `recover`：

```rust
fn foo(data: &RefCell<i32>) {
    panic::recover(|| {
        println!("{}", data.borrow()); //~ ERROR RefCell is not panic safe
    });
}
```

這可以通過簡單地斷言此處的使用確實是例外安全的來修復：

```rust
fn foo(data: &RefCell<i32>) {
    let data = AssertPanicSafe(data);
    panic::recover(|| {
        println!("{}", data.borrow()); // ok
    });
}
```

#### 未來擴展

未來，本 RFC 提議加入以下 `PanicSafe` 的實作：

```rust
impl<T: Send + 'static> PanicSafe for T {}
```

這個實作區塊編碼了 `thread::spawn` 的「例外安全」邊界，但由於一致性規則，目前不被允許。然而，如果可用，它可能會減少需要使用 `AssertPanicSafe` 的假陽性數量。

#### 整體複雜度

新增標記特徵對標準函式庫來說是相當大的舉措。目前的標記特徵 `Send` 和 `Sync` 廣為人知，在整個生態系和標準函式庫中無所不在。由於這些屬性的衍生方式，新增標記特徵可能導致整體複雜度的乘法增長（因為所有型別都必須考慮該標記特徵）。

然而，對於 `PanicSafe`，預期情況並非如此。`recover` 函式並不打算在 FFI 或執行緒池等抽象層之外普遍使用。在 FFI 中，由於大多數型別相對簡單，通常不需要提及 `PanicSafe` 特徵。另一方面，執行緒池需要提及 `AssertPanicSafe`，但可能會傳播 panic 以避免將 `PanicSafe` 作為限制條件暴露出來。

整體而言，`recover` 預期的慣用使用方式應該意味著 `PanicSafe` 很少被提及（如果有的話）。`AssertPanicSafe` 理想上只在真正需要考慮它的地方才需要使用（慣用上並不太頻繁），即使如此，使用起來也很輕量。

### Rust 會有例外嗎？

從技術意義上來說，本 RFC 並非「為 Rust 新增例外」，因為它們已經以 panic 的形式存在。然而，本 RFC 所新增的是一種在執行緒內捕獲這些例外的構造，使標準函式庫更接近其他語言中的例外支援。

捕獲 panic 使得更容易觀察到跨越 `catch_panic` 邊界所共享之資料結構的被破壞不變式，這可能增加例外安全性問題出現的可能性。

這一步的風險在於，捕獲 panic 可能成為處理錯誤的慣用方式，從而使例外安全性比今日更令人頭痛（因為更可能後續觀察到被破壞的不變式）。`catch_panic` 函式僅打算在絕對必要的地方使用，例如 FFI 邊界，但如何確保 `catch_panic` 不被過度使用？

`catch_panic` 不太可能成為慣用方式有兩個關鍵原因：

1. 圍繞錯誤處理，特別是圍繞 panic 和 `Result` 的使用，已經有強大且成熟的慣例，並在標準函式庫中穩定使用。這些慣例不太可能一夜之間改變。

2. 長期以來，有一種將 `panic!` 的每次使用都視為中止的意願，這是出於可移植性、編譯時間、二進位檔案大小以及許多其他因素的動機。假設採取這一步驟，對函式庫來說通過 panic 傳遞預期的錯誤並依賴消費者使用 `catch_panic` 來處理它們，將是極不明智的。

以下是 `Result` 和 `panic` 慣例的摘要，在本 RFC 之後這些慣例仍然有效：

#### Result vs Panic

目前在 Rust 中，有兩種主要策略來表示函式可能失敗：

* `Result` 代表函式庫作者已知的錯誤/邊緣情況，並期望函式庫的消費者處理它們。

* `panic` 代表函式庫作者未預期發生的錯誤，例如合約違反，因此不期望消費者以任何特定方式處理它們。

另一種表達這種區分的方式是：

* `Result` 代表攜帶額外情境資訊的錯誤。這些資訊允許函式的呼叫方處理它們，添加額外的情境資訊，並最終轉換為適合頂層程式的錯誤訊息。

* `panic` 代表不攜帶情境資訊的錯誤（也許除了除錯資訊外）。因為它們代表意外的錯誤，所以無法輕易地由函式的呼叫方處理或呈現給頂層程式（除了說「某些意外的事情出了問題」）。

`Result` 的優點是它表示您作為消費者應該考慮處理的特定邊緣情況，並允許呼叫方精確地決定如何處理錯誤。`Result` 的缺點是定義錯誤並寫下 `Result` + `try!` 並不總是最符合人體工學的。

`panic` 的優缺點本質上與 `Result` 相反：易於使用（除了 panic 本身之外無需寫任何東西），但難以確定何時會發生 panic 或以自訂方式處理它，即使使用 `catch_panic` 也是如此。

這些區分證明了對越界索引等情況使用 `panic` 的合理性：這類錯誤代表程式設計錯誤，(1) 函式庫作者按定義未意識到，且 (2) 呼叫方無法有意義地處理。

就使用啟發式規則而言，`panic` 應該很少（如果有的話）用於回報例行錯誤，例如通過與系統通訊或 IO 時的錯誤。如果 Rust 程式呼叫 `rustc`，而 `rustc` 找不到，可能會誘使使用 panic，因為這個錯誤是意外的且難以恢復。然而，程式的使用者會受益於中間程式碼添加關於正在進行之操作的情境資訊，而程式可以以他們能理解的術語報告錯誤。雖然這個錯誤很少見，但**當它發生時，它不是程式設計師的錯誤**。簡而言之，panic 大致類似於不透明的「發生了意外錯誤」訊息。

穩定化 `catch_panic` 對導致這些慣例的 `Result` 和 `panic` 之間的取捨影響甚微。

## 缺點

本 RFC 的一個缺點是它可能削弱 Rust 的錯誤處理方案。隨著例外的「捕獲」構造的加入，函式庫作者可能不清楚應該使用 panic 還是 `Result` 作為其錯誤型別。然而，如上所述，Rust 圍繞錯誤處理的設計一直不得不應對這兩種策略，而我們的慣例並不會因為穩定化 `catch_panic` 而發生實質性的改變。

## 替代方案

一個替代方案（某種程度上更像是一個補充）是讓標準函式庫完全放棄所有例外安全性緩解措施。如動機一節所述，例外安全性不會導致記憶體不安全，除非與 unsafe 程式碼配合，因此完全移除互斥鎖毒化措施並簡單地要求消費者 100% 處理例外安全性，也許是可能的。

這個替代方案的動機是說，規避預設緩解措施的方法足夠多，以至於不值得嘗試堵住某些漏洞而不堵其他漏洞。然而，仔細檢視後，安全程式碼需要擔心例外安全性的領域僅限於單執行緒情況。例如，`RefCell`、解構子和 `catch_panic` 都只在單一執行緒中暴露可能通過 panic 破壞的資料。

一旦跨越執行緒邊界，目前唯一可以可變共享資料的方式是通過 `Mutex` 或 `RwLock`，兩者預設都會被毒化。這種共享方式對於多執行緒程式碼是基本的，而預設毒化允許安全程式碼自由使用多個執行緒，而不必考慮跨執行緒的例外安全性（因為被毒化的資料將撕毀所有連接的執行緒）。

Rust 多執行緒程式設計的這個特性被認為足夠重要，以至於不應預設移除毒化，事實上，一個假設中的新 `thread::scoped` API（`catch_panic` 的粗略對應物）也可以預設傳播 panic（如毒化一樣），並具備選擇退出的能力（如 `PoisonError`）。

## 待解決的問題

- 在實踐中，即使 `'static` 和 `Send` 限制在理論上不可強制執行，是否值得保留它們作為緩解措施？這將要求執行緒池使用 unsafe 程式碼，但這可能是可以接受的。

- `catch_panic` 應該在其目前所在的 `std::thread` 中穩定化，還是在其他地方？
