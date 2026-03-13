> 本文為 [RFC 1961](https://rust-lang.github.io/rfcs/1961-clamp.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: clamp functions
- Start Date: 2017-03-26
- RFC PR: [rust-lang/rfcs#1961](https://github.com/rust-lang/rfcs/pull/1961)/
- Rust Issue: [rust-lang/rust#44095](https://github.com/rust-lang/rust/issues/44095)

## 摘要
[summary]: #summary

為語言新增一些函式，這些函式接受一個值和一個閉區間，並將輸入「夾緊（clamp）」至該區間內。即：

```Rust
if input > max {
    return max;
}
else if input < min {
    return min;
} else {
    return input;
}
```

這些函式會放在 `Ord` 特徵上，並為 `f32` 和 `f64` 提供特殊的實作版本。

## 動機
[motivation]: #motivation

Clamp 是下游 Rust 函式庫中非常常見的模式。一些已觀察到的實作包括：

http://nalgebra.org/rustdoc/nalgebra/fn.clamp.html

http://rust-num.github.io/num/num/fn.clamp.html

許多函式庫並不對外公開或使用 clamp 函式，而是直接使用如下的模式：
```Rust
if input > max {
    max
}
else if input < min {
    min
} else {
    input
}
```
以及
```Rust
input.max(min).min(max);
```
甚至
```Rust
match input {
    c if c >  max =>  max,
    c if c < min => min,
    c              =>  c,
}
```

這些模式通常出現在需要與接受標準化數值的 API 介接，或是向期望特定數值範圍的硬體（例如音訊取樣值或螢幕像素繪製）輸出資料的情境中。

雖然在下游自行實作這個功能相當簡單，但確實存在不少做法，而直接內嵌撰寫 clamp 邏輯通常會產生大量的控制流程結構，卻只是為了描述一個相當簡單且常見的概念。

## 詳細設計
[design]: #detailed-design

在 `std::cmp::Ord` 中新增以下內容：

```Rust
/// Returns max if self is greater than max, and min if self is less than min.
/// Otherwise this will return self.  Panics if min > max.
#[inline]
pub fn clamp(self, min: Self, max: Self) -> Self {
    assert!(min <= max);
    if self < min {
        min
    }
    else if self > max {
        max
    } else {
        self
    }
}
```

並在 `libstd/f32.rs` 中新增以下內容，同時為 `f64` 提供類似的版本：

```Rust
/// Returns max if self is greater than max, and min if self is less than min.
/// Otherwise this returns self.  Panics if min > max, min equals NaN, or max equals NaN.
///
/// # Examples
///
/// ```
/// assert!((-3.0f32).clamp(-2.0f32, 1.0f32) == -2.0f32);
/// assert!((0.0f32).clamp(-2.0f32, 1.0f32) == 0.0f32);
/// assert!((2.0f32).clamp(-2.0f32, 1.0f32) == 1.0f32);
/// ```
pub fn clamp(self, min: f32, max: f32) -> f32 {
    assert!(min <= max);
    let mut x = self;
    if x < min { x = min; }
    if x > max { x = max; }
    x
}
```

選擇此 NaN 處理行為的原因是：若區間的任一端點為 NaN，該區間實際上根本不構成一個有效的區間，而且在這種情況下無法保證函式能正確運作。

## 如何教學
[how-we-teach-this]: #how-we-teach-this

此提案的變更不需要修改任何 Rust 教學資料。

## 缺點
[drawbacks]: #drawbacks

在下游自行實作這個功能相當簡單，且下游已存在數個版本的實作。

## 替代方案
[alternatives]: #alternatives

替代方案已在 https://internals.rust-lang.org/t/clamp-function-for-primitive-types/4999 中探討過。

此外，也可以選擇將 `clamp` 放在 `std::cmp` 中，以避免向後相容性問題。然而，這在語意上並不理想，因為 `1.clamp(2, 3);` 比 `clamp(1, 2, 3);` 更具可讀性。

## 未解決的問題
[unresolved]: #unresolved-questions

無
