> 本文為 [RFC 1192](https://rust-lang.github.io/rfcs/1192-inclusive-ranges.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: inclusive_range_syntax
- Start Date: 2015-07-07
- RFC PR: [rust-lang/rfcs#1192](https://github.com/rust-lang/rfcs/pull/1192)
- Rust Issue: [rust-lang/rust#28237](https://github.com/rust-lang/rust/issues/28237)

## 摘要

允許使用 `x...y` 表達式來建立包含的範圍。

## 動機

包含的範圍有多種使用情境，語義上包含兩個端點。例如，從 `0_u8` 疊代到包含某個數字 `n`，目前可以透過 `for _ in 0..n + 1` 來完成，但當 `n` 為 `255` 時會失敗。此外，某些可疊代的事物只有在某些情況下才有意義的後繼運算，例如 `'a'..'{'` 等同於包含的範圍 `'a'...'z'`：`{` 排在 `z` 之後完全只是表示法的巧合。

`...` 語法與目前用於排除的範圍的 `..` 相呼應：更多的點代表更多的元素。

## 詳細設計

`std::ops` 定義了

```rust
pub struct RangeInclusive<T> {
    pub start: T,
    pub end: T,
}

pub struct RangeToInclusive<T> {
    pub end: T,
}
```

在表達式中撰寫 `a...b` 會被脫糖為 `std::ops::RangeInclusive { start: a, end: b }`。在表達式中撰寫 `...b` 會被脫糖為 `std::ops::RangeToInclusive { end: b }`。

`RangeInclusive` 實作了標準特徵（`Clone`、`Debug` 等），並實作了 `Iterator`。

在模式中使用 `...` 仍然是測試是否包含在該範圍內，*而非*結構體匹配。

作者預見不到向後相容性的問題。特別是，像 `1...` 這樣的語法，一種 token 化方式是 `1. ..`，即左側是一個浮點數，然而幸運的是，它實際上被 token 化為 `1 ...`，因此在目前的編譯器中是一個錯誤。

這個 `struct` 定義與現有的 `Range` 最大程度地保持一致。`a..b` 和 `a...b` 大小相同且具有相同的欄位，只是在語義上有預期的差異。

範圍 `a...b` 包含所有滿足 `a <= x && x <= b` 的 `x`。因此，包含的範圍在 `a <= b` 時且僅在此時為非空。當範圍可疊代時，非空範圍在疊代時至少會產生一個項目。因為 `T::MAX...T::MAX` 是一個非空範圍，疊代需要相比半開放的 `Range` 進行額外處理。因此，對空範圍 `y...y` 呼叫 `.next()` 會產生值 `y` 並調整範圍使得 `!(start <= end)`。提供這樣的範圍對型別 `T` 來說不是負擔，因為任何這樣的範圍都是可接受的，且只需要 `PartialOrd`，所以可以用一個滿足 `!(n <= n)` 的不可比較值 `n` 來達成。呼叫者通常不應該期望疊代後 `start` 或 `end` 會有任何特定值，建議使用 `ExactSizeIterator::is_empty` 來偵測空範圍，而非直接觀察欄位。

請注意，因為範圍不要求是良構的，它們有比僅需要後繼函式更強的約束：它們需要一個 `b 可從 a 到達` 的謂詞（即 `a <= b`）。對於 DAG 遍歷，甚至更簡單的前向鏈結串列遍歷，有效率地提供這個謂詞是比提供一對滿足 `!(x <= y)` 的 `(x, y)` 更困難的事。

實作備註：對於目前可疊代的型別，初始實作會在產生最終值後讓範圍變為 `1...0`，因為這可以使用現有（但不穩定的）[`Step` 特徵][step_trait]上的 `replace_one` 和 `replace_zero` 方法來完成。然而，預期該特徵會改變以允許更適合型別的 `impl`。例如，`num::BigInt` 可能更傾向於透過遞增 `start` 來變為空，如同 `Range` 所做的那樣，因為它不需要擔心溢位。即使對於基本型別，選擇不同的實作也可能是有利的，也許使用 `.overflowing_add(1)` 並在溢位時交換，或者 `a...a` 可以在可能時變為 `(a+1)...a`，否則變為 `a...(a-1)`。

[step_trait]: https://github.com/rust-lang/rust/issues/27741

## 缺點

模式中的 `...` 和表達式中的 `...` 之間存在不一致，前者不會像後者那樣進行脫糖。（儘管它們在語義上基本上代表相同的事物。）

`...` 與 `..` 的區別與 Ruby 的語法恰好相反。

本提案使疊代後 `start` 和 `end` 欄位的值成為常數，因此變得無用。某些替代方案會透過更複雜的介面來暴露疊代返回的最後一個值。

## 替代方案

可以使用替代語法，例如 `..=`。[已有相關討論][discuss]，但沒有明確的贏家。

[discuss]: https://internals.rust-lang.org/t/vs-for-inclusive-ranges/1539

本 RFC 提議僅有帶結尾的單端語法 `...b`，而不包含僅有起始的 `a...` 或無約束的 `...`。這個平衡可以根據實用性和與其他提議語法的衝突重新評估。

- `RangeInclusive` 可以是一個包含 `finished` 欄位的結構體。這使得該結構體更容易始終可疊代，因為額外的欄位會在兩端匹配時被設定。但在語言層級的脫糖中包含額外欄位以迎合一個函式庫使用情境，有點不夠「衛生」。尤其奇怪的是該欄位在不同的 `...` 脫糖之間並不一致。而公開欄位的存在鼓勵對其進行檢查，這可能會產生誤導，因為 `r.finished == false` 並不保證 `r.count() > 0`。
- `RangeInclusive` 可以是一個具有 `Empty` 和 `NonEmpty` 變體的列舉。這比 `finished` 欄位更乾淨，但仍然有沒有維持不變量的問題：雖然 `Empty` 範圍肯定是空的，但 `NonEmpty` 範圍可能實際上是空的。而且要求每次使用該型別時都進行匹配不夠符合人體工學。例如，clamp RFC 自然會使用 `RangeInclusive` 參數，但因為它仍然需要在 `NonEmpty` 分支中 `assert!(start <= end)`，`Empty` 與 `NonEmpty` 匹配的額外程式碼對它沒有任何價值。
- `a...b` 僅實作 `IntoIterator` 而非 `Iterator`，透過轉換為另一個確實具有該欄位的型別。然而，這意味著 `a...b` 的行為與 `a..b` 不同，所以 `(a...b).map(|x| ...)` 無法運作（根據作者的經驗，`..` 版本的用法相當常見）。
- `end` 欄位的名稱可以不同，也許叫 `last`，以反映它與其他範圍上的 `end`（排除的）欄位不同的（包含的）語義。

## 未解決的問題

目前沒有。

## 修訂

* 在 rust-lang/rfcs#1320 中，本 RFC 被修訂，將 `RangeInclusive` 型別從帶有 `finished` 欄位的結構體改為列舉。
* 在 rust-lang/rfcs#1980 中，本 RFC 被修訂，將 `RangeInclusive` 型別從列舉改為僅具有 `start` 和 `end` 欄位的結構體。
