> 本文為 [RFC 3606](https://rust-lang.github.io/rfcs/3606-temporary-lifetimes-in-tail-expressions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## 尾端運算式中更短的暫時值生命週期

- Feature Name: `shorter_tail_lifetimes`
- Start Date: 2023-05-04
- RFC PR: [rust-lang/rfcs#3606](https://github.com/rust-lang/rfcs/pull/3606)
- Tracking Issue: [rust-lang/rust#123739](https://github.com/rust-lang/rust/issues/123739)

## 摘要

在下一個版本中，將尾端運算式中的暫時值（temporaries）在釋放區域變數*之前*釋放，而非之後。

![一張圖表，顯示一個函式有一個 let 陳述式「let x = g();」和一個尾端運算式「temp().h()」，
以及此變更前後 x 和 temp 存活時長的視覺化呈現。
變更前：x 先建立，然後 temp 建立，然後 x 被釋放，然後 temp 被釋放。
變更後：x 先建立，然後 temp 建立，然後 temp 被釋放，然後 x 被釋放。
](3606-temporary-lifetimes-in-tail-expressions/diagram.svg)

## 動機

區塊中尾端運算式的暫時值存活時間比區塊本身更長，
因此例如 `{expr;}` 和 `{expr}` 的行為可能截然不同。

舉例來說，以下程式碼無法編譯：

```rust
// This fails to compile!
fn f() -> usize {
    let c = RefCell::new("..");
    c.borrow().len() // ERROR!!!
}
```

在尾端運算式中建立的暫時值 `std::cell::Ref` 會在區域變數 `RefCell` 被釋放之後才被釋放，
導致生命週期錯誤。

這使得開發者必須加入看似多餘的 `let` 陳述式，或是加入看似多餘的分號：

```rust
fn main() {
    let c = std::cell::RefCell::new(123);

    if let Ok(mut b) = c.try_borrow_mut() {
        *b = 321;
    }; // <-- 如果移除分號會出現錯誤！
}
```

這兩個範例在提案變更後都能順利編譯。

## 指引層級說明

暫時值通常在陳述式結尾時被釋放。

區塊的尾端運算式（例如函式主體、if/else 主體、match 分支、區塊運算式等）
並非陳述式，因此有其自身的規則：

- 從 Rust 2024 開始，
  尾端運算式中的暫時值會在尾端運算式求值完成後釋放，
  但在釋放區塊的任何區域變數之前。

舉例來說：

```rust
fn f() -> usize {
    let c = RefCell::new("..");
    c.borrow().len() // Ok in Rust 2024
}
```

`.borrow()` 方法回傳一個借用 `c` 的（暫時）`Ref` 物件。
從 Rust 2024 開始，此程式碼能順利編譯，
因為暫時值 `Ref` 會在釋放區域變數 `c` 之前被釋放。

## 參考層級說明

對於 `{}` 標記來自 Rust 2024 程式碼的區塊/主體/分支，
尾端運算式中的暫時值將會在區塊的區域變數被釋放*之前*釋放。

## 破壞性變更

要舉出會停止編譯的範例相當棘手。

對於函式主體的尾端運算式，此類程式碼會涉及一個尾端運算式，
將對暫時值的借用注入至一個已存在、會在釋放時借用它的區域變數中。

舉例來說：

```rust
fn why_would_you_do_this() -> bool {
    let mut x = None;
    // Make a temporary `RefCell` and put a `Ref` that borrows it in `x`.
    x.replace(RefCell::new(123).borrow()).is_some()
}
```

我們預期這類模式在實際程式碼中極為罕見。

對於區塊運算式（以及 if/else 主體和 match 分支）的尾端運算式，
區塊可能是較大運算式的子運算式。
在這種情況下，在區塊結尾（而非陳述式結尾）釋放（未延長生命週期的）暫時值
可能導致微妙的破壞性變更。
舉例來說：

```rust
    let zero = { String::new().as_str() }.len();
```

如果暫時值 `String` 一直存活到陳述式結尾，此範例就能編譯，
這就是目前未採用提案變更時的行為。
然而，在下一個版本採用提案變更後，此程式碼將無法編譯，
因為暫時值 `String` 會在區塊運算式結尾時被釋放，
在借用該 `String` 的 `&str` 上執行 `.len()` 之前。

（在此特定情況下，可能的修正方案為：移除 `{}`、
用 `()` 取代 `{}`、將 `.len()` 呼叫移到區塊內部，或移除 `.as_str()`。）

這類情況比第一個破壞性變更範例較不罕見，但仍可能不常見。

另一種需要考慮的破壞性變更是：程式碼仍能編譯，但行為有所不同。
然而，我們也預期目前的釋放順序至關重要的程式碼極為罕見，
因為這需要有具副作用的 Drop 實作。

舉例來說：

```rust
fn f(m: &Mutex<i32>) -> i32 {
    let _x = PanicOnDrop;
    *m.lock().unwrap()
}
```

此函式目前總是會 panic，並且會使 `Mutex` 中毒（poison）。
採用提案變更後，此程式碼仍然會 panic，但不會使互斥鎖中毒。
（因為互斥鎖會在釋放 `PanicOnDrop` *之前*解鎖，
這可能更符合預期行為。）

## 版本遷移

由於這是破壞性變更，應作為版本（edition）變更處理，
即使我們預期影響極小。

我們需要調查此變更導致可觀察差異的實際情況。
根據此調查，我們可以選擇以下任一方案：

- 完全不設置遷移 lint，或
- 設置一個警告但不建議新程式碼的遷移 lint，或
- 設置一個針對最基本常見情況建議新程式碼的遷移 lint（例如以 `()` 取代 `{}`），或
- 設置一個針對所有情況建議新程式碼的遷移 lint（例如使用明確的 `let` 和 `drop()` 陳述式）。

我們高度懷疑最後一個選項是否必要。
若最終證明有必要，那可能是不繼續推行此變更的理由。

## 缺點

- 這在版本之間引入了另一個微妙差異。
  （不過，這某種程度上正是版本存在的意義。）

- 這有極小的機率以非常微妙的方式破壞現有程式碼。然而，我們可以偵測這些情況並發出警告。

## 先前技術

- 曾有一次較早的嘗試透過 [RFC 66](https://rust.tf/rfc66) 來改變暫時值的生命週期。
  然而，事實證明過早解析型別過於複雜，
  並且在涉及泛型時會引入不一致性。

## 待解問題

- 此變更可能影響現有程式碼的情況有多罕見？
- 版本 lint 和遷移應該做到多完善？
- 我們能否確保 lint 能捕捉到 unsafe 程式碼中可能導致未定義行為的情況？

## 未來可能性

- 與其說是「未來」，不如說是「近期已完成」：
  使區塊運算式、if/else 區塊和 match 分支之間的暫時值生命週期延長保持一致。
  這已實作並獲得批准：
  https://github.com/rust-lang/rust/pull/121346

- 在 match 檢查值（scrutinee）中的暫時值在分支被求值*之前*釋放，
  而非之後，以防止死結（deadlock）。
  這已作為
  [暫時值生命週期工作](https://rust-lang.zulipchat.com/#narrow/stream/403629-t-lang.2Ftemporary-lifetimes-2024)
  的一部分進行深入探討，
  但我們最初的方法未能成功。
  這需要更多研究和設計。

- 一種明確利用暫時值生命週期延長的方式。（`super let`）
  這不需要版本變更，將會是一個獨立 RFC 的一部分。
