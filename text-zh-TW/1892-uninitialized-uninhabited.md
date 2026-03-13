> 本文為 [RFC 1892](https://rust-lang.github.io/rfcs/1892-uninitialized-uninhabited.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `uninitialized_uninhabited`
- Start Date: 2017-02-09
- RFC PR: [rust-lang/rfcs#1892](https://github.com/rust-lang/rfcs/pull/1892)
- Rust Issue: [rust-lang/rust#53491](https://github.com/rust-lang/rust/issues/53491)

## 摘要
[summary]: #summary

棄用 `mem::uninitialized::<T>` 和 `mem::zeroed::<T>`，並以 `MaybeUninit<T>` 型別取代，以更安全且更有原則地處理未初始化資料。

## 動機
[motivation]: #motivation

`uninitialized` 的問題集中在它與無法居住型別（uninhabited types）的使用，以及它與 Rust 型別佈局不變量的互動上。「未初始化資料」的概念在與 `!` 或 `Void` 等型別接觸時極具問題。

對於任何給定的型別，可能存在有效和無效的位元表示。例如，型別 `u8` 由單一位元組組成，且所有可能的位元組都可以合理地解讀為 `u8` 型別的值。相比之下，`bool` 同樣由單一位元組組成，但並非所有位元組都代表一個 `bool`：位元向量 `[00000000]`（`false`）和 `[00000001]`（`true`）是有效的 `bool`，而 `[00101010]` 則不是。進一步對比，型別 `!` 完全沒有有效的位元表示。即使它被視為零大小型別，空位元向量 `[]` 也不是有效的表示，且無法解讀為 `!`。

由於 `bool` 同時擁有有效和無效的位元表示，一個未初始化的 `bool` 在被檢查之前無法確定是否無效。此時，如果它是無效的，編譯器可以自由地觸發未定義行為。相比之下，一個未初始化的 `!` 只可能是無效的。無需檢查這樣的值，編譯器就能假設當這樣的值在作用域中時，它正運作在一個不可能的狀態下。這就是使用 `!` 作為回傳型別來表示發散函式的邏輯基礎。如果我們呼叫一個回傳 `bool` 的函式，我們無法假設回傳值是無效的，必須處理函式回傳的可能性。然而，如果一個函式呼叫回傳 `!`，我們知道該函式不可能合理地回傳。因此，我們可以將呼叫之後的所有程式碼視為死碼，並將函式*確實*回傳的情境歸類為未定義行為。

那麼問題在於，當 `T = !` 時，`uninitialized::<T>()` 該怎麼辦？`uninitialized::<T>` 對於無法居住的 `T` 是無意義的，而當 `T = !` 時，即使「型別為 `!` 的值」從未被讀取，也會立即產生未定義行為。畢竟，`uninitialized::<!>` 的型別簽名就是一個發散函式：

```rust
fn mem::uninitialized::<!>() -> !
```

然而呼叫這個函式並不會發散！它只是破壞一切，然後把你的衣物吃掉。

這個問題在 `!` 上最為突出，但也適用於其他對可攜帶值有限制的型別。例如，`Some(mem::uninitialized::<bool>()).is_none()` 實際上可能回傳 `true`，因為未初始化的記憶體可能違反 `bool` 永遠是 `[00000000]` 或 `[00000001]` 的不變量——而 Rust 在進行 enum 佈局時依賴這個不變量。所以，`mem::uninitialized::<bool>()` 就像 `mem::uninitialized::<!>()` 一樣，是瞬間的未定義行為。這也影響 `mem::zeroed`，例如考慮全 `0` 位元模式無效的型別，像是參考：`mem::zeroed::<&'static i32>()` 就是瞬間的未定義行為。

### 在型別中追蹤未初始化狀態

表示未初始化資料的另一種方式是透過 union 型別：

```rust
union MaybeUninit<T> {
    uninit: (),
    value: T,
}
```

我們可以建立一個以 `uninit: ()` 初始化的 `MaybeUninit`，而不是建立一個「未初始化的值」。然後，一旦我們確認 union 中的值是有效的，就可以用 `my_uninit.value` 取出它。這是處理未初始化資料的更好方式，因為它不涉及欺騙型別系統並假裝我們擁有一個實際上不存在的值。它也更好地表示了實際發生的事情：當我們使用 `uninitialized::<T>` 時，我們從未*真正*擁有一個型別為 `T` 的值，我們擁有的是一塊記憶體，其中包含一個值（`value: T`）或什麼都沒有（`uninit: ()`），而由程式設計師負責追蹤我們處於哪種狀態。注意，對於任何 `T`，建立 `MaybeUninit<T>` 都是安全的！只有在存取 `my_uninit.value` 時，我們才需要小心確保它已被正確初始化。

要了解如何用它取代 `uninitialized` 並在過程中修正 bug，請考慮以下程式碼：

```rust
fn catch_an_unwind<T, F: FnOnce() -> T>(f: F) -> Option<T> {
    let mut foo = unsafe {
        mem::uninitialized::<T>()
    };
    let mut foo_ref = &mut foo as *mut T;

    match std::panic::catch_unwind(|| {
        let val = f();
        unsafe {
            ptr::write(foo_ref, val);
        }
    }) {
        Ok(()) => Some(foo);
        Err(_) => None
    }
}
```

乍看之下，這段程式碼可能看起來是安全的。但問題在於，當我們到達 `let mut foo_ref` 時，我們已經聲稱擁有一個型別為 `T` 的值。但我們並沒有，而且對於 `T = !` 來說這是不可能的。因此，如果這個函式以一個發散的回呼函式被呼叫，它甚至在到達 `catch_unwind` 之前就會觸發未定義行為。

我們可以改用 `MaybeUninit` 來修正這個問題：

```rust
fn catch_an_unwind<T, F: FnOnce() -> T>(f: F) -> Option<T> {
    let mut foo: MaybeUninit<T> = MaybeUninit {
        uninit: (),
    };
    let mut foo_ref = &mut foo as *mut MaybeUninit<T>;

    match std::panic::catch_unwind(|| {
        let val = f();
        unsafe {
            ptr::write(&mut (*foo_ref).value, val);
        }
    }) {
        Ok(()) => {
            unsafe {
                Some(foo.value)
            }
        },
        Err(_) => None
    }
}
```

注意差異：我們將 unsafe 區塊移到了程式碼中實際不安全的部分——我們必須向編譯器斷言我們擁有一個有效值的地方。而且我們只在確實知道擁有一個型別為 `T` 的值時，才告訴編譯器我們有這個值。因此，這對於任何 `T` 都可以使用，包括 `!`。如果回呼函式發散，那麼就不可能到達 `unsafe` 區塊並嘗試讀取不存在的值。

鑒於使用 `uninitialized` 的程式碼很容易隱藏這類 bug，且存在更好的替代方案，本 RFC 提議棄用 `uninitialized` 並將 `MaybeUninit` 型別引入標準函式庫作為替代。

## 詳細設計
[design]: #detailed-design

將上述 `MaybeUninit` 型別加入標準函式庫：

```rust
pub union MaybeUninit<T> {
    uninit: (),
    value: ManuallyDrop<T>,
}
```

該型別應至少具有以下介面（[Playground 連結](https://play.rust-lang.org/?gist=81f5ab9a7e7107c9583de21382ef4333&version=nightly&mode=debug&edition=2015)）：

```rust
impl<T> MaybeUninit<T> {
    /// Create a new `MaybeUninit` in an uninitialized state.
    ///
    /// Note that dropping a `MaybeUninit` will never call `T`'s drop code.
    /// It is your responsibility to make sure `T` gets dropped if it got initialized.
    pub fn uninitialized() -> MaybeUninit<T> {
        MaybeUninit {
            uninit: (),
        }
    }

    /// Create a new `MaybeUninit` in an uninitialized state, with the memory being
    /// filled with `0` bytes.  It depends on `T` whether that already makes for
    /// proper initialization. For example, `MaybeUninit<usize>::zeroed()` is initialized,
    /// but `MaybeUninit<&'static i32>::zeroed()` is not because references must not
    /// be null.
    ///
    /// Note that dropping a `MaybeUninit` will never call `T`'s drop code.
    /// It is your responsibility to make sure `T` gets dropped if it got initialized.
    pub fn zeroed() -> MaybeUninit<T> {
        let mut u = MaybeUninit::<T>::uninitialized();
        unsafe { u.as_mut_ptr().write_bytes(0u8, 1); }
        u
    }

    /// Set the value of the `MaybeUninit`. The overwrites any previous value without dropping it.
    pub fn set(&mut self, val: T) {
        unsafe {
            self.value = ManuallyDrop::new(val);
        }
    }

    /// Extract the value from the `MaybeUninit` container.  This is a great way
    /// to ensure that the data will get dropped, because the resulting `T` is
    /// subject to the usual drop handling.
    ///
    /// # Unsafety
    ///
    /// It is up to the caller to guarantee that the `MaybeUninit` really is in an initialized
    /// state, otherwise this will immediately cause undefined behavior.
    pub unsafe fn into_inner(self) -> T {
        std::ptr::read(&*self.value)
    }

    /// Get a reference to the contained value.
    ///
    /// # Unsafety
    ///
    /// It is up to the caller to guarantee that the `MaybeUninit` really is in an initialized
    /// state, otherwise this will immediately cause undefined behavior.
    pub unsafe fn get_ref(&self) -> &T {
        &*self.value
    }

    /// Get a mutable reference to the contained value.
    ///
    /// # Unsafety
    ///
    /// It is up to the caller to guarantee that the `MaybeUninit` really is in an initialized
    /// state, otherwise this will immediately cause undefined behavior.
    pub unsafe fn get_mut(&mut self) -> &mut T {
        &mut *self.value
    }

    /// Get a pointer to the contained value. Reading from this pointer will be undefined
    /// behavior unless the `MaybeUninit` is initialized.
    pub fn as_ptr(&self) -> *const T {
        unsafe { &*self.value as *const T }
    }

    /// Get a mutable pointer to the contained value. Reading from this pointer will be undefined
    /// behavior unless the `MaybeUninit` is initialized.
    pub fn as_mut_ptr(&mut self) -> *mut T {
        unsafe { &mut *self.value as *mut T }
    }
}
```

棄用 `uninitialized`，並附上指向 `MaybeUninit` 型別的棄用訊息。使得在空型別上呼叫 `uninitialized` 會觸發執行時期 panic，並同時印出棄用訊息。

## 如何教授此功能
[how-we-teach-this]: #how-we-teach-this

正確處理未初始化資料是一個進階主題，應該交由《The Rustonomicon》來說明。其中應有一個段落介紹 `MaybeUninit` 型別。

`uninitialized` 的文件應該說明這些變更的動機，並引導使用者到 `MaybeUninit` 型別。

## 缺點
[drawbacks]: #drawbacks

由於很多人正在使用 `uninitialized`，這將是一個相當大的破壞性變更。然而，這些程式碼中很多可能已經包含微妙的 bug。

## 替代方案
[alternatives]: #alternatives

* 不做這件事。
* 僅讓 `uninitialized::<!>` panic（使 `!` 的行為與所有其他型別出乎意料地不一致）。
* 為有居住者的型別引入一個 `Inhabited` auto-trait，並將其作為 `uninitialized` 型別參數的約束。
* 透過使 `uninitialized` 像今天的 `transmute` 一樣運作——在 trait 系統之外強制對其型別參數施加限制——來禁止在無法居住型別上使用 `uninitialized`。

## 未解決的問題
[unresolved]: #unresolved-questions

目前沒有已知的問題。

## 未來方向

理想情況下，Rust 的型別系統應有一種靜態地談論初始化狀態的方式。過去曾有關於新指標型別的提案，能夠安全地處理未初始化資料。我們應該認真考慮推進這些提案之一。
