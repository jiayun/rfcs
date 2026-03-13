> 本文為 [RFC 2500](https://rust-lang.github.io/rfcs/2500-needle.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `needle`
- Start Date: 2018-07-06
- RFC PR: [rust-lang/rfcs#2500](https://github.com/rust-lang/rfcs/pull/2500)
- Rust Issue: [rust-lang/rust#56345](https://github.com/rust-lang/rust/issues/56345)

## 此 RFC 曾獲批准，但後來**撤回**

詳情請參閱 [摘要評論][summary comment]。

[summary comment]: https://github.com/rust-lang/rust/pull/76901#issuecomment-880169952

## 摘要
[summary]: #summary

將 needle（前身為 pattern）API 泛化，以支援 `&str`、`&mut str`、`&[T]`、`&mut [T]`、`Vec<T>` 和 `&OsStr`。

<!-- TOC depthTo:2 -->

- [摘要](#summary)
- [動機](#motivation)
    - [穩定化 Pattern API](#stabilize-the-pattern-api)
    - [實作 OMG-WTF-8](#implement-omg-wtf-8)
- [指南級說明](#guide-level-explanation)
- [參考級說明](#reference-level-explanation)
    - [API](#api)
    - [標準函式庫變更](#standard-library-changes)
    - [效能](#performance)
- [缺點](#drawbacks)
- [原理與替代方案](#rationale-and-alternatives)
    - [原則](#principles)
    - [設計原理](#design-rationales)
    - [雜項決策](#miscellaneous-decisions)
    - [替代方案](#alternatives)
- [先前的工作](#prior-art)
    - [先前的嘗試](#previous-attempts)
    - [Haskell](#haskell)
- [未解決的問題](#unresolved-questions)

<!-- /TOC -->

## 動機
[motivation]: #motivation

### 穩定化 Pattern API

Pattern API v1.0（[RFC 528] / [issue 27721]）已被實作近三年，但我們仍未決定是否穩定化。其中一個阻礙是嘗試將 API 泛化以支援 `str`、`[T]` 和 `OsStr`，儘管它只存在於草案中，從未最終確定。

本 RFC 的提出是為了：

1. 泛化 pattern API，使所有內建類切片型別 `&str`、`&mut str`、`&[T]`、`&mut [T]`、`Vec<T>` 和 `&OsStr` 都能被搜尋。

2. 修訂 API 以解決先前嘗試中發現的一些效能和可用性問題。

我們希望此 RFC 能夠重新激活 Pattern API 的開發，並使其穩定化可見。

### 實作 OMG-WTF-8

OMG-WTF-8 編碼的引入是為了允許對 `&OsStr` 進行切片，從而能夠將 Pattern API 擴展到 `&OsStr` 而不需要特殊處理（[RFC 2295] / [issue 49802]）。該 RFC 期望一個與 `OsStr` 配合使用的 Pattern API 能夠泛化某些方法（例如 `OsStr::ends_with()`）。本 RFC 將解除 RFC 2295 實作的阻礙，以決定是否與 Pattern API 整合，或者直接採用非泛型版本。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

您可以查看原型套件 [`pattern-3`] 以獲取 API 文件和原始碼。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

關鍵概念：

* 搜尋基於*三切分*（trisection），將字串分成三個部分：匹配前、匹配中和匹配後的子字串。`"ab123cedf" == "ab" ++ "123" ++ "cdef"`。
* *Haystack* 教導搜尋演算法如何以正確的所有權轉移執行分割。
* *Searcher* 負責找到匹配的範圍。
* 結合這些概念，可以安全地構建許多與字串匹配相關的實用演算法。

### API

以下所有項目應放置在 `core::needle` 模組中，並作為 `std::needle` 重新匯出。

我們將「Pattern API」重新命名為「Needle API」，以避免與語言的模式匹配（即 `match` 運算式）混淆。

#### Hay

`Hay` 是搜尋演算法運行的核心型別。它實作於無固定大小的類切片型別，例如 `str`、`OsStr` 和 `[T]`。

```rust
pub unsafe trait Hay {
    type Index: Copy + Debug + Eq;

    fn empty<'a>() -> &'a Self;

    fn start_index(&self) -> Self::Index;
    fn end_index(&self) -> Self::Index;

    unsafe fn next_index(&self, index: Self::Index) -> Self::Index;
    unsafe fn prev_index(&self, index: Self::Index) -> Self::Index;

    unsafe fn slice_unchecked(&self, range: Range<Self::Index>) -> &Self;
}
```

此特徵實作是 unsafe 的，因為它需要保證所有方法（特別是 `.start_index()` 和 `.end_index()`）遵循文件要求，而這些無法自動檢查。

我們允許 hay 自定義 `Index` 型別。雖然 `str`、`[T]` 和 `OsStr` 都使用 `usize` 作為索引，但我們希望 Needle API 也能支援其他線性結構，例如 `LinkedList<T>`，其中游標/指標更適合用於允許次線性分割。

```
start_index() = 0   next_index(2) = 6
        |         +-------------------+
        v         ^                   v
        0    1    2    3    4    5    6    7
        +----+----+----+----+----+----+----+
        | 48 | 69 | f0   9f   8c   8d | 21 |
        +----+----+----+----+----+----+----+
        0    1    2    3    4    5    6    7
             ^    v                        ^
             +----+                        |
        prev_index(2) = 1            end_index() = 7
```

#### Haystack

`Haystack` 是任何線性結構，我們可以在其上進行字串/陣列匹配，並且可以被切片或分割，以便從 `matches()` 和 `split()` 迭代器中回傳。

Haystack 實作於參照或集合本身，例如 `&[T]`、`&mut [T]` 和 `Vec<T>`。hay 可以從 haystack 中*借用*。

```rust
pub unsafe trait Haystack: Deref<Target: Hay> + Sized {
    fn empty() -> Self;
    unsafe fn split_around(self, range: Range<Self::Target::Index>) -> [Self; 3];

    unsafe fn slice_unchecked(self, range: Range<Self::Target::Index>) -> Self {
        let [_, middle, _] = self.split_around(range);
        middle
    }

    fn restore_range(
        &self,
        original: Range<Self::Target::Index>,
        parent: Range<Self::Target::Index>,
    ) -> Range<Self::Target::Index>;
}
// 我們假設 RFC 2089（issue #44491）或 RFC 2289 已被實作。
// 為了簡化，我們忽略了 issue #38078，它迫使我們寫 `<Self::Target as Hay>::Index`。
```

> 我們假設隱含邊界（[RFC 2089] / [issue 44491]）已被實作（從而修復了 [issue 20671]），或者關聯型別邊界（[RFC 2289]）已被接受並實作。
>
> 為了簡化，我們忽略了 [issue 38078]，它迫使我們寫 `<Self::Target as Hay>::Index` 而非 `Self::Target::Index`。

`self.restore_range(original, parent)` 方法的實作是為了解決：

* 給定 haystack `a` 和 `b`
* 給定 `a = b[original]` 且 `self = a[parent]`
* 找到 `range` 使得 `self == b[original][parent] == b[range]`

此方法用於在 `find()` 和 `match_indices()` 等函式中恢復原始範圍。通常只需實作為 `(original.start + parent.start)..(original.start + parent.end)`。

當索引基於指標時，分割 haystack 會*使*那些指標失效。然而，指標在切片時會被保留，因此可以簡單地將此方法實作為 `self.start_index()..self.end_index()`。

#### 共享 Haystack

`SharedHaystack` 是一個標記子特徵，告訴編譯器此 haystack 可以被廉價複製（即共享），例如 `&H` 或 `Rc<H>`。實作此特徵會改變下一節討論的 `Span` 結構的某些行為。

```rust
pub trait SharedHaystack: Haystack + Clone {}
```

`.restore_range()` 永遠不會被共享 haystack 呼叫，因此應實作為 `unreachable!()`。

#### Span

`Span` 是與原始 span 位置資訊結合的 haystack。

```rust
pub struct Span<H: Haystack> { /* hidden */ }

impl<H: Haystack> Span<H> {
    pub fn original_range(&self) -> Range<H::Target::Index>;
    pub fn borrow(&self) -> Span<&H::Target>;
    pub fn is_empty(&self) -> bool;
    pub fn take(&mut self) -> Self;

    pub unsafe fn split_around(self, subrange: Range<H::Target::Index>) -> [Self; 3];
    pub unsafe fn slice_unchecked(self, subrange: Range<H::Target::Index>) -> Self;
}

impl<H: SharedHaystack> Span<H> {
    pub fn into_parts(self) -> (H, Range<H::Target::Index>);
    pub unsafe fn from_parts(haystack: H, range: Range<H::Target::Index>) -> Self;
}

impl<H: Haystack> From<H> for Span<H> { ... }
impl<H: Haystack> From<Span<H>> for H { ... }
```

span 的行為在共享 haystack 和唯一 haystack 之間略有不同（這也是引入 `Span` 結構的主要原因）。

```text
                     Span<&str>                         Span<&mut str>

               -+---+---+---+---+---+-               +---+---+---+---+---+
                | C | D | E | F | G |                | C | D | E | F | G |
               -+---+---+---+---+---+-               +---+---+---+---+---+
                ^___________________^                ^                   ^
                 3..8                                3                   8

split_around:           ^_______^                            ^_______^
                         5..7                                 2..4

               -+---+---+---+---+---+-               +---+---+
                | C | D | E | F | G |                | C | D |
               -+---+---+---+---+---+-               +---+---+
                ^_______^                            ^       ^
                 3..5                                3       5

               -+---+---+---+---+---+-                       +---+---+
                | C | D | E | F | G |                        | E | F |
               -+---+---+---+---+---+-                       +---+---+
                        ^_______^                            ^       ^
                         5..7                                5       7

               -+---+---+---+---+---+-                               +---+
                | C | D | E | F | G |                                | G |
               -+---+---+---+---+---+-                               +---+
                                ^___^                                ^   ^
                                 7..8                                7   8
```

共享 haystack 的 span 在分割時總是會儲存原始 haystack 的一個副本，因為 haystack 可以被廉價複製。因此分割僅僅是對範圍的操作。切片只在演算法回傳時執行。

非共享 haystack 需要為每個 haystack 切片維護唯一所有權。因此，haystack 會在 span 被分割時立即被分割。「原始範圍」成為一個與 haystack 斷開連結的值，這就是 `.restore_range()` 派上用場的地方：用來恢復中間部分的索引（`5 == 3 + 2` 和 `7 == 3 + 4`）。

#### Searcher

searcher 只提供一個方法：`.search()`。它接受一個 span 作為輸入，並回傳找到給定 needle 的第一個子範圍。

```rust
pub unsafe trait Searcher<A: Hay + ?Sized> {
    fn search(&mut self, span: Span<&A>) -> Option<Range<A::Index>>;
}

pub unsafe trait ReverseSearcher<A: Hay + ?Sized>: Searcher<A> {
    fn rsearch(&mut self, span: Span<&A>) -> Option<Range<A::Index>>;
}

pub unsafe trait DoubleEndedSearcher<A: Hay + ?Sized>: ReverseSearcher<A> {}
```

`.search()` 函式是安全的，因為沒有安全的方式構建一個帶有無效範圍的 `Span<&A>`。`.search()` 的實作通常以以下方式開始：

```rust
    fn search(&mut self, span: Span<&A>) -> Option<Range<A::Index>> {
        let (hay, range) = span.into_parts();
        // search for needle from `hay` restricted to `range`.
    }
```

此特徵的實作是 unsafe 的，因為它需要保證回傳的範圍是有效的。

此特徵有一個「反向」版本，除了從起始處搜尋外，還支援使用 `.rsearch()` 方法從末尾搜尋。

此外，還有一個「雙端」版本，這是一個標記特徵，表示從兩端搜尋都會產生一致的結果。子字串 needle 的 searcher 是一個實作了 `ReverseSearcher` 但未實作 `DoubleEndedSearcher` 的例子，例如：

* 在 haystack `xxxxx` 中向前搜尋 needle `xx` 會產生 `[xx][xx]x`
* 在 haystack `xxxxx` 中向後搜尋 needle `xx` 會產生 `x[xx][xx]`

#### Consumer

consumer 提供 `.consume()` 方法來實作 `starts_with()` 和 `trim_start()`。它接受一個 span 作為輸入，如果開頭匹配 needle，則回傳匹配結束的索引。

```rust
pub unsafe trait Consumer<A: Hay + ?Sized> {
    fn consume(&mut self, span: Span<&A>) -> Option<A::Index>;
}

pub unsafe trait ReverseConsumer<A: Hay + ?Sized>: Consumer<A> {
    fn rconsume(&mut self, span: Span<&A>) -> Option<A::Index>;
}

pub unsafe trait DoubleEndedConsumer<A: Hay + ?Sized>: ReverseConsumer<A> {}
```

比較 searcher 和 consumer，`.search()` 方法會在 span 中尋找與 searcher 的 needle 匹配的第一個切片，並回傳切片所在的範圍（相對於 hay 的起始索引）。`.consume()` 方法類似，但固定於 span 的起始處。

```rust
let span = unsafe { Span::from_parts("CDEFG", 3..8) };
// we can find "CD" at the start of the span.
assert_eq!("CD".into_searcher().search(span.clone()), Some(3..5));
assert_eq!("CD".into_consumer().consume(span.clone()), Some(5));
// we can only find "EF" in the middle of the span.
assert_eq!("EF".into_searcher().search(span.clone()), Some(5..7));
assert_eq!("EF".into_consumer().consume(span.clone()), None);
// we cannot find "GH" in the span.
assert_eq!("GH".into_searcher().search(span.clone()), None);
assert_eq!("GH".into_consumer().consume(span.clone()), None);
```

此特徵還提供了一個 `.trim_start()` 方法，以防存在更快的特化實作。

與 searcher 類似，consumer 也有「反向」和「雙端」的變體。

#### Needle

needle 是 searcher 和 consumer 的「工廠」。

```rust
trait Needle<H: Haystack>: Sized {
    type Searcher: Searcher<H::Target>;
    type Consumer: Consumer<H::Target>;

    fn into_searcher(self) -> Self::Searcher;
    fn into_consumer(self) -> Self::Consumer;
}
```

needle 是使用者通常傳入演算法的型別。needle 通常是不可變的（無狀態），而 searcher 在實作某些更複雜的字串搜尋演算法時有時需要預計算和可變狀態。

`Needle` 和 `Searcher`/`Consumer` 之間的關係類似於 `IntoIterator` 和 `Iterator`。

有兩個必要方法 `.into_searcher()` 和 `.into_consumer()`。在某些 needle（例如子字串搜尋）中，檢查前綴匹配所需的預計算遠少於檢查任意子字串匹配。因此，consumer 可以使用針對此特定用途的更高效結構。

```rust
impl<H: Haystack<Target = str>> Needle<H> for &'p str {
    type Searcher = SliceSearcher<'p, [u8]>;
    type Consumer = NaiveSearcher<'p, [u8]>;
    #[inline]
    fn into_searcher(self) -> Self::Searcher {
        // create a searcher based on Two-Way algorithm.
        SliceSearcher::new(self)
    }
    #[inline]
    fn into_consumer(self) -> Self::Consumer {
        // create a searcher based on naive search (which requires no pre-computation)
        NaiveSearcher::new(self)
    }
}
```

注意，與 `IntoIterator` 不同，標準函式庫無法提供一個全覆蓋的 impl：

```rust
impl<H, S> Needle<H> for S
where
    H: Haystack,
    S: Searcher<H::Target> + Consumer<H::Target>,
{
    type Searcher = Self;
    type Consumer = Self;
    fn into_searcher(self) -> Self { self }
    fn into_consumer(self) -> Self { self }
}
```

這是因為已存在一個 Needle 的 impl：

```rust
impl<'h, F> Needle<&'h str> for F
where
    F: FnMut(char) -> bool,
{ ... }
```

而一個型別可以同時實作 `(FnMut(char) -> bool) + Searcher<str> + Consumer<str>`，導致 impl 衝突。

#### 演算法

標準演算法以*函式*的形式提供在 `core::needle::ext` 模組中。

<details><summary>演算法列表</summary>

**以...開頭，以...結尾**

```rust
pub fn starts_with<H, P>(haystack: H, needle: P) -> bool
where
    H: Haystack,
    P: Needle<H>;

pub fn ends_with<H, P>(haystack: H, needle: P) -> bool
where
    H: Haystack,
    P: Needle<H, Consumer: ReverseConsumer<H::Target>>;
```

**修剪**

```rust
pub fn trim_start<H, P>(haystack: H, needle: P) -> H
where
    H: Haystack,
    P: Needle<H>;

pub fn trim_end<H, P>(haystack: H, needle: P) -> H
where
    H: Haystack,
    P: Needle<H, Consumer: ReverseConsumer<H::Target>>;

pub fn trim<H, P>(haystack: H, needle: P) -> H
where
    H: Haystack,
    P: Needle<H, Consumer: DoubleEndedConsumer<H::Target>>;
```

**匹配**

（這些函式在實際實作中會回傳具體的迭代器。）

```rust
pub fn matches<H, P>(haystack: H, needle: P) -> impl Iterator<Item = H>
where
    H: Haystack,
    P: Needle<H>;

pub fn rmatches<H, P>(haystack: H, needle: P) -> impl Iterator<Item = H>
where
    H: Haystack,
    P: Needle<H, Searcher: ReverseSearcher<H::Target>>;

pub fn contains<H, P>(haystack: H, needle: P) -> bool
where
    H: Haystack,
    P: Needle<H>;

pub fn match_indices<H, P>(haystack: H, needle: P) -> impl Iterator<Item = (H::Target::Index, H)>
where
    H: Haystack,
    P: Needle<H>;

pub fn rmatch_indices<H, P>(haystack: H, needle: P) -> impl Iterator<Item = (H::Target::Index, H)>
where
    H: Haystack,
    P: Needle<H, Searcher: ReverseSearcher<H::Target>>;

pub fn find<H, P>(haystack: H, needle: P) -> Option<H::Target::Index>
where
    H: Haystack,
    P: Needle<H>;

pub fn rfind<H, P>(haystack: H, needle: P) -> Option<H::Target::Index>
where
    H: Haystack,
    P: Needle<H, Searcher: ReverseSearcher<H::Target>>;

pub fn match_ranges<H, P>(haystack: H, needle: P) -> impl Iterator<Item = (Range<H::Target::Index>, H)>
where
    H: Haystack,
    P: Needle<H>;

pub fn rmatch_ranges<H, P>(haystack: H, needle: P) -> impl Iterator<Item = (Range<H::Target::Index>, H)>
where
    H: Haystack,
    P: Needle<H, Searcher: ReverseSearcher<H::Target>>;

pub fn find_range<H, P>(haystack: H, needle: P) -> Option<Range<H::Target::Index>>
where
    H: Haystack,
    P: Needle<H>;

pub fn rfind_range<H, P>(haystack: H, needle: P) -> Option<Range<H::Target::Index>>
where
    H: Haystack,
    P: Needle<H, Searcher: ReverseSearcher<H::Target>>;
```

**分割**

```rust
pub fn split<H, P>(haystack: H, needle: P) -> impl Iterator<Item = H>
where
    H: Haystack,
    P: Needle<H>;

pub fn rsplit<H, P>(haystack: H, needle: P) -> impl Iterator<Item = H>
where
    H: Haystack,
    P: Needle<H, Searcher: ReverseSearcher<H::Target>>;

pub fn split_terminator<H, P>(haystack: H, needle: P) -> impl Iterator<Item = H>
where
    H: Haystack,
    P: Needle<H>;

pub fn rsplit_terminator<H, P>(haystack: H, needle: P) -> impl Iterator<Item = H>
where
    H: Haystack,
    P: Needle<H, Searcher: ReverseSearcher<H::Target>>;

pub fn splitn<H, P>(haystack: H, n: usize, needle: P) -> impl Iterator<Item = H>
where
    H: Haystack,
    P: Needle<H>;

pub fn rsplitn<H, P>(haystack: H, n: usize, needle: P) -> impl Iterator<Item = H>
where
    H: Haystack,
    P: Needle<H, Searcher: ReverseSearcher<H::Target>>;
```

**替換**

```rust
pub fn replace_with<H, P, F, W>(src: H, from: P, replacer: F, writer: W)
where
    H: Haystack,
    P: Needle<H>,
    F: FnMut(H) -> H,
    W: FnMut(H);

pub fn replacen_with<H, P, F, W>(src: H, from: P, replacer: F, n: usize, writer: W)
where
    H: Haystack,
    P: Needle<H>,
    F: FnMut(H) -> H,
    W: FnMut(H);
```

</details>

大多數演算法使用三切分（`.split_around()`）非常容易實作。例如，`split()` 可以實作為：

```rust
gen fn split<H, P>(haystack: H, needle: P) -> impl Iterator<Item = H>
where
    H: Haystack,
    P: Needle<H>,
{
    let mut searcher = needle.into_searcher();
    let mut rest = Span::from(haystack);
    while let Some(range) = searcher.search(rest.borrow()) {
        let [left, _, right] = unsafe { rest.split_around(range) };
        yield left.into();
        rest = right;
    }
    yield rest;
}
```

這些函式被作為 haystack 型別的*固有方法*轉發，例如：

```rust
impl str {
    ...

    pub fn split_mut<'a>(
        &'a mut self,
        needle: impl Needle<&'a mut str>,
    ) -> impl Iterator<Item = &'a mut str> {
        core::needle::split(self, needle)
    }

    pub fn replace<'a>(
        &'a self,
        from: impl Needle<&'a str>,
        to: &str,
    ) -> String {
        let mut res = String::with_capacity(self.len());
        core::needle::replace_with(self, from, |_| to, |r| res.push_str(r));
        res
    }

    ...
}
```

### 標準函式庫變更

* 將整個 `core::str::pattern` 模組從公開介面中移除，因為它是不穩定的。

* 添加含有上述特徵和結構體的 `core::needle` 模組。

* 為 `str`、`[T]` 和 `OsStr` 實作 `Hay`。

* 為 `∀H: Hay. &H`、`&mut str` 和 `&mut [T]` 實作 `Haystack`。

* 按照以下方式實作 `Needle`：

    * `Needle<&{mut} str>` 適用於 `char`
    * `Needle<&{mut} str>` 適用於 `&[char]` 和 `FnMut(char)->bool`
    * `Needle<&{mut} str>` 適用於 `&str`、`&&str` 和 `&String`
    * `Needle<&{mut} [T]>` 適用於 `FnMut(&T)->bool`
    * `Needle<&{mut} [T]>` 適用於 `&[T]`（其中 `T: PartialEq`）
    * `Needle<&OsStr>` 適用於 `&OsStr` 和 `&str`

* 將 `str` 的以下方法修改為使用 Needle API：

    * `.contains()`、`.starts_with()`、`.ends_with()`
    * `.find()`、`.rfind()`
    * `.split()`、`.rsplit()`
    * `.split_terminator()`、`.rsplit_terminator()`
    * `.splitn()`、`.rsplitn()`
    * `.matches()`、`.rmatches()`
    * `.match_indices()`、`.rmatch_indices()`
    * `.trim_matches()`、`.trim_left_matches()`、`.trim_right_matches()`
    * `.replace()`、`.replacen()`

    另請注意，[issue 30459] 建議棄用 `trim_{left, right}` 並將其重新命名為 `trim_{start, end}`。

* 為 `str` 添加以下回傳範圍的方法：

    * `.find_range()`、`.rfind_range()`
    * `.match_ranges()`、`.rmatch_ranges()`

* 為 `str` 添加以下可變方法，它們都應接受 `&mut self`：

    * `.split_mut()`、`.rsplit_mut()`
    * `.split_terminator_mut()`、`.rsplit_terminator_mut()`
    * `.splitn_mut()`、`.rsplitn_mut()`
    * `.matches_mut()`、`.rmatches_mut()`
    * `.match_indices_mut()`、`.rmatch_indices_mut()`
    * `.match_ranges_mut()`、`.rmatch_ranges_mut()`

* 修改 `core::str` 中的以下迭代器，使其成為對應 Needle API 迭代器的型別別名，並將其標記為棄用：

    ```rust
    macro_rules! forward_to_needle_api {
        ($($name:ident)+) => {
            $(
                #[rustc_deprecated]
                pub type $name<'a, P> = needle::ext::$name<&'a str, <P as Pattern<&'a str>>::Searcher>;
            )+
        }
    }

    forward_to_needle_api! {
        MatchIndices Matches Split SplitN SplitTerminator
        RMatchIndices RMatches RSplit RSplitN RSplitTerminator
    }
    ```

    Rust 允許型別別名是穩定的，而底層型別是不穩定的。

* 泛化 `[T]` 的這些方法以使用新的 Needle API：

    * `.split()`、`.split_mut()`、`.rsplit()`、`.rsplit_mut()`
    * `.splitn()`、`.splitn_mut()`、`.rsplitn()`、`rsplitn_mut()`
    * `.starts_with()`、`.ends_with()`

* 為 `[T]` 添加以下方法：

    * `.contains_match()`
        （*注意*：現有的 `.contains()` 方法與 Needle API 不相容）
    * `.find()`、`.rfind()`、`.find_range()`、`.rfind_range()`
    * `.matches()`、`.matches_mut()`、`.rmatches()`、`.rmatches_mut()`
    * `.match_indices()`、`.match_indices_mut()`、`.rmatch_indices()`、`.rmatch_indices_mut()`
    * `.match_ranges()`、`.match_ranges_mut()`、`.rmatch_ranges()`、`.rmatch_ranges_mut()`
    * `.trim_matches()`、`.trim_start_matches()`、`.trim_end_matches()`
    * `.replace()`、`.replacen()`（產生一個 `Vec<T>`）

* 修改 `core::slice` 中的以下迭代器，使其成為對應 Needle API 迭代器的型別別名，並將其標記為棄用：

    ```rust
    macro_rules! forward_to_needle_api {
        ($($name:ident $name_mut:ident)+) => {
            $(
                #[rustc_deprecated]
                pub type $name<'a, T, P> = needle::ext::$name<&'a [T], ElemSearcher<P>>;
                #[rustc_deprecated]
                pub type $name_mut<'a, T, P> = needle::ext::$name<&'a mut [T], ElemSearcher<P>>;
            )+
        }
    }

    forward_to_needle_api! {
        Split SplitMut
        SplitN SplitNMut
        RSplit RSplitMut
        RSplitN RSplitNMut
    }
    ```

* 將所有不可變的 Needle API 演算法添加到 `OsStr`。`.replace()` 和 `.replacen()` 方法應產生一個 `OsString`。

### 效能

`pattern_3` 套件的基準測試顯示，使用 Needle API（「v3.0 API」）的演算法接近或遠快於 libstd 中使用 v1.0 的對應方法。

主要效能改進來自 `trim()`。在 v1.0 中，`trim()` 依賴於 `Searcher::next_reject()` 方法，這需要初始化一個 searcher 並計算雙向搜尋演算法的關鍵常數。搜尋演算法主要關注快速跳過不匹配的部分，但 `.next_reject()` 的目的是找到不匹配，因此 searcher 並不適合用於 `trim()`。這就是 v3.0 中引入 `Consumer` 特徵的原因。

<details><summary>基準測試摘要</summary>

（數字越低越好）

| 測試案例 | v3.0 時間變化 |
|-----------|-----------:|
| `contains('!')` | −75% |
| `contains("!")` | −26% |
| `ends_with('/')` | −31% |
| `ends_with('💤')` | +32% |
| `find('_')` | −80% |
| `find('💤')` | −74% |
| `find(_ == ' ')` | −30% |
| `match_indices("").count()` | −26% |
| `match_indices("a").count()` | −5% |
| `rfind('_')` | −18% |
| `rfind('💤')` | −18% |
| `rfind(_ == ' ')` | −8% |
| `split(" ").count()` | −4% |
| `split("a").count()` | −1% |
| `split("ad").count()` | −20% |
| `starts_with('/')` | −70% |
| `starts_with('💤')` | −56% |
| `starts_with("💩💩")` | −40% |
| `starts_with(_.is_ascii())` | −11% |
| `trim_end('!')` | −19% |
| `trim_end("m!")` | −97% |
| `trim_left(_.is_ascii())` | −57% |
| `trim_right(_.is_ascii())` | −54% |
| `trim_start('💩')` | −32% |
| `trim_start("💩💩")` | −97% |

</details>

## 缺點
[drawbacks]: #drawbacks

* 此 RFC 建議泛化一些 `str` 和 `[T]` 的已穩定化方法以適應 Needle API。這可能會導致型別推斷中斷。

* Haystack 特徵的某些部分（例如 `.restore_range()` 方法）可能不夠直觀。

* 此 RFC 未解決 [issue 27721] 中提出的一些問題：

    1. v3.0 仍然假設嚴格的從左到右或從右到左的搜尋。某些小眾資料結構（例如 [後綴表][suffix table]）作為 haystack 會以不特定的順序回傳匹配，因此無法被支援。

        [suffix table]: https://docs.rs/suffix/1.0.0/suffix/struct.SuffixTable.html#method.positions

    2. needle 在轉換為 Searcher 或 Consumer 時仍然會被移動（moved）。取得 needle 的完整所有權可能會阻止某些使用情境……？

* 此 RFC 的穩定化受到 [RFC 1672]（基於關聯型別的不相交性）的阻礙，而該 RFC 已被推遲。

    目前預設的 Needle 實作對某些型別使用了覆蓋所有 haystack 的 impl（`impl<H: Haystack<Target = A>> Needle<H> for N`），對其他型別則使用個別型別的 impl（`impl<'h> Needle<&'h A> for N`）。理想情況下，*每個*這樣的 impl 都應使用全覆蓋 impl。不幸的是，由於缺少 RFC 1672，這些 impl 之間會發生衝突：

    ```rust
    // 1.
    impl<'p, H> Needle<H> for &'p [char]
    where
        H: Haystack<Target = str>,
    { ... }
    impl<'p, H> Needle<H> for &'p [T] // `T` can be `char`
    where
        H: Haystack<Target = [T]>,
        T: PartialEq + 'p,
    { ... }

    // 2.
    impl<H, F> Needle<H> for F
    where
        H: Haystack<Target = str>,
        F: FnMut(char) -> bool,
    { ... }
    impl<T, H, F> Needle<H> for F
    where
        H: Haystack<Target = [T]>,
        F: FnMut(&T) -> bool, // `F` can impl both `FnMut(char)->bool` and `FnMut(&T)->bool`.
        T: PartialEq,
    { ... }

    // 3.
    impl<'p, H> Needle<H> for &'p str
    where
        H: Haystack<Target = str>,
    { ... }
    impl<'p, H> Needle<H> for &'p str
    where
        H: Haystack<Target = OsStr>,
    { ... }
    ```

    我們目前提供具體的 impl，例如 `impl<'h, 'p> Needle<&'h OsStr> for &'p str` 作為解決方案，但如果我們在 RFC 1672 實作之前穩定化 `Needle` 特徵，第三方 crate 可以插入一個 impl：

    ```rust
    struct MyOsString { ... };
    impl Deref for MyOsString {
        type Target = OsStr;
        ...
    }
    impl Haystack for MyOsString { ... }

    impl<'p> Needle<MyOsString> for &'p str { ... }
    ```

    並導致標準函式庫無法進一步泛化（這是一個破壞性變更）。

    RFC 1672 目前在 `chalk` 整合完成之前無法被重新開啟。

## 原理與替代方案
[alternatives]: #alternatives

### 原則

以下是 v3.0 所遵循的一些指導原則。

#### 泛型演算法

1. Needle API 應定義一個介面，使得能夠輕鬆實作標準函式庫目前提供的所有演算法：

    * `starts_with()`、`ends_with()`
    * `trim_left_matches()`、`trim_right_matches()`、`trim_matches()`
    * `contains()`、`find()`、`rfind()`
    * `matches()`、`rmatches()`、`match_indices()`、`rmatch_indices()`
    * `split()`、`rsplit()`、`split_terminator()`、`rsplit_terminator()`
    * `splitn()`、`rsplitn()`
    * `replace()`、`replacen()`

2. 在撰寫這些演算法時，不應需要「非本地 unsafe」。主要是，我們不應該需要手動進行借用檢查（例如確保跨函式沒有重疊的可變切片）。

#### Haystack 實作者

3. 必須支援標準切片型別：`&str`、`&mut str`、`&[T]`、`&mut [T]`、`Vec<T>` 和 `&OsStr`。

4. API 應與鏈結串列和繩狀（rope）資料結構作為 haystack 相容，假設我們已實作自定義 DST 或 GAT。

#### Needle/Searcher 實作者

5. 必須支援 `&str` 和 `&mut str` 的現有 needle：

    * `char`
    * `FnMut(char) -> bool`、`&[char]`
    * `&str`、`&&str`、`&String`

    此外，這些重新實作的速度不應低於標準函式庫中現有的速度。

6. 必須支援 `&[T]`、`&mut [T]` 和 `Vec<T>` 的以下 needle：

    * `FnMut(&T) -> bool`
    * `&[T]`（其中 `T: PartialEq`）

7. 必須支援 `&OsStr` 的以下 needle：

    * `&str`
    * `&OsStr`

8. 應該可以在 `regex` 套件中為 `&Regex` 實作 `Needle`。

9. 不應需要為 `&[T]`、`&mut [T]` 和 `Vec<T>` 分別實作三次 `Searcher`。searcher 應依賴於這些型別都可以被借用為 `&[T]`。

### 設計原理

本節列出了一些塑造 v3.0 的重要使用情境。

#### 不再有 `.next_reject()`

在 v1.0 中，searcher 提供了一個 `.next()` 方法，回傳前方所見的內容：匹配、不匹配或字串結束，然後推進游標。

除了 `starts_with()`/`ends_with()` 之外，沒有任何泛型演算法使用 `.next()` 的完整功能。其餘的完全依賴 `.next()` 的過濾版本：

* `.next_match()`，產生匹配的範圍，用於 `matches()` 和 `split()` 等。
* `.next_reject()`，產生不匹配的範圍，用於 `trim()`。

實作 `.next()` 有時並不簡單。在 v1.2 中，此方法被完全廢除，改為直接實作 `.next_match()` 和 `.next_reject()`。`starts_with()` 方法改為通過 Needle 特徵中的特化方法來支援。

然而，我們看到即使是 `.next_reject()` 也不是顯而易見的。鑑於 `.next_reject()` 只用於 `trim()`，在 v3.0 中我們決定也移除此方法，改為讓 Needle 直接實作 `trim()`。

#### 在 `&mut str` 中搜尋

在 v2.0 及之前的所有 Pattern API 版本中，「haystack」直接由 searcher 管理。

```rust
// v2.0
trait Pattern<H: PatternHaystack> {
    type Searcher: Searcher<H>;
    fn into_searcher(self, haystack: H) -> Self::Searcher;
}
trait Searcher<H: PatternHaystack> {
    fn haystack(&self) -> H::Haystack; // e.g. returns (*mut u8, *mut u8) for H = &mut str
    fn next_match(&mut self) -> Option<(H::Cursor, H::Cursor)>;
    ...
}
```

像 `matches()` 和 `split()` 這樣的泛型演算法會將游標對轉回切片。對於可變切片，這意味著邏輯上 searcher 和 `matches()`/`split()` 迭代器都持有相同可變切片的副本，這違反了「別名互斥與可變性」（Aliasing XOR Mutability）規則。

可以通過讓 searcher 仔細編寫，不回頭查看通過 `next_match()`/`next_reject()`/`next_match_back()`/`next_reject_back()` 給出的部分來避免這種情況，然而這種 unsafe 非常不 Rust 風格（與「無懼並發」相矛盾）。

更好的避免方式是確保 haystack 有唯一的所有者。因此，泛型演算法現在必須*借用* haystack 以供 searcher 使用：

```rust
// v3.0-alpha.1
trait Needle<H: Haystack> {
    type Searcher: Searcher<H>;
    fn into_searcher(self) -> Self::Searcher;
    //^ searcher no longer captures the haystack.
}
trait Searcher<H: Haystack> {
    // no more haystack() method.
    fn search(&mut self, haystack: &H) -> Option<Range<H::Index>>;
}
```

`matches()` 演算法可以完全負責從其擁有的 haystack 中分割出不重疊的切片：

```rust
// v3.0-alpha.1
gen fn matches<H: Haystack, P: Needle<H>>(mut haystack: H, needle: P) -> impl Iterator<Item = H> {
    let mut searcher = needle.into_searcher();
    while let Some(range) = searcher.search(&haystack) {
        // split the haystack into 3 parts.
        let [_, matched, rest] = haystack.split_around(range);
        haystack = rest;
        yield matched;
    }
}
```

#### 匹配 `&Regex`

在上面的原型中，我們總是將剩餘的 haystack 傳入 `.search()`。這對於內建的 needle 型別（如 `char` 和 `&str`）效果很好，但對於更進階的正規表達式 needle 來說完全無效。

主要問題在於錨點和環視斷言。像 `^` 和 `$` 這樣的錨點取決於切片出現的實際位置。像 `(?=foo)`、`(?<!foo)` 和 `\b` 這樣的環視斷言取決於可能已經匹配過的部分。這意味著為了讓正規表達式能夠正常工作，我們必須傳遞整個 haystack（而不只是剩餘部分），以及一個指示應匹配哪個部分的範圍。

事實上，這種行為與所有主流正規表達式函式庫一致，例如 [`regex`]、[`onig`] 和 [`pcre`]。

```rust
// v3.0-alpha.2
trait Searcher<H: Haystack> {
    fn search(&mut self, full_haystack: &H, range: Range<H::Index>) -> Option<Range<H::Index>>;
}
```

這個 API 與 `&mut str` 作為 haystack 完全衝突。對於 `&mut str` 而言，環視斷言本來就不相容，這沒問題，但對於需要同時支援「用 `char` 匹配 `&mut str`」和「用 `&Regex` 匹配 `&str`」的 `matches()` 而言就不行了。

我們通過將 haystack 和範圍視為一個稱為 **span** 的單一實體來解決此問題：

```rust
// v3.0-alpha.3
trait Searcher<H: Haystack> {
    fn search(&mut self, span: (&H, Range<H::Index>)) -> Option<Range<H::Index>>;
}
gen fn matches<H: Haystack, P: Needle<H>>(haystack: H, needle: P) -> impl Iterator<Item = H> {
    let mut searcher = needle.into_searcher();
    let mut span = (haystack, haystack.start_index()..haystack.end_index());
    while let Some(range) = searcher.search((&span.0, span.1.clone())) {
        // split the span into 3 parts.
        let [_, matched, rest] = span.split_around(range);
        span = rest;
        yield matched.0.slice_unchecked(matched.1);
    }
}
```

對於 `&str` 的 span，我們會實作 `.split_around()` 以保留原始 haystack，只分割範圍。而對於 `&mut str`，此方法會將 haystack 拆開。

我們分別稱之為*共享 span* 和*唯一 span*。共享 span 的分割行為實際上與 haystack 無關，操作完全在 Range 上進行。因此，我們可以通過在標準函式庫中提供 `Span<H>` 來減少重複實作。Haystack 實作只需通過標記特徵指定選擇哪種方式。

```rust
// v3.0-alpha.4
trait SharedHaystack: Haystack + Clone {}

struct Span<H: Haystack> {
    haystack: H,
    range: Range<H::Index>,
}

impl<H: Haystack> Span<H> {
    fn split_around(self, range: Range<H::Index>) -> [Self; 3];
    fn borrow(&self) -> (&H::Target, Range<H::Index>);
    ...
}

gen fn matches<H: Haystack, P: Needle<H>>(haystack: H, needle: P) -> impl Iterator<Item = H> {
    let mut searcher = needle.into_searcher();
    let mut span = H::Span::from(haystack);
    while let Some(range) = searcher.search(span.borrow()) {
        let [_, matched, rest] = span.split_around(range);
        span = rest;
        yield H::from(matched);
    }
}
```

#### Hay：避免重複

當我們同時支援搜尋 `&str` 和 `&mut str` 時，通常需要為這兩種型別實作相同的演算法。v2.0 使用巨集來解決這個問題，雖然有效但不夠優雅。

由於 `&str` 和 `&mut str` 都可以借用為 `str`，我們可以強制每個 haystack 實作 `Borrow`。我們稱這個被借用的型別為 **hay**。搜索者（searcher）可以只在 hay 上工作，而不是在 haystack 上。

```rust
// v3.0-alpha.5
unsafe trait Haystack: Deref<Target: Hay> {
    ...
}
trait Searcher<A: Hay + ?Sized> {
    fn search(&mut self, span: Span<&A>) -> Option<Range<A::Index>>;
}
```

不幸的是，Needle 必須與 Haystack 相關聯，因為我們不能允許「用 `&Regex` 匹配 `&mut str`」的情況發生。因此仍然需要巨集，但不是圍繞整個模組。

```rust
// v3.0-alpha.5
trait Needle<H: Haystack> {
    type Searcher: Searcher<H::Target>;
    ...
}
```

#### Consumer

在 v2.0 及之前，pattern（needle）需要特化 `starts_with()` 和 `ends_with()`。

```rust
// v2.0
trait Pattern<H: PatternHaystack> {
    ...
    fn is_prefix_of(self, haystack: H) -> bool;
    fn is_suffix_of(self, haystack: H) -> bool where Self::Searcher: ReverseSearcher<H>;
}
```

在 v3.0 中，我們從 Searcher 中移除了 `.next_reject()`，因此 Needle 也需要提供 `.trim_start()` 和 `.trim_end()`，使得 `Needle` 特徵相當龐大。

直接在 `Needle` 內放置這些特化方法有許多缺點：

1. [Issue 20021] 意味著 `&Regex` 的 `Needle` 實作仍然需要實作 `.is_suffix_of()` 和 `.trim_end()`，即使它們是 `unimplemented!()`
2. 這兩個方法不直接使用 searcher，但受 `where Self::Searcher: ReverseSearcher<H>` 約束，感覺很奇怪。
3. 更多的程式碼需要重複才能委派一個實作，例如從 `&str` 到 `&[u8]`。

一個解決方案是將 `.is_prefix_of()` 和 `.trim_start()` 直接移到 `Searcher` 中。然而，searcher 有時需要對這些操作來說不必要的預處理。因此，我們改為將它們放入一個單獨的實體，稱為 *consumer*。

```rust
// v3.0-alpha.6
trait Needle<H: Haystack> {
    type Consumer: Consumer<H::Target>;
    fn into_consumer(self) -> Self::Consumer;
    ...
}
trait Consumer<A: Hay + ?Sized> {
    fn is_prefix_of(&mut self, hay: &A) -> bool;
    fn trim_start(&mut self, hay: &A) -> A::Index;
}
```

我們觀察到 `.is_prefix_of()` 和 `.trim_start()` 有一個共同點：它們都只匹配文字的開頭。這讓我們只需要在 `Consumer` 特徵中要求一個方法。

```rust
// v3.0-alpha.7
trait Consumer<A: Hay + ?Sized> {
    fn consume(&mut self, hay: Span<&A>) -> Option<A::Index>;
    fn trim_start(&mut self, hay: &A) -> A::Index { /* default impl */ }
}
```

`starts_with()` 和 `trim()` 都可以有效地以 `.consume()` 為基礎來實作，雖然對某些 needle 來說特化的 `trim()` 可能更快，所以我們保留了這個預設方法。

### 雜項決策

#### 使用 `usize` 作為索引而非指標

Pattern API v1.3–v2.0 都使用游標（指標）作為主要的索引方法。v3.0 仍然支援基於游標的索引，但對於內建切片型別（`str`、`[T]` 和 `OsStr`）恢復使用 `usize`。有兩個原因：

1. **零大小型別**。零大小型別（ZST）切片（例如 `[()]`）的所有元素都有相同的指標。正確的 haystack/searcher 實作需要檢查 `size_of::<T>()` 並在大小為 0 時將索引編碼到（非零）指標中。這使得程式碼非常醜陋且容易出錯（例如 v2.0 的實作就沒有考慮 ZST）。

2. **沒有效能優勢**。我們測試了效能，發現使用整數索引或游標指標的效能相似。

#### DST 而非 GAT

我們通過引入 `Hay` 特徵來共享 searcher 實作，作為 `Haystack` 特徵的解參照目標，即 `&[T]`、`&mut [T]` 和 `Vec<T>` 都會委派給 `[T]`：

```rust
unsafe trait Haystack: Deref<Target: Hay> + Sized {
    ...
}
unsafe trait Searcher<A: Hay + ?Sized> {
    fn search(&mut self, span: Span<&A>) -> Option<Range<A::Index>>;
}
```

問題在於並非每個 haystack 都可以被解參照。對切片以外的任何型別的適當支援都需要自定義動態大小型別（DST）。

另一種形式是通過泛型關聯型別（GAT）委派給共享 haystack：

```rust
unsafe trait Haystack: Sized {
    type Shared<'a>: SharedHaystack;
    fn borrow(&self) -> Self::Shared<'_>;
    ...
}
unsafe trait Searcher<H: SharedHaystack> {
    fn search(&mut self, span: Span<H>) -> Option<Range<H::Index>>;
}
```

我們決定採用 DST 方式，因為：

1. **非切片 haystack 很少見**。v3.0 旨在支援的內建型別都有對應的內建 DST（`str`、`[T]` 和 `OsStr`），使得自定義 DST 的問題在標準函式庫中無關緊要。

2. **GAT 尚未實作**。雖然 GAT 的 RFC 已被接受，但實作尚未落地到 Rust 編譯器，使得無法創建測試原型。

#### `Deref` 而非 `Borrow`

`Haystack` 特徵繼承 `Deref` 並要求其 `Target` 實作 `Hay`。另一種方式是改為擴展 `Borrow`：

```rust
unsafe trait Haystack: Borrow<Self::Hay> + Sized {
    type Hay: Hay + ?Sized;
    ...
}
```

`Borrow` 的優勢在於它不迫使我們依賴自定義 DST，因為 `∀T. T: Borrow<T>`，但這並非全貌——擁有型 `LinkedList<T>` 無法實作 `Hay`，因為它無法正確實作 `slice_unchecked(&self, ...) -> &Self`（我們無法憑空製造一個借用的子列表）。

因此，更通用的 `Borrow` 特徵相比 `Deref` 沒有任何優勢。

#### Searcher 使 Hay 成為輸入型別而非關聯型別

`Searcher` 和 `Consumer` 特徵將 hay 作為輸入型別。這使得任何依賴 `ReverseSearcher` 的演算法也需要明確指定 hay。

```rust
trait Searcher<A: Hay + ?Sized> {
    fn search(&mut self, span: Span<&A>) -> Option<Range<A::Index>>;
}

fn rfind<H, P>(haystack: H, needle: P) -> Option<H::Target::Index>
where
    H: Haystack,
    P: Needle<H>,
    P::Searcher: ReverseSearcher<H::Target>; // <---
```

另一種方式是將 Hay 設為關聯型別：

```rust
trait Searcher {
    type Hay: Hay + ?Sized;
    fn search(&mut self, span: Span<&Self::Hay>) -> Option<Range<Self::Hay::Index>>;
}

fn rfind<H, P>(haystack: H, needle: P) -> Option<H::Target::Index>
where
    H: Haystack,
    P: Needle<H>,
    P::Searcher: ReverseSearcher;
```

這意味著一個 searcher 型別只能搜尋一種 haystack。但事實上 searcher 經常被共享，例如雙向搜尋演算法被 `&[T]`、`&str` 和 `&OsStr` 的 needle 共享。關聯型別會迫使創建許多包裝型別，這很麻煩。

因此，我們與 v2.0 及之前的選擇一樣，繼續將 hay 作為輸入型別。

#### `contains()` 的特化

v3.0 移除了 `Needle::is_contained_in()` 方法。`contains()` 演算法簡單地回傳 `searcher.search(span).is_some()`。微基準測試顯示沒有效能下降，因此為了減少 API 表面，該方法被移除。

#### `&[T]` 的 Needle 只需要 `T: PartialEq`

子切片搜尋如今使用雙向搜尋演算法，該演算法需要有序的字母表，即 `T: Ord`。然而，已有兩個穩定化的 API 只假設 `T: PartialEq`：

```rust
impl<T> [T] {
    pub fn starts_with(&self, needle: &[T]) -> bool
    where
        T: PartialEq;

    pub fn ends_with(&self, needle: &[T]) -> bool
    where
        T: PartialEq;
}
```

雖然我們可以只讓 `starts_with`/`ends_with` 綁定在 `PartialEq` 上，並讓其餘的陣列搜尋演算法需要 `T: Ord`，但這樣做感覺非常不一致。

通過特化（specialization），這個困境可以輕鬆解決：我們將回退到只需要 `T: PartialEq` 的演算法（例如 [`galil-seiferas`] 甚至是樸素搜尋），並在 `T: Ord` 時使用更快的雙向演算法。

#### 不為 `search` 和 `consume` 提供預設實作

在 `Searcher` 和 `Consumer` 特徵中，`.search()` 和 `.consume()` 可以互相實作：

```rust
impl<A, C> Searcher<A> for C
where
    A: Hay + ?Sized,
    C: Consumer<A>,
{
    fn search(&mut self, span: Span<&A>) -> Option<Range<A::Index>> {
        // we can implement `search` in terms of `consume`
        let (hay, range) = span.into_parts();
        loop {
            unsafe {
                if let Some(end) = self.consume(Span::from_span(hay, range.clone())) {
                    return Some(range.start..end);
                }
                if range.start == range.end {
                    return None;
                }
                range.start = hay.next_index(range.start);
            }
        }
    }
}

impl<A, S> Consumer<A> for S
where
    A: Hay + ?Sized,
    S: Searcher<A>,
{
    fn consume(&mut self, span: Span<&A>) -> Option<A::Index> {
        // we can implement `consume` in terms of `search`
        let start = span.original_range().start;
        let range = self.search(span)?;
        if range.start == start {
            Some(range.end)
        } else {
            None
        }
    }
}
```

這些回退方案只應在 needle 不允許更高效實作時使用，而這通常不是事實。為了鼓勵 needle 的實作者同時支援這兩種原語（他們應該完全控制細節），我們將它們保留為必要方法。

#### 所有事物的命名

* **Haystack**。從 v1.0 的 `Searcher::haystack()` 方法繼承而來。v2.0 稱之為 `PatternHaystack`，因為 `Haystack` 是一個指向游標範圍的關聯型別，但 v3.0 放棄了純游標設計，因此可以為特徵選擇更短的名稱。

* **Hay**。選擇作為「Haystack」的較短但相關的名稱，類似於 `String` → `str` 和 `PathBuf` → `Path` 的關係。

* **Needle**。從 `Pattern` 重新命名，以消除與語言的模式匹配的混淆。稱之為「needle」以與「haystack」配對。

* **Searcher::search()**。「Searcher」的名稱與 v1.0 相同。該方法從 `.next_match()` 重新命名，因為它需要接受一個 span 作為輸入，因此不再像迭代器那樣。重新命名為 `.search()` 是一個更短的動詞，也與特徵名稱一致。

* **Consumer::consume()**。這個名稱幾乎是隨意選擇的，因為這個操作沒有好的名稱。此名稱取自 [`re2` 函式庫][re2-consume] 中的相同函式。

    * `Consumer` 與 `Searcher` 完全不同。稱其為 `PrefixSearcher` 或 `AnchoredSearcher` 會暗示一個不存在的子類化關係。

    * 我們也希望一個只有單個詞的名稱。

    * 我們希望名稱*不*以字母 **S** 開頭，這樣在快速掃描程式碼時可以輕鬆區分它和 `Searcher`，特別是當涉及 `ReverseXxxer` 時。

    * 「Matcher」（使用 Python 的名稱）與現有的 `.matches()` 方法不相容。此外，「match」在其他函式庫中的含義非常模糊。

    <details><summary>其他語言和函式庫的名稱</summary>

    | 函式庫                    | 子字串            | 文字起始          | 整個字串              |
    |---------------------------|-------------------|-------------------|-----------------------|
    | [C# (.NET)][cs-regex]     | `Match`           | -                 | -                     |
    | [C++][cpp-regex]          | `regex_search`    | -                 | `regex_match`         |
    | [D][d-regex]              | `matchFirst`      | -                 | -                     |
    | [Dart][dart-regex]        | `firstMatch`      | `matchAsPrefix`   | -                     |
    | [Erlang][erlang-regex]    | `run`             | (`anchored`)      | -                     |
    | [Go][go-regex]            | `Find`            | -                 | -                     |
    | [Haskell][haskell-regex]  | `match`           | -                 | -                     |
    | [ICU][icu-regex]          | `find`            | `lookingAt`       | `matches`             |
    | [Java (JVM)][java-regex]  | `find`            | `lookingAt`       | `matches`             |
    | [JavaScript][js-regex]    | `exec`/`match`    | -                 | -                     |
    | [Kotlin][kotlin-regex]    | `find`            | -                 | `matchEntire`         |
    | [Lua][lua-regex]          | `find`/`match`    | -                 | -                     |
    | [Nim][nim-regex]          | `find`            | -                 | `match`               |
    | [OCaml][ocaml-regex]      | `search_forward`  | `string_match`    | -                     |
    | [Oniguruma][onig-regex]   | `onig_search`     | -                 | `onig_match`          |
    | [PCRE2][pcre2-regex]      | `pcre2_match`    | (`PCRE2_ANCHORED`) | (`PCRE2_ENDANCHORED`) |
    | [POSIX][posix-regex]      | `regexec`         | -                 | -                     |
    | [Python][python-regex]    | `search`          | `match`           | `fullmatch`           |
    | [re2][re2-regex]          | `PartialMatch`    | `Consume`         | `FullMatch`           |
    | [Ruby][ruby-regex]        | `match`           | -                 | -                     |
    | [Rust][rust-regex]        | `find`            | -                 | -                     |
    | [Scala][scala-regex]      | `findFirstIn`     | `findPrefixOf`    | -                     |
    | [Swift][swift-regex]      | `firstMatch`      | -                 | -                     |

    [cs-regex]: https://docs.microsoft.com/en-us/dotnet/api/system.text.regularexpressions.regex
    [cpp-regex]: https://en.cppreference.com/w/cpp/regex
    [d-regex]: https://dlang.org/phobos/std_regex.html
    [dart-regex]: https://api.dartlang.org/stable/1.24.3/dart-core/Pattern-class.html
    [java-regex]: https://docs.oracle.com/javase/10/docs/api/java/util/regex/Matcher.html
    [js-regex]: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Guide/Regular_Expressions
    [pcre2-regex]: https://pcre.org/current/doc/html/pcre2api.html#SEC27
    [swift-regex]: https://developer.apple.com/documentation/foundation/nsregularexpression
    [icu-regex]: http://icu-project.org/apiref/icu4c/classRegexMatcher.html
    [ruby-regex]: https://ruby-doc.org/core-2.5.0/Regexp.html
    [ocaml-regex]: http://caml.inria.fr/pub/docs/manual-ocaml/libref/Str.html
    [go-regex]: https://golang.org/pkg/regexp/
    [kotlin-regex]: https://kotlinlang.org/api/latest/jvm/stdlib/kotlin.text/-regex/
    [scala-regex]: https://www.scala-lang.org/api/current/scala/util/matching/Regex.html
    [lua-regex]: https://www.lua.org/manual/5.3/manual.html#6.4
    [nim-regex]: https://nim-lang.org/docs/re.html
    [python-regex]: https://docs.python.org/3/library/re.html
    [erlang-regex]: http://erlang.org/doc/man/re.html
    [haskell-regex]: https://hackage.haskell.org/package/regex-base-0.93.2/docs/Text-Regex-Base-RegexLike.html
    [posix-regex]: http://pubs.opengroup.org/onlinepubs/9699919799//functions/regexec.html
    [rust-regex]: https://docs.rs/regex/1.0.1/regex/struct.Regex.html
    [onig-regex]: https://github.com/kkos/oniguruma/blob/master/doc/API
    [re2-regex]: https://github.com/google/re2/blob/master/re2/re2.h

    </details>

* **rsearch()**、**rconsume()**。反向搜尋演算法的常見命名慣例是加上 `r` 前綴，因此特徵方法也遵循同樣的做法。

* **Span**。此名稱取自 rustc 編譯器。

### 替代方案

* 除了 `Searcher` 和 `Haystack` 之外，所有事物的名稱都尚未最終確定。

## 先前的工作

### 先前的嘗試

#### v1.0

現有的 `Pattern` API 是在 [RFC 528] 中引入的，為字串上的多種搜尋相關操作提供一個通用介面。RFC 被接受後有幾次小幅修訂，但直到今日仍是不穩定的 API。

`Pattern` 目前為以下型別實作：

* `char` — 在字串中搜尋單個字元。
* `&[char]` — 在字串中搜尋字元集合。
* `&str`、`&&str`、`&String` — 搜尋子字串。
* `FnMut(char) -> bool` — 根據字元的屬性搜尋。
* `&regex::Regex` — 通過正規表達式搜尋（通過 `regex` 套件提供）。

```rust
trait Pattern<'a> {
    type Searcher: Searcher<'a>;
    fn into_searcher(self, haystack: &'a str) -> Self::Searcher;

    fn is_contained_in(self, haystack: &'a str) -> bool { ... }
    fn is_prefix_of(self, haystack: &'a str) -> bool { ... }
    fn is_suffix_of(self, haystack: &'a str) -> bool where Self::Searcher: ReverseSearcher<'a> { ... }
}
```

`Pattern` 特徵是一個建造者物件。要執行搜尋，實作者會將自身轉換為 `Searcher` 物件。這種轉換有兩個用途：

1. 預處理模式以允許更快的演算法，例如，子字串搜尋的 `Pattern::into_search` 會計算執行雙向搜尋演算法所需的關鍵資訊。
2. 儲存可變的搜尋狀態。

```rust
unsafe trait Searcher<'a> {
    fn haystack(&self) -> &'a str;
    fn next_match(&mut self) -> Option<(usize, usize)> { ... }
    fn next_reject(&mut self) -> Option<(usize, usize)> { ... }
    fn next(&mut self) -> SearchStep;
}
```

呼叫 `next_match()` 或 `next_reject()` 會產生一個範圍：

* `next_match()` — 回傳 haystack 中下一個匹配模式單一實例的子字串範圍。
* `next_reject()` — 回傳 haystack 中下一個不包含任何模式的最長子字串範圍。

（`next()` 呼叫交錯了以上兩種方法。）

```rust
// for simplicity, `where` clauses involving ReverseSearcher and DoubleEndedSearcher are omitted.
impl str {
    fn contains(&'a self, pat: impl Pattern<'a>) -> bool;
    fn starts_with(&'a self, pat: impl Pattern<'a>) -> bool;
    fn find(&'a self, pat: impl Pattern<'a>) -> Option<usize>;
    fn split(&'a self, pat: impl Pattern<'a>) -> impl Iterator<Item = &'a str>;
    fn split_terminator(&'a self, pat: impl Pattern<'a>) -> impl Iterator<Item = &'a str>;
    fn splitn(&'a self, n: usize, pat: impl Pattern<'a>) -> impl Iterator<Item = &'a str>;
    fn matches(&'a self, pat: impl Pattern<'a>) -> impl Iterator<Item = &'a str>;
    fn match_indices(&'a self, pat: impl Pattern<'a>) -> impl Iterator<Item = (usize, &'a str)>;
    fn trim_left_matches(&'a self, pat: impl Pattern<'a>) -> &'a str;
    fn replace(&'a self, from: impl Pattern<'a>, to: &str) -> String;
    fn replacen(&'a self, from: impl Pattern<'a>, to: &str, count usize) -> String;

    // The following requires the Pattern's Searcher to additionally be constrained by `ReverseSearcher`
    fn ends_with(&'a self, pat: impl Pattern<'a>) -> bool;
    fn rfind(&'a self, pat: impl Pattern<'a>) -> Option<usize>;
    fn rsplit(&'a self, pat: impl Pattern<'a>) -> impl Iterator<Item = &'a str>;
    fn rsplit_terminator(&'a self, pat: impl Pattern<'a>) -> impl Iterator<Item = &'a str>;
    fn rsplitn(&'a self, n: usize, pat: impl Pattern<'a>) -> impl Iterator<Item = &'a str>;
    fn rmatches(&'a self, pat: impl Pattern<'a>) -> impl Iterator<Item = &'a str>;
    fn rmatch_indices(&'a self, pat: impl Pattern<'a>) -> impl Iterator<Item = (usize, &'a str)>;
    fn trim_right_matches(&'a self, pat: impl Pattern<'a>) -> &'a str;

    // The following requires the Pattern's Searcher to additionally be constrained by `DoubleEndedSearcher`
    fn trim_matches(&'a self, pat: impl Pattern<'a>) -> &'a str;
}
```

利用 `SearchStep` 串流的結果，Pattern API 可以用來實作上述字串方法。

雖然 pattern 到 searcher 的轉換在搜尋整個 haystack 時很有益，但在像 `starts_with` 和 `ends_with` 這樣的簡單函式中通常是浪費的（子切片相等性檢查是最佳的）。因此，提供了像 `Pattern::is_prefix_of` 這樣的特化方法。

#### v1.2–v1.5

Rust 中的 `Pattern` API 只支援搜尋字串。[嘗試][v1.5-comment]將其演化為任意 haystack 型別的方式可以在倉庫 [Kimundi/pattern_api_sketch] 中找到。

```rust
trait Pattern<H: SearchPtrs>: Sized {
    type Searcher: Searcher<H>;
    fn into_searcher(self, haystack: H) -> Self::Searcher;
    ...
}

unsafe trait Searcher<H: SearchPtrs> {
    fn haystack(&self) -> H::Haystack;
    fn next_match(&mut self) -> Option<(H::Cursor, H::Cursor)>;
    fn next_reject(&mut self) -> Option<(H::Cursor, H::Cursor)>;
}
```

最明顯的變化是將所有的 `&'a str` 替換為任意型別 `H`。該型別仍然需要「表現得像一個字串」，因此有 `SearchPtrs` 約束，它將用於將游標對（相當於字節偏移量）轉換為 `split` 和 `match` 方法的 haystack 的「子字串」。

```rust
trait SearchPtrs { // e.g. implemented for &str
    type Haystack: Copy; // e.g. (*const u8, *const u8)
    type Cursor: Copy; // e.g. *const u8

    unsafe fn offset_from_start(hs: Self::Haystack, begin: Self::Cursor) -> usize;
    unsafe fn range_to_self(hs: Self::Haystack, start: Self::Cursor, end: Self::Cursor) -> Self;
    unsafe fn cursor_at_front(hs: Self::Haystack) -> Self::Cursor;
    unsafe fn cursor_at_back(hs: Self::Haystack) -> Self::Cursor;
}
```

#### v2.0

[v2.0 API][Kimundi/rust_pattern_api_v2] 是由於 [RFC 1309] 而引入的，試圖也支援 `OsStr`。但除了 `OsStr` 的支援之外，v2.0 API 本質上與 v1.5 API 相同。

```rust
trait Pattern<H: PatternHaystack>: Sized {
    type Searcher: Searcher<H>;
    fn into_searcher(self, haystack: H) -> Self::Searcher;
    ...
}

unsafe trait Searcher<H: PatternHaystack> {
    fn haystack(&self) -> H::Haystack;
    fn next_match(&mut self) -> Option<(H::Cursor, H::Cursor)>;
    fn next_reject(&mut self) -> Option<(H::Cursor, H::Cursor)>;
}

trait PatternHaystack: Sized { // same as SearchPtrs in v1.5
    type Haystack: Copy;
    type Cursor: Copy + Ord;
    type MatchType; // yielded item types from `matches()` and `split()`

    fn into_haystack(self) -> Self::Haystack;
    fn offset_from_front(hs: Self::Haystack, begin: Self::Cursor) -> usize;
    fn cursor_at_front(hs: Self::Haystack) -> Self::Cursor;
    fn cursor_at_back(hs: Self::Haystack) -> Self::Cursor;
    unsafe fn range_to_self(hs: Self::Haystack, start: Self::Cursor, end: Self::Cursor) -> Self::MatchType;
    fn match_type_len(mt: &Self::MatchType) -> usize;
}
```

### Haskell

Haskell 可能是少數擁有泛型字串匹配 API 的語言之一，因為它像 Rust 一樣擁有如此多的字串型別，而且沒有官方的正規表達式實作（不像 C++ 那樣，不會讓人洞察 `Searcher` 介面應該如何設計）。

Haskell 的 [`regex-base`] 是為正規表達式匹配提供型別類別的基礎套件。

型別類別 `Extract` 對應於本 RFC 中的 `Haystack`。

```haskell
class Extract source where
    empty :: source
    before :: Int -> source -> source
    after :: Int -> source -> source
```

```rust
// equivalent meaning in terms of Rust.
trait Extract: Sized {
    fn empty() -> Self;
    fn before(self, index: usize) -> Self;
    fn after(self, index: usize) -> Self;
}
```

型別類別 `RegexLike` 對應於本 RFC 中的 `Searcher`。

```haskell
class (Extract source) => RegexLike regex source where
    matchOnceText :: regex -> source -> Maybe (source, MatchText source, source)
    matchAllText :: regex -> source -> [MatchText source]
    -- the rest are default implementations depending on these two functions.
```

```rust
// equivalent meaning in terms of Rust.
trait RegexLike<Source: Extract>: Sized {
    fn match_once_text(self, source: Source) -> Option<(Source, MatchText<Source>, Source)>;
    fn match_all_text(self, source: Source) -> impl IntoIterator<Item = MatchText<Source>>;
    // ...
}
```

與本 RFC 類似，主要搜尋方法 `matchOnceText` 基於三切分。

與本 RFC 不同，`Extract` 類別要簡單得多。

1. Haskell 沒有同一型別字串的共享/可變/擁有變體。因此它不需要 `Hay`/`Haystack` 特徵分離，也不需要專用的 `split :: Int -> source -> (source, source)` 方法。
2. Haskell 的字串在其字串型別上不強制特定的編碼，因此 `next_index` 和 `prev_index` 簡單地變為 `(+ 1)` 和 `(− 1)`。
3. `Extract` 類別只支援使用整數進行索引，所以 `start_index` 必須是 `0`。`end_index` 也不需要，因為 `before` 和 `after`（切片操作）會自動夾緊索引。

## 未解決的問題
[unresolved]: #unresolved-questions

* 目前，由於 RFC 2089 和/或 2289 尚未實作，在任何演算法中使用 `Haystack` 都需要一個多餘的 where 子句：

    ```rust
    fn starts_with<H, P>(haystack: H, needle: P) -> bool
    where
        H: Haystack,
        P: Needle<H>,
        H::Target: Hay, // <-- this line
    { ... }
    ```

    本 RFC 假設在穩定化之前，其中一個 RFC 應已被實作。

* 為了簡化，原型實作在 `T: !Ord` 時總是通過將 needle `arr` 分解為 `arr[..1] ++ arr[1..]` 來回退到「樸素搜尋演算法」。目前尚未證明這等同於「樸素搜尋」，儘管單元測試確實表明這是有效的。

    如 RFC 中所提及，對於搜尋 `T: !Ord` 切片存在更快的演算法。但目前尚未決定是否應該讓標準函式庫變得複雜以支援這一點。

* 我們可以使用更一般的「廉價可複製」概念來表示 `SharedHaystack`：

    ```rust
    pub trait ShallowClone: Clone {}
    impl<'a, T: ?Sized + 'a> ShallowClone for &'a T {}
    impl<T: ?Sized> ShallowClone for Rc<T> {}
    impl<T: ?Sized> ShallowClone for Arc<T> {}
    ```

    所有 `H: SharedHaystack` 的約束可以替換為 `H: Haystack + ShallowClone`。但這種泛化帶來更多問題，例如是否應該 `[u32; N]: ShallowClone`。這應該留給新的 RFC 處理，而且由於 `SharedHaystack` 主要用於核心型別 `&A`，我們可以讓 `SharedHaystack` 保持不穩定更長時間（與主要 Needle API 分開的軌道），直到此問題解決。

* 為了 API 簡化的好處，我們可能希望將 `Consumer` 和 `Searcher` 合併為單一特徵。

[RFC 528]: https://github.com/rust-lang/rfcs/pull/528
[RFC 1309]: https://github.com/rust-lang/rfcs/pull/1309
[RFC 1672]: https://github.com/rust-lang/rfcs/pull/1672
[RFC 2089]: https://github.com/rust-lang/rfcs/pull/2089
[RFC 2289]: https://github.com/rust-lang/rfcs/pull/2289
[RFC 2295]: https://github.com/rust-lang/rfcs/pull/2295
[Issue 20021]: https://github.com/rust-lang/rust/issues/20021
[issue 27721]: https://github.com/rust-lang/rust/issues/27721
[issue 30459]: https://github.com/rust-lang/rust/issues/30459
[issue 38078]: https://github.com/rust-lang/rust/issues/38078
[issue 44491]: https://github.com/rust-lang/rust/issues/44491
[issue 49802]: https://github.com/rust-lang/rust/issues/49802
[`pattern-3`]: https://crates.io/crates/pattern-3
[`regex`]: https://crates.io/crates/regex
[`onig`]: https://crates.io/crates/onig
[`pcre`]: https://crates.io/crates/pcre
[`regex-base`]: https://hackage.haskell.org/package/regex-base
[`galil-seiferas`]: https://crates.io/crates/galil-seiferas
[Kimundi/pattern_api_sketch]: https://github.com/Kimundi/pattern_api_sketch
[Kimundi/rust_pattern_api_v2]: https://github.com/Kimundi/rust_pattern_api_v2
[v1.5-comment]: https://github.com/rust-lang/rust/issues/27721#issuecomment-185405392
