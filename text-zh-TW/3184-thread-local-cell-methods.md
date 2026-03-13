> 本文為 [RFC 3184](https://rust-lang.github.io/rfcs/3184-thread-local-cell-methods.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: thread_local_cell_methods
- Start Date: 2021-10-17
- RFC PR: [rust-lang/rfcs#3184](https://github.com/rust-lang/rfcs/pull/3184)
- Rust Issue: [rust-lang/rust#92122](https://github.com/rust-lang/rust/issues/92122)

## 摘要
[summary]: #summary

為 `LocalKey<Cell<T>>` 和 `LocalKey<RefCell<T>>` 的 `LocalKey` 新增方法，使執行緒區域 cell 更易於使用。

## 動機
[motivation]: #motivation

幾乎所有實際使用 `thread_local! {}` 的場景都涉及 `Cell` 或 `RefCell`。
由於必須使用 `.with(|_| ..)`，從 `thread_local! {}` 宣告取得的 `LocalKey` 用起來十分冗長。
（背景說明：`.with()` 是必要的，因為執行緒區域值不存在正確的生命週期。
此方法確保所有借用在執行緒結束前結束。）

```rust
thread_local! {
    static THINGS: RefCell<Vec<i32>> = RefCell::new(Vec::new());
}

fn f() {
    THINGS.with(|things| things.borrow_mut().push(1));

    // ...

    THINGS.with(|things| {
        let things = things.borrow();
        println!("{:?}", things);
    });
}
```

此外，透過 `.with()` 對執行緒區域 cell 使用 `.set()` 會導致不必要的初始化，
因為 `.with` 會觸發惰性初始化，即使 `.set()` 會在之後直接覆寫該值：

```rust
thread_local! {
    static ID: Cell<usize> = Cell::new(generate_id());
}

fn f() {
    ID.with(|id| id.set(1)); // Ends up calling generate_id() the first time, while ignoring its result.

    // ...
}
```

## 提議新增的內容

我們為 `LocalKey<Cell<T>>` 和 `LocalKey<RefCell<T>>` 新增 `.set()`、`.get()`\*、`.take()` 和 `.replace()`，使其可以直接使用而無需透過 `.with()`：

（\* `.get()` 僅適用於 `Cell`，不適用於 `RefCell`。）

```rust
thread_local! {
    static THINGS: RefCell<Vec<i32>> = RefCell::new(Vec::new());
}

fn f() {
    THINGS.set(vec![1, 2, 3]);

    // ...

    let v: Vec<i32> = THINGS.take();
}
```

對於 `.set()`，這會*跳過初始化表達式*：

```rust
thread_local! {
    static ID: Cell<usize> = panic!("This thread doesn't have an ID yet!");
}

fn f() {
    // ID.with(|id| ..) at this point would panic.

    ID.set(123); // This does *not* result in a panic.
}
```

此外，我們為 `LocalKey<RefCell<T>>` 新增 `.with_ref` 和 `.with_mut`，以便同時執行 `.with()` 和 `.borrow()` 或 `.borrow_mut()`：

```rust
thread_local! {
    static THINGS: RefCell<Vec<i32>> = RefCell::new(Vec::new());
}

fn f() {
    THINGS.with_mut(|v| v.push(1));

    // ...

    let len = THINGS.with_ref(|v| v.len());
}
```

## 提議新增內容的完整參考

```rust
impl<T: 'static> LocalKey<Cell<T>> {
    /// Sets or initializes the contained value.
    ///
    /// Unlike the other methods, this will *not* run the lazy initializer of
    /// the thread local. Instead, it will be directly initialized with the
    /// given value if it wasn't initialized yet.
    ///
    /// # Panics
    ///
    /// Panics if the key currently has its destructor running,
    /// and it **may** panic if the destructor has previously been run for this thread.
    ///
    /// # Examples
    ///
    /// ```
    /// use std::cell::Cell;
    ///
    /// thread_local! {
    ///     static X: Cell<i32> = panic!("!");
    /// }
    ///
    /// // Calling X.get() here would result in a panic.
    ///
    /// X.set(123); // But X.set() is fine, as it skips the initializer above.
    ///
    /// assert_eq!(X.get(), 123);
    /// ```
    pub fn set(&'static self, value: T);

    /// Returns a copy of the contained value.
    ///
    /// This will lazily initialize the value if this thread has not referenced
    /// this key yet.
    ///
    /// # Panics
    ///
    /// Panics if the key currently has its destructor running,
    /// and it **may** panic if the destructor has previously been run for this thread.
    ///
    /// # Examples
    ///
    /// ```
    /// use std::cell::Cell;
    ///
    /// thread_local! {
    ///     static X: Cell<i32> = Cell::new(1);
    /// }
    ///
    /// assert_eq!(X.get(), 1);
    /// ```
    pub fn get(&'static self) -> T where T: Copy;

    /// Takes the contained value, leaving `Default::default()` in its place.
    ///
    /// This will lazily initialize the value if this thread has not referenced
    /// this key yet.
    ///
    /// # Panics
    ///
    /// Panics if the key currently has its destructor running,
    /// and it **may** panic if the destructor has previously been run for this thread.
    ///
    /// # Examples
    ///
    /// ```
    /// use std::cell::Cell;
    ///
    /// thread_local! {
    ///     static X: Cell<Option<i32>> = Cell::new(Some(1));
    /// }
    ///
    /// assert_eq!(X.take(), Some(1));
    /// assert_eq!(X.take(), None);
    /// ```
    pub fn take(&'static self) -> T where T: Default;

    /// Replaces the contained value, returning the old value.
    ///
    /// This will lazily initialize the value if this thread has not referenced
    /// this key yet.
    ///
    /// # Panics
    ///
    /// Panics if the key currently has its destructor running,
    /// and it **may** panic if the destructor has previously been run for this thread.
    ///
    /// # Examples
    ///
    /// ```
    /// use std::cell::Cell;
    ///
    /// thread_local! {
    ///     static X: Cell<i32> = Cell::new(1);
    /// }
    ///
    /// assert_eq!(X.replace(2), 1);
    /// assert_eq!(X.replace(3), 2);
    /// ```
    pub fn replace(&'static self, value: T) -> T;
}
```

```rust
impl<T: 'static> LocalKey<RefCell<T>> {
    /// Acquires a reference to the contained value.
    ///
    /// This will lazily initialize the value if this thread has not referenced
    /// this key yet.
    ///
    /// # Panics
    ///
    /// Panics if the value is currently borrowed.
    ///
    /// Panics if the key currently has its destructor running,
    /// and it **may** panic if the destructor has previously been run for this thread.
    ///
    /// # Example
    ///
    /// ```
    /// use std::cell::RefCell;
    ///
    /// thread_local! {
    ///     static X: RefCell<Vec<i32>> = RefCell::new(Vec::new());
    /// }
    ///
    /// X.with_ref(|v| assert!(v.is_empty()));
    /// ```
    pub fn with_ref<F, R>(&'static self, f: F) -> R where F: FnOnce(&T) -> R;

    /// Acquires a mutable reference to the contained value.
    ///
    /// This will lazily initialize the value if this thread has not referenced
    /// this key yet.
    ///
    /// # Panics
    ///
    /// Panics if the value is currently borrowed.
    ///
    /// Panics if the key currently has its destructor running,
    /// and it **may** panic if the destructor has previously been run for this thread.
    ///
    /// # Example
    ///
    /// ```
    /// use std::cell::RefCell;
    ///
    /// thread_local! {
    ///     static X: RefCell<Vec<i32>> = RefCell::new(Vec::new());
    /// }
    ///
    /// X.with_mut(|v| v.push(1));
    ///
    /// X.with_ref(|v| assert_eq!(*v, vec![1]));
    /// ```
    pub fn with_mut<F, R>(&'static self, f: F) -> R where F: FnOnce(&mut T) -> R;

    /// Sets or initializes the contained value.
    ///
    /// Unlike the other methods, this will *not* run the lazy initializer of
    /// the thread local. Instead, it will be directly initialized with the
    /// given value if it wasn't initialized yet.
    ///
    /// # Panics
    ///
    /// Panics if the key currently has its destructor running,
    /// and it **may** panic if the destructor has previously been run for this thread.
    ///
    /// # Examples
    ///
    /// ```
    /// use std::cell::RefCell;
    ///
    /// thread_local! {
    ///     static X: RefCell<Vec<i32>> = panic!("!");
    /// }
    ///
    /// // Calling X.with() here would result in a panic.
    ///
    /// X.set(vec![1, 2, 3]); // But X.set() is fine, as it skips the initializer above.
    ///
    /// X.with_ref(|v| assert_eq!(*v, vec![1, 2, 3]));
    /// ```
    pub fn set(&'static self, value: T);

    /// Takes the contained value, leaving `Default::default()` in its place.
    ///
    /// This will lazily initialize the value if this thread has not referenced
    /// this key yet.
    ///
    /// # Panics
    ///
    /// Panics if the value is currently borrowed.
    ///
    /// Panics if the key currently has its destructor running,
    /// and it **may** panic if the destructor has previously been run for this thread.
    ///
    /// # Examples
    ///
    /// ```
    /// use std::cell::RefCell;
    ///
    /// thread_local! {
    ///     static X: RefCell<Vec<i32>> = RefCell::new(Vec::new());
    /// }
    ///
    /// X.with_mut(|v| v.push(1));
    ///
    /// let a = X.take();
    ///
    /// assert_eq!(a, vec![1]);
    ///
    /// X.with_ref(|v| assert!(v.is_empty()));
    /// ```
    pub fn take(&'static self) -> T where T: Default;

    /// Replaces the contained value, returning the old value.
    ///
    /// # Panics
    ///
    /// Panics if the value is currently borrowed.
    ///
    /// Panics if the key currently has its destructor running,
    /// and it **may** panic if the destructor has previously been run for this thread.
    ///
    /// # Examples
    ///
    /// ```
    /// use std::cell::RefCell;
    ///
    /// thread_local! {
    ///     static X: RefCell<Vec<i32>> = RefCell::new(Vec::new());
    /// }
    ///
    /// let prev = X.replace(vec![1, 2, 3]);
    /// assert!(prev.is_empty());
    ///
    /// X.with_ref(|v| assert_eq!(*v, vec![1, 2, 3]));
    /// ```
    pub fn replace(&'static self, value: T) -> T;
}
```

## 缺點
[drawbacks]: #drawbacks

- 我們將無法再在 `LocalKey<T>` 上使用 `set`、`get` 等方法名稱（如果 `T` 可以包含 `Cell` 或 `RefCell`）。

- 這可能會鼓勵在某些平台上效率較低的程式碼。
  單一的 `THREAD_LOCAL.with(|x| ..)` 比使用多個 `.set()` 和 `.get()`（等）更有效率，
  因為每次都需要查找執行緒區域位址，而這在所有平台上都不是免費的。

## 替代方案

使執行緒區域 cell 更易於使用的替代方案：

- 什麼都不做，繼續將所有東西包裝在 `.with(|x| ..)` 中。

- 以某種方式發明並實作 `'thread` 或 `'caller` 生命週期，消除對 `.with(|x| ..)` 的需求。

- 新增 `THREAD_LOCAL.borrow()` 和 `THREAD_LOCAL.borrow_mut()`，就像 `RefCell` 一樣。

  這不會是健全的（sound）。
  使用者可以將回傳的代理物件移動到一個生命週期比此執行緒區域更長的執行緒區域中。
  （或者直接 `Box::leak()` 它。）

避免初始化器的替代方案：

- 新增一個 `LocalKey<T>::try_initialize` 方法。

  - 這在實作上會更複雜一些。
    （`LocalKey` 只包含一個指向執行緒區域位址取得函式的函式指標，這通常會被優化掉。
    這與泛型化初始化函式不太相容。）

  - 具有 `const` 初始化器的執行緒區域（目前不穩定，但可能很快會穩定化）沒有「未初始化」的概念，也不會執行任何惰性初始化。
    對於 `LocalKey<Cell<T>>` 的 `.set()`，這沒有差別，因為覆寫 const 初始化的值具有相同的效果。
    然而，對於泛型的 `LocalKey<T>`，我們無法在沒有內部可變性的情況下允許修改，
    這意味著我們可以允許初始化（如 `.try_initialize()`），
    但不能允許之後的修改（如 `.set()`）。
    由於 const 初始化的執行緒區域不知道其值是否已被觀察，
    我們除了讓 `.try_initialize()` 始終失敗或 panic 之外別無他法。

  - 即使這個函式存在，有一個簡單的 `THREAD_LOCAL.set(..)` 仍然是很好的。

## 先前技術
[prior-art]: #prior-art

- [`scoped-tls`](https://docs.rs/scoped-tls/1.0.0/scoped_tls/struct.ScopedKey.html)
  提供「有作用域的執行緒區域」，必須在使用前 `.set()`。（否則會 panic。）

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 我們是否應該使用 `with_borrow` 和 `with_borrow_mut` 這些名稱來取代 `with_ref` 和 `with_mut`，以匹配 `RefCell` 的方法名稱？
- 我們是否也需要為 `UnsafeCell` 做些什麼？也許 `LocalKey<UnsafeCell<T>>::get()` 來取得 `*mut T`，就像 `UnsafeCell<T>::get()` 一樣。
- 是否有其他常用作執行緒區域的型別，我們應該為其做類似的事情？
- `.set` 是否應該跳過初始化器？我們應該在穩定化時再次考慮這個問題，並且應該留意是否有人回報相關疑慮（特別是如果它導致了語義上的非預期行為）。
