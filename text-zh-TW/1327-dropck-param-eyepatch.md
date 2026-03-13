> 本文為 [RFC 1327](https://rust-lang.github.io/rfcs/1327-dropck-param-eyepatch.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：dropck_eyepatch、generic_param_attrs
- 開始日期：2015-10-19
- RFC PR：[rust-lang/rfcs#1327](https://github.com/rust-lang/rfcs/pull/1327)
- Rust Issue：[rust-lang/rust#34761](https://github.com/rust-lang/rust/issues/34761)

## 摘要
[summary]: #summary

改進 [RFC 1238][]（非參數化 dropck）中的無防護逃生口（unguarded-escape-hatch），使其不再以單一屬性跳過某型別解構子的*所有* dropck 約束，而是改用更精確的系統，明確指定解構子保證不會存取哪些型別和／或生命週期參數。

具體來說，本 RFC 提議新增將屬性附加到泛型參數（即生命週期和型別參數）綁定位置的能力。在此能力之上，本 RFC 提議新增一個 `#[may_dangle]` 屬性，用來表示某個生命週期或型別持有的資料在該 `drop` 呼叫的動態範圍內不得被存取。

作為附帶效果，本提案也啟用了在泛型型別和生命週期參數的正式宣告上新增屬性的能力。

本 RFC 中的提案旨在作為*暫時性*解決方案（類似 `#[fundamental]`），且*不會*以目前的形式穩定化。我們預期將在後續的 RFC 中提出更全面的方案。

[RFC 1238]: https://github.com/rust-lang/rfcs/blob/master/text/1238-nonparametric-dropck.md
[RFC 769]: https://github.com/rust-lang/rfcs/blob/master/text/0769-sound-generic-drop.md

## 動機
[motivation]: #motivation

[RFC 1238] 中的無防護逃生口（UGEH）是一個粗糙的工具：當你使用 `unsafe_destructor_blind_to_params` 時，你是在宣稱你的解構子不會存取借用資料，而該資料的型別包含該型別的*任何*生命週期或型別參數。

例如，目前 `RawVec<T>`（位於 `liballoc/`）的解構子看起來像這樣：

```rust
impl<T> Drop for RawVec<T> {
    #[unsafe_destructor_blind_to_params]
    /// Frees the memory owned by the RawVec *without* trying to Drop its contents.
    fn drop(&mut self) {
        [... free memory using global system allocator ...]
    }
}
```

上述程式碼在目前是健全的，因為該解構子不會呼叫任何可以存取型別 `T` 值中借用資料的方法，所以我們不需要在省略 `unsafe_destructor_blind_to_params` 屬性時強制施加的丟棄順序約束。

雖然上述屬性對目前許多使用情境已經足夠，但對其他有趣的情境來說還不夠精細。特別是，它無法表達解構子不會存取型別參數*子集*背後的借用資料。

以下是兩個具體的例子，說明了這個需求的產生：

### 範例：`CheckedHashMap`

最初的 Sound Generic Drop 提案（[RFC 769][]）有一個[附錄][RFC 769 CheckedHashMap]，其中包含一個 `CheckedHashMap<K, V>` 型別的範例，該型別在其解構子中呼叫了 map 中所有 key 的雜湊碼方法。這顯然是一個我們*無法*宣稱不會存取可能隱藏在 `K` 背後的借用資料的型別，因此在此型別上使用粗糙的 `unsafe_destructor_blind_to_params` 屬性將是不健全的。

然而，`CheckedHashMap` 的 `V` 參數的值，在所有可能的情況下，都*不會*被 `CheckedHashMap` 的解構子存取。如果是這種情況，那麼用一個包含對 map 其他部分的參考（例如，對 map 中 key 或其他 value 的參考）的型別來實體化 `V` 應該是健全的。然而，我們目前無法表達這一點：沒有辦法表示 `CheckedHashMap` 不會存取*僅*在 `V` 背後的借用資料。

[RFC 769 CheckedHashMap]: https://github.com/rust-lang/rfcs/blob/master/text/0769-sound-generic-drop.md#appendix-a-why-and-when-would-drop-read-from-borrowed-data

### 範例：`Vec<T, A:Allocator=DefaultAllocator>`

Rust 開發者已經[討論了很長時間][RFC Issue 538]，關於新增一個 `Allocator` trait，讓使用者可以覆寫像 `Vec` 和 `HashMap` 這樣的集合型別所使用的後備儲存配置器。

例如，我們想將上面的 `RawVec` 泛化如下：

```rust
#[unsafe_no_drop_flag]
pub struct RawVec<T, A:Allocator=DefaultAllocator> {
    ptr: Unique<T>,
    cap: usize,
    alloc: A,
}

impl<T, A:Allocator> Drop for RawVec<T, A> {
    #[should_we_put_ugeh_attribute_here_or_not(???)]
    /// Frees the memory owned by the RawVec *without* trying to Drop its contents.
    fn drop(&mut self) {
        [... free memory using self.alloc ...]
    }
}
```

然而，我們*無法*健全地在今天使用 `unsafe_destructor_blind_to_params` UGEH 屬性於解構子中進行記憶體釋放的集合上新增配置器參數，因為這個粗糙的工具會允許某人寫出這樣的程式碼：

```rust
// (`ArenaAllocator`, when dropped, automatically frees its allocated blocks)

// (Usual pattern for assigning same extent to `v` and `a`.)
let (v, a): (Vec<Stuff, &ArenaAllocator>, ArenaAllocator);

a = ArenaAllocator::new();
v = Vec::with_allocator(&a);

... v.push(stuff) ...

// at end of scope, `a` may be dropped before `v`, invalidating
// soundness of subsequent invocation of destructor for `v` (because
// that would try to free buffer of `v` via `v.buf.alloc` (== `&a`)).
```

目前阻止上述不健全程式碼的唯一方法是從 `RawVec`／`Vec` 移除 `unsafe_destructor_blind_to_params`，但這會破壞其他程式碼（例如，使用 `Vec` 作為[循環圖結構][dropck_legal_cycles.rs]的後備儲存的程式碼）。

[RFC Issue 538]: https://github.com/rust-lang/rfcs/issues/538

[dropck_legal_cycles.rs]: https://github.com/rust-lang/rust/blob/098a7a07ee6d11cf6d2b9d18918f26be95ee2f66/src/test/run-pass/dropck_legal_cycles.rs

## 詳細設計
[detailed design]: #detailed-design

首先：本 RFC 中的提案旨在作為*暫時性*解決方案（類似 `#[fundamental]`），且*不會*以目前的形式穩定化。我們預期將在後續的 RFC 中提出更全面的方案。

話雖如此，以下是提議的短期解決方案：

 1. 新增將屬性附加到綁定正式生命週期或型別參數的語法的能力。就本 RFC 而言，語法中唯一需要此類屬性的地方是 `impl` 區塊，如 `impl<T> Drop for Type<T> { ... }`

 2. 新增一個新的細粒度屬性 `may_dangle`，它附加在 `Drop` 實作的生命週期或型別參數的綁定位置上。本 RFC 有時會稱這個屬性為「眼罩」（eyepatch），因為它不會讓 dropck 完全失明；只是讓它在一「側」失明。

 3. 新增一項新要求：任何使用 `#[may_dangle]` 屬性的 `Drop` 實作都必須宣告為 `unsafe impl`。這反映了這類 `Drop` 實作對其行為有額外的約束（即不能存取某些類型的資料），這些約束不會被編譯器驗證，因此必須由程式設計師驗證。

 4. 移除 `unsafe_destructor_blind_to_params`，因為它的所有用途都應該可以透過 `#[may_dangle]` 來表達。

### 生命週期或型別參數上的屬性

這是語法的一個簡單擴充。

它由 feature gate `generic_param_attrs` 守護。

以下這樣的構造現在將變為合法。

在單一型別參數上使用眼罩屬性的範例：
```rust
unsafe impl<'a, #[may_dangle] X, Y> Drop for Foo<'a, X, Y> {
    ...
}
```

在生命週期參數上使用眼罩屬性的範例：
```rust
unsafe impl<#[may_dangle] 'a, X, Y> Drop for Bar<'a, X, Y> {
    ...
}
```

在多個參數上使用眼罩屬性的範例：
```rust
unsafe impl<#[may_dangle] 'a, X, #[may_dangle] Y> Drop for Baz<'a, X, Y> {
    ...
}
```

這些屬性只寫在泛型參數的正式綁定位置旁邊。*使用*位置（即回頭參照這些參數的地方）繼續不允許使用屬性。

所以以下是合法的語法：

```rust
unsafe impl<'a, #[may_dangle] X, Y> Drop for Foo<'a, X, Y> {
    ...
}
```

而以下則是非法的語法（至少目前是）：

```rust
unsafe impl<'a, X, Y> Drop for Foo<'a, #[may_dangle] X, Y> {
    ...
}
```


### 「眼罩」屬性

新增一個新屬性 `#[may_dangle]`（「眼罩」）。

它由 feature gate `dropck_eyepatch` 守護。

眼罩類似於 `unsafe_destructor_blind_to_params`：它是 `Drop` 實作的一部分，旨在宣稱解構子保證不會存取透過 `self` 可存取的某些類型資料。

主要的差異在於眼罩是套用在單一泛型參數上的：`#[may_dangle] ARG`。這精確地指定了解構子對什麼是「失明」的（即 dropck 會將哪些東西視為該型別的解構子無法存取的）。

對於給定的眼罩，`ARG` 可以提供兩種東西：該型別的某個型別參數，或該型別的某個生命週期參數。

當用在型別上時，例如 `#[may_dangle] T`，程式設計師是在宣稱對該型別的值的唯一使用將是移動或丟棄它們。因此，不會存取該型別值的欄位，也不會呼叫其方法（除了在值被丟棄時由該型別的解構子執行的任何存取）。這確保在 `'a` 與當前正在銷毀的值具有相同生命週期的情境下（因此兩者之間的精確銷毀順序對編譯器來說是未知的），不會存取任何懸垂參考（例如當 `T` 被實體化為 `&'a u32` 時）。

當用在生命週期上時，例如 `#[may_dangle] 'a`，程式設計師是在宣稱解構子不會存取生命週期為 `'a` 的參考背後的任何資料。因此，不會存取 `&'a Struct` 型別值的欄位，也不會呼叫其方法，確保解構子永遠不會存取任何懸垂參考。

### 要求使用眼罩的 Drop 實作必須是 `unsafe`

最後一個細節是在編譯器中新增一個額外的檢查，以確保任何在 `Drop` 實作中使用 `#[may_dangle]` 的情況都要求該實作區塊使用 `unsafe impl`。<sup>[2](#footnote1)</sup>

這反映了使用 `#[may_dangle]` 是程式設計師對 `Drop` 實作行為的宣稱，必須由程式設計師手動驗證。這類似於 `unsafe impl` 的其他用法（除了 `Drop` trait 本身不是 `unsafe trait` 這一事實）。

#### 改編自 Rustonomicon 的範例

[nomicon dropck]: https://doc.rust-lang.org/nightly/nomicon/dropck.html

那麼，改編 Rustonomicon [Drop 檢查][nomicon dropck]章節中的一些範例，我們將能夠寫出以下程式碼。

在生命週期參數上使用眼罩的範例：

```rust
struct InspectorA<'a>(&'a u8, &'static str);

unsafe impl<#[may_dangle] 'a> Drop for InspectorA<'a> {
    fn drop(&mut self) {
        println!("InspectorA(_, {}) knows when *not* to inspect.", self.1);
    }
}
```

在型別參數上使用眼罩的範例：

```rust
use std::fmt;

struct InspectorB<T: fmt::Display>(T, &'static str);

unsafe impl<#[may_dangle] T: fmt::Display> Drop for InspectorB<T> {
    fn drop(&mut self) {
        println!("InspectorB(_, {}) knows when *not* to inspect.", self.1);
    }
}
```

以上兩個範例與使用舊的 `unsafe_destructor_blind_to_params` UGEH 屬性大致相同。

#### 範例：RawVec

要正確地（即健全地且不破壞現有程式碼地）將[動機](#motivation)中的 `RawVec` 泛化以支援 `Allocator`，我們現在會寫：

```rust
unsafe impl<#[may_dangle]T, A:Allocator> Drop for RawVec<T, A> {
    /// Frees the memory owned by the RawVec *without* trying to Drop its contents.
    fn drop(&mut self) {
        [... free memory using self.alloc ...]
    }
}
```

這裡使用 `#[may_dangle] T` 宣稱即使解構子可能透過 `A` 存取借用資料（因此 dropck 必須為出現在 `A` 型別中的生命週期施加丟棄順序約束），開發者保證不會透過型別 `T` 存取借用資料。

後者即使使用 `unsafe_destructor_blind_to_params` 也無法表達；沒有辦法表示某個型別不會在其解構子中存取 `T`，同時確保 `RawVec<T, A>` 和 `A` 之間正確的丟棄順序關係。

#### 範例：多個生命週期

範例：上面的 `InspectorA` 攜帶了一個 `&'static str`，從解構子中存取它總是安全的。

如果我們想稍微泛化這個型別，我們可能會寫：

```rust
struct InspectorC<'a,'b,'c>(&'a str, &'b str, &'c str);

unsafe impl<#[may_dangle] 'a, 'b, #[may_dangle] 'c> Drop for InspectorC<'a,'b,'c> {
    fn drop(&mut self) {
        println!("InspectorA(_, {}, _) knows when *not* to inspect.", self.1);
    }
}
```

這個型別與 `InspectorA` 一樣，在其解構子中只小心地存取它持有的 `&str`；但現在借用的字串切片不再具有 `'static` 生命週期，所以我們必須確保不要宣稱我們對其生命週期（`'b`）是失明的。

（這個範例也說明了可以將多個眼罩屬性實例附加到一個解構子上，每個實例的 `ARG` 都不同。）

根據上述定義，以下程式碼將正確編譯和執行：

```rust
fn this_will_work() {
    let b; // ensure that `b` strictly outlives `i`.
    let (i,a,c);
    a = format!("a");
    b = format!("b");
    c = format!("c");
    i = InspectorC(a, b, c);
}
```

而以下程式碼將被編譯器拒絕：

```rust
fn this_will_not_work() {
    let (a,c);
    let (i,b); // OOPS: `b` not guaranteed to survive for `i`'s destructor.
    a = format!("a");
    b = format!("b");
    c = format!("c");
    i = InspectorC(a, b, c);
}
```

### 語意

你可能會問，這是如何運作的？

這個想法其實很簡單：dropck 規則大致保持不變，只有一個小小的變化。

此時的 Drop 檢查規則基本上是說：

> 如果 `v` 的型別擁有型別為 `D` 的資料，其中
>
>  (1.) `impl Drop for D` 要麼是型別參數化的，要麼是對 `'a` 的生命週期參數化的，而且
>  (2.) `D` 的結構可以到達型別為 `&'a _` 的參考，
>
> 則 `'a` 必須嚴格地比 `v` 的作用域存活更久

我們想要做的主要變更是在第二個條件上。不再只是說「`D` 的結構可以到達型別為 `&'a _` 的參考」，我們想要先將 `D` 中被眼罩覆蓋的生命週期和型別分別替換為 `'static` 和 `()`。稱這個修改後的型別為 `patched(D)`。

那麼新的條件就是：

>  (2.) patched(D) 的結構可以到達型別為 `&'a _` 的參考，

*其他所有東西*都保持不變。

特別是，修補替換*只*針對特定的解構子套用。僅僅因為 `Vec<T>` 對 `T` 是失明的，並不意味著在丟棄順序約束方面我們會忽略在 `T` 處實體化的實際型別。

例如，在 `Vec<InspectorC<'a,'name,'c>>` 中，即使當我們考慮 `impl Drop for Vec` 時，`Vec` 本身對整個型別 `InspectorC<'a, 'name, 'c>` 是失明的，我們*仍然*尊重 `'name` 必須嚴格地比 `Vec` 存活更久的約束（因為我們繼續考慮所有作為值 `v` 擁有的資料的 `D`，包括當 `D` == `InspectorC<'a,'name,'c>` 時）。

### 原型
[prototype]: #prototype

pnkfelix 已經實作了 `#[may_dangle]` 屬性的概念驗證[實作][pnkfelix prototype]。它使用我們在編譯器中已有的替換機制來表達上述語意。

### 原型的限制（非設計的一部分）

在此我們註記目前原型的一些限制。這些限制*並非*作為功能規格的一部分提出。

<a name="footnote1">2.</a> 編譯器尚未強制（甚至允許）對使用 `#[may_dangle]` 屬性的 `Drop` 實作使用 `unsafe impl`。

修復上述限制應該只是工程問題，而非該功能在語言層面設計上需要克服的根本障礙。

[pnkfelix prototype]: https://github.com/pnkfelix/rust/commits/dropck-eyepatch

## 缺點
[drawbacks]: #drawbacks

### 醜陋

這個屬性，就像原來的 `unsafe_destructor_blind_to_params` UGEH 屬性一樣，很醜。

### 未經檢查的宣稱令人不滿

如果能實際改變語言，使編譯器可以檢查程式設計師所做的宣稱，而不是信任它們，那會更好。（pnkfelix 對此有一些想法，這些想法大部分反映在他在 [RFC 1238 替代方案][RFC 1238 alternatives]中所寫的內容。）

[RFC 1238 alternatives]: https://github.com/rust-lang/rfcs/blob/master/text/1238-nonparametric-dropck.md#continue-supporting-parametricity

## 替代方案
[alternatives]: #alternatives

注意：本 RFC 的替代方案部分特別值得注意，因為這裡的想法可能作為更全面的長期方案的基礎。

### 透過（聚焦的）where 子句讓 dropck「重新看見」

這個想法是保留 UGEH 屬性這個粗糙的鐵鎚。你先透過它退出 dropck 排序約束，然後再透過 `where` 子句加回排序約束。

（所討論的排序約束通常會由 dropck 分析*隱含*；重點是 UGEH 正在退出該分析，所以我們現在要把它們加回來。）

以下是用這種方式表達的配置器範例：

```rust
impl<T, A:Allocator> Drop for RawVec<T, A> {
    #[unsafe_destructor_blind_to_params]
    /// Frees the memory owned by the RawVec *without* trying to Drop its contents.
    fn drop<'s>(&'s mut self) where A: 's {
    //                        ~~~~~~~~~~~
    //                             |
    //                             |
    // This constraint (that `A` outlives `'s`), and other conditions
    // relating `'s` and `Self` are normally implied by Rust's type
    // system, but `unsafe_destructor_blind_to_params` opts out of
    // enforcing them. This `where`-clause is opting back into *just*
    // the `A:'s` again.
    //
    // Note we are *still* opting out of `T: 's` via
    // `unsafe_destructor_blind_to_params`, and thus our overall
    // goal (of not breaking code that relies on `T` not having to
    // survive the destructor call) is accomplished.

        [... free memory using self.alloc ...]
    }
}
```

如果我們能讓這個方法運作，那看起來還不錯。它確實避免了眼罩屬性的一些問題。

fn-drop-with-where-clauses 的優點：

  * 由於眼罩屬性僅限於型別和生命週期參數，這種方法更具表達力，因為它允許在約束中放入型別投影。

fn-drop-with-where-clauses 的缺點：

  * 我們的實作策略尚不 100% 明確，而眼罩屬性確實有一個[原型][prototype]。

    我實際上不太重視這個缺點；解決它可能只是嘗試去做的問題：例如，在建立 ADT 的表示時建構 where 子句集合，然後讓 `dropck` 在需要時實體化並插入它們。

  * 對開發者來說可能有錯誤的人因工程學：讓粗糙的鐵鎚引入各種潛在的不健全性，然後依賴開發者保持 `fn drop` 上的 `where` 子句集合保持最新，這似乎很糟糕。

    如果語言和編譯器停滯不前，這將是一個相當嚴重的缺點。但我的意圖／目標是最終加入[健全的編譯器分析][wait-for-proper-parametricity]。換句話說，在未來，我會更關心使用健全分析的程式碼的人因工程學。我不會擔心與 UGEH 逃生口相關的「陷阱」。

（我最想傳達的是，我相信眼罩屬性和 fn-drop-with-where-clauses 都能夠解決我目前面臨的實際問題，我對任一提案被接受都會感到滿意。）

### 等待適當的參數性
[wait-for-proper-parametricity]: #wait-for-proper-parametricity

如[缺點][drawbacks]中所暗示的，原則上我們可以提供與眼罩（作為 dropck 的細粒度逃生口）所提供的類似表達力，方法是提供某種語言擴充，讓編譯器能根據程式設計師的標註來實際分析程式碼，指出哪些型別和生命週期不被函式使用。

在我看來，我對此有兩種想法（但兩者都傾向於支持本 RFC 而非等待健全的編譯器分析）：

 1. 我們永遠需要逃生口。程式設計師永遠需要一種方式來宣稱她知道為真的事情，即使編譯器無法證明它。（一個簡單的例子：呼叫尚未新增必要標註的第三方 API。）

    本 RFC 提議我們保留逃生口，但讓它更具表達力。

 2. 如果我們最終*確實*有了健全的編譯器分析，我認為本 RFC 建議的編譯器變更和函式庫標註與該編譯器分析最終會使用的東西是一致的。換句話說：假設我們*確實*新增了某種讓程式設計師寫出 `T` 是參數化的方式（例如 [RFC 1238 替代方案][RFC 1238 alternatives]中的 `T: ?Special`）。即使如此，我們仍然需要本 RFC 建議的編譯器變更，屆時希望程式設計師的任務是機械性地將出現的 `#[may_dangle] T` 替換為 `T: ?Special`（然後看看函式庫是否能建置）。

    換句話說，我認為本 RFC 建議的形式是朝向適當分析的一步，因為它讓程式設計師習慣思考各個參數及其與容器的關係，而不是只推理容器本身而不考慮每個型別／生命週期參數。

### 不做任何事

如果我們什麼都不做，那麼我們無法健全地新增 `Vec<T, A:Allocator>`。

## 未解決的問題
[unresolved]: #unresolved-questions

使用這個 `patched(D)` 變體的 drop 檢查規則定義是否健全？（我們尚未證明該規則的任何先前版本是健全的；我認為這會是一個有趣的學生專題。）
