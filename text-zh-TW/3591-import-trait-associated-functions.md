> 本文為 [RFC 3591](https://rust-lang.github.io/rfcs/3591-import-trait-associated-functions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `import-trait-associated-functions`
- Start Date: 2024-03-19
- RFC PR: [rust-lang/rfcs#3591](https://github.com/rust-lang/rfcs/pull/3591)
- Rust Issue: [rust-lang/rust#134691](https://github.com/rust-lang/rust/issues/134691)

## 摘要
[summary]: #summary

允許從特徵中匯入關聯函式和常數，並像使用一般項目一樣使用它們。

## 動機
[motivation]: #motivation

長久以來，人們一直希望能縮短存取某些關聯函式所需的重複寫法，例如 `Default::default`。像 [Bevy](https://github.com/bevyengine/bevy/blob/7c7d1e8a6442a4258896b6c605beb1bf50399396/crates/bevy_utils/src/default.rs#L27) 這樣的程式碼庫提供了包裝函式來縮短此呼叫，而先前一個已被拒絕的 [RFC](https://github.com/rust-lang/rust/pull/73001) 旨在將此函式作為標準函式庫的一部分提供。該 RFC 被拒絕，並附注說明希望有一種更通用的能力來匯入任何特徵的關聯函式。

此外，如果你引入像 [num_traits](https://docs.rs/num-traits/latest/num_traits/) 這樣的 crate，那麼此功能將允許使用數學中更常見的 `sin(x)` 語法來存取數值函式（例如 `sin`）。更廣泛地說，它將使對特徵關聯函式的呼叫更簡短，而無需撰寫包裝函式。

同樣地，關聯常數的行為很像常數函式，也可以被匯入以便更容易存取。

## 教學級說明
[guide-level-explanation]: #guide-level-explanation

從特徵匯入關聯函式與從任何模組匯入函式相同：
```rust
use Default::default;
```

完成此操作後，該函式就像任何其他一般函式一樣在你目前的作用域中可用。

```rust
struct S {
    a: HashMap<i32, i32>,
}

impl S {
    fn new() -> S {
        S {
            a: default()
        }
    }
}
```

你也可以將此用於特徵方法（即接受 `self` 引數的關聯函式）：

```rust
use num_traits::float::Float::{sin, cos}

fn eulers_formula(theta: f64) -> (f64, f64) {
    (cos(theta), sin(theta))
}
```

從特徵匯入關聯函式並不會匯入該特徵。如果你想對特徵呼叫 `self` 方法或 `impl` 它，那麼你可以在單一匯入陳述式中同時匯入特徵及其關聯函式：

```rust
mod a {
    trait A {
        fn new() -> Self;
        fn do_something(&self);
    }
}

mod b {
    use super::a::A::{self, new}

    struct B();

    impl A for B {
        fn new() -> Self {
            B()
        }

        fn do_something(&self) {
        }
    }

    fn f() {
        let b: B = new();
        b.do_something();
    }
}
```

關聯函式在匯入時也可以使用常見的 `as` 語法重新命名：
```rust
use Default::default as gimme

struct S {
    a: HashMap<i32, i32>,
}

impl S {
    fn new() -> S {
        S {
            a: gimme()
        }
    }
}
```

你不能從子特徵匯入父特徵的關聯函式：

```rust
use num_traits::float::Float::zero; // Error: try `use num_traits::identities::Zero::zero` instead.

fn main() {
    let x : f64 = zero();
    println!("{}",x);
}
```

匯入關聯常數也是允許的：
```rust
mod m {
    trait MyNumTrait {
        const ZERO: Self;
        const ONE: Self;
    }

    // Impl for every numeric type...
}

use m::MyNumTrait::ZERO;

fn f() -> u32 {
    ZERO
}
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

當

```rust
use Trait::item as m;
```
出現時，一個新的項目 `m` 會在目前模組的值命名空間中變得可用。任何使用此項目的嘗試都會被視為使用明確限定的關聯項目。`item` 必須是關聯函式或關聯常數。與往常一樣，`as` 限定符是可選的，在這種情況下新項目的名稱與特徵中關聯項目的名稱相同。換句話說，範例：

```rust
use Default::default;

struct S {
    a: HashMap<i32, i32>,
}

impl S {
    fn new() -> S {
        S {
            a: default()
        }
    }
}
```
脫糖後為：
```rust
struct S {
    a: HashMap<i32, i32>,
}

impl S {
    fn new() -> S {
        S {
            a: Default::default()
        }
    }
}
```
而呼叫
```rust
use Trait::func as m;
m(x, y, z);
```
脫糖後為：
```rust
Trait::func(x, y, z);
```

此外，語法
```rust
use Trait::{self, func};
```
是以下寫法的語法糖：
```rust
use some_module::Trait;
use some_module::Trait::func;
```

禁止匯入父特徵關聯函式的限制是此脫糖的結果，請參見 https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=51bef9ba69ce1fc20248e987bf106bd4 以取得當你嘗試透過子特徵呼叫父特徵關聯函式時所得到的錯誤範例。如果使用者嘗試匯入父函式，我們可能需要提供比這更好的錯誤訊息。

注意，特徵泛型由此脫糖透過型別推斷處理。如上所示，給定 `Trait<T>`，
```rust
use Trait::func as m;
m(x, y, z);
```
脫糖後為：
```rust
Trait::func(x, y, z);
```
當且僅當 `T` 和 `Self` 能從函式呼叫中推斷出來時，此程式碼才能編譯。例如，如果 `func` 是
```
fn func(self, b: T, c: i32) {}
```
那麼 `Trait<T>` 將被推斷為 `<typeof(x) as Trait<typeof(y)>>`。以這種方式呼叫函式時，`Trait` 上的泛型無法直接指定。若要以明確指定的型別呼叫函式，你必須使用常見的完全限定語法。

## 缺點
[drawbacks]: #drawbacks

呼叫 `default` 不如呼叫 `Default::default` 或 `T::default` 明確，對於任何其他特徵也是如此。部分使用者可能認為這種缺乏明確性是不良的程式碼風格。

進一步說明，[書籍](https://doc.rust-lang.org/book/ch07-04-bringing-paths-into-scope-with-the-use-keyword.html#creating-idiomatic-use-paths) 目前建議函式應使用其父模組的名稱來呼叫：
> 雖然列表 7-11 和 7-13 都完成了相同的任務，但列表 7-11 是使用 use 將函式帶入作用域的慣用方式。使用 use 將函式的父模組帶入作用域意味著我們在呼叫函式時必須指定父模組。在呼叫函式時指定父模組可以清楚表明該函式不是本地定義的，同時仍然最大限度地減少完整路徑的重複。

當讀者腦海中存在歧義的可能性時，此建議最為合理。例如，像 `sin` 這樣的函式不太可能引起歧義，因為該名稱只有一個數學函式。如果程式碼庫可能使用 `sin` 的多種不同實作，那麼要求明確指定你要使用的那個就更有意義了。類似的考量也適用於像 `Default::default` 這樣的特徵，或更一般地適用於像 `Frobnicator::frobnicate` 這樣的情況。

由於這種情境敏感性，我們應該允許開發人員自行選擇何時對其程式碼庫移除額外的情境說明是合理的。

在本 RFC 的審查期間提到的另一個缺點是，這為名稱解析規則增加了更多複雜性。在實作方面，我被確保此功能在 rustc 中很容易實作。從使用者的角度來看，函式名稱的名稱查找規則與查找任何其他函式名稱所使用的規則完全相同。用於解析 `impl` 的查找規則也與用於非完全限定特徵函式呼叫的規則完全相同。這裡並沒有根本上新的查找方式，只是對現有查找規則的重新組合。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為什麼此設計在可能的設計空間中是最好的？

此設計是極簡主義的，它不添加任何額外語法，而是提供現有語法的自然延伸，以支援一個經常被請求的功能。使用者很可能已經期望此功能以這種確切的語法存在於 Rust 中，並對其不存在感到驚訝。

### 考慮了哪些其他設計，以及不選擇它們的理由是什麼？

在 [Zulip](https://rust-lang.zulipchat.com/#narrow/stream/213817-t-lang/topic/Writing.20an.20RFC.20for.20.60use.20Default.3A.3Adefault.60/near/427795694) 中，曾就 `use Trait::func` 是否應將 `Trait` 帶入作用域進行討論。有三種可能性：

1. 不帶入 - 這可能出乎意料，但也許不會
2. 帶入 - 那麼 `value.other_func_from_the_same_trait()` 也將有效，這也可能出乎意料
3. 帶入，但僅針對 `func` - 這對語言來說是新事物（需要對作用域中的特徵進行更細粒度的追蹤）

選項 1 是此處所提議的。它具有最簡單的語義，我相信它最能符合使用者匯入關聯函式時的意圖；希望的是讓該函式像一般函式一樣可用。此外，它比其他兩個選項更具極簡主義，因為你只需同時匯入特徵就能達到選項 2 的效果。選項 3 似乎是增加複雜性卻幾乎沒有附加價值。

我們考慮過允許 `use Trait::parent_method`，但決定不這樣做，因為你總是可以明確地從父特徵匯入。

### 不這樣做的影響是什麼？

語言使用者繼續建立輔助函式，以使用一般函式語法存取關聯項目。更具體地說，每個這樣的實例在使用一般 Rust 格式時至少需要三行，對應於以下範例：
```rust
fn my_trait_func<T: MyTrait>(args) -> ret {
    MyTrait::my_trait_func(args)
}
```
這樣的程式碼是樣板程式碼，對任何人反覆撰寫都毫無益處。

### 如果這是一個語言提案，是否可以在函式庫或巨集中完成？提議的變更是否使 Rust 程式碼更容易或更難閱讀、理解和維護？

函式庫解決方案已被拒絕。此方案以更通用的方式解決了與函式庫解決方案相同的問題，每當我們想要對特徵函式名稱進行簡寫存取時，不需要添加新的函式庫函式。

## 先前技術
[prior-art]: #prior-art

如 [動機][motivation] 中所述，有一個被拒絕的 [RFC](https://github.com/rust-lang/rust/pull/73001)，旨在添加函式 `std::default::default` 以減少呼叫 `Default::default` 的重複性。此 RFC 被拒絕，並希望看到類似本 RFC 所提議的東西來取代它。

[這個 issue](https://github.com/rust-lang/rfcs/issues/1995) 也列出了此功能的一些更多動機。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 以脫糖方式說明此功能是否足以提供所需的語義？

## 未來可能性
[future-possibilities]: #future-possibilities

本 RFC 不提議能夠匯入 `Type::method` 的能力，其中 `method` 包含在 `impl` 區塊中。這樣的功能將是此工作的自然延伸，並能在不需要 [num_traits](https://docs.rs/num-traits/latest/num_traits/) crate 的情況下實現 [動機][motivation] 中討論的數值功能。本 RFC 不提議此功能，因為初步調查顯示在今日的 rustc 中[難以](https://rust-lang.zulipchat.com/#narrow/stream/213817-t-lang/topic/Writing.20an.20RFC.20for.20.60use.20Default.3A.3Adefault.60/near/427804375)實作。

如果我們添加一種相容性機制，在實作子特徵時無需單獨實作超特徵就能實作超特徵方法（使得可以從特徵中提取新的超特徵而不破壞相容性），我們也需要解除透過子特徵使用超特徵方法的限制。
