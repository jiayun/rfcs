> 本文為 [RFC 1681](https://rust-lang.github.io/rfcs/1681-macros-1.1.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`rustc_macros`
- 開始日期：2016-07-14
- RFC PR：[rust-lang/rfcs#1681](https://github.com/rust-lang/rfcs/pull/1681)
- Rust Issue：[rust-lang/rust#35900](https://github.com/rust-lang/rust/issues/35900)

## 摘要
[summary]: #summary

從目前編譯器中的程序式巨集系統中擷取一小部分，剛好足以讓自訂 derive 等基本功能運作，以提供一個最終可穩定的 API。確保這些功能不會對編譯器造成維護負擔，但同時也不試圖提供足以構成「完美巨集系統」的所有功能。總體而言，這應被視為邁向正式「macros 2.0」的漸進步驟。

## 動機
[motivation]: #motivation

目前生態系統中的一些大型專案，如 [serde] 和 [diesel]，實際上需要使用 Rust 編譯器的 nightly 頻道。雖然大多數專案都有在 stable Rust 上運作的替代方案，但這些方案往往不夠方便，且伴隨著各自的缺點，而且從經驗來看，這些替代方案不足以將 nightly 使用者推向 stable。

[serde]: https://github.com/serde-rs/serde
[diesel]: http://diesel.rs/

然而，這些大型專案往往是 Rust 面對外部使用者的門面。眾所周知，快速序列化可以使用 serde 完成，但對其他人來說，這聽起來就像是「快速的 Rust 需要 nightly」。隨著時間推移，這種持續的想法會形成一種「要認真使用就需要 nightly」的文化，以及 Rust 還不是「正式可用」的普遍感受。

不過好消息是，這類需要 nightly Rust 的專案幾乎都是因為程序式巨集才需要 nightly。更好的是，完整的程序式巨集功能很少被需要，只需要自訂 derive！更棒的是，自訂 derive 通常不*需要*人們期望完整巨集系統應有的功能，例如衛生性和模組化，而一般的程序式巨集通常需要這些。因此，本 RFC 的目的是為這些 crate 提供一種在 stable Rust 上工作的方法，同時保有在 nightly 上才有的理想人體工學設計。

不幸的是，目前的程序式巨集在架構上也並非沒有缺陷。例如，它們使用晦澀的語法來定義和匯入，而且在衛生性方面表現不佳。為了解決這些問題，有許多 RFC 正在開發「macros 2.0」的方案：

* [名稱解析的變更](https://github.com/rust-lang/rfcs/pull/1560)
* [巨集命名與模組化](https://github.com/rust-lang/rfcs/pull/1561)
* [程序式巨集](https://github.com/rust-lang/rfcs/pull/1566)
* [Macros by example 2.0](https://github.com/rust-lang/rfcs/pull/1584)

然而，這些設計中有許多不僅需要大量的實作工作，還需要大量的穩定化工作。目前的理解是，這些改進的時間尺度以年計，而 nightly Rust 的問題是今天就存在的！

因此，本 RFC 的一個明確的非目標是在架構上改進目前的程序式巨集系統。今日程序式巨集的缺點將與本 RFC 中提出的方案相同。這裡的主要目標僅僅是將程序式巨集與編譯器之間暴露的介面面積最小化，以確保介面定義明確，且能在未來版本的編譯器中穩定地實作。

換句話說，我們目前有不穩定的 macros 1.0，我們的目標是在遙遠的未來實現穩定的 macros 2.0，但本 RFC 是在今天取得 macros 1.1 的折中方案！

## 詳細設計
[design]: #detailed-design

首先，在了解我們將如何暴露程序式巨集之前，讓我們先詳細看看它們今天是如何運作的。

### 目前的程序式巨集

目前的程序式巨集是透過 crate 根部的 `#![plugin(foo)]` 標註載入到 crate 中。這反過來會[透過與 `extern crate` 相同的 crate 載入機制][loader]尋找名為 `foo` 的 crate，但[有一個限制][host-restriction]：crate 的目標三元組必須與編譯器本身編譯時的目標相同。換句話說，如果你在 x86 上編譯到 ARM，巨集也必須為 x86 編譯。

[loader]: https://github.com/rust-lang/rust/blob/78d49bfac2bbcd48de522199212a1209f498e834/src/librustc_metadata/creader.rs#L480
[host-restriction]: https://github.com/rust-lang/rust/blob/78d49bfac2bbcd48de522199212a1209f498e834/src/librustc_metadata/creader.rs#L494

一旦找到 crate，它也必須是動態函式庫，當一切驗證完成後，編譯器會[用 `dlopen` 打開它][dlopen]（或等效操作）。載入後，編譯器會在動態函式庫中[尋找特殊符號][symbol]，然後使用巨集上下文呼叫它。

[dlopen]: https://github.com/rust-lang/rust/blob/78d49bfac2bbcd48de522199212a1209f498e834/src/librustc_plugin/load.rs#L124
[symbol]: https://github.com/rust-lang/rust/blob/78d49bfac2bbcd48de522199212a1209f498e834/src/librustc_plugin/load.rs#L136-L139

如我們所見，巨集像一般的 crate 一樣被編譯成動態函式庫。crate 中的一個函式被標記為 `#[plugin_registrar]`，它會連結到編譯器需要的這個「特殊符號」。當函式被使用巨集上下文呼叫時，它使用傳入的[外掛註冊表][registry]來註冊自訂巨集、屬性等。

[registry]: https://github.com/rust-lang/rust/blob/78d49bfac2bbcd48de522199212a1209f498e834/src/librustc_plugin/registry.rs#L30-L69

巨集註冊後，編譯器會繼續展開 crate 的正常流程。每當編譯器遇到這個巨集時，它會使用基本上一個 AST 來呼叫這個註冊，並在概念上取得一個不同的 AST 來拼接或替換。

### 目前的缺點

這個展開過程受到動機部分提到的許多缺點影響，例如缺乏衛生性、缺乏模組化，以及無法像通常匯入模組系統中的其他功能一樣匯入巨集。

此外，它基本上*不可能*被穩定化，因為與編譯器的介面就是......編譯器本身！我們顯然希望隨著時間對編譯器進行修改，所以這是不可接受的。要有一個穩定的介面，我們需要*大幅*縮減這個介面面積，使其成為一組精心策劃的已知穩定 API。

更為微妙的是，程序式巨集的技術 ABI 目前也暴露得相當淺薄。動態函式庫的實作細節，特別是編譯器和巨集都動態連結到 libsyntax 等函式庫的事實，是無法改變的。這排除了例如完全靜態連結的編譯器（例如為 `x86_64-unknown-linux-musl` 編譯的）。本 RFC 的另一個目標也是盡可能隱藏這些技術細節，讓編譯器可以靈活地改變其與巨集的介面方式。

### Macros 1.1

好的，有了程序式巨集今天的背景知識，讓我們來看看如何解決阻礙其穩定化的主要問題：

* 共享整個編譯器的 API
* 編譯器與巨集之間的凍結介面

#### `librustc_macro`

在 [RFC 1566](https://github.com/rust-lang/rfcs/pull/1566) 中提出並在[這篇部落格文章](http://ncameron.org/blog/libmacro/)中描述，發行版現在將附帶一個新的 `librustc_macro` crate 供巨集作者使用。這裡的意圖是，巨集*實際上*如何與編譯器通訊的所有細節完全包含在這一個 crate 中。與編譯器的穩定介面完全在這個 crate 中定義，我們可以根據需要讓它變大或變小。此外，像標準函式庫一樣，它可以包含不穩定的 API 來隨時間測試新功能。

`librustc_macro` 的初始實作被提議為*極其*精簡：

```rust
#![crate_name = "macro"]

pub struct TokenStream {
    // ...
}

#[derive(Debug)]
pub struct LexError {
    // ...
}

impl FromStr for TokenStream {
    type Err = LexError;

    fn from_str(s: &str) -> Result<TokenStream, LexError> {
        // ...
    }
}

impl fmt::Display for TokenStream {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        // ...
    }
}
```

也就是說，只會暴露少數幾個型別，而 `TokenStream` 只能與 `String` 互相轉換。最終 `TokenStream` 型別將更接近[編譯器本身中的][compiler-tokenstream] token stream，並且也將提供更細緻的操作。

[compiler-tokenstream]: https://github.com/rust-lang/rust/blob/master/src/libsyntax/tokenstream.rs#L323-L338

#### 定義巨集

編譯器將新增一種 crate 型別 `rustc-macro`（下文描述），表示一個被編譯為程序式巨集的 crate。這種 crate 型別中不會有「註冊器」函式（像今天那樣），而是有若干函式作為 token stream 轉換器來實作巨集功能。

一個巨集 crate 可能看起來像這樣：

```rust
#![crate_type = "rustc-macro"]
#![crate_name = "double"]

extern crate rustc_macro;

use rustc_macro::TokenStream;

#[rustc_macro_derive(Double)]
pub fn double(input: TokenStream) -> TokenStream {
    let source = input.to_string();

    // Parse `source` for struct/enum declaration, and then build up some new
    // source code representing a number of items in the implementation of
    // the `Double` trait for the struct/enum in question.
    let source = derive_double(&source);

    // Parse this back to a token stream and return it
    source.parse().unwrap()
}
```

這個新的 `rustc_macro_derive` 屬性將允許在 `rustc-macro` crate 內使用，但在其他 crate 型別中禁止使用。它定義了一個新的 `#[derive]` 模式，可以在 crate 中使用。這裡的輸入是 `#[derive]` 所附加的整個 struct，包含所有屬性。輸出**預期包含 `struct`/`enum` 本身**以及任意數量的項目，這些項目將在上下文中「放置在」初始宣告的旁邊。

同樣，這裡沒有衛生性。更具體地說，`TokenStream::from_str` 方法將使用與 derive 屬性本身相同的展開上下文，而不是 derive 函式的定義點。`from_source` 回傳的 `TokenStream` 結構的所有 span 資訊都將指向原始的 `#[derive]` 標註。這意味著，如果 struct 定義上放置了自訂 derive 屬性，與 struct 定義相關的錯誤訊息會*變差*，因為整個 struct 的 span 會被摺疊到 `#[derive]` 標註中。不過最終，`TokenStream` 型別上會有更多穩定的 span 資訊，所以這只是暫時的限制。

`rustc_macro_derive` 屬性需要以下簽名（類似於 [macros 2.0][mac20sig]）：

[mac20sig]: http://ncameron.org/blog/libmacro/#tokenisingandquasiquoting

```rust
fn(TokenStream) -> TokenStream
```

如果巨集無法處理輸入的 token stream，目前預期它會 panic，但最終它將呼叫 `rustc_macro` 中的方法來提供更結構化的錯誤。編譯器會包裝 panic 訊息並適當地顯示給使用者。然而最終，`librustc_macro` 將提供更有趣的方法來向使用者發送錯誤訊號。

使用者自訂的 `#[derive]` 模式的客製化仍然可以透過自訂屬性完成，但 `rustc_macro_derive` 的實作在將它們交回編譯器時需要移除這些屬性。編譯器預設仍會對未知屬性進行閘控。

#### `rustc-macro` crate

與 rlib 和 dylib crate 型別類似，`rustc-macro` crate 型別旨在作為中間產物。它*實際上*產生什麼並未規定，但如果提供了 `-L` 路徑，編譯器將能辨識輸出成品為巨集，並可為程式載入它。

最初，如果一個 crate 以 `rustc-macro` crate 型別（可能還有其他型別）編譯，它將禁止匯出 crate 中除了標記為 `#[rustc_macro_derive]` 的函式以外的任何項目，且這些函式也必須放置在 crate 根部。最後，每當任何編譯的 crate 型別為 `rustc-macro` 時，編譯器將自動設定 `cfg(rustc_macro)` 標註。

雖然這些屬性可能看起來有點奇怪，但它們旨在允許在 macros 2.0 中實作若干向前相容的擴展：

* 巨集最終希望能從 crate 匯入（例如 `use foo::bar!`），限制 `#[derive]` 可以定義的位置可以減少潛在衝突的介面面積。
* 巨集 crate 最終希望被編譯為在執行時和編譯時都可用。也就是說，一個 `extern crate foo` 標註可能會同時載入一個 `rustc-macro` crate 和一個要連結的 crate（如果兩者都可用的話）。目前僅限制公開匯出為自訂 derive 標註應該能提供最大的靈活性。

#### 使用程序式巨集

使用程序式巨集將與今天的 `extern crate` 系統非常相似，例如：

```rust
#[macro_use]
extern crate double;

#[derive(Double)]
pub struct Foo;

fn main() {
    // ...
}
```

也就是說，`extern crate` 指令現在也將增強為除了尋找編譯為 `dylib` 和 `rlib` 的 crate 外，還會尋找編譯為 `rustc-macro` 的 crate。目前這將暫時限制為只能找到 `rustc-macro` crate *或*為目標編譯的 rlib/dylib 對，但此限制未來可能會解除。

從 `rustc-macro` crate 載入的自訂 derive 標註目前都會放入同一個全域命名空間。任何衝突（遮蔽）都會導致編譯器產生錯誤，必須透過只載入其中一個 `rustc-macro` crate 來解決（最終這將透過 macros 2.0 中更有原則的 `use` 系統來解決）。

#### 初始實作細節

本節列出了 macros 1.1 初始實作細節的樣貌，但這些都不會被規定為與編譯器的穩定介面。這些確切的細節可能會隨著編譯器需求的變化而改變，甚至在不同平台之間這些細節可能也會有微妙的差異。

編譯器本質上會將 `rustc-macro` crate 視為 `--crate-type dylib -C prefer-dynamic`。也就是說，與今天的編譯方式相同。這特別意味著這些巨集將動態連結到與編譯器本身相同的標準函式庫，因此共享全域配置器等資源。

`librustc_macro` crate 將編譯為 rlib，且每個巨集中都會包含其靜態副本。這個 crate 將提供一個編譯器已知的符號，可以被動態載入。編譯器將以今天相同的方式 `dlopen` 巨集 crate，在 `librustc_macro` 中找到這個符號，並呼叫它。

`rustc_macro_derive` 屬性將被編碼到 crate 的中繼資料中，編譯器將發現所有這些函式，載入它們的函式指標，並將它們傳遞給 `librustc_macro` 進入點。這提供了向編譯器註冊所有各種展開機制的機會。

`TokenStream` 的實際底層表示基本上與今天編譯器中的相同。（這裡的細節故意有點少，不需要太深入*太多*細節。）

#### 初始 Cargo 整合

與今天的外掛一樣，Cargo 需要了解哪些 crate 是 `rustc-macro` crate、哪些不是。Cargo 還需要了解這一點以正確安排編譯順序，並確保 `rustc-macro` crate 為主機平台編譯。為此，Cargo 將理解 `[lib]` 區段中的新屬性：

```toml
[lib]
rustc-macro = true
```

此標註表示正在編譯的 crate 應在目前的編譯中為主機平台編譯為 `rustc-macro` crate 型別。

最終 Cargo 也可能增加支援，理解 `rustc-macro` crate 應被編譯兩次——一次為主機，一次為目標——但這旨在作為對 Cargo 的向後相容擴展。

### 需穩定化的部分

最終本 RFC 旨在被考慮穩定化（當然是在 nightly 上實作並驗證之後）。將變為穩定的部分摘要如下：

* `rustc_macro` crate，以及其中的一小組 API（上方的骨架）
* `rustc-macro` crate 型別，加上其目前的限制
* `#[rustc_macro_derive]` 屬性
* `#![rustc_macro_derive]` 函式的簽名
* 語義上能夠將編譯為 `rustc-macro` 的巨集 crate 載入到編譯器中，要求該 crate 由完全相同的編譯器編譯。
* 載入自訂 derive 標註的語義行為，即它們都被加入到同一個全域命名空間中，衝突時報錯。此外，目前的定義沒有衛生性。
* Cargo 中的 `rustc-macro = true` 屬性

#### Macros 1.1 實務應用

好的，要消化的東西很多！讓我們來看看這一切在實務中會是什麼樣子，以 serde 的 `#[derive(Serialize)]` 作為案例研究。

首先，serde 將提供一個 crate，我們稱之為 `serde_macros`。`Cargo.toml` 看起來會像這樣：

```toml
[package]
name = "serde-macros"
# ...

[lib]
rustc-macro = true

[dependencies]
syntex_syntax = "0.38.0"
```

內容看起來會類似於：

```rust
extern crate rustc_macro;
extern crate syntex_syntax;

use rustc_macro::TokenStream;

#[rustc_macro_derive(Serialize)]
pub fn derive_serialize(input: TokenStream) -> TokenStream {
    let input = input.to_string();

    // use syntex_syntax from crates.io to parse `input` into an AST

    // use this AST to generate an impl of the `Serialize` trait for the type in
    // question

    // convert that impl to a string

    // parse back into a token stream
    return impl_source.parse().unwrap()
}
```

接下來，其他 crate 會如此依賴它：

```toml
[dependencies]
serde = "0.9"
serde-macros = "0.9"
```

最後如此使用：

```rust
extern crate serde;
#[macro_use]
extern crate serde_macros;

#[derive(Serialize)]
pub struct Foo {
    a: usize,
    #[serde(rename = "foo")]
    b: String,
}
```

## 缺點
[drawbacks]: #drawbacks

* 這不是一個在真空中會被考慮穩定化的介面，目前的巨集系統在架構上如何融入編譯器方面存在許多已知的缺點。此外，目前正在進行解決所有這些問題的 macros 2.0 工作。

  然而如前所述，macros 2.0 的穩定版本目前還很遙遠，而對自訂 derive 等功能的需求是今天就很真實的。本 RFC 的理由是，這些缺點是將生態系統中很大一部分從 nightly Rust 遷移到 stable Rust 的可接受折衷。

* 這個實作可能比目前的程序式巨集效能更低。透過字串來回轉換並不總是快速的操作，尤其是對於較大的展開。然而，字串是一個很小的實作細節，很容易看到它可以永遠保持穩定。此外，計劃在未來擴展 `TokenStream` API，以允許更細緻的轉換而無需透過字串來回轉換。

* 使用者仍然會有比今天的 nightly 巨集更差的體驗，特別是在編譯時間方面。`syntex_syntax` crate 需要相當多秒才能編譯，而任何使用 serde 的 crate 都需要它。不過為了彌補這一點，`syntex_syntax` 可以被*大幅*精簡，因為它基本上只需要解析 struct 宣告。可能還有許多其他各種編譯時間優化可以應用以確保它快速編譯。

* 外掛作者需要非常小心他們產生的程式碼，因為使用字串會失去今天 Rust 巨集中許多的表達力。例如：

  ```rust
  macro_rules! foo {
      ($x:expr) => {
          #[derive(Serialize)]
          enum Foo { Bar = $x, Baz = $x * 2 }
      }
  }
  foo!(1 + 1);
  ```

  外掛作者必須確保這不會被天真地解讀為 `Baz = 1 + 1 * 2`，因為這會導致不正確的結果。編譯器在產生字串化原始碼時也需要小心地為這樣的 token stream 加上括號。

* 由於目前將函式庫和巨集 crate 分開支援（例如 `serde` 和 `serde_macros`），兩者之間可能存在版本偏差，使得難以確保你使用的兩個版本彼此相容。如果 `serde` 本身可以定義或重新匯出巨集，這個問題就能解決，但不幸的是，這可能需要朝「macros 2.0」邁出更大的一步，且會大幅增加本 RFC 的規模。

* 轉換為字串再轉回會遺失 span 資訊，這可能導致錯誤訊息品質下降。例如，目前我們可以在衍生與某個欄位相關的程式碼時，努力使用該欄位的 span，但在更豐富的介面可用之前，這種精確度將無法實現。

## 替代方案
[alternatives]: #alternatives

* 等待 macros 2.0，但這很可能意味著以年為單位推遲穩定的自訂 derive 體驗，代價很高。

* 不新增 `rustc_macro` 作為新 crate，而是規定 `#[rustc_macro_derive]` 具有穩定 ABI 友好的簽名。然而，這沒有考慮到最終計劃引入 `rustc_macro` crate，且撰寫起來困難得多。稍微更靈活地決定如何執行的邊際收益可能不值得。

* 在 macros 2.0 世界中定義巨集的語法可能不同（例如 `pub macro foo` 對比屬性），也就是說它可能不會涉及像 `#[rustc_macro_derive]` 這樣的函式屬性。這個過渡系統也可以使用這種語法，但目前還不清楚我們是否有足夠具體的想法可以在今天實作。

* `TokenStream` 狀態背後可能有某種備份儲存，例如字串實習器，而在上述 API 中，這個狀態很可能透過 thread-local-storage 傳遞，以避免到處傳遞 `&mut Context` 這樣的參數。替代方案是顯式傳遞此參數，但這可能妨礙 `fmt::Display` 和 `FromStr` 等 trait 的實作。此外，傳遞額外的參數隨著時間可能會變得笨重。

* 除了允許定義自訂 derive 形式外，也可以允許定義自訂程序式巨集。它們同樣是 token stream 到 token stream 的轉換器，所以本 RFC 中的介面可能也適用。然而，這個新增會為本 RFC 和 macro 1.1 系統增加更多的介面面積，這從長遠來看可能不是必要的。目前的理解是，*只有*自訂 derive 就足以讓 serde 和 diesel 等 crate 遷移到 stable Rust。

* 與其讓 `rustc-macro` crate 附加到 `#[derive]` 模式的全域命名空間，我們至少可以要求類似 `#[derive(serde_macros::Deserialize)]` 的語法。然而不幸的是，這仍然與名稱解析最終實際上會是什麼樣子脫節，也偏離了你可能真正想要的，例如 `#[derive(serde::Deserialize)]`。

## 未解決問題
[unresolved]: #unresolved-questions

* 巨集與編譯器之間的介面是否真的足夠通用，以便有朝一日能以不同方式實作？

* macros 1.1 的意圖是在精神和實作上*盡可能接近* macros 2.0，只是不穩定化大量的功能。在這個意義上，意圖是在有了穩定的 macros 1.1 之後，我們可以向後相容地疊加功能以達到 macros 2.0。但目前，本 RFC 提出的內容與我們期望的目標之間的差距非常小，我們能否真正將其縮小到零？

* 最終巨集 crate 將希望在編譯時和執行時都被載入，這意味著 Cargo 需要理解將這些 crate 編譯兩次——一次作為 `rustc-macro`，一次作為 rlib。Cargo 是否有足夠的資訊來做到這一點？這裡需要的擴展是否向後相容？

* 對於外掛的執行環境將提供什麼樣的保證？它們是否被沙箱化？它們是否在同一個行程中執行？

* 這個函式庫的名稱應該是 `rustc_macros` 嗎？`rustc_` 前綴通常意味著「私有的」。其他替代方案包括 `macro`（使其成為上下文關鍵字）、`macros`、`proc_macro`。

* 是否應該在 API 中傳遞 `Context` 或類似風格的參數？目前它們在某種程度上隱含地要求透過 thread-local-storage 傳遞一個。

* 這裡的 API 是否應該加上命名空間，也許用 `_1_1` 後綴？

* 我們能在多大程度上透過啟發式方法保留 span 資訊？我們是否應該採用略有不同的 API，例如基於串接的 API，以允許保留 span？
