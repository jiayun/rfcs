> 本文為 [RFC 2133](https://rust-lang.github.io/rfcs/2133-all-the-clones.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `all_the_clones`
- Start Date: 2017-08-28
- RFC PR: [rust-lang/rfcs#2133](https://github.com/rust-lang/rfcs/pull/2133)
- Rust Issue: [rust-lang/rust#44496](https://github.com/rust-lang/rust/issues/44496)

## 摘要
[summary]: #summary

為所有長度的元組和陣列（其元素實作了 `Clone`）新增編譯器生成的 `Clone` 實作。

## 動機
[motivation]: #motivation

目前，陣列和元組的 `Clone` 特徵是在 libcore 中使用[巨集][macro]實作的，僅支援大小不超過 11 的元組，以及大小不超過 32 的 `Copy` 陣列。這破壞了語言的一致性，也造成了使用者的困擾。

此外，編譯器已經為所有元素皆為 `Copy` 的陣列和元組實作了 `Copy`，這迫使編譯器必須為 `Copy` 的父特徵 `Clone` 提供實作。沒有理由阻止編譯器為所有陣列和元組提供 `Clone` 的實作。

[macro]: https://github.com/rust-lang/rust/blob/f3d6973f41a7d1fb83029c9c0ceaf0f5d4fd7208/src/libcore/tuple.rs#L25

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

由 `Clone` 元素組成的陣列和元組本身也是 `Clone` 的。對它們進行複製（clone）會複製其所有元素。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

將 `clone` 設為 lang-item，並在編譯器中新增以下特徵規則：

```
n number
T type
T: Clone
----------
[T; n]: Clone

T1,...,Tn types
T1: Clone, ..., Tn: Clone
----------
(T1, ..., Tn): Clone
```

並以 MIR shim 實作的方式新增 `Clone::clone` 和 `Clone::clone_from` 的顯而易見實作，方式與 `drop_in_place` 相同。若型別最終為 `Copy`，這些實作也可以進行淺複製（shallow copy）。

移除 libcore 中的巨集實作。其他「衍生」特徵（如 `PartialEq`、`Hash` 等）仍保留巨集實作。

請注意，獨立於本 RFC，我們正在為所有「純量」型別新增內建的 `Clone` 實作，其中最重要的是函式指標和函式項目型別（在可預見的未來，由於高階型別的限制，手動實作是不可能的，例如 `for<'a> fn(SomeLocalStruct<'a>)`），這些型別已經是 `Copy`：
```
T fn pointer type
----------
T: Clone

T fn item type
----------
T: Clone

And just for completeness (these are perfectly done by an impl in Rust 1.19):

T int type | T uint type | T float type
----------
T: Clone

T type
----------
*const T: Clone
*mut T: Clone

T type
'a lifetime
----------
&'a T: Clone

----------
bool: Clone
char: Clone
!: Clone
```

這被視為一個錯誤修復（這些型別都是 `Copy`，因此很容易得出它們也是 `Clone` 的結論）。

## 缺點
[drawbacks]: #drawbacks

MIR shim 增加了編譯器的複雜度。加上 `libsyntax` 中的 `derive(Clone)` 實作，我們共有 2 套獨立的 `Clone` 實作。

為所有陣列和元組提供 `Copy` 和 `Clone` 的實作，但不提供 `PartialEq` 等的實作，可能會讓使用者感到困惑。

## 理由與替代方案
[alternatives]: #alternatives

即使 Rust 型別系統的所有擬議擴展都實現，為了一致性，編譯器至少需要有一些內建的 `Clone` 實作：對於所有使用者定義的型別 `Foo`，型別 `for<'a> fn(Foo<'a>)` 是 `Copy` 的，但卻沒有辦法為其實作 `Clone`（`Clone` 是 `Copy` 的父特徵），因為 `impl<T> Clone for fn(T)` 無法匹配高階型別。

陣列和元組的 `Clone` MIR shim 實際上相當簡單，在我們已有 `drop_in_place` 和 `Copy` 型別的 shim 之後，不會增加太多複雜度。

### 陣列的情況

在 Rust 1.19 中，陣列只有在是 `Copy` 的情況下才是 `Clone`。以下程式碼無法編譯：
```Rust
fn main() {
    let x = [Box::new(0)].clone(); //~ ERROR
    println!("{:?}", x[0]);
}
```

~~原因（我認為）是在巨集中沒有好的方式來撰寫可變長度的陣列運算式。這個問題不會被第一次迭代的 const 泛型所修復。~~ 實際上，這可以使用 for 迴圈來完成（這裡使用 `ArrayVec` 代替手動 panic 防護以簡化說明，但它可以很容易地透過 const 泛型來實作）。
```Rust
impl<const n: usize; T: Clone> Clone for [T; n] {
    fn clone(&self) -> Self {
        unsafe {
            let result : ArrayVec<Self> = ArrayVec::new();
            for elem in (self as &[T]) {
                result.push(elem.clone());
            }
            result.into_inner().unwrap()
        }
    }
}
```

另一方面，這意味著讓非 `Copy` 陣列成為 `Clone` 與其說是錯誤修復，不如說是一個新功能。然而這是一個不錯的功能——`[Box<u32>; 1]` 不是 `Clone` 是一個令人惱火且看似毫無意義的邊緣情況。

### 只為 `Copy` 型別實作 `Clone`

截至 Rust 1.19，編譯器*並未*內建 `Clone` 實作，這導致了如 [rust-lang/rust#25733] 這樣的 ICE，因為 `Clone` 是 `Copy` 的父特徵。

一個替代方案，在解決 ICE 的同時保持保守，是讓編譯器僅為大小 12 以上的*`Copy`* 元組和陣列提供 `Clone` 實作，並在 libcore 中保留元組 `Clone` 的巨集（在 Rust 1.19 中，陣列只有在是 `Copy` 的情況下才是 `Clone`）。

這將使 shim *微不足道*（`Copy` 型別的 `Clone` 實作只是一個 memcpy），且不會實作任何不必要的功能。

當我們獲得可變參數泛型時，可以讓所有元素為 `Clone` 的元組也成為 `Clone`。當我們獲得 const 泛型時，可以讓所有元素為 `Clone` 的陣列也成為 `Clone`。

### 對所有衍生實作使用 `Clone` 的 MIR 實作

保守—激進光譜另一端的實作方案是對*所有* `#[derive(Clone)]` 實作使用 MIR shim。這將透過消除獨立的 `libsyntax` 衍生實作來提升一致性。然而：

1. 我們仍然需要 libsyntax 中的 `#[derive_Clone]` 鉤子，這可能會導致特徵選擇可見的屬性。這不是一個重大問題。

2. 更令人惱火的問題是，作為對特徵匹配歸納性的一種變通，衍生實作是不完美的——請見 [rust-lang/rust#26925]。這意味著我們要麼必須為 `Clone` 解決這個問題（這相當費力），要麼對生成的 MIR shim 進行某種型別檢查，兩者都很棘手。

3. MIR shim 實作還必須處理諸如 `#[repr(packed)]` 之類的邊緣情況，而正常的型別檢查對於普通的 `derive` 會處理這些問題。我認為 drop glue 已經遇到了所有這些邊緣情況，因此我們無論如何都必須處理它們。

### 閉包的 `Copy` 和 `Clone`

我們也可以為閉包新增 `Copy` 和 `Clone` 的實作。那是 [RFC #2132]，應在那裡討論。

## 未解決的問題
[unresolved]: #unresolved-questions

請見替代方案章節。

[RFC #2132]: https://github.com/rust-lang/rfcs/pull/2132
[rust-lang/rust#25733]: https://github.com/rust-lang/rust/issues/25733
[rust-lang/rust#26925]: https://github.com/rust-lang/rust/issues/26925
