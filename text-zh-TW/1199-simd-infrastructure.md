> 本文為 [RFC 1199](https://rust-lang.github.io/rfcs/1199-simd-infrastructure.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: repr_simd, platform_intrinsics, cfg_target_feature
- Start Date: 2015-06-02
- RFC PR: [rust-lang/rfcs#1199](https://github.com/rust-lang/rfcs/pull/1199)
- Rust Issue: [rust-lang/rust#27731](https://github.com/rust-lang/rust/issues/27731)

## 摘要

為建構強大的 SIMD 功能奠定基礎架構。

## 動機

SIMD（單指令多資料，Single-Instruction Multiple-Data）是現代高效能應用程式的重要組成部分。大多數用於此類任務的 CPU 提供專用硬體和指令，能在單一指令中對多個值進行操作，而暴露這些能力是低階語言的重要特性。

本 RFC 為建構良好的 SIMD 功能奠定基礎，但並不完整填充所有內容。此處的目標是提供原始型別，以及在各平台上存取原始指令的能力。

（本 RFC 的早期版本曾以 [pre-RFC](https://internals.rust-lang.org/t/pre-rfc-simd-groundwork/2343) 的形式討論過。）

### 這段程式碼放在哪裡？也就是為何不放在 `std` 中？

本 RFC 聚焦於在外部 crate 中建構穩定、強大的 SIMD 功能，而非 `std`。

這使得利用 Rust 現有的 `cfg` 系統來支援「偶爾」可用的功能變得容易許多。`std` 無法根據最終產物所使用的目標特性來有條件地提供 API。在每種設定下都編譯 `std` 顯然不切實際。因此，若要放在 `std` 中，就需要某種高度延遲的 `cfg` 系統來支援這類條件式 API 暴露。

有了外部 crate，我們可以利用 `cargo` 現有的建置基礎架構：以某些目標特性編譯時，會以這些特性啟用後重新編譯。


## 詳細設計

設計分為三個部分，全部都在穩定化的路徑上：

- 型別（`feature(repr_simd)`）
- 操作（`feature(platform_intrinsics)`）
- 平台偵測（`feature(cfg_target_feature)`）

整體概念是避免效能斷崖，使 Rust 中的 intrinsic 呼叫最好能對應到一個 CPU 指令，或者若不能，則對應到執行給定操作所需的「最佳」指令序列。這意味著需要暴露大量平台特定細節，因為各平台行為差異很大：跨架構系列（x86、x86-64、ARM、MIPS……），甚至在同一系列內也有差異（x86-64 的 Skylake、Haswell、Nehalem……）。

許多平台確實共享一個 SIMD 功能的通用核心，但本 RFC 不試圖提取它，它只是在建置工具，這些工具之後可以被包裝成更統一的 API。


### 型別

新增一個屬性：`repr(simd)`。

```rust
#[repr(simd)]
struct f32x4(f32, f32, f32, f32);

#[repr(simd)]
struct Simd2<T>(T, T);
```

`simd` `repr` 可以附加到結構體上，並會使該結構體被編譯為 SIMD 向量。它可以是泛型的，但要求任何完全單型化（monomorphised）的型別實例只由單一「原始」型別重複若干次組成。

`repr(simd)` 可能不會強制要求任何特徵約束存在，或在泛型 `repr(simd)` 型別的型別檢查層級做正確的事。因此，可能會讓程式碼產生器報錯（類似舊的 `transmute` 大小錯誤），但這在實際使用中不會造成問題：包裝此功能的函式庫會在上層建立型別安全性（即泛型 `repr(simd)` 型別會使用某個 `unsafe` 特徵作為約束，該特徵設計為只由能正常運作的型別來實作）。

為型別加上 `repr(simd)` 可能會根據平台行為增加其最小/偏好對齊方式。（例如，x86 希望其 128 位元 SSE 向量以 128 位元對齊。）

### 操作

CPU 廠商通常為其 CPU 特定操作提供「標準」C 標頭檔，例如 [`arm_neon.h`][armneon] 和 [x86(-64) 的 `...mmintrin.h` 標頭][x86]。

[armneon]: http://infocenter.arm.com/help/topic/com.arm.doc.ihi0073a/IHI0073A_arm_neon_intrinsics_ref.pdf
[x86]: https://software.intel.com/sites/landingpage/IntrinsicsGuide

所有這些都會以與廠商建議非常相似的名稱暴露為編譯器 intrinsic（唯一差異是某種形式的手動命名空間，例如以 CPU 目標為前綴），可透過帶有適當 ABI 的 `extern` 區塊來載入。這個 intrinsic 子集將會在穩定化的路徑上（也就是說，可以在穩定版程式碼中以 `extern` 「匯入」它們），且不會由 `std` 匯出。

範例：

```rust
extern "platform-intrinsic" {
    fn x86_mm_abs_epi16(a: Simd8<i16>) -> Simd8<i16>;
    // ...
}
```

這些全部使用完全具體的型別，這是這些 intrinsic 的核心介面：本質上它只是允許程式碼精確指定要使用的 CPU 指令。這些 intrinsic 實際上只在 Rust 目標 CPU 的一個子集上有效，若在不支援它們的平台上呼叫，將導致編譯時錯誤。簽章會進行型別檢查，但採用「鴨子型別」方式：它只確保型別是具有適當長度和元素型別的 SIMD 向量，不會強制要求特定的名義型別（nominal type）。

注意：結構型別（structural typing）只用於宣告：如果一個 SIMD intrinsic 宣告接受型別 `X`，就必須始終以 `X` 來呼叫，即使其他型別在結構上等同於 `X`。此外，在簽章中，結構上必須相等的 SIMD 型別也必須在名義上相等。即，如果 `add_...` 都參照同一個用於加法 SIMD 位元組向量的 intrinsic：

```rust
// (same length)
struct A(u8, u8, ..., u8);
struct B(u8, u8, ..., u8);

extern "platform-intrinsic" {
    fn add_aaa(x: A, y: A) -> A; // ok
    fn add_bbb(x: B, y: B) -> B; // ok
    fn add_aab(x: A, y: A) -> B; // error, expected B, found A
    fn add_bab(x: B, y: A) -> B; // error, expected A, found B
}

fn double_a(x: A) -> A {
    add_aaa(x, x)
}
fn double_b(x: B) -> B {
    add_aaa(x, x) // error, expected A, found B
}
```

另外還會有一小組跨平台操作，這些操作要麼在各處都能高效支援，要麼非常有用。這些不一定對應到單一指令，但會盡可能高效地進行填充（shimmed）。

- 洗牌（shuffle）及提取/插入元素
- 比較
- 算術運算
- 轉換

所有這些 intrinsic 都透過 `extern` 指令匯入，過程類似於 `transmute` 等預先存在的 intrinsic，但 SIMD 操作是在特殊 ABI 下提供的：`platform-intrinsic`。此 ABI 的使用（以及 intrinsic 的使用）最初受 `platform_intrinsics` 特性名稱的 feature gate 保護。為何用 `platform-intrinsic` 而不是 `simd-intrinsic`？因為可能有一些非 SIMD 的平台特定指令也值得暴露（例如，Intel 定義了一個對應 `ADC` 指令的 `_addcarry_u32` intrinsic）。

#### 洗牌與元素操作

SIMD 最強大的特性之一是能夠重新排列向量中的資料，有時能帶來超線性的速度提升。因此，洗牌被普遍暴露：代表任意洗牌的 intrinsic。

這可能會根據洗牌方式違反「每個 intrinsic 一個指令」的原則，但重新排列 SIMD 向量極為有用，提供直接的 intrinsic 能讓編譯器（a）代替程式設計師合成最佳（短）指令序列來達成給定的洗牌，以及（b）在不必了解每個平台特定洗牌 intrinsic 細節的情況下追蹤資料流向。

```rust
extern "platform-intrinsic" {
    fn simd_shuffle2<T, U>(v: T, w: T, idx: [i32; 2]) -> U;
    fn simd_shuffle4<T, U>(v: T, w: T, idx: [i32; 4]) -> U;
    fn simd_shuffle8<T, U>(v: T, w: T, idx: [i32; 8]) -> U;
    fn simd_shuffle16<T, U>(v: T, w: T, idx: [i32; 16]) -> U;
    // ...
}
```

原始定義只在單型化時期進行有效性檢查，確保 `T` 和 `U` 是具有相同元素型別的 SIMD 向量，`U` 具有適當的長度等。函式庫可以使用特徵來確保型別檢查器也能強制執行這些約束。

此方法在型別「安全性」/程式碼產生錯誤方面與向量本身類似。

這些操作的語義如下：

```rust
// vector of double length
let z = concat(v, w);

return [z[idx[0]], z[idx[1]], z[idx[2]], ...]
```

索引陣列 `idx` 必須是編譯時常數。超出範圍的索引會產生錯誤。

類似地，還提供了在向量中插入/提取元素的 intrinsic，以盡可能將 SIMD 向量建模為實際的 CPU 暫存器：

```rust
extern "platform-intrinsic" {
    fn simd_insert<T, Elem>(v: T, i0: u32, elem: Elem) -> T;
    fn simd_extract<T, Elem>(v: T, i0: u32) -> Elem;
}
```

`i0` 索引不必是常數。這些分別等同於 `v[i0] = elem` 和 `v[i0]`。它們的型別檢查方式與洗牌類似。

#### 比較

比較透過 intrinsic 實作。原始簽章如下：

```rust
extern "platform-intrinsic" {
    fn simd_eq<T, U>(v: T, w: T) -> U;
    fn simd_ne<T, U>(v: T, w: T) -> U;
    fn simd_lt<T, U>(v: T, w: T) -> U;
    fn simd_le<T, U>(v: T, w: T) -> U;
    fn simd_gt<T, U>(v: T, w: T) -> U;
    fn simd_ge<T, U>(v: T, w: T) -> U;
}
```

這些在程式碼產生期間的型別檢查方式與洗牌類似：確保 `T` 和 `U` 具有相同的長度，且 `U` 具有適當的「布林」特性。函式庫可以使用特徵來確保型別檢查器也能強制執行這些約束。

#### 算術運算

將為加法和乘法等算術操作提供 intrinsic。

```rust
extern "platform-intrinsic" {
    fn simd_add<T>(x: T, y: T) -> T;
    fn simd_mul<T>(x: T, y: T) -> T;
    // ...
}
```

這些在程式碼產生時期會檢查元素型別是否正確：

- `add`、`sub`、`mul`：任何浮點數或整數型別
- `div`：任何浮點數型別
- `and`、`or`、`xor`、`shl`（左移）、`shr`（右移）：任何整數型別

（整數型別為 `i8`、…、`i64`、`u8`、…、`u64`，浮點數型別為 `f32` 和 `f64`。）

#### 為何不用內聯組合語言（inline asm）？

提供 intrinsic 的另一個替代方案是改用內聯組合語言來暴露每個 CPU 指令。然而，這種方法本質上只有一個優點（避免定義 intrinsic），卻有幾個缺點，例如：

- 組合語言對最佳化器來說通常是黑盒，會阻礙最佳化，如代數化簡/轉換，
- 程式設計師必須手動合成正確的操作序列來達成給定的洗牌，而通用洗牌 intrinsic 讓編譯器代為處理（注意：意圖是程式設計師仍然可以存取平台特定操作，以應對編譯器合成結果不夠理想的情況），
- 內聯組合語言目前在 Rust 中尚未穩定，在近期也沒有強烈推動讓它穩定的壓力（雖然這可能會改變）。

手寫組合語言的優點，如指令排程和暫存器分配，並不適用於替代 intrinsic 的（通常是）單指令 `asm!` 區塊（這些區塊需要設計成讓編譯器完全控制暫存器分配，否則結果只會更差）。手寫組合語言相對於 intrinsic 的那些可能優勢，只有在撰寫較長的原始組合語言區塊時才會體現，即某個內部迴圈作為單一 asm 區塊撰寫時可能比使用 intrinsic 更快。

### 平台偵測

高效 SIMD 功能的可用性非常細緻，我們目前的 `cfg(target_arch = "...")` 不夠精確。本 RFC 提議一個 `target_feature` `cfg`，會被設定為已知被精確目標支援的架構特性，例如：

- 預設的 x86-64 編譯基本上只會設定 `target_feature = "sse"` 和 `target_feature = "sse2"`
- 以 `-C target-feature="+sse4.2"` 編譯會設定 `target_feature = "sse4.2"`、`target_feature = "sse.4.1"`、…、`target_feature = "sse"`
- 在現代 CPU 上以 `-C target-cpu=native` 編譯可能會設定 `target_feature = "avx2"`、`target_feature = "avx"`、…

`target_feature` 的可能值將是一個選定的白名單，不一定涵蓋 LLVM 所理解的所有特性。還有其他非 SIMD 特性也可能設定 `target_feature`，例如 x86/x86-64 的 `popcnt` 和 `rdrnd`。

有了 `cfg_if!` 巨集，它展開為第一個滿足條件的 `cfg`（類似 [@alexcrichton 的 `cfg-if`][cfg-if]），程式碼可能看起來像這樣：

[cfg-if]: https://crates.io/crates/cfg-if

```rust
cfg_if_else! {
    if #[cfg(target_feature = "avx")] {
        fn foo() { /* use AVX things */ }
    } else if #[cfg(target_feature = "sse4.1")] {
        fn foo() { /* use SSE4.1 things */ }
    } else if #[cfg(target_feature = "sse2")] {
        fn foo() { /* use SSE2 things */ }
    } else if #[cfg(target_feature = "neon")] {
        fn foo() { /* use NEON things */ }
    } else {
        fn foo() { /* universal fallback */ }
    }
}
```

## 擴充

- scatter/gather 操作允許（部分）對 SIMD 指標向量進行操作。這需要允許在 `repr(simd)` 型別中使用指標（/參考？）。
- 允許（並在型別檢查以外的所有情況下忽略）`repr(simd)` 結構體中的零大小型別，以允許為它們加上標記型別。
- 洗牌 intrinsic 的型別檢查可以更寬鬆（即不要求回傳第二個型別參數），以在與泛型 simd 型別結合時提供更好的型別安全性：

      #[repr(simd)] struct Simd2<T>(T, T);
      extern "platform-intrinsic" {
          fn simd_shuffle2<T, U>(x: T, y: T, idx: [u32; 2]) -> Simd2<U>;
      }

  這應該是向後相容的泛化。

## 替代方案

- Intrinsic 也可以按 ABI 命名空間劃分，例如 `extern "x86-intrinsic"`、`extern "arm-intrinsic"`。
- 可以對洗牌提供更多語法支援，可以是真正的語法，或使用語法擴充。後者可能看起來像：`shuffle![x, y, i0, i1, i2, i3, i4, ...]`。然而，這要求洗牌僅限於單一型別（即 `Simd4<T>` 只能洗牌為 `Simd4<T>`，不能洗牌為其他型別），或某種型別合成。編譯器必須以某種方式計算出回傳值：

  ```rust
  let x: Simd4<u32> = ...;
  let y: Simd4<u32> = ...;

  // reverse all the elements.
  let z = shuffle![x, y, 7, 6, 5, 4, 3, 2, 1, 0];
  ```

  `z` 應當是 `Simd8<u32>`，但編譯器如何知道這一點並不顯而易見。`repr(simd)` 方法意味著可能有多個具有 `Simd8<u32>` 形狀的 SIMD 向量型別（或者實際上可能一個都沒有）。
- 有了型別層級整數，可以只用一個洗牌 intrinsic：

     fn simd_shuffle<T, U, const N: usize>(x: T, y: T, idx: [u32; N]) -> U;

  注意：之後可以將其作為額外的 intrinsic 新增（並可能棄用 `simd_shuffleNNN` 形式）。
- 型別層級值可以更普遍地應用：由於洗牌索引必須是編譯時常數，洗牌可以是：

      fn simd_shuffle<T, U, const N: usize, const IDX: [u32; N]>(x: T, y: T) -> U;

- 除了平台偵測，還可以有特性偵測（例如「平台支援等同於 x86 `DPPS` 的功能」），但可能沒有足夠多的跨平台共通性使其值得實作。（每個「特性」本質上都會是平台特定的 `cfg`。）
- 在除錯模式下像純量版本一樣檢查向量運算子。
- 使固定長度陣列可以加上 `repr(simd)`（透過直接展開），這樣，`#[repr(simd)] struct u32x4([u32; 4]);` 和 `#[repr(simd)] struct f64x8([f64; 4], [f64; 4]);` 等形式就能運作。如果/當我們允許泛型長度時，這將最為有用：`#[repr(simd)] struct Simd<T, n>([T; n]);`
- 對泛型 `#[repr(simd)]` 型別和泛型 intrinsic 有 100% 保證的型別安全性。這可能需要一組相對複雜的特徵（需要編譯器整合）。

## 未解決的問題

- 整數向量是否應該自動獲得除法？大多數 CPU 不支援向量除法。
- 越界的洗牌和插入/提取索引應如何處理？
