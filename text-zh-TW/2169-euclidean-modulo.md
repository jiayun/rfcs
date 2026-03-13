> 本文為 [RFC 2169](https://rust-lang.github.io/rfcs/2169-euclidean-modulo.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `euclidean_modulo`
- Start Date: 2017-10-09
- RFC PR: [rust-lang/rfcs#2169](https://github.com/rust-lang/rfcs/pull/2169)
- Rust Issue: [rust-lang/rust#49048](https://github.com/rust-lang/rust/issues/49048)

## 摘要
[summary]: #summary

本 RFC 提案新增一個模數（modulo）方法，當被除數或除數為負數時，其行為比內建餘數運算子 `%` 具有更實用且在數學上更規律的特性，同時也一併新增對應的除法方法。

關於先前的討論，請參閱：https://internals.rust-lang.org/t/mathematical-modulo-operator/5952。

## 動機
[motivation]: #motivation

Rust 的（截斷式）除法運算子 `/` 與餘數（或截斷式模數）運算子 `%` 在面對負數運算元時的行為，相較於地板除法（flooring）和歐幾里得除法[[1]](https://dl.acm.org/citation.cfm?doid=128861.128862)等其他變體，顯得不直觀，且數學性質也較不實用。雖然這個設計決策有其合理之處[[2]](https://mail.mozilla.org/pipermail/rust-dev/2013-April/003786.html)，但在餘數運算之外，能夠方便地使用模數運算非常有用，這也是長久以來被反覆請求的功能[[3]](https://mail.mozilla.org/pipermail/rust-dev/2013-April/003680.html)[[4]](https://github.com/rust-lang/rust/issues/13909)[[5]](https://stackoverflow.com/questions/31210357/is-there-a-modulus-not-remainder-function-operation)[[6]](https://users.rust-lang.org/t/proper-modulo-support/903)[[7]](https://www.reddit.com/r/rust/comments/3yoo1q/remainder/)。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

```rust
// Comparison of the behaviour of Rust's truncating division
// and remainder, vs Euclidean division & modulo.
(-8 / 3,      -8 % 3)           // (-2, -2)
((-8).div_euc(3), (-8).mod_euc(3))  // (-3,  1)
```

整數與浮點數的歐幾里得除法與模數運算，將透過 `div_euc` 和 `mod_euc` 方法來實現。對於無號整數，`%` 運算子的行為與 `mod_euc` 完全相同。然而，當使用有號整數或浮點數時，應謹慎考量所需的行為：通常歐幾里得模數會更為適合。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

同時提供除法和模數方法十分重要，因為這兩個運算本質上是相互關聯的[[8]](https://en.wikipedia.org/wiki/Modulo_operation)，儘管通常被明確請求的是模數運算子。

歐幾里得模數的完整實作，需要在 `libcore/num/mod.rs` 中為整數基本型別新增 8 個方法，並在 `libcore/num` 和 `libstd` 中為浮點數基本型別新增 2 個方法：
```rust
// Implemented for all numeric primitives.
fn div_euc(self, rhs: Self) -> Self;

fn mod_euc(self, rhs: Self) -> Self;

// Implemented for all integer primitives (signed and unsigned).
fn checked_div_euc(self, other: Self) -> Option<Self>;
fn overflowing_div_euc(self, rhs: Self) -> (Self, bool);
fn wrapping_div_euc(self, rhs: Self) -> Self;

fn checked_mod_euc(self, other: Self) -> Option<Self>;
fn overflowing_mod_euc(self, rhs: Self) -> (Self, bool);
fn wrapping_mod_euc(self, rhs: Self) -> Self;
```

有號整數的 `div_euc` 和 `mod_euc` 範例實作：
```rust
fn div_euc(self, rhs: Self) -> Self {
    let q = self / rhs;
    if self % rhs < 0 {
        return if rhs > 0 { q - 1 } else { q + 1 }
    }
    q
}

fn mod_euc(self, rhs: Self) -> Self {
    let r = self % rhs;
    if r < 0 {
        return if rhs > 0 { r + rhs } else { r - rhs }
    }
    r
}
```
以及 `f64` 的實作（`f32` 的實作與之類似）：
```rust
fn div_euc(self, rhs: f64) -> f64 {
    let q = (self / rhs).trunc();
    if self % rhs < 0.0 {
        return if rhs > 0.0 { q - 1.0 } else { q + 1.0 }
    }
    q
}

fn mod_euc(self, rhs: f64) -> f64 {
    let r = self % rhs;
    if r < 0.0 {
        return if rhs > 0.0 { r + rhs } else { r - rhs }
    }
    r
}
```

無號整數的實作相當簡單明瞭。
`checked_*`、`overflowing_*` 和 `wrapping_*` 方法的運作方式，與現有的非歐幾里得版本 `*_div` 和 `*_rem` 對應方法相同，邊界情況也完全一致。

## 缺點
[drawbacks]: #drawbacks

向基本型別新增方法的一般缺點同樣適用。不過，以所提議的方法命名而言，下游發生命名衝突的可能性極低[[9]](https://github.com/search?q=div_euc+language%3ARust&type=Code&utf8=%E2%9C%93)[[10]](https://github.com/search?q=mod_euc+language%3ARust&type=Code&utf8=%E2%9C%93)。

## 理由與替代方案
[alternatives]: #alternatives

地板模數（flooring modulo）是另一種變體，在面對負被除數時同樣具有比餘數（截斷式模數）更實用的行為。地板除法與歐幾里得除法及模數在行為上的差異在實際應用中很少出現，但有論述支持歐幾里得除法和模數在數學性質上的優越性[[1]](https://dl.acm.org/citation.cfm?doid=128861.128862)。此外，也可以同時提供兩種方法（地板式和歐幾里得式），但兩者之間的差異可能夠專門化，以至於這樣做會過於繁瑣。

此功能也可以透過運算子的形式提供。然而，餘數與模數的功能差異很可能不足以值得為其提供專用的運算子。

此功能也可以放在獨立的 crate 中，例如 `num`（地板除法和模數已在該 crate 中提供）。然而，將其納入 core 本身有幾個有力的理由：
- 對於有號數運算而言，模數通常比餘數更實用（許多語言甚至將其設為預設行為）——[郵件列表的討論中，更多人支持地板式／歐幾里得除法](https://mail.mozilla.org/pipermail/rust-dev/2013-April/003687.html)。
- 許多人並不清楚餘數運算在有號整數上可能引發問題，而提供一個展示不同行為的方法，將有助於引起對這個細節的注意。
- 過去 core 中曾支援此功能，顯示許多人都希望能直接使用它。
- 歐幾里得或地板模數的使用（或重新實作）相當普遍，值得讓它能被廣泛取用，而非放在每個專案都必須另行依賴的獨立 crate 中。

## 未解決的問題
[unresolved]: #unresolved-questions

無。
