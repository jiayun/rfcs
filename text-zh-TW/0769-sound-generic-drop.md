> 本文為 [RFC 0769](https://rust-lang.github.io/rfcs/0769-sound-generic-drop.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2013-08-29
- RFC PR：[rust-lang/rfcs#769](https://github.com/rust-lang/rfcs/pull/769)
- Rust Issue：[rust-lang/rust#8861](https://github.com/rust-lang/rust/issues/8861)

## 歷史

2015.09.18 —— 本 RFC 已被 [RFC 1238] 部分取代，該 RFC 移除了基於參數化的推理，改為使用屬性（attribute）。

[RFC 1238]: https://github.com/rust-lang/rfcs/blob/master/text/1238-nonparametric-dropck.md

## 摘要

從 Rust 語言中移除 `#[unsafe_destructor]`。透過對使用此類型別的程式碼施加新規則，讓開發者可以安全地在型別參數化和生命週期參數化的結構體與列舉上實作 `Drop`（即「泛型 Drop」），以確保 Drop 實作不可能透過 `&'a Data` 型別的參考來讀取或寫入資料，而該 `'a` 可能已在 drop 程式碼執行前過期。

注意：本 RFC 描述的功能已醞釀許久；特別是它先前曾在 Rust [Issue #8861]「New Destructor Semantics」中概述（這也是上方半開玩笑的「開始日期」的由來），並且有一個正在準備登陸的[原型實作]。本 RFC 的目的有兩個：

 1. 作為新解構式語義所施加的（確實保守的）規則的獨立文件，以及

 2. 徵求社群對這些規則的意見回饋，包括它們在 1.0 版本中的形式（相對受限）以及未來可能採取的形式（允許假設性的語言擴展）。

[Issue #8861]: https://github.com/rust-lang/rust/issues/8861

[原型實作]: https://github.com/pnkfelix/rust/tree/77afdb70a1d4d5a20069f12412bfeda3ccd145bf

## 動機

Rust 設計的一部分是大量使用「資源取得即初始化」（RAII）模式，這需要解構式：附加到特定型別上的程式碼，只在該型別的值離開作用域或以其他方式被釋放時才會執行。在 Rust 中，`Drop` trait 即用於此目的。

目前（截至 Rust 1.0 alpha），開發者無法在型別參數化或生命週期參數化的型別（例如 `struct Sneetch<'a>` 或 `enum Zax<T>`）上實作 `Drop`，除非附加 `#[unsafe_destructor]` 屬性。之所以需要此屬性，是因為目前的實作允許這類解構式意外地引入不健全性（例如讀取或寫入已釋放的記憶體、在表示不變式不再有效時存取資料）。

此外，雖然有些解構式可以在不產生任何不健全性風險的情況下實作（無論 `T` 為何，假設附加到 `T` 上的任何 `Drop` 實作本身是健全的），但一旦想要在 `fn drop` 程式碼中與借用資料互動（例如從型別為 `Sneetch<'a>` 的值中存取欄位 `&'a StarOffMachine`），目前沒有辦法強制執行 `'a` *嚴格長於*（strictly outlive）該值本身的規則。這是目前語言中的一個巨大缺口：一旦開發者將 `#[unsafe_destructor]` 附加到此型別上，就對該型別的使用者施加了一個微妙且*未經檢查*的限制——他們永遠不會讓借用的資料先過期。

### 生命週期參數化：Sneetch 範例
[The Sneetch example]: #生命週期參數化sneetch-範例

如果今天 Sylvester 寫了：

```rust
// opt-in to the unsoundness!
#![feature(unsafe_destructor)]

pub mod mcbean {
    use std::cell::Cell;

    pub struct StarOffMachine {
        usable: bool,
        dollars: Cell<u64>,
    }

    impl Drop for StarOffMachine {
        fn drop(&mut self) {
            let contents = self.dollars.get();
            println!("Dropping a machine; sending {} dollars to Sylvester.",
                     contents);
            self.dollars.set(0);
            self.usable = false;
        }
    }

    impl StarOffMachine {
        pub fn new() -> StarOffMachine {
            StarOffMachine { usable: true, dollars: Cell::new(0) }
        }
        pub fn remove_star(&self, s: &mut Sneetch) {
            assert!(self.usable,
                    "No different than a read of a dangling pointer.");
            self.dollars.set(self.dollars.get() + 10);
            s.has_star = false;
        }
    }

    pub struct Sneetch<'a> {
        name: &'static str,
        has_star: bool,
        machine: Cell<Option<&'a StarOffMachine>>,
    }

    impl<'a> Sneetch<'a> {
        pub fn new(name: &'static str) -> Sneetch<'a> {
            Sneetch {
                name: name,
                has_star: true,
                machine: Cell::new(None)
            }
        }

        pub fn find_machine(&self, m: &'a StarOffMachine) {
            self.machine.set(Some(m));
        }
    }

    #[unsafe_destructor]
    impl<'a> Drop for Sneetch<'a> {
        fn drop(&mut self) {
            if let Some(m) = self.machine.get() {
                println!("{} says ``before I die, I want to join my \
                          plain-bellied brethren.''", self.name);
                m.remove_star(self);
            }
        }
    }
}

fn unwary_client() {
    use mcbean::{Sneetch, StarOffMachine};
    let (s1, m, s2, s3); // (accommodate PR 21657)
    s1 = Sneetch::new("Sneetch One");
    m = StarOffMachine::new();
    s2 = Sneetch::new("Sneetch Two");
    s3 = Sneetch::new("Sneetch Zee");

    s1.find_machine(&m);
    s2.find_machine(&m);
    s3.find_machine(&m);
}

fn main() {
    unwary_client();
}
```

這段程式碼今天可以編譯；執行後會輸出以下內容：

```
Sneetch Zee says ``before I die, I want to join my plain-bellied brethren.''
Sneetch Two says ``before I die, I want to join my plain-bellied brethren.''
Dropping a machine; sending 20 dollars to Sylvester.
Sneetch One says ``before I die, I want to join my plain-bellied brethren.''
thread '<main>' panicked at 'No different than a read of a dangling pointer.', <anon>:27
```

說明：在 Sylvester 的程式碼中，`Sneetch` 的 `Drop` 實作對 `machine` 欄位中的借用參考呼叫了一個方法。這意味著對型別為 `Sneetch<'a>` 的值 `s` 存在一個隱含限制：生命週期 `'a` 必須*嚴格長於* `s`。

（此範例透過顯式的 `usable` 布林旗標，以動態檢查的方式編碼了此約束——該旗標僅在機器自身的解構式中被設為 false；重要的是要記住，這只是一種以半可靠方式說明違規的方法：在 `usable` 被其 `fn drop` 程式碼設為 false 後使用機器，類似於對已釋放的 `*mut T` 進行解參考，或類似的健全性違規。）

Sylvester 的 API 並未明確編碼「`'a` 必須嚴格長於 `Sneetch<'a>`」這個約束；Rust 目前無法表達一個生命週期必須嚴格大於另一個生命週期或型別的約束（`'a:'b` 這種形式僅正式表示 `'a` 必須*至少*與 `'b` 一樣長）。

因此，像 `unwary_client` 中的客戶端程式碼可能會無意中建立起導致 Sylvester 程式碼出錯的情境，而 Sylvester 可能完全不知道這個漏洞。

### 型別參數化：trait bound 的問題
[The Zook example]: #型別參數化trait-bound-的問題

你可能會認為這個問題的所有實例都可以透過使用生命週期參數化的 `Drop` 實作來識別，例如 `impl<'a> Drop for Sneetch<'a> { ..> }`

然而，考慮以下 trait 和結構體：

```rust
trait Button { fn push(&self); }
struct Zook<B: Button> { button: B, }
#[unsafe_destructor]
impl<B: Button> Drop for Zook<B> {
    fn drop(&mut self) { self.button.push(); }
}
```
在這種情況下，並不明顯這裡有什麼問題。

但如果我們繼續這個範例：
```rust
struct Bomb { usable: bool }
impl Drop for Bomb { fn drop(&mut self) { self.usable = false; } }
impl Bomb { fn activate(&self) { assert!(self.usable) } }

enum B<'a> { HarmlessButton, BigRedButton(&'a Bomb) }
impl<'a> Button for B<'a> {
    fn push(&self) {
        if let B::BigRedButton(borrowed) = *self {
            borrowed.activate();
        }
    }
}

fn main() {
    let (mut zook, ticking);
    zook = Zook { button: B::HarmlessButton };
    ticking = Bomb { usable: true };
    zook.button = B::BigRedButton(&ticking);
}
```
在 `zook` 內部有一個隱藏的對借用資料 `ticking` 的參考，該參考被賦予了與 `zook` 相同的生命週期，但會在 `zook` 之前被丟棄。

（這些範例可能看起來很刻意；請參閱[附錄 A] 以獲得一個遠不那麼刻意的範例，它也說明了借用資料的使用如何隱藏在型別參數之後。）

### 提案

本 RFC 提議修復此情境，讓編譯器確保帶有解構式的型別僅在以下情境中使用：該型別內任何帶有生命週期 `'a` 的借用資料要麼嚴格長於該型別的值，要麼可以證明這些借用資料無法從任何 `Drop` 實作中透過 `&'a`/`&'a mut` 型別的參考存取。這就是「丟棄檢查」（Drop-Check，又稱 `dropck`）規則。

## 詳細設計

### 丟棄檢查規則
[The Drop-Check Rule]: #丟棄檢查規則

動機章節提到了編譯器將強制執行的新規則。以下是該規則的更正式陳述：

令 `v` 為某個值（暫時值或具名值），`'a` 為某個生命週期（作用域）；如果 `v` 的型別擁有型別為 `D` 的資料，其中
(1.) `D` 有一個生命週期或型別參數化的 `Drop` 實作，且
(2.) `D` 的結構可以到達型別為 `&'a _` 的參考，且
(3.) 以下任一條件成立：

  * (A.) `D` 的 `Drop impl` 直接在 `'a` 處實例化 `D`，即 `D<'a>`，或者

  * (B.) `D` 的 `Drop impl` 有某個型別參數帶有 trait bound `T`，其中 `T` 是一個至少有一個方法的 trait，

則 `'a` 必須嚴格長於 `v` 的作用域。

（注意：此規則使用了兩個值得進一步闡述的短語，將在後續章節中討論：[「型別擁有型別為 `D` 的資料」][type-ownership]和[「必須嚴格長於」][strictly-outlives]。）

（注意：當遇到形如 `Box<Trait+'b>` 的 `D` 時，我們保守地假設這樣的型別有一個在 `'b` 上參數化的 `Drop` 實作。）

此規則允許許多健全的現有程式碼在 `rustc` 中編譯而不會出現抱怨。這主要是因為許多 `Drop` 實作享有近乎完全的參數化：它們往往不對其型別參數施加任何 bound，因此該規則不適用於它們。

同時，此規則捕捉了解構式可能透過 `&'a _` 或 `&'a mut_` 型別的參考來參考借用資料的情況。原因如下：

條件 (A.) 確保像 [Sneetch 範例][The Sneetch example]中的 `Sneetch<'a>` 這樣的型別只會被賦值給 `'a` 嚴格長於 `s` 的表達式 `s`。

條件 (B.) 捕捉了像 [Zook 範例][The Zook example]中的 `Zook<B<'a>>` 這樣的情況，其中解構式與借用資料的互動隱藏在 `fn drop` 中的方法呼叫之後。

### 近乎完全的參數化即足夠

#### 非 Copy 型別

所有非 `Copy` 的型別參數（仍然）被假設具有解構式。因此，有人可能會正確指出，即使一個沒有任何 bound 的型別 `T` 仍然可能有一個隱藏的方法；即它的 `Drop` 實作。

然而，`T` 的 Drop 實作只有在以下情況下才能在執行值 `v` 的解構式時被呼叫：

 1. `v` 的型別擁有型別為 `T` 的資料，或者

 2. `v` 的解構式建構了一個 `T` 的實例。

在第一種情況下，丟棄檢查規則確保 `T` 必須滿足條件 (A.) 或 (B.)。在第二種情況下，新建構的 `T` 實例只能存取 `v` 本身的借用資料（因此這些資料的生命週期已經嚴格長於 `v`）或在解構式執行期間建立的資料。

#### `Any` 實例

所有實作 `Any` 的型別被強制長於 `'static`。因此，不應該能夠將借用資料隱藏在 `Any` trait 之後，因此分析可以將 `Any` 視為一個黑箱，其解構式可以安全執行（至少在不存取借用資料方面）。

### 嚴格長於
[strictly-outlives]: #嚴格長於

編譯器內部存在「嚴格長於」的概念。（本 RFC 並未將此概念加入語言本身；在此時將「`'a` 嚴格長於 `'b`」表達為 API 約束並非嚴格必要。）

核心想法是：我們透過以下規則來近似「嚴格長於」的概念：如果一個值 `U` 需要嚴格長於另一個具有程式碼範圍 `S` 的值 `V`，我們可以簡單地說 `U` 需要至少與 `S` 的父作用域一樣長。

可能存在此處給出的模型的健全推廣（我們很可能需要考慮這些推廣以採用未來的擴展，例如單入口多出口（SEME）區域，但這超出了本 RFC 的範圍）。

就其對語言的影響而言，主要變更已在編譯器中登陸；請參閱 [Rust PR 21657]，其中新增了 `CodeExtent::Remainder`，以獲取以使用者導向方式撰寫的更直接的變更影響細節。

[Rust PR 21657]: https://github.com/rust-lang/rust/pull/21657

「嚴格長於」關係的一個重要細節，部分來自 [Rust PR 21657]：由單一 `let` 陳述式引入的所有綁定被建模為具有*相同*的生命週期。在如下範例中：
```rust
let a;
let b;
let (c, d);
...
```
`a` 嚴格長於 `b`，而 `b` 嚴格長於 `c` 和 `d`。然而，`c` 和 `d` 被建模為具有相同的生命週期；兩者都不嚴格長於另一者。（當然，在程式碼執行期間，其中一個會先於另一個被丟棄；重點是當 `rustc` 建構其內部的資料生命週期模型時，它會近似並賦予它們相同的生命週期。）這是一個重要的細節，因為存在某些情況下*必須*為兩個不同的綁定賦予相同的生命週期，以允許它們相互參考對方的資料。

關於此「嚴格長於」模型的更多細節，請參閱[附錄 B]。

### 型別何時擁有另一個型別
[type-ownership]: #型別何時擁有另一個型別

丟棄檢查規則的定義使用了「如果型別擁有型別為 `D` 的資料」這個短語。

此標準基於對輸入型別 `E` 的結構進行遞迴下降。

 * 如果 `E` 本身有一個滿足條件 (A.) 或 (B.) 的 Drop 實作，則對所有相關的 `'a`，新增約束：`'a` 必須長於觸發遞迴下降的值的作用域。

 * 否則，如果我們在下降過程中已經見過 `E`，則跳過它（即我們假設一個型別沒有感興趣的解構式，直到我們看到相反的證據）。此檢查防止在遇到對型別的遞迴參考時產生無限迴圈，這可能出現在例如 `Option<Box<Type>>` 中。

 * 否則，如果 `E` 是結構體（或元組），對結構體的每個欄位，遞迴其欄位的型別（即結構體擁有其欄位）。

 * 否則，如果 `E` 是列舉，對列舉的每個變體以及每個變體的每個欄位，遞迴其欄位的型別（即列舉擁有其欄位）。

 * 否則，如果 `E` 的形式為 `& T`、`&mut T`、`* T` 或 `fn (T, ...) -> T`，則跳過此 `E`（即參考、原生指標和裸函式不擁有它們所指向的型別）。

 * 否則，遞迴 `E` 的任何直接型別子結構（即多型型別 `Poly<T_1, T_2>` 的實例化被假設為擁有 `T_1` 和 `T_2`；注意結構體和列舉*不*屬於此類別，因為它們在上面已經處理；但這確實涵蓋了像 `Box<Trait<T_1, T_2>+'a>` 這樣的情況）。

#### 幻影資料

上述型別所有權的定義對於不使用 `unsafe` 的純 Rust 程式（被認為）是健全的，但若不進行一些調整，它對幾個重要型別來說是不夠的。

特別是，考慮 `Vec<T>` 的實作：截至「Rust 1.0 alpha」：
```rust
pub struct Vec<T> {
    ptr: NonZero<*mut T>,
    len: uint,
    cap: uint,
}
```

根據上述定義，`Vec<T>` 並不擁有 `T`。這顯然是錯誤的。

然而，將規則推廣為 `*mut T` 擁有 `T` 會過於保守，因為存在想要使用 `*mut T` 來建模非擁有狀態的參考的情況。

因此，我們需要某種標記，使得像 `Vec<T>` 這樣的型別可以表達該型別的值擁有 `T` 的實例。[RFC 738]（「Support variance for type parameters」）提出的 `PhantomData<T>` 標記非常適合此用途。本 RFC 假設 [RFC 738] 將被接受，或者如果必要，本 RFC 將被修改以使其本身將 `PhantomData<T>` 的概念加入語言。因此，作為上述 `E` 型別何時擁有型別為 `D` 的資料的標準的額外特殊情況，我們包含：

 * 如果 `E` 是 `PhantomData<T>`，則遞迴 `T`。

[RFC 738]: https://github.com/rust-lang/rfcs/pull/738

### 丟棄檢查規則施加的變更範例

#### 某些循環結構仍然允許
[Cyclic structure still allowed]: #某些循環結構仍然允許

丟棄檢查規則的早期版本相當保守，以至於循環資料在許多情境中會被禁止。本 RFC 中呈現的丟棄檢查規則經過精心設計，試圖讓許多現有的有用模式繼續運作。

特別是，循環結構在許多情境中仍然允許。以下是一個具體範例：

```rust
use std::cell::Cell;

#[derive(Show)]
struct C<'a> {
    v: Vec<Cell<Option<&'a C<'a>>>>,
}

impl<'a> C<'a> {
    fn new() -> C<'a> {
        C { v: Vec::new() }
    }
}

fn f() {
    let (mut c1, mut c2, mut c3);
    c1 = C::new();
    c2 = C::new();
    c3 = C::new();

    c1.v.push(Cell::new(None));
    c1.v.push(Cell::new(None));
    c2.v.push(Cell::new(None));
    c2.v.push(Cell::new(None));
    c3.v.push(Cell::new(None));
    c3.v.push(Cell::new(None));

    c1.v[0].set(Some(&c2));
    c1.v[1].set(Some(&c3));
    c2.v[0].set(Some(&c2));
    c2.v[1].set(Some(&c3));
    c3.v[0].set(Some(&c1));
    c3.v[1].set(Some(&c2));
}
```

在這段程式碼中，每個節點 { `c1`、`c2`、`c3` } 都包含對其他兩個節點的參考，這些參考儲存在 `Vec` 中。注意所有綁定都由單一 let 陳述式引入；這是為了配合區域推斷系統，該系統希望為 `'a` 生命週期賦予單一的程式碼範圍，如[嚴格長於][strictly-outlives]章節所討論。

儘管 `Vec<T>` 本身被定義為實作 `Drop`，它並未對 `T` 施加任何 bound，因此該 `Drop` 實作被丟棄檢查規則忽略。

#### 直接混合循環和 `Drop` 會被拒絕

[Sneetch 範例][The Sneetch example]展示了一個場景，其中借用資料在仍有未了結的借用（將被解構式存取）時被丟棄。在那個特定範例中，可以輕易地重新排列綁定順序以確保 `StarOffMachine` 長於所有 sneetch。

但還有其他沒有這種解決方案的範例。特別是，圖結構資料中每個節點的解構式存取圖中的相鄰節點；這根本無法健全地完成，因為當存在循環時，不存在合法的節點丟棄順序。

（至少，如果不在節點被丟棄時從圖中命令式地移除節點，我們就無法健全地做到這一點；但我們不打算在本 RFC 中嘗試支援驗證這樣的不變式；據我所知，使用基於型別檢查的靜態分析來做到這一點是不太可行的。）

無論如何，我們可以輕易地展示一些由於丟棄檢查規則而現在開始被拒絕的程式碼：我們取上面給出的相同 `C<'a>` 循環結構範例，但現在為 `C<'a>` 附加一個 `Drop` 實作：

```rust
use std::cell::Cell;

#[derive(Show)]
struct C<'a> {
    v: Vec<Cell<Option<&'a C<'a>>>>,
}

impl<'a> C<'a> {
    fn new() -> C<'a> {
        C { v: Vec::new() }
    }
}

// (THIS IS NEW)
impl<'a> Drop for C<'a> {
    fn drop(&mut self) { }
}

fn f() {
    let (mut c1, mut c2, mut c3);
    c1 = C::new();
    c2 = C::new();
    c3 = C::new();

    c1.v.push(Cell::new(None));
    c1.v.push(Cell::new(None));
    c2.v.push(Cell::new(None));
    c2.v.push(Cell::new(None));
    c3.v.push(Cell::new(None));
    c3.v.push(Cell::new(None));

    c1.v[0].set(Some(&c2));
    c1.v[1].set(Some(&c3));
    c2.v[0].set(Some(&c2));
    c2.v[1].set(Some(&c3));
    c3.v[0].set(Some(&c1));
    c3.v[1].set(Some(&c2));
}
```

現在新增的 `impl<'a> Drop for C<'a>` 完全改變了結果；

丟棄檢查規則看到了新增的 `impl<'a> Drop for C<'a>`，這意味著對於每個型別為 `C<'a>` 的值，`'a` 必須嚴格長於該值。但在綁定 `let (mut c1, mut c2, mut c3)` 中，所有三個綁定都被賦予相同的型別 `C<'scope_of_c1_c2_and_c3>`，其中 `'scope_of_c1_c2_and_c3` 並不嚴格長於三者中的任何一個。因此此程式碼將被拒絕。

（注意：上面 `Drop` 實作是空操作（no-op）這點並不相關。分析不在乎該程式碼的內容是什麼；它只關心型別向其客戶端呈現的公開 API。畢竟，`C<'a>` 的 `Drop` 實作明天就可能被改寫為包含存取相鄰節點的程式碼。）

#### 某些暫時值需要被賦予名稱

由於 `rustc` 以程式碼範圍來實作[嚴格長於][strictly-outlives]關係的方式，分析在像 `foo().bar().quux()` 這樣的表達式中無法得知暫時值 `foo()` 和 `foo().bar()` 將以什麼順序被丟棄。

因此，丟棄檢查規則有時會強制重寫程式碼，使編譯器能夠明確知道 `foo()` 的值一定會長於 `foo().bar()` 的值。

因此，有時候會被迫將：
```rust
let q = foo().bar().quux();
...
```

改寫為：
```rust
let foo = foo();
let q = foo.bar().quux()
...
```

或者有時甚至改寫為：
```rust
let foo = foo();
let bar = foo.bar();
let q = bar.quux();
...
```
取決於涉及的型別。

在實踐中，pnkfelix 最常在類似以下的程式碼中看到此情況：

```rust
for line in old_io::stdin().lock().lines() {
    ...
}
```

這裡，`stdin()` 的結果是一個 `StdinReader`，它在 `Arc` 背後的 `Mutex` 中持有一個 `RaceBox`。`lock()` 方法的結果是一個 `StdinReaderGuard<'a>`，它擁有一個 `MutexGuard<'a, RaceBox>`。`MutexGuard` 有一個在 `'a` 上參數化的 `Drop` 實作；因此，丟棄檢查規則堅持賦予 `'a` 的生命週期必須嚴格長於 `MutexGuard`。

因此，在本 RFC 下，我們將程式碼改寫為：
```rust
let stdin = old_io::stdin();
for line in stdin.lock().lines() {
    ...
}
```

（pnkfelix 承認這種改寫是令人遺憾的。潛在的未來工作是進一步修改程式碼範圍系統，使編譯器知道來自 `stdin()` 的暫時值會長於來自 `stdin().lock()` 的暫時值。然而，對程式碼範圍的此類變更可能會產生意想不到的後果，類似於與 [Rust PR 21657] 相關的後果。）

#### 混合非循環結構和 `Drop` 有時會被拒絕

這是一個健全的程式碼範例，今天可以被接受，但不幸地被丟棄檢查規則拒絕（至少在 pnkfelix 的原型中）：

```rust
#![feature(unsafe_destructor)]

use std::cell::Cell;

#[derive(Show)]
struct C<'a> {
    f: Cell<Option<&'a C<'a>>>,
}

impl<'a> C<'a> {
    fn new() -> C<'a> {
        C { f: Cell::new(None), }
    }
}

// force dropck to care about C<'a>
#[unsafe_destructor]
impl<'a> Drop for C<'a> {
    fn drop(&mut self) { }
}

fn f() {
    let c2;
    let mut c1;

    c1 = C::new();
    c2 = C::new();

    c1.f.set(Some(&c2));
}

fn main() {
    f();
}
```

原則上這應該可以運作，因為 `c1` 和 `c2` 被賦予不同的程式碼範圍，而 `c1` 會在 `c2` 之前被丟棄。然而，在原型中，區域推斷系統判定 `&'a C<'a>` 中的生命週期 `'a`（來自 `c1.f.set(Some(&c2));` 陳述式）需要涵蓋整個區塊，而非僅涵蓋 `let c2;` 實際涵蓋的區塊餘量範圍。

（這可能只是原型中的一個 bug，但目前 pnkfelix 假設這將是本 RFC 被迫無限期接受的一個 bug。）

### 不健全的 API 需要被修改或完全移除
[Unsound APIs]: #不健全的-api-需要被修改或完全移除

雖然丟棄檢查規則旨在確保安全的 Rust 程式碼在使用解構式時是健全的，但它無法保證不安全程式碼是健全的。不安全程式碼的作者有責任確保它不會執行不健全的操作；因此，我們需要審核我們自己的 API，以確保標準函式庫沒有提供繞過丟棄檢查規則的功能。

最明顯的例子是 `arena` crate：特別是，可以使用 `arena::Arena` 的實例來建立循環圖結構，其中每個節點的解構式透過 `&_` 參考存取其相鄰節點。

以下是我們持續使用的 `C<'a>` 範例的一個版本（我們現在在 `C<'a>` 的解構式中做一些有趣的事情），展示了這個問題：

範例：
```rust
extern crate arena;

use std::cell::Cell;

#[derive(Show)]
struct C<'a> {
    name: &'static str,
    v: Vec<Cell<Option<&'a C<'a>>>>,
    usable: bool,
}

impl<'a> Drop for C<'a> {
    fn drop(&mut self) {
        println!("dropping {}", self.name);
        for neighbor in self.v.iter().map(|v|v.get()) {
            if let Some(neighbor) = neighbor {
                println!("  {} checking neighbor {}",
                         self.name, neighbor.name);
                assert!(neighbor.usable);
            }
        }
        println!("done dropping {}", self.name);
        self.usable = false;

    }
}

impl<'a> C<'a> {
    fn new(name: &'static str) -> C<'a> {
        C { name: name, v: Vec::new(), usable: true }
    }
}

fn f() {
    use arena::Arena;
    let arena = Arena::new();
    let (c1, c2, c3);

    c1 = arena.alloc(|| C::new("c1"));
    c2 = arena.alloc(|| C::new("c2"));
    c3 = arena.alloc(|| C::new("c3"));

    c1.v.push(Cell::new(None));
    c1.v.push(Cell::new(None));
    c2.v.push(Cell::new(None));
    c2.v.push(Cell::new(None));
    c3.v.push(Cell::new(None));
    c3.v.push(Cell::new(None));

    c1.v[0].set(Some(c2));
    c1.v[1].set(Some(c3));
    c2.v[0].set(Some(c2));
    c2.v[1].set(Some(c3));
    c3.v[0].set(Some(c1));
    c3.v[1].set(Some(c2));
}
```

呼叫 `f()` 會產生以下輸出：
```
dropping c3
  c3 checking neighbor c1
  c3 checking neighbor c2
done dropping c3
dropping c1
  c1 checking neighbor c2
  c1 checking neighbor c3
thread '<main>' panicked at 'assertion failed: neighbor.usable', ../src/test/compile-fail/dropck_untyped_arena_cycle.rs:19
```

這是不健全的。在不使用 `unsafe` 程式碼的情況下，不應該能夠表達這樣的場景。

本 RFC 建議透過為 `Arena` 型別新增一個幻影生命週期參數，並以該幻影生命週期來約束 arena 分配的值，來修改 `Arena` API，如下所示：
```rust
pub struct Arena<'longer_than_self> {
    _invariant: marker::InvariantLifetime<'longer_than_self>,
    ...
}

impl<'longer_than_self> Arena<'longer_than_self> {
    pub fn alloc<T:'longer_than_self, F>(&self, op: F) -> &mut T
        where F: FnOnce() -> T {
        ...
    }
}
```
不可否認，這是一個嚴重的限制，因為它強制 Arena 分配的資料只能儲存對嚴格長於該 arena 的資料的參考，無論分配的資料本身是否有解構式。（即，在嘗試處理循環結構時，`Arena` 會變得比 `TypedArena` 弱得多。）（pnkfelix 不知道在不進一步擴展語言的情況下如何修復此問題，例如添加某種表達「此型別的解構式不存取其任何借用資料」的方式，這超出了本 RFC 的範圍。）

另外，我們也可以直接棄用 `Arena` API（無論如何它並未被標記為穩定）。

這裡給出的範例可以改編到其他類型的後備儲存結構，以便仔細檢查 API 是否可能是健全的。例如，`arena::TypedArena<T>` 型別看起來是健全的（只要它像 `Vec<T>` 一樣攜帶 `PhantomData<T>`）。特別是，當將上述範例移植為使用 `TypedArena` 而非 `Arena` 時，它會被 `rustc` 靜態拒絕。

### 最終目標：移除 #[unsafe_destructor]

一旦所有上述部分都已就位，生命週期和型別參數化的 `Drop` 將會是安全的，因此我們將能夠移除 `#[unsafe_destructor]`！

## 缺點

* 丟棄檢查規則有一點複雜，並且確實會禁止一些今天可以編譯的健全程式碼。

* 本 RFC 提議的變更對帶有附加解構式的型別的使用施加了限制，但沒有提供讓型別 `Foo<'a>` 將「其 Drop 實作不會從生命週期為 `'a` 的任何借用資料讀取」作為其公開介面一部分的方式。（以這種功能擴展語言是潛在的未來工作，但超出了本 RFC 的範圍。）

* 一些有用的介面將被本 RFC 禁止。例如，本 RFC 建議修改或直接棄用目前的 `arena::Arena`，因為其不健全性。（如果需要，我們可以新增一個 `UnsafeArena`，繼續支援目前的 `Arena` API，但附帶條件是其使用者需要*手動*強制執行「解構式不存取已被丟棄的資料」這個約束。但同樣地，那個決定超出了本 RFC 的範圍。）

## 替代方案

我們考慮了[丟棄檢查規則][The Drop-Check Rule]的更簡單版本；特別是，其早期版本簡單地說，如果 `v` 的型別擁有任何實作 `Drop` 的型別 `D`，則對於 `D` 所參考的任何生命週期 `'a`，`'a` 必須嚴格長於 `v` 的作用域，因為 `D` 的解構式可能假設性地存取生命週期為 `'a` 的借用資料。

 * 此規則更簡單，因為它更明顯是健全的。

 * 但此規則禁止了更多的程式碼；例如，[循環結構仍然允許][Cyclic structure still allowed]的範例在這個更天真的規則下會被拒絕，因為 `C<'a>` 擁有 D = `Vec<Cell<Option<&'a C<'a>>>>`，而這個特定的 D 參考了 `'a`。

----

堅持使用目前的 `#[unsafe_destructor]` 方法來處理實作 `Drop` 的生命週期和型別參數化型別實際上是不可行的；我們需要做些什麼（而且我們已經計劃做類似本 RFC 的事情超過一年了）。

## 未解決的問題

* 丟棄檢查規則是否可證明是健全的？pnkfelix 的論證基於關於參數化的非正式推理，但提出更正式的論證會更好。（在此期間，pnkfelix 邀請讀者嘗試找出規則中的漏洞，最好使用可以輸入原型的具體範例。）

* 協變性能在多大程度上幫助解決某些生命週期問題？

  特別參見 [Rust Issue 21198]「new scoping rules for safe dtors may benefit from variance on type params」

[Rust Issue 21198]: https://github.com/rust-lang/rust/issues/21198

  在將條件 (B.) 新增到[丟棄檢查規則][The Drop-Check Rule]之前，在更多標準函式庫型別中啟用協變性似乎對登陸此工作非常重要。即使現在，協變性仍然可能扮演重要角色。但儘管如此，有些 API 的目前形式從根本上與協變性不相容；例如，目前的 `TypedArena<T>` API 對 `T` 從根本上是不變的。

## 附錄

### 附錄 A：為什麼以及何時 Drop 會讀取借用資料
[附錄 A]: #附錄-a為什麼以及何時-drop-會讀取借用資料

以下是一個關於兩位開發者 Julia 和 Kurt 以及他們所開發的程式碼的故事。

Julia 繼承了一些程式碼，但它運作不正常。看起來程式碼插入標準函式庫 `HashMap` 的鍵/值條目並不總是能從 map 中取回。Julia 目前的假設是某些東西導致了鍵的計算雜湊碼在條目插入 map 之後動態地發生變化（但不清楚這個變化何時或是否發生，也不清楚其來源可能是什麼）。Julia 認為這個假設是合理的，但在獲得確認假設的確鑿證據之前，不想審核所有的鍵變體以尋找雜湊碼損壞的可能原因。

Julia 寫了一些程式碼，走訪雜湊 map 的內部並檢查所有的鍵是否產生與其在 map 中位置一致的雜湊碼。然而，由於不清楚鍵的雜湊碼何時發生變化，不清楚應該在整體程式碼庫的什麼位置新增這樣的檢查。（雜湊 map 足夠大，以至於她不能簡單地在所有地方新增呼叫來做這個一致性檢查。）

然而，有一個控制流中的位置是明確的候選：如果在雜湊 map 被丟棄之前執行檢查，那肯定是在假設的損壞發生之後的某個時間。換句話說，雜湊 map 的解構式似乎是一個好的起點；Julia 可以製作自己的雜湊 map 函式庫本地副本，並將此檢查新增到 `impl<K,V,S> Drop for HashMap<K,V,S> { ... }` 實作中。

在這個新的解構式程式碼中，Julia 需要對 `K` 呼叫雜湊碼方法。因此她為她的 `HashMap` 及其 `Drop` 實作新增了 bound `where K: Eq + Hash<H>`，以及相應的程式碼來走訪表的條目並檢查所有鍵的雜湊碼是否與它們在表中的位置相符。

使用這個方法，Julia 確認了她的假設（太棒了）。由於做這個實驗花費了合理的心力，她將這個 `HashMap` 的變體發佈到 `crates.io` 上，稱之為 `CheckedHashMap` 型別。

一段時間後，Kurt 從 `crates.io` 拉取了一份 `CheckHashMap` 的副本，碰巧寫了一些看起來像這樣的程式碼：

```rust
fn main() {
    #[derive(PartialEq, Eq, Hash, Debug)]
    struct Key<'a> { name: &'a str }

    {
        let (key, mut map, name) : (Key, CheckedHashMap<&Key, String>, String);
        name = format!("k1");
        map = CheckedHashMap::new();
        key = Key { name: &*name };
        map.map.insert(&key, format!("Value for k1"));
    }
}
```

然後，砰：當 map 離開作用域時，`CheckedHashMap` 的解構式嘗試對可能不再有效的 `key` 參考計算雜湊碼，即使 `key` 仍然有效，它也持有對 name 切片的參考，而該切片同樣可能不再有效。

這說明了一個可能合理地混合解構式程式碼與借用資料的情況。（這個範例比 [Sneetch 範例][The Sneetch example]更不刻意嗎？那就見仁見智了。）

### 附錄 B：嚴格長於的細節
[附錄 B]: #附錄-b嚴格長於的細節

本節的其餘部分深入到 `rustc` 實作方式的一些底層細節，主要是因為這裡描述的變更確實會影響 `rustc` 區域推斷系統產生（或無法產生）的結果。它主要用來解釋 (1.) 為什麼 [Rust PR 21657] 被實作，以及 (2.) 為什麼有時可能會看到難以理解的區域推斷錯誤。

#### 回顧：程式碼範圍

（這裡的內容沒有什麼是新的；只是為下一小節提供背景。）

每個 Rust 表達式都求值為一個值 `V`，該值要麼被放置到某個具有關聯生命週期（如 `'l`）的位置，要麼 `V` 與一個靜態界定 `V` 執行時範圍的程式碼區塊相關聯（即我們可以從函式文字中知道 `V` 將在哪裡被丟棄）。在 `rustc` 原始碼中，這些程式碼區塊有時被稱為「作用域」，有時被稱為「程式碼範圍」；我將在此盡量使用後一個術語，因為「作用域」這個詞嚴重超載。

目前，Rust 中的程式碼範圍被安排成一個類似於抽象語法樹的樹狀層次結構；對於任何給定的程式碼範圍，編譯器可以詢問其在此層次結構中的父節點。

每個 Rust 表達式 `E` 在其父程式碼範圍鏈中某處都有一個關聯的「終止範圍」；在 `E` 執行期間建立的暫時值儲存在由 `E` 的終止範圍管理的堆疊位置。當我們到達終止範圍的末端時，所有這些暫時值都被丟棄。

終止範圍的一個範例：在像這樣的 let 陳述式中：
```rust
let <pat> = <expr>;
```
`<expr>` 的終止範圍是 let 陳述式本身。所以在像這樣的範例中：
```rust
let a1 = input.f().g();`
...
```
有一個從 `input.f()` 返回的暫時值，它將存活到 let 陳述式的末尾，但不會延伸到以 `...` 表示的後續程式碼中。（另一方面，`input.f().g()` 產生的值將儲存在 `a1` 中，存活到包含 let 陳述式的區塊末尾。）

（本 RFC 不需要了解決定哪些父表達式被認為是終止範圍的完整規則集；我們只需假設這些東西確實存在。）

對於任何給定的程式碼範圍 `S`，`S` 的父程式碼範圍 `P`（如果存在）可能持有在 `S` 完成後將執行的程式碼片段。任何賦值給 `P` 的值的清理程式碼只會在我們完成與 `S` 相關的*所有*程式碼之後才執行。

#### 1.0 alpha 程式碼範圍的問題

有了上述基礎，我們就有了如何表達生命週期 `'a` 需要嚴格長於特定程式碼範圍 `S` 的線索：簡單地說 `'a` 需要至少與 `P` 一樣長。

然而，至少對於 Rust 1.0 alpha 時期的 Rust 編譯器來說，這有點過於簡化。主要問題是，一個區塊中由 let 陳述式建立的所有綁定都被賦予了相同的程式碼範圍。

這與我們的簡化定義結合，產生了真正的問題。例如：

```rust
{
    use std::fmt;
    #[derive(Debug)] struct DropLoud<T:fmt::Debug>(&'static str, T);
    impl<T:fmt::Debug> Drop for DropLoud<T> {
        fn drop(&mut self) { println!("dropping {}:{:?}", self.0, self.1); }
    }

    let c1 = DropLoud("c1", 1);
    let c2 = DropLoud("c2", &c1);
}
```

原則上，上面的程式碼是合法的：`c2` 會在 `c1` 之前被丟棄，因此 `c2` 持有對 `c1` 的借用參考（在 `c2` 被丟棄時透過 `fmt::Debug` 實作間接讀取）是可以的。

然而，在 Rust 1.0 alpha 的程式碼範圍結構下，`c1` 和 `c2` 都被賦予了相同的程式碼範圍：即區塊本身的範圍。因此在該上下文中，此「嚴格長於」的定義表示 `c1` *不*嚴格長於 `c2`，因為 `c1` 的存活時間不至少與區塊的父作用域一樣長；它只存活到區塊本身的末尾。

這說明了為什麼「一個區塊中由 let 陳述式建立的所有綁定都被賦予相同的程式碼範圍」是一個問題。

#### 區塊餘量程式碼範圍

此處提出的解決方案（基於原型的經驗）是引入更細粒度的程式碼範圍。此解決方案本質上就是 [Rust PR 21657]，它已經在 `rustc` 中登陸。（這也是為什麼這只是一個附錄，而非 RFC 本體的一部分。）

程式碼範圍仍然保持在樹狀層次結構中，但現在樹中有額外的條目，為更精確的「嚴格長於」關係提供了基礎。

我們為區塊中的每個 let 陳述式引入一個新的程式碼範圍，稱為「區塊餘量」範圍，代表由該 let 陳述式中的綁定所涵蓋的區塊後綴。

例如，給定 `{ let (a, b) = EXPR_1; let c = EXPR_2; ... }`，先前的程式碼範圍結構如下：
```
{ let (a, b) = EXPR_1; let c = EXPR_2; ... }
               +----+          +----+
  +------------------+ +-------------+
+------------------------------------------+
```
因此每個 let 陳述式的父範圍都是整個區塊。

但在新規則下，引入了兩個新的區塊餘量範圍，結構如下：

```
{  let (a, b) = EXPR_1;  let c = EXPR_2; ...  }
                +----+           +----+
   +------------------+  +-------------+
                        +-------------------+   <-- 新增：區塊餘量 2
  +------------------------------------------+  <-- 新增：區塊餘量 1
+---------------------------------------------+
```

第一個 let 陳述式引入了一個涵蓋 `a` 和 `b` 生命週期的區塊餘量範圍。第二個 let 陳述式引入了一個涵蓋 `c` 生命週期的區塊餘量範圍。

每個 let 陳述式繼續作為其初始化表達式的終止範圍。但現在，第二個 let 陳述式範圍的父節點是一個區塊餘量範圍（「區塊餘量 2」），而且重要的是，區塊餘量 2 的父節點是另一個區塊餘量範圍（「區塊餘量 1」）。這樣，我們精確地表示了由每個 let 陳述式綁定的具名值的生命週期，並且知道 `a` 和 `b` 都嚴格長於 `c` 以及在 `EXPR_2` 求值期間建立的暫時值。同樣地，`c` 嚴格長於在其後的 `...` 中建立的綁定和暫時值。

#### 為什麼止步於 let 陳述式？

本 RFC *不*建議我們嘗試更進一步追蹤由*單一* let 陳述式綁定的值的銷毀順序。

這樣的實驗可以作為未來工作的一部分，但目前我們只是繼續將 `a` 和 `b` 賦予相同的作用域；編譯器不嘗試推理它們將以什麼順序被丟棄，因此我們不能例如在 `b` 的任何解構式程式碼中參考從 `a` 借用的資料。

我們不想嘗試產生更細粒度的作用域的主要原因——至少目前不想——是存在一些場景，其中能夠為兩個不同的資料片段賦予相同的區域是*重要的*；特別是，當想要建構循環結構時經常會出現這種情況，如[某些循環結構仍然允許][Cyclic structure still allowed]中所討論。
