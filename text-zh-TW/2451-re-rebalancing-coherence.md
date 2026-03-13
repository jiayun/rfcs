> 本文為 [RFC 2451](https://rust-lang.github.io/rfcs/2451-re-rebalancing-coherence.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `re_rebalancing_coherence`
- Start Date: 2018-05-30
- RFC PR: [rust-lang/rfcs#2451](https://github.com/rust-lang/rfcs/pull/2451)
- Rust Issue: [rust-lang/rust#55437](https://github.com/rust-lang/rust/issues/55437)

## 摘要
[summary]: #summary

本 RFC 旨在釐清 [RFC #1023] 中的一些模糊之處，並將其擴展為允許型別參數出現在被實作 trait 的型別中，無論本地型別是否出現在它們之前。更具體地說，它允許撰寫 `impl<T> ForeignTrait<LocalType> for ForeignType<T>`。

## 動機
[motivation]: #motivation

無論好壞，我們允許為外部型別實作外部 trait。例如，任何 crate 都可以撰寫 `impl From<Foo> for Vec<i32>`，即使 `From` 是外部 trait，而 `Vec` 是外部型別。然而，在目前的一致性規則下，我們不允許 `impl<T> From<Foo> for Vec<T>`。

這個限制沒有充分的理由。從根本上來說，允許 `for Vec<ForeignType>` 所需的限制與允許 `Vec<T>` 完全相同。禁止型別參數出現在目標型別中，限制了 crate 的擴展方式。

以 Diesel 的一個例子來說明。Diesel 建構了一個代表 SQL 查詢的 AST，然後提供一個 trait 來生成最終的 SQL。因為不同的資料庫有不同的語法，這個 trait 對所使用的後端是泛型的。Diesel 希望支援新增 AST 節點的第三方 crate，以及新增後端支援的 crate。目前的規則使得同時支援兩者成為不可能。

Oracle 資料庫在單一查詢中插入多筆記錄時需要特殊語法。然而，為此所需的 impl 在今天是無效的：`impl<'a, T, U> QueryFragment<Oracle> for BatchInsert<'a, T, U>`。這個 impl 沒有理由被拒絕。Diesel 唯一可能新增的衝突 impl 會長這樣：`impl<'a, T> QueryFragment<T> for BatchInsert<'a, Type1, Type2>`。新增這樣的 impl 已被 [RFC #1023] 視為重大破壞性變更，我們將在下文進一步說明。

對於某些 trait，可以透過交換 self 型別與 trait 的型別參數來解決。Diesel 過去曾這樣做（例如 `T: NativeSqlType<DB>` 變成了 `DB: HasSqlType<T>`）。然而，這對此案例不適用。新增 AST 節點的 crate 將無法再為所有後端實作所需的 trait。例如，一個新增 SQL `LOWER` 函式（所有資料庫都支援）的 crate 將無法撰寫 `impl<T, DB> QueryFragment<Lower<T>> for DB`。

除非我們擴展孤兒規則，否則像這樣的使用場景永遠不可能實現，而像 Diesel 這樣的 crate 也永遠無法以完全可擴展的方式設計。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### 定義

本地 Trait：在當前 crate 中定義的 trait。一個 trait 是否為本地與型別參數無關。對於 `trait Foo<T, U>`，無論 `T` 或 `U` 使用什麼型別，`Foo` 始終是本地的。

本地型別：在當前 crate 中定義的 struct、enum 或 union。這不受型別參數影響。`struct Foo` 被視為本地的，但 `Vec<Foo>` 不是。`LocalType<ForeignType>` 是本地的。型別別名和 trait 別名不影響本地性。

被覆蓋的型別：作為另一個型別的參數出現的型別。例如，`T` 是未覆蓋的，但 `Vec<T>` 中的 `T` 是被覆蓋的。這僅與型別參數相關。

通用實作：任何型別以未覆蓋方式出現的實作。`impl<T> Foo for T`、`impl<T> Bar<T> for T`、`impl<T> Bar<Vec<T>> for T` 和 `impl<T> Bar<T> for Vec<T>` 都被視為通用實作。然而，`impl<T> Bar<Vec<T>> for Vec<T>` 不是通用實作，因為此 impl 中所有 `T` 的出現都被 `Vec` 覆蓋了。

Fundamental 型別：一種你無法向後相容地新增通用實作的型別。這包括 `&`、`&mut` 和 `Box`。任何時候型別 `T` 被視為本地時，`&T`、`&mut T` 和 `Box<T>` 也被視為本地。Fundamental 型別無法覆蓋其他型別。任何使用「被覆蓋的型別」這個術語的地方，`&T`、`&mut T` 和 `Box<T>` 都不被視為已覆蓋。

### 什麼是一致性，為什麼我們要關心？

讓我們快速複習一致性和孤兒規則。一致性意味著對於任何給定的 trait 和型別，只有一個特定的實作適用。這對於 Rust 的易推理性很重要。當你撰寫 `<Foo as Bar>::trait_method` 時，編譯器需要知道實際要使用哪個實作。

在沒有一致性的語言中，當多個實作可能適用時，編譯器必須有某種方式來選擇使用哪個實作。Scala 透過為「implicit」參數設定複雜的作用域解析規則來做到這一點。Haskell（當啟用一個不建議使用的 flag 時）透過任意選擇一個 impl 來做到這一點。

Rust 的解決方案是強制只有一個 impl 可供選擇。雖然強制執行這一點所需的規則相當複雜，但結果易於推理，且通常被認為對 Rust 相當重要。像 specialization 這樣的新功能允許多個 impl 適用，但對於任何給定的型別和 trait，總是會有一個最具體的，並被確定性地選擇。

強制一致性的一個重要部分是限制「孤兒 impl」。如果一個 impl 為你不擁有的型別實作你不擁有的 trait，那麼它就是孤兒的。Rust 在這方面的規則平衡了兩個獨立但相關的目標：

- 確保兩個 crate 不能撰寫會重疊的 impl（例如，除了 `std` 之外，沒有 crate 可以撰寫 `impl From<usize> for Vec<i32>`。如果可以的話，你的程式可能僅僅因為使用了兩個具有重疊 impl 的 crate 就無法編譯）。
- 限制可以撰寫的 impl，使 crate 可以為它們擁有的 trait/型別新增實作，而不用擔心破壞下游 crate。

### 教導使用者

這個變更不是會出現在指南中的內容，主要透過錯誤訊息來傳達。最常見的是 [E0210]。該錯誤的文字將會被修改為大致如下：

[E0210]: https://doc.rust-lang.org/error-index.html#E0210

> 一般來說，Rust 只允許在 trait 或型別是在你的程式中定義的情況下，為該型別實作該 trait。然而，Rust 允許有限數量的 impl 打破這個規則，前提是它們遵循特定規則。此錯誤表示違反了其中一條規則。
>
> 當 {上述給出的定義} 時，trait 被視為本地的。當 {上述給出的定義} 時，型別被視為本地的。
>
> 當為外部型別實作外部 trait 時，trait 必須有一個或多個型別參數。本地於你的 crate 的型別必須出現在任何型別參數使用之前。這意味著 `impl<T> ForeignTrait<LocalType<T>, T> for ForeignType` 是有效的，但 `impl<T> ForeignTrait<T, LocalType<T>> for ForeignType` 不是。
>
> Rust 考慮順序的原因是為了確保你的實作不會與另一個 crate 的實作衝突。沒有這條規則的話，你可以撰寫 `impl<T> ForeignTrait<T, LocalType> for ForeignType`，而另一個 crate 可以撰寫 `impl<T> ForeignTrait<TheirType, T> for ForeignType`，這會產生重疊。因此，我們要求你的本地型別出現在型別參數之前，因為唯一的替代方案是完全禁止這些實作。

此外，`impl<T> ForeignTrait<LocalType> for T` 的情況應該被特別處理，並給出其自己的錯誤訊息，大致如下：

> 此錯誤表示嘗試為型別參數實作來自另一個 crate 的 trait。
>
> Rust 要求對於任何給定的 trait 和任何給定的型別，最多只有一個該 trait 的實作。其中的一個重要部分是我們禁止為型別參數實作來自另一個 crate 的 trait。
>
> Rust 的孤兒規則始終允許一個 impl，如果被實作的 trait 或型別是當前 crate 的本地。因此，我們不能允許 `impl<T> ForeignTrait<LocalTypeCrateA> for T`，因為它可能與另一個 crate 撰寫的 `impl<T> ForeignTrait<T> for LocalTypeCrateB` 衝突，而後者是我們始終允許的。

最後，[RFC #1105] 聲明為現有型別實作任何非 fundamental 的 trait 不是破壞性變更。這直接與 [RFC #1023] 矛盾，後者完全基於「通用實作」是破壞性變更。無論本提案中對孤兒規則的變更是否被接受，通用實作是破壞性變更在今天*必須*是成立的。鑑於編譯器目前接受 `impl From<Foo> for Vec<Foo>`，新增 `impl<T> From<T> for Vec<T>` 必須被視為重大破壞性變更。

因此，[RFC #1105] 被修正為移除「實作非 fundamental trait 是次要破壞性變更」的聲明，並聲明為現有 trait 新增任何通用實作是重大破壞性變更，使用上述給出的通用實作定義。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 具體的孤兒規則

假設與[上述](#definitions)相同的定義。

給定 `impl<P1..=Pn> Trait<T1..=Tn> for T0`，一個 impl 只有在以下至少一項為真時才是有效的：

- `Trait` 是本地 trait
- 以下全部成立
  - `T0..=Tn` 中至少有一個必須是本地型別。令 `Ti` 為第一個這樣的型別。
  - 在 `T0..Ti`（不含 `Ti`）中不得出現未覆蓋的型別參數 `P1..=Pn`

與 [RFC #1023] 中定義的規則相比，主要變更在於我們只限制*未覆蓋*的型別參數的出現。再次強調，重要的是要注意，就一致性而言，`#[fundamental]` 型別是特殊的。`Box<T>` 不被視為已覆蓋，而 `Box<LocalType>` 被視為本地的。

在本提案下，孤兒規則基本上繼續像以前一樣運作，有一個值得注意的例外：我們將允許 `impl<T> ForeignTrait<LocalType> for ForeignType<T>`。這在 [RFC #1023] 設定的向前相容性規則下是完全有效的。我們可以透過以下方式證明：

- 子 crate 中 `ForeignTrait` 的任何有效 impl 必須引用至少一個子 crate 的本地型別。
- 父 crate 引用子 crate 型別的唯一方式是透過型別參數。
- 要使子 crate 中的 impl 與父 crate 中的 impl 重疊，型別參數必須是未覆蓋的。
- 新增任何具有未覆蓋型別參數的 impl 被視為重大破壞性變更。

我們也可以證明，無論有無本提案，兩個兄弟 crate 都不可能撰寫衝突的 impl。

- 子 crate 中 `ForeignTrait` 的任何有效 impl 必須引用至少一個子 crate 的本地型別。
- 兄弟 crate A 的本地型別可能與兄弟 crate B 的 impl 中使用的型別重疊的唯一方式是，如果兄弟 crate B 使用了型別參數。
- 兄弟 crate B 使用的任何型別參數前面必須有一個本地型別。
- 兄弟 crate A 不可能命名來自兄弟 crate B 的型別，因此該參數永遠不會重疊。

### 對父 crate 的影響

[RFC #1023] 被修正為聲明，為現有 trait 新增新的 impl 被視為破壞性變更，除非給定 `impl<P1..=Pn> Trait<T1..=Tn> for T0`：

- `T0..=Tn` 中至少有一個必須是在此版本中新增的本地型別。令 `Ti` 為第一個這樣的型別。
- 在 `T0..Ti`（不含 `Ti`）中不得出現未覆蓋的型別參數 `P1..=Pn`

更通用的說法是：「為現有 trait 新增 impl 是破壞性變更，如果它可能與下游 crate 中的合法 impl 衝突」。

無論本提案中的變更是否被接受，這個澄清都是成立的。鑑於編譯器目前接受 `impl From<Foo> for Vec<Foo>`，新增 impl `impl<T> From<T> for Vec<T>` *必須*被視為重大破壞性變更。

具體來說，新增以下任何 impl 都將被視為破壞性變更：

- `impl<T> OldTrait<T> for OldType`
- `impl<T> OldTrait<AnyType> for T`
- `impl<T> OldTrait<T> for ForeignType`

然而，以下 impl 不會被視為破壞性變更：

- `impl NewTrait<AnyType> for AnyType`
- `impl<T> OldTrait<T> for NewType`
- `impl<T> OldTrait<NewType, T> for OldType`

## 缺點
[drawbacks]: #drawbacks

目前一致性的規則複雜且難以解釋。雖然本提案感覺像是目前規則的自然延伸，也是許多人預期會生效的東西，但它確實使規則稍微更加複雜。

孤兒規則通常被教導為「對於 impl `impl Trait for Type`，Trait 或 Type 必須是你的 crate 的本地」。雖然這從來都不是完全正確的，但它是一個合理的籠統解釋，而本提案讓我們離它更遠了。即使 `impl From<Foo> for Vec<()>` 一直以來都被接受，`impl<T> From<Foo> for Vec<T>` *感覺*更不本地。雖然 `Vec<()>` 只適用於 `std`，但 `Vec<T>` 現在適用於來自 `std` 和任何其他 crate 的型別。

## 理由與替代方案
[alternatives]: #alternatives

- 更深入地重新設計一致性。孤兒規則的規則複雜且難以解釋。甚至 `--explain E0210` 都沒有嘗試給出其背後的理由，只是陳述了原始 RFC 中相當晦澀的公式。雖然本提案是目前規則的自然延伸，也是許多人預期「就是能用」的東西，但它最終使規則變得更加複雜。

  特別是，這保留了「順序」規則。在本提案下它仍然有*一定*的用途，但少了很多。透過保留它，我們能夠允許 `impl<T> SomeTrait<LocalType, T> for ForeignType`，因為沒有兄弟 crate 可以撰寫重疊的 impl。然而，這不是大多數函式庫作者所知道的，並且要求 API 設計者根據其型別參數被其他 crate 覆寫的可能性來排序。

  我們可以改為提供一種機制讓 trait 選擇加入重新設計的一致性系統，並可能在未來的 edition 中將其設為預設。然而，這可能會在社群中造成很多混亂。本提案是對目前規則所允許的 impl 集合的嚴格增加，不會增加風險或破壞性變更的 impl。即使我們最終想要徹底改革一致性，這似乎是一個相當保守的舉措。

- 完全取消孤兒規則。像 Diesel 這樣的 crate 長期以來的痛點一直是與其他 crate 的整合。Diesel 不想關心 chrono，chrono 也不想關心 Diesel。一個資料庫存取函式庫不應該決定你的時間函式庫選擇，反之亦然。

  然而，由於 Rust 目前的運作方式，其中一個必須這樣做。由於孤兒規則，沒有人可以建立一個 `diesel-chrono` crate。也許如果我們只是允許 crate 具有不相容的 impl，並設定一個「除非你的 crate 的整個目的就是這樣，否則不要撰寫孤兒 impl」的標準，實際上也不會那麼糟。

## 未解決的問題
[unresolved]: #unresolved-questions

- 在目前的限制下是否有額外的實作是明確可接受的，但在此擴展下被禁止了？如果有的話，我們是否應該允許它們？

[RFC #1023]: https://github.com/rust-lang/rfcs/blob/master/text/1023-rebalancing-coherence.md
[RFC #1105]: https://github.com/rust-lang/rfcs/blob/master/text/1105-api-evolution.md
