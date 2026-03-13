> 本文為 [RFC 1758](https://rust-lang.github.io/rfcs/1758-repr-transparent.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `repr_transparent`
- Start Date: 2016-09-26
- RFC PR: [rust-lang/rfcs#1758](https://github.com/rust-lang/rfcs/pull/1758)
- Rust Issue: https://github.com/rust-lang/rust/issues/43036

## 摘要
[summary]: #summary

擴充現有的 `#[repr]` 屬性，在新型別（newtype）上新增 `transparent` 選項，指定該型別的表示方式與其唯一欄位相同。這在 FFI 情境中非常重要，因為 `struct Foo(T)` 的行為可能與 `T` 不同。


## 動機
[motivation]: #motivation

在某些 ABI 上，僅有一個欄位的結構體與該單一欄位相同型別的值處理方式並不相同。例如在 ARM64 上，回傳含有單一 `f64` 欄位之結構體的函式，實際上不回傳任何值，而是接受一個指標來填入回傳值；而回傳 `f64` 的函式則直接透過浮點暫存器回傳浮點數。

這意味著，若有人想將 `f64` 值包裝在一個結構體元組包裝器中，並將該包裝器作為 FFI 函式的回傳型別，而該函式實際上回傳的是裸 `f64`，那麼 Rust 對這些函式呼叫的編譯將會有誤，程式執行時將發生 segfault。

這也意味著 `UnsafeCell<T>` 無法在 FFI 情境中安全地替代裸 `T` 使用，而這有時是必要的——用來向 Rust 端表示此 `T` 值可能被意外地修改。

```c
// The value is returned directly in a floating-point register on ARM64.
double do_something_and_return_a_double(void);
```

```rust
mod bogus {
    #[repr(C)]
    struct FancyWrapper(f64);

    extern {
        // Incorrect: the wrapped value on ARM64 is indirectly returned and the
        // function takes a pointer to where the return value must be stored.
        fn do_something_and_return_a_double() -> FancyWrapper;
    }
}

mod correct {
    #[repr(transparent)]
    struct FancyWrapper(f64);

    extern {
        // Correct: FancyWrapper is handled exactly the same as f64 on all
        // platforms.
        fn do_something_and_return_a_double() -> FancyWrapper;
    }
}
```

由於此屬性將所有表示相關事宜全部委派出去，因此該型別上不應再出現其他 `repr` 屬性。這代表以下定義是非法的：

```rust
#[repr(transparent, align = "128")]
struct BogusAlign(f64);

#[repr(transparent, packed)]
struct BogusPacked(f64);
```

## 詳細設計
[design]: #detailed-design

新型別上的 `#[repr]` 屬性將被擴充，以支援如下形式：

```rust
#[repr(transparent)]
struct TransparentNewtype(f64);
```

此結構體仍將與裸 `f64` 值具有相同的表示方式。

在語法上，`repr` 元列表將被擴充，以接受名稱為 "transparent" 的元項目。此屬性可放置在新型別上，即只有單一欄位的結構體（以及結構體元組），也可放置在邏輯上等價於新型別的結構體上，即有多個欄位但只有一個欄位的大小非零的結構體。

以下是一些 `#[repr(transparent)]` 的範例：

```rust
// Transparent struct tuple.
#[repr(transparent)]
struct TransparentStructTuple(i32);

// Transparent structure.
#[repr(transparent)]
struct TransparentStructure { only_field: f64 }

// Transparent struct wrapper with a marker.
#[repr(transparent)]
struct TransparentWrapper<T> {
    only_non_zero_sized_field: f64,
    marker: PhantomData<T>,
}
```

這個新的表示方式主要在以下情境下有用：當該結構體必須在 FFI 情境中作為底層型別的包裝器使用，且不應受到任何 ABI 語義影響時。

它對 `AtomicUsize` 等型別也很有用，[RFC 1649] 指出這些型別應與其底層型別具有相同的表示方式。

[RFC 1649]: https://github.com/rust-lang/rfcs/pull/1649

此新表示方式不能與任何其他表示屬性搭配使用：

```rust
#[repr(transparent, align = "128")]
struct BogusAlign(f64); // Error, must be aligned like the underlying type.

#[repr(C, transparent)]
struct BogusRepr(f64); // Error, repr cannot be C and transparent.
```

作為一種最佳化，符合條件的 `#[repr(Rust)]` 結構體在行為上會如同 `#[repr(transparent)]`，但這只是實作細節，使用者不能依賴此行為。

```rust
struct ImplicitlyTransparentWrapper(f64);

#[repr(C)]
struct BogusRepr {
    // While ImplicitlyTransparentWrapper implicitly has the same representation
    // as f64, this will fail to compile because ImplicitlyTransparentWrapper
    // has no explicit transparent or C representation.
    wrapper: ImplicitlyTransparentWrapper,
}
```

透明包裝器的表示方式，是其唯一非零大小欄位的表示方式，且可遞移地推導：

```rust
#[repr(transparent)]
struct Transparent<T>(T);

#[repr(transparent)]
struct F64(f64);

#[repr(C)]
struct C(usize);

type TransparentF64 = Transparent<F64>; // Behaves as f64.

type TransparentString = Transparent<String>; // Representation is Rust.

type TransparentC = Transparent<C>; // Representation is C.

type TransparentTransparentC = Transparent<Transparent<C>>; // Transitively C.
```

透明包裝器與其非零大小型別之間的強制轉型（coercion）和轉型（casting）是被禁止的。

## 缺點
[drawbacks]: #drawbacks

無。

## 替代方案
[alternatives]: #alternatives

在 FFI 用途上，此構造的唯一替代方案是使用與 C 標頭（或 FFI 型別來源處）中完全相同的型別，並在 Rust 中為其建立額外的包裝器。然而，若需要將使用內部可變性的欄位（即使用 `UnsafeCell<T>`）傳遞給 FFI 端，此替代方案並無幫助，因此這種替代方案實際上並未涵蓋 `#[repr(transparent)]` 所允許的所有使用情境。

## 未解決的問題
[unresolved]: #unresolved-questions

* 無
