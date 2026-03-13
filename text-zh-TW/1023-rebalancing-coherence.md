> 本文為 [RFC 1023](https://rust-lang.github.io/rfcs/1023-rebalancing-coherence.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`fundamental_attribute`
- 開始日期：2015-03-27
- RFC PR：[rust-lang/rfcs#1023](https://github.com/rust-lang/rfcs/pull/1023)
- Rust Issue：[rust-lang/rust#23086](https://github.com/rust-lang/rust/issues/23086)

## 摘要

本 RFC 提議兩項規則變更：

1. 修改孤兒規則，使得遠端特徵的 impl 必須包含一個本地型別，該型別需為當前 crate 中定義的 struct/enum/trait `LT = LocalTypeConstructor<...>` 或對本地型別的參考 `LT = ... | &LT | &mut LT`。
2. 限制負向推理，使其同樣遵守孤兒規則。
3. 引入一個不穩定的 `#[fundamental]` 屬性，可用於在特定情況下擴展上述規則（詳見下文）。

## 動機

現行孤兒規則的設計方向是盡可能允許遠端特徵的 impl。正如常見的情況，賦予一方權力（在此例中為下游 crate）同時也意味著剝奪另一方的權力（在此例中為上游 crate）。問題在於，由於一致性的限制，定義 impl 的能力是一場零和遊戲：每一個在子 crate 中合法新增的 impl，同時也是父 crate 無法新增的 impl，否則可能會破壞下游 crate。這些問題的詳細說明[請見此處](https://gist.github.com/nikomatsakis/bbe6821b9e79dd3eb477)；本 RFC 不會詳細討論這些問題，但會重現該文件中的一些範例。

本 RFC 提議一項調整，試圖在下游和上游 crate 的需求之間取得平衡。特別是，我們希望保留上游 crate 為其定義的特徵新增 impl 的能力，同時仍允許下游 crate 定義它們所需的 impl。

在探索這個問題的過程中，我們發現在實務上，遠端 impl 幾乎總是與本地型別或對本地型別的參考相關聯。例如，以下是 `Vec` 定義中的一些 impl：

```rust
// 與 Vec<T> 相關聯
impl<T> Send for Vec<T>
    where T: Send

// 與 &Vec<T> 相關聯
impl<'a,T> IntoIterator for &'a Vec<T>
```

基於此，我們提議限制遠端 impl，要求它們包含一個在當前 crate 中定義的型別或對當前 crate 中定義型別的參考。這比現行定義更加嚴格，現行定義僅要求本地型別出現在*某處*。因此，例如在此定義下，`MyType` 和 `&MyType` 會被視為本地的，但 `Box<MyType>`、`Option<MyType>` 和 `(MyType, i32)` 則不會。

此外，我們限制*負向推理*的使用，使其遵守孤兒規則。也就是說，正如一個 crate 不能定義 `Type: Trait` 的 impl 除非 `Type` 或 `Trait` 是本地的，它也不能依賴 `Type: !Trait` 成立除非 `Type` 或 `Trait` 是本地的。

這兩項變更合在一起，只會導致極少的程式碼破壞，同時保留了大量以向後相容方式新增 impl 的自由。然而，它們還不足以編譯所有最受歡迎的 cargo crate（儘管幾乎成功了）。因此，我們提議一個簡單的、不穩定的屬性 `#[fundamental]`（如下所述），可用於擴展系統以適應一些額外的模式和型別。這個屬性是不穩定的，因為目前尚不清楚它是否足夠，或是否需要進一步泛化；這部分設計可以被視為某種程度上的不完整，我們預期在 1.0 發布後根據觀察結果來最終確定。

### 實際影響

#### 對父 crate 的影響

當你首次定義一個特徵時，你同時必須決定該特徵是否應該有 (a) 對所有 `T` 的全面 impl 以及 (b) 對參考的全面 impl。這些全面 impl 無法在之後新增而不進行主版本升級，因為這可能會破壞下游客戶端。

以下是一些必須立即新增的全面 impl 範例：

```rust
impl<T:Foo> Bar for T { }
impl<'a,T:Bar> Bar for &'a T { }
```

#### 對子 crate 的影響

在基本規則下，子 crate 被限制為使用本地型別或對本地型別的參考的 impl。它們也被阻止依賴 `Type: !Trait` 成立的事實，除非 `Type` 或 `Trait` 是本地的。這在實際上影響非常小。

在編譯 libstd facade 和 librustc 時，發現正好有兩個 impl 是不合法的，兩者都遵循相同的模式：

```rust
struct LinkedListEntry<'a> {
    data: i32,
    next: Option<&'a LinkedListEntry>
}

impl<'a> Iterator for Option<&'a LinkedListEntry> {
    type Item = i32;

    fn next(&mut self) -> Option<i32> {
        if let Some(ptr) = *self {
            *self = Some(ptr.next);
            Some(ptr.data)
        } else {
            None
        }
    }
}
```

問題在於 `Option<&LinkedListEntry>` 不再被視為本地型別。類似的限制是不能對 `Box<LinkedListEntry>` 定義 impl；但這在實務中未被觀察到。

這兩個限制都可以透過使用新型別來克服。例如，上面的程式碼可以改為不對 `Option<&LinkedListEntry>` 撰寫 impl，而是定義一個包裝 option 的型別 `LinkedList` 並對其實作：

```rust
struct LinkedListEntry<'a> {
    data: i32,
    next: LinkedList<'a>
}

struct LinkedList<'a> {
    data: Option<&'a LinkedListEntry>
}

impl<'a> Iterator for LinkedList<'a> {
    type Item = i32;

    fn next(&mut self) -> Option<i32> {
        if let Some(ptr) = self.data {
            *self = Some(ptr.next);
            Some(ptr.data)
        } else {
            None
        }
    }
}
```

#### 來自 cargo 的錯誤與 fundamental 屬性

我們也將原型應用於所有「最多下載」的 cargo crate 以及 `iron` crate。該練習揭示了一些目前為止簡單規則無法處理的模式。

第一個是對裝箱的特徵物件實作特徵很常見。例如，`error` crate 定義了一個 impl：

- `impl<E: Error> FromError<E> for Box<Error>`

這裡，`Error` 是在 `error` 中定義的本地特徵，但 `FromError` 是來自 `libstd` 的特徵。這個 impl 會是不合法的，因為 `Box<Error>` 不被視為本地的，因為 `Box` 不是本地的。

第二個是在全面 impl 中使用 `FnMut` 很常見，類似於 `libstd` 中 `Pattern` 特徵的運作方式。`regex` crate 特別有以下 impl：

- `impl<'t> Replacer for &'t str`
- `impl<F> Replacer for F where F: FnMut(&Captures) -> String`
- 這些存在衝突，因為這要求 `&str: !FnMut`，而 `&str` 和 `FnMut` 都不是 `regex` 的本地項目

考慮到對閉包的重載可能是一個常見需求，而且 `Fn` 特徵是眾所周知的、與呼叫運算子相關的核心特徵，說實作一個 `Fn` 特徵本身就是一個破壞性變更似乎是合理的。（這並不是說 `Fn` 特徵有什麼*基本的*特質使其與所有其他特徵不同；只是如果目標是制定使用者容易記住的規則，那麼說實作核心運算子特徵是一個破壞性變更可能是一個合理的規則，而且它也支援有用的模式——這些模式已融入 libstd 的 API 中。）

為了適應這些情況（以及我們無疑會遇到的未來情況），本 RFC 提議一個不穩定的屬性 `#[fundamental]`。`#[fundamental]` 可以應用於型別和特徵，具有以下意義：

- 一個 `#[fundamental]` 型別 `Foo` 是指對 `Foo` 實作全面 impl 是一個破壞性變更。如前所述，`&` 和 `&mut` 是基本的。這個屬性會被應用於 `Box`，使 `Box` 在一致性方面的行為與 `&` 和 `&mut` 相同。
- 一個 `#[fundamental]` 特徵 `Foo` 是指為現有型別新增 `Foo` 的 impl 是一個破壞性變更。目前，`Fn` 特徵和 `Sized` 會被標記為 fundamental，儘管我們可能想要將此集合擴展到所有運算子或其他更容易記住的集合。

`#[fundamental]` 屬性旨在成為一種「最小承諾」，同時仍允許我們在實際中看到的最重要的 impl 模式。因為它是不穩定的，目前只能在 libstd 中使用。我們最終致力於找到某種方式來適應上述模式——這可能只是穩定化 `#[fundamental]`（或者，實際上，完全回退本 RFC）。也可能是一個更通用的機制，讓使用者更精確地指定哪些 impl 是為未來擴展保留的，哪些不是。

## 詳細設計

### 提議的孤兒規則

給定一個 impl `impl<P1...Pn> Trait<T1...Tn> for T0`，`Trait` 必須是當前 crate 的本地項目，否則：

1. 至少一個型別必須符合上面定義的 `LT` 模式。令 `Ti` 為第一個這樣的型別。
2. 在 `Ti` 之前的型別參數中不得出現型別參數 `P1...Pn`（即 `Tj` 其中 `j < i`）。

### 型別的本地性與負向推理

目前重疊檢查採用負向推理來區分全面 impl 與其他 impl。例如，以下一對 impl 只有在 `MyType<U>: !Copy` 對所有 `U` 成立時才是合法的（`Type: !Trait` 的表示法借自 [RFC 586][586]）：

```rust
impl<T:Copy> Clone for T {..}
impl<U> Clone for MyType<U> {..}
```

[586]: https://github.com/rust-lang/rfcs/pull/586

本提案基於孤兒規則對負向推理設定限制。具體來說，我們不能得出像 `T0: !Trait<T1..Tn>` 這樣的命題成立的結論，除非 `T0: Trait<T1..Tn>` 符合前一節中定義的孤兒規則。

在實務中，這意味著預設情況下，你只能對當前 crate 中定義的特徵和型別做出負向假設，因為那些是在你直接控制之下的。這允許父 crate 新增任何 impl，但如前所述，不包括對 `T`、`&T` 或 `&mut T` 的全面 impl。

### 對 ABI 相容性和語意版本控制的影響

我們尚未提出全面的語意版本控制 RFC（即將推出）。然而，本 RFC 對該 RFC 的內容有一些影響。如上所述，為 `#[fundamental]` 型別新增全面 impl 是一個破壞性變更。為現有型別新增 `#[fundamental]` 特徵的 impl 也是一個破壞性變更。

## 缺點

主要缺點是下游 crate 無法對參考以外的型別撰寫 impl，例如 `Option<LocalType>`。這可以透過定義包裝結構體（新型別）來克服，但這可能會令人不便。

## 替代方案

- **維持現狀。** 在現狀中，權力的天平嚴重傾向子 crate。父 crate 基本上無法為現有特徵對現有型別新增任何 impl，否則可能會破壞子 crate。

- **採取強硬立場。** 我們可以放棄 `#[fundamental]` 屬性，但這會迫使人們放棄 `Box<Trait>` 的 impl 以及有用的閉包重載模式。這似乎是不幸的。此外，我們很可能會遇到更多 `#[fundamental]` 可以輕鬆適應的「合理情況」範例。

- **特化、負向 impl 和合約。** 前面引用的 gist 包含[一節][c]涵蓋了我探索過的各種替代方案，這些方案都不夠理想。其中包括特化、明確的負向 impl 和特徵定義者與特徵消費者之間的明確合約。

## 未解決的問題

無。

[c]: https://gist.github.com/nikomatsakis/bbe6821b9e79dd3eb477#file-c-md
