> 本文為 [RFC 2325](https://rust-lang.github.io/rfcs/2325-stable-simd.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `vendor_intrinsics`
- Start Date: 2018-02-04
- RFC PR: [rust-lang/rfcs#2325](https://github.com/rust-lang/rfcs/pull/2325)
- Rust Issue: [rust-lang/rust#48556](https://github.com/rust-lang/rust/issues/48556)

## 摘要
[summary]: #summary

本 RFC 的目的是提供一個在穩定版 Rust 中使用 SIMD 的框架。它提議穩定 x86 特定的廠商內建函式，同時也為其他平台提供基礎架構，以及未來可攜式 SIMD 設計的預留空間（將在另一份 RFC 中詳細說明）。

## 動機
[motivation]: #motivation

目前穩定版 Rust 通常不會暴露您所在平台的所有能力。Rust 支援的一個顯著缺口包括 SIMD（單一指令多資料，single instruction multiple data）支援。例如在 x86 上，您目前無法直接存取 CPU 上的 128、256 和 512 位元暫存器。LLVM 整體上是一個優秀的最佳化編譯器，通常會嘗試使用這些暫存器（自動向量化程式碼），但不幸的是，它仍然有些侷限，無法完整發揮各種 SIMD 內建函式的全部功能。

本 RFC 的目標是讓穩定版 Rust 能夠使用 SIMD 內建函式，並普遍提供存取各廠商架構特定功能的途徑。例如，x86 上的 AES 內建函式也將透過本 RFC 提供，而不僅限於 SIMD 相關的 AVX 內建函式。

請注意，這當然不是首次討論 Rust 中的 SIMD 話題，而是一個持續進行了相當長時間的討論！例如 [simd crate][simd-crate] 很[早就開始了][simd-start]，我們有過 [RFC][simd-rfc]，在 internals 上也有過[許多][i1][討論][i2]，並且 [stdsimd] crate 也已經實作。

本 RFC 汲取了我們在 Rust 中圍繞 SIMD 所做的大量歷史回饋和設計，目標是為在穩定版 Rust 上使用 SIMD 提供前進路徑，同時允許編譯器在未來改變，並保持穩定的介面。

[simd-rfc]: https://github.com/rust-lang/rfcs/pull/1199
[simd-crate]: https://github.com/rust-lang-nursery/simd
[simd-start]: http://huonw.github.io/blog/2015/08/simd-in-rust/
[stdsimd]: https://github.com/rust-lang-nursery/stdsimd
[i1]: https://internals.rust-lang.org/t/getting-explicit-simd-on-stable-rust/4380
[i2]: https://internals.rust-lang.org/t/whats-the-next-step-towards-the-stabilization-of-simd/5867

## 入門說明
[guide-level-explanation]: #guide-level-explanation

假設您剛聽說 LLVM 中有個叫做「自動向量化」的奇妙功能，您想要加以利用。例如您有一個像這樣的函式，想讓它跑得更快：

```rust
pub fn foo(a: &[u8], b: &[u8], c: &mut [u8]) {
    for ((a, b), c) in a.iter().zip(b).zip(c) {
        *c = *a + *b;
    }
}
```

當[檢視組合語言][asm1]時，您注意到 rustc 正在使用 `%xmmN` 暫存器，您讀到這與您 CPU 上的 SSE 有關。然而您知道您的 CPU 支援到 AVX2，它擁有更大的暫存器，所以您想存取它們！

解決這個問題的第一個方法是使用 `-C target-feature=+avx2` 進行編譯，之後您看到 `%ymmN` 暫存器被使用了，太好了！不幸的是，您正在將此二進位檔發布到可能實際上沒有 AVX2 功能的 CPU 上，所以您不想為整個程式啟用 AVX2。您可以改為只對這個函式啟用它：

```rust
#[target_feature(enable = "avx2")]
pub unsafe fn foo(a: &[u8], b: &[u8], c: &mut [u8]) {
    for ((a, b), c) in a.iter().zip(b).zip(c) {
        *c = *a + *b;
    }
}
```

[果然][asm2]您看到 `%ymmN` 暫存器在這個函式中被使用了！但請注意，因為您明確啟用了一個功能，所以依照 [RFC 2045][rfc2045] 的規定，您必須將函式宣告為 `unsafe`（儘管這個要求可能在 [RFC 2212][rfc2212] 中被放寬）。這作為概念驗證是可行的，但您仍然需要做的是在執行時期派送，判斷您所在的本地 CPU 是否支援 AVX2。幸好，libstd 有一個方便的巨集可以用！

[rfc2212]: https://github.com/rust-lang/rfcs/pull/2212

```rust
pub fn foo(a: &[u8], b: &[u8], c: &mut [u8]) {
    // Note that this `unsafe` block is safe because we're testing
    // that the `avx2` feature is indeed available on our CPU.
    if is_target_feature_detected!("avx2") {
        unsafe { foo_avx2(a, b, c) }
    } else {
        foo_fallback(a, b, c)
    }
}

#[target_feature(enable = "avx2")]
unsafe fn foo_avx2(a: &[u8], b: &[u8], c: &mut [u8]) {
    foo_fallback(a, b, c) // the function below is inlined here
}

fn foo_fallback(a: &[u8], b: &[u8], c: &mut [u8]) {
    for ((a, b), c) in a.iter().zip(b).zip(c) {
        *c = *a + *b;
    }
}
```

[再次][asm3]我們看到 `foo` 在執行時期派送到適當的函式，而只有 `foo_avx2` 使用我們的 `%ymmN` 暫存器！

[asm1]: https://play.rust-lang.org/?gist=36b253cd70840ea2ce6aad90418ec58b&version=nightly&mode=release
[asm2]: https://play.rust-lang.org/?gist=a31bdd3ce2b9a60e3317ccafb0133490&version=nightly&mode=release
[asm3]: https://play.rust-lang.org/?gist=cfce0743910291517aae3b15f70a7cbd&version=nightly&mode=release
[rfc2045]: https://github.com/rust-lang/rfcs/blob/master/text/2045-target-feature.md

太好了！到目前為止，我們已經看到如何逐函式啟用 CPU 功能，以及如何在更大的情境中使用它們，以便在執行時期派送到最適合的實作。然而，如我們在動機中看到的，這裡我們只是依賴 LLVM 自動向量化，這通常不夠好，或者無法暴露我們想要的功能。

對於穩定版 Rust 上**明確且保證的 SIMD**，您將使用標準函式庫中的新模組 `std::arch`。`std::arch` 模組實際上是由廠商/架構定義的，而不是我們！例如 Intel [發布了一份內建函式清單][intel-intr]，[ARM][arm-intr] 也是如此。這些確切的函式及其簽章將在 `std::arch` 中提供，類型轉換為 Rust（例如 `int32_t` 變為 `i32`）。Intel 上的 `__m128i` 等廠商特定類型也將存在於 `std::arch` 中。

例如，假設我們正在撰寫一個將 `&[u8]` 編碼為 ASCII 十六進位的函式，我們想將 `&[1, 2]` 轉換為 `"0102"`。[stdsimd] crate 目前有這個[作為範例][hex-example]，讓我們看一些片段。

首先您會看到像我們上面寫的派送常式：

```rust
fn hex_encode<'a>(src: &[u8], dst: &'a mut [u8]) -> Result<&'a str, usize> {
    let len = src.len().checked_mul(2).unwrap();
    if dst.len() < len {
        return Err(len);
    }

    #[cfg(any(target_arch = "x86", target_arch = "x86_64"))]
    {
        if is_target_feature_detected!("avx2") {
            return unsafe { hex_encode_avx2(src, dst) };
        }
        if is_target_feature_detected!("sse4.1") {
            return unsafe { hex_encode_sse41(src, dst) };
        }
    }

    hex_encode_fallback(src, dst)
}
```

這裡有一些關於十六進位編碼的一般事務，然後對於 x86/x86\_64 平台，我們有專門針對 avx2 和 sse41 的最佳化版本。使用我們上面看到的 libstd 中的 `is_target_feature_detected!` 巨集，我們將在執行時期派送到正確的版本。

仔細看 [`hex_encode_sse41`]，我們看到它以一堆看起來奇怪的函式呼叫開始：

```rust
let ascii_zero = _mm_set1_epi8(b'0' as i8);
let nines = _mm_set1_epi8(9);
let ascii_a = _mm_set1_epi8((b'a' - 9 - 1) as i8);
let and4bits = _mm_set1_epi8(0xf);
```

其實這些都是 Intel SIMD 內建函式！例如 [`_mm_set1_epi8`] 被定義為建立 `__m128i`（一個 128 位元整數暫存器）的實例。這個內建函式具體地將所有位元組設定為第一個引數。

這些函式都是透過範例頂部的 `std::arch::*`（在此例中為 `stdsimd::vendor::*`）匯入的。我們在整個 `hex_encode_sse41` 函式中使用了大量這些內建函式來實際執行十六進位編碼。

目前列出的範例也有一些測試/基準測試，如果我們執行基準測試，我們將看到：

```
test benches::large_default    ... bench:      73,432 ns/iter (+/- 12,526) = 14279 MB/s
test benches::large_fallback   ... bench:   1,711,030 ns/iter (+/- 286,642) = 612 MB/s
test benches::small_default    ... bench:          30 ns/iter (+/- 18) = 3900 MB/s
test benches::small_fallback   ... bench:         204 ns/iter (+/- 74) = 573 MB/s
test benches::x86::large_avx2  ... bench:      69,742 ns/iter (+/- 9,157) = 15035 MB/s
test benches::x86::large_sse41 ... bench:     108,463 ns/iter (+/- 70,250) = 9667 MB/s
test benches::x86::small_avx2  ... bench:          25 ns/iter (+/- 8) = 4680 MB/s
test benches::x86::small_sse41 ... bench:          25 ns/iter (+/- 14) = 4680 MB/s
```

換句話說，我們的執行時期派送實作（「default」）比後備實作（無明確 SIMD）**快 20 倍**。此外，對於大型輸入，AVX2 實作比 SSE4.1 實作快近 2 倍，而 SSE4.1 實作也比預設後備快 10 倍以上。

有了 `std::arch` 和 `is_target_feature_detected!`，我們現在寫出了一個在支援的硬體上快 20 倍的程式，同時它也能在舊硬體上繼續執行！每個函式只需幾十行，效果相當不錯！

[intel-intr]: https://software.intel.com/sites/landingpage/IntrinsicsGuide/#
[arm-intr]: https://developer.arm.com/technologies/neon/intrinsics
[hex-example]: https://github.com/rust-lang-nursery/stdsimd/blob/ee046e0419e4d5e8f742b138313eeefd603326b5/examples/hex.rs
[`hex_encode_sse41`]: https://github.com/rust-lang-nursery/stdsimd/blob/ee046e0419e4d5e8f742b138313eeefd603326b5/examples/hex.rs#L114-L160
[`_mm_set1_epi8`]: https://software.intel.com/sites/landingpage/IntrinsicsGuide/#text=_mm_set1_epi8&expand=4669

---

請注意，本 RFC 明確不嘗試穩定/設計一套「可攜式 SIMD 操作」。`std::arch` 的內容是平台特定的，不提供任何可移植性保證。然而，過去的努力，例如 [simd.js] 和 [simd crate][simd-crate]，表明擁有一套可在各平台使用的類型是合意且有用的。

此外，LLVM 在平台支援和支援該功能的平台上的速度方面，對於可攜式的 `u32x4` 類型做得相當好。本 RFC 不打算過多討論這些類型的細節，但這些準則仍將成立：

* 內建函式**不會**以可攜式類型作為引數。例如在 x86 上，`u32x4` 和 `__m128i` 將是不同的類型。然而，這兩種類型之間可以相互轉換（無論是透過 transmute 還是透過明確函式）。此轉換的執行時期成本為零。
* 可攜式 SIMD 類型可能會存在於像 `std::simd` 這樣的模組中，而不是 `std::arch`。

不過，圍繞這些可攜式類型的設計仍在進行中，請期待關於 `std::simd` 模組的 RFC！

[simd.js]: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/SIMD

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

在 Rust 中穩定 SIMD 最終需要令人驚訝的大量語言和函式庫功能才能實用。幸好，Rust 中的 SIMD 隨著時間推移進行了相當多的實驗，我們一路上積累了很多好的經驗！在本節中，我們將詳細介紹各種功能。

### `#[target_feature]` 屬性

`#[target_feature]` 屬性在 [RFC 2045][rfc2045] 中規定，並且與該規格保持不變。簡單回顧一下，它允許您將此屬性添加到函式：

```rust
#[target_feature(enable = "avx2")]
```

目前唯一允許的鍵是 `enable`（有一天我們可能允許 `disable`）。`enable` 接受的字串值將單獨穩定，但可能以廠商定義為指導。例如在 Intel 的[內建函式指南][intel-intr]中，它將函式列於「AVX2」之下，所以我們可能會穩定 Rust 的名稱 `avx2`。

目前編譯器支援相當數量的這些功能。預期在穩定本 RFC 的其他部分時，以下 x86 現有功能的名稱將被穩定：

* `aes`
* `avx2`
* `avx`
* `bmi2`
* `bmi` - 將重新命名為 `bmi1`，這是 Intel 給它的名稱
* `fma`
* `fxsr`
* `lzcnt`
* `popcnt`
* `rdrnd`
* `rdseed`
* `sse2`
* `sse3`
* `sse4.1`
* `sse4.2`
* `sse`
* `ssse3`
* `xsave`
* `xsavec`
* `xsaveopt`
* `xsaves`

請注意，AVX-512 名稱從此清單中缺失，這是因為我們尚未實作任何 AVX-512 內建函式。一旦實作，它們將單獨穩定。另外請注意，`mmx` 也從此清單中缺失。出於後文討論的原因，提議在第一輪穩定中省略 MMX 類型。AMD 也有一些特定的支援功能（`sse4a`、`tbm`），ARM、MIPS 和 PowerPC 也是如此，但這些功能名稱都不在第一輪穩定的提議之列。

### `#[cfg]` 中的 `target_feature` 值

除了為函式啟用目標功能之外，編譯器還允許靜態測試是否啟用了特定的目標功能。這對應於今天 rustc 中的 `cfg_target_feature` 功能，可以透過以下方式看到：

```rust
#[cfg(target_feature = "avx")]
fn foo() {
    // implementation that can use `avx`
}

#[cfg(not(target_feature = "avx"))]
fn foo() {
    // a fallback implementation
}
```

此外，這也可以在 `cfg!` 中使用：

```rust
if cfg!(target_feature = "avx") {
    println!("this program was compiled with AVX support");
}
```

`#[cfg]` 屬性和 `cfg!` 巨集是靜態解析的，**不進行執行時期派送**。目前透過編譯器的 `-C target-feature` 旗標來調整這些函式。此編譯器旗標接受與上面指定的字串類似的一組字串，並且已經「穩定」。

### `is_target_feature_detected!` 巨集

使用內建函式的一種操作模式是以某些 CPU 功能編譯程式的*部分*，但不是整個程式。這樣一個可攜式程式就可以編譯成在廣泛的硬體上執行，同時仍然可以在執行時期受益於特定硬體的最佳化實作。

libstd 中此支援的核心是 libstd 提供的這個巨集 `is_target_feature_detected!`。這個巨集接受一個引數，一個字串字面值。該字串可以是您正在編譯的平台的 `#[target_feature(enable = ...)]` 傳遞的任何功能。最後，巨集將解析為 `bool` 結果。

例如在 x86 上，您可以寫：

```rust
if is_target_feature_detected!("sse4.1") {
    println!("this cpu has sse4.1 features enabled!");
}
```

然而，在 x86 CPU 上寫這個將是一個錯誤：

```rust
is_target_feature_detected!("neon"); //~ COMPILE ERROR: neon is an ARM feature, not x86
is_target_feature_detected!("foo"); //~ COMPILE ERROR: unknown target feature for x86
```

這個巨集預期在 `std` crate（**不是** `core`）中實作，並透過正常的巨集 prelude 提供。此巨集的實作預期與今天 [`stdsimd`][stdsimd] 所做的一致，特別是：

* 第一次呼叫巨集時，將偵測所有本地 CPU 功能。
* 偵測到的功能將在程式執行的其餘部分全域快取（在可能的情況下，目前存在位元集中）。
* 後續呼叫 `is_target_feature_detected!` 預期是廉價的執行時期派送。（即載入一個值並檢查是否設定了一個位元）
* 例外：在某些情況下，巨集的結果在靜態上是已知的：例如，當二進位檔以全域「sse42」編譯時，`is_target_feature_detected!("sse2")` 也需要解析為 `true`。在這些情況下，上述步驟都不執行，巨集直接展開為 `true`。

CPU 功能偵測的確切方法因平台、作業系統和架構而異。例如在 x86 上，我們大量使用 `cpuid` 指令，而在 ARM 上，實作目前在 Linux 上使用 getauxval/`/proc` 掛載的資訊。預期偵測方法將根據每個特定目標而有所不同。

請注意，今天巨集的實作細節使其無法位於 libcore 中。如果使用 getauxval 或 `/proc`，則需要 libc 可用，或者以某種形式使用 `File`。這些問題目前只適用於 std（在 libcore 中不可用）。這對於 x86 來說也是一個保守的路線，在那裡可以在 libcore 中進行 CPU 功能偵測（因為它只是 `cpuid` 指令），但出於跨平台一致性的考量，巨集目前只在 libstd 中提供。如果將來有必要，這個放置當然可以放寬。

### `std::arch` 模組

這是真正的核心所在。一個新的模組將被添加到標準函式庫，`std::arch`。這個模組也將在 `core::arch` 中提供（`std` 將簡單地重新匯出它）。這個模組的內容不提供任何可移植性保證（如 `std::os`，與 `std` 的其餘部分不同）。在一個平台上存在的 API 可能在另一個平台上不存在。

`arch` 模組的內容是由架構定義的！例如 Intel 有一份[內建函式指南][intel-intr]，它將作為 `arch` 模組本身所有內容的指導方針。標準函式庫不會偏離架構定義的任何內建函式的命名或類型簽章。

例如，大多數 Intel 內建函式以 `_mm_` 或 `_mm256_` 開頭，分別對應 128 和 256 位元暫存器。雖然可能不那麼符合人體工學，但我們將堅持 Intel 的說法。請注意，根據 [RFC 2045][rfc2045]，所有內建函式也都是 `unsafe` 的。

架構定義的函式簽章通常以 C 類型表示。然而在 Rust 中，這些類型並不總是可用！取而代之的是，內建函式將以 Rust 特定的類型定義。有些類型很容易轉換，例如 `int32_t`，但在其他情況下，可能會按架構應用不同的映射。

目前 x86 內建函式的建議映射為：

| Intel 的說法    | Rust 類型 |
|-----------------|-----------|
| `void*`         | `*mut u8` |
| `char`          | `i8`      |
| `short`         | `i16`     |
| `int`           | `i32`     |
| `long long`     | `i64`     |
| `const int`     | `i32` [0] |

[0] 需要是編譯時期常數。

除了這些例外情況，x86 內建函式將完全按照 Intel 的定義來定義。這將需要在 `std::arch` 模組中為 SIMD 暫存器新增新類型！例如，這些新類型將都存在於 x86 平台的 `std::arch` 中：

* `__m128`
* `__m128d`
* `__m128i`
* `__m256`
* `__m256d`
* `__m256i`

（請注意，AVX-512 類型將在未來加入！）

在基礎架構方面，`std::arch` 的內容預期將繼續在 [`stdsimd` crate/repository][stdsimd] 中定義。這裡定義的內建函式通過嚴格的測試套件，包括針對上游架構定義的自動驗證、驗證 LLVM 生成正確的指令，以及每個內建函式至少一個執行時期測試，以確保它不僅能編譯，而且能產生正確的結果。預期穩定的內建函式將盡其所能地滿足這些標準。

目前在 x86 和 ARM 平台上，stdsimd crate 執行所有這些檢查，但這些檢查尚未在 PowerPC/MIPS/等平台上實作，不過那只是更多需要完成的工作！

預期 `std::arch` 的內容不會永遠保持靜態。相反，內建函式將繼續在 `stdsimd` 中實作，並進入 Rust 主儲存庫。例如目前沒有任何已實作的 AVX-512 內建函式，但這並不意味著我們不會實作它們！一旦實作，它們將遵循 Rust 發布模型穩定並包含在 libstd 中。

### `std::arch` 中的類型

值得密切關注 `std::arch` 中的類型。像 `__m128i` 這樣的類型旨在表示 x86 上的 128 位元打包 SIMD 暫存器，但沒有什麼能阻止您在程式中使用像 `Option<__m128i>` 這樣的類型！大多數通用容器等可能不是為打包 SIMD 類型而寫的，如果一旦在其中使用打包 SIMD 類型就停止工作，那就太遺憾了。

取而代之的是，`std::arch` 中定義的類型確實需要在「非標準」的情境中工作。例如 `Option<__m128i>` 在使用時不應產生編譯器錯誤或程式碼生成錯誤（它可能只是比您預期的慢）。這需要對這些引數的表示以及它們的 ABI 都格外小心。

在實作方面，這些打包 SIMD 類型是以 LLVM 中的「可攜式」向量來實作的。因此 LLVM 在許多情況下為我們正確處理了大部分這個邏輯，使這些類型在許多情境中編譯時不會出錯。然而，ABI 必須特殊處理，因為這是 LLVM 不總是幫助我們的地方。

Rust ABI 目前將被實作為所有相關的打包 SIMD 類型都透過*記憶體*傳遞，而不是按值傳遞。這意味著無論為函式啟用了哪些目標功能，一切都應該在如何跨越邊界傳遞打包 SIMD 引數等方面達成一致。

再次請注意，本節很大程度上是今天 Rust 中 SIMD 的實作細節，儘管它使得在各處不會彈出大量程式碼生成錯誤的情況下使用成為可能。

### `std::arch` 中的內建函式和常數引數

在 x86（和其他）平台上，有許多內建函式要求其引數是常數，而不是在執行時期決定的。例如 [`_mm_insert_pi16`][_mm_insert_pi16] 要求其第三個引數是一個常數值，其中只使用最低兩位元。然而，Rust 類型系統目前沒有穩定的方式來表達這些資訊。

最終我們可能會有某種形式的 `const` 引數或 `const` 機制，來保證這些函式以常數引數被呼叫和單態化，但目前本 RFC 提議採取更保守的前進路線。取而代之的是，我們暫時禁止使用非常數引數呼叫這些函式。在 [#48018][const-pr] 中原型化，`stdsimd` crate 將有一個不穩定的屬性，編譯器可以幫助提供這個保證。作為額外的預防措施，[#48078][const-pr2] 也實作了禁止獲取這些內建函式的函式指標，要求直接呼叫。

[const-pr]: https://github.com/rust-lang/rust/pull/48018
[const-pr2]: https://github.com/rust-lang/rust/pull/48078
[_mm_insert_pi16]: https://software.intel.com/sites/landingpage/IntrinsicsGuide/#text=insert_pi&expand=2973

希望這個限制將允許 `stdsimd` 與 Rust 未來的 const 強化世界向前相容，同時在此期間不妨礙這些內建函式的穩定。

### 可攜式打包 SIMD

所謂的「可攜式」打包 SIMD 類型目前在 [stdsimd] 和 [simd][simd-crate] crate 中都有實作。這些類型看起來像 `u8x16`，明確指定它們有多少個通道（在此例中為 16 個）以及每個通道的類型（在此例中為 `u8`）。這些類型旨在無條件可用（如 libstd 的其餘部分），並且在原生支援各種操作的平台上進行更積極的最佳化。

例如，`u8x16::add` 在 i586 和 i686 上的實作可能不同，在 ARM 上也完全不同。可攜式打包 SIMD 類型的想法是，它們在廣泛的平台範圍內代表了快速行為的廣泛交集。

本 RFC 預期既不包含也不排除在 Rust 中添加可攜式打包 SIMD 類型。預期即將到來的 RFC 將提議在 `std::simd` 模組中添加這些類型。這些類型將與可擴展向量類型正交，預計將在另一個不同的 RFC 中提議。然而，本 RFC 確實明確指定：

* 可攜式 SIMD 類型（打包和可擴展）將不用於內建函式。
* 每架構的 SIMD 類型將是與可攜式 SIMD 類型不同的類型。

換句話說，可攜式 SIMD 類型旨在完全與內建函式解耦。如果它們最終都被實作，那麼它們之間將有零成本的互通性，但兩者都不一定依賴對方。

[soundbug]: https://github.com/rust-lang/rust/issues/44367

### 本 RFC 中不穩定 MMX

本 RFC 明確提議省略 MMX 內建函式，即與 `__m64` 相關的那些。MMX 類型 `__m64` 和內建函式在很多方面都有些問題。已知的情況包括：

* [MMX 內建函式並不總是理想的][mmx1]
* [啟用 debuginfo 和 MMX 時發生 LLVM 程式碼生成錯誤][mmx2]
* [MMX 類型和 i586 的 LLVM 程式碼生成錯誤][mmx3]

[mmx1]: https://github.com/rust-lang/rust/pull/45367#issuecomment-337883136
[mmx2]: https://github.com/rust-lang-nursery/stdsimd/issues/246
[mmx3]: https://github.com/rust-lang-nursery/stdsimd/issues/300

由於這些問題沒有明確的結論，以及似乎缺乏穩定 MMX 內建函式的意願，`__m64` 和所有相關的內建函式**將不會透過本 RFC 穩定**。

## 缺點

[drawbacks]: #drawbacks

本 RFC 代表了對標準函式庫的*重大*添加，可能是我們有史以來最大的一次！因此，Rust 的替代實作可能很難趕上 rustc/LLVM 的所有 SIMD 內建函式。此外，「打包 SIMD 類型應該在任何地方都能工作」的語義在替代實作中可能過於難以實作。值得注意的是，[Cranelift][cranelift] 和 GCC 都支援打包 SIMD 類型。

[cranelift]: https://github.com/CraneStation/cranelift/

由於添加到標準函式庫的內容數量龐大，單獨仔細審查每個添加也是不可行的。雖然有一些自動驗證措施，但我們在穩定某些東西時不可避免地會犯錯誤。*修復*一個穩定化往往相當困難且代價高昂。

## 理由與替代方案
[alternatives]: #alternatives

多年來，Rust 中的 SIMD 經歷了相當多的迭代。本 RFC 盡可能從這些迭代中汲取，並試圖在暴露功能和允許我們以穩定方式實作所有內容之間取得平衡，以備未來多年使用（而且不阻礙我們更新 LLVM，例如）。儘管如此，我們也可以採取幾個替代方案。

### 架構介面中的可攜式類型

最初在 [stdsimd] crate 中嘗試在所有內建函式上使用可攜式類型。例如，而不是：

```rust
pub unsafe fn _mm_set1_epi8(val: i8) -> __m128i;
```

我們會改為定義

```rust
pub unsafe fn _mm_set1_epi8(val: i8) -> i8x16;
```

後者的定義對於 SIMD 初學者來說更容易閱讀（或至少我第一次看到 `__m128i` 時目瞪口呆）。

然而，這種方法的缺點是 Intel 不是在告訴我們該怎麼做。雖然這聽起來很簡單，但本 RFC 提議以穩定的方式向標準函式庫添加**數千個**函式。任何一個人（甚至整個 libs 團隊）都無法仔細審查所有函式並評估是否應用了正確的簽章（即是 `i8x16` 還是 `i16x8`？）

此外，並非所有來自 Intel 的內建函式實際上都有一個可攜式類型的解釋。例如，某些內建函式接受一個整數常數，當為 0 時，將輸入解釋為 `u8x16`，當為 1 時，解釋為 `u16x8`（作為範例）。這實際上意味著在所有情況下，使用哪種可攜式類型並沒有一個正確的選擇。

因此，提議在所有內建函式中使用確切的架構類型，而不是可攜式類型。這為我們提供了更容易的穩定化路線（「確保它與 Intel 所說的一致」），以及不需要解釋 Intel 的做法並嘗試找到最合適的類型。

目前 `stdsimd` 維護者和使用者都有興趣在 crates.io 上暴露一個「更好類型」的 SIMD API，它建立在這裡提議穩定的內建函式之上。

### 穩定 SIMD 實作細節

本 RFC 大部分內容的另一個替代方案是允許對 LLVM 內部進行更原始的存取。例如穩定 `#[repr(simd)]` 或寫 `extern "platform-intrinsics" { ... }` 或 `#[link_llvm_intrinsic...]` 的能力。這確實是一個*小得多*的待穩定表面積（即不是數千個內建函式）。

然而，決定反對這條路線，原因如下：

* 這樣的原始介面可能會隨著時間推移而改變，因為它們只是代表了 LLVM 在當前時間點的狀態，而不是 LLVM 未來想要做的事情。
* rustc 的替代實作或像 [Cranelift][cranelift] 這樣的替代 rustc 後端，可能不會暴露 LLVM 提供的相同功能，或者在替代後端中實作這些介面可能比在 LLVM 中困難得多。

[cranelift]: https://github.com/CraneStation/cranelift/

因此，預期不是暴露原始構建塊（並允許 `stdsimd` 存在於 crates.io 上），而是將 `stdsimd` 引入標準函式庫，並將其作為 Rust 中 SIMD 的穩定介面暴露。

## 未解決的問題
[unresolved]: #unresolved-questions

目前穩定 SIMD 有許多未解決的問題，這些問題不構成嚴重的阻礙，也可能希望被視為開放的錯誤，而不是阻礙穩定化：

### 依賴未匯出的 LLVM API

由 `cfg!` 和 `#[cfg]` 執行的靜態偵測目前依賴於 [Rust 特定的 LLVM 補丁][llvm-patch]。LLVM 內部了解功能的層次結構等。例如，如果您以 `-C target-feature=+avx2` 編譯，那麼 `cfg!(target_feature = "sse2")` 也需要解析為 `true`。然而 rustc 不了解這些功能，並依賴透過 LLVM 學習這些資訊。

不幸的是，LLVM 實際上並沒有為我們匯出這些資訊（據我們所知）。因此，我們有一個[本地補丁][llvm-patch]，它為我們暴露了這些資訊。這個實作細節的後果是，當針對系統 LLVM 編譯時，`cfg!` 巨集與 `-C target-feature` 或 `-C target-cpu` 旗標一起使用時可能無法正確工作。

看起來 clang 在這方面[供應商化和/或複製][clang]了 LLVM 的功能。rustc 可以做同樣的事情，但也可能是在上游 LLVM 中暴露這些資訊的一個選項。到目前為止，似乎還沒有嘗試將此補丁上游到 LLVM 本身。

[llvm-patch]: https://github.com/rust-lang/llvm/commit/68e1e29618b2bd094d82faac16cf8e89959bbd68
[clang]: https://github.com/llvm-mirror/clang/blob/679d846fcc73bd213347785185006d591698a132/lib/Basic/Targets/X86.cpp

### `extern` 函式中的打包 SIMD 類型不健全

打包 SIMD 類型在 Rust 中的 ABI 以及它們如何在函式之間傳遞方面受到特別關注，特別是確保它們在整個 Rust 程式中正確工作。然而，透過記憶體傳遞函式呼叫的「修復」只應用於「Rust」ABI，而不是任何其他函式 ABI。

這個變更的後果是，如果您改為將所有函式標記為 `extern`，那麼[相同的錯誤][soundbug]將會出現。可能可以實作某種「lint」或編譯器錯誤來在短期內禁止這種情況。我們也可能將此作為已知的錯誤暫時接受。

### 如果我們錯了怎麼辦？

儘管 `stdsimd` crate 有 CI 基礎架構，但我們似乎不可避免地在某個時候會弄錯一個內建函式。在那種情況下我們該怎麼辦？這種情況在某種程度上類似於 `libc` crate，但在那裡您可以在下游修復問題（只需有一個更正的類型/定義），對於廠商內建函式來說就沒那麼容易了。

目前看來，我們唯一的辦法是在函式名稱上添加 `2` 後綴或以其他方式指出有一個更正的版本，但這並不總是最好的...
