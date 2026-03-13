> 本文為 [RFC 2045](https://rust-lang.github.io/rfcs/2045-target-feature.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `target_feature` / `cfg_target_feature` / `cfg_feature_enabled`
- Start Date: 2017-06-26
- RFC PR: [rust-lang/rfcs#2045](https://github.com/rust-lang/rfcs/pull/2045)
- Rust Issue: [rust-lang/rust#44839](https://github.com/rust-lang/rust/issues/44839)

## 動機與摘要
[summary]: #summary

`x86_64` 或 `ARMv8` 等架構定義了所有 CPU 必須支援的最低公分母指令集，但許多 CPU 透過向量指令集（[AVX](https://en.wikipedia.org/wiki/Advanced_Vector_Extensions)）、位元運算指令集（[BMI](https://en.wikipedia.org/wiki/Bit_Manipulation_Instruction_Sets)）以及/或加密指令集（[AES](https://en.wikipedia.org/wiki/AES_instruction_set)）來加以擴充。預設情況下，Rust 編譯器會產生可移植的二進位檔，能在特定架構的所有 CPU 上執行。若使用者確知二進位檔將在哪些 CPU 上執行，可透過編譯器旗標 `--target-feature` 和 `--target-cpu` 允許編譯器使用這些額外的指令集。在不相容的 CPU 上執行這些二進位檔屬於未定義行為。目前，這些使用者在穩定版 Rust 中無法：

- 在編譯期判斷哪些功能可用，以及
- 在執行期判斷哪些功能可用，以及
- 在同一個二進位檔中嵌入針對不同功能集的程式碼，

從而讓程式能根據可用功能使用不同的演算法，並允許可移植的 Rust 二進位檔在特定架構的多個 CPU 系列上高效執行。

本 RFC 的目標是擴充 Rust 語言來解決這三個問題，並透過新增以下三項語言功能來達成：

- **編譯期功能偵測**：使用設定巨集 `cfg!(target_feature = "avx2")` 來偵測某個功能在當前脈絡中是否啟用（`#![cfg(target_feature = "avx2")]` 等），
- **執行期功能偵測**：使用 `cfg_feature_enabled!("avx2")` API 來偵測目前主機是否支援該功能，以及
- **無條件程式碼生成**：使用函式屬性 `#[target_feature(enable = "avx2")]` 允許編譯器在假設此程式碼只會在支援該功能的主機上執行的前提下生成程式碼。

## 詳細設計
[design]: #detailed-design

### 目標功能

每個 rustc 目標都有一組預設的目標功能，可透過後端編譯選項加以控制。各目標的目標功能應由編譯器和後端（例如 LLVM）提供說明文件。

本 RFC 不會向語言新增任何目標功能，但規定了新增目標功能的流程。每個目標功能必須：

- 在其專屬的 mini-RFC、RFC 或 rustc-issue 中提案，並經過 FCP 期間，
- 有其專屬的功能閘控巨集，格式為 `target_feature_feature_name`（其中 `feature_name` 應替換為功能名稱）。
- 在可能的情況下，可透過 `cfg_feature_enabled!("name")` API 在執行期偵測。
- 說明某些後端特定的編譯選項是否應啟用該功能。

若要在夜間版本上使用不穩定的目標功能，Crate 必須依照慣例選擇加入，例如撰寫 `#![allow(target_feature_avx2)]`。由於目前尚未強制要求，將給予一個完整發布週期的寬限期，在此期間違反將產生軟性錯誤，之後才會轉為硬性錯誤。

### 後端編譯選項

目前有兩種方式可在穩定版 Rust 中將目標功能資訊傳遞給 rustc 的程式碼生成後端。

- `-C --target-feature=+/-backend_target_feature_name`：其中 `+/-` 會在整個 Crate 的平台預設功能集中新增/移除功能。

- `-C --target-cpu=backend_cpu_name`：將 Crate 的預設功能集變更為 `backend_cpu_name` 所啟用的所有功能。

這兩個選項在穩定版 Rust 中可用，並已事實上穩定化。其語義是 LLVM 特定的，取決於 LLVM 實際對功能的處理方式。

本 RFC 提議保留這些選項「現狀不變」，並新增一個編譯器選項 `--enable-features="feature0,feature1,..."`（類似的 `--disable-features` 在「未來延伸」章節中討論），該選項僅支援已穩定化的目標功能。

這讓我們在選擇不同於 LLVM 後端所提供的功能名稱和語義時，仍能保持向後相容性。

`--enable-features=feature-list` 的效果是為 Crate 的所有函式隱式啟用所有功能。也就是說，在 Crate 的任何地方，巨集 `cfg!(target_feature = "feature")` 和 `cfg_feature_enabled!("feature")` 的值均為 `true`。

後端編譯選項 `-C --target-feature/--target-cpu` 是否也會啟用某些已穩定化的功能，應由建議穩定化特定目標功能的 RFC 來決定。

### 無條件程式碼生成：`#[target_feature]`

（注意：函式屬性 `#[target_feature]` 類似於 clang 和 gcc 的
[`__attribute__ ((__target__ ("feature")))`](https://clang.llvm.org/docs/AttributeReference.html#target-gnu-target)。）

本 RFC 引入一個僅適用於 `unsafe` 函式的函式屬性：[`#[target_feature(enable = "feature_list")]`](https://github.com/rust-lang/rust/pull/38079)（類似的 `#[target_feature(disable = "feature_list")]` 在「未來延伸」章節中討論）：

- 此屬性將函式的功能集_擴充_至其預設功能集之外，_允許_編譯器在假設該函式的程式碼只會在支援其功能集的硬體上執行的前提下生成程式碼。
- 在不支援其功能的目標上呼叫函式是_未定義行為_（參見「關於 `#[target_feature]` 的不安全性」章節）。
- 在不支援所有函式功能的脈絡中，編譯器不會內聯這些函式。
- 在 `#[target_feature(enable = "feature")]` 函式中，`cfg!(target_feature = "feature")` 和 `cfg_feature_enabled!("feature")` 的值始終為 `true`（否則未定義行為已然發生）。

注意 0：目前的 RFC 不會在穩定版 Rust 中引入任何 ABI 問題。部分不穩定語言功能的 ABI 問題將在「未解決問題」章節中探討。

注意 1：函式擁有其定義所在 Crate 的功能，加上/減去 `#[target_feature]` 註解。當且僅當函式被內聯到擴充其功能集的脈絡中時，編譯器才允許使用此擴充的功能集為函式生成程式碼（附注：反向情況禁止內聯）。

**範例 0（基本用法）：**

本範例示範如何結合 `#[target_feature]` 與執行期功能偵測，根據 CPU 在執行期支援的功能分發至不同的函式實作：

```rust
// This function will be optimized for different targets
#[inline(always)] fn foo_impl() { ... }

// This generates a stub for CPUs that support SSE4:
#[target_feature(enable = "sse4")] unsafe fn foo_sse4() {
    // Inlining `foo_impl` here is fine because `foo_sse4`
    // extends `foo_impl` feature set
    foo_impl()
}

// This generates a stub for CPUs that support AVX:
#[target_feature(enable = "avx")] unsafe fn foo_avx() { foo_impl() }

// This function returns the best implementation of `foo` depending
// on which target features the host CPU does support at run-time:
fn initialize_global_foo_ptr() -> fn () -> () {
    if cfg_feature_enabled!("avx") {
      unsafe { foo_avx }
    } else if cfg_feature_enabled!("sse4") {
      unsafe { foo_sse4 }
    } else {
      foo_impl // use the default version
    }
}

// During binary initialization we can set a global function pointer
// to the best implementation of foo depending on the features that
// the CPU where the binary is running does support:
lazy_static! {
    static ref GLOBAL_FOO_PTR: fn() -> () = {
        initialize_foo()
    };
}
// ^^ note: the ABI of this function pointer is independent of the target features


fn main() {
  // Finally, we can use the function pointer to dispatch to the best implementation:
  global_foo_ptr();
}
```

**範例 1（內聯）：**

```rust
#[target_feature(enable = "avx")] unsafe fn foo();
#[target_feature(enable = "avx")] #[inline] unsafe fn baz(); // OK
#[target_feature(enable = "avx")] #[inline(always)] unsafe fn bar(); // OK

#[target_feature(enable = "sse3")]
unsafe fn moo() {
  // This function supports SSE3 but not AVX
  if cfg_feature_enabled!("avx") {
      foo(); // OK: foo is not inlined into moo
      baz(); // OK: baz is not inlined into moo
      bar();
      // ^ ERROR: bar cannot be inlined across mismatching features
      // did you meant to make bar #[inline] instead of #[inline(always)]?
      // Note: the logic to detect this is the same as for the call
      // to baz, but in this case rustc must emit an error because an
      // #[inline(always)] function cannot be inlined in this call site.
  }
}
```

### 條件式編譯：`cfg!(target_feature)`

[`cfg!(target_feature = "feature_name")`](https://github.com/rust-lang/rust/issues/29717) 巨集允許在編譯期查詢目標功能是否在當前脈絡中啟用。若功能已啟用則回傳 `true`，否則回傳 `false`。

在標注了 `#[target_feature(enable = "feature_name")]` 的函式中，若為該函式生成的程式碼確實使用了該功能，則 `cfg!(target_feature = "feature_name")` 巨集展開為 `true`（[目前的 bug](https://github.com/rust-lang/rust/issues/42515)）。

注意：`cfg!(target_feature)` 的精確度是一個「未解決問題」（參見下方章節）。理想情況下，當 `cfg!(target_feature)` 在不支援該功能的函式中使用，但該函式被內聯到支援該功能的脈絡中時，應準確回傳 `true`，也就是盡可能精確，使使用者始終能獲得最高效的演算法，但這是否可行仍是未解決的問題。

若使用 `#![cfg(target_feature)]`，這可能導致單態化時產生錯誤；但若使用 `if cfg!(target_feature)` 則不會，因為在此情況下所有分支都需要正確通過型別檢查。

我們可能會隨著編譯器的改進，對此 RFC 補充更具體的語義。

**範例 3（條件式編譯）：**

```rust
fn bzhi_u32(x: u32, bit_position: u32) -> u32 {
    // Conditional compilation: both branches must be syntactically valid,
    // but it suffices that the true branch type-checks:
    #[cfg(target_feature = "bmi2")] {
        // if this code is being compiled with BMI2 support, use a BMI2 instruction:
        unsafe { intrinsic::bmi2::bzhi(x, bit_position) }
    }
    #[cfg(not(target_feature = "bmi2"))] {
        // otherwise, call a portable emulation of the BMI2 instruction
        portable_emulation::bzhi(x, bit_position)
    }
}

fn bzhi_u64(x: u64, bit_position: u64) -> u64 {
    // Here both branches must type-check and whether the false branch is removed
    // or not is left up to the optimizer.
    if cfg!(target_feature = "bmi2") {  // `cfg!` expands to `true` or `false` at compile-time
        // if target has the BMI2 instruction set, use a BMI2 instruction:
        unsafe { intrinsic::bmi2::bzhi(x, bit_position) }
        // ^^^ NOTE: this function cannot be inlined unless `bzhi_u64` supports
        // the required features
    } else {
        // otherwise call an algorithm that emulates the instruction:
        portable_emulation::bzhi(x, bit_position)
    }
}
```

**範例 4（`#[target_feature]` 中 `cfg!` 的值）：**

```rust
#[target_feature("+avx")]
unsafe fn foo() {
  if cfg!(target_feature = "avx") { /* this branch is always taken */ }
  else { /* this branch is never taken */ }
  #[cfg(not(target_feature = "avx"))] {
    // this is dead code
  }
}
```

### 執行期功能偵測

為 `unsafe` 函式（標注了 `#[target_feature]`）撰寫安全包裝需要執行期功能偵測。本 RFC 向標準函式庫新增以下巨集：

- `cfg_feature_enabled!("feature") -> bool-expr`

語義如下：「若當前程式碼執行所在的主機硬體支援 `"feature"`，則 `cfg_feature_enabled!` 展開的 `bool-expr` 值為 `true`，否則為 `false`。」

若結果在編譯期已知，巨集方式允許直接展開結果而無需執行任何執行期偵測。本 RFC 不保證一定如此，但[目前的實作](https://github.com/rust-lang-nursery/stdsimd)確實這樣做。

本 RFC 中已多次展示使用執行期功能偵測的範例，實際上就是這樣。

若執行期功能偵測的 API 在穩定化前出現爭議，則需要合併一個專注於執行期功能偵測的後續 RFC，以阻擋本 RFC 的穩定化。

## 如何教學
[how-we-teach-this]: #how-we-teach-this

這個主題分為低層次和高層次兩個部分。

**範例 5（目標功能的高層次用法）：**

**注意**：`ifunc` 不屬於本 RFC，只是說明可以在其上構建什麼的範例。

高層次部分包含 `ifunc` 函式屬性，以程序巨集實作（其中一些巨集[已經](https://github.com/alexcrichton/cfg-specialize/blob/master/cfg-specialize-macros)[存在](https://github.com/parched/runtime-target-feature-rs)）：

```rust
#[ifunc("default", "sse4", "avx", "avx2")]  //< MAGIC
fn foo() {}

fn main() {
  foo(); // dispatches to the best implementation at run-time
  #[cfg(target_feature = "sse4")] {
    foo(); // dispatches to the sse4 implementation at compile-time
  }
}
```

以下範例涵蓋 `ifunc` 可能展開的內容。

**範例 6（ifunc 展開）：**

```rust
// Copy-pastes "foo" and generates code for multiple target features:
unsafe fn foo_default() { ...foo tokens... }
#[target_feature(enable = "sse4")] unsafe fn foo_sse4() { ...foo tokens... }
#[target_feature(enable = "avx")]  unsafe fn foo_avx() { ...foo tokens... }
#[target_feature(enable = "avx2")] unsafe fn foo_avx2() { ...foo tokens... }

// Initializes `foo` on binary initialization
static foo_ptr: fn() -> () = initialize_foo();

fn initialize_foo() -> typeof(foo) {
    // run-time feature detection:
    if cfg_feature_enabled!("avx2")  { return unsafe { foo_avx2 } }
    if cfg_feature_enabled!("avx")  { return unsafe { foo_avx } }
    if cfg_feature_enabled!("sse4")  { return unsafe { foo_sse4 } }
    foo_default
}

// Wrap foo to do compile-time dispatch
#[inline(always)] fn foo() {
  #[cfg(target_feature = "avx2")]
  { unsafe { foo_avx2() } }
  #[cfg(and(target_feature = "avx"), not(target_feature = "avx2")))]
  { unsafe { foo_avx() } }
  #[cfg(and(not(target_feature = "sse4")), not(target_feature = "avx")))]
  { unsafe { foo_sse4() } }
  #[cfg(not(target_feature = "sse4"))]
  { foo_ptr() }
}
```

注意這個問題有許多解決方案，各有不同的取捨，但這些都可以在程序巨集中探索。在包裝 `unsafe` 的內建函式時，可以使用條件式編譯來建立零成本包裝：

**範例 7（目標功能的三層方法）：**

```rust
// Raw unsafe intrinsic: in LLVM, std::intrinsic, etc.
// Calling this on an unsupported target is undefined behavior.
extern "C" { fn raw_intrinsic_function(f64, f64) -> f64; }

// Software emulation of the intrinsic,
// works on all architectures.
fn software_emulation_of_raw_intrinsic_function(f64, f64) -> f64;

// Safe zero-cost wrapper over the intrinsic
// (i.e. can be inlined)
fn my_intrinsic(a: f64, b: f64) -> f64 {
  #[cfg(target_feature = "some_feature")] {
    // If "some_feature" is enabled, it is safe to call the
    // raw intrinsic function
    unsafe { raw_intrinsic_function(a, b) }
  }
  #[cfg(not(target_feature = "some_feature"))] {
     // if "some_feature" is disabled calling
     // the raw intrinsic function is undefined behavior (per LLVM),
     // we call the safe software emulation of the intrinsic:
     software_emulation_of_raw_intrinsic_function(a, b)
  }
}

#[ifunc("default", "avx")]
fn my_intrinsic_rt(a: f64, b: f64) -> f64 { my_intrinsic(a, b) }
```

由於這些功能兼具低層次和高層次的特性，我們需要兩種類型的說明文件。對於低層次部分：

- 說明如何使用 `cfg!(target_feature)` 和 `cfg_feature_enabled!` 進行編譯期和執行期功能偵測，
- 說明如何使用 `#[target_feature]`，
- 說明如何將所有這些結合使用，解決本 RFC 範例中類似的問題。

對於高層次部分，我們應在穩定化前，努力使實作 `ifunc!` 或類似功能的第三方 Crate 接近 1.0 版本。

## 缺點
[drawbacks]: #drawbacks

- 語言複雜度明顯增加。

不解決此問題的主要缺點是，許多需要條件式功能相依編譯或在執行期為不同功能選擇程式碼的函式庫（SIMD、BMI、AES 等），無法在穩定版 Rust 中高效撰寫。

## 替代方案
[alternatives]: #alternatives

## 後端選項

另一種方案是將穩定、不穩定、未知和後端特定的功能混入 `--target-feature` 中。

### 使 `#[target_feature]` 安全

在不支援該功能的主機上呼叫標注了 `#[target_feature]` 的函式，會在 LLVM、組譯器以及可能的硬體中引發未定義行為（[參見此評論](https://github.com/rust-lang/rfcs/pull/2045#issuecomment-311325202)）。

也就是說，在不支援其功能集的目標上呼叫函式是_未定義行為_，本 RFC 無法另做規定。主要原因在於 `target_feature` 是使用者對工具鏈和硬體的承諾，承諾程式碼不會在不支援該功能的 CPU 上被執行到。LLVM、組譯器和硬體都假設使用者不會違反這個契約，而 Rust 編譯器幾乎無法讓這更安全：
  - Rust 編譯器無法在編譯期發出診斷，因為它無法知道使用者是否會在支援該功能的 CPU 上執行二進位檔。
  - 執行期診斷_始終_產生執行期成本，且只有在可以在執行期偵測到功能缺失的情況下才可行（本 RFC 的「未來延伸」章節討論了如何在可能時實作「執行期診斷」）。

然而，`--target-feature/--target-cpu` 編譯器選項允許隱式生成可靠地觸發未定義行為的二進位檔，而無需任何 `unsafe` 註解，因此「`#[target_feature]` 應該安全還是不安全？」這個問題確實難以回答。

`#[target_feature]` 與 `--target-feature`/`--enable-feature` 之間的主要差異如下：
- `--target-feature/--enable-feature` 是「後端選項」，而 `#[target_feature]` 是語言的一部分
- `--target-feature/--enable-feature` 由編譯程式碼的人指定，而 `#[target_feature]` 由撰寫程式碼的人指定
- 若 `#[target_feature]` 是安全的，則為特定目標編譯安全的 Rust 程式碼後，在該目標上執行二進位檔可能產生未定義行為

本 RFC 選擇 `#[target_feature]` 屬性僅適用於 `unsafe fn`，這樣當某人為特定目標編譯安全的 Rust 原始碼，並在該特定目標上執行二進位檔時，就不會產生任何不安全性。

請注意，我們日後可以在不破壞向後相容性的情況下使 `#[target_feature]` 變得安全，但反之則不然。也就是說，若有人找到了一種使 `#[target_feature]` 安全的方式，我們可以隨時進行該變更。

### 保證 `unsafe` 程式碼不會發生段錯誤

在不支援該功能的平台上呼叫標注了 `#[target_feature]` 的函式會引發未定義行為。我們可以透過始終執行執行期功能偵測來保證這不會發生，這在過程中引入了執行期成本，並且只接受可以執行執行期功能偵測的功能。

本 RFC 認為，對於主要使用領域是效能敏感的語言功能組合，任何執行期成本作為預設值都是不可接受的。

「未來延伸」章節討論了如何以選擇加入的方式實作這一點，例如作為一種二進位插樁。

### 使 `#[target_feature] + #[inline(always)]` 不相容

本 RFC 要求編譯器在同時標注了 `#[target_feature]` 和 `#[inline(always)]` 屬性的函式，由於不相容的功能無法在特定呼叫點內聯時，必須回報錯誤。因此我們可以考慮透過直接使這些屬性不相容來簡化本 RFC。

雖然這在技術上是正確的，但編譯器必須偵測任何函式（`#[inline(always)]`、`#[inline]`、泛型等）何時被內聯到不相容的脈絡中，並防止這種情況發生。對 `#[inline(always)]` 的函式回報錯誤並不能顯著簡化本 RFC 或編譯器的實作。

### 從本 RFC 中移除執行期功能偵測

本 RFC 向標準函式庫新增了執行期功能偵測的 API。

另一種方案是將類似功能實作為第三方 Crate，最終可能移入 nursery。[此類 Crate 已經存在](https://docs.rs/cupid/)。

特別是，本 RFC 中提出的 API 是「字串型別」的（為了與其他提案的功能保持一致），但第三方 Crate 可能會想使用 `enum` 來允許對功能進行模式比對。這些 API 在生態系中尚未得到充分探索。

支持在本 RFC 中包含執行期功能偵測的主要論點有：

- 若沒有它，就不可能為 `#[target_feature]` 撰寫安全包裝
- 實作它需要 `asm!` 巨集或連結到 C 函式庫（或連結到 C 包裝的組合語言），
- 執行期偵測應與新目標功能的新增保持同步，
- 編譯器可能想使用 LLVM 的執行期功能偵測，這是 compiler-rt 的一部分。

內部論壇和先前討論的共識似乎認為這是值得的。

未來的人可能會提出更好的 API。但在那種情況下，我們可以隨時棄用當前的 API，並在標準函式庫中加入新的 API。

### 向標準函式庫新增完整的 cpuid 支援

`cfg_feature_enable!` 巨集的設計是專門用於可以透過 `cfg_target_feature` 和 `#[target_feature]` 使用的功能。然而，從整體來看，這些功能的執行期偵測只是 `cpuid` 類 CPU 指令提供資訊的一小部分。

目前在 Rust 中，x86 平台上至少存在兩個出色的 cpuid 類功能實作：[cupid](https://github.com/shepmaster/cupid) 和 [rust-cpuid](https://github.com/gz/rust-cpuid)。將該巨集新增到標準函式庫不會阻止我們日後新增更全面的功能，也不會阻止我們在巨集的內部實作中重用這些函式庫的任何部分。

## 未解決問題
[unresolved]: #unresolved-questions

### `cfg!(feature)` 應有多精確？

若巨集 `cfg!(target_feature = "feature_name")` 在未啟用 `feature_name` 的函式中使用，但該函式被內聯到啟用了該功能的脈絡中，會發生什麼？我們希望巨集在此情況下能準確回傳 `true`，也就是盡可能精確，使使用者始終能獲得最高效的演算法，但這是否可行仍是未解決的問題。

若使用 `#![cfg(target_feature)]`，這可能導致單態化時產生錯誤；但若使用 `if cfg!(target_feature)` 則不會，因為在此情況下所有分支都需要正確通過型別檢查。

我們可能會隨著編譯器的改進，對此 RFC 補充更具體的語義。

### 如何處理可移植向量型別的 ABI 問題？

`#[target_feature]` 函式的 ABI 對於穩定版 Rust 中目前所有可用的型別不會改變。然而，有一些型別我們可能在某個時候想要新增到語言中，例如可移植向量型別，而對這些型別情況並非如此。

`#[target_feature]` 對這些型別的行為應在建議穩定化這些型別的 RFC 中加以規定，並在必要時修訂本 RFC。

以下範例展示了在呼叫具有不相符 ABI 的函式或使用函式指標時，可能出現的一些潛在問題。

我們能否在此類情況下在編譯期發出警告或硬性錯誤，仍有待探索。

**範例 8（ABI）：**

```rust
#[target_feature(enable = "sse2")]
unsafe fn foo_sse2(a: f32x8) -> f32x8 { a } // ABI: 2x 128bit registers

#[target_feature(enable = "avx2")]
unsafe fn foo_avx2(a: f32x8) -> f32x8 { // ABI: 1x 256bit register
  foo_sse2(a) // ABI mismatch:
  //^ should this perform an implicit conversion, produce a hard error, or just undefined behavior?
}

#[target_feature(enable = "sse2")]
unsafe fn bar() {
  type fn_ptr = fn(f32x8) -> f32x8;
  let mut p0: fn_ptr = foo_sse2; // OK
  let p1: fn_ptr = foo_avx2; // ERROR: mismatching ABI
  let p2 = foo_avx2; // OK
  p0 = p2; // ERROR: mismatching ABI
}
```

## 未來延伸

### 互斥功能

在某些情況下，例如啟用 AVX 但停用 SSE4 時，編譯器可能應該產生錯誤，但對於 `thumb_mode` 等其他功能，行為則不那麼明確。這些問題應由建議穩定化需要它們的目標功能的 RFC 來解決，作為本 RFC 的未來延伸。

### 在更多脈絡中安全內聯 `#[target_feature]` 函式

問題如下：

```rust
#[target_feature(enable = "sse3")]
unsafe fn baz() {
    if some_opaque_code() {
        unsafe { foo_avx2(); }
    }
}
```

若 `foo_avx2` 被內聯到 `baz` 中，跨越 if 條件重排其指令的最佳化可能會引入未定義行為。

也許可以讓 `cfg_feature_enabled!` 帶有一點魔法，使得當以典型方式使用時，編譯器能推斷內聯是否安全，例如：

```rust
#[target_feature(enable = "sse3")]
unsafe fn baz() {
  // -- sse3 boundary start (applies to fn arguments as well)
  // -- sse3 boundary ends
  if cfg_feature_enabled!("avx") {
    // -- avx boundary starts
    unsafe { foo_avx(); }
    //    can be inlined here, but its code cannot be
    //    reordered out of the avx boundary
    // -- avx boundary ends
  }
  // -- sse3 boundary starts
  // -- sse3 boundary ends (applies to drop as well)
}
```

這是否值得或能否實現是一個未解決的問題。本 RFC 不提出這些內容，但為此類延伸留有餘地，以便在後續 RFC 中獨立探索和提案。

### 執行期診斷

在不支援該功能的平台上呼叫標注了 `#[target_feature]` 的函式會引發未定義行為。友善的編譯器可以使用執行期功能偵測來檢查呼叫函式是否安全，並發出友好的 `panic!` 訊息。

例如，可以透過將以下程式碼：

```rust
#[target_feature(enable = "avx")] unsafe fn foo();
```

展糖為：

```rust
#[target_feature(enable = "avx")] unsafe fn foo_impl() { ...foo tokens... };

// this function will be called if avx is not available:
fn foo_fallback() {
    panic!("calling foo() requires a target with avx support")
}

// run-time feature detection on initialization
static foo_ptr: fn() -> () = if cfg_feature_enabled!("avx") {
    unsafe { foo_impl }
} else {
    foo_fallback
};

// dispatches foo via function pointer to produce nice diagnostic
unsafe fn foo() { foo_ptr() }
```

這對於安全性並非必要，可以在編譯器中以選擇加入的插樁通道實作，無需經過 RFC 流程。然而，預設啟用此功能的提案應經過 RFC 流程。

### 停用功能

本 RFC 不允許停用目標功能，但建議了一個類似的語法（`#[target_feature(disable = "feature-list")]`、`--disable-feature=feature-list`）。停用功能可能導致一些[無意義的情況](https://internals.rust-lang.org/t/pre-rfc-stabilization-of-target-feature/5176/26)，應作為本 RFC 的未來延伸，在我們希望穩定化某個有意義的目標功能時再加以追求。

## 致謝
[acknowledgments]: #acknowledgements

@parched @burntsushi @alexcrichton @est31 @pedrocr @chandlerc @RalfJung @matthieu-m

- `#[target_feature]` Pull-Request: https://github.com/rust-lang/rust/pull/38079
- `cfg_target_feature` 追蹤 issue: https://github.com/rust-lang/rust/issues/29717
