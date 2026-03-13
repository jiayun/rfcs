> 本文為 [RFC 3848](https://rust-lang.github.io/rfcs/3848-asm-const-ptr.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `asm_const_ptr`
- Start Date: 2025-07-09
- RFC PR: [rust-lang/rfcs#3848](https://github.com/rust-lang/rfcs/pull/3848)
- Rust Issue: [rust-lang/rust#128464](https://github.com/rust-lang/rust/issues/128464)

## 摘要
[summary]: #summary

`asm!` 和 `global_asm!` 的 `const` 運算元目前只接受整數。本提案將其擴展為也接受指標值。該值必須在常數求值期間計算得出。運算元會展開為指標所指向符號的名稱，必要時加上整數偏移量。

## 動機
[motivation]: #motivation

目前，在內嵌組語中引用全域符號的唯一方法是使用 `sym` 運算元類型。
```rs
use std::arch::asm;

static MY_GLOBAL: i32 = 10;

fn main() {
    let mut addr: *const i32;
    unsafe {
        asm!(
            "lea {1}(%rip), {0}",
            out(reg) addr,
            sym MY_GLOBAL,
            options(att_syntax)
        );
    }
    assert_eq!(addr, &MY_GLOBAL as *const i32);
}
```
然而，`sym` 運算元有幾個限制：

* 它只能與硬式編碼的路徑搭配使用，指向一個特定的全域。
* 它只能將全域作為整體來引用，而無法引用全域的欄位。

### 泛型與常數求值

`sym` 運算元允許使用泛型參數：
```rs
#[unsafe(naked)]
extern "C" fn asm_trampoline<T>() {
    naked_asm!(
        "
            tail {}
        ",
        sym trampoline::<T>
    )
}

extern "C" fn trampoline<T>() { ... }
```
而整數可以在常數求值中計算：
```rs
use std::arch::asm;

const fn math() -> i32 {
    1 + 2 + 3
}

fn main() {
    let mut six: i32;
    unsafe {
        asm!(
            "mov ${1}, {0:e}",
            out(reg) six,
            const math(),
            options(att_syntax)
        );
    }
    println!("{}", six);
}
```
然而，組語在其他方面與常數求值不相容。常數求值只能用於計算整數常數；它無法存取符號。例如：
```rs
#[unsafe(naked)]
extern "C" fn asm_trampoline<const FAST: bool>() {
    naked_asm!(
        "tail {}",
        sym if FAST { fast_impl } else { slow_impl },
    )
}

extern "C" fn slow_impl() { ... }
extern "C" fn fast_impl() { ... }
```
```text
error: expected a path for argument to `sym`
 --> src/lib.rs:8:13
  |
8 |         sym if FAST { fast_impl } else { slow_impl },
  |             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
```
指標也無法使用：
```rs
use std::arch::asm;

trait HasGlobal {
    const PTR: *const Self;
}

static MY_I32: i32 = 42;
impl HasGlobal for i32 {
    const PTR: *const i32 = &MY_I32;
}

fn get_addr<T: HasGlobal>() -> *const T {
    let mut addr: *const T;
    unsafe {
        asm!(
            "lea {1}(%rip), {0}",
            out(reg) addr,
            sym T::PTR,
            options(att_syntax)
        );
    }
    addr
}
```
```text
error: invalid `sym` operand
  --> src/lib.rs:18:13
   |
18 |             sym T::PTR,
   |             ^^^^^^^^^^ is a `*const T`
   |
   = help: `sym` operands must refer to either a function or a static
```
將指標轉型為 `usize` 也無濟於事：
```text
error: pointers cannot be cast to integers during const eval
  --> src/lib.rs:18:19
   |
18 |             const T::PTR as usize,
   |                   ^^^^^^^^^^^^^^^
   |
   = note: at compile-time, pointers do not have an integer value
```

Linux 核心目前透過使用巨集來解決此限制：
```rs
macro_rules! get_addr {
    ($out:ident, $global:path) => {
        core::arch::asm!(
            "lea {1}(%rip), {0}",
            out(reg) $out,
            sym $global,
            options(att_syntax)
        )
    };
}

static MY_I32: i32 = 42;

fn main() {
    let x: *const i32;
    unsafe { get_addr!(x, MY_I32) };
    println!("{}", unsafe { *x });
}
```
透過巨集，可以使用 `sym` 運算元來存取呼叫者指定的全域。然而，這樣做的缺點是使用的是巨集而非函式呼叫，而且仍然無法避免必須在巨集呼叫中直接指定全域名稱的問題。

### 存取欄位

假設您想要存取靜態變數的某個欄位。
```rs
use std::arch::asm;

#[repr(C)]
struct MyStruct {
    a: i32,
    b: i32,
}

static MY_GLOBAL: MyStruct = MyStruct {
    a: 10,
    b: 42,
};

fn main() {
    let mut addr: *const i32;
    unsafe {
        asm!(
            "lea {1}(%rip), {0}",
            out(reg) addr,
            sym MY_GLOBAL.b,
            options(att_syntax)
        );
    }
    assert_eq!(addr, &MY_GLOBAL.b as *const i32);
}
```
```text
error: expected a path for argument to `sym`
  --> src/main.rs:20:17
   |
20 |             sym MY_GLOBAL.b,
   |                 ^^^^^^^^^^^
```
唯一的解決辦法是使用 `offset_of!`。
```rs
use std::arch::asm;
use std::mem::offset_of;

#[repr(C)]
struct MyStruct {
    a: i32,
    b: i32,
}

static MY_GLOBAL: MyStruct = MyStruct { a: 10, b: 42 };

fn main() {
    let mut addr: *const i32;
    unsafe {
        asm!(
            "lea ({1} + {2})(%rip), {0}",
            out(reg) addr,
            sym MY_GLOBAL,
            const offset_of!(MyStruct, b),
            options(att_syntax)
        );
    }
    assert_eq!(addr, &MY_GLOBAL.b as *const i32);
}
```
必須使用 `offset_of!` 來存取欄位相當不便。如果我們可以傳入指標而不是受限於符號名稱，那麼這就不會是問題，因為我們可以傳入 `&MY_GLOBAL.b`。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

在撰寫組語時，您可以使用 `const` 運算元來插入在常數上下文中求值的值。支援以下型別：

* 整數。
* 指標。（指向有大小的型別。）
* 函式指標。

`const` 運算元會將值直接插入內嵌組語中，不做任何修改。該值將使用常數求值來計算，這確保了插入的值在編譯時是已知的。

請注意，在常數求值中使用指標時，指標是「象徵性地」求值的。也就是說，在常數求值中，指標是以分配（allocation）和偏移量表示的象徵性值。在常數求值期間，無法將象徵性指標轉換為整數。之所以這樣設計，是因為常數求值執行時，我們尚不知道全域變數的位址。

同樣的注意事項也適用於組語。在執行組譯器或連結器時，我們可能尚不知道符號或函式的位址。因此，連結器在處理指標時也使用類似的象徵性數學運算。這對您在組語中使用符號的方式有所影響。

以下指南層級說明的其餘部分將討論在不同情境下使用 `const` 運算元時的實際情況。請注意，以下所有範例也適用於 `sym` 運算元。

### 在 `.text` 節中使用

最常見的情況是，內嵌組語區塊中撰寫的指令會儲存在 `.text` 節中。這是存放可執行機器碼的地方。

您可以使用 `const` 運算元將編譯時整數寫入機器碼中。例如：
```rs
use std::arch::asm;

fn main() {
    let a: i32;
    unsafe {
        asm!(
            "mov ${}, {:e}",
            const 42,
            out(reg) a,
            options(att_syntax),
        );
    }
    println!("{}", a);
}
```
這將展開為一個程式，其中使用 `mov` 指令將值 42 寫入暫存器，然後印出該暫存器的值。值 42 被硬式編碼到 mov 指令中。

#### 位置無關程式碼

當您使用 `const` 搭配指標而非整數時，必須考慮位置無關程式碼（position-independent code）。

位置無關程式碼是一種特殊的機器碼編譯方式，使其不依賴於儲存在記憶體中的絕對位址，而且在大多數 Rust 目標平台上是預設行為。這有幾個優點：

* 載入共享函式庫時，可以將其儲存在任何未使用的位址。不存在兩個共享函式庫需要儲存在相同位置的風險。
* 它允許位址空間配置隨機化（ASLR），這是一種使利用漏洞更加困難的緩解措施。其原理是每次執行可執行檔時，將所有內容儲存在新的位址，使漏洞利用無法硬式編碼某個東西的儲存位址。

然而，這意味著全域變數的實際位址在連結時尚未確定。由於某些指令要求在連結時知道值，這可能會導致 `const` 運算元使用不當時出現連結器錯誤。

以下是一個出錯的範例：
```rs
use std::arch::asm;

static FORTY_TWO: i32 = 42;

fn main() {
    let a: *const i32;
    unsafe {
        asm!(
            "mov ${}, {}",
            const &FORTY_TWO,
            out(reg) a,
            options(att_syntax),
        );
    }
    println!("{:p}", a);
}
```
這在大多數目標平台上會產生連結器錯誤。

此錯誤是因為 `mov` 指令要求將實際整數值硬式編碼到指令中，但 `FORTY_TWO` 在執行程式碼時將具有的位址，在組語碼轉換為機器碼時尚未確定。

請注意，如果您為 `x86_64-unknown-none` 等預設不使用位置無關程式碼的目標平台進行編譯，則不會出現此錯誤，因為 `FORTY_TWO` 的絕對位址在編譯時是已知的，因此在 `mov` 中硬式編碼它不是問題。

#### 相對值

請注意，是否失敗不僅取決於指令，還取決於常數所使用的運算式類型。例如，考慮以下程式碼：
```rs
use std::arch::asm;

static FORTY_TWO: i32 = 42;

fn main() {
    let a: *const i32;
    unsafe {
        asm!(
            "mov $({} - .), {}",
            const &FORTY_TWO,
            out(reg) a,
            options(att_syntax),
        );
    }
    println!("{:p}", a);
}
```
```text
0x3cfb8
```
在這裡，`mov` 的引數將是 `$(FORTY_TWO - .)`，其中句點表示「此指令的位址」。在這種情況下，由於 `FORTY_TWO` 和 `mov` 指令儲存在同一個目標檔案中，連結器能夠計算兩個位址之間的*偏移量*，即使它不知道任一位址的絕對值。

#### RIP 相對指令

這在 rip 相對指令中更為常見，這類指令中硬式編碼的值是相對於指令指標（rip 暫存器）的。例如，使用載入有效位址（lea）指令：
```rs
use std::arch::asm;

static FORTY_TWO: i32 = 42;

fn main() {
    let a: *const i32;
    unsafe {
        asm!(
            "lea {}(%rip), {}",
            const &FORTY_TWO,
            out(reg) a,
            options(att_syntax),
        );
    }
    println!("{:p}", a);
}
```
```text
0x562b445610ac
```
上述程式碼建立了一個 `lea` 指令，計算 `%rip` 加上某個硬式編碼偏移量的值。這允許指令透過硬式編碼 `FORTY_TWO` 與 lea 指令之間的偏移量，將 `FORTY_TWO` 的實際位址儲存到 `a` 中。

這種 rip 相對指令在幾乎所有架構上都存在。

### 來自動態載入函式庫的符號

當您將指標值傳遞給來自動態載入函式庫的符號時，無法使用絕對或相對位址來存取它。位址直到執行時才真正確定。原因有幾個：

* 函式庫載入的位置直到執行時才確定。
* 即使您知道函式庫的位置，函式庫也可能被重新編譯，因此直到執行時您甚至不知道符號在函式庫中的偏移量。

當您使用 `const` 運算元搭配來自動態載入函式庫的符號的指標時，必須在允許此操作的少數幾個上下文中使用該符號。最簡單的範例是 `call` 指令：
```rs
use std::arch::asm;

fn main() {
    let exit_code: i32 = 42;

    unsafe {
        asm!(
            "call {}",
            const libc::exit,
            in("rdi") exit_code,
            options(att_syntax,noreturn),
        );
    }
}
```
在這種情況下，連結器將根據符號的來源和平台將 `call` 展開為不同的內容。例如，在 Linux 上，如果您 `call` 另一個函式庫中的符號，它會使用一種稱為程序連結表（PLT）的機制。通常，這種機制的工作方式是，不直接呼叫 `libc::exit`，而是呼叫 PLT 中的一個虛設函式（它與 `call` 指令有固定的偏移量）。虛設函式借助 dl 載入器跳轉到真正的 `libc::exit` 函式。

另一種情況是非函式的全域變數。至少在 Linux 上，會使用全域偏移表（GOT）。基本思路是儲存一個稱為 GOT 的大型指標陣列，您的可執行檔或函式庫將包含連結器的指示（稱為重定位），告訴連結器用給定符號的位址替換每個指標。由於 GOT 與您的機器碼有已知的固定偏移量，您可以透過 GOT 查找任何符號的位址。
```rs
use libc::FILE;
use std::arch::asm;

unsafe extern "C" {
    static stdin: *const FILE;
}

fn main() {
    // The GOT has a pointer of type `*const *const FILE` that points
    // to the real stdin global. This asm code will load the address
    // of that GOT entry into `a`.
    let a: *const *const *const FILE;
    unsafe {
        asm!(
            "leaq {}@GOTPCREL(%rip), {}",
            const &stdin,
            out(reg) a,
            options(att_syntax),
        );
    }
    // Check that dereferencing the GOT entry gives the address of
    // stdin.
    println!("offset: {}", unsafe { (&raw const stdin).byte_offset_from(*a)});
}
```
```text
offset: 0
```
在這裡，`@GOTPCREL` 指令告訴連結器在 GOT 中建立一個包含 @ 符號前面值的條目，然後運算式求值為 GOT 條目的位址。

也就是說，通常不會在機器碼中將 `@GOTPCREL` 指令與 `const` 運算元一起使用。`@GOTPCREL` 指令主要用於將全域的位址載入到暫存器中，而有一個更簡單得多的替代方案：使用 `in(reg)` 運算元而非 `const`。
```rs
use libc::FILE;
use std::arch::asm;

unsafe extern "C" {
    static stdin: *const FILE;
}

fn main() {
    let a: *const *const FILE;
    unsafe {
        asm!(
            "mov {}, {}",
            in(reg) &stdin,
            out(reg) a,
            options(att_syntax),
        );
    }
    println!("offset: {}", unsafe { (&raw const stdin).byte_offset_from(a)});
}
```
```text
0
```
在這種情況下，編譯器將在組語區塊之前，使用對給定符號最有效率的機制來計算 `stdin` 的位址。在此情況下，這是透過 GOT 進行查找，但對於本地定義的符號，則不需要 GOT 查找。

### 在其他節中使用

二進位檔案的 `.text` 節包含可執行機器碼，且此節通常是不可變的。這確保了如果許多程式載入相同的共享函式庫，構成 `.text` 節的部分在每個副本中將是相同的，這意味著相同的實體記憶體可以在函式庫的每個副本中重複使用。

然而，`.text` 節以外的節可能不是不可變的。例如，包含 `static mut` 變數的節是可變的。在這種情況下，我們可以利用一種稱為*重定位*（relocation）的機制。這是給 dl 載入器的指令，告訴它用給定符號的位址*替換*特定位置。

當您使用 `const` 運算元將值放置在自訂節中時，必要時會自動使用重定位。這意味著，即使在以下範例中 `FORTY_TWO` 和 `stdin` 的位址尚未確定，仍然可以將位址儲存在靜態資料中：
```rs
use libc::FILE;
use std::arch::asm;

static FORTY_TWO: i32 = 42;

unsafe extern "C" {
    static stdin: *const FILE;
    static my_section_start: usize;
}

fn main() {
    // This asm block no longer computes a value at runtime. Instead,
    // it injects directives that instruct the assembler to create a
    // new section in the compiled binary and write data to it.
    #[allow(named_asm_labels)]
    unsafe {
        asm!(
            ".pushsection .my_data_section, \"aw\"",
            ".globl my_section_start",
            ".balign 8",
            "my_section_start:",
            ".quad {} - .", // period = address of this .quad
            ".quad {}",
            ".quad {}",
            ".popsection",
            const &FORTY_TWO,
            const &FORTY_TWO,
            const &stdin,
            options(att_syntax),
        );
    }

    let section: *const usize = unsafe { &my_section_start };

    let value1 = unsafe { *section.add(0).cast::<isize>() };
    let value2 = unsafe { *section.add(1).cast::<*const i32>() };
    let value3 = unsafe { *section.add(2).cast::<*const *const FILE>() };

    println!("{},{}", value1, unsafe { (&raw const FORTY_TWO).byte_offset_from(section) });
    println!("{:p},{:p}", value2, &raw const FORTY_TWO);
    println!("{:p},{:p}", value3, &raw const stdin);
}
```
```text
-75980,-75980
0x5a1f461700ac,0x5a1f461700ac
0x7da04bf026b0,0x7da04bf026b0
```
在這種情況下，組語區塊最終建立了一個包含三個整數的節：

* 從該節到 `FORTY_TWO` 全域的偏移量。
* `FORTY_TWO` 全域的位址。
* `stdin` 全域的位址。

這三個值中只有第一個是實際的常數值，如果您檢查二進位檔案，節中的實際值將是 `-75980, 0, 0`。這兩個零在程式載入到記憶體時，根據連結器發出的重定位填入。

請注意，如果您嘗試將 `stdin` 與 `{} - .` 一起使用以使其相對化，則編譯將失敗，因為當符號來自動態載入函式庫時，沒有重定位可以插入相對位址。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

`const` 運算元根據提供的引數有不同的行為。它接受以下型別：

* 任何整數型別。
* 指向有大小型別的原始指標和參考。
* 函式指標。

引數使用常數求值進行計算。

### 整數值

如果引數型別是任何整數型別，則值會作為純文字插入 asm 區塊中。此行為在今日的穩定版 Rust 中已存在。

如果引數型別是原始指標，但原始指標的值是整數，則行為與傳入整數型別時相同。這包括以下情況：

* `core::ptr::null()`
* `0xA000_000 as *mut u8`
* `core::ptr::null().wrappind_add(1000)`
* `core::ptr::without_provenance(1000)`

### 指向命名符號的指標值

當引數型別是指向命名符號的原始指標、參考或函式指標時，編譯器會將 `symbol_name` 作為純文字插入 asm 區塊中。在這種情況下，它等同於使用 `sym` 運算元。

當指標是從命名符號建立的，但相對於符號本身有偏移量（例如，指向符號的欄位）時，編譯器會將 `symbol_name+offset`（或 `symbol_name-offset`）作為純文字插入 asm 區塊中。在這種情況下，使用帶有 const 運算元的 `{}` 等同於使用帶有 `sym` 運算元的 `{}+offset`（或 `{}-offset`）。

編譯器可以選擇透過直接插入 asm 來發出符號名稱，或使用某些後端特定的運算元（例如 `'i'` 或 `'s'`），具體取決於後端的支援情況。

### 指向未命名全域的指標值

並非所有全域都有名稱。例如，使用靜態提升（static promotion）建立靜態儲存的變數時，該全域的位置沒有名稱。

在這種情況下，編譯器將為符號生成一個名稱，並使用新生成的符號按照與命名符號相同的規則發出 `symbol_name` 或 `symbol_name+offset`（或 `symbol_name-offset`）。

編譯器可以為此符號選擇任何名稱。名稱可以由 rustc 選擇並作為 `symbol_name` 或 `symbol_name+offset`（或 `symbol_name-offset`）發送到後端，或者 rustc 可以使用後端特定的運算元（例如 `'i'`）將指標傳遞給後端，讓後端選擇名稱。

### 強制轉型

常數參數將成為函式指標的強制轉型點。這意味著當函式項目被傳遞給 `const` 引數時，它將被強制轉型為函式指標。同樣的情況也適用於沒有捕獲的閉包。

不會發生其他強制轉型。

## 缺點
[drawbacks]: #drawbacks

新運算元支援 `sym` 運算元支援的每個使用案例（執行緒本地變數可能除外）。在 `const` 用於可以改用 `sym` 的情況時，發出警告可能有意義，也可能沒有意義。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為何擴展 `const` 運算元

本 RFC 提議向現有的 `const` 運算元添加指標支援，而非添加新運算元或擴展 `sym` 運算元。我認為這是合理的，因為在許多其他上下文中，常數求值的指標與 `const` 關鍵字配合使用。

擴展 `sym` 運算元不是可行的解決方案，因為它接受的引數類型。目前，`sym` 運算元接受路徑，因此如果我們擴展它以也支援指標，則 `sym MY_GLOBAL` 和 `sym &MY_GLOBAL` 將是等效的。或者更糟糕的是，如果 `MY_GLOBAL` 具有原始指標型別，則 `sym MY_GLOBAL` 變得模糊。

添加新運算元是一個選項，但我認為沒有任何理由這樣做。對任何可以在常數求值期間求值的內容使用 `const` 名稱在 Rust 中完全正常，即使絕對位址直到執行時才確定。

如果我們希望為接受指標值的運算元選擇 `const` 以外的名稱，則應謹慎選擇一個不會與本 RFC 末尾未來可能性部分中提議的 `memory` 運算元混淆的名稱。`const` 這個名稱不存在此問題。

### 關於寬指標
[wide-pointers]: #what-about-wide-pointers

當將 `&str` 或 `&[u8]` 傳遞給內嵌組語區塊時，將其視為給定字串的位址可能是合理的。然而，這可能與*插值*產生混淆。

插值是指將字串逐字插入組語中。例如，您可以想像有一個包含符號名稱的字串，並將其逐字插入：
```rs
use std::arch::asm;

static FORTY_TWO: i32 = 42;

fn main() {
    let a: *const i32;
    unsafe {
        asm!(
            "mov ${}, {}",
            interpolate "FORTY_TWO",
            out(reg) a,
            options(att_syntax),
        );
    }
    println!("{:p}", a);
}
```
甚至插值整個指令：
```rs
use std::arch::asm;

static FORTY_TWO: i32 = 42;

fn main() {
    let a: *const i32;
    unsafe {
        asm!(
            "{}, {}",
            interpolate "mov $FORTY_TWO",
            out(reg) a,
            options(att_syntax),
        );
    }
    println!("{:p}", a);
}
```
為了避免與此假設性的插值運算元產生混淆，本 RFC 提議寬指標不能傳遞給 `const` 運算元。若要插入指向字串的指標，您必須這樣做：
```rs
const "my_string".as_ptr()
```

### 展開中的歧義

常數求值對指標可以執行的操作非常嚴格。這意味著指標的來源（provenance）始終明確地決定了展開中應使用哪個符號。

任何未來引入此處歧義的語言特性都必須解決它們對 `const` 運算元的影響。此類特性的範例是在常數求值期間將指標轉型為整數。

### 關於程式碼生成單元

Rust 可以選擇將 crate 拆分為多個程式碼生成單元以啟用並行編譯。這對本 RFC 不是問題，因為當程式碼生成單元被靜態連結時，來自不同單元的符號之間的偏移量變為已知常數。這允許連結器正確解析它們之間的參考。

### 實作複雜性

此特性在 rustc 中的實作很直接。編譯器的唯一責任是對指標執行常數求值，然後將結果符號和偏移量插入組語字串中。處理重定位和符號解析的所有複雜邏輯都由後端（LLVM）和連結器處理。Rustc 本身不需要實作任何此類邏輯。

### 大偏移量與記憶體運算元

Sarah 在 [GitHub 上](https://github.com/rust-lang/rust/issues/128464#issuecomment-2859580807) 提出了關於大偏移量的疑慮。在這個疑慮中，假設我們將把
```rs
asm!("lea rax, {P}", P = const &3usize);
```
展開為
```rs
asm!("lea rax, [rip + three_symbol]");
```
然而，這個展開是使用記憶體運算元 `'m'` 時得到的結果。這不是本 RFC 使用的展開方式。本 RFC 提議的 `const` 運算元對應於 C 中的 `'i'` 運算元，*而非* `'m'` 運算元。這裡的主要區別是 `'m'` 運算元操作的是*指標後面的位置*，而 `'i'` 運算元操作的是指標值本身。

這意味著 Sarah 分享的程式碼[在大多數 Rust 目標平台上將因連結器錯誤而失敗](https://play.rust-lang.org/?version=stable&mode=debug&edition=2024&gist=c583db3a2aa7f007381eaec2029fd040)，因為它缺少 `[rip + _]`。在 Intel 語法下的組語中，方括號是您解除引用位址的方式。如果您想要 Sarah 使用的展開方式，您必須改寫成這樣：
```rs
asm!("lea rax, [rip + {P}]", P = const &3usize);
```
（[playground](https://play.rust-lang.org/?version=stable&mode=debug&edition=2024&gist=684dc97aedb328b95c45b9725e1c0be5)）

這使用了相對簡單的展開方式，即逐字插入符號名稱。

總結來說，Sarah 分享的關於 `lea` 指令被 LLVM 篡改的疑慮，主要在我們添加 Rust 等效於 `'m'` 運算元時才相關，因為該運算元使用更複雜的展開方式，您需要理解它展開到的指令。

#### 為何不改用記憶體運算元？

促使本 RFC 產生的實際使用案例是 Linux 核心中的追蹤點（tracepoints）。在這裡，我們需要將相對符號放入一個節中
```text
.pushsection .my_data_section, "aw"
.balign 8
.quad {} - .
.popsection
```
其中 `{}` 是 `static` 中某個*欄位*的位址。記憶體運算元無法做到這一點。

## 先前技術
[prior-art]: #prior-art

與 C 內嵌組語相比，此特性與 `'i'` 運算元最為相似。然而，`'i'` 運算元在實際使用中比本 RFC 所提議的方式更不可靠。例如，以下 C 程式碼：
```c
#include <stdio.h>

static const int FORTY_TWO = 42;

int main(void) {
    const int *a;

    __asm__ (
        "movabs %1 - ., %0"
        : "=r" (a)
	    : "i" (&FORTY_TWO)
    );

    printf("%p\n", (void *)a);

    return 0;
}
```
在編譯時，其行為將與 `const` 運算元相同。然而，實際上 Clang 在使用 GOT 重定位的 x86 目標平台上無法編譯此程式碼，而 GCC 則可以正常編譯。

另一個區別是，C 會接受執行時值傳遞給 `'i'` 運算元，只要編譯器能夠將其最佳化為常數值即可。也就是說，`'i'` 運算元是否能夠編譯取決於編譯器最佳化。這意味著在 C 中，您可以有一個接受指標引數的函式，並將其傳遞給 `'i'` 運算元。只要函式被內聯且呼叫者提供了常數值，這就能夠編譯。

為了避免編譯器最佳化（包括內聯決策！）影響程式碼是否能夠編譯，本 RFC 提議 `const` 運算元需要常數求值，即使這意味著將指標作為函式引數傳遞需要使用如下技巧：
```rs
use std::arch::asm;

trait HasGlobal {
    const PTR: *const Self;
}

static MY_I32: i32 = 42;
impl HasGlobal for i32 {
    const PTR: *const i32 = &MY_I32;
}

fn get_addr<T: HasGlobal>() -> *const T {
    let mut addr: *const T;
    unsafe {
        asm!(
            "lea {1}(%rip), {0}",
            out(reg) addr,
            const T::PTR,
            options(att_syntax)
        );
    }
    addr
}
```

## 未來可能性
[future-possibilities]: #future-possibilities

未來，我們可能希望考慮添加 Rust 目前缺少的其他運算元。

### 記憶體運算元

添加 Rust 等效於 `'m'` 運算元（也稱為記憶體運算元）是合理的。其原理是運算元接受指標引數，但展開為指標後面的位置而不是指標本身。也就是說，運算元包含隱式解除引用。

記憶體運算元之所以有用，是因為它為編譯器/組譯器提供了更大的靈活性。例如，如果您使用內嵌組語從全域變數讀取，編譯器可以選擇幾種展開方式之一：

* 如果全域的位址在連結時是逐字已知的，則可以將逐字位址硬式編碼到指令中。
* 如果全域的 rip 相對位址是已知的，則可以改用 rip 相對指令。
* 如果全域在另一個動態函式庫中，編譯器可以在組語區塊之前將位址載入到暫存器中，並在運算元的位置插入該暫存器。

也就是說，該運算元更受限，因為它不允許您存取位址作為值，但這也使它更靈活。使用記憶體運算元時，您通常不需要關心目標符號在哪裡定義。

請注意，使用記憶體運算元時，不需要常數求值。如果指標是執行時值，它將被載入到暫存器中，運算元將展開為使用該暫存器的某些內容。

### 插值

我們可以添加一個運算元，用於將字串逐字插值到組語中。更多資訊請參見[關於寬指標的部分][wide-pointers]。

### 格式規格

類似於 `println!` 如何使用 `{:x}` 或 `{:?}` 等格式規格來改變值的印出方式，`asm!` 格式字串可以擴展以支援其運算元的規格。這將提供一種更方便的方式來請求架構特定的格式，而無需使用者手動編寫。

例如，可以引入 `pcrel` 規格用於程式計數器相對定址，使用方式如 `asm!("lea {0:pcrel}, rax", sym MY_GLOBAL)`。規格（`:pcrel`）修改運算元的呈現方式。在 x86 上，行為將是：

* 對於整數（`const 123`），`{0:pcrel}` 將展開為帶有美元符號的整數值：`$123`。
* 對於符號運算元（`sym my_symbol`），`{0:pcrel}` 將展開為 `my_symbol(%rip)`。
* 對於偏移符號運算元（`const &MY_GLOBAL.field`），`{0:pcrel}` 將展開為 `(symbol+offset)(%rip)`。

此語法可以應用於 `sym` 和 `const` 運算元。這種格式化在組語語言的特殊情況下非常有用。例如，在 x86 上：

* 一方面，`symbol(%rip)` 表示 `%rip + (symbol - %rip)`（括號中的部分在連結時計算），因此它等於只寫 `symbol`，只是指令使用 rip 相對定址。
* 另一方面，`100(%rip)` 表示 `%rip + 100`，因此它*不*等於 `100`。在這個上下文中，實際表示 100 的是 `$100`。

因此，能夠格式化為 `symbol(%rip)` 或 `$100` 是相當有用的。

請注意，`{:pcrel}` 是裸 `const`/`sym` 運算元與記憶體運算元之間有趣的中間地帶。一方面，展開方式將是架構特定的，因此它比 `symbol+offset` 展開更複雜。但與記憶體運算元不同，它不需要理解在 asm 區塊中使用它的上下文。
