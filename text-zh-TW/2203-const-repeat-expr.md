> 本文為 [RFC 2203](https://rust-lang.github.io/rfcs/2203-const-repeat-expr.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `const_repeat_expr`
- Start Date: 2017-10-20
- RFC PR: [rust-lang/rfcs#2203](https://github.com/rust-lang/rfcs/pull/2203)
- Rust Issue: [rust-lang/rust#49147](https://github.com/rust-lang/rust/issues/49147)

> ⚠ 此 RFC 大部分已被取代 ⚠
>
> 事實證明，在對程式設計師保持直覺性的同時進行偵測比預期的更為複雜。因此，預計此問題空間將改以來自 [RFC 2920] 的*內聯常數（inline consts）*來解決，其語法可以選擇性地啟用該行為。
>
> 然而，`[SOME_CONST_ITEM; N]` 這個較簡單的情況被保留下來（已在 [rust-lang/rust#49147] 中穩定化）。

[RFC 2920]: https://github.com/rust-lang/rfcs/blob/master/text/2920-inline-const.md
[rust-lang/rust#49147]: https://github.com/rust-lang/rust/issues/49147

## 摘要
[summary]: #summary

放寬重複運算式 `[x; N]` 的規則，使得 `x` 除了滿足 `typeof(x): Copy` 之外，也可以是 `const`（嚴格來說是可提升的右值）。當 `x` 為 `const` 時，`[x; N]` 的結果本身也是 `const`。

## 動機
[motivation]: #motivation

[RFC 2000, `const_generics`]: https://github.com/rust-lang/rfcs/blob/master/text/2000-const-generics.md
[`const_default` RFC]: https://github.com/Centril/rfcs/blob/rfc/const-default/text/0000-const-default.md

[RFC 2000, `const_generics`] 引入了泛型大小陣列的能力。即便有了該 RFC，目前仍然無法建立同時也是 `const` 的此類陣列。建立 `const` 陣列可能對 [`const_default` RFC] 很有用，該 RFC 提出了以下特徵：

```rust
pub trait ConstDefault { const DEFAULT: Self; }
```

為了對任意大小的陣列新增此特徵的實作，其中型別 `T` 的元素均為 `ConstDefault`，如下所示：

```rust
impl<T: ConstDefault, const N: usize> ConstDefault for [T; N] {
    const DEFAULT: Self = [T::DEFAULT; N];
}
```

[`mem::uninitialized()`]: https://doc.rust-lang.org/nightly/std/mem/fn.uninitialized.html

在 [`mem::uninitialized()`] 所給的範例中，建立並填充了一個 `[Vec<u32>; 1000]` 型別的值。有了此 RFC，以及當 `Vec::new()` 成為 const 之後，使用者可以簡單地寫：

```rust
let data = [Vec::<u32>::new(); 1000];
println!("{:?}", &data[0]);
```

這消除了使用 `uninitialized()` 的一個常見原因，而 `uninitialized()` **「極其危險」**。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

你有一個 `const` 的變數或運算式 `X`，例如：

```rust
type T = Option<Box<u32>>;
const X: T = None;
```

現在，你想使用陣列重複運算式 `[X; N]` 來建立一個包含多個 `X` 的陣列。很抱歉，這行不通！

但有了此 RFC，你現在可以寫：

```rust
const X: T = None;
const arr: [T; 100] = [X; 100];
```

或者，如果你希望之後修改該陣列：

```rust
const X: T = None;
let mut arr = [X; 100];
arr[0] = Some(Box::new(1));
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

`const` 的值可以自由複製，如以下今日可編譯的範例所示。`Copy` 的情況也是如此。因此，重複運算式中的值 `X` 可以簡單地視為具有 `Copy` 型別。

```rust
fn main() {
    type T = Option<Box<u32>>;
    const X: T = None;
    let mut arr = [X, X];
    arr[0] = Some(Box::new(1));
}
```

因此，編譯器可以將以下程式碼：

```rust
fn main() {
    type T = Option<Box<u32>>;
    const X: T = None;
    let mut arr = [X; 2];
    arr[0] = Some(Box::new(1));
}
```

在內部改寫為：

```rust
fn main() {
    type T = Option<Box<u32>>;

    // This is the value to be repeated.
    // In this case, a panic won't happen, but if it did, that panic
    // would happen during compile time at this point and not later.
    const X: T = None;

    let mut arr = {
        let mut data: [T; 2];

        unsafe {
            data = mem::uninitialized();

            let mut iter = (&mut data[..]).into_iter();
            while let Some(elem) = iter.next() {
                // ptr::write does not run destructor of elem already in array.
                // Since X is const, it can not panic at this point.
                ptr::write(elem, X);
            }
        }

        data
    };

    arr[0] = Some(Box::new(1));
}
```

此外，檢查 `const` 性質的階段必須將 `[expr; N]` 視為 `const` 值，使得 `[expr; N]` 可賦值給 `const` 項目，並且可在 `const fn` 內部使用。

嚴格來說，運算式 `[expr; N]` 中允許的值集合，是那些滿足 `is_rvalue_promotable(expr)` 或 `typeof(expr): Copy` 的值。具體而言，在 `[expr; N]` 中，運算式 `expr` 的求值次數為：
+ 從不，若 `N == 0`，
+ 一次，若 `N == 1`，
+ `N` 次，其他情況。

對於無法自由複製的值，對 `expr` 求值將導致移動（move），若 `expr` 被移動超過一次（包括重複運算式外部的移動），則會產生錯誤。這些語意故意保守，並旨在與更寬泛的 `is_const(expr)` 檢查保持前向相容性。

## 缺點
[drawbacks]: #drawbacks

這可能使陣列初始化器的語意變得更加模糊。然而，此 RFC 認為這項改變相當直覺。

## 理由與替代方案
[alternatives]: #alternatives

[`ptr::write(..)`]: https://doc.rust-lang.org/nightly/std/ptr/fn.write.html

除了乾脆不做此改變之外，另一種替代方案是修改一系列其他構造，例如將 [`mem::uninitialized()`]、迭代器的 for 迴圈、[`ptr::write`] 改為 `const`，這是一個更大的改動。因此，此 RFC 提供的設計是最簡單且最不具侵入性的設計，也是最一致的設計。

另一種替代方案是允許更寬泛的值集合 `is_const(expr)` 而非 `is_rvalue_promotable(expr)`。這樣做的後果是，常數性檢查將在 HIR 上提前進行。相反地，檢查 `expr` 是否為可提升的右值可以在 MIR 上進行，不需要對編譯器進行重大改動。如果我們未來決定擴展至 `is_const(expr)`，仍然可以這樣做，因為此 RFC 提出的改動與這類未來改動相容。

不進行此改動的影響，是無法讓泛型大小的陣列也成為 `const`，並且會鼓勵使用 `mem::uninitialized`。

## 未解決的問題
[unresolved]: #unresolved-questions

目前沒有未解決的問題。
