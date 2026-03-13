> 本文為 [RFC 3399](https://rust-lang.github.io/rfcs/3399-cfg-attribute-in-where.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cfg_attribute_in_where`
- Start Date: 2023-03-11
- RFC PR: [rust-lang/rfcs#3399](https://github.com/rust-lang/rfcs/pull/3399)
- Rust Issue: [rust-lang/rust#115590](https://github.com/rust-lang/rust/issues/115590)

## 摘要
[summary]: #summary

讓我們透過允許在 where 子句中直接使用 cfg 屬性，使條件式編譯特徵約束更加優雅。

## 動機
[motivation]: #motivation

目前，條件式編譯特徵約束的支援相當有限。Rust 已經支援在角括號約束中使用 cfg 屬性，因此下列實作方式是可行的，但相當笨拙，並且在有多個獨立編譯條件與約束配對時會呈組合式增長：

```rust
impl<
    #[cfg(something)] T: SomeRequirement,
    #[cfg(not(something))] T
> SomeTrait<T> for Thing {}
```

此外，這種方式無法用於關聯型別上的約束，或其他只能出現在完整 where 約束中較複雜的左側項目。

另一種較常見的做法是建立一個條件分支的虛擬特徵並加以實作，如下所示：

```rust
#[cfg(something)]
trait Dummy: SomeRequirement {}
#[cfg(something)]
impl<T: SomeRequirement> Dummy for T {}
#[cfg(not(something))]
trait Dummy {}
#[cfg(not(something))]
impl<T> Dummy for T {}

impl<T: Dummy> SomeTrait<T> for Thing {}
```

然而，這些樣板程式碼在有多個條件式編譯需求時擴展性很差，即使在 N = 2 時就已經相當混亂：

```rust
#[cfg(something_a)]
trait DummyA: SomeRequirementA {}
#[cfg(something_a)]
impl<T: SomeRequirementA> DummyA for T {}
#[cfg(not(something_a))]
trait DummyA {}
#[cfg(not(something_a))]
impl<T> DummyA for T {}

#[cfg(something_b)]
trait DummyB: SomeRequirementB {}
#[cfg(something_b)]
impl<T: SomeRequirementB> DummyB for T {}
#[cfg(not(something_b))]
trait DummyB {}
#[cfg(not(something_b))]
impl<T> DummyB for T {}

impl<T: DummyA + DummyB> SomeTrait<T> for Thing {}
```

其他達成同樣目的的替代方式也存在，但通常需要大量巨集且難以實作或檢查。重要的是，這項功能已存在於語言中，但要以人性化的方式實作卻迅速超出合理範圍。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

`where` 子句可以在個別特徵約束上使用 cfg 屬性，如下所示：

```rust
impl<T> SomeTrait<T> for Thing
where
    #[cfg(something_a)] T: SomeRequirementA,
    #[cfg(something_b)] T: SomeRequirementB,
{}
```
或在函式上使用，包括在單一約束上使用多個 cfg 屬性：
```rust
fn some_function<T>(val: &T)
where
    #[cfg(something_a)]
    T: SomeRequirementA,
    #[cfg(something_b)]
    #[cfg(not(something_a))]
    #[cfg(target_os(some_os))]
    T: SomeRequirementB,
{}
```
以及其他適用 `where` 子句的情境。

在編譯期間，where 約束上的所有 cfg 屬性都會被求值。若求值結果為 false，則該約束不會被編譯，且該約束不適用於指定型別。如果依賴這些約束的程式碼本身也未被條件式編譯，則可能會導致錯誤。對於已熟悉 cfg 屬性的人來說，其行為應與在結構體欄位或函式簽名中使用時類似。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

在接受 where 子句的位置，例如特徵實作和函式簽名中，個別子句現在可以加上 cfg 屬性裝飾。cfg 屬性必須位於冒號的左側（例如 `#[cfg(...)] T: Foo` 而非 `T: #[cfg(...)] Foo`），並適用於該單一約束，直到逗號或 where 區段結尾為止。每個約束集合將根據 cfg 參數中指定的條件進行條件式編譯。請注意，這可能導致 where 子句在條件式編譯後沒有任何約束項目（即空的 where 子句），但這在 Rust 1.16 起就已被允許，並且在使用巨集時已不時發生。

## 缺點
[drawbacks]: #drawbacks

如同任何功能，這會為語言和文法增加複雜度。一般而言，條件式編譯的特徵約束可能會根據編譯目標或功能組合，在程式碼中產生非預期的互動或限制。這個提案的程式碼路徑所帶來的缺點，已同樣適用於現有用來達成相同功能的替代方案。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

這項功能已可在 Rust 中實現，但並不優雅，且書寫的程式碼與其意圖之間缺乏清晰的對應關係。兩種主要替代方案是虛擬特徵和角括號約束中的 cfg 屬性。與使用虛擬特徵相比，在 where 子句中加入 cfg 屬性可以讓意圖立即呈現於局部，並更直接地與其所要控制的程式碼片段相關聯。與在角括號約束中使用 cfg 屬性相比，在 where 子句中加入 cfg 屬性意味著每個約束可以個別切換，無需組合式的條件組合，並且允許對具有非簡單項目路徑的約束進行條件式編譯。

在具有不同部署目標的應用程式，或希望發布具有不同功能集的建置版本（例如客戶端、伺服器、編輯器、示範版等）中，條件式編譯特徵約束的需求可能會出現。直接在此處支援 cfg 屬性而無需替代方案將會很有用。巨集、程序巨集等也是條件式編譯 where 子句的方式，但這些也至少引入了一層對核心目標的模糊化。最後，特徵可以在不同的 cfg 屬性下完整複製，但這在特徵的大小和複雜程度，以及相互作用的屬性數量（可能呈組合式增長）方面的擴展性都很差，並且可能因重複的程式碼而帶來維護負擔。

## 先前技術
[prior-art]: #prior-art

我不知道有任何先前在語言中加入這項功能的研究。具有預處理器的語言可以透過類似以下的方式支援此功能：

```rust
impl<T> SomeTrait<T> for Thing
where
#ifdef SOMETHING_A
    T: SomeRequirementA
#endif
{}
```
但這不是我期望 Rust 提供此類功能的方式。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 理論上，我不認為 cfg 屬性裝飾冒號右側個別約束會有任何問題。是否值得同時新增這個潛在功能？就我個人而言，考慮到可以對同一項目使用多個個別約束宣告，我認為增加的複雜度並不值得。這樣做也會造成不一致，因為角括號約束中目前也不允許這樣做。

* rustfmt 應該能夠以某種方式格式化 where 子句，我們是否期望它（嘗試）將屬性放在同一行，還是總是偏好將屬性放在單獨的行上？

## 未來的可能性
[future-possibilities]: #future-possibilities

where 子句上的條件式約束也可以用於[平凡約束](https://github.com/rust-lang/rust/issues/48214)。我認為此處不需要任何額外支援，因為條件式編譯將在文法層面而非型別層面發生。
