> 本文為 [RFC 2412](https://rust-lang.github.io/rfcs/2412-optimize-attr.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `optimize_attr`
- Start Date: 2018-03-26
- RFC PR: [rust-lang/rfcs#2412](https://github.com/rust-lang/rfcs/pull/2412)
- Rust Issue: [rust-lang/rust#54882](https://github.com/rust-lang/rust/issues/54882)

## 摘要
[summary]: #summary

本 RFC 引入 `#[optimize]` 屬性，用於在各個項目層級控制最佳化等級。

## 動機
[motivation]: #motivation

目前，rustc 只有少數幾個全域套用至 crate 的最佳化選項。在搭配 LTO 和僅限 RLIB 的 crate 時，這些選項會套用至整個程式，這進一步降低了控制最佳化的能力。

對於嵌入式等應用場景而言，滿足程式大小限制至關重要。這意味著程式碼必須有意識地選擇某一個最佳化等級。若缺乏一種方法，能夠選擇性地以不同方式最佳化程式的不同部分，使用者便無法充分發揮硬體的最大效能。

在 C 工具鏈中，透過以不同選項編譯相關的程式碼產生單元（物件），相對容易實現選擇性最佳化。在 Rust 生態系中，由於不存在此類單元的概念，因此需要另一種解決方案。

透過 `#[optimize]` 屬性，可以為個別項目標注最佳化等級，使其與全域最佳化選項採用不同的最佳化方式。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### `#[optimize(size)]`

有時，最佳化是執行時間與程式碼大小之間的取捨。某些最佳化，例如迴圈展開，平均會使程式碼大小增加數倍（相較於原始函式大小），卻只帶來微幅的效能提升。若此類最佳化並不理想……

```rust
#[optimize(size)]
fn banana() {
    // code
}
```

……這將指示 rustc 更謹慎地考量此取捨，避免以增大程式碼體積為代價進行最佳化，而傾向產生更小的程式碼。這也可能影響最終二進位檔中所選用的指令。

請注意，`#[optimize(size)]` 是一個提示，而非強制要求，編譯器在最佳化時，仍可能做出使函式體積相較於完全未最佳化結果更大的決策。

當檢視生成的程式碼時，若發現函式不必要地龐大，但仍偏好使用 `-O` 而非 `-C opt-level=s` 或 `-C opt-level=z` 時，建議使用此屬性。

### `#[optimize(speed)]`

相反地，當使用其中一個針對程式碼大小的全域最佳化選項時（`-Copt-level=s` 或 `-Copt-level=z`），效能分析可能會發現某些函式不必要地成為「熱點」。在這種情況下，可以為這些函式標注 `#[optimize(speed)]`，讓編譯器盡力產生更快速的程式碼。

```rust
#[optimize(speed)]
fn banana() {
    // code
}
```

與 `#[optimize(size)]` 類似，`speed` 對應項也是一個提示，其結果很可能不會與使用全域速度最佳化選項相同。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

套用至項目或運算式的 `#[optimize(size)]` 屬性，將指示最佳化管線避免套用可能導致大小增加的最佳化，並指示機器碼產生器產生更小而非更快的程式碼。

套用至項目或運算式的 `#[optimize(speed)]` 屬性，將指示最佳化管線套用可能帶來效能提升的最佳化，並指示機器碼產生器產生更快而非更小的程式碼。

`#[optimize]` 屬性僅是對編譯器的提示，不保證會產生任何不同的程式碼。

若 `#[optimize]` 屬性套用至某個群組項目（例如 `mod` 或 crate），它會遞移性地傳播至群組項目內定義的所有項目。請注意，就本 RFC 而言，函式也是一種「群組」項目，套用至函式的 `#[optimize]` 屬性將傳播至函式主體內定義的其他函式或閉包。

`#[optimize]` 屬性也可以使用目前不穩定的 `stmt_expr_attributes` 特性，套用至閉包運算式。

對單一項目或運算式同時指定多個不相容的 `#[optimize]` 選項是一種錯誤。更明確的 `#[optimize]` 屬性會覆蓋已傳播的屬性。

當全域速度最佳化選項已設定時（即 `-C opt-level=1-3`），`#[optimize(speed)]` 不會有任何效果。同樣地，當全域大小最佳化選項已設定時（即 `-C opt-level=s/z`），`#[optimize(size)]` 也不會有任何效果。當全域未進行任何最佳化時（即 `-C opt-level=0`），所有 `#[optimize]` 屬性都不會有任何效果。在其他所有情況下，`#[optimize]` 屬性與全域最佳化等級的*確切*互動方式未作規定，留待實作決定。

套用至非函式類項目（例如 `struct`）或非函式類運算式（即非閉包）的 `#[optimize]` 屬性，在本 RFC 中被視為「未使用」，應觸發 `unused_attribute` lint（除非透過例如傳播的方式，將相同屬性用於函式類項目或運算式）。未來的 RFC 可能會為此屬性在此類定義上賦予某些行為。

## 實作方式

對於 LLVM 後端，這些屬性可以按以下方式實作：

`#[optimize(size)]` — LLVM 層面存在明確的函式屬性。帶有 `optimize(size)` 的項目只需將 LLVM 屬性套用至函式即可。

`#[optimize(speed)]` 搭配 `-C opt-level=s/z` — 使用全域最佳化等級 `-C opt-level=2/3`，並將等效的 LLVM 函式屬性（`optsize`、`minsize`）套用至所有未帶有 `#[optimize(speed)]` 屬性的項目。

## 缺點
[drawbacks]: #drawbacks

* 並非所有替代的程式碼產生後端都能夠表達此類請求，因此 `#[optimize]` 屬性才有「這是一個提示」的說明。
    * 作為備用方案，此屬性可以透過更具體的最佳化提示來實作（例如 `inline(never)`、未來的 `unroll(never)` 等）。

## 理由與替代方案
[alternatives]: #alternatives

所提出的是一種非常語意化的解決方案（描述期望的結果，而非行為），用於解決有時需要抑制某些取捨最佳化（例如迴圈展開）的問題。

當然，替代方案是新增控制此類最佳化的屬性，例如在迴圈語句上加 `#[unroll(no)]`。`#[inline]` 標注已有此先例。

作者希望主張，我們最終應該*兩者兼具*：`#[optimize]` 適合那些檢視生成程式碼但不願深究確切原因的人，而針對性屬性則適合那些清楚知道*為何*程式碼不理想的人。

此外，目前 `optimize` 能夠做到的事，超越了任何可能的針對性屬性組合所能達到的效果，例如影響指令選擇或 switch 程式碼產生策略（跳轉表、if 鏈等）。這使得該屬性即使在未來擁有所有針對性最佳化旋鈕的情況下，仍然有其用處。

## 先前技藝
[prior-art]: #prior-art

* LLVM：`optsize`、`optnone`、`minsize` 函式屬性（在 Clang 中以某種方式公開）；
* GCC：`__attribute__((optimize))` 函式屬性，允許為每個函式設定最佳化等級並使用某些（？）`-f` 旗標；
* IAR：最佳化選項有一個「無大小限制」核取方塊，允許編譯器不考慮大小取捨地進行最佳化。只能以每個編譯單元為基礎套用。預設啟用，這對針對嵌入式使用場景的編譯器來說是適當的。

## 未解決的問題
[unresolved]: #unresolved-questions

* 我們是否也應該實作 `optimize(always)`？`optimize(level=x)`？
    * 留待未來討論，但應確保此類擴充是可行的。
* 是否應該有任何方式，指定搭配速度最佳化選項使用的全域速度最佳化等級（例如 `-Copt-level=s3` 可等效於 `-Copt-level=3` 加上 crate 項目上的 `#[optimize(size)]`）；
    * 這對 `#[optimize(speed)]` 的使用者可能有影響。
* 傳播和 `unused_attr` 的處理方式是否正確？
