> 本文為 [RFC 1443](https://rust-lang.github.io/rfcs/1443-extended-compare-and-swap.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `extended_compare_and_swap`
- Start Date: 2016-01-05
- RFC PR: [rust-lang/rfcs#1443](https://github.com/rust-lang/rfcs/pull/1443)
- Rust Issue: [rust-lang/rust#31767](https://github.com/rust-lang/rust/issues/31767)

## 概要
[summary]: #summary

Rust 目前在原子型別上提供了 `compare_and_swap` 方法，但此方法僅公開了 C++11 等效函式 [`compare_exchange_strong` 和 `compare_exchange_weak`](http://en.cppreference.com/w/cpp/atomic/atomic/compare_exchange) 的部分功能：

- `compare_and_swap` 對應至 C++11 的 `compare_exchange_strong`，但 Rust 沒有對應 `compare_exchange_weak` 的等效實作。後者即使在比較成功時也允許偶發性失敗（spurious failure），這讓編譯器在比較並交換操作用於迴圈中時，能夠產生更好的組合語言程式碼。

- `compare_and_swap` 只有一個記憶體順序參數，而 C++11 版本有兩個：第一個描述操作成功時的記憶體順序，第二個描述失敗時的記憶體順序。

## 動機
[motivation]: #motivation

雖然這些變體在 x86 上表現相同，但在 ARM 等架構上可以產生更有效率的程式碼：

- 在 ARM 上，比較並交換的強版本（strong variant）會被編譯成 `LDREX` / `STREX` 迴圈，當偵測到偶發性失敗時會重新執行比較並交換。這對許多無鎖演算法而言是不必要的，因為比較並交換通常本身就已在迴圈內，而偶發性失敗往往是由另一個執行緒同時修改原子值所引起的，這種情況下比較並交換本來就很可能會失敗。

- 當 Rust 將 `compare_and_swap` 降至 LLVM 時，成功和失敗使用了相同的記憶體順序型別，這在 ARM 上會在失敗路徑中加入額外的記憶體屏障（memory barrier）指令。大多數在迴圈中使用比較並交換的無鎖演算法，由於操作本就會重新執行，只需要失敗時的寬鬆順序（relaxed ordering）即可。

## 詳細設計
[design]: #detailed-design

由於 `compare_and_swap` 已是穩定版（stable），我們無法直接為其新增第二個記憶體順序參數。本 RFC 提議棄用 `compare_and_swap` 函式，以 `compare_exchange` 和 `compare_exchange_weak` 取代，其命名與 C++11 等效函式一致（去掉 `_strong` 後綴）。

### `compare_exchange`

為原子型別新增一個新方法：

```rust
fn compare_exchange(&self, current: T, new: T, success: Ordering, failure: Ordering) -> T;
```

對於失敗順序的限制與 C++11 相同：只允許 `SeqCst`、`Acquire` 和 `Relaxed`，且必須等於或弱於成功順序。傳入無效的記憶體順序將會導致 panic，雖然這通常可以被最佳化掉，因為順序通常在編譯期即為已知。

原始 `compare_and_swap` 的文件會更新，說明其等同於 `compare_exchange`，並使用以下記憶體順序的對應關係：

Original | Success | Failure
-------- | ------- | -------
Relaxed  | Relaxed | Relaxed
Acquire  | Acquire | Acquire
Release  | Release | Relaxed
AcqRel   | AcqRel  | Acquire
SeqCst   | SeqCst  | SeqCst

### `compare_exchange_weak`

為原子型別新增一個新方法：

```rust
fn compare_exchange_weak(&self, current: T, new: T, success: Ordering, failure: Ordering) -> (T, bool);
```

`compare_exchange` 不需要回傳成功旗標，因為可以透過檢查回傳值是否等於預期值來推斷。但這對 `compare_exchange_weak` 並不可行，因為它允許偶發性失敗，這意味著即使回傳值等於預期值，交換也可能未能執行。

使用迴圈的無鎖演算法會利用回傳的布林值來決定是否跳出迴圈，若否，則將回傳值用於下一次迴圈迭代。

### 內建函式（Intrinsics）

以下是目前用於實作 `compare_and_swap` 的內建函式：

```rust
    pub fn atomic_cxchg<T>(dst: *mut T, old: T, src: T) -> T;
    pub fn atomic_cxchg_acq<T>(dst: *mut T, old: T, src: T) -> T;
    pub fn atomic_cxchg_rel<T>(dst: *mut T, old: T, src: T) -> T;
    pub fn atomic_cxchg_acqrel<T>(dst: *mut T, old: T, src: T) -> T;
    pub fn atomic_cxchg_relaxed<T>(dst: *mut T, old: T, src: T) -> T;
```

需要新增以下內建函式以支援失敗時的寬鬆記憶體順序：

```rust
    pub fn atomic_cxchg_acqrel_failrelaxed<T>(dst: *mut T, old: T, src: T) -> T;
    pub fn atomic_cxchg_failacq<T>(dst: *mut T, old: T, src: T) -> T;
    pub fn atomic_cxchg_failrelaxed<T>(dst: *mut T, old: T, src: T) -> T;
    pub fn atomic_cxchg_acq_failrelaxed<T>(dst: *mut T, old: T, src: T) -> T;
```

需要新增以下內建函式以支援 `compare_exchange_weak`：

```rust
    pub fn atomic_cxchg_weak<T>(dst: *mut T, old: T, src: T) -> (T, bool);
    pub fn atomic_cxchg_weak_acq<T>(dst: *mut T, old: T, src: T) -> (T, bool);
    pub fn atomic_cxchg_weak_rel<T>(dst: *mut T, old: T, src: T) -> (T, bool);
    pub fn atomic_cxchg_weak_acqrel<T>(dst: *mut T, old: T, src: T) -> (T, bool);
    pub fn atomic_cxchg_weak_relaxed<T>(dst: *mut T, old: T, src: T) -> (T, bool);
    pub fn atomic_cxchg_weak_acqrel_failrelaxed<T>(dst: *mut T, old: T, src: T) -> (T, bool);
    pub fn atomic_cxchg_weak_failacq<T>(dst: *mut T, old: T, src: T) -> (T, bool);
    pub fn atomic_cxchg_weak_failrelaxed<T>(dst: *mut T, old: T, src: T) -> (T, bool);
    pub fn atomic_cxchg_weak_acq_failrelaxed<T>(dst: *mut T, old: T, src: T) -> (T, bool);
```

## 缺點
[drawbacks]: #drawbacks

理想情況下，對失敗記憶體順序的支援可以直接透過在現有 `compare_and_swap` 函式中新增一個額外參數來實現。然而，由於 `compare_and_swap` 已是穩定版，這樣做並不可行。

本 RFC 提議棄用一個穩定版函式，這可能不是所有人都能接受的做法。

## 替代方案
[alternatives]: #alternatives

支援失敗順序的另一種替代方案，是在 `Ordering` 中新增新的列舉變體，而非新增帶有兩個順序參數的新方法。需要新增的變體為：`AcquireFailRelaxed`、`AcqRelFailRelaxed`、`SeqCstFailRelaxed`、`SeqCstFailAcquire`。其缺點是這些名稱相當醜陋，且只對 `compare_and_swap` 有效，不適用於其他原子操作。這同時也是對穩定版列舉的破壞性變更。

另一種替代方案是不棄用 `compare_and_swap`，而是新增 `compare_and_swap_explicit`、`compare_and_swap_weak` 和 `compare_and_swap_weak_explicit`。然而，explicit 與非 explicit 之間的區別並不明確，可能引起混淆。

什麼都不做也是一個可行的選項，但這將導致 Rust 為某些無鎖演算法產生較差的程式碼。

## 未解決的問題
[unresolved]: #unresolved-questions

無
