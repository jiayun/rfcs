> 本文為 [RFC 3467](https://rust-lang.github.io/rfcs/3467-unsafe-pinned.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## `unsafe_pinned`

- 功能名稱：`unsafe_pinned`
- 開始日期：2022-11-05
- RFC PR：[rust-lang/rfcs#3467](https://github.com/rust-lang/rfcs/pull/3467)
- 追蹤 Issue：[rust-lang/rust#125735](https://github.com/rust-lang/rust/issues/125735)

## 摘要
[summary]: #summary

新增一個型別 `UnsafePinned`，用於告知編譯器此欄位是「被釘選的（pinned）」，且可能有其他指標指向同一塊記憶體。
這意味著，特別是 `&mut UnsafePinned` 不一定是唯一指標，因此編譯器不能直接做出別名假設。
然而，`&mut UnsafePinned` 仍然可以被 `mem::swap`，所以這並不是任意別名可變參考的免費通行證。
你需要使用諸如 `Pin` 之類的機制來確保客戶端不會以不正確的方式使用可變參考。

這個型別隨後被用於產生器（generator）的降級轉換中，最終修復了 [#63818](https://github.com/rust-lang/rust/issues/63818)。

## 動機
[motivation]: #motivation

假設你想要撰寫一個帶有自我參考指標的型別：

```rust
#![feature(negative_impls)]
use std::ptr;
use std::pin::{pin, Pin};

pub struct S {
    data: i32,
    ptr_to_data: *mut i32,
}

impl !Unpin for S {}

impl S {
    pub fn new() -> Self {
        S { data: 42, ptr_to_data: ptr::null_mut() }
    }

    pub fn get_data(self: Pin<&mut Self>) -> i32 {
        // SAFETY: We're not moving anything.
        let this = unsafe { Pin::get_unchecked_mut(self) };
        if this.ptr_to_data.is_null() {
            this.ptr_to_data = ptr::addr_of_mut!(this.data);
        }
        // SAFETY: if the pointer is non-null, then we are pinned and it points to the `data` field.
        unsafe { this.ptr_to_data.read() }
    }

    pub fn set_data(self: Pin<&mut Self>, data: i32) {
        // SAFETY: We're not moving anything.
        let this = unsafe { Pin::get_unchecked_mut(self) };
        if this.ptr_to_data.is_null() {
            this.ptr_to_data = ptr::addr_of_mut!(this.data);
        }
        // SAFETY: if the pointer is non-null, then we are pinned and it points to the `data` field.
        unsafe { this.ptr_to_data.write(data) }
    }
}

fn main() {
    let mut s = pin!(S::new());
    s.as_mut().set_data(42);
    println!("{}", s.as_mut().get_data());
}
```

這類程式碼在 `async fn` 中有一個參考型別的區域變數跨越 yield 點時，rustc 會隱式地不斷產生。
問題在於，根據我們的別名規則，這段程式碼具有未定義行為：`get_data` 的 `self` 引數內部的 `&mut S` 與 `ptr_to_data` 產生了別名！
（如果你在 Miri 中執行此程式碼，請移除 `impl !Unpin` 以看到未定義行為。Miri 將 `Unpin` 視為魔法，否則整個 async 生態系統都會出錯。但這並非 `Unpin` 的原始設計意圖。）

這個簡單的程式碼只在 Stacked Borrows 下具有未定義行為，但在 LLVM 別名規則下則不會；而更複雜的變體——仍然在 `async fn` 產生的範圍內——在 LLVM 別名規則下也會具有未定義行為。

<details>

<summary>一個更複雜的變體</summary>

以下大致對應一個包含此程式碼的產生器：

```rust
let mut data = 0;
let ptr_to_data = &mut data;
yield;
*ptr_to_data = 42;
println!("{}", data);
return;
```

當手動實作時，程式碼如下所示，並會導致別名問題：

```rust
#![feature(negative_impls)]
use std::ptr;
use std::pin::{pin, Pin};
use std::task::Poll;

pub struct S {
    state: i32,
    data: i32,
    ptr_to_data: *mut i32,
}

impl !Unpin for S {}

impl S {
    pub fn new() -> Self {
        S { state: 0, data: 0, ptr_to_data: ptr::null_mut() }
    }

    fn poll(self: Pin<&mut Self>) -> Poll<()> {
        // SAFETY: We're not moving anything.
        let this = unsafe { Pin::get_unchecked_mut(self) };
        match this.state {
            0 => {
                // The first time, set up the pointer.
                this.ptr_to_data = ptr::addr_of_mut!(this.data);
                // Now yield.
                this.state += 1;
                Poll::Pending
            }
            1 => {
                // After coming back from the yield, write to the pointer.
                unsafe { this.ptr_to_data.write(42) };
                // And read our local variable `data`.
                // THIS IS UB! `this` is derived from the `noalias` pointer
                // `self` but we did a write to `this.data` in the previous
                // line when writing to `ptr_to_data`. The compiler is allowed
                // to reorder this and the previous line and then the output
                // would change.
                println!("{}", this.data);
                // Now yield and be done.
                this.state += 1;
                Poll::Ready(())
            }
            _ => unreachable!(),
        }
    }
}

fn main() {
    let mut s = pin!(S::new());
    while let Poll::Pending = s.as_mut().poll() {}
}
```

</details>

<br>

除了自我參考型別之外，侵入式鏈結串列（intrusive linked list）也會遇到類似的問題：這類串列的節點通常存在於參與串列的函式的堆疊框架（stack frame）上，但同時也有來自其他串列元素的傳入指標。
當一個函式取得其堆疊配置節點的可變參考時，該參考會與來自相鄰元素的指標產生別名。
[這裡](https://github.com/rust-lang/rust/issues/114581)是標準函式庫中一個違反 Rust 別名規則的侵入式串列範例。
`Pin` 有時被用來確保串列元素不會被移動到其他地方（這會使那些傳入指標失效）並提供安全的 API，但仍然存在一個問題：由於這些別名，`&mut Node` 實際上不是唯一指標——所以我們需要一種方式來退出別名規則。

<br>

本 RFC 的目標是提供一種撰寫此類自我參考型別和侵入式集合而不會產生未定義行為的方法。
我們不想改變可變參考的一般規則（這會影響所有不做自我參考的程式碼），而是希望能告訴編譯器這段程式碼正在進行特殊的別名操作，並且在最佳化時應該考慮到這一點。

## 教學層級說明
[guide-level-explanation]: #guide-level-explanation

要以無未定義行為的方式撰寫此程式碼，請將作為自我參考指標*目標*的欄位包裝在 `UnsafePinned` 中：

```rust
pub struct S {
    data: UnsafePinned<i32>, // <!---- here
    ptr_to_data: *mut i32,
}

impl S {
    pub fn new() -> Self {
        S { data: UnsafePinned::new(42), ptr_to_data: ptr::null_mut() }
    }

    pub fn get_data(self: Pin<&mut Self>) -> i32 {
        // SAFETY: We're not moving anything.
        let this = unsafe { Pin::get_unchecked_mut(self) };
        if this.ptr_to_data.is_null() {
            this.ptr_to_data = UnsafePinned::raw_get_mut(ptr::addr_of_mut!(this.data));
        }
        // SAFETY: if the pointer is non-null, then we are pinned and it points to the `data` field.
        unsafe { this.ptr_to_data.read() }
    }

    pub fn set_data(self: Pin<&mut Self>, data: i32) {
        // SAFETY: We're not moving anything.
        let this = unsafe { Pin::get_unchecked_mut(self) };
        if this.ptr_to_data.is_null() {
            this.ptr_to_data = UnsafePinned::raw_get_mut(ptr::addr_of_mut!(this.data));
        }
        // SAFETY: if the pointer is non-null, then we are pinned and it points to the `data` field.
        unsafe { this.ptr_to_data.write(data) }
    }
}
```

這讓編譯器知道指向 `data` 的可變參考可能仍然有別名，因此最佳化不能假設不存在別名。
這完全類似於 `UnsafeCell` 讓編譯器知道指向此欄位的*共享*參考可能會發生變動。

然而，*不*類似的是，`&mut S` 在交給你*無法控制*的安全程式碼時，仍然必須是唯一指標！
這是因為像 `mem::swap` 這樣的方法仍然可以假設它們的兩個引數不重疊。
（對兩個 `&mut UnsafePinned<i32>` 執行 `mem::swap` 可以合理地假設它們不互為別名。）
換句話說，`&mut S` 的安全不變式（safety invariant）仍然要求對 `S` 所儲存的整個記憶體範圍擁有完全所有權；在函式持有該借用的期間，其他人不得讀寫此記憶體。
但同樣地，這是一個*安全不變式*；它只適用於你無法控制的安全程式碼。你可以撰寫自己處理 `&mut S` 的程式碼，只要該程式碼小心地不以錯誤的方式使用此記憶體，潛在的別名就是可以的。

要將此類參考交給安全程式碼，請使用 `Pin`：型別 `Pin<&mut S>` 可以安全地交給外部程式碼，因為 `Pin` 包裝器阻止了對 `mem::swap` 等操作的存取。

同樣地，動機中的侵入式鏈結串列可以透過將整個 `UnsafeListEntry` 包裝在 `UnsafePinned` 中來修復。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

**API 概要：**

```rust
/// The type `UnsafePinned<T>` lets unsafe code violate
/// the rule that `&mut UnsafePinned<T>` may never alias anything else.
///
/// However, even if you define your type like `pub struct Wrapper(UnsafePinned<...>)`,
/// it is still very risky to have an `&mut Wrapper` that aliases
/// anything else. Many functions that work generically on `&mut T` assume that the
/// memory that stores `T` is uniquely owned (such as `mem::swap`). In other words,
/// while having aliasing with `&mut Wrapper` is not immediate Undefined
/// Behavior, it is still unsound to expose such a mutable reference to code you do
/// not control! Techniques such as pinning via `Pin` are needed to ensure soundness.
///
/// Similar to `UnsafeCell`, `UnsafePinned` will not usually show up in the public
/// API of a library. It is an internal implementation detail of libraries that
/// need to support aliasing mutable references.
///
/// Further note that this does *not* lift the requirement that shared references
/// must be read-only! Use `UnsafeCell` for that.
///
/// This type blocks niches the same way `UnsafeCell` does.
#[lang = "unsafe_aliased"]
#[repr(transparent)]
struct UnsafePinned<T: ?Sized> {
    value: T,
}

/// When this type is used, that almost certainly means safe APIs need to use pinning
/// to avoid the aliases from becoming invalidated. Therefore let's mark this as `!Unpin`.
impl<T> !Unpin for UnsafePinned<T> {}

/// The type is `Copy` when `T` is to avoid people assuming that `Copy` implies there
/// is no `UnsafePinned` anywhere. (This is an issue with `UnsafeCell`: people use `Copy` bounds
/// to mean `Freeze`.) Given that there is no `unsafe impl Copy for ...`, this is also
/// the option that leaves the user more choices (as they can always wrap this in a `!Copy` type).
impl<T: Copy> Copy for UnsafePinned<T> {}
impl<T: Copy> Clone for UnsafePinned<T> {
    fn clone(&self) -> Self { *self }
}

// `Send` and `Sync` are inherited from `T`. This is similar to `SyncUnsafeCell`, since
// we eventually concluded that `UnsafeCell` implicitly making things `!Sync` is sometimes
// unergonomic. A type that needs to be `!Send`/`!Sync` should really have an explicit
// opt-out itself, e.g. via an `PhantomData<*mut T>` or (one day) via `impl !Send`/`impl !Sync`.

impl<T: ?Sized> UnsafePinned<T> {
    /// Constructs a new instance of `UnsafePinned` which will wrap the specified
    /// value.
    pub fn new(value: T) -> UnsafePinned<T> where T: Sized {
        UnsafePinned { value }
    }

    pub fn into_inner(self) -> T where T: Sized {
        self.value
    }

    /// Get read-write access to the contents of an `UnsafePinned`.
    ///
    /// You should usually be using `get_mut_pinned` instead to explicitly track
    /// the fact that this memory is "pinned" due to there being aliases.
    pub fn get_mut_unchecked(&mut self) -> *mut T {
        ptr::addr_of_mut!(self.value)
    }

    /// Get read-write access to the contents of a pinned `UnsafePinned`.
    pub fn get_mut_pinned(self: Pin<&mut Self>) -> *mut T {
        // SAFETY: we're not using `get_unchecked_mut` to unpin anything
        unsafe { ptr::addr_of_mut!(self.get_unchecked_mut().value) }
    }

    /// Get read-only access to the contents of a shared `UnsafePinned`.
    /// Note that `&UnsafePinned<T>` is read-only if `&T` is read-only.
    /// This means that if there is mutation of the `T`, future reads from the
    /// `*const T` returned here are UB!
    ///
    /// ```rust
    /// unsafe {
    ///     let mut x = UnsafePinned::new(0);
    ///     let ref1 = &mut *addr_of_mut!(x);
    ///     let ref2 = &mut *addr_of_mut!(x);
    ///     let ptr = ref1.get(); // read-only pointer, assumes immutability
    ///     ref2.get_mut().write(1);
    ///     ptr.read(); // UB!
    /// }
    /// ```
    pub fn get(&self) -> *const T {
        self as *const _ as *const T
    }

    pub fn raw_get_mut(this: *mut Self) -> *mut T {
        this as *mut T
    }

    pub fn raw_get(this: *const Self) -> *const T {
        this as *const T
    }
}
```

關於別名 `&mut` 是「有風險的」的註解，指的是其安全不變式仍然宣告了排他所有權。
這意味著以下範例中的 `duplicate`，雖然不會導致立即的未定義行為，但仍然是不健全的（unsound）：

```rust
pub struct S {
    data: UnsafePinned<i32>,
}

impl S {
    fn new(x: i32) -> Self {
        S { data: UnsafePinned::new(x) }
    }

    fn duplicate<'a>(s: &'a mut S) -> (&'a mut S, &'a mut S) {
        let s1 = unsafe { (&s).transmute_copy() };
        let s2 = s;
        (s1, s2)
    }
}
```

這個不健全性可以透過使用安全程式碼來輕易觸發未定義行為：

```rust
let mut s = S::new(42);
let (s1, s2) = s.duplicate(); // no UB
mem::swap(s1, s2); // UB
```

我們甚至可以合理地讓 `get_mut_unchecked` 回傳 `&mut T`，因為安全不變式不受 `UnsafePinned` 影響。
但這可能沒有用處，只會造成混淆。

這裡有一個[在目前 Rust 上的 polyfill](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=e686152296347467f9c9b173ebd1e2d0)，使用 `Unpin` 的技巧來達到幾乎相同的效果。
（之所以說「幾乎」，是因為安全的 `impl Unpin for ...` 可以撤銷此效果，而真正的 `UnsafePinned` 則不會如此。）

**參考規範差異：**

```diff
  * Breaking the [pointer aliasing rules]. `&mut T` and `&T` follow LLVM's scoped
-   [noalias] model, except if the `&T` contains an [`UnsafeCell<U>`].
+   [noalias] model, except if the `&T` contains an [`UnsafeCell<U>`] or
+   the `&mut T` contains an [`UnsafePinned<U>`].
```

**非同步產生器降級轉換的變更：**
- 代表其位址在 yield 點之間被取用的區域變數的欄位，必須被包裝在 `UnsafePinned` 中。

**rustc 和 Miri 的變更：**

- 我們有一個類似於 `Freeze` 的 `UnsafeUnpin` 自動 trait，當型別不包含任何按值（by-val）的 `UnsafePinned` 時會被實作。
  此 trait 是內部實作細節，（目前）不會暴露給使用者。
- 可變參考上的 `noalias` 僅對 `UnsafeUnpin` 型別發出。（這取代了目前僅對 `Unpin` 型別發出的技巧。）
- `UnsafePinned` 上的 niche 被封鎖。
- Miri 會在 `UnsafePinned` 內部進行 `SharedReadWrite` 重新標記，類似於它已經在 `UnsafeCell` 內部所做的。（這取代了目前基於 `Unpin` 的技巧。）

### 與其他影響別名的型別之比較

- `UnsafeCell`：停用共享參考背後的別名（並影響但不完全停用 dereferenceable），即 `&UnsafeCell<T>` 是特殊的。`UnsafeCell<&T>`（按值、完全擁有）完全不特殊，基本上等同於 `&T`；`&mut UnsafeCell<T>` 也不特殊。此型別的安全包裝器可以在共享參考背後暴露可變性，例如 `&RefCell<T>`。
- `UnsafePinned`：停用可變參考背後的別名（並影響但不完全停用 dereferenceable），即 `&mut UnsafePinned<T>` 是特殊的。`UnsafePinned<&mut T>`（按值、完全擁有）完全不特殊，基本上等同於 `&mut T`；`&UnsafePinned<T>` 也不特殊。此型別的安全包裝器可以暴露涉及*被釘選的*可變參考的共享，例如 `Pin<&mut MyFuture>`。
- [`MaybeDangling`](https://github.com/rust-lang/rfcs/pull/3336)：停用*直接包含在其中的所有參考（和 box）*的別名和 dereferenceable，即 `MaybeDangling<&[mut] T>` 是特殊的。`&[mut] MaybeDangling<T>` 完全不特殊，基本上等同於 `&[mut] T`。

## 缺點
[drawbacks]: #drawbacks

- 這是又一個調整我們別名規則的包裝型別，非常容易與 `UnsafeCell` 或 [`MaybeDangling`](https://github.com/rust-lang/rfcs/pull/3336) 混淆。
此外，正如 `duplicate` 範例所示，它是一個極其微妙的包裝型別。

- `UnsafeUnpin` 是 `Unpin` 的一個有些令人遺憾的孿生 trait。
`UnsafeUnpin` 的目的其實只是搜尋 `UnsafePinned` 欄位，以便我們可以使用 trait 求解器來決定 `&mut` 參考是否取得 `noalias`。
`UnsafeUnpin` 的實際安全承諾很可能與 `Unpin` 完全相同，但我們不能使用一個穩定且安全的 trait 來決定 `noalias`：
`impl UnsafeUnpin for T` 會將 `noalias` 加回 `&mut T`，而這可能導致非常令人意外的別名問題，正如 [`poll_fn` 事件](https://internals.rust-lang.org/t/surprising-soundness-trouble-around-pollfn/17484)所展示的。
（注意 `PollFn` 已經被修復了，但這不代表未來沒有人會犯類似的錯誤，所以值得討論原始有問題的 `PollFn` 在本 RFC 下會如何表現。）
將 trait 分開可以部分緩解此類問題：在 `impl<T> Unpin for PollFn<T>` 之後，`PollFn<T>`（一般而言）是 `Unpin + !UnsafeUnpin`。
Miri 發現的已知未定義行為範例都是由錯誤的別名假設造成的，當別名假設與 `UnsafeUnpin` 而非 `Unpin` 綁定時就不再發生。
實際移動 `PollFn` 仍然會造成問題（而且由於它實作了 `Unpin`，這可以在安全程式碼中完成），但現在導致未定義行為的機會大大降低，因為必須*同時*釘選被移入閉包的資料，並移動該閉包——即使 Rust 編譯器不會幫助防止此類移動，仔細考慮釘選的程式設計師也不太可能去嘗試移動該閉包。
總結而言，`Unpin + !UnsafeUnpin` 型別有些容易出錯，但比現狀好。
也許在未來的版次（edition）中，`Unpin` 可以過渡為不安全的 trait，屆時可以重新評估這種情況；目前，`UnsafeUnpin` 仍然是類似於 `Freeze` 的不穩定實作細節。
（`UnsafeUnpin + !Unpin` 型別是無害的，只是無謂地失去了呼叫 `Pin::deref_mut` 的能力。）

- 不幸的是，`&mut UnsafePinned` 和 `&mut TypeThatContainsUnsafePinned` 即使在目前未被釘選時也會失去其無別名假設。
然而，由於釘選是作為函式庫概念實作的，編譯器實際上沒有任何方式可以知道 `&mut UnsafePinned` 是否被釘選——使用 `Pin<&mut TypeThatContainsUnsafePinned>` 通常需要使用 `Pin::get_unchecked_mut` 和 `Pin::map_unchecked_mut`，這會暴露 `&mut TypeThatContainsUnsafePinned` 和 `&mut UnsafePinned`，而這些仍然需要被視為有別名。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

本 RFC 中的提案與[很久以前與語言團隊討論的內容](https://github.com/rust-lang/rust/issues/63818#issuecomment-526579977)一致。

然而，當然可以想像一些替代方案：

- 維持現狀。目前的情況是，我們僅在可變參考所指向的型別為 `Unpin` 時才對其施加別名要求。這並不令人滿意：`Unpin` 從來不是為此設計的。其後果是，在 `Wrapper<T>` 風格的型別上一個隨意的 `impl Unpin` 可能[導致微妙的錯誤編譯](https://internals.rust-lang.org/t/surprising-soundness-trouble-around-pollfn/17484/15)，因為它重新為內部的 `T` 添加了別名要求。
  將此與 `UnsafeCell` 的情況對比，（穩定版）程式碼不可能以錯誤的方式 `impl Freeze for T`——`UnsafeCell` *總是*被編譯器識別。

  另一方面，`UnsafePinned` 在行為上相當特殊，而擁有兩個標記 trait（`UnsafeUnpin` 和 `Unpin`）可能太令人困惑，所以堅持使用 `Unpin` 相比之下可能還不算太糟。

  但如果我們這樣做，似乎最好將 `Unpin` 過渡為不安全的 trait。`Unpin` *確實*有一個關於型別不變式的明確陳述，所以 `impl Unpin` 已經帶有證明義務。只是碰巧在沒有 unsafe 的模組中，總是可以安排所有部分使得證明義務被滿足。
  這主要是巧合，且與我們沒有 `Pin` 的安全欄位投射有關。也就是說，解決這個問題還需要解決 `Drop` 和 `Pin` 的問題，其中 `impl Drop` 實際上執行了隱式的 `get_mut_unchecked`，即隱式假設型別是 `Unpin`。

- `UnsafePinned` 可以*同時*影響可變和共享參考的別名保證。這可以避免目前當多個有別名的 `&mut UnsafePinned<T>` 之一被轉換或強制轉型為 `&UnsafePinned<T>` 時產生的相當微妙的情況：那是一個唯讀的共享參考，所有別名必須停止寫入！
  這將使此型別在嚴格意義上比 `UnsafeCell` 更「強大」，即用 `UnsafePinned` 替換 `UnsafeCell` 總是正確的。（在本 RFC 的撰寫下，`UnsafeCell` 和 `UnsafePinned` 可以巢狀使用以移除共享和可變參考的別名要求。）

  如果我們不這樣做，可以考慮移除 `get`，因為它似乎太容易成為陷阱。
  但這會使 `UnsafePinned` 的共享參考變得相當無意義。產生器/future 的共享參考基本上沒有用處，所以目前不清楚這裡有什麼潛在的使用場景。

- 與其引入新型別，我們可以說 `UnsafeCell` *同時*影響共享和可變參考。這會失去一些對 `&mut Cell<T>` 等型別的最佳化潛力，但可以避免將 `&mut UnsafePinned<T>` 強制轉型為 `&UnsafePinned<T>` 的陷阱。話雖如此，到目前為止作者尚未發現 Miri 偵測到會遇到此陷阱的程式碼（且 Miri [能夠偵測此類問題](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=aab417b535f7dbd266fbfe470ea208c7)）。

- 我們可以透過不對可變參考施加別名限制來完全避免所有這些問題。
  但這完全違背了 Rust 8 年來的發展方向，且意味著完全移除可變參考（以及可能的 box）的 LLVM `noalias` 註解。
  這是為了簡化自我參考結構體等邊緣案例而犧牲常見情況的最佳化潛力——這違背了 Rust 的一般設計哲學。

- 與其新增一個需要以 `Pin<&mut UnsafePinned<T>>` 方式使用的新型別，我們不能直接讓 `Pin<&mut T>` 變得特殊嗎？
  答案是不行，因為在不安全程式碼中使用 `Pin<&mut T>` 通常涉及直接存取 `&mut` 然後「小心地」使用它。
  但當編譯器做出無別名假設時，小心是不夠的！
  我們需要保留即使在使用 `Pin::get_unchecked_mut` 之後以及在 `Pin::map_unchecked_mut` 內部，`&mut T` 可能仍有別名的事實。
  在一個釘選是一等概念、原生支援投射且不需要 `get_unchecked_mut` 的不同宇宙中，這可能不是必需的，
  但由於釘選是作為函式庫型別引入的，（目前已知的）沒有 `UnsafePinned` 的替代方案。

就理由而言，首先想到的問題是**為什麼這與 `UnsafeCell` 如此不同**。
`UnsafeCell` 退出了共享參考的唯讀保證，我們不能直接有一個退出可變參考唯一性保證的型別嗎？
答案是不行，因為可變參考有一些利用其唯一性的通用操作——特別是 `mem::swap`。
相比之下，不存在可用於所有共享參考且利用其不可變性的操作。
這就是為什麼我們需要釘選來讓圍繞 `UnsafePinned` 的 API 真正健全。

### 命名

較早的提案建議將此型別稱為 `UnsafeAliased`，因為該型別本質上與釘選無關。
然而，不可能撰寫圍繞 `UnsafeAliased` 的健全包裝器使我們能擁有互為別名的 `&mut MyType`。必須使用釘選來達成：`Pin<&mut MyType>`。
因此，本 RFC 提議在型別名稱中暗示性地放入釘選，以便人們不會將其與可變參考別名的通用機制混淆。
它更像是釘選背後的核心原語，每當型別被釘選時，那是由其內部某處的 `UnsafePinned` 欄位所導致的。

例如，可能有人想要使用 `UnsafeAliased` 型別來將某個結構體中的單一欄位標記為「獨立有別名的」，然後 `Mutex<Struct>` 就會獲取整個結構體的所有權，除了那個欄位。
然而，由於 `mem::swap`，這是不健全的。
除了使用釘選之外，不能將 `&mut` 交給此類有別名的記憶體作為安全使用抽象的一部分。

## 先前技術
[prior-art]: #prior-art

這有點像 `UnsafeCell`，但用於可變而非共享參考。

在 Rust 中新增類似的東西已經被討論了很多年。以下是一些近期討論的連結：
- [Zulip，2022 年 11 月](https://rust-lang.zulipchat.com/#narrow/stream/136281-t-opsem/topic/UnsafeCellMut/near/308124014)
- [IRLO，2023 年 5 月](https://internals.rust-lang.org/t/an-alternative-to-the-current-unpin-hack-unsafealias/18810)

## 未解決問題
[unresolved-questions]: #unresolved-questions

- 是否有比 `UnsafePinned` 更好的型別名稱？trait 呢——`UnsafeUnpin` 很彆扭。也許 `Unique` 更好？
- 我們如何將依賴 `Unpin` 退出別名保證的程式碼過渡到新型別？以下是一個計劃：將 `PhantomPinned` 型別定義為 `UnsafePinned<()>`。
  標準函式庫中使用 `impl !Unpin for` 的地方和產生器降級轉換都調整為使用 `UnsafePinned`。
  然後只要標準函式庫之外沒有人使用不穩定的 `impl !Unpin for`，將 `noalias` 退出機制切換到 `UnsafeUnpin` trait 實際上對（從未被明確支援的）`Unpin` 技巧是向後相容的！
  然而，如果我們將 `UnsafePinned` 變為位置相關的（即只有 `UnsafePinned` 內部的資料才允許有別名），那麼生態系統中的不安全程式碼需要調整。
  這樣做的理由是，目前這些程式碼依賴於未文件化的不穩定行為（使用 `!Unpin` 來退出別名保證），所以我們有權宣告其為不健全的。
  當然，我們應該在真正開始進行利用此未定義行為的最佳化之前，給生態系統時間來遷移到新方法。
- 相關地，這個型別應該放在哪個模組中？
- `Unpin` [也會影響 `dereferenceable` 屬性](https://github.com/rust-lang/rust/pull/106180)，所以這個型別也會有同樣的情況。這是我們想要保證的嗎？還是我們希望當 LLVM 端出現更好的語意時能重新取得 `dereferenceable`？

## 未來可能性
[future-possibilities]: #future-possibilities

- 類似於我們可能想要從 `&UnsafeCell<Struct>` 投射到 `&UnsafeCell<Field>` 的能力，同樣的投射對 `UnsafePinned` 也可能是有趣的。
