> 本文為 [RFC 2166](https://rust-lang.github.io/rfcs/2166-impl-only-use.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: impl-only-use
- Start Date: 2017-10-01
- RFC PR: [rust-lang/rfcs#2166](https://github.com/rust-lang/rfcs/pull/2166)
- Rust Issue: [rust-lang/rust#48216](https://github.com/rust-lang/rust/issues/48216)

## 摘要
[summary]: #summary

`use …::{… as …}` 語法現在可以接受 `_` 作為特徵的別名，僅匯入該特徵的實作，而不將特徵符號引入作用域。

## 動機
[motivation]: #motivation

有時候，我們可能需要 `use` 一個特徵，以便在程式碼中對某個型別使用其方法。然而，我們可能也不想匯入特徵符號本身（例如，因為我們重新定義了它）：

```rust
// in zoo.rs
pub trait Zoo {
  fn zoo(&self) -> u32;
}

// several impls here
// …
```

```rust
// in main.rs
struct Zoo {
  // …
}

fn main() {
  let x = "foo";
  let y = x.zoo(); // won't compile because `zoo::Zoo` not in scope
}
```

為了解決這個問題，我們需要匯入該特徵：

```rust
// in main.rs
use zoo::Zoo;

struct Zoo { // wait, what happens here?
  // …
}

fn main() {
  let x = "foo";
  let y = x.zoo();
}
```

然而，你可以看到這裡會遇到問題，因為我們定義了一個模稜兩可的符號。我們有兩種解決方案：

- 將 `struct` 的名稱改為其他名稱。
- 對 `use` 進行限定。

問題在於，如果我們對 `use` 進行限定，我們要給特徵取什麼名字呢？我們甚至不會直接參照它。

```rust
use zoo::Zoo as ZooTrait;
```

這樣可以運作，但感覺有點像是一個變通方案，因為 rustc 強迫我們為一個不會在型別中使用的東西命名。

本 RFC 建議透過增加明確聲明我們不會直接參照該特徵、但希望使用其實作的可能性來解決此問題：

```rust
use zoo::Zoo as _;
```

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

對特徵使用 `_` 限定 `use` 會匯入特徵的 `impl`，但不直接匯入其符號。如果你不在型別中使用特徵的符號，或者你將該符號重新定義為其他內容，這個功能就很方便。

`_` 表示你「不在意 rustc 會為該限定 `use` 使用什麼名稱」。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

`use Trait as _` 需要解語法糖為 `use Trait as SomeGenSym`。透過這個方案，全域的匯入和匯出可以正確地與這類項目一起運作，也就是說，可以匯入或重新匯出它們。

```rust
mod m {
  pub use Trait as _;

  // `Trait` is in scope
}

use m::*;

// `Trait` is in scope too
```

在符號不是*特徵*的情況下，其運作方式完全相同。然而，編譯器必須發出警告，說明未使用的匯入（因為型別沒有 `impl`！）。

同樣地，可以對 `extern crate` 使用相同的機制，用於僅作連結用途的函式庫：

```rust
extern crate my_crate as _;
```

## 缺點
[drawbacks]: #drawbacks

本 RFC 試圖解決一個非常特定的問題（當你*必須*為特徵的 use 取別名時）。這只是為了讓語法更具「Rust 風格」的小改進（考慮到 `_` 在其他地方的運作方式，很容易讓人覺得這樣做是可行的）。

## 理由與替代方案
[alternatives]: #alternatives

簡單的替代方案是讓程式設計師為限定匯入取一個名稱，這不是什麼大問題，但有點不夠優雅。

## 未解決的問題
[unresolved]: #unresolved-questions
