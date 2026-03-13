> 本文為 [RFC 2788](https://rust-lang.github.io/rfcs/2788-standard-lazy-types.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`once_cell`
- 開始日期：2019-10-17
- RFC PR：[rust-lang/rfcs#2788](https://github.com/rust-lang/rfcs/pull/2788)
- Rust Issue：[rust-lang/rust#74465](https://github.com/rust-lang/rust/issues/74465)、[rust-lang/rust#109736](https://github.com/rust-lang/rust/issues/109736)、[rust-lang/rust#109737](https://github.com/rust-lang/rust/issues/109737)

## 摘要
[summary]: #summary

在標準函式庫中加入對惰性初始化值的支援，實質上取代廣受歡迎的 [`lazy_static`] crate。

```rust
use std::sync::Lazy;

// `BACKTRACE` 實作了 `Deref<Target = Option<String>>`，並在首次存取時初始化
static BACKTRACE: Lazy<Option<String>> = Lazy::new(|| {
    std::env::var("RUST_BACKTRACE").ok()
});
```

## 動機
[motivation]: #motivation

使用惰性初始化值是極為普遍的需求，[`lazy_static`] 和 [`lazycell`] crate 在整個生態系統中被廣泛使用。雖然 `lazy_static` 的部分流行度可歸因於 Rust 目前常數求值的限制，但即使有完美的 `const fn`，仍有許多情況無法取代惰性值。

同時，在 Rust 中使用惰性值並不容易：

* 實作惰性值需要具有一定難度的 unsafe 程式碼。在 crates.io 的實作中曾發現多個健全性漏洞。
* C++ 和 Java 為靜態值提供了語言層級的延遲初始化，而 Rust 則需要明確的程式碼來處理執行期初始化。
* Rust 的借用規則要求在實作惰性欄位時使用特殊的模式。

`lazy_static` 是使用巨集實作的，用以繞過先前的語言限制。此後，各種語言改進已使得在 `static` 作用域中建立執行期初始化（惰性）物件成為可能，無需巨集即可達成相同目標。

我們可以為一個常用的、涉及不安全程式碼的棘手概念提供單一的標準 API，所以我們或許應該這麼做！

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

惰性值是一種內部可變性的形式。關鍵觀察是，將 cell 限制為單次賦值，可以安全地回傳對 cell 內容的共享參考。這種 cell 稱為 `OnceCell`，類比於 `std::sync::Once` 型別。核心 API 如下：

```rust
pub struct OnceCell<T> { ... }

impl<T> OnceCell<T> {
    /// Creates a new empty cell.
    pub const fn new() -> OnceCell<T>;

    /// Gets the reference to the underlying value.
    ///
    /// Returns `None` if the cell is empty.
    pub fn get(&self) -> Option<&T>;

    /// Sets the contents of this cell to `value`.
    ///
    /// Returns `Ok(())` if the cell was empty and `Err(value)` if it was
    /// full.
    pub fn set(&self, value: T) -> Result<(), T>;

    /// Gets the contents of the cell, initializing it with `f`
    /// if the cell was empty.
    ///
    /// # Panics
    ///
    /// If `f` panics, the panic is propagated to the caller, and the cell
    /// remains uninitialized.
    ///
    /// It is an error to reentrantly initialize the cell from `f`. Doing
    /// so results in a panic or a deadlock.
    pub fn get_or_init<F>(&self, f: F) -> &T
    where
        F: FnOnce() -> T,
    ;

    /// Gets the contents of the cell, initializing it with `f` if
    /// the cell was empty. If the cell was empty and `f` failed, an
    /// error is returned.
    ///
    /// # Panics
    ///
    /// If `f` panics, the panic is propagated to the caller, and the cell
    /// remains uninitialized.
    ///
    /// It is an error to reentrantly initialize the cell from `f`. Doing
    /// so results in a panic or a deadlock.
    pub fn get_or_try_init<F, E>(&self, f: F) -> Result<&T, E>
    where
        F: FnOnce() -> Result<T, E>,
    ;
}
```

此 API 的顯著特點：

* `OnceCell` 由 const fn 建立為空。
* 初始化最多成功一次。
* `get_or_init` 和 `get_or_try_init` 方法可方便地初始化 cell。
* `get_` 系列方法回傳 `&T`。

與其他內部可變性原語類似，`OnceCell` 有兩種版本：

* 非執行緒安全的 `std::cell::OnceCell`。
* 執行緒安全的 `std::sync::OnceLock`。

以下是如何使用 `OnceCell` 實作惰性初始化的全域資料：

```rust
use std::{sync::{Mutex, OnceCell}, collections::HashMap};

fn global_data() -> &'static Mutex<HashMap<i32, String>> {
    static INSTANCE: OnceCell<Mutex<HashMap<i32, String>>> = OnceCell::new();
    INSTANCE.get_or_init(|| {
        let mut m = HashMap::new();
        m.insert(13, "Spica".to_string());
        m.insert(74, "Hoyten".to_string());
        Mutex::new(m)
    })
}
```

以下是如何使用 `OnceCell` 實作惰性欄位：

```rust
use std::{fs, io, path::PathBuf, cell::OnceCell};

struct Ctx {
    config_path: PathBuf,
    config: OnceCell<String>,
}

impl Ctx {
    pub fn get_config(&self) -> Result<&str, io::Error> {
        let cfg = self.config.get_or_try_init(|| {
            fs::read_to_string(&self.config_path)
        })?;
        Ok(cfg.as_str())
    }
}
```

我們也提供了更便利但功能較受限的 `Lazy<T, F>` 和 `LazyLock<T, F>` 包裝器，分別包裝 `OnceCell<T>` 和 `OnceLock<T>`，允許在建立時指定初始化閉包：

```rust
pub struct LazyCell<T, F = fn() -> T> { ... }

impl<T, F: FnOnce() -> T> LazyCell<T, F> {
    /// Creates a new lazy value with the given initializing function.
    pub const fn new(init: F) -> LazyCell<T, F>;

    /// Forces the evaluation of this lazy value and returns a reference to
    /// the result.
    ///
    /// This is equivalent to the `Deref` impl, but is explicit.
    pub fn force(this: &LazyCell<T, F>) -> &T;
}

impl<T, F: FnOnce() -> T> Deref for LazyCell<T, F> {
    type Target = T;

    fn deref(&self) -> &T;
}
```

`LazyLock` 直接取代 `lazy_static!`：

```rust
use std::{sync::{Mutex, LazyLock}, collections::HashMap};

static GLOBAL_DATA: LazyLock<Mutex<HashMap<i32, String>>> = LazyLock::new(|| {
    let mut m = HashMap::new();
    m.insert(13, "Spica".to_string());
    m.insert(74, "Hoyten".to_string());
    Mutex::new(m)
});
```

此外，一旦 `#[thread_local]` 屬性穩定後，`Lazy` 可能也能取代 `std::thread_local!`：

```rust
use std::cell::{RefCell, Lazy};

#[thread_local]
pub static FOO: Lazy<RefCell<u32>> = Lazy::new(|| RefCell::new(1));
```


與 `lazy_static!` 不同，`Lazy` 可用於區域變數：

```rust
use std::cell::LazyCell;

fn main() {
    let ctx = vec![1, 2, 3];
    let thunk = LazyCell::new(|| {
        ctx.iter().sum::<i32>()
    });
    assert_eq!(*thunk, 6);
}
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

提議的 API 直接複製自 [`once_cell`] crate。

總共而言，本 RFC 提議新增四個型別：

* `std::cell::OnceCell`、`std::cell::LazyCell`
* `std::sync::OnceLock`、`std::sync::LazyLock`

`OnceCell` 和 `OnceLock` 是重要的基礎原語。`LazyCell` 和 `LazyLock` 可以與 `OnceCell` 分開穩定化，或選擇性地完全不納入標準函式庫。然而，由於它們為常見的靜態惰性值使用場景提供了顯著更好的人體工學，值得同步開發。

非執行緒安全版本透過儲存一個 `UnsafeCell<Option<T>>` 來實作：

```rust
pub struct OnceCell<T> {
    // Invariant: written to at most once.
    inner: UnsafeCell<Option<T>>,
}
```

實作大致上是直觀的。唯一棘手的地方在於必須明確禁止重入初始化。也就是說，以下程式會 panic：

```rust
let x: OnceCell<Box<i32>> = OnceCell::new();
let dangling_ref: Cell<Option<&i32>> = Cell::new(None);
x.get_or_init(|| {
    let r = x.get_or_init(|| Box::new(92));
    dangling_ref.set(Some(r));
    Box::new(62)
});
println!("would be use after free: {:?}", dangling_ref.get().unwrap());
```

非執行緒安全版本也可以加入 `core`。

執行緒安全變體的實作類似於 `std::sync::Once`。至關重要的是，它支援阻塞：如果多個執行緒同時呼叫 `get_or_init`，只有一個能執行閉包，而其他所有執行緒都會阻塞。因此，`std::sync::OnceLock` 的大部分 API 無法在 `core` 中提供。在 `sync` 的情況下，可靠地對重入初始化觸發 panic 並非易事。因此，實作將直接死鎖，並附帶說明未來可能將死鎖提升為 panic。

## 缺點
[drawbacks]: #drawbacks

* 這是對標準函式庫的中等規模新增，有可能我們會做錯某些事。這可以透過分階段穩定化（特別是 `LazyCell` 便利型別是可選的）以及 API 已透過 `once_cell` crate 在 crates.io 生態系統中經過測試來緩解。

* `LazyCell` 型別的設計使用預設型別參數作為缺少靜態值型別推導的權宜之計。

* 我們對非同步和同步型別使用相同的名稱，這可能會造成混淆。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為何不以 `LazyCell` 作為基礎原語？

乍看之下，我們似乎不需要 `OnceCell`，只需提供 `LazyCell` 即可。`LazyCell` 的關鍵缺點在於，並非總是能在建立時提供閉包。

這對於惰性欄位很重要：

```rust
struct Ctx {
    config_path: PathBuf,
    config: Lazy<String, ???>,
}

impl Ctx {
    pub fn new(config_path: PathBuf) -> Ctx {
        Ctx {
            config_path,
            config: Lazy::new(|| {
                // We would like to write something like
                // `fs::read_to_string(&self.config_path)`
                // here, but we can't have access to `self`
                ???
            })
        }
    }
}
```

或者對於以參數初始化的單例模式：

```rust
use std::{env, io, sync::OnceCell};

#[derive(Debug)]
pub struct Logger { ... }

static INSTANCE: OnceCell<Logger> = OnceCell::new();
impl Logger {
    pub fn global() -> &'static Logger {
        INSTANCE.get().expect("logger is not initialized")
    }
    fn from_cli(args: env::Args) -> Result<Logger, std::io::Error> { ... }
}

fn main() {
    let logger = Logger::from_cli(env::args()).unwrap();

    // Note how we use locally-created value for initialization.
    INSTANCE.set(logger).unwrap();

    // use `Logger::global()` from now on
}
```

### 為何以 `OnceCell` 作為基礎原語？

可以想像一個比 `OnceCell` 稍微更通用的型別：

```rust
struct OnceFlipCell<U, V> { ... }

impl<U, V> OnceFlipCell<U, V> {
    const fn new(initial_value: U) -> OnceFlipCell<U, V>;

    fn get_or_init<F: FnOnce(U) -> V>(&self, f: F) -> &V;
}

type OnceCell<T> = OnceFlipCell<(), T>;
```

也就是說，我們可以在 cell 中儲存一些初始狀態，並在初始化時消耗它。實際上，這種靈活性似乎很少被需要。即使我們新增了類似 `OnceFlipCell` 的型別，擁有一個專用的 `OnceCell`（*可以*基於 `OnceFlipCell` 實作）型別仍能簡化常見的使用場景。

### `set` 的變體

本 RFC 提議 `set` 方法的「顯而易見」簽名：

```rust
fn set(&self, value: T) -> Result<(), T>;
```

然而請注意，`set` 建立了 cell 已初始化的不變量，因此更精確的簽名會是

```rust
fn set(&self, value: T) -> (&T, Option<T>);
```

為了能夠回傳參考，`set` 可能需要阻塞執行緒。例如，如果兩個執行緒同時呼叫 `set`，其中一個需要阻塞，等待另一個將值移入 cell。可以提供一個非阻塞的 `set` 替代方案：

```rust
fn try_set(&self, value: T) -> Result<&T, (Option<&T>, T)>
```

也就是說，如果值設定成功，則回傳一個參考。否則，cell 要麼已完全初始化（同樣回傳一個參考），要麼正在初始化中（尚無有效參考）。

### 對 `no_std` 的支援

本 RFC 提議將 `cell::OnceCell` 和 `cell::LazyCell` 加入 `core`，同時保持 `sync::OnceLock` 和 `sync::LazyLock` 僅限 `std`。然而，有一部分 `OnceLock` 可以在 `core` 中提供：

```rust
impl<T> OnceCell<T> {
    const fn new() -> OnceCell<T>;
    fn get(&self) -> Option<&T>;
    fn try_set(&self, value: T) -> Result<&T, (Option<&T>, T)>
}
```

這是可行的，因為雖然 `OnceCell` 的完整 API 需要阻塞，但其內部狀態可以用單一的 `AtomicUsize` 實作，所以 `core` 部分不需要知道阻塞機制。目前不確定此 API 是否會有顯著的用途。特別是，非阻塞 `set` 的保證相當薄弱，不足以實作 `Lazy` 包裝器。

雖然在 `#[no_std]` 中可以透過自旋鎖實作阻塞，但我們明確選擇不這樣做。自旋鎖是一種銳利的工具，只應在特定情況下使用（即當你完全控制執行緒排程時）。`#[no_std]` 程式碼可能會出現在具有搶占式排程的使用者空間應用程式中，而無上限的自旋鎖在此情境下是不恰當的。

基於自旋鎖的 `OnceCell` 實作可在 crates.io 的 [`conquer-once`] crate 中取得。

### 中毒機制

由於 cell 可以是空的或已完全初始化，提議的 API 不使用中毒機制。如果初始化函式 panic，cell 保持未初始化狀態。另一種方案是加入中毒機制，使所有後續的 `get` 呼叫都會 panic。

同樣地，因為 `OnceCell` 提供強例外安全保證，它實作了 `UnwindSafe`：

```rust
impl<T: UnwindSafe>                    UnwindSafe for OnceCell<T> {}
impl<T: UnwindSafe + RefUnwindSafe> RefUnwindSafe for OnceCell<T> {}
```

### `Lazy` 的預設型別參數

`Lazy` 以預設型別參數定義。

```rust
pub struct Lazy<T, F = fn() -> T> { ... }
```

這對於在靜態上下文中方便使用 `Lazy` 很重要。如果沒有此預設值，使用者必須將 `T` 型別寫兩次：

```rust
static GLOBAL_DATA: Lazy<Mutex<HashMap<i32, String>>, fn() -> Mutex<HashMap<i32, String>>
    = Lazy::new(|| ... );
```

如果我們允許靜態值中的型別推導，這可以縮短為

```rust
static GLOBAL_DATA: Lazy<Mutex<HashMap<i32, String>>, _>
    = Lazy::new(|| ... );
```

使用函式指標型別有兩個缺點：

* 函式指標不是零大小型別（ZST），所以每個靜態惰性值會浪費一個指標大小的空間。惰性區域變數通常依賴型別推導，會使用更具體的閉包型別。
* 為區域惰性值指定型別可能很棘手：`let x: Lazy<i32> = Lazy::new(|| closed_over_var)` 會產生型別錯誤，正確語法是 `let x: Lazy<i32, _> = Lazy::new(|| closed_over_var)`。

### 僅提供執行緒安全版本

可以只加入 `sync` 版本的型別，因為它們最為實用。然而，這會違背零成本抽象的精神。此外，非執行緒安全版本是取代 `thread_local!` 巨集而不施加同步開銷所必需的。

### 同步保證

理論上，`get` 操作可以指定兩種不同的同步保證：release/acquire 或 release/consume。它們在處理副作用方面有所不同。如果執行緒 **A** 執行 `get_or_init(f)`，而執行緒 **B** 執行 `get` 並觀察到值，release/acquire 保證 **B** 也能觀察到 `f` 的副作用。

以下程式可以觀察到差異：

```rust
static FLAG: AtomicBool = AtomicBool::new(false);
static CELL: OnceCell<()> = OnceCell::new();

// thread1
CELL.get_or_init(|| FLAG.store(true, Relaxed));

// thread2
if CELL.get().is_some() {
  assert!(FLAG.load(Relaxed))
}
```

在 release/acquire 下，assert 永遠不會觸發。在 release/consume 下，它可能會觸發。

Release/consume 在弱記憶體模型架構上可能有更高效的實作。然而，`consume` 排序目前的情況並不明朗：

* [沒人確切知道它實際上代表什麼](http://www.open-std.org/jtc1/sc22/wg21/docs/papers/2016/p0371r0.html)，
* [但人們在實務中依賴它來獲得效能](https://docs.rs/crossbeam-utils/0.7.0/crossbeam_utils/atomic/trait.AtomicConsume.html#tymethod.load_consume)。

鑑於 `consume` 排序的成本與其微小收益相比，本 crate 提議指定並實作 `acquire/release` 排序。如果 Rust 未來在 `std::sync::atomic::Ordering` 中加入 `consume/release` 選項，可以考慮新增接受 `Ordering` 的 API 方法。

## 先前技術
[prior-art]: #prior-art

此處主要的先前技術是 [`once_cell`] 函式庫，它本身借鑑了多個來源：

* [double-checked-cell](https://crates.io/crates/double-checked-cell)
* [lazy-init](https://crates.io/crates/lazy-init)
* [lazycell](https://crates.io/crates/lazycell)
* [mitochondria](https://crates.io/crates/mitochondria)
* [lazy_static](https://crates.io/crates/lazy_static)

許多語言提供函式庫定義的惰性值，例如 [Kotlin](https://kotlinlang.org/api/latest/jvm/stdlib/kotlin/lazy.html#kotlin$lazy(kotlin.Function0((kotlin.lazy.T))))。通常，惰性值只是閉包的包裝器。這種設計在 Rust 中並不總是可行，因為對 `self` 的閉包捕獲會與借用檢查器衝突，我們需要一個更基礎的 `OnceCell` 型別。

## 未解決問題
[unresolved-questions]: #unresolved-questions

- 這些型別最佳的命名/放置位置是什麼？
- 方法最佳的命名方案是什麼？是 `get_or_try_init` 還是 `try_insert_with`？
- `F = fn() -> T` 的技巧是否值得？
- 我們應該選擇哪種同步保證？

## 未來可能性
[future-possibilities]: #future-possibilities

* 一旦 `#[thread_local]` 屬性穩定後，`cell::Lazy` 可作為 `std::thread_local!` 巨集的替代品。
* 在常數中支援型別推導可能讓我們得以移除 `Lazy` 的預設型別參數。

[`lazy_static`]: https://crates.io/crates/lazy_static
[`lazycell`]: https://crates.io/crates/lazycell
[`once_cell`]: https://crates.io/crates/once_cell
[`conquer-once`]: https://github.com/oliver-giersch/conquer-once
