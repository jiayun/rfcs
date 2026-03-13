> 本文為 [RFC 3624](https://rust-lang.github.io/rfcs/3624-supertrait-item-shadowing-v2.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `supertrait_item_shadowing`
- Start Date: 2024-05-04
- RFC PR: [rust-lang/rfcs#3624](https://github.com/rust-lang/rfcs/pull/3624)
- Tracking Issue: [rust-lang/rust#89151](https://github.com/rust-lang/rust/issues/89151)

## 摘要
[summary]: #summary

當方法選擇在兩個特徵方法之間遭遇歧義，且這兩個特徵都在作用域內時，若其中一個特徵是另一個特徵的子特徵（subtrait），則選擇子特徵的方法，而不是回報歧義錯誤。

## 動機
[motivation]: #motivation

libs-api 團隊希望穩定化 `Iterator::intersperse`，但遇到了問題。`itertools` crate 已有：

```rust
// itertools
trait Itertools: Iterator {
    fn intersperse(self, element: Self::Item) -> Intersperse<Self>;
}
```

此方法被用於許多 crate 中，這些 crate 的程式碼類似如下：

```rust
use core::iter::Iterator; // Implicit import from prelude

use itertools::Itertools as _;

fn foo() -> impl Iterator<Item = &'static str> {
    "1,2,3".split(",").intersperse("|")
    // ^ This is ambiguous: it could refer to Iterator::intersperse or Itertools::intersperse
}
```

這段程式碼目前實際上可以運作，因為 `intersperse` 是不穩定的 API，編譯器已有[邏輯](https://github.com/rust-lang/rust/pull/48552)在發生歧義時優先選擇穩定方法而非不穩定方法。

嘗試穩定化 `intersperse` 時，[crater 回報](https://github.com/rust-lang/rust/issues/88967)了大量回歸，影響了許多熱門的 crate。即使這些問題被手動修正（因為歧義被視為允許的破壞性變更），每次將 `itertools` 中的方法提升至標準函式庫時，我們都必須重複整個流程。

## 提議的解決方案
[proposed-solution]: #proposed-solution

本 RFC 提議修改方法選擇，在以下特定情況下解決歧義：

- 所有方法候選者都是特徵方法（固有方法已優先於特徵方法）。
- 候選列表中，某一特徵是所有其他特徵的可遞移子特徵。

當發生這種情況時，選擇子特徵方法，而不是回報歧義錯誤。

請注意，這僅在*兩個*特徵都在作用域內時才會發生，因為這是歧義產生的前提條件。

我們將提供一個預設允許的 lint，讓使用者自行選擇在歧義以此方式解決時收到通知。

## 缺點
[drawbacks]: #drawbacks

這個行為可能令人感到意外，因為在子特徵中新增方法可能會改變不相關程式碼中呼叫的函式。透過可選擇啟用的 lint，使用者能收到潛在歧義的警告，可在一定程度上減輕這個問題。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

若我們選擇不接受本 RFC，當 `itertools` 已提供相同方法時，為 `Iterator` 特徵新增新方法似乎沒有合理的路徑，而不引發大量生態系統的動盪。

### 只針對特定特徵進行此變更

對方法選擇規則進行通用修改的一種替代方案，是僅針對標準函式庫特徵中特定方法逐案處理。這可以透過在 `Iterator::intersperse` 等方法上使用永久不穩定的 `#[shadowable]` 屬性來實現。

這種方法各有優缺點。雖然它讓大多數 Rust 使用者無需為大多數特徵考慮此問題，但會使 `Iterator` 特徵更加「魔法化」，因為它不遵循與語言其餘部分相同的規則。有一致的方法選擇規則更容易向人們說明。

### 改為優先選擇超特徵方法

在子特徵方法與超特徵（supertrait）方法之間的歧義情況下，有兩種解決歧義的方式。本 RFC 提議優先選擇子特徵，因為在實踐中這最有可能避免破壞性變更。

考慮以下情況：

- 函式庫 A 擁有特徵 `Foo`。
- 依賴 A 的 crate B 擁有特徵 `FooExt`，以 `Foo` 作為超特徵。
- A 為 `Foo` 新增了一個新方法，但它有預設實作，因此不構成破壞性變更。B 有一個同名的既有方法。

在這個通用情況下，無法優先選擇超特徵的原因是方法簽名不一定相容。

[程式碼示例](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=b3919f7a8480c445d40b18a240936a07)：

```rust
#![allow(unused)]

mod a {
    pub trait Int {
        // fn call(&self) -> u32 {
        //     0
        // }
    }
    impl Int for () {}
}

mod b {
    pub trait Int: super::a::Int {
        fn call(&self) -> u8 {
            0
        }
    }
    impl Int for () {}
}

use a::Int as _;
use b::Int as _;

fn main() {
    let val = ().call();
    println!("{}", std::any::type_name_of_val(&val));
}
```

優先選擇 `a` 是一個破壞性變更；優先選擇 `b` 則不是。唯一另一個選項是維持現狀——不進行編譯。優先選擇 `a` 根本不可行，否則將違反向後相容性，而現狀並不理想。

## 先前的研究
[prior-art]: #prior-art

### RFC 2845

RFC 2845 是先前的一次嘗試，但它未能完全解決問題，因為它只在特徵方法因泛型約束而被解析時才改變方法選擇。實際上，穩定化 `intersperse` 所產生的大多數歧義來自非泛型程式碼。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 我們是否應該有一個預設警告的 lint，在定義子特徵時若其遮蔽了超特徵項目就觸發？
