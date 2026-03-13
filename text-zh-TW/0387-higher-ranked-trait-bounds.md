> 本文為 [RFC 0387](https://rust-lang.github.io/rfcs/0387-higher-ranked-trait-bounds.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-10-10
- RFC PR：[rust-lang/rfcs#387](https://github.com/rust-lang/rfcs/pull/387)
- Rust Issue：[rust-lang/rust#18639](https://github.com/rust-lang/rust/issues/18639)

## 摘要

- 新增特徵約束可以對生命週期進行多型（polymorphic）的能力。

## 動機

目前，閉包型別可以對生命週期進行多型。但根據 RFC #44（unboxed closures）的規劃，閉包型別已被棄用，改為使用特徵與物件型別。我們需要填補這個缺口。最經典的使用情境是，當你希望一個閉包能接受任意生命週期的參考時。例如，今天你可能會這樣寫：

```rust
fn with(callback: |&Data|) {
    let data = Data { ... };
    callback(&data)
}
```

如果我們嘗試用現今的 unboxed closures 來撰寫，就會遇到一個問題：

```
fn with<'a, T>(callback: T)
    where T : FnMut(&'a Data)
{
    let data = Data { ... };
    callback(&data)
}

// Note that the `()` syntax is shorthand for the following:
fn with<'a, T>(callback: T)
    where T : FnMut<(&'a Data,),()>
{
    let data = Data { ... };
    callback(&data)
}
```

問題在於引數型別 `&'a Data` 必須包含一個生命週期，而在函式簽名中沒有任何生命週期能代表「`with` 函式的堆疊框架」。當然，如果我們嘗試使用 `FnMut` 物件（這更接近原始閉包範例的對應寫法），也會遇到同樣的問題：

```rust
fn with<'a>(callback: &mut FnMut(&'a Data))
{
    let data = Data { ... };
    callback(&data)
}

fn with<'a>(callback: &mut FnMut<(&'a Data,),()>)
{
    let data = Data { ... };
    callback(&data)
}
```

在本提案下，你可以將這段程式碼改寫如下：

```
// Using the FnMut(&Data) notation, the &Data is
// in fact referencing an implicit bound lifetime, just
// as with closures today.
fn with<T>(callback: T)
    where T : FnMut(&Data)
{
    let data = Data { ... };
    callback(&data)
}

// If you prefer, you can use an explicit name,
// introduced by the `for<'a>` syntax.
fn with<T>(callback: T)
    where T : for<'a> FnMut(&'a Data)
{
    let data = Data { ... };
    callback(&data)
}

// No sugar at all.
fn with<T>(callback: T)
    where T : for<'a> FnMut<(&'a Data,),()>
{
    let data = Data { ... };
    callback(&data)
}
```

物件形式自然也同樣適用：

```rust
// The preferred notation, using `()`, again introduces
// implicit binders for omitted lifetimes:
fn with(callback: &mut FnMut(&Data))
{
    let data = Data { ... };
    callback(&data)
}

// Explicit names work too.
fn with(callback: &mut for<'a> FnMut(&'a Data))
{
    let data = Data { ... };
    callback(&data)
}

// The fully explicit notation requires an explicit `for`,
// as before, to declare the bound lifetimes.
fn with(callback: &mut for<'a> FnMut<(&'a Data,),()>)
{
    let data = Data { ... };
    callback(&data)
}
```

`fn` 型別的語法也必須一併更新以使用 `for`。

## 詳細設計

### For 語法

我們修改特徵參考的文法，加入以下形式：

    for<lifetimes> Trait<T1, ..., Tn>
    for<lifetimes> Trait(T1, ..., tn) -> Tr

此語法可用於 where 子句和型別中。`for` 語法不允許用於 impl 或限定路徑（`<T as Trait>`）中。在 impl 中，早期綁定與晚期綁定生命週期的區分是自動推斷的。在限定路徑中（用於從 impl 中選擇成員），不允許使用約束生命週期。

### 更新 fn 型別的語法

現有的裸 fn 型別將更新為使用相同的 `for` 表示法。因此，`<'a> fn(&'a int)` 變為 `for<'a> fn(&'a int)`。

### 使用括號表示法及 fn 型別時的隱式繫結器

當使用 `Trait(T1, ..., Tn)` 表示法時，會為省略的生命週期引入隱式繫結器。換句話說，`FnMut(&int)` 實際上是 `for<'a> FnMut(&'a int)` 的簡寫，而後者本身又是 `for<'a> FnMut<(&'a int,),()>` 的簡寫。不使用括號表示法（即 `Trait<T1,...,Tn>`）時，不會引入隱式繫結器。這些繫結器與生命週期省略規則以一般方式互動，因此 `FnMut(&Foo) -> &Bar` 是 `for<'a> FnMut(&'a Foo) -> &'a Bar` 的簡寫。這一切對於 fn 型別同樣成立（且現已如此）。

### 區分 impl 中的早期綁定與晚期綁定生命週期

我們將以與函式相同的方式來區分 impl 上的早期綁定與晚期綁定生命週期。關於此過程的背景可參閱這兩篇部落格文章 \[[1][1], [2][2]\]。基本概念是區分早期綁定生命週期（必須立即替換）與晚期綁定生命週期（可以轉化為高階特徵參考）。

規則是：impl 上宣告的任何生命週期參數 `'x`，如果 `'x` 出現在以下任一位置，則被視為*早期綁定*：

- impl 的 self 型別中；
- 與 impl 相關聯的 where 子句中（此處假設 impl 參數上的所有約束都已脫糖為 where 子句）。

所有其他生命週期均被視為*晚期綁定*。

當我們決定一個 impl *提供*何種特徵參考時，晚期綁定生命週期會被移入附加於該參考的 `for` 子句中。以下是一些範例：

```rust
// Here 'late does not appear in any where clause nor in the self type,
// and hence it is late-bound. Thus this impl is considered to provide:
//
//     SomeType : for<'late> FnMut<(&'late Foo,),()>
impl<'late> FnMut(&'late Foo) -> Bar for SomeType { ... }

// Here 'early appears in the self type and hence it is early bound.
// This impl thus provides:
//
//     SomeOtherType<'early> : FnMut<(&'early Foo,),()>
impl<'early> FnMut(&'early Foo) -> Bar for SomeOtherType<'early> { ... }
```

這意味著如果有一個消費者要求一個實作了 `FnMut(&Foo)` 的型別，只有 `SomeType` 可以使用，`SomeOtherType` 則不行：

```rust
fn foo<T>(t: T) where T : FnMut(&Foo) { ... }

foo::<SomeType>(...) // ok
foo::<SomeOtherType<'static>>(...) // not ok
```

[1]: http://smallcultfollowing.com/babysteps/blog/2013/10/29/intermingled-parameter-lists/
[2]: http://smallcultfollowing.com/babysteps/blog/2013/11/04/intermingled-parameter-lists/

### 實例化特徵參考中的晚期綁定生命週期

每當存取特徵參考的關聯項目時，所有晚期綁定生命週期都會被實例化。這基本上意味著當方法被呼叫時等等。以下是一些範例：

    fn foo<'b,T:for<'a> FnMut(&'a &'b Foo)>(t: T) {
        t(...); // here, 'a is freshly instantiated
        t(...); // here, 'a is freshly instantiated again
    }

其他會實例化晚期綁定生命週期的情況：

- 存取關聯常數（待該功能實作後）。
- 存取關聯型別。

另一種表述這些規則的方式是：限定路徑中的特徵不允許使用約束生命週期——而方法呼叫和存取關聯項目都可以脫糖為透過限定路徑的呼叫。例如，上方的呼叫 `t(...)` 等價於：

    fn foo<'b,T:for<'a> FnMut(&'a &'b Foo)>(t: T) {
        // Here, per the usual rules, the omitted lifetime on the outer
        // reference will be instantiated with a fresh variable.
        <t as FnMut<(&&'b Foo,),()>::call_mut(&mut t, ...);
        <t as FnMut<(&&'b Foo,),()>::call_mut(&mut t, ...);
    }

### 特徵參考的子型別關係

涉及高階生命週期的特徵參考的子型別規則，將以與現有閉包子型別規則類似的方式定義。高層概念是將每個高階生命週期替換為一個 skolemized 變數，執行一般的子型別檢查，然後檢查這些 skolemized 變數是否會與其他東西統一。有興趣的讀者可參閱 [Simon Peyton-Jones 關於此主題相當詳盡但易讀的論文][spj]，或 `src/librustc/middle/typeck/infer/region_inference/doc.rs` 中的文件。

最重要的一點是，這些規則提供了從「更一般」到「較不一般」的子型別關係。例如，如果我有一個像 `for<'a> FnMut(&'a int)` 這樣的特徵參考，它可以用在任何預期具有具體生命週期的特徵參考之處，例如 `FnMut(&'static int)`。

[spj]: http://research.microsoft.com/en-us/um/people/simonpj/papers/higher-rank/

## 缺點

這項功能是必要的。除了增加語言複雜度之外，實際上沒有什麼特別的缺點。

## 替代方案

**去掉關鍵字。** 使用 `for` 關鍵字是因為 UFCS 表示法可能帶來的歧義。在 UFCS 下，在型別上下文中寫 `<T>::Foo::Bar` 是合法的。這與 `<'a> ::std::FnMut` 之類的寫法非常接近。目前，解析器或許可以利用生命週期的區別來分辨差異，但未來的擴展（見下一段）可能允許使用型別，而且我們仍有可能選擇「去掉撇號」的生命週期語法。此外，`<'a> FnMut(&'a uint)` 這個語法本身就不太美觀。

**允許帶有型別變數的高階特徵。** 本 RFC 將「高階」限制在生命週期上。未來有可能擴展系統以允許型別，但僅限於 where 子句中，不適用於型別。例如，可以這樣寫：

    fn foo<IDENTITY>(t: IDENTITY) where IDENTITY : for<U> FnMut(U) -> U { ... }

## 未解決的問題

無。實作正在進行中，但尚未完成。
