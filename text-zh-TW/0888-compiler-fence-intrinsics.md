> 本文為 [RFC 0888](https://rust-lang.github.io/rfcs/0888-compiler-fence-intrinsics.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: compiler_fence_intrinsics
- Start Date: 2015-02-19
- RFC PR: [rust-lang/rfcs#888](https://github.com/rust-lang/rfcs/pull/888)
- Rust Issue: [rust-lang/rust#24118](https://github.com/rust-lang/rust/issues/24118)

## 摘要

新增用於單執行緒記憶體屏障的內建函式（intrinsics）。

## 動機

Rust 目前透過一組內建函式支援記憶體屏障，包括 `atomic_fence` 及其變體，這些會產生機器指令，適合作為跨處理器的屏障。然而，目前尚無編譯器層級的單執行緒屏障支援，即不會產生機器指令的屏障。

某些使用情境要求編譯器不得跨越指定屏障重新排序載入或儲存操作，但不需要對應的硬體保證，例如當一個執行緒與將在同一執行緒上執行的訊號處理器互動時。透過省略屏障指令，可以避免相對昂貴的機器操作。

此功能的 C++ 等價物是 `std::atomic_signal_fence`。

## 詳細設計

新增四個用於單執行緒屏障的語言內建函式：

 * `atomic_compilerfence`
 * `atomic_compilerfence_acq`
 * `atomic_compilerfence_rel`
 * `atomic_compilerfence_acqrel`

這些函式與現有的 `atomic_fence` 內建函式具有相同的語意，但僅限制編譯器的記憶體重新排序，而非硬體的。

現有的屏障內建函式在 libstd 中以安全包裝函式匯出，但本設計不為新的內建函式匯出安全包裝函式。現有的屏障函式在需要單執行緒屏障的場景下仍能正確運作，只是效率略有降低。不透過安全包裝函式公開這些新的內建函式，可以減少在特定情境下對於該使用哪種屏障的混淆，同時仍提供使用者在適當時機選擇使用單執行緒屏障的能力。

## 替代方案

 * 不做任何改變。現有的屏障內建函式支援所有使用情境，但在某些適合使用僅編譯器屏障的場景下會對效能產生負面影響。

 * 建議使用行內組合語言來達到類似效果，例如 `asm!("" ::: "memory" : "volatile")`。LLVM 專門為此情境提供了一個 IR 項目（`fence singlethread`），因此我認為利用 LLVM 中的這個功能是最合適的，因為其語意定義更為嚴謹，且較不可能產生意外（但不一定是錯誤的）行為。

## 未解決的問題

這些內建函式可能用不同的名稱會更合適，例如 `atomic_signal_fence` 或 `atomic_singlethread_fence`。編譯器中現有的原子內建函式實作不允許在其名稱中使用底線，且我認為將此構造稱為「compiler fence」比「signal fence」更為清楚，因為並非所有使用情境都涉及訊號處理器，因此選擇了目前的名稱。
