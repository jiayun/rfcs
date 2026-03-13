> 本文為 [RFC 3107](https://rust-lang.github.io/rfcs/3107-derive-default-enum.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `derive_default_enum`
- Start Date: 2021-04-07
- RFC PR: [rust-lang/rfcs#3107](https://github.com/rust-lang/rfcs/pull/3107)
- Rust Issue: [rust-lang/rust#87517](https://github.com/rust-lang/rust/issues/87517)

## 摘要
[summary]: #summary

引入一個 `#[default]` 屬性，可用於 `enum` 的 unit 變體，從而讓某些列舉可以搭配 `#[derive(Default)]` 使用。

```rust
#[derive(Default)]
enum Padding {
    Space,
    Zero,
    #[default]
    None,
}

assert_eq!(Padding::default(), Padding::None);
```

`#[default]` 和 `#[non_exhaustive]` 屬性不可同時用於同一個變體。

## 動機
[motivation]: #motivation

### 在更多情境下使用 `#[derive(Default)]`

目前，`#[derive(Default)]` 無法用於 `enum`。為了部分改善這個情況，本 RFC 引入了一個 `#[default]` 屬性，可以附加在 unit 變體上。這讓你能夠在列舉上使用 `#[derive(Default)]`，因此你現在可以這樣寫：

```rust
#[derive(Default)]
enum Padding {
    Space,
    Zero,
    #[default]
    None,
}
```

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

即使能為 `enum` 變體的欄位新增預設值，也不代表你就能對該列舉使用 `#[derive(Default)]`。Rust 編譯器仍然無法知道你打算將哪個變體作為預設值。本 RFC 新增了在一個 unit 變體上標記 `#[default]` 的能力：

```rust
#[derive(Default)]
enum Ingredient {
    Tomato,
    Onion,
    #[default]
    Lettuce,
}
```

現在編譯器知道 `Ingredient::Lettuce` 應被視為預設值，並會據此產生適當的實作：

```rust
impl Default for Ingredient {
    fn default() -> Self {
        Ingredient::Lettuce
    }
}
```

請注意，在所有 `cfg` 去除處理完成後，如果 `#[default]` 被指定在零個或多個變體上，將會產生錯誤。

由於 `#[non_exhaustive]` 變體可能會新增需要額外約束的欄位，因此不允許將 `#[default]` 和 `#[non_exhaustive]` 放在同一個變體上。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### `enum` 上的 `#[default]`

編譯器提供了一個 `#[default]` 屬性，只能合法地放置在一個 exhaustive 的 `enum` unit 變體上。該屬性本身沒有語意。將此屬性放在其他任何地方都會導致編譯錯誤。此外，如果在 `cfg` 去除和巨集展開完成後，同一個 `enum` 資料型別的零個或多個變體上出現此屬性，也會導致編譯錯誤。

### `#[derive(Default)]`

在名為 `$e` 的 `enum` 上放置 `#[derive(Default)]` 是允許的，若且唯若該列舉有某個變體 `$v` 帶有 `#[default]`。在這種情況下，編譯器將會產生以下 `Default` 的實作，其中 `default` 函式定義如下：

```rust
impl ::core::default::Default for $e {
    fn default() -> Self {
        $e::$v
    }
}
```

#### 產生的約束

由於 exhaustive 的 unit 變體沒有內部型別，衍生實作上不會產生任何約束。例如，

```rust
#[derive(Default)]
enum Option<T> {
    #[default]
    None,
    Some(T),
}
```

會產生：

```rust
impl<T> Default for Option<T> {
    fn default() -> Self {
        Option::None
    }
}
```

### 與 `#[non_exhaustive]` 的互動

Rust 編譯器不允許 `#[default]` 和 `#[non_exhaustive]` 同時出現在同一個變體上。非預設的變體可以是 `#[non_exhaustive]`，列舉本身也可以。

## 缺點
[drawbacks]: #drawbacks

增加語言複雜度的一般性缺點適用於此。然而，增加的複雜度程度並不大。一個值得注意的變化是為內建的 `#[derive]` 新增了一個屬性，這是前所未有的。

## 理由
[rationale]: #rationale

無法在 `enum` 上 derive `Default` 已在多個場合被提及，常見的建議是新增一個 `#[default]` 屬性（或類似的），正如本 RFC 所提議的。

- [IRLO] [Request: derive enum's default][rationale-1]
- [IRLO] [Deriving `Error` (comment)][rationale-2]
- [URLO] [Crate for macro for default enum variant][rationale-3]
- [URLO] [`#[derive(Default)]` for enum, [not] only struct][rationale-4]

[rationale-1]: https://internals.rust-lang.org/t/request-derive-enums-default/10576?u=jhpratt
[rationale-2]: https://internals.rust-lang.org/t/deriving-error/11894/10?u=jhpratt
[rationale-3]: https://users.rust-lang.org/t/crate-for-macro-for-default-enum-variant/44032?u=jhpratt
[rationale-4]: https://users.rust-lang.org/t/derive-default-for-enum-non-only-struct/44046?u=jhpratt

為了向前相容，本 RFC 僅限於 exhaustive 的 unit 變體。如果不是這樣的話，為 `#[non_exhaustive]` 變體新增欄位可能會導致產生更嚴格的約束，這會是一個破壞性變更。例如，

定義如下：

```rust
#[derive(Default)]
enum Foo<T> {
    #[default]
    #[non_exhaustive]
    Alpha,
    Beta(T),
}
```

不會在產生的程式碼中有任何必要的約束。如果這被改為：

```rust
#[derive(Default)]
enum Foo<T> {
    #[default]
    #[non_exhaustive]
    Alpha(T),
    Beta(T),
}
```

那麼任何 `T: !Default` 的程式碼現在都會無法編譯，假設後者產生的程式碼帶有 `T: Default` 約束（注意：這不屬於本 RFC 的範疇）。

## 替代方案
[alternatives]: #alternatives

一個替代方案是允許使用者在 derive 本身中宣告預設變體，例如 `#[derive(Default(VariantName))]`。這樣做的缺點是變體名稱在宣告中出現在多個位置，增加了打字錯誤（進而產生錯誤）的可能性。

另一個替代方案是在 `#[derive(Default)]` 存在時，將第一個變體指定為預設值。這可能會阻礙某些順序很重要的 `enum` 使用 `#[derive(PartialOrd)]`（除非使用者明確指定判別值）。

## 先前技術
[prior-art]: #prior-art

### 程序巨集

有許多 crate 在不同程度上提供了預設欄位值和相關功能的巨集。

#### `#[derive(Derivative)]`

[`derivative`]: https://crates.io/crates/derivative

[`derivative`] crate 提供了 `#[derivative(Default)]` 屬性。使用它，你可以這樣寫：

```rust
#[derive(Derivative)]
#[derivative(Default)]
enum Foo {
    #[derivative(Default)]
    Bar,
    Baz,
}
```

與本 RFC 風格的等效寫法對比：

```rust
#[derive(Default)]
enum Foo {
    #[default]
    Bar,
    Baz,
}
```

與本 RFC 類似，`derivative` 允許你為 `enum` derive `Default`。該巨集使用的語法是 `#[derivative(Default)]`，而本 RFC 提供了更符合人體工學且直接的 `#[default]` 標記。

#### `#[derive(SmartDefault)]`

[`smart-default`]: https://crates.io/crates/smart-default

[`smart-default`] 提供了 `#[derive(SmartDefault)]` 自訂 derive 巨集。它的功能類似於 `derivative`，但專門針對 `Default` trait。使用它，你可以這樣寫：

```rust
#[derive(SmartDefault)]
enum Foo {
    #[default]
    Bar,
    Baz,
}
```

- `smart-default` 和本 RFC 使用相同的 `#[default]` 語法。雖然看起來本 RFC 可能受到 `smart-default` 的啟發，但事實並非如此。相反地，這種標記法在多個場合被獨立想到。這表明該標記法是直覺的，是一個可靠的設計選擇。

- 即使正在 derive 的是 `SmartDefault`，並不存在 `SmartDefault` trait。這是因為 `#[proc_macro_derive(SmartDefault)]` 實際上並未與任何 trait 綁定。`#[derive(Serialize)]` 恰好與巨集同名的 trait 對應，從語言靜態語意的角度來看完全是巧合。

  然而，對於不了解這一點的使用者來說，`SmartDefault` 為 `Default` trait 進行 derive 可能會顯得很奇怪。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 目前沒有。

## 未來可能性
[future-possibilities]: #future-possibilities

### 非 unit 變體

一個重要的未來可能性是允許 `#[default]` 用於非 unit 變體。這最初作為本 RFC 的一部分被提出，但由於對產生的約束應該是什麼存在分歧而被推遲。這主要是因為 [`struct` 上的 `#[derive(Default)]` 可能會產生不正確的約束](https://github.com/rust-lang/rust/issues/26925)。

### 覆寫預設欄位

`#[default]` 屬性可以被擴展來覆寫其他衍生的預設值，例如：

```rust
#[derive(Default)]
struct Foo {
    alpha: u8,
    #[default = 1]
    beta: u8,
}
```

這會產生：

```rust
impl Default for Foo {
    fn default() -> Self {
        Foo {
            alpha: Default::default(),
            beta: 1,
        }
    }
}
```

或者，可以提供專用語法，[如 @Centril 所提議的][centril-rfc]：

[centril-rfc]: https://github.com/Centril/rfcs/pull/19

```rust
#[derive(Default)]
struct Foo {
    alpha: u8,
    beta: u8 = 1,
}
```

如果能就所需的約束達成共識，那麼允許 `#[default]` 屬性用於 `#[non_exhaustive]` 變體應該不存在技術上的限制。

### 更清晰的文件和更局部的推理

在實體工具、UI 設計，甚至資料型別的設計中，在存在良好預設值的情況下提供它們，是任何讓設計更符合人體工學和易於使用的好做法。然而，這並不意味著所提供的預設值可以被忽略或不需要理解。當你要偏離這些預設值並需要理解它們是什麼時，這一點尤為重要。此外，作者在資料型別的文件中記載某個值是預設值的情況並不少見。

總而言之，資料型別的預設值是重要的屬性。透過在定義資料型別的地方直接編碼預設值，可以在可讀性方面獲得改善，特別是在快速瀏覽程式碼時。具體來說，如果你可以直接查看 `rustdoc` 頁面並閱讀前述的程式碼片段，就能看到預設變體，而無需打開 `Default` 實作的原始碼，這樣更容易了解預設變體是什麼。

### `Error` trait 及更多

由於這是第一個包含屬性的 derive 巨集，這可能會為允許更多帶有屬性的巨集打開大門。像 `thiserror` 這樣的 crate 可以以某種形式被上游化到標準函式庫中，成為 `#[derive(Error)]`、`#[derive(Display)]` 或更多。
