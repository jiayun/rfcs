> 本文為 [RFC 2574](https://rust-lang.github.io/rfcs/2574-simd-ffi.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `simd_ffi`
- Start Date: 2018-10-12
- RFC PR: [rust-lang/rfcs#2574](https://github.com/rust-lang/rfcs/pull/2574)
- Rust Issue: [rust-lang/rust#63068](https://github.com/rust-lang/rust/issues/63068)

## 摘要
[summary]: #summary

此 RFC 允許在 C FFI 中使用 SIMD 型別。

## 動機
[motivation]: #motivation

[`core::arch`] 中提供的架構特定 SIMD 型別目前無法用於 C FFI。也就是說，Rust 程式無法與在其 API 中使用這些型別的 C 函式庫互動。

一個值得注意的例子是呼叫向量化的 [`libm`] 實作，例如 [`sleef`]、[`libmvec`] 或 Intel 的 [`SVML`]。[`packed_simd`] crate 依賴與這些基礎函式庫的 C FFI 來提供具競爭力的效能。

[`core::arch`]: https://doc.rust-lang.org/stable/core/arch/index.html
[`libm`]: https://sourceware.org/glibc/wiki/libm
[`sleef`]: https://sleef.org/
[`libmvec`]: https://sourceware.org/glibc/wiki/libm
[`SVML`]: https://software.intel.com/en-us/node/524289
[`packed_simd`]: https://github.com/rust-lang-nursery/packed_simd

### 為何目前不允許在 C FFI 中使用 SIMD 向量？

考慮以下範例
（[playground](https://play.rust-lang.org/?gist=b8cfb63bb4e7fb00bb293f6e27061c52&version=nightly&mode=debug&edition=2015)）：

```rust
extern "C" fn foo(x: __m256);

fn main() {
    unsafe {
        union U { v: __m256, a: [u64; 4] }
        foo(U { a: [0; 4] }.v);
    }
}
```

在此範例中，一個 256 位元寬的向量型別 `__m256` 透過 C FFI 傳遞給一個 `extern "C"` 函式。將 `__m256` 傳遞給 C 函式的行為是否有定義？

這取決於平台以及 Rust 程式的編譯方式！

首先，讓我們確定具體的平台，假設它遵循 [x64 SysV ABI][sysv_abi]，其中規定：

> **3.2.1 暫存器與堆疊框架**
>
> Intel AVX（進階向量延伸）提供 16 個 256 位元寬的 AVX 暫存器
> （`%ymm0` - `%ymm15`）。`%ymm0` - `%ymm15` 的低 128 位元與對應的
> 128 位元 SSE 暫存器（`%xmm0` - `%xmm15`）具有別名關係。在傳遞參數
> 和函式回傳時，`%xmmN` 和 `%ymmN` 指的是同一個暫存器，但每次只能
> 使用其中一個。
>
> **3.2.3 參數傳遞**
>
> **SSE** 該類別由可放入向量暫存器的型別組成。
>
> **SSEUP** 該類別由可放入向量暫存器並可透過其高位元組傳遞和回傳的型別組成。

[sysv_abi]: https://www.uclibc.org/docs/psABI-x86_64.pdf

其次，在 `C` 中，`__m256` 型別僅在當前轉譯單元以 `AVX` 啟用的方式編譯時才可用。

回到範例：`__m256` 是一個 256 位元寬的向量型別，即寬於 128 位元，但它可以透過 256 位元寬暫存器的低 128 位元和高 128 位元來傳遞。在 C 中，如果可以使用 `__m256`，這些暫存器就一定可用。

也就是說，C ABI 要求兩件事：

* Rust 必須透過 256 位元寬暫存器傳遞 `__m256`
* `foo` 必須具有 `#[target_feature(enable = "avx")]` 屬性！

問題就出在這裡：在 Rust 中，`__m256` 不論 `AVX` 是否可用都可以存取<sup>[1](#layout_unspecified)</sup>，但我們尚未指定上述 Rust 程式的實際編譯方式：

* 如果我們以全域啟用 `AVX` 的方式編譯，例如透過 `-C target-feature=+avx`，則呼叫 `foo` 的行為是有定義的，因為 `__m256` 將透過單一 256 位元寬暫存器傳遞給 C，這正是 C ABI 所要求的。

* 如果我們在未啟用 `AVX` 的情況下編譯程式，則 Rust 程式無法使用 256 位元寬暫存器（因為它們不可用），因此無論 `__m256` 以何種方式傳遞給 C，它都不會透過 256 位元寬暫存器傳遞，由於 ABI 不匹配，行為是未定義的。

<a name="layout_unspecified">1</a>：其記憶體佈局目前未指定，但這與此問題無關——重要的是 256 位元暫存器不可用，因此無法使用它們。

你可能會疑惑：為何即使 `AVX` 不可用，`__m256` 也可以存取？原因是我們希望在 Rust 程式的某些部分使用 `__m256`，即使 `AVX` 沒有全域啟用，而目前我們沒有良好的基礎設施來條件性地在程式的某些部分允許使用而在其他部分不允許。

理想情況下，只有在 `AVX` 可用時才能使用 `__m256` 及其相關運算，這正是本 RFC 針對在 C FFI 中使用向量型別所提出的方案：在使用 SIMD 型別的 C FFI 函式中，始終要求 `#[target_feature(enable = X)]`，其中「解鎖」每種型別的使用需要啟用特定功能，例如 `__m256` 的情況需要 `avx` 或 `avx2`。

也就是說，編譯器會以錯誤拒絕上述範例：

```
error[E1337]: `__m256` on C FFI requires `#[target_feature(enable = "avx")]`
 --> src/main.rs:7:15
  |
7 |     fn foo(x: __m256) -> __m256;
  |               ^^^^^^
```

而以下程式無論使用何種全域 `-C target-feature` 編譯整個二進位檔，其行為都始終有定義
（[playground](https://play.rust-lang.org/?gist=db651d09441fd16172a5c94711b2ab97&version=nightly&mode=debug&edition=2015)）：

```rust
#[target_feature(enable = "avx")]
extern "C" fn foo(x: __m256) -> __m256;

fn main() {
    unsafe {
        #[repr(C)] union U { v: __m256, a: [u64; 4] }
        if is_x86_feature_detected!("avx") {
            // note: this operation is used here for readability
            // but its behavior is currently unspecified (see note above).
            let vec = U { a: [0; 4] }.v;
            foo(vec);
        }
    }
}
```

請注意：

* `extern "C" foo` 以啟用 `AVX` 的方式編譯，因此 `foo` 接受 `__m256`，符合 C ABI 的預期
* 對 `foo` 的呼叫由 `is_x86_feature_detected` 守衛，也就是說，只有在執行期 `AVX` 可用時才會呼叫 `foo`
* 如果 Rust 的呼叫慣例與 `extern` 函式的呼叫慣例不同，Rust 必須進行適配

## 指南層級與參考層級說明
[reference-level-explanation]: #reference-level-explanation

架構特定的向量型別需要 `#[target_feature]` 才能在 FFI 中安全使用。也就是說，只有當函式啟用了特定的 `#[target_feature]` 時，這些型別才能安全地作為 `extern` 函式簽名的一部分使用。

必須啟用哪些 `#[target_feature]` 取決於所使用的向量型別。

對於穩定的架構特定向量型別，必須啟用以下 target feature：

* `x86`/`x86_64`：
    * `__m128`、`__m128i`、`__m128d`：`"sse"`
    * `__m256`、`__m256i`、`__m256d`：`"avx"`


未來穩定化的架構特定向量型別必須指定在 `extern` 函式中使用它們所需的 target feature。

## 缺點
[drawbacks]: #drawbacks

無。

## 原理與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

這是一個針對該問題的臨時解決方案，但對於 FFI 目的而言已足夠。

### 未來的架構特定向量型別

未來，我們可能希望穩定化以下部分向量型別。本節探討它們各自需要哪些 target feature：

* `x86`/`x86_64`：
  * `__m64`：`mmx`
  * `__m512`、`__m512i`、`__m512f`：`"avx512f"`
* `arm`：`neon`
* `aarch64`：`neon`
* `ppc64`：`altivec` / `vsx`
* `wasm32`：`simd128`

### 要求全域啟用 feature

除了使用 `#[target_feature]` 之外，我們也可以僅允許在 `#[cfg(target_feature)]` 條件下於 C FFI 中使用向量型別，例如透過類似可攜性檢查的機制。

這樣就無法根據執行期功能偵測，條件性地呼叫帶有向量型別的 C FFI 函式。

## 先前技藝
[prior-art]: #prior-art

在 C 中，架構特定的向量型別只有在編譯時啟用了所需的 target feature 才可用。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 當 `avx` feature 啟用時，是否應該可以在 C FFI 中使用 `__m128`？這是否會改變呼叫慣例，從而使此操作不安全？我們可以擴展此 RFC，也要求使用某些型別時必須停用某些 feature。
