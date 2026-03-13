> 本文為 [RFC 0459](https://rust-lang.github.io/rfcs/0459-disallow-shadowing.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-29
- RFC PR: [rust-lang/rfcs#459](https://github.com/rust-lang/rfcs/pull/459)
- Rust Issue: [rust-lang/rust#19390](https://github.com/rust-lang/rust/issues/19390)

## 摘要

禁止型別/生命週期參數遮蔽（shadowing）。

## 動機

目前我們允許型別和生命週期參數被遮蔽，這是一個常見的 bug 來源，同時也會產生令人困惑的錯誤訊息。以下是一個令人困惑的範例：

```rust
struct Foo<'a> {
    x: &'a int
}

impl<'a> Foo<'a> {
    fn set<'a>(&mut self, v: &'a int) {
        self.x = v;
    }
}

fn main() { }
```

在這個範例中，生命週期參數 `'a` 在方法上被遮蔽，導致兩個邏輯上不同的生命週期參數擁有相同的名稱。這會產生以下錯誤訊息：

    mismatched types: expected `&'a int`, found `&'a int` (lifetime mismatch)

這個訊息顯然完全沒有幫助。

型別參數也會發生類似的錯誤：

```rust
struct Foo<T> {
    x: T
}

impl<T> Foo<T> {
    fn set<T>(&mut self, v: T) {
        self.x = v;
    }
}

fn main() { }
```

編譯這段程式會產生：

    mismatched types: expected `T`, found `T` (expected type parameter, found a different type parameter)

這裡的錯誤訊息已透過[一個最近的 PR][pr] 加以改善，但這仍然是一個令人有些困惑的情況。

根據實際經驗，這類意外的遮蔽發生得相當頻繁。例如，它最近就出現在[這個討論串][dt]中。

[dt]: http://discuss.rust-lang.org/t/confused-by-lifetime-error-messages-tell-me-about-it/358/41?u=nikomatsakis
[pr]: https://github.com/rust-lang/rust/pull/18264

## 詳細設計

禁止遮蔽型別/生命週期參數的宣告。錯誤將由編譯器中的 resolve/resolve-lifetime pass 回報，因此會在編譯流程的相當早期就被發現。

## 缺點

我們在其他地方允許遮蔽，因此這樣做並不一致。

## 替代方案

我們可以改用 lint。然而，我們需要確保 lint 的錯誤訊息在型別檢查開始*之前*就印出。或許可以透過多次執行 lint 印出 pass 來達成。這在任何情況下都可能有用，因為 lint 在編譯器流程中的位置過去已被證明是個問題。

我們也可以嘗試改善錯誤訊息。對生命週期進行改善在任何情況下確實很重要，但由於大量的推斷，這也有些棘手。通常在一開始就幫助避免錯誤，是更容易且更可靠的做法。

## 未解決的問題

無。
