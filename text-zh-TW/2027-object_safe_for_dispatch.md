> 本文為 [RFC 2027](https://rust-lang.github.io/rfcs/2027-object_safe_for_dispatch.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: object_safe_for_dispatch
- Start Date: 2017-06-10
- RFC PR: [rust-lang/rfcs#2027](https://github.com/rust-lang/rfcs/pull/2027)
- Rust Issue: [rust-lang/rust#43561](https://github.com/rust-lang/rust/issues/43561)

## 摘要
[summary]: #summary

調整物件安全性（object safety）規則，允許在特徵（trait）不適合作為物件實例化的情況下，仍能以靜態分派（static dispatch）的方式使用特徵物件型別（trait object type）。

## 動機
[motivation]: #motivation

由於 Rust 擁有非常豐富的型別系統，使用者通常會利用型別系統來表達高層次的約束條件，這些約束條件可以在編譯期解析，即使相關的型別從未真正被實例化為值。

「零大小型別」（zero-sized types）是一個常見的例子，即不包含任何資料的型別。透過對零大小型別進行靜態分派，可以在純編譯期實作各種條件式或多型行為。

另一個有趣的案例是在動態分派的特徵物件型別上實作行為。有時，根據特徵的名稱對不同行為進行靜態分派是合理的做法。目前可以透過在特徵物件型別上實作（僅含靜態方法的）特徵來達成：

```rust
trait Foo {
    fn foo() { }
}

trait Bar { }

// Implemented for the trait object type
impl Foo for Bar { }

fn main() {
    // Never actually instantiate a trait object:
    Bar::foo()
}
```

然而，只有在作為接收者的特徵是物件安全的情況下，才能實作這種方式。由於這種行為完全以靜態方式分派，且從未實例化特徵物件，因此這個限制並非必要。物件安全性只有在執行期實際建立動態分派的特徵物件時才有意義。

本 RFC 提議解除這項限制，即使特徵不是物件安全的，也允許以特徵物件型別進行靜態分派。

## 詳細設計
[design]: #detailed-design

目前物件安全性的規則如下：

* 若特徵（例如 `Foo`）**是**物件安全的：
    - 該特徵的物件型別是有效的型別。
    - 該特徵的物件型別實作了該特徵；`Foo: Foo` 成立。
    - 實作該特徵的型別可以轉型為物件型別；`T as Foo` 是有效的。
* 若特徵（例如 `Foo`）**不是**物件安全的：
    - 任何嘗試使用該特徵的物件型別都被視為無效。

本 RFC 實施後，我們將改變非物件安全的情況，使其直接對應到物件安全的情況。新規則如下：

* 若特徵（例如 `Foo`）**不是**物件安全的：
    - 該特徵的物件型別**不**實作該特徵；`Foo: Foo` 不成立。
    - 實作該特徵的型別**不能**轉型為物件型別，`T as Foo` 無效。
    - **但是**，物件型別仍然是有效的型別。它只是不滿足自身特徵的約束，且無法在安全的 Rust 中被實例化。

這項規則的變更將允許以特徵物件型別進行靜態分派。

## 如何教導此概念
[how-we-teach-this]: #how-we-teach-this

這只是對物件安全性實作方式的微小調整。我們需要確保官方文件（尤其是參考手冊）能夠準確反映這些規則。

然而，在解釋物件安全性時，並不需要特別向使用者**強調**這項調整。這項調整只會影響特徵系統的進階用法。

## 缺點
[drawbacks]: #drawbacks

這是對現有系統的修改，雖然 RFC 作者並不知曉任何可能的迴歸問題，但仍有可能造成迴歸。

可以說，規則變得更加細緻（儘管它們也更直接地對應現有情況）。

這將允許在不安全（unsafe）程式碼中，透過從 `std::raw::TraitObject` 進行 transmute，來實例化非物件安全特徵的物件型別。這是極度不安全的行為，使用者幾乎肯定不應該這樣做。在現有狀況下，他們根本做不到。

## 替代方案
[alternatives]: #alternatives

另一種做法是讓每個特徵都能成為物件安全的，方法是允許在每個項目上加上 `where Self: Sized` 的約束。例如：

```rust
// Object safe because all of these non-object safe items are constrained
// `Self: Sized.`
trait Foo {
    const BAR: usize where Self: Sized;
    type Baz where Self: Sized;
    fn quux() where Self: Sized;
    fn spam<T: Eggs>(&self) where Self: Sized;
}
```

然而，這會將添加所有這些額外約束的負擔轉移給使用者。

我們或許應該在本 RFC 之外，也加入這類約束，因為它們在函式上已經是有效的，只是在型別和常數（consts）上尚未支援。

## 未解決的問題
[unresolved]: #unresolved-questions

這對 rustc 中的實作有何影響？
