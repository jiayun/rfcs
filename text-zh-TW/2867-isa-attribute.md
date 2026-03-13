> 本文為 [RFC 2867](https://rust-lang.github.io/rfcs/2867-isa-attribute.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: isa_attribute
- Start Date: 2020-02-16
- RFC PR: [rust-lang/rfcs#2867](https://github.com/rust-lang/rfcs/pull/2867)
- Rust Issue: [rust-lang/rust#74727](https://github.com/rust-lang/rust/issues/74727)

## 摘要
[summary]: #summary

本 RFC 提案一個新的函式屬性 `#[instruction_set(set)]`，讓你能夠宣告編譯函式時所使用的指令集。此外，本提案也針對 ARM 架構提出兩個初始允許值（`arm::a32` 與 `arm::t32`）。其他允許值可以在未來加入語言中。

## 動機
[motivation]: #motivation

從 `ARMv4T` 開始，許多 ARM CPU 支援兩種不同的指令集。當時它們被稱為「ARM 程式碼」和「Thumb 程式碼」，但隨著 `AArch64` 的發展，現在改稱為 `a32` 和 `t32`。與 `x86_64` 架構不同——在 `x86_64` 上，CPU 可以執行 `x86` 和 `x86_64` 程式碼，但單一程式仍只使用其中一種指令集——在 ARM 上，你可以有一個同時交錯使用 `a32` 和 `t32` 程式碼的單一程式。特定形式的分支指令允許 CPU 在每次分支時切換兩種模式，因此程式碼可以以每個函式為單位指定為 `a32` 或 `t32`。

在 LLVM 中，選擇程式碼為 `a32` 或 `t32` 是透過停用（對應 `a32`）或啟用（對應 `t32`）`thumb-mode` 目標特性來完成的。過去，Rust 能夠使用 `target_feature` 屬性來做到這一點，因為它可以在函式中新增_或移除_ LLVM 目標特性。然而，當 [RFC 2045](https://github.com/rust-lang/rfcs/blob/master/text/2045-target-feature.md) 被接受時，其最終形式不允許移除目標特性。其最終形式主要是圍繞著始終選擇_加入_額外特性而設計的，對於像 `a32`/`t32` 這樣「非 A 即 B，但不可同時存在」的情境，它已不再是正確的工具。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

某些平台支援在單一程式中使用多種指令集。一般來說，每種指令集都適合程式的特定部分。每個目標平台都有一個預設指令集（基於目標三元組）。如果你想為某個特定函式指定使用替代指令集，可以使用 `#[instruction_set(set)]` 屬性。

目前這只對 ARM 系列 CPU 有用，這些 CPU 同時支援 `arm::a32` 和 `arm::t32` 指令集。名稱以 `arm` 開頭的目標平台（例如：`arm-linux-androideabi`）預設使用 `arm::a32`，而名稱以 `thumb` 開頭的目標平台（例如：`thumbv7neon-linux-androideabi`）預設使用 `arm::t32`。

```rust
// this uses the default instruction set for your target
fn add_one(x: i32) -> i32 {
    x + 1
}

// This will compile as `a32` code on both `arm` and `thumb` targets
#[instruction_set(arm::a32)]
fn add_five(x: i32) -> i32 {
    x + 5
}
```

若指定的指令集在你所編譯的目標平台上無法使用，這會是一個編譯時錯誤。希望程式碼盡可能具有可移植性的使用者應使用 `cfg_attr`，以僅在適當的目標平台上啟用該屬性。

```rust
// This will fail to build if `arm::a32` isn't available
#[instruction_set(arm::a32)]
fn add_five(x: i32) -> i32 {
    x + 5
}

// This will build on all platforms, and apply the `instruction_set` attribute
// only on ARM targets.
#[cfg_attr(target_cpu="arm", instruction_set(arm::a32))]
fn add_six(x: i32) -> i32 {
    x + 6
}
```

如你所見，這可能會變得有些冗長，因此計劃使用 `instruction_set` 屬性的專案可能會考慮撰寫一個名稱更短的程序宏（proc-macro）。

_何時_應在函式上指定非預設指令集的具體情況是平台相關的。除非某份平台文件明確指出特定要求，否則你完全不需要考慮加入此屬性。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

每個目標平台現在都被認為具有一個預設指令集（用於缺少 `instruction_set` 屬性的函式），以及可能支援特定的額外指令集：

* 名稱以 `arm` 開頭的目標平台預設使用 `arm::a32`，但也可以使用 `arm::t32`。
* 名稱以 `thumb` 開頭的目標平台預設使用 `arm::t32`，但也可以使用 `arm::a32`。
* `instruction_set` 屬性目前未針對任何其他架構定義使用方式。
* 為避免可能的命名衝突，此屬性的慣例是將指令集本身的名稱（例如：`a32`）加上對應架構名稱作為前綴（例如：`arm`）。

此屬性可用於哪些地方：
* 此屬性可用於任何具有主體的 `fn` 項目：獨立函式、固有方法、特徵預設方法，以及特徵實作方法。
* 此屬性不能用於閉包或 `extern` 區塊宣告中。
* （允許在特徵原型上使用是未來的可能性。）

何為編譯錯誤：
* 若指定了不存在的替代指令集（例如："unicorn"），這是一個編譯器錯誤。較新版本的編譯器/語言可以自由新增額外的允許指令集值。
* 若多次指定替代指令集屬性，而每次使用都是針對_不同的架構_，則是允許的。

保證事項：
* 若在函式上指定了替代指令集，編譯器_必須_遵守該指定。這不是提示，而是保證。
* `instruction_set` 保證的確切細節因目標平台而異。
* 特別值得注意的是，`instruction_set` 屬性最有可能（以目標平台相關的方式）與函式內聯和使用內聯組合語言（inline assembly）產生交互作用。

### ARM

（此部分較為技術性，且非常平台相關）

在 ARM 上，有兩種不同的指令編碼方式。在文字/組合語言形式中，Thumb 組合語言是 ARM 組合語言的子集，但將文字組譯後實際產生的位元模式完全不同。CPU 的程式狀態暫存器（Program Status Register）中有一個位元，指示 CPU 應從程式計數器（Program Counter）地址讀取 4 個位元組並將其解讀為 `a32` 操作碼，或是讀取 2 個位元組並將其解讀為 `t32` 操作碼。由於讀取的資料量和資料解讀方式完全不同，當 CPU 的旗標設定為另一種程式碼形式時，嘗試讀取某種形式的程式碼會是未定義行為（Undefined Behavior）。

外部世界可以根據給定函式的地址判斷該函式是哪種類型的程式碼：`a32` 程式碼具有偶數地址，而 `t32` 程式碼具有奇數地址。程式計數器會忽略低位元的實際值，因此 `t32` 程式碼仍被認為是「對齊至 2」。當使用分支交換（`bx`）或分支連結交換（`blx`）指令時，目標地址的最低位元用於決定 CPU 的新程式碼狀態。當使用分支（`b`）或分支連結（`bl`）指令時，CPU 的程式碼狀態_不會_改變。

因此，對於 `a32` 和 `t32`，我們需要確保的是：標記函式所產生的程式碼具有正確的編碼，且地址正確地為偶數或奇數：

* _保證_函式的地址將正確地為偶數或奇數，且函式主體的起始部分將採用正確的編碼。
* _建議_整個函式主體以單一編碼產生。
* 若有必要，編譯器插入僅具正確編碼和地址的存根（stub），再跳轉到使用另一種編碼的函式主體，這被視為符合規範。這應被視為備用策略，但技術上它確實滿足了要求。

後端支援：
* 在 LLVM 中，這對應於在特定函式上啟用或停用 `thumb-mode` 目標特性。
* 其他未來的後端（例如：Cranelift）大概會以某種類似的方式支援這一點。一個「快速且粗糙」版本的 `a32`/`t32` 互通（interworking）可以簡單地透過將所有 `a32` 程式碼放在一個翻譯單元、所有 `t32` 程式碼放在另一個翻譯單元，再告訴連結器（linker）處理來實現。目前，Cranelift 完全不支援 ARM 晶片，但他們可以隨時間逐漸朝此方向努力。
* 由於 Miri 在 Rust 的 MIR 階段運作，此屬性不影響 Miri 的操作。如果 Miri 未來某天支援內聯組合語言，則需要將此屬性納入考量才能正確運作，但 Miri 也可以選擇不支援此屬性與內聯組合語言的組合。
* ARM 平台的組譯器（assembler）和連結器有旗標可以啟用 `a32` 和 `t32` 程式碼的「互通（interwork）」。如果使用者自行編寫組合語言並手動將其與 Rust 程式碼連結，可能需要適當調整其旗標。這大多是實作細節，不過我們可以盡力在參考文件中加以記錄，並在我們這端提供任何「良好的預設值」。

內聯：
* 如果函式呼叫被內聯，就不再有實際的分支跳轉到另一個地址，因此如果一個帶有 `instruction_set` 屬性的純 Rust 函式被內聯到呼叫者中，該屬性就不再有進一步的效果。
* 如果帶有 `instruction_set` 屬性的函式_同時_包含內聯組合語言區塊，情況就會變得複雜。即使組合語言文字_在_其被內聯進去的指令集中是有效的，要確認是否如此會涉及檢查組合語言字串，然後基於此做出決策，而這明確違背了內聯組合語言特性的設計意圖（編譯器通常不應檢查組合語言字串）。
* 不幸的是，程式設計師並不總是清楚何時會發生內聯，因為有時一個函式可能會透過呼叫堆疊的多個層次被內聯。
* 如何解決這個問題是一個未解決的問題（見下文）。

## 缺點
[drawbacks]: #drawbacks

* 新增另一個屬性會使 Rust 的設計更加複雜。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 理由

以下是一個簡單但足夠完整的程式範例，展示實際使用情況。在這個範例中，程式是為 Game Boy Advance（GBA）所設計的。我盡量將其限制在必要內容，因此所有 MMIO 定義，以及啟動並呼叫 `main` 所需的組合語言執行時環境，仍從範例中省略。

```rust
// The GBA's BIOS provides some functionality available via software
// interrupt. We expose them to Rust in our assumed assembly "runtime".
extern "C" fn {
    /// Puts the CPU into a low-power state until a vblank interrupt,
    /// and then returns after the interrupt handler completes.
    VBlankInterWait(isize, isize);
}

// We assume that the MMIO stuff is imported from somewhere.
// The exact addresses and constant values aren't important.
mod all_the_gba_mmio_definitions;
use all_the_gba_mmio_definitions::*;

fn main() {
    // All of the `write_volatile` calls here refer to
    // the method of the `*mut T` type. Proper safe abstractions
    // for all of this would complicate the example, so we
    // simply use raw pointers and one large `unsafe` block.
    unsafe {
        // set the interrupt function to be our handler
        INTR_FN_ADDR.write_volatile(core::transmute(my_inter_fn));

        // enable vblank interrupts
        DISPSTAT.write_volatile(DISPSTAT_VBLANK);
        IME.write_volatile(IME_VBLANK);
        IE.write_volatile(true);

        // set the device for a basic display mode.
        DISPCNT.write_volatile(MODE3_BG2);
        let mut x = 0;
        loop {
            // wait in a low-power state for the vertical blank to start.
            VBlankInterWait(0, 0);
            // draw one new red pixel per frame along the top.
            VRAM_MODE3.row(0).col(x).write(RED);
            x += 1;
            // loop our position as necessary so that we don't
            // go out of bounds.
            if x >= VRAM_MODE3::WIDTH { x = 0 }
        }
    }
}

/// Responds to any interrupt by clearing all interrupt flags
/// and then immediately returning with no other effect.
#[instruction_set(arm::a32)]
fn my_inter_fn() {
    INTER_BIOS_FLAGS.write_volatile(ALL_INTER_FLAGS);
    INTER_STANDARD_FLAGS.write_volatile(ALL_INTER_FLAGS);
}
```

1) 我們用中斷處理函式設置裝置。
2) 我們設置裝置在每次垂直空白開始時觸發中斷。
3) 我們設置顯示器使用基本點陣圖模式並開始我們的迴圈。
4) 迴圈的每次迭代中，我們等待垂直空白，然後將單一像素繪製到視訊記憶體中。

在這個特定裝置的情況下，硬體中斷會先到達裝置的 BIOS，然後 BIOS 再呼叫你的中斷處理函式。然而，由於 BIOS 是 `a32` 程式碼，且使用 `b` 分支指令而非 `bx` 分支交換指令，它在 CPU 處於 `a32` 狀態下跳轉到處理函式。如果處理函式是以 `t32` 程式碼撰寫，將會立即觸發未定義行為。

### 替代方案

* 擴展 `target_feature` 以允許 `#[target_feature(disable = "...")]` 並將 `thumb-mode` 加入白名單，可以在不新增另一個獨立屬性的情況下支援此功能；然而，這與 `target_feature` 屬性目前專注於 AVX 和 SSE 等特性的方向不符——這些特性的缺席不一定由其他特性的存在所補償。

* 什麼都不做也是一個選項；目前可以透過外部組合語言和建置腳本等方式引入使用其他指令集的程式碼。然而，這大大降低了人機工學（ergonomics）。

* 值得注意的是，這個特性主要改善了 Rust 對較舊型 ARM 裝置的支援。較新的裝置擁有（相對而言）更大的記憶體，通常不會從中獲益太多。它們可以直接將整個程式編譯為 `a32`，而無需獲得 `t32` 程式碼的空間節省優勢。

## 先前藝術
[prior-art]: #prior-art

在 C 語言中，你可以使用 `__attribute__((target("arm")))` 和 `__attribute__((target("thumb")))` 來存取類似的功能。這是一個編譯器特定的擴展，但 GCC 和 Clang 都支援它（[這個 PR](https://reviews.llvm.org/D33721) 似乎就是將此功能加入 LLVM/clang 的那個）。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 我們如何確保 `instruction_set` 與內聯組合語言始終能正確地交互作用？這不是實作的阻礙，但需要在屬性穩定化（Stabilization）之前解決。
  * 目前，LLVM 不會將 `a32` 函式內聯到 `t32` 函式中（反之亦然），因為它們被視為不同的程式碼目標。然而，這不一定是 LLVM 的保證，可能只是目前的實作方式，因此需要進一步調查。

## 未來可能性
[future-possibilities]: #future-possibilities

* 若 Rust 獲得對 65C816 的支援，`#[instruction_set(?)]` 屬性可能會被擴展以允許切換到其 65C02 相容模式並切換回來。

* MIPS 有一種 16 位元編碼，使用與 ARM 類似的方案——當某個函式使用 16 位元編碼時，其地址的低位元會被設置。

* 未來版本或許能將此屬性應用於特徵原型，在這種情況下，該方法的所有實作都將繼承該屬性。主要問題是如何正確地規範它，以及它會為編譯器帶來額外的複雜性，卻獲益甚微。
  * 即使沒有這個改變，特徵的特定實作仍可在其方法上使用此屬性。

* LLVM 最終可能獲得對指令集間呼叫的支援，允許在兩種架構之間進行呼叫（例如：PowerPC/RISC-V 混合架構）。
