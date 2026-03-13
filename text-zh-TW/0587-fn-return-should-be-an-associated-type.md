> 本文為 [RFC 0587](https://rust-lang.github.io/rfcs/0587-fn-return-should-be-an-associated-type.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2015-01-22
- RFC PR：[rust-lang/rfcs#587](https://github.com/rust-lang/rfcs/pull/587)
- Rust Issue：[rust-lang/rust#21527](https://github.com/rust-lang/rust/issues/21527)

## 摘要

Fn 特徵應該被修改，使回傳型別成為關聯型別。

## 動機

最有力的理由是這樣做可以允許以下這類的 impl（範例來自 @alexcrichton）：

```rust
impl<R,F> Foo for F : FnMut() -> R { ... }
```

這個 impl 目前是不合法的，因為參數 `R` 未被約束。（這也影響到我嘗試加入變異性的工作，同樣的原因會需要為 `R` 加上「幻影資料」標註；但該 RFC 尚未準備好。）

另一個相關的理由是，它通常可以減少型別參數的數量。不需要為回傳型別設定獨立的型別參數，而是可以使用關聯型別投影 `F::Output`。以標準函式庫的 `Map` 型別為例：

```rust
struct Map<A,B,I,F>
    where I : Iterator<Item=A>,
          F : FnMut(A) -> B,
{
    ...
}

impl<A,B,I,F> Iterator for Map<A,B,I,F>
    where I : Iterator<Item=A>,
          F : FnMut(A) -> B,
{
    type Item = B;
    ...
}
```

這個型別可以等價地寫成：

```rust
struct Map<I,F>
    where I : Iterator, F : FnMut<(I::Item,)>
{
    ...
}

impl<I,F> Iterator for Map<I,F>,
    where I : Iterator,
          F : FnMut<(I::Item,)>,
{
    type Item = F::Output;
    ...
}
```

這個範例突顯了關於 `()` 記法的一個微妙之處，將在下文說明。

## 詳細設計

該設計已經實作完成。你可以在[這個 pull request][this pull request] 中看到。Fn 特徵被修改為如下形式：

```rust
trait Fn<A> {
    type Output;
    fn call(&self, args: A) -> Self::Output;
}
```

其他特徵也以類似的方式修改。

[this pull request]: https://github.com/rust-lang/rust/pull/21019

### 括號記法

簡寫 `Foo(...)` 會展開為 `Foo<(...), Output=()>`。簡寫 `Foo(..) -> B` 會展開為 `Foo<(...), Output=B>`。這意味著如果你使用括號記法，就必須提供回傳型別（可以是新的型別參數）。如果你希望不指定回傳型別，就必須使用角括號記法。（注意，對 Fn 特徵使用角括號記法目前受到功能閘門的限制，如[此處所述][18875]。）

[18875]: https://github.com/rust-lang/rust/issues/18875

這可以在引言中的 `Map` 範例裡看到。那裡使用了 `<>` 記法，使 `F::Output` 保持未繫結：

```rust
struct Map<I,F>
    where I : Iterator, F : FnMut<(I::Item,)>
```

另一種做法是保留型別參數 `B`：

```rust
struct Map<B,I,F>
    where I : Iterator, F : FnMut(I::Item) -> B
```

或者從型別定義中移除 `F` 的約束，只在 impl 中使用：

```rust
struct Map<I,F>
    where I : Iterator
{
    ...
}

impl<B,I,F> Iterator for Map<I,F>,
    where I : Iterator,
          F : FnMut(I::Item) -> B
{
    type Item = F::Output;
    ...
}
```

請注意，如果沒有這個變更，最後這個選項是不合法的，因為 impl 上的型別參數 `B` 會是未被約束的。

## 缺點

### 無法僅基於回傳型別進行多載

這個變更意味著你無法透過多載索引來「模擬」像 `Default` 這樣的特徵：

```rust
trait Default {
    fn default() -> Self;
}
```

也就是說，我無法做到像以下這樣的事情：

```rust
struct Defaulty;
impl<T:Default> Fn<()> for Defaulty {
    type Output = T;

    fn call(&self) -> T {
        Default::default()
    }
}
```

這是不可能的，因為 impl 的型別參數 `T` 未被約束。

這似乎不是一個特別嚴重的限制。多載呼叫記法在各方面已經不如完整的特徵那麼通用（例如，它缺乏定義一個總是 panic 的閉包的能力；也就是說，`!` 記法不是一個型別，因此像 `FnMut() -> !` 這樣的寫法是不合法的）。基於回傳型別進行多載的能力並未被移除，只是不能透過多載運算子來模擬。

## 替代方案

### 用特殊語法表示缺少 `Output` 繫結

與其讓人們使用角括號來省略 `Output` 繫結，我們可以為此目的引入某種特殊語法。例如，`FnMut() -> ?` 可以脫糖為 `FnMut<()>`（而 `FnMut()` 單獨使用則脫糖為 `FnMut<(), Output=()>`）。最常被建議的是 `FnMut() -> _`，但這在函式上下文中已有既定含義（其中 `_` 代表一個新的型別變數）。

### 改變 `FnMut()` 的含義使其不繫結輸出

我們可以讓 `FnMut()` 脫糖為 `FnMut<()>`，從而要求明確寫出 `FnMut() -> ()` 來將回傳型別繫結為 unit。這感覺令人意外且不一致。
