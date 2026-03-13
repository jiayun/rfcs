> 本文為 [RFC 2363](https://rust-lang.github.io/rfcs/2363-arbitrary-enum-discriminant.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `arbitrary_enum_discriminant`
- Start Date: 2018-03-11
- RFC PR: [rust-lang/rfcs#2363](https://github.com/rust-lang/rfcs/pull/2363)
- Rust Issue: [rust-lang/rust#60553](https://github.com/rust-lang/rust/issues/60553)

## 摘要
[summary]: #summary

本 RFC 讓使用者能夠控制所有列舉的變體判別值（discriminant），而不僅限於類似 C 風格列舉（即所有變體都沒有欄位的列舉）。

此變更非常小：允許任何變體附上明確的判別值，不論該變體是否有欄位。

## 動機
[motivation]: #motivation

Servo 的樣式系統 Stylo 使用一個大型列舉 `PropertyDeclaration` 來表示 CSS 屬性，其中每個變體只有一個欄位來表示給定 CSS 屬性的值。以下是其中的一個子集：

```rust
#[repr(u16)]
enum PropertyDeclaration {
    Color(Color),
    Height(Length),
    InlineSize(Length),
    TransformOrigin(TransformOrigin),
}
```

基於各種記帳需求，Servo 也產生了一個 `LonghandId` 列舉，它與 `PropertyDeclaration` 具有相同的變體但不含欄位，因此 `LonghandId` 是一個類似 C 風格的列舉：

```rust
#[derive(Clone, Copy)]
#[repr(u16)]
enum LonghandId {
    Color,
    Height,
    InlineSize,
    TransformOrigin,
}
```

鑑於 rustc 保證 `#[repr(u16)]` 列舉以 `u16` 儲存其判別值作為開頭，從 `&PropertyDeclaration` 到 `LonghandId` 的轉換只需透過不安全地將 `&self` 強制轉換為 `&LonghandId` 即可：

```rust
impl PropertyDeclaration {
    fn id(&self) -> LonghandId {
        unsafe { *(self as *const Self as *const LonghandId) }
    }
}
```

這運作得很好，但如果我們想對 `PropertyDeclaration` 的子集列舉複製此行為就無法擴展了，例如一個僅限於可動畫屬性的 `AnimationValue` 列舉：

```rust
#[repr(u16)]
enum AnimationValue {
    Color(Color),
    Height(Length),
    TransformOrigin(TransformOrigin),
}

impl AnimationValue {
    fn id(&self) -> LonghandId {
        // We can't just unsafely read `&self` as a `&LonghandId` because
        // the discriminant of `AnimationValue::TransformOrigin` isn't equal
        // to `LonghandId::TransformOrigin` anymore.
        match *self {
            AnimationValue::Color(_) => LonghandId::Color,
            AnimationValue::Height(_) => LonghandId::Height,
            AnimationValue::TransformOrigin(_) => LonghandId::TransformOrigin,
        }
    }
}
```

這是不可持續的，因為 rustc 為了編譯這個龐大的 match 運算式所產生的跳轉表在最終的 Gecko 二進位檔中超過 4KB，而這個操作本可以只是一個簡單的 `u16` 複製。Servo 中的變通方法是在 `AnimationValue` 中為不可動畫的屬性產生虛假的 `Void` 變體：

```rust
enum Void {}

#[repr(u16)]
enum AnimationValue {
    Color(Color),
    Height(Length),
    InlineSize(Void),
    TransformOrigin(TransformOrigin),
}

impl AnimationValue {
    fn id(&self) -> LonghandId
        // We can use the unsafe trick again.
        unsafe { *(self as *const Self as *const LonghandId) }
    }
}
```

不幸的是，這使用起來相當痛苦，因為所有對 `AnimationValue` 進行匹配的方法現在都需要為這些變體加上虛設的分支：

```rust
impl AnimationValue {
    fn do_something(&self) {
        match *self {
            AnimationValue::Color(ref color) => {
                do_something_with_color(color)
            }
            AnimationValue::Height(ref height) => {
                do_something_with_height(height)
            }
            // This shouldn't be needed.
            AnimationValue::InlineSize(ref void) => {
                match *void {}
            }
            AnimationValue::TransformOrigin(ref origin) => {
                do_something_with_transform_origin(origin)
            }
        }
    }
}
```

我們建議將明確判別值的表示法推廣到所有列舉，不論其變體是否有欄位：

```rust
#[repr(u16)]
enum AnimationValue {
    Color(Color) = LonghandId::Color as u16,
    Height(Length) = LonghandId::Height as u16,
    TransformOrigin(TransformOrigin) = LonghandId::TransformOrigin as u16,
}

impl AnimationValue {
    fn id(&self) -> LonghandId
        // We can use the unsafe trick again.
        unsafe { *(self as *const Self as *const LonghandId) }
    }

    fn do_something(&self) {
        // No spurious variant anymore.
        match *self {
            AnimationValue::Color(ref color) => {
                do_something_with_color(color)
            }
            AnimationValue::Height(ref height) => {
                do_something_with_height(height)
            }
            AnimationValue::TransformOrigin(ref origin) => {
                do_something_with_transform_origin(origin)
            }
        }
    }
}
```

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

一個僅包含無欄位變體的列舉目前可以有明確的判別值：

```rust
enum ForceFromage {
    Emmental = 0,
    Camembert = 1,
    Roquefort = 2,
}
```

透過本 RFC，使用者可以在任何列舉的任何變體上設定明確的判別值，而不僅限於所有變體都無欄位的列舉：

```rust
enum ParisianSandwichIngredient {
    Bread(BreadKind) = 0,
    Ham(HamKind) = 1,
    Butter(ButterKind) = 2,
}
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 文法

列舉項目的產生式變為：

```
EnumItem :
    OuterAttribute*
    IDENTIFIER ( EnumItemTuple | EnumItemStruct)? EnumItemDiscriminant?
```

### 語意

僅無欄位列舉才能擁有明確判別值的限制被移除，其語意不做其他變更：

 * 含有欄位的列舉仍然無法使用 `as` 運算子轉換為數值型別；
 * 若第一個變體沒有明確的判別值，則設為零；
 * 任何未指定的判別值設為前一個變體的判別值加一；
 * 在預設表示法下，指定的判別值被解釋為 `isize`；
 * 兩個變體不能共用相同的判別值。

## 缺點
[drawbacks]: #drawbacks

這為列舉的表示法引入了又一個可調選項。

## 理由與替代方案
[alternatives]: #alternatives

重複使用無欄位列舉現有的明確判別值語法與語意，意味著對語言文法與語意的變更是最小的。儘管如此，仍有一些可能的替代方案。

### 在屬性中指定判別值

我們可以在變體屬性中指定判別值，但這會與無欄位列舉的語法不一致。

```rust
enum ParisianSandwichIngredient {
    #[discriminant = 0]
    Bread(BreadKind),
    #[discriminant = 1]
    Ham(HamKind),
    #[discriminant = 2]
    Butter(ButterKind),
}
```

### 使用獨立無欄位列舉的判別值

我們可以告訴 rustc 將列舉的判別值與一個獨立無欄位列舉的變體綁定。

```rust
#[discriminant(IngredientKind)]
enum ParisianSandwichIngredient {
    Bread(BreadKind),
    Ham(HamKind),
    Butter(ButterKind),
}

enum IngredientKind {
    Bread,
    Ham,
    Butter,
}
```

如果這樣的獨立無欄位列舉不存在，此方案就不適用，而且使用本 RFC 所描述的功能，這可以很容易地作為程序巨集來實作。此外，這看起來更像是令人不安的超距作用。

## 先前技術
[prior-art]: #prior-art

無先前技術。

## 未解決的問題
[unresolved]: #unresolved-questions

### 含有欄位的列舉其判別值是否應以變體屬性指定？

是否應該？

### 這是否應僅適用於具有明確表示法的列舉？

是否應該？

## 致謝

感謝 Mazdak Farrokhzad (@Centril) 和 Simon Sapin (@SimonSapin) 的審閱，以及我家附近的麵包店提供的美味法式長棍麵包。 🥖
