> 本文為 [RFC 2116](https://rust-lang.github.io/rfcs/2116-alloc-me-maybe.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: fallible_collection_alloc
- Start Date: 2017-08-18
- RFC PR: [rust-lang/rfcs#2116](https://github.com/rust-lang/rfcs/pull/2116)
- Rust Issue: [rust-lang/rust#48043](https://github.com/rust-lang/rust/issues/48043)

## 摘要
[summary]: #summary

為標準集合 API 新增最低限度的可失敗記憶體配置支援。具體分兩種方式實作：

* 對於使用展開（unwinding）的使用者，新增 `oom=panic` 設定，使全域配置器在記憶體不足（OOM）時觸發 panic。
* 對於不使用展開的使用者，新增 `try_reserve() -> Result<(), CollectionAllocErr>` 方法。

前者對使用展開的使用者已足夠，但後者對其他使用者來說並不完整（儘管這是個不錯的 80/20 解決方案）。完整解決不使用展開情境的問題留待未來的工作處理。


## 動機
[motivation]: #motivation

許多集合方法可能需要進行記憶體配置（push、insert、extend、entry、reserve、with_capacity……），而這些配置可能失敗。在 Rust 歷史早期，我們做出了一個政策決定：不在 API 層面暴露這個事實，而是選擇直接中止（abort）。這是因為大多數開發者並未準備好處理它，也不感興趣。雜亂無章地處理配置失敗很可能導致許多從未測試的程式碼路徑，進而引發錯誤。我們稱這種方法為「*不可失敗（infallible）*」集合配置，因為在開發者的模型中，配置就是不會失敗的。

不幸的是，這種立場在 Rust 設計目標的幾個情境中是難以為繼的。本 RFC 旨在建立一套基本的「*可失敗（fallible）*」集合配置 API，讓使用者能在需要時處理配置失敗。本 RFC 並不試圖完美解決所有使用情境，但確實打算明確這些使用情境的目標與限制，並勾勒出一條能夠逐一解決的前進路徑。

本 RFC 考慮了 4 種使用者類型：

* 嵌入式（embedded）：任務導向、追求穩健、使用記憶體池、不使用展開
* Gecko：半任務導向、盡力而為、使用全域配置、不使用展開
* 伺服器（server）：任務導向、半穩健、使用全域配置、使用展開
* 執行時期（runtime）：全系統層面、追求穩健、使用全域配置、不使用展開




### 使用者類型：嵌入式

嵌入式開發者主要與 Rust 目前的策略高度契合。首先，嵌入式開發者會盡量*避免*動態記憶體配置。記憶體理想上應在啟動時全部分配完畢。在不可行的情況下，直接中止進程通常是次優選擇。穩健的嵌入式系統本來就需要能夠從崩潰中恢復，而中止是完全萬無一失的方法。

然而，有時嵌入式系統需要處理一些具有不可預測配置需求的使用者定義任務，此時在 OOM 時完全崩潰並不合適。在這些情況下，處理配置失敗才是正確的解決方案。發生失敗時，整個任務通常會回報失敗並被終止。為了確保穩健性，任務的所有配置通常被隔離在單一的記憶體池中，以便輕鬆清理。這能確保沒有資源洩漏，也有助於避免記憶體碎片化。值得注意的是，嵌入式開發者願意且有能力掌控所有配置，以正確執行這項操作。

部分嵌入式系統確實使用展開，但這非常罕見，因此無法視為理所當然。

他們似乎樂於有某種系統來防止不可失敗的配置被使用。




### 使用者類型：Gecko

Gecko 同樣主要與 Rust 目前的策略高度契合。大部分情況下，他們會自由地進行配置，並接受在 OOM 時崩潰。尤其是現在 Firefox 已是多進程架構，這更加容易接受。然而，作為*品質實作*的考量，他們偶爾會讓某些子程式具備可失敗性。例如，若因一張巨大的圖片導致頁面無法載入，那就相當糟糕。同樣地，在處理樣式表時記憶體耗盡，與無法下載樣式表並沒有本質上的差異。

然而與嵌入式的情況不同，這並非以特別有原則的方式進行。有些部分可能是可失敗的，有些可能是不可失敗的。沒有使用記憶體池來隔離任務。這只是一種盡力而為的做法。

Gecko 在建置時不使用展開。

他們似乎樂於有某種系統來防止不可失敗的配置被使用。

Gecko 對這套 API 的迫切需求，使其不得不暫時分叉（fork）幾個標準函式庫中的集合，這正是本 RFC 的主要動機。




### 使用者類型：伺服器

這代表一台使用執行緒或 futures 處理任務的普通商用伺服器。

與嵌入式情況類似，在任務粒度上處理配置失敗，對於品質實作而言是理想的。然而，與嵌入式開發不同，完全掌控一切並確保配置失敗被穩健地處理，在成本上並不被認為實際可行。

這裡可以使用展開，且展開似乎是首選解決方案，因為它能最大化配置失敗從所使用的各種函式庫中冒泡傳遞出來的機會。這不太可能是完全穩健的，但這是可以接受的。

使用展開時，不可失敗配置的檢查器看起來沒有明顯的使用場景。




### 使用者類型：執行時期

一個帶有垃圾回收的執行時期（例如 SpiderMonkey 或 Microsoft CLR），通常被期望能避免因記憶體不足而崩潰。不同的情況下會使用不同的策略和配置器。最顯著的是，有在 GC 堆積（heap）上為執行中的腳本進行的配置，以及在全域堆積上為執行時期自身處理（例如執行 JIT 編譯）進行的配置。

GC 堆積上的配置對我們的目的而言並不特別重要，因為這些配置需要有特殊的格式以供追蹤，並由執行時期管理。執行時期可能永遠不會想要建立一個以 GC 堆積為後端的原生 `Vec`，但 `Vec` *可能*包含執行時期必須追蹤的 GC 指標。值得慶幸的是，這與 `Vec` 本身的配置過程無關。

在執行 GC 時，配置資料結構可以實現更快速或更具響應性的策略，但系統必須在配置失敗時做好回退到佔用更少記憶體的解決方案的準備。在極端情況下，關鍵程式碼段中非常小的配置可能是不可失敗的。

在執行 JIT 時，記憶體耗盡通常可以透過使編譯失敗並留在較低優化的模式（例如解譯器）中來優雅地處理。大部分情況下，這裡使用可失敗配置。然而，SpiderMonkey 偶爾會採用一種有趣的可失敗與不可失敗配置混合使用的方式，以避免在某些特別複雜的子程式中傳遞錯誤。本質上，預先保留一塊記憶體，並靜態保證其對子程式完成任務已足夠，子程式中的所有配置隨後被視為不可失敗。在除錯建置中，記憶體耗盡會觸發中止。在正式（release）建置中，會先嘗試獲取更多記憶體並繼續，但若失敗則中止。

儘管執行時期所託管的語言在 GC 堆積記憶體耗盡時可能有用於 OOM 條件的展開/例外機制，但執行時期本身通常不使用展開來處理其自身的配置失敗。

由於混合使用可失敗/不可失敗配置，防止使用不可失敗配置的工具可能並不適用。

執行時期開發者的類型似乎與資料庫開發者的類型密切相符（本 RFC 未對後者進行深入研究）。資料庫在某種意義上就是其查詢語言（例如 SQL）的執行時期，具有類似的可靠性要求。

補充說明：這個領域的許多開發者擁有一種測試功能，可以重複執行測試案例，並在配置器層級注入 OOM。這對我們的限制沒有太大影響，但為了解決「許多未測試路徑」的問題，值得牢記。




### 補充背景：集合目前如何處理配置

我們所有的集合都認為存在兩種值得關注的情況：

* 容量過大（超過 `isize::MAX`），以 `panic!("capacity overflow")` 處理
* 配置器回傳錯誤（即使是 Unsupported），以呼叫 `allocator.oom()` 處理

更複雜的是，在 64 位元平台上，我們不直接檢查 `isize::MAX` 條件，而是依賴配置器在任何遠超過頁面表所能支援的請求數量時確定性地失敗（我們支援的任何 64 位元系統，即使使用新型的 5 層頁面表，也不會用到所有 64 位元的指標空間）。這意味著 64 位元平台在發生災難性大配置時的行為略有不同（是中止而非 panic）。

這些行為是有意設計的，但可能動機不夠充分，[如此處所討論的](https://github.com/rust-lang/rust/issues/42808)。其中一些細節有文件記載，但並不正確或不夠詳盡。例如，`Vec::reserve` 只提到在 `usize` 溢位時觸發 panic，這在 64 位元上是正確的，但在 32 位元或 16 位元上則不然。奇怪的是，`Vec` 的文件中找不到任何關於記憶體不足條件或中止的說明。

更複雜的是，（不穩定的）`heap::Alloc` 特徵目前記載任何 OOM 實作都可以 panic *或*中止，因此集合使用者需要假設這兩種情況都可能發生。這在設計上是有意的，因為它被認為是本地配置器所需的，但在全域情況下被認為是一個疏忽。這是因為 `Alloc` 主要是圍繞本地配置器設計的。

這已經夠混亂了（坦白說，作者應負相當大的責任），以至於作者預期沒有人依賴這裡的特定行為，而且這些行為可以相當自由地更改。也就是說，本提案的主要版本並不試圖改變這些行為。這當然是個合理的替代方案。




### 補充背景：C(++) 中的配置失敗

在 C(++) 中，集合配置失敗有兩種處理方式：透過錯誤回傳值，以及透過展開（僅限 C++）。C++ 標準函式庫（STL）只透過例外提供可失敗配置，但更廣泛的生態系統也使用回傳值。例如，Mozilla 自己的標準函式庫（MFBT）只使用回傳值。

不幸的是，嘗試在 C(++) 中處理配置失敗一直是關鍵安全漏洞的歷史根源。例如，如果重新配置陣列失敗但未被注意到，陣列的使用者最終可能認為它有比實際更多的空間，並在配置的末尾之後寫入。

基於回傳值的方法存在問題，因為兩種語言都沒有良好的設施來強制要求結果必須被*檢查*。這裡有兩個值得注意的情況：當配置結果是某種錯誤碼（例如布林值）時，或結果是指向配置的指標（或指示失敗的特定指標）時。

在錯誤碼的情況下，兩種語言都沒有原生設施來強制必須檢查錯誤碼。然而，可以使用像 GCC 的 `warn_unused_result` 這樣的編譯器專用屬性。不幸的是，沒有任何東西能強制錯誤碼被*正確地*使用。在指標的情況下，盲目地解參考（dereference）被認為是有效的使用方式，這會欺騙基本的靜態分析工具。

展開在這方面優於錯誤碼，因為完全忽略一個例外會中止進程。作者的理解是，問題來自 C++ 集合複雜的例外安全規則。

這兩個擔憂在 Rust 中都得到了部分緩解。對於回傳值，`Result` 和 `bool` 有適當的預設啟用的 must-use 檢查。然而同樣地，沒有任何東西強制它們被正確使用。在指標的情況下，如果 `Result` 是 `Err`，我們可以防止你獲得指標。對於展開，在 Rust 中遭遇例外安全問題要困難得多，尤其是因為 copy/move 不能被重載。然而，unsafe 程式碼可能會遇到問題。




### 補充背景：記憶體過量提交與 OOM Killer

部分作業系統可以被設定為假裝擁有比實際更多的記憶體。這通常是假裝配置實體記憶體頁面，但只有在頁面被存取時才真正這樣做的結果。例如，分叉（fork）一個進程本應建立進程記憶體的兩份獨立副本，但可以透過簡單地將所有頁面標記為*寫入時複製（copy on write）*，讓進程共享相同的實體記憶體來避免這種情況。第一個修改共享頁面的進程會觸發頁面錯誤（page fault），作業系統透過為其正確配置新的實體頁面來處理。類似地，為了推遲將新鮮記憶體頁面清零，作業系統可能使用寫入時複製的零頁面。

這樣做的結果是，配置失敗可能在記憶體首次*被存取*時發生，而不是在實際請求時。如果發生這種情況，某個進程需要放棄其記憶體，這可能意味著作業系統終止你的進程（或另一個隨機的進程！）。

這種策略被用於許多 *nix 的變體/衍生版本，包括 Android、iOS、MacOS 和 Ubuntu。

部分開發者會嘗試以此為由，主張永遠不要嘗試處理配置失敗。本 RFC 不認為這是合理的立場。首先也是最重要的：Windows 不這樣做。因此，任何在 Windows 上大量使用的軟體（例如 Firefox）都可以合理地嘗試在那裡處理配置失敗。同樣地，過量提交可以在許多作業系統上被完全或部分禁用。例如，Linux 的預設行為實際上是對「明顯」過大而無法處理的配置請求回報失敗。




### 補充背景：在不遺失資料的情況下從配置失敗中恢復

Rust 中最常見的集合介面要求你將資料移動（move）到其中，而在處理這些資料的過程中可能發生配置失敗。以一個基本例子來說，`push` 會消耗（consume）一個 `T`。為了避免資料遺失，這個 `T` 應該被回傳，因此可失敗的 `push` 需要如下的簽名：

```rust
/// Inserts the given item at the end of the Vec.
///
/// If allocating space fails, the item is returned.
fn push(&mut self, item: T) -> Result<(), (T, Error)>;
```

更困難的是像 `extend` 這樣的 API，它通常無法預測配置大小，因此在處理過程中必須持續重新配置。它也無法知道是否需要為一個元素預留空間，直到該元素被疊代器產生。因此 `extend` 可能有如下的簽名：

```rust
/// Inserts all the items in the given iterator at the end of the Vec.
///
/// If allocating space fails, the collection will contain all the elements
/// that it managed to insert until the failure. The result will contain
/// the iterator, having been run up until the failure point. If the iterator
/// has been run at all, the last element yielded will also be returned.
fn extend<I: IntoIter<Item=T>>(&mut self, iter: I)
    -> Result<(), (I::IntoIter, Option<T>, Err)>
```

請注意，這個 API 之所以能運作，是因為 `Iterator` 的簽名目前保證產生的元素的生命週期長於疊代器本身。如果我們未來支援所謂的「串流疊代器（streaming iterators）」，情況就不會如此了，串流疊代器產生的元素會指向自身。




## 指南級說明
[guide-level-explanation]: #guide-level-explanation

由於我們的使用者類型之間的需求差異，沒有一種萬能的解決方案。本 RFC 提出兩種解決方案，以最小的工作量達到最大的影響：

* 對於伺服器使用者，提供一個 `oom=panic` 設定，與 `panic=abort` 的方式相同。
* 對於其他所有人，將 `try_reserve` 和 `try_reserve_exact` 作為標準集合 API 加入。



### oom=panic

在 Cargo.toml 中套用此設定，會將全域配置器的 `oom()` 函式的行為從目前的中止改為 panic。如伺服器使用者類型中所討論的，這將允許以最小的努力在任務邊界處理 OOM，對伺服器開發者不需要任何工作，對函式庫維護者也不需要任何工作。

如果使用執行緒-每個任務（thread-per-task）模型，OOM 將自然地在執行緒邊界被捕獲。如果使用不同的模型，任務可以使用 `thread::catch_unwind` 或 `Future::catch_unwind` API 來隔離。

我們暴露一個旗標，而不是改變預設行為，因為我們主張*在預設情況下* Rust 程式設計師不應該嘗試從配置失敗中恢復。

例如，一個希望以這種方式工作的專案，會在其 Cargo.toml 中加入：

```toml
[profile]
oom = "panic"
```

然後在其應用程式中，執行類似這樣的操作：

```rust
fn main() {
    set_up_event_queue();
    loop {
        let event = get_next_event();
        let result = ::std::panic::catch_unwind(|| {
            process_event(&mut event)
        });

        if let Err(err) = result {
            if let Some(message) = err.downcast_ref::<&str>() {
                eprintln!("Task crashed: {}", message);
            } else if let Some(message) = err.downcast_ref::<String>() {
                eprintln!("Task crashed: {}", message);
            } else {
                eprintln!("Task crashed (unknown cause)");
            }

            // Handle failure...
        }
    }
}
```




### try_reserve

`try_reserve` 和 `try_reserve_exact` 將被加入到 `HashMap`、`Vec`、`String` 和 `VecDeque` 中。這些方法將具有與其不可失敗對應版本完全相同的 API，但 OOM 將作為錯誤情況暴露出來，而不是呼叫 `Alloc::oom()`。它們將具有以下簽名：

```rust
/// Tries to reserve capacity for at least `additional` more elements to be inserted
/// in the given `Vec<T>`. The collection may reserve more space to avoid
/// frequent reallocations. After calling `reserve`, capacity will be
/// greater than or equal to `self.len() + additional`. Does nothing if
/// capacity is already sufficient.
///
/// # Errors
///
/// If the capacity overflows, or the allocator reports a failure, then an error
/// is returned. The Vec is unmodified if this occurs.
pub fn try_reserve(&mut self, extra: usize) -> Result<(), CollectionAllocErr>;

/// Ditto, but has reserve_exact's behaviour
pub fn try_reserve_exact(&mut self, extra: usize) -> Result<(), CollectionAllocErr>;

/// Augments `AllocErr` with a CapacityOverflow variant.
pub enum CollectionAllocErr {
    /// Error due to the computed capacity exceeding the collection's maximum
    /// (usually `isize::MAX` bytes).
    CapacityOverflow,
    /// Error due to the allocator (see the `AllocErr` type's docs).
    AllocErr(AllocErr),
}
```

我們只提議這些方法，因為它們代表了第三方可以在其上開發可失敗配置 API 的最小建構基石。例如，以下是一些基本的實作：

```rust
impl<T> FallibleVecExt<T> for Vec<T> {
    fn try_push(&mut self, val: T) -> Result<(), (T, Err)> {
        if let Err(err) = self.try_reserve(1) { return Err((val, err)) }
        self.push(val);
    }

    fn try_extend_exact<I>(&mut self, iter: T) -> Result<(), (I::IntoIter, Err)>
        where I: IntoIter,
              I::IntoIter: ExactSizeIterator<Item=T>, // note this!
    {
        let iter = iter.into_iter();

        if let Err(err) = self.try_reserve(iter.len()) { return Err((iter, err)) }

        self.extend(iter);
    }
}
```

請注意，消耗疊代器的實作僅限於 `ExactSizeIterator`，因為這讓我們能夠精確預測所需的空間。在實務上，這不應該構成太大的限制，因為這些 API 的大多數使用情況只是將陣列放入陣列，或將映射（map）放入映射。只有像 `filter` 這樣的東西才會產生不可預測大小的疊代器。




## 參考級說明
[reference-level-explanation]: #reference-level-explanation



### oom=panic

免責聲明：對這裡所有機制不是非常熟悉，所以這是一個粗略的草案，希望有研究過這些細節的人能夠幫助充實。

我們在 rustc 中加入一個 `-C oom=abort|panic` 旗標，它會改變連結進來的 `__rust_oom` 的實作，使其要麼 panic 要麼中止。也許這應該只是改變 libcore（liballoc?）中一個 `extern static bool` 的值，而 `__rust_oom` 的實作應該去檢查這個值？

與 `panic=abort` 旗標不同，這不應該讓你的 crate 與具有不同選擇的 crate 不相容。只有特定子集的目標類型應該能夠設定此旗標，例如這是一個可執行檔層級的決定？

Cargo 也會加入一個 `oom=abort=panic` 設定檔設定，以設定 rustc 旗標。其值在依賴項中應被忽略？



### try_reserve

[Vec 的 try_reserve 實作可以在這裡找到](https://github.com/rust-lang/rust/pull/43890)

除此之外，指南級說明涵蓋了所有有趣的細節。




## 缺點
[drawbacks]: #drawbacks

新增 `oom=panic` 支援似乎沒有任何缺點。

`try_reserve` 唯一嚴重的缺點是它並不是一個完整的解決方案，而且它可能無法與未來針對此問題的「完整」解決方案在慣用法上相符。




## 理由與替代方案
[alternatives]: #alternatives



### 始終在 OOM 時 panic

我們可能不應該在實際的 `Alloc` 特徵中強制要求這一點，但我們當然可以改變全域 `Alloc` 實作的行為方式。本 RFC 基於以下兩個原因不提議這樣做。

第一個原因基本上是「不要打破現狀」的考量。值得注意的是，unsafe 程式碼可能依賴全域 OOM 不展開，出於例外安全的原因。作者預期，如果我們決定這樣做，這類程式碼可以很容易地被修改為具有例外安全性。

第二個原因是，作者仍然認為出於前面各節所述的原因，在預設情況下不鼓勵處理 OOM 是合理正確的。




### 消除 CapacityOverflow 的區分

集合可以創建一個 `AllocErr::Unsupported("capacity overflow")` 並將其傳遞給配置器。大概這不會對配置器造成不良影響？然後 `oom=abort` 旗標可以用來完全控制配置失敗是 panic 還是中止（對於參與的配置器而言）。

同樣地，這被避免只是為了讓事情「保持原狀」。在這種情況下，它將是對合法記載的 API 行為（在 `usize` 溢位時 panic）的改變，但同樣地，那份文件甚至並不完全準確。




### 消除 64 位元的差異

這個差異的存在，字面上是為了在 64 位元平台上配置集合時節省一個完全可預測的比較與分支指令，考量到成功路徑的昂貴程度，這可能是微不足道的。此外，在這裡暴露 `CapacityOverflow` 變體會略微加劇這種差異。

同樣地，這不被提議，以避免打破現狀。




### CollectionAllocErr

`CollectionAllocErr` 有幾種不同的可能設計：

* 直接讓它是 `AllocErr`
* 移除 `AllocErr` 變體中的酬載（payload）
* 直接讓它是 `()`（這樣 `try_reserve` 基本上回傳一個布林值）

`AllocErr` 已經有一個 `Unsupported(&'static str)` 變體來捕獲任何雜項配置問題，所以 `CapacityOverflow` 可以合理地塞進去。我們選擇將其分開，以最準確地反映集合今天對這些問題的思考方式——`CapacityOverflow` 對應到 panic，而 `AllocErr` 對應到 `oom()`。終端使用者可能根本不在乎，就像集合實際上不在乎 `AllocErr` 是 `Exhausted` 還是 `Unsupported` 一樣。

我們也可能應該抑制 `AllocErr` 的細節，以「隱藏」集合如何解釋它們接收到的請求。這看起來不那麼重要，而且有可能阻礙某人使用他們自己的本地配置器。

最極端的版本是只說「有一個錯誤」而不提供任何資訊。真正偏好這樣做的唯一原因是為了減少程式碼膨脹；目前的 Rust 編譯器對 `Result` 酬載的處理效率確實不高。這應該*最終*會被修正，因為 `Result` 是非常重要的？

我們只是選擇了資訊最豐富的版本，以防這在某些情況下有用。




### 未來工作：不可失敗配置效果系統（含可攜性 Lint）

我們的幾位使用者表達了對某種系統的渴望，以防止函式使用不可失敗配置。這本質上是一個效果系統（effect system）。

實作此功能的一種可能方式是使用*可攜性 lint*系統。特別是在 [RFC-1868](https://github.com/rust-lang/rfcs/blob/master/text/1868-portability-lint.md#subsetting-std) 中作為未來工作提議的「子集化」可攜性 lint。

該系統應該處理諸如「我沒有浮點運算支援」或「我沒有 `AtomicU64`」之類的事情。「我沒有不可失敗配置支援」是非常相似的概念。這可以限定在模組或函式的範圍內。


### 未來工作：完整的 Result API

儘管本 RFC 相當乾淨完整地處理了「想要展開」的情況，但它讓不使用展開的世界面臨一個不完美的解決方案。特別是，它對於像 `BTreeMap` 這樣具有不可預測配置的集合完全無用。本提案擱置此問題，因為解決它將是一個重大變更，無論如何都可能讓一些人不滿。

作者傾向於我們不要花太多時間關注這些解決方案，但會在此記錄下來，僅供參考。此外，出於這些目的，我們只討論 `Vec` 上的 `push` 方法，因為任何針對該問題的解決方案都能乾淨地推廣到其他一切。

廣泛地說，這裡有兩派思想：可失敗操作應該只是方法，以及可失敗操作應該在型別層面加以區分。基本上，你應該能做到：`vec.push(x); vec.try_push(y)` 嗎？還是你會以某種方式獲得一種特殊的 `Vec`，然後 `vec.push(x)` 會回傳一個 `Result`？

應該指出的是，這似乎是一個大量爭議的來源。即使在 gecko 程式碼庫內部，兩種方式都有支持者，因此它實際上同時支援兩者。這可能不是我們應該努力效仿的情況。

型別層面區分的幾個動機：

* 如果透過預設泛型參數完成，那麼程式碼可以泛型地在可失敗或不可失敗的情況下執行某些操作
* 如果透過預設泛型參數完成，它有可能在實作中實現程式碼重用
* 它可以讓你強制 `Vec` 上的所有操作都以可失敗方式執行
* 它可以使使用更符合人體工學（不需要在所有事情前面加 `try_`）

第一點看起來實際上在語義上沒有太多作用。泛型過可失敗性的程式碼與只使用可失敗 API 的程式碼字面上完全相同，在這一點上，如果你想在 OOM 時崩潰，你不妨在最後加上一個 `expect`。唯一的區別似乎是傳播 `Result` 與立即展開/中止之間的效能差異。這在做大量配置的程式碼中確實可能很重要，但並不清楚這有多大關係。尤其是如果基於 `Result` 的程式碼生成得到改善（這有很大的改善空間）。

第二點很有趣，但主要影響集合實作者。讓使用者處理額外的泛型參數以使實作更容易，看起來並不是很有說服力。

此外，這兩個好處必須與預設泛型參數的成本進行權衡：它們運作得不是很好（而且可能永遠不會？），而且大多數人不會費心支援它們，所以使用非預設值只會讓你與生態系統的很大一部分不相容。

第三點更有說服力，但有一些問題。首先，它實際上並不強制函式處理所有配置失敗。你可以創建一個新的 `Vec`、`Box`，或者只是呼叫像 `slice::sort()` 這樣會配置的程式碼，型別不會做任何事情來阻止這種情況。其次，先可失敗地預留空間，然後不可失敗地插入資料是相當常見的模式。例如，在 Gecko 程式碼庫的許多地方可以找到如下的程式碼：

```rust
fn process(&mut self, data: &[Item]) -> Result<Vec<Processed>, CollectionAllocErr> {
    let mut vec = FallibleVec::new();
    vec.reserve(data.len())?

    for x in data {
        let p = process(x);
        self.push(p).unwrap();  // Wait, is this fallible or not?
    }
}
```

在這種情況下，強制所有操作都可失敗可能會造成混淆（並且具有與前一點討論的類似的效率問題）。雖然可以承認，在 Rust 中使用必須被展開的 `Result` 確實好多了。在 Gecko 中，「展開」通常只是盲目地解參考一個指標，如果配置實際上失敗，這就是未定義行為。

第四點當然是值得擁有的，但可能優先級不夠高，不值得創建一個完全獨立的 `Vec` 型別。

所有基於型別的解決方案也有一個相當嚴重的問題：它們在可失敗狀態下無法實作許多核心特徵。例如，`Extend::extend` 和 `Display::to_string` 需要配置且不支援可失敗性。

說了這些，以下是提議的解決方案：


#### 基於方法

相當直接，但有大量重複的程式碼。我們可能最終要麼用 `try_push` 來實作 `push`（這效率不高但簡單），要麼使用巨集。

```rust
impl<T> Vec<T> {
    fn try_push(&mut self, elem: T) -> Result<(), (T, CollectionAllocErr)> {
        if self.len() == self.capacity() {
            if let Err(e) = self.try_reserve(1) {
                return Err((elem, e));
            }
        }

        // ... do actual push normally ...
    }
}
```


#### 泛型（在 Vec 上）

這是一個草圖，不想花太多力氣解決這個難題。

最值得注意的是，它依賴泛型關聯型別（generic associated types），而這目前並不存在，而且可能直到約 2018 年底才會穩定（樂觀估計）。

```rust
trait Fallibility {
    type Result<T, E>;
    fn ok<T, E>(val: T) -> Self::Result<T, E>;
    fn err<T, E>(val: E, details: CollectionAllocErr) -> Self::Result<T, E>;
    // ... probably some other stuff here...?
}

struct Fallible;
struct Infallible;

impl Fallibility for Fallible {
    type Result<T, E> = Result<T, (E, CollectionAllocErr)>;
    fn ok<T, E>(val: T) -> Self::Result<T, E> {
        Ok(val)
    }
    fn err<T, E>(val: E, details: CollectionAllocErr) -> Self::Result<T, E> {
        Err((val, details))
    }
}

impl Fallibility for Infallible {
    type Result<T, E> = T;
    fn ok<T, E>(val: T) -> Self::Result<T, E> {
        val
    }
    fn err<T, E>(val: E, defaults: CollectionAllocErr) -> Self::Result<T, E> {
        unreachable!() // ??? maybe ???
    }
}

struct Vec<T, ..., F: Fallibility=Infallible> { ... }

impl<T, ..., F> Vec<T, ..., F> {
    fn push(&mut self) -> F::Result<(), T> {
        if self.len() == self.capacity() {
            let result = self.reserve(1);
            // ??? How do I match on this in generic code ???
            // (can't use Carrier since we need to add `elem` payload?)
            if result.is_err() {
                // Have to move elem into closure,
                // so can only map_err conditionally
                return result.map_err(move |err| (elem, err));
            }
        }

        // ... do actual push normally ...
    }
}
```



#### 泛型（在 Alloc 上）

與前一個設計的基本概念相同，但 `Fallibility` 特徵被折疊進 `Alloc` 特徵中。然後可以使用 `FallibleHeap` 或 `InfallibleHeap`，或者也許是 `Infallible<Heap>`？這迫使任何想要支援泛型配置器的人也要支援泛型可失敗性。它需要對配置器 API 進行完全重新設計，並依賴於泛型關聯型別。



#### FallibleVec

直接創建一個完全獨立的型別。包含一個 `into_fallible(self)`/`into_infallible(self)` 轉換，這是零成本的，因為實際表示方式沒有改變。如果這有價值，可以在程式的不同部分之間切換「可失敗/不可失敗的階段」。從實作角度來看，基本上與方法方式相同，但我們還需要複製非配置方法以鏡像 API。

或者，我們可以創建 `FallibleVec<'a, T>` 和 `as_fallible(&mut self)`，這是像 `Iterator`/`Entry` 一樣的臨時視圖（view）。這可能與我們處理這類事情的方式更加一致。這也使「臨時」可失敗性更容易，但代價是無法永久變成可失敗的：

```rust
vec.as_fallible().push(x)?

// vs

let vec = vec.into_fallible();
vec.push(x)?
let vec = vec.into_infallible();

// but this actually works:

return vec.into_fallible()
```



## 未解決的問題
[unresolved]: #unresolved-questions

* `oom=panic` 在編譯器中應該如何精確實作？
* `oom=panic` 對於依賴項應該如何精確運作？
