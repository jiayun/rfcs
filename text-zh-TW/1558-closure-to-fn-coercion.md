> 本文為 [RFC 1558](https://rust-lang.github.io/rfcs/1558-closure-to-fn-coercion.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: closure_to_fn_coercion
- Start Date: 2016-03-25
- RFC PR: [rust-lang/rfcs#1558](https://github.com/rust-lang/rfcs/pull/1558)
- Rust Issue: [rust-lang/rust#39817](https://github.com/rust-lang/rust/issues/39817)

## 摘要
[summary]: #summary

不移動、借用或以任何方式存取（捕獲）區域變數的閉包，應可強制轉型為函式指標（`fn`）。

## 動機
[motivation]: #motivation

目前在 Rust 中，除了預先定義的函式之外，無法將任何東西綁定為函式指標。在處理閉包時，必須依賴 Rust 的型別推斷能力，或使用 `Fn` 特徵來抽象化具有特定型別簽名的任意閉包。

在定義函式的同時將其綁定到函式指標，目前是不可能的。

誠然，這是一個以便利性為出發點的功能，但在某些情況下，無法以這種方式綁定程式碼會產生大量樣板程式碼。例如，當試圖建立一個包含小型、簡單但各不相同的函式的陣列時，必須事先預先定義每個函式：

```rust
fn inc_0(var: &mut u32) {}
fn inc_1(var: &mut u32) { *var += 1; }
fn inc_2(var: &mut u32) { *var += 2; }
fn inc_3(var: &mut u32) { *var += 3; }

const foo: [fn(&mut u32); 4] = [
  inc_0,
  inc_1,
  inc_2,
  inc_3,
];
```

這是一個簡單的範例，看起來可能無關緊要，但每增加一個新元素，程式碼就會倍增。當元素數量龐大時，這種重複就顯得毫無必要。

當然，一個解決方案是改用 `Fn` 的陣列，而非 `fn`：

```rust
const foo: [&'static Fn(&mut u32); 4] = [
  &|var: &mut u32| {},
  &|var: &mut u32| *var += 1,
  &|var: &mut u32| *var += 2,
  &|var: &mut u32| *var += 3,
];
```

這看起來解決了問題。然而不幸的是，由於使用了 `Fn` 特徵的參考，在執行 `foo[n](&mut bar)` 時會多一層間接存取。

Rust 在這種情況下必須使用動態分派；帶有捕獲的閉包本質上就是一個包含對捕獲變數之參考的結構體。與閉包相關的程式碼必須能夠存取儲存在結構體中的那些參考。

在這種函式指標陣列屬於熱點程式碼的情況下，任何最佳化都值得採用。更普遍地說，避免不必要的間接存取始終是更好的選擇。當然，在處理 FFI 時也無法使用此語法。

除了程式碼大小的細節之外，匿名函式對程式設計師來說確實很有用。例如，在大量使用回呼的程式碼中，將函式定義在行外可能不切實際，還需要為每個函式取一個令人困惑（且多餘）的名稱。在第一個範例中，行外函式使用了 `inc_X` 這樣的名稱，但更複雜的行為可能就不那麼容易表達了。

最後，這種自動強制轉型對程式設計師來說直覺上就是合理的。在 `&Fn` 範例中，閉包沒有捕獲任何變數，因此理論上沒有任何東西阻止編譯器將它們視為匿名函式。

## 詳細設計
[design]: #detailed-design

在 C++ 中，不捕獲變數的 lambda（C++ 中閉包的對應物）在不需要捕獲任何變數時會「退化」為函式指標。這被用於例如將 lambda 傳入 C 函式：

```cpp
void foo(void (*foobar)(void)) {
    // impl
}
void bar() {
    foo([]() { /* do something */ });
}
```

透過此提案，Rust 使用者將能夠做到同樣的事情：

```rust
fn foo(foobar: fn()) {
    // impl
}
fn bar() {
    foo(|| { /* do something */ });
}
```

使用[「動機」](#motivation)一節中的範例，程式碼陣列可以在不損失效能的情況下簡化為：

```rust
const foo: [fn(&mut u32); 4] = [
  |var: &mut u32| {},
  |var: &mut u32| *var += 1,
  |var: &mut u32| *var += 2,
  |var: &mut u32| *var += 3,
];
```

由於語言中沒有任何東西能直接產生 `fn` 型別，即使是 `fn` 項目也必須經過具體化（reification）的過程。因此，為了執行這個強制轉型，rustc 還必須允許將無尺寸（unsized）閉包具體化為 `fn` 型別。此實作得益於閉包的捕獲資訊記錄在型別層級這一事實而得以簡化。

*注意：* 一旦明確指定為 `Fn` 特徵，即使閉包沒有捕獲任何變數，也無法再強制轉型為 `fn`。

```rust
let a: &Fn(u32) -> u32 = |foo: u32| { foo + 1 };
let b: fn(u32) -> u32 = *a; // Can't re-coerce
```

## 缺點
[drawbacks]: #drawbacks

此提案可能會讓 Rust 使用者不慎限制了自己的 API。以 crate 為例，一個回傳 `fn` 而非 `Fn` 的使用者可能會發現其程式碼起初能夠編譯，但當使用者之後需要捕獲變數時就會中斷：

```rust
// The specific syntax is more convenient to use
fn func_specific(&self) -> (fn() -> u32) {
  || return 0
}

fn func_general<'a>(&'a self) -> impl Fn() -> u32 {
  move || return self.field
}
```

在上述範例中，API 作者可能一開始使用較具體的函式版本，但之後因情況需要而捕獲一個變數。從 `fn` 改為 `Fn` 的變更可能是一個破壞性變更。

然而，我們確實期望 crate 作者在其他方面也能衡量其 API 的靈活性，例如在決定接受 `&self` 還是 `&mut self` 時。與上述情況類似：

```rust
fn func_specific<'a>(&'a self) -> impl Fn() -> u32 {
  move || return self.field
}

fn func_general<'a>(&'a mut self) -> impl FnMut() -> u32 {
  move || { self.field += 1; return self.field; }
}
```

這個方面可能被提案所帶來的便利性、簡潔性以及最佳化潛力所超越。

## 替代方案
[alternatives]: #alternatives

### 函式字面值語法

透過這個替代方案，Rust 使用者將能夠直接將函式綁定到變數，而不需要為函式命名。

```rust
let foo = fn() { /* do something */ };
foo();
```

```rust
const foo: [fn(&mut u32); 4] = [
  fn(var: &mut u32) {},
  fn(var: &mut u32) { *var += 1 },
  fn(var: &mut u32) { *var += 2 },
  fn(var: &mut u32) { *var += 3 },
];
```

然而這並不理想，因為這需要為 `fn` 語法賦予新的語義。此外，這樣的語法要麼需要明確的回傳型別，要麼需要對字面值回傳型別進行額外推斷。

```rust
fn(x: bool) { !x }
```

乍看之下，上述函式字面值似乎回傳 `()`。這可能會造成誤導，特別是在字面值用 `let` 綁定到變數的情況下。

與所有新語法一樣，此替代方案會帶來可發現性的障礙。閉包強制轉型可能因其直覺性而更受青睞。

### 積極最佳化

這可能不太實際，但另一個替代方案是繼續鼓勵搭配 `Fn` 特徵使用閉包，並使用靜態分析來判斷所使用的閉包何時是「簡單的」且不需要間接存取。

當然，這可能會大幅增加最佳化過程的複雜度，且缺點是程式設計師不易在不檢查程式反組譯結果的情況下驗證此行為。

## 未解決的問題
[unresolved]: #unresolved-questions

我們是否應在未來將此行為推廣，使任何實作了 `Fn` 的零大小型別都能轉換為 `fn` 指標？
