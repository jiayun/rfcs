> 本文為 [RFC 2396](https://rust-lang.github.io/rfcs/2396-target-feature-1.1.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `#[target_feature]` 1.1
- Start Date: 2018-04-06
- RFC PR: [rust-lang/rfcs#2396](https://github.com/rust-lang/rfcs/pull/2396)
- Rust Issue: [rust-lang/rust#69098](https://github.com/rust-lang/rust/issues/69098)

## 摘要
[summary]: #summary

本 RFC 試圖解決 [RFC 2045 (`target_feature`)] 中一些尚未解決的問題。具體而言，它允許：

* 在不將 `#[target_feature]` 函式宣告為 `unsafe fn` 的情況下使用該屬性
* 在某些情境下呼叫 `#[target_feature]` 函式時不需要 `unsafe { }` 區塊

本 RFC 透過提出三個漸進步驟來達成這一目標，這些步驟可以循序推進，以改善目標特定功能的人體工學與安全性，同時不增加執行時期的額外開銷。

[RFC 2045 (`target_feature`)]: https://github.com/rust-lang/rfcs/pull/2045

## 動機
[motivation]: #motivation

> 以下是對 [RFC 2045 (`target_feature`)] 的簡要回顧。

`#[target_feature]` 屬性允許 Rust 在假設函式執行的硬體支援某些特定「功能」的前提下，為函式生成機器碼。

若硬體不支援這些功能，則機器碼是在不成立的假設下生成的，執行該函式的行為是未定義的。

[RFC 2045 (`target_feature`)] 透過要求所有 `#[target_feature]` 函式都必須是 `unsafe fn` 來保證安全性，從而防止它們被安全的程式碼呼叫。也就是說，使用者必須開啟 `unsafe { }` 區塊才能呼叫這些函式，並且必須手動確保前置條件成立——例如，透過執行時期的功能偵測或使用條件編譯，確保這些函式只會在適當的硬體上執行。

這就是 [RFC 2045 (`target_feature`)] 對此所說的全部。當時，還有許多其他問題需要解決，才能讓這一切具備最低限度的實用性，而 [RFC 2045 (`target_feature`)] 解決了那些問題。

然而，當時的共識是，這距離理想狀態還很遠，原因如下：

* 從具有相同功能的其他 `#[target_feature]` 函式中呼叫 `#[target_feature]` 函式時，這些呼叫目前仍然是 `unsafe` 的，但實際上是安全的。
* 將所有 `#[target_feature]` 函式都設為 `unsafe fn` 並在各處要求 `unsafe {}` 來呼叫它們，會隱藏這些函式中其他潛在的 `unsafe` 來源。使用者習慣於遵守 `#[target_feature]` 相關的前置條件，而其他類型的前置條件則容易被忽視。
* `#[target_feature]` 函式在不匹配的情境之間不會被內聯，這可能帶來災難性的效能影響。目前從所有情境中呼叫 `#[target_feature]` 函式看起來都是一樣的，這讓使用者很容易犯這類錯誤（這類問題被頻繁回報）。

本 RFC 提出的解決方案能解決這些問題。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

目前，我們要求 `#[target_feature]` 函式必須宣告為 `unsafe fn`。本 RFC 放寬了這項限制：

* 安全的 `#[target_feature]` 函式只能從至少具有完全相同 `#[target_feature]` 集合的函式中_不需要_ `unsafe {}` 區塊來呼叫。從其他情境（其他函式、靜態變數初始化器等）呼叫它們需要開啟 `unsafe {}`，即使它們沒有被標記為 `unsafe`：

```rust
// Example 1:
#[target_feature(enable = "sse2")] unsafe fn foo() { }  // RFC2045
#[target_feature(enable = "sse2")] fn bar() { }  // NEW

// This function does not have the "sse2" target feature:
fn meow() {
    foo(); // ERROR (unsafe block required)
    unsafe { foo() }; // OK
    bar(); // ERROR (meow is not sse2)
    unsafe { bar() }; // OK
}

#[target_feature(enable = "sse2")]
fn bark() {
    foo(); // ERROR (foo is unsafe: unsafe block required)
    unsafe { foo() }; // OK
    bar(); // OK (bark is sse2 and bar is safe)
    unsafe { bar() }; // OK (as well - warning: unnecessary unsafe block)
}

#[target_feature(enable = "avx")]  // avx != sse2
fn moo() {
    foo(); // ERROR (unsafe block required)
    unsafe { foo() }; // OK
    bar(); // ERROR (moo is not sse2 but bar requires it)
    unsafe { bar() }; // OK
}
```

> 注意：雖然從_某些_ AVX 函式中呼叫 SSE2 函式是安全的，但這需要說明功能之間的層次關係。目前尚不清楚這些層次關係是否確實存在，但將其加入本 RFC 會不必要地使其複雜化，可以在就基本原則達成共識後，稍後或與本 RFC 並行地處理。

首先，這仍然是健全的。呼叫者擁有被呼叫者 `#[target_feature]` 的超集。也就是說，被呼叫者的 `#[target_feature]` 相關前置條件由呼叫者負責維護，因此呼叫被呼叫者是安全的。

這一變更已經解決了動機中提到的所有三個問題：

* 從具有相同功能的其他 `#[target_feature]` 函式中呼叫 `#[target_feature]` 函式時，不再需要 `unsafe` 程式碼。
* 由於 `#[target_feature]` 函式不再需要是 `unsafe` 的，標記了 `unsafe` 的 `#[target_feature]` 函式變得更加顯眼，使得使用者更難忽略還有其他必須遵守的前置條件。
* 跨不匹配情境的 `#[target_feature]` 函式呼叫需要 `unsafe`，使其更加顯眼。這讓識別無法內聯的呼叫點變得更容易，同時讓可以內聯的呼叫點寫起來更符合人體工學。

`#[target_feature]` 屬性繼續允許用於固有方法——本 RFC 不更改這一點。

`#[target_feature]` 屬性仍然不允許用於安全的特徵方法實作，因為這需要 `unsafe` 的特徵方法宣告：

```rust
// Example 2:
trait Foo { fn foo(); }
struct Fooish();
impl Foo for Fooish {
    #[target_feature(enable = "sse2")] fn foo() { }
    // ^ ERROR: #[target_feature] on trait method impl requires
    // unsafe fn but Foo::foo is safe
    // (this is already an error per RFC2045)
}

trait Bar { unsafe fn bar(); }
struct Barish();
impl Bar for Barish {
    #[target_feature(enable = "sse2")] unsafe fn bar() { }  // OK (RFC2045)
}
```

* 安全的 `#[target_feature]` 函式不能賦值給安全的 `fn` 指標。


```rust
// Example 3
#[target_feature(enable = "avx")] fn meow() {}

static x: fn () -> () = meow;
// ^ ERROR: meow can only be assigned to unsafe fn pointers due to
// #[target_feature] but function pointer x with type fn()->() is safe.
static y: unsafe fn () -> () = meow as unsafe fn()->(); // OK
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 提議相對於 [RFC 2045 (`target_feature`)] 對語言進行以下更改：

* 安全的 `#[target_feature]` 函式只能從至少具有完全相同 `#[target_feature]` 集合的函式中_不需要_ `unsafe {}` 區塊來呼叫。從其他情境（其他函式、靜態變數初始化器等）呼叫它們需要開啟 `unsafe {}`，即使它們沒有被標記為 `unsafe`

* 安全的 `#[target_feature]` 函式不能賦值給安全的 `fn` 指標。

## 缺點
[drawbacks]: #drawbacks

本 RFC 擴展了 `#[target_feature]` 的型別規則，這可能會不必要地使未來的語言特性（如效果系統）複雜化。

## 原理與替代方案
[alternatives]: #alternatives

由於 `#[target_feature]` 是效果或限制（取決於我們是 `enable` 還是 `disable` 它們），替代方案是將它們整合到效果系統中。

## 先前藝術
[prior-art]: #prior-art

[RFC2212 target feature unsafe](https://github.com/rust-lang/rfcs/pull/2212) 試圖解決這個問題。本 RFC 建立在該 RFC 和 `stdsimd` 儲存庫中許多討論所產生的討論基礎之上。

## 尚未解決的問題
[unresolved]: #unresolved-questions

無。

## 未來的可能性
[future-possibilities]: #future-possibilities

### 負向功能

[RFC 2045 (`target_feature`)] 引入了 `#[target_feature(enable = "x")]` 語法，以便在未來的 RFC 中以 `#[target_feature(disable = "y")]` 的形式引入負向功能。由於這些功能尚未被引入，我們只能推測它們與本 RFC 所提議的擴展如何互動，但我們或許可以讓以下程式碼以某種形式運作：

```rust
// #[target_feature(enable = "sse")]
fn foo() {}

#[target_feature(disable = "sse")]
fn bar() {
    foo(); // ERROR: (bar is not sse)
    unsafe { foo() }; // OK
}

fn baz() {
  bar(); // OK
}
```

### 效果系統

目前尚不清楚 `#[target_feature]` 將如何與 Rust 的效果系統互動，相關追蹤在[這裡](https://github.com/Centril/rfc-effects/issues)，並在 [RFC2237](https://github.com/rust-lang/rfcs/pull/2237) 中被討論。

特別是，目前尚不清楚這裡提議的型別規則如何被這樣的效果系統所涵蓋，以及這樣的系統是否支援效果/限制位置中的屬性。

這樣的效果系統可能需要將一等目標功能引入語言（超越簡單的屬性），這可能導致 `#[target_feature]` 屬性被棄用。

目前也尚不清楚這一切與效果多型的互動方式，但我們_或許_可以支援類似 `impl const Trait` 和 `T: const Trait` 的語法：

```rust
impl #[target_feature(enable = "...")] Trait for Type { ... }
fn foo<T: #[target_feature(enable = "...")] Trait>(...) { ...}
```

前提是所有特徵方法都是 `unsafe` 的；否則它們不能擁有 `#[target_feature]` 屬性。
