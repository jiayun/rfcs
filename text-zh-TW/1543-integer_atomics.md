> 本文為 [RFC 1543](https://rust-lang.github.io/rfcs/1543-integer_atomics.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `integer_atomics`
- Start Date: 2016-03-14
- RFC PR: [rust-lang/rfcs#1543](https://github.com/rust-lang/rfcs/pull/1543)
- Rust Issue: [rust-lang/rust#32976](https://github.com/rust-lang/rust/issues/32976)

## 概要
[summary]: #summary

此 RFC 基本上將 `core::sync::atomic` 改成如下形式：

```rust
#[cfg(target_has_atomic = "8")]
struct AtomicBool {}
#[cfg(target_has_atomic = "8")]
struct AtomicI8 {}
#[cfg(target_has_atomic = "8")]
struct AtomicU8 {}
#[cfg(target_has_atomic = "16")]
struct AtomicI16 {}
#[cfg(target_has_atomic = "16")]
struct AtomicU16 {}
#[cfg(target_has_atomic = "32")]
struct AtomicI32 {}
#[cfg(target_has_atomic = "32")]
struct AtomicU32 {}
#[cfg(target_has_atomic = "64")]
struct AtomicI64 {}
#[cfg(target_has_atomic = "64")]
struct AtomicU64 {}
#[cfg(target_has_atomic = "128")]
struct AtomicI128 {}
#[cfg(target_has_atomic = "128")]
struct AtomicU128 {}
#[cfg(target_has_atomic = "ptr")]
struct AtomicIsize {}
#[cfg(target_has_atomic = "ptr")]
struct AtomicUsize {}
#[cfg(target_has_atomic = "ptr")]
struct AtomicPtr<T> {}
```

## 動機
[motivation]: #motivation

許多無鎖演算法需要一個雙值的 `compare_exchange`，其大小實際上是 `usize` 的兩倍。這可以透過原子性地交換一個包含兩個成員的結構體來實作。

另一個使用情境是支援 Linux 的 futex API。此 API 基於原子 `i32` 變數，而目前在 x86_64 上無法使用，因為 `AtomicIsize` 是 64 位元的。

## 詳細設計
[design]: #detailed-design

### 新增原子型別

新增 `AtomicI8`、`AtomicI16`、`AtomicI32`、`AtomicI64` 和 `AtomicI128` 型別，以及對應的 `AtomicU*` 型別。這些型別擁有與現有 `AtomicIsize` 和 `AtomicUsize` 型別相同的 API。請注意，128 位元原子的支援取決於 [i128/u128 RFC](https://github.com/rust-lang/rfcs/pull/1504) 是否被接受。

### 目標平台支援

一個問題是使用者很難判斷某個型別 `T` 是否能放入 `Atomic<T>` 中。經過對 LLVM 和 Clang 程式碼的快速調查，架構可以分為三類：

- 該架構不支援任何形式的原子操作（主要是微控制器架構）。
- 該架構支援從 i8 到 iN（N 為架構的字組/指標大小）的整數的所有原子操作。
- 該架構支援從 i8 到 i(N*2) 的整數的所有原子操作。

新增一個目標 cfg：`target_has_atomic`。它會有多個值，每個值對應目標所支援的一種原子大小。例如：

```rust
#[cfg(target_has_atomic = "128")]
static ATOMIC: AtomicU128 = AtomicU128::new(mem::transmute((0u64, 0u64)));
#[cfg(not(target_has_atomic = "128"))]
static ATOMIC: Mutex<(u64, u64)> = Mutex::new((0, 0));

#[cfg(target_has_atomic = "64")]
static COUNTER: AtomicU64 = AtomicU64::new(0);
#[cfg(not(target_has_atomic = "64"))]
static COUNTER: AtomicU32 = AtomicU32::new(0);
```

請注意，架構不必對所有大小（`i8`、`i16` 等）都原生支援原子操作，只要能以較大的大小執行 `compare_exchange` 操作即可。所有較小的操作都可以用此方式模擬。例如，位元組原子可以透過使用僅修改值中單一位元組的 `compare_exchange` 迴圈來模擬。這實際上就是 LLVM 在 MIPS 上實作位元組層級原子的方式，因為 MIPS 只原生支援字組大小的原子操作。請注意，此處的越界讀取是安全的，因為原子操作是對齊的，永遠不會跨越分頁邊界。由於此轉換由 LLVM 透明地執行，我們不需要做任何額外工作來支援它。

### 對 `AtomicPtr`、`AtomicIsize` 和 `AtomicUsize` 的變更

這些型別將新增 `#[cfg(target_has_atomic = "ptr")]` 限制。雖然這些型別是穩定的，但這不是一個破壞性變更，因為目前 Rust 所支援的所有目標平台都能使用這些型別。此變更只會影響自訂目標，而這些目標目前因缺少 compiler-rt 符號而無法連結。

### 對 `AtomicBool` 的變更

此型別將變更為在內部使用 `AtomicU8` 而非 `AtomicUsize`，這將使其能夠安全地 transmute 為 `bool`。這讓它與其他具有和底層型別相同記憶體佈局的原子型別更加一致。（例如，futex 程式碼會假設 `&AtomicI32` 可以作為 `&i32` 傳遞給系統呼叫）

## 缺點
[drawbacks]: #drawbacks

讓某些原子型別根據目標平台啟用或停用並不理想，但這是無法避免的，因為原子操作的支援與架構高度相關。

此方式不直接支援對使用者定義結構體的原子操作，但可以使用 transmute 來模擬。

## 替代方案
[alternatives]: #alternatives

在[先前的 RFC](https://github.com/rust-lang/rfcs/pull/1505) 中討論過的一個替代方案，是新增一個泛型 `Atomic<T>` 型別。然而，共識認為讓不支援的原子型別在單型化時失敗或退回到基於鎖的實作是不可取的。

[此處](https://internals.rust-lang.org/t/pre-rfc-extended-atomic-types/3068)還提出了幾個其他設計方案。

## 未解決的問題
[unresolved]: #unresolved-questions

無
