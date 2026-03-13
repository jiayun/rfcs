> 本文為 [RFC 1422](https://rust-lang.github.io/rfcs/1422-pub-restricted.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: pub_restricted
- Start Date: 2015-12-18
- RFC PR: [rust-lang/rfcs#1422](https://github.com/rust-lang/rfcs/pull/1422)
- Rust Issue: [rust-lang/rust#32409](https://github.com/rust-lang/rust/issues/32409)

## Summary
[summary]: #summary

擴展目前項目的 `pub`/非 `pub` 分類方式，加入「僅讓此項目對（指定的）模組樹可見」的能力。

目前的 `crate` 就是這樣一棵樹，可透過 `pub(crate) item` 來表示。其他樹可透過 `use` 陳述式中使用的路徑來指定，例如 `pub(a::b) item` 或 `pub(super) item`。

## Motivation
[motivation]: #motivation

目前，如果您有一個項目 `X` 的定義，想在模組樹的許多地方使用，您可以：
(1.) 在樹的根部將 `X` 定義為非 `pub` 項目，或
(2.) 在某個子模組中將 `X` 定義為 `pub` 項目（並透過 `use` 將其匯入至模組樹的根部）。

但有時這兩種選項都不是您真正想要的。

有些情境下，開發者希望某個項目對特定模組子樹（或整個 crate）可見，但又無法將該項目的（非 pub）定義移至該子樹的根部（這是在不將項目設為 pub 的情況下，通常用來向子樹公開項目的方式）。

如果 `X` 本身的定義需要存取樹中某個子模組內的其他私有項目，那麼 `X` 就*無法*放在模組樹的根部。範例：

```rust
// Intent: `a` exports `I`, `bar`, and `foo`, but nothing else.
pub mod a {
    pub const I: i32 = 3;

    // `semisecret` will be used "many" places within `a`, but
    // is not meant to be exposed outside of `a`.
    fn semisecret(x: i32) -> i32  { use self::b::c::J; x + J }

    pub fn bar(z: i32) -> i32 { semisecret(I) * z }
    pub fn foo(y: i32) -> i32 { semisecret(I) + y }

    mod b {
        mod c {
            const J: i32 = 4; // J is meant to be hidden from the outside world.
        }
    }
}
```

（注意：`pub mod a` 是打算放在某個 crate 的根部。）

上面的程式碼無法編譯，因為存在可見性違規：`fn semisecret` 的函式體試圖存取 `a::b::c::J`，而 `J` 在 `a` 的上下文中並不可見。

目前解決這個問題的標準方式是使用上述第二種方法（標記為「(2.)」）：將 `fn semisecret` 移到可以存取 `J` 的地方，將 `fn semisecret` 標記為 `pub`，使其仍然可以在 `a` 的項目中被存取，然後再在需要時沿模組樹向上重新匯出 `semisecret`。

```rust
// Intent: `a` exports `I`, `bar`, and `foo`, but nothing else.
pub mod a {
    pub const I: i32 = 3;

    // `semisecret` will be used "many" places within `a`, but
    // is not meant to be exposed outside of `a`.
    // (If we put `pub use` here, then *anyone* could access it.)
    use self::b::semisecret;

    pub fn bar(z: i32) -> i32 { semisecret(I) * z }
    pub fn foo(y: i32) -> i32 { semisecret(I) + y }

    mod b {
        pub use self::c::semisecret;
        mod c {
            const J: i32 = 4; // J is meant to be hidden from the outside world.
            pub fn semisecret(x: i32) -> i32  { x + J }
        }
    }
}
```

這樣可以運作，但有一個嚴重的問題：我們無法輕易判斷 `fn semisecret` 到底有多「公開」。特別是，要了解誰能存取 `semisecret`，需要同時推理：
(1.) 所有 `semisecret` 的 `pub use`（即重新匯出），以及
(2.) 通向 `fn semisecret` 或其重新匯出的路徑上，每個模組的 `pub` 性質。

本 RFC 旨在透過兩項主要變更來解決上述問題：

  1. 讓使用者能夠明確限制 `pub` 項目可被使用的預期範圍。

  2. 修改可見性規則，使受限制的 `pub` 項目無法在各自的限制範圍之外被使用或重新匯出。

### Impact

對「名稱的公開程度」難以推理，不只是使用者的問題；它也使得編譯器在驗證某個型別的外部 API 是否未使用或公開任何私有名稱時變得更加複雜。

[有些][18241] [問題][28325] [被][28450] 回報 [到][28514] [可見性][29668] 檢查中；有些只是實作問題，但這些 issue 的討論串清楚表明，在某些情況下，不同的人對於可見性如何與別名（例如 `type` 宣告）及重新匯出互動，有著截然不同的心智模型。

理論上，我們可以在不破壞任何舊程式碼的情況下加入本 RFC 的變更。（也就是說，原則上唯一受影響的程式碼是使用 `pub(restriction)` 的項目定義。這個有限的新增仍然能為使用者提供在推理此類項目可見性方面的價值。）

實際上，我預期在實作本 RFC 的過程中，我們可能會修復可見性檢查部分的既有錯誤——那些驗證外部 API 未使用或公開私有名稱的部分。

重要說明：本 RFC 並未具體提議修復這類既有錯誤；我只是在猜測，透過加入更具表達力的可見性系統，我們將為修復某些錯誤打開大門——而在舊系統下，利用這些錯誤是表達開發者感興趣之某些模式的唯一方式。

<!-- Trait re-exports fail due to privacy of containing module -->
[18241]: https://github.com/rust-lang/rust/issues/18241

<!-- Rules governing references to private types in public APIs not enforced in impls -->
[28325]: https://github.com/rust-lang/rust/issues/28325

<!-- Type alias can be used to bypass privacy check -->
[28450]: https://github.com/rust-lang/rust/issues/28450

<!-- Private trait's methods reachable through a public supertrait -->
[28514]: https://github.com/rust-lang/rust/issues/28514

<!-- Non-exported type in exported type signature does not error -->
[29668]: https://github.com/rust-lang/rust/issues/29668

<!-- Ban private items in public APIs -->
[RFC 136]: https://github.com/rust-lang/rfcs/blob/master/text/0136-no-privates-in-public.md

<!-- The original definition of public items was based on reachability rather than simply checking whether the item is declared pub or not. The RFC also did not describe how privacy and impl definitions are related. -->
[RFC amendment 200]: https://github.com/rust-lang/rfcs/pull/200


## Detailed design
[design]: #detailed-design

在 [motivation][] 章節中識別的主要問題是：

從一個模組內部的定義，例如：
```rust
pub mod a { [...] mod b { [...] pub fn semisecret(x: i32) -> i32  { x + J } [...] } }
```
我們無法立即判斷 `fn semisecret` 到底有多「公開」。

如前所述，本 RFC 旨在透過兩項主要變更來解決上述問題：

  1. 讓使用者能夠明確限制 `pub` 項目可被使用的預期範圍。

  2. 修改可見性規則，使受限制的 `pub` 項目無法在各自的限制範圍之外被使用或重新匯出。

### Syntax

新功能是透過在 `pub` 關鍵字後面的括號中加入模組子樹（作為限制範圍）來限制範圍，如下所示：

```rust
pub(a::b::c) item;
```

限制中的路徑解析方式與 `use` 陳述式相同：從 crate 根部絕對解析。

就像 `use` 陳述式一樣，也可以使用相對路徑，以 `self` 或一連串的 `super` 開頭：

```rust
pub(super::super) item;
// or
pub(self) item; // (semantically equiv to no `pub`; see below)
```

除了類比 `use` 的形式外，還有一種新形式：

```rust
pub(crate) item;
```

換句話說，語法更改如下：

舊：
```
VISIBILITY ::= <empty> | `pub`
```

新：
```
VISIBILITY ::= <empty> | `pub` | `pub` `(` USE_PATH `)` | `pub` `(` `crate` `)`
```

在所有目前可以使用 `pub` 的地方，都可以使用這些 `pub(restriction)` 形式。特別是，可以在項目定義、impl 中的方法、結構體定義的欄位，以及 `pub use` 重新匯出上使用它們。

### Semantics

`pub(restriction)` 的含義如下：每個項目、方法、欄位或名稱（例如重新匯出）的定義都與一個限制相關聯。

限制可以是：所有 crate 的全集（即「無限制」）、目前的 crate，或是目前 crate 中某個模組子層級的絕對路徑。受限制的事物不能在其限制範圍之外的原始碼中被直接「使用」。（這裡的「使用」涵蓋原始碼中的直接參照，以及作為運算式或模式推斷型別的隱式參照。）

 * 沒有明確限制的 `pub` 表示沒有限制，換句話說，限制是所有 crate 的全集。

 * `pub(crate)` 表示限制是目前的 crate。

 * `pub(<path>)` 表示限制是 `<path>` 所指的模組子層級，在 `pub` 修飾符出現的上下文中解析。（這是為了確保在此類路徑中 `super` 和 `self` 是有意義的。）

如上所述，這個定義意味著 `pub(self) item` 與直接寫 `item` 相同。

 * 支援此一般化程度（否則只是「冗餘語法」）的主要原因是巨集：可以寫一個展開為 `pub($arg) item` 的巨集，巨集的呼叫者可以傳入 `self` 作為 `$arg`，以達到非 pub 定義的效果。

注意：即使某個項目或名稱的限制表明它在某個上下文中是可存取的，也可能仍然無法參照它。特別是，我們仍然會保留關於在非 `pub` 模組中定義的 `pub` 項目的現有規則；此類項目沒有限制，但如果沒有以某種方式重新匯出，仍可能無法存取。

### Revised Example
[revised]: #revised-example

在前面的例子中，可以改寫為：

```rust
// Intent: `a` exports `I`, `bar`, and `foo`, but nothing else.
pub mod a {
    pub const I: i32 = 3;

    // `semisecret` will be used "many" places within `a`, but
    // is not meant to be exposed outside of `a`.
    // (`pub use` would be *rejected*; see Note 1 below)
    use self::b::semisecret;

    pub fn bar(z: i32) -> i32 { semisecret(I) * z }
    pub fn foo(y: i32) -> i32 { semisecret(I) + y }

    mod b {
        pub(a) use self::c::semisecret;
        mod c {
            const J: i32 = 4; // J is meant to be hidden from the outside world.

            // `pub(a)` means "usable within hierarchy of `mod a`, but not
            // elsewhere."
            pub(a) fn semisecret(x: i32) -> i32  { x + J }
        }
    }
}
```

注意 1：編譯器會拒絕以下改寫：

```rust
pub mod a { [...] pub use self::b::semisecret; [...] }
```

因為 `pub(a) fn semisecret` 表示它不能在 `a` 之外被使用，所以在 `a` 之外重新匯出 `semisecret` 是不正確的（或至少是無用的）。

注意 2：對此處規則的最直接解釋讓我得出結論，`b` 對 `semisecret` 的重新匯出也需要限制在 `a`。不過，或許可以放寬這個要求，讓重新匯出可以直接保持 `pub` 而無需額外限制；請參見未解決問題中關於「IRS:PUNPM」的討論。

這個更豐富的可見性概念確實給了我們其他改寫前面例子的方式；我們不必在 `c` 內定義 `fn semisecret` 來存取 `J`，也可以將 `J` 公開給 `mod b`，然後在那裡放置 `fn semisecret`，如下所示：

```rust
pub mod a {
    [...]
    mod b {
        use self::c::J;
        pub(a) fn semisecret(x: i32) -> i32  { x + J }
        mod c {
            pub(b) const J: i32 = 4;
        }
    }
}
```

（本 RFC 對上述兩種結構哪種「更好」不持立場；這樣的玩具範例並不足以判斷。）

### Restrictions
[restrictions]: #restrictions

讓我們討論限制的實際含義。

一些基本定義：項目就是 Rust 參考手冊中所定義的：crate 的一個組成部分，在 crate 的模組樹中位於固定的路徑（可能位於「最外層」的匿名模組）。

每個項目都可以被視為有一些隱藏的實作組件和一個公開的外部 API。

例如，在 `pub fn foo(x: Input) -> Output { Body }` 中，`foo` 的外部面包含 `Input` 和 `Output`，而 `Body` 是隱藏的。

既有的可見性規則（在本 RFC 之前和之後）試圖強制執行兩件事：(1.) 當項目參照一個路徑時，該路徑上的所有名稱都需要在參照上下文中可見（就可見性而言），以及 (2.) 私有項目不應在公開 API 的外部面中被公開。

 * 我刻意使用「外部面」（surface）而非「簽章」（signature），因為我認為「簽章」這個詞太寬泛，無法準確描述 rustc 目前的語義。詳見我最近的 [Surface 部落格文章][Surface blog post]。

[Surface blog post]: http://blog.pnkfx.org/blog/2015/12/19/signatures-and-surfaces-thoughts-on-privacy-versus-dependency/

本 RFC 擴展了上述 (2.) 的範圍，使規則現在變為：

 1. 當項目參照一個路徑（在其實作或簽章中）時，該路徑上的所有名稱必須在參照上下文中可見。

 2. 被限制在範圍 R 的項目，不應在可以自行匯出到 R 以外的名稱或項目的外部 API 中被公開。（可見性現在是這個更一般概念的特殊情況。）

    為了方便起見，允許宣告一個欄位（或固有方法），其限制範圍嚴格大於其 `self` 的限制範圍。請參見 [examples][parts-more-public-than-whole] 中的討論。

原則上，驗證 (1.) 可以透過既有的可見性程式碼完成。（不過，透過將每個名稱映射到其關聯的限制來完成也是有道理的；我認為這不會改變結果，但可能使檢查程式碼更簡單。不過我對目前可見性檢查程式碼的狀態並不精通。）

驗證 (2.) 需要遍歷每個項目的外部 API，並將每個參照的限制與項目本身的限制進行比較。

### Trait methods

目前，trait 的關聯項目語法不帶有 `pub` 修飾符。

在嘗試應用本 RFC 的術語時會出現一個問題：trait 的關聯項目是否隱式地為 `pub`，即它們是無限制的？

簡單的回答是：不，關聯項目不是隱式 `pub` 的；至少在一般情況下不是。（今天它們在一般情況下也不是隱式 `pub` 的，如 [RFC 136][when public (RFC 136)] 中所討論的。）（如果它們是隱式 `pub`，事情會變得很困難；在附錄的[附錄][associated items digression]中有進一步討論。）

[when public (RFC 136)]: https://github.com/rust-lang/rfcs/blob/master/text/0136-no-privates-in-public.md#when-is-an-item-public

然而，由於本 RFC 正在引入多種 `pub`，我們應該討論關聯項目的 `pub` 性質是什麼。

 * 在分析 trait 定義時，關聯項目應被視為繼承其定義 trait 的 `pub` 性（如果有的話）。

   我們希望確保以下程式碼繼續有效：

   ```rust
   mod a {
       struct S(String);
       trait Trait {
           fn make_s(&self) -> S; // referencing `S` is ok, b/c `Trait` is not `pub`
       }
   }
   ```

   在本 RFC 下，我們現在也允許：

   ```rust
   mod a {
       struct S(String);
       mod b {
           pub(a) trait Trait {
               fn mk_s(&self) -> ::a::S;
               // referencing `::a::S` is ok, b/c `Trait` is restricted to `::a`
           }
       }
       use self::b::Trait;
   }
   ```

   注意，在目前穩定的 Rust 中，在 `mod b` 內宣告後者 trait 為非 `pub` 是一個錯誤（因為 `use self::b::Trait` 會參照一個私有項目），而在 Rust nightly 版本中，宣告為 `pub trait Trait { ... }` 會產生警告。

   本 RFC 的目的是給使用者一種合理的方式，在 `b` 中宣告這樣的 trait，同時不允許它們在 `a` 之外被公開。

 * 在分析 `impl Trait for Type` 時，`Trait` 和 `Type` 可能被指派了不同的限制。然而，由於 `Trait` 和 `Type` 都必須在 `impl` 所在模組的上下文中可見，這兩個限制之間應存在子樹關係；換句話說，一個限制應該小於（或等於）另一個。

   因此，在分析 impl 中關聯項目的右手邊時，只需使用兩個限制中的最小值。

   注意：我採用此規則主要是試圖與 [RFC 136][when public (RFC 136)] 保持一致。我歡迎討論這條規則是否真的如此措辭有意義。

### More examples!
[examples]: #more-examples

這些範例旨在稍微探索語法。它們*並非*旨在為此功能提供動機（即我並不聲稱此功能使這段程式碼更簡潔或更易於推理）。

#### Impl item example
[impl item example]: #impl-item-example

```rust
pub struct S(i32);

mod a {
    pub fn call_foo(s: &super::S) { s.foo(); }

    mod b {
        fn some_method_private_to_b() {
            println!("inside some_method_private_to_b");
        }

        impl super::super::S {
            pub(a) fn foo(&self) {
                some_method_private_to_b();
                println!("only callable within `a`: {}", self.0);
            }
        }
    }
}

fn rejected(s: &S) {
    s.foo(); //~ ERROR: `S::foo` not visible outside of module `a`
}
```

（您可能想知道：「我們能把那個 `impl S` 移到頂層，移出 `mod a` 嗎？」嗯……請參見[未解決問題][def-outside-restriction]中的討論。）

#### Restricting fields example
[restricting fields example]: #restricting-fields-example

```rust
mod a {
    #[derive(Default)]
    struct Priv(i32);

    pub mod b {
        use a::Priv as Priv_a;

        #[derive(Default)]
        pub struct F {
            pub    x: i32,
                   y: Priv_a,
            pub(a) z: Priv_a,
        }

        #[derive(Default)]
        pub struct G(pub i32, Priv_a, pub(a) Priv_a);

        // ... accesses to F.{x,y,z} ...
        // ... accesses to G.{0,1,2} ...
    }
    // ... accesses to F.{x,z} ...
    // ... accesses to G.{0,2} ...
}

mod k {
    use a::b::{F, G};
    // ... accesses to F and F.x ...
    // ... accesses to G and G.0 ...
}
```


#### Fields and inherent methods more public than self
[parts-more-public-than-whole]: #fields-and-inherent-methods-more-public-than-self

在今天的 Rust 中，可以寫出：

```rust
mod a { struct X { pub y: i32, } }
```

本 RFC 設計為允許欄位和固有方法擁有比其 `self` 更大的限制範圍。這樣做既是為了避免破壞上面的程式碼，也是因為強制要求寫成以下形式會很惱人：

```rust
mod a { struct X { pub(a) y: i32, } }
```

（本 RFC 並非試圖解決 [Rust Issue 30079][30079] 之類的問題；處理該 issue 的決定可以與本 RFC 正交地處理，在我看來。）

[30079]: https://github.com/rust-lang/rust/issues/30079


因此，在本 RFC 下，以下程式碼是合法的：

```rust
mod a {
    pub use self::b::stuff_with_x;
    mod b {
        struct X { pub y: i32, pub(a) z: i32 }
        mod c {
            impl super::X {
                pub(c) fn only_in_c(&mut self) { self.y += 1; }

                pub fn callanywhere(&mut self) {
                    self.only_in_c();
                    println!("X.y is now: {}", self.y);
                }
            }
        }
        pub fn stuff_with_x() {
            let mut x = X { y: 10, z: 20};
            x.callanywhere();
        }
    }
}
```

特別是：

 * 欄位 `y` 和 `z` 以及固有方法 `fn callanywhere` 比 `X` 更公開是可以接受的。

   （宣告某個東西為 `pub` 並不意味著從任意上下文中都能實際*到達*它。這種存取是否可能取決於許多因素，包括但不限於附加的限制，以及關於 [issue 30079][30079] 等問題的未來決策。）

 * 我們可以將固有方法 `fn only_in_c` 限制在 `X` 本身可見的模組樹的子樹中。

#### Re-exports

以下是使用新功能的 `pub use` 重新匯出範例，包含正確和無效的擴展形式使用情況。

```rust
mod a {
    mod b {
        pub(a) struct X { pub y: i32, pub(a) z: i32 } // restricted to `mod a` tree
        mod c {
            pub mod d {
                pub(super) use a::b::X as P; // ok: a::b::c is submodule of `a`
            }

            fn swap_ok(x: d::P) -> d::P { // ok: `P` accessible here
                X { z: x.y, y: x.z }
            }
        }

        fn swap_bad(x: c::d::P) -> c::d::P { //~ ERROR: `c::d::P` not visible outside `a::b::c`
            X { z: x.y, y: x.z }
        }

        mod bad {
            pub use super::X; //~ ERROR: `X` cannot be reexported outside of `a`
        }
    }

    fn swap_ok2(x: X) -> X { // ok: `X` accessible from `mod a`.
        X { z: x.y, y: x.z }
    }
}
```

#### Crate restricted visibility

以下是如何使用 `pub(crate) item` 形式的具體說明（這與 Java 的預設「套件可見性」相當類似）。

Crate `c1`：

```rust
pub mod a {
    struct Priv(i32);

    pub(crate) struct R { pub y: i32, z: Priv } // ok: field allowed to be more public
    pub        struct S { pub y: i32, z: Priv }

    pub fn to_r_bad(s: S) -> R { ... } //~ ERROR: `R` restricted solely to this crate

    pub(crate) fn to_r(s: S) -> R { R { y: s.y, z: s.z } } // ok: restricted to crate
}

use a::{R, S}; // ok: `a::R` and `a::S` are both visible

pub use a::R as ReexportAttempt; //~ ERROR: `a::R` restricted solely to this crate
```

Crate `c2`：

```rust
extern crate c1;

use c1::a::S; // ok: `S` is unrestricted

use c1::a::R; //~ ERROR: `c1::a::R` not visible outside of its crate
```

### Precedent

當我開始研究這個問題時，我不確定這種對特定模組子樹進行有限存取的形式是否有先例；我能想到的最接近的例子是 C++ 的 `friend` 修飾符（但 `friend` 比此處提議的更加隨意和自由。）

#### Scala

後來有人指出，Scala 有限定範圍的存取修飾符 `protected[Y]` 和 `private[Y]`，指定存取權限最多到 `Y`（其中 `Y` 可以是套件、類別或單例物件）。

本 RFC 所提議的功能在意圖上似乎與 Scala 的限定範圍存取修飾符類似。

話雖如此，我承認不清楚 Scala 在 `Y` 是套件時（這是我們目的最主要的類比）對 `protected[Y]` 和 `private[Y]` 的區別（如果有的話），或者它們只是作為同義詞提供以便利使用。

（我可以想像在 Scala 中 `Y` 是類別時有某種假設的區別，但我的線上瀏覽沒有提供關於實際區別的見解。）

即使 Scala 在這兩種形式之間存在某種區別，我懷疑 Rust 在其 `pub(restricted)` 中不需要類似的區別。

## Drawbacks
[drawbacks]: #drawbacks

顯然，`pub(restriction) item` 使語言的外部語法變得更複雜。

 * 然而，我對這個缺點的反駁是：此功能實際上*簡化*了開發者的心智模型。透過 `pub(restriction)` 直接編碼項目的預期可見性，比透過嵌套 `mod` 和 `pub use` 陳述式的組合來找出正確的做法更容易。同樣地，閱讀也更容易。

開發者可能會濫用這種形式，使存取其他模組的內部變得困難。

 * 這是真的，但我認為這無關緊要。

   此變更的影響僅限於 crate *內部*項目的可見性。跨 crate 存取的規則不會改變。

   從跨 crate 開發的角度來看，本 RFC 什麼都沒有改變，除了它可能導致某些 crate 作者將一些之前因語言限制而被迫公開的東西不再設為通用 `pub`。我認為在這種情況下，那些 crate 作者可能一直打算讓這些項目是非 `pub` 的，只是語言限制迫使他們這樣做。

   至於 crate 內部的存取：我的預期是，一個 crate 通常由一個開發團隊製作，他們可以商定想要的相互可見性以及隨時間演變的方式。此功能可能在某種程度上影響他們的工作流程，但他們可以根據自己的內部政策選擇使用或不使用。


## Alternatives
[alternatives]: #alternatives

### Do not extend the language!

 * 修改可見性規則，讓可見性分析更「智慧」（例如全域可達性分析）

   這種方法的主要問題是我們嘗試過，結果不好：實作有錯誤，使用者可見的錯誤訊息難以理解。

   請參見團隊討論 [public items amendment][] 時的討論。

[public items amendment]: https://github.com/rust-lang/meeting-minutes/blob/master/weekly-meetings/2014-09-16.md#rfc-public-items

 * 在不擴展語言的情況下「修復」可見性的心智模型（如有必要）。

   這個替代方案基本上是說：「我們現有的系統是好的；所有問題都是由實作中的錯誤造成的」

   我對這個回應感到同情。然而，我認為它站不住腳。有些使用者希望能夠定義在模組外部公開但仍然限制可被參照範圍的項目，如 [motivation][] 章節所討論的，我不認為當前模型可以被「修復」以支援這個用例，至少不能在不添加某種全域可達性分析的情況下（如上一條所討論的）。

此外，這兩種替代方案都沒有解決 [motivation][] 章節所提出的主要論點：在不沿模組樹向後追蹤其所有重新匯出的情況下，無法確切知道一個 `pub` 項目有多「公開」。

### Curb your ambitions!

 * 與其加入對任意模組子樹的限制支援，不如將功能縮減到只有 `pub(crate) item`，這樣可選擇「模組私有」（不加修飾符）、「通用可見」（加 `pub`）或「僅對目前 crate 可見」（加 `pub(crate)`）。

   這在某種程度上類似於 Java 相對粗粒度的可見性規則，其中可選擇 `public`、`private`、`protected` 或未命名的「package」可見性。

   我非常支持保持實作簡單。然而，我們應該支援任意模組子樹的原因是，這樣做將使某些重構成為可能。即，如果我決定將一個或多個 crate `A1`、`A2`... 內聯到客戶端 crate `C` 中（即將 `extern crate A1;` 替換為適當定義的 `mod A1 { ... }`），但我不想擔心這樣做是否會在未來更改時違反之前由 `pub(crate)` 強制執行的抽象邊界，那麼我相信允許 `pub(path)` 將使機械工具能夠執行內聯重構，根據需要將每個 `pub(crate)` 改寫為 `pub(A1)`。

### Be more ambitious!

此功能可以以各種方式擴展。

例如：

 * 如 RFC 評論串中所提到的，可以在限制規格中允許多個路徑：`pub(path1, path2, path3)`。

   這樣做或好或壞地，會開始看起來很像 C++ 的 `friend` 宣告。

 * 同樣在 RFC 評論串中提到，`pub(restricted)` 形式沒有限制規格代表整個宇宙的變體。換句話說，目前沒有辦法透過 `pub(restricted) item` 達到與 `pub item` 相同的效果；您無法說 `pub(universe) item`（即使我在本 RFC 其他地方以半開玩笑的方式這樣稱呼它）。

   RFC 評論串中已提出了一些支援此功能的未來語法，例如 `pub(::)`。但本 RFC 將加入此類擴展的實際選擇（以及使用什麼語法）留待未來的修訂。

## Unresolved questions
[unresolved]: #unresolved-questions

### Can definition site fall outside restriction?
[def-outside-restriction]: #can-definition-site-fall-outside-restriction

例如，以下做法是否非法：

```rust
mod a {
  mod child { }
  mod b { pub(super::child) const J: i32 = 3; }
}
```

或者這只是意味著 `J` 儘管定義在 `mod b` 中，本身在 `mod b` 中並不可存取？

pnkfelix 個人傾向於將此類事情設為非法，主要是因為他覺得這完全不直觀，但有興趣聽取反對意見。

### Implicit Restriction Satisfaction (IRS:PUNPM)

如果重新匯出發生在非 `pub` 模組中，我們能否將其視為隱式滿足了被重新匯出項目所施加的 `super` 限制？

特別是，[revised example][revised] 包含：

```rust
// Intent: `a` exports `I` and `foo`, but nothing else.
pub mod a {
    [...]
    mod b {
        pub(a) use self::c::semisecret;
        mod c { pub(a) fn semisecret(x: i32) -> i32  { x + J } }
    }
}
```

然而，由於 `b` 是非 `pub` 的，其 `pub` 項目和重新匯出僅能透過其模組父層級的子層級存取（即 `mod a`），只要沒有任何實體試圖將它們重新匯出到更廣的範圍。

換句話說，從某種意義上說，`mod b { pub use item; }` *可以*隱式滿足 `item` 所施加的 `super` 限制（如果我們選擇允許這樣做的話）。

注意：如果是 `pub mod b` 或 `pub(restrict) mod b`，上述推理就不成立。因此，此討論僅限於從非 `pub` 模組進行重新匯出。

如果我們不允許從非 `pub` 模組的 `pub use` 重新匯出存在這種隱式限制滿足（IRS:PUNPM），則：

```rust
pub mod a {
    [...]
    mod b {
        pub use self::c::semisecret;
        mod c { pub(a) fn semisecret(x: i32) -> i32  { x + J } }
    }
}
```

將被拒絕，並且需要寫成：

```rust
        pub(super) use self::c::semisecret;
```

或

```rust
        pub(a) use self::c::semisecret;
```


（補充說明：我*並非*說在 IRS:PUNPM 下，`pub use item` 和 `pub(super) use item` 這兩種形式即使在非 pub 模組如 `mod b` 的上下文中也會被視為同義詞。特別是，`pub(super) use item` 可能對重新匯出的名稱施加了一個不屬於其原始定義的新限制。）

### Interaction with Globs

Glob 重新匯出目前只重新匯出 `pub`（即 `pub(universe)` 的）項目。

對於 `pub(restricted)` 項目，glob 重新匯出應該如何處理？

以下是 petrochenkov 在評論串中指出的說明範例：

```rust
mod m {
    /*priv*/ pub(m) struct S1;
    pub(super) S2;
    pub(foo::bar) S3;
    pub S4;

    mod n {

        // What is reexported here?
        // Just `S4`?
        // Anything in `m` visible
        //  to `n` (which is not consistent with the current treatment of
        `pub` by globs).

        pub use m::*;
    }
}

// What is reexported here?
pub use m::*;
pub(baz::qux) use m::*;
```

這仍然是一個未解決的問題，但我個人的傾向，至少對於初始實作，是讓 glob 只匯入純粹的 `pub` 項目；不包括非 `pub` 項目，也不包括 `pub(restricted)` 項目。

在我們獲得更多使用 `pub(restricted)` 的經驗之後（也許在未來的 RFC 中進行其他更改），我們將處於更好的位置來評估此處應該怎麼做。


## Appendices

### Associated Items Digression
[associated items digression]: #associated-items-digression

如果關聯項目是隱式 `pub` 的，即它們是無限制的，那麼這將與本 RFC 所施加的規則發生衝突：非 `pub` trait 的外部 API 由其關聯項目組成，因此如果所有關聯項目都是隱式 `pub` 且無限制的，那麼以下程式碼將被拒絕：

```rust
mod a {
    struct S(String);
    trait Trait {
        fn mk_s(&self) -> S; // is this implicitly `pub` and unrestricted?
    }
    impl Trait for () { fn mk_s(&self) -> S { S(format!("():()")) } }
    impl Trait for i32 { fn mk_s(&self) -> S { S(format!("{}:i32", self)) } }
    pub fn foo(x:i32) -> String { format!("silly{}{}", ().mk_s().0, x.mk_s().0) }
}
```

如果關聯項目是隱式 `pub` 且無限制的，那麼在本 RFC 規則的直接解讀下，上面的程式碼將被拒絕（因為 `fn make_s` 是隱式無限制的，但 `fn make_s` 的外部面參照了 `S`，一個非 `pub` 項目）。這將是向後不相容的（而且確實非常不方便）。

因此，明確地說，本 RFC 並*不*建議關聯項目是隱式 `pub` 且無限制的。
