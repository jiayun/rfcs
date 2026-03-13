> 本文為 [RFC 0528](https://rust-lang.github.io/rfcs/0528-string-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `pattern`
- Start Date: 2015-02-17
- RFC PR: [rust-lang/rfcs#528](https://github.com/rust-lang/rfcs/pull/528)
- Rust Issue: [rust-lang/rust#27721](https://github.com/rust-lang/rust/issues/27721)

## 摘要

以一個新的泛型 API 穩定所有使用搜尋模式的字串函式，該 API 提供一種統一的方式來定義與使用這些模式。

## 動機

目前，字串切片定義了若干用於字串操作的方法，這些方法接受使用者提供的值作為搜尋模式。例如，`split()` 接受一個實作 `CharEq` 的型別，並在所有符合該謂詞的 codepoint 處切割切片。

在這些方法中，「搜尋模式」的概念不一致：許多方法使用泛型 `CharEq`，每次只查看單一個 codepoint；另一些方法則直接使用 `char` 或 `&str`，有時會重複提供針對不同型別的方法。

這造成了幾個問題：

- API 不一致。
- API 在不同型別上重複類似的操作。（`contains` 與 `contains_char`）
- API 並未為所有型別提供所有操作。（例如，`&str` 模式沒有 `rsplit`）
- API 缺乏擴展性，例如無法支援在正規表達式配對處進行切割。
- API 無法明確選擇不同的搜尋演算法來處理相同的模式，例如無法使用 Boyer-Moore 字串搜尋。

目前，相關字串方法的完整集合大致如下：

```rust
pub trait StrExt for ?Sized {
    fn contains(&self, needle: &str) -> bool;
    fn contains_char(&self, needle: char) -> bool;

    fn split<Sep: CharEq>(&self, sep: Sep) -> CharSplits<Sep>;
    fn splitn<Sep: CharEq>(&self, sep: Sep, count: uint) -> CharSplitsN<Sep>;
    fn rsplitn<Sep: CharEq>(&self, sep: Sep, count: uint) -> CharSplitsN<Sep>;
    fn split_terminator<Sep: CharEq>(&self, sep: Sep) -> CharSplits<Sep>;
    fn split_str<'a>(&'a self, &'a str) -> StrSplits<'a>;

    fn match_indices<'a>(&'a self, sep: &'a str) -> MatchIndices<'a>;

    fn starts_with(&self, needle: &str) -> bool;
    fn ends_with(&self, needle: &str) -> bool;

    fn trim_chars<C: CharEq>(&self, to_trim: C) -> &'a str;
    fn trim_left_chars<C: CharEq>(&self, to_trim: C) -> &'a str;
    fn trim_right_chars<C: CharEq>(&self, to_trim: C) -> &'a str;

    fn find<C: CharEq>(&self, search: C) -> Option<uint>;
    fn rfind<C: CharEq>(&self, search: C) -> Option<uint>;
    fn find_str(&self, &str) -> Option<uint>;

    // ...
}
```

本 RFC 提議透過提供一個統一的 `Pattern` 特徵來修正這些問題，所有「字串模式」型別都將實作該特徵，且字串 API 將專門使用它。

這修正了重複、不一致和擴展性的問題，並允許為相同模式型別定義 newtype 包裝器，以使用不同或特定的搜尋實作。

作為額外的設計目標，新的抽象層也不應對效能最佳化造成問題——就像迭代器一樣，具體的實例應產生與以 C 語言撰寫的硬式編碼最佳化迴圈相近的機器碼。

## 詳細設計

### 新特徵

首先，新特徵將被加入到標準函式庫的 `str` 模組中：

```rust
trait Pattern<'a> {
    type Searcher: Searcher<'a>;
    fn into_matcher(self, haystack: &'a str) -> Self::Searcher;

    fn is_contained_in(self, haystack: &'a str) -> bool { /* default*/ }
    fn match_starts_at(self, haystack: &'a str, idx: usize) -> bool { /* default*/ }
    fn match_ends_at(self, haystack: &'a str, idx: usize) -> bool
        where Self::Searcher: ReverseSearcher<'a> { /* default*/ }
}
```

`Pattern` 代表一個關聯型別的建構器，該關聯型別實作了一組 `Searcher` 特徵（見下文），並將由所有代表字串模式的型別實作，包括：

- `&str`
- `char` 以及所有實作 `CharEq` 的型別
- 第三方型別，如 `&Regex` 或 `Ascii`
- 替代演算法包裝器，如 `struct BoyerMoore(&str)`

```rust
impl<'a>     Pattern<'a> for char       { /* ... */ }
impl<'a, 'b> Pattern<'a> for &'b str    { /* ... */ }

impl<'a, 'b> Pattern<'a> for &'b [char] { /* ... */ }
impl<'a, F>  Pattern<'a> for F where F: FnMut(char) -> bool { /* ... */ }

impl<'a, 'b> Pattern<'a> for &'b Regex  { /* ... */ }
```

`Pattern` 上的生命週期參數是為了能夠將 haystack（被搜尋的字串）的生命週期傳遞至整個 API，這是一個在尚未有關聯高階型別（HKT）之前的權宜之計。

此 API 的使用者可以對模式呼叫 `into_searcher()` 將其轉換為實作一組 `Searcher` 特徵的型別：

```rust
pub enum SearchStep {
    Match(usize, usize),
    Reject(usize, usize),
    Done
}
pub unsafe trait Searcher<'a> {
    fn haystack(&self) -> &'a str;
    fn next(&mut self) -> SearchStep;

    fn next_match(&mut self) -> Option<(usize, usize)> { /* default*/ }
    fn next_reject(&mut self) -> Option<(usize, usize)> { /* default*/ }
}
pub unsafe trait ReverseSearcher<'a>: Searcher<'a> {
    fn next_back(&mut self) -> SearchStep;

    fn next_match_back(&mut self) -> Option<(usize, usize)> { /* default*/ }
    fn next_reject_back(&mut self) -> Option<(usize, usize)> { /* default*/ }
}
pub trait DoubleEndedSearcher<'a>: ReverseSearcher<'a> {}
```

`Searcher` 的基本概念是提供一個介面，用於迭代 haystack 中所有連續的字串片段，並將它們分類為配對或拒絕。

這透過回傳的列舉值來實現。`Match` 需要包含一個完整非重疊配對的起始和結束索引，而 `Rejects` 可以針對字串中任意非重疊的被拒絕部分發出，只要起始和結束索引位於有效的 UTF-8 邊界上即可。

與迭代器類似，根據具體的實作，搜尋器可以擁有相互構建的額外能力，因此它們將以三層階層來定義：

- `Searcher<'a>` 是所有搜尋器都需要實作的基本特徵。它包含一個 `next()` 方法，回傳 haystack 中下一個配對或拒絕的 `start` 和 `end` 索引，搜尋從字串的前端（左側）開始。它還包含一個 `haystack()` getter，用於回傳實際的 haystack，這也是該階層中 `'a` 生命週期的來源。將此 getter 納入特徵的原因有兩點：
  - 每個搜尋器都需要儲存對 haystack 的某種參照。
  - 此特徵的使用者需要存取 haystack，以使各個配對結果有實際意義。
- `ReverseSearcher<'a>` 新增了 `next_back()` 方法，以支援從右端開始的高效反向搜尋。然而，其結果不需要與 `next()` 的反向結果相同（如 `DoubleEndedIterator` 特徵所要求的那樣），因為對所有搜尋器而言這無法高效保證。（見下方範例）
- 相對地，`DoubleEndedSearcher<'a>` 作為一個標記特徵提供了這個保證——若搜尋器實作了此特徵，則從左側找到的所有結果必須等同於從右側以反序找到的所有結果。

一個重要的最後細節是，`Searcher` 和 `ReverseSearcher` 都被標記為 `unsafe` 特徵，儘管實際的方法本身並非 unsafe。這是因為這些特徵的每個實作都必須確保 `next()` 和 `next_back()` 回傳的所有索引位於 haystack 中有效的 UTF-8 邊界上。

若沒有這個保證，配對器回傳的每個配對都需要再次進行有效性檢查，這將是不必要且很可能無法被最佳化的工作。

這與目前硬式編碼的實作不同，後者可以利用這些保證，因為具體型別是已知的，且此類最佳化所需的所有 unsafe 程式碼都包含在單一個安全的 impl 中。

鑑於這些特徵的大多數實作很可能都存在於標準函式庫中，且都經過了充分測試，將這些特徵標記為 `unsafe` 對於獲得良好的可最佳化效能來說，似乎並非太大的負擔。

#### 額外預設方法的作用

`Pattern`、`Searcher` 和 `ReverseSearcher` 各自提供了一些額外的預設方法，以提供更好的最佳化機會。

此模式 API 的大多數使用者將使用它們來更精確地限制搜尋模式的方式，在有最佳化實作的情況下，這應能產生大致最優的程式碼。

#### 雙端搜尋問題的範例

設 haystack 為字串 `"fooaaaaabar"`，模式為字串 `"aa"`。

那麼從左側搜尋的高效懶惰實作將找到以下配對：

`"foo[aa][aa]abar"`

然而，從右側搜尋的相同演算法將找到以下配對：

`"fooa[aa][aa]bar"`

這種差異無法在不增加額外開銷甚至為反向配對器進行快取分配的情況下避免，因此「從前端配對」需要被視為與「從後端配對」不同的操作。

#### 為何使用 `(uint, uint)` 而非 `&str`

> 注意：本節內容已有些過時

可以定義 `next` 和 `next_back` 回傳 `&str` 而非 `(uint, uint)` 元組。

具體的搜尋器實作可以使用 unsafe 程式碼廉價地構建此切片，且從其本質上即可保證位於 UTF-8 邊界上，這也使特徵不必標記為 unsafe。

然而，這種方法有幾個問題。首先，並非所有此 API 的使用者都只關心配對的切片本身：

- `split()` 系列操作關心的是配對之間的切片。
- 像 `match_indices()` 和 `find()` 這樣的操作，其定義需要實際回傳相對於字串起始處的偏移量。
- `trim()` 和 `Xs_with()` 系列操作需要將各個配對的偏移量與彼此以及字串的起始和結束進行比較。

為了讓這些使用情境能與 `&str` 配對配合運作，具體的轉接器將需要不安全地計算配對 `&str` 相對於 haystack `&str` 起始處的偏移量。

但這反過來又要求配對器實作者只能回傳 haystack 中真正的子切片，而非任意的 `static` 字串切片（以 `&str` 定義的 API 將允許這種情況）。

為了解決這個問題，需要執行以下其中一項：

- 加入無法驗證的 API 約束，要求只能回傳真正的子切片，這將使特徵再次成為 unsafe，抵消大部分的好處。
- 回傳一個更複雜的自訂切片型別，其中仍然包含 haystack 的偏移量。（這在本 RFC 末尾列為一個替代方案。）

在這兩種情況下，API 都沒有顯著改善，因此選擇了 `uint` 索引作為「簡單」的預設設計。

### `StrExt` 上的新方法

定義並實作了 `Pattern` 和 `Searcher` 特徵後，實際的 `str` 方法將被更改以使用它們：

```rust
pub trait StrExt for ?Sized {
    fn contains<'a, P>(&'a self, pat: P) -> bool where P: Pattern<'a>;

    fn split<'a, P>(&'a self, pat: P) -> Splits<P> where P: Pattern<'a>;
    fn rsplit<'a, P>(&'a self, pat: P) -> RSplits<P> where P: Pattern<'a>;
    fn split_terminator<'a, P>(&'a self, pat: P) -> TermSplits<P> where P: Pattern<'a>;
    fn rsplit_terminator<'a, P>(&'a self, pat: P) -> RTermSplits<P> where P: Pattern<'a>;
    fn splitn<'a, P>(&'a self, pat: P, n: uint) -> NSplits<P> where P: Pattern<'a>;
    fn rsplitn<'a, P>(&'a self, pat: P, n: uint) -> RNSplits<P> where P: Pattern<'a>;

    fn matches<'a, P>(&'a self, pat: P) -> Matches<P> where P: Pattern<'a>;
    fn rmatches<'a, P>(&'a self, pat: P) -> RMatches<P> where P: Pattern<'a>;
    fn match_indices<'a, P>(&'a self, pat: P) -> MatchIndices<P> where P: Pattern<'a>;
    fn rmatch_indices<'a, P>(&'a self, pat: P) -> RMatchIndices<P> where P: Pattern<'a>;

    fn starts_with<'a, P>(&'a self, pat: P) -> bool where P: Pattern<'a>;
    fn ends_with<'a, P>(&'a self, pat: P) -> bool where P: Pattern<'a>,
                                                        P::Searcher: ReverseSearcher<'a>;

    fn trim_matches<'a, P>(&'a self, pat: P) -> &'a str where P: Pattern<'a>,
                                                              P::Searcher: DoubleEndedSearcher<'a>;
    fn trim_left_matches<'a, P>(&'a self, pat: P) -> &'a str where P: Pattern<'a>;
    fn trim_right_matches<'a, P>(&'a self, pat: P) -> &'a str where P: Pattern<'a>,
                                                                    P::Searcher: ReverseSearcher<'a>;

    fn find<'a, P>(&'a self, pat: P) -> Option<uint> where P: Pattern<'a>;
    fn rfind<'a, P>(&'a self, pat: P) -> Option<uint> where P: Pattern<'a>,
                                                            P::Searcher: ReverseSearcher<'a>;

    // ...
}
```

這些方法與目前現有的使用模式的方法基本相同，只是統一改用了新的模式 API。主要差異如下：

- 像 `contains(char)` 和 `contains_str(&str)` 這樣的重複方法被合併為單一的泛型方法。
- 以 `CharEq` 為中心的命名改為以 `Pattern` 為中心，部分方法名稱中的 `chars` 改為 `matches`。
- 新增了 `Matches` 迭代器，它直接以 `&str` 切片的形式回傳模式配對結果。對於只搜尋單一字串片段的模式（如 `char` 和 `&str` 配對器）來說並不那麼有趣，但對於更進階的模式（如對 codepoint 進行謂詞操作，或正規表達式）則很有用。
- 所有可以從前端和後端操作的函式，都一致地提供兩個版本：一般的前向版本，以及加了 `r` 前綴的反向版本。如前所述，這是因為兩者代表不同的操作，因此需要如此處理。更精確地說，這兩者__無法__透過提供 `DoubleEndedIterator` 實作來抽象化，因為不同的結果將違反雙端迭代器需要像雙端佇列一樣從兩端彈出元素的要求。

然而，如果底層配對器實作了 `DoubleEndedSearcher`，所有迭代器仍將實作 `DoubleEndedIterator`，以保留進行像 `foo.split('a').rev()` 這樣操作的能力。

### 過渡與棄用計畫

本 RFC 中的大多數更改可以以這樣的方式進行，使得使用舊的硬式編碼或 `CharEq` 方法的程式碼仍然能夠編譯，或給出棄用警告。

甚至可以為所有 `CharEq` 型別泛型地實作 `Pattern`，使過渡更加順暢。

長期來看，在 1.0 之後，可以透過使用高階型別（HKT）來定義不帶生命週期參數的新 `Pattern` 和 `Searcher` 集合，以簡化字串 API。例如，`fn starts_with<'a, P>(&'a self, pat: P) -> bool where P: Pattern<'a>;` 可以改為 `fn starts_with<P>(&self, pat: P) -> bool where P: Pattern;`。

為了不破壞向後相容性，這些新特徵可以使用相同的泛型實作技巧來轉發到舊特徵，大致如下所示：

```rust
unsafe trait NewPattern {
    type Searcher<'a> where Searcher: NewSearcher;

    fn into_matcher<'a>(self, s: &'a str) -> Self::Searcher<'a>;
}

unsafe impl<'a, P> Pattern<'a> for P where P: NewPattern {
    type Searcher = <Self as NewPattern>::Searcher<'a>;

    fn into_matcher(self, haystack: &'a str) -> Self::Searcher {
        <Self as NewPattern>::into_matcher(self, haystack)
    }
}

unsafe trait NewSearcher for Self<'_> {
    fn haystack<'a>(self: &Self<'a>) -> &'a str;
    fn next_match<'a>(self: &mut Self<'a>) -> Option<(uint, uint)>;
}

unsafe impl<'a, M> Searcher<'a> for M<'a> where M: NewSearcher {
    fn haystack(&self) -> &'a str {
        <M as NewSearcher>::haystack(self)
    }
    fn next_match(&mut self) -> Option<(uint, uint)> {
        <M as NewSearcher>::next_match(self)
    }
}
```

根據一致性實驗以及對未來 HKT 運作方式的假設，作者認為上述實作可行，但無法透過實驗來證明。

> 注意：在具體迭代器型別方面，此升級路徑可能仍有問題。也就是說，`Split<P>` 可能會變成 `Split<'a, P>`⋯⋯也許從一開始就應該要求 `'a`？

為了讓這些新特徵能夠完全取代舊特徵而不相互干擾，舊特徵的定義方式不應使其「最終化」。也就是說，它們應定義在自己的子模組中，例如 `str::pattern`，這樣可以衍生出一個姊妹模組如 `str::newpattern`，而不應導出到像 `str` 甚至 `prelude` 這樣的全域位置（無論如何這都是不必要的）。

## 缺點

- 這使字串模式配對實作背後的整個機制和 API 更加複雜。
- 無 HKT 生命週期的權宜之計，對於字串 API 這樣普遍的東西來說可能過於令人困惑。
- 這增加了幾層泛型，因此編譯時間和微最佳化可能會受到影響。

## 替代方案

> 注意：本節未更新為新的命名方案

一般而言：

- 維持現狀，保留開頭列出的所有問題。
- 在硬式編碼的變體上穩定化，例如同時提供 `contains` 和 `contains_str`。類似於現狀，但沒有 `CharEq`，因此沒有泛型。

假設本提案中特徵的生命週期參數是一個在正式發布的字串 API 中太大的缺陷，有一個主要的替代方案可以避免這個問題：

- 在 `CharEq` 的變體上穩定化——這意味著硬式編碼的 `_str` 方法、泛型 `CharEq` 方法，以及對 `Regex` 等型別沒有擴展性，但有升級路徑，可以透過提供向後相容的泛型實作，在以後將 `CharEq` 升級為成熟的、使用 HKT 的 `Pattern` API。

接下來，還有一些在作者看來可能帶來正面效果但仍有一些負面取捨的替代方案：

- 由於 `Matcher` 特徵已有回傳唯一屬於當前 haystack 的結果的 unsafe 約束，它們可以直接回傳指向其中的 `(*const u8, *const u8)`。這將允許一些額外的微最佳化，因為現在 `配對器 -> 配對 -> 最終切片` 的流程將不再需要為立即的結果反覆加減 haystack 的起始地址。
- 將 `Pattern` 擴展為 `Pattern` 和 `ReversePattern`，直接在模式層面開始前向-反向的分割。這兩者仍然像 `Matcher` 和 `ReverseSearcher` 一樣存在繼承關係，且如果後者也實作了 `DoubleEndedSearcher` 則可互換，但在 `str` API 中，像 `where P: Pattern<'a>, P::Searcher: ReverseSearcher<'a>` 這樣的 where 子句將變為 `where P: ReversePattern<'a>`。

最後，有一些看起來不太理想但為了完整性而列出的替代方案：

- 透過在每次配對中回傳特殊的 `SubSlice<'a>` 型別而非 `(uint, uint)` 來去除 API 中的 `unsafe`，該型別將 haystack 和當前配對包裝為 `(*start, *match_start, *match_end, *end)` 指標四元組。目前尚不清楚在單態化後每次配對多出的這兩個字是否會成為問題，但其中兩個在迭代過程中是常數，所以很可能不會有影響。這樣也可以移除 `haystack()`，因為每個配對已經包含了 haystack。然而，在沒有 HKT 的情況下，這仍然無法移除生命週期參數。
- 透過要求 API 的使用者自己儲存 haystack 切片（在記憶體表示中重複它）來移除 `Matcher` 和 `Pattern` 上的生命週期。然而，這仍然會遇到 `Pattern` 實作的 HKT 問題。
- 透過將 `Pattern` 和 `Matcher` 設為完全 unsafe 的 API，並要求實作者不安全地 transmute 回 haystack 切片的生命週期，來移除它們上面的生命週期參數。
- 透過不將 `Matcher` 特徵標記為 `unsafe`，要求 API 的使用者明確檢查每個配對對 UTF-8 邊界的有效性，來移除 API 中的 `unsafe`。
- 允許透過提供並行的安全與不安全 `Matcher` 特徵或方法來選擇加入 `unsafe` 特徵，其中一個預設以另一個來實作。

## 未解決的問題

- 與目前情況相比，具體的效能尚未經過測試。
- 關於前向-反向配對的 API 分割，應盡量對稱，還是盡量精簡？
  在第一種情況下，如果存在 `DoubleEndedSearcher`，像 `Matches` 和 `RMatches` 這樣的迭代器都可以實作 `DoubleEndedIterator`；在後一種情況下，只有 `Matches` 會，而 `RMatches` 只提供支援反向操作所需的最少功能。
  支持對稱性的裁決也將有利於 `ReversePattern` 替代方案。

## 額外擴展

類似的抽象系統可以為 `String` API 實作，例如讓 `string.push("foo")`、`string.push('f')`、`string.push('f'.to_ascii())` 都能透過類似 `StringSource` 特徵來運作。

這將允許像 `s.replace(&regex!(...), "foo")` 這樣的操作，這將是一個同時對配對的模式和替換字串片段都泛型的方法：

```rust
fn replace<P, S>(&mut self, pat: P, with: S) where P: Pattern, S: StringSource { /* ... */ }
```
