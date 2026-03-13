> 本文為 [RFC 2514](https://rust-lang.github.io/rfcs/2514-union-initialization-and-drop.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `union_initialization_and_drop`
- Start Date: 2018-08-03
- RFC PR: [rust-lang/rfcs#2514](https://github.com/rust-lang/rfcs/pull/2514)
- Rust Issue: [rust-lang/rust#55149](https://github.com/rust-lang/rust/issues/55149)

## 摘要
[summary]: #summary

Union 不允許欄位型別需要 drop glue（當變數離開作用域時自動執行的程式碼：遞迴地 drop 該變數及其所有欄位），但它們仍然可以自行 `impl Drop`。我們定義了何時可以從 union 欄位移出（move out），以及何時會呼叫 union 的 `drop`。為了避免非預期的隱式 drop 呼叫，我們也限制了在涉及 union 時對 `DerefMut` 的使用。

## 動機
[motivation]: #motivation

目前，在 union 中擁有非 `Copy` 欄位是不穩定的功能。主要原因是，擁有需要 drop glue 的欄位會引發一些困難的問題：在賦值 union 欄位時是否該呼叫 drop glue，以及如何讓使用此類 union 的程式設計減少潛在風險（例如意外 drop 了原本只打算覆寫的資料而觸發問題）。在穩定化不穩定的 union 功能方面進展甚少。本 RFC 提出了一條繞過該潛在風險的前進路徑：不允許具有 drop glue 的欄位。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

### Union 定義

在定義 union 時，使用需要 drop glue 的欄位型別會產生硬性錯誤（hard error）。範例：
```rust
// Accepted
union Example1<T> {
    // `ManuallyDrop<T>` never has drop glue, even if `T` does.
    f1: ManuallyDrop<T>,
    // `RefCell<i32>` is a fully known type, and does not have drop glue.
    f2: RefCell<i32>,
}
union Example2<T: Copy> {
    // `Copy` types never have drop glue.
    f1: T,
}
trait Trait3 { type Assoc: Copy; }
union Example3<T: Trait3> {
    // `T::Assoc` is `Copy` and hence cannot have drop glue.
    f1: T::Assoc,
}

// Rejected
union Example4<T> {
    // `T` might have drop glue, and then `RefCell<T>` would as well.
    f1: RefCell<T>,
}
trait Trait5 { type Assoc; }
union Example5<T: Trait5> {
    // `T::Assoc` might have drop glue.
    f1: T::Assoc,
}
```

排除可能需要 drop 的型別看起來可能很有限制性，但多虧了 `ManuallyDrop`，實際上並非如此：如果編譯器拒絕了某個 union 定義，你總是可以將欄位型別包裝在 `ManuallyDrop` 中來取得一個可用的定義。這意味著你必須手動處理何時 drop 資料，但在使用 union 時這本來就是需要關注的事項。

因此，很明顯地，寫入 union 欄位永遠不會隱式呼叫 `drop`。這樣的寫入操作因此始終是安全的操作。這消除了與 `drop` 相關的一整類陷阱——在棘手的不安全程式碼中，你可能不預期 `drop` 會被呼叫。（然而，請參閱以下仍然存在的一些陷阱。）

從 union 欄位讀取以及建立參考仍然是不安全的：我們無法保證欄位包含有效的資料。

### Union 初始化與 `Drop`

在兩種情況下，編譯器會關心變數（的欄位）是否已初始化：在決定是否允許從欄位/變數移出（對於型別非 `Copy` 的情況），以及在決定變數離開作用域時是否需要 drop。

Union 只進行非常簡單的初始化追蹤：整個 union 及其所有欄位只有一個布林狀態。巢狀的內部欄位的追蹤方式與 struct 相同；然而，當 union 變為已（未）初始化時，所有 union 欄位的所有巢狀內部欄位會同時變為已（未）初始化。因此，（取消）初始化一個 union 欄位也會（取消）初始化其兄弟欄位。例如：

```rust
// This code creates bad references and transmutes to `Vec` in incorrect ways.
// This is just to demonstrate what the compiler would accept in terms of
// tracking initialization.

struct S(i32); // not `Copy`, no drop glue
union U { f1: ManuallyDrop<Vec<i32>>, f2: (S, S), f3: i32 }

let mut u: U;
// Now `u` is not initialized: `&u`, `&u.f2` and `&u.f2.0` are all rejected.

// We can write into uninitialized inner fields:
u.f2.1 = S(42);
{ let _x = &u.f2.1; } // This field is initialized now.
// But this does not change the initialization state of the union itself,
// or any other (inner) field.

// We can initialize by assigning an entire field:
u.f1 = ManuallyDrop::new(Vec::new());
// Now *all (nested) fields* of `u` are initialized, including the siblings of `f1`:
{ let _x = &u.f2; }
{ let _x = &u.f2.0; }

// Equivalently, we can assign the entire union:
u = U { f2: (S(42), S(23) };
// Now `u` is still initialized.

// Copying does not change anything:
let _x = u.f3;
// Now `u` is still initialized.

// We can move out of an initialized union:
let v = u.f1;
// Now `f1` *and its siblings* are no longer initialized (they got "moved out of"):
// `let _x = u.f2;` would hence get rejected, as would `&u.f1` and `foo(u)`.
u.f1 = v;
// Now `u` and all of its fields are initialized again ("moving back in").

// When we move out of an inner field, the other union fields become uninitialized
// even if they are `Copy`.
let s = u.f2.1;
// Now `u.f1` and `u.f3` are no longer initialized.  But `u.f2.0` is:
let s = u.f2.0;
```

如果 union 實作了 `Drop`，則適用與 struct 相同的限制：在初始化整個變數之前不可能先初始化某個欄位，也不可能從欄位中移出。例如：

```rust
// This code creates bad references and transmutes to `Vec` in incorrect ways.
// This is just to demonstrate what the compiler would accept in terms of
// tracking initialization.

struct S(i32); // not `Copy`, no drop glue

union U { f1: ManuallyDrop<Vec<i32>>, f2: (S, S), f3: u32 }
impl Drop for U {
    fn drop(&mut self) {
        println!("Goodbye!");
    }
}

let mut u: U;
// `u.f1 = ...;` gets rejected: Cannot initialize a union with `Drop` by assigning a field.
u = U { f2: (S(42), S(1)) };
// Now `u` is initialized.

// `let v = u.f1;` gets rejected: Cannot move out of union that implements `Drop`.
let v_ref = &mut u.f1; // creating a reference is allowed
let _x = u.f3; // copying out is allowed
```

當實作了 `Drop` 的 union 離開作用域時，其解構子（destructor）只在 union 目前被視為已初始化的情況下才會被呼叫：
（接續上面的範例。）

```rust
{
    let u = U { f2: (S(0), S(1)) };
    // drop gets called
}
{
    let u = U { f1: ManuallyDrop::new(Vec::new()) };
    foo(u);
    // drop does NOT get called
}
```

### 關於 `DerefMut` 的潛在陷阱

在賦值 union 欄位時仍然存在一個潛在陷阱：如果賦值隱式地通過 `DerefMut` 進行，它可能會呼叫 drop glue。例如：

```rust
#![feature(untagged_unions)]

use std::mem::ManuallyDrop;

union U<T> { x:(), f: ManuallyDrop<T> }

fn main() {
    let mut u : U<(Vec<i32>,)> = U { x: () };
    unsafe { u.f.0 = Vec::new() }; // uninitialized `Vec` being dropped
}
```
這需要 `unsafe`，因為它被解糖（desugar）為 `ManuallyDrop::deref_mut(&mut u.f).0`，而雖然寫入 union 欄位是安全的，取得參考則不是。

因此，在操作 union 或其欄位時不會套用 `DerefMut` 自動解參考（auto-deref）。然而，請注意手動解參考仍然是可能的，所以 `(*u.f).0 = Vec::new()` 仍然是一種 drop 未初始化欄位的方式！但這在沒有涉及 `*` 的情況下永遠不會發生，而且希望對 union 元素進行解參考是一個足夠清楚的信號，表明 union 最好已被正確初始化才有意義。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### Union 定義

在定義 union 時，使用需要 drop glue 的欄位型別會產生硬性錯誤。檢查方式如下：

* 根據所涉及的型別，遞迴地向下處理給定型別，只要該型別在編譯期是已知的。例如，`u32`、`&mut T` 和 `ManuallyDrop<T>` 已知無論 `T` 的選擇為何都不會有 drop glue。
* 當遇到無法取得進展的型別變數時，檢查 `T: Copy` 作為 `T` 不需要 drop glue 的代理條件。

注意：目前，在 nightly 版本中，具有 drop glue 的 union 欄位透過不穩定功能是被允許的。本 RFC 提議完全移除對此的支援；使用 nightly 的程式碼可能需要修改。

### 寫入 union 欄位

當欄位具有 drop glue 時，寫入 union 欄位目前是不安全的。這個檢查不再需要，因為 union 欄位將永遠不會有 drop glue。此外，寫入巢狀欄位（例如 `u.f1.x = 0;`）目前也是不安全的，只要路徑（展開後，即插入自動解參考之後）*僅由欄位投射（field projection）組成，不包含解參考*，這也應該成為安全操作。請注意，這之所以是健全的（sound），僅因為 `ManuallyDrop` 的唯一欄位是私有的（因此，事實上，在定義 `ManuallyDrop` 的模組內部這*不是*健全的）。

### Union 初始化追蹤

「片段」（fragment）是形如 `local_var.field.field.field` 的位置，不包含任何隱式解參考。一個片段可以是*已初始化*或*未初始化*的。這個狀態是靜態近似的：型別系統只允許存取確定已初始化的片段。Drop 精緻化（drop elaboration）需要知道片段的精確狀態，為此它會根據需要加入執行期的 drop 旗標。

如果一個片段有一些未初始化的巢狀片段，那麼它仍然是未初始化的，對該片段整體的存取會被阻止。即使它同時有已初始化的巢狀片段也是如此（在這種情況下我們稱之為*部分初始化*的片段）。如果一個片段的所有巢狀片段都已初始化，那麼它整體就是已初始化的，可以被存取。

一個片段在以下情況變為已初始化：被賦值、使用初始化器建立、它是 union 欄位且某個兄弟欄位變為已初始化、或其所有巢狀片段都變為已初始化。一個片段在以下情況變為未初始化：它未實作 `Copy` 且被移出、它是 union 欄位（可能是 `Copy`）且其兄弟欄位變為未初始化、或其某些巢狀片段變為未初始化。

換句話說，union 欄位的行為很像 struct 欄位，只是當一個欄位改變初始化狀態時，其他欄位也會跟著改變。特別是，如果一個 union 欄位變為部分初始化（因為其某個巢狀片段被取消初始化），其所有兄弟欄位會變為*完全*未初始化，包括它們的巢狀片段。

如果一個片段的型別具有 `impl Drop`，那麼其巢狀片段不能被單獨（取消）初始化。只有整個片段可以通過賦值來初始化，整個片段可以通過移出來取消初始化。

注意：就我所知，這已經大致符合目前的實作。唯一的例外是「當所有巢狀片段都變為已初始化時，片段就變為已初始化」這條規則目前對 struct 和 union 都未實作，因此編譯器接受的程式碼比應該接受的少。然而，`impl Drop for Union` 和非 `Copy` union 欄位都在功能閘（feature gate）之後，所以這對 union 的影響目前在穩定版編譯器上無法觀察到。

（這密切遵循了 [@petrochenkov 之前提出的 RFC](https://github.com/petrochenkov/rfcs/blob/e5266bd105f592f7408b8592c5c3deaccba7f1ec/text/1444-union.md#initialization-state)。）

### 關於 `DerefMut` 的潛在陷阱

在賦值的左側加入自動解參考時，當我們遍歷路徑，一旦遇到 `union`，我們就停止加入更多的自動解參考。所以對於 `s: Struct` 和 `u: Union`，當遇到 `s.u.f.x` 時，自動解參考*會*在 `s` 上發生，但不會在 `s.u` 或其後的任何組件上發生。

請注意，這關鍵性地依賴於 `ManuallyDrop` 的唯一欄位是私有的！如果我們可以直接投射通過該欄位，就不需要 `DerefMut` 也能重現「指南」章節中的問題範例。

## 缺點
[drawbacks]: #drawbacks

這使得處理涉及可能具有 drop glue 型別的 union 比今天稍微冗長一些：人們需要比預期更頻繁地撰寫 `ManuallyDrop`。

對 `DerefMut` 施加的限制並非完全向後相容：一個型別可能實作 `Copy + DerefMut` 並且實際上在 union 內部依賴解參考強制轉換（deref coercion）。這似乎非常不太可能，但應該通過 crater 測試來驗證。

初始化追蹤規則有些令人意外，人們可能更傾向於讓編譯器在涉及 union 時完全不追蹤任何東西。畢竟，編譯器從根本上無法知道 union 的哪個部分被正確初始化了。不幸的是，當涉及非 `Copy` 欄位時，完全不進行初始化追蹤不是一個選項：我們必須決定是否允許從 union 欄位移出。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

排除具有 drop glue 的欄位實際上並不會降低 union 的表達能力，因為可以使用 `ManuallyDrop<T>` 來取得 `T` 的無 drop glue 版本。如果有什麼不同的話，在 union 定義中包含 `ManuallyDrop` 應該有助於強調一個觀點：永遠不會發生自動 drop。（在本 RFC 之前，在賦值 union 欄位時會發生自動 drop，但在 union 離開作用域時不會。這似乎是出於必要的結果，而非連貫設計的結果。）

另一種推進 union 的替代方法已由 [@petrochenkov 之前提出](https://github.com/petrochenkov/rfcs/blob/e5266bd105f592f7408b8592c5c3deaccba7f1ec/text/1444-union.md#initialization-state)。該提案取代了 RFC 1444，並涵蓋了比這個更有限的提案多得多的要點。特別是，它允許具有 drop glue 的欄位。然而，程式設計師可能很難預測在賦值時 drop glue 何時會被自動呼叫、何時不會，因為初始化追蹤（本 RFC 從 @petrochenkov 的提案中採用的）在查看個別欄位時有時會有些令人意外：`u.f2 = ...;` 是否會 drop 取決於 `u.f1` 之前是否已被初始化。因此我們有一個 lint 來警告人們，具有 drop glue 欄位的 union 並不總是表現良好。另一方面，本 RFC 通過不允許具有 drop glue 的欄位來完全繞過這整個問題。因此，初始化追蹤對 union 欄位賦值期間執行的程式碼沒有影響。對於 `impl Drop` 的 union，它仍然會影響 union 離開作用域時發生的事情，但在這種情況下初始化限制非常嚴格，我想不出任何會令人意外的情況。結合 `DerefMut` 限制，這應該使意外呼叫 `drop` 的可能性大大降低。

我們可以透過始終套用目前僅對 `impl Drop` 的 union 適用的規則來大幅簡化初始化追蹤。然而，這實際上並無助於解決上述陷阱。更複雜的規則允許更多人們合理期望能運作的程式碼，而且似乎不會引入任何額外的陷阱。

我們可以透過不允許 `impl Drop for Union` 來進一步降低狀態追蹤的相關性。仍然可以在 union 周圍加上一個具有 drop glue 的包裝 struct，所以這不會限制表達能力。然而，這似乎是不必要的麻煩，而且似乎無助於避免任何意外情況。圍繞 `impl Drop` 的 union 的狀態追蹤已經非常簡單了。

## 先前技術
[prior-art]: #prior-art

我不知道有任何語言將初始化追蹤和解構子與 union 結合在一起：C++ [從不為 union 的欄位執行解構子][cpp_union_drop]，而且它不會追蹤資料結構的欄位是否已初始化來（禁止）允許參考或移動。

[cpp_union_drop]: https://en.cppreference.com/w/cpp/language/union

## 未解決的問題
[unresolved-questions]: #unresolved-questions

我們是否應該嘗試避免與 `DerefMut` 相關的陷阱？如果是的話，我們是否應該更努力，例如在描述位置時，當 union 型別之下使用 `*` 時發出 lint 警告？這會讓人們改寫成 `let v = &mut u.f; *v = Vec::new();`。目前不清楚這在指出可能發生自動 drop 方面是否有幫助。

我們可以允許即使 union 實作了 `Drop` 也能從 union 欄位移出。這會使 union 被視為未初始化，即在離開作用域時不會被隱式 drop。然而，不讓人們意外這樣做可能是有用的。同樣的效果總是可以通過將一個無 drop 的 union 包裝在具有所需 `Drop` 的 newtype `struct` 中來實現。
