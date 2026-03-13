> 本文為 [RFC 0593](https://rust-lang.github.io/rfcs/0593-forbid-Self-definitions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2015-01-18
- RFC PR：[rust-lang/rfcs#593](https://github.com/rust-lang/rfcs/pull/593)
- Rust Issue：[rust-lang/rust#22137](https://github.com/rust-lang/rust/issues/22137)

## 摘要

將 `Self` 設為關鍵字。

## 動機

目前，`Self` 只是一個普通的識別符號，只是恰好在特徵定義和 impl 中具有特殊意義。具體來說，使用者並未被禁止定義名為 `Self` 的型別，這可能導致奇怪的情況：

```rust
struct Self;

struct Foo;

impl Foo {
    fn foo(&self, _: Self) {}
}
```

這段程式碼定義了名為 `Self` 和 `Foo` 的型別，以及一個 `foo()` 方法，由於 `Self` 的特殊意義，該方法的簽名為 `fn(&Foo, Foo)`。

因此在這種情況下，若不重新命名或建立一個重新命名的別名，就無法在 `Foo` 上定義一個接受實際型別 `Self` 的方法。

將自訂型別命名為 `Self` 也是非常不符合慣例的做法，正是因為這種歧義性，所以直接禁止似乎是正確的做法。

將識別符號 `Self` 設為關鍵字可以防止這種情況，因為使用者無法自由地將其用於自訂定義。

## 詳細設計

將識別符號 `Self` 設為關鍵字，僅允許在特徵定義或 impl 中使用，以指代 `Self` 型別。

## 缺點

這可能是不必要的變動，因為實際上人們已經不會遇到這個問題。

## 替代方案

維持現狀。這在實務上並不是問題，只是意味著 `Self` 是語言中上下文型別定義的特殊情況。

## 未解決的問題

目前沒有
