> 本文為 [RFC 0141](https://rust-lang.github.io/rfcs/0141-lifetime-elision.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-06-24
- RFC PR：[rust-lang/rfcs#141](https://github.com/rust-lang/rfcs/pull/141)
- Rust Issue：[rust-lang/rust#15552](https://github.com/rust-lang/rust/issues/15552)

## 摘要

本 RFC 提議：

1. 擴展 `fn` 定義中省略生命週期的規則，以及
2. 在 `impl` 標頭中遵循相同的規則。

藉此，根據對標準函式庫的調查，我們可以在目前需要標註生命週期的情況中，約 87% 的場合避免撰寫生命週期標註。

## 動機

在目前的 Rust 中，生命週期標註使程式碼更加冗長，無論是方法：

```rust
fn get_mut<'a>(&'a mut self) -> &'a mut T
```

還是 `impl` 區塊：

```rust
impl<'a> Reader for BufReader<'a> { ... }
```

然而，在絕大多數情況下，生命週期遵循一個非常簡單的模式。

透過將此模式編纂為簡單的省略生命週期填充規則，我們可以在目前需要標註生命週期的情況中，約 87% 的場合避免撰寫任何生命週期。

這樣做在人體工學上顯然是一大勝利。

## 詳細設計

### 目前的生命週期省略規則

Rust 目前支援在函式中省略生命週期，因此你可以撰寫：

```rust
fn print(s: &str);
fn get_str() -> &str;
```

而不是：

```rust
fn print<'a>(s: &'a str);
fn get_str<'a>() -> &'a str;
```

省略規則對於消費參照的函式運作良好，但對於產生參照的函式則不然。例如，上面的 `get_str` 簽名承諾產生一個可以存活任意長時間的字串切片，這要麼是不正確的，要麼應該替換為：

```rust
fn get_str() -> &'static str;
```

回傳 `'static` 相對少見，因此有人提議基於此原因，將輸出位置省略生命週期視為錯誤。

此外，生命週期不能在 `impl` 標頭中省略。

### 提議的規則

#### 概覽

本 RFC 提議對生命週期省略規則進行兩項變更：

1. 由於在目前的省略規則下，省略輸出位置的生命週期通常是錯誤或不理想的，因此以不同且更有用的方式來詮釋它。

2. 對 `impl` 標頭中省略的生命週期，以類似於 `fn` 定義的方式來詮釋。

#### 生命週期位置

_生命週期位置_ 是指你可以在型別中撰寫生命週期的任何地方：

```rust
&'a T
&'a mut T
T<'a>
```

與目前的 Rust 一樣，提議的省略規則 _不_ 區分不同的生命週期位置。例如，`&str` 和 `Ref<uint>` 都省略了一個生命週期。

生命週期位置可以出現在「輸入」或「輸出」位置：

* 對於 `fn` 定義，輸入是指 `fn` 定義中形式參數的型別，而輸出是指結果型別。因此 `fn foo(s: &str) -> (&str, &str)` 在輸入位置省略了一個生命週期，在輸出位置省略了兩個生命週期。
  注意，`fn` 方法定義的輸入位置不包含出現在方法的 `impl` 標頭中的生命週期（對於預設方法，也不包含出現在特徵標頭中的生命週期）。


* 對於 `impl` 標頭，輸入是指出現在接收 `impl` 的型別中的生命週期，而輸出是指特徵（如果有的話）。因此 `impl<'a>
  Foo<'a>` 的 `'a` 在輸入位置，而 `impl<'a, 'b, 'c>
  SomeTrait<'b, 'c> for Foo<'a, 'c>` 的 `'a` 在輸入位置，`'b` 在輸出位置，`'c` 同時在輸入和輸出位置。

#### 規則

* 輸入位置中每個被省略的生命週期都會成為一個獨立的生命週期參數。這是目前 `fn` 定義的行為。

* 如果恰好只有一個輸入生命週期位置（無論是否被省略），該生命週期會被指派給 _所有_ 被省略的輸出生命週期。

* 如果有多個輸入生命週期位置，但其中一個是 `&self` 或 `&mut self`，則 `self` 的生命週期會被指派給 _所有_ 被省略的輸出生命週期。

* 否則，省略輸出生命週期是一個錯誤。

請注意，`fn` 或 `impl` 的 _實際_ 簽名是基於上述展開規則；省略形式只是一種簡寫。

#### 範例

```rust
fn print(s: &str);                                      // elided
fn print<'a>(s: &'a str);                               // expanded

fn debug(lvl: uint, s: &str);                           // elided
fn debug<'a>(lvl: uint, s: &'a str);                    // expanded

fn substr(s: &str, until: uint) -> &str;                // elided
fn substr<'a>(s: &'a str, until: uint) -> &'a str;      // expanded

fn get_str() -> &str;                                   // ILLEGAL

fn frob(s: &str, t: &str) -> &str;                      // ILLEGAL

fn get_mut(&mut self) -> &mut T;                        // elided
fn get_mut<'a>(&'a mut self) -> &'a mut T;              // expanded

fn args<T:ToCStr>(&mut self, args: &[T]) -> &mut Command                  // elided
fn args<'a, 'b, T:ToCStr>(&'a mut self, args: &'b [T]) -> &'a mut Command // expanded

fn new(buf: &mut [u8]) -> BufWriter;                    // elided
fn new<'a>(buf: &'a mut [u8]) -> BufWriter<'a>          // expanded

impl Reader for BufReader { ... }                       // elided
impl<'a> Reader for BufReader<'a> { .. }                // expanded

impl Reader for (&str, &str) { ... }                    // elided
impl<'a, 'b> Reader for (&'a str, &'b str) { ... }      // expanded

impl StrSlice for &str { ... }                          // elided
impl<'a> StrSlice<'a> for &'a str { ... }               // expanded

trait Bar<'a> { fn bound(&'a self) -> &int { ... }    fn fresh(&self) -> &int { ... } }           // elided
trait Bar<'a> { fn bound(&'a self) -> &'a int { ... } fn fresh<'b>(&'b self) -> &'b int { ... } } // expanded

impl<'a> Bar<'a> for &'a str {
  fn bound(&'a self) -> &'a int { ... } fn fresh(&self) -> &int { ... }              // elided
}
impl<'a> Bar<'a> for &'a str {
  fn bound(&'a self) -> &'a int { ... } fn fresh<'b>(&'b self) -> &'b int { ... }    // expanded
}

// Note that when the impl reuses the same signature (with the same elisions)
// from the trait definition, the expanded forms will also match, and thus
// the `impl` will be compatible with the `trait`.

impl Bar for &str            { fn bound(&self) -> &int { ... } }           // elided
impl<'a> Bar<'a> for &'a str { fn bound<'b>(&'b self) -> &'b int { ... } } // expanded

// Note that the preceding example's expanded methods do not match the
// signatures from the above trait definition for `Bar`; in the general
// case, if the elided signatures between the `impl` and the `trait` do
// not match, an expanded `impl` may not be compatible with the given
// `trait` (and thus would not compile).

impl Bar for &str            { fn fresh(&self) -> &int { ... } }           // elided
impl<'a> Bar<'a> for &'a str { fn fresh<'b>(&'b self) -> &'b int { ... } } // expanded

impl Bar for &str {
  fn bound(&'a self) -> &'a int { ... } fn fresh(&self) -> &int { ... }    // ILLEGAL: unbound 'a
}

```

### 錯誤訊息

由於上述簡寫應能消除大多數明確生命週期的使用，因此存在一個潛在的「斷崖」。當程式設計師首次遇到需要明確標註的情況時，編譯器能溫和地引導他們理解生命週期的概念是很重要的。

使用上述簡寫時，只有當程式省略了輸出生命週期，且規則都無法確定如何標註時，才會產生錯誤。

#### 對於 `fn`

錯誤訊息應透過談論借用值來引導程式設計師理解生命週期的概念：

> This function's return type contains a borrowed value, but the signature does
> not say which parameter it is borrowed from. It could be one of a, b, or
> c. Mark the input parameter it borrows from using lifetimes,
> e.g. [generated example]. See [url] for an introduction to lifetimes.

此訊息略有不精確，因為生命週期參數的存在並不一定意味著存在借用值，但目前沒有已知的幻影生命週期參數的使用案例。

#### 對於 `impl`

`impl` 的錯誤情況極為罕見：它需要 (1) `impl` 是針對具有生命週期引數的特徵，這並不常見，以及 (2) `Self` 型別具有多個生命週期引數。

由於 `impl` 沒有明確的「借用值」，此錯誤訊息直接以生命週期的術語來表達。鑑於實作具有生命週期參數的特徵的程式設計師幾乎肯定已經理解生命週期，這個選擇似乎是合理的。

> TraitName requires lifetime arguments, and the impl does not say which
> lifetime parameters of TypeName to use. Mark the parameters explicitly,
> e.g. [generated example]. See [url] for an introduction to lifetimes.

### 影響

為了評估提議規則的價值，我們對 `libstd` 中 _定義_ 的程式碼（而非其重新匯出的程式碼）進行了調查。這個語料庫足夠大且核心，足以具有代表性，但又足夠小，易於分析。

我們發現，在 `libstd` 中目前需要標註的 169 個生命週期中，有 147 個在新規則下可以被省略，即 87%。

_注意：此百分比不包含在目前規則下已經被省略的大量生命週期。_

詳細數據可在此取得：
https://gist.github.com/aturon/da49a6d00099fdb0e861

## 缺點

### 學習生命週期

此變更的主要缺點是教學方面的。如果生命週期標註很少使用，新手可能會在簽名中遇到生命週期之前很久就先遇到有關生命週期的錯誤訊息，這可能會造成困惑。反對意見：

* 在目前的省略規則下，這在某種程度上已經是如此。

* 大多數現有的錯誤訊息傾向於談論特定借用的存活時間不夠長，精確指出其在原始碼中的 _位置_，而非以生命週期標註的術語來表達。當錯誤確實提到標註時，通常是建議特定的標註。

* 上面提議的錯誤訊息將幫助程式設計師在首次遇到需要標註的簽名時，從完全省略的模式過渡出來。

* 當結合一個關於借用/生命週期系統的良好教程（應在文件中早期介紹）時，以上內容應能提供一個合理溫和的路徑，讓程式設計師逐步使用和理解明確的生命週期。

程式設計師只需學習一次生命週期，但會使用很多次。如果一個簡單的省略規則可以涵蓋 87% 的目前生命週期使用（更不用說目前已省略的情況），那麼偏好長期的人體工學是更好的選擇。

### 非 `&` 型別的微妙之處

雖然規則相當簡單且規則化，但當應用於具有生命週期位置的型別時可能會有微妙之處。要確定簽名：

```rust
fn foo(r: Bar) -> Bar
```

是否實際上透過省略規則使用了生命週期，你必須知道 `Bar` 是否具有生命週期參數。但這種微妙之處在目前的省略規則下已經存在。好處是像 `Ref<'a, T>` 這樣的函式庫型別可以獲得與 `&'a T` 等內建型別相同的地位和人體工學。

## 替代方案

* 不為 `impl` 包含 _輸出_ 生命週期省略。由於具有生命週期參數的特徵相當罕見，這不會是很大的損失，且會稍微簡化規則。

* 僅為 `fn` 添加省略規則，與目前的做法保持一致。

* 僅為明確的 `&` 指標添加省略，消除上述提到的一個缺點。但這樣做會對抽象施加人體工學上的懲罰：`Ref` 會比 `&` 更難用。

## 未解決的問題

上面處理的 `fn` 和 `impl` 情況為生命週期省略提供了最大的投入產出比。但我們最終可能會想考慮其他機會。

### 雙重生命週期

另一個有時會出現的模式是像 `&'a Foo<'a>` 這樣的型別。我們可以考慮一個額外的省略規則，將 `&Foo` 展開為 `&'a Foo<'a>`。

然而，這樣的規則可以在之後輕鬆添加，而且目前不清楚這個模式有多常見，因此最好留給之後的 RFC。

### struct 中的生命週期省略

我們可能會想允許在 struct 中省略生命週期，但成本/效益分析遠不如前者清楚。特別是，它可能需要追蹤任意數量的（可能是私有的）struct 欄位來發現 struct 生命週期參數的來源。也有一些好理由將 struct 中被省略的生命週期視為 `'static`。

同樣，由於簡寫可以向後相容地添加，最好先等待。
