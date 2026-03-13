> 本文為 [RFC 2845](https://rust-lang.github.io/rfcs/2845-supertrait-item-shadowing.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `supertrait_item_shadowing`
- Start Date: 2020-01-06
- RFC PR: [rust-lang/rfcs#2845](https://github.com/rust-lang/rfcs/pull/2845)
- Rust Issue: [rust-lang/rust#89151](https://github.com/rust-lang/rust/issues/89151)

## 摘要
[summary]: #summary

變更泛型與 trait object 的項目解析方式，使得 trait bound 在 subtrait 已定義同名項目時，不再將其 supertrait 的項目帶入作用域。

## 動機
[motivation]: #motivation

考慮以下情境：

```rust
mod traits {
	trait Super {
		fn foo(&self);
	}

	trait Sub: Super {
		fn foo(&self);
	}
}
```

一個 trait `Sub` 擁有 supertrait `Super`，並定義了與 `Super` 同名的方法。

若 `Sub` 被用作泛型 bound 或 trait object，嘗試使用 `foo` 方法時會引發錯誤：

### 泛型：

```rust
use traits::Sub;

fn generic_fn<S: Sub>(x: S) {
	x.foo();
}
```

### Trait object：

```rust
use traits::Sub;

fn use_trait_obj(x: Box<dyn Sub>) {
	x.foo();
}
```

以上兩者目前都會產生以下錯誤：

```
error[E0034]: multiple applicable items in scope
  --> src\main.rs:10:4
   |
10 |     x.foo();
   |       ^^^ multiple `foo` found
   |
note: candidate #1 is defined in the trait `traits::Super`
  --> src\main.rs:2:2
   |
2  |     fn foo(&self);
   |     ^^^^^^^^^^^^^^
   = help: to disambiguate the method call, write `traits::Super::foo(x)` instead
note: candidate #2 is defined in the trait `traits::Sub`
```

請注意，trait bound 始終是 `Sub`，使用者程式碼中並未提及 `Super`。`Super` 的項目之所以在作用域內，僅僅是因為 `Sub` 的 bound 將它們帶入了作用域。

如同診斷訊息所述，通用函式呼叫語法（UFCS）可以解決歧義，但這不夠人體工學。更迫切的是，這種歧義實際上會造成[脆弱基底類別問題](https://en.wikipedia.org/wiki/Fragile_base_class)，進而破壞函式庫使用者的程式碼。考慮以下場景：

### 初始情境：
[fragile-base-class]: #fragile-base-class

此場景涉及三個 crate：一個底層函式庫、一個依賴底層函式庫的高階函式庫，以及使用高階函式庫的使用者程式碼。高階函式庫使用底層函式庫的 trait 作為 supertrait，而使用者程式碼則將高階函式庫的 trait 用作泛型 bound：

底層函式庫：
```rust
mod low {
	pub trait Super {

	}
}
```

高階函式庫：
```rust
use low::Super;

mod high {
	pub trait Sub: Super {
		fn foo(&self);
	}
}
```

使用者程式碼：
```rust
use high::Sub;

fn generic_fn<S: Sub>(x: S) {
	// ok
	x.foo();
}
```

### 函式庫變更：

在某個時間點，底層函式庫的 supertrait 被重構，恰好新增了一個也叫 `foo` 的方法：
```rust
mod low {
	pub trait Super {
		fn foo(&self);
	}
}
```

使用者程式碼未做任何改動，但卻壞掉了：
```rust
use high::Sub;

fn generic_fn<S: Sub>(x: S) {
	// error: both Super::foo and Sub::foo are in scope
	x.foo();
}
```

對公開 trait 新增 supertrait 或對既有 supertrait 新增方法，都可能導致下游程式碼破壞。值得注意的是，使用者程式碼從未知曉 supertrait 的存在，而底層函式庫也不可能知道高階函式庫的簽名。因此無法事先避免名稱衝突，因為目前安全的任何名稱都可能在未來造成衝突，無論從底層或高階函式庫的角度來看皆然：

- 底層函式庫無法得知所有依賴它的 crate，以及它們如何使用該 trait。它不可能逐一檢查依賴的 crate 中是否已存在該名稱。
- 高階函式庫在定義名稱時是「先到的」，當時問題尚不存在。當底層函式庫變更後，高階函式庫便陷入困境。它要嘛無法更新依賴，要嘛被迫重新命名方法，而這是一個破壞性變更。

這類變更被 [API Evolution RFC](https://github.com/rust-lang/rfcs/blob/master/text/1105-api-evolution.md#minor-change-adding-a-defaulted-item) 認定為次要的破壞性變更。然而，該 RFC 並未特別考慮 sub-/supertrait 互動的情況。事實證明，在這個特定情境下，存在一個能從根本上避免破壞的潛在解決方案。

為了解決此問題，本 RFC 提議如下：若使用者未明確將 supertrait 帶入作用域，則 subtrait 應「遮蔽」supertrait，將現有的歧義解析為偏向 subtrait。

## 指引級說明
[guide-level-explanation]: #guide-level-explanation

當將 trait 用作泛型 bound 或使用 trait object 時，擁有 supertrait 的 trait 只有在自身未定義同名項目的情況下，才會將 supertrait 的項目帶入作用域。物件上先前存在歧義的項目現在會解析為 subtrait 的實作。雖然仍然可以參照衝突的 supertrait 項目，但需要使用 UFCS。先前不存在歧義的 supertrait 項目則繼續保持在作用域內，無需 UFCS 即可使用。

在上述 trait 範例的脈絡中，這意味著：

```rust
fn generic_fn<S: Sub>(x: S) {
	// This:
	x.foo();
	// is the same as:
	Sub::foo(x);
	// also still possible:
	Super::foo(x);
}
```

```rust
fn use_trait_obj(x: Box<dyn Sub>) {
	// This:
	x.foo();
	// is the same as:
	Sub::foo(x);
	// also still possible:
	Super::foo(x);
}
```

然而，當 subtrait 和 supertrait 同時被帶入作用域時，歧義依然存在：

```rust
fn generic_fn<S: Sub+Super>(x: S) {
	// Error: both Sub::foo and Super::foo are in scope
	x.foo();
}
```

這個解決方案在直覺上是合理的：如果使用者請求的是 `Sub` 而非 `Super`，他們應該得到 `Sub` 的項目，而非 `Super` 的。事實上，使用者可能從未知道 `Super` 的存在，在這種情況下錯誤訊息對他們來說會令人困惑。

選擇在兩個 trait 都被使用者明確請求時不解決歧義，同樣是合理的：兩個 trait 似乎都是使用者想要的，因此不能立即判斷哪個 trait 應該優先。

此功能是向後相容的：本提案所變更的任何內容，先前都會被編譯器拒絕。如同動機章節所示，它也改善了函式庫的向前相容性。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

目前，當 trait 透過泛型或 trait object 被帶入作用域時，其所有 supertrait 的項目也會被帶入作用域。在本提案下，supertrait 的項目只有在 subtrait 中不存在同名項目時才會被帶入作用域。這自然延伸到多個 supertrait 的情況，無需特殊規定，規則只是對每個 supertrait 分別套用。

具體而言，若 subtrait 的兩個 supertrait 之間彼此衝突，但與 subtrait 本身不衝突，則不使用 UFCS 參照該項目仍然是錯誤的，與目前行為一致：

```rust
trait Super1 {
	fn foo(&self);
}

trait Super2 {
	fn foo(&self);
}

trait Sub: Super1+Super2 {}

fn generic_fn<S: Sub>(x: S) {
	// Is and will continue to be an error
	x.foo();
}
```

此解析規則也遞迴地適用於 super-supertrait：

```rust
trait SuperSuper {
	fn foo(&self);
	fn bar(&self);
}

trait Super: SuperSuper {
	fn foo(&self);
	fn bar(&self);
}

trait Sub: Super {
	fn foo(&self);
}

fn generic_fn<S: Sub>(x: S) {
	// Resolves to Sub::foo
	x.foo();
	// Resolves to Super::bar
	x.bar();
}

fn generic_fn_2<S: Sub+SuperSuper>(x: S) {
	// Error: both Sub::foo and SuperSuper::foo are in scope
	x.foo();
}
```

有一個先前未提及但同樣受本 RFC 技術性影響的情況，是 trait 本身的定義。Supertrait 在此也會被帶入作用域，因為定義它們為 supertrait 本身就會產生這個效果。因此，以下情境也值得關注：

```rust
trait Super {
	fn foo(&self);
}

trait Sub: Super {
	fn foo(&self);

	fn bar(&self) {
		// Is and will continue to be an error
		self.foo();
	}
}
```

使用 `self.foo()` 在目前是錯誤的，而且這也是合理的，因為不清楚它指的是哪個 trait。在上述規則下，這仍然會引發錯誤，因為 `Super` 是被明確提及並帶入作用域的。

## 缺點
[drawbacks]: #drawbacks

此變更使得將 supertrait 項目帶入作用域的實作變得更加複雜。

雖然這並非本 RFC 的意圖，但它引入的解析策略與物件導向語言中繼承的運作方式有些相似。來自這些語言的使用者可能會在意識到 Rust 實際上運作方式不同時感到困惑。具體來說，Rust 中的項目不會被繼承，同名方法只會遮蔽而非覆寫。（另見[先例](#先例)中對此區別的說明。）

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

最簡單的替代方案是維持現狀，要求使用者明確使用 UFCS 消除同名項目的歧義。

本 RFC 影響的範圍相當小，同名項目的情況似乎不常出現，因此並非迫切需要。（該問題在 2014 年被[回報](https://github.com/rust-lang/rust/issues/17151)，但至今未引起太多關注。）

然而，目前的行為似乎違背了 supertrait 項目被帶入作用域的初衷：透過避免額外的 trait bound 或在 UFCS 中明確命名 supertrait 來提升 trait 的人體工學。諷刺的是，目前這反而引入了若無 supertrait 自動作用域化就不會存在的 UFCS 需求。

此外，如同動機章節所述，目前可能因變更 supertrait 而無意間導致下游破壞。如範例所示，這可能使破壞沿著多層依賴關係向下傳遞，並在遠離變更源頭的地方造成錯誤。對使用者來說，這種破壞尤其出乎意料，因為他們自己從未提及 supertrait 或其函式庫。

### 替代方案
[alternatives]: #alternatives

#### 改為偏向 *super*trait 解析
[resolving-in-favor-of-supertrait]: #resolving-in-favor-of-supertrait

雖然理論上可以偏向 *super*trait 解析，但這非常違反直覺且沒有理由這樣做。不可能存在相反的「脆弱衍生類別問題」，因為 subtrait 知道其所有 supertrait。因此，在 subtrait 中新增方法之前，可以檢查所有 supertrait 是否有同名方法。這在「脆弱基底類別」的情況下是不可能的，因為 supertrait 無法得知其所有 subtrait。

#### *始終*偏向 subtrait 解析
[always-resolving-in-favor-of-subtrait]: #always-resolving-in-favor-of-subtrait

本 RFC 的解析策略明確拒絕在 sub- 和 supertrait 都被使用者明確帶入作用域時解析項目。另一個替代方案是*始終*偏向 subtrait 解析。可以論證這符合 `Sub` 特化 `Super` 的直覺概念。然而，此策略有幾個缺點：

- 這與 `use` 宣告的運作方式不一致，儘管它們主要是因為不會將 supertrait 項目帶入作用域才如此運作。

- 本 RFC 已經在 supertrait 未被明確帶入作用域時偏向 subtrait 解析。明確指定 supertrait 很可能是有原因的，當提及 supertrait 卻完全不影響解析時，這會顯得違反直覺。

- 如果使用者想要偏向 subtrait 解析，只需移除對 supertrait 的明確提及即可。不衝突的 supertrait 項目仍然會繼續運作，因為它們由 subtrait 所隱含。

#### 依順序解析
[order-dependent-resolution]: #order-dependent-resolution

面對歧義的另一種可能是偏向最後指定的 trait 解析，使得 `Sub + Super` 的 bound 偏向 `Super` 解析，而 `Super + Sub` 偏向 `Sub` 解析。然而這為 trait bound 中 trait 的順序添加了語義意義，而目前順序是無關的。這也不夠清楚，且可能在 bound 被重新排列時導致使用者困惑，因為這可能以微妙的方式改變程式行為。

總而言之，拒絕解析歧義似乎是正確的做法。

## 先例
[prior-art]: #prior-art

### Haskell 中的 Typeclass
[haskell-typeclasses]: #haskell-typeclasses

Haskell 的 typeclass 與 Rust 的 trait 密切相關，因此值得看看 Haskell 中的情況。

在 Haskell 中，對函式定義 typeclass 約束不會自動將 superclass 中定義的方法帶入作用域，無論方法叫什麼名稱。要使用它們，必須明確匯入。事實上，由於 Haskell 將方法名稱繫結到模組命名空間，且 typeclass 沒有獨立的命名空間，甚至明確指定的 subclass 的方法也不會被匯入。它們只有在自身被匯入時才可用，無論是匯入整個模組還是按名稱明確匯入。

因此，本 RFC 的問題在 Haskell 中根本不會出現，就像在 Rust 中使用 `use` 語法時也不會出現一樣。

### 物件導向語言中的繼承
[oop-inheritance]: #oop-inheritance

方法呼叫在物件上解析為最衍生類別的實作，這個一般概念通常是物件導向語言中繼承的運作方式。一個顯著的區別是，在物件導向語言中，定義同名（實際上是同簽名）的方法通常會*覆寫*基底類別的方法，意味著即使在僅參照基底類別的脈絡中，也會選擇衍生的實作。這不是 Rust 中 trait 的運作方式，supertrait 無法呼叫 subtrait 的實作，本 RFC 也不會改變這一點。相反地，subtrait 只會*遮蔽* supertrait 的項目，而 `Super::foo` 和 `Sub::foo` 仍然是兩個不同的函式。

類似的區別也存在於：
- [Visual Basic](https://docs.microsoft.com/en-us/dotnet/visual-basic/programming-guide/language-features/declared-elements/shadowing#shadowing-through-inheritance)、
- [C#](https://en.wikipedia.org/wiki/Method_overriding#C#)（稱為「hiding」）、
- [Java](https://docs.oracle.com/javase/tutorial/java/IandI/override.html)（稱為「hiding」，但此概念更為受限，實例方法總是覆寫而靜態方法總是 hiding）。

## 未解決問題
[unresolved-questions]: #unresolved-questions

### 術語
[terminology]: #terminology

對於此行為應使用何種術語並不明確。「shadowing」和「hiding」在物件導向語言中都用於直接相關的行為，[「variable shadowing」](https://en.wikipedia.org/wiki/Variable_shadowing)也更廣泛地用於變數作用域，而[「name masking」](https://en.wikipedia.org/wiki/Name_resolution_(programming_languages)#Name_masking)則從不同角度描述與「variable shadowing」相同的概念。變數遮蔽的概念在今日的 Rust 中已經存在，相似的名稱可能成為混淆的來源。

還需要釐清術語的用法：遮蔽應該只用於項目（「`Sub::foo` 遮蔽 `Super::foo`」）還是也用於 trait 本身（「subtrait 遮蔽 supertrait」）？

注意：使用「hiding」可能導致此處的不同解讀：「subtrait hide supertrait」聽起來像是整個 supertrait 都被隱藏了。

### 更多脆弱基底類別情境
[further-fragile-base-class]: #further-fragile-base-class

上述情境實際上並非 Rust 中唯一的脆弱基底類別情境。考慮以下情況：

```rust
trait Super1 {
	fn foo(&self);
}

trait Super2 {
	// fn foo(&self);
}

trait Sub: Super1+Super2 {}

fn generic_fn<S: Sub>(x: S) {
	x.foo();
}
```

以上程式碼可以編譯，但對 `Super2` 新增方法 `foo` 將因引入的歧義而導致錯誤。本 RFC 的解析策略在此也無法直接幫助，因為錯誤並非源自 sub-/supertrait 的互動。事實上，這是多重繼承的根本問題。

然而，使用本 RFC 的規則，至少可以手動修改 `Sub` 來防止破壞繼續向下游傳遞：

```rust
trait Super1 {
	fn foo(&self);
}

trait Super2 {
	fn foo(&self);
}

trait Sub: Super1+Super2 {
	fn foo(&self) {
		Super1::foo(self);
	}
}

fn generic_fn<S: Sub>(x: S) {
	x.foo();
}
```

透過手動解決歧義可以避免錯誤。本 RFC 的作用在於使歧義能在其發生源頭附近被解決，而非必須在 `generic_fn` 層級解決——在那裡 supertrait 從未被明確提及。然而，本 RFC 無法解決根本問題，且該問題被視為超出本 RFC 的範圍，本 RFC 僅旨在處理單一「繼承」的情況。

## 未來可能性
[future-possibilities]: #future-possibilities

### `use` 宣告
[use-declarations]: #use-declarations

如前所述，`use` 宣告與泛型及 trait object 中的 trait bound 運作方式不同。統一它們的行為可能有一定好處，使 `use` 宣告也將 supertrait 項目帶入作用域。然而這將是破壞性變更，因為它有可能引入歧義。不過仍可考慮在某個版次中採用。

### 進一步解決歧義
[further-resolution]: #further-resolution

如上所述，還有其他本 RFC 未處理的脆弱基底類別問題。有[一些解決方法](https://en.wikipedia.org/wiki/Multiple_inheritance#Mitigation)，例如考慮 supertrait 的順序。然而，明確拒絕解析歧義可能是合理的，因為解析可能意味著當 supertrait 變更時行為會產生微妙的改變。保持錯誤狀態並要求使用者明確指定，可能是更好的選擇。
