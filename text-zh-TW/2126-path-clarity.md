> 本文為 [RFC 2126](https://rust-lang.github.io/rfcs/2126-path-clarity.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: TBD
- Start Date: 2017-08-24
- RFC PR: [rust-lang/rfcs#2126](https://github.com/rust-lang/rfcs/pull/2126)
- Rust Issue: [rust-lang/rust#44660](https://github.com/rust-lang/rust/issues/44660)

## 此 RFC 先前已通過，但其中一部分後來**撤回**

`crate` 可見性指定符已先前實作，但後來移除。
詳情請參閱 [摘要評論]。

[摘要評論]: https://github.com/rust-lang/rust/issues/53120#issuecomment-1124065083

## 摘要
[summary]: #summary

本 RFC 旨在釐清並簡化 Rust 模組與 crate 的路徑和可見性設計。最終的設計如下：

- 絕對路徑應以 crate 名稱開頭，其中關鍵字 `crate` 指的是當前 crate（其他形式會觸發 lint，詳見下文）
- `extern crate` 不再必要，且會觸發 lint（詳見下文）；依賴項在根目錄可取得，除非被遮蔽。
- `crate` 關鍵字也作為可見性修飾符，等同於目前的 `pub(crate)`。因此，對於實際上並未公開匯出的項目使用裸 `pub` 會觸發 lint，建議改用 `crate` 可見性。
- `foo.rs` 和 `foo/` 子目錄可以同時存在；在子目錄中放置子模組時，不再需要 `mod.rs`。

**這些變更不需要新版本（edition）**。新功能純屬新增。它們可以以 **allow-by-default** lint 的形式發布，隨著工具的完善以及更多程式碼主動完成切換，lint 可以逐步調整為 warn-by-default 和 deny-by-default。

*本 RFC 納入了 @withoutboats 和 @cramertj 撰寫的部分文字，兩人均參與了這個議題的長期討論。*

[new edition]: https://github.com/rust-lang/rfcs/pull/2052

## 動機
[motivation]: #motivation

今年 [路線圖][roadmap] 的主要主題之一是改善核心語言的學習曲線和人體工學（ergonomics）。這是基於大量回饋所得的結論——妨礙 Rust 被採用的最大障礙就是其學習曲線。

[roadmap]: https://github.com/rust-lang/rfcs/pull/1774

Rust 的模組系統長久以來對部分人而言是摩擦的來源。這裡有兩個相關的改進視角：可學習性和生產力：

- 模組並非 Rust 在 1.0 時試圖創新的地方，但它們仍然常被回報為學習 Rust 的主要絆腳石之一。我們應該解決這個問題。

- 即使對於資深的 Rustacean，模組系統也有一些不足之處，我們將在下方深入探討。理想情況下，我們可以在解決這些問題的同時，也讓模組更容易學習。

### 核心問題

本 RFC 並不試圖*全面*解決當前模組系統中已被提出的問題。重心在於以非侵入性解決方案應對高影響力的問題。

#### 定義（defining）與引入作用域（bringing into scope）

一個持續的困惑點是*定義一個項目*和*將一個項目引入作用域*之間的關係。首先，讓我們看看目前規則的現況：

- 當你在定義中引用項目（例如 `fn` 的簽名或主體），這些項目必須**在作用域內**（除非使用前綴 `::` 或 `super`）。

- 定義一個項目會將其名稱「掛載」到當前 crate 的模組階層中，使其可透過絕對路徑取得。

- 在一個模組中定義的所有項目也在整個模組中都在作用域內。這包括 `use` 陳述，它實際上*定義*（即掛載）了當前模組中的項目。

- 其他名稱透過函數參數或泛型等方式引入作用域。

這些規則具有美麗的一致性與簡潔性，使其令人欣賞。對於在模組中提供完整定義的項目（例如 `struct` 定義），它們也相當直觀。

困難往往出在 `extern crate` 和 `mod foo;` 這類「引入」其他 crate 或檔案的項目上。本 RFC 聚焦於前者，讓我們詳細探討。

當你在 crate 根目錄寫下 `extern crate futures` 時，根據上述規則會有兩個結果：

- 外部 crate `futures` 被「掛載」到根絕對路徑。
- 外部 crate `futures` 被引入頂層模組的作用域。

在 crate 根目錄撰寫程式碼時，你可以在 `use` 陳述*和*在引用項目時自由地使用 `futures` 來開始路徑：

```rust
extern crate futures;

use futures::Future;

fn my_poll() -> futures::Poll { ... }
```

這些結果很容易建立一個錯誤的心理模型——以為 `extern crate` *全域性地*將外部 crate 名稱加到任何路徑的起點——情況因為這半真半假而更糟。（這個混亂無疑受到許多其他語言中外部套件引用方式的影響，在那些語言中，絕對路徑*總是*以套件引用開頭。）這個錯誤的心理模型在 crate 根目錄可以正常運作，但一旦你嘗試在子模組中使用就會崩潰：

```rust
extern crate futures;

mod submodule {
    // 這仍然可以正常運作！
    use futures::Future;

    // 但突然這個就不行了...
    fn my_poll() -> futures::Poll { ... }
}
```

在子模組中加入 `use futures;` 陳述使 `fn` 宣告得以運作這件事幾乎讓情況更糟：它強化了「外部 crate 在根命名空間中定義名稱」的想法，但*有時*你需要寫 `use futures` 來引用它們……但不需要在 `use` 宣告中引用！這正是一些人對模組系統感到沮喪的時候，系統似乎在執行一些神秘而迂腐的區分。而這在 `std` 中尤為嚴重——根模組中有一個*隱式的* `extern crate`，使得 `fn make_vec() -> std::vec::Vec<u8>` 在 crate 根目錄運作正常，但在其他地方則需要 `use std`。

換句話說，雖然定義模組系統的*規則*簡單且一致，但其*後果*卻可能讓人感覺不一致、反直覺且神秘。

有人可能想說，我們可以透過更好的文件和編譯器診斷訊息來完全解決這些問題——我們當然應該改進它們！但對於正在試用 Rust 的人來說，已經有很多東西需要學習，而且模組系統有一種「擋路」的感覺，迫使你在回頭嘗試理解所有權和 Rust 其他方面之前停下來，嘗試理解它特定的一套規則。

本 RFC 改為微調外部 crate 和絕對路徑的處理方式，使得當你應用模組系統的一般規則時，你會得到一個感覺更一致、更直觀的結果，並且需要較少的前置說明。正如我們在下面所見，在實踐中這些變更也會改善對完全理解規則的使用者的清晰度和可讀性。

（我們將在指引章節末尾回顧這個例子，說明 RFC 如何提供幫助。）

#### 非本地推理

當前模組系統至少有兩種方式無法支援本地推理。這些問題影響新手和老手。

- **`use` 路徑指的是此 crate 還是外部 crate？** 在閱讀 `use` 陳述時，要知道匯入的來源，你需要在腦中記住外部 crate 的清單和/或當前 crate 的頂層模組清單。長久以來，慣例是將當前 crate 的匯入與外部匯入分組顯示。總的來說，這表明根命名空間存在一定程度的模糊性。

- **一個標記為 `pub` 的項目是否*真的*是公開的？** 今天相當常見的慣用法是有一個私有模組，其中包含僅供其父模組和兄弟模組使用的 `pub` 項目。這種慣用法部分來自於人體工學方面的考量；在這些內部項目上寫 `pub(super)` 或 `pub(crate)` 感覺比較繁重。但後果是，在閱讀程式碼時，可見性標記告訴你的資訊比你所希望的少，通常你必須沿著模組樹向上查找重新匯出（re-export），才能確切知道一個項目有多公開。

#### `mod.rs` 檔案

最後一個問題雖然不那麼重要，是在建立包含子模組的目錄時使用 `mod.rs` 檔案。這有幾個缺點：

- 從可學習性的角度來看，模組系統中的路徑與檔案系統並不*完全*直接對應，這是另一個小障礙，特別是使得 `mod foo;` 宣告需要額外的儀式（因為父模組必須移動到新目錄中）。更簡單的規則應該是：模組檔案的路徑就是 Rust 程式碼中的路徑，加上 `.rs` 副檔名。
- 從人體工學角度來看，人們往往會同時開啟許多 `mod.rs` 檔案，因此必須依賴編輯器的智慧來輕鬆在它們之間切換。同樣，這是一個小但不可忽視的痛點。
- 當重構程式碼以引入子模組時，必須使用 `mod.rs` 意味著你通常必須移動現有的檔案。又一個痛點。

`mod.rs` 的主要*好處*是父模組和其子模組的程式碼住得更近（不一定是好事！），以及它與 `lib.rs` 提供了一致的設計。

### 一些學習困難的證據

在 2016 年和 2017 年收集的調查資料中，可學習性和人體工學問題是使用或考慮使用 Rust 的人面臨的主要挑戰之一。雖然有其他功能比模組系統被提及的頻率更高（例如生命週期），但理想情況下，模組系統——它*並非*設計為新奇事物——根本不應該是學習上的問題！

以下是一些選取的引述（這些並非唯一提到模組系統的回覆）：

> 另外，模組系統令人困惑（我不是說它是錯的，只是直到你有足夠經驗之前都令人困惑）。

> 我的一個開始學習 Rust 的同事對模組系統感到非常困惑

> 你必須在主模組中匯入所有東西，但也必須在子模組中匯入，但如果只在子模組中匯入就無法運作。

> 我尤其覺得模組和 crate 的設計奇怪且冗長

> 修復模組系統

一位使用者表示，他們停止使用 Rust 的原因是模組系統「真的很不直觀」。2016 年調查中也存在類似資料。

類似的經歷可以在 Rust 論壇、StackOverflow 和類似的地方找到，其中一些已被整理到 [一個 gist][learning-modules] 中。

[learning-modules]: https://gist.github.com/aturon/2f10f19f084f39330cfe2ee028b2ea0c

上述問題代表了這些回饋中提出的問題的精煉子集。

## 指引層次說明
[guide-level-explanation]: #guide-level-explanation

### 我們如何教導它

以下章節概述了在本 RFC 完整實作後，教導模組系統的一種合理方式。

#### 使用外部依賴項

要新增外部依賴項，請在 `Cargo.toml` 的 `[dependencies]` 區塊中記錄它：

```toml
[dependencies]
serde = "1.0.0"
```

預設情況下，crate 對 `std`（標準函式庫）有自動依賴。

一旦新增了依賴項，你可以用 `use` 宣告將它或其匯出引入作用域：

```rust
use std; // 將 `std` 本身引入作用域
use std::vec::Vec;

use serde::Serialize;
```

注意這些 `use` 宣告都以 crate 名稱開頭。

一旦一個項目在作用域內，你就可以在定義中直接引用它：

```rust
// 這兩個都可以運作，因為我們將 `std` 和 `Vec` 引入了作用域：
fn make_vec() -> Vec<u8> { ... }
fn make_vec() -> std::vec::Vec<u8> { ... }

// 只有第一個可以運作，因為我們沒有將 `serde` 引入作用域：
impl Serialize for MyType { ... }
impl serde::Serialize for MyType { ... } // 名稱 `serde` 在這裡不在作用域內
```

你也可以通過寫**完全限定路徑**（以前綴 `::` 表示），在不將其引入作用域的情況下引用 crate 中的項目，如下所示：

```rust
impl ::serde::Serialize for MyType { ... }
```

所有 `use` 宣告都被解釋為完全限定路徑，使得前綴 `::` 對它們來說是可選的。

> **注意：這意味著你可以在*任何*模組中寫 `use serde::Serialize`，只要 `serde` 是外部依賴項！**

#### 向你的 crate 新增新檔案

Rust crate 有一個特定的入口點（通常稱為 `main.rs` 或 `lib.rs`），用於確定 crate 的結構。`src/` 中的其他檔案和目錄*不*會自動包含在 crate 中。相反，你使用 `mod` 宣告明確宣告*子模組*。

讓我們用一個例子來看看這是如何運作的。首先，我們可能設定如下的目錄結構：

```
src
├── cli
│   ├── parse.rs
│   └── usage.rs
├── cli.rs
├── main.rs
├── process
│   ├── read.rs
│   └── write.rs
└── process.rs
```

目的是讓 crate 有兩個頂層模組 `cli` 和 `process`，每個模組各包含兩個子模組。要將這些檔案轉換為子模組，我們使用 `mod` 宣告如下：

```rust
// src/main.rs
mod cli;
mod process;
```

```rust
// src/cli.rs
mod parse;
mod usage;
```

```rust
// src/process.rs
mod read;
mod write;
```

注意這些宣告如何遵循檔案系統的結構（除了入口點 `main.rs` 將其子模組作為兄弟檔案）。預設情況下，`mod` 宣告假設這種與檔案系統的直接對應關係；它們用於告訴 Rust 納入那些檔案，並設定結果模組的屬性（稍後我們會看到）。

#### 從 crate 的其他部分匯入項目

在 Rust 中，模組中定義的所有項目預設為*私有的*，這意味著它們只能由定義它們的模組（或其任何子模組）存取。如果你希望一個項目具有更大的可見性，可以使用*可見性修飾符*。其中最重要的兩個是：

- `crate`：使一個項目在當前 crate 的任何地方可見，但在其外部不可見。
- `pub`：使一個項目公開，即在任何地方都可見。

對於二進位 crate（沒有消費者），`crate` 和 `pub` 是等效的。

回到早先的例子，我們可以改寫為：

```rust
// src/main.rs
pub mod cli;
pub mod process;
```

```rust
// src/cli.rs
pub mod parse;
pub mod usage;
```

```rust
// src/cli/usage.rs
pub fn print_usage() { ... }
```

```rust
// src/process.rs
pub mod read;
pub mod write;
```

要引用你自己 crate 中的項目，你可以使用以下其中一個開頭的完全限定路徑：

- `crate`：從你的 crate 根目錄開始，例如 `crate::cli::usage::print_usage`
- `self`：從當前模組開始
- `super`：從當前模組的父模組開始

因此我們可以在 `main.rs` 中寫：

```rust
use crate::cli::usage;

fn main() {
    // ...
    usage::print_usage()
    // ...
}
```

一般而言，完全限定路徑總是以一個初始位置開頭：外部 crate 名稱，或 `crate`/`self`/`super`。

### 與今天系統比較的指引層次思考

讓我們重新審視其中一個動機範例。今天，你可能會寫：

```rust
extern crate futures;
fn my_poll() -> futures::Poll { ... }
```

然後當以下程式碼無法運作時感到困惑：

```rust
extern crate futures;
mod submodule {
    fn my_poll() -> futures::Poll { ... }
}
```

因為你被引導認為 `extern crate` 會在任何地方將名稱引入作用域。

在本 RFC 之後，你將不再寫 `extern crate futures`。你可能會嘗試只寫：

```rust
fn my_poll() -> futures::Poll { ... }
```

但編譯器會產生錯誤，說明 `futures` 不在作用域內；也許你是指外部依賴項，你可以透過寫 `use futures;` 將其引入作用域？所以你這樣做：

```rust
use futures;
fn my_poll() -> futures::Poll { ... }
```

現在，當你重構時，你更有可能理解 `use` 應該隨之而來：

```rust
mod submodule {
    use futures;
    fn my_poll() -> futures::Poll { ... }
}
```

加上你在 `use` 宣告中使用 `crate::` 的事實，這強烈強化了以下觀念：

- `use` 根據以識別 crate 為起點的路徑，將項目引入作用域
- 項目需要在作用域內才能引用它

## 參考層次說明
[reference-level-explanation]: #reference-level-explanation

首先，一些術語：*完全限定路徑*是以 `::` 開頭的路徑，`use` 中的*所有*路徑都隱式地這樣做。

本 RFC 中的實際變更是對當前模組系統相當小的調整；大部分複雜性來自於遷移計劃。

提議的遷移計劃擾動最小；**它不需要一個版本（edition）**。

### 基本變更

- 你可以在不位於 `mod.rs` 或等效檔案中的情況下寫 `mod bar;` 陳述；在這種情況下，子模組必須出現在與當前模組同名的子目錄中。因此，如果也有 `foo/bar.rs`，`foo.rs` 可以包含 `mod bar;`。
  - 不允許在檔案系統的同一位置同時擁有 `foo.rs` 和 `foo/mod.rs`。
  - 繼續允許使用 `mod.rs`，不進行任何棄用。預期 Clippy 等工具至少會推動專案內的樣式一致性，甚至最終在整個生態系統中推動一致性。

- 我們引入 `crate` 作為新的可見性指定符，是 `pub(crate)` 可見性的簡寫。

- 我們引入 `crate` 作為新的路徑元件，用以指定當前 crate 的根目錄。

- 在完全限定路徑 `::foo` 中，解析將首先嘗試解析為 `foo` 的頂層定義，否則回退到可用的外部 crate。

- Cargo 將提供一個新的 `alias` 鍵用於為依賴項設定別名，例如，希望使用 `rand` crate 但將其函式庫 crate 稱為 `random` 的使用者，現在可以寫 `rand = { version = "0.3", alias = "random" }`。

- 我們引入幾個 lint，所有 lint 最初都是 allow-by-default，但預期會隨著時間提高嚴格程度：

  - 一個針對不以以下任一開頭的完全限定路徑的 lint：外部 crate 名稱、`crate`、`super` 或 `self`。

  - 一個針對使用 `extern crate` 的 lint。

  - 一個針對在無法透過某個完全 `pub` 路徑到達的項目上使用裸 `pub` 的 lint。也就是說，裸 `pub` 應該真正意味著*公開*，而 `crate` 應用於 crate 層級的可見性。

### 解析完全限定路徑

在不使用 `extern crate` 的情況下引用外部 crate 的唯一方法是透過完全限定路徑。

當解析以名稱開頭（而不是 `crate`、`super` 或 `self`）的完全限定路徑時，我們經歷兩個階段的過程：

- 首先，嘗試將名稱解析為頂層模組中定義的項目。
  - 如果成功，發出棄用警告，說明應使用 `crate` 前綴。
- 否則，嘗試將名稱解析為外部 crate，與我們今天使用 `extern crate` 的方式完全相同。

特別是，不需要對編譯模型或 `rustc` 與 Cargo/周圍建置系統之間的介面做任何變更。

這種方法是為了向後相容性而設計的，但這意味著你不能有與外部 crate 同名的頂層模組。允許這種情況需要所有進入當前 crate 的完全限定路徑都以 `crate` 開頭，這只能在未來的版本（edition）中做到。我們可以且應該最終考慮做出這樣的變更，但這不是本 RFC 的要求。

[edition]: https://github.com/rust-lang/rfcs/pull/2052
[macros 2.0]: https://github.com/rust-lang/rfcs/blob/master/text/1561-macro-naming.md#importing-macros
[previous RFC]: https://github.com/rust-lang/rfcs/pull/2088

### 遷移體驗

我們將提供一個高保真的 `rustfix` 工具，對 crate 進行修改，使得本 RFC 中提出的 lint 不會觸發。特別是，該工具將引入 `crate::` 前綴、在適當情況下將 `pub` 降級為 `crate`，以及移除 `extern crate`。它必須是健全的（即保持程式碼的含義不變並使其繼續編譯），但可以不完整（即在執行後你可能仍會得到一些棄用警告）。

在我們考慮將任何 lint 更改為 warn-by-default 之前，此類工具應在非常高的覆蓋率下運作。

## 缺點
[drawbacks]: #drawbacks

最重要的缺點是，本 RFC 推動*最終*更改現有的大多數 Rust 程式碼。如果處理不當，存在重新引入 Rust 不穩定感的風險。然而，這種風險被幾個因素所緩解：

- 現有形式繼續無限期地運作。
- 我們將提供覆蓋率高的遷移工具。
- 對新形式的推動（以 lint 的形式）是漸進引入的，並且只有在強大的工具存在之後才引入。

從你的 crate 內部匯入變得更加冗長，因為它們需要前綴 `crate`。然而，如果允許 [`use` 中的嵌套][nesting in `use`]，這個缺點就會大大緩解。

[nesting in `use`]: https://github.com/rust-lang/rfcs/pull/2128

有人擔心引入並鼓勵使用 `crate` 作為可見性，與 RFC 的目標相反，可能會導致人們*增加*項目的可見性而非降低（從而增加模組間的耦合）。例如，如果一個項目需要暴露給表兄弟模組，Rust 使用者可能猶豫是否將其設為 `pub`，但認為 `crate` 足夠「安全」（而實際上需要重構）。雖然這確實是一種可能性，但它被其他一些文化和設計因素所抵消：Rust 的設計強烈鼓勵狹窄的存取權限（預設私有；預設不可變），這種取向在 Rust 社群中具有強烈的文化影響力。

在之前關於棄用 `extern crate` 的討論中，有人擔心對非 Cargo 工具的影響以及整體的明確性。本 RFC 通過利用完全限定路徑的新的、無歧義的性質，完全解決了這兩個問題。

將 crate 重命名移至外部對有依賴項的程序宏有影響：其客戶端必須包含這些依賴項而不重命名它們。

## 理由與替代方案
[alternatives]: #alternatives

鑒於動機中的詳細分析，這裡的核心理由應該是清楚的。設計的關鍵洞察是，通過使絕對路徑明確地表明它們從哪個 crate 取得，我們可以解決模組系統的許多困惑和痛點。

### 基於版本（edition）的遷移方案

我們可以通過利用版本（edition）而不是依靠解析中的回退來避免這種需要。在當前版本中，我們可以使 `crate::` 路徑可用，並開始警告*不*將其用於 crate 內部路徑，但我們不會對 `extern crate` 發出警告。在下一個版本中，我們將更改絕對路徑的解釋，使得在前一個版本中無警告的程式碼繼續編譯並具有相同的含義。

### 花費爭論的選擇

這個提案有幾個方面可以稍微不同地著色，而不會有根本性的變化。

- 與其使用 `crate::top_level_module`，我們可以考慮 `extern::serde` 或類似的形式，這將消除名稱解析中任何回退的需要。但這會帶來一些顯著的缺點。
  - 首先，讓路徑通常以 crate 名稱開頭，`crate` 指向當前 crate，提供了一個*非常簡單*且易於理解的路徑模型——這也是其他語言中常用的模型。
  - 其次，`crate` 的一個好處是它有助於減少在 `use` 中出現的路徑與其他地方的名稱引用之間的混亂。特別是，它提醒我們 `use` 路徑是絕對的。

- 與其使用 `crate` 作為可見性指定符，我們可以使用 `local` 之類的東西。（如果我們純粹將其用作可見性指定符，我們可以使其成為上下文關鍵字。）這可能更可取，因為 `local` 是形容詞且可以說更直觀。這是一個未解決的問題。

- 檢查實際上並不公開的 `pub` 項目的 lint 可以擴展到檢查*所有*可見性層級。RFC 堅持只檢查 `pub`，因為 `crate` 的人體工學使得從 `pub` 降至 `crate` 更為可行，這應該總是有效的。要求人們用例如 `pub(super)` 標注定義似乎不那麼可行，雖然這也許是 `pub(restricted)` 語法過於不人體工學或使用不足的徵兆。

### 模組相關的社群討論

過去幾個月，Rust 社群一直在調查模組系統的弱點、優點和潛在改進領域。討論範圍太廣，無法在此概述，所以我只呈現連結。

兩篇部落格文章作為討論的里程碑，闡述了支持改進模組系統的部分論點：

* [The Rust module system is too confusing][too-confusing] by @withoutboats
* [Revisiting Rust's modules][revisiting] by @aturon

[too-confusing]: https://withoutboats.github.io/blog/rust/2017/01/04/the-rust-module-system-is-too-confusing.html
[revisiting]: https://aturon.github.io/blog/2017/07/26/revisiting-rusts-modules/

此外，在 internals 論壇上有廣泛的討論：

- [Revisiting Rust's modules](https://internals.rust-lang.org/t/revisiting-rusts-modules/5628) - aturon，7 月 26 日
- [Revisiting Rust's modules, part 2](https://internals.rust-lang.org/t/revisiting-rust-s-modules-part-2/5700?u=carols10cents) - aturon，8 月 2 日
- [Revisiting Modules, take 3](https://internals.rust-lang.org/t/revisiting-modules-take-3/5715?u=carols10cents) - withoutboats，8 月 4 日
- [pre-RFC: inline mod](https://internals.rust-lang.org/t/pre-rfc-inline-mod/5716?u=carols10cents) - ahmedcharles，8 月 4 日
- [My Preferred Module System (a fusion of earlier proposals)](https://internals.rust-lang.org/t/my-preferred-module-system-a-fusion-of-earlier-proposals/5718?u=carols10cents) - phaylon，8 月 5 日
- [[Pre-RFC] Yet another take on modules](https://internals.rust-lang.org/t/pre-rfc-yet-another-take-on-modules/5717?u=carols10cents) - newpavlov，8 月 5 日
- [pre-RFC: from crate use item](https://internals.rust-lang.org/t/pre-rfc-from-crate-use-item/5719?u=carols10cents) - ahmedcharles，8 月 5 日
- [Decoupled Module Improvements](https://internals.rust-lang.org/t/decoupled-module-improvements/5724?u=carols10cents) - phaylon，8 月 6 日
- [Revisiting modules – `[other_crate]::path` syntax](https://internals.rust-lang.org/t/revisiting-modules-other-crate-path-syntax/5728) - le-jzr，8 月 7 日
- [Poll: Which other-crate-relative-path syntax do you prefer?](https://internals.rust-lang.org/t/poll-which-other-crate-relative-path-syntax-do-you-prefer/5744?u=carols10cents) - elahn，8 月 9 日

這些討論最終導致了[兩個](https://github.com/rust-lang/rfcs/pull/2108)[失敗的](https://github.com/rust-lang/rfcs/pull/2121) RFC。

這些較早的 RFC 目標是針對模組系統更全面的一套改進，特別是兩者都涉及在常見情況下消除 `mod` 宣告的需要。然而，關於這個方向的問題和未解決事項已經足夠多，以至於我們選擇將這些更雄心勃勃的想法拆分到一個單獨的*實驗性* RFC 中：

> 我們認識到這是一個主要的爭議點，因此目前暫時擱置試圖完成一個完整的 RFC；然而，我們相信這個想法有足夠的價值，值得在編譯器中進行實驗性實作，以收集更多資料，例如對工作流程的影響。我們仍然希望在實作期之前完成這件事，以便我們可以在實作期間進行探索。（澄清：實驗性 RFC 是為了批准登陸看起來有前景但需要更多經驗的不穩定功能；它們需要一個標準 RFC 才能被穩定化。）

## 未解決的問題
[unresolved]: #unresolved-questions

- 我們應該如何處理遷移？透過如提議的回退，還是透過版本（edition）？最好在有更多經驗後做出這個決定，例如在我們擁有一個可用的 `rustfix` 工具之後。
