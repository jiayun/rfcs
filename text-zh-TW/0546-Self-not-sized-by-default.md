> 本文為 [RFC 0546](https://rust-lang.github.io/rfcs/0546-Self-not-sized-by-default.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2015-01-03
- RFC PR：[rust-lang/rfcs#546](https://github.com/rust-lang/rfcs/pull/546)
- Rust Issue：[rust-lang/rust#20497](https://github.com/rust-lang/rust/issues/20497)

## 摘要

1. 移除特徵上隱式宣告的 `Self` 參數的 Sized 預設約束。
2. 使繼承自 Sized 的特徵成為「物件不安全」的。

## 動機

主要動機是讓特徵物件 `SomeTrait` 能夠實作特徵 `SomeTrait`。這是強制物件安全性的設計目標，但有一個被忽略的細節，本 RFC 旨在修正它。

次要動機包括：

- 為特徵提供更高的通用性，使其適用於動態大小型別。
- 消除令人困惑且不規則的 `impl Trait for ?Sized` 語法。
- 避免 `?Sized` 預設是否像其他出現在類似位置的超特徵約束一樣被繼承的問題。

此變更已被實作。標準函式庫中的影響相當小，因為該預設僅影響預設方法實作。

## 詳細設計

目前，所有型別參數預設都是 Sized 的，包括作為特徵定義一部分的隱式 `Self` 參數。為了避免 `Self` 上的預設 Sized 約束，可以如下宣告特徵（此範例使用 [RFC 490] 中接受但尚未實作的語法）：

```rust
trait Foo for ?Sized { ... }
```

這個語法在語言中沒有其他先例。人們可能會預期寫成：

```rust
trait Foo : ?Sized { ... }
```

然而，將 `?Sized` 放在超特徵列表中會引發關於繼承的尷尬問題。當然，在早期嘗試這種語法時，我們發現 `?Sized` 約束被子特徵「繼承」是非常令人驚訝的。同時，繼承也毫無意義，因為 `?Sized` 標記所表達的只是「不要加上 Sized」，而你無法繼承某個東西的缺席。讓特徵預設不繼承自 Sized 可以完全避開這個問題，也不需要特殊語法來抑制（現已不存在的）預設行為。

移除預設約束還有一個好處，就是讓特徵預設適用於更多型別。一個特別有用的案例是特徵物件。我們正朝著一個目標努力，讓特徵 `Foo` 的特徵物件始終實作特徵 `Foo`。因為型別 `Foo` 是一個未定大小的型別，如果 `Foo` 繼承自 Sized（因為在這種情況下，每個實作 `Foo` 的型別也必須是 Sized 的），這自然是不可能的。

此變更的影響在目前的規則下是極小的。這是因為它只影響預設方法實作。在任何實際的 impl 中，`Self` 型別被綁定到一個具體型別，因此已知該型別是否為 Sized。此變更已被實作，因此影響範圍可以在[此分支]上看到（具體而言，[此提交]包含了標準函式庫的影響範圍）。同一分支也實作了讓每個特徵物件 `Foo` 實作特徵 `Foo` 所需的變更。

[RFC 255]: https://github.com/rust-lang/rfcs/blob/master/text/0255-object-safety.md
[RFC 490]: https://github.com/rust-lang/rfcs/blob/master/text/0490-dst-syntax.md
[此分支]: https://github.com/nikomatsakis/rust/tree/impl-trait-for-trait-2
[此提交]: https://github.com/nikomatsakis/rust/commit/d08a08ab82031b6f935bdaf160a28d9520ded1ab

## 缺點

如果我們採用此 RFC，`Self` 參數將與其他型別參數不一致。我們認為這是可以接受的，因為它在語法上已經以其他方式區分開來（例如，它不需要宣告），且好處是相當可觀的。

## 替代方案

- 維持 `Self` 現狀。無論如何都必須對物件安全性進行變更，這意味著要讓特徵物件 `Foo` 實作特徵 `Foo`，就必須宣告為 `trait Foo for Sized?`。實際上，即使只是建立特徵物件 `Foo` 也需要如此。這似乎是一個難以承受的負擔，因此採用此設計選擇似乎意味著要撤回所有特徵物件實作其各自特徵的決定（[RFC 255]）。

- 完全移除 Sized 預設約束。這種方法更純粹，但標注負擔相當大。我們持續實驗，希望找到一個替代目前全面預設的方案，但到目前為止尚未成功（除了進行全域推斷的想法之外）。

## 未解決的問題

- 無。
