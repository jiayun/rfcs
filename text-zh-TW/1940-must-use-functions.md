> 本文為 [RFC 1940](https://rust-lang.github.io/rfcs/1940-must-use-functions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: none?
- Start Date: 2015-02-18
- RFC PR: [rust-lang/rfcs#1940](https://github.com/rust-lang/rfcs/pull/1940)
- Rust Issue: [rust-lang/rust#43302](https://github.com/rust-lang/rust/issues/43302)

## 摘要

支援在任意函式上使用 `#[must_use]` 屬性，當呼叫這類函式的結果被忽略時，讓編譯器發出 lint 警告。同時將 `PartialEq::{eq, ne}` 以及 `PartialOrd::{lt, gt, le, ge}` 標記為 `#[must_use]`。

## 動機

`#[must_use]` lint 對於確保可能重要的值被處理非常有用，即使只是透過 `let _ = ...;` 明確地忽略它們。這能清楚地表達程式設計師的意圖，減少困惑——例如，忽略 `write` 呼叫的可能錯誤究竟是有意為之，還是不小心疏忽。

Rust 從將 `#[must_use]` lint 連結到特定型別上獲益良多：像 `Result`、`MutexGuard`（一般來說，任何 guard 型別）以及惰性迭代器配接器（lazy iterator adapters）這類型別，其使用場景足夠明確，程式設計師通常都會想對它們做些處理。這些型別被標記為 `#[must_use]`，如果一個分號丟棄了該型別的值，編譯器會印出警告：

```rust
fn returns_result() -> Result<(), ()> {
    Ok(())
}

fn ignore_it() {
    returns_result();
}
```

```
test.rs:6:5: 6:11 warning: unused result which must be used, #[warn(unused_must_use)] on by default
test.rs:6     returns_result();
              ^~~~~~~~~~~~~~~~~
```

這個功能最重要的使用案例之一，是將 `PartialEq::{eq, ne}` 標記為 `#[must_use]`。

Android 系統中有一個 bug，在應該寫 `modem_reset_flag = 0;` 的地方，相關檔案卻寫了 `modem_reset_flag == 0;`。Rust 在這種情況下並沒有做得更好。如果你寫了 `modem_reset_flag == false;`，編譯器不會有任何警告。透過將 `PartialEq` 標記為 `#[must_use]`，編譯器就能對以下這類情況發出警告：

```
    modem_reset_flag == false; //warning
    modem_reset_flag = false; //ok
```

更多討論請見 [#1812](https://github.com/rust-lang/rfcs/pull/1812)。

## 詳細設計

若一個分號丟棄了標記有 `#[must_use]` 的函式或方法的回傳結果，編譯器會發出 lint 訊息（與型別上的 `#[must_use]` 使用相同的 lint）。可選的訊息 `#[must_use = "..."]` 會一併印出，為使用者提供更多指引。

```rust
#[must_use]
fn foo() -> u8 { 0 }


struct Bar;

impl Bar {
     #[must_use = "maybe you meant something else"]
     fn baz(&self) -> Option<String> { None }
}

fn qux() {
    foo(); // warning: unused result that must be used
    Bar.baz(); // warning: unused result that must be used: maybe you meant something else
}
```

主要動機是將 `PartialEq` 的函式標記為 `#[must_use]`：

```
#[must_use = "the result of testing for equality should not be discarded"]
fn eq(&self, other: &Rhs) -> bool;
```

`ne` 也應做相同處理，`PartialOrd` 中的 `lt`、`gt`、`ge`、`le` 亦然。丟棄這些運算的結果毫無理由。這意味著這些函式的 `impl` 本身不會改變，即使是自訂的 `impl` 也仍然會發出警告。

## 缺點

這為 `#[must_use]` 系統增加了一些複雜度，且函式庫作者可能會濫用它（但許多功能都可能被濫用）。

上述規則並不涵蓋所有 `#[must_use]` 函式被忽略的情況，例如 `(foo());` 和 `{ ...; foo() };` 不會被捕捉到，即使它們是將結果透過無意義的語法傳遞。這一點可以調整。值得注意的是，基於型別的規則不存在這個問題，因為那種「傳遞」方式會使外層語法成為 `#[must_use]` 型別，因此本身也會被 lint 考慮。

將函式標記為 `#[must_use]` 在某些情況下是一個破壞性變更，例如有人忽略了其回傳結果，且相關 lint（或一般警告）被設定為錯誤。這是改進或擴展 lint 時普遍會遇到的問題。

## 替代方案

- 調整規則，使 `#[must_use]` 能透過括號和區塊傳遞，讓 `(foo());`、`{ foo() };`，甚至 `if cond { foo() } else { 0 };` 都能被 lint 捕捉。

- 是否應允許特定 `impl` 帶有此屬性？目前的設計允許你在特徵（trait）的宣告內附加它。

## 未解決問題

- 此功能是否應受 feature gate 限制？
