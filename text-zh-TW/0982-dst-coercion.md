> 本文為 [RFC 0982](https://rust-lang.github.io/rfcs/0982-dst-coercion.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：dst_coercions
- 開始日期：2015-03-16
- RFC PR：[rust-lang/rfcs#982](https://github.com/rust-lang/rfcs/pull/982)
- Rust Issue：[rust-lang/rust#18598](https://github.com/rust-lang/rust/issues/18598)

## 摘要

自訂強制轉換允許智慧指標完整參與動態大小型別（DST）系統。特別是，它們允許在 `T` 為無大小的情況下實際使用 `Rc<T>` 和 `Arc<T>`。

本 RFC 涵蓋了 [RFC 401 強制轉換](https://github.com/rust-lang/rfcs/blob/master/text/0401-coercions.md) 的部分內容。

## 動機

沒有這項功能，DST 實際上並未完成，特別是需要像參照計數特徵物件（`Rc<Trait>`）這樣的型別，而目前這些型別並未得到良好支援（沒有強制轉換的話，幾乎不可能建立具有這種型別的值）。

## 詳細設計

有一個 `Unsize` 特徵和語言項目。這個特徵表示一個型別可以透過編譯器的強制轉換機制從有大小的型別轉換為無大小的型別。這個特徵的所有實作都是隱式且由編譯器產生的。手動實作這個特徵是錯誤的。如果 `&T` 可以被強制轉換為 `&U`，那麼 `T` 就會有一個 `Unsize<U>` 的實作。例如，`[i32; 42]: Unsize<[i32]>`。請注意，`Unsize` 實作的存在並不代表強制轉換本身可以發生，它代表的是強制轉換機制的內部部分（對應 RFC 401 中的 `coerce_inner`）。該特徵定義如下：

```
#[lang="unsize"]
trait Unsize<T: ?Sized>: ::std::marker::PhantomFn<Self, T> {}
```

有針對任何固定大小陣列到對應的無大小陣列的實作，針對任何型別到該型別所實作的任何特徵的實作，針對最後一個欄位可以轉為無大小的結構體和元組結構體的實作，以及針對任何 `Self` 是 `T` 的子特徵的特徵配對的實作（詳見 RFC 401）。

有一個 `CoerceUnsized` 特徵，由智慧指標型別實作以選擇加入 DST 強制轉換。其定義如下：

```
#[lang="coerce_unsized"]
trait CoerceUnsized<Target>: ::std::marker::PhantomFn<Self, Target> + Sized {}
```

一個實作範例：

```
impl<T: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<Rc<U>> for Rc<T> {}
impl<T: Zeroable+CoerceUnsized<U>, U: Zeroable> CoerceUnsized<NonZero<U>> for NonZero<T> {}

// For reference, the definitions of Rc and NonZero:
pub struct Rc<T: ?Sized> {
    _ptr: NonZero<*mut RcBox<T>>,
}
pub struct NonZero<T: Zeroable>(T);
```

實作 `CoerceUnsized` 表示 self 型別應該能夠被強制轉換為 `Target` 型別。例如，上面的實作意味著 `Rc<[i32; 42]>` 可以被強制轉換為 `Rc<[i32]>`。Rust 中可用的各種指標類型都會有 `CoerceUnsized` 的實作並允許強制轉換，因此 `CoerceUnsized` 作為約束使用時表示可強制轉換的型別。例如：

```
fn foo<T: CoerceUnsized<U>, U>(x: T) -> U {
    x
}
```

內建指標實作：

```
impl<'a, 'b: 'aT: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<&'a U> for &'b mut T {}
impl<'a, T: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<&'a mut U> for &'a mut T {}
impl<'a, T: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<*const U> for &'a mut T {}
impl<'a, T: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<*mut U> for &'a mut T {}

impl<'a, 'b: 'a, T: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<&'a U> for &'b T {}
impl<'b, T: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<*const U> for &'b T {}

impl<T: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<*const U> for *mut T {}
impl<T: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<*mut U> for *mut T {}

impl<T: ?Sized+Unsize<U>, U: ?Sized> CoerceUnsized<*const U> for *const T {}
```

請注意，有些強制轉換不是由 `CoerceUnsized` 提供的，例如從安全函式指標到不安全函式指標的轉換，因此這確實是一個 `CoerceUnsized` 特徵，而非通用的 `Coerce` 特徵。


### 編譯器檢查

#### 遇到 `CoerceUnsized` 的實作時（型別收集階段）

* 如果實作是針對內建指標型別，則不進行檢查，否則……
* 編譯器檢查 `Self` 型別是結構體或元組結構體，且 `Target` 型別是 `Self` 型別的型別參數的簡單替換（即 `Self` 是 `Foo<Ts>`，`Target` 是 `Foo<Us>`，且存在 `Vs` 和 `Xs`（其中 `Xs` 全為型別參數），使得 `Target = [Vs/Xs]Self`。未來有了高階型別（HKT）後，這可以成為型別檢查的常規部分，但目前必須是特設檢查）。我們可能會強制這個替換的形式為 `X/Y`，其中 `X` 和 `Y` 都是實作的正式型別參數（我不認為這是必要的，但它使強制轉換的檢查更容易，且對所有智慧指標都能滿足）。
* 編譯器檢查 `Self` 型別中的每個欄位與 `Target` 型別中對應的欄位。假設 `Fs` 是 `Self` 中某個欄位的型別，`Ft` 是 `Target` 中對應欄位的型別，那麼要嘛 `Ft <: Fs`，要嘛 `Fs: CoerceUnsized<Ft>`（注意這包含一些內建強制轉換，與取消大小化無關的強制轉換被排除在外，這些日後如有需要可能可以加入）。
* 只能有一個非 PhantomData 的欄位被強制轉換。
* 我們為每個實作記錄 `Self` 型別中被強制轉換的欄位索引。

#### 遇到潛在的強制轉換時（型別檢查階段）

* 如果我們有一個型別為 `E` 的運算式，而在型別檢查期間需要型別 `F`，且 `E` 不是 `F` 的子型別，也無法使用內建強制轉換進行轉換，那麼我們搜尋 `E: CoerceUnsized<F>` 的約束。請注意，在這個階段我們可能找不到實際的實作，但找到約束對於型別檢查來說就足夠了。

* 如果我們在方法呼叫或欄位查詢的接收者中需要強制轉換，我們執行與目前相同的搜尋，但在目前檢查強制轉換的地方，我們改為檢查內建強制轉換，然後檢查 `CoerceUnsized` 約束。我們還必須檢查 `Unsize` 約束，用於接收者被自動解參照但未自動參照的情況。


#### 遇到調整時（轉譯階段）

* 在轉譯（trans）中（即單態化之後），我們應該總是能為任何 `CoerceUnsized` 約束找到一個實作。
* 如果實作是針對內建指標型別，那麼我們使用目前各種指標類型的強制轉換程式碼（`Box<T>` 的行為與 `&` 和 `*` 指標不同）。
* 否則，我們查詢因選擇加入強制轉換而被轉換的欄位，移動被強制轉換的物件，並透過遞迴來強制轉換相關欄位（內建指標是基礎情況）。


#### 調整型別

我們在 `AutoAdjustment` 列舉中加入 `AdjustCustom` 作為因 `CoerceUnsized` 約束而產生的強制轉換的佔位符。我認為現在不再需要 `UnsizeKind` 列舉了，因為所有檢查都被推遲到轉譯階段或依賴於特徵和實作。


## 缺點

不如先前的提案靈活。

## 替代方案

原始的 [DST5 提案](http://smallcultfollowing.com/babysteps/blog/2014/01/05/dst-take-5/) 包含類似的提案，但沒有選擇加入特徵，即強制轉換完全自動且深度不限。這有點過於神奇且不可預測。它透過干預物件的深層結構來違反一些「軟抽象邊界」，有時甚至會自動（且隱式地）進行分配。

[RFC 401](https://github.com/rust-lang/rfcs/blob/master/text/0401-coercions.md) 提出了一個使用者透過內部函式（intrinsics）撰寫自己的強制轉換的方案。雖然更為靈活，但這允許隱式執行任意程式碼。如果我們需要更多的靈活性，我相信我們可以向後相容地為 `CoerceUnsized` 特徵加入手動選項。

所提議的設計可以進行調整：例如，我們可以以多種方式修改 `CoerceUnsized` 特徵（我們曾嘗試使用關聯型別來表示被強制轉換的欄位型別）。

## 未解決的問題

目前尚不清楚 DST 強制轉換應在多大程度上支援參照同一型別參數的多個欄位。`PhantomData<T>` 作為被跳過的「額外」欄位肯定應該被支援，但是否所有零大小的欄位都可以被跳過？是否存在這樣做會繞過使某些 API 安全的抽象的情況？

## 接受後的更新

自 RFC 被接受以來，已進行以下更新：

1. `CoerceUnsized` 被指定為忽略 PhantomData 欄位。
