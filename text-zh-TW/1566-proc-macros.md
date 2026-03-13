> 本文為 [RFC 1566](https://rust-lang.github.io/rfcs/1566-proc-macros.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：procedural_macros
- 開始日期：2016-02-15
- RFC PR：[rust-lang/rfcs#1566](https://github.com/rust-lang/rfcs/pull/1566)
- Rust Issue：[rust-lang/rust#38356](https://github.com/rust-lang/rust/issues/38356)

## 摘要
[summary]: #summary

本 RFC 提議對 Rust 的程序式巨集系統（又稱語法擴展，又稱編譯器外掛程式）進行改進。本 RFC 指定了程序式巨集的定義語法、其在編譯器中實作的高階視圖，並概述了它們如何與編譯流程互動。

本 RFC 指定了程序式巨集系統的架構。它依賴於 [RFC 1561](https://github.com/rust-lang/rfcs/pull/1561)，該 RFC 指定了巨集的命名和模組化。許多細節留待後續 RFC 進一步說明，特別是提供給巨集作者的 API 詳情（暫定名為 `libproc_macro`，原名 `libmacro`）。請參閱此[部落格文章](http://ncameron.org/blog/libmacro/)以了解可能的樣貌。

[RFC 1681](https://github.com/rust-lang/rfcs/pull/1681) 指定了使用「macros 1.1」進行自訂 derive 的機制。該 RFC 本質上是本 RFC 的子集。變更和差異將在全文中標注。

在最高層級，巨集是透過實作標記有 `#[proc_macro]` 屬性的函式來定義的。巨集對編譯器提供的 token 列表進行操作，並回傳一個 token 列表來取代巨集的使用。我們提供了操作這些 token 的低階工具。更高階的工具（例如將 token 解析為 AST）應以函式庫 crate 的形式存在。


## 動機
[motivation]: #motivation

程序式巨集長久以來一直是 Rust 的一部分，並已被用於多種有趣的用途，例如[編譯時期正規表達式](https://github.com/rust-lang-nursery/regex)、[序列化](https://github.com/serde-rs/serde)以及[契約式設計](https://github.com/nrc/libhoare)。它們提供了語法抽象的終極靈活性，並為以新穎方式高效使用 Rust 提供了可能性。

程序式巨集目前是不穩定的，且定義起來相當笨拙。我們希望透過實作一個新的、更簡單的程序式巨集系統來改善這一點，並讓這個新系統走上通常的穩定化路徑。

當前系統的一個主要問題是，由於它基於 AST，如果我們更改 Rust 語言（即使是以向後相容的方式），也很容易破壞程序式巨集。因此，對程序式巨集提供通常的向後相容性保證，將會抑制我們演進語言的能力。透過切換到基於 token（而非基於 AST）的系統，我們希望避免這個問題。

## 詳細設計
[design]: #detailed-design

程序式巨集有兩種：函式型和屬性型。這兩種今天都已存在，除了命名（參見 [RFC 1561](https://github.com/rust-lang/rfcs/pull/1561)）之外，使用這些巨集的語法保持不變。如果巨集名為 `foo`，則函式型巨集的使用語法為 `foo!(...)`，屬性型巨集為 `#[foo(...)] ...`。巨集可以在與 `macro_rules` 巨集相同的位置使用，這一點保持不變。

還有第三種，自訂 derive，其規範在 [RFC 1681](https://github.com/rust-lang/rfcs/pull/1681) 中。本 RFC 將自訂 derive 巨集可用的功能擴展到 RFC 1681 基於字串的系統之外。

要定義程序式巨集，程式設計師必須撰寫一個具有特定簽名和屬性的函式。其中 `foo` 是函式型巨集的名稱：

```
#[proc_macro]
pub fn foo(TokenStream) -> TokenStream;
```

第一個引數是巨集使用中分隔符號之間的 token。例如在 `foo!(a, b, c)` 中，第一個引數將是 `[Ident(a), Comma, Ident(b), Comma, Ident(c)]`。

回傳值會取代巨集的使用。

屬性型：

```
#[proc_macro_attribute]
pub fn foo(Option<TokenStream>, TokenStream) -> TokenStream;
```

第一個引數是巨集使用中分隔符號之間的 token 列表。範例：

* `#[foo]` => `None`
* `#[foo()]` => `Some([])`
* `#[foo(a, b, c)]` => `Some([Ident(a), Comma, Ident(b), Comma, Ident(c)])`

第二個引數是屬性所放置的 AST 節點的 token。請注意，為了計算要傳遞的 token，編譯器必須能夠解析該屬性所套用的程式碼。然而，傳遞給巨集的節點的 AST 會被丟棄，它不會被傳遞給巨集，也不會被編譯器使用（在實務上，由於最佳化的關係，這可能不是 100% 正確的）。如果巨集需要 AST，它必須自行解析 token。

屬性及其所套用的 AST 節點都會被回傳的 token 取代。在大多數情況下，程序式巨集回傳的 token 會被編譯器解析。程序式巨集有責任確保 token 能夠無錯誤地解析。在某些情況下，token 會被另一個巨集消費而不會被解析，在這種情況下它們不需要能被解析。這個區別不會被靜態強制。雖然可以，但我認為這個開銷不值得。

自訂 derive：

```
#[proc_macro_derive]
pub fn foo(TokenStream) -> TokenStream;
```

與屬性型巨集類似，自訂 derive 所套用的項目必須能被解析。自訂 derive 只能套用於內建 derive 可以套用的項目（struct 和 enum）。

目前，實作自訂 derive 的巨集只能選擇將 `TokenStream` 轉換為字串，然後將結果字串轉換回 `TokenStream`。這個選項將保留，但巨集作者也將能夠直接操作 `TokenStream`（這應該是首選的方式，因為它支援衛生性和 span 資訊）。

在引數列表之前帶有識別符的程序式巨集（例如 `foo! bar(...)`）將不被支援（至少在初期）。

我認為這種巨集形式的使用頻率不足以證明其存在的合理性。從設計角度來看，它鼓勵將巨集用於語言擴展，而非語法抽象。我認為這類巨集更容易讓程式變得難以理解，並造成生態系統的碎片化。

在幕後，這些函式為每種巨集類型實作了 trait。我們未來可能允許直接實作這些 trait，而不僅僅是實作上述函式。透過向這些 trait 添加方法，我們可以讓巨集實作向編譯器傳遞資料，例如指定衛生性資訊或允許快速重新編譯。

### `proc-macro` crate

[Macros 1.1](https://github.com/rust-lang/rfcs/pull/1681) 新增了一種 crate 類型：proc-macro。這既允許在 crate 內宣告程序式巨集，也決定了 crate 的編譯方式。程序式巨集必須使用此 crate 類型。

我們引入一個特殊的設定選項：`#[cfg(proc_macro)]`。具有此設定的項目本身不是巨集，但僅在巨集使用時才會被編譯。

如果一個 crate 是 `proc-macro` crate，則整個 crate 的 `proc_macro` cfg 變數為 true。最初，對於所有其他 crate，它將為 false。這有效地將 crate 區分為定義巨集的和不定義巨集的。未來，我希望我們能放寬這些限制，讓巨集和非巨集的程式碼可以共存於同一個 crate 中。

匯入巨集以供使用意味著使用 `extern crate` 使 crate 可用，然後使用 `use` 匯入或路徑來命名巨集，就像其他項目一樣。同樣，詳情請參閱 [RFC 1561](https://github.com/rust-lang/rfcs/pull/1561)。

當一個 `proc-macro` crate 被 `extern crate` 引入時，它的項目（即使是公開的）對匯入的 crate 不可用；只有在該 crate 中宣告的巨集才可用。應該有一個 lint 來警告因 `proc_macro` 而不可見的公開項目。該 crate 在編譯時期由編譯器使用，而不是在執行時與匯入的 crate 連結。

[Macros 1.1](https://github.com/rust-lang/rfcs/pull/1681) 要求在匯入程序式巨集的 `extern crate` 上加上 `#[macro_use]`。這將不再需要，且應該被棄用。


### 撰寫程序式巨集

程序式巨集作者不應使用編譯器 crate（libsyntax 等）。使用這些將保持不穩定。我們將提供一個新的 crate，libproc_macro，它將遵循通常的穩定化路徑，將成為 Rust 發行版的一部分，且程序式巨集必須使用它（因為至少它定義了所需簽名中使用的型別）。

libproc_macro 的詳情將在未來的 RFC 中指定。在此期間，這篇[部落格文章](http://ncameron.org/blog/libmacro/)提供了它可能包含內容的概念。

這裡的設計哲學是 libproc_macro 將包含用於建構巨集的低階工具，處理 token、衛生性、模式配對、準引用、與編譯器的互動等。對於更高階的抽象（如解析和 AST），巨集應使用外部函式庫（`#[cfg(proc_macro)]` crate 使用其他 crate 沒有任何限制）。

`MacroContext` 是在巨集展開時放置在執行緒局部儲存中的物件。它包含有關巨集如何被使用和定義的資料。預計在大多數使用場景中，巨集作者不會直接使用 `MacroContext`，但它會被函式庫函式使用。它將在即將提出的 libproc_macro RFC 中更完整地定義。

Rust 巨集預設是衛生的。衛生性是一個龐大而複雜的主題，但簡而言之：實際上，命名發生在巨集定義的上下文中，而非展開後的巨集中。

程序式巨集經常希望彎曲巨集衛生性的規則，例如讓項目或變數比預設情況下更容易被命名。程序式巨集將能夠透過 libproc_macro 參與衛生性演算法的應用。同樣，完整細節必須等待 libproc_macro RFC，草案可在此[部落格文章](http://ncameron.org/blog/libmacro/)中取得。


### Token

程序式巨集將主要操作 token。這個原則有兩個主要好處：靈活性和面向未來。透過操作 token，傳遞給程序式巨集的程式碼不需要滿足 Rust 解析器的要求，只需滿足詞法分析器的要求。穩定一個基於 token 的介面意味著我們只需要承諾不更改這些 token 相關的規則，而非整個文法。也就是說，它允許我們在不破壞程序式巨集的情況下更改 Rust 文法。

為了讓基於 token 的介面更加靈活且面向未來，我提議使用比目前編譯器中使用的更簡單的 token 抽象。所提議的系統可以直接在編譯器中使用，也可以作為更高效表示之上的介面包裝。

由於巨集展開不會純粹在 token 上操作，我們必須在 token 上保留衛生性資訊，而不是在 `Ident` AST 節點上（我們可能可以透過不為所有 token 保留此類資訊來最佳化，但那是實作細節）。我們也會為每個 token 保留 span 資訊，因為那是維護巨集展開記錄的地方（這也會讓工具的工作更輕鬆。同樣，我們可能會在內部進行最佳化）。

一個 token 是單一的詞法元素，例如數字字面值、字詞（可以是識別符或關鍵字）、字串字面值或註解。

token 串流是 token 的序列，例如 `a b c;` 是一個包含四個 token 的串流——`['a', 'b', 'c', ';'']`。

token 樹是一種樹狀結構，其中每個葉節點是一個 token，每個內部節點是一個 token 串流。也就是說，一個可以包含巢狀 token 串流的 token 串流。token 樹可以有分隔符號，例如 `a (b c);` 將產生 `TT(None, ['a', TT(Some('()'), ['b', 'c'], ';'')])`。無分隔符號的 token 樹可用於因展開而分組 token，而不在原始碼中有任何表示。這可用於不安全性衛生，或在不影響作用域的情況下影響優先順序和解析。它們也取代了目前編譯器中的內插 AST token。

程式碼如下：

```
// We might optimise this representation
pub struct TokenStream(Vec<TokenTree>);

// A borrowed TokenStream
pub struct TokenSlice<'a>(&'a [TokenTree]);

// A token or token tree.
pub struct TokenTree {
    pub kind: TokenKind,
    pub span: Span,
    pub hygiene: HygieneObject,
}

pub enum TokenKind {
    Sequence(Delimiter, TokenStream),

    // The content of the comment can be found from the span.
    Comment(CommentKind),

    // `text` is the string contents, not including delimiters. It would be nice
    // to avoid an allocation in the common case that the string is in the
    // source code. We might be able to use `&'codemap str` or something.
    // `raw_markers` is for the count of `#`s if the string is a raw string. If
    // the string is not raw, then it will be `None`.
    String { text: Symbol, raw_markers: Option<usize>, kind: StringKind },

    // char literal, span includes the `'` delimiters.
    Char(char),

    // These tokens are treated specially since they are used for macro
    // expansion or delimiting items.
    Exclamation,  // `!`
    Dollar,       // `$`
    // Not actually sure if we need this or if semicolons can be treated like
    // other punctuation.
    Semicolon,    // `;`
    Eof,          // Do we need this?

    // Word is defined by Unicode Standard Annex 31 -
    // [Unicode Identifier and Pattern Syntax](http://unicode.org/reports/tr31/)
    Word(Symbol),
    Punctuation(char),
}

pub enum Delimiter {
    None,
    // { }
    Brace,
    // ( )
    Parenthesis,
    // [ ]
    Bracket,
}

pub enum CommentKind {
    Regular,
    InnerDoc,
    OuterDoc,
}

pub enum StringKind {
    Regular,
    Byte,
}

// A Symbol is a possibly-interned string.
pub struct Symbol { ... }
```

請注意，雖然 token 排除了空白字元，但透過檢查 token 的 span，程序式巨集可以取得 `TokenStream` 的字串表示，因此可以存取空白字元資訊。

#### 開放問題：`Punctuation(char)` 和多字元運算子

Rust 有許多複合運算子，例如 `<<`。如何最好地處理它們尚不明確。如果原始碼包含「`+ =`」，能在 token 串流中將其與「`+=`」區分開來會很好。另一方面，如果我們將 `<<` 表示為單一 token，那麼巨集可能需要在泛型位置將它們拆分為 `<`、`<`。

我原本希望將每個字元表示為單獨的 token。然而，為了使模式配對向後相容，我們需要合併一些 token。事實上，如果我們想要完全向後相容，我們可能需要保持目前定義的相同複合運算子集合。

一些解決方案：

* 使用 `Punctuation(char)` 並為模式配對 token 設定特殊規則，
* 使用 `Punctuation([char])` 並提供巨集拆分 token 的功能。token 化可以匹配最大數量的標點字元，或使用目前 token 集合的規則。前者會有模式配對的問題。後者有點投機取巧，如果我們未來想要新增新的複合運算子，會有向後相容性的問題。

### 分階段實施

1. 實作 [RFC 1561](https://github.com/rust-lang/rfcs/pull/1561)。
2. 實作 `#[proc_macro]` 和 `#[cfg(proc_macro)]` 以及定義巨集的函式方法。但是，將現有的資料結構傳遞給巨集，而不是 token 和 `MacroContext`。
3. 實作 libproc_macro 並讓巨集可以使用它。在此階段，舊式和新式巨集都可使用（具有不同簽名的函式）。這將需要一個 RFC 和大量的編譯器重構。
4. 在 libproc_macro 之上的外部 crate 中實作一些高階巨集功能。希望這些工作大部分由社群主導。
5. 經過一段時間允許轉換後，棄用舊式巨集。之後，完全移除舊式巨集。


## 缺點
[drawbacks]: #drawbacks

程序式巨集目前是 Rust 中一個相當不愉快的角落。很難說某種形式的改革是不必要的。人們可能會對這項特定的改革提出質疑（見下文的一些替代方案）。一些我想到的缺點：

* 提供如此低階的 API 有可能導致永遠看不到好的高階函式庫；
* 設計很複雜，因此需要一些時間來實作和穩定化，同時不穩定的程序式巨集是目前 Rust 的一個主要痛點；
* 處理 token 和衛生性可能會因為複雜性而讓巨集作者望而卻步，希望這可以透過函式庫 crate 來解決。

程序式巨集的概念本身也有缺點：在編譯器中執行任意程式碼使其容易崩潰，並可能存在安全問題，巨集可能引入難以除錯的錯誤，巨集可能使程式難以理解，它有可能造成事實上的 Rust 方言，從而導致生態系統碎片化等等。

## 替代方案
[alternatives]: #alternatives

我們可以保持現有系統或從 Rust 中移除程序式巨集。

我們可以採用基於 AST（而非基於 token）的系統。這有重大的向後相容性問題。

我們可以允許在編譯的後續階段進行外掛，讓巨集存取型別資訊等。這將允許一些非常有趣的工具。然而，它有一些重大缺點——它使整個編譯流程（不僅是巨集系統）變得複雜，它用巨集知識污染了整個編譯器，而不是將其限制在前端，它使編譯器和巨集之間的介面設計變得複雜，而且（我認為）這些用例可以透過編譯器外掛或基於編譯器的工具更好地解決（後者今天就可以撰寫，前者需要更多關於編譯器介面的工作才能實用）。

我們可以使用 `macro` 關鍵字而非 `fn` 關鍵字來宣告巨集。這樣我們就不需要 `#[proc_macro]` 屬性。

我們可以使用 `#[macro]` 而非 `#[proc_macro]`（其他屬性也類似）。這需要將 `macro` 設為上下文關鍵字。

我們可以為程序式巨集設計專用語法，類似於 `macro_rules` 用於範例巨集的語法。由於程序式巨集實際上只是一個 Rust 函式，我認為使用函式更好。我也沒能想出（或看到建議的）好的替代語法。期望用 Rust 來撰寫 Rust 巨集似乎是合理的（雖然巨集作者完全可以使用 FFI 和其他語言來撰寫部分或全部巨集）。

對於項目上的屬性型巨集，如果我們能在巨集展開之前跳過被標注項目的解析就好了。這將允許更靈活的巨集，因為輸入不會被限制為 Rust 語法。然而，這需要從 token 而非 AST 來識別項目，這需要額外的 token 樹規則，且可能不可行。


## 未解決的問題
[unresolved]: #unresolved-questions

### 連結模型

目前，程序式巨集是與編譯器動態連結的。這阻止了編譯器被靜態連結，而靜態連結有時是需要的。一種替代架構是將程序式巨集編譯為獨立程式，並讓它們透過 IPC 與編譯器通訊。

這將具有允許編譯器靜態連結的優勢，並能防止程序式巨集使主編譯器程序崩潰。然而，設計良好的 IPC 介面很複雜，因為編譯器和巨集之間可能需要交換大量資料。

我認為我們可以先設計語法、介面等，然後再演進到程序分離的模型（如果需要的話）。然而，如果這被認為是巨集改革的必要功能，那麼我們可能需要更徹底地考慮介面設計。

朝這個方向邁出的一步可能是在編譯器的程序中以獨立的執行緒執行巨集。

### 與常數求值的互動

程序式巨集和常數求值都是在編譯時期執行 Rust 程式碼的機制。目前，以及在提議的設計下，它們被視為完全獨立的功能。讓它們互動可能會帶來一些好處。


### 行內程序式巨集

如果能允許程序式巨集在使用它們的 crate 中定義，而不僅僅是在單獨的 crate 中（如上所述），那就太好了。這使事情變得複雜，因為它打破了一個 crate 被設計為在編譯時期或執行時期使用的不變條件。我將此留待未來處理。


### 巨集定義函式簽名的規範

按照提案，用作巨集定義的函式簽名是硬編碼在編譯器中的。允許透過 lang-item 來指定會更靈活。我不確定這有多大好處，因為簽名的變更需要更改程序式巨集系統的大部分內容。我提議保持硬編碼，除非有好的用例支持更靈活的方法。


### 指定分隔符號

在本 RFC 下，函式型巨集的使用可以使用圓括號、大括號或方括號。分隔符號的選擇不影響巨集的語意（要求在項目位置使用大括號或分號的巨集使用規則仍然適用）。

使用了哪個分隔符號應該可以透過 `MacroContext` 讓巨集實作取得。我認為這是最大限度的靈活——如果巨集實作不喜歡所使用的分隔符號，它可以拋出錯誤。

我們可能想要允許編譯器限制分隔符號。或者，我們可能想要對巨集作者隱藏分隔符號的資訊，以防止關於分隔符號選擇的錯誤影響到使用者。
