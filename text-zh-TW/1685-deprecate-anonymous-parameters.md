> 本文為 [RFC 1685](https://rust-lang.github.io/rfcs/1685-deprecate-anonymous-parameters.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: deprecate_anonymous_parameters
- Start Date: 2016-07-19
- RFC PR: [rust-lang/rfcs#1685](https://github.com/rust-lang/rfcs/pull/1685)
- Rust Issue: [rust-lang/rust#41686](https://github.com/rust-lang/rust/issues/41686)

## 摘要
[summary]: #summary

目前 Rust 允許在特徵方法中使用匿名參數：

```Rust
trait T {
    fn foo(i32);

    fn bar_with_default_impl(String, String) {

    }
}
```

本 RFC 提議棄用此語法。本 RFC 刻意不提議移除此語法。

## 動機
[motivation]: #motivation

匿名參數是一個[歷史遺留問題]。它們造成了一些技術上的不便。

1. 特徵中令人意外的模式語法

    ```Rust
    trait T {
        fn foo(x: i32);        // Ok
        fn bar(&x: &i32);      // Ok
        fn baz(&&x: &&i32);    // Ok
        fn quux(&&&x: &&&i32); // Syntax error
    }
    ```

    也就是說，比 `_, foo, &foo, &&foo, mut foo` 更複雜的模式都是被禁止的。

2. 特徵中的預設實作與 impl 區塊中的實作之間的不一致性

    ```Rust
    trait T {
        fn foo((x, y): (usize, usize)) { // Syntax error
        }
    }

    impl T for S {
        fn foo((x, y): (usize, usize)) { // Ok
        }
    }
    ```

3. 特徵中的方法宣告與 extern 區塊中的方法宣告之間的不一致性

    ```Rust
    trait T {
        fn foo(i32);  // Ok
    }

    extern "C" {
        fn foo(i32); // Syntax error
    }
    ```

4. 對 LL 風格解析器而言，語法分析略為複雜。解析器必須猜測目前是在解析模式還是型別。

5. 對原始碼分析工具（例如 [IntelliJ Rust]）和潛在的替代實作而言存在小幅困擾。

6. 未來與具名參數和預設參數語法可能產生的解析歧義。


這些問題都不嚴重，但確實存在。


即使排除這些技術缺陷，也可以主張允許省略參數名稱會不必要地使語言複雜化。這是不必要的，因為它不會讓 Rust 更具表達力，也不會帶來顯著的人體工學改善。加上參數名稱很簡單，實際上只有一小部分方法宣告真的省略了它。

此語法的另一個缺點是對學習曲線的影響。要理解 `fn foo(T);` 表示一個具有型別 `T` 的單一參數的函式，需要有 C 語言背景。若是來自 Python 或 JavaScript 這類動態型別語言，這個 `T` 看起來更像是參數名稱。

匿名參數也會在特徵定義和實作之間造成不一致。撰寫實作的一種方式是將特徵中的方法原型複製到 impl 區塊中。使用匿名參數的話，這樣做會導致語法錯誤。


[歷史遺留問題]: https://github.com/rust-lang/rust/pull/29406#issuecomment-151859611
[IntelliJ Rust]: https://github.com/intellij-rust/intellij-rust/commit/1bb65c47341a04aecef5fa6817e8b2b56bfc9abb#diff-66f3ba596f0ecf74a2942b3223789ab5R41


## 詳細設計
[design]: #detailed-design


### 向後相容性

從語言中移除匿名參數在形式上是一個破壞性變更。
這種破壞可以透過加入 `_:`（由 @nagisa 建議）來以瑣碎且自動化的方式修正：

```Rust
trait T {
    fn foo(_: i32);

    fn bar_with_default_impl(_: String, _: String) {

    }
}
```

然而從實務角度來看，這也是一個重大的破壞性變更。
省略參數名稱的情況並不常見，但確實存在。例如，`std::fmt::Display` 目前定義如下：

```Rust
trait Display {
    fn fmt(&self, &mut Formatter) -> Result;
}
```

在 crates.io 的 5560 個套件中，有 416 個至少包含一個匿名參數的用法（[完整報告]）。

[完整報告]: https://github.com/rust-lang/rfcs/pull/1685#issuecomment-238954434


### 棄用的好處

因此，本提案僅是棄用此語法。逐步將此語法從使用中淘汰，將能大部分解決學習曲線的問題。技術問題在實際移除變得可行和實際之前無法被解決。這個假設性的未來可能包括：

* Rust 2.0 發布。
* 廣泛部署的工具，用於自動修正棄用警告。
* 以獨立於「詳盡展開」語法的格式在 crates.io 上儲存 crate。

提早啟用棄用，讓未來潛在的移除在實務上更為容易。


### 棄用策略

棄用此語法有兩種可能的方式：

#### 硬性棄用

一種選擇是對匿名參數產生警告。這向後相容，但在實務上會迫使 crate 作者主動更改其程式碼以避免警告，造成程式碼的大量變動。

#### 軟性棄用

另一種選擇是將此語法明確記錄為已棄用，並加入一個預設允許的 lint、一個 clippy lint，以及一個 IntelliJ Rust 檢查，但預設不產生編譯器警告。這將使更新過程更加漸進，但會延遲棄用帶來的好處。

#### 自動轉換

Rustfmt 和 IntelliJ Rust 可以自動將匿名參數更改為 `_`。然而，手動加入真實名稱會更好，這樣可以清楚說明在 `impl` 端預期使用什麼名稱。

## 缺點
[drawbacks]: #drawbacks

* 硬性棄用將造成程式碼的大量變動。

* 軟性棄用在從使用中移除此語法方面可能效果較差。

* 在棄用變成硬性錯誤之前，技術問題無法被妥善解決。

* 是否能完全移除此語法尚不明確。


## 替代方案
[alternatives]: #alternatives

* 維持現狀。

* 在棄用前先確定精確的移除計劃。

* 嘗試以其他方式解決根本的不便之處。例如，可以在解析器中使用無限前瞻，以同時允許匿名參數和完整的模式配對語法。


## 未解決的問題
[unresolved]: #unresolved-questions

* 應選擇哪種棄用策略？
