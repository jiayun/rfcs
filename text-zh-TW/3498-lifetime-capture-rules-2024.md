> 本文為 [RFC 3498](https://rust-lang.github.io/rfcs/3498-lifetime-capture-rules-2024.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`lifetime_capture_rules_2024`
- 開始日期：2023-07-26
- RFC PR：[rust-lang/rfcs#3498](https://github.com/rust-lang/rfcs/pull/3498)
- 追蹤 Issue：[rust-lang/rust#117587](https://github.com/rust-lang/rust/issues/117587)
- 倡議：[`impl Trait` 倡議](https://github.com/rust-lang/impl-trait-initiative)

## 摘要

在 Rust 2024 及後續版本中，回傳位置 `impl Trait`（RPIT）不透明型別將自動捕獲所有作用域內的型別*及*生命週期參數。為此做準備，在較早版本中引入的新的類 RPIT `impl Trait` 功能也將自動捕獲所有作用域內的型別及生命週期參數。

## 背景

Rust 2021 及更早版本中，關於在回傳位置 `impl Trait`（RPIT）不透明型別中捕獲生命週期的規則是不一致、不符合人體工學且對使用者沒有幫助的。在常見場景中，要做正確的事需要一個不太為人所知且其目的通常不被理解的*技巧*。

隨著我們展望 2024 版本，並朝著穩定化型別別名 `impl Trait`（TAIT）、關聯型別位置 `impl Trait`（ATPIT）、trait 中回傳位置 `impl Trait`（RPITIT）以及 trait 中的 `async fn`（AFIT）等功能邁進，我們必須對 Rust 中生命週期應如何被捕獲做出明確的願景。

我們希望即將穩定化的功能在捕獲生命週期時，彼此之間保持一致，並且與我們希望 Rust 未來運作和發展的方式一致。

本 RFC 指定了一個達成此目標的[解決方案][solution]。但首先，我們將更詳細地描述問題。本節的描述和範例使用 Rust 2021 的語意。

### 捕獲生命週期

在回傳位置 `impl Trait`（RPIT）和 `async fn` 中，**不透明型別**是一種只能根據其指定的 trait bound（以及其隱藏型別「洩漏」的 auto trait bound）來使用的型別。**隱藏型別**是隱藏在不透明型別背後的實際具體型別。

隱藏型別只有在對應的不透明型別*「捕獲」*了那些生命週期參數時，才被允許命名這些生命週期參數。例如：[^ref-captures-trait-ltps]

```rust
// Returns: `impl Future<Output = ()> + Captures<&'a ()>`
async fn foo<'a>(x: &'a ()) { _ = (x,); }
```

在上面的範例中，我們會說生命週期參數 `'a` 已被捕獲在回傳的不透明型別中。

對於*未*指定 outlives bound（例如 `+ 'other`）的不透明型別，當呼叫端收到該不透明型別的值並想要證明它比某個生命週期活得更久時，呼叫端必須證明不透明型別的所有已捕獲生命週期組成部分都比該生命週期活得更久。已捕獲的生命週期組成部分是已捕獲型別參數中包含的生命週期集合以及已捕獲生命週期參數所代表的生命週期。

對於*有*指定 outlives bound（例如 `+ 'other`）的不透明型別，當呼叫端收到該不透明型別的值並想要證明它比某個生命週期活得更久時，只需證明在不透明型別 bound 中指定的生命週期參數所替換的生命週期，在傳遞考慮所有已知生命週期 bound 之後，比另一個生命週期活得更久即可。對於這樣的不透明型別，*被呼叫端*必須證明隱藏型別中使用的所有生命週期和型別參數都比指定的 bound 活得更久。

更多範例和進一步說明請參見[附錄 H][Appendix H]。

[^ref-captures-trait-ltps]: 關於 `Captures` 的定義，請參閱[「`Captures` 技巧」](#captures-技巧)。

### 在型別參數中捕獲生命週期

在回傳位置 `impl Trait`（RPIT）和 `async fn` 中，所有作用域內型別參數中包含的生命週期都會被捕獲到不透明型別中。例如：[^ref-captures-trait-tps]

```rust
// Returns: `impl Future<Output = ()> + Captures<T>`
async fn foo<T>(x: T) { _ = (x,); }

fn bar<'a>(x: &'a ()) {
    let y = foo(x);
    //  ^^^^^^^^^^^
    //  ^ Captures 'a.
}
```

在上面的範例中，我們會說 `foo` 捕獲了型別參數 `T`，或者說它「捕獲了型別參數 `T` 中包含的所有生命週期組成部分」。因此，對 `foo` 的呼叫在其回傳的不透明型別中捕獲了生命週期 `'a`。

[^ref-captures-trait-tps]: 關於 `Captures` 的定義，請參閱[「`Captures` 技巧」](#captures-技巧)。注意在此範例中，`Captures` 技巧並非必要，但為了說明目的而明確標注。

#### `async fn` 的行為

如同我們在上面的範例中所見，`async` 函式會自動在其回傳的不透明型別中捕獲所有作用域內的型別和生命週期參數。

這與 Rust 2021 及更早版本中回傳位置 `impl Trait`（RPIT）的規則不同，後者要求生命週期參數（但不是型別參數）必須寫在 bound 中才能被捕獲。如同我們在下面將看到的，RPIT 要求使用者使用 `Captures` 技巧來獲得正確的行為。

這種不一致性在從 `async fn` 去糖為 RPIT 時對使用者是可見的。由於這是使用者經常做的事情，使用者在 Rust 2021 中必須意識到這種複雜性。

例如，給定這個 `async fn`：

```rust
async fn foo<'a, T>(x: &'a (), y: T) {
    _ = (x, y);
}
```

要正確地將其去糖為 RPIT，我們必須寫：

```rust
use core::future::Future;

trait Captures<U> {}
impl<T: ?Sized, U> Captures<U> for T {}

fn foo<'a, T>(x: &'a (), y: T)
-> impl Future<Output = ()> + Captures<&'a ()> {
//                            ^^^^^^^^^^^^^^^^
//                            ^ Capture of lifetime.
    async move { _ = (x, y); }
}
```

（如同我們將在下面討論的，其他看似更簡單的去糖方式是不正確的。）

鑑於 `async fn` 會在其回傳的不透明型別中捕獲所有作用域內的型別和生命週期參數，我們可以想像，如果它先出現的話，RPIT 原本的生命週期捕獲規則可能也會這樣做。

#### `async fn` 在外層 impl 中的生命週期行為

來自外層 impl 的作用域內生命週期也會被 `async fn` 自動捕獲。例如：

```rust
struct Foo<'a>(&'a ());
impl<'a> Foo<'a> {
    async fn foo(x: &'a ()) { _ = (x,); }
    //       ^^^^^^^^^^^^^^
    //       ^ The lifetime `'a` is automatically
    //       captured in the opaque return type.
}
```

請注意，無論生命週期是否出現在 `async fn` 的回傳型別中，也無論生命週期是否實際被用於隱藏型別中，它都會被捕獲在回傳的不透明型別中。

### 在 RPIT 中處理生命週期捕獲規則

為了讓借用檢查器能夠處理不透明型別，它必須知道捕獲了哪些生命週期（以及因此隱藏型別可能使用哪些生命週期），所以這些資訊必須能夠從簽名中推導出來，無論是明確寫出還是透過自動規則。

如同我們在先前的範例中所見，對於 RPIT（但不是 `async fn`），Rust 2021 的規則是不透明型別會自動捕獲型別參數中的生命週期，但只有當生命週期參數被提及在 bound 中時才會捕獲生命週期參數。

當某人想要捕獲一個尚未在 bound 中的生命週期參數時，該人必須使用我們接下來描述的技巧之一。

#### outlives 技巧

考慮這個範例：

```rust
// error[E0700]: hidden type captures lifetime
//               that does not appear in bounds
fn foo<'a>(x: &'a ()) -> impl Sized { x }
```

這在 Rust 2021 中無法編譯，因為 `'a` 生命週期未被提及在不透明型別的 bound 中。我們可以這樣來使其運作：

```rust
fn foo<'a>(x: &'a ()) -> impl Sized + 'a { x }
```

這被稱為「outlives 技巧」。但這在一般情況下實際上不是一個解決方案。考慮 `impl Sized + 'a` 的含義。我們回傳一個不透明型別並承諾它比任何生命週期 `'a` 活得更久。

這實際上不是我們想要承諾的。我們想要承諾不透明型別*捕獲*某個生命週期 `'a`，因此，為了使不透明型別比某個其他生命週期活得更久，`'a` 必須比該其他生命週期活得更久。如果我們能在 Rust 中表達一個生命週期必須比一個型別活得更久，我們會說 `'a` 生命週期必須比回傳的不透明型別活得更久。

也就是說，我們做出的承諾方向是反的。

在這個特定情況下它仍然能運作，僅因為回傳的不透明型別的生命週期*恰好等於*生命週期 `'a`。因為相等是對稱的，所以我們的承諾方向反了並不重要。

當有多個獨立的生命週期被捕獲時（包括型別參數中包含的生命週期），這個技巧就會失敗（參見[附錄 D][Appendix D] 了解相關範例）。此外，它會使使用者困惑，並使這些使用者更難建立一致的 Rust 生命週期 bound 心智模型。

#### `Captures` 技巧

在 Rust 2021 中表達生命週期參數捕獲的正確方式是使用 `Captures` 技巧。當必須捕獲多個獨立的生命週期（包括來自已捕獲型別參數的生命週期）時，它是唯一的選項。再次考慮我們的範例：

```rust
// error[E0700]: hidden type captures lifetime
//               that does not appear in bounds
fn foo<'a>(x: &'a ()) -> impl Sized { x }
```

我們可以使用 `Captures` 技巧來解決這個問題：[^captures-trait]

```rust
trait Captures<U> {}
impl<T: ?Sized, U> Captures<U> for T {}

fn foo<'a>(x: &'a ()) -> impl Sized + Captures<&'a ()> { x }
```

因為 `'a` 生命週期參數出現在不透明型別的 bound 中，Rust 2021 會在不透明型別中捕獲該生命週期參數並接受這段程式碼。

我們可以將這個技巧擴展到多個生命週期。例如：

```rust
fn foo<'a, 'b>(x: &'a (), y: &'b ()) -> impl Sized + Captures<(&'a (), &'b ())> {
    (x, y)
}
```

雖然這確實能運作，但 `Captures` 技巧笨拙、不廣為人知，而且其目的通常不被理解。

[^captures-trait]: 請注意，定義 `Captures` trait 有多種方式。在關於此技巧的大多數討論中，它被定義為如上所示。然而，在 Rust 編譯器內部，它目前被定義為 `trait Captures<'a> {}`。這些標記上的差異不影響本 RFC 中描述的語意。但請注意，`Captures<'a> + Captures<'b>` 與 `Captures<(&'a (), &'b ())>` 並不等價，因為生命週期不參與 Rust 中的 trait 選擇。要獲得等價的語意，需要定義 `trait Captures2<'a, 'b> {}`、`trait Captures3<'a, 'b, 'c> {}` 等。

### Rust 2021 中 RPIT 與型別參數的行為

Rust 2021 中捕獲不透明型別中生命週期參數的規則也與捕獲型別參數中生命週期組成部分的規則不一致。考慮：

```rust
fn foo<T>(x: T) -> impl Sized { x }
//                 ^^^^^^^^^^
//                 ^ Captures any lifetimes within `T`.

fn bar<'a>(x: &'a ()) -> impl Sized + 'a {
    foo(x) // Captures `'a`.
}
```

Rust 會自動在不透明型別中捕獲所有型別參數。這導致這些型別參數中的所有生命週期組成部分被自動捕獲。生命週期參數不以與已捕獲型別參數中包含的生命週期組成部分相同的方式運作，這可能令人驚訝。

### 過度捕獲

導致我們在不透明型別中捕獲所有泛型參數的規則可能會導致我們捕獲太多。這在 Rust 2021 中已經是一個問題。例如：

```rust
fn foo<T>(_: T) -> impl Sized {}
//                 ^^^^^^^^^^
//                 The returned opaque type captures `T`
//                 but the hidden type does not.

// error[E0515]: cannot return value referencing function parameter `x`.
fn bar(x: ()) -> impl Sized + 'static {
    foo(&x) // Captures local lifetime.
}
```

在 Rust 2021 中，型別參數中的生命週期會自動被捕獲到 RPIT 不透明型別中，而生命週期參數和型別參數中的生命週期都會自動被捕獲到 `async fn` 不透明型別中。額外將生命週期參數捕獲到 RPIT 不透明型別中可能會使這個問題稍微惡化。

這個問題有許多可能的解決方案。一個有吸引力的部分解決方案是更完整地實作 [RFC 1214][] 中指定的規則。這將允許不超過指定 bound 的型別和生命週期參數大致表現得好像它們沒有被不透明型別捕獲一樣。完整討論請參見[附錄 G][]。

另一個解決方案是添加語法來精確指定要捕獲哪些型別和生命週期參數。[附錄 F][] 中描述了一種此語法的提案。

型別別名 `impl Trait`（TAIT）是另一個解決方案。它有已被接受的 RFC（參見 [RFC 2515][]、[RFC 2071][]），已在 nightly Rust 中實作並積極維護，且有共識以某種形式將其穩定化。TAIT 的穩定化將允許所有目前被接受的程式碼繼續以完全相同的語意表達。關於 TAIT 如何用於精確控制型別和生命週期參數捕獲的更多細節，請參見[附錄 I][]。

本 RFC 中 2024 生命週期捕獲規則的穩定化取決於某個精確捕獲解決方案的穩定化，該方案將允許所有在 Rust 2021 下允許的程式碼在 Rust 2024 中表達，某些情況下需要語法變更。

[RFC 1214]: https://github.com/rust-lang/rfcs/blob/master/text/1214-projections-lifetimes-and-wf.md

### 問題摘要

總結來說，在 Rust 2021 中，RPIT 不透明型別的生命週期捕獲規則不符合人體工學且需要不明顯的技巧。捕獲生命週期參數的規則與捕獲型別參數中生命週期的規則不一致。RPIT 的規則與 `async fn` 的規則不一致，而這種不一致會在使用者需要在這兩種等價形式之間切換時暴露出來。

## 解決方案

[solution]: #solution

本節為規範性內容。

在 Rust 2024 及後續版本中，回傳位置 `impl Trait`（RPIT）不透明型別將自動捕獲所有作用域內的型別*及*生命週期參數。為此做準備，在較早版本中引入的新的類 RPIT `impl Trait` 功能也將自動捕獲所有作用域內的型別及生命週期參數。

### 在 2024 版本中將 `async fn` 規則套用於 RPIT

根據本 RFC，在 Rust 2024 版本中，RPIT 不透明型別將自動捕獲所有作用域內的生命週期參數，就像 `async fn` 在 Rust 2021 中所做的那樣，也像 RPIT 在 Rust 2021 中捕獲型別參數時所做的那樣。

這更新並取代了 [RFC 1522] 和 [RFC 1951] 中指定的行為。

[RFC 1522]: https://github.com/rust-lang/rfcs/blob/master/text/1522-conservative-impl-trait.md

[RFC 1951]: https://github.com/rust-lang/rfcs/blob/master/text/1951-expand-impl-trait.md

因此，以下範例將在 Rust 2024 中合法：

#### 從自由函式簽名中捕獲生命週期

```rust
fn foo<'a, T>(x: &'a T) -> impl Sized { x }
//                         ^^^^^^^^^^
//                         ^ Captures `'a` and `T`.
```

#### 從外層固有 impl 中捕獲生命週期

```rust
struct Foo<'a, T>(&'a T);
impl<'a, T> Foo<'a, T> {
    fn foo(self) -> impl Sized { self }
    //              ^^^^^^^^^^
    //              ^ Captures `'a` and `T`.
}
```

#### 從固有關聯函式簽名中捕獲生命週期

```rust
struct Foo<T>(T);
impl<T> Foo<T> {
    fn foo<'a>(x: &'a T) -> impl Sized { x }
    //                      ^^^^^^^^^^
    //                      ^ Captures `'a` and `T`.
}
```

#### 從固有方法簽名中捕獲生命週期

```rust
struct Foo<T>(T);
impl<T> Foo<T> {
    fn foo<'a>(&self, x: &'a ()) -> impl Sized { (self, x) }
    //                              ^^^^^^^^^^
    // Captures `'_`, `'a`, and `T`.^
}
```

#### 從 `for<..>` 繫結器中捕獲生命週期

一旦 Rust 支援巢狀不透明型別上的高階生命週期 bound（參見 [#104288][]），以下程式碼將變為合法：

```rust
trait Trait<'a> {
    type Assoc;
}

impl<'a, F: Fn(&'a ()) -> &'a ()> Trait<'a> for F {
    type Assoc = &'a ();
}

fn foo() -> impl for<'a> Trait<'a, Assoc = impl Sized> {
    //                                     ^^^^^^^^^^
    //                      Captures `'a`. ^
    fn f(x: &()) -> &() { x }
    f
}
```

也就是說，來自高階 trait bound（HRTBs）`for<..>` 繫結器的 `'a` 生命週期參數在 `impl Sized` 不透明型別的作用域內，因此根據本 RFC 的規則會被捕獲。

請注意，對高階生命週期 bound 的支援不是本 RFC 要求的，也不是穩定化本 RFC 中指定規則的阻擋項。

[#104288]: https://github.com/rust-lang/rust/issues/104288

### 過度捕獲

有時捕獲規則會導致不需要的型別和生命週期參數被捕獲。這在 Rust 2021 中發生，原因是 RPIT 捕獲所有作用域內型別參數中的生命週期的規則，以及 `async fn` 捕獲所有作用域內型別和生命週期參數的規則。根據本 RFC，在 Rust 2024 中，RPIT 也可能過度捕獲生命週期參數。

本 RFC 中 2024 生命週期捕獲規則的穩定化取決於某個精確捕獲解決方案的穩定化，該方案將允許所有在 Rust 2021 下允許的程式碼在 Rust 2024 中表達，某些情況下需要語法變更。

### 型別別名 `impl Trait`（TAIT）

根據本 RFC，所有版本中型別別名 `impl Trait`（TAIT）的不透明型別將自動捕獲型別別名中存在的所有型別和生命週期參數。例如：

```rust
#![feature(type_alias_impl_trait)]

type Foo<'a, T> = impl Sized;
//                ^^^^^^^^^^
//                ^ Captures `'a` and `T`.

fn foo<'a, T>() -> Foo<'a, T> {}
```

這更新並取代了 [RFC 2071] 和 [RFC 2515] 中指定的行為。

[RFC 2071]: https://github.com/rust-lang/rfcs/blob/master/text/2071-impl-trait-existential-types.md

[RFC 2515]: https://github.com/rust-lang/rfcs/blob/master/text/2515-type_alias_impl_trait.md

### 關聯型別位置 `impl Trait`（ATPIT）

根據本 RFC，所有版本中關聯型別位置 `impl Trait`（ATPIT）的不透明型別將自動捕獲 GAT 和外層 impl 中存在的所有型別和生命週期參數。例如：

```rust
#![feature(impl_trait_in_assoc_type)]

trait Trait<'t> {
    type Gat<'g> where 'g: 't; // Bound required by existing GAT rules.
    fn foo<'f>(self, x: &'t (), y: &'f ()) -> Self::Gat<'f>;
}

struct Foo<'s>(&'s ());
impl<'t, 's> Trait<'t> for Foo<'s> {
    type Gat<'g> = impl Sized where 'g: 't;
    //             ^^^^^^^^^^
    //             ^ Captures:
    //
    //                 - `'g` from the GAT.
    //                 - `'f` from the method signature (via the GAT).
    //                 - `'t` from the outer impl and a trait input.
    //                 - `'s` from the outer impl and Self type.
    fn foo<'f>(self, x: &'t (), y: &'f ()) -> Self::Gat<'f> {
        (self, x, y)
    }
}
```

這更新並取代了 [RFC 2071] 和 [RFC 2515] 中指定的行為。

### Trait 中回傳位置 `impl Trait`（RPITIT）

根據本 RFC，當 trait 定義中的關聯函式或方法在其回傳型別中包含 trait 中回傳位置 `impl Trait`（RPITIT）時，該項目的 impl 可以在所有版本中，在回傳的不透明型別中捕獲所有 trait 輸入型別和生命週期參數、`Self` 型別中存在的所有型別和生命週期參數，以及關聯函式或方法簽名中的所有型別和生命週期參數。

當 trait 定義中的這類關聯函式或方法提供預設實作時，不透明回傳型別將自動捕獲所有 trait 輸入型別和生命週期參數、`Self` 型別中存在的所有型別和生命週期參數，以及關聯函式或方法簽名中的所有型別和生命週期參數。

在 trait impl 中，所有版本中的回傳位置 `impl Trait`（RPIT）將自動捕獲外層 impl 和關聯函式或方法簽名中的所有型別和生命週期參數。這確保簽名可以從 trait 定義複製到 impl。

例如：

```rust
#![feature(return_position_impl_trait_in_trait)]

trait Trait<'t> {
    fn foo<'f>(self, x: &'t (), y: &'f ()) -> impl Sized;
    //                                        ^^^^^^^^^^
    // Method signature lifetimes, trait input lifetimes, and
    // lifetimes in the Self type may all be captured in this opaque
    // type in the impl.
}

struct Foo<'s>(&'s ());
impl<'t, 's> Trait<'t> for Foo<'s> {
    fn foo<'f>(self, x: &'t (), y: &'f ()) -> impl Sized {
        //                                    ^^^^^^^^^^
        // The opaque type captures:
        //
        //   - `'f` from the method signature.
        //   - `'t` from the outer impl and a trait input lifetime.
        //   - `'s` from the outer impl and the Self type.
        (self, x, y)
    }
}
```

這更新並取代了 [RFC 3425] 中指定的行為。

[RFC 3425]: https://github.com/rust-lang/rfcs/blob/master/text/3425-return-position-impl-trait-in-traits.md

### Trait 中的 `async fn`（AFIT）

根據本 RFC，當 trait 定義中的關聯函式或方法是 trait 中的 `async fn`（AFIT）時，該項目的 impl 可以在所有版本中，在回傳的不透明型別中捕獲所有 trait 輸入型別和生命週期參數、`Self` 型別中存在的所有型別和生命週期參數，以及關聯函式或方法簽名中的所有型別和生命週期參數。

當 trait 定義中的這類關聯函式或方法提供預設實作時，不透明回傳型別將自動捕獲所有 trait 輸入型別和生命週期參數、`Self` 型別中存在的所有型別和生命週期參數，以及關聯函式或方法簽名中的所有型別和生命週期參數。

在 trait impl 中，AFIT 將自動捕獲外層 impl 和關聯函式或方法簽名中的所有型別和生命週期參數。這確保簽名可以從 trait 定義複製到 impl。

AFIT 的此行為將與 `async fn` 在固有 impl 中目前的穩定捕獲行為保持一致。

例如：

```rust
#![feature(async_fn_in_trait)]

trait Trait<'t>: Sized {
    async fn foo<'f>(self, x: &'t (), y: &'f ()) -> (Self, &'t (), &'f ());
    //                                              ^^^^^^^^^^^^^^^^^^^^^^
    // Method signature lifetimes, trait input lifetimes, and
    // lifetimes in the Self type may all be captured in this opaque
    // type in the impl.
}

struct Foo<'s>(&'s ());
impl<'t, 's> Trait<'t> for Foo<'s> {
    async fn foo<'f>(self, x: &'t (), y: &'f ()) -> (Foo<'s>, &'t (), &'f ()) {
        //                                          ^^^^^^^^^^^^^^^^^^^^^^^^^
        // The opaque type captures:
        //
        //   - `'f` from the method signature.
        //   - `'t` from the outer impl and a trait input lifetime.
        //   - `'s` from the outer impl and the Self type.
        (self, x, y)
    }
}
```

這更新並取代了 [RFC 3425] 中指定的行為。

## 致謝

感謝 Tyler Mandry（@tmandry）在早期 2024 生命週期捕獲規則設計文件上的合作，感謝 Michael Goulet（@compiler-errors）在此主題上的有益討論和見解。

所有錯誤和遺漏均由作者獨自負責。

## 附錄 A：其他資源

其他資源：

- [Lifetime capture rules 2024 T-lang 設計會議](https://hackmd.io/sFaSIMJOQcuwCdnUvCxtuQ)
- [在 RPITIT 中捕獲生命週期](https://hackmd.io/zgairrYRSACgTeZHP1x0Zg)

## 附錄 B：捕獲效果矩陣

| | 2021：*外層 LP* | 2021：*項目 LP* | 2024：*外層 LP* | 2024：*項目 LP* |
|-|-|-|-|-|
| RPIT          | N   | N | Y   | Y |
| `async fn`    | Y   | Y | Y   | Y |
| GATs          | Y   | Y | Y   | Y |
| TAIT          | N/A | Y | N/A | Y |
| ATPIT         | Y   | Y | Y   | Y |
| RPITIT：trait | Y   | Y | Y   | Y |
| RPITIT：impl  | Y   | Y | Y   | Y |

在上表中，「LP」指的是「生命週期參數」（lifetime parameters）。

2024 的行為描述的是本 RFC 下所有項目的行為。

2021 的行為描述中，RPIT 和 `async fn` 是 Rust 2021 中的穩定行為。其他描述的 2021 行為是這些功能在穩定化之前將實作的行為。

上述*所有*功能在 2021 和 2024 版本中都會自動捕獲所有作用域內型別參數中的所有生命週期。

## 附錄 C：2021 版本規則對 RPITIT 的失敗

在 2021 版本的 RPIT 語意下，固有關聯函式和方法上的 RPIT 不會自動捕獲任何生命週期參數。例如：

```rust
struct Foo<'a>(&'a ());
impl<'a> Foo<'a> {
    fn into_sized(self) -> impl Sized { self.0 }
    //^ Error: hidden type captures lifetime
    //         that does not appear in bounds.
}
```

如果我們將此規則直接套用於 RPITIT，我們會遇到無法運作的情況。例如：

```rust
#![feature(return_position_impl_trait_in_trait)]

trait IntoSized {
    fn into_sized(self) -> impl Sized;
}

struct Foo<'a>(&'a ());
impl<'a> IntoSized for Foo<'a> {
    fn into_sized(self) -> impl Sized { self.0 }
    //^ Error: hidden type captures lifetime
    //         that does not appear in bounds.
}
```

在上面的程式碼中，沒有地方可以放置 `+ 'a`（或 `+ Captures<&'a ()>`）來使其編譯通過。Trait 完全無法命名 `'a`。它是 `Self` 型別的一部分。Trait 本身對此一無所知。

在 2021 版本的捕獲規則下，我們的選項是：

- 允許所有 RPITIT 隱式捕獲外層生命週期參數。這會在 RPITIT 和 Rust 2021 的固有關聯函式及方法 RPIT 之間造成不一致。

- 要求只有 impl 列出它捕獲的外層生命週期參數。這會在 trait 定義和 trait impl 中的簽名之間造成不一致。更奇怪的是，從 trait 定義複製簽名到 trait impl 會導致簽名的*細化*，因為 impl 會表示它不捕獲外層生命週期參數。

- 不允許帶有生命週期參數的型別上的 RPITIT 有用的 impl。這會限制語言的表達力。

對於 RPITIT，Rust 2021 的生命週期捕獲規則必然會導致某種不一致或表達力的損失。相反地，本 RFC 中的規則消除了這個問題，並允許 RPIT 完全一致，無論它是用在固有 impl、trait impl 還是 trait 定義中。

## 附錄 D：outlives 技巧即使只有一個生命週期參數也會失敗

[Appendix D]: #appendix-d-the-outlives-trick-fails-with-only-one-lifetime-parameter

過去，人們常常認為只要只有一個生命週期參數，outlives 技巧就沒問題。事實並非如此。考慮：

```rust
// This is a demonstration of why the Captures trick is needed even
// when there is only one lifetime parameter.

// ERROR: the parameter type `T` may not live long enough.
fn foo<'x, T>(t: T, x: &'x ()) -> impl Sized + 'x {
    //                                         ^^
    // We don't need for `T` to outlived `'x`, |
    // and we don't want to require that, so   |
    // the Captures trick must be used here. --+
    (t, x)
}

fn test<'t, 'x>(t: &'t (), x: &'x ()) {
    foo(t, x);
}
```

## 附錄 E：添加 `'static` bound

在 Rust 2024 中添加 `+ 'static` bound 的運作方式與 Rust 2021 中完全相同。例如：

```rust
trait Captures<U> {}
impl<T: ?Sized, U> Captures<U> for T {}

fn foo<'x, T>(t: T, x: &'x ())
-> impl Sized + Captures<&'x ()> + 'static {
// ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
    // In Rust 2021, this opaque type automatically captures the type
    // `T`.  Additionally, we have captured the lifetime `'x` using
    // the `Captures` trick.
    //
    // Since there is no `T: 'static` bound and no `'x: 'static`
    // bound, this opaque type would not be `'static` without the
    // specified bound on the opaque type above.  *With* that
    // specified bound, the opaque type is `'static`, and this code
    // compiles in Rust 2021.
    //
    // In Rust 2024, this opaque type will automatically capture the
    // lifetime parameter in addition to the type parameter.  The
    // `Captures` trick will not be needed in the signature.  However,
    // specifically bounding the opaque type by `'static` will still
    // work, exactly as it does in Rust 2021.
    ()
}

fn is_static<T: 'static>(_t: T) {}
fn test<'t, 'x>(t: &'t (), x: &'x ()) {
    is_static(foo(t, x));
}
```

## 附錄 F：未來可能性：精確捕獲語法

[Appendix F]: #appendix-f-future-possibility-precise-capturing-syntax

如果其他精確捕獲型別和生命週期參數的解決方案過於不符合人體工學或過於頻繁地被需要，我們可能會考慮在 `impl Trait` 中添加新語法以允許精確捕獲。一個提案看起來像這樣：

```rust
fn foo<'x, 'y, T, U>() -> impl<'x, T> Sized { todo!() }
//                        ^^^^^^^^^^^
//                        ^ Captures `'x` and `T` in the opaque type
//                        but not `'y` or `U`.
```

## 附錄 G：未來可能性：推導的精確捕獲

[Appendix G]: #appendix-g-future-possibility-inferred-precise-capturing

當為不透明型別指定了 outlives bound 時，我們可以使用該 bound 來允許目前無法編譯的程式碼通過編譯。考慮：

```rust
fn capture<'o, T>(_: T) -> impl Send + 'o {}

// error[E0597]: `x` does not live long enough.
fn test_return<'o>(x: ()) -> impl Send + 'o {
    capture(&x)
}

// error[E0503]: cannot use `x` because it was mutably borrowed.
fn test_drop_captured(mut x: ()) {
    let _c = capture(&mut x);
    drop(x);
}

// OK.
fn test_outlives<'o>(x: ()) {
    fn outlives<'o, T: 'o>(_: T) {}
    outlives::<'o>(capture(&x));
}
```

在這些範例中，我們捕獲了一個函式局部的生命週期。即使 Rust 認識到 `capture` 回傳的不透明型別比任何其他生命週期活得更久（由於不透明型別上的 `+ 'o` bound），不透明型別*捕獲*了 `T` 中的生命週期組成部分這一事實仍然導致了上述編譯錯誤。

值得注意的是，此行為並非特定於類 RPIT 的不透明型別。它也可以使用 GAT 來展示：

```rust
trait PhantomCapture {
    type FakeOpaque<'o, T>: Send + 'o;
    fn capture<'o, T>(_: T) -> Self::FakeOpaque<'o, T>;
}

// error[E0597]: `x` does not live long enough
fn test_return<'o, T: PhantomCapture + 'o>(x: T) -> impl Send + 'o {
    <T as PhantomCapture>::capture(&x)
}

// error[E0505]: cannot move out of `x` because it is borrowed
fn test_drop_captured<T: PhantomCapture>(mut x: T) {
    let _c = <T as PhantomCapture>::capture(&mut x);
    drop(x);
}

// OK.
fn test_outlives<'o, T: PhantomCapture>(x: T) {
    fn outlives<'o, T: 'o>(_t: T) {}
    outlives::<'o>(<T as PhantomCapture>::capture(&x))
}
```

未來的工作可能會透過更完整地實作 [RFC 1214][] 的規則來放寬編譯器的此項限制（參見例如 [#116733][]）。完全修復此問題被認為需要編譯器支援存在生命週期（參見 [#60670][]）。

這些改進的最終結果將是，當為不透明型別指定了 outlives bound 時，任何編譯器能夠證明不超過該 bound 的型別或生命週期參數將大致表現得好像它沒有被不透明型別捕獲一樣。

這與那些型別和生命週期參數實際上未被捕獲並不完全相同。透過檢查不同已捕獲型別或生命週期參數被替換的不透明型別之間的型別相等性，可以分辨出差異。

儘管如此，這項改進將允許優雅地解決許多過度捕獲的情況。考慮這個轉換：

```rust
fn callee<P1, .., Pn>(..) -> impl Trait { .. }
//-------------------------------------------------------------
fn callee<'o, P1: 'o, .., Pn: 'o>(..) -> impl Trait + 'o { .. }
```

使用這個轉換（在[附錄 H][] 中有更完整的描述），我們可以在不改變呼叫端或被呼叫端的有效證明要求的情況下，為 RPIT 不透明型別添加指定的 outlives bound。然後我們可以從任何我們希望表現得好像未被捕獲的型別或生命週期參數中移除 `Pi: 'o` outlives bound。

這在一般情況下以額外的一個早期繫結生命週期參數為代價。添加該生命週期參數可能需要更改函式的外部可見 API。然而，對於添加 `+ 'static` bound 的常見情況，或者現有生命週期參數足以指定所需 bound 的任何其他情況，這不是問題。

[#60670]: https://github.com/rust-lang/rust/issues/60670
[#116733]: https://github.com/rust-lang/rust/pull/116733

## 附錄 H：不透明型別上 outlives 規則的範例

[Appendix H]: #appendix-h-examples-of-outlives-rules-on-opaque-types

理解類 RPIT `impl Trait` 不透明型別上 outlives 關係的規則有一些微妙之處，如[上文所述](#捕獲生命週期)。在本附錄中，我們提供帶有註解的範例以使這些規則更加清晰。

### 呼叫端對無指定 bound 的不透明型別的證明

考慮：

```rust
// For an opaque type that *does not* specify an outlives bound...
fn callee<T, U>(_: T, _: U) -> impl Send {}

fn caller<'short, T: 'short, U: 'short>(x: T, y: U) {
    fn outlives<'o, T: 'o>(_: T) {}
    // ...when a caller receives a value of that opaque type...
    let z = callee(x, y);
    // ...and wants to prove that it outlives some lifetime
    // (`'short`), the caller must prove that all of the captured
    // lifetime components of the opaque type (the lifetimes within
    // `T` and `U`) outlive that lifetime (`'short`).
    //
    // The caller proves this because `T: 'short, U: 'short`.
    outlives::<'short>(z);
}
```

在此範例中，呼叫端想要證明回傳的不透明型別比生命週期 `'short` 活得更久。為了證明這一點，由於不透明型別上沒有指定的 outlives bound，它必須證明不透明型別捕獲的所有生命週期都比 `'short` 活得更久。為此，它必須證明 `T` 和 `U` 比 `'short` 活得更久，因為這些型別參數被不透明型別捕獲且可能包含生命週期。呼叫端能夠證明這一點，因為 `T: 'short, U: 'short`。

### 呼叫端對有指定 bound 的不透明型別的證明

考慮：

```rust
// For an opaque type that *does* specify an outlives bound...
fn callee<'o, T, U>(_: T, _: U) -> impl Send + 'o {}

fn caller<'short, 'long: 'short, T, U>(x: T, y: U) {
    fn outlives<'o, T: 'o>(_: T) {}
    // ...when a caller receives a value of that opaque type...
    let z = callee::<'long, _, _>(x, y);
    // ...and wants to prove that it outlives some lifetime
    // (`'short`), it's enough to prove that the lifetime substituted
    // (`'long`) for the specified lifetime parameter (`'o` in
    // `callee`) in the bounds of the opaque type outlives that other
    // lifetime (`'short`).
    //
    // The caller proves this because `'long: 'short`.
    outlives::<'short>(z);
}
```

在此範例中，呼叫端想要證明回傳的不透明型別比生命週期 `'short` 活得更久。為了證明這一點，由於不透明型別上有指定的 outlives bound（`callee` 中的 `+ 'o`），它只需證明替換該生命週期參數的生命週期比 `'short` 活得更久。由於 `'long` 替換了 `'o`，且 `'long: 'short`，呼叫端能夠證明這一點。請注意，呼叫端*不*需要證明 `T: 'short` 或 `U: 'short`。

### 被呼叫端對有指定 bound 的不透明型別的證明

考慮：

```rust
// For an opaque type that *does* specify an outlives bound, the
// callee must prove that all lifetime and type parameters that are
// used in the hidden type (`T` in this example) outlive the specified
// bound (`'o`).
fn callee<'o, T: 'o, U>(x: T, _: U) -> impl Sized + 'o { x }
```

在此範例中，被呼叫端為不透明型別指定了 outlives bound（`+ 'o`）。要使此程式碼有效，被呼叫端必須證明回傳的*隱藏*型別中使用的所有生命週期和型別參數（此範例中為 `T`）都比 `'o` 活得更久。由於 `T: 'o`，被呼叫端能夠證明這一點。請注意，即使 `U` 也被捕獲在不透明型別中，被呼叫端*不*需要證明 `U: 'o`，因為它未被用於隱藏型別中。

### 有與無指定 bound 的不透明型別之間的粗略等價

考慮以下兩個粗略等價的範例。

範例 H.1：

```rust
fn callee<T, U>(x: T, y: U) -> impl Sized { (x, y) }
fn caller<'short, T: 'short, U: 'short>(x: T, y: U) {
    fn outlives<'o, T: 'o>(_: T) {}
    outlives::<'short>(callee(x, y));
}
```

範例 H.2：

```rust
fn callee<'o, T: 'o, U: 'o>(x: T, y: U) -> impl Sized + 'o { (x, y) }
fn caller<'short, 'long: 'short, T: 'long, U: 'long>(x: T, y: U) {
    fn outlives<'o, T: 'o>(_: T) {}
    outlives::<'short>(callee::<'long, _, _>(x, y));
}
```

在第一個範例中，為了證明不透明型別比 `'short` 活得更久，*呼叫端*必須證明每個已捕獲的生命週期組成部分都比 `'short` 活得更久。在第二個範例中，為了證明同樣的事情，它只需要證明 `'long: 'short`。

（顯然，呼叫端仍然需要證明滿足 `callee` 簽名中其他指定 bound 所需的 outlives 關係。）

也就是說，以被呼叫端簽名中額外的一個早期繫結生命週期參數為代價，我們總是可以將沒有指定 outlives bound 的 RPIT 表達為有指定 outlives bound 的 RPIT，且不改變對呼叫端或被呼叫端的要求。我們透過套用以下轉換來做到這一點：

```rust
fn callee<P1, .., Pn>(..) -> impl Trait { .. }
//-------------------------------------------------------------
fn callee<'o, P1: 'o, .., Pn: 'o>(..) -> impl Trait + 'o { .. }
```

此轉換解決過度捕獲問題的一個應用在[附錄 G][] 中有描述。

## 附錄 I：使用 TAIT 進行精確捕獲

[Appendix I]: #appendix-i-precise-capturing-with-tait

有時捕獲規則會導致不需要的型別和生命週期參數被捕獲。這在 Rust 2021 中發生，原因是 RPIT 捕獲所有作用域內型別參數中的生命週期的規則，以及 `async fn` 捕獲所有作用域內型別和生命週期參數的規則。根據本 RFC，在 Rust 2024 中，RPIT 也可能過度捕獲生命週期參數。

型別別名 `impl Trait`（TAIT）提供了一個精確的解決方案。其運作方式如下。考慮 Rust 2024 中的這個過度捕獲場景：

```rust
fn foo<'a, T>(_: &'a (), _: T) -> impl Sized { () }
//                                ^^^^^^^^^^
// The returned opaque type captures `'a` and `T`
// but the hidden type does not use either.

fn bar<'a, 'b>(x: &'a (), y: &'b ()) {
    fn is_static<T: 'static>(_: T) {}
    is_static(foo(x, y));
    //        ^^^^^^^^^
    // Error: `foo` captures `'a` and `'b`.
}
```

在上面的程式碼中，我們想要依賴 `foo` 實際上沒有在回傳的隱藏型別中使用任何生命週期這一事實。我們使用 RPIT 無法做到這一點，因為沒有辦法防止不透明型別捕獲太多。然而，我們可以使用 TAIT 來優雅地解決這個問題，如下所示：

```rust
#![feature(type_alias_impl_trait)]

type FooRet = impl Sized;
fn foo<'a, T>(_: &'a (), _: T) -> FooRet { () }
//                                ^^^^^^
// The returned opaque type does NOT capture `'a` or `T`.

fn bar<'a, 'b>(x: &'a (), y: &'b ()) {
    fn is_static<T: 'static>(_: T) {}
    is_static(foo(x, y)); // OK.
}
```

型別別名 `FooRet` 沒有泛型參數，因此不透明型別中不會捕獲任何參數。總是可以將 RPIT 不透明型別去糖為精確表達要捕獲哪些泛型參數的 TAIT 不透明型別。

本 RFC 中 2024 生命週期捕獲規則的穩定化取決於某個精確捕獲解決方案的穩定化，該方案將允許所有在 Rust 2021 下允許的程式碼在 Rust 2024 中表達，某些情況下需要語法變更。
