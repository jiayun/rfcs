> 本文為 [RFC 1156](https://rust-lang.github.io/rfcs/1156-adjust-default-object-bounds.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2015-06-04
- RFC PR: [rust-lang/rfcs#1156](https://github.com/rust-lang/rfcs/pull/1156)
- Rust Issue: [rust-lang/rust#26438](https://github.com/rust-lang/rust/issues/26438)

## 摘要

調整物件預設界限演算法，以處理 `&'x Box<Trait>` 和 `&'x Arc<Trait>` 等情況。現有演算法會預設為 `&'x Box<Trait+'x>`。提案中的修改是預設為 `&'x Box<Trait+'static>`。

注意：這是一個**破壞性變更**。此變更已[實作][branch]並評估其影響。結果[發現][crater]在 `crates.io` 上**沒有根迴歸**。儘管如此，為了將影響降至最低，本 RFC 提議按以下方式分階段導入此變更：

- 在 Rust 1.2 中，將對在預設值變更後會發生破壞的程式碼發出警告。此警告可以透過使用明確的界限來停用。只有在未來無論如何都需要明確界限的情況下，才會發出警告。
- 在 Rust 1.3 中，此變更將永久生效。屆時尚未更新的任何程式碼將發生破壞。

## 動機

當我們制定預設物件界限時，[RFC 599] 指定 `&'x Box<Trait>`（以及 `&'x mut Box<Trait>`）應展開為 `&'x Box<Trait+'x>`（以及 `&'x mut Box<Trait+'x>`）。這與出現在參考之外的 `Box` 型別（例如 `Box<Trait>`）形成對比，後者預設使用 `'static`（`Box<Trait+'static>`）。做出這個決定是因為這意味著以下方式撰寫的函式可以接受最廣泛的可能物件集合：

```rust
fn foo(x: &Box<Trait>) {
}
```

特別是在目前的預設值下，`foo` 可以接受一個參考了借用資料的物件。由於 `foo` 是透過參考接受參數，這似乎是一個好規則。然而，實際經驗顯示並非如此（請參閱下文中遇到的一些問題）。

本 RFC 提議修改預設物件界限規則，使得預設值從包含特徵物件的最內層型別中取得。如果沒有這樣的型別，預設值為 `'static`。如果型別是一個參考（例如 `&'r Trait`），則預設值為該參考的生命週期 `'r`。否則，該型別在實際中必然是某個使用者宣告的型別，而預設值從宣告中取得：如果型別宣告了生命週期界限，則使用此生命週期界限，否則使用 `'static`。這意味著（例如）`&'r Box<Trait>` 將預設為 `&'r Box<Trait+'static>`，而 `&'r Ref<'q, Trait>`（來自 `RefCell`）將預設為 `&'r Ref<'q, Trait+'q>`。

### 目前預設值的問題

**相同型別，不同展開。** 一個相當可預期的問題是：目前的預設值意味著相同的型別會根據其出現位置而有不同的解釋。這是我們通常努力避免的情況。舉例來說，以下程式碼[將無法通過型別檢查](http://is.gd/Yaak1l)：

```rust
trait Trait { }

struct Foo {
    field: Box<Trait>
}

fn do_something(f: &mut Foo, x: &mut Box<Trait>) {
    mem::swap(&mut f.field, &mut *x);
}
```

儘管 `x` 是對 `Box<Trait>` 的參考，且 `field` 的型別也是 `Box<Trait>`，但展開結果不同。`x` 展開為 `&'x mut Box<Trait+'x>`，而欄位展開為 `Box<Trait+'static>`。一般而言，我們嘗試確保如果型別在型別定義和函式定義中*完全相同地書寫*，那麼這兩個型別是相等的（注意函式定義允許省略在型別中不能省略的東西，因此某些可以在函式定義中輸入的型別，如 `&i32`，不能出現在型別定義中）。

當然，`Trait` 型別本身也是如此，它在不同的語境中以相同方式出現卻被以不同方式展開。這在這裡不是問題，因為 `Trait` 型別是未定大小的，這意味著它無法被交換或移動，因此避免了型別不匹配的主要來源。

**心智模型。** 一般而言，較新規則的心智模型似乎更簡單：一旦你將特徵物件移入堆積（透過 `Box` 或 `Arc`），就必須明確指出它是否可以包含借用資料。只要你透過參考操作，就不必這樣做。相比之下，目前的規則更加微妙，因為堆積中的物件如果你有一個指向該 box 的參考，仍然可以接受借用資料。

**與 dropck 規則的不良互動。** 在實作 [RFC 769] 指定的較新 dropck 規則時，我們發現了一個[相當微妙的問題]，會在目前的預設值下出現。確切的問題在下方的附錄中詳細說明，但 TL;DR 是：如果你希望傳遞一個裝箱物件的陣列，目前的預設值可能會造成積極傷害，從而迫使你指定明確的生命週期，而較新的預設值則會做出合理的處理。

## 詳細設計

RFC 599 中關於使用者定義型別的規則修改如下（未更動的文字以斜體標示）：

- *如果 `SomeType` 包含單一形如 `T:'a` 的 where 子句，其中 `T` 是 `SomeType` 上的某個型別參數，`'a` 是某個生命週期，則作為 `T` 值提供的型別將具有 `'a` 的預設物件界限。一個例子是 `std::cell::Ref`：像 `Ref<'x, X>` 這樣的用法會將出現在 `X` 中的物件型別的預設值改為 `'a`。*
- 如果 `SomeType` 不包含任何形如 `T:'a` 的 where 子句，則使用「基本預設值」。基本預設值取決於整體語境：
  - 在函式主體中，基本預設值是一個新的推斷變數。
  - 在函式主體之外，例如在函式簽名中，基本預設值是 `'static`。
  因此 `Box<X>` 中的 `X` 通常會預設為 `'static`，無論它是否出現在 `&` 之下。
  （注意在函式主體中，推斷足夠強大，如果 `'static` 是必要的界限，就會採用 `'static`，或者如果較寬鬆的界限有幫助，就會採用較寬鬆的界限。）
- *如果 `SomeType` 包含多個形如 `T:'a` 的 where 子句，則預設值被清除，需要明確的生命週期界限。標準函式庫中沒有已知的此類範例，因為這種情況在實際中很少出現。*

## 時程與破壞性變更影響

這是一個破壞性變更，因此我們有責任評估影響並描述一個使變更盡可能順暢的程序。此變更的一個優點是它只影響*預設值*，這意味著總是可以透過在新舊編譯器存在分歧的情況下避免使用預設值，來撰寫在變更前後都能編譯的程式碼。

此變更的估計影響非常低，原因有兩個：
- 最近對 crates.io 的測試發現此變更[沒有造成任何迴歸][crater]（但是，在 Rust 1.0 之前的[一次先前運行][previous run]發現了 8 個迴歸）。
- 此功能最近才在 Rust 1.0 中穩定化（且只在發布週期接近尾聲時才加入），因此在 crates.io 之外尚未有時間形成大量相依程式碼。

儘管如此，為了將影響降至最低，本 RFC 提議按以下方式分階段導入此變更：

- 在 Rust 1.2 中，將對在預設值變更後會發生破壞的程式碼發出警告。此警告可以透過使用明確的界限來停用。只有在未來無論如何都需要明確界限的情況下，才會發出警告。
  - 具體來說，凡是寫成 `&Box<Trait>` 而其中（裝箱的）特徵物件可能包含參考的型別，現在應寫成 `&Box<Trait+'a>` 以停用警告。
- 在 Rust 1.3 中，此變更將永久生效。屆時尚未更新的任何程式碼將發生破壞。

## 缺點

主要缺點是這是一個破壞性變更，如前一節所討論。

## 替代方案

保留目前的設計及其已知缺點。

## 未解決的問題

無。

## 附錄：dropck 問題的詳細說明

本附錄詳細說明所發現的與 dropck 的棘手互動問題。問題出現在你有一個函式希望接受一個可變物件切片的情況，如下所示：

```rust
fn do_it(x: &mut [Box<FnMut()>]) { ... }
```

這裡使用 `&mut [..]` 是因為物件是 `FnMut` 物件，因此需要 `&mut self` 來呼叫。這個函式接著被展開為：

```rust
fn do_it<'x>(x: &'x mut [Box<FnMut()+'x>]) { ... }
```

呼叫者可能會嘗試這樣呼叫這個函式：

```rust
do_it(&mut [Box::new(val1), Box::new(val2)])
```

不幸的是，這段程式碼無法編譯——事實上，由於 dropck 和變異性之間的棘手互動，在不修改 `do_it` 定義的情況下無法使其編譯。問題在於 dropck 要求 box 中的所有資料必須嚴格地比 box 的擁有者存活更長。這是為了防止循環內容。因此，物件的型別必須是 `Box<FnMut()+'R>`，其中 `'R` 是某個嚴格地比陣列本身（作為物件的擁有者）存活更長的 region。然而，`do_it` 的簽名要求對陣列的參考與其中的特徵物件具有相同的生命週期（而且由於這是一個 `&mut` 參考因而是不變的，不允許近似）。這意味著陣列必須至少存活 region `'R` 那麼長。但我們將 region `'R` 定義為比陣列存活更長的某個 region，因此我們陷入了困境。

解決方案是以下面兩種方式之一修改 `do_it` 的定義：

```rust
// Use explicit lifetimes to make it clear that the reference is not
// required to have the same lifetime as the objects themselves:
fn do_it1<'a,'b>(x: &'a mut [Box<FnMut()+'b>]) { ... }

// Specifying 'static is easier, but then the closures cannot
// capture the stack:
fn do_it2(x: &'a mut [Box<FnMut()+'static>]) { ... }
```

在提議的 RFC 下，`do_it2` 將是預設值。如果想使用生命週期，則必須使用 `do_it1` 中所示的明確生命週期覆寫。這與「一旦你將物件裝箱，就必須添加標注才能使其包含借用資料」的心智模型一致。

[RFC 599]: 0599-default-object-bound.md
[RFC 769]: 0769-sound-generic-drop.md
[rather subtle problem]: https://github.com/rust-lang/rust/pull/25212#issuecomment-100244929
[crater]: https://gist.github.com/brson/085d84d43c6a9a8d4dc3
[branch]: https://github.com/nikomatsakis/rust/tree/better-object-defaults
[previous run]: https://gist.github.com/brson/80f9b80acef2e7ab37ee
[RFC 1122]: https://github.com/rust-lang/rfcs/pull/1122
