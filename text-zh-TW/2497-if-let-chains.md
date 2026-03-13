> 本文為 [RFC 2497](https://rust-lang.github.io/rfcs/2497-if-let-chains.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `let_chains_2`
- Start Date: 2018-07-13
- RFC PR: [rust-lang/rfcs#2497](https://github.com/rust-lang/rfcs/pull/2497)
- Rust Issue: [rust-lang/rust#53667](https://github.com/rust-lang/rust/issues/53667)
- Rust Issue: [rust-lang/rust#53668](https://github.com/rust-lang/rust/issues/53668)

## 摘要
[summary]: #summary

擴展 `if let` 和 `while let` 運算式的鏈式功能，讓你能夠自然地將多個 `let` 和 `bool` 型別的條件組合在一起。在實作此 RFC 之後，你將能夠撰寫如下程式碼：

```rust
fn param_env<'a, 'tcx>(tcx: TyCtxt<'a, 'tcx, 'tcx>, def_id: DefId) -> ParamEnv<'tcx> {
    if let Some(Def::Existential(_)) = tcx.describe_def(def_id)
        && let Some(node_id) = tcx.hir.as_local_node_id(def_id)
        && let hir::map::NodeItem(item) = tcx.hir.get(node_id)
        && let hir::ItemExistential(ref exist_ty) = item.node
        && let Some(parent) = exist_ty.impl_trait_fn
    {
        return param_env(tcx, parent);
    }

    ...
}
```

以及帶有副作用的情況：

```rust
while let Ok(user) = read_user(::std::io::stdin())
    && user.name == "Alan Turing"
    && let Ok(hobby) = read_hobby_of(&user)
{
    if hobby == "Hacking Enigma" {
        println!("Yep, It's you.");
        return Some(read_encrypted_stuff());
    } else {
        println!("You can't be Alan! ");
    }
}

return None;
```

此 RFC 的主要目的是決定這是一個值得解決的問題，並討論幾個可行的方案。**最重要的是，我們希望讓 `if let PAT = EXPR && ..` 成為 Rust 2018 的一個可選方案。**

## 動機
[motivation]: #motivation

此 RFC 的主要動機是改善可讀性、人體工學，以及減少使用上的不便。

### 向右漂移

目前，每個 `if let` 都需要一個大括號，這意味著為了保持程式碼可讀性，通常每次都會向右縮排一層。因此，配對多個項目很快就會導致過多的縮排，超出典型文字編輯器或 IDE 的水平顯示範圍。這對於編輯器中每行只能容納約 80-100 個字元的讀者來說尤其糟糕。考慮到程式碼被閱讀的次數多於被撰寫的次數，在可能的情況下改善可讀性是很重要的。

#### 其他解法：元組

一個解法是配對元組，但當涉及副作用或昂貴的計算時，這是一個很差的解法，而且不一定可行，因為 *DST* 和 *左值* 不能放入元組。

#### 其他解法：`break ...`

另一個避免向右漂移的解法是為部分縮排建立一個新函式。當內層作用域依賴外層作用域的大量變數和狀態時，所有這些變數都必須傳遞給新建立的函式，而這個函式可能甚至不是一個自然的抽象單元。建立一個新函式，特別是感覺人為的函式，也會妨礙局部推理。新增一層函式（或 [IIFE]）也會改變 `return`、`break`、`?` 等的行為。

[IIFE]: https://en.wikipedia.org/wiki/Immediately-invoked_function_expression

第三個解法涉及使用運算式形式 `break '<label>`。你可以將 [summary] 中的片段改寫為：

```rust
fn param_env<'a, 'tcx>(tcx: TyCtxt<'a, 'tcx, 'tcx>, def_id: DefId) -> ParamEnv<'tcx> {
    'stop: {
        if let Some(Def::Existential(_)) = tcx.describe_def(def_id) {
        } else {
            break 'stop;
        };

        let node_id = if let Some(node_id) = tcx.hir.as_local_node_id(def_id) {
            node_id
        } else {
            break 'stop;
        }

        let item = if let hir::map::NodeItem(item) = tcx.hir.get(node_id) {
            item
        } else {
            break 'stop;
        };

        let exists_ty = if let hir::ItemExistential(ref exist_ty) = item.node {
            exists_ty
        } else {
            break 'stop;
        }

        if let Some(parent) = exist_ty.impl_trait_fn {
            return param_env(tcx, parent);
        }
    }

    ...
}
```

雖然向右漂移已經減少，但引入了大量的行噪音。使用者也被迫追蹤標籤 `'stop`。總的來說，這個替代方案顯著降低了可讀性，因此我們不鼓勵這種寫法。

##### 使用巨集減少樣板程式碼

減少上述替代方案噪音的一種方式是將一些共同點重構為巨集。然而，重構為巨集意味著你需要理解該巨集。相比之下，鏈式 `if let` 構成了所有 Rust 程式設計師都能理解的更簡單的東西，而不是一個專門的巨集。

### 混合條件和模式配對

`match` 運算式可以有 `if` 守衛，但 `if let` 目前需要另一層條件判斷。這對於無法配對的情況特別麻煩，例如 `x.fract() == 0`，或者不允許配對的錯誤 `enum`，例如 `std::io::ErrorKind`。

### 在 `else` 子句中重複程式碼

在某些情況下，你可能會寫出類似這樣的程式碼：

```rust
if let A(x) = foo() {
    if let B(y) = bar(x) {
        do_stuff_with(x, y)
    } else {
        some_long_expression
    }
} else {
    some_long_expression
}
```

在這個例子中 `foo()` 和 `bar(x)` 有副作用，但更關鍵的是，配對 `foo()` 的結果與執行 `bar(x)` 之間存在依賴關係。因此，在這種情況下不可能配對 `(foo(), bar(x))`，因為 `x` 不在作用域中。所以你別無選擇，只能這樣寫（或使用 `break 'label..`）。

然而，現在 `some_long_expression` 被重複了，如果加入更多 `let` 繫結，就會產生更多重複。為了避免重複長運算式，你可能會將其封裝在一個新函式中，但如上所述，這個新函式可能感覺像是一個人為的抽象。

即使使用巨集來簡化，這也是有問題的，因為它會產生更多 LLVM 通常無法簡化的程式碼。

### 使語言更接近心智模型

程式的可讀性通常取決於程式碼與讀者對程式的心智模型之間的對應程度。因此，我們應該致力於使語言更接近讀者的心智模型。就 `if let` 運算式而言，與其（大聲）說：

> 如果 A 配對，且
> > 如果 x 成立，且
> > > 如果 B 配對
> > > > 做 X、Y 和 Z

..更常見的說法是：

> 如果 A 配對、x 成立、且 B 配對，就做 X、Y 和 Z

此 RFC 更符合後者的表述方式，因此使語言更接近讀者的心智模型。

### 取代巨集

如前所述，我們可以定義並使用巨集來減少樣板程式碼。然而，像 [`if_chain!`] 這樣的巨集作為解決方案有一個問題：它不是語言規格的一部分。因此，它不是有經驗的 Rust 程式設計師所熟悉的通用語法，而是專案本身的局部語法。語法的非通用性因此損害了可讀性。

[`if_chain!`]: https://crates.io/crates/if_chain

### 大量的真實世界使用案例

[reverse dependencies]: https://crates.io/crates/if_chain/reverse_dependencies

[defines a function]: https://github.com/rust-lang-nursery/rust-clippy/blob/ed589761e62735ebb803510e01bfd8b278527fb9/clippy_lints/src/print.rs#L207-L219

我們已經在 [summary] 中看過一個來自編譯器的真實世界範例。透過查看 [`if_chain!`] 的[反向依賴][reverse dependencies]，我們可以找到更多此 RFC 所促進的真實世界使用案例。

作為一個例子，`clippy` [定義了一個函式][defines a function]：

```rust
/// Returns the slice of format string parts in an `Arguments::new_v1` call.
fn get_argument_fmtstr_parts(expr: &Expr) -> Option<(InternedString, usize)> {
    if_chain! {
        if let ExprAddrOf(_, ref expr) = expr.node; // &["…", "…", …]
        if let ExprArray(ref exprs) = expr.node;
        if let Some(expr) = exprs.last();
        if let ExprLit(ref lit) = expr.node;
        if let LitKind::Str(ref lit, _) = lit.node;
        then {
            return Some((lit.as_str(), exprs.len()));
        }
    }
    None
}
```

使用此 RFC，這可以在不需要任何外部依賴的情況下寫成：

```rust
/// Returns the slice of format string parts in an `Arguments::new_v1` call.
fn get_argument_fmtstr_parts(expr: &Expr) -> Option<(InternedString, usize)> {
    if let ExprAddrOf(_, ref expr) = expr.node // &["…", "…", …]
        && let ExprArray(ref exprs) = expr.node
        && let Some(expr) = exprs.last()
        && let ExprLit(ref lit) = expr.node
        && let LitKind::Str(ref lit, _) = lit.node
    {
        Some((lit.as_str(), exprs.len()))
    } else {
        None
    }
}
```

這種深層模式配對在解析器和處理 AST 時很常見。處理 AST 的一個場景就是編譯器本身，如上所示。因此，使用此 RFC，一些編譯器內部可能會被簡化。另一個常見的場景是使用 `syn` crate 編寫自訂 derive 巨集。

### 一個被預期的功能
[an_expected_feature]: #an-expected-feature

如 [附錄 B][Appendix B] 所示，此 RFC 中提議的語法已經被使用者預期為 Rust 中可用的語法。事實上，此 RFC 的作者在某個時候也做了這個假設。

### *統一*

在今天的 Rust 中，`if` 和 `if let` 以及 `while` 和 `while let` 之間既有語法上的區別，也有概念上的區別。此 RFC 旨在消除這種分隔並統一概念。從此以後，只有 `if` 和 `while`。因此 `if let` 不再是一個單元。

### 「為什麼是現在？」

一個合理的問題是：
> 為什麼現在實作？

在這種情況下，答案很簡單：我們等不了。

因為 Rust 認真對待穩定性，我們希望避免版本之間的任何破壞，即使破壞的可能性極小（如此 RFC 的情況）。相反，我們希望透過版本機制來處理此 RFC 引入的極其微小的破壞程度，如 [reference-level-explanation] 中所述。

碰巧的是，一個新版本「Rust 2018」正在開發中（截至 2018-07-12）。這是一個利用的絕佳機會，而這正是我們在此打算做的。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

本節檢視此 RFC 提議的功能。

### `if let` 鏈

*`if let` 鏈*指的是在 `if` 運算式中，由多個 `let` 繫結組成的鏈，可以與條件混合使用。

這種鏈的一個例子是：

```rust
if let A(x) = foo()
    && let B(y) = bar()
{
    computation_with(x, y)
}
```

重要的是要注意，這*不*等同於以下運算式：

```rust
if let (A(x), B(y)) = (foo(), bar()) {
    computation_with(x, y)
}
```

與第一個例子不同，使用元組的例子中沒有短路邏輯。假設沒有 panic（通常如此），在後者的例子中兩個函式總是都會被執行。

如果我們對第一個例子進行去糖化，就可以清楚地看到差異：

```rust
if let A(x) = foo() {
    if let B(y) = bar() {
        computation_with(x, y)
    }
}
```

實際的差異是什麼，為什麼短路行為是一個重要的區別？呼叫 `bar()` 可能是一個昂貴的操作。避免無用的工作對效能有益。然而有一個更根本的原因。假設 `bar()` 有副作用，元組例子的含義與巢狀 `if let` 運算式不同，因為在前者的情況下，`bar()` 的副作用總是會發生，而如果 `let A(x) = foo()` 不配對，則不會發生。

如果我們也考慮 `foo()` 和 `bar(..)` 之間的依賴關係，元組例子和 `if let` 鏈之間的差異會變得更大，如以下例子所示：

```rust
if let A(x) = foo() {
    if let B(y) = bar(x) {
        computation_with(x, y)
    }
}
```

呼叫 `bar(x)` 現在依賴於擁有一個 `x`，而這個 `x` 只有透過首先對 `foo()` 進行模式配對才能取得。因此，上述例子沒有基於元組的等價形式。實作此 RFC 後，你可以更符合人體工學地寫出相同的運算式：

```rust
if let A(x) = foo()
    && let B(y) = bar(x)
{
    computation_with(x, y)
}
```

此 RFC 引入的新運算式形式也不限於簡單的 `if let` 運算式，你當然也可以加入 `else` 分支，如以下例子所示。

```rust
if let A(x) = foo()
   && let B(y) = bar()
{
    computation_with(x, y)
} else {
    alternative_computation()
}
```

雖然以下片段不是編譯器實際上去糖化上述片段的方式，但你可以將前者視為語義上等價的。編譯器可以自由地在你的編譯後二進位檔中不實際產生兩次 `alternative_computation()` 的呼叫。詳情請參閱 [reference-level-explanation]。

```rust
if let A(x) = foo() {
    if let B(y) = bar(x) {
        computation_with(x, y)
    } else {
        alternative_computation()
    }
} else {
    alternative_computation()
}
```

如上面簡要說明的，`if let` 鏈運算式形式也不限於模式配對。你也可以在任何位置混入任意數量的條件，如以下例子所示：

```rust
if independent_condition
   && let A(x) = foo()
   && let B(y) = bar()
   && y.has_really_cool_property()
{
    computation_with(x, y)
}
```

上述例子在語義上等價於：

```rust
if independent_condition {
   if let A(x) = foo() {
       if let B(y) = bar() {
           if y.has_really_cool_property() {
                computation_with(x, y)
            }
        }
    }
}
```

自然地，在 `if-let` 鏈運算式中，`let` 繫結必須在被參考之前出現。因此，以下片段是不合法的，因為我們還沒有實作時間旅行（尚未）：

```rust
if y.has_really_cool_property() // <-- y used before bound.
   && let B(y) = bar(x) // <-- x used before bound.
   && let A(x) = foo()
{
    computation_with(x, y)
}
```

### `while let` 鏈

**`while let` 鏈**類似於 `if let` 鏈，但適用於 `while let` 運算式。

由於我們已經在前面用 *`if let` 鏈*介紹了基本概念，我們將直接進入一個更複雜的例子。

受歡迎的 [`itertools`] crate 有一個 `izip` 巨集，讓你可以*「建立一個同步執行多個疊代器的疊代器」*。以下是取自 `izip` 文件的一個例子：

[`itertools`]: https://docs.rs/itertools/0.7.8/itertools/macro.izip.html

```rust
#[macro_use] extern crate itertools;

// iterate over three sequences side-by-side
let mut results = [0, 0, 0, 0];
let inputs = [3, 7, 9, 6];

for (r, index, input) in izip!(&mut results, 0..10, &inputs) {
    *r = index * 10 + input;
}

assert_eq!(results, [0 + 3, 10 + 7, 29, 36]);
```

使用此 RFC，我們可以這樣寫（雖然不那麼簡潔）：

```rust
let mut results = [0, 0, 0, 0];
let inputs = [3, 7, 9, 6];

let r_iter = results.iter_mut();
let c_iter = 0..10;
let i_iter = inputs.iter();

while let Some(r) = r_iter.next()
    && let Some(index) = c_iter.next()
    && let Some(input) = i_iter.next()
{
    *r = index * 10 + input;
}

assert_eq!(results, [0 + 3, 10 + 7, 29, 36]);
```

上述片段中的迴圈等價於：

```rust
loop {
    if let Some(r) = r_iter.next()
        && let Some(index) = c_iter.next()
        && let Some(input) = i_iter.next()
    {
        *r = index * 10 + input;
        continue;
    }
    break;
}
```

請特別注意，就像我們可以用 `loop` + `if let` 改寫 `while let` 一樣，我們也可以用 `loop` + `if let` 鏈改寫 `while let` 鏈。

雖然這兩個第一段片段在此例中是等價的，但這並不普遍成立。如果 `i_iter.next()` 有副作用，那麼當 `Some(index)` 不配對時，這些副作用不會發生。這一點很重要要記住。短路仍然適用於 `while let` 鏈，就像 `if let` 鏈一樣。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

[RFC 2046]: https://github.com/rust-lang/rfcs/pull/2046

此 RFC 在 *Rust 2018* 中引入 `if let` 鏈和 `while let` 鏈，並在 Rust 2015 中做一些準備工作以啟用此類鏈。

### 語法

我們替換以下產生規則：

```bnf
block_expr
: expr_match
| expr_if
| expr_if_let
| expr_while
| expr_while_let
| expr_loop
| expr_for
| UNSAFE block
| path_expr "!" maybe_ident braces_delimited_token_trees
;

expr_if
: IF expr_nostruct block
| IF expr_nostruct block ELSE block_or_if
;

expr_if_let
: IF LET pat "=" expr_nostruct block
| IF LET pat "=" expr_nostruct block ELSE block_or_if
;

block_or_if : block | expr_if | expr_if_let ;

expr_while : maybe_label WHILE expr_nostruct block ;
expr_while_let : maybe_label WHILE LET pat "=" expr_nostruct block ;
```

替換為：

```bnf
block_expr
: expr_match
| expr_if
| expr_while
| expr_loop
| expr_for
| UNSAFE block
| path_expr "!" maybe_ident braces_delimited_token_trees
;

expr_if
: IF in_if_list block
| IF in_if_list block ELSE block_or_if
;

block_or_if : block | expr_if ;

expr_while : maybe_label WHILE in_if_list block ;

in_if
: "let" pat "=" expr_nostruct
| expr_nostruct
| "(" in_if ")"
;

in_if_list : in_if [ ANDAND in_if ]*
```

#### 處理歧義

這個新語法中存在一個歧義，即如何解析：

```rust
if let PAT = EXPR && EXPR { .. }
```

它可以被解析為 (1)：

```rust
if let PAT = (EXPR && EXPR) { .. }
```

或者被解析為 (2)：

```rust
if (let PAT = EXPR) && EXPR { .. }
```

為了簡潔起見，我們不在此編碼一個解決此歧義的語法。然而，解釋 (2) *總是*被選擇。

[expression operator precedence]: https://github.com/rust-lang-nursery/reference/blob/master/src/expressions.md#expression-precedence

如參考文件中[運算式運算子優先權][expression operator precedence]一節所述，以下運算子的優先權都低於 `&&`：

+ `||`
+ `..` 和 `..=`
+ `=`、`+=`、`-=`、`*=`、`/=`、`%=`、`&=`、`|=`、`^=`、`<<=`、`>>=`
+ `return`、`break`

確切地說，此 RFC 中的變更使得 `||` 在 `if STUFF { .. }` 的頂層具有最低優先權。運算子 `&&` 則具有第二低的優先權，比 `||` 繫結得更緊。如果使用者想要消除歧義，可以明確地寫 `(EXPR && EXPR)` 或 `{ EXPR && EXPR }`。同樣適用於 `while` 運算式。

##### 更多範例

給定：

```rust
if let Range { start: _, end: _ } = true..true && false { ... }

if let PAT = break true && false { ... }

if let PAT = F..|| false { ... }

if let PAT = t..&&false { ... }
```

目前被解釋為：

```rust
if let Range { start: _, end: _ } = true..(true && false) { ... }

if let PAT = break (true && false) { ... }

if let PAT = F..(|| false) { ... }

if let PAT = t..(&&false) { ... }
```

但將被解釋為：

```rust
if (let Range { start: _, end: _ } = true..true) && false { ... }

if (let PAT = break true) && false { ... }

if (let PAT = F..) || false { ... }

if (let PAT = t..) && false { ... }
```

#### 推出計畫與過渡到 Rust 2018

本節中的所有內容也適用於 `while let` 運算式。

為了在前一節中啟用第二種解釋，必須在 Rust 2015 中發出警告，告知使用者：

```rust
if let PAT = EXPR && EXPR ...? { .. }

if let PAT = EXPR || EXPR ...? { .. }
```

在 2018 版本穩定的第一個 Rust 版本中，在 `let_chains` 功能尚未穩定化之前，兩者都將成為*硬錯誤*。

請注意，這適用於 RHS 頂層至少有一個 `&&` 或 `||` 運算子的情況。這意味著它*不*適用於以下情況（以及其他情況）：

```rust
if let PAT = ( EXPR && EXPR ) { .. }

if let PAT = { EXPR && EXPR } { .. }

if let PAT = ( EXPR || EXPR ) { .. }

if let PAT = { EXPR || EXPR } { .. }
```

因為使用者已經明確地消除了歧義。

在此 RFC 中的功能穩定化之前，要選擇使用新語義，使用者需要使用 nightly 編譯器並加入通常的功能閘選擇。

#### 為巨集作者提供便利

為了方便巨集作者，我們允許以下寫法：

```rust
if (let PAT = EXPR) && ... { ... }
```

#### `let PAT = EXPR` *不是*一個運算式

請注意，`let PAT = EXPR` 在此 RFC 中*不會*成為一個（型別為 `bool` 的）運算式。因此，你不能寫：

```rust
let foo: bool = let Some(_) = None;
let bar: bool = let Some(_) = Some(1);
assert_eq!(foo, false);
assert_eq!(bar, true);
```

### `if let` 鏈的語義

`if let` 鏈的語義可以透過僅使用 [RFC 2046] 和 `if let` 的表面語言內去糖化來理解。

以下程式碼：

```rust
if let PAT_1 = EXPR_1
    && let PAT_2 = EXPR_2
    && EXPR_3
    ...
    && let PAT_N = EXPR_N
{
    EXPR_IF
} else {
    EXPR_ELSE
}
```

去糖化為：

```rust
'FRESH_LABEL: {
    if let PAT_1 = EXPR_1 {
        if let PAT_2 = EXPR_2 {
            if EXPR_3 {
                ...
                if let PAT_N = EXPR_N {
                    break 'FRESH_LABEL { EXPR_IF }
                }
            }
        }
    }
    { EXPR_ELSE }
}
```

這避免了任何程式碼重複，且不需要新的語義。借用和作用域的規則就是直接從去糖化結果產生的那些。

`else if` 分支：

```rust
if let PAT_1 = EXPR_1
    && let PAT_2 = EXPR_2
{
    EXPR_IF
} else if let PAT_3 = EXPR_3
    && EXPR_4
{
    EXPR_ELSE_IF
} else {
    EXPR_ELSE
}
```

由其去糖化定義：

```rust
'FRESH_LABEL: {
    if let PAT_1 = EXPR_1 {
        if let PAT_2 = EXPR_2 {
            break 'FRESH_LABEL { EXPR_IF }
        }
    }

    if let PAT_3 = EXPR_3 {
        if EXPR_4 {
            break 'FRESH_LABEL { EXPR_ELSE_IF }
        }
    }

    { EXPR_ELSE }
}
```

擁有 `else` 分支是可選的。以下沒有 `else` 分支的例子：

```rust
if let PAT_1 = EXPR_1
    && let PAT_2 = EXPR_2
{
    EXPR_IF
}
```

簡單地去糖化為：

```rust
if let PAT_1 = EXPR_1 {
    if let PAT_2 = EXPR_2 {
        EXPR_IF
    }
}
```

如果我們有 `else if` 分支但沒有 `else` 分支，例如：

```rust
if let PAT_1 = EXPR_1
    && let PAT_2 = EXPR_2
{
    EXPR_IF
} else if let PAT_3 = EXPR_3
    && EXPR_4
{
    EXPR_ELSE_IF
}
```

語義由以下去糖化定義：

```rust
'FRESH_LABEL: {
    if let PAT_1 = EXPR_1 {
        if let PAT_2 = EXPR_2 {
            break 'FRESH_LABEL { EXPR_IF }
        }
    }

    if let PAT_3 = EXPR_3 {
        if EXPR_4 {
            break 'FRESH_LABEL { EXPR_ELSE_IF }
        }
    }
}
```

### `while let` 鏈的語義

`while let` 鏈的語義可以透過僅使用 [RFC 2046]、`loop` 和 `if let` 的表面語言內去糖化來理解。

例如：

```rust
while EXPR_1
    && let PAT_2 = EXPR_2
    && let PAT_3 = EXPR_3
    && EXPR_4
{
    EXPR_WHILE
}
```

由去糖化定義為：

```rust
loop {
    if EXPR_1
        && let PAT_2 = EXPR_2
        && let PAT_3 = EXPR_3
        && EXPR_4
    {
        { EXPR_WHILE }
        continue;
    }
    break;
}
```

此去糖化依賴於前面討論的 `if let` 鏈去糖化。

更一般地，我們可以將：

```rust
while in_if_list {
    EXPR_WHILE
}
```

去糖化為：

```rust
loop {
    if in_if_list {
        { EXPR_WHILE }
        continue;
    }
    break;
}
```

## 缺點
[drawbacks]: #drawbacks

此 RFC 要求對語法進行新增以及加入語法降低傳遞。這些是小的新增，但語言規格可能因此變得更加複雜。雖然這種複雜性會被一些人使用，因此 RFC 認為這證明了新增的複雜性是合理的，但不會被語言的所有使用者使用。然而，如 [motivation] 中所討論的，透過在語言中概念上和語法上統一構造，我們也可以說複雜性被*降低*了。

就 `if let` 鏈而言，該功能已經被巨集 `if_chain!` 所支援。有些人可能覺得這就足夠了。

還應該考慮到，此 RFC 會導致一些破壞。然而，Sergio Benitez 對 crates.io 生態系統進行了一些審查，發現零個實際破壞的案例。無論如何，作為使用者寫 `let PAT = EXPR && ..` 是一件不好的事情。

[petrochenkov_cite_1]: https://github.com/rust-lang/rfcs/pull/2260#issuecomment-353780537

最後，有些人可能會認為，[如 @petrochenkov 所說][petrochenkov_cite_1]，這是*「大量的特設語法，當解決所有列出的問題的正確方案實作時就會被棄用」*。

## 理由和替代方案
[alternatives]: #rationale-and-alternatives

我們現在將討論此 RFC 如何以及為何演變為目前的形式。

### 不這樣做的影響

語言表達力至少有兩個面向：

1. 在語言中表達某些東西的能力。

2. 輕鬆表達某些東西的能力。

此 RFC 中提議的任何內容都不增加第 1 點。雖然如此，這還不夠。第 2 點對於使語言愉快地使用很重要，這正是此 RFC 的目的。不包含此處提議的變更將保留一些使用上的不便。

### 設計考量
[design considerations]: #design-considerations

此功能有一些設計考量。這些是：

1. 語法與普通 `bool` 條件判斷混合良好。

2. 新增在概念上是簡單的，並且建立在語言使用者已經知道的基礎上。

3. 盡可能少地使用複雜性預算。

4. 在模式中繫結的綁定具有清晰且一致的作用域。

5. 短路特性是清楚的。

6. 語法應該是簡單的，而不是一堆特殊情況。

在這些考量的指導下，此 RFC 被開發出來。

請注意，這些是考量，具有不同的重要程度。還請注意，可能不可能滿足所有考量，但我們希望盡可能多地達成。

### 為 `if-let-or` 運算式保留可能性

使用者是否應該能夠寫出類似以下片段的東西？

```rust
if let A(x) = e1
    || let B(x) = e2 {
    do_stuff_with(x)
} else {
    do_other_stuff()
}
```

這個運算式甚至是什麼意思？它的意思是，如果其中一個模式配對，那麼第一個配對的模式會將值繫結到 `x`，運算式求值為 `do_stuff_with(x)`。如果沒有模式配對，運算式則求值為 `do_other_stuff()`。

此 RFC 不提議此功能，但不排除這種可能性，使此功能具有前瞻性，並允許未來繼續討論此功能。替代方案也應該同樣嘗試保留這種能力。

### 替代方案：[RFC 2046]，標籤 break 值

[RFC 2046]: https://github.com/rust-lang/rfcs/pull/2046
[the macros to be improved]: https://github.com/rust-lang/rfcs/pull/2046#issuecomment-320483246
[CFG]: https://en.wikipedia.org/wiki/Control_flow_graph

[RFC 2046] 已被合併但尚未穩定化，是一個更通用的*控制流程圖*（[CFG]）控制功能。雖然它不像此 RFC 那樣直接地解決向右漂移或人體工學問題，但它允許[改進巨集][the macros to be improved]，消除 `else` 區塊的重複。目前最接近的語法是 `loop-break`，但那不行，因為 `continue` 被刻意設計為非衛生的。

RFC 2046 也在某種程度上是正交的，因為它與此 RFC 完全相容。通用的標籤 break 是有用且強大的，如此 RFC 和 `catch` 的 [reference-level-explanation] 所示，但它冗長且不熟悉。為這個特別常見的情況提供一個顯著更符合人體工學的功能是有價值的，不管怎樣。因此，我們認為此 RFC 與 RFC 2046 基本上是互補的。

此外，如我們在 [motivation] 中所述，基於巨集的方法不是 Rust 程式設計師之間通用的構造，而這對於控制流程來說是一個重要的屬性，以提高程式的可讀性。

### 主要替代方案

有一些替代方案需要考慮。讓我們來看看一些主要的。

首先，有在 `let` 和 `bool` 型別條件運算式之間使用分隔符的選擇。我們考慮 3 種不同的分隔符：

1. 邏輯與（`&&`）
2. 逗號（`,`）
3. `if`

我們還考慮兩種不同的方式在 `if` 中繫結：

1. `let PAT = EXPR`
2. `EXPR is PAT`

此外，除了關鍵字 `is`，我們考慮 `match`。總共，我們有 6（如果算上 `match` 則為 9）個變體可供選擇。這 6 個替代方案是：

在此 RFC 中，我們提議使用 `&&` 和 `let PAT = EXPR` 的組合。

#### 調查 - 方法

為了獲取 Rust 使用者對 6 種不同變體的看法數據，使用 Google Forms 進行了一項多選調查。調查從 2017-12-31 06:25 到約 2018-01-06 約 14:00 進行，共收到 373 份回答。參與者也可以根據意願提供自由格式的理由（「評論」）。

為了降低對特定替代方案的偏見風險，向調查參與者呈現的答案順序是隨機的。此外，為了使調查更公平，所有替代方案都像普通 IDE 一樣進行了語法高亮。

調查回答的來源分布如下：

+ Reddit，68.4%
+ internals.rust-lang.org，16.6%
+ users.rust-lang.org，7.5%
+ IRC，5.1%
+ RFC 本身，2.4%

#### 調查 - 數據

有興趣閱讀調查回答的人可以閱讀：
+ [調查摘要](https://docs.google.com/forms/d/e/1FAIpQLScwG0Y3ynA9aJZ-iprOey_GyCNeFMO9MSDJR1kiskpjsjL1Mw/viewanalytics)
+ [調查的 CVS 檔案](https://drive.google.com/file/d/1awyvryblSHFH9J77TPutW5BrRlKr0EKZ/view?usp=sharing)
+ [調查的 PDF](https://drive.google.com/file/d/14ofF5on_Z_XLvhPr1I4dVgCfcybQO2GY/view?usp=sharing)

偏好的分布如下：

1. 使用 `&&` 和 `let PAT = EXPR` - 喜歡：66.2%，不喜歡：16.9%

   ```rust
   if let PAT = EXPR
       && let PAT = EXPR
       && EXPR
   {
       ..
   }
   ```

2. 使用 `&&` 和 `EXPR is PAT` - 喜歡：24.9%，不喜歡：48.5%

   ```rust
   if EXPR is PAT
       && EXPR is PAT
       && EXPR {
       ..
   }
   ```

3. 使用 `,` 和 `let PAT = EXPR` - 喜歡：16.9%，不喜歡：56.3%

   ```rust
   if let PAT = EXPR,
      let PAT = EXPR,
      EXPR {
       ..
   }
   ```

4. 使用 `if` 和 `let PAT = EXPR` - 喜歡：12.3%，不喜歡：66%

   ```rust
   if let PAT = EXPR
   if let PAT = EXPR
   if EXPR {
       ..
   }
   ```

5. 使用 `,` 和 `EXPR is PAT` - 喜歡：4.3%，不喜歡：74.5%

   ```rust
   if EXPR is PAT,
      EXPR is PAT,
      EXPR {
        ..
   }
   ```

6. 使用 `if` 和 `EXPR is PAT` - 喜歡：2.4%，不喜歡：80.4%

   ```rust
   if EXPR is PAT
   if EXPR is PAT
   if EXPR {
       ..
   }
   ```

最後，9.7% 不喜歡任何選項，1.9% 喜歡所有選項。

#### 調查 - 評論分析

回答太多無法在此全部列出，我們選擇一些最有趣的回答進行重點介紹。

##### 之前嘗試過

一位參與者，在其他 6 位（見 [附錄 B.1][Appendix B.1]）持正面傾向的參與者中，明確評論說他們之前嘗試過此 RFC 中提議的語法。

> "`if let .. && let .. && ..`" 感覺是如果你不太考慮語言語法的話，最直覺的做法。當我在 Rust 學習之初以為它可行時，這絕對是我嘗試使用的方式。

這證實了 [motivation][an_expected_feature] 中提出的主張。

##### 一致性

更多的人（48 位，見 [附錄 B.2][Appendix B.2]）評論說他們認為提議的語法是*一致的*替代方案。這是調查中最頻繁出現的評論。

> 所以我喜歡使用 `&&` 是因為它是我們目前在語言中使用的方式，而且每個人都已經習慣使用 `let A(x) = foo()`。老實說，我選擇的那個感覺是與語言最一致的。

##### 直覺性

較少數量（8 位，見 [附錄 B.3][Appendix B.3]）的參與者沒有明確說提議的語法是*一致的*，但他們仍然覺得它是*直覺的*。

> `&&` 使邏輯關係更清楚，而使用 `let` 進行繫結是相同的。
> 合取用 `&&` 更具可讀性

這一點，特別是一致性，很大程度上滿足了[設計考量][design considerations]中的第 2-3 點。

##### 預期 `(let PAT = EXPR) : bool`

少數參與者（3 位，見 [附錄 B.4][Appendix B.4]）暗示使用 `&&` 搭配 `let PAT = EXPR` 會產生後者是 `bool` 型別運算式的預期。

> 使用 `&&` 搭配 `let PATTERN = EXPR` 的合取感覺與現有的 `if let` 語法一致，然而它可能會對資料型別及其作為 `boolean` 運算子的現有功能造成一些混淆，所以這讓我考慮使用 `,` 作為合取替代。
> 然而，如果「`let PATTERN = EXPR`」是一個回傳布林值並同時設置模式繫結的運算式，那麼 `&&` 就完全沒有問題，在此情況下，它是我的首選，前提是它可以在你預期運算式可用的地方使用，而不是被特別地特殊對待。

如果是這樣的話，你就能夠寫：
```rust
let is_some: bool = let Some(_) = the_option;
```
然而，在此提案中並非如此。

我們預期這將是與提議語法相關的最常見的誤解之一。然而，當使用者嘗試撰寫上述片段時，這種誤解可以被消除。他們將收到一個錯誤訊息來澄清該誤解。還應該注意的是，今天語言中存在的 `if let` 也有這個問題。也就是說，給定 `if let PAT = EXPR { .. }`，使用者可能會認為它是 `if EXPR { .. }` 和 `let PAT = EXPR` 的組合，但實際上*不是*。雖然此 RFC 中的語法變更確實在某種程度上增加了誤解的風險，但最終我們不認為它構成了關鍵問題。

##### 逗號和 `if` 作為分隔符 - 合取？

有很多人（19 位，見 [附錄 B.5][Appendix B.5]）覺得使用 `,` 或 `if` 作為分隔符不夠清楚地表示合取，並認為這些符號可能被誤認為析取。

> 逗號不夠清楚：單獨來看，對很多人來說，它們很容易被解讀為邏輯 OR 或邏輯 AND。

在大多數情況下，這些評論是針對 `,` 的，但也有些人對 `if` 有同樣的看法：

> 在 `if` 後面接 `if`，沒有邏輯運算子？這是 AND？還是 OR？

另一方面，可以說 Rust 已經使用 `if` 表示合取，因為你可以在 `match` 運算式中使用 `PAT if EXPR => ..`。確實，有些人暗示了這一點：

1. > 清楚且明確，類似於 match 語句中現有的守衛，所以它不會引入完全新的語法。

2. > 這基本上已經是 match arm 的工作方式了。

我們的結論是，這至少對 `,` 作為合取分隔符構成了一個足夠嚴重的問題，以至於可以排除它，同時對 `if` 也有問題。

##### 逗號和短路

一些參與者（5 位，見 [附錄 B.6][Appendix B.6]）指出使用 `,` 作為分隔符不夠清楚地表示短路行為。

> 另一方面，逗號版本在含義和執行順序方面感覺最不清楚。我更習慣用逗號分隔的東西大致是等價的，而不是最終會短路求值。

這對 `,` 在我們的[設計考量][design considerations]方面構成了進一步的打擊。

##### `if` 作為分隔符是嘈雜的

有些人認為 `if` 作為分隔符感覺嘈雜，或者感覺像是缺少了大括號。一位也指出多個 `if` 在同一行上不太適合。然而，一位受訪者表示「省略大括號」的解讀是*好事*。

順帶一提，我們在此想指出，`if` 作為分隔符也需要與 `while` 作為分隔符配對。我們認為這使得分隔符過於依賴上下文。

##### 模式意外地在 RHS

一些人（10 位，見 [附錄 B.8][Appendix B.8]）認為在 RHS 引入繫結，如 `EXPR is PAT` 而非 `let PAT = EXPR`，是反向的且奇怪的。

> `expr is pat` 反轉了 Rust 中其他地方所見的模式繫結的方向性；

可以爭辯說，如果以下列方式格式化 `match` 運算式，其 arm 中引入的繫結是在右邊的：

```rust
match EXPR { PAT => ... }
   // LHS // RHS
```

然而，這不是 `match` 運算式的典型格式，因為它們通常包含多個 arm。使用正常格式時，match arm 以及因此繫結是在 LHS 引入的。

這種不一致性不一定是一個不可逾越的問題，因為我們相信 `EXPR is PAT` 通常讀起來很好。然而，在所有地方都將模式一致地放在 LHS 使得繫結的引入更容易掃描，這在快速閱讀程式碼時是一個有價值的屬性。

##### `is` 運算子引入繫結

然而，一些調查參與者（15 位，見 [附錄 B.9][Appendix B.9]）指出了一個更嚴重的問題，即 `EXPR is PAT` 根據受訪者的說法，令人困惑地引入了繫結，而且它可能被誤解為某種相等性測試。

> `is` 沒有意義，因為我們已經有了 `if let PATTERN`，而且 `is` 在其他語言中通常是參考相等性檢查（例如 Dart 和 Python）。

> 我不喜歡 `EXPR is PATTERN` 語法，因為雖然 `let` 一詞表示有一些繫結正在發生，但我將 `is` 一詞理解為被動地檢查運算式是否符合模式而不繫結。我也不喜歡 `is`，因為它是做與現有語法相同事情的新語法。

我們認為這個問題更加嚴重。作為 `EXPR is PAT` 的替代方案，一些人提議使用現有的關鍵字 `match`。你將把 [motivation] 中的例子寫成：

```rust
fn param_env<'a, 'tcx>(tcx: TyCtxt<'a, 'tcx, 'tcx>, def_id: DefId) -> ParamEnv<'tcx> {
    if tcx.describe_def(def_id) match Some(Def::Existential(_))
        && tcx.hir.as_local_node_id(def_id) match Some(node_id)
        && tcx.hir.get(node_id) match hir::map::NodeItem(item)
        && item.node match hir::ItemExistential(ref exist_ty)
        && exist_ty.impl_trait_fn match Some(parent)
    {
        return param_env(tcx, parent);
    }

    ...
}
```

如前所述，使用 `is` 較不易掃描。這也適用於 `match`。

順帶一提，一位調查參與者將 `is` 與 `as` 混淆了；由於這兩個詞的相似性，這確實是一個可能會發生的錯誤。

### 結論

我們認為 `&&` 和 `let PAT = EXPR` 的理由是充分的。正如調查所證明的（我們認為具有統計意義），它對大多數使用者來說既一致又直覺。該語法也滿足了[設計考量][design considerations]中的大部分要點。

此提案的唯一主要缺點是一些微小的破壞以及實作複雜性的增加。破壞被認為是可以接受的，因為寫 `let true = p && q` 無論如何都是一種糟糕的風格，而且它非常罕見。至於增加的語法複雜性，我們認為在這種情況下，這不如使控制流程對使用者更符合人體工學和可讀性重要。

[RFC 2260]: https://github.com/rust-lang/rfcs/pull/2260

有些人可能認為 `let PAT = EXPR` 不是型別為 `bool` 的運算式是一個特設解決方案。然而，我們認為我們應該在複雜性預算方面量力而行，把它花在更重要的事情上。此外，如 [RFC 2260] 中所證明的，使 `EXPR is PAT`（它有我們之前提到的其他問題）成為運算式也很棘手，因為它所導致的繫結作用域規則不明顯。主要因為這個原因，對 `EXPR is PAT` 的支持一直進展緩慢。

對於擁有某種型別為 `bool` 的模式配對構造的使用案例，我們可以之後引入 `EXPR is PAT` 形式，但禁止 `PAT` 引入繫結。

## 先前技術
[prior-art]: #prior-art

### Swift

[RFC 160]: https://github.com/rust-lang/rfcs/pull/160

運算式形式 `if let PAT = EXPR { .. }` 是透過接受 [RFC 160] 引入 Rust 的。該 RFC 指出：

> if let 構造是基於 Swift 所設立的先例，Swift 引入了自己的 if let 語句。在 Swift 中，`if let var = expr { ... }` 直接與可選值的概念綁定，並解包 `expr` 求值的可選值。在此提案中，等價的是 `if let Some(var) = expr { ... }`。

由於 `if let` 構造受到 Swift 的啟發，因此有理由查閱 Swift 如何處理 `if` 中的多個 `let`。

事實證明你可以這樣寫：

```swift
if let g = greetings, let s = salutations {
    print(g)
    print(s)
}
```

使用此 RFC 提議的語法，這等價於：

```rust
if let Some(g) = greetings
    && let Some(s) = salutations
{
    print(g)
    print(s)
}
```

[`case let`]: http://alisoftware.github.io/swift/pattern-matching/2016/05/16/pattern-matching-4/

你也可以使用 [`case let`] 進行更通用的模式配對：

```swift
if case let Media.movie(_, _, year) = m, year < 1888 {
    ...
}
```

在 Swift 中以前你會寫：

```swift
if case let Media.movie(_, _, year) = m, where year < 1888 {
    ...
}
```

[SE-0099]: https://github.com/apple/swift-evolution/blob/master/proposals/0099-conditionclauses.md

但在 [SE-0099] 中改為省略 `where`。

有趣的是，Swift 在 `if` 中用於合取鏈式的分隔符號是 `,`（逗號）。[RFC 2260] 提議了這一點，但結果證明這對很多使用者來說不如 `&&` 直覺（見 [alternatives] 的討論）。

### Kotlin

在 [RFC 2260] 中 [@matklad](https://github.com/matklad) 說：

> 與 Kotlin 進行比較很有趣，Kotlin 也使用 is 運算子來達到類似目的：https://kotlinlang.org/docs/reference/typecasts.html#smart-casts。
>
> 不同之處在於 Kotlin 的 is 不是進行解構，而是提供流敏感的型別資訊。編譯器確實使用了相當智慧的控制流分析來檢查變數的每次使用是否被 is 檢查所支配。
>
> 然而，只要編譯器為你完成所有推斷工作，實際使用此功能很容易：你不必在閱讀或撰寫程式碼時在腦中重新執行分析，因為編譯器會捕捉所有錯誤。

### [RFC 160]

有趣的是，`EXPR is PAT` 的想法最初是在引入 `if let` 運算式的 RFC 160 中被提出的。在那裡，`is` 這個命名的運算子引入繫結會令人困惑的概念被提出了。

[lilyball_1]: https://github.com/rust-lang/rfcs/pull/160#issuecomment-48515260
[lilyball_2]: https://github.com/rust-lang/rfcs/pull/160#issuecomment-48551196
[liigo_1]: https://github.com/rust-lang/rfcs/pull/160#issuecomment-49234092
[lilyball_3]: https://github.com/rust-lang/rfcs/pull/160#issuecomment-49242255

[@lilyball][lilyball_1] 也提到，如果且僅如果它被限制在模式配對而不引入任何繫結時，它才是合適的。我們在此 RFC 中提出了相同的論點。不直覺的作用域問題也被 [@lilyball][lilyball_2] 在那裡提到了。

甚至 `if EXPR match PAT` 的想法也在當時被 [@liigo][liigo_1] 提出了，但該想法最終也被否決了。[@lilyball][lilyball_3] 認為使用 `match` 作為二元運算子會*「非常令人困惑」*，但在當時沒有進一步闡述。

## 未解決問題
[unresolved]: #unresolved-questions

### 最終語法

此 RFC 的主要目標有三個：

1. 決定這是一個需要*某種方式*解決的問題。

2. 使此 RFC 中提議的語法成為 Rust 2018 中可用的選項。

3. 採用此 RFC 中提議的語法。

在這些要點中，第 1 和第 2 點目前是最重要的。第 3 點並非不重要，但它沒有那麼緊迫。因此，一條阻力最小的路徑是採用 RFC 中的語法並使其在 Rust 2018 中可用，同時將最終語法保持為未解決。我們之後可以更嚴格地辯論替代方案，特別是使用 `EXPR match PAT`，在 Rust 2018 推出之後。最終確定語法可以在追蹤 issue 或另一個 RFC 中決定。

### 第一個可反駁繫結之後的不可反駁 let 繫結

是否應該允許在沒有模式的情況下使用臨時和不可反駁的 `let`，如以下例子所示？

```rust
if let &List(_, ref list) = meta
    && let mut iter = list.iter().filter_map(extract_word) // <-- Irrefutable
    && let Some(ident) = iter.next()
    && let None = iter.next()
{
    *set = Some(syn::Ty::Path(None, ident.clone().into()));
} else {
    error::param_malformed();
}
```

對於普通的 `if let` 運算式，這是一個錯誤，如以下例子所示：

```rust
fn main() {
    if let x = 1 { 2 } else { 3 };
}
```

編譯上述不合法的程式會產生：

```
error[E0162]: irrefutable if-let pattern
```

[RFC 2086]: https://github.com/rust-lang/rfcs/pull/2086

然而，隨著 [RFC 2086] 的實作，此錯誤將改為警告。這是可以理解的——雖然程式可以具有完全明確定義的語義（運算式的值總是 2），但允許這種形式會邀請一些開發者以不明顯的方式撰寫。然而，警告是一個很好的折中方案。

然而，當中間的 let 繫結是不可反駁的時候，不警告這個構造是有一些價值的。在本小節的初始例子中，如果沒有不可反駁的 let 繫結，它將被寫成：

```rust
if let &List(_, ref list) = meta {
   let mut iter = list.iter().filter_map(extract_word);
    if let Some(ident) = iter.next()
        && let None = iter.next()
    {
        *set = Some(syn::Ty::Path(None, ident.clone().into()));
    } else {
        error::param_malformed();
    }
} else {
    error::param_malformed();
}
```

然而，現在我們又引入了向右漂移和重複，這正是我們想要避免的。

另一方面，允許中間的不可反駁模式而不警告可能會給人不可反駁模式是可反駁的印象，或者對其產生疑問，使語義可能更難快速掌握。

這是一個棘手的問題，我們留待穩定化期間或甚至穩定化之後考慮。

### `match` arm 中的鏈式 `if let`

以下程式碼是否會被 Rust 編譯器接受？

```rust
match EXPR {
    PAT if let PAT = EXPR && EXPR && ... => { .. }
    _ => { .. }
}
```

[RFC 2294]: https://github.com/rust-lang/rfcs/pull/2294

已接受但尚未穩定化的 [RFC 2294] 與此 RFC 的結合將意味著它會被接受。然而，在此時此刻，為了節省時間，我們將此留給未來的 RFC 或穩定化前處理。

## 附錄 A - 風格考量

此 RFC 中引入的功能應該如何格式化？這不是一個成敗問題，而是 `rustfmt` 的風格問題。你在這裡讀到的不應被視為規範性的，而是作為討論材料和生成想法。任何最終的風格決定將由一個單獨的風格 RFC 做出。

以下是一些關於 `rustfmt` 縮排的變體供考慮，它們可能互相相容也可能不相容：

### 1. `&&` 在新行上並縮排 + 開大括號在新行後

```rust
if independent_condition
    && let Alan(x) = turing()
    && let Alonzo(y) = church(x)
    && y.has_really_cool_property()
{
    computation_with(x, y)
}
```

這種風格與目前 `if` 運算式中條件的格式化方式最大程度一致。

將開大括號移到下一行可能有助於強調冗長條件和區塊主體之間的分隔。

### 2. `&&` 在繫結之後

```rust
if independent_condition &&
   let Haskell(x) = curry() &&
   let Alonzo(y) = church(x) &&
   y.has_really_cool_property() {
    computation_with(x, y)
}
```

這種風格與 Rust 中目前分隔符（如 `,`）的格式化方式一致。

### 3. `&&` 在行首

```rust
if independent_condition
&& let Alan(x) = turing()
&& let Alonzo(y) = church(x)
&& y.has_really_cool_property() {
    computation_with(x, y)
}
```

這種前置分隔符的風格與目前的格式化不一致。

### 4. 對齊等號

```rust
if independent_condition &&
   let Alan(x)   = turing() &&
   let Alonzo(y) = church(x) &&
   y.has_really_cool_property() {
    computation_with(x, y)
}
```

[rustfmt guidelines]: https://github.com/rust-lang-nursery/fmt-rfcs/blob/master/guide/principles.md#overarching-guidelines

雖然這看起來可能視覺上令人愉悅，但這種視覺縮排違反了 [rustfmt 指南][rustfmt guidelines]。

### 5. `else if` 之後換行

```rust
if independent_condition &&
   let Conor(x) = mcbride() &&
   let Euginia(y) = cheng(x) &&
   y.has_really_cool_property() {
    computation_with(x, y)
} else if // <-- Notice newline.
    let Stephanie(x) = weirich() &&
    let Thierry(y) = coquand() {
    computation_with(x, y)
}
```

在這個版本中，我們檢視是否應該在 `else if` 分支之後插入換行。插入換行的好處是它與 `if` 分支中的 `let` 繫結對齊得很好。

### 6. 完全不縮排，只是一個條件列表

```rust
if independent_condition &&
let Alan(x)   = turing() &&
let Alonzo(y) = church(x) &&
y.has_really_cool_property() {
    computation_with(x, y)
}
```

在這個版本中，我們不縮排 `let` 和布林副條件。但我們將 `&&` 放在行尾。一個好處是 `if` 運算式的主體更明顯地突出。然而，一個缺點是 `if` 符號不那麼突出。

當然還有更多版本可以考慮以及它們的各種組合，但為了簡潔起見，我們在此保持這個列表。

## 附錄 B
[Appendix B]: #appendix-b

本附錄將一些調查回答歸類在一起以進行分析。請注意，本附錄絕非完整，僅以盡力而為的基礎提供。以下引用的評論也已被清理以修正明顯的拼寫錯誤等。

### 附錄 B.1
[Appendix B.1]: #appendix-b1

以下是一些調查參與者評論說他們預期此 RFC 中提議的語法能夠運作。

1. > "`if let .. && let .. && ..`" 感覺是如果你不太考慮語言語法的話，最直覺的做法。當我在 Rust 學習之初以為它可行時，這絕對是我嘗試使用的方式。

2. > 我嘗試寫過這個然後發現它不被支援。

3. > 我之前已經嘗試過這樣做，發現它不行。

4. > 我很驚訝地發現這個語法還不被支援。最小驚訝原則獲勝。

5. > 我預期「使用 `&&` 進行合取和 `let PATTERN = EXPR`」今天就已經能用了

6. > 我嘗試過使用這個特定的語法，而且我預期它已經能用了。

7. > `let …` 配對目前的 `if let`，而 `&&` 配對我會寫的方式。我之前嘗試過寫 `if let Some(x) = foo && x.bar() { … }`。

### 附錄 B.2
[Appendix B.2]: #appendix-b2

許多調查參與者認為提議的語法與目前的 Rust 一致。他們認為這是正面的。

1. > 它是與我們今天擁有的和一旦我們學會 `let PATTERN = EXPR` 就會預期的*唯一*一致的選項。

2. > 接近目前的 Rust 語法

3. > 與現有語法最相似，這增加了正交性。

4. > 這似乎與現有的 Rust 語法最一致。

5. > 與目前 Rust 的一致性

6. > 與目前語法的一致性

7. > 與目前語法的一致性

8. > 這是最不令人驚訝的語法。它是顯而易見的。

9. > 應該與 match 模式/現有的 `let A(x) = b` 工作方式一致且相似。

10. > 似乎最接近現有的語法和風格

11. > 似乎與現有語法一致

12. > 與目前的 Rust 語法一致。

13. > 與我們已有的語法的一致性。

14. > 與目前語法的相容性

15. > 它感覺與語言的其餘部分一致。

16. > 與現有 Rust 構造的一致性以及對 C 和 Swift 語法的熟悉度。

17. > 與已經存在的 `if` 和 `let` 模式一致。直覺的

18. > 接近目前的 rust 語法（與 `match` 和 `if let` 中相同的賦值語法）

19. > 我選擇了「使用 `&&` 進行合取和 `let PATTERN = EXPR`」因為它似乎是唯一與今天 Rust 語法一致的選擇。其餘的...很奇怪。

20. > 我們已經有了 while `let A(x) = foo()` 和 `if` 語句中的 `&&`，我看不出其他任何語法有什麼道理

21. > 使用 `&&` 明確表示合取，而且，在我看來，更容易閱讀。`let PATTERN = EXPR` 不會向語言引入新的模式配對形式。

22. > "`let(x) = expr`" 與目前語法一致，"`&&`" 使得很清楚它是 AND（在大多數語言中它是短路的）。

23. > 所以我喜歡使用 `&&` 是因為它是我們目前在語言中使用的方式，而且每個人都已經習慣使用 `let A(x) = foo()`。老實說，我選擇的那個感覺是與語言最一致的。

24. > 雙 `&` 是邏輯 AND 的標準，"`if let foo(x) = bar`" 和其他語法一樣好但已經是 rust 的標準了，所以不如保持它

25. > 使用 `&&` 和 `let PATTERN = EXPR` 更直覺，因為你正在檢查一個條件*並且*一個模式是否配對。

26. > 遵循標準的 "`&&`" 模式和 "`if-let`" 模式

27. > 使用現有語法

28. > 這是我在 Rust 中已經知道的

29. > 這是與 rust 目前的 `if let` 語法最相似的

30. > 以語義上相似的方式使用已建立的關鍵字和運算子。

31. > 它看起來就像我們都習慣的普通 rust（`if let` 解構語法糖）

32. > `let` 運算式和 `boolean` 條件最自然的擴展

33. > `&&` 運算子和 "`if let`" 已經在語言中了。沒有理由選擇完全不同的東西。下一頁有更多說明。

34. > 我不太喜歡它們中的任何一個。我偏好 `;` 進行合取因為那更類似於 Go 的做法，不過 `&&` 進行合取和 `let PATTERN = ...` 是可以的因為考慮到 Rust 中的其他語言功能它是直覺的。

35. > 使用 `&&` 進行合取與我知道的其他語言一致，使用 `let` 進行模式配對明確地表示引入了新名稱。

36. > 似乎最自然。如果我知道 `if let x = y` 可以與其他條件組合，我的第一個想法會是 `&& z == z1`

37. > 與目前語法的最小差異。`&&` 已經存在，`let PATTERN = EXPR` 存在，只是允許兩者的組合。

38. > 我選擇的選項（`if expr && let pat = expr && let pat = expr && expr { body }`）與現有 Rust 語法最一致。它是 `if let` 語法的相當自然的擴展，因為它在你本來可以使用 `expr` 的地方使用 `let pat = expr`。使用 `&&` 作為合取最清楚地表達了意圖，在我看來，而且它也清楚地遵循短路求值。

39. > `EXPR is PATTERN` 是引入無用的新替代語法，因為我們已經有了 `let PATTERN = EXPR` 語法。`&&` 也顯然是連接條件的最佳選擇，因為這就是它已經被用於的！

40. > "`if let`" 已經是 Rust 中眾所周知的東西了，所以保持它。合取已經是 Rust 中眾所周知的東西了，所以保持它。簡而言之，對語言做最小的變更使範例能運作。

41. > 使用 `&&` 進行合取搭配現有的 `let` 繫結語法是最直覺的，感覺最不像在做特殊化。我認為這不太可能讓初學者困惑，而且讓它感覺更有凝聚力。

42. > 在不引入新符號的情況下相當接近現有語法的標準，並建立在對 `let` 解構的現有理解之上，同時透過使用 `let` 清楚地顯示我們已經賦值了 `x` 和 `y`。

43. > 這是我在不閱讀手冊的情況下會預期的語法。

44. > 我覺得包含 `let` 對於清楚表明模式正在將變數 `x` 和 `y` 暴露給區塊主體使用是很重要的，而 `&&` 是迄今為止最直覺的將測試條件 AND 在一起的方式。事實上，向 Rust 現有的 `&&` 語法呈現替代方案來 AND 在一起項目，甚至使得使用 `&&` 也變得令人困惑，因為它們都等價的說法意味著它「不可能是」`&&` 的現有含義。我不知道發生了什麼，直到我意識到我忽略了實際上用簡單英語解釋含義的微小（即不重要的）文字……在那一刻，我意識到 `&&` 以外的語法建立了一個錯誤的假設，排除了實際正確的解釋。

45. > 我喜歡使用 `&&` 進行合取和 `let PATTERN = EXPR` 因為對我來說，它在語法上最少驚喜。`&&` 表示謂詞的合取，在後續作用域中包含 `x` 和 `y` 是我希望存在的東西，但如果我們不清楚，可能會變得混亂。

46. > 它不會引入任何花俏的新東西

47. > 我喜歡 "`let`" 語法勝過 `EXPR is PATTERN` 語法，因為它已經在其他地方使用了。

48. > 1. `&&` 已經是使用布林運算式的熟悉概念
    > 2. `if let` 是我們已經實現條件繫結的方式
    >
    > `is` 和 `&&` 的組合是我唯一會考慮的其他選擇，雖然不情願。放棄關鍵字地盤並擁有另一種做 `if let` 的方式讓我有些不舒服。
    >
    > 除此之外，我覺得其他選擇同時疏遠了新的和老的 Rust 程式設計師。我們應該專注於保持事情盡可能簡單和熟悉。

### 附錄 B.3
[Appendix B.3]: #appendix-b3

一些調查參與者沒有明確說 RFC 提議的語法是*一致的*，但他們確實以某種方式說它是*直覺的*。

1. > `&&` 是邏輯合取運算子，`let A(x) = foo` 明確地為模式配對進行解構

2. > 最直覺的

3. > 它不令人驚訝

4. > 看起來像直接的布林邏輯，其餘的看起來像晦澀的語法。

5. > 讓人聯想到布林代數

6. > 它符合我對模式和布林邏輯如何運作的心智模型

7. > `&&` 使邏輯關係更清楚，而使用 `let` 進行繫結是相同的。
   > 合取用 `&&` 更具可讀性

8. > 我們在其他地方已經有了 "`if let`"。不要在這裡引入新的 "`is`" 語法，它並不更直覺。

### 附錄 B.4
[Appendix B.4]: #appendix-b4

一些調查參與者覺得提議的語法建立了 `let PAT = EXPR` 是型別為 `bool` 的運算式的預期，而不是目前的陳述。

1. > `&&` 作為分隔符需要布林運算式。

2. > `&&` 是用於布林運算式的，在泛型用法中不會正確運作。`let` 必須回傳布林值，這很奇怪而且可能是一個破壞性變更。

3. > 使用 `&&` 搭配 `let PATTERN = EXPR` 的合取感覺與現有的 `if let` 語法一致，然而它可能會對資料型別及其作為 `boolean` 運算子的現有功能造成一些混淆，所以這讓我考慮使用 `,` 作為合取替代。
   > 然而，如果「`let PATTERN = EXPR`」是一個回傳布林值並同時設置模式繫結的運算式，那麼 `&&` 就完全沒有問題，在此情況下，它是我的首選，前提是它可以在你預期運算式可用的地方使用，而不是被特別地特殊對待。

### 附錄 B.5
[Appendix B.5]: #appendix-b5

另一組人認為 `,` 和 `if` 沒有清楚地暗示合取，它可能被解讀為析取。這些評論的大多數是針對 `,` 而不是 `if`。

1. > 逗號感覺不像自然的 `and` 分隔符。

2. > `,` 不好因為它已經意味著「分開的東西」，而現在它突然意味著「連接的東西」。

3. > `,` 對我來說不意味著 and

4. > 逗號不是 `&&`。

5. > "`,`" 似乎不像合取（通常意味著元組）

6. > `,` 作為合取是模糊的（同樣可能是析取）

7. > 使用逗號表示合取是*非常*不清楚的。

8. > 我覺得逗號是模糊的（是 AND 還是 OR？）。

9. > 逗號不夠清楚：單獨來看，對很多人來說，它們很容易被解讀為邏輯 OR 或邏輯 AND。

10. > 雖然 `,` 唯一合理的解釋是合取，但這仍然不是立即顯而易見的。

11. > `if` 塔相當醜陋（雖然它似乎比使用逗號更不模糊，有些人可能將逗號解讀為析取）。

12. > 模糊，它們是 'or' 還是 'and'？

    注意：這指的是 `,` 而不是 `if` 作為分隔符。

13. > 逗號對我來說不暗示合取，而鏈式 if 也感覺有點不自然

14. > 使用 `,` 是一個壞主意，因為 Rust 已經有了一個完美的 `&&`，加入 `,` 可能會引發*「好的，我知道 `&&`，所以 `.` 一定是 OR」*或者*「我知道 `&&` 和 `||`，那 `,` 到底是什麼？我太困惑了。」*...更不用說它違背了 Rust 的設計哲學，即不必要地引入替代語法，我看不出在這個上下文中有任何實際理由需要區分測試和模式配對，而這不能透過在配對前面放 `let` 來處理。

15. > 這些語法沒有清楚地表明條件之間存在 'and' 關係

16. > 在 `if` 後面接 `if`，沒有邏輯運算子？這是 AND？還是 OR？

17. > 它們要麼暗示 'or'，要麼讓我想起其他語言中的 switch fall through（因此也是 'or'）

18. > 在頂層堆疊重複使用的 "`if`" 對視覺掃描來說非常令人困惑；它不能很好地區分合取。

19. > `if` 表示合取是令人困惑的

### 附錄 B.6
[Appendix B.6]: #appendix-b6

`,` 是否意味著短路行為？一些調查參與者認為這不清楚。

1. > 我也預期逗號選項不會遵循短路求值。

2. > 對於來自其他語言的使用者，逗號對於是否會發生短路不清楚。

3. > 語法不符合 rust 中 '`,`' 的其他用法（特別是元組）。子運算式的執行順序不明顯。

4. > 逗號完全出乎意料：它們與 Rust 或任何其他語言中的任何東西都沒有關係。條件看起來像某種元組運算式。

5. > 另一方面，逗號版本在含義和執行順序方面感覺最不清楚。我更習慣用逗號分隔的東西大致是等價的，而不是最終會短路求值。

### 附錄 B.7
[Appendix B.7]: #appendix-b7

一些調查參與者指出用 `if` 分隔是嘈雜的，看起來像是缺少了大括號。

1. > 使用多個 `if` 感覺很奇怪（看起來像是缺少了一些大括號而且縮排是錯的）。

2. > 鏈接 `if` 語句是不清楚的，因為在大多數語言中你可以省略只有單一語句主體的 `if` 的大括號。

3. > 在不使用大括號或分隔符的情況下鏈接 "if" 關鍵字不能很好地傳達語句的含義，在 rust 目前的語法中似乎格格不入，如果縮寫為一行的話更是如此。

4. > 在同一個 `if` 語句中在一列中使用一堆 `if` 應該會讓任何記得 Rust 對空白很寬容的人對預期含義產生不確定性。

5. > 太多 `if` 使其嘈雜。

### 附錄 B.8
[Appendix B.8]: #appendix-b8

一些調查參與者指出在 `EXPR is PAT` 中引入的繫結意外地在 RHS 上，而他們習慣它在 LHS 上。

1. > 不喜歡 '`is`' 因為它把變數繫結放在右邊。

2. > `is` 似乎是反的。

3. > '`is`' 運算子建立新變數，但模式在右邊，那裡的變數通常是被讀取的。

4. > `foo() is A(x)` 在大多數其他地方的繫結是反向的。

5. > `expr is pat` 反轉了 Rust 中其他地方所見的模式繫結的方向性；

6. > 非常不可讀，交換的解包順序令人困惑

7. > "`is`" 表述方式與目前的 `if let` 是反的。

8. > 我真的不喜歡 `is` 語法的左右兩邊與 `if let ... = ...` 語法相反。看到這種模式配對根據你選擇的語法而以相反方向書寫似乎非常奇怪。

9. > "`is`" 解構/模式配對看起來真的很奇怪，因為通常名稱必須位於語句的左邊才能繫結到一個值。右邊是用來獲取值的。

10. > 當模式配對在被配對的變數的右邊時，用模式配對提取是令人困惑的。它看起來像一個事實陳述，而不是引入新的識別符。

### 附錄 B.9
[Appendix B.9]: #appendix-b9

一些調查參與者認為他們覺得一個叫做 `is` 的運算子引入繫結是令人驚訝的。另一組人發現 `is` 容易被混淆為某種相等性測試（如運算子 `==`），如同在 Python 中。

1. > 使用 `is` 引入新繫結是非常令人驚訝的。

2. > `is` 很奇怪因為它可以繫結變數。

3. > "`is`" 語法是令人困惑的，因為它做了一個隱式的模式繫結。我想人們會因為嘗試在那裡傳遞一個已繫結的變數而犯錯，然後驚訝地發現它是一個模式。

4. > 我不喜歡 `EXPR is PATTERN` 語法，因為雖然 `let` 一詞表示有一些繫結正在發生，但我將 `is` 一詞理解為被動地檢查運算式是否符合模式而不繫結。我也不喜歡 `is`，因為它是做與現有語法相同事情的新語法。

5. > 沒有 `let` 就不清楚我們正在透過 `is` 宣告一個新變數。現在我們可以引入新關鍵字，但 `is` 仍然不清楚它在做什麼。當 `if let` 做同樣的事情時，引入 `is` 似乎很奇怪。

6. > 'is' 關鍵字暗示布林操作但默默地表現得像 '`let`'。

7. > 如果 `expr is pattern` 實際上不繫結，只是模式配對，那我喜歡它。我認為這應該是一個語言功能。

8. > 我不喜歡 `is` 因為它看起來不像繫結運算子

9. > "`is A(x)`" 語法乍看之下很好，但它是反的，因為在這種情況下它是一個賦值（給 `x` 和 `y`）而不僅僅是比較。也許作為 "`if foo() is A`"（像 "`if foo().is_some()`" 但更通用）是可以的，但在這種情況下不行。

10. > 我不喜歡使用 "`is`" 進行賦值。它聽起來像相等（`==`），但有一個賦值作為副作用。"`if let`" 是將相等和賦值結合在一起的既定方式，我認為我們應該堅持一種方式。我也認為 "`if let`" 更好地突顯了相等和賦值同時發生，即使它像這裡一樣被巢狀在運算式中。

11. > `is` 沒有意義因為我們已經有了 `if let PATTERN`，而且 `is` 在其他語言中通常是參考相等性檢查（例如 Dart 和 Python）。

12. > `is` 運算子可能令人困惑（是和 `==` 一樣還是完全不同的東西？）；

13. > `is` 我不喜歡因為它看起來太像其他語言中的子類別測試和/或身份測試。`let` 我喜歡因為它與 `if let` 和 `while let` 統一，但它需要*某些東西*來清楚表明 `&&` 不是被繫結的東西的一部分；也許在整個東西周圍加括號？如果任何地方有 `&&`，就要求在整個 RHS 周圍加括號？我不知道如何解決歧義……使用 `match` 代替？

14. > "`is`" 關鍵字在 Rust 中還不存在（據我所知），但如果我們想使用它，我們應該考慮它對 Python 使用者意味著「參考相等性」。因此我會猶豫是否將它用於模式配對運算式，特別是考慮到我們已經有了 "`let`" 用於模式配對。如果可能的話，我更傾向於使 `let` 繫結成為運算式。

15. > Rust 已經有了 `&&` 和 `let` 的含義，可以在這裡應用。用 `... is ...` 替換 `let ...` 與現有的模式語法差異太大，而且與 Python 的身份測試運算子太相似。
