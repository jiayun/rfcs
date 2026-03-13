> 本文為 [RFC 1946](https://rust-lang.github.io/rfcs/1946-intra-rustdoc-links.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `intra_rustdoc_links`
- Start Date: 2017-03-06
- RFC PR: [rust-lang/rfcs#1946](https://github.com/rust-lang/rfcs/pull/1946)
- Rust Issue: [rust-lang/rust#43466](https://github.com/rust-lang/rust/issues/43466)

## 摘要
[summary]: #summary

新增一種在文件註解中建立相對連結的語法
（基於 Rust 項目路徑），
並擴充 Rustdoc 以自動將其轉換為可用的連結。


## 動機
[motivation]: #motivation

在 Rust 社群中，為 crate 的所有公開項目加上文件是良好實踐，
因為由 Rustdoc 渲染的 API 文件是大多數函式庫的主要文件。
模組（或 crate）層級的文件註解用於概述模組（或 crate），
並說明 crate 的各個項目如何搭配使用。
為了讓文件導覽更加便利，
crate 作者會在文件中為各個項目加上連結，
指向它們在 API 文件中的個別條目。

目前，這些連結是普通的 Markdown 連結，
而 URL 是各項目頁面在 Rustdoc 輸出中的（相對）路徑。
遺憾的是，這種方式在多個層面上都相當脆弱：

1. 由於同一份文件註解可能在多個 Rustdoc 頁面上渲染，
  因此出現在不同的目錄層級
  （例如，模組的摘要頁面，以及結構體的獨立頁面），
  使用相對路徑並不可靠。
  舉例來說，在模組 `lorem` 的文件註解第一段
  加入 `../foo/struct.Bar.html` 這樣的連結，
  在渲染後的 `/lorem/index.html` 頁面上可以運作，
  但在 crate 的摘要頁面 `/index.html` 上就會失效。
2. 使用絕對路徑的連結
  （如 `/crate-name/foo/struct.Bar.html`）
  雖可繞過上述問題，
  但在使用 `cargo doc --open`（使用 `file:///` URL）
  或透過 docs.rs 閱覽文件時，連結就會失效。
3. 若 Rustdoc 的檔案命名方式有所變動
  （過去確實發生過，參見 [Rust issue #35236]），
  所有手動建立的連結都需要更新。

[Rust issue #35236]: https://github.com/rust-lang/rust/pull/35236

為了解決這個困境，
我們提議擴充 Rustdoc，
使其能夠產生在所有情境下都能正常運作的相對連結。


## 詳細設計
[design]: #detailed-design

[Markdown][md]/[CommonMark] 允許以數種形式撰寫連結
（名稱取自 [CommonMark 規格][cm-spec] 0.27 版本）：

[md]: https://daringfireball.net/projects/markdown/syntax
[CommonMark]: http://commonmark.org
[cm-spec]: http://spec.commonmark.org/0.27/

1. `[連結文字](URL)`
  （[行內連結][il]）
2. `[連結文字][連結標籤]`
  （[參考連結][rl]，
  連結標籤也可省略，參見[捷徑參考連結][srl]）
  並在文件其他地方寫上：`[連結標籤]: URL`
  （這部分稱為[連結參考定義][lrd]）
3. `<URL>` 會被轉換為等同於 `[URL](URL)` 的形式
  （[自動連結][al]，必須以 schema 開頭）

[il]: http://spec.commonmark.org/0.27/#inline-link
[rl]: http://spec.commonmark.org/0.27/#reference-link
[srl]: http://spec.commonmark.org/0.27/#shortcut-reference-link
[al]: http://spec.commonmark.org/0.27/#autolinks
[lrd]: http://spec.commonmark.org/0.27/#link-reference-definitions

我們提議，在行內連結與連結參考定義的每個 `URL` 位置，
也應支援撰寫 Rust 路徑
（如[參考手冊][ref-paths]中所定義）。
此外，應自動產生[連結參考定義][lrd]，
以便輕鬆連結至顯而易見的目標。

[ref-paths]: https://github.com/rust-lang-nursery/reference/blob/2d23ea601f017c106a2303094ee1c57ba856d246/src/paths.md

### 文件語法的新增項目

在行內連結與參考連結中使用 Rust 路徑作為 URL：

1. `[Iterator](std::iter::Iterator)`
2. `[Iterator][iter]`，
  並在文件其他地方寫上：`[iter]: std::iter::Iterator`
3. `[Iterator]`，
  並在文件其他地方寫上：`[Iterator]: std::iter::Iterator`

### 隱含捷徑參考連結
[isrl]: #implied-shortcut-reference-links

上方第三種語法示範了
[捷徑參考連結][srl]，
即連結文字與連結標籤相同的參考連結，
且文件中存在對應該標籤的連結參考定義。
例如：若有連結參考定義 ```[HashMap]: std::collections::HashMap```，
則 `[HashMap]` 將被渲染為一個連結。

為了讓連結項目更加便利，
我們引入「隱含連結參考定義」：

1. `[std::iter::Iterator]`，
  文件其他地方無需有 `Iterator` 的連結參考定義
2. `` [`std::iter::Iterator`] ``，
  文件其他地方無需有 `Iterator` 的連結參考定義
  （與前一種相同，但加上反引號以將連結格式化為行內程式碼）

若 Rustdoc 找到一個捷徑參考連結，滿足以下條件：

1. 沒有對應的連結參考定義
2. 其連結標籤去除首尾反引號後，是一個有效的 Rust 路徑

則 Rustdoc 會為該連結標籤自動加入指向該 Rust 路徑的連結參考定義。

[折疊參考連結][crf]（`[連結標籤][]`）的處理方式與此類似。

[crf]: http://spec.commonmark.org/0.27/#collapsed-reference-link

（這是 [CommonMark 論壇]成員
以及 [Guillaume Gomez] 最早提出的構想之一。）

[CommonMark forum]: https://talk.commonmark.org/t/what-should-the-rust-community-do-for-linkage/2141
[Guillaume Gomez]: https://github.com/GuillaumeGomez

### 符合標準的 Markdown

這些新增項目是有效的 Markdown，
符合原始 [Markdown 語法定義][md]
以及 [CommonMark] 專案的規範。
特別是，Rust 路徑是有效的 CommonMark [連結目的地]，
即便加上[下方][path-ambiguities]所述的後綴亦然。

[link destinations]: http://spec.commonmark.org/0.27/#link-destination

### 連結的渲染方式

以下內容：

```rust
The offers several ways to fooify [Bars](bars::Bar).
```

在 crate 的索引頁（`index.html`）上應渲染為：

```html
The offers several ways to fooify <a href="bars/struct.Bar.html">Bars</a>.
```

而在 `foos` 模組的頁面（`foos/index.html`）上，則渲染為：

```html
The offers several ways to fooify <a href="../bars/struct.Bar.html">Bars</a>.
```

### 不支援自動連結語法

使用自動連結語法（`<URL>`）時，
URL 必須是[絕對 URI]，
亦即必須以 URI scheme 開頭。
因此，不能使用 `<Foo>` 來連結到作用域內名為 `Foo` 的 Rust 項目
（這也與 Markdown 可包含任意 HTML 元素的特性相衝突）。
雖然 `<std::iter::Iterator>` 在技術上是有效的 URI
（將 `std:` 視為 scheme），
但為避免混淆，本 RFC 不提議為自動連結加入任何支援。

[absolute URI]: http://spec.commonmark.org/0.27/#absolute-uri

這意味著以下語法**不會**渲染為有效連結：

```markdown
Does not work: <bars::Bar> :(
```

它只會輸出任何符合 CommonMark 規範的渲染器所產生的內容：

```html
Does not work: <a href="bars::Bar">bars::Bar</a> :(
```

我們建議改用[隱含捷徑參考連結][isrl]：

```markdown
Does work: [`bars::Bar`] :)
```

這將被渲染為：

```html
Does work: <a href="../bars/struct.Bar.html"><code>bars::Bar</code></a> :)
```

### 路徑解析
[path-resolution]: #resolving-paths

連結中使用的 Rust 路徑，
是相對於該文件所屬的項目進行解析的。
具體而言，使用內部文件註解（`//!`、`/*!`）時，
路徑從項目內部開始解析；
而一般文件註解（`///`、`/**`）則從父作用域開始解析。

以下是一個範例：

```rust
/// Container for a [Dolor](ipsum::Dolor).
struct Lorem(ipsum::Dolor);

/// Contains various things, mostly [Dolor](ipsum::Dolor) and a helper function,
/// [sit](ipsum::sit).
mod ipsum {
    pub struct Dolor;

    /// Takes a [Dolor] and does things.
    pub fn sit(d: Dolor) {}
}

mod amet {
  //! Helper types, can be used with the [ipsum](super::ipsum) module.
}
```

以下是一個邊界情況：

```rust
use foo::Iterator;

/// Uses `[Iterator]`. <- This resolves to `foo::Iterator` because it starts
/// at the same scope as `foo1`.
fn foo1() { }

fn foo2() {
    //! Uses `[Iterator]`. <- This resolves to `bar::Iterator` because it starts
    //! with the inner scope of `foo2`'s body.

    use bar::Iterator;
}
```

#### 跨 crate 重新匯出

若一個項目從內部 crate 重新匯出至外部 crate，
其文件在兩個 crate 中的解析方式相同，
如同它仍在原始作用域中一樣。
例如，以下函式在兩個 crate 中都會連結到 `f`，
即使 `f` 在外部 crate 的作用域中不存在：

```rust
// inner-crate

pub fn f() {}
/// This links to [f].
pub fn g() {}
```

```rust
// outer-crate
pub use inner_crate::g;
```

#### 連結到私有項目

若一個公開項目連結到私有項目，且未傳入 `--document-private-items` 旗標，
rustdoc 應發出警告。若私有項目連結到另一個私有項目，
則不應發出警告。若公開項目連結到另一個私有項目
且傳入了 `--document-private-items`，rustdoc 應輸出該連結，
但是否發出警告則由實作決定。

### 路徑歧義
[path-ambiguities]: #path-ambiguities

Rust 有三個不同的命名空間可存放項目：
型別、值和巨集。
這表示在同一個原始碼檔案中，
可以使用三個同名的項目，
只要它們分屬不同命名空間即可。

以下範例說明如何在每個命名空間中引入名為 `FOO` 的項目：

```rust
pub trait FOO {}

pub const FOO: i32 = 42;

macro_rules! FOO { () => () }
```

為了能夠連結到各個項目，
我們需要一種方法來消除命名空間的歧義。
我們的提案如下：

- 在無歧義的情況下，路徑可如前所述直接撰寫，
  無需前綴或後綴，例如 `Look at the [FOO] trait`。
  這同樣適用於同時存在於兩個命名空間的模組和元組結構體。
  若在型別命名空間和值命名空間中都存在同名項目，
  而你使用了未消歧義的路徑，Rustdoc 將發出警告。
- 連結到型別時，可以加上具體的項目類型前綴來消除歧義：
  - 任何型別命名空間物件的連結可加上 `type@` 前綴，
    例如 `See [type@foo]`。這適用於結構體、列舉、模組、特徵
    和聯合型別。
  - `struct` 的連結可加上 `struct@` 前綴，
    例如 `See [struct@Foo]`。
  - `enum` 的連結可加上 `enum@` 前綴，
    例如 `See [enum@foo]`。
  - 模組的連結可加上 `mod@` 前綴，
    例如 `See [mod@foo]`。
  - 特徵的連結可加上 `trait@` 前綴，
    例如 `See [trait@foo]`。
  - 聯合型別的連結可加上 `union@` 前綴，
    例如 `See [union@foo]`。
  - 某種型別命名空間物件的消歧義符有可能對其他種類也有效
    （即可以使用 `struct@` 來參照列舉），
    但請勿依賴此行為。
- 模組同時存在於型別和值命名空間，可使用 `mod@` 或 `module@` 消除歧義，
  例如 `[module@foo]`
- 在巨集的連結中，
  連結標籤可以 `!` 結尾，
  例如 `Look at the [FOO!] macro`。也可以使用 `macro@` 前綴，
  例如 `[macro@foo]`
- 消除值連結的歧義時，我們區分三種情況：
  - 任何類型的值（函式、常數、靜態值）連結可加上 `value@` 前綴，
    例如 `See [value@foo]`。
  - 函式和方法的連結可以 `()` 結尾，
    例如 `Also see the [foo()] function`。也可以使用 `function@`、`fn@`
    或 `method@`。
  - 常數的連結加上 `const@` 前綴，
    例如 `As defined in [const@FOO].`
  - 靜態值的連結加上 `static@` 前綴，
    例如 `See [static@FOO]`。
  - 某種型別命名空間物件的消歧義符有可能對其他種類也有效
    （即可以使用 `static@` 來參照常數），

若消歧義符與型別不符，rustdoc 應發出警告。
例如，假設有 `struct@Foo`，嘗試使用 `[enum@Foo]` 連結至它，
應不被允許。

### 錯誤處理
[errors]: #errors

理想情況下，Rustdoc 應能識別 Rust 路徑語法，
若路徑無法解析，
則印出警告（或錯誤）。
這些診斷訊息應標示出 Rustdoc 無法解析的具體連結，
使用來自註解的原始 Markdown 原始碼並附上正確的行號。

### 複雜範例
[complex-example]: #complex-example

（節錄自 Diesel 的 [`expression`][diesel-expression] 模組。）

[diesel-expression]: https://github.com/diesel-rs/diesel/blob/1daf2581919d82b80c18f00957e5c3d35375c4c0/diesel/src/expression/mod.rs

```rust
// diesel/src/expression/mod.rs

//! AST types representing various typed SQL expressions. Almost all types
//! implement either [`Expression`] or [`AsExpression`].

/// Represents a typed fragment of SQL. Apps should not need to implement this
/// type directly, but it may be common to use this as type boundaries.
/// Libraries should consider using [`infix_predicate!`] or
/// [`postfix_predicate!`] instead of implementing this directly.
pub trait Expression {
    type SqlType;
}

/// Describes how a type can be represented as an expression for a given type.
/// These types couldn't just implement [`Expression`] directly, as many things
/// can be used as an expression of multiple types. ([`String`] for example, can
/// be used as either [`VarChar`] or [`Text`]).
///
/// [`VarChar`]: diesel::types::VarChar
/// [`Text`]: diesel::types::Text
pub trait AsExpression<T> {
    type Expression: Expression<SqlType=T>;
    fn as_expression(self) -> Self::Expression;
}
```

請注意：

- 本範例大量使用了隱含捷徑參考連結。
  由於原始文件已將型別／特徵名稱用反引號包起來以渲染為程式碼，
  我們保留了這種風格。
  （但我們並不建議以此作為通用慣例。）
- 雖然整篇文件都可以使用隱含捷徑參考連結，
  但最後兩個連結（`VarChar` 和 `Text`）不在作用域內，
  需要以絕對 Rust 路徑連結，因此未使用隱含捷徑參考連結。
  為使閱讀更簡潔，這裡使用了參考連結來重新命名連結。
  （假設大多數讀者能認出這些名稱，並知道它們屬於 `diesel::types`。）


## 如何推廣
[how-we-teach-this]: #how-we-teach-this

- 在書籍的文件章節中新增「如何連結到項目」子章節。
- 參照模組系統章節，讓讀者熟悉 Rust 路徑。
- 或許提供一個模組文件連結多個相關項目的使用範例。


## 缺點
[drawbacks]: #drawbacks

- Rustdoc 變得更加複雜。
- 使用預設 Markdown 渲染器渲染文件註解時，這些連結將無法運作。
- Rust 路徑可能與其他有效連結產生衝突，
  儘管我們目前尚未想到具體例子。


## 可能的擴充
[possible-extensions]: #possible-extensions

### 連結到欄位

要連結到 `struct` 的欄位，
我們提議撰寫結構體的路徑，
後接一個點，再接欄位名稱。

例如：

```markdown
This is stored in the [`size`](storage::Filesystem.size) field.
```

### 連結到列舉變體

要連結到 `enum` 的變體，
我們提議撰寫列舉的路徑，
後接兩個冒號，再接欄位名稱，
就像 `use Foo::Bar` 可用來匯入 `enum Foo` 的 `Bar` 變體一樣。

例如：

```markdown
For custom settings, supply the [`Custom`](storage::Engine::Other) field.
```

### 連結到關聯項目

要連結到關聯項目，
即特徵的關聯函式、型別和常數，
我們提議撰寫特徵的路徑，
後接兩個冒號，再接關聯項目的名稱。
在某些情況下，可能需要使用完全限定路徑
（參見[參考手冊中有關消除函式呼叫歧義的章節][ref-ufcs]），
例如 `See the [<Foo as Bar>::bar()] method`。
我們尚未分析在哪些情況下這是必要的，
以及應使用何種語法。

#### 作用域內的特徵

若連結到來自某個特徵的關聯項目，
只有在該特徵位於作用域內時，連結才應被解析。
這可防止多個特徵具有同名關聯項目時產生歧義。
例如，以下情況應發出警告：

```rust
#[derive(Debug)]
/// Link to [S::fmt]
struct S;
```

但以下情況應連結到 `S` 的 `Debug::fmt` 實作：

```rust
use std::fmt::Debug;

#[derive(Debug)]
/// Link to [S::fmt]
struct S;
```

[ref-ufcs]: https://github.com/rust-lang-nursery/reference/blob/96e976d32a0a6927dd26c2ee805aaf44ef3bef2d/src/expressions.md#disambiguating-function-calls

### 連結到外部文件

目前，Rustdoc 能夠連結到外部 crate，
並預設為所有相依套件渲染文件。
參照標準函式庫（或 `core`）
會產生使用已知基底路徑的連結，
例如 `https://doc.rust-lang.org/nightly/`。
參照其他外部 crate
則會連結到 Rustdoc 已渲染（或將渲染）的頁面。
特殊旗標（例如 `cargo doc --no-deps`）不會改變此行為。

我們提議將此方法一般化，
透過為 rustdoc 新增參數，
允許覆寫其用於外部 crate 連結的基底 URL。
（這些參數最初以 CLI 旗標的形式提供，
但未來也可透過設定檔、
環境變數或其他方式指定。）

我們建議使用以下語法：

```sh
rustdoc --extern-base-url="regex=https://docs.rs/regex/0.2.2/regex/" [...]
```

預設情況下，`core`/`std` 函式庫應有一個預設基底 URL，
設定為 rustdoc 版本建置時最新已知的 Rust 發行版本。

此外，`cargo doc` *可能* 透過新增 CLI 旗標，
為一些常見用途提供捷徑。
例如，`--external-docs` 旗標可為所有來自 crates.io 儲存庫的 crate，
使用 [docs.rs] 新增基底 URL
（docs.rs 會自動為發布至 crates.io 的 crate 渲染文件）。

[docs.rs]: https://docs.rs/

#### 已知問題

自動連結到外部文件有以下已知取捨：

- 產生的 URL 可能不存在或已失效：
  - 並非所有 crate 的文件都能在不知道本地環境設定的情況下渲染，
    例如使用程序式巨集或建置腳本根據本地環境產生程式碼的 crate。
  - 並非所有 crate 的文件都能在未安裝第三方工具的情況下渲染。
- 產生的 URL 可能不具有預期的內容，原因如下：
  - 本地建置 crate 時使用的 Cargo 功能旗標，
    與建置給定 URL 文件時所用的不同。
  - 該 crate 包含平台特定的項目，
    而本地平台與渲染給定 URL 文件所使用的平台不同
    （請注意，docs.rs 會為多個平台渲染文件）。

## 替代方案
[alternatives]: #alternatives

- 以 URI scheme 為 Rust 路徑加前綴，例如 `rust:`
  （參見[路徑歧義][path-ambiguities]）。
- 以 URI scheme 為項目類型加前綴，例如 `struct:`、`enum:`、`trait:` 或 `fn:`。

- [javadoc] 和 [jsdoc]
  使用 `{@link java.awt.Panel}`
  或 `[link text]{@link namepathOrURL}`

[javadoc]: http://docs.oracle.com/javase/8/docs/technotes/tools/windows/javadoc.html
[jsdoc]: http://usejsdoc.org/tags-inline-link.html

- [@kennytm](https://github.com/kennytm)
  列出了其他語法替代方案，
  詳見[此處](https://github.com/rust-lang/rfcs/pull/1946#issuecomment-284718018)。


## 未解決的問題
[unresolved]: #unresolved-questions

- Rustdoc 是否能夠解析路徑？實作難度如何？
- 目前有討論將 Rustdoc 切換到不同的 Markdown 渲染器（[pulldown-cmark]）。
  它是否支援此功能？目前的渲染器是否支援？

[pulldown-cmark]: https://github.com/google/pulldown-cmark/
