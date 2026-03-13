> 本文為 [RFC 1238](https://rust-lang.github.io/rfcs/1238-nonparametric-dropck.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：dropck_parametricity
- 開始日期：2015-08-05
- RFC PR：[rust-lang/rfcs#1238](https://github.com/rust-lang/rfcs/pull/1238)/
- Rust Issue：[rust-lang/rust#28498](https://github.com/rust-lang/rust/issues/28498)

## 摘要

以兩種方式修訂 Rust 靜態分析中的 Drop Check（`dropck`）部分。在本 RFC 的脈絡中，這些修訂分別命名為 `cannot-assume-parametricity` 和 `unguarded-escape-hatch`。

  1. `cannot-assume-parametricity`（CAP）：讓 `dropck` 分析停止依賴型別參數的參數性（parametricity）。

  2. `unguarded-escape-hatch`（UGEH）：新增一個屬性（名稱以 "unsafe" 開頭），函式庫設計者可以將其附加到 `drop` 實作上，以允許解構子（不安全地）繞過 `dropck` 的限制。

## 動機

### 背景：`dropck` 中的參數性

[Sound Generic Drop][] 的 Drop Check 規則（`dropck`）依賴於一種推理過程，該過程需要推斷多型函式（例如 `fn foo<T>`）的行為不依賴於其*無界*型別參數（例如 `fn foo<T>` 中的 `T`）的具體型別實例化，至少不超出這些型別參數的解構子（如果有的話）的行為。

[Sound Generic Drop]: https://github.com/rust-lang/rfcs/blob/master/text/0769-sound-generic-drop.md

此屬性是學術界稱為*參數性*（Parametricity）的一種（弱化的）形式。
（參見 [Reynolds, IFIP 1983][Rey83]、[Wadler, FPCA 1989][Wad89]。）

 * 參數性，在此脈絡中，基本上是說編譯器可以在不考慮型別參數 `T` 被實例化為哪些特定具體型別的情況下，推理 `foo` 的本體（以及 `foo` 呼叫的子程式）。`foo` 對 `t: T` 所能做的事情只有：

   1. 將 `t` 移動到另一個期望接收 `T` 的擁有者，或

   2. drop `t`，執行其解構子並釋放相關資源。

 * 例如，這允許編譯器推斷即使 `T` 被實例化為像 `&Vec<u32>` 這樣的具體型別，`foo` 的本體實際上也無法從向量中讀取任何 `u32` 資料。更多細節可在 [Sound Generic Drop][] RFC 中找到。

### 「犯了錯誤」

[Drop Check 分析][Sound Generic Drop]（`dropck`）中基於參數性的推理很巧妙，但脆弱且未經證明。

 * 關於其脆弱性，已經[發現了 bug][parametricity-insufficient]；特別是，參數性是 `dropck` 做出推斷的必要但*非充分*條件。

 * 關於其未經證明的本質，`dropck` 違反了 Rust 設計中的一個啟發式原則：除非想法已在其他地方被證明有效，否則不納入。

[parametricity-insufficient]: https://github.com/rust-lang/rust/issues/26656

僅這些問題就可能提供足夠的動機，在短期內收緊 `dropck` 的規則，在穩定發行通道中採用更保守的規則，同時允許在開發夜間發行通道中以受功能閘門控制的更積極規則進行實驗。

然而，還有一個具體的原因讓我們想要盡快收緊 `dropck` 分析。

### impl 特化本質上是非參數性的

Drop Check 規則中的參數性要求過度限制了未來語言變更的設計空間。

特別是，[impl specialization][] RFC 描述了一種語言變更，它將允許多型函式 `f` 的呼叫僅根據 `T` 的具體型別就進入不同的程式碼序列，*即使* `T` 在 `f` 的宣告中沒有任何 trait 界限。

[impl specialization]: https://github.com/rust-lang/rfcs/pull/1210

## 詳細設計

以兩種方式修訂 Rust 靜態分析中的 Drop Check（`dropck`）部分。在本 RFC 的脈絡中，這些修訂分別命名為 `cannot-assume-parametricity`（CAP）和 `unguarded-escape-hatch`（UGEH）。

儘管這些修訂有不同的名稱，但它們都屬於功能閘門 `dropck_parametricity`。（但請注意這可能與 CAP 無關；參見 [CAP 穩定化細節][CAP stabilization details]。）

### cannot-assume-parametricity

CAP 的核心是：讓 `dropck` 分析停止依賴型別參數的參數性。

#### Drop-Check 規則的變更

Drop-Check 規則（無論是原始形式還是此處修訂的形式）規定了生命週期 `'a` 何時必須嚴格超過某個值 `v` 的存活期，其中 `v` 擁有型別為 `D` 的資料；該規則給出了兩種 `'a` 必須嚴格超過 `v` 的作用域的情況。

 * 第一種情況（`D` 直接在 `'a` 上被實例化）在本 RFC 中保持不變。

 * 第二種情況（`D` 具有某個帶有 trait 提供方法的型別參數，即可以在 `Drop` 中被呼叫的方法）在本 RFC 中被擴展為簡單地表述為「`D` 具有某個型別參數」。

也就是說，在本 RFC 的變更下，型別參數是否具有 trait 界限與 Drop-Check 規則無關。原因是任何型別參數，無論是否具有 trait 界限，都可能最終參與 [impl specialization][]，因此可能暴露一個原本不可見的參考 `&'a AlreadyDroppedData`。

`cannot-assume-parametricity` 是一個破壞性變更，因為語言將開始假設像 `struct Parametri<C>` 這樣的資料型別定義的解構子可能會讀取其 `C` 參數中持有的資料，即使 `fn drop` 先前看似對 `C` 具有參數性。這將導致 `rustc` 拒絕先前接受的程式碼（以下是一些[繼續運作][examples-continue-to-work]的範例和一些[開始被拒絕][examples-start-reject]的範例）。

#### CAP 穩定化細節
[CAP stabilization details]: #cap-穩定化細節

`cannot-assume-parametricity` 將被納入 beta 和穩定的 Rust 通道，以確保在野外穩定通道上的解構子程式碼盡快停止依賴參數性。這將使像 [impl specialization][] 這樣的新語言功能成為可能。

 * 目前尚不清楚 CAP 是否可行地包含一個警告週期。

 * 目前，本 RFC 提議移除 Drop-Check 中嘗試證明 `impl<T> Drop` 對 `T` 具有參數性的部分。這意味著不會有更多的警告週期；`dropck` 將直接開始拒絕更多程式碼。將沒有辦法選擇回到舊的 `dropck` 規則。

 * （然而，在實作此變更的過程中，我們應該再次確認警告週期是否確實可行。）

### unguarded-escape-hatch

`unguarded-escape-hatch`（UGEH）的核心是：為標準函式庫中 Drop Check 過於嚴格的情況提供一個新的、不安全（且不穩定）的基於屬性的逃脫機制。

#### 為什麼我們需要逃脫機制

原始 Drop-Check 規則中參數性特殊情況的原始動機來自一個觀察：像 `TypedArena<T>` 或 `Vec<T>` 這樣的集合型別經常被用來包含想要互相參考的值。

一個範例是像 `struct Concrete<'a>(u32, Cell<Option<&'a Concrete<'a>>>);` 這樣的元素型別，然後是 `TypedArena<Concrete>` 或 `Vec<Concrete>` 的實例化。這種模式已在 `rustc` 中使用，例如將連結結構的元素儲存在 arena 中。

在沒有參數性特殊情況的情況下，`TypedArena<T>` 或 `Vec<T>` 上解構子的存在導致 Drop-Check 分析得出結論：這些解構子可能假設性地讀取 `T` 中持有的參考——迫使 `dropck` 拒絕這些解構子。

（注意 `Concrete` 本身沒有解構子；如果有的話，`dropck`，無論是原始表述還是在本 RFC 的變更下，*都會*強制任何實例的 `'a` 參數嚴格超過實例值的存活期，從而排除同一 `TypedArena` 或 `Vec` 中的交叉參考。）

當然，本 RFC 的重點在於使用參數性作為逃脫機制似乎不夠充分。但我們仍然需要*某種*逃脫機制。

#### 新的逃脫機制：不安全屬性

這引出了 RFC 的第二個組成部分，`unguarded-escape-hatch`（UGEH）：新增一個屬性（名稱以 "unsafe" 開頭），函式庫設計者可以將其附加到 `drop` 實作上，以允許解構子（不安全地）繞過 `dropck` 的限制。

本 RFC 提議屬性名稱為 `unsafe_destructor_blind_to_params`。此名稱是特意選擇得又長又醜的；更多討論參見 [UGEH 穩定化細節][UGEH stabilization details]。

與我們過去擁有的 `unsafe_destructor` 屬性非常類似，此屬性依賴程式設計師確保解構子實際上不能被不健全地使用。它陳述了一個（未經證明的）假設：`drop` 的給定實作（以及此 `drop` 可能間接呼叫的所有函式）將永遠不會讀取或修改任何型別參數的值，除了 drop 該值或將該值從一個位置移動到另一個位置這些瑣碎操作。

 * （特別是，它絕對不能解參考此類值中的任何 `&` 參考，儘管本 RFC 採用了稍微更強的要求，以鼓勵該屬性僅用於參數化集合型別的有限情況，在這種情況下，除了移動或 drop 值之外不需要做任何事情。）

上述假設必須成立，不論 [impl specialization][] 對所有函式呼叫的解析有什麼影響。

#### UGEH 穩定化細節
[UGEH stabilization details]: #ugeh-穩定化細節

提議的屬性只是一個*短期*補丁，用於解決兩個理想功能（即 [impl specialization][] 和 [`dropck`][Sound Generic Drop]）組合所暴露的 bug。

特別是，在解構子中的控制流可以到達可能對型別參數 `T` 進行特化的函式的情況下使用該屬性，可能會使系統暴露於 use-after-free 場景或其他不健全的情況。這對程式設計師來說可能不是一件容易證明的事情。

 * 短期策略：本 RFC 的工作假設是，標準函式庫開發者將在解構子*確實*對所有型別參數具有參數性的情況下使用提議的屬性，即使編譯器目前無法證明這一點。

   新屬性將像功能閘門下的任何其他新功能一樣，被限制在非穩定通道中。

 * 長期策略：本 RFC 不對包含逃脫機制的長期策略做任何正式保證。特別是，本 RFC *不*提議穩定化提議的屬性。

   未來的語言變更可能允許我們直接表達必要的參數性屬性。更多討論參見[繼續支援參數性][continue supporting parametricity]替代方案。

   建議的屬性名稱（上述的 `unsafe_destructor_blind_to_params`）是故意選擇得又長又醜的，以阻止它在未來被穩定化，除非至少經過一些重大的討論。（同樣，縮寫 "UGEH" 的可能發音 "ugh" 也是經過選擇的，再次提醒我們*不想*長期採用這種方法。）


### RFC 下的程式碼變更範例

本節展示一些程式碼範例，從今天能運作且明天必須繼續運作的程式碼開始，然後展示一個將開始被拒絕的程式碼範例，最後以 UGEH 屬性的範例結束。

#### 必須繼續運作的程式碼範例
[examples-continue-to-work]: #必須繼續運作的程式碼範例

以下是今天能運作且未來必須繼續運作的程式碼：

```rust
use std::cell::Cell;

struct Concrete<'a>(u32, Cell<Option<&'a Concrete<'a>>>);

fn main() {
    let mut data = Vec::new();
    data.push(Concrete(0, Cell::new(None)));
    data.push(Concrete(0, Cell::new(None)));

    data[0].1.set(Some(&data[1]));
    data[1].1.set(Some(&data[0]));
}
```

在上面的程式碼中，我們建立了一個向量，將 `Concrete` 元素推入其中，然後透過每個具體元素中 cell 所持有的可選參考將這些具體元素連結在一起。

我們甚至可以將向量包裝在一個持有它的 struct 中。這也必須繼續運作（在本 RFC 下確實如此）；這種結構組合是 Rust 程式碼中的常見慣用法。

```rust
use std::cell::Cell;

struct Concrete<'a>(u32, Cell<Option<&'a Concrete<'a>>>);

struct Foo<T> { data: Vec<T> }

fn main() {
    let mut foo = Foo {  data: Vec::new() };
    foo.data.push(Concrete(0, Cell::new(None)));
    foo.data.push(Concrete(0, Cell::new(None)));

    foo.data[0].1.set(Some(&foo.data[1]));
    foo.data[1].1.set(Some(&foo.data[0]));
}
```

#### 將開始被拒絕的程式碼範例
[examples-start-reject]: #將開始被拒絕的程式碼範例

本 RFC 注入的主要變更如下：由於 `cannot-assume-parametricity`，嘗試為上述 `struct Foo` 新增解構子將導致上面的程式碼被拒絕，因為我們將假設 `Foo` 的解構子可能會呼叫具體元素上的方法來解參考它們的連結。

因此，此程式碼將被拒絕：

```rust
use std::cell::Cell;

struct Concrete<'a>(u32, Cell<Option<&'a Concrete<'a>>>);

struct Foo<T> { data: Vec<T> }

// This is the new `impl Drop`
impl<T> Drop for Foo<T> {
    fn drop(&mut self) { }
}

fn main() {
    let mut foo = Foo {  data: Vec::new() };
    foo.data.push(Concrete(0, Cell::new(None)));
    foo.data.push(Concrete(0, Cell::new(None)));

    foo.data[0].1.set(Some(&foo.data[1]));
    foo.data[1].1.set(Some(&foo.data[0]));
}
```

注意：根據初步的 crater 執行結果，將解構子與此類循環結構混合使用似乎相當罕見，以至於 `crates.io` 上*沒有* crate 在新規則下回歸：在變更之前能編譯的所有內容在變更之後仍然能編譯。

#### unguarded-escape-hatch 範例
[examples-escape-hatch]: #unguarded-escape-hatch-範例

如果 `Foo` 的開發者可以存取受功能閘門控制的逃脫機制，並願意斷言 `Foo` 的解構子不會對資料中的連結做任何事情，那麼開發者可以透過新增對應的屬性來繞過上述程式碼被拒絕的問題。

```rust
#![feature(dropck_parametricity)]
use std::cell::Cell;

struct Concrete<'a>(u32, Cell<Option<&'a Concrete<'a>>>);

struct Foo<T> { data: Vec<T> }

impl<T> Drop for Foo<T> {
    #[unsafe_destructor_blind_to_params] // This is the UGEH attribute
    fn drop(&mut self) { }
}

fn main() {
    let mut foo = Foo {  data: Vec::new() };
    foo.data.push(Concrete(0, Cell::new(None)));
    foo.data.push(Concrete(0, Cell::new(None)));

    foo.data[0].1.set(Some(&foo.data[1]));
    foo.data[1].1.set(Some(&foo.data[0]));
}
```

## 缺點

正如本 RFC 的語氣所明示的，`unguarded-escape-hatch` 顯然是一個 hack。它是微妙且不安全的，就像 `unsafe_destructor` 過去一樣（而且在很大程度上，[Sound Generic Drop][] 的全部目的就是從語言中移除 `unsafe_destructor`）。

 * 然而，預期大多數使用者永遠不需要使用 `unguarded-escape-hatch`。

 * 僅在 `libstd` 的集合型別中使用逃脫機制可能就足夠了。

 * 否則，如果 `libstd` 之外的使用者確定他們*確實*需要能夠撰寫需要安全地繞過 `dropck` 的解構子，那麼我們可以（也*應該*）調查其中一個[健全的替代方案][continue supporting parametricity]，而不是穩定化這個不安全的 hack 式逃脫機制。

## 替代方案
[alternatives]: #替代方案

### 沒有 UGEH 的 CAP

人們可能考慮採用 `cannot-assume-parametricity` 而不採用 `unguarded-escape-hatch`。然而，除非新增某種其他的逃脫機制，否則這條路徑將破壞更多的程式碼。

### 用於生命週期參數的 UGEH

既然我們在這裡已經是不安全的了，人們可能考慮讓 `unsafe_destructor_blind_to_params` 也適用於生命週期參數以及型別參數。

然而，鑑於 `unsafe_destructor_blind_to_params` 屬性僅旨在作為短期權宜之計（參見 [UGEH 穩定化細節][UGEH stabilization details]），似乎最好只讓它的範圍與需要的一樣寬（而不是更寬）。

### 「半受保護的」逃脫機制

我們可以新增逃脫機制但繼續對其採用目前的 dropck 分析。這基本上意味著程式碼必須套用不安全屬性才能被考慮具有參數性，但如果存在明顯的問題（即型別參數具有 trait 界限），那麼選擇參數性的嘗試將被忽略，並施加嚴格的生命週期排序限制。

我提及此方案只是因為它偶然出現在我腦海中；我並不真正認為它有多大好處。它可能會導致某人認為他們的程式碼已被證明為健全的（因為 `dropck` 會捕獲程式設計師推理中的一些錯誤），但關於特化的陷阱仍然存在。

### 繼續支援參數性
[continue supporting parametricity]: #繼續支援參數性
可能有方法修訂語言，使得函式可以宣告它們必須對其型別參數具有參數性。這裡我們勾勒出兩個潛在的想法，主要是為了暗示為什麼這不是語言的一個瑣碎變更。

這兩種設計都不太可能被採用，至少不是以這裡描述的形式，因為正如我們將看到的，它們都對參數化解構子的實作者施加了重大負擔。

（此外，如果我們走這條路，我們將需要修復 Drop Check 規則中的其他 bug，如先前所述，參數性是健全性的[必要但*非充分*條件][parametricity-insufficient]。）

#### 透過效果系統屬性實現參數性

[impl specialization][] RFC 的一個特點是，所有可以被特化的函式必須透過 `default` 關鍵字宣告為可特化的。

這引出了函式可以宣告其本體不被允許呼叫特化方法的一種方式：一個像 `#[unspecialized]` 的屬性。`#[unspecialized]` 屬性，當套用於函式 `fn foo()` 時，意味著兩件事：

 * `foo` 不被允許呼叫任何具有 `default` 關鍵字的函式。

 * `foo` 只被允許呼叫同樣標記為 `#[unspecialized]` 的函式。

所有 `fn drop` 方法都將被要求為 `#[unspecialized]`。

正是第二點使其成為一個臨時的效果系統：它提供了一個遞迴屬性，確保在呼叫 `foo` 的期間，我們永遠不會呼叫標記為 `default` 的函式（因此，我*認為*，甚至永遠不會潛在地呼叫已被特化的方法）。

也正是第二點對解構子實作者構成了重大負擔。特別是，它立即排除了使用任何函式庫程式，除非該程式已被標記為 `#[unspecialized]`。該屬性不太可能被包含在任何函式上，除非其開發者正在同時製作一個呼叫它的解構子。

#### 透過某種 `?` 界限實現參數性

另一種方法從另一個角度出發：如前所述，`dropck` 中的參數性是對 `fn drop` 的要求，即它不能對 `t: T`（其中 `T` 是某個相關的型別參數）做任何事情，除了：

   1. 將 `t` 移動到另一個期望接收 `T` 的擁有者，或

   2. drop `t`，執行其解構子並釋放相關資源。

因此，透過界限來表達此要求可能更自然。

我們將從假設函式可以是非參數性的（因此它們的實作可能被特化為特定型別）開始。

但如果你想宣告一個函式對其行為有更強的約束（從而將其潛在呼叫者擴展到需要參數性的呼叫者），你可以新增界限 `T: ?Special`。

Drop-check 規則會將 `T: ?Special` 型別參數視為參數性的，而將其他型別參數視為非參數性的。

marker trait `Special` 將是一個 OIBIT，所有有大小的型別都會獲得它。

在 `<T: ?Special>` 形式的型別參數繫結的脈絡中，任何運算式都不被允許呼叫任何 `default` 方法，其中 `T` 可能影響特化過程。

（仔細的讀者可能會注意到這裡潛在的障眼法：這真的與先前提出的效果系統屬性有任何不同嗎？也許沒有，儘管這裡提出的更細粒度的參數特定處理似乎更具表達力，至少在理論上。）

與先前的提案一樣，此設計對解構子實作者構成了重大負擔：同樣，`T: ?Special` 屬性不太可能被包含在任何函式上，除非其開發者正在同時製作一個呼叫它的解構子。

## 未解決的問題

 * 屬性應使用什麼名稱？`unsafe_destructor_blind_to_params` 是否足夠長且醜？;)

 * 真正的長期計劃是什麼？

 * 我們是否應該考慮將替代方案的討論合併到 [impl specialization][] RFC 中？

## 參考文獻

### Reynolds
[Rey83]: #reynolds
John C. Reynolds. "Types, abstraction and parametric polymorphism". IFIP 1983
http://www.cse.chalmers.se/edu/year/2010/course/DAT140_Types/Reynolds_typesabpara.pdf

### Wadler
[Wad89]: #wadler
Philip Wadler. "Theorems for free!". FPCA 1989
http://ttic.uchicago.edu/~dreyer/course/papers/wadler.pdf
