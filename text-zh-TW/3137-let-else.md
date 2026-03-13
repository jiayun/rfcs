> 本文為 [RFC 3137](https://rust-lang.github.io/rfcs/3137-let-else.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`let-else`
- 開始日期：2021-05-31
- RFC PR：[rust-lang/rfcs#3137](https://github.com/rust-lang/rfcs/pull/3137)
- Rust Issue：[rust-lang/rust#87335](https://github.com/rust-lang/rust/issues/87335)

## 摘要
[summary]: #summary

引入一個新的 `let PATTERN: TYPE = EXPRESSION else DIVERGING_BLOCK;` 語法結構（非正式地稱為 **let-else 陳述句**），作為 if-let 運算式的對應語法。

若從被賦值的運算式中進行模式配對成功，其繫結會被引入*到周圍的作用域中*。若配對不成功，則必須發散（回傳 `!`，例如 return 或 break）。
從技術上來說，let-else 陳述句是可反駁的 `let` 陳述句。
運算式有一些限制，特別是它不能以 `}` 結尾，也不能僅是一個 `LazyBooleanExpression`。

本 RFC 是一個 [2015 年 RFC（pull request 1303）][old-rfc]的現代化版本，提出幾乎相同的功能。

## 動機
[motivation]: #motivation

`let else` 簡化了一些非常常見的錯誤處理模式。
它是 `if let` 的自然對應語法，就像 `else` 之於一般的 `if` 一樣。

[if-let 運算式][if-let]提供了一個簡潔的語法來進行單一模式的模式配對。
這在解包像 `Option` 這樣的型別時特別有用，尤其是那些在特定情境下有明確的「成功」變體但沒有特定「失敗」變體的型別。
然而，if-let 運算式只能在其主體內建立繫結，這可能導致向右偏移、引入過多的巢狀結構，並將條件判斷與錯誤路徑分隔開來。

let-else 陳述句將「失敗」情況移入主體區塊中，同時允許「成功」情況在周圍的上下文中繼續執行，而無需額外的巢狀結構。

let-else 陳述句也比用 `match` 或 if-let 模擬等效模式更為簡潔且自然，後者需要中介繫結（通常使用相同的名稱）。

### 範例

let-else 在處理非 `Option`/`Result` 的列舉時特別有用，因為這些列舉無法使用例如 `ok_or()` 等方法。
考慮以下從作者參與的實際專案中轉錄的範例：

不使用 let-else，如同此程式碼最初的寫法：
```rust
impl ActionView {
    pub(crate) fn new(history: &History<Action>) -> Result<Self, eyre::Report> {
        let mut iter = history.iter();
        let event = iter
            .next()
            // RFC comment: ok_or_else works fine to early return when working with `Option`.
            .ok_or_else(|| eyre::eyre!("Entity has no history"))?;

        if let Action::Register {
            actor: String,
            x: Vec<String>
            y: u32,
            z: String,
        } = event.action().clone() {
            let created = *event.created();
            let mut view = ActionView {
                registered_by: (actor, created),
                a: (actor.clone(), x, created),
                b: (actor.clone(), y, created),
                c: (z, created),
                d: Vec::new(),

                e: None,
                f: None,
                g: None,
            };
            for event in iter {
                view.update(&event)?;
            }

            // more lines omitted

            Ok(view)
        } else {
            // RFC comment: Far away from the associated conditional.
            Err(eyre::eyre!("must begin with a Register action"));
        }
    }
}
```

使用 let-else：
```rust
impl ActionView {
    pub(crate) fn new(history: &History<Action>) -> Result<Self, eyre::Report> {
        let mut iter = history.iter();
        let event = iter
            .next()
            // RFC comment: ok_or_else works fine to early return when working with `Option`.
            .ok_or_else(|| eyre::eyre!("Entity has no history"))?;

        let Action::Register {
            actor: String,
            x: Vec<String>
            y: u32,
            z: String,
        } = event.action().clone() else {
            // RFC comment: Directly located next to the associated conditional.
            return Err(eyre::eyre!("must begin with a Register action"));
        };

        let created = *event.created();
        let mut view = ActionView {
            registered_by: (actor, created),
            a: (actor.clone(), x, created),
            b: (actor.clone(), y, created),
            c: (z, created),
            d: Vec::new(),

            e: None,
            f: None,
            g: None,
        };
        for event in iter {
            view.update(&event)?;
        }

        // more lines omitted

        Ok(view)
    }
}
```

### 使用 `match` 的實際重構

目前可以使用 `match` 運算式來模擬此功能，但在長度和可讀性方面代價顯著。

在作者部分撰寫的一個 HTTP 伺服器程式碼庫中，將一些 if-let 條件重構為提前回傳的 `match` 運算式，產生了 4 處將大型 if-let 區塊改為 `ok_or_else` + `?` 的變更，以及 5 處改為提前回傳的 `match`。
該重構的 commit 在 4111 行 Rust 程式碼的程式碼庫中產生了 +531 −529 行的變更。
最大的區塊有 90 行程式碼得以向左移動，並將其錯誤情況移至條件判斷處，展示了提前回傳對這類程式的價值。

雖然該重構是正面的，但應該注意的是，當作者們還是較不熟練的 Rust 程式設計師時，這些替代方案並不明顯，而且產生的 `match` 程式碼包含語法樣板程式碼（例如區塊），理論上今天可以減少，但也會干擾 rustfmt 的規則：

```rust
let features = match geojson {
    GeoJson::FeatureCollection(features) => features,
    _ => {
        return Err(format_err_status!(
            422,
            "GeoJSON was not a Feature Collection",
        ));
    }
};
```

然而，使用 let-else 可以更簡潔且清楚：

```rust
let GeoJson::FeatureCollection(features) = geojson else {
    return Err(format_err_status!(
        422,
        "GeoJSON was not a Feature Collection",
    ));
};
```

## 教學級說明
[guide-level-explanation]: #guide-level-explanation

在非平凡的程式碼中，當靜態保證無法完全滿足時（例如 I/O、網路或其他情況），一個常見的模式是在可能的情況下先檢查錯誤情況再繼續，並「提前回傳」，透過建構一個錯誤的 `Result` 或空的 `Option`，在「正常路徑」程式碼之前回傳它。

這個模式對電腦沒有實際用途，但對與程式碼互動的人類是有幫助的。
提前回傳有助於透過兩種方式改善程式碼的清晰度：
- 確保回傳的結果在視覺上靠近條件判斷，因為後續的邏輯可能很長。
- 減少向右偏移，因為錯誤回傳現在在區塊中，而非後續邏輯中。

本 RFC 提議 _（Rust 提供）_ 對 `let` 賦值陳述句的擴展來幫助處理此模式，一個 `else { }` 可以跟在模式配對的 `let` 賦值陳述句之後：

```rust
let Some(a) = an_option else {
    // Called if `an_option` is not `Option::Some(T)`.
    // This block must diverge (stop executing the existing context to the parent block or function).
    return;
};

// `a` is now in scope and is the type which the `Option` contained.
```

這是 `if let` 運算式的對應語法，模式配對的運作方式完全相同，只是模式配對的值被賦值到周圍的作用域而非區塊的作用域。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

let-else 是 `match` 的語法糖，其中未配對的情況會發散。
```rust
let pattern = expr else {
    /* diverging expr */
};
```
脫糖為
```rust
let (each, binding) = match expr {
    pattern => (each, binding),
    _ => {
        /* diverging expr */
    }
};
```

大多數運算式都可以放在運算式的位置，但有兩個限制：
1. 不能以 `}` 結尾（在巨集展開之前）。（這類運算式必須放在括號中。）
2. 不能僅是一個惰性布林運算式（`&&` 或 `||`）。（不得為 [`LazyBooleanExpression`][lazy-boolean-operators]。）

雖然允許例如 `if {} else {}` 直接出現在運算式位置在技術上是可行的，但本 RFC 提議為了程式設計師的清晰度而禁止它，以避免如[缺點][drawbacks]一節中討論的 `... else {} else {}` 情況。
布林配對在 let-else 中沒有用處，因此基於[未來可能性][future-possibilities]中提到的原因，惰性布林運算式被禁止。
這些類型的運算式在以較不模糊的方式與括號組合時仍然可以使用，這在兩個運算式限制下是允許的。
巨集展開產生的不可見分組也是允許的，但巨集展開對人類的表示應盡可能在此位置的運算式輸出周圍包含括號（若其以 `}` 結尾的話，或以其他方式顯示不可見分組）。

任何可以放入 if-let 模式位置的可反駁模式都可以放入 let-else 的模式位置。

若模式是不可反駁的，rustc 將發出 `irrefutable_let_patterns` 警告 lint，就像在 `if let` 中使用不可反駁模式一樣。

`else` 區塊必須*發散*，意味著 `else` 區塊必須回傳[永不型別（`!`）][never-type]。
這可以是一個發散的關鍵字（回傳 `!`），例如 `return`、`break`、`continue` 或 `loop { ... }`，一個發散的函式如 `std::process::abort` 或 `std::process::exit`，或者一個 panic。

若模式未配對，運算式不會被消耗，因此任何來自周圍作用域的現有變數都可以像正常情況一樣存取。

對於配對多個變體的模式，例如透過 `|`（or）語法，所有變體必須產生相同的繫結（忽略不均勻模式中的額外繫結），且這些繫結必須全部命名相同。有效範例：
```rust
let MyEnum::VariantA(_, _, x) | MyEnum::VariantB { x, .. } = a else { return; };
```

let-else 不與 if-let 中的 `let` 結合，因為 if-let 實際上不是一個 *let 陳述句*。
若你曾嘗試撰寫類似 `if let p = e else { } { }` 的程式碼，請改用一般的 if-else，寫成 `if let p = e { } else { }`。

### 脫糖範例

```rust
let Some(x) = y else { return; };
```

脫糖為

```rust
let x = match y {
    Some(x) => x,
    _ => {
        let nope: ! = { return; };
        match nope {}
    }
}
```

## 缺點
[drawbacks]: #drawbacks

### 發散區塊

「必須發散」是一個不尋常的要求，在撰寫本文時語言中的其他地方不存在這種要求，對於不熟悉此功能的程式設計師來說，可能難以解釋或導致令人困惑的錯誤。

然而，rustc 確實支援透過型別檢查器以 `!` 或任何其他無居民型別來表示發散，因此實作上不是問題。

### `let PATTERN = if {} else {} else {};`

此功能與一般 if-else 運算式的一個不幸組合是可能出現 `let PATTERN = if { a } else { b } else { c };`。
若有人寫出這樣的程式碼，可能會不清楚，但這不構成語法問題，因為 `let PATTERN = if y { a } else { b };` 應總是被解釋為 `let Enum(x) = (if y { a } else { b });`（仍然是編譯錯誤，因為沒有發散區塊：`error[E0005]: refutable pattern in local binding: ...`），因為編譯器不會將其解釋為 `let PATTERN = (if y { a }) else { b };`，因為 `()` 不是列舉。

這可以透過將運算式位置中的原始 if-else 設為編譯錯誤來克服，而是要求插入括號來消除歧義：
`let PATTERN = (if { a } else { b }) else { c };`。

此限制可以透過在解析後但*巨集展開之前*檢查運算式是否以 `}` 結尾來實現。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

let-else 嘗試盡可能與類似的現有語法保持一致。

從根本上來說，它被視為一個 `let` 陳述句，需要賦值和尾隨的分號。

模式配對與 if-let 的運作方式完全相同，沒有引入新的「否定」模式配對規則。

`&&` 的運算子優先順序被設定為與 if-let 一樣，要求在本 RFC 之前為錯誤的情況被更改為稍有不同的錯誤。
這是為了 let-else 可能的擴展，類似於（尚未實作的）if-else-chains 功能，如[未來可能性][future-possibilities]中更詳細地提到的。
具體來說，雖然以下範例今天是一個錯誤，但根據預設的 `&&` 運算子規則，它會對像 `&&` 鏈接的 if-let-chains 造成問題：

```rust
let a = false;
let b = false;

// The RFC proposes boolean patterns with a lazy boolean operator (&& or ||)
//  be made into a compile error, for potential future compatibility with if-let-chains.
let true = a && b else {
    return;
};
```

運算式不能以 `}` 結尾，以防止 `else {} else {}`（及類似的）混淆，如[缺點][#drawbacks]中所述。

`else` 後面必須跟著一個區塊，如同 `if {} else {}`。此 else 區塊必須是發散的，因為外部上下文無法保證在沒有賦值的情況下安全地繼續執行，且不提供替代賦值語法。

### 替代方案

雖然此功能可以部分地透過 `Option` 和 `Result` 型別上的 `ok_or`/`ok_or_else` 等函式結合 Try 運算子（`?`）來涵蓋，但這些函式不會自動存在於自訂列舉型別上，需要非顯而易見且非平凡的實作，且可能根本無法對應到 `Option`/`Result` 風格的函式（特別是對於「成功」變體取決於上下文且有許多變體的列舉）。
這些函式也不適用於希望回傳 `Option` 或 `Result` 以外內容的程式碼。
此外，這無法涵蓋執行回傳錯誤或針對外部 `try` 區塊以外操作的發散區塊，例如當發散運算式是 `continue e` 或 `break 'outer_loop e` 時。

#### `else` 的命名（`let ... otherwise { ... }`）

一個經常被提議的替代方案是使用與 `else` 不同的關鍵字，例如 `otherwise`。
這應該有助於區分 let-else 陳述句與其他具有區塊和 `else` 的程式碼。

本 RFC 避免這樣做，因為這意味著失去與 if-else 和 if-let-else 的對稱性，且需要新增一個新的關鍵字。
新增一個新的關鍵字可能意味著需要教授更多內容，且可能促進更多圍繞 let-else 語意的特殊處理。

#### 逗號在 else 之前（`, else { ... }`）

另一個與重新命名 `else` 非常相似的提議是在其前面加上某個字元，例如逗號。

新增這樣的額外分隔語法可能會使與具有區塊的運算式的組合更容易閱讀且更少歧義，但在撰寫本文時通常與 Rust 語言的其他部分不一致。

#### 引導語法（`guard let ... {}`）

另一個經常被提議的替代方案是在 let-else 陳述句的開頭新增某種引導語法（通常是額外的關鍵字），以表示它與一般的 `let` 陳述句不同。

新增關鍵字的一個可能好處是，它可以使未來與（尚未實作的）[if-let-chains][] 功能的相似擴展更加直接。
然而，如[未來可能性][future-possibilities]一節中所述，這可能不是必要的。

此替代語法的一個缺點：它會在既不開始包含該繫結的新區塊、也不以 `let` 開頭的情況下引入繫結。
目前在 Rust 中，只有 `let` 陳述句可以在*當前區塊中*引入繫結而不開始新的區塊。
（注意 [`static`][] 和 [`const`][] 是*項目*，可以被前向引用。）
此替代語法可能會使 Rust 開發者更難掃描他們的程式碼中的繫結，因為他們需要同時尋找 `let` 和 `unless let`。
相比之下，let-else 陳述句以 `let` 開頭，且 let-else 陳述句的開頭看起來與一般的 let 繫結完全相同。

此語法在 Swift 程式語言中有先例，Swift 包含一個 [guard-let-else][swift] 陳述句，除了關鍵字的選擇外，大致等同於本提案。

#### `if !let PAT = EXPR { BODY }`

[舊 RFC][old-rfc] 最初透過某種模式否定將此一般功能提議為 `if !let PAT = EXPR { BODY }`。

本 RFC 避免新增任何新的或特殊的模式配對規則。模式配對的運作方式與 if-let 相同。
舊 RFC 中的一般共識也是否定語法遠不如 `if PATTERN = EXPR_WITHOUT_BLOCK else { /* diverge */ };` 清楚，且在該 RFC 的生命週期中途，它被更新為類似於本 RFC 提議的 let-else 語法。

`if !let` 替代語法也會有與 `unless let` 替代語法相同的繫結缺點。

#### `let PATTERN = EXPR else DIVERGING_EXPR;`

一個潛在的替代方案是，不再要求 `let PATTERN = (if { a } else { b }) else { c };` 中的括號，而是將 `else` 的語法更改為不再是一個區塊，而是*任何*發散的運算式，例如 `return`、`break`，或任何發散的區塊。

範例：
```rust
let Some(foo) = some_option else return None;
```

本 RFC 避免這樣做，因為它整體上與 if-else 的 `else` 不一致，後者需要區塊運算式。

這最初在舊 RFC 中被建議，評論位於 https://github.com/rust-lang/rfcs/pull/1303#issuecomment-188526691

#### `else` 區塊的備選賦值

在[原始 RFC][old-rfc] 以及 RFC 外的討論中，多次有人提出以發散區塊的備選賦值替代方案。

本 RFC 避免此提議，因為沒有明確的語法可用於它且與其他現有功能一致。
此外，需要單一備選值的使用案例更為罕見和不尋常，而發散區塊的使用案例非常常見。
本 RFC 認為大多數備選情況使用 `match` 就足夠了或者更好。

一個範例，使用了讓繫結在 `else` 區塊中可見且可賦值的提案。
請注意，這與本 RFC 不相容，且可能無法作為本 RFC 的擴展來新增。

```rust
enum AnEnum {
    Variant1(u32),
    Variant2(String),
}

let AnEnum::Variant1(a) = x else {
    a = 42;
};
```

另一個潛在的備選替代方案：

```rust
enum AnEnum {
    Variant1(u32),
    Variant2(String),
}

let Ok(a) = x else match {
    Err(e) => return Err(e.into()),
}
```

#### 從 `match` 賦值到外部作用域

另一個替代方案是允許從 `match` 內部賦值到外部作用域。

```rust
match thing {
  Happy(x) => let x, // Assigns x to outer scope.
  Sad(y) => return Err(format!("We were sad because of {}", y)),
  Tragic(z) => return Err(format!("We cried hard because of {}", z)),
}
```

然而這不是 if-let 的明顯反面，且會引入 `let` 的全新位置性意義。

#### 模式配對中的 `||`

一個更複雜、更靈活但不太明顯的替代方案是允許在任何模式配對中使用 `||` 作為穿透配對的備選情況。
這樣的功能可能會與 [if-let-chains][] 更直接地互動，但也可以用來允許在 let 陳述句中使用可反駁模式，透過涵蓋列舉的每個可能變體（可能透過使用類似於 `match` 中 `_` 的發散備選區塊）。

例如，涵蓋 let-else 的使用案例：
```rust
let Some(x) = a || { return; };
```

使用備選值：
```rust
let Some(x) = a || b || { return; };
```

結合 if-let-chains 中提議的 `&&`，以下這樣的結構是可以想像的：

```rust
let Enum::Var1(x) = a || b || { return anyhow!("Bad x"); } && let Some(z) = x || y || { break; };
// Complex. Both x and z are now in scope.
```

這不是一個簡單的結構，對新手來說可能相當令人困惑。

話雖如此，這樣的程式碼在今天寫起來也不是非常明顯，讀起來可能同樣令人困惑：
```rust
let x = if let Enum::Var1(v) = a {
    v
} else if let Enum::Var1(v) = b {
    v
} else {
    anyhow!("Bad x")
};
let z = if let Some(v) = x {
    v
} else if let Some(v) = y {
    v
} else {
    break;
};
// Complex. Both x and z are now in scope.
```

如前所述，這是一個更複雜的替代方案，與語言的更多部分互動，且也不是 if-let 運算式的明顯反面。

#### 巨集

另一個被建議的解決方案是建立一個處理此問題的巨集。
在本 RFC 的[先前技術](#prior-art)一節中提到了一個包含此類巨集的 crate。

此 crate 在 Rust crate 生態系統中並未被廣泛使用，在撰寫本文時存在約 6 年的時間內僅有 47k 次下載。

#### 無替代方案

不做任何更改；使用現有語法如 `match`（或 `if let`），如動機範例中所示，或撰寫巨集來簡化程式碼。

## 先前技術
[prior-art]: #prior-art

本 RFC 是一個 [2015 年 RFC（pull request 1303）][old-rfc]的現代化版本。

本 RFC 的許多提議來自該 RFC 及其後續的討論。

Swift 程式語言啟發了 Rust 的 if-let 運算式，也包含一個 [guard-let-else][swift] 陳述句，除了關鍵字的選擇外，大致等同於本提案。

一個實作與本 RFC 非常相似功能的 `guard!` 巨集自 2015 年（舊 RFC 的時期）以來就在 crates.io 上可用。
- [`guard!` 的 Crate][guard-crate]
- [`guard!` 的 GitHub 倉庫][guard-repo]

`match` 替代方案在具有許多可能錯誤條件的 Rust 程式碼專案中相當普遍。

Try 運算子允許在型別僅為 `Option` 和 `Result` 的情況下使用 `ok_or_else` 替代方案，這被認為是慣用的 Rust。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

### 實際中的可讀性

`let ... else { ... };` 在實際程式碼中對人類來說是否足夠清楚，還是需要某種引導語法？

### 與 if-let-chains 的衝突

這是否與 if-let-chains RFC 衝突太多，或反之亦然？

這兩個功能在穩定化時都不應忽略另一個。

### 特殊情況的數量

與其他功能的特殊情況互動是否太多？

### 語法清晰度

語法是否需要被澄清？

本 RFC 有一些稍微不尋常的語法要求。

## 未來可能性
[future-possibilities]: #future-possibilities

### if-let-chains

存在一個針對（在撰寫本文時尚未實作的）稱為 [if-let-chains][] 功能的 RFC：

```rust
if let Some(foo) = expr() && foo.is_baz() && let Ok(yay) = qux(foo) { ... }
```

雖然本 RFC 不引入或提議 let-else 的相同功能，但它嘗試允許其成為未來的可能性，以便與 if-let-chains 保持潛在的未來一致性。

主要障礙是現有的運算子優先順序。
以上述範例為例，使用一般的 `&&` 運算子優先順序規則，它可能會被解析為：
```rust
let Some(foo) = (expr() && foo.is_baz() && let Ok(yay) = qux(foo) else { ... })
```

然而，鑑於在本 RFC 之前此行為的所有現有出現都是型別錯誤，可以避免特定的僅布林情況，從而可以更改解析以為此可能的擴展留下空間。
此布林情況總是等同於較不靈活的 `if` 陳述句，因此不具有用處。

```rust
let maybe = Some(2);
let has_thing = true;

// Always an error regardless, because && only operates on booleans.
let Some(x) = maybe && has_thing else {
    return;
};
```

```rust
let a = false;
let b = false;

// The RFC proposes boolean patterns with a lazy boolean operator (&& or ||)
//  be made into a compile error, for potential future compatibility with if-let-chains.
let true = a && b else {
    return;
};
```

請注意，這在今天也不行，因為布林值是可反駁模式：
```
error[E0005]: refutable pattern in local binding: `false` not covered
 --> src/main.rs:5:9
  |
5 |     let true = a && b;
  |         ^^^^ pattern `false` not covered
  |
  = note: `let` bindings require an "irrefutable pattern", like a `struct` or an `enum` with only one variant
```

### 備選賦值

本 RFC 不建議我們做以下任何一項，但指出它們將是未來的可能性。

若如上述[理由與替代方案][rationale-and-alternatives]中討論的備選賦值是可取的，可以透過幾種不同的方式新增，這裡沒有涵蓋所有潛在方式，但在撰寫本文時最受歡迎的是：

#### let-else-else 鏈

其中模式按順序與 else 後面的每個運算式進行配對，直到一個必需的發散區塊（若模式未配對任何值）。
類似於上述提到的模式配對中 `||` 的替代方案，但限制為僅用於 let-else。

```rust
let Some(x) = a else b else c else { return; };
```

另一種看待 let-else-else 鏈的方式：`match` 陳述句接受一個運算式並對其應用多個模式直到一個配對，而 let-else-else 鏈則接受一個模式並將其應用到多個運算式直到一個配對。

這有一個 or 模式的複雜度問題，運算式可以*輕易*變成指數級的。
（這在帶有守衛的 or 模式中已經是可能的，但這會使其更容易遇到。）

```rust
let A(x) | B(x) = foo() else bar() else { return; };
```

#### let-else-match

其中 `match` 必須涵蓋所有非 let 賦值模式的模式。

```rust
let Ok(a) = x else match {
    Err(e) => return Err(e.into()),
}
```

### 模式配對中的 `||`

`||` 在模式配對中的一個變體仍然可以是一個不衝突的新增，若它被允許是可反駁的，最終產生類似於上述提到的 let-else-else 鏈的結構。這樣它將是對 let-else 的補充而非取代。

```rust
let Some(x) = a || b else { return; };
```

### if-let 中的 let-else

本 RFC 自然帶來了一個問題：let-else 是否應該被允許在 if-let 中的 `let` 位置，建立一個可能令人困惑且閱讀不佳的結構：

```rust
if let Some(x) = y else { return; } {
    // I guess this RFC had it coming for it
}
```

然而，由於 if-let 中的 `let` 是 if-let 運算式的一部分，而不是實際的 `let` 陳述句，這必須被明確允許。本 RFC 不提議允許此功能。相反，Rust 應避免允許此功能，因為它在語法上閱讀起來令人困惑，且其功能類似於 `if let p = e { } else { }` 但有更多缺點。

[`const`]: https://doc.rust-lang.org/reference/items/constant-items.html
[`static`]: https://doc.rust-lang.org/reference/items/static-items.html
[expressions]: https://doc.rust-lang.org/reference/expressions.html#expressions
[guard-crate]: https://crates.io/crates/guard
[guard-repo]: https://github.com/durka/guard
[if-let]: https://rust-lang.github.io/rfcs/0160-if-let.html
[if-let-chains]: https://rust-lang.github.io/rfcs/2497-if-let-chains.html
[lazy-boolean-operators]: https://doc.rust-lang.org/reference/expressions/operator-expr.html#lazy-boolean-operators
[never-type]: https://doc.rust-lang.org/std/primitive.never.html
[old-rfc]: https://github.com/rust-lang/rfcs/pull/1303
[swift]: https://developer.apple.com/library/prerelease/ios/documentation/Swift/Conceptual/Swift_Programming_Language/ControlFlow.html#//apple_ref/doc/uid/TP40014097-CH9-ID525
