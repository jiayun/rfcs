> 本文為 [RFC 2250](https://rust-lang.github.io/rfcs/2250-finalize-impl-dyn-syntax.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2017-12-16
- RFC PR: [rust-lang/rfcs#2250](https://github.com/rust-lang/rfcs/pull/2250)
- Rust Issue: [rust-lang/rust#34511](https://github.com/rust-lang/rust/issues/34511)

## 摘要
[summary]: #summary

在穩定化 `impl Trait` 和 `dyn Trait` 這兩個功能之前，先確定其具有多個界限時的語法。

## 動機
[motivation]: #motivation

目前 `impl Trait1 + Trait2` / `dyn Trait1 + Trait2` 中 `+` 的優先順序在型別語法中造成了不一致性。
本 RFC 概述了幾種可能的語法替代方案，並建議其中一種用於穩定化。

## 引導層級說明
[guide-level-explanation]: #guide-level-explanation

選擇「替代方案 2」（見參考層級說明）進行穩定化。

`impl Trait1 + Trait2` / `dyn Trait1 + Trait2` 現在在所有作為一元運算子內部使用的情境中都需要括號，例如 `&(impl Trait1 + Trait2)` / `&(dyn Trait1 + Trait2)`，這與不帶前綴的特徵物件型別類似，例如 `&(Trait1 + Trait2)`。

此外，在所有 `impl` 或 `dyn` 中的 `+` 存在歧義的情況下都需要括號。
例如，`Fn() -> impl A + B` 可以被解釋為 `(Fn() -> impl A) + B`（低優先 plus）或 `Fn() -> (impl A + B)`（高優先 plus），因此我們拒絕消歧，並要求明確的括號。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 目前情況

在目前的實作中，當我們看到 `impl` 或 `dyn` 時，無論上下文如何，都會貪婪地開始解析後續由 `+` 分隔的界限，因此 `+` 實際上獲得了最高優先順序。

例如：
- `&dyn A + B` 被解析為 `&(dyn A + B)`
- `Fn() -> impl A + B` 被解析為 `Fn() -> (impl A + B)`
- `x as &dyn A + y` 被解析為 `x as &(dyn A + y)`

與不帶前綴的特徵物件型別解析方式相比
（[RFC 438](https://github.com/rust-lang/rfcs/pull/438)）：
- `&A + B` 被解析為 `(&A) + B`，這是一個錯誤
- `Fn() -> A + B` 被解析為 `(Fn() -> A) + B`
- `x as &A + y` 被解析為 `(x as &A) + y`

也與界限本身的一元運算子相比：
- `for<'a> A<'a> + B` 被解析為 `(for<'a> A<'a>) + B`，
而非 `for<'a> (A<'a> + B)`
- `?A + B` 被解析為 `(?A) + B`，而非 `?(A + B)`

一般來說，在所有情境（運算式、模式配對、型別）中，`+` 這類二元運算的優先順序低於一元運算。因此，目前實作的優先順序帶來了不一致性，可能違反直覺。

### 替代方案 1：高優先 `+`（維持現狀）

優點：
- 在 `impl` / `dyn` 之後對 `+` 進行高優先的貪婪解析有一個好處——在所有替代方案中，它需要的括號最少。
只有在需要阻止貪婪行為時才需要括號，
例如 `Fn() -> &(dyn Write) + Send`，這種情況並不常見。

缺點：
- 運算子優先順序不一致，可能令人意外。
- `impl` / `dyn` 是一種較為奇特的語法結構，它不是一般的一元運算子，而是描述如何解釋後續標記的前綴。
特別是，如果 `impl A + B` 因某種原因需要加括號，必須寫成 `(impl A + B)` 而非 `impl (A + B)`。第二種寫法是解析錯誤，但有些人認為它應該有效，好像 `impl` 是一元運算子一樣，這讓他們感到意外。

### 替代方案 2：低優先 `+`

基本上，`impl A + B` 使用與 `A + B` 相同的規則來解析。

如果 `impl A + B` 位於像 `&` 這樣的高優先運算子內，則必須加括號。
如果它位於型別語法與運算式語法的交叉點，例如 `expr1 as Type + expr2`，同樣必須加括號。

`&dyn A + B` / `Fn() -> impl A + B` / `x as &dyn A + y` 必須分別改寫為
`&(dyn A + B)` / `Fn() -> (impl A + B)` / `x as &(dyn A + y)`。

有一個位置需要特別說明，即函式回傳型別中的位置：
```rust
fn f() -> impl A + B {
    // Do things
}
```
這可能是 `impl Trait` 型別最常見的使用位置。
理論上，它不需要任何括號——它不在一元運算子內，也不跨越運算式邊界。
然而，它與函式類型特徵（function-like traits）和函式指標在回傳型別中需要括號（`Fn() -> (impl A + B)` / `fn() -> (impl A + B)`）的情況相比，會產生一定的感知不一致性，因為它們本身可以出現在一元運算子和型別轉換中。
因此，如果避免這種不一致性被認為比人因工學更重要，則可以在函式定義中同樣要求括號。
```rust
fn f() -> (impl A + B) {
    // Do things
}
```

優點：
- 二元運算子與一元運算子的優先順序一致。
- 括號需要的場合相對較少（除非我們在函式定義中也要求括號）。

缺點：
- 括號比「替代方案 1」多。
- `impl` / `dyn` 仍然是一種較為奇特的前綴結構，且 `dyn (A + B)` 不是有效語法。

### 替代方案 3：一元運算子

`impl` 和 `dyn` 可以成為型別語法中的一般一元運算子，就像 `&` 或 `*const` 一樣。
將它們應用於除了（可能加括號的）路徑（單一的 `A`）或「舊式特徵物件」（`A + B`）以外的任何其他型別都會成為錯誤，但如果未來發現其他用途，這一點可以改變。

`&dyn A + B` / `Fn() -> impl A + B` / `x as &dyn A + y` 必須分別改寫為
`&dyn(A + B)` / `Fn() -> impl(A + B)` / `x as &dyn(A + y)`。

回傳型別中含有 `impl A + B` 的函式定義也必須改寫。
```rust
fn f() -> impl(A + B) {
    // Do things
}
```

優點：
- 二元運算子與一元運算子的優先順序一致。
- `impl` / `dyn` 是一般的一元運算子，`dyn (A + B)` 是有效語法。

缺點：
- 需要最多的括號，括號永遠是必要的。
括號會成為雜訊，如果像 `Box<Write + Send>` 這樣的寫法要變成 `Box<dyn(Write + Send)>`，人們可能更不願意在特徵物件中使用 `dyn`。

### 其他替代方案

可以根據上下文使用兩種不同的語法
（https://github.com/rust-lang/rfcs/pull/2250#issuecomment-352435687）——
在引數列表中（如 `Box<dyn A + B>` 或 `Fn(impl A + B, impl A + B)`）使用替代方案 1/2，在其他情況下（`&dyn (A + B)`）使用替代方案 3。

### 相容性

這些替代方案按嚴格程度從最寬鬆的替代方案 1 到最嚴格的替代方案 3 排列，但從更嚴格的替代方案切換到更寬鬆的替代方案並不完全是向後相容的。

從 2/3 切換到 1 在極少數情況下可能改變合法程式碼的語義。
從 3 切換到 2/1 需要保留 `impl` / `dyn` 後面帶括號的語法。

替代方案 2 可以向後相容地擴展為「寬鬆版 3」，其中像 `dyn (A + B)` 這樣的括號是允許的，但技術上並非必要。
這種括號可以讓期望 `dyn (A + B)` 能夠有效的人感到滿意，但會因為引入更多語法歧義而使解析變得複雜。

雖然像 `&` 這樣的一元運算子「顯然」比 `+` 有更高的優先順序，但像 `Fn() -> impl A + B` 這樣的情況就沒有那麼明顯了。
替代方案 2 認為「低優先 plus」的優先順序低於 `Fn`，因此 `Fn() -> impl A + B` 可以被視為 `(Fn() -> impl A) + B`，然而讓 `+` 比 `Fn` 有更高的優先順序（但仍然低於 `&`）可能更直覺，也與 `fn` 項目更一致。
作為一個即時解決方案，我們拒絕消歧這種情況，將 `Fn() -> impl A + B` 視為錯誤，這樣我們未來可以更改規則，將 `Fn() -> impl A + B`（以及在長期棄用期後可能連 `Fn() -> A + B`）解釋為 `Fn() -> (impl A + B)`（以及 `Fn() -> (A + B)`）。

### 實驗性驗證

所有替代方案應用於 rustc 和 libstd 程式碼庫的結果可以在[此分支](https://github.com/petrochenkov/rust/commits/impldyntest)找到。
第一個提交是基準線（替代方案 1），後續的提交顯示了切換到替代方案 2 和 3 所需的變更。替代方案 2 比替代方案 3 需要更少的變更。

根據 RFC 作者的解讀，替代方案 3 因為 `Box` 的普遍使用以及其他技術上不需要括號卻被替代方案 3 強制要求的情境，被認為是不切實際的。
替代方案 2 所需的括號數量有限，並且看起來是合理的，因為它們遵循一元運算子和二元運算子的「正常」優先順序。

## 缺點
[drawbacks]: #drawbacks

見上文。

## 理由與替代方案
[alternatives]: #alternatives

見上文。

## 未解決問題
[unresolved]: #unresolved-questions

無。
