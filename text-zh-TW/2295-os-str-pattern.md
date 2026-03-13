> 本文為 [RFC 2295](https://rust-lang.github.io/rfcs/2295-os-str-pattern.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `os_str_pattern`
- Start Date: 2018-01-16
- RFC PR: [rust-lang/rfcs#2295](https://github.com/rust-lang/rfcs/pull/2295)
- Rust Issue: [rust-lang/rust#49802](https://github.com/rust-lang/rust/issues/49802)

## 摘要
[summary]: #summary

將 WTF-8 編碼泛化，讓 `OsStr` 能夠使用 Pattern API 方法。

## 動機
[motivation]: #motivation

`OsStr` 相比標準的 `str` 乃至 `[u8]`，缺少許多常見的字串方法。目前已有多次嘗試擴充其 API，最近一次是 [RFC #1309]，並進而嘗試[重新設計 `std::pattern::Pattern` API][Kimundi/rust_pattern_api_v2]，但最終因為缺乏活躍度和資源而關閉。

過去數年間，有大量請求和嘗試希望實作這些缺失的函式，特別是 `OsStr::starts_with`（[1][#22741]、[2][#26499]、[3][#40300]、[4][urlo #10403]、[5][irlo #6277]、[6][os-str-generic]）。

將 `str` API 應用到 `OsStr` 的主要困難在於 [WTF-8]。代理對（surrogate pair，例如 U+10000 = `d800 dc00`）會被編碼為 4 位元組序列（`f0 90 80 80`），與 UTF-8 類似；但未配對的代理（unpaired surrogate，例如單獨的 U+D800）則會被編碼為完全不同的 3 位元組序列（`ed a0 80`）。若直接將基於切片的 Pattern API 套用到 `OsStr`，將無法正常運作——例如，無法在 `f0 90 80 80` 中找到 `ed a0 80`，因此 `.starts_with()` 的實作會更加複雜，而 `.split()` 也無法從中借用（borrow）一個格式良好的 WTF-8 切片。

RFC #1309 提出的解決方案是建立兩套 API：第一套包含 `.contains_os()`、`.starts_with_os()`、`.ends_with_os()` 和 `.replace()`，這些方法不需要借用，可以接受 `&OsStr` 作為輸入；其餘需要借用的方法，如 `.split()`、`.matches()` 和 `.trim()`，則只接受 UTF-8 字串作為輸入。

「Pattern 2.0」API 不拆分成兩套，但當搜尋字串的開頭或結尾為未配對代理時會 panic。

我們認為這些設計不夠優雅。本 RFC 試圖從更底層解決問題：藉由泛化 WTF-8，允許切割代理對，使我們能夠在不 panic 的情況下，透過單一 Pattern API，以 `OsStr` 搜尋 `OsStr`。

[Kimundi/rust_pattern_api_v2]: https://github.com/Kimundi/rust_pattern_api_v2
[RFC #1309]: https://github.com/rust-lang/rfcs/pull/1309
[#22741]: https://github.com/rust-lang/rust/issues/22741
[#26499]: https://github.com/rust-lang/rust/issues/26499
[#40300]: https://github.com/rust-lang/rust/issues/40300
[urlo #10403]: https://users.rust-lang.org/t/comparing-osstr-for-prefixes-and-suffixes/10403
[irlo #6277]: https://internals.rust-lang.org/t/make-std-os-unix-ffi-osstrext-cross-platform/6277
[os-str-generic]: https://docs.rs/os-str-generic
[WTF-8]: https://simonsapin.github.io/wtf-8/

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

以下新方法現在可供 `OsStr` 使用，其行為與 `str` 中的對應方法相同。

```rust
impl OsStr {
    pub fn contains<'a, P>(&'a self, pat: P) -> bool
    where
        P: Pattern<&'a Self>;

    pub fn starts_with<'a, P>(&'a self, pat: P) -> bool
    where
        P: Pattern<&'a Self>;

    pub fn ends_with<'a, P>(&'a self, pat: P) -> bool
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    pub fn find<'a, P>(&'a self, pat: P) -> Option<usize>
    where
        P: Pattern<&'a Self>;

    pub fn rfind<'a, P>(&'a self, pat: P) -> Option<usize>
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    /// 尋找此字串中第一個包含該模式的範圍。
    ///
    /// # Examples
    ///
    /// ```rust
    /// let path = OsStr::new("/usr/bin/bash");
    /// let range = path.find_range("/b");
    /// assert_eq!(range, Some(4..6));
    /// assert_eq!(path[range.unwrap()], OsStr::new("/b"));
    /// ```
    pub fn find_range<'a, P>(&'a self, pat: P) -> Option<Range<usize>>
    where
        P: Pattern<&'a Self>;

    /// 尋找此字串中最後一個包含該模式的範圍。
    ///
    /// # Examples
    ///
    /// ```rust
    /// let path = OsStr::new("/usr/bin/bash");
    /// let range = path.rfind_range("/b");
    /// assert_eq!(range, Some(8..10));
    /// assert_eq!(path[range.unwrap()], OsStr::new("/b"));
    /// ```
    pub fn rfind_range<'a, P>(&'a self, pat: P) -> Option<Range<usize>>
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    // （注意：這些方法應回傳具體的迭代器型別，而非 `impl Trait`。
    //  為便於說明，此處省略具體型別。）
    pub fn split<'a, P>(&'a self, pat: P) -> impl Iterator<Item = &'a Self>
    where
        P: Pattern<&'a Self>;

    pub fn rsplit<'a, P>(&'a self, pat: P) -> impl Iterator<Item = &'a Self>
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    pub fn split_terminator<'a, P>(&'a self, pat: P) -> impl Iterator<Item = &'a Self>
    where
        P: Pattern<&'a Self>;

    pub fn rsplit_terminator<'a, P>(&'a self, pat: P) -> impl Iterator<Item = &'a Self>
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    pub fn splitn<'a, P>(&'a self, n: usize, pat: P) -> impl Iterator<Item = &'a Self>
    where
        P: Pattern<&'a Self>;

    pub fn rsplitn<'a, P>(&'a self, n: usize, pat: P) -> impl Iterator<Item = &'a Self>
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    pub fn matches<'a, P>(&'a self, pat: P) -> impl Iterator<Item = &'a Self>
    where
        P: Pattern<&'a Self>;

    pub fn rmatches<'a, P>(&self, pat: P) -> impl Iterator<Item = &'a Self>
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    pub fn match_indices<'a, P>(&self, pat: P) -> impl Iterator<Item = (usize, &'a Self)>
    where
        P: Pattern<&'a Self>;

    pub fn rmatch_indices<'a, P>(&self, pat: P) -> impl Iterator<Item = (usize, &'a Self)>
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    // 此為新增方法
    pub fn match_ranges<'a, P>(&'a self, pat: P) -> impl Iterator<Item = (Range<usize>, &'a Self)>
    where
        P: Pattern<&'a Self>;

    // 此為新增方法
    pub fn rmatch_ranges<'a, P>(&'a self, pat: P) -> impl Iterator<Item = (Range<usize>, &'a Self)>
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    pub fn trim_matches<'a, P>(&'a self, pat: P) -> &'a Self
    where
        P: Pattern<&'a Self>,
        P::Searcher: DoubleEndedSearcher<&'a Self>;

    pub fn trim_left_matches<'a, P>(&'a self, pat: P) -> &'a Self
    where
        P: Pattern<&'a Self>;

    pub fn trim_right_matches<'a, P>(&'a self, pat: P) -> &'a Self
    where
        P: Pattern<&'a Self>,
        P::Searcher: ReverseSearcher<&'a Self>;

    pub fn replace<'a, P>(&'a self, from: P, to: &'a Self) -> Self::Owned
    where
        P: Pattern<&'a Self>;

    pub fn replacen<'a, P>(&'a self, from: P, to: &'a Self, count: usize) -> Self::Owned
    where
        P: Pattern<&'a Self>;
}
```

我們也允許對 `OsStr` 進行切片（slicing）。

```rust
impl Index<RangeFull> for OsStr { ... }
impl Index<RangeFrom<usize>> for OsStr { ... }
impl Index<RangeTo<usize>> for OsStr { ... }
impl Index<Range<usize>> for OsStr { ... }
```

範例：

```rust
// （假設執行環境為 Windows）

let path = OsStr::new(r"C:\Users\Admin\😀\😁😂😃😄.txt");
// 可以使用 starts_with、ends_with
assert!(path.starts_with(OsStr::new(r"C:\")));
assert!(path.ends_with(OsStr::new(".txt"));
// 可以使用 rfind_range 取得子字串的範圍
let last_backslash = path.rfind_range(OsStr::new(r"\")).unwrap();
assert_eq!(last_backslash, 16..17);
// 可以進行切片操作。
let file_name = &path[last_backslash.end..];
// 可以進行分割，即使結果是無效的 Unicode！
let mut parts = file_name.split(&*OsString::from_wide(&[0xd83d]));
assert_eq!(parts.next(), Some(OsStr::new("")));
assert_eq!(parts.next(), Some(&*OsString::from_wide(&[0xde01])));
assert_eq!(parts.next(), Some(&*OsString::from_wide(&[0xde02])));
assert_eq!(parts.next(), Some(&*OsString::from_wide(&[0xde03])));
assert_eq!(parts.next(), Some(&*OsString::from_wide(&[0xde04, 0x2e, 0x74, 0x78, 0x74])));
assert_eq!(parts.next(), None);
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

在以 `[u8]` 作為底層表示的平台上，將 Pattern API 套用到 `OsStr` 是相對簡單的。主要的困難在於 Windows，其底層為以 WTF-8 編碼的 `[u16]`。因此本 RFC 著重於 Windows 平台。

我們將 `OsStr` 的編碼泛化為「[OMG-WTF-8]」，並規範以下兩項能力：

1. 將代理對（surrogate pair）從中間切開：

    ```rust
    let s = OsStr::new("\u{10000}");
    assert_eq!(&s[..2], &*OsString::from_wide(&[0xd800]));
    assert_eq!(&s[2..], &*OsString::from_wide(&[0xdc00]));
    ```

2. 尋找代理碼位（surrogate code point），無論是已配對或未配對：

    ```rust
    let needle = OsString::from_wide(&[0xdc00]);
    assert_eq!(OsStr::new("\u{10000}").find(&needle), Some(2));
    assert_eq!(OsString::from_wide(&[0x3f, 0xdc00]).find(&needle), Some(1));
    ```

這些能力讓我們能夠在不 panic 的情況下，為所有 `OsStr` 實作「Pattern 1.5」API。實作細節可參閱 [`omgwtf8` 套件][OMG-WTF-8]。

[OMG-WTF-8]: https://github.com/kennytm/omgwtf8

### 切片（Slicing）

代理對在 UTF-8 和 WTF-8 中均為 4 位元組序列。我們支援從中間切開，以前 3 個位元組表示高代理（high surrogate），以後 3 個位元組表示低代理（low surrogate）。

```
"\u{10000}"      = f0 90 80 80
"\u{10000}"[..2] = f0 90 80
"\u{10000}"[2..] =    90 80 80
```

切割代理對的索引位置在 4 位元組序列的中間（即上述範例中的索引 "2"）。

請注意這意味著：

1. `x[..i]` 和 `x[i..]` 會有重疊的部分。這使得 `OsStr::split_at_mut`（如果存在）無法將代理對從中間切開。同時也意味著無法為 `&OsStr` 實作 `Pattern<&mut OsStr>`。
2. `x[..n]` 的長度可能大於 `n`。

#### 跨平台保證

若索引指向無效位置（例如 `"\u{1000}"[1..]`、`"\u{10000}"[1..]` 或 `"\u{10000}"[3..]`），將會 panic，行為與 `str` 相同。以下索引位置在所有平台上均保證有效：

* `0`。
* `self.len()`。
* 由 `find()`、`rfind()`、`match_indices()` 和 `rmatch_indices()` 回傳的索引。
* 由 `find_range()`、`rfind_range()`、`match_ranges()` 和 `rmatch_ranges()` 回傳的範圍。

對 `OsStr` 進行索引運算是不正確的，即 `i + n` 可能無法產生正確的索引（詳見[缺點](#drawbacks)）。

對於 Windows 上的 WTF-8 編碼，我們定義：

* 字元或代理位元組序列的邊界為有效（Valid）。
* 4 位元組序列的第 2 個位元組（中間位置）為有效（Valid）。
* 2 或 3 位元組序列的內部位元組為無效（Invalid）。
* 4 位元組序列的第 1 或第 3 個位元組為無效（Invalid）。

在 Windows 以外的平台，`OsStr` 由任意位元組組成，所有在 `0 ..= self.len()` 範圍內的數值均視為有效索引。這是因為我們希望允許 `os_str.find(OsStr::from_bytes(b"\xff"))` 這樣的操作，因此不能用 UTF-8 來推理 Unix 平台上的 `OsStr`。

請注意，我們從未保證 `OsStr` 的實際編碼，上述內容僅應視為實作細節。

### 比較與儲存

所有含有切割後 4 位元組序列的 `OsStr` 字串，都可以透過 O(1) 的轉換還原為標準的 WTF-8：

* 若字串開頭為 `[\x80-\xbf]{3}`，將這 3 個位元組替換為標準的低代理編碼。
* 若字串結尾為 `[\xf0-\xf4][\x80-\xbf]{2}`，將這 3 個位元組替換為標準的高代理編碼。

我們稱此轉換為「*正規化（canonicalization）*」。

所有擁有所有權的 `OsStr` 均應被正規化，以確保僅包含格式良好的 WTF-8：`Box<OsStr>`、`Rc<OsStr>`、`Arc<OsStr>` 和 `OsString`。

兩個 `OsStr` 若正規化後相同，則視為相等。由於需要額外檢查首尾各三個位元組，這可能會帶來固定的效能開銷。

### 比對（Matching）

當 `OsStr` 被用於比對時，若模式開頭有未配對的低代理，或結尾有未配對的高代理，則必須將其替換為能匹配所有正規化前可能性的正規表達式。例如，比對 `xxxx\u{d9ab}` 將產生以下正規表達式：

```
xxxx(
    \xed\xa6\xab        # 標準表示法
|
    \xf2\x86[\xb0-\xbf] # 切割表示法
)
```

而比對 `\u{dcef}xxxx` 將產生以下正規表達式：

```
(
    \xed\xb3\xaf                        # 標準表示法
|
    [\x80-\xbf][\x83\x93\xa3\xb3]\xaf   # 切割表示法
)xxxx
```

找到比對結果後，若結束位置指向 4 位元組序列的中間，搜尋引擎應在繼續之前向後退 2 個位元組。這確保在 `\u{10000}\u{10000}\u{10000}` 中搜尋 `\u{dc00}\u{d800}` 時能正確找到 2 個比對結果。

### Pattern API

截至 Rust 1.25，我們可以使用字元、字元集合或另一個字串來搜尋 `&str`，這是由 [RFC #528](https://github.com/rust-lang/rfcs/pull/528)（即「Pattern API 1.0」）所實現的功能。

目前有一些草稿提案，試圖將其泛化，使其能夠保留可變性並支援搜尋更多型別，例如 `&[T]` 和 `&OsStr`，詳見各種評論（「[v1.5](https://github.com/rust-lang/rust/issues/27721#issuecomment-185405392)」和「[v2.0](https://github.com/rust-lang/rfcs/pull/1309#issuecomment-214030263)」）。目前尚未有正式的 RFC 提案。

本 RFC 假設「將 Pattern API 泛化至 `&str` 以外」的目標會被接受，使我們能夠在不同型別的乾草堆（haystack）和針（needle）之間提供統一的搜尋 API。然而，本 RFC 並不依賴於泛化的 Pattern API。若本 RFC 在泛化 Pattern API 之前先被穩定化，[指引層級說明][guide-level-explanation]中描述的新方法可以接受 `&OsStr` 而非 `impl Pattern<&OsStr>`，但若未來確實實作了泛化 Pattern API，這可能會因為型別推斷破壞（inference breakage）而影響未來的相容性。

假設我們確實想要泛化 Pattern API，實作者應注意切割代理對的問題：

1. 開頭為低代理的比對結果，其索引指向 4 位元組序列的第 1 個位元組。
2. 索引始終指向 4 位元組序列的第 2 個位元組。
3. 結尾為高代理的比對結果，其索引指向 4 位元組序列的第 3 個位元組。

實作時應注意在不同游標（cursor）型別之間轉換時這些不同的偏移量。在 [`omgwtf8::pattern` 模組](https://docs.rs/omgwtf8/*/omgwtf8/pattern/index.html)中，基於「v1.5」草稿，這個行為透過在 API 設計中使用不同型別的起始和結束游標來強制執行。

以下概述了適用於 `&OsStr` 的泛化 Pattern API：

```rust
// 位於 `core::pattern` 模組中：

pub trait Pattern<H: Haystack>: Sized {
    type Searcher: Searcher<H>;
    fn into_searcher(self, haystack: H) -> Self::Searcher;
    fn is_contained_in(self, haystack: H) -> bool;
    fn is_prefix_of(self, haystack: H) -> bool;
    fn is_suffix_of(self, haystack: H) -> bool where Self::Searcher: ReverseSearcher<H>;
}

pub trait Searcher<H: Haystack> {
    fn haystack(&self) -> H;
    fn next_match(&mut self) -> Option<(H::StartCursor, H::EndCursor)>;
    fn next_reject(&mut self) -> Option<(H::StartCursor, H::EndCursor)>;
}

pub trait ReverseSearcher<H: Haystack>: Searcher<H> {
    fn next_match_back(&mut self) -> Option<(H::StartCursor, H::EndCursor)>;
    fn next_reject_back(&mut self) -> Option<(H::StartCursor, H::EndCursor)>;
}

pub trait DoubleEndedSearcher<H: Haystack>: ReverseSearcher<H> {}

// 等同於「Pattern API 1.5」中的 SearchPtrs
// 以及「Pattern API 2.0」中的 PatternHaystack
pub trait Haystack: Sized {
    type StartCursor: Copy + PartialOrd<Self::EndCursor>;
    type EndCursor: Copy + PartialOrd<Self::StartCursor>;

    // 以下 5 個方法與「Pattern API 1.5」中的方法相同，
    // 唯一差異是游標型別被拆分為兩個。
    fn cursor_at_front(hs: &Self) -> Self::StartCursor;
    fn cursor_at_back(hs: &Self) -> Self::EndCursor;
    unsafe fn start_cursor_to_offset(hs: &Self, cur: Self::StartCursor) -> usize;
    unsafe fn end_cursor_to_offset(hs: &Self, cur: Self::EndCursor) -> usize;
    unsafe fn range_to_self(hs: Self, start: Self::StartCursor, end: Self::EndCursor) -> Self;

    // 另外我們需要在兩種游標型別之間轉換
    unsafe fn start_to_end_cursor(hs: &Self, cur: Self::StartCursor) -> Self::EndCursor;
    unsafe fn end_to_start_cursor(hs: &Self, cur: Self::EndCursor) -> Self::StartCursor;
}
```

對於 `&OsStr` 這個乾草堆型別，我們將 `StartCursor` 和 `EndCursor` 均定義為 `*const u8`。

`start_to_end_cursor` 函式：若發現 `cur` 指向 4 位元組序列的中間，則回傳 `cur + 2`。

`start_cursor_to_offset` 函式：若發現 `cur` 指向 4 位元組序列的中間，則回傳 `cur - hs + 1`。

這些型別安全措施確保使用泛型 `Pattern` 的函式在切割代理對時，能夠取得正確的重疊切片。

```rust
// （實作 `.split()` 的實際程式碼）
match self.matcher.next_match() {
    Some((a, b)) => unsafe {
        let haystack = self.matcher.haystack();
        let a = H::start_to_end_cursor(&haystack, a);
        let b = H::end_to_start_cursor(&haystack, b);
        let elt = H::range_to_self(haystack, self.start, a);
        // ^ 若沒有 `start_to_end_cursor`，切片 `elt` 可能會少 2 個位元組
        self.start = b;
        // ^ 若沒有 `end_to_start_cursor`，下一個起始位置可能會跳過 2 個位元組
        Some(elt)
    },
    None => self.get_end(),
}
```

## 缺點
[drawbacks]: #drawbacks

* **破壞了 `x[..n].len() == n` 的不變量（invariant）。**

    請注意，`OsStr` 原本就沒有提供切片運算子，且本來就已違反了 `(x + y).len() == x.len() + y.len()` 這個不變量。

* **代理碼位的長度可能為 2 或 3 個索引，視上下文而定。**

    這意味著使用 `x[i..(i+n)]` 的程式碼可能產生錯誤結果。

    ```rust
    let needle = OsString::from_wide(&[0xdc00]);
    let haystack = OsStr::new("\u{10000}a");
    let index = haystack.find(&needle).unwrap();
    let matched = &haystack[index..(index + needle.len())];
    // `matched` 將會包含 "\u{dc00}a" 而非 "\u{dc00}"。
    ```

    作為替代方案，我們引入了 `find_range` 和 `match_ranges`。請注意，若要將 `Regex` 作為字串的 Pattern，這個問題本就需要解決。

## 理由與替代方案
[alternatives]: #alternatives

### 不可分割的代理對

本 RFC 是唯一允許從代理對（surrogate pair）中借用代理碼位子切片的設計。

另一種替代方案是繼續使用原始的 WTF-8，將代理對視為不可分割的原子實體：一旦代理對形成，就無法拆開。其優點是：

* Pattern API 成為簡單的子字串搜尋。
* 切片行為與 `str` 一致。

當需要與未配對的代理進行比對時，有兩種潛在的實作方式：

1. **宣告代理對不包含未配對的代理**，即讓 `"\u{10000}".find("\u{d800}")` 回傳 `None`。未配對的代理只能用於比對另一個未配對的代理。

    若選擇此方案，則 `x.find(z).is_some()` 無法推導出 `(x + y).find(z).is_some()`。

2. **禁止在模式邊界包含未配對代理時進行比對**，即讓 `"\u{10000}".find("\u{d800}")` panic。這是「Pattern API 2.0」所採用的方案。

請注意，為了保持一致性，無論選擇哪種方案，都需要讓 `"\u{10000}".starts_with("\u{d800}")` 回傳 `false` 或 panic。

### 使用真實位元組偏移量的切片

本 RFC 目前將切割代理對的索引定義在 4 位元組序列的第 2 個位元組（索引 "2"）。這帶來的缺點是 `"\u{10000}"[..2].len() == 3`，並導致索引運算不正確。

```
"\u{10000}"      = f0 90 80 80
"\u{10000}"[..2] = f0 90 80
"\u{10000}"[2..] =    90 80 80
```

此方案的主要優點是可以用同一個數字作為起始和結束索引。

```rust
let s = OsStr::new("\u{10000}");
assert_eq!(s.len(), 4);
let index = s.find('\u{dc00}').unwrap();
let right = &s[index..];  // [90 80 80]
let left = &s[..index];   // [f0 90 80]
```

另一種替代方案是讓索引指向真實的位元組偏移量：

```
"\u{10000}"      = f0 90 80 80
"\u{10000}"[..3] = f0 90 80
"\u{10000}"[1..] =    90 80 80
```

但問題是，`s[..1]` 應該如何處理？

* **Panic** — 但這意味著無法取得 `left`。我們可以自行檢查 `s` 的原始位元組並執行 `&s[..(index + 2)]`，但由於我們從未明確公開 `OsStr` 的編碼，無法讀取單一位元組，因此這是不可能的。

* **視為等同於 `s[..3]`** — 但這繼承了使用 2 作為有效索引的所有缺點，並且還需要考慮 `s[1..3]` 和 `s[3..1]` 是否應為有效操作。

基於上述考量，我們決定不將真實位元組偏移量視為有效索引。

## 待解決問題
[unresolved]: #unresolved-questions

目前無。
