> 本文為 [RFC 2421](https://rust-lang.github.io/rfcs/2421-unreservations-2018.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `unreservations`
- Start Date: 2018-04-26
- RFC PR: [rust-lang/rfcs#2421](https://github.com/rust-lang/rfcs/pull/2421)
- Rust Issue: [rust-lang/rust#51115](https://github.com/rust-lang/rust/issues/51115)

## 摘要
[summary]: #summary

我們取消保留以下關鍵字：
+ `pure`
+ `sizeof`
+ `alignof`
+ `offsetof`

## 動機
[motivation]: #motivation

我們目前沒有將[摘要][summary]中列出的任何保留關鍵字用於語言中的任何用途。我們也不打算在未來使用這些關鍵字，因此我們希望取消保留它們，讓 Rustacean 可以將其用作識別符。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

請參閱[參考級說明][reference-level-explanation]。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

[list of reserved keywords]: https://doc.rust-lang.org/book/second-edition/appendix-01-keywords.html#keywords-currently-in-use

以下列出的關鍵字將從[保留關鍵字清單][list of reserved keywords]中移除，不再保留，使其可以作為一般識別符使用。此變更立即生效，適用於 2015 edition。

要取消保留的關鍵字為：
+ `pure`
+ `sizeof`
+ `alignof`
+ `offsetof`

## 缺點
[drawbacks]: #drawbacks

唯一的缺點是，如果我們發現犯了錯誤，未來將無法在沒有新 edition 保留的情況下，將每個列出的詞彙用作關鍵字。

請參閱理由說明，了解每個關鍵字的潛在風險。

## 理由與替代方案
[alternatives]: #alternatives

只有一個替代方案：不取消保留所有列出的 / 部分關鍵字。

不取消保留某個關鍵字，將使該詞彙無法用作識別符。

### 取消保留的一般政策

本 RFC 建立了關鍵字取消保留的一般理由與政策：
*如果我們沒有將某個關鍵字用於語言中的任何用途，且我們確信未來也不打算使用該關鍵字，那麼取消保留該關鍵字是允許的，且是有理由的。
此外，如果有人希望將某個關鍵字用作識別符，在某些情況下，這可以超過非常假設性和推測性的語言功能。*

### `pure` 的理由

這個關鍵字曾經用於 `pure fn`，也就是作為一種 effect。

[applicative]: http://hackage.haskell.org/package/base-4.11.1.0/docs/Control-Applicative.html#t:Applicative

當 *generic associated types*（GATs）落地後，人們可能會想在他們的 [applicative functor][applicative] 和 monad 函式庫中使用它，這有利於取消保留 `pure`。這個使用情境是由 [`@ubsan`](https://github.com/ubsan/) 明確提出的，他要求取消保留該關鍵字以用於此目的。

#### 潛在缺點

範例 / 我們可能想要繼續保留 `pure` 的原因是：

##### 1. Effects

```rust
pure fn foo(x: Type) -> Type {
    ...
}
```

這裡 `pure` 表示一個確定性函式——但我們已經有 `const` 來表達大致相同的意思，而且不太可能引入一個本質上是 `const fn` 但又不完全一樣的 effect（或其限制）。
因此這個使用情境不太可能發生。

##### 2. 顯式 *`Ok`-wrapping*

```rust
fn foo() -> Result<i32, Error> {
    if bar() {
        pure 0;
    }
    ...
}
```

會被 desugar 為：

```rust
fn foo() -> Result<i32, Error> {
    if bar() {
        return Try::from_ok(0);
    }
    ...
}
```

[Applicative laws]: https://en.wikibooks.org/wiki/Haskell/Applicative_functors#Applicative_functor_laws

雖然你可能認為 Haskell 開發者會支持這一點，但似乎並非如此。在 `#haskell @ freenode` 的 Haskell 開發者對於在此上下文中使用 `pure` 並不特別支持，因為 `pure` 在此不符合 [Applicative laws]。
當使用 `pure` 時，其 desugar 結果也不是特別明顯。
如果我們確實要為顯式 `Ok`-wrapping 添加語法糖，我們可能會選擇 `pure` 以外的東西。

##### 小結

在 1. 和 2. 中，`pure` 都可以是上下文關鍵字。
我們也不認為這些缺點對 `pure` 來說是重大的。

### `sizeof`、`alignof` 和 `offsetof` 的理由

我們已經有 [`std::mem::size_of`](https://doc.rust-lang.org/nightly/std/mem/fn.size_of.html) 及類似的函式，它們是 `const fn` 或可以成為 `const fn`。在 `offsetof` 的情況下，我們會改用巨集 `offset_of!`。

我們可能想要繼續保留這些的原因是，它們已經存在於標準函式庫中，因此我們可能不希望任何人定義這些函式——不是因為我們自己會使用它們，而是因為這會造成混淆，而且錯誤訊息可以改為提示*「請查看 `std::mem::size_of`」*。然而，我們認為允許使用者自由使用這些關鍵字會更好。

## 先前技術
[prior-art]: #prior-art

不適用。

## 未解決的問題
[unresolved]: #unresolved-questions

沒有。
所有我們要做的保留都應該在合併 RFC 之前解決。

## 附錄
[appendix]: #appendix

### 我們可能不想取消保留的保留關鍵字

以下關鍵字在 nightly 編譯器中使用，我們確信要繼續保留它們：

- `yield` - Generators
- `macro` - Macros 2.0

此外，已知有潛在的使用情境 / RFC：

- `become` - 我們可能會將其用於保證的尾呼叫（guaranteed tail calls）。
  參見[已推遲的 RFC](https://github.com/rust-lang/rfcs/pull/1888)。

- `typeof` - 我們可能會將其用於假設性的用途，例如：
  ```rust
  fn foo(x: impl Bar, y: typeof(x)) { .. }
  ```

- `do` - 我們可能會將其用於兩種用途：
  1. `do { .. } while cond;` 迴圈。
  2. Haskell 風格的 do notation：`let az' = do { x <- ax; y <- ay(x); az };`。

- `abstract` - 我們可能會/想要將其用於：
  ```rust
  abstract type Foo: Copy + Debug + .. ;
  ```

- `override` - 這可能用於：
  + OOP 繼承——我們不太可能獲得這類功能。

  + specialization——我們不是在覆寫的 impl 上標註 specialization，而是用 `default` 說明基礎 impl 是可特化的，因此 `override` 沒有太大意義。

  + delegation——此用法在 delegations pre-RFC 中被提出：

    ```rust
    impl TR for S {
        delegate * to f;

        #[override(from="f")]
        fn foo(&self) -> u32 {
            42
        }
    }
    ```

    我們可以改寫為：

    ```rust
    impl TR for S {
        delegate * to f;

        override(from f) fn foo(&self) -> u32 {
            42
        }
    }
    ```

### 可能未來的取消保留

#### `unsized`

這會是型別的修飾符，但我們已經有 `<T: ?Sized>`，而且可以有 `T: !Sized`，所以似乎沒有必要繼續保留 `unsized`。

然而，`unsized type` 或 `unsized struct` 可能是宣告*動態大小型別（DST）*或完全未定大小型別的理想語法。
因此，在我們對自訂 DST 的運作方式有更好的了解，並確認不需要 `unsized` 作為關鍵字之前，我們暫不取消保留 `unsized`。

#### `priv`

這裡 `priv` 是用於欄位和項目等的隱私 / 可見性修飾符。
範例：

```rust
priv struct Foo;
pub struct Bar {
    priv baz: u8
}
```

由於欄位預設已經是私有的，`priv` 只是使用者可以用來更明確表達的額外提示，但沒有其他用途。
然而請注意，`enum` 的變體預設不是私有的。
`trait` 中的項目也不是。在 trait 中將項目標註為 `priv` 可能對提供的 `fn` 實作中使用的內部 `fn` 有用。
不過，我們可以用 `pub(self)` 代替 `priv`。

允許 `priv` 也可能讓讀者感到困惑。例如考慮：

```rust
pub struct Foo {
    priv bar: T,
    baz: U,
}
```

不知情的讀者可能會以為 `bar` 是私有的但 `baz` 是公開的。我們當然可以對這種混用發出 lint 警告，但這似乎不值得增加複雜度。

然而，目前（2018-04-26）模組系統正在大幅變動中。所以我們希望稍後再來討論取消保留此關鍵字。

#### `box`

我們在 nightly 中將其用於 box patterns。
不過我們最終可能會取消保留它。

#### `virtual`

此標註用於類似 virtual functions 的東西（參見 `dyn`）。
然而，我們已經有 `dyn`，那為什麼還需要 `virtual`？
假設以下在語義上是合理的（在此我們不討論這點），我們可以輕鬆地寫成：

```rust
dyn fn foo(..) -> whatever { .. }
```

而不是：

```rust
virtual fn foo(..) -> whatever { .. }
```

然而，可能有一些與 specialization 相關的使用情境。
在 specialization 穩定之後，我們希望重新審視是否取消保留 `virtual`。

#### `final`

`final` 關鍵字目前是保留的。它在 Java 中用來表示兩件不同的事：
1. 「你不能繼承這個 `class`」，
2. 「你不能修改這個變數」，
    而 `let` 綁定預設就已經具備這個特性。

`final` 對我們來說一個可能的用途是用於 [`Frozen`](https://internals.rust-lang.org/t/forever-immutable-owned-values/6807)。
然而，`Frozen` 除了讓使用者對事物更加嚴格之外，沒有太多已知的使用情境。`final` 這個詞在此上下文中可能不是 Java 使用者所期望的意思，所以它可能不是 `Frozen` 的好關鍵字。

然而，可能有一些與 specialization 相關的使用情境。
在 specialization 穩定之後，我們希望重新審視是否取消保留 `final`。
