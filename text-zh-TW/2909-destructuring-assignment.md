> 本文為 [RFC 2909](https://rust-lang.github.io/rfcs/2909-destructuring-assignment.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`destructuring_assignment`
- 開始日期：2020-04-17
- RFC PR：[rust-lang/rfcs#2909](https://github.com/rust-lang/rfcs/pull/2909)
- Rust Issue：[rust-lang/rust#71126](https://github.com/rust-lang/rust/issues/71126)
- 概念驗證：[rust-lang/rust#71156](https://github.com/rust-lang/rust/pull/71156)

## 摘要
[summary]: #summary

我們允許在賦值時進行解構，如同在 `let` 宣告中一樣。例如，以下寫法現在是合法的：

```rust
(a, (b.x.y, c)) = (0, (1, 2));
(x, y, .., z) = (1.0, 2.0, 3.0, 4.0, 5.0);
[_, f, *baz(), a[i]] = foo();
[g, _, h, ..] = ['a', 'w', 'e', 's', 'o', 'm', 'e', '!'];
Struct { x: a, y: b } = bar();
Struct { x, y } = Struct { x: 5, y: 6 };
```

這使得賦值與 `let` 宣告保持一致，因為後者已經允許解構。這將簡化並改善涉及可變性的慣用程式碼。

## 動機
[motivation]: #motivation

解構賦值提高了語言的一致性，因為賦值通常被預期應與變數宣告有類似的行為。此功能的目標是提升慣用 Rust 程式碼的清晰度和簡潔性，主要用於使用可變性的程式碼中。此功能[在 Rust 開發者中被高度期望](https://github.com/rust-lang/rfcs/issues/372)。

## 導覽級說明
[guide-level-explanation]: #guide-level-explanation

你可以在賦值時解構一個值，就像宣告變數時一樣。範例請參閱[摘要](#Summary)。以下結構可以被解構：

- 元組。
- 切片。
- 結構體（包含 unit struct 和 tuple struct）。
- 列舉的唯一變體。

你可以像在一般的宣告模式中一樣，使用 `_` 和 `..` 來忽略某些值。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

此處描述的功能已作為概念驗證實作完成
(https://github.com/rust-lang/rust/pull/71156)。它基本上遵循了 [@Kimundi 的建議](https://github.com/rust-lang/rfcs/issues/372#issuecomment-214022963)和 [@drunwald 的建議](https://github.com/rust-lang/rfcs/issues/372#issuecomment-262519146)。

Rust 編譯器已經能夠解析賦值左側的複雜運算式，但除了在稍後的編譯階段發出錯誤外，並未對其進行處理。我們提議對賦值左側的若干類別的運算式添加特殊處理，使其按照解構賦值的方式運作：即將賦值的左側視為模式。實際上直接在賦值左側支援模式會顯著增加 Rust 語法的複雜度，且目前不確定這在技術上是否可行。相反地，處理某些類別的運算式要簡單得多，而且對使用者來說是無法區分的，因為使用者會因為運算式被脫糖為模式而收到模式導向的診斷訊息。

為了更精確地描述解構賦值的上下文，我們添加了一類新的運算式，稱為「被賦值運算式」（assignee expressions）。被賦值運算式類似於[位置運算式](https://doc.rust-lang.org/reference/expressions.html#place-expressions-and-value-expressions)（又稱「lvalues」），它們參考代表記憶體位置的運算式，但只能出現在賦值的左側（不同於位置運算式）。每個位置運算式也是一個被賦值運算式。

被賦值運算式的類別以歸納方式定義：

- 位置：`place`。
- 底線：`_`。
- 元組：`(assignee, assignee, assignee)`、`(assignee, .., assignee)`、`(.., assignee, assignee)`、`(assignee, assignee, ..)`。
- 切片：`[assignee, assignee, assignee]`、`[assignee, .., assignee]`、`[.., assignee, assignee]`、`[assignee, assignee, ..]`。
- Tuple struct：`path(assignee, assignee, assignee)`、`path(assignee, .., assignee)`、`path(.., assignee, assignee)`、`path(assignee, assignee, ..)`。
- 結構體：`path { field: assignee, field: assignee }`、`path { field: assignee, field: assignee, .. }`。
- Unit struct：`path`。

位置運算式「賦值或複合賦值運算式的左運算元。」（同上）被修改為「複合賦值運算式的左運算元。」，而「賦值運算式的左運算元。」現在是一個被賦值運算式。

總體思路是，我們將如下所示對複雜賦值進行脫糖。

```rust
(a, b) = (3, 4);

[a, b] = [3, 4];

Struct { x: a, y: b } = Struct { x: 3, y: 4};

// 脫糖為：

{
    let (_a, _b) = (3, 4);
    a = _a;
    b = _b;
}

{
    let [_a, _b] = [3, 4];
    a = _a;
    b = _b;
}

{
    let Struct { x: _a, y: _b } = Struct { x: 3, y: 4};
    a = _a;
    b = _b;
}
```

請注意，脫糖確保了解構賦值與一般賦值一樣，是一個運算式。

我們支援以下類別的運算式：

- 元組。
- 切片。
- 結構體（包含 unit struct 和 tuple struct）。
- 列舉的唯一變體。

在脫糖過程中，我們將運算式 `(a, b)` 轉換為類似的模式 `(_a, _b)`（其識別符是全新的，因此不會與現有變數衝突）。一個良好的附帶效果是，我們繼承了一般模式配對的診斷訊息，因此使用者可以受益於現有的解構宣告診斷。

巢狀結構也可以被解構，例如：

```rust
let (a, b, c);
((a, b), c) = ((1, 2), 3);

// 脫糖為：

let (a, b, c);
{
    let ((_a, _b), _c) = ((1, 2), 3);
    a = _a;
    b = _b;
    c = _c;
};
```

我們也允許任意加上括號，如同模式一般，不過不必要的括號會觸發 `unused_parens` lint。

請注意，`#[non_exhaustive]` 必須被正確考慮：標記為 `#[non_exhaustive]` 的列舉不能對其變體進行解構，而標記為 `#[non_exhaustive]` 的結構體只能使用 `..` 來解構。

模式必須是不可反駁的（irrefutable）。特別是，只有長度在編譯時已知的切片模式，以及一般的切片 `[..]` 可以用於解構賦值。

不同於一般的 `let` 綁定，預設綁定模式（default binding modes）*不*適用於脫糖後的解構賦值，因為這會導致反直覺的行為，畢竟脫糖是實作細節。

### 診斷

值得明確指出的是，在實作中，報告的診斷訊息是模式診斷：也就是說，由於脫糖無論如何都會發生，訊息會暗示賦值的左側是一個真正的模式（即運算式被轉換成的那個模式）。例如：

```rust
[*a] = [1, 2]; // error: pattern requires 1 element but array has 2
```

雖然 `[*a]` 嚴格來說不是一個模式，但在此上下文中它的行為類似於模式。我們認為這會帶來更好的使用者體驗，因為直覺上解構賦值的左側「在精神上」就像一個模式，但這在技術上是不正確的：我們應該注意這不會導致誤導性的診斷訊息。

### 底線與省略號

在模式中，我們可以使用 `_` 和 `..` 來忽略某些值，而不進行綁定。雖然範圍模式已經有對應的範圍運算式，但底線萬用字元模式目前沒有對應的運算式。因此我們添加了一個，但它只允許出現在賦值的左側：任何其他用途都會產生與目前 `_` 作為運算式的無效使用相同的「保留識別符」錯誤。其結果是，以下寫法變為合法：

```rust
_ = 5;
```

功能性記錄更新語法（即 `..x`）在解構賦值中是被禁止的，因為我們認為在這種情境下沒有合理且明確的語義。如果未來找到使用場景，此限制可以放寬。

脫糖將 `_` 運算式視為 `_` 模式，將完全空的範圍 `..` 視為 `..` 模式。不會產生對應的賦值。例如：

```rust
let mut a;
(a, _) = (3, 4);
(.., a) = (1, 2, 3, 4);

// 脫糖為：

{
    let (_a, _) = (3, 4);
    a = _a;
}

{
    let (.., _a) = (1, 2, 3, 4);
    a = _a;
}
```

切片和結構體也是類似的處理方式。

### 不支援的模式

我們不支援以下在解構賦值中的「模式」：

- `&x = foo();`。
- `&mut x = foo();`。
- `ref x = foo();`。
- `x @ y = foo()`。
- （`box` 模式，已棄用。）

這主要是為了可學習性：`&` 的行為對新手來說已經可能有些令人困惑，因為它在運算式和模式中有不同的含義。在解構賦值中，賦值的左側由子*運算式*組成，但其行為直覺上像模式，因此 `&` 及其相關語法應該表示什麼並不明確。我們認為允許這些情況會造成更多的困惑而非幫助。同樣地，雖然為解構賦值中的 `@` 綁定賦予合理的含義並非不可想像，但我們認為在此上下文中它們充其量只會令人困惑。相反地，解構元組、切片或結構體是非常自然的，我們不預期會造成混淆。

我們的實作與未來允許這些模式在解構賦值中使用是向前相容的，因此一開始不允許它們並不會有任何損失。

此外，我們不提供以下模式的對應項，因為它們在此上下文中沒有意義：

- 字面值模式。
- 範圍模式。
- Or 模式。

因此，字面值、位元 OR 和範圍運算式（`..`、`..=`）不允許出現在解構賦值的左側。

### 複合解構賦值

我們禁止複合解構賦值，即針對 `+=`、`*=` 等運算子的解構。這既是為了簡單性，也因為存在沒有明顯答案的相關設計問題，例如這可能如何與運算子的自定義實作互動。

### 賦值順序

賦值的右側總是先被求值。然後，賦值按從左到右的順序執行。請注意，左側的組成運算式可能是複雜的，而不僅僅是識別符。

在宣告中，每個識別符最多只能被綁定一次。也就是說，以下是無效的：

```rust
let (a, a) = (1, 2);
```

對於解構賦值，我們目前允許包含相同識別符的賦值。但是，這些會觸發「未使用的賦值」警告。

```rust
(a, a) = (1, 2); // warning: value assigned to `a` is never read
assert_eq!(a, 2);
```

我們可以嘗試明確禁止這種情況。然而，所選擇的行為可以從兩個方面來論證：
- 解構賦值總是可以被寫成一系列賦值，因此此行為與其展開形式一致。
- 一般來說，我們無法判斷何時進行了重疊的賦值，因此該錯誤會是不可靠的。以下範例說明了這一點：

```rust
fn foo<'a>(x: &'a mut u32) -> &'a mut u32 {
    x
}

fn main() {
    let mut x: u32 = 10;
    // 在這個例子中，我們無法判斷是否賦值給了同一個變數。
    (*foo(&mut x), *foo(&mut x)) = (5, 6);
    assert_eq!(x, 6);
}
```

因此我們認為 lint 更為合適。

## 缺點
[drawbacks]: #drawbacks

- 可以說此功能增加了語言的表面積，從而增加了複雜度。然而，我們認為透過減少意外行為，它實際上降低了使用者感受到的語言複雜度。
- 這些變更可能會導致一些令人困惑的診斷訊息。然而，我們在測試期間未發現此類問題，且無論如何都可以在穩定化之前解決。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

如我們上述所論證的，我們相信此變更提高了 Rust 的感知一致性，並改善了存在可變性時的慣用程式碼，且實作簡單且直覺。

過去有一個潛在的替代方案是允許賦值左側使用任意模式，但如上所述以及[在此討論串中的廣泛討論](https://github.com/rust-lang/rfcs/issues/372)，很難看出這在實務上如何運作（特別是對於不僅僅涉及識別符的複雜左側），而且也不清楚這會有什麼優勢。

另一個被建議的替代方案是引入一個新的關鍵字，用於在 `let` 變數宣告中指示對現有運算式的賦值。例如，類似以下的寫法：

```rust
let (a, reassign b) = expr;
```

這有一個優點，即我們可以重用現有的模式基礎設施。然而，它有以下缺點，我們認為這使其不如我們的提案：

- 它需要一個新的關鍵字或重載現有關鍵字，兩者都有語法和語義上的額外負擔。
- 它需要使用者學習：相反地，我們認為使用者自然會嘗試用我們已經提出的語法進行解構賦值，因此不需要額外學習。
- 它改變了 `let` 的含義（此前僅與綁定新變數相關聯）。
- 為了一致性，我們應該允許 `let reassign x = value;`，這引入了另一種簡單寫 `x = value;` 的方式。
- 它更長且不比提議的語法更具可讀性。

## 先前技術
[prior-art]: #prior-art

最具說服力的先前技術是 Rust 本身，它已經允許解構宣告。直覺上，宣告是一個同時引入新綁定的賦值。因此，賦值在可能的情況下應該與宣告有類似的行為似乎是顯而易見的。然而，也有許多允許解構宣告的語言同樣支援解構賦值。

- JavaScript
[支援解構賦值](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Operators/Destructuring_assignment)。
- Python [支援解構賦值](https://blog.tecladocode.com/destructuring-in-python/)。
- Perl
[支援解構賦值](https://perl6advent.wordpress.com/2017/12/05/day-5-destructure-your-arguments-with-perl-6-signatures/)。
- 以此類推...

一般而言，支援解構宣告的語言也會支援解構賦值。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無。

## 未來可能性
[future-possibilities]: #future-possibilities

- 此實作已經支援目前在 Rust 中有意義的每一類運算式的解構。此功能自然應該擴展到任何有意義的新運算式類別。
- 未來允許[複合解構賦值](#Compound-destructuring-assignment)可能是有意義的，不過我們將此問題推遲到後續討論。
- 未來允許 [`ref` 和 `&`](#Unsupported-patterns) 可能是有意義的。
- [有人建議](https://github.com/rust-lang/rfcs/issues/372#issuecomment-365606878)可以允許混合宣告與賦值，如以下所示：

```rust
let a;
(a, let b) = (1, 2);
assert_eq!((a, b), (1, 2));
```

我們在此不深入探討，但請注意這與我們的脫糖是相容的。
