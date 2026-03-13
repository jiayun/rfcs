> 本文為 [RFC 0198](https://rust-lang.github.io/rfcs/0198-slice-notation.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-09-11
- RFC PR #: [rust-lang/rfcs#198](https://github.com/rust-lang/rfcs/pull/198)
- Rust Issue #: [rust-lang/rust#17177](https://github.com/rust-lang/rust/issues/17177)

## 摘要

本 RFC 新增了*重載切片記號*：

- `foo[]` 對應 `foo.as_slice()`
- `foo[n..m]` 對應 `foo.slice(n, m)`
- `foo[n..]` 對應 `foo.slice_from(n)`
- `foo[..m]` 對應 `foo.slice_to(m)`
- 以上所有形式的 `mut` 變體

透過兩個新的特徵：`Slice` 與 `SliceMut`。

本提案也將範圍 `match` 模式的記號改為 `...`，以表示它們是包含端點的，而切片中的 `..` 則是不包含端點的。

## 動機

引入此功能有兩個主要動機。

### 人體工學

切片操作，尤其是 `as_slice`，是對向量及許多其他類型容器非常常見且基本的操作。我們已有透過 `Index` 特徵進行索引的記號，本 RFC 基本上是對該努力的延伸。

`as_slice` 運算子特別重要。自從我們在強制轉型中取消自動切片後，顯式的 `as_slice` 呼叫變得極為普遍，是
[人體工學/第一印象](https://github.com/rust-lang/rust/issues/14983)
問題中排名靠前的一個。有幾種其他方法可以解決這個特定問題，但這些替代方案有各自的缺點，將在下方討論（請見「替代方案」）。

### 錯誤處理慣例

我們正逐漸走向類似 Python 的方式，在這種方式中，`foo[n]` 這樣的記號會在 `n` 超出範圍時呼叫 `fail!`，而像 `get` 這樣對應的方法則回傳 `Option` 值而非失敗。透過為切片提供類似的記號，我們為在整個類向量 API 中遵循相同慣例開啟了大門。

## 詳細設計

此設計是對 `Index` 特徵設計的直接延伸。我們引入兩個新特徵，分別用於不可變和可變切片：

```rust
trait Slice<Idx, S> {
    fn as_slice<'a>(&'a self) -> &'a S;
    fn slice_from(&'a self, from: Idx) -> &'a S;
    fn slice_to(&'a self, to: Idx) -> &'a S;
    fn slice(&'a self, from: Idx, to: Idx) -> &'a S;
}

trait SliceMut<Idx, S> {
    fn as_mut_slice<'a>(&'a mut self) -> &'a mut S;
    fn slice_from_mut(&'a mut self, from: Idx) -> &'a mut S;
    fn slice_to_mut(&'a mut self, to: Idx) -> &'a mut S;
    fn slice_mut(&'a mut self, from: Idx, to: Idx) -> &'a mut S;
}
```

（注意，此處的可變命名是即將到來的命名慣例變更的一部分，將在另一份 RFC 中說明。）

這些特徵將用於解譯以下記號：

*不可變切片*

- `foo[]` 對應 `foo.as_slice()`
- `foo[n..m]` 對應 `foo.slice(n, m)`
- `foo[n..]` 對應 `foo.slice_from(n)`
- `foo[..m]` 對應 `foo.slice_to(m)`

*可變切片*

- `foo[mut]` 對應 `foo.as_mut_slice()`
- `foo[mut n..m]` 對應 `foo.slice_mut(n, m)`
- `foo[mut n..]` 對應 `foo.slice_from_mut(n)`
- `foo[mut ..m]` 對應 `foo.slice_to_mut(m)`

與 `Index` 相同，使用此記號時會像方法呼叫一樣自動解除引用。因此，若 `T` 實作了 `Slice<uint, [U]>`，且 `s: Smaht<T>`，則 `s[]` 可以編譯，且型別為 `&[U]`。

請注意，切片是「不包含端點的」（因此 `[n..m]` 是區間 `n <= x < m`），而 `match` 模式中的 `..` 是「包含端點的」。為了避免混淆，我們提議將 `match` 記號改為 `...`，以體現此差異。之所以選擇改變記號而非改變解釋，是因為不包含端點（或包含端點）的解釋分別是切片（或模式配對）的正確預設值。

### 記號的設計理由

選用方括號進行切片是顯而易見的：它與我們的索引記號一致，而切片和索引密切相關。

其他一些語言（如 Python、Go 以及 Fortran）在切片記號中使用 `:` 而非 `..`。此處選擇 `..` 受到其在 Rust 其他地方使用的影響，例如固定長度陣列型別 `[T, ..n]`。切片使用 `..` 在 Perl 和 D 語言中都有先例。

更多程式語言中切片記號歷史，請參見 [Wikipedia](http://en.wikipedia.org/wiki/Array_slicing)。

#### `mut` 限定詞

在提議的切片記號中使用 `mut` 作為限定詞，但索引記號卻不這樣做，可能令人感到驚訝。原因在於索引包含隱式解除引用。若 `v: Vec<Foo>`，則 `v[n]` 的型別是 `Foo`，而非 `&Foo` 或 `&mut Foo`。因此，若想透過索引取得可變引用，需要寫 `&mut v[n]`。更廣泛地說，這讓我們能在解析可變性之前先進行解析/型別檢查。

這種對 `Index` 的處理符合 C 語言的傳統，並讓我們可以寫 `v[0] = foo` 而不是 `*v[0] = foo`。

另一方面，這種方法對切片而言是有問題的，因為一般情況下它會產生一個無大小型別（在 DST 下），而且切片的目的本來就是給你一個指示切片大小的胖指標，我們不希望立即解除引用它。但結果就是我們需要在取得切片時預先知道其可變性，因為這決定了運算式的型別。

## 缺點

主要缺點是增加了語言語法的複雜性。這似乎是次要的，特別是因為此處的記號基本上是在「完成」 `Index` 特徵已開始的工作。

### 設計的限制

與 `Index` 特徵一樣，這強制要求結果必須是透過 `&` 的引用，這可能排除某些切片的泛化可能。

解決這個問題的一種方法是讓切片方法接受 `self`（按值），而不是 `&self`，並相應地在 `&T` 而非 `T` 上實作該特徵。這種方法在長期內是否可行，將取決於方法解析和自動引用的最終規則。

一般而言，特徵系統在特徵可以應用於型別 `T` 而非借用型別 `&T` 時效果最好。最終，若 Rust 獲得高階型別（HKT），我們可以將特徵中的切片型別 `S` 改為高階型別，使其成為由生命週期索引的型別*族*。然後我們可以將回傳值中的 `&'a S` 替換為 `S<'a>`。未來應該可以透過使用新特徵（比如 `IndexHKT`）的毯式實作，從當前的 `Index` 和 `Slice` 特徵設計過渡到 HKT 版本，而不破壞向後相容性（對於已實作舊特徵的型別提供毯式實作）。

## 替代方案

對於改善 `as_slice` 的人體工學，有兩種主要替代方案。

### 強制轉型：自動切片

一種可能性是重新引入某種自動切片的強制轉型。
我們曾經有從（以今日術語來說）`Vec<T>` 到 `&[T]` 的強制轉型。由於我們不再將擁有所有權的值強制轉型為借用值，我們現在可能會想要 `&Vec<T>` 到 `&[T]` 的強制轉型：

```rust
fn use_slice(t: &[u8]) { ... }

let v = vec!(0u8, 1, 2);
use_slice(&v)           // automatically coerce here
use_slice(v.as_slice()) // equivalent
```

不幸的是，新增這樣的強制轉型需要在以下選項中做出選擇：

* 將強制轉型與 `Vec` 和 `String` 綁定。這將重新引入對這些純函式庫型別的特殊處理，這意味著其他支援切片的函式庫型別將無法受益（違背了 DST 的部分目的）。

* 透過特徵使強制轉型可擴展。然而，這是打開潘朵拉魔盒：這個機制很可能被（濫）用於在強制轉型期間執行任意程式碼，使得任何呼叫 `foo(a, b, c)` 都可能涉及執行程式碼來預處理每個參數。雖然我們最終可能需要這樣的使用者可擴展強制轉型，但這是一個需要付出很多潛在代價的*重大*步驟，在對程式碼進行推理時有很多潛在的負面影響，因此我們應該先追求更保守的解決方案。

### Deref

另一種可能性是讓 `String` 實作 `Deref<str>`，讓 `Vec<T>` 實作 `Deref<[T]>`，等 DST 完成後。這樣做將允許顯式的強制轉型，例如：

```rust
fn use_slice(t: &[u8]) { ... }

let v = vec!(0u8, 1, 2);
use_slice(&*v)          // take advantage of deref
use_slice(v.as_slice()) // equivalent
```

然而，這樣做至少有兩個缺點：

* 目前還不清楚方法解析規則最終將如何與 `Deref` 互動。特別是，有一個主要的提案是：對於智慧指標 `s: Smaht<T>`，當呼叫 `s.m(...)` 時，只考慮 `Smaht<T>` 的*固有*方法 `m`；*特徵*方法只考慮最大解除引用後的值 `*s`。

  採用這樣的解析策略，為 `Vec` 實作 `Deref` 將使得除了透過 UFCS 之外，無法在 `Vec` 型別上使用特徵方法，嚴重限制了程式設計師為 `Vec` 實作新特徵的能力。

* 將 `Vec` 視為切片的智慧指標，並如上所示使用 `&*v` 的想法，對於如此基本的型別來說有些違反直覺。

最終，切片的記號無論如何都因其本身的優點而值得引入，如果它能消除為 `Vec` 和 `String` 實作 `Deref` 的需要，那就更好了。
