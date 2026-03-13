> 本文為 [RFC 3324](https://rust-lang.github.io/rfcs/3324-dyn-upcasting.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`trait_upcasting`
- 開始日期：2022-12-10
- RFC PR：[rust-lang/rfcs#3324](https://github.com/rust-lang/rfcs/pull/3324)
- Rust Issue：[rust-lang/rust#65991](https://github.com/rust-lang/rust/issues/65991)
- 設計倉庫：[rust-lang/dyn-upcasting-coercion-initiative](https://github.com/rust-lang/dyn-upcasting-coercion-initiative)

## 摘要
[summary]: #summary

啟用從 `dyn Trait1` 到 `dyn Trait2` 的向上轉型（upcast），前提是 `Trait1` 是 `Trait2` 的子 trait。

本 RFC 並未啟用對任意 trait 的 `dyn (Trait1 + Trait2)` 支援。如果 `Trait1` 有多個 supertrait，你可以向上轉型到其中任何一個，但不能同時轉型到所有 supertrait。

本 RFC 已在 nightly 編譯器中以 feature gate `trait_upcasting` 實作。

## 動機
[motivation]: #motivation

如果你定義了一個帶有 supertrait 的 trait

```rust
trait Writer: Reader { }

trait Reader { }
```

你目前可以在任何預期 `impl Reader` 的地方使用 `impl Writer`：

```rust
fn writes(w: &mut impl Writer) {
    reads(w);
}

fn reads(r: &mut impl Reader) {

}
```

但你無法對 `dyn` 做同樣的事

```rust
fn writes(w: &mut dyn Writer) {
    reads(w); // <-- 目前無法編譯
}

fn reads(r: &mut dyn Reader) {

}
```

目前我們對 dyn 唯一允許的向上轉型強制轉換是移除 auto trait；例如，從 `dyn Writer + Send` 強制轉換為 `dyn Writer`。

### 範例使用情境

一個範例使用情境來自 [salsa](https://github.com/salsa-rs/salsa) crate。Salsa 程式有一個中央資料庫，但可以拆分成多個模組。每個模組都有一個 trait 來定義它對最終資料庫的視角。例如，一個解析器模組可能定義一個 `ParserDb` trait，其中包含解析器所需的方法。解析器模組中的所有程式碼都接收一個 `db: &mut dyn ParserDb` 參數；使用 `dyn` trait 是為了避免單態化（monomorphization）的成本。

當一個模組在 Salsa 中使用另一個模組時，這透過 supertrait 關係來表達。因此，如果型別檢查模組希望呼叫解析器，它可能會定義 `trait TypeCheckerDb: ParserDb`，將 `ParserDb` 作為 supertrait。型別檢查器中的方法接收一個 `db: &mut dyn TypeCheckerDb` 參數。如果它們希望呼叫 `ParserDb` 的方法，理想情況下應該能夠將這個 `db` 參數傳遞給解析器方法，並讓它自動向上轉型。這在目前的設計中無法運作，需要繁瑣的變通方案。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

當宣告一個 trait 時，它可以包含各種 supertrait。實作該 trait 同時也需要實作它的每個 supertrait。例如，`Sandwich` trait 同時有 `Eat` 和 `Grab` 作為 supertrait：

```rust
trait Eat { fn eat(&mut self); }
trait Grab { fn grab(&mut self); }
trait Sandwich: Food + Grab { }
```

因此，任何實作 `Sandwich` 的型別也必須實作 `Eat` 和 `Grab`。

`dyn Trait` 值可以從子 trait 強制轉換為 supertrait。例如，一個 `&mut dyn Sandwich` 可以被強制轉換為 `&mut dyn Eat` 或 `&mut dyn Grab`。這可以透過 `as` 運算子明確執行（`sandwich as &mut dyn Grab`），或在 Rust 中任何標準強制轉換位置隱式執行：

```rust
let s: &mut dyn Sandwich = ...;
let f: &mut dyn Food = s; // 強制轉換
takes_grab(s); // 強制轉換

fn takes_grab(g: &mut dyn Grab) { }
```

這些強制轉換適用於任何類型的「指標指向 dyn」，例如 `&dyn Sandwich`、`&mut dyn Sandwich`、`Box<dyn Sandwich>` 或 `Rc<dyn Sandwich>`。

請注意，你目前無法向上轉型到*多個* supertrait。也就是說，`&mut dyn Sandwich` 可以被強制轉換為 `&mut dyn Food` 或 `&mut dyn Grab`，但 `&mut (dyn Food + Grab)` 目前不是合法型別（你無法組合兩個任意 trait），因此這種強制轉換不可行。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 強制轉換規則的變更

`Unsize` trait 是 Rust 控制向未定大小值（unsized value）強制轉換的（不穩定）方式。我們目前允許 `dyn Trait1: Unsize<dyn Trait2>` 僅限於具有相同「主要 trait」（即非 auto trait）且 auto trait 集合不同的情況。本 RFC 將該強制轉換擴展為允許在 `Trait2` 是 `Trait1` 的（傳遞性）supertrait 時，將 `dyn Trait1` unsize 為 `dyn Trait2`。

一個 trait `X` 的 *supertrait* 定義為任何 trait `Y`，使得 `X` 有一個 where 子句 `where Self: Y`（注意 `trait X: Y` 是 `trait X where Self: Y` 的簡寫）。這個定義已經存在於編譯器中，且我們已經禁止 supertrait 關係形成循環。

請注意，這是一個*強制轉換*而非*子型別*規則。這是可觀察的，因為它意味著例如 `Vec<Box<dyn Trait>>` 無法向上轉型為 `Vec<Box<dyn Supertrait>>`。需要強制轉換是因為 vtable 轉換通常需要更改 vtable，如下一節 vtable 佈局中所述。

### 預期的 vtable 佈局

**本 RFC 不規定 Rust dyn 結構體的 vtable 佈局。** 儘管如此，討論此提案如何實際實作是值得的。因此，我們描述的是目前的實作策略，但未來可能以任意方式更改。

鑑於 Rust 靈活的子 trait 規則，從 `&dyn Trait1` 強制轉換為 `&dyn Trait2` 可能需要調整 vtable，因為我們無法始終保證 `Trait2` 的 vtable 佈局會是 `Trait1` 的前綴。

這個目前實作的設計是由 `Mario Carneiro` 基於 [Zulip 討論](https://zulip-archive.rust-lang.org/stream/243200-t-lang/major-changes/topic/Trait.20Upcasting.20lang-team.2398.html#242876426)中的先前提案所提出的。這是一種混合方法，結合了「扁平」設計和「指標」設計的優點。

這在 [#86461](https://github.com/rust-lang/rust/pull/86461) 中實作。

該 vtable 原則上透過以下演算法為型別 `T` 和 trait `Tr` 產生：
1. 首先產生標頭部分，包含 `MetadataDropInPlace`、`MetadataSize`、`MetadataAlign` 項目。
2. 建立此 `TraitRef` 所有 supertrait 的樹狀結構，過濾掉所有重複項。
3. 收集一組 `TraitRef`，由該 trait 及其第一個 supertrait 及其第一個 supertrait 的 supertrait... 以此類推組成。稱此集合為 `PrefixSet`。
4. 以後序遍歷（post-order）遍歷樹狀結構，對每個 `TraitRef` 將其所有關聯函式作為 `Method` 或 `Vacant` 項目產生。如果此 `TraitRef` 不在 `PrefixSet` 中，則產生一個 `TraitVPtr`，其中包含指向為型別 `T` 和此 `TraitRef` 產生的 vtable 的常數指標。

#### 範例

```rust
trait A {
    fn foo_a(&self) {}
}

trait B: A {
    fn foo_b(&self) {}
}

trait C: A {
    fn foo_c(&self) {}
}

trait D: B + C {
    fn foo_d(&self) {}
}
```

```text
Vtable entries for `<S as D>`: [
    MetadataDropInPlace,
    MetadataSize,
    MetadataAlign,
    Method(<S as A>::foo_a),
    Method(<S as B>::foo_b),
    Method(<S as C>::foo_c),
    TraitVPtr(<S as C>),
    Method(<S as D>::foo_d),
]

Vtable entries for `<S as C>`: [
    MetadataDropInPlace,
    MetadataSize,
    MetadataAlign,
    Method(<S as A>::foo_a),
    Method(<S as C>::foo_c),
]
```

### 對不安全程式碼的影響

這個設計的主要討論重點之一是，建構 `*mut dyn Trait` 原始指標的不安全程式碼需要什麼有效性規則。討論的完整細節[記錄在設計倉庫中](https://github.com/rust-lang/dyn-upcasting-coercion-initiative/blob/master/design-discussions/upcast-safety-3.md)。本 RFC 規定以下硬性約束：

* **安全程式碼可以向上轉型：** Rust 程式碼必須能夠將 `*const dyn Trait` 向上轉型為 `*const dyn Supertrait`。
    * 這意味著指向 `dyn Trait` 的原始指標的安全不變式要求它們具有適合 `Trait` 的有效 vtable。
* **虛擬 vtable 值可以謹慎使用：** 應該可以用*某種*虛擬值建立 `*const dyn SomeTrait`，只要這個指標不洩漏到安全程式碼中且不用於向上轉型。

本 RFC 不規定有效性不變式，而是將該決定委託給正在進行的操作語義工作。一個可能的有效性不變式是 vtable 必須非空且對齊，這既保留了 niche，也與其他值（如 `fn` 指標）一致。

## 缺點
[drawbacks]: #drawbacks

### 更大的 vtable

雖然 vtable 的精確佈局不在本 RFC 中穩定化（也不預期會穩定化），但採用此功能確實意味著 vtable 必須*以某種方式*支援向上轉型。對於「單繼承」情境，即 trait 只有單一 supertrait，這不是問題，但對於「多繼承」情境，即 trait 有多個 supertrait，這可能意味著 vtable 會變得更大。在目前的 vtable 設計中，我們為第一個之後的每個 supertrait 產生一個額外的 vtable。這會導致更大的二進位檔案，對某些應用（特別是嵌入式）可能是個問題。

請注意，自 Rust 1.56 起，我們已經在產生更大的 vtable，以預期採用本 RFC。我們沒有關於真實世界影響的資料，但已經產生了一些合成基準測試。[afetisov 寫道：](https://github.com/rust-lang/rfcs/pull/3324#issuecomment-1308124173)

> 我沒有來自真實世界專案的資料，但我做了一個測試 crate，它使用 proc macro 產生寬度為 W、深度為 D 的 trait 和 impl 圖，如我上面的範例。至少在產生 rlib 時，我沒有看到任何我之前預測的成品大小指數級膨脹。rlib 大小似乎隨 W 和 D 大致線性增長。

然而，這究竟為什麼會這樣並不完全清楚，可能需要進一步調查。

### 多 trait dyn 更加複雜

如「未來可能性」一節所述，如果我們進一步支援任意 trait 集合的 `dyn Foo + Bar + Baz`，我們可能也會想支援向上轉型到任意子集（例如 `Foo + Bar`、`Bar + Baz` 或 `Foo + Baz`）。這可能需要預先產生大量 vtable，因為我們無法知道使用者想向上轉型到哪些 supertrait 集合。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為何不強制採用「扁平」vtable 佈局？

一種替代的 vtable 佈局是使用「扁平」設計，其中所有 supertrait 的 vtable 都嵌入在子 trait 中。根據本 RFC 的內容，我們不規定精確的 vtable 佈局，因此編譯器仍然可以選擇採用扁平佈局（目前編譯器確實對第一個 supertrait 這樣做）。另一個選項是強制*始終*使用扁平佈局。這個選項被否決了，因為它可能導致 vtable 的指數級膨脹。

考慮對型別 `T` 和 trait `Tr` 的扁平佈局演算法如下：

1. 建立此 `TraitRef` 所有 supertrait 的樹狀結構，對循環情況進行重複。
2. 以後序遍歷樹狀結構，對每個 `TraitRef`，
   1. 如果它沒有 supertrait，產生標頭部分，包含 `MetadataDropInPlace`、`MetadataSize`、`MetadataAlign` 項目。
   2. 將其所有關聯函式作為 `Method` 或 `Vacant` 項目產生。

給定 `trait A(n+1): Bn + Cn {}, trait Bn: An { fn bn(&self); }, trait Cn: An { fn cn(&self); }`，An 的 vtable 將包含 2^n 個 DSA。

### 為何不採用「基於指標」的 vtable 佈局？

目前的實作使用混合策略，*有時*使用指標。這被認為比純粹基於指標的佈局更可取，因為對於單繼承的情況（這是常見的），純指標佈局效率較低。

### 是否有其他可能的 vtable 佈局最佳化？

當然有。鑑於本 RFC 不規定 vtable 佈局，我們仍有空間進行實驗。例如，我們可能對沒有方法的 trait 進行特殊最佳化。

### 為何不讓向上轉型在 trait 層級選擇性啟用？

目前的提案始終允許從 trait 向上轉型到其 supertrait。然而，這意味著在建立 `dyn Trait` vtable 時，我們必須始終考慮向上轉型的可能性，除非我們能以某種方式證明這個特定的 dyn 永遠不會被向上轉型（我們目前沒有做任何「修剪」vtable 的努力，儘管理論上在鏈結時期最佳化中是可能的）。一種替代方案是讓向上轉型成為選擇性啟用的，可能在 trait 層級。這樣做的優點是，添加 supertrait 不會導致更大的 vtable，除非 trait「選擇啟用」向上轉型，但缺點是對使用者施加了額外的複雜性。程式庫作者必須預測使用者是否可能想要向上轉型，而未能添加這樣的註解很可能會成為常見的困擾。此外，對於絕大多數使用情境，支援向上轉型所增加的二進位大小是微乎其微的，不構成問題。

除了複雜性問題外，trait 層級是否是選擇性啟用向上轉型的正確位置也不明確。不清楚我們應該給編寫 trait 的使用者什麼指導來說明何時應該啟用選擇性加入，除了「如果你預期使用者希望向上轉型」（這當然引出了另一個問題：我何時會預期向上轉型？）。

### 為何不在 trait 允許向上轉型時添加 lint？

另一個提案是為具有多個 supertrait 但不是 dyn safe 的 trait 添加 lint，因為它們可能需要更大的 vtable。預設允許的 lint 可能是可接受的，以幫助使用者在需要時識別這種情況，但本 RFC 建議不採用預設警告的 lint。如果我們認為更大的 vtable 是一個足以警告多個 supertrait 的問題，我們應該更傾向於讓向上轉型成為選擇性啟用的，或採取其他方法來解決這個問題。

## 先前技術
[prior-art]: #prior-art

其他語言在類似情境中允許向上轉型。

C++ 允許從對類別的參考向上轉型到其任何父類別。與 Rust 類似，這可能需要調整指標以適應多繼承。

Java 程式可以將物件向上轉型到任何父類別。由於 Java 限於單繼承，這不需要調整指標，但這意味著介面（interface）更加困難。

[Haskell `forall` 型別允許向上轉型](https://wiki.haskell.org/Existential_type#Dynamic_dispatch_mechanism_of_OOP)。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 我們是否應該以某種形式讓向上轉型成為選擇性啟用的，以預設限制 vtable 大小？lang-team 目前的傾向是「否」，但收集支援向上轉型對整體二進位大小貢獻多少的資料會很有用。

## 未來可能性
[future-possibilities]: #future-possibilities

### 任意 trait 組合

支援任意 trait 集合的 `dyn Trait1 + Trait2` 將非常有用。這樣做需要我們決定如何描述兩個 trait 組合的 vtable。此功能與向上轉型之間存在交互作用，因為如果我們支援向上轉型，我們就必須能夠處理從某個子 trait 向上轉型到任意 supertrait 組合的情況。例如一個 `&mut dyn Subtrait`...

```rust=
trait Subtrait: Supertrait1 + Supertrait2 + Supertrait3
```

...可以向上轉型為以下任何一種：

* `&mut dyn Supertrait1`（本 RFC 涵蓋）
* `&mut dyn Supertrait2`（本 RFC 涵蓋）
* `&mut dyn Supertrait3`（本 RFC 涵蓋）
* `&mut dyn (Supertrait1 + Supertrait2)`（本 RFC 未涵蓋）
* `&mut dyn (Supertrait2 + Supertrait3)`（本 RFC 未涵蓋）
* `&mut dyn (Supertrait1 + Supertrait3)`（本 RFC 未涵蓋）
* `&mut dyn (Supertrait1 + Supertrait2 + Supertrait3)`（本 RFC 未涵蓋）

特別是，這意味著我們必須能夠從 `Subtrait` 的 vtable 轉換到上述任何一個 vtable。

到目前為止，有兩種方式被提議來實作「多 trait」dyn，如 `dyn Trait1 + Trait2`...

* 作為單一的組合 vtable
* 作為「非常寬」的指標，每個 trait 一個 vtable

為了支援「任意組合向上轉型」，前者需要我們預先建立使用者可能目標的所有 vtable（如你所見，這是指數級的數量）。另一方面，後者的設計使 `dyn` 值佔用大量位元，而目前的寬指標在某些情境下已經是效能隱患。

這些挑戰是設計空間固有的，不會因為本 RFC 而變得更加困難，只是本 RFC 承諾支援向上轉型。

### 原始指標方法分派的充分安全條件

在未來，我們期望支援具有「原始指標」方法的 trait：

```rust
trait IsNull {
    fn is_null(*const Self) -> bool;
}
```

為了使其運作，在 `n: *const dyn IsNull` 上呼叫 `n.is_null()` 必須有一個可用於分派的有效 vtable。此條件由本 RFC 保證。

### 允許 trait「選擇退出」向上轉型

我們可以添加一個選項，允許 trait 選擇退出向上轉型。將此選項添加到 trait 將是一個破壞語義版本的變更，因為使用者可能已經在利用向上轉型。然而，將此選項添加到語言中是純粹的擴展，可以在任何時候完成。

### 最佳化或選項以縮減二進位大小

本 RFC 的主要缺點是它需要更大的 vtable，這對某些應用可能是個問題。vtable 當然只是整體二進位大小的一個貢獻因素（我們沒有資料表明它們的貢獻有多大）。要了解其他來源，請看 [min-sized-rust](https://github.com/johnthagen/min-sized-rust)，一個記錄了減少 Rust 二進位大小最佳實踐工作流程的倉庫。

展望未來，至少有兩種潛在方式可以解決這個問題：

* 最佳化以移除 vtable 中未使用的部分：在產生最終二進位成品時，我們可能可以透過分析哪些方法被呼叫、哪些向上轉型槽位被使用來整體縮減 vtable 的大小。未使用的槽位可以設為 NULL，這也可能啟用額外的無用程式碼消除。這需要對編譯器進行一些重新架構，因為 LTO 目前在 LLVM 層級執行，而這種分析在 MIR 層級會容易得多；然而，不需要語言變更。
* 停用向上轉型或其他「佔用空間大戶」的目標選項：我們可以擴展編譯設定檔，允許目標停用向上轉型，無論是始終停用還是針對選定的 trait。如果 crate 使用了向上轉型，這將導致編譯錯誤，但允許產生更小的二進位檔案（自然地，所有被編譯的 crate 都必須使用相同的目標選項來編譯）。

另一個選項，儘管本 RFC 建議不採用，是添加一種不支援向上轉型的新形式 `dyn`（例如 `dyn =Trait` 或類似的語法）。這將允許個別值「選擇退出」向上轉型。
