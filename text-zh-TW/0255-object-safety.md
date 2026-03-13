> 本文為 [RFC 0255](https://rust-lang.github.io/rfcs/0255-object-safety.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-09-22
- RFC PR：[rust-lang/rfcs#255](https://github.com/rust-lang/rfcs/pull/255)
- Rust Issue：[rust-lang/rust#17670](https://github.com/rust-lang/rust/issues/17670)

## 摘要

限制哪些特徵可以用來建立特徵物件。

目前，我們允許任何特徵用於特徵物件，但限制了可以在此類物件上呼叫的方法。在此，我們提議改為限制哪些特徵可以用來建立物件。儘管彈性較低，但這將帶來更好的錯誤訊息、更少令人意外的軟體演進，以及（希望能有）更好的設計。由於 DST 變更的一部分，此提議變更的動機更為強烈。

## 動機

已計劃且進行中的 DST 工作的一部分，是允許在預期特徵的地方使用特徵物件。範例：

```rust
fn foo<Sized? T: SomeTrait>(y: &T) { ... }

fn bar(x: &SomeTrait) {
    foo(x)
}
```

在 DST 之前，對 `foo` 的呼叫預期不會成功，因為 `SomeTrait` 不是一個型別，所以它無法實例化 `T`。有了 DST 這就成為可能，而且直覺上這應該可以運作（另一種方式是要求 `impl SomeTrait for SomeTrait { ... }`，但那看起來很奇怪、令人困惑，而且頗像樣板程式碼。請注意，此處的精確機制不在本 RFC 的範圍內）。

這只有在特徵是物件安全的情況下才是健全的。我們說特徵 `T` 上的方法 `m` 是物件安全的，如果在當前的 Rust 中呼叫 `x.m(...)` 是合法的，其中 `x` 的型別為 `&T`，即 `x` 是一個特徵物件。如果 `T` 中所有的方法都是物件安全的，那麼我們說 `T` 是物件安全的。

如果我們忽略這個限制，就可能允許如下程式碼：

```rust
trait SomeTrait {
    fn foo(&self, other: &Self) { ... } // assume self and other have the same concrete type
}

fn bar<Sized? T: SomeTrait>(x: &T, y: &T) {
    x.foo(y); // x and y may have different concrete types, pre-DST we could
        // assume that x and y had the same concrete types.
}

fn baz(x: &SomeTrait, y: &SomeTrait) {
    bar(x, y) // x and y may have different concrete types
}
```

本 RFC 提議在建立特徵物件時強制執行物件安全性，而非在呼叫特徵物件上的方法時或在嘗試匹配特徵時才檢查。這使得方法呼叫和在泛型程式碼中使用特徵物件都更加簡單。缺點是這使 Rust 的彈性降低，因為並非所有特徵都可以用來建立特徵物件。

此提議改善了軟體演進：想像向一個先前物件安全的特徵添加一個非物件安全的方法。使用此提議，你會在建立特徵物件的所有地方得到錯誤。錯誤會解釋為什麼無法建立特徵物件，並準確指出是哪個方法有問題以及原因。如果沒有此提議，你得到的唯一錯誤會是在特徵物件與泛型呼叫一起使用的地方，而且會是類似「型別錯誤：SomeTrait 沒有實作 SomeTrait」的訊息——沒有任何指示說非物件安全的方法是罪魁禍首，只有特徵匹配失敗。

此提議的另一個優點是，它意味著所有方法呼叫都可以改寫為等價的 [UFCS] 呼叫。這簡化了「核心語言」，並使方法分派記法——其中涉及一些非平凡的推斷——成為更明確的 UFCS 記法的一種「語法糖」。

## 詳細設計

為了精確說明物件安全性，一個物件安全的方法必須滿足以下條件之一：

* 要求 `Self : Sized`；或者，
* 滿足以下所有條件：
  * 不得有任何型別參數；且，
  * 必須有一個型別為 `Self` 或解參照到 `Self` 型別的接收者；
    - 目前，這意味著 `self`、`&self`、`&mut self` 或 `self: Box<Self>`，
      但最終應該擴展到自訂型別，如
      `self: Rc<Self>` 等。
  * 不得使用 `Self`（未來，當我們允許接收者使用任意型別時，`Self` 只能用於接收者的型別，且僅在允許 `Sized?` 型別的地方）。

一個特徵是物件安全的，如果以下所有條件都成立：

* 其所有方法都是物件安全的；且，
* 該特徵不要求 `Self : Sized`（另見 [RFC 546]）。

當一個指向具體型別的指標運算式被強制轉換為特徵物件時，編譯器會檢查該特徵是否是物件安全的（除了通常檢查具體型別是否實作了該特徵之外）。如果特徵不是物件安全的，則會產生錯誤。

請注意，即使特徵的某些方法使用了物件接收者不支援的功能，該特徵仍然可以是物件安全的。當嘗試使用這些功能的程式碼只有在 `Self` 型別為 `Sized` 時才能運作時，就是這種情況。這就是為什麼所有要求 `Self:Sized` 的方法可以免於一般規則的約束。這也是為什麼允許按值傳遞 self 的方法，因為目前無法按值傳遞一個未定大小的型別（儘管我們認為這是一個有用的未來擴展）。

## 缺點

這是一個破壞性變更，禁止了一些目前合法的安全程式碼。這可以透過兩種方式解決：拆分特徵，或在無法與物件一起使用的方法上添加 `where Self:Sized` 子句。

### 問題範例

以下是一個非物件安全的特徵範例：

```rust
trait SomeTrait {
    fn foo(&self) -> int { ... }

    // Object-safe methods may not return `Self`:
    fn new() -> Self;
}
```

### 拆分特徵

一個選項是將特徵拆分為物件安全和非物件安全的部分。我們希望這將帶來更好的設計。我們不確定這會影響多少程式碼，如果有相關數據就好了。

```rust
trait SomeTrait {
    fn foo(&self) -> int { ... }
}

trait SomeTraitCtor : SomeTrait {
    fn new() -> Self;
}
```

### 添加 where 子句

有時添加第二個特徵感覺太過於小題大做。在這種情況下，通常可以選擇簡單地在特徵中違反物件安全性規則的方法上添加 `where Self:Sized` 子句。

```rust
trait SomeTrait {
    fn foo(&self) -> int { ... }

    fn new() -> Self
        where Self : Sized; // this condition is new
}
```

這樣做有道理的原因是，如果有人寫了一個泛型函式，其型別參數 `T` 可能涵蓋特徵物件，那麼該型別參數必須宣告為 `?Sized`，因此無法存取 `new` 方法：

```rust
fn baz<T:?Sized+SomeTrait>(t: &T) {
    let v: T = SomeTrait::new(); // illegal because `T : Sized` is not known to hold
}
```

然而，如果有人寫了一個具有有大小的型別參數的函式，該函式永遠不可能是特徵物件，那麼 `new` 函式就可以使用。

```rust
fn baz<T:SomeTrait>(t: &T) {
    let v: T = SomeTrait::new(); // OK
}
```

## 替代方案

我們可以繼續檢查方法而非特徵是否是物件安全的。在檢查函式呼叫的型別參數約束時（當函式以特徵物件呼叫時），我們可以在檢查實際型別參數是否滿足形式約束時，同時檢查所有方法是否是物件安全的。如果約束已滿足但特徵不是物件安全的，我們或許可以給出不同的錯誤訊息。

我們未來可能使用更細粒度的推理，允許更多非物件安全的方法出現在特徵中。例如，我們可能允許 `fn foo() -> Self`，因為它（隱含地）要求 `Self` 是有大小的。同樣，我們可能允許超越僅有大小性的其他測試。任何此類擴展都是向後相容的。

## 未解決的問題

無。

## 編輯記錄

* 2014-02-09。由 Nicholas Matsakis 編輯，(1) 加入物件安全特徵不得要求 `Self:Sized` 的需求，以及 (2) 指定方法可以包含 `where Self:Sized` 以克服物件安全性限制。

[UFCS]: 0132-ufcs.md
[RFC 546]: 0546-Self-not-sized-by-default.md
