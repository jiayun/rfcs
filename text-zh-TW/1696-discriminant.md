> 本文為 [RFC 1696](https://rust-lang.github.io/rfcs/1696-discriminant.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: discriminant
- Start Date: 2016-08-01
- RFC PR: [rust-lang/rfcs#1696](https://github.com/rust-lang/rfcs/pull/1696)
- Rust Issue: [#24263](https://github.com/rust-lang/rust/pull/24263), [#34785](https://github.com/rust-lang/rust/pull/34785)

## 摘要
[summary]: #summary

新增一個函式，用以從列舉變體中提取判別值，其型別可進行比較、雜湊及列印，但（目前）為不透明且不可排序的型別。

## 動機
[motivation]: #motivation

在使用含有資料的 ADT 列舉時，有時會希望只知道變體本身而忽略其資料，以便依變體比較兩個值，或在資料不可雜湊或不重要的情況下將變體儲存於雜湊映射中。

此動機與 [RFC 639](https://github.com/rust-lang/rfcs/blob/master/text/0639-discriminant-intrinsic.md#motivation) 大致相同。

## 詳細設計
[design]: #detailed-design

本提案的設計已在 [#34785](https://github.com/rust-lang/rust/pull/34785) 中實作（經過一番來回討論）。該實作複製於本節末尾以供參考。

`std::mem` 中新增了一個結構體 `Discriminant<T>` 和一個獨立函式 `fn discriminant<T>(v: &T) -> Discriminant<T>`（因為沒有更好的歸屬，且 `std::mem` 中已有類似的參數性逃生出口，例如 `size_of`）。目前，`Discriminant` 結構體只是對 `u64` 的新型別包裝，因為這是 `discriminant_value` intrinsic 的回傳型別，另有一個 `PhantomData` 使其對 `T` 具有泛型。

將 `Discriminant` 設計為泛型有以下幾項優點：

- `discriminant(&EnumA::Variant) == discriminant(&EnumB::Variant)` 在靜態層面即可防止。
- 未來可以針對不同類型的列舉實作不同行為。例如，若我們在型別層面新增一種方式來區分類 C 列舉，就可以僅為這些列舉新增 `Discriminant::into_inner` 之類的方法。或者具有特定判別值類型的列舉可以變為可排序。

此函式的引數不再需要 `Reflect` 約束，儘管提取判別值在某種程度上違反了參數性——即一個對型別參數沒有任何約束的泛型函式，仍能獲得一些輸入型別的資訊，或進行「部分相等性」比較。這一點值得商榷（見[此留言](https://github.com/rust-lang/rfcs/pull/639#issuecomment-86441840)、[此留言](https://github.com/rust-lang/rfcs/pull/1696#issuecomment-236669066)及未解決問題 #2），尤其是在特化（specialization）的背景下。此情況與 `TypeId::of`（需要約束）和 `mem::size_of_val`（不需要約束）類似。請注意，加入約束是保守的選擇，因為往後可以以向下相容的方式移除。

```rust
/// 回傳一個唯一識別 `v` 中列舉變體的值。
///
/// 若 `T` 不是列舉，呼叫此函式不會導致未定義行為，但
/// 回傳值是未指定的。
///
/// # 穩定性
///
/// 若列舉變體被重新排序、在中間新增了新的變體，或（在類 C 列舉的情況下）
/// 明確設定的判別值被更改，判別值可能會改變。
/// 因此，依賴您的 crate 以外的列舉判別值可能不是個好主意。
/// 但是，相同列舉的判別值在同一編譯器的次要版本之間不應改變。
///
/// # 範例
///
/// 這可以用來比較帶有資料的列舉，同時忽略實際的資料：
///
/// ```
/// #![feature(discriminant_value)]
/// use std::mem;
///
/// enum Foo { A(&'static str), B(i32), C(i32) }
///
/// assert!(mem::discriminant(&Foo::A("bar")) == mem::discriminant(&Foo::A("baz")));
/// assert!(mem::discriminant(&Foo::B(1))     == mem::discriminant(&Foo::B(2)));
/// assert!(mem::discriminant(&Foo::B(3))     != mem::discriminant(&Foo::C(3)));
/// ```
pub fn discriminant<T>(v: &T) -> Discriminant<T> {
    unsafe {
        Discriminant(intrinsics::discriminant_value(v), PhantomData)
    }
}

/// 代表列舉判別值的不透明型別。
///
/// 詳細資訊請參閱本模組中的 `discriminant` 函式。
pub struct Discriminant<T>(u64, PhantomData<*const T>);

impl<T> Copy for Discriminant<T> {}

impl<T> clone::Clone for Discriminant<T> {
    fn clone(&self) -> Self {
        *self
    }
}

impl<T> cmp::PartialEq for Discriminant<T> {
    fn eq(&self, rhs: &Self) -> bool {
        self.0 == rhs.0
    }
}

impl<T> cmp::Eq for Discriminant<T> {}

impl<T> hash::Hash for Discriminant<T> {
    fn hash<H: hash::Hasher>(&self, state: &mut H) {
        self.0.hash(state);
    }
}

impl<T> fmt::Debug for Discriminant<T> {
    fn fmt(&self, fmt: &mut fmt::Formatter) -> fmt::Result {
        self.0.fmt(fmt)
    }
}
```

## 缺點
[drawbacks]: #drawbacks

1. 每當我們揭露更多 `repr(rust)` 型別記憶體表示的細節時，就會增加向下相容的保證。作者認為，所提出的 `Discriminant` 新型別包裝仍然隱藏了足夠多的細節，足以減輕此缺點。（但請見未解決問題 #1。）
2. 在核心中新增另一個函式和型別意味著額外的維護負擔，尤其是當更多列舉版面配置優化出現時（然而，在現有 `discriminant_value` intrinsic 之上幾乎沒有額外負擔）。

## 替代方案
[alternatives]: #alternatives

1. 不做任何事：目前沒有穩定的方式從列舉變體中提取判別值。需要此功能的使用者必須撰寫（或生成）大型的 match 陳述式，並希望它們能被良好優化（這一直是 Servo 的做法）。
2. 直接穩定化 `discriminant_value` intrinsic，或使用不採用不透明新型別包裝的包裝函式。這會更大幅地排除未來的列舉表示優化，且無法利用未來型別系統的改進，使 `discriminant` 能夠回傳依賴於列舉的型別。

## 未解決的問題
[unresolved]: #unresolved-questions

1. `discriminant(&x)` 的回傳值在相同程式碼的後續編譯之間是否可視為穩定？若修改變體名稱來更改所討論的列舉，又會如何？若新增一個變體呢？
2. `T: Reflect` 約束是否必要？
3. `Discriminant` 能否實作 `PartialOrd`？
