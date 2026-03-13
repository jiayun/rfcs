> 本文為 [RFC 1201](https://rust-lang.github.io/rfcs/1201-naked-fns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `naked_fns`
- Start Date: 2015-07-10
- RFC PR: [rust-lang/rfcs#1201](https://github.com/rust-lang/rfcs/pull/1201)
- Rust Issue: [rust-lang/rust#32408](https://github.com/rust-lang/rust/issues/32408)

## 此 RFC 曾獲核准，但後來**撤回**

簡而言之，此 RFC 已被 RFC 2972 取代。詳情請見[摘要說明留言]。

[摘要說明留言]: https://github.com/rust-lang/rust/issues/32408#issuecomment-1016931986

## 摘要

透過新的函式屬性，新增對裸函式（naked function，無序言/尾聲的函式）的支援。

## 動機

某些系統程式設計任務需要程式設計師對函式的堆疊佈局與解讀擁有完全的掌控權，通常發生在編譯器缺乏對特定使用情境支援的場合。雖然這些情況可以透過以外部工具建構所需程式碼並與 Rust 連結來解決，但讓 Rust 編譯器驅動整個流程更為有利，尤其是在程式碼可能透過單態化（monomorphization）或巨集展開生成的情況下。

以編寫中斷處理程式為例，大多數系統要求在一般 ABI 要求之外儲存額外的狀態。為了避免損壞程式狀態，中斷處理程式必須在將控制權移交給編譯器生成的程式碼之前，儲存可能被修改的暫存器。以下是一個針對 x86\_64 的假想中斷處理程式：

```rust
unsafe fn isr_nop() {
    asm!("push %rax"
         /* Additional pushes elided */ :::: "volatile");
    let n = 0u64;
    asm!("pop %rax"
         /* Additional pops elided */ :::: "volatile");
}
```

此函式生成的組合語言可能類似如下（為求可讀性已簡化）：

```x86
isr_nop:
    sub $8, %rsp
    push %rax
    movq $0, 0(%rsp)
    pop %rax
    add $8, %rsp
    retq
```

此處程式設計師儲存機器狀態的需求，與編譯器對堆疊佈局擁有完全控制的假設相衝突，導致 `rax` 被儲存的值遭到編譯器覆寫。由於任何特定函式的堆疊佈局細節無法預測（且可能隨編譯器版本或最佳化設定而改變），試圖預測堆疊佈局以迴避此問題並不可行。

在與編譯器原生不支援的外部函式介面（FFI）互動時，也會出現類似情況：程式設計師知道預期的呼叫慣例，並能實作從外部 ABI 到編譯器所支援之 ABI 的轉換。

裸函式的支援也讓程式設計師得以編寫原本不安全的函式，例如以下程式碼片段，在 x86 上使用 C ABI 呼叫時，會回傳其呼叫者的位址。

```
    mov 4(%ebp), %eax
    ret
```

---

由於編譯器依賴函式序言與尾聲來維護區域變數綁定的儲存空間，在裸函式內部撰寫非內嵌組合語言以外的任何內容，通常是不安全的。[LLVM 語言參考文件](http://llvm.org/docs/LangRef.html#function-attributes)將此功能描述為具有「非常系統特定的後果」，程式設計師必須對此有所認知。

## 詳細設計

在語言中新增一個新的函式屬性 `#[naked]`，表示該函式應停用序言/尾聲的生成。

由於裸函式的呼叫慣例無法保證與編譯器相容的任何呼叫慣例相符，除非函式同時以明確定義的 ABI 宣告，否則禁止在 Rust 程式碼中呼叫裸函式。

以預設（Rust）ABI 定義裸函式是一個錯誤，因為 Rust ABI 未經規範，程式設計師永遠無法撰寫一個保證相容的函式。舉例來說，以下程式碼區塊中 `foo` 的函式宣告即為錯誤。

```rust
#[naked]
unsafe fn foo() { }
```

以下的變體則不是錯誤，因為 C 呼叫慣例有明確定義，程式設計師因此有可能撰寫一個符合規範的函式：

```rust
#[naked]
extern "C" fn foo() { }
```

---

由於編譯器無法驗證裸函式中程式碼的正確性（因為它可能採用未知的呼叫慣例），裸函式必須宣告為 `unsafe`，或在函式體中不包含任何非 `unsafe` 的陳述式。以下程式碼區塊中的函式 `error` 是一個編譯期錯誤，而函式 `correct1` 與 `correct2` 則是被允許的。

```
#[naked]
extern "C" fn error(x: &mut u8) {
    *x += 1;
}

#[naked]
unsafe extern "C" fn correct1(x: &mut u8) {
    *x += 1;
}

#[naked]
extern "C" fn correct2(x: &mut u8) {
    unsafe {
        *x += 1;
    }
}
```

### 範例

以下範例展示了在 32 位元 x86 上實作中斷服務常式時，裸函式可能的使用方式。

```rust
use std::intrinsics;
use std::sync::atomic::{self, AtomicUsize, Ordering};

#[naked]
#[cfg(target_arch="x86")]
unsafe extern "C" fn isr_3() {
    asm!("pushad
          call increment_breakpoint_count
          popad
          iretd" :::: "volatile");
    intrinsics::unreachable();
}

static bp_count: AtomicUsize = ATOMIC_USIZE_INIT;

#[no_mangle]
pub fn increment_breakpoint_count() {
    bp_count.fetch_add(1, Ordering::Relaxed);
}

fn register_isr(vector: u8, handler: unsafe extern "C" fn() -> ()) { /* ... */ }

fn main() {
    register_isr(3, isr_3);
    // ...
}
```

### 實作考量

`rustc` 目前對 `extern` 函式的支援，會為 Rust 程式碼中以非預設呼叫慣例宣告的任何函式，至少生成兩個基本區塊：一個用於將宣告的呼叫慣例轉換為 Rust 慣例的跳板（trampoline），以及一個包含實際實作的 Rust ABI 版本函式。從 Rust 程式碼對該函式的呼叫，會直接呼叫 Rust ABI 版本。

對於裸函式，編譯器無法生成 Rust ABI 版本，因為其實作可能依賴於呼叫慣例。在允許從 Rust 呼叫裸函式的情況下，編譯器必須能夠直接使用目標呼叫慣例，而不是以 Rust 慣例呼叫相同的函式。

## 缺點

此功能對大多數使用者而言效用極為有限，且若未仔細考量撰寫裸函式的影響，可能遭到濫用。

## 替代方案

不採取任何行動。所述使用情境所需的功能，可以在 Rust 程式碼之外實作並按需連結。對額外呼叫慣例的支援，可以視需要加入編譯器，或透過 `libffi` 等外部函式庫模擬。

## 未解決的問題

在裸函式中很容易悄無聲息地生成錯誤的程式碼，例如導致編譯器為臨時值分配堆疊空間，而這並非原本預期的。目前對於在裸函式內部撰寫 Rust 陳述式沒有任何限制，但大多數支援類似功能的編譯器，要求或強烈建議作者在裸函式內部只撰寫內嵌組合語言，以確保不會生成假設特定堆疊佈局的程式碼。或許有必要對裸函式體中允許的陳述式加以進一步限制，例如僅允許 `asm!` 陳述式。

裸函式的 `unsafe` 要求在某些情況下可能不盡理想。然而，未來放寬該要求不會是一個破壞性變更。

由於裸函式可能採用編譯器未知的呼叫慣例，在編譯器中新增一個「未知」呼叫慣例（非法直接呼叫）可能會有所助益。若缺少此功能，實作未知 ABI 的函式就需要以一個已知為不正確的呼叫慣例宣告，並依賴程式設計師避免錯誤地呼叫此類函式，因為這在靜態分析上無法阻止。
