> 本文為 [RFC 2565](https://rust-lang.github.io/rfcs/2565-formal-function-parameter-attributes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `param_attrs`
- Start Date: 2018-10-14
- RFC PR: [rust-lang/rfcs#2565](https://github.com/rust-lang/rfcs/pull/2565)
- Rust Issue: [rust-lang/rust#60406](https://github.com/rust-lang/rust/issues/60406)

## 摘要
[summary]: #summary

允許在函式正式參數位置使用屬性（attributes）。
舉例來說，考慮一個 Jax-Rs 風格的 HTTP API：

```rust
#[resource(path = "/foo/bar")]
impl MyResource {
    #[get("/person/:name")]
    fn get_person(
        &self,
        #[path_param = "name"] name: String, // <-- 函式正式參數。
        #[query_param = "limit"] limit: Option<u32>, // <-- 這裡也是。
    ) {
        ...
    }
}
```

## 動機
[motivation]: #motivation

允許在函式正式參數上使用屬性，讓外部工具和編譯器內部可以利用屬性所提供的額外資訊。

透過允許更符合人體工學的參數新增與移除方式，`#[cfg(..)]` 的條件式編譯也因此更加便利。

此外，程序式巨集（procedural macro）的作者可以在這些參數上使用標記，從而讓使用者能夠編寫更豐富的 DSL。
我們在[摘要][summary]中已經看到了這樣一個 DSL 的範例。
為了進一步說明潛在的使用情境，以下提供幾個例子。

### 編譯器內部：改進 `#[rustc_args_required_const]`

[memory_grow]: https://doc.rust-lang.org/nightly/core/arch/wasm32/fn.memory_grow.html

Rust 編譯器目前提供了許多平台內建函式（platform intrinsics）。
例如，我們有 [`core::arch::wasm32::memory_grow`][memory_grow]，出於健全性（soundness）考量，要求呼叫 `memory_grow` 時，`mem` 必須提供一個 `const` 運算式：

```rust
#[rustc_args_required_const(0)]
pub fn memory_grow(mem: u32, delta: usize) -> usize { .. }
```

這是以位置索引的方式指定，以 `0` 來參照 `mem`。
雖然這種方式可行，但此 RFC 讓我們能夠更直接地表達這個不變條件（invariant）：

```rust
pub fn memory_grow(
    #[rustc_args_required_const] mem: u32,
    delta: usize
) -> usize {
    ..
}
```

### 多型函式的屬性化測試

[QuickCheck]: https://www.cs.tufts.edu/~nr/cs257/archive/john-hughes/quick.pdf
[proptest]: https://github.com/altsysrq/proptest
[quickcheck]: https://github.com/BurntSushi/quickcheck

屬性化測試（property based testing）如同 [QuickCheck] 所示，允許使用者陳述他們期望程式遵守的屬性。這些屬性接著藉由隨機產生的輸入資料來測試。
屬性可以透過找到反例（counter-examples）來被推翻。
若找不到反例，測試就會通過，該屬性算是「已驗證」。
在 Rust 生態系中，屬性化測試主要由 [proptest] 和 [quickcheck] crate 提供，前者使用整合式縮減（integrated shrinking），後者使用基於型別的縮減（type based shrinking）。

考慮一個我們想在多個具體型別上測試「多型」函式的情境：

```rust
#[proptest] // N.B. Using proptest doesn't look like this today.
fn prop_my_property(#[types(T = u8, u16, u32)] elem: Vec<T>, ..) { .. }
```

在這裡，我們針對型別 `u8`、`u16` 和 `u32` 多載了測試。
該測試的作用相當於你寫了：

```rust
#[proptest]
fn prop_my_property_u8(elem: Vec<u8>, ..) { .. }

#[proptest]
fn prop_my_property_u16(elem: Vec<u16>, ..) { .. }

#[proptest]
fn prop_my_property_u32(elem: Vec<u32>, ..) { .. }
```

透過允許在函式參數上使用屬性，測試可以像第一個範例那樣更簡潔地指定，而不需要重複。

### FFI 與其他語言的互通

[wasm_bindgen]: https://github.com/rustwasm/wasm-bindgen

在函式參數上使用屬性有一個潛在用途是 [`#[wasm_bindgen]`][wasm_bindgen]。例如，為了與 TypeScript 的型別系統良好互通，你可以這樣寫：

```rust
#[wasm_bindgen]
impl RustLayoutEngine {
    #[wasm_bindgen(constructor)]
    pub fn new() -> Self { Default::default() }

    #[wasm_bindgen(typescript(return_type = "MapNode[]"))]
    pub fn layout(
        &self,
        #[wasm_bindgen(typescript(type = "MapNode[]"))]
        nodes: Vec<JsValue>,
        #[wasm_bindgen(typescript(type = "MapEdge[]"))]
        edges: Vec<JsValue>
    ) -> Vec<JsValue> {
        ..
    }
}
```

目前在 `#[wasm_bindgen]` 中，`layout` 的引數和回傳型別都是 `any[]`。
透過允許上述標記，可以使用更嚴格的型別，有助於在編譯期就發現問題，而不是之後才出現 UI 錯誤。

### 更精細地控制低階程式碼的最佳化

對於操作 C 程式碼時常用的裸指標，可以向編譯器提供關於參數集合的額外資訊。
例如，你可以鏡像 C 的 `restrict` 關鍵字，甚至更明確地指出哪些指標引數可能重疊：

```rust
fn foo(
 #[overlaps_with(in_b)] in_a: *const u8,
 #[overlaps_with(in_a)] in_b: *const u8,
 #[restrict] out: *mut u8
);
```

這會告訴編譯器或某個靜態分析工具，指標 `in_a` 和 `in_b` 可能重疊，但 `out` 不重疊。請注意，`overlaps_with` 和 `restrict` 都不是此提案的一部分；它們只是本 RFC 所能實現功能的範例。

### 處理未使用的參數

在現今的 Rust 中，可以在識別字名稱前加上底線前綴，以消除編譯器關於未使用的警告。有了函式正式參數上的屬性，我們假設可以有一個 `#[unused]` 屬性，明確地為指定參數聲明此意。請注意，`#[unused]` 不是此提案的一部分，只是一個簡單的使用情境。換句話說，我們可以寫 (1)：

```rust
fn foo(#[unused] bar: u32) -> bool { .. }
```

而不是 (2)：

```rust
fn foo(_bar: u32) -> bool { .. }
```

對於 Rust 初學者而言，(1) 的含義可能比 (2) 更清晰。

## 使用者指南級說明
[guide-level-explanation]: #guide-level-explanation

`fn` 定義的正式參數以及閉包（closure）的參數都可以附加屬性，從而提供額外資訊。

為了說明方便，假設我們有 `#[orange]` 和 `#[lemon]` 兩個屬性可以使用。

### 基本範例

將屬性附加到參數的語法如下所示：

```rust
// 獨立函式：
fn foo(#[orange] bar: u32) { .. }

impl Alpha { // 在固有實作（inherent implementation）中。
    // - `self` 也可以加上屬性：
    fn bar(#[lemon] self, #[orange] x: u8) { .. }
    fn baz(#[lemon] &self, #[orange] x: u8) { .. }
    fn quux(#[lemon] &mut self, #[orange] x: u8) { .. }

    ..
}

impl Beta for Alpha { // 在 trait 實作中也適用。
    fn bar(#[lemon] self, #[orange] x: u8) { .. }
    fn baz(#[lemon] &self, #[orange] x: u8) { .. }
    fn quux(#[lemon] &mut self, #[orange] x: u8) { .. }

    ..
}

fn foo() {
    // 閉包：
    let bar = |#[orange] x| { .. };
    let baz = |#[lemon] x: u8, #[orange] y| { .. };
}
```

### Trait 定義

`fn` 定義不需要有函式本體也可以使用參數屬性。
因此，在 `trait` 定義中，可以這樣寫：

```rust
trait Beta {
    fn bar(#[lemon] self, #[orange] x: u8);
    fn baz(#[lemon] &self, #[orange] x: u8);
    fn quux(#[lemon] &mut self, #[orange] x: u8);
}
```

在 Rust 2015 中，由於允許匿名參數，你也可以這樣寫：

```rust
trait Beta {
    fn bar(#[lemon] self, #[orange] u8); // <-- 注意沒有 `x`！
}
```

### `fn` 型別

你也可以在函式指標型別中使用屬性。
例如，你可以這樣寫：

```rust
type Foo = fn(#[orange] x: u8);
type Bar = fn(#[orange] String, #[lemon] y: String);
```

### 內建屬性

附加到正式參數的屬性在型別系統或語言層面本身不具有固定含義。相反地，其含義取決於你的程序式巨集、你所使用的工具，或編譯器對特定屬性的解釋。

關於內建屬性及其語意，目前我們只允許在參數上使用以下屬性：

- Lint 檢查屬性，即：
  `#[allow(C)]`、`#[warn(C)]`、`#[deny(C)]`、`#[forbid(C)]`，
  以及工具 lint 屬性，例如 `#[allow(clippy::foobar)]`。

- 條件式編譯屬性：

    - `#[cfg_attr(...)]`，例如：

      ```rust
      fn foo(#[cfg_attr(bar, orange)] x: u8) { .. }
      ```

      若 `bar` 是啟用的（active），這相當於：

      ```rust
      fn foo(#[orange] x: u8) { .. }
      ```

      否則相當於：

      ```rust
      fn foo(x: u8) { .. }
      ```

    - `#[cfg(...)]`，例如：

      ```rust
      fn foo(#[cfg(bar)] x: u8, y: u16) { .. }
      ```

      若 `bar` 是啟用的，這相當於：

      ```rust
      fn foo(x: u8, y: u16) { .. }
      ```

      否則相當於：

      ```rust
      fn foo(y: u16) { .. }
      ```

所有其他內建屬性都會透過語意檢查而被拒絕。
例如，你不能這樣寫：

```rust
fn foo(#[inline] bar: u32) { .. }
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 文法

令 `OuterAttr` 表示屬性 `#[...]` 的產生規則（production）。

在 `fn` 項目的正式參數上，包括方法接收者（method receivers），無論 `fn` 是否有函式本體，`OuterAttr+` 是允許但非必需的。例如，以下所有寫法都是合法的：

```rust
fn g1(#[attr1] #[attr2] pat: Type) { .. }

fn g2(#[attr1] x: u8) { .. }

fn g3(#[attr] self) { .. }

fn g4(#[attr] &self) { .. }

fn g5<'a>(#[attr] &mut self) { .. }

fn g6<'a>(#[attr] &'a self) { .. }

fn g7<'a>(#[attr] &'a mut self) { .. }

fn g8(#[attr] self: Self) { .. }

fn g9(#[attr] self: Rc<Self>) { .. }
```

這裡的屬性套用於*整個*參數，
例如在 `g2` 中，`#[attr]` 套用於 `pat: Type` 而非只有 `pat`。

更一般地說，一個 `fn` 項目包含一個以 `,` 分隔或結尾、以 `(` 和 `)` 包圍的正式參數列表。該列表中的每個參數都可以選擇性地以 `OuterAttr+` 為前綴。

#### 可變參數

屬性也可以附加到可變參數函式的 `...` 上，例如：

```rust
extern "C" {
    fn foo(x: u8, #[attr] ...);
}
```

也就是說，為了本 RFC 的目的，`...` 被視為一個參數。

#### Rust 2015 中的匿名參數

在 Rust 2015 版中，`fn` 可以有匿名參數，例如：

```rust
trait Foo { fn bar(u8); }
```

屬性也可以用於這類參數，例如：

```rust
trait Foo { fn bar(#[attr] u8); }
```

#### `fn` 指標

[lykenware/gll]: https://github.com/lykenware/gll/

假設函式指標大致遵循以下型別文法（以 [lykenware/gll] 標記法）：

```rust
Type =
  | ..
  | FnPtr:{
      binder:ForAllBinder? unsafety:"unsafe"? { "extern" abi:Abi }?
      "fn" "(" inputs:FnSigInputs? ","? ")" { "->" ret_ty:Type }?
    }
  ;

FnSigInputs =
  | Regular:FnSigInput+ % ","
  | Variadic:VaradicTail
  | RegularAndVariadic:{ inputs:FnSigInput+ % "," "," "..." }
  ;

VaradicTail = "...";
FnSigInput = { pat:Pat ":" }? ty:Type;
```

我們將 `VaradicTail` 改為：

```rust
VaradicTail = OuterAttr* "...";
```

並將 `FnSigInput` 改為：

```rust
FnSigInput = OuterAttr* { pat:Pat ":" }? ty:Type;
```

與 `fn` 項目中的參數類似，這裡的屬性在 pattern 和型別都存在時，同樣套用於整個 `pat: ty`，而非只有 `pat`。

#### 閉包

假設閉包大致遵循以下運算式文法：

```rust
Expr = attrs:OuterAttr* kind:ExprKind;
ExprKind =
  | ..
  | Closure:{
      by_val:"move"?
      "|" args:ClosureArg* % "," ","? "|" { "->" ret_ty:Type }? body:Expr
    }
  ;

ClosureArg = pat:Pat { ":" ty:Type }?;
```

我們將 `ClosureArg` 改為：

```rust
ClosureArg = OuterAttr* pat:Pat { ":" ty:Type }?;
```

與之前相同，當型別有指定時，`OuterAttr*` 套用於 `pat: Type` 而非只有 `pat`。

### 靜態語意

函式、閉包和函式指標的正式參數上的屬性，在型別系統或其他地方本身不具有固定含義。如果有語意，則由屬性本身逐案定義，或由 Rust 編譯器以外的外部工具賦予。

#### 內建屬性

允許在參數上使用的內建屬性為：

1. Lint 檢查屬性，包括工具 lint 屬性。

2. 無條件允許 `cfg_attr(..)`。

3. 無條件允許 `cfg(..)`。

   當 `cfg(..)` 啟用時，正式參數會被包含；
   當 `cfg(..)` 停用時，正式參數會被排除。

所有其他內建屬性目前都會透過*語意*檢查而被拒絕，並導致編譯錯誤。

#### 巨集屬性

最後，已登記的 `#[proc_macro_attribute]` 不可直接附加到正式參數。例如，假設有：

```rust
#[proc_macro_attribute]
pub fn attr(args: TokenStream, input: TokenStream) -> TokenStream { .. }
```

則以下寫法是不合法的：

```rust
fn foo(#[attr] x: u8) { .. }
```

### 動態語意

無變更。

## 缺點
[drawbacks]: #drawbacks

在任何位置使用屬性的所有缺點都同樣適用於本提案。

在語言的許多不同位置設置屬性會使其文法變得更複雜。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為何此提案被認為是現有想法中最佳的？

此提案走向在語言更多位置設置屬性的路徑。
它與程序式巨集和 macros 2.0 的進展完美搭配，使用者可以為其特殊目的定義自己的屬性。

### 替代方案

在正式參數上設置屬性的替代方案，可能是使用現有的可附加屬性的項目（attributable items）來儲存關於正式參數的元資訊，如以下範例：

```rust
#[ignore(param = bar)]
fn foo(bar: bool);
```

在[動機][motivation]中討論的 `#[rustc_args_required_const]` 就是這樣的例子。

請注意，這在所有情況下都無法適用（例如閉包），而且可能比直接允許在函式正式參數上設置屬性更加複雜。

### 影響

其影響是，使用者在設計涉及函式正式參數的程序式巨集時，可能會建立自訂屬性。

現有程式碼不應有任何相容性破壞。

### 可變參數與 `fn` 指標

在此提案中，`#[attr] ...` 以及 `fn(#[attr] u8)` 都是合法的。
主要理由是這有利於 `#[cfg(..)]` 的條件式編譯。此外，由於 `fn` 型別文法與 `fn` 項目的文法有部分共用，而且 `...` 是列表的尾端，允許在那裡使用屬性使得文法更為簡潔。

## 先前技術
[prior-art]: #prior-art

Java、C# 和 C++ 等語言都允許在函式正式參數位置使用屬性（annotations）。

此外，Rust 語言中其他部分的屬性也可以被視為此提案的先前技術。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

目前尚無。

## 未來的可能性

### 在更多位置使用屬性

[RFC 2602]: https://github.com/rust-lang/rfcs/pull/2602

為了追求更靈活的 DSL 和更符合人體工學的條件式編譯，[RFC 2602] 以本 RFC 為基礎進行了擴展。

### 文件註解

在此 RFC 中，我們尚未允許在參數上使用文件註解。
例如，你不能這樣寫：

```rust
fn foo(
    /// Some description about `bar`.
    bar: u32
) {
    ..
}
```

也不能使用其展開形式：

```rust
fn foo(
    #[doc = "Some description about `bar`."]
    bar: u32
) {
    ..
}
```

未來，我們可能會考慮支援這種文件形式。
這將需要 `rustdoc` 的支援，以便實際顯示這些資訊。

### `#[proc_macro_attribute]`

在本 RFC 中，我們聲明 `fn foo(#[attr] x: u8) { .. }`（其中 `#[attr]` 是 `#[proc_macro_attribute]`）是不允許的。
未來，若有使用情境足以證明有必要，我們可以解除此限制，使得轉換可以直接針對 `x: u8` 進行。
