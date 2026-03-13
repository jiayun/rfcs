> 本文為 [RFC 1445](https://rust-lang.github.io/rfcs/1445-restrict-constants-in-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `structural_match`
- Start Date: 2015-02-06
- RFC PR: [rust-lang/rfcs#1445](https://github.com/rust-lang/rfcs/pull/1445)
- Rust Issue: [rust-lang/rust#31434](https://github.com/rust-lang/rust/issues/31434)

## 摘要
[summary]: #summary

目前的編譯器實作了比原本預期更為寬泛的模式比對語意。本 RFC 引入數種機制來收斂這些語意，而不會（或幾乎不會）破壞現有程式碼：

- 引入一個功能閘控屬性 `#[structural_match]`，可以應用於 struct 或 enum `T`，表示型別 `T` 的常數可以在模式中使用。
- 讓 `#[derive(Eq)]` 自動為其裝飾的 struct 或 enum 加入此屬性。**自動插入的屬性不需要啟用功能閘控。**
- 在將 struct 或 enum 型別的常數展開為等效模式時，要求該 struct 或 enum 型別必須附有 `#[structural_match]`。內建型別的常數則永遠可以展開。

這些變更的實際效果是：除非常數的型別是內建型別（如 `i32` 或 `&str`），或是使用者自定義且 `Eq` 是**衍生**（而非僅僅*實作*）的型別，否則將禁止在模式中使用常數。

需要明確的是，`#[structural_match]` 屬性**永遠不打算穩定化**。這項變更的目的是將常數模式限制在目前大家都能接受的情況下。之後我們可以進一步討論，找出長期最佳語意。

由於編譯器目前接受任意的常數模式，這在技術上是一項向下不相容的變更。然而，本 RFC 的設計意味著使用常數模式的現有程式碼通常可以「直接運作」。這項變更的理由是，它釐清了 [RFC 1122 所述的「未規範語言語意」條款][ls]。使用原型實作進行的[近期 crater 執行][crater]發現了 6 個退化案例。

[crater]: https://gist.github.com/nikomatsakis/e714e4a824527e0ce5c9

**注意：** 此議題也在 [internals 討論串][internals thread]中討論過。該串的主要論點已摘要整理於行內或替代方案中。

[ls]: https://github.com/rust-lang/rfcs/blob/master/text/1122-language-semver.md#underspecified-language-semantics
[crater run]: https://gist.github.com/nikomatsakis/26096ec2a2df3c1fb224
[internals thread]: https://internals.rust-lang.org/t/how-to-handle-pattern-matching-on-constants/2846

## 動機
[motivation]: #motivation

編譯器目前允許在模式中使用任何種類的常數。然而，這種模式的*含義*頗具爭議：編譯器目前實作的語意[於 2014 年 7 月採用](https://github.com/rust-lang/rust/pull/15650)，從未被廣泛討論，也未經過 RFC 流程。此外，當時的討論主要聚焦於實作層面的考量，忽略了潛在的語意風險。

### 語意相等性 vs 結構相等性

考慮以下程式，它在模式中引用了一個常數值：

```rust
struct SomeType {
    a: u32,
    b: u32,
}

const SOME_CONSTANT: SomeType = SomeType { a: 22+22, b: 44+44 };

fn test(v: SomeType) {
    match v {
        SOME_CONSTANT => println!("Yes"),
        _ => println!("No"),
    }
}
```

問題在於：我們期望這個 match 到底做什麼？主要有兩種可能性：語意相等性和結構相等性。

**語意相等性。** 語意相等性表示，如果 `v == SOME_CONSTANT`，那麼模式 `SOME_CONSTANT` 就比對到值 `v`。換句話說，上面的 `match` 陳述式等同於一個 `if`：

```rust
if v == SOME_CONSTANT {
    println!("Yes")
} else {
    println!("No");
}
```

在語意相等性下，上述程式不會編譯，因為 `SomeType` 沒有實作 `PartialEq` trait。

**結構相等性。** 在結構相等性下，如果 `v` 的所有欄位都（結構上）相等，則 `v` 比對到模式 `SOME_CONSTANT`。基本型別如 `u32` 在代表相同值時結構上相等（但關於浮點數型別如 `f32` 和 `f64`，請見後文討論）。這表示上面的 `match` 陳述式大致等同於以下 `if`（忽略私有性問題）：

```rust
if v.a == SOME_CONSTANT.a && v.b == SOME_CONSTANT.b {
    println!("Yes")
} else {
    println!("No");
}
```

結構相等性基本上表示「如果兩個東西的欄位結構上相等，它們就結構上相等」。這類似於所有人都在所有型別上使用 `#[derive(PartialEq)]` 所得到的相等性。注意，結構相等性定義的相等性與 `==` 運算子完全不同，後者繫結於 `PartialEq` trait。也就是說，兩個*語意上不相等*的值可能*結構上相等*（一個可能發生這種情況的例子是浮點數值 `NaN`）。

**目前的語意。** 編譯器目前的語意基本上是結構相等性，但在浮點數的情況下，可以說更接近語意相等性（詳情見後文）。特別是，當常數出現在模式中時，編譯器首先將該常數求值為具體值。所以我們會把以下表達式：

```rust
const SOME_CONSTANT: SomeType = SomeType { a: 22+22, b: 44+44 };
```

化簡為值 `SomeType { a: 44, b: 88 }`。然後我們展開模式 `SOME_CONSTANT`，就好像你在原位輸入了這個值（嗯，幾乎是這樣，請繼續閱讀關於私有性的一些複雜情況）。因此上面的 match 陳述式等同於：

```rust
match v {
    SomeType { a: 44, b: 88 } => println!(Yes),
    _ => println!("No"),
}
```

### 目前方法的缺點

既然編譯器已經有了定義好的語意，合理的問題是：我們為什麼要改變它？主要有兩個缺點：

1. **沒有抽象邊界。** 目前的方法不允許型別為自身定義相等性的含義（至少在可以用常數建構的情況下不行）。
2. **擴展到關聯常數有困難。** 目前的方法不允許在 match 陳述式中使用關聯常數或泛型整數。

#### 缺點：弱化的抽象邊界

結構相等性最大的問題是它引入了兩種不同的相等性概念：基於 `PartialEq` trait 的 `==` 運算子，以及基於內建結構遞迴的模式比對。這對依賴 `PartialEq` 來定義相等性的使用者自定義型別會造成問題。換句話說，**使用者自定義型別不再能夠完全定義相等性的含義**（至少在可以用常數建構的情況下不行）。此外，由於內建結構遞迴不考慮私有性，`match` 陳述式現在可以被用來**觀察私有欄位**。

**範例：正規化的時間長度。** 考慮一個簡單的 duration 型別：

```rust
#[derive(Copy, Clone)]
pub struct Duration {
    pub seconds: u32,
    pub minutes: u32,
}
```

假設這個 `Duration` 型別希望表示一段時間，但也希望保留這段時間是用秒還是分鐘表示的。換句話說，60 秒和 1 分鐘是相等的值，但我們不想把 60 秒正規化為 1 分鐘；也許是因為它來自使用者輸入，我們希望保留使用者選擇的表達方式。

我們可能會這樣實作 `PartialEq`（實際上 `PartialEq` trait 略有不同，但你可以理解大意）：

```rust
impl PartialEq for Duration {
    fn eq(&self, other: &Duration) -> bool {
        let s1 = (self.seconds as u64) + (self.minutes as u64 * 60);
        let s2 = (other.seconds as u64) + (other.minutes as u64 * 60);
        s1 == s2
    }
}
```

現在假設我有一些常數：

```rust
const TWENTY_TWO_SECONDS: Duration = Duration { seconds: 22, minutes: 0 };
const ONE_MINUTE: Duration = Duration { seconds: 0, minutes: 1 };
```

然後我用這些常數寫一個 match 陳述式：

```rust
fn detect_some_case_or_other(d: Duration) {
    match d {
        TWENTY_TWO_SECONDS => /* do something */,
        ONE_MINUTE => /* do something else */,
        _ => /* do something else again */,
    }
}
```

這段程式碼很可能有 bug。我可能原本是想使用 `Duration` 定義的相等性概念，即秒和分鐘被正規化。但我看到的不是這個行為——而是使用純粹的結構比對。更糟的是，這意味著程式碼在我的本地測試中可能會正常運作，因為我喜歡說「一分鐘」，但在我向客戶展示時就會出錯，因為她喜歡寫「60 秒」。

**範例：浮點數。** 另一個例子是浮點數。考慮 `0.0` 和 `-0.0` 的情況：這兩個值是不同的，但它們通常表現相同；以至於它們比較時相等（即 `0.0 == -0.0` 為 `true`）。因此，類似下面的程式碼：

```rust
match some_computation() {
    0.0 => ...,
    x => ...,
}
```

很可能並不打算區分零和負零。事實上，在今天的編譯器中，match *會*將 `0.0` 和 `-0.0` 比較為相等。只是我們沒有把這種特殊待遇延伸到使用者自定義型別。

**範例：觀察私有欄位。** 目前的常數展開程式碼不考慮私有性。換句話說，常數被展開成等效的模式，但這些模式可能是因為私有性規則而讓使用者無法手動輸入的。考慮一個模組：

```rust
mod foo {
    pub struct Foo { b: bool }
    pub const V1: Foo = Foo { b: true };
    pub const V2: Foo = Foo { b: false };
}
```

注意這裡有一個抽象邊界：`b` 是私有欄位。但現在如果我從另一個模組寫程式碼對 `Foo` 型別的值進行比對，這個抽象邊界就被穿透了：

```rust
fn bar(f: x::Foo) {
    // rustc 知道這是完整的，因為它把 `V1` 展開為等效模式；
    // 這些模式你手動無法寫出來！
    match f {
        x::V1 => { /* 此外，現在我們知道 f.b 為 true */ }
        x::V2 => { /* 這裡我們知道它為 false */ }
    }
}
```

注意，因為 `Foo` 沒有實作 `PartialEq`，僅僅能存取 `V1` 並不能讓我們觀察到 `f.b` 的值。（即使 `Foo` *有*實作 `PartialEq`，那個實作也可能不讀取 `f.b`，所以我們仍然無法觀察到它的值。）

**更多範例。** 這裡有許多可能的例子。例如，使用不分大小寫比較的字串（但保留原始大小寫供參考），例如檔案系統中使用的字串。提取較大值的子部分的視圖（因此只應比較該子部分）。諸如此類。

#### 缺點：擴展到關聯常數和泛型整數有困難

將常數重寫為模式需要我們在完整性檢查時能夠**完全求值**該常數。對於關聯常數和型別層級整數，這是不可能的——我們必須等到單態化時。考慮：

```rust
trait SomeTrait {
    const A: bool;
    const B: bool;
}

fn foo<T:SomeTrait>(x: bool) {
    match x {
        T::A => println!("A"),
        T::B => println!("B"),
    }
}

impl SomeTrait for i32 {
    const A: bool = true;
    const B: bool = true;
}

impl SomeTrait for u32 {
    const A: bool = true;
    const B: bool = false;
}
```

這個 match 是完整的嗎？它是否包含無效程式碼？答案當然取決於 `T=i32` 還是 `T=u32`。

### 目前方法的優點

然而，結構相等性也有許多優點：

**更好的最佳化。** 最大的「優點」之一是它可以潛在地實現良好的最佳化。例如，給定以下這樣的常數：

```rust
struct Value { x: u32 }
const V1: Value = Value { x: 0 };
const V2: Value = Value { x: 1 };
const V3: Value = Value { x: 2 };
const V4: Value = Value { x: 3 };
const V5: Value = Value { x: 4 };
```

以及如下的 match 模式：

```rust
match v {
    V1 => ...,
    ...,
    V5 => ...,
}
```

由於模式比對總是一個結構提取值的過程，我們可以將其編譯為讀取欄位 `x`（一個 `u32`）並對該值進行適當 switch 的程式碼。語意相等性可能需要更保守的編譯策略。

**更好的完整性和無效程式碼檢查。** 同樣地，我們可以進行更徹底的完整性和無效程式碼檢查。例如，如果我有一個這樣的 struct：

```rust
struct Value { field: bool }
const TRUE: Value { field: true };
const FALSE: Value { field: false };
```

以及如下的 match 模式：

```rust
match v { TRUE => .., FALSE => .. }
```

我們可以證明這個 match 是完整的。同樣地，我們可以證明以下 match 包含無效程式碼：

```rust
const A: Value { field: true };
match v {
    TRUE => ...,
    A => ...,
}
```

同樣地，某些替代方案可能不允許這樣做。（但請注意缺點部分，其中也提出了完整性檢查的問題。）

**無引數變體和常數（更加）等效。** 目前，至少在模式比對方面，enum 變體和常數之間存在一種等效性。考慮一個類 C 的 enum：

```rust
enum Modes {
    Happy = 22,
    Shiny = 44,
    People = 66,
    Holding = 88,
    Hands = 110,
}

const C: Modes = Modes::Happy;
```

現在如果我對 `Modes::Happy` 進行比對，那是對 enum 變體進行比對，在我下面討論的*所有*提案中，它都會檢查被比對值的實際變體（無論 `Modes` 是否實作 `PartialEq`，這裡它沒有實作）。另一方面，如果對 `C` 進行比對需要 `PartialEq` 的實作，那麼它就是非法的。因此，對 *enum 變體*進行比對與對*常數*進行比對是不同的。

## 詳細設計
[design]: #detailed-design

本 RFC 的目標不是在語意相等性和結構相等性之間做出選擇。而是將模式比對限制在兩者行為大致相同的型別子集上。

### structural match 屬性

我們將引入一個屬性 `#[structural_match]`，可以應用於 struct 和 enum 型別。此屬性的顯式使用（自然地）將受到功能閘控。在將常數值轉換為模式時，如果常數是 struct 或 enum 型別，我們將檢查 struct 上是否存在此屬性——如果存在，我們將像今天一樣轉換該值。如果不存在，我們將回報錯誤，指出 struct/enum 值不能在模式中使用。

### `#[derive(Eq)]` 的行為

在衍生 `Eq` trait 時，我們將為相關型別加入 `#[structural_match]`。以這種方式加入的屬性將**豁免於功能閘控**。

### 完整性和無效程式碼檢查

為了完整性和無效程式碼檢查的目的，我們將以「不透明」的方式處理使用者自定義的 struct。這是為了允許未來採用語意相等性語意，因為在那種情況下，我們不能依賴 `Eq` 被正確實作（例如，它可能總是返回 `false`，無論提供給它什麼值，儘管它不應該這樣）。這個變更的影響尚未被評估，但預期**非常**小，因為在實際中，使用使用者自定義的常數成功建立一個完整的 match 相當具有挑戰性，除非它們是類似 newtype 包裝的 bool 這樣的簡單東西（在那種情況下，你可以更新程式碼使用更擴展的模式）。

同樣地，無效程式碼檢測應該以保守的方式處理常數。也就是說，我們可以識別如果有兩個使用相同常數的分支，第二個是無效程式碼，即使可能兩個都不匹配（例如 `match foo { C => _, C => _ }`）。我們對兩個不同的常數不做任何假設，即使我們可以具體地將它們求值為相同的值。

一個**未解決的問題**（下面有描述）是對於不涉及使用者自定義型別的常數應該採取什麼行為。在那裡，`Eq` 的定義完全在我們的控制之下，我們知道它與結構相等性相符，因此如果需要，我們可以保留目前的積極分析。

### 階段性

我們不會立即做出這項變更。相反地，至少在一個發布週期內，對缺少 `#[structural_match]` 的 struct 型別進行模式比對的使用者將收到即將破壞的警告。

## 缺點
[drawbacks]: #drawbacks

這是一項破壞性變更，意味著有些人可能需要修改他們的程式碼。然而，這被認為極不可能，因為這些使用者必須對無法比較相等性的常數進行模式比對（這在任何情況下都可能是一個 bug）。

## 替代方案
[alternatives]: #alternatives

**限制比對到內建型別。** 本 RFC 的早期版本將比對限制在整數等內建型別（以及整數的 tuple）。本 RFC 是對此的泛化，也包含了衍生 `Eq` 的 struct 型別。

**接受目前的語意（結構相等性）。** 自然地，我們可以選擇保持現有語意。優點和缺點在上面已有討論。

**接受語意相等性。** 我們可以選擇直接邁向「語意相等性」。然而，將語意重置到一個大家都能接受的基準點，然後從那個基準點延伸，似乎更好。此外，直接採用語意相等性將是一項風險更大的破壞性變更，因為它可能悄悄地改變現有程式的語意（而目前的提案只會導致編譯失敗，不會改變現有程式的執行結果）。

## 討論串摘要

本節摘要了在 [internals 討論串][internals thread]中提出的與模式相關但似乎不適合放在其他地方的各種論點。

**多載模式。** 某些語言，尤其是 Scala，允許多載模式。這與「語意相等性」相關，因為它涉及在編譯時執行自定義的使用者提供程式碼。

**模式同義詞。** Haskell 提供了一個稱為「模式同義詞」的功能，[有人認為](https://internals.rust-lang.org/t/how-to-handle-pattern-matching-on-constants/2846/39?u=nikomatsakis)目前對模式的處理可以被視為類似的功能。這可能是真的，但模式中的常數缺少模式同義詞的許多重要功能，例如綁定，如[此回應中所討論的](https://internals.rust-lang.org/t/how-to-handle-pattern-matching-on-constants/2846/48?u=nikomatsakis)。作者認為模式同義詞可能是個有用的功能，但最好將其設計為一流功能，而不是將常數改造為此目的。

## 未解決的問題
[unresolved]: #unresolved-questions

**內建型別的完整性等問題如何處理？** 即使忽略使用者自定義型別，關於任何種類常數的完整性檢查也存在複雜性，與關聯常數和其他可能的未來擴展相關。例如，以下程式碼[無法編譯](http://is.gd/PJjNKl)，因為它包含無效程式碼：

```rust
const X: u64 = 0;
const Y: u64 = 0;
fn bar(foo: u64) {
    match foo {
        X => { }
        Y => { }
        _ => { }
    }
}
```

然而，我們無法在更泛型的上下文中執行這樣的分析，例如使用關聯常數時：

```rust
trait Trait {
    const X: u64;
    const Y: u64;
}

fn bar<T:Trait>(foo: u64) {
    match foo {
        T::X => { }
        T::Y => { }
        _ => { }
    }
}
```

在這裡，儘管 `T::X == T::Y` 可能是真的，但我們無法確定。因此，為了一致性，我們可能希望不論是否在泛型上下文中都以不透明的方式處理所有常數。（然而，做出「盡力」的完整性和無效模式檢查，在常數無法完全求值的情況下偏向保守，似乎也是合理的。）

另一個支持以不透明方式處理所有常數的論點是，目前的行為可能洩漏原本打算隱藏的細節。例如，假設我定義了一個函數 `hash`，給定前一個雜湊值和一個值，產生一個新的雜湊值。因為我懶惰且處於原型設計階段，我決定現在只是忽略新值並傳遞舊的雜湊值：

```rust
const fn add_to_hash(prev_hash: u64, _value: u64) -> u64 {
    prev_hash
}
```

現在我有一些我的函式庫的使用者，他們定義了幾個常數：

```rust
const HASH_OF_ZERO: add_to_hash(0, 0);
const HASH_OF_ONE: add_to_hash(0, 1);
```

在某個時刻他們寫了一個 match 陳述式：

```rust
fn process_hash(h: u64) {
    match h {
        HASH_OF_ZERO => /* do something */,
        HASH_OF_ONE => /* do something else */,
        _ => /* do something else again */,
}
```

如前所述，當你[編譯這段程式碼](http://is.gd/u5WtCo)時，你會得到一個無效程式碼錯誤，因為編譯器可以看到 `HASH_OF_ZERO` 和 `HASH_OF_ONE` 是相同的值。

這裡部分解決方案可能是將「無法到達的模式」改為警告而非錯誤。作者認為無論如何這都是個好主意（儘管不一定作為本 RFC 的一部分）。然而，這並不是一個完整的解決方案，因為——至少對於 `bool` 常數而言——如果你考慮完整性檢查，同樣的問題也會出現。

另一方面，對於編譯器來說，不理解 `match some_bool { true => ..., false => ... }` 是完整的，感覺非常愚蠢。此外，常數的值還有其他方式可以「洩漏出去」，例如當作為型別的一部分時，如 `[u8; SOME_CONSTANT]`（[arielb1][arielb1ac] 和 [glaebhoerl][gac] 在 [internals 討論串][internals thread]中都提出了這一點）。因此，解決這個問題的適當方式也許是考慮一種顯式的「抽象常數」形式。

[arielb1ac]: https://internals.rust-lang.org/t/how-to-handle-pattern-matching-on-constants/2846/9?u=nikomatsakis
[gac]: https://internals.rust-lang.org/t/how-to-handle-pattern-matching-on-constants/2846/32?u=nikomatsakis
