> 本文為 [RFC 3627](https://rust-lang.github.io/rfcs/3627-match-ergonomics-2024.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`ref_pat_eat_one_layer_2024`
- 開始日期：2024-05-06
- RFC PR：[rust-lang/rfcs#3627](https://github.com/rust-lang/rfcs/pull/3627)
- 追蹤 Issue：[rust-lang/rust#123076](https://github.com/rust-lang/rust/issues/123076)

## 摘要
[summary]: #summary

對模式配對的人因工程（match ergonomics）規則進行多項變更：

- 在版本（edition）≥ 2024 中，`&` 和 `&mut` 模式只會移除單一層參考。
- 在版本 ≥ 2024 中，識別子模式上的 `mut` 不再強制將其綁定模式設為 by-value。
- 在所有版本中，`&` 模式可以配對 `&mut` 參考。
- 在所有版本中，在 `&` 模式後方不再隱式將綁定模式設為 `ref mut`。

## 動機
[motivation]: #motivation

模式配對的人因工程整體而言是非常成功的，但有些令人意外的交互作用經常讓使用者感到困惑。

### `mut` 重設綁定模式

`mut` 會將綁定模式重設為 by-value，這不符合使用者的預期；綁定的可變性看起來應該與其型別是獨立的考量
（<https://github.com/rust-lang/rust/issues/105647>，
<https://github.com/rust-lang/rust/issues/112545>）。

```rust
let (x, mut y) = &(true, false);
let _: (&bool, bool) = (x, y);
```

### 無法消除繼承的參考

`&` 和 `&mut` 模式必須對應被檢查值（scrutinee）中相同位置的參考，即使存在繼承的參考也是如此。因此，使用者沒有通用的機制來「消除」繼承的參考
（<https://users.rust-lang.org/t/reference-of-tuple-and-tuple-of-reference/91713/6>，
<https://users.rust-lang.org/t/cannot-deconstruct-reference-inside-match-on-reference-why/92147>，
<https://github.com/rust-lang/rust/issues/50008>，
<https://github.com/rust-lang/rust/issues/64586>）。


```rust
fn foo(arg: &(String, Vec<i32>, u8)) {
    // 我們想從元組中提取 `&String`、`&Vec` 和 `u8`。
    let (s, v, u) = arg; // u 是 &u8，不是我們想要的
    let &(ref s, ref v, u) = arg; // 我們必須完全放棄模式配對的人因工程
}
```

### 單個 `&` 可以剝離兩層參考

當 `&` 或 `&mut` 模式用在同時存在繼承參考的位置時，兩者都會被剝離；在模式中加入一個 `&` 可以從綁定的型別中移除兩個 `&`。

```rust
let [a] = &[&42]; // a = &&42
let [&a] = &[&42]; // a = 42
```

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

模式配對的人因工程在版本 2024 及更高版本中的運作方式略有不同。

### `mut` 不再剝離繼承的參考

在版本 ≥ 2024 中，綁定上的 `mut` 不會重設綁定模式。取而代之的是，在具有非預設綁定模式的綁定上使用 `mut` 會產生錯誤。

```rust
//! Edition ≥ 2024
//let (x, mut y) = &(true, false); // ERROR
```

### `&` 可配對 `&mut`

在所有版本中，`&` 模式可以配對 `&mut` 參考。在版本 2024 及更高版本中，這也包括如下所述的「繼承」參考。

```rust
//! All editions
let &foo = &mut 42;
let _: u8 = foo;
```

```rust
//! Edition ≥ 2024
let [&foo] = &mut [42];
let _: u8 = foo;
```

### 配對繼承的參考

在所有版本中，當你用其 referent 的型別來配對 `&` 或 `&mut` 參考時，你會得到一個「繼承的參考」：「下游」綁定的綁定模式會被設為 `ref` 或 `ref mut`。

```rust
//! All editions
// `x` 從 scrutinee 型別「繼承」了 `&`。
let [x] = &[42];
let _: &u8 = x;
```

在版本 2024 及更高版本中，`&` 或 `&mut` 模式可以配對這個繼承的參考並消耗它。以這種方式配對的模式不會有其他效果。

```rust
//! Edition ≥ 2024

// `&` 模式消耗繼承的 `&` 參考。
let [&x] = &[42];
let _: u8 = x;

// 動機章節中的範例

fn foo(arg: &(String, Vec<i32>, u8)) {
    let (s, v, &u) = arg;
    let _: (&String, &Vec<i32>, u8) = (s, v, u);
}

let [&x] = &[&42];
let _: &u8 = x;
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

本說明假設讀者熟悉目前的模式配對人因工程規則，包括「預設綁定模式」的術語。請參考 [RFC 2005](./2005-match-ergonomics.md#detailed-design)。

### 規則概要

在 [RFC 2005](./2005-match-ergonomics.md) 的規則基礎上，本 RFC 採用以下五條模式配對人因工程規則：

- **規則 1**：當 DBM（預設綁定模式）不是 `move` 時（無論是否在參考後方），在綁定上寫 `mut` 是錯誤的。
- **規則 2**：當參考模式配對一個參考時，不更新 DBM。
- **規則 3**：如果我們先前已配對了 scrutinee 中的共享參考（或在*規則 4* 下配對了 `ref` DBM，或在*規則 5* 下配對了被視為共享參考的可變參考或被視為 `ref` 的 `ref mut` DBM），則每當我們原本要將 DBM 設為 `ref mut` 時，改設為 `ref`。
- **規則 4**：如果 `&` 模式正在配對非參考型別，或 `&mut` 模式正在配對共享參考型別或非參考型別，**且** DBM 是 `ref` 或 `ref mut`，則將模式與 DBM 進行配對，就好像 DBM 是一個型別一樣。
- **規則 5**：如果 `&` 模式正在配對可變參考型別（或在*規則 4* 下配對 `ref mut` DBM），則表現為該型別是共享參考（或該 `ref mut` DBM 是 `ref` DBM）。

*規則 1* 和*規則 2* 是版本相關的，將隨 Rust 2024 穩定化。其他三條規則將在所有版本中穩定化。

在以下章節中，我們將更詳細地描述這些規則及其效果。

### 版本 2024：`mut` 不再將綁定模式重設為 by-value

在新版本中，`mut` 不再將綁定模式重設為 by-value；取而代之的是，在具有 by-reference 綁定模式的綁定上使用 `mut` 是錯誤的。

```rust
//! Edition ≥ 2024
// let [mut a] = &[42]; //ERROR
```

### 所有版本：`&` 模式可以配對 `&mut` 參考

`&` 模式可以配對 `&mut` 參考。

```rust
//! All editions
let &foo = &mut 42;
let _: u8 = foo;
```

然而，在這類模式後方不能使用 `ref mut` 綁定模式。

```rust
//! All editions
let &ref mut foo = &mut 42;
//  ^~ERROR: replace `&` with `&mut `
let _: &mut u8 = foo;
```

然而，如果 scrutinee 的型別是未知的，`&` 模式仍會約束型別推導，強制其為共享參考。

```rust
//! All editions
fn generic<R: Ref>() -> (R, bool) {
    R::meow()
}

trait Ref: Sized {
    fn meow() -> (Self, bool);
}

impl Ref for &'static [(); 0] {
    fn meow() -> (Self, bool) {
        (&[], false)
    }
}

impl Ref for &'static mut [(); 0] {
    fn meow() -> (Self, bool) {
        (&mut [], true)
    }
}

fn main() {
    let (&_, b) = generic();
    assert!(!b);
}
```

```rust
//! All editions
fn generic<R: Ref>() -> R {
    R::meow()
}

trait Ref: Sized {
    fn meow() -> Self;
}

impl Ref for &'static mut [(); 0] {
    fn meow() -> Self {
        &mut []
    }
}

fn main() {
    let &_ = generic(); //~ERROR[E0277]: the trait bound `&_: Ref` is not satisfied
}
```

### 版本 2024：`&` 和 `&mut` 可以配對繼承的參考

當預設綁定模式為 `ref` 或 `ref mut` 時，`&` 和 `&mut` 模式可以重設它。`&` 模式會將 `ref` 或 `ref mut` 綁定模式重設為 by-value，而 `&mut` 只能重設 `ref mut`。以此方式重設綁定模式的 `&` 或 `&mut` 模式不會有其他效果。

```rust
//! Edition ≥ 2024

let [&x] = &[3u8];
let _: u8 = x;

let [&mut x] = &mut [3u8];
let _: u8 = x;

let [&x] = &mut [3u8];
let _: u8 = x;
```

```rust
//! All editions
//let [&mut x] = &[3u8]; // ERROR
```

`&` 模式在其他方面與舊版本相同。

```rust
//! All editions

let &a = &3;
let _: u8 = a;

//let &b = 17; // ERROR
```

如果預設綁定模式為 `ref`，則 `&mut` 模式將無法配對它，因此會改為結構性配對（保留綁定模式）。

```rust
//! Edition ≥ 2024
let [&mut x] = &[&mut 42];
let _: &u8 = x;
```

`&mut` 模式在其他方面不變。

```rust
//! All editions

let &mut x = &mut 3;
let _: u8 = x;

let &mut x = &mut &mut 3;
let _: &mut u8 = x;

let &mut x = &mut &&mut 3;
let _: &&mut u8 = x;

//let &mut x = &&mut 3; // ERROR
```

### 所有版本：在 `&` 模式或參考後方永遠不會將預設綁定模式設為 `ref mut`

在這些情況下，綁定模式會被設為 `ref`。（在舊版本中，這使得嚴格更多的程式碼可以通過編譯。）

```rust
//! All editions (new)

let &[[a]] = &[&mut [42]];
let _: &u8 = a; // 之前 `a` 會是 `&mut u8`，導致移動檢查錯誤

let &[[a]] = &mut [&mut [42]];
let _: &u8 = a;
```

```rust
//! Edition ≥ 2024

let &[[&a]] = &[&mut [42]];
let _: u8 = a;

//let &[[&mut a]] = &[&mut [42]]; // ERROR
```

## 遷移
[migration]: #migration

如果採納本提案，相同的模式在不同版本中可能具有不同的含義：

```rust
let [&a] = &[&0u8]; // `a` 在版本 ≤ 2021 中是 `u8`，但在版本 ≥ 2024 中是 `&u8`
let [mut a] = &[0u8]; // `a` 在版本 ≤ 2021 中是 `u8`，但在版本 ≥ 2024 中是 `&u8`
```

這類不相容的情況似乎並不常見，但也絕非未知（例如在 `rustc` 中有 20 個案例）。該功能的遷移 lint 會完全展開受影響模式的模式配對人因工程。這是為了產生在所有版本中都能運作的程式碼所必需的，但這意味著採用新規則可能需要編輯受影響的模式兩次：一次是在採用新版本前展開模式配對的人因工程，第二次是在採用新版本後恢復模式配對的人因工程。

### 巨集子模式

不幸的是，當子模式來自巨集展開時，可能無法完全展開模式配對的人因工程。例如：

```rust
//! crate foo (edition 2021)
#[macro_export]
macro_rules! foo {
    ($foo:ident) => {
        [$foo]
    };
}
```

```rust
//! crate bar (edition 2021, want to migrate to 2024)
extern crate foo;
use foo::*;

fn main() {
    let ([&x], foo!(y)) =  &([&0], [0]);
    //~^ WARN: the semantics of this pattern will change in edition 2024
    let _: i32 = x;
    let _: &i32 = y;
}
```

在這類情況下，我們無法發出機器可套用的建議來產生相容所有版本的程式碼（除非展開巨集）。然而，這類程式碼在實務中應該極為罕見。

## 缺點
[drawbacks]: #drawbacks

這是一個靜默的行為變更，即使跨版本也被認為是不理想的。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 理想屬性
[desirable-property]: #desirable-property

為新版本提出的規則維持以下屬性：

> 對於任何兩個巢狀模式 `$pat0` 和 `$pat1`，其中 `$pat1` 僅使用模式配對的人因工程（沒有明確的 `ref`/`ref mut`），以及模式配對
> `let $pat0($pat1(binding)) = scrut`，以下其一成立：
>
> - `let $pat0(temp) = scrut; let $pat1(binding) = temp;` 可以編譯，且與原始的組合模式配對具有相同的含義；或者
> - `let $pat0(temp) = scrut; let $pat1(binding) = temp;` 無法編譯，但
> `let $pat0(ref temp) = scrut; let &$pat1(binding) = temp;` 可以編譯，且與原始的組合模式配對具有相同的含義。

換言之，新的模式配對人因工程規則是可組合的。

### `mut` 不再重設綁定模式

誠然，可變的 by-reference 綁定並沒有太多用途。即使在模式配對之外也是如此；`let mut ident: &T = ...` 並不常見（雖然也並非完全未知）。進行此變更的動機是目前的行為對使用者來說不直覺且令人意外。

### 永遠不在 `&` 後方將預設綁定模式設為 `ref mut`

#### 我們無法延遲此選擇

##### 僅在此規則下有效的模式

```rust
//! All editions: works only with this rule
let &(i, j, [s]) = &(63, 42, &mut [String::from("🦀")]); // i: i32, j: i32, s: &String
```

```rust
//! Edition ≥ 2024: works with or without this rule (alternative to above)
let (&i, &j, [s]) = &(42, &mut [String::from("🦀")]); // i: i32, j: i32, s: &String
```

```rust
//! All editions: works with or without this rule (alternatives to above)
let &(i, j, [ref s]) = &(42, &mut [String::from("🦀")]); // i: i32, j: i32, s: &String
let &(i, j, &mut [ref s]) = &(42, &mut [String::from("🦀")]); // i: i32, j: i32, s: &String
```

##### 僅在沒有此規則時有效的模式

```rust
//! Edition ≥ 2024: works only without this rule
let &[[&mut a]] = &[&mut [42]]; // x: i32
// 模式中的 `&mut` 需要配對以下其一：
// - 值中相同位置的 `&mut`（不存在，因此不可能）
// - 繼承的 `&mut`（此規則會將其降級為 `&`）
```

```rust
//! Edition ≥ 2024: works with or without this rule (alternatives to above)
let &[[&a]] = &[&mut [42]]; // x: i32
let &[&mut [a]] = &[&mut [42]]; // x: i32
```

#### 使行為更一致

在所有版本中，當結構模式剝離共享參考且預設綁定模式已經是 `ref mut` 時，綁定模式會被設為 `ref`：

```rust
//! All editions
let [a] = &mut &[42]; // x: &i32
```

但當綁定模式為 `ref` 且剝離可變參考時，綁定模式維持 `ref`：

```rust
//! All editions
let [a] = &&mut [42]; // x: &i32
```

換言之，不可變性通常優先於可變性。此變更除了具有一般實用性外，還透過確保不可變性*總是*優先於可變性，使模式配對的人因工程規則更加一致。

#### 確保理想屬性得以保持

目前的模式配對人因工程規則維持以下理想屬性：

> `&mut` 模式被接受，當且僅當移除該模式後仍能取得 `&mut` 值。

例如：

```rust
//! All editions
let &mut a = &mut 42; // `a: i32`
let a = &mut 42; // `a: &mut i32`

let &[&mut a] = &[&mut 42]; // `a: i32`
//let &[a] = &[&mut 42]; // ERROR，但……
let &[ref a] = &[&mut 42]; // `a = &&mut i32`（所以我們確實設法以某種形式取得了 `&mut i32`）
```

採用「`&` 後方不允許 `ref mut`」規則可確保此屬性在版本 2024 中繼續成立：

```rust
//! Edition ≥ 2024
let &[[&mut x]] = &[&mut [42]]; // 如果我們允許這個，其中 `x: i32`……
//let &[[x]] = &[&mut [42]]; // 移除 `&mut` → ERROR，如果預設綁定模式要設為 `ref mut`
// 無論我們怎麼做都無法以任何形式取得 `&mut i32`
```

### `&` 模式配對 `&mut`

允許此行為有幾個動機：

- 使重構不那麼痛苦。有時候，我們不確定未完成的 API 最終會回傳共享參考還是可變參考。但只要該 API 回傳的參考實際上並未用於執行變更，通常無論哪種方式都沒有關係，因為 `&mut` 在許多情況下會隱式地重新借用為 `&`。模式配對目前是這個規則最顯著的例外之一，而模式配對的人因工程放大了這個痛點，因為模式某一部分的參考可能影響另一個遠處位置的綁定模式[^nrmba]。如果模式可以總是使用 `&` 除非需要變更，那麼執行各種重構所需的編輯量就會減少。
- 這很直覺。`&mut` 嚴格比 `&` 更強大。它在概念上是子型別，即使實作上不是如此[^sub]，型別強制轉換意味著在實務中它往往感覺像子型別。

```rust
let a: &u8 = &mut 42;
```

[^nrmba]: 鑑於[新規則](#所有版本在--模式或參考後方永遠不會將預設綁定模式設為-ref-mut)阻止在 `&` 後方將預設綁定模式設為 `ref mut`，這一點尤其正確。

[^sub]: 在實際實作中使 `&mut` 成為 `&` 的子型別需要為變異數（variance）規則增加相當的複雜度，但我相信這是可行的。

### 與「吃掉兩層」方案的比較

一個替代提案是允許 `&` 和 `&mut` 模式在 scrutinee 中相同位置不存在參考時重設綁定模式，但不改變其他行為。這樣做的好處是不需要版本變更。然而，對使用者來說仍然會令人困惑。特別是，[前述的屬性](#理想屬性)仍然無法被滿足。

此外，這種方法會導致關於可變性何時應被視為相容的棘手問題。而且對於某些「deref 模式」的提案也存在相容性疑慮。

（此替代方案目前在一個單獨的 feature gate 下實作。）

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 為了適應新版本需要多少修改？標準函式庫中有 0 個受影響的模式實例，編譯器中有 20 個，但目前我們只有這些數據。

## 未來可能性
[future-possibilities]: #future-possibilities

- 應在某個時間點選擇可變 by-reference 綁定的明確語法，並移除對隱式 by-reference 可變綁定的禁令。
- 未來對參考型別的變更（部分借用、`Pin` 的語言糖等）可能會與模式配對的人因工程產生交互作用。

### Deref 模式

因為它是可組合的，本 RFC 提出的「吃掉一層」模型與「deref 模式」的提案完全相容，包括允許 `&`/`&mut` 模式配對實作了 `Deref`/`DerefMut` 的型別。一個需要解決的問題是 deref 模式（明確或隱式的）是否以及如何影響預設綁定模式。

### 在 `&` 後方直接配對 `&mut`

有一個值得注意的情況是模式配對的人因工程無法使用，必須使用明確的 `ref`。這發生在 `&mut` 巢狀於 `&` 後方時：

```rust
// 即使有本 RFC 也無法避免 `ref`
let &&mut ref x = &&mut 42; // x: &i32
```

我們可以採取兩種策略來支援此情況：

- `&mut` 模式可以「剝離」外層的 `&`。例如，在 `let &mut x = &&mut 42;` 中，`&mut` 模式會配對 scrutinee 中的 `&mut` 參考，留下 `&` 被繼承，結果 `x: &i32`。
  - 這可能無法優雅地延伸到未來的語言功能（例如部分借用），因為它可能依賴於參考型別形成全序。
- 編譯器可以在 `&` 模式後方的 `&mut` 型別識別子模式前面插入 `&mut ref`。例如，`let &x = &&mut 42;` 會被轉換為 `let &&mut ref x = &&mut 42;`。
  - 完整的展開會更複雜，因為需要處理 `@` 模式。
