> 本文為 [RFC 0320](https://rust-lang.github.io/rfcs/0320-nonzeroing-dynamic-drop.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name：（主體部分無）；unsafe_no_drop_flag
- Start Date：2014-09-24
- RFC PR：[rust-lang/rfcs#320](https://github.com/rust-lang/rfcs/pull/320)
- Rust Issue：[rust-lang/rust#5016](https://github.com/rust-lang/rust/issues/5016)

## 摘要

移除實作 `Drop` 之值的 drop 旗標，並移除與丟棄值相關的自動記憶體歸零行為。

保留動態 drop 語意，方法是讓每個函式維護一組（可能為空的）自動注入的布林旗標，用於追蹤該函式中需要動態追蹤的 drop 義務（我們稱之為「動態 drop 義務」）。

## 動機

目前，在 struct（或 enum）上實作 `Drop` 會在該 struct（以及同樣地，每個 enum 變體）中注入一個隱藏的位元，稱為「drop 旗標」。drop 旗標與 Rust 隱式的已丟棄值歸零機制搭配運作，追蹤一個值是否已被移動到另一個擁有者或已被 drop。（若您不熟悉 Rust 目前實作的這部分，請參閱[「動態 drop 語意如何運作」](#動態-drop-語意如何運作)附錄以瞭解更多細節。）

然而，上述實作並非最佳方案；問題包括：

 * 最重要的是：隱式記憶體歸零是一項隱藏成本，如今所有 Rust 程式都要付出代價，無論是在執行時間還是程式碼大小方面。
   移除 drop 旗標後，我們就能移除隱式記憶體歸零（或至少重新審視其用途——隱式記憶體歸零可能還有其他動機，例如試圖防止秘密資料暴露給不安全程式碼）。

 * 隱藏的位元是不好的：來自 C/C++ 背景的使用者預期 `struct Foo { x: u32, y: u32 }` 佔用 8 位元組，但如果 `Foo` 實作了 `Drop`，隱藏的 drop 旗標會使其大小加倍（16 位元組）。
   請參閱[展示隱藏 drop 旗標語意影響的程式](#展示隱藏-drop-旗標語意影響的程式)附錄以獲得具體說明。注意，當 `Foo` 實作了 `Drop` 時，每個 `Foo` 的實例都攜帶一個 drop 旗標，即使在像 `Vec<Foo>` 這樣的情境中，程式實際上無法從集合中移動出個別的值。
   因此，drop 旗標使用的額外記憶體不受程式堆疊成長的限制；記憶體浪費散佈在整個堆積中。

早期的 RFC（已撤回的 [RFC PR #210]）建議透過從動態 drop 語意切換到「靜態 drop 語意」來解決這個問題，該 RFC 將靜態 drop 語意定義為提前對某些值執行 drop，以確保在任何控制流合併點的 drop 義務集合不會不同，亦即確保要丟棄的值集合在編譯期是靜態已知的。

[RFC PR #210]: https://github.com/rust-lang/rfcs/pull/210

然而，[RFC PR #210] 評論串中的討論指出，其插入提前 drop 的策略不直覺（換言之，drop 策略要麼應該更積極，如同 [RFC PR #239]，要麼應該維持動態 drop 的現狀）。此外，該 RFC 提出的緩解機制（`NoisyDrop`/`QuietDrop`）被認為不可接受。

[RFC PR #239]: https://github.com/rust-lang/rfcs/pull/239

因此，靜態 drop 語意是不可行的。幸運的是，上述策略並非實作動態 drop 語意的唯一方式。我們不需要要求在每個控制流合併點的 drop 義務集合都相同，而是可以進行程序內（intra-procedural）的靜態分析，找出在任何合併點不同的 drop 義務集合，然後注入一組堆疊局部的布林值 drop 旗標來動態追蹤它們。這正是本 RFC 所描述的策略。

預期成果如下：

 * 我們移除所有實作 `Drop` 的 struct/enum 上的 drop 旗標。（仍然有注入的堆疊局部 drop 旗標，但那些應該更廉價地注入和維護。）

 * 由於呼叫 drop 程式碼現在由堆疊局部 drop 旗標處理，且值本身不再有 drop 旗標，我們可以（也將會）移除記憶體歸零。

 * 目前依賴 drop 進行記憶體歸零的函式庫（亦即檢查內容是否為零以決定其 `fn drop` 是否已被呼叫的函式庫）將需要修訂，因為我們將不再有隱式記憶體歸零。

 * 在常見情況下，除了前一點提到的注意事項外，大多數使用 `Drop` 的函式庫完全不需要更改。

## 詳細設計


### Drop 義務

沒有任何 struct 或 enum 具有隱式的 drop 旗標。當一個區域變數被初始化時，這建立了一組「drop 義務」：一組需要被 drop（或移動到新擁有者）的結構路徑（例如區域變數 `a`，或欄位路徑 `b.f.y`）。

區域變數 `x`（其 struct 型別為 `T`）的 drop 義務是透過分析 `T` 的結構來計算的。如果 `T` 本身實作了 `Drop`，那麼 `x` 就是一個 drop 義務。如果 `T` 沒有實作 `Drop`，那麼 drop 義務集合就是 `T` 各欄位 drop 義務的聯集。

當一個路徑被移動到新位置、被函式呼叫消耗，或當控制流到達其擁有者的語彙作用域末端時，該路徑會從 drop 義務集合中移除。

在控制流合併點，例如具有前驅節點 P_1、P_2、...、P_k 以及 drop 義務集合 S_1、S_2、...、S_k 的節點，我們：

 * 首先找出在前驅節點之間不同的 drop 義務集合，亦即以下集合：

     `(S_1 | S_2 | ... | S_k) \ (S_1 & S_2 & ... & S_k)`

   其中 `|` 表示集合聯集，`&` 表示集合交集，`\` 表示集合差集。這些是此合併點引發的動態 drop 義務。注意，如果 `S_1 = S_2 = ... = S_k`，上述集合為空。

 * 合併點本身的 drop 義務集合是所有前驅控制流點 drop 義務的聯集，即上述表示法中的 `(S_1 | S_2 | ... | S_k)`。

   （這裡也可以只用交集；對靜態分析而言實際上沒有差別，因為差集

     `(S_1 | S_2 | ... | S_k) \ (S_1 & S_2 & ... & S_k)`

   的所有元素已經被加入動態 drop 義務集合中了。但如果將動態 drop 義務保留在 drop 義務集合中，整體程式碼轉換會更清楚。）

### 堆疊局部 drop 旗標

對於由合併點引發的每個動態 drop 義務，編譯器負責確保其 drop 程式碼在某個時刻被執行。如有必要，它會注入並維護類似於以下的布林旗標：
```rust
enum NeedsDropFlag { NeedsLocalDrop, DoNotDrop }
```

某些編譯器分析可能能夠識別出實際上不需要追蹤的動態 drop 義務。因此，我們不指定注入的精確布林旗標集合。

### 具有動態 drop 義務的程式碼範例


以下的函式 `f2` 複製自靜態 drop [RFC PR #210]；它在合併點具有不同的 drop 義務集合，因此可能需要注入 `NeedsDropFlag`。

```rust
fn f2() {

    // At the outset, the set of drop obligations is
    // just the set of moved input parameters (empty
    // in this case).

    //                                      DROP OBLIGATIONS
    //                                  ------------------------
    //                                  {  }
    let pDD : Pair<D,D> = ...;
    pDD.x = ...;
    //                                  {pDD.x}
    pDD.y = ...;
    //                                  {pDD.x, pDD.y}
    let pDS : Pair<D,S> = ...;
    //                                  {pDD.x, pDD.y, pDS.x}
    let some_d : Option<D>;
    //                                  {pDD.x, pDD.y, pDS.x}
    if test() {
        //                                  {pDD.x, pDD.y, pDS.x}
        {
            let temp = xform(pDD.y);
            //                              {pDD.x,        pDS.x, temp}
            some_d = Some(temp);
            //                              {pDD.x,        pDS.x, temp, some_d}
        } // END OF SCOPE for `temp`
        //                                  {pDD.x,        pDS.x, some_d}

        // MERGE POINT PREDECESSOR 1

    } else {
        {
            //                              {pDD.x, pDD.y, pDS.x}
            let z = D;
            //                              {pDD.x, pDD.y, pDS.x, z}

            // This drops `pDD.y` before
            // moving `pDD.x` there.
            pDD.y = pDD.x;

            //                              {       pDD.y, pDS.x, z}
            some_d = None;
            //                              {       pDD.y, pDS.x, z, some_d}
        } // END OF SCOPE for `z`
        //                                  {       pDD.y, pDS.x, some_d}

        // MERGE POINT PREDECESSOR 2

    }

    // MERGE POINT: set of drop obligations do not
    // match on all incoming control-flow paths.
    //
    // Predecessor 1 has drop obligations
    // {pDD.x,        pDS.x, some_d}
    // and Predecessor 2 has drop obligations
    // {       pDD.y, pDS.x, some_d}.
    //
    // Therefore, this merge point implies that
    // {pDD.x, pDD.y} are dynamic drop obligations,
    // while {pDS.x, some_d} are potentially still
    // resolvable statically (and thus may not need
    // associated boolean flags).

    // The resulting drop obligations are the following:

    //                                  {pDD.x, pDD.y, pDS.x, some_d}.

    // (... some code that does not change drop obligations ...)

    //                                  {pDD.x, pDD.y, pDS.x, some_d}.

    // END OF SCOPE for `pDD`, `pDS`, `some_d`
}
```

在靜態分析識別出所有動態 drop 義務之後，會注入程式碼來維護堆疊局部 drop 旗標，並在適當的時機執行必要的 drop。以下是更新後的 `fn f2`，包含注入程式碼的近似版本。

注意：我們說「近似」，是因為需要確保 drop 旗標的更新方式與潛在的任務 `fail!`/`panic!` 相容，因為堆疊展開（stack unwinding）必須知道哪些狀態需要被 drop；也就是說，你需要在開始評估可能失敗的運算式來初始化 `pDD.y` *之前*，先初始化 `_pDD_dot_x`。


```rust
fn f2_rewritten() {

    // At the outset, the set of drop obligations is
    // just the set of moved input parameters (empty
    // in this case).

    //                                      DROP OBLIGATIONS
    //                                  ------------------------
    //                                  {  }
    let _drop_pDD_dot_x : NeedsDropFlag;
    let _drop_pDD_dot_y : NeedsDropFlag;

    _drop_pDD_dot_x = DoNotDrop;
    _drop_pDD_dot_y = DoNotDrop;

    let pDD : Pair<D,D>;
    pDD.x = ...;
    _drop_pDD_dot_x = NeedsLocalDrop;
    pDD.y = ...;
    _drop_pDD_dot_y = NeedsLocalDrop;

    //                                  {pDD.x, pDD.y}
    let pDS : Pair<D,S> = ...;
    //                                  {pDD.x, pDD.y, pDS.x}
    let some_d : Option<D>;
    //                                  {pDD.x, pDD.y, pDS.x}
    if test() {
        //                                  {pDD.x, pDD.y, pDS.x}
        {
            _drop_pDD_dot_y = DoNotDrop;
            let temp = xform(pDD.y);
            //                              {pDD.x,        pDS.x, temp}
            some_d = Some(temp);
            //                              {pDD.x,        pDS.x, temp, some_d}
        } // END OF SCOPE for `temp`
        //                                  {pDD.x,        pDS.x, some_d}

        // MERGE POINT PREDECESSOR 1

    } else {
        {
            //                              {pDD.x, pDD.y, pDS.x}
            let z = D;
            //                              {pDD.x, pDD.y, pDS.x, z}

            // This drops `pDD.y` before
            // moving `pDD.x` there.
            _drop_pDD_dot_x = DoNotDrop;
            pDD.y = pDD.x;

            //                              {       pDD.y, pDS.x, z}
            some_d = None;
            //                              {       pDD.y, pDS.x, z, some_d}
        } // END OF SCOPE for `z`
        //                                  {       pDD.y, pDS.x, some_d}

        // MERGE POINT PREDECESSOR 2

    }

    // MERGE POINT: set of drop obligations do not
    // match on all incoming control-flow paths.
    //
    // Predecessor 1 has drop obligations
    // {pDD.x,        pDS.x, some_d}
    // and Predecessor 2 has drop obligations
    // {       pDD.y, pDS.x, some_d}.
    //
    // Therefore, this merge point implies that
    // {pDD.x, pDD.y} are dynamic drop obligations,
    // while {pDS.x, some_d} are potentially still
    // resolvable statically (and thus may not need
    // associated boolean flags).

    // The resulting drop obligations are the following:

    //                                  {pDD.x, pDD.y, pDS.x, some_d}.

    // (... some code that does not change drop obligations ...)

    //                                  {pDD.x, pDD.y, pDS.x, some_d}.

    // END OF SCOPE for `pDD`, `pDS`, `some_d`

    // rustc-inserted code (not legal Rust, since `pDD.x` and `pDD.y`
    // are inaccessible).

    if _drop_pDD_dot_x { mem::drop(pDD.x); }
    if _drop_pDD_dot_y { mem::drop(pDD.y); }
}
```

注意，在以下程式碼片段中：
```rust
       _drop_pDD_dot_y = DoNotDrop;
       let temp = xform(pDD.y);
```
這是沒問題的，部分原因是評估識別符 `xform` 是不會失敗的。如果改為：
```rust
       _drop_pDD_dot_y = DoNotDrop;
       let temp = lookup_closure()(pDD.y);
```
那就不正確了，因為我們需要在 `lookup_closure()` 呼叫*之後*才將 `_drop_pDD_dot_y` 設為 `DoNotDrop`。

從智識上更誠實的寫法可能是將轉換寫成：
```rust
       let temp = lookup_closure()({ _drop_pDD_dot_y = DoNotDrop; pDD.y });
```


### 控制流敏感性

注意，動態 drop 義務是基於控制流分析的，*而非*僅基於程式碼的語彙巢狀結構。

特別是：如果控制流在像 if 運算式的地方分裂，但兩個分支從不會合，那麼它們可以有完全不同的 drop 義務集合。

這很重要，因為在像迴圈這樣的編碼模式中，經常可以看到在 `break` 之前的 drop 義務集合與迴圈重複的點（如 `continue` 或 `loop` 區塊的結尾）不同。

```rust
    // At the outset, the set of drop obligations is
    // just the set of moved input parameters (empty
    // in this case).

    //                                      DROP OBLIGATIONS
    //                                  ------------------------
    //                                  {  }
    let mut pDD : Pair<D,D> = mk_dd();
    let mut maybe_set : D;

    //                                  {         pDD.x, pDD.y }
    'a: loop {
        // MERGE POINT

        //                                  {     pDD.x, pDD.y }
        if test() {
            //                                  { pDD.x, pDD.y }
            consume(pDD.x);
            //                                  {        pDD.y }
            break 'a;
        }
        // *not* merge point (only one path, the else branch, flows here)

        //                                  {     pDD.x, pDD.y }

        // never falls through; must merge with 'a loop.
    }

    // RESUME POINT: break 'a above flows here

    //                                  {                pDD.y }

    // This is the point immediately preceding `'b: loop`; (1.) below.

    'b: loop {
        // MERGE POINT
        //
        // There are *three* incoming paths: (1.) the statement
        // preceding `'b: loop`, (2.) the `continue 'b;` below, and
        // (3.) the end of the loop's block below.  The drop
        // obligation for `maybe_set` originates from (3.).

        //                                  {            pDD.y, maybe_set }

        consume(pDD.y);

        //                                  {                 , maybe_set }

        if test() {
            //                                  {             , maybe_set }
            pDD.x = mk_d();
            //                                  { pDD.x       , maybe_set }
            break 'b;
        }

        // *not* merge point (only one path flows here)

        //                                  {                 , maybe_set }

        if test() {
            //                                  {             , maybe_set }
            pDD.y = mk_d();

            // This is (2.) referenced above.   {        pDD.y, maybe_set }
            continue 'b;
        }
        // *not* merge point (only one path flows here)

        //                                  {                 , maybe_set }

        pDD.y = mk_d();
        // This is (3.) referenced above.   {            pDD.y, maybe_set }

        maybe_set = mk_d();
        g(&maybe_set);

        // This is (3.) referenced above.   {            pDD.y, maybe_set }
    }

    // RESUME POINT: break 'b above flows here

    //                                  {         pDD.x       , maybe_set }

    // when we hit the end of the scope of `maybe_set`;
    // check its stack-local flag.
```

同樣地，`return` 陳述式代表另一種控制流跳躍，跳到函式的結尾。

### 移除隱式記憶體歸零

有了上述機制，剩下的就相對簡單了。編譯器可以修訂為不再在實作 `Drop` 的 struct 和 enum 中注入 drop 旗標，同樣地也可以移除記憶體歸零。

除此之外，函式庫顯然需要審計是否依賴隱式記憶體歸零。

## 缺點

不這樣做的唯一理由是：

 1. 某些假設性的理由要*繼續*進行隱式記憶體歸零，或

 2. 我們想要放棄動態 drop 語意。

此時 Felix 認為 Rust 社群已經提出了支持保留動態 drop 語意的有力論據。

## 替代方案

* 靜態 drop 語意 [RFC PR #210] 在本文件中已被多次引用。

* 積極 drop（eager drops）[RFC PR #239] 是一種更積極的語意，會在值最後一次使用後立即丟棄。這可能會使許多 RAII 風格的編碼模式失效。

## 可選擴充

### 識別動態 drop 義務的 lint

新增一個 lint（預設設為 `allow`），報告潛在的動態 drop 義務，讓終端使用者程式碼可以選擇性地啟用報告。預期效益如下：

 1. 開發者可能原本打算在函式內的所有路徑上將值移動到其他地方，以及

 2. 開發者可能想知道有多少布林動態 drop 旗標被潛在地注入到他們的程式碼中。

## 未解決的問題

### 如何處理從 `array[index_expr]` 移動出來

Niko 今天向我指出，我的原型沒有正確處理從 `array[index_expr]` 移動出來的情況。我原本假設我們會直接禁止這種運算式（或者它們本來就應該是非法的）。

但它們目前並非非法，而且上述假設應該要明確說明。否則，我們應該以其他方式解決這個問題。

具體來說，以下是目前可以執行的程式碼：

```rust
#[deriving(Show)]
struct AnnounceDrop { name: &'static str }

impl Drop for AnnounceDrop {
    fn drop(&mut self) { println!("dropping {}", self.name); }
}

fn foo<A>(a: [A, ..3], i: uint) -> A {
    a[i]
}

fn main() {
    let a = [AnnounceDrop { name: "fst" },
             AnnounceDrop { name: "snd" },
             AnnounceDrop { name: "thd" }];
    let r = foo(a, 1);
    println!("foo returned {}", r);
}
```

輸出為：
```
dropping fst
dropping thd
foo returned AnnounceDrop { name: snd }
dropping snd
```

因為它先將整個陣列移動到 `foo` 中，然後 `foo` 傳回第二個元素，但仍然需要 drop 陣列的其餘部分。

嵌入的 drop 旗標和歸零機制當然能無縫支援這種情況。但本 RFC 的整個重點就是要去除嵌入的逐值 drop 旗標。

如果我們想繼續支援從 `a[i]` 移動出來（而我們可能想要這樣做，我在這一點上已被說服），那麼 drop 旗標需要處理這種情況。我們目前的想法是，可以透過對已被移動出來的陣列使用單一個 *`uint`* 旗標（相對於其他地方使用的布林值）來支援它。該 `uint` 旗標代表「drop 陣列中的所有元素，*除了*旗標中列出的那個」。（如果只在一個分支上被移動出來而另一個沒有，那麼我們會使用 `Option<uint>`，或者仍然使用 `uint` 並以某個無效索引值來代表未移動的情況，例如陣列的長度。）

### 我們是否應該保留 `#[unsafe_no_drop_flag]`？

目前有一個 `unsafe_no_drop_flag` 屬性，用於表示不應將 drop 旗標與 struct/enum 關聯，取而代之的是使用者編寫的 drop 程式碼會被執行多次（因此必須內部防範自身的副作用；例如，不要嘗試釋放 `Vec` 的後備緩衝區超過一次，而是在 `Vec` 本身中追蹤該緩衝區是否已被釋放）。

「顯而易見」的做法是移除 `unsafe_no_drop_flag`，因為逐值 drop 旗標即將消失。然而，我們*可以*保留該屬性，只是重新定義其含義為：*永不*為此值注入動態堆疊局部 drop 旗標。就像今天一樣，直接多次執行 drop 程式碼。

無論如何，由於該屬性的語意是不穩定的，我們會將其加入功能閘控（feature-gate），功能名稱為 `unsafe_no_drop_flag`。

## 附錄

### 動態 drop 語意如何運作

（本節僅呈現關於 `drop` 語意以及 drop 旗標在 Rust 目前運作方式的背景資訊；它不包含本 RFC 所提議之變更的任何討論。）

實作 `Drop` 的 struct 或 enum 在建構時會自動將其 drop 旗標設為非零值。當嘗試 drop 該 struct 或 enum 時（亦即當控制流到達其擁有者的語彙作用域末端時），注入的黏合程式碼只有在其 drop 旗標為非零時才會執行相關的 `fn drop`。

此外，編譯器注入程式碼以確保當值被移動到記憶體中的新位置或被 drop 時，原始記憶體會被完全歸零。

實作 `Drop` 的 struct/enum 定義可以加上 `#[unsafe_no_drop_flag]` 屬性標記。加上此標記後，struct/enum 內部不會嵌入隱藏的 drop 旗標。在此情況下，注入的黏合程式碼會無條件地執行相關的黏合程式碼，即使 struct/enum 值可能已被移動到記憶體中的新位置或已被 drop（在這兩種情況下，代表該值的記憶體都已被歸零）。

以上有幾項含義：

 * 程式可以透過先將值的記憶體歸零，來手動跳過與該值相關的 drop 程式碼。

 * 標記了 `unsafe_no_drop_flag` 的 struct 的 `Drop` 實作必須假設它會被呼叫超過一次。（然而，第一次之後的每次 `drop` 呼叫都會收到歸零的記憶體。）

#### 展示隱藏 drop 旗標語意影響的程式

```rust
#![feature(macro_rules)]

use std::fmt;
use std::mem;

#[deriving(Clone,Show)]
struct S {  name: &'static str }

#[deriving(Clone,Show)]
struct Df { name: &'static str }

#[deriving(Clone,Show)]
struct Pair<X,Y>{ x: X, y: Y }

static mut current_indent: uint = 0;

fn indent() -> String {
    String::from_char(unsafe { current_indent }, ' ')
}

impl Drop for Df {
    fn drop(&mut self) {
        println!("{}dropping Df {}", indent(), self.name)
    }
}

macro_rules! struct_Dn {
    ($Dn:ident) => {

        #[unsafe_no_drop_flag]
        #[deriving(Clone,Show)]
        struct $Dn { name: &'static str }

        impl Drop for $Dn {
            fn drop(&mut self) {
                if unsafe { (0,0) == mem::transmute::<_,(uint,uint)>(self.name) } {
                    println!("{}dropping already-zeroed {}",
                             indent(), stringify!($Dn));
                } else {
                    println!("{}dropping {} {}",
                             indent(), stringify!($Dn), self.name)
                }
            }
        }
    }
}

struct_Dn!(DnA)
struct_Dn!(DnB)
struct_Dn!(DnC)

fn take_and_pass<T:fmt::Show>(t: T) {
    println!("{}t-n-p took and will pass: {}", indent(), &t);
    unsafe { current_indent += 4; }
    take_and_drop(t);
    unsafe { current_indent -= 4; }
}

fn take_and_drop<T:fmt::Show>(t: T) {
    println!("{}t-n-d took and will drop: {}", indent(), &t);
}

fn xform(mut input: Df) -> Df {
    input.name = "transformed";
    input
}

fn foo(b: || -> bool) {
    let mut f1 = Df  { name: "f1" };
    let mut n2 = DnC { name: "n2" };
    let f3 = Df  { name: "f3" };
    let f4 = Df  { name: "f4" };
    let f5 = Df  { name: "f5" };
    let f6 = Df  { name: "f6" };
    let n7 = DnA { name: "n7" };
    let _fx = xform(f6);           // `f6` consumed by `xform`
    let _n9 = DnB { name: "n9" };
    let p = Pair { x: f4, y: f5 }; // `f4` and `f5` moved into `p`
    let _f10 = Df { name: "f10" };

    println!("foo scope start: {}", (&f3, &n7));
    unsafe { current_indent += 4; }
    if b() {
        take_and_pass(p.x); // `p.x` consumed by `take_and_pass`, which drops it
    }
    if b() {
        take_and_pass(n7); // `n7` consumed by `take_and_pass`, which drops it
    }

    // totally unsafe: manually zero the struct, including its drop flag.
    unsafe fn manually_zero<S>(s: &mut S) {
        let len = mem::size_of::<S>();
        let p : *mut u8 = mem::transmute(s);
        for i in range(0, len) {
            *p.offset(i as int) = 0;
        }
    }
    unsafe {
        manually_zero(&mut f1);
        manually_zero(&mut n2);
    }
    println!("foo scope end");
    unsafe { current_indent -= 4; }

    // here, we drop each local variable, in reverse order of declaration.
    // So we should see the following drop sequence:
    // drop(f10), printing "Df f10"
    // drop(p)
    //   ==> drop(p.y), printing "Df f5"
    //   ==> attempt to drop(and skip) already-dropped p.x, no-op
    // drop(_n9), printing "DnB n9"
    // drop(_fx), printing "Df transformed"
    // attempt to drop already-dropped n7, printing "already-zeroed DnA"
    // no drop of `f6` since it was consumed by `xform`
    // no drop of `f5` since it was moved into `p`
    // no drop of `f4` since it was moved into `p`
    // drop(f3), printing "f3"
    // attempt to drop manually-zeroed `n2`, printing "already-zeroed DnC"
    // attempt to drop manually-zeroed `f1`, no-op.
}

fn main() {
    foo(|| true);
}
```
