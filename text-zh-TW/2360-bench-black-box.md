> 本文為 [RFC 2360](https://rust-lang.github.io/rfcs/2360-bench-black-box.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `bench_black_box`
- Start Date: 2018-03-12
- RFC PR: [rust-lang/rfcs#2360](https://github.com/rust-lang/rfcs/pull/2360)
- Rust Issue: [rust-lang/rust#64102](https://github.com/rust-lang/rust/issues/64102)

## 摘要
[summary]: #summary

本 RFC 新增 `core::hint::bench_black_box`（參見[黑盒子][black box]），這是一個識別函式，
它提示編譯器對 `bench_black_box` 可能執行的操作採取最悲觀的假設。

[black box]: https://en.wikipedia.org/wiki/black_box

## 動機
[motivation]: #motivation

由於合成基準測試的受限性質，編譯器往往能夠執行一些在實際應用中不會觸發的最佳化，
例如當基準測試沒有副作用時，完全將其移除。

目前，穩定版 Rust 使用者需要在程式中引入昂貴的操作來阻止這些最佳化，
例如揮發性讀取和寫入，或透過 C FFI 呼叫未知函式。
這些操作會帶來額外的開銷，而這些開銷在合成基準測試所試圖模擬的實際應用中往往並不存在。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### `hint::bench_black_box`

此提示：

```rust
pub fn bench_black_box<T>(x: T) -> T;
```

行為類似於[識別函式][identity_fn]：它只是回傳 `x` 並且沒有任何副作用。
然而，Rust 的實作被「建議」假設 `bench_black_box` 可以在不引入未定義行為的前提下，
以任何 Rust 程式碼允許的有效方式使用 `x`。
也就是說，實作被建議在最佳化方面採取最悲觀的假設。

此特性使 `bench_black_box` 在撰寫不希望某些最佳化發生的程式碼時非常有用，
但當禁用這些最佳化對正確性至關重要時，它則過於不可靠。

#### 範例 1 - 基本用法

範例 1（[`rust.godbolt.org`](https://godbolt.org/g/YP2GCJ)）：

```rust
fn foo(x: i32) -> i32 {
  hint::bench_black_box(2 + x);
  3
}
let a = foo(2);
```

在此範例中，編譯器可能會將運算式 `2 + x` 化簡為 `4`。
然而，即使 `4` 之後沒有被任何東西讀取，它也必須被計算並具體化，
例如儲存到記憶體、暫存器等，
因為當前的 Rust 實作假設 `bench_black_box` 可能會嘗試讀取它。

#### 範例 2 - 對 `Vec::push` 進行基準測試

`hint::bench_black_box` 對於產生更能準確反映實際應用行為的合成基準測試非常有用。
在以下範例中，函式 `bench` 在迴圈中執行了 4 次 `Vec::push`：

```rust
fn push_cap(v: &mut Vec<i32>) {
    for i in 0..4 {
      v.push(i);
    }
}

pub fn bench_push() -> Duration {
    let mut v = Vec::with_capacity(4);
    let now = Instant::now();
    push_cap(&mut v);
    now.elapsed()
}
```

此範例配置了一個 `Vec`，在不增長其容量的情況下推入元素，然後丟棄它，而從未真正使用它。
當前的 Rust 實作會產生以下 `x86_64` 機器碼（https://rust.godbolt.org/z/wDckJF）：

```asm
example::bench_push:
  sub rsp, 24
  call std::time::Instant::now@PLT
  mov qword ptr [rsp + 8], rax
  mov qword ptr [rsp + 16], rdx
  lea rdi, [rsp + 8]
  call std::time::Instant::elapsed@PLT
  add rsp, 24
  ret
```

LLVM 非常厲害：它已將 `Vec` 的配置和對 `push_cap` 的呼叫全部最佳化掉。
如此一來，我們的基準測試就變得毫無意義。
它不會測量我們預期的 `Vec::push` 呼叫所花費的時間。

在實際應用中，程式會將向量用於某些用途，從而阻止這些最佳化。
為了產生能夠考慮到這一點的基準測試，我們可以提示編譯器 `Vec` 被用於某些用途
（https://rust.godbolt.org/z/CeXmxN）：

```rust
fn push_cap(v: &mut Vec<i32>) {
    for i in 0..4 {
        bench_black_box(v.as_ptr());
        v.push(bench_black_box(i));
        bench_black_box(v.as_ptr());
    }
}
```

檢查機器碼可以發現，對於這個特定的 Rust 實作，
`bench_black_box` 成功阻止了 LLVM 執行移除我們想要測量的 `Vec::push` 呼叫的最佳化。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

以下

```rust
mod core::hint {
    /// 停用最佳化的識別函式。
    pub fn bench_black_box<T>(x: T) -> T;
}
```

是一個回傳 `x` 的 `NOP`，也就是說，其操作語義等同於[識別函式][identity_fn]。

實作被建議（但不強制要求）將 `bench_black_box` 視為一個未知函式，
它可以對 `x` 執行任何 Rust 允許的有效操作，而不會在呼叫端程式碼中引入未定義行為。
也就是說，在最悲觀的假設下對 `bench_black_box` 進行最佳化——假設它可能對收到的資料做任何事，
即使它實際上什麼都不做。

[identity_fn]: https://doc.rust-lang.org/nightly/std/convert/fn.identity.html

## 缺點
[drawbacks]: #drawbacks

略微增加了 `libcore` 的表面複雜性。

## 理由與替代方案
[alternatives]: #alternatives

影響此設計的進一步理由可在以下連結中找到：
https://github.com/nikomatsakis/rust-memory-model/issues/45

### `clobber`

本 RFC 的先前版本還提供了一個 `clobber` 函式：

```rust
/// 將所有待寫入資料刷新到記憶體。
pub fn clobber() -> ();
```

在 https://github.com/nikomatsakis/rust-memory-model/issues/45 中，
人們意識到這樣一個函式在 Rust 的記憶體模型下無法正常工作。

### `value_fence` / `evaluate_and_drop`

在 [rust-lang/rfcs/issues/1484](https://github.com/rust-lang/rfcs/issues/1484) 的討論期間，
有人提出了一個替代設計，提供以下兩個函式：

```rust
#[inline(always)]
pub fn value_fence<T>(x: T) -> T {
    let y = unsafe { (&x as *T).read_volatile() };
    std::hint::forget(x);
    y
}

#[inline(always)]
pub fn evaluate_and_drop<T>(x: T) {
    unsafe {
        let mut y = std::hint::uninitialized();
        std::ptr::write_volatile(&mut y as *mut T, x);
        drop(y); // not necessary but for clarity
    }
}
```

本 RFC 不採用此方法，因為這兩個函式：

* 增加了額外開銷（[`rust.godbolt.org`](https://godbolt.org/g/aCpPfg)）：`volatile`
  讀取和寫入不是無操作，但所提議的 `bench_black_box` 和 `clobber` 函式則是。
* 可在穩定版 Rust 上實作：雖然我們可以將它們加入 `std`，但並非一定要這樣做。

### `bench_input` / `bench_output`

@eddyb 在[此處](https://github.com/rust-lang/rfcs/pull/2360#issuecomment-463594450)
（及其後續討論）提議改為新增兩個其他提示：

* `bench_input`：`fn(T) -> T`（類似識別函式）可能阻止某些最佳化看穿有效的 `T` 值，
  更具體地說，像常數折疊/載入折疊和範圍分析這類事情，miri 仍然會檢查引數，
  因此它不能是未初始化的。引數計算可以被最佳化掉（不像 `bench_output`），
  今天主要可以用與 `black_box` 相同的策略來實作。

* `bench_output`：`fn(T) -> ()`（類似丟棄）可能阻止某些最佳化最佳化掉其引數的計算。
  引數不被視為「逃逸到未知程式碼」，即你不能將 `bench_output(x)` 實作為
  `{ bench_input(&mut x); x }`。這可能阻止的是將 `x` 放入暫存器而非記憶體，
  但最佳化可能仍能看到 `x` 的舊值，就好像它不可能被修改過一樣。
  在 LLVM 中可能可以像 `black_box` 一樣實作，但使用 `readonly`/`readnone`。

從 RFC 討論中得出了共識：我們將來可能也想新增這些基準測試提示，
因為它們比 `bench_black_box` 更易於規格化且能提供更強的保證。

然而目前尚不清楚這兩個提示是否能在 LLVM 中嚴格實作。
評論串顯示，我們實際上能做到的最好情況，
是將這兩者都實作為與 `bench_black_box` 具有相同效果的版本。

在沒有嚴格實作的情況下，這兩個內建函式的附加價值不明確，
更重要的是，由於其語義差異無法被展示，
我們也不清楚如何教導使用者正確使用它們。

如果我們最終能夠正確實作這些函式，屆時我們可能會考慮棄用 `bench_black_box`，
但是否值得棄用也尚不明確。

## 先前技術
[prior-art]: #prior-art

類似的功能由 [`Google Benchmark`](https://github.com/google/benchmark) C++ 函式庫提供：
分別稱為
[`DoNotOptimize`](https://github.com/google/benchmark/blob/61497236ddc0d797a47ef612831fb6ab34dc5c9d/include/benchmark/benchmark.h#L306)
（對應 `bench_black_box`）和
[`ClobberMemory`](https://github.com/google/benchmark/blob/61497236ddc0d797a47ef612831fb6ab34dc5c9d/include/benchmark/benchmark.h#L317)。
`test` crate 提供了語義略有不同的 `black_box` 函式：
[`test::black_box`](https://github.com/rust-lang/rust/blob/master/src/libtest/lib.rs#L1551)。

## 未解決的問題
[unresolved]: #unresolved-questions

* `const fn`：目前尚不清楚 `bench_black_box` 是否應該是 `const fn`。
  如果是的話，這會暗示它不能有任何副作用，或者它不能執行 `const fn` 不能執行的任何操作。

* 命名：在 RFC 討論期間，`black_box` 是否是這個原語的正確名稱並不明確，
  但我們暫時決定使用 `bench_black_box`。我們應該在穩定化之前解決命名問題。

  此外，我們將來可能想新增其他基準測試提示，例如 `bench_input` 和 `bench_output`，
  因此我們可能想將這些都放入 `core::hint` 模組中的 `bench` 子模組。
  那可能是一個解釋如何整體使用基準測試提示的好地方。

  支持或反對使用「black box」的一些論點：
     * 贊成：[black box] 是電腦程式設計中的常見術語，傳達了除輸入和輸出之外不能對其做任何假設的含義。
       反對：[black box] 常常暗示函式沒有副作用，但這不是對此 API 可以做出的假設。
     * 反對：`_box` 與 `Box` 或 `box` 語法毫無關聯，可能會造成混淆。

  建議的替代名稱：`pessimize`、`unoptimize`、`unprocessed`、`unknown`、
  `do_not_optimize`（Google Benchmark）。
