> 本文為 [RFC 2137](https://rust-lang.github.io/rfcs/2137-variadic.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: variadic
- Start Date: 2017-08-21
- RFC PR: [rust-lang/rfcs#2137](https://github.com/rust-lang/rfcs/pull/2137)
- Rust Issue: [rust-lang/rust#44930](https://github.com/rust-lang/rust/issues/44930)

## Summary
[summary]: #summary

支援在 Rust 中透過新的內建函式定義與 C 相容的可變引數函式。Rust 目前支援宣告外部可變引數函式並從 unsafe 程式碼中呼叫它們，但不支援直接在 Rust 中撰寫這類函式。新增此支援將使 Rust 能夠替代更多種類的 C 函式庫，避免需要 C 存根函式以及容易出錯的平台特定程式碼重新實作，改善 C 程式碼庫逐步翻譯為 Rust 的流程，並允許實作可變引數回呼函式。

## Motivation
[motivation]: #motivation

Rust 目前可以呼叫任何可能的 C 介面，並匯出*幾乎*任何供 C 呼叫的介面。可變引數函式是後者中最後剩餘的差距之一。目前，提供一個可從 C 呼叫的可變引數函式需要在 C 中撰寫一個存根函式，將該函式連結到 Rust 程式中，並安排該存根隨後呼叫 Rust 程式碼。此外，即使引數由 C 程式碼封裝到 `va_list` 結構體中，從該結構體中取出引數也需要極為容易出錯的平台特定程式碼，而 crates.io 生態系統僅針對少數目標架構提供了部分解決方案。

本 RFC 並非提議一個供原生 Rust 程式碼傳遞可變數量引數給原生 Rust 函式的介面，也不是提議提供任何型別安全性的介面。本提案的主要目的是允許 Rust 提供可從 C 程式碼呼叫的介面。

## Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

C 程式碼允許宣告可接受可變數量引數的函式，在引數列表末尾使用省略號（`...`）。為了相容性，unsafe Rust 程式碼可以匯出與此機制相容的函式。

這樣的宣告看起來如下：

```rust
pub unsafe extern "C" fn func(arg: T, arg2: T2, mut args: ...) {
    // implementation
}
```

在引數列表末尾使用 `...` 作為 `args` 的型別，即可將函式宣告為可變引數函式。這必須出現在函式的最後一個引數，且函式在此之前至少要有一個引數。函式必須使用 `extern "C"` 並且必須使用 `unsafe`。若要將此類函式作為符號匯出供 C 程式碼直接呼叫，函式可能還需要使用 `#[no_mangle]`；不過，Rust 程式碼也可以將該函式傳遞給期望可變引數函式指標的 C 程式碼。

函式宣告中命名的 `args` 具有型別 `core::intrinsics::VaList<'a>`，其中編譯器提供一個生命週期 `'a`，以防止引數的存活時間超過可變引數函式本身。

為了存取引數，Rust 在 `core::intrinsics` 中提供了以下公開介面（也可透過 `std::intrinsics` 存取）：

```rust
/// The argument list of a C-compatible variadic function, corresponding to the
/// underlying C `va_list`. Opaque.
pub struct VaList<'a> { /* fields omitted */ }

// Note: the lifetime on VaList is invariant
impl<'a> VaList<'a> {
    /// Extract the next argument from the argument list. T must have a type
    /// usable in an FFI interface.
    pub unsafe fn arg<T>(&mut self) -> T;

    /// Copy the argument list. Destroys the copy after the closure returns.
    pub fn copy<'ret, F, T>(&self, F) -> T
    where
        F: for<'copy> FnOnce(VaList<'copy>) -> T, T: 'ret;
}
```

從 `VaList::arg` 回傳的型別必須是可在 `extern "C"` FFI 介面中使用的型別；編譯器允許從 `VaList::arg` 回傳的所有型別與 `extern "C"` 函式簽章中允許的型別相同。

`libc` crate 中定義的所有對應 C 整數和浮點型別都是底層 Rust 型別的別名，因此 `VaList::arg` 也可以取出這些型別。

請注意，從 `VaList` 取出引數遵循 C 的引數傳遞和提升規則。特別地，C 程式碼會將任何小於 C `int` 的引數提升為 `int`，並將 `float` 提升為 `double`。因此，Rust 對對應型別的引數取出將適當地取出 `int` 或 `double`，並進行相應的轉換。

與 C 中底層平台的 `va_list` 結構體類似，`VaList` 具有不透明的平台特定表示形式。

可變引數函式可以將 `VaList` 傳遞給另一個函式。然而，附加在 `VaList` 上的生命週期將防止可變引數函式回傳 `VaList`，或以其他方式允許其存活時間超過對可變引數函式的呼叫。同樣地，由 `copy` 呼叫的閉包也不能回傳傳遞給它的 `VaList`，或以其他方式允許其存活時間超過閉包本身。

以 `extern "C"` 宣告的函式可以接受一個 `VaList` 參數，對應於對應 C 函式中的 `va_list` 參數。例如，`libc` crate 可以如下定義 `printf` 的 `va_list` 變體：

```rust
extern "C" {
    pub unsafe fn vprintf(format: *const c_char, ap: VaList) -> c_int;
    pub unsafe fn vfprintf(stream: *mut FILE, format: *const c_char, ap: VaList) -> c_int;
    pub unsafe fn vsprintf(s: *mut c_char, format: *const c_char, ap: VaList) -> c_int;
    pub unsafe fn vsnprintf(s: *mut c_char, n: size_t, format: *const c_char, ap: VaList) -> c_int;
}
```

請注意，根據 C 語意，將 `VaList` 傳遞給這些函式後，呼叫者將無法再使用它，因此使用 `VaList` 型別來取得物件的所有權。若要在呼叫這些函式後繼續使用該物件，請使用 `VaList::copy` 傳遞它的副本。

反之，以 Rust 撰寫的 `unsafe extern "C"` 函式可以接受 `VaList` 參數，以允許在 Rust 中實作這類函式的 `v` 變體。此類函式不得指定生命週期。

定義可變引數函式，或呼叫任何這些新函式，需要功能閘控 `c_variadic`。

匯出可變引數函式的 Rust 程式碼範例：

```rust
#![feature(c_variadic)]

#[no_mangle]
pub unsafe extern "C" fn func(fixed: u32, mut args: ...) {
    let x: u8 = args.arg();
    let y: u16 = args.arg();
    let z: u32 = args.arg();
    println!("{} {} {} {}", fixed, x, y, z);
}
```

呼叫該函式的 C 程式碼範例：

```c
#include <stdint.h>

void func(uint32_t fixed, ...);

int main(void)
{
    uint8_t x = 10;
    uint16_t y = 15;
    uint32_t z = 20;
    func(5, x, y, z);
    return 0;
}
```

編譯並連結這兩個程式碼將產生一個印出以下內容的程式：

```text
5 10 15 20
```

## Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

LLVM 已經提供了一組內建函式，實作了 `va_start`、`va_arg`、`va_end` 和 `va_copy`。編譯器將在函式開頭插入對 `va_start` 內建函式的呼叫以提供 `VaList` 引數（若有使用），並在函式的任何出口處插入對 `va_end` 內建函式的相應呼叫。`VaList::arg` 的實作將呼叫 `va_arg`。`VaList::copy` 的實作將呼叫 `va_copy`，然後在閉包退出後呼叫 `va_end`。

`VaList` 可能成為一個語言項目（`#[lang="VaList"]`），以附加適當的編譯器處理。

編譯器可能需要特別處理 `VaList` 型別，以便在 FFI 邊界提供所需的參數傳遞語意。特別是，某些平台將 `va_list` 定義為單元素陣列，使得宣告 `va_list` 時會分配儲存空間，但將 `va_list` 作為函式參數傳遞時則透過指標進行。編譯器必須安排以與 C ABI 相容的方式處理接收和傳遞 `VaList` 參數。

C 標準要求對 `va_list` 呼叫 `va_end` 必須與對應的 `va_start` 或 `va_copy` 呼叫發生在同一個函式中。某些 C 實作不強制執行此要求，允許函式對傳入的、並非由自身建立的 `va_list` 呼叫 `va_end`。本 RFC 未定義實作或呼叫此類非標準函式的方法。

請注意，在某些平台上，這些 LLVM 內建函式並未完整實作所需功能，而是期望內建函式的呼叫者提供額外的 LLVM IR 程式碼。在這些平台上，rustc 需要提供適當的額外程式碼，就像 clang 所做的那樣。

本 RFC 有意不指定或公開用於限制 `VaList::arg` 僅適用於特定型別的機制。編譯器應提供類似於透過 FFI 函式呼叫傳遞型別時所產生的錯誤訊息。

## Drawbacks
[drawbacks]: #drawbacks

此功能高度 unsafe，需要仔細撰寫程式碼，根據決定這些型別的任意執行時期資訊，取出呼叫者提供的適當引數型別。然而，在這方面，此功能並不比等效的 C 程式碼提供更多的不安全性，事實上還提供了幾個額外的安全機制，例如自動處理型別提升、生命週期、副本和清理工作。

## Rationale and Alternatives
[alternatives]: #alternatives

這代表了 Rust 尚未提供的少數 C 相容介面之一。目前，希望與 C 互通操作的 Rust 程式碼除了手寫 C 存根函式之外，別無其他替代方案。這也限制了將 C 逐步翻譯為 Rust 的能力，以及綁定到期望可變引數回呼的 C 介面的能力。

與其讓編譯器自動發明適當的生命週期參數，我們可以簡單地要求實作可變引數函式的 unsafe 程式碼自行確保 `VaList` 結構體的存活時間不超過函式本身。然而，如果我們能夠提供適當的編譯時期生命週期檢查，這樣做將使正確撰寫適當的 unsafe 程式碼更加容易。

與其在可變引數函式簽章中命名引數，我們可以提供一個 `VaList::start` 函式來回傳一個 `VaList`。這也允許多次呼叫 `start`。然而，這會使確保 `VaList` 不超過可變引數函式呼叫存活時間所需的生命週期處理更加複雜。

我們可以使用幾種替代語法來宣告簽章中的引數，包括 `...args`，或明確列出 `VaList` 或 `VaList<'a>` 型別。然而，後者需要小心確保程式碼不能參照或別名該生命週期。

## Unresolved questions
[unresolved]: #unresolved-questions

在實作此功能時，我們需要確定編譯器是否能夠提供適當的生命週期，以防止 `VaList` 的存活時間超過其對應的可變引數函式。

目前，Rust 不允許將閉包傳遞給期望指向 `extern "C"` 函式之指標的 C 程式碼。如果未來這成為可能，那麼可變引數閉包將變得有用，屆時應予以新增。

本 RFC 僅支援平台的原生 `"C"` ABI，不支援任何其他 ABI。程式碼可能希望為另一種 ABI 定義可變引數函式，並且在同一個程式中可能有多個這樣的 ABI。然而，這樣的支援不應使常見情況變得複雜。LLVM 對此的支援極為有限，僅針對特定的一對平台（在使用 System V ABI 的平台上支援 Windows ABI），底層內建函式中沒有廣義支援。LLVM 內建函式僅支援使用包含函式的 ABI。鑑於目前生態系統的狀態，本 RFC 目前僅提議支援原生 `"C"` ABI。這樣做不會阻礙未來引入對非原生 ABI 的支援。
