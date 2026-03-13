> 本文為 [RFC 1649](https://rust-lang.github.io/rfcs/1649-atomic-access.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：atomic_access
- 開始日期：2016-06-15
- RFC PR：[rust-lang/rfcs#1649](https://github.com/rust-lang/rfcs/pull/1649)
- Rust Issue：[rust-lang/rust#35603](https://github.com/rust-lang/rust/issues/35603)

## 摘要
[summary]: #summary

本 RFC 為原子型別新增以下方法：

```rust
impl AtomicT {
    fn get_mut(&mut self) -> &mut T;
    fn into_inner(self) -> T;
}
```

同時規定 `AtomicT` 型別的記憶體佈局永遠與底層的 `T` 型別相同。例如，`AtomicI32` 保證可以與 `i32` 互相轉換（transmute）。

## 動機
[motivation]: #motivation

### `get_mut` 與 `into_inner`

這些方法在沒有其他執行緒存取原子物件時，可以直接存取其內部值。可變參考和移動語義保證了不會存在其他有效的參考指向該原子物件。

普通的載入/儲存與 `load(Relaxed)` 或 `store(Relaxed)` 不同，因為它的同步保證更弱，這意味著編譯器可以產生更高效的程式碼。特別是，LLVM 目前將所有原子操作（即使是 relaxed 的）視為 volatile 操作，這表示它不會對這些操作進行任何最佳化。例如，即使載入結果在任何地方都未被使用，它也不會消除 `load(Relaxed)`。

`get_mut` 預計在 `Drop` 實作中特別有用，因為你有一個 `&mut self` 且需要讀取原子的值。`into_inner` 在功能上與 `get_mut` 有部分重疊，但它允許在不需要原子物件為可變的情況下提取值。這些方法與 `Mutex::get_mut` 和 `Mutex::into_inner` 相對應。

### 原子型別佈局

佈局保證主要用於 FFI，其中非原子型別的變數需要以原子方式修改。最常見的例子是 Linux 的 `futex` 系統呼叫，它接受一個 `int*` 參數，指向一個由使用者空間和核心雙方原子修改的整數。

到目前為止，呼叫 `futex` 系統呼叫的 Rust 程式碼只是簡單地將原子物件的位址直接傳遞給系統呼叫。然而，這假設了原子型別與底層整數型別具有相同的佈局，而這在目前的文件中並未保證。

這也允許透過轉型指標來進行反向操作：它允許 Rust 程式碼原子地修改一個未被宣告為原子型別的值。這在處理與 C 函式庫管理的執行緒共享的 FFI 結構體時非常有用。另一個例子是原子地修改與另一個行程共享的記憶體映射檔案中的值。

## 詳細設計
[design]: #detailed-design

這些函式的實際實作大多是瑣碎的，因為它們基於 `UnsafeCell::get`。

現有的原子型別實作已經與底層型別具有相同的佈局（包括 `AtomicBool` 和 `bool`），因此除了文件之外不需要任何變更。

## 缺點
[drawbacks]: #drawbacks

`into_inner` 的功能與 `get_mut` 有部分重疊。

我們失去了變更原子型別佈局的能力，但這應該是不必要的，因為這些型別直接對應硬體原語。

## 替代方案
[alternatives]: #alternatives

`get_mut` 和 `into_inner` 的功能可以使用 `load(Relaxed)` 來實作，但後者可能會產生較差的程式碼，因為最佳化器對其處理不佳。

## 未解決的問題
[unresolved]: #unresolved-questions

無
