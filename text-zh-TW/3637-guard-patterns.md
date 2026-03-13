> 本文為 [RFC 3637](https://rust-lang.github.io/rfcs/3637-guard-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `guard_patterns`
- Start Date: 2024-05-13
- RFC PR: [rust-lang/rfcs#3637](https://github.com/rust-lang/rfcs/pull/3637)
- Tracking Issue: [rust-lang/rust#129967](https://github.com/rust-lang/rust/issues/129967)

## 摘要

[summary]: #summary

本 RFC 提議新增一種新的模式類型——**guard pattern（守衛模式）**。類似於 match arm guard，guard pattern 會限制另一個模式，僅在某個運算式求值為 `true` 時才進行配對。guard pattern 的語法為 `pat if condition`，與 match arm guard 語法相容，因此現有的 guard 可以被 guard pattern 取代而不會造成破壞性變更。

## 動機

[motivation]: #motivation

與 match arm guard 不同，guard pattern 可以巢狀嵌入其他模式之中。特別是，巢狀在 or-pattern 內的 guard pattern 可以依據 or-pattern 所配對的分支而有不同的條件。這有潛力簡化某些 match 運算式，也使得在其他接受 refutable pattern 的地方使用 guard 成為可能。此外，將 guard 條件移到更接近其所依賴的綁定處，可以使模式的行為更加局部化。

## 指引級說明

[guide-level-explanation]: #guide-level-explanation

Guard pattern 允許你在任何可以使用模式的地方撰寫 guard 運算式來決定某個值是否應該被配對，而不僅限於 `match` arm 的頂層。

例如，假設你正在撰寫一個函式，用來判斷使用者是否有足夠的點數來購買一件商品。一般使用者需要支付 100 點，但 premium 訂閱者可享 20% 折扣。你可以用 match 運算式如下實作：

```rust
match user.subscription_plan() {
    Plan::Regular if user.credit() >= 100 => {
        // Complete the transaction.
    }
    Plan::Premium if user.credit() >= 80 => {
        // Complete the transaction.
    }
    _ => {
        // The user doesn't have enough credit, return an error message.
    }
}
```

但這樣不太理想，因為有兩個 match arm 擁有完全相同的主體。我們可以改寫成

```rust
match user.subscription_plan() {
    (Plan::Regular if user.credit() >= 100) | (Plan::Premium if user.credit() >= 80) => {
        // Complete the transaction.
    }
    _ => {
        // The user doesn't have enough credit, return an error message.
    }
}
```

現在我們只有一個 arm 處理成功的交易，使用 or-pattern 將原本的兩個 arm 合而為一。兩個巢狀模式的形式為

```rust
pattern if expr
```

這就是 **guard pattern**。它會在 `pattern`（它所包裹的模式）配對成功，_且_ `expr` 求值為 `true` 時，配對該值。如同 match arm guard，`expr` 可以使用在 `pattern` 中綁定的值。

### 對新使用者的說明

對新使用者而言，guard pattern 最好不要參照 match arm guard 來解釋。相反地，可以使用類似於目前用來說明 match arm guard 的範例，再接著展示 guard pattern 可以巢狀在其他模式內，以及在 match arm 之外使用的範例。

## 參考級說明

[reference-level-explanation]: #reference-level-explanation

### 取代 Match Arm Guard

Guard 在 match arm 中將不再被解析為 match 運算式的一部分，而是改為解析成 guard pattern。因此，`if` 模式運算子的優先順序必須低於所有其他模式運算子。

也就是說，

```rs
// Let <=> denote equivalence of patterns.

x @ A(..) if pred       <=> (x @ A(..)) if pred
&A(..) if pred          <=> (&A(..)) if pred
A(..) | B(..) if pred   <=> (A(..) | B(..)) if pred
```

### 相對於 `|` 的優先順序

考慮以下 match 運算式：

```rust
match foo {
    A | B if c | d => {},
}
```

此 match arm 目前被解析為 `(A | B) if (c | d)`，其中第一個 `|` 是模式上的 or 運算子，第二個是運算式上的 bitwise OR 運算子。因此，為了維持向後相容性，`if` 在兩側（或者說，對於 `|` 的兩種含義）都必須具有比 `|` 更低的優先順序。因此，巢狀在 or-pattern 內的 guard pattern 必須明確加上括號：

```rust
// This is not an or-pattern of guards:
    a if b | c if d
<=> (a if (b | c)) if d

// Instead, write
(a if b) | (c if d)
```

### 在賦值類語境中

Guard 中使用的 `=` 作為賦值運算子，與模式外部用來表示賦值給模式的 `=`（例如在 `if let` 中）之間存在歧義。因此，出現在這些位置頂層的 guard pattern 也必須加上括號：

```rust
// Not allowed:
let x if guard(x) = foo() {} else { loop {} }
if let x if guard(x) = foo() {}
while let x if guard(x) = foo() {}

// Allowed:
let (x if guard(x)) = foo() {} else { loop {} }
if let (x if guard(x)) = foo() {}
while let (x if guard(x)) = foo() {}
```

因此模式的語法變為

> **<sup>Syntax</sup>**\
> _Pattern_ :\
> &nbsp;&nbsp; &nbsp;&nbsp; _PatternNoTopGuard_\
> &nbsp;&nbsp; | _GuardPattern_
>
> _PatternNoTopGuard_ :\
> &nbsp;&nbsp; &nbsp;&nbsp; `|`<sup>?</sup> _PatternNoTopAlt_ ( `|` _PatternNoTopAlt_ )<sup>\*</sup>

其中 `if let` 和 `while let` 運算式現在使用 `PatternNoTopGuard`。`let` 陳述式和函式參數可以繼續使用 `PatternNoTopAlt`。

### Guard 可用的綁定

Guard 條件中唯一可用的綁定為

- 包含該模式配對的外部作用域中的綁定（如果有的話）；以及
- 由 guard pattern _內部_ 的 identifier pattern 所引入的綁定。

這將禁止例如以下的用法：

```rust
// ERROR: `x` bound outside the guard pattern
let (x, y if x == y) = (0, 0) else { /* ... */ }
let [x, y if x == y] = [0, 0] else { /* ... */ }
let TupleStruct(x, y if x == y) = TupleStruct(0, 0) else { /* ... */ }
let Struct { x, y: y if x == y } = Struct { x: 0, y: 0 } else { /* ... */ }

// ERROR: `x` cannot be used by other parameters' patterns
fn function(x: usize, ((y if x == y, _) | (_, y)): (usize, usize)) { /* ... */ }
```

請注意，在上述每個案例中（函式除外），仍然可以將條件移到解構模式之外來達成相同效果：

```rust
let ((x, y) if x == y) = (0, 0) else { /* ... */ }
let ([x, y] if x == y) = [0, 0] else { /* ... */ }
let (TupleStruct(x, y) if x == y) = TupleStruct(0, 0) else { /* ... */ }
let (Struct { x, y } if x == y) = Struct { x: 0, y: 0 } else { /* ... */ }
```

一般而言，guard 可以在不改變語意的情況下「向外移動」，直到到達一個 or-pattern（其中不同分支的條件可能不同），也可以「向內移動」，直到到達其所參照的 identifier 尚未被綁定的層級。

### 作為巨集引數

目前，`if` 在 `pat` 和 `pat_param` fragment 的 follow set 中，因此頂層 guard 無法作為當前版本的引數使用。這與頂層 or-pattern 作為巨集引數的情況相同，guard pattern 將採用相同的方式處理：

1. 更新 `pat` fragment 以接受 `PatternNoTopGuard` 而非 `Pattern`。
2. 引入新的 fragment specifier `pat_no_top_guard`，在所有版本中皆可使用，接受 `PatternNoTopGuard`。
3. 在下一個版本中，再次更新 `pat` fragment 以接受 `Pattern`。

## 缺點

[drawbacks]: #drawbacks

模式配對不再僅限於透過 ADT 的結構屬性、相等性，以及某些基本型別的範圍來進行配對，guard 賦予模式表達對型別任意限制的能力。這無可避免地使模式在實作和概念上都變得更加複雜。

## 理由與替代方案

[rationale-and-alternatives]: #rationale-and-alternatives

### "Or-of-guards" 模式

前面提到，guard 可以在不改變語意的情況下「向外移動」，直到到達 or-pattern：

```rust
    (Ok(Ok(x if x > 0))) | (Err(Err(x if x < 0)))
<=> (Ok(Ok(x) if x > 0)) | (Err(Err(x) if x < 0))
<=> (Ok(Ok(x)) if x > 0) | (Err(Err(x)) if x < 0)
// Cannot move outwards any further, because the conditions are different.
```

在大多數情況下，將 guard 盡可能向外移動是較佳的做法；也就是說，放在整個模式的頂層，或者放在 or-pattern 的某個替代分支的最內層。因此，我們可以選擇限制 guard pattern 只能出現在這些位置。本 RFC 將此稱為「or-of-guards」模式，因為它將 or-pattern 從「對一組模式取 or」改為「對一組可選擇性附加 guard 的模式取 or」。

請注意，目前大多數模式實際上會被解析為只有一個選項的 or-pattern。因此，為了達到強制將 guard 盡可能向外移動的效果，guard 只能出現在具有多於一個選項的 or-pattern 中。

然而，有幾個理由說明為何允許 guard 出現在比嚴格必要更內層的位置可能是有益的。

#### 行為的局部化

有時 guard 只與被配對的大型結構中的一小部分資訊有關。

例如，考慮一個函式，它遍歷客戶訂單列表，並根據客戶的訂閱方案、商品類型、付款資訊及其他各種因素執行不同的操作：

```rust
match order {
    Order {
        // These patterns match based on method calls, necessitating the use of a guard pattern:
        customer: customer if customer.subscription_plan() == Plan::Premium,
        payment: Payment::Cash(amount) if amount.in_usd() > 100,

        item_type: ItemType::A,
        // A bunch of other conditions...
    } => { /* ... */ }
    // Other similar branches...
}
```

在此，模式 `customer if customer.subscription_plan() == Plan::Premium` 有明確的含義：它配對具有 premium 訂閱的客戶。同樣地，`Payment::Cash(amount) if amount.in_usd() > 100` 配對金額大於 100 美元的現金付款。所有與客戶相關的模式行為集中在一處，所有與付款相關的行為在另一處。然而，如果我們將 guard 向外移動以包裹整個 order struct，行為就會分散開來，變得更難理解——尤其是當兩個條件被合併為一個時：

```rust
// The same match statement using or-of-guards.
match order {
    Order {
        customer,
        payment: Payment::Cash(amount),
        item_type: ItemType::A,
        // A bunch of other conditions...
    } if customer.subscription_plan() == Plan::Premium && amount.in_usd() > 100 => { /* ... */ }
    // Other similar branches...
}
```

#### 模式巨集

如果 guard 只能直接出現在 or-pattern 內部，那麼

- 模式巨集可以在頂層發出 guard，但這樣它們只能在 or-pattern 內部被呼叫，否則若巨集定義變更（即使變更為另一個合法的模式！）就有破壞性變更的風險；或者
- 模式巨集不能在頂層發出 guard，迫使巨集作者使用糟糕的變通方法，例如 `(Some(x) if guard(x)) | (Some(x) if false)`。

這也可以被視為前一個論點的特殊情況，因為模式巨集從根本上假設模式可以由可組合的、局部化的部件構建而成。

### Deref 和 Const Pattern 必須是純的，但 Guard 不必

看起來可能有些奇怪：我們明確要求 const pattern 使用純的 `PartialEq` 實作（以及即將到來的 [提案](https://hackmd.io/4qDDMcvyQ-GDB089IPcHGg) 要求 deref pattern 使用純的 `Deref` 實作），卻允許 guard 中存在任意的副作用。根本原因在於，與 const pattern 和提議中的 deref pattern 不同，guard pattern 始終是 refutable 的。

如果沒有 `StructuralPartialEq` 的要求，我們可以撰寫一個始終回傳 `false` 的 `PartialEq` 實作，導致 UB（未定義行為）或無法確保 match 的窮盡性：

```rust
const FALSE: EvilBool = EvilBool(false);
const TRUE: EvilBool = EvilBool(true);

match EvilBool(false) {
    FALSE => {},
    TRUE => {},
}
```

同樣地，使用不純的 deref pattern 提案版本，我們可以撰寫一個交替回傳 `true` 或 `false` 的 `Deref` 實作來產生 UB：

```rust
match EvilBox::new(false) {
    deref!(true) => {} // Here the `EvilBox` dereferences to `false`.
    deref!(false) => {} // And here to `true`.
}
```

然而，這對 guard pattern 來說不是問題，因為它們本來就需要一個 irrefutable 的替代方案。例如，我們可以將 const pattern 的範例用 guard pattern 改寫如下：

```rust
match EvilBool(false) {
    x if x == FALSE => {},
    x if x == TRUE => {},
}
```

但這永遠會是一個編譯錯誤，因為該 `match` 陳述式不再被假定為窮盡的。

## 先前技術

[prior-art]: #prior-art

此功能已在 [Unison](https://www.unison-lang.org/docs/language-reference/guard-patterns/)、[Wolfram](https://reference.wolfram.com/language/ref/Condition.html) 和 [E](<https://en.wikipedia.org/wiki/E_(programming_language)>) 語言中實作。

Guard pattern 也與 Haskell 的 [view patterns](https://ghc.gitlab.haskell.org/ghc/doc/users_guide/exts/view_patterns.html) 非常相似，後者更加強大，且比本 RFC 所提議的 guard pattern 更接近假設中的「`if let` pattern」。

## 未解決問題

[unresolved-questions]: #unresolved-questions

### 在可能的情況下允許不匹配的綁定

理想情況下，使用者應該能夠撰寫類似以下的程式碼

```rust
match Some(0) {
    Some(x if x > 0) | None => {},
    _ => {}
}
```

這對巨集也非常有用，因為它允許

1. 模式巨集自由使用 guard pattern 而不引入新的綁定——使用者不需要為了在 disjunction 中使用模式巨集而知曉這些綁定，且
2. 巨集使用者可以自由地將 guard pattern 傳遞給巨集，即使巨集在 disjunction 中使用該模式。

如前所述，此案例不在本 RFC 的範圍內，因為 `x` 需要在 disjunction 的兩個分支中都被綁定。

#### 可能的設計

[@tmandry 提議](https://github.com/rust-lang/rfcs/pull/3637#issuecomment-2307839511) 將名稱在模式中綁定的規則修改為以下內容：

1. 不變：如果一個名稱在模式的任何部分中被綁定，它會遮蔽該名稱的既有定義。
2. 不變：如果模式所綁定的名稱在主體中被使用，則它必須在 disjunction 的每個分支中都有定義，且在每個分支中型別必須相同。
3. 移除：~~在 disjunction 的一個分支中引入的綁定必須在所有分支中都被引入。~~
4. 新增：如果一個名稱在 disjunction 的多個分支中被綁定，它必須在每個分支中綁定到相同的型別。（目前由規則 2 和 3 的組合來強制執行。）

### 如何稱呼 Guard Pattern

一些可能的名稱：

- 「Guard pattern」對已經熟悉 match arm guard 的使用者來說可能最直覺。這很可能包括正在閱讀本文的所有人，這也是本 RFC 使用該術語的原因。
- 「`if`-pattern」與 or-pattern 的命名方式一致，且顯然與語法相符。這可能是新使用者學習此功能時最直覺的名稱。
- 其他一些可能的名稱：「condition/conditioned pattern」、「refinement/refined pattern」、「restriction/restricted pattern」，或「predicate/predicated pattern」。

[future-possibilities]: #future-possibilities

## 未來可能性

### 允許 `if let`

使用者期望在能撰寫 `if` 的地方也能撰寫 `if let`。在 guard pattern 中允許這樣做會使其功能大幅增強，但也更加複雜。

思考這個問題的一種方式是，模式服務於兩個功能：

1. 精煉（refinement）：refutable pattern 只配對型別值的某個子集。
2. 解構（destructuring）：模式利用該子集中值的共同結構來提取資料。

本文所描述的 guard pattern 提供了 _任意精煉_ 的能力。也就是說，guard pattern 可以根據任意運算式是否求值為 true 來進行配對。

允許 `if let` 則不僅提供任意精煉，還提供 _任意解構_ 的能力。`if let` 模式所綁定的值可以取決於任意運算式的值。
