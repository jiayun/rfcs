> 本文為 [RFC 1414](https://rust-lang.github.io/rfcs/1414-rvalue_static_promotion.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: rvalue_static_promotion
- Start Date: 2015-12-18
- RFC PR: [#1414](https://github.com/rust-lang/rfcs/pull/1414)
- Rust Issue: [#38865](https://github.com/rust-lang/rust/issues/38865)

## 摘要
[summary]: #summary

將常數運算式（constexpr）右值提升至靜態記憶體中的值，而非堆疊槽，並透過能夠直接建立指向這些值的 `'static` 參考，將此功能暴露於語言中。這將允許類似 `let x: &'static u32 = &42` 的程式碼正常運作。

## 動機
[motivation]: #motivation

目前，在處理常數值時，若要建立具有 `'static` 生命週期的參考，必須明確定義 `const` 或 `static` 項目。如果這些項目從未在實際 API 中暴露，這樣的做法顯得不必要地冗長：

```rust
fn return_x_or_a_default(x: Option<&u32>) -> &u32 {
    if let Some(x) = x {
        x
    } else {
        static DEFAULT_X: u32 = 42;
        &DEFAULT_X
    }
}
fn return_binop() -> &'static Fn(u32, u32) -> u32 {
    const STATIC_TRAIT_OBJECT: &'static Fn(u32, u32) -> u32
        = &|x, y| x + y;
    STATIC_TRAIT_OBJECT
}
```

這個變通方案還有一個限制：無法參考外層泛型函式的型別參數，例如以下程式碼無法運作：

```rust
fn generic<T>() -> &'static Option<T> {
    const X: &'static Option<T> = &None::<T>;
    X
}
```

然而，編譯器已經針對一小部分右值常數運算式進行了特殊處理，使其具有靜態生命週期——即空陣列運算式：

```rust
let x: &'static [u8] = &[];
```

字串字面值雖然不必被視為此類，但也可以被看作是相同的特殊語法糖：

```rust
let b: &'static [u8; 4] = b"test";
// 可視為 `= &[116, 101, 115, 116]`

let s: &'static str = "foo";
// 可視為 `= &str([102, 111, 111])`
// 假設 `struct str([u8]);` 且能夠直接建構複合的
// DST 結構體
```

透過本提案的變更，這些特殊情況將成為通用語言功能的一部分，可供自訂程式碼使用。

## 詳細設計
[design]: #detailed-design

在函式本體的區塊內：

- 若對一個常數運算式右值取得共享參考（`&<constexpr>`）。
- 且該常數運算式不包含 `UnsafeCell { ... }` 建構子。
- 且該常數運算式不包含回傳含有 `UnsafeCell` 型別的 const fn 呼叫。
- 則將該值轉譯至靜態記憶體位置，而非堆疊槽，並給予結果參考 `'static` 生命週期。

`UnsafeCell` 的限制是為了確保被提升的值在參考背後是真正不可變的。

範例：

```rust
// 正確：
let a: &'static u32 = &32;
let b: &'static Option<UnsafeCell<u32>> = &None;
let c: &'static Fn() -> u32 = &|| 42;

let h: &'static u32 = &(32 + 64);

fn generic<T>() -> &'static Option<T> {
    &None::<T>
}

// 錯誤：
let f: &'static Option<UnsafeCell<u32>> = &Some(UnsafeCell { data: 32 });
let g: &'static Cell<u32> = &Cell::new(); // 假設 conf fn new()
```

上述規則應與 `const` 初始化運算式中現有的右值提升保持一致：

```rust
// 若以下程式碼能編譯：
const X: &'static T = &<constexpr foo>;

// 則以下程式碼也應能編譯：
let x: &'static T = &<constexpr foo>;
```

### 實作

編譯器中必要的變更已作為程式碼生成優化的一部分實作完成（將靜態記憶體中值的參考或記憶體複製取代為直接嵌入程式碼的方式）。

剩下的工作只是透過移除以下這些行來「啟用開關」，使新的生命週期語意生效：
https://github.com/rust-lang/rust/blob/29ea4eef9fa6e36f40bc1f31eb1e56bf5941ee72/src/librustc/middle/mem_categorization.rs#L801-L807

（當然還需要修復可能發生的任何後續問題或程式碼腐化，新增測試等。）

## 缺點
[drawbacks]: #drawbacks

又一個看似臨時規則的功能，使語言更加複雜……

## 替代方案與延伸
[alternatives]: #alternatives

可以將支援延伸至 `&'static mut` 參考，前提是被參考的型別必須是零大小型別。

這在陣列參考建構子中同樣有先例：

```rust
// 今日有效的程式碼
let y: &'static mut [u8] = &mut [];
```

規則類似：

- 若對一個常數運算式右值取得可變參考（`&mut <constexpr>`）。
- 且該常數運算式不包含 `UnsafeCell { ... }` 建構子。
- 且該常數運算式不包含回傳含有 `UnsafeCell` 型別的 const fn 呼叫。
- _且右值的型別是零大小的。_
- 則將該值轉譯至靜態記憶體位置，而非堆疊槽，並給予結果參考 `'static` 生命週期。

零大小限制的原因在於，別名可變參考只對零大小型別是安全的（因為永遠不會對其解參考指標）。

範例：

```rust
fn return_fn_mut_or_default(&mut self) -> &FnMut(u32, u32) -> u32 {
    self.operator.unwrap_or(&mut |x, y| x * y)
    // ^ 這是可以的，因為它會被轉譯成這樣：
    // const STATIC_TRAIT_OBJECT: &'static mut FnMut(u32, u32) -> u32
    //     = &mut |x, y| x * y;
    // self.operator.unwrap_or(STATIC_TRAIT_OBJECT)
}

let d: &'static mut () = &mut ();
let e: &'static mut Fn() -> u32 = &mut || 42;
```

對於零大小型別，有兩種方式可以進一步延伸：

1. 若右值的型別是零大小的，則移除 `UnsafeCell` 限制。
2. 同上，但同時也移除 __constexpr__ 限制，改為適用於任何零大小右值。

這兩種情況都能運作，因為對零大小值的參考不可能造成記憶體安全問題，且它們能讓更多安全程式碼通過編譯。

然而，它們可能使規則的推理更加複雜，尤其是最後一種情況，在副作用方面也可能令人困惑。

不採用此方案意味著：

- 依賴 `static` 和 `const` 項目來建立 `'static` 參考，這在泛型中無法運作。
- 空陣列運算式仍將保持特殊處理。
- 也無法安全地為零大小型別建立 `&'static mut` 參考，儘管這部分也可以透過在常數中允許對零大小型別的可變參考來實現。

## 未解決的問題
[unresolved]: #unresolved-questions

除了「我們是否應該採用替代方案 1？」之外，沒有其他問題。
