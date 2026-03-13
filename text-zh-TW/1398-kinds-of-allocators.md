> 本文為 [RFC 1398](https://rust-lang.github.io/rfcs/1398-kinds-of-allocators.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: allocator_api
- Start Date: 2015-12-01
- RFC PR: [rust-lang/rfcs#1398](https://github.com/rust-lang/rfcs/pull/1398)
- Rust Issue: [rust-lang/rust#32838](https://github.com/rust-lang/rust/issues/32838)

## 摘要
[summary]: #summary

新增一個標準的配置器介面，並支援使用者自定義配置器，具有以下目標：

 1. 允許函式庫（無論在 libstd 或其他地方）對特定配置器具備泛型能力，以支援不同的、具狀態的、各容器獨立的配置器。

 2. 要求客戶端在配置與釋放位置提供中繼資料（如區塊大小和對齊），以確保熱路徑盡可能高效。

 3. 提供關於物件在記憶體中佈局的高階抽象。

關於 GC：我們計劃允許未來的配置器透過標準化的反射式 GC 介面來整合自身，但將此類整合的規範留給後續 RFC。（本設計描述了一種在未來加入此功能的方式，同時確保客戶端不會意外啟用並冒著不健全行為的風險。）

## 動機
[motivation]: #motivation

如 [RFC PR 39][]（以及 [RFC PR 244][] 中重申的）所述，現代通用配置器雖然很好，但由於它們必須做出的設計權衡，無法在所有情境中都是最佳的。（值得一讀的還有像 [Reconsidering Custom Malloc](#reconsidering-custom-memory-allocation) 等論文中對此主張的討論。）

因此，標準函式庫應該允許客戶端插入自己的配置器來管理記憶體。

### 配置器在 C++ 系統程式設計中的使用

在 C++ 中使用自定義配置器的典型理由包括以下幾點：

  1. 速度：自定義配置器可以針對某一客戶端的特定記憶體使用模式進行調整。這可以帶來以下優勢：

     * 基於 bump-pointer 的配置器（當可用時）比呼叫 `malloc` 更快。

     * 新增記憶體填充可以減少／消除快取行的偽共享。

  2. 穩定性：透過隔離不同的子配置器並對其施加硬性記憶體限制，可以更好地處理記憶體不足的情況。

     如果所有東西都來自單一的全域堆積，處理記憶體不足的情況就會困難得多，因為當處理器執行時，它幾乎肯定無法為自己的工作配置任何記憶體。

  3. 檢測與除錯：可以替換為自定義配置器來收集資料，例如配置次數或請求被服務的時間。

### 配置器應該具有「Rust 風格」

此外，對於 Rust 我們希望一個配置器 API 設計能夠善用核心型別機制和語言慣用法（例如使用 `Result` 來傳播動態錯誤條件），並為配置器客戶端的常見模式提供預製函式（例如配置單一型別實例，或配置動態決定長度的某些型別陣列）。

### 垃圾回收整合

最後，我們希望我們的配置器設計能夠允許未來加入垃圾回收（GC）介面。

至少，我們不希望因為選擇了一個與 GC 根本不相容的配置器 API 而意外地*阻止* GC。

（然而，本 RFC 實際上並未提出如何將配置器與 GC 整合的具體方案。）

## 詳細設計
[design]: #detailed-design

### `Allocator` 特徵概覽

`Allocator` 特徵原型的原始碼在[附錄][Source for Allocator]中提供。但由於該節篇幅較長，這裡我們概述 `Allocator` API 的重點。

（另見[逐步解說][walk thru]節，其中實際連結到程式碼的各個章節。）

 * 特徵的基本實作只需要兩個方法（`alloc` 和 `dealloc`）。只需相對少的工作就能讓初始實作運行起來。

 * 所有可能無法滿足請求的方法都回傳 `Result`（而不是內建假設它們會 panic 或中止）。

   * 此外，配置器實作被建議不要在配置方法的呼叫期間因記憶體不足（OOM）而直接 panic 或中止；相反，希望報告特定配置器發生 OOM 的客戶端可以透過 `Allocator::oom()` 方法來做到。

   * OOM 不是唯一可能發生的錯誤類型；配置器可以注入更具體的錯誤型別來指示配置失敗的原因。

 * 任何配置的中繼資料都封裝在 `Layout` 抽象中。這個型別攜帶（至少）記憶體請求的大小和對齊需求。

   * `Layout` 型別提供了一大系列的函式式建構方法，用於透過組合來建立記憶體佈局的描述。

     * 任何具大小型別 `T` 都可以透過 `Layout::new::<T>()` 映射到其 `Layout`，

     * 異質結構；例如 `layout1.extend(layout2)`，

     * 同質陣列型別：`layout.repeat(n)`（其中 `n: usize`），

     * 後面兩個方法有壓縮和非壓縮的變體。

   * `Allocator` 的輔助方法如 `fn alloc_one` 和 `fn alloc_array` 允許客戶端程式碼與配置器互動，而不需要直接建構 `Layout`。

 * 一旦 `Allocator` 實作者讓 `fn alloc` 和 `fn dealloc` 方法正常運作，就可以提供其他方法的覆寫，提供利用配置器底層特定細節的鉤子。

   * 特別是，介面提供了幾種方式讓客戶端可能重用與區塊關聯的多餘記憶體。

   * `fn realloc` 是一種常見模式（客戶端希望該方法在滿足 `realloc` 請求時重用原始記憶體）。

   * `fn alloc_excess` 和 `fn usable_size` 提供了另一種模式，其中你的配置器告訴客戶端為滿足請求而提供的多餘記憶體，而客戶端可以直接擴展到那些多餘記憶體中，而不需要透過配置器本身進行往返請求。

### 配置器及其記憶體區塊的語意
[semantics of allocators]: #semantics-of-allocators-and-their-memory-blocks

一般而言，配置器提供對記憶體池的存取，該記憶體池擁有一定量的後備儲存。記憶體池從該儲存中切出區塊，透過配置器將其作為個別記憶體區塊分發給客戶端請求。（這裡的「客戶端」通常是某個容器函式庫，如 `Vec` 或 `HashMap`，已被適當參數化使其具有 `A:Allocator` 型別參數。）

因此，程式、集合函式庫和配置器之間的互動可能看起來像這樣：

<img width="800" src="https://rawgit.com/pnkfelix/pnkfelix.github.com/69230e5f1ea140c0a09c5a9fdd7f0766207cdddd/Svg/allocator-msc.svg">

如果你無法看到這裡連結的 SVG，請嘗試 [ASCII 圖版本][ascii-art]附錄。
此外，如果你對 SVG 有修改建議，歡迎在該附錄中寫下評論；（但請務必明確表示你是在指出對 SVG 的建議）。

一般而言，配置器可能就是後備記憶體池本身；或者配置器可能僅僅是一個參考記憶體池的*控制代碼*。在前者的情況下，當配置器離開作用域或以其他方式被丟棄時，記憶體池也會被丟棄；在後者的情況下，丟棄配置器對記憶體池沒有影響。

 * 一個作為控制代碼的配置器是全域堆積配置器，其關聯的記憶體池是底層的 `#[allocator]` crate。

 * 另一個作為控制代碼的配置器是 `&'a Pool`，其中 `Pool` 是某個實作了可共享後備儲存的結構。大型[範例][example]節展示了這樣的實例。

 * 一個本身就是記憶體池的配置器會是一個類似於 `Pool` 的型別，直接實作 `Allocator` 介面，而不是透過 `&'a Pool`。

 * 一個介於兩個極端之間的情況可能是像 `Rc<RefCell<Pool>>` 這樣形式的配置器。這反映了一組配置器控制代碼之間的*共享*所有權：丟棄一個控制代碼不會丟棄記憶體池，只要至少還有一個其他控制代碼存在，但丟棄最後一個控制代碼就會丟棄記憶體池本身。

   FIXME：`RefCell<Pool>` 不會與這裡設想的配置器 API 一起運作；見 [comment from gankro][]。我們需要在此 RFC 被接受之前解決這個問題（也許只是指出它是非法的並建議一個標準模式來繞過它）。

[comment from gankro]: https://github.com/rust-lang/rfcs/pull/1398#issuecomment-162681096

對於所有可能的 `A:Allocator` 實例都是泛型的客戶端無法知道它屬於上述哪種情況。這對客戶端程式碼與配置器互動時必須滿足的限制有影響，我們在稍後的[生命週期節][lifetimes]中討論。


### 範例用法
[example]: #example-usage

讓我們跳到一個示範。這是一個（超級簡單的）bump 配置器，使用 `Allocator` 特徵。

#### 實作 `Allocator` 特徵

首先，bump 配置器的定義本身：每個這樣的配置器都有自己的名稱（用於 OOM 的錯誤報告）、指向後備儲存的起始和限制指標（分別是 `ptr` 和 `end`），以及該儲存的位元組對齊（`align`），和一個 `avail: AtomicPtr<u8>` 用於追蹤我們從後備儲存中配置了多少的游標。
（`avail` 欄位是原子的，因為最終我們想嘗試在作用域執行緒之間共享這個示範配置器。）

```rust
#[derive(Debug)]
pub struct DumbBumpPool {
    name: &'static str,
    ptr: *mut u8,
    end: *mut u8,
    avail: AtomicPtr<u8>,
    align: usize,
}
```

初始實作相當直觀：就是立即配置整個記憶體池的後備儲存。

（如果我們想要更聰明，可以在*另一個*配置器之上分層這個型別。
在這個示範中，我想盡量減少巧妙性，所以我們將使用 `heap::allocate` 來獲取後備儲存，而不是取用自己的 `Allocator`。）


```rust
impl DumbBumpPool {
    pub fn new(name: &'static str,
               size_in_bytes: usize,
               start_align: usize) -> DumbBumpPool {
        unsafe {
            let ptr = heap::allocate(size_in_bytes, start_align);
            if ptr.is_null() { panic!("allocation failed."); }
            let end = ptr.offset(size_in_bytes as isize);
            DumbBumpPool {
                name: name,
                ptr: ptr, end: end, avail: AtomicPtr::new(ptr),
                align: start_align
            }
        }
    }
}
```

由於不允許客戶端持有比其關聯配置器存活更久的區塊（見[生命週期][lifetimes]節），當配置器本身被丟棄時，我們總是丟棄配置器的後備儲存是健全的（無論配置器的客戶端發生了什麼順序的 `alloc`/`dealloc` 互動）。

```rust
impl Drop for DumbBumpPool {
    fn drop(&mut self) {
        unsafe {
            let size = self.end as usize - self.ptr as usize;
            heap::deallocate(self.ptr, size, self.align);
        }
    }
}
```

以下是一些其他值得注意的設計選擇：

 * 我們的 Bump 配置器將使用最簡單的釋放策略：對 `fn dealloc` 的呼叫是空操作。相反，每個請求都會佔用後備儲存中的新空間，直到記憶體池耗盡。（這是我在名稱中使用「Dumb」一詞的原因之一。）

 * 由於我們希望能夠在多個（生命週期限定的）執行緒之間共享 bump 配置器，我們將 `Allocator` 介面實作為指向記憶體池的*控制代碼*；在這種情況下，是一個簡單的參考。

 * 由於這個特定 bump 配置器的重點是跨執行緒共享（否則就不需要對 `avail` 欄位使用 `AtomicPtr`），我們會想要在其上實作（unsafe 的）`Sync` 特徵（這樣做表示將 `&DumbBumpPool` 發送到其他執行緒是安全的）。

這是那個 `impl Sync`。

```rust
/// Note of course that this impl implies we must review all other
/// code for DumbBumpPool even more carefully.
unsafe impl Sync for DumbBumpPool { }
```

這是該型別的 `Allocator` 示範實作。

```rust
unsafe impl<'a> Allocator for &'a DumbBumpPool {
    unsafe fn alloc(&mut self, layout: alloc::Layout) -> Result<Address, AllocErr> {
        let align = layout.align();
        let size = layout.size();

        let mut curr_addr = self.avail.load(Ordering::Relaxed);
        loop {
            let curr = curr_addr as usize;
            let (sum, oflo) = curr.overflowing_add(align - 1);
            let curr_aligned = sum & !(align - 1);
            let remaining = (self.end as usize) - curr_aligned;
            if oflo || remaining < size {
                return Err(AllocErr::Exhausted { request: layout.clone() });
            }

            let curr_aligned = curr_aligned as *mut u8;
            let new_curr = curr_aligned.offset(size as isize);

            let attempt = self.avail.compare_and_swap(curr_addr, new_curr, Ordering::Relaxed);
            // If the allocation attempt hits interference ...
            if curr_addr != attempt {
                curr_addr = attempt;
                continue; // .. then try again
            } else {
                println!("alloc finis ok: 0x{:x} size: {}", curr_aligned as usize, size);
                return Ok(curr_aligned);
            }
        }
    }

    unsafe fn dealloc(&mut self, _ptr: Address, _layout: alloc::Layout) {
        // this bump-allocator just no-op's on dealloc
    }

    fn oom(&mut self, err: AllocErr) -> ! {
        let remaining = self.end as usize - self.avail.load(Ordering::Relaxed) as usize;
        panic!("exhausted memory in {} on request {:?} with avail: {}; self: {:?}",
               self.name, err, remaining, self);
    }

}
```

（Niko Matsakis 指出，這個特定配置器可以透過使用 fetch-and-add 而不是 compare-and-swap 來避免干擾錯誤。關於如何在適當調整對齊的同時做到這一點，細節是魔鬼；無論如何，在這個特定示範之外的情況中，整體觀點仍然成立。）

這就是全部了；我們的配置器實作完成了。

#### 從客戶端使用 `A:Allocator`

我們假設 `Vec` 已擴展了一個 `new_in` 方法，該方法接受一個配置器引數，用於滿足其配置請求。

```rust
fn demo_alloc<A1:Allocator, A2:Allocator, F:Fn()>(a1:A1, a2: A2, print_state: F) {
    let mut v1 = Vec::new_in(a1);
    let mut v2 = Vec::new_in(a2);
    println!("demo_alloc, v1; {:?} v2: {:?}", v1, v2);
    for i in 0..10 {
        v1.push(i as u64 * 1000);
        v2.push(i as u8);
        v2.push(i as u8);
    }
    println!("demo_alloc, v1; {:?} v2: {:?}", v1, v2);
    print_state();
    for i in 10..100 {
        v1.push(i as u64 * 1000);
        v2.push(i as u8);
        v2.push(i as u8);
    }
    println!("demo_alloc, v1.len: {} v2.len: {}", v1.len(), v2.len());
    print_state();
    for i in 100..1000 {
        v1.push(i as u64 * 1000);
        v2.push(i as u8);
        v2.push(i as u8);
    }
    println!("demo_alloc, v1.len: {} v2.len: {}", v1.len(), v2.len());
    print_state();
}

fn main() {
    use std::thread::catch_panic;

    if let Err(panicked) = catch_panic(|| {
        let alloc = DumbBumpPool::new("demo-bump", 4096, 1);
        demo_alloc(&alloc, &alloc, || println!("alloc: {:?}", alloc));
    }) {
        match panicked.downcast_ref::<String>() {
            Some(msg) => {
                println!("DumbBumpPool panicked: {}", msg);
            }
            None => {
                println!("DumbBumpPool panicked");
            }
        }
    }

    // // The below will be (rightly) rejected by compiler when
    // // all pieces are properly in place: It is not valid to
    // // have the vector outlive the borrowed allocator it is
    // // referencing.
    //
    // let v = {
    //     let alloc = DumbBumpPool::new("demo2", 4096, 1);
    //     let mut v = Vec::new_in(&alloc);
    //     for i in 1..4 { v.push(i); }
    //     v
    // };

    let alloc = DumbBumpPool::new("demo-bump", 4096, 1);
    for i in 0..100 {
        let r = ::std::thread::scoped(|| {
            let v = Vec::new_in(&alloc);
            for j in 0..10 {
                v.push(j);
            }
        });
    }

    println!("got here");
}
```

以上就是這個示範的全部內容了。

#### 標準函式庫容器呢？

本 RFC 的意圖是 Rust 標準函式庫將被擴展以支援參數化配置器：`Vec`、`HashMap` 等最終都應該被擴展為能夠使用替代配置器作為其後備儲存。

然而，本 RFC 並不規定這應該在何時或如何發生。

在本 RFC 的設計下，配置器參數透過容器型別上的*泛型型別參數*來指定。這強烈暗示 `Vec<T>` 和 `HashMap<K, V>` 將需要擴展一個配置器型別參數，即：`Vec<T, A:Allocator>` 和 `HashMap<K, V, A:Allocator>`。

有兩個原因使得此類擴展被留到本 RFC 之後的後續工作。

##### 預設型別參數回退

僅就其本身而言，這樣的變更將是向後不相容的（即一個巨大的破壞性變更），而且對於典型使用場景來說也只是非常不方便。因此，新增的型別參數幾乎肯定需要一個*預設型別*：`Vec<T: A:Allocator=HeapAllocator>` 和 `HashMap<K,V,A:Allocator=HeapAllocator>`。

預設型別參數本身，在型別定義的脈絡中，是 Rust 語言的穩定部分。

然而，預設型別參數與推斷如何互動的確切語意仍在制定中（部分*因為*配置器是一個激勵用例），這可以從以下內容中看出：

* RFC 213，「Finalize defaulted type parameters」：https://github.com/rust-lang/rfcs/blob/master/text/0213-defaulted-type-params.md

 * RFC 213 追蹤議題：Default Type Parameter Fallback：https://github.com/rust-lang/rust/issues/27336

* 對出現在型別之外的預設型別參數進行功能閘控：https://github.com/rust-lang/rust/pull/30724

##### 完全通用的容器整合需要 Dropck Eyepatch

前面的問題主要是程式設計師人因工程的問題。然而，由於目前的實作缺陷，也有一個微妙的健全性問題。

像 `Vec<T>` 和 `HashMap<K,V>` 這樣的標準函式庫型別允許用不嚴格比容器本身存活更久的生命週期的型別來實例化泛型參數 `T`、`K`、`V`。（在本討論中，我將此類 `Vec` 和 `HashMap` 的實例化稱為「同生命週期實例」作為簡寫。）

同生命週期實例的支援目前是透過一個過於粗粒度的不穩定屬性為 `Vec` 和 `HashMap` 實作的。因此，在不首先解決這個過於粗糙的屬性的情況下，我們無法健全地將配置器參數新增到 `Vec` 和 `HashMap` 並同時繼續允許同生命週期實例。我有一個公開的 RFC 來解決這個問題，即「Dropck Eyepatch」RFC；該 RFC 更詳細地解釋了為什麼會出現這個問題，使用配置器作為具體的激勵用例。

 * 說明這個確切範例的具體程式碼（Dropck Eyepatch RFC 的一部分）：
   https://github.com/pnkfelix/rfcs/blob/dropck-eyepatch/text/0000-dropck-param-eyepatch.md#example-vect-aallocatordefaultallocator

 * 非參數化 dropck RFC：https://github.com/rust-lang/rfcs/blob/master/text/1238-nonparametric-dropck.md

##### 標準函式庫容器結論

與其等待上述問題得到解決，本 RFC 建議我們至少穩定 `Allocator` 特徵介面；這樣我們至少有一個起點，可以在此基礎上對標準函式庫整合進行原型製作。

### 配置器與生命週期
[lifetimes]: #allocators-and-lifetimes

如上所述，配置器提供對記憶體池的存取。配置器可以*是*記憶體池（意即配置器擁有代表其分發的記憶體區塊的後備儲存），或者配置器可以只是一個指向記憶體池的控制代碼。

有些記憶體池具有無限的存續期間。一個例子是全域堆積配置器，直接從底層 `#[allocator]` crate 請求記憶體。使用具有此類記憶體池的配置器的客戶端不需要考慮配置器的存活時間；相反，他們可以自由配置區塊、隨意使用，並在未來的任意時間點釋放它們。來自此類記憶體池的記憶體區塊如果未被明確釋放將會洩漏。

其他記憶體池具有有限的存續期間：它們被建立，建立起管理其記憶體區塊的基礎設施，然後在某個時間點，此類記憶體池被拆除。來自此類記憶體池的記憶體區塊在拆除期間可能會也可能不會被返還給作業系統。

對於使用後一種記憶體池（即有限存續期間的）的配置器的客戶端，有一個直接的問題：是否應該花時間釋放此類區塊，如果是的話，在什麼時候釋放？

再次注意：

 * 泛型客戶端（即接受任何 `A:Allocator` 的）*無法知道*它們擁有什麼類型的記憶體池，或者它與給定的配置器有什麼關係，

 * 丟棄客戶端的配置器可能會也可能不會意味著記憶體池本身的丟棄！

也就是說，針對特定 `Allocator` 實作編寫的程式碼可能能夠對記憶體區塊和配置器之間的關係做出假設，但我們期望標準函式庫提供的泛型程式碼不能做出此類假設。

為了以合理、一致、通用的方式滿足上述場景，`Allocator` 特徵假設／要求以下所有條件。
（注意：此條件清單以 [IETF RFC 2119][] 的風格正式使用「should」、「must」和「must not」。）

[IETF RFC 2119]: https://www.ietf.org/rfc/rfc2119.txta

 1. （對於配置器實作和客戶端）：在沒有其他資訊（例如特定配置器實作）的情況下，來自給定記憶體池的所有區塊的生命週期等同於記憶體池的生命週期。

    這意味著如果客戶端要讀取、寫入或以其他方式操作記憶體區塊，客戶端*必須*在其關聯的記憶體池被拆除之前這樣做。

    （它也暗示了反面：如果客戶端能夠證明配置器的記憶體池仍然存活，那麼即使在配置器被丟棄之後，它也可以繼續使用來自該配置器的記憶體區塊。）

 2. （對於配置器實作）：配置器*不得*比其關聯的記憶體池存活更久。

    所有客戶端都可以在其程式碼中假設這一點。

    （此限制為泛型客戶端提供了滿足第一個條件所需的前提條件。特別是，即使客戶端通常不知道與其配置器關聯的是什麼類型的記憶體池，它可以保守地假設所有區塊至少會和配置器本身一樣長壽。）

 3. （對於配置器實作和客戶端）：配置器的所有客戶端*應該*最終對每個它們想要釋放的區塊呼叫 `dealloc` 方法（否則記憶體可能會洩漏）。

    然而，配置器實作*必須*即使在此條件未被滿足時仍保持健全：如果未對所有區塊呼叫 `dealloc` 且此條件以某種方式被偵測到，那麼配置器可以 panic（或以其他方式發出失敗信號），但僅此違規不得導致未定義行為。

    （此限制是為了鼓勵泛型客戶端作者編寫在用無限存續期間的配置器（如全域堆積配置器）實例化時不會洩漏記憶體的程式碼。）

 4. （對於配置器實作）：移動一個配置器值*不得*使其未完成的記憶體區塊無效。

     所有客戶端都可以在其程式碼中假設這一點。

     因此，如果客戶端從配置器（稱之為 `a1`）配置了一個區塊，然後 `a1` 移動到新的位置（例如透過 `let a2 = a1;`），那麼客戶端透過 `a2` 釋放該區塊仍然是健全的。

     注意這意味著實作一個將自己的記憶體池結構性地內嵌的配置器是不健全的。

     例如，這*不是*一個合法的配置器：
     ```rust
     struct MegaEmbedded { pool: [u8; 1024*1024], cursor: usize, ... }
     impl Allocator for MegaEmbedded { ... } // INVALID IMPL
     ```
     後者的實作是完全不合理的（至少如果打算透過回傳指向 `self.bytes` 的指標來滿足請求的話）。

     注意一個*間接地*擁有其記憶體池的配置器
     （即記憶體池的狀態不嵌入在配置器中）是沒問題的：
     ```rust
     struct MegaIndirect { pool: *mut [u8; 1024*1024], cursor: usize, ... }
     impl Allocator for MegaIndirect { ... } // OKAY
     ```

     （我最初聲稱 `impl Allocator for &mut MegaEmbedded`
     也是一個間接控制代碼指向非嵌入記憶體池的配置器的合法例子，但其他人指出，分發指向嵌入記憶體池的位址可能最終違反我們對 `&mut` 的別名規則。我顯然沒有預料到這個結果；我很好奇想看看這裡實際的設計空間是什麼。）

 5. （對於配置器實作和客戶端）如果配置器是可克隆的，客戶端*可以假設*所有克隆在其記憶體區塊方面是可互換相容的：如果配置器 `a2` 是 `a1` 的克隆，那麼可以從 `a1` 配置一個區塊並將其返還給 `a2`，反之亦然，或者對該區塊使用 `a2.realloc`，等等。

    這基本上意味著任何可克隆的配置器*必須*是一個間接參考某種記憶體池的控制代碼。（不過要記住，此類控制代碼可以共同擁有其記憶體池的所有權，如前面給出的 `Rc<RefCell<Pool>>` 範例所示。）

    （注意：有人可能會進一步得出結論，實作 `Copy` 的配置器必須擁有無限存續期間的記憶體池。雖然這對今天的 Rust 來說似乎是合理的，但我稍微擔心它是否會繼續成立，例如在未來版本的 Rust 中有類似 `Gc<GcPool>: Copy` 的東西，其中 `GcPool` 及其區塊在被確定為全域不可達之後的某個時間（透過終結化）被回收。然而，也許更好的做法是簡單地說「我們不會為配置器 API 支援該用例」，這樣客戶端就能夠採用本段開頭概述的推理。）


### 逐步解說 Allocator 特徵
[walk thru]: #a-walk-through-the-allocator-trait

#### 基於角色的型別別名

配置程式碼經常需要處理最終歸結為 `usize` 的值。但此類值扮演著不同的角色（例如「大小」、「對齊」），我決定這些角色值得硬編碼到方法簽名中。

 * 因此，我為 `Size`、`Capacity`、`Alignment` 和 `Address` 建立了[型別別名][type aliases]。

#### 基本實作

一個配置器的實例有許多方法，但特徵的實作者只需提供兩個方法主體：[alloc 和 dealloc][alloc and dealloc]。

（這只是*有點*類似於 Rust 中的 `Iterator` 特徵。目前覆寫 `Iterator` 的任何方法（除了 `fn next`）是非常罕見的。然而，我預期 `Allocator` 覆寫至少一些其他方法（如 `fn realloc`）會更加常見。）

`alloc` 方法在成功時回傳一個 `Address`，而 `dealloc` 將此類位址作為其輸入。但客戶端也必須為已配置的區塊提供中繼資料，如其大小和對齊。這被封裝在 `alloc` 和 `dealloc` 的 `Layout` 引數中。

#### 記憶體佈局

`Layout` 只攜帶滿足配置請求所需的中繼資料。它的（目前的、私有的）表示只是大小和對齊。

`Layout` 更有趣的地方是與之關聯的公開方法系列，用於透過組合建立新的佈局；這些在 [layout api][] 中展示。

#### 重新配置方法

當然，現實世界的配置往往不只需要 `alloc`/`dealloc`：特別是，人們經常希望在概念上原地擴展現有的記憶體區塊以滿足新的配置需求時，能避免額外的複製。換句話說，我們需要 `realloc`，加上它的替代方案（`alloc_excess`），允許客戶端避免透過配置器 API 進行往返。

為此，[記憶體重用][memory reuse]方法家族是合適的。

#### 基於型別的輔助方法

有些讀者可能會瀏覽 `Layout` API 後立即說「嘖，我只是想為一個樹狀結構配置一些節點，然後讓我的客戶端選擇後備記憶體的方式！為什麼我必須和這個 `Layout` 的東西搏鬥？」

我同意這種看法；這就是為什麼 `Allocator` 特徵提供了一系列方法來捕捉[常見使用模式][common usage patterns]。
例如，`a.alloc_one::<T>()` 將回傳一個 `Unique<T>`（或錯誤）。

### 未檢查變體

上述幾乎所有方法都回傳 `Result`，並保證一定程度的輸入驗證。（這主要是因為我觀察到客戶端那邊進行此類驗證的程式碼重複；或者更糟的是，此類驗證被意外遺漏。）

然而，有些客戶端會想要繞過此類檢查（並在不冒未定義行為風險的情況下這樣做，即透過其容器型別中的本地不變量確保方法前置條件成立）。

對於這些客戶端，`Allocator` 特徵提供了幾乎所有方法的[「未檢查」變體][unchecked variants]；因此 `a.alloc_unchecked(layout)` 將回傳一個 `Option<Address>`（其中 `None` 對應配置失敗）。

這裡的想法是鼓勵 `Allocator` 實作者透過假設所有前置條件成立來精簡此類方法的實作。

 * 然而，為了簡化給定型別的初始 `impl Allocator` 開發，所有未檢查方法都有呼叫其已檢查對應方法的預設實作。

 * （換句話說，「未檢查」在某種意義上是提供給實作的特權；但不保證任意實作會利用此特權。）

### 物件導向配置器

最後，我們來到物件導向程式設計。

一般而言，我們預期配置器參數化的程式碼會選擇*不*使用特徵物件來泛化配置器，而是使用泛型型別並用特定的具體配置器來實例化這些型別。

儘管如此，編寫 `Box<Allocator>` 或 `&Allocator` *是*一個選項。

 * （那些不是物件安全的配置器方法，如 `fn alloc_one<T>(&mut self)`，有一個 `where Self: Sized` 子句來確保它們的存在不會導致 `Allocator` 特徵整體變為非物件安全的。）


### 為什麼選擇這個 API
[Why this API]: #why-this-api

以下是關於這個 API 如何被選擇的一些要點

#### 為什麼釋放不能只用 `free(ptr)`？

如 [RFC PR 39][]（以及 [RFC PR 244][] 中重申的）所述，基本的 `malloc` 介面 {`malloc(size) -> ptr`、`free(ptr)`、`realloc(ptr, size) -> ptr`} 在多方面有所不足：`malloc` 缺乏請求特定對齊的能力，而 `realloc` 缺乏表達無複製的「重用輸入，或什麼都不做」請求的能力。`malloc` 介面的另一個問題是它負擔配置器去追蹤已配置資料的大小，並在 `free` 和 `realloc` 呼叫中從 `ptr` 重新提取已配置的大小（後者可以非常廉價，但在像 Rust 這樣相關大小通常已經是編譯期常數的語言中，仍然沒有理由支付這個成本）。

因此，為了（潛在的最佳情況）速度，我們希望要求客戶端程式碼在配置和釋放呼叫位置都提供像大小和對齊這樣的中繼資料。

#### 為什麼不只要 `alloc`/`dealloc`（或 `alloc`/`dealloc`/`realloc`）？

* `alloc_one`/`dealloc_one` 和 `alloc_array`/`dealloc_array` 捕捉了一個非常常見的配置記憶體區塊的模式，其中正在配置的是簡單值或陣列型別。

* `alloc_array_unchecked` 和 `dealloc_array_unchecked` 同樣捕捉了一個常見模式，但「更不安全」，因為它們將更多驗證輸入參數的責任放在呼叫者身上。

* `alloc_excess` 和 `realloc_excess` 方法為能夠利用多餘記憶體的呼叫者提供了一種避免不必要的 `realloc` 呼叫的方式。

#### 為什麼要 `Layout` 抽象？

雖然我們確實希望要求客戶端向配置器傳遞大小和對齊，但我們發現計算這些東西的程式碼遵循規律的模式。將這些模式提取到一個通用抽象中更有意義；這就是 `Layout` 提供的：一個用於透過組合其子部分的佈局來描述複合結構的記憶體佈局的高階 API。

#### 為什麼回傳 `Result` 而不是原始指標？

我的假設是標準配置器 API 應該擁抱 `Result` 作為 Rust 中描述本地錯誤條件的標準方式。

 * 本 RFC 的先前版本試圖確保使用 `Result` 型別不會比回傳原始指標值有任何額外開銷，透過使用 `NonZero` 位址型別和透過關聯 `Error` 型別附加到特徵的零大小錯誤型別。但在 RFC 過程中，我們決定這不是必要的。

#### 為什麼回傳 `Result` 而不是在失敗時直接 `oom`

同樣，我的假設是標準配置器 API 應該擁抱 `Result` 作為 Rust 中描述本地錯誤條件的標準方式。

我希望由客戶端來決定他們是否能夠回應配置失敗時的記憶體不足（OOM）條件。

然而，由於我也懷疑某些程式會從關於*哪個*配置器報告記憶體耗盡的上下文資訊中受益，我已將 `oom` 作為 `Allocator` 特徵的一個方法，以便配置器客戶端有選擇在錯誤時呼叫它。

#### 為什麼需要 `usable_size`？為什麼不像預設實作那樣直接呼叫 `layout.size()`？

`layout.size()` 回傳客戶端需要的最小要求大小。在基於區塊的配置器中，這可能小於配置器為滿足該類請求而實際提供的*真實*大小。因此，`usable_size` 提供了一種方式讓客戶端觀察對於給定配置器的該 `layout`，已配置區塊的最小實際大小是多少。

（注意文件確實說在一般情況下，如果客戶端可以的話，最好使用 `alloc_excess` 和 `realloc_excess` 來直接觀察特定配置器提供的*實際*剩餘量。）

#### 為什麼 `Allocator` 是一個 `unsafe trait`？

鑒於標準函式庫有多少部分將假設配置器是按照其規範實作的，這似乎是個好主意。

（我原本以為方法的 `unsafe fn` 就足夠了，但那是把證明（健全性）的舉證責任放在了*錯誤*的方向...）

### GC 整合策略
[gc integration]: #the-gc-integration-strategy

[RFC PR 39] 沒有被按原樣合併的主要原因之一是因為它沒有考慮到垃圾回收（GC）。

特別是，假設我們最終以某種形式加入 GC 支援，那麼任何持有 GC 堆積上物件參考的值都需要與 GC 建立某種連結。特別是，如果*唯一的*此類參考（即擁有唯一所有權的那個）被持有在由使用者自定義配置器管理的區塊中，那麼我們需要確保當 GC 執行其工作時，所有此類參考都能被找到。

Rust 專案對 `libstd` 提供的配置器有控制權，因此團隊可以根據需要調整它們以適應任何未來的 GC 設計。但對於使用者自定義配置器則不是這樣：我們希望確保加入對它們的支援不會無意中扼殺任何後來加入 GC 的機會。

#### Layout 的靈感來源

本 RFC 設計的某些方面是在希望使此類整合更容易的情況下選擇的。特別是，引入相對高階的 `Kind` 抽象在某種程度上是作為 GC 感知配置器建立與佈局關聯的追蹤方法的一種方式而開發的。

然後我意識到 `Kind` 抽象本身可能在沒有 GC 的情況下也有價值：它封裝了在將資料表示為記憶體記錄時的重要模式。

（後來我們決定將 `Kind` 重新命名為 `Layout`，部分原因是為了避免與在高階型別（HKT）脈絡中使用「kind」一詞產生混淆。）

因此，本 RFC 提供 `Layout` 抽象，但不承諾它能解決 GC 問題。（它可能能，也可能不能；我們還不知道。）

#### 向前相容性

那麼向前相容性的*解決方案*是什麼？

是這樣的：與其嘗試在 `Allocator` 特徵本身中建立 GC 支援，我們改為假設當 GC 支援到來時，它可能會帶來一個新的特徵（稱之為 `GcAwareAllocator`）。

 * （也許我們會改用一個屬性；重點是，無論我們選擇什麼選項，都可以納入 crate 的中繼資料。）

與 GC 相容的配置器必須透過實作 `GcAwareAllocator` 來明確宣告自己是相容的，這將對 `Allocator` 的方法施加新的條件，例如確保已配置的記憶體區塊可以被 GC 掃描（即「解析」）（如果這最終確實是必要的）。

這樣，我們今天可以部署一個 `Allocator` 特徵 API，它不提供 GC 所需的反射鉤子來存取。

定義了自己的 `Allocator` 實作但沒有同時宣稱其為 GC 相容的 crate 將被禁止與需要 GC 支援的 crate 連結。（換句話說，當 GC 支援到來時，我們假設 Rust 編譯器的連結元件將被擴展以檢查此類相容性要求。）

## 缺點
[drawbacks]: #drawbacks

此 API 可能過度工程化。

核心方法集（不帶 `unchecked` 的那些）回傳 `Result` 並可能施加不必要的輸入驗證開銷。

 * `_unchecked` 變體旨在作為對此的回應，供那些自行小心驗證許多前置條件以最小化配置程式碼路徑的客戶端使用。

## 替代方案
[alternatives]: #alternatives

### 只採用 [RFC PR 39][] 加上本 RFC 的 GC 策略

這裡描述的 GC 相容策略（在 [gc integration][] 中）可能適用於大量替代設計，例如 [RFC PR 39][] 中的設計。

雖然這是事實，但這似乎有點短視。特別是，我既沒有*證明*也沒有*反駁*這裡描述的 `Layout` 系統在 GC 整合方面的價值。

據我所知，它是我們所擁有的最接近可行的系統，用於允許配置器的客戶端程式碼準確描述它們計劃配置的值的佈局，我認為這是 GC 對使用者自定義配置器所需的那種動態反射的主要成分。

### 讓 `Layout` 成為 `Allocator` 特徵的關聯型別

我探索了建立一個 `AllocLayout` 限定，然後有

```rust
pub unsafe trait Allocator {
    /// Describes the sort of records that this allocator can
    /// construct.
    type Layout: AllocLayout;

    ...
}
```

這樣的設計可能確實是可行的。（我覺得它很笨拙，這就是我放棄它的原因。）

但問題是：它帶來什麼好處？

我能想到的主要好處是，它可能允許我們在型別系統層面引入兩種配置器之間的區分：與 GC 整合的配置器（即擁有一個關聯的 `Allocator::Layout` 確保所有已配置區塊都可被 GC 掃描的）和*未*與 GC 整合的配置器（即擁有一個關聯的 `Allocator::Layout` 不保證能掃描已配置區塊的）。

然而，沒有此類設計被證明是「明顯可行的」，因此在沒有至少幾個明確可行且有用的激勵範例的情況下，將 `Layout` 作為 `Allocator` 特徵的關聯型別是不合理的。

### `Layout` API 的變體

 * `Layout` 是否應該提供 `fn resize(&self, new_size: usize) -> Layout` 建構方法？
   （這樣的方法會排除從佈局衍生 GC 追蹤器；但我們也許可以將其作為 `unsafe` 方法提供。）

 * `Layout` 是否應該確保其關聯大小始終是其對齊的倍數的不變量？

   * 這樣做將允許簡化 API 的一小部分，即不同的 `Layout::repeat`（回傳佈局和偏移量）與 `Layout::array`（其中偏移量可從輸入 `T` 衍生）。

   * 此類限制會有先例；特別是 C11 的 `aligned_alloc` 函式要求給定的大小是對齊的倍數。

   * 另一方面，系統和 jemalloc 配置器似乎都支援更靈活的配置模式。施加上述不變量意味著對我們今天已經提供的功能的一定表達力損失。

 * `Layout` 是否應該確保其關聯大小始終為正的不變量？

   * 優點：移除配置器需要檢查輸入佈局的一些東西（後備記憶體配置器傾向於要求輸入大小為正）。

   * 缺點：要求正大小意味著零大小型別沒有關聯的 `Layout`。這不是世界末日，但它確實使 `Layout` API 稍微不方便（例如不能使用 `extend` 加上零大小佈局來強制注入填充，因為零大小佈局不存在）。

 * `Layout::align_to` 是否應該在關聯大小上新增填充？（可能不應該；這會使得無法表達某些類型的模式。）

 * 可能「失敗」的 `Layout` 方法是否應該回傳 `Result` 而不是 `Option`？

### `Allocator` API 的變體

 * 配置器方法是否應該取 `&self` 或 `self` 而不是 `&mut self`。

   如 RFC 評論中所指出的，幾乎每個特徵在決定什麼類型的 `self` 參數是合適的方面都會經歷一些認同危機。

   `&mut self` 的理由如下：

   * 它不限制配置器實作者製作可共享的配置器：要這樣做，只需做 `impl<'a> Allocator for &'a MySharedAlloc`，如 `DumbBumpPool` 範例所示。

   * 對於*不*可共享的簡單配置器，`&mut self` 比 `&self` 更好。`&mut self` 確保配置方法對底層配置器狀態有獨佔存取，而不需要求助於鎖。（另一種看法：它將使用鎖的責任向外移到配置器客戶端。）

   * 有人可能認為上面的觀點同樣適用於 `self`（即如果你想要實作一個在方法取 `self` 時希望透過 `&mut` 參考來取得自身的配置器，那麼做 `impl<'a> Allocator for &'a mut MyUniqueAlloc`）。

     然而，`self` 的問題是如果你想要使用配置器進行*多於一次*的配置，你需要呼叫 `clone()`（或讓配置器參數實作 `Copy`）。這意味著在實務上所有配置器都需要支援 `Clone`（因此如[配置器與生命週期][lifetimes]節所討論的，需要普遍支援共享）。

     （記住，我在思考像 `Vec<T, A:Allocator>` 這樣的配置器參數化程式碼，它不知道 `A` 是否是 `&mut` 參考。在那個脈絡中，因此不能假設客戶端程式碼可用重新借用機制。）

     更簡單地說，要求配置器實作 `Clone` 意味著做 `impl<'a> Allocator for &'a mut MyUniqueAlloc` 在實務上是*不*可行的。

     透過對配置方法使用 `&mut self`，我們可以編碼*非共享*配置器以線性方式重複使用的預期用例（例如需要重新配置其後備儲存的向量）。

 * 表示已配置儲存的型別是否應該附帶生命週期？
   （例如 `fn alloc<'a>(&mut self, layout: &alloc::Layout) -> Address<'a>`。）

   我認為 Gankro [說得最好](https://github.com/rust-lang/rfcs/pull/1398#issuecomment-164003160)：

   > This is a low-level unsafe interface, and the expected usecases make it
   > both quite easy to avoid misuse, and impossible to use lifetimes
   > (you want a struct to store the allocator and the allocated elements).
   > Any time we've tried to shove more lifetimes into these kinds of
   > interfaces have just been an annoying nuisance necessitating
   > copy-lifetime/transmute nonsense.

 * `Allocator::alloc` 是否應該是安全的而不是 `unsafe fn`？

   * 顯然 `fn dealloc` 和 `fn realloc` 需要是 `unsafe` 的，因為傳入不當的輸入可能導致不健全行為。但是 `fn alloc` 是否有任何類似的輸入可能導致不健全行為（假設 `Layout` 結構體強制執行如「關聯大小非零」這樣的不變量）？

   * （我將它保留為 `unsafe fn alloc` 只是為了保持 API 與 `dealloc` 和 `realloc` 的一致性。）

 * `Allocator::realloc` 是否不應要求 `new_layout.align()` 整除 `layout.align()`？特別是，檢查兩個佈局是否不相容並不太昂貴，在這種情況下可以退回到 `alloc`/`dealloc`。

 * `Allocator` 是否不應該在 `fn alloc`、`fn realloc` 等上提供未檢查變體？（對我來說，擁有它們似乎沒有害處，除了可能誤導那些不閱讀文件中關於什麼場景會產生未定義行為的客戶端。

   * 這裡的另一個選項是提供一個 `trait UncheckedAllocator: Allocator` 來攜帶未檢查方法，這樣需要此類微優化路徑的客戶端可以確保他們的客戶端確實傳遞了一個省略了檢查的實作。

 * 在前一點的另一面，`Allocator` 是否應該提供 `fn alloc_one_unchecked` 和 `fn dealloc_one_unchecked`？我認為此類變體唯一會省略的檢查是 `T` 不是零大小的；我不確定這是否值得。（但整個 API 的一致性可能會使天平傾向「值得」。）

 * 配置方法的前置條件是否應該放寬以接受零大小型別？

   目前，要求配置請求表示非零大小型別（這個要求以兩種方式編碼：對於像 `alloc` 這樣的 `Layout` 消費方法，透過 `Size` 是 `NonZero` 的不變量來強制執行，並且透過 `Layout` 建構程式碼中的檢查來強制執行；對於像 `alloc_one` 這樣的便利方法，如果配置請求是零大小的，它們將回傳 `Err`）。

   此限制的主要動機是某些底層系統配置器，如 `jemalloc`，明確不允許零大小的輸入。因此，為了移除客戶端和底層配置器之間的所有不必要控制流分支，`Allocator` 特徵將該限制向上冒泡並施加給客戶端，客戶端大概會透過容器特定的方式來強制執行此不變量。

   但是：預先存在的容器型別（如 `Vec<T>`）已經*允許*零大小的 `T`。因此，在那些容器希望為其配置器使用的理想 API 和此 `Allocator` 特徵實際提供的服務之間存在不幸的不匹配。

   所以：我們是否應該取消配置方法的此前置條件，允許零大小請求（可以透過全域哨兵值、或配置器特定的哨兵值、或透過其他方式處理——這必須作為 Allocator API 的一部分來指定）？

   （作為折衷，我們可以僅對便利方法如 `fn alloc_one` 和 `fn alloc_array` 取消此前置條件；這樣最底層的方法如 `fn alloc` 將繼續最小化它們對底層系統配置器新增的開銷，而便利方法將真正方便。）

 * `oom` 是否應該是一個自由函式而不是 `Allocator` 上的方法？（我希望它在 `Allocator` 上的原因是它可以在 OOM 時提供關於配置器狀態的回饋。Zoxc 在 RFC 討論串中認為，某些形式的靜態分析——用於證明 `oom` 永遠不會被呼叫——會更傾向於它是一個自由函式。）

## 未解決問題
[unresolved]: #unresolved-questions

 * 既然我們不能用 `RefCell<Pool>`（見上面的 FIXME），我們的標準建議是用什麼來替代？

 * `Layout` 是否應該是 `Allocator` 的關聯型別（見[替代方案][alternatives]節的討論）。（事實上，大多數「變體」都對應於潛在的未解決問題。）

 * `Size`、`Capacity`、`Alignment` 和 `Address` 的型別定義是否是對 `NonZero` 型別的濫用？（或者我們只是需要一個 `NonZero` 的建構子來斷言輸入是非零的）？

 * 我們是否需要 `Allocator::max_size` 和 `Allocator::max_align`？

 * `Allocator::max_align` 的預設實作是否應該回傳 `None`，或者是否有更合適的預設值？（也許例如 `PLATFORM_PAGE_SIZE`？）

   Daniel Micay 先前提供的配置器文件建議我們應該指定如果配置過大則行為未指定，但如果是這種情況，那麼我們絕對應該提供某種方式來*觀察*該閾值。）

   據我所知，我們目前不能假設所有底層配置器在大對齊時都會表現良好。
   見 https://github.com/rust-lang/rust/issues/30170

 * `Allocator::oom` 是否也應該取一個 `std::fmt::Arguments<'a>` 參數，以便客戶端可以傳入不屬於原始輸入 `Layout` 引數的特定於脈絡的資訊？（我沒有這樣做主要是因為我不想引入對 `libstd` 的依賴。）

## 變更歷史

* 將 `fn usable_size` 改為回傳 `(l, m)` 而不是只有 `m`。

* 從 `trait AllocError` 中移除了 `fn is_transient`，並從 API 中移除了暫時性錯誤的討論。

* 將 `fn dealloc` 方法改為不可失敗（即移除其 `Result` 回傳型別）。

* 將 `alloc::Kind` 型別 Alpha 重新命名為 `alloc::Layout`，並使其為非 `Copy`。

* 修改了 `fn oom` 方法以取 `Self::Error` 作為輸入（使配置器可以間接地向自身傳達關於出了什麼問題的資訊）。

* 從 `Allocator` 特徵中移除了關聯 `Error` 型別；所有方法現在使用 `AllocErr` 作為錯誤型別。移除了 `AllocError` 特徵和 `MemoryExhausted` 錯誤。

* 移除了 `fn max_size` 和 `fn max_align` 方法；如果有人證明需要它們，我們可以稍後重新加入。

* 新增了 `fn realloc_in_place`。

* 移除了 `NonZero` 的使用。使 `Layout` 能夠表示零大小的佈局。給定的 `Allocator` 可能支援也可能不支援零大小佈局。

* 在 [PR 42313][]（「allocator integration」）的開發過程中進行了各種其他 API 修訂。請參閱 [nightly API docs][] 而不是僅以 RFC 文件作為唯一參考。

[PR 42313]: https://github.com/rust-lang/rust/pull/42313
[nightly API docs]: https://doc.rust-lang.org/nightly/alloc/allocator/trait.Alloc.html

## 附錄

### 參考文獻
[Bibliography]: #bibliography

#### RFC Pull Request #39: Allocator trait
[RFC PR 39]: https://github.com/rust-lang/rfcs/pull/39/files

Daniel Micay, 2014. RFC: Allocator trait. https://github.com/thestinger/rfcs/blob/ad4cdc2662cc3d29c3ee40ae5abbef599c336c66/active/0000-allocator-trait.md

#### RFC Pull Request #244: Allocator RFC, take II
[RFC PR 244]: https://github.com/rust-lang/rfcs/pull/244

Felix Klock, 2014, Allocator RFC, take II, https://github.com/pnkfelix/rfcs/blob/d3c6068e823f495ee241caa05d4782b16e5ef5d8/active/0000-allocator.md

#### Dynamic Storage Allocation: A Survey and Critical Review
Paul R. Wilson, Mark S. Johnstone, Michael Neely, and David Boles, 1995. [Dynamic Storage Allocation: A Survey and Critical Review](https://parasol.tamu.edu/~rwerger/Courses/689/spring2002/day-3-ParMemAlloc/papers/wilson95dynamic.pdf) ftp://ftp.cs.utexas.edu/pub/garbage/allocsrv.ps .  Slightly modified version appears in Proceedings of 1995 International Workshop on Memory Management (IWMM '95), Kinross, Scotland, UK, September 27--29, 1995 Springer Verlag LNCS

#### Reconsidering custom memory allocation
[ReCustomMalloc]: http://dl.acm.org/citation.cfm?id=582421

Emery D. Berger, Benjamin G. Zorn, and Kathryn S. McKinley. 2002. [Reconsidering custom memory allocation][ReCustomMalloc]. In Proceedings of the 17th ACM SIGPLAN conference on Object-oriented programming, systems, languages, and applications (OOPSLA '02).

#### The memory fragmentation problem: solved?
[MemFragSolvedP]: http://dl.acm.org/citation.cfm?id=286864

Mark S. Johnstone and Paul R. Wilson. 1998. [The memory fragmentation problem: solved?][MemFragSolvedP]. In Proceedings of the 1st international symposium on Memory management (ISMM '98).

#### EASTL: Electronic Arts Standard Template Library
[EASTL]: http://www.open-std.org/jtc1/sc22/wg21/docs/papers/2007/n2271.html

Paul Pedriana. 2007. [EASTL] -- Electronic Arts Standard Template Library. Document number: N2271=07-0131

#### Towards a Better Allocator Model
[Halpern proposal]: http://www.open-std.org/jtc1/sc22/wg21/docs/papers/2005/n1850.pdf

Pablo Halpern. 2005. [Towards a Better Allocator Model][Halpern proposal]. Document number: N1850=05-0110

#### Various allocators

[jemalloc], [tcmalloc], [Hoard]

[jemalloc]: http://www.canonware.com/jemalloc/

[tcmalloc]: http://goog-perftools.sourceforge.net/doc/tcmalloc.html

[Hoard]: http://www.hoard.org/

[tracing garbage collector]: http://en.wikipedia.org/wiki/Tracing_garbage_collection

[malloc/free]: http://en.wikipedia.org/wiki/C_dynamic_memory_allocation

### 配置器訊息序列圖的 ASCII 圖版本
[ascii-art]: #ascii-art-version-of-allocator-message-sequence-chart

這是來自[配置器語意][semantics of allocators]節的 SVG 訊息序列圖的 ASCII 圖版本。

```
Program             Vec<Widget, &mut Allocator>         Allocator
  ||
  ||
   +--------------- create allocator -------------------> ** (an allocator is born)
  *| <------------ return allocator A ---------------------+
  ||                                                       |
  ||                                                       |
   +- create vec w/ &mut A -> ** (a vec is born)           |
  *| <------return vec V ------+                           |
  ||                           |                           |
   *------- push W_1 -------> *|                           |
   |                          ||                           |
   |                          ||                           |
   |                           +--- allocate W array ---> *|
   |                           |                          ||
   |                           |                          ||
   |                           |                           +---- (request system memory if necessary)
   |                           |                          *| <-- ...
   |                           |                          ||
   |                          *| <--- return *W block -----+
   |                          ||                           |
   |                          ||                           |
  *| <------- (return) -------+|                           |
  ||                           |                           |
   +------- push W_2 -------->+|                           |
   |                          ||                           |
  *| <------- (return) -------+|                           |
  ||                           |                           |
   +------- push W_3 -------->+|                           |
   |                          ||                           |
  *| <------- (return) -------+|                           |
  ||                           |                           |
   +------- push W_4 -------->+|                           |
   |                          ||                           |
  *| <------- (return) -------+|                           |
  ||                           |                           |
   +------- push W_5 -------->+|                           |
   |                          ||                           |
   |                           +---- realloc W array ---> *|
   |                           |                          ||
   |                           |                          ||
   |                           |                           +---- (request system memory if necessary)
   |                           |                          *| <-- ...
   |                           |                          ||
   |                          *| <--- return *W block -----+
  *| <------- (return) -------+|                           |
  ||                           |                           |
  ||                           |                           |
   .                           .                           .
   .                           .                           .
   .                           .                           .
  ||                           |                           |
  ||                           |                           |
  || (end of Vec scope)        |                           |
  ||                           |                           |
   +------ drop Vec --------> *|                           |
   |                          || (Vec destructor)          |
   |                          ||                           |
   |                           +---- dealloc W array -->  *|
   |                           |                          ||
   |                           |                           +---- (potentially return system memory)
   |                           |                          *| <-- ...
   |                           |                          ||
   |                          *| <------- (return) --------+
  *| <------- (return) --------+                           |
  ||                                                       |
  ||                                                       |
  ||                                                       |
  || (end of Allocator scope)                              |
  ||                                                       |
   +------------------ drop Allocator ------------------> *|
   |                                                      ||
   |                                                      |+---- (return any remaining associated memory)
   |                                                      *| <-- ...
   |                                                      ||
  *| <------------------ (return) -------------------------+
  ||
  ||
   .
   .
   .
```


### Allocator 特徵 API 的轉錄原始碼
[Source for Allocator]: #transcribed-source-for-allocator-trait-api

這是我的原型配置器 API 的完整原始碼檔案，大致按照功能進行了細分。

（我們從通常的樣板開始...）

```rust
// Copyright 2015 The Rust Project Developers. See the COPYRIGHT
// file at the top-level directory of this distribution and at
// http://rust-lang.org/COPYRIGHT.
//
// Licensed under the Apache License, Version 2.0 <LICENSE-APACHE or
// http://www.apache.org/licenses/LICENSE-2.0> or the MIT license
// <LICENSE-MIT or http://opensource.org/licenses/MIT>, at your
// option. This file may not be copied, modified, or distributed
// except according to those terms.

#![unstable(feature = "allocator_api",
            reason = "the precise API and guarantees it provides may be tweaked \
                      slightly, especially to possibly take into account the \
                      types being stored to make room for a future \
                      tracing garbage collector",
            issue = "27700")]

use core::cmp;
use core::mem;
use core::nonzero::NonZero;
use core::ptr::{self, Unique};

```

#### 型別別名
[type aliases]: #type-aliases

```rust
pub type Size = usize;
pub type Capacity = usize;
pub type Alignment = usize;

pub type Address = *mut u8;

/// Represents the combination of a starting address and
/// a total capacity of the returned block.
pub struct Excess(Address, Capacity);

fn size_align<T>() -> (usize, usize) {
    (mem::size_of::<T>(), mem::align_of::<T>())
}

```

#### Layout API
[layout api]: #layout-api

```rust
/// Category for a memory record.
///
/// An instance of `Layout` describes a particular layout of memory.
/// You build a `Layout` up as an input to give to an allocator.
///
/// All layouts have an associated non-negative size and positive alignment.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Layout {
    // size of the requested block of memory, measured in bytes.
    size: Size,
    // alignment of the requested block of memory, measured in bytes.
    // we ensure that this is always a power-of-two, because API's
    ///like `posix_memalign` require it and it is a reasonable
    // constraint to impose on Layout constructors.
    //
    // (However, we do not analogously require `align >= sizeof(void*)`,
    //  even though that is *also* a requirement of `posix_memalign`.)
    align: Alignment,
}


// FIXME: audit default implementations for overflow errors,
// (potentially switching to overflowing_add and
//  overflowing_mul as necessary).

impl Layout {
    // (private constructor)
    fn from_size_align(size: usize, align: usize) -> Layout {
        assert!(align.is_power_of_two());
        assert!(align > 0);
        Layout { size: size, align: align }
    }

    /// The minimum size in bytes for a memory block of this layout.
    pub fn size(&self) -> usize { self.size }

    /// The minimum byte alignment for a memory block of this layout.
    pub fn align(&self) -> usize { self.align }

    /// Constructs a `Layout` suitable for holding a value of type `T`.
    pub fn new<T>() -> Self {
        let (size, align) = size_align::<T>();
        Layout::from_size_align(size, align)
    }

    /// Produces layout describing a record that could be used to
    /// allocate backing structure for `T` (which could be a trait
    /// or other unsized type like a slice).
    pub fn for_value<T: ?Sized>(t: &T) -> Self {
        let (size, align) = (mem::size_of_val(t), mem::align_of_val(t));
        Layout::from_size_align(size, align)
    }

    /// Creates a layout describing the record that can hold a value
    /// of the same layout as `self`, but that also is aligned to
    /// alignment `align` (measured in bytes).
    ///
    /// If `self` already meets the prescribed alignment, then returns
    /// `self`.
    ///
    /// Note that this method does not add any padding to the overall
    /// size, regardless of whether the returned layout has a different
    /// alignment. In other words, if `K` has size 16, `K.align_to(32)`
    /// will *still* have size 16.
    pub fn align_to(&self, align: Alignment) -> Self {
        if align > self.align {
            let pow2_align = align.checked_next_power_of_two().unwrap();
            debug_assert!(pow2_align > 0); // (this follows from self.align > 0...)
            Layout { align: pow2_align,
                     ..*self }
        } else {
            self.clone()
        }
    }

    /// Returns the amount of padding we must insert after `self`
    /// to ensure that the following address will satisfy `align`
    /// (measured in bytes).
    ///
    /// Behavior undefined if `align` is not a power-of-two.
    ///
    /// Note that in practice, this is only useable if `align <=
    /// self.align` otherwise, the amount of inserted padding would
    /// need to depend on the particular starting address for the
    /// whole record, because `self.align` would not provide
    /// sufficient constraint.
    pub fn padding_needed_for(&self, align: Alignment) -> usize {
        debug_assert!(align <= self.align());
        let len = self.size();
        let len_rounded_up = (len + align - 1) & !(align - 1);
        return len_rounded_up - len;
    }

    /// Creates a layout describing the record for `n` instances of
    /// `self`, with a suitable amount of padding between each to
    /// ensure that each instance is given its requested size and
    /// alignment. On success, returns `(k, offs)` where `k` is the
    /// layout of the array and `offs` is the distance between the start
    /// of each element in the array.
    ///
    /// On arithmetic overflow, returns `None`.
    pub fn repeat(&self, n: usize) -> Option<(Self, usize)> {
        let padded_size = match self.size.checked_add(self.padding_needed_for(self.align)) {
            None => return None,
            Some(padded_size) => padded_size,
        };
        let alloc_size = match padded_size.checked_mul(n) {
            None => return None,
            Some(alloc_size) => alloc_size,
        };
        Some((Layout::from_size_align(alloc_size, self.align), padded_size))
    }

    /// Creates a layout describing the record for `self` followed by
    /// `next`, including any necessary padding to ensure that `next`
    /// will be properly aligned. Note that the result layout will
    /// satisfy the alignment properties of both `self` and `next`.
    ///
    /// Returns `Some((k, offset))`, where `k` is layout of the concatenated
    /// record and `offset` is the relative location, in bytes, of the
    /// start of the `next` embedded witnin the concatenated record
    /// (assuming that the record itself starts at offset 0).
    ///
    /// On arithmetic overflow, returns `None`.
    pub fn extend(&self, next: Self) -> Option<(Self, usize)> {
        let new_align = cmp::max(self.align, next.align);
        let realigned = Layout { align: new_align, ..*self };
        let pad = realigned.padding_needed_for(new_align);
        let offset = self.size() + pad;
        let new_size = offset + next.size();
        Some((Layout::from_size_align(new_size, new_align), offset))
    }

    /// Creates a layout describing the record for `n` instances of
    /// `self`, with no padding between each instance.
    ///
    /// On arithmetic overflow, returns `None`.
    pub fn repeat_packed(&self, n: usize) -> Option<Self> {
        let scaled = match self.size().checked_mul(n) {
            None => return None,
            Some(scaled) => scaled,
        };
        let size = { assert!(scaled > 0); scaled };
        Some(Layout { size: size, align: self.align })
    }

    /// Creates a layout describing the record for `self` followed by
    /// `next` with no additional padding between the two. Since no
    /// padding is inserted, the alignment of `next` is irrelevant,
    /// and is not incorporated *at all* into the resulting layout.
    ///
    /// Returns `(k, offset)`, where `k` is layout of the concatenated
    /// record and `offset` is the relative location, in bytes, of the
    /// start of the `next` embedded witnin the concatenated record
    /// (assuming that the record itself starts at offset 0).
    ///
    /// (The `offset` is always the same as `self.size()`; we use this
    ///  signature out of convenience in matching the signature of
    ///  `fn extend`.)
    ///
    /// On arithmetic overflow, returns `None`.
    pub fn extend_packed(&self, next: Self) -> Option<(Self, usize)> {
        let new_size = match self.size().checked_add(next.size()) {
            None => return None,
            Some(new_size) => new_size,
        };
        Some((Layout { size: new_size, ..*self }, self.size()))
    }

    // Below family of methods *assume* inputs are pre- or
    // post-validated in some manner. (The implementations here
    ///do indirectly validate, but that is not part of their
    /// specification.)
    //
    // Since invalid inputs could yield ill-formed layouts, these
    // methods are `unsafe`.

    /// Creates layout describing the record for a single instance of `T`.
    pub unsafe fn new_unchecked<T>() -> Self {
        let (size, align) = size_align::<T>();
        Layout::from_size_align(size, align)
    }


    /// Creates a layout describing the record for `self` followed by
    /// `next`, including any necessary padding to ensure that `next`
    /// will be properly aligned. Note that the result layout will
    /// satisfy the alignment properties of both `self` and `next`.
    ///
    /// Returns `(k, offset)`, where `k` is layout of the concatenated
    /// record and `offset` is the relative location, in bytes, of the
    /// start of the `next` embedded witnin the concatenated record
    /// (assuming that the record itself starts at offset 0).
    ///
    /// Requires no arithmetic overflow from inputs.
    pub unsafe fn extend_unchecked(&self, next: Self) -> (Self, usize) {
        self.extend(next).unwrap()
    }

    /// Creates a layout describing the record for `n` instances of
    /// `self`, with a suitable amount of padding between each.
    ///
    /// Requires non-zero `n` and no arithmetic overflow from inputs.
    /// (See also the `fn array` checked variant.)
    pub unsafe fn repeat_unchecked(&self, n: usize) -> (Self, usize) {
        self.repeat(n).unwrap()
    }

    /// Creates a layout describing the record for `n` instances of
    /// `self`, with no padding between each instance.
    ///
    /// Requires non-zero `n` and no arithmetic overflow from inputs.
    /// (See also the `fn array_packed` checked variant.)
    pub unsafe fn repeat_packed_unchecked(&self, n: usize) -> Self {
        self.repeat_packed(n).unwrap()
    }

    /// Creates a layout describing the record for `self` followed by
    /// `next` with no additional padding between the two. Since no
    /// padding is inserted, the alignment of `next` is irrelevant,
    /// and is not incorporated *at all* into the resulting layout.
    ///
    /// Returns `(k, offset)`, where `k` is layout of the concatenated
    /// record and `offset` is the relative location, in bytes, of the
    /// start of the `next` embedded witnin the concatenated record
    /// (assuming that the record itself starts at offset 0).
    ///
    /// (The `offset` is always the same as `self.size()`; we use this
    ///  signature out of convenience in matching the signature of
    ///  `fn extend`.)
    ///
    /// Requires no arithmetic overflow from inputs.
    /// (See also the `fn extend_packed` checked variant.)
    pub unsafe fn extend_packed_unchecked(&self, next: Self) -> (Self, usize) {
        self.extend_packed(next).unwrap()
    }

    /// Creates a layout describing the record for a `[T; n]`.
    ///
    /// On zero `n`, zero-sized `T`, or arithmetic overflow, returns `None`.
    pub fn array<T>(n: usize) -> Option<Self> {
        Layout::new::<T>()
            .repeat(n)
            .map(|(k, offs)| {
                debug_assert!(offs == mem::size_of::<T>());
                k
            })
    }

    /// Creates a layout describing the record for a `[T; n]`.
    ///
    /// Requires nonzero `n`, nonzero-sized `T`, and no arithmetic
    /// overflow; otherwise behavior undefined.
    pub fn array_unchecked<T>(n: usize) -> Self {
        Layout::array::<T>(n).unwrap()
    }

}

```

#### AllocErr API
[error api]: #allocerr-api

```rust
/// The `AllocErr` error specifies whether an allocation failure is
/// specifically due to resource exhaustion or if it is due to
/// something wrong when combining the given input arguments with this
/// allocator.
#[derive(Clone, PartialEq, Eq, Debug)]
pub enum AllocErr {
    /// Error due to hitting some resource limit or otherwise running
    /// out of memory. This condition strongly implies that *some*
    /// series of deallocations would allow a subsequent reissuing of
    /// the original allocation request to succeed.
    Exhausted { request: Layout },

    /// Error due to allocator being fundamentally incapable of
    /// satisfying the original request. This condition implies that
    /// such an allocation request will never succeed on the given
    /// allocator, regardless of environment, memory pressure, or
    /// other contextual conditions.
    ///
    /// For example, an allocator that does not support zero-sized
    /// blocks can return this error variant.
    Unsupported { details: &'static str },
}

impl AllocErr {
    pub fn invalid_input(details: &'static str) -> Self {
        AllocErr::Unsupported { details: details }
    }
    pub fn is_memory_exhausted(&self) -> bool {
        if let AllocErr::Exhausted { .. } = *self { true } else { false }
    }
    pub fn is_request_unsupported(&self) -> bool {
        if let AllocErr::Unsupported { .. } = *self { true } else { false }
    }
}

/// The `CannotReallocInPlace` error is used when `fn realloc_in_place`
/// was unable to reuse the given memory block for a requested layout.
#[derive(Clone, PartialEq, Eq, Debug)]
pub struct CannotReallocInPlace;

```

#### Allocator 特徵標頭
[trait header]: #allocator-trait-header

```rust
/// An implementation of `Allocator` can allocate, reallocate, and
/// deallocate arbitrary blocks of data described via `Layout`.
///
/// Some of the methods require that a layout *fit* a memory block.
/// What it means for a layout to "fit" a memory block means is that
/// the following two conditions must hold:
///
/// 1. The block's starting address must be aligned to `layout.align()`.
///
/// 2. The block's size must fall in the range `[use_min, use_max]`, where:
///
///    * `use_min` is `self.usable_size(layout).0`, and
///
///    * `use_max` is the capacity that was (or would have been)
///      returned when (if) the block was allocated via a call to
///      `alloc_excess` or `realloc_excess`.
///
/// Note that:
///
///  * the size of the layout most recently used to allocate the block
///    is guaranteed to be in the range `[use_min, use_max]`, and
///
///  * a lower-bound on `use_max` can be safely approximated by a call to
///    `usable_size`.
///
pub unsafe trait Allocator {

```

#### Allocator 核心 alloc 和 dealloc
[alloc and dealloc]: #allocator-core-alloc-and-dealloc

```rust
    /// Returns a pointer suitable for holding data described by
    /// `layout`, meeting its size and alignment guarantees.
    ///
    /// The returned block of storage may or may not have its contents
    /// initialized. (Extension subtraits might restrict this
    /// behavior, e.g. to ensure initialization.)
    ///
    /// Returning `Err` indicates that either memory is exhausted or `layout` does
    /// not meet allocator's size or alignment constraints.
    ///
    /// Implementations are encouraged to return `Err` on memory
    /// exhaustion rather than panicking or aborting, but this is
    /// not a strict requirement. (Specifically: it is *legal* to use
    /// this trait to wrap an underlying native allocation library
    /// that aborts on memory exhaustion.)
    unsafe fn alloc(&mut self, layout: Layout) -> Result<Address, AllocErr>;

    /// Deallocate the memory referenced by `ptr`.
    ///
    /// `ptr` must have previously been provided via this allocator,
    /// and `layout` must *fit* the provided block (see above);
    /// otherwise yields undefined behavior.
    unsafe fn dealloc(&mut self, ptr: Address, layout: Layout);

    /// Allocator-specific method for signalling an out-of-memory
    /// condition.
    ///
    /// Implementations of the `oom` method are discouraged from
    /// infinitely regressing in nested calls to `oom`. In
    /// practice this means implementors should eschew allocating,
    /// especially from `self` (directly or indirectly).
    ///
    /// Implementations of this trait's allocation methods are discouraged
    /// from panicking (or aborting) in the event of memory exhaustion;
    /// instead they should return an appropriate error from the
    /// invoked method, and let the client decide whether to invoke
    /// this `oom` method.
    fn oom(&mut self, _: AllocErr) -> ! {
        unsafe { ::core::intrinsics::abort() }
    }
```

#### 配置器特定的數量和限制
[quantites and limits]: #allocator-specific-quantities-and-limits

```rust
    // == ALLOCATOR-SPECIFIC QUANTITIES AND LIMITS ==
    // usable_size

    /// Returns bounds on the guaranteed usable size of a successful
    /// allocation created with the specified `layout`.
    ///
    /// In particular, for a given layout `k`, if `usable_size(k)` returns
    /// `(l, m)`, then one can use a block of layout `k` as if it has any
    /// size in the range `[l, m]` (inclusive).
    ///
    /// (All implementors of `fn usable_size` must ensure that
    /// `l <= k.size() <= m`)
    ///
    /// Both the lower- and upper-bounds (`l` and `m` respectively) are
    /// provided: An allocator based on size classes could misbehave
    /// if one attempts to deallocate a block without providing a
    /// correct value for its size (i.e., one within the range `[l, m]`).
    ///
    /// Clients who wish to make use of excess capacity are encouraged
    /// to use the `alloc_excess` and `realloc_excess` instead, as
    /// this method is constrained to conservatively report a value
    /// less than or equal to the minimum capacity for *all possible*
    /// calls to those methods.
    ///
    /// However, for clients that do not wish to track the capacity
    /// returned by `alloc_excess` locally, this method is likely to
    /// produce useful results.
    unsafe fn usable_size(&self, layout: &Layout) -> (Capacity, Capacity) {
        (layout.size(), layout.size())
    }

```

#### 用於記憶體重用的配置器方法
[memory reuse]: #allocator-methods-for-memory-reuse

```rust
    // == METHODS FOR MEMORY REUSE ==
    // realloc. alloc_excess, realloc_excess

    /// Returns a pointer suitable for holding data described by
    /// `new_layout`, meeting its size and alignment guarantees. To
    /// accomplish this, this may extend or shrink the allocation
    /// referenced by `ptr` to fit `new_layout`.
    ///
    /// * `ptr` must have previously been provided via this allocator.
    ///
    /// * `layout` must *fit* the `ptr` (see above). (The `new_layout`
    ///   argument need not fit it.)
    ///
    /// Behavior undefined if either of latter two constraints are unmet.
    ///
    /// In addition, `new_layout` should not impose a different alignment
    /// constraint than `layout`. (In other words, `new_layout.align()`
    /// should equal `layout.align()`.)
    /// However, behavior is well-defined (though underspecified) when
    /// this constraint is violated; further discussion below.
    ///
    /// If this returns `Ok`, then ownership of the memory block
    /// referenced by `ptr` has been transferred to this
    /// allocator. The memory may or may not have been freed, and
    /// should be considered unusable (unless of course it was
    /// transferred back to the caller again via the return value of
    /// this method).
    ///
    /// Returns `Err` only if `new_layout` does not meet the allocator's
    /// size and alignment constraints of the allocator or the
    /// alignment of `layout`, or if reallocation otherwise fails. (Note
    /// that did not say "if and only if" -- in particular, an
    /// implementation of this method *can* return `Ok` if
    /// `new_layout.align() != old_layout.align()`; or it can return `Err`
    /// in that scenario, depending on whether this allocator
    /// can dynamically adjust the alignment constraint for the block.)
    ///
    /// If this method returns `Err`, then ownership of the memory
    /// block has not been transferred to this allocator, and the
    /// contents of the memory block are unaltered.
    unsafe fn realloc(&mut self,
                      ptr: Address,
                      layout: Layout,
                      new_layout: Layout) -> Result<Address, AllocErr> {
        let (min, max) = self.usable_size(&layout);
        let s = new_layout.size();
        // All Layout alignments are powers of two, so a comparison
        // suffices here (rather than resorting to a `%` operation).
        if min <= s && s <= max && new_layout.align() <= layout.align() {
            return Ok(ptr);
        } else {
            let new_size = new_layout.size();
            let old_size = layout.size();
            let result = self.alloc(new_layout);
            if let Ok(new_ptr) = result {
                ptr::copy(ptr as *const u8, new_ptr, cmp::min(old_size, new_size));
                self.dealloc(ptr, layout);
            }
            result
        }
    }

    /// Behaves like `fn alloc`, but also returns the whole size of
    /// the returned block. For some `layout` inputs, like arrays, this
    /// may include extra storage usable for additional data.
    unsafe fn alloc_excess(&mut self, layout: Layout) -> Result<Excess, AllocErr> {
        let usable_size = self.usable_size(&layout);
        self.alloc(layout).map(|p| Excess(p, usable_size.1))
    }

    /// Behaves like `fn realloc`, but also returns the whole size of
    /// the returned block. For some `layout` inputs, like arrays, this
    /// may include extra storage usable for additional data.
    unsafe fn realloc_excess(&mut self,
                             ptr: Address,
                             layout: Layout,
                             new_layout: Layout) -> Result<Excess, AllocErr> {
        let usable_size = self.usable_size(&new_layout);
        self.realloc(ptr, layout, new_layout)
            .map(|p| Excess(p, usable_size.1))
    }

    /// Attempts to extend the allocation referenced by `ptr` to fit `new_layout`.
    ///
    /// * `ptr` must have previously been provided via this allocator.
    ///
    /// * `layout` must *fit* the `ptr` (see above). (The `new_layout`
    ///   argument need not fit it.)
    ///
    /// Behavior undefined if either of latter two constraints are unmet.
    ///
    /// If this returns `Ok`, then the allocator has asserted that the
    /// memory block referenced by `ptr` now fits `new_layout`, and thus can
    /// be used to carry data of that layout. (The allocator is allowed to
    /// expend effort to accomplish this, such as extending the memory block to
    /// include successor blocks, or virtual memory tricks.)
    ///
    /// If this returns `Err`, then the allocator has made no assertion
    /// about whether the memory block referenced by `ptr` can or cannot
    /// fit `new_layout`.
    ///
    /// In either case, ownership of the memory block referenced by `ptr`
    /// has not been transferred, and the contents of the memory block
    /// are unaltered.
    unsafe fn realloc_in_place(&mut self,
                               ptr: Address,
                               layout: Layout,
                               new_layout: Layout) -> Result<(), CannotReallocInPlace> {
        let (_, _, _) = (ptr, layout, new_layout);
        Err(CannotReallocInPlace)
    }
```

#### 常見使用模式的配置器便利方法
[common usage patterns]: #allocator-convenience-methods-for-common-usage-patterns

```rust
    // == COMMON USAGE PATTERNS ==
    // alloc_one, dealloc_one, alloc_array, realloc_array. dealloc_array

    /// Allocates a block suitable for holding an instance of `T`.
    ///
    /// Captures a common usage pattern for allocators.
    ///
    /// The returned block is suitable for passing to the
    /// `alloc`/`realloc` methods of this allocator.
    ///
    /// May return `Err` for zero-sized `T`.
    unsafe fn alloc_one<T>(&mut self) -> Result<Unique<T>, AllocErr>
        where Self: Sized {
        let k = Layout::new::<T>();
        if k.size() > 0 {
            self.alloc(k).map(|p|Unique::new(*p as *mut T))
        } else {
            Err(AllocErr::invalid_input("zero-sized type invalid for alloc_one"))
        }
    }

    /// Deallocates a block suitable for holding an instance of `T`.
    ///
    /// The given block must have been produced by this allocator,
    /// and must be suitable for storing a `T` (in terms of alignment
    /// as well as minimum and maximum size); otherwise yields
    /// undefined behavior.
    ///
    /// Captures a common usage pattern for allocators.
    unsafe fn dealloc_one<T>(&mut self, mut ptr: Unique<T>)
        where Self: Sized {
        let raw_ptr = ptr.get_mut() as *mut T as *mut u8;
        self.dealloc(raw_ptr, Layout::new::<T>());
    }

    /// Allocates a block suitable for holding `n` instances of `T`.
    ///
    /// Captures a common usage pattern for allocators.
    ///
    /// The returned block is suitable for passing to the
    /// `alloc`/`realloc` methods of this allocator.
    ///
    /// May return `Err` for zero-sized `T` or `n == 0`.
    ///
    /// Always returns `Err` on arithmetic overflow.
    unsafe fn alloc_array<T>(&mut self, n: usize) -> Result<Unique<T>, AllocErr>
        where Self: Sized {
        match Layout::array::<T>(n) {
            Some(ref layout) if layout.size() > 0 => {
                self.alloc(layout.clone())
                    .map(|p| {
                        println!("alloc_array layout: {:?} yielded p: {:?}", layout, p);
                        Unique::new(p as *mut T)
                    })
            }
            _ => Err(AllocErr::invalid_input("invalid layout for alloc_array")),
        }
    }

    /// Reallocates a block previously suitable for holding `n_old`
    /// instances of `T`, returning a block suitable for holding
    /// `n_new` instances of `T`.
    ///
    /// Captures a common usage pattern for allocators.
    ///
    /// The returned block is suitable for passing to the
    /// `alloc`/`realloc` methods of this allocator.
    ///
    /// May return `Err` for zero-sized `T` or `n == 0`.
    ///
    /// Always returns `Err` on arithmetic overflow.
    unsafe fn realloc_array<T>(&mut self,
                               ptr: Unique<T>,
                               n_old: usize,
                               n_new: usize) -> Result<Unique<T>, AllocErr>
        where Self: Sized {
        match (Layout::array::<T>(n_old), Layout::array::<T>(n_new), *ptr) {
            (Some(ref k_old), Some(ref k_new), ptr) if k_old.size() > 0 && k_new.size() > 0 => {
                self.realloc(ptr as *mut u8, k_old.clone(), k_new.clone())
                    .map(|p|Unique::new(p as *mut T))
            }
            _ => {
                Err(AllocErr::invalid_input("invalid layout for realloc_array"))
            }
        }
    }

    /// Deallocates a block suitable for holding `n` instances of `T`.
    ///
    /// Captures a common usage pattern for allocators.
    unsafe fn dealloc_array<T>(&mut self, ptr: Unique<T>, n: usize) -> Result<(), AllocErr>
        where Self: Sized {
        let raw_ptr = *ptr as *mut u8;
        match Layout::array::<T>(n) {
            Some(ref k) if k.size() > 0 => {
                Ok(self.dealloc(raw_ptr, k.clone()))
            }
            _ => {
                Err(AllocErr::invalid_input("invalid layout for dealloc_array"))
            }
        }
    }

```

#### Allocator 未檢查方法變體
[unchecked variants]: #allocator-unchecked-method-variants

```rust
    // UNCHECKED METHOD VARIANTS

    /// Returns a pointer suitable for holding data described by
    /// `layout`, meeting its size and alignment guarantees.
    ///
    /// The returned block of storage may or may not have its contents
    /// initialized. (Extension subtraits might restrict this
    /// behavior, e.g. to ensure initialization.)
    ///
    /// Returns `None` if request unsatisfied.
    ///
    /// Behavior undefined if input does not meet size or alignment
    /// constraints of this allocator.
    unsafe fn alloc_unchecked(&mut self, layout: Layout) -> Option<Address> {
        // (default implementation carries checks, but impl's are free to omit them.)
        self.alloc(layout).ok()
    }

    /// Returns a pointer suitable for holding data described by
    /// `new_layout`, meeting its size and alignment guarantees. To
    /// accomplish this, may extend or shrink the allocation
    /// referenced by `ptr` to fit `new_layout`.
    ////
    /// (In other words, ownership of the memory block associated with
    /// `ptr` is first transferred back to this allocator, but the
    /// same block may or may not be transferred back as the result of
    /// this call.)
    ///
    /// * `ptr` must have previously been provided via this allocator.
    ///
    /// * `layout` must *fit* the `ptr` (see above). (The `new_layout`
    ///   argument need not fit it.)
    ///
    /// * `new_layout` must meet the allocator's size and alignment
    ///    constraints. In addition, `new_layout.align()` must equal
    ///    `layout.align()`. (Note that this is a stronger constraint
    ///    that that imposed by `fn realloc`.)
    ///
    /// Behavior undefined if any of latter three constraints are unmet.
    ///
    /// If this returns `Some`, then the memory block referenced by
    /// `ptr` may have been freed and should be considered unusable.
    ///
    /// Returns `None` if reallocation fails; in this scenario, the
    /// original memory block referenced by `ptr` is unaltered.
    unsafe fn realloc_unchecked(&mut self,
                                ptr: Address,
                                layout: Layout,
                                new_layout: Layout) -> Option<Address> {
        // (default implementation carries checks, but impl's are free to omit them.)
        self.realloc(ptr, layout, new_layout).ok()
    }

    /// Behaves like `fn alloc_unchecked`, but also returns the whole
    /// size of the returned block.
    unsafe fn alloc_excess_unchecked(&mut self, layout: Layout) -> Option<Excess> {
        self.alloc_excess(layout).ok()
    }

    /// Behaves like `fn realloc_unchecked`, but also returns the
    /// whole size of the returned block.
    unsafe fn realloc_excess_unchecked(&mut self,
                                       ptr: Address,
                                       layout: Layout,
                                       new_layout: Layout) -> Option<Excess> {
        self.realloc_excess(ptr, layout, new_layout).ok()
    }


    /// Allocates a block suitable for holding `n` instances of `T`.
    ///
    /// Captures a common usage pattern for allocators.
    ///
    /// Requires inputs are non-zero and do not cause arithmetic
    /// overflow, and `T` is not zero sized; otherwise yields
    /// undefined behavior.
    unsafe fn alloc_array_unchecked<T>(&mut self, n: usize) -> Option<Unique<T>>
        where Self: Sized {
        let layout = Layout::array_unchecked::<T>(n);
        self.alloc_unchecked(layout).map(|p|Unique::new(*p as *mut T))
    }

    /// Reallocates a block suitable for holding `n_old` instances of `T`,
    /// returning a block suitable for holding `n_new` instances of `T`.
    ///
    /// Captures a common usage pattern for allocators.
    ///
    /// Requires inputs are non-zero and do not cause arithmetic
    /// overflow, and `T` is not zero sized; otherwise yields
    /// undefined behavior.
    unsafe fn realloc_array_unchecked<T>(&mut self,
                                         ptr: Unique<T>,
                                         n_old: usize,
                                         n_new: usize) -> Option<Unique<T>>
        where Self: Sized {
        let (k_old, k_new, ptr) = (Layout::array_unchecked::<T>(n_old),
                                   Layout::array_unchecked::<T>(n_new),
                                   *ptr);
        self.realloc_unchecked(ptr as *mut u8, k_old, k_new)
            .map(|p|Unique::new(*p as *mut T))
    }

    /// Deallocates a block suitable for holding `n` instances of `T`.
    ///
    /// Captures a common usage pattern for allocators.
    ///
    /// Requires inputs are non-zero and do not cause arithmetic
    /// overflow, and `T` is not zero sized; otherwise yields
    /// undefined behavior.
    unsafe fn dealloc_array_unchecked<T>(&mut self, ptr: Unique<T>, n: usize)
        where Self: Sized {
        let layout = Layout::array_unchecked::<T>(n);
        self.dealloc(*ptr as *mut u8, layout);
    }
}
```
