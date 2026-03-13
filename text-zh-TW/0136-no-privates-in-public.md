> 本文為 [RFC 0136](https://rust-lang.github.io/rfcs/0136-no-privates-in-public.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-06-24
- RFC PR #：[#136](https://github.com/rust-lang/rfcs/pull/136)
- Rust Issue #：[#16463](https://github.com/rust-lang/rust/issues/16463)

## 摘要

要求使用 feature gate 來在公開 API 中暴露私有項目，直到我們發展出適當的語言功能，能夠移除該 feature gate 並完全禁止此行為。

## 動機

隱私性是保證不變量的核心，而這些不變量對於撰寫使用 unsafe 區塊的正確程式碼至關重要。儘管目前的語言規則防止私有項目從當前模組外部被直接命名，但在某些情況下仍允許直接存取私有項目。例如，一個公開函式可能回傳私有型別的值。模組外部的呼叫者可以調用此函式，並藉由型別推導取得該私有型別的存取權（儘管他們仍無法調用公開方法或存取公開欄位）。這種存取可能破壞模組作者的推理。幸運的是，這並不難防止。

## 詳細設計

### 概述

一般概念是：

 * 如果一個項目被宣告為公開的，在該項目的公開面向部分（例如其型別）中參考到的項目，本身也必須被宣告為公開的。

詳細說明如下。

### 規則

這些規則在 feature gate 未啟用時適用。在 feature gate 被移除之後，它們將永遠適用。

#### 何時一個項目是「公開的」？

明確宣告為 `pub` 的項目永遠是公開的。此外，trait 的 `impl` 中的項目（非 inherent impl）在滿足以下所有條件時被視為公開的：

 * 被實作的 trait 是公開的。
 * impl 的所有輸入型別（目前為 self 型別）都是公開的。
 * *動機：*如果任何輸入型別或 trait 是公開的，外部使用者應該無法存取 impl 中定義的項目。他們既無法命名這些型別，也無法直接取得這些型別的值。

#### 公開項目適用哪些限制？

各種公開項目的規則如下：

 * 如果是 `static` 宣告，其型別中參考到的項目必須是公開的。

 * 如果是 `fn` 宣告，其 trait bounds、引數型別和回傳型別中參考到的項目必須是公開的。

 * 如果是 `struct` 或 `enum` 宣告，其 trait bounds 和 `pub` 欄位型別中參考到的項目必須是公開的。

 * 如果是 `type` 宣告，其定義中參考到的項目必須是公開的。

 * 如果是 `trait` 宣告，其 super-traits、型別參數的 trait bounds 以及方法簽名（參見上方 `fn` 的情況）中參考到的項目必須是公開的。

#### 範例

以下是一些展示規則的範例。

##### 結構體欄位

````
// A private struct may refer to any type in any field.
struct Priv {
    a: Priv,
    b: Pub,
    pub c: Priv
}

enum Vapor<A> { X, Y, Z } // Note that A is not used

// Public fields of a public struct may only refer to public types.
pub struct Item {
    // Private field may reference a private type.
    a: Priv,

    // Public field must refer to a public type.
    pub b: Pub,

    // ERROR: Public field refers to a private type.
    pub c: Priv,

    // ERROR: Public field refers to a private type.
    // For the purposes of this test, we do not descend into the type,
    // but merely consider the names that appear in type parameters
    // on the type, regardless of usage (or lack thereof) within the type
    // definition itself.
    pub d: Vapor<Priv>,
}

pub struct Pub { ... }
````

##### 方法

```
struct Priv { .. }
pub struct Pub { .. }
pub struct Foo { .. }

impl Foo {
    // Illegal: public method with argument of private type.
    pub fn foo(&self, p: Priv) { .. }
}
```

##### Trait bounds

```
trait PrivTrait { ... }

// Error: type parameter on public item bounded by a private trait.
pub struct Foo<X: PrivTrait> { ... }

// OK: type parameter on private item.
struct Foo<X: PrivTrait> { ... }
```

##### Trait 定義

```
struct PrivStruct { ... }

pub trait PubTrait {
    // Error: private struct referenced from method in public trait
    fn method(x: PrivStruct) { ... }
}

trait PrivTrait {
    // OK: private struct referenced from method in private trait
    fn method(x: PrivStruct) { ... }
}
```

##### 實作

在某種程度上，實作會因為其型別必須與 trait 匹配而被防止暴露私有型別。然而，對於泛型來說並非如此。

```
pub trait PubTrait<T> {
    fn method(t: T);
}

struct PubStruct { ... }

struct PrivStruct { ... }

impl PubTrait<PrivStruct> for PubStruct {
           // ^~~~~~~~~~ Error: Private type referenced from impl of
           //            public trait on a public type. [Note: this is
           //            an "associated type" here, not an input.]

    fn method(t: PrivStruct) {
              // ^~~~~~~~~~ Error: Private type in method signature.
              //
              // Implementation note. It may not be a good idea to report
              // an error here; I think private types can only appear in
              // an impl by having an associated type bound to a private
              // type.
    }
}
```

##### 型別別名

請注意，通往公開項目的路徑不一定是私有的。

```
mod impl {
    pub struct Foo { ... }
}
pub type Bar = self::impl::Foo;
```

#### 反面範例

以下範例在這些規則下應該無法編譯。

##### 被 pub use 參考的非公開項目

這些範例是非法的，因為它們使用 `pub use` 來重新匯出私有項目：

````
struct Item { ... }
pub mod module {
    // Error: Item is not declared as public, but is referenced from
    // a `pub use`.
    pub use Item;
}
````

````
struct Foo { ... }
// Error: Non-public item referenced by `pub use`.
pub use Item = Foo;
````

如果希望將私有名稱透過 pub use 公開「重新命名」，可以使用模組來達成：

```
mod impl {
    pub struct ItemPriv;
}
pub use Item = self::impl::ItemPriv;
```

## 缺點

增加了一個（暫時的）feature gate。

要求某些現有程式碼在過渡到更明確的替代方案之前，先選擇加入該 feature gate。

需要花費精力來實作。

## 替代方案

如果我們維持現狀，我們將不得不解決幾個奇怪的問題，並在 1.0 之後無限期地繼續支援其行為。

我們可以不使用 feature gate，而是立即完全禁止這些行為，代價是在更有原則的替代功能實作之前，暫時失去一些便利性和少量的表達能力。

我們可以為私有 super-traits 設立例外，因為它們不像其他情況那麼有問題。然而，特別是考慮到已知有更有原則的替代方案（私有方法），我寧願不設立任何例外。

此 RFC 的原始設計對「公開」有更強的定義，它還考慮了是否存在通往該項目的公開路徑。換句話說，模組 `X` 不能參考子模組 `Z` 中的公開項目 `Y`，除非 `X` 也暴露了通往 `Y` 的公開路徑（無論是因為 `Z` 是公開的，還是透過 `pub use`）。這個定義將「私有事物只能從當前模組內部直接存取」的基本保證加強為包含以下概念：外部模組中的公開函式不能意外地參考內部模組中的公開項目，除非從外部到內部模組存在公開路徑。不幸的是，這些規則難以簡潔地陳述，在實踐中也難以理解；當這些規則下發生錯誤時，很難判斷該錯誤是否合理。較新的規則更為簡單，同時仍保留了基本的隱私保證。

早期方法的一個重要優點，也是此 RFC 未直接處理的場景，是可能存在由內部模組宣告為公開但*仍然*不打算暴露給外部世界的項目（換句話說，這些項目只預期在某個子樹內使用）。這種情況的一個特例是 crate 本地資料。在舊規則中，隱私的「預期作用域」可以從 `pub use` 宣告的存在（或不存在）中某種程度地推斷出來。然而，以作者的看法，這個場景最好透過讓 `pub` 宣告更具表達力來解決，使預期的作用域可以直接陳述。
