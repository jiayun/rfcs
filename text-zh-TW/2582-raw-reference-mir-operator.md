> 本文為 [RFC 2582](https://rust-lang.github.io/rfcs/2582-raw-reference-mir-operator.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `raw_ref_op`
- Start Date: 2018-11-01
- RFC PR: [rust-lang/rfcs#2582](https://github.com/rust-lang/rfcs/pull/2582)
- Rust Issue: [rust-lang/rust#64490](https://github.com/rust-lang/rust/issues/64490)

## 摘要
[summary]: #summary

引入 `&` 運算子的新變體：`&raw mut <place>` 用於建立 `*mut <T>`，以及 `&raw const <place>` 用於建立 `*const <T>`。
這會直接建立裸指標，與現有的 `&mut <place> as *mut _`/`&<place> as *const _` 不同——後者是先建立一個暫時的參考，再將其轉型為裸指標。
因此，現有的運算式 `<term> as *mut <T>` 和 `<term> as *const <T>`（其中 `<term>` 具有參考型別）分別等同於 `&raw mut *<term>` 和 `&raw const *<term>`。
此外，為可以使用新運算子的現有程式碼發出 lint 警告。

## 動機
[motivation]: #motivation

目前，若想建立指向某物的裸指標，只能建立一個參考並立即將其轉型為裸指標，別無選擇。
這樣做的問題在於，我們想為參考附加一些不變條件，而這些條件必須*始終成立*。
其細節尚未最終確定，但實際上這是成立的，因為我們向 LLVM 發出了相關標註。
這也是 [Unsafe Code Guidelines](https://github.com/rust-rfcs/unsafe-code-guidelines/) 中下一個待討論的主題。
特別是，參考必須對齊且可解參考，即使在它們被建立但從未使用的情況下也是如此。

這些規則的一個後果是，建立指向未對齊結構體欄位的裸指標幾乎變得不可能：
`&packed.field as *const _` 會建立一個未對齊的中間參考，由於它沒有對齊，因此會觸發未定義行為。
取而代之，當前程式碼在需要傳遞指標（例如傳遞給 FFI）時，必須將值複製到對齊的位置，如下所示：

```rust
#[derive(Default)] struct A(u8, i32);

let mut a: A = Default::default();
let mut local = a.1; // copy struct field to stack
unsafe { ffi_mod(&mut local as *mut _) }; // pass pointer to local to FFI
a.1 = local; // copy local to struct back
```

若想避免建立指向未初始化資料的參考（這可能成為必須始終維護的不變條件的一部分，也可能不會），目前也無法建立指向未初始化結構體欄位的裸指標：
同樣地，`&mut uninit.field as *mut _` 會建立一個指向未初始化資料的中間參考。

人們有時會遇到的另一個問題是計算欄位的位址/偏移量，卻不想斷言該處已分配任何記憶體。
這實際上存在兩個問題：首先，建立參考會斷言其指向的記憶體已被分配；其次，偏移量計算是使用 `getelementptr inbounds` 執行的，這意味著如果計算結果不在其起始分配範圍之內，結果將是 `poison`。
本 RFC 僅解決第一個問題，但也為第二個問題提供了方向（詳見「未來可能性」）。

為了避免因建立參考而做出過多假設，本 RFC 提議引入一個新的原始操作，直接建立指向給定位置的裸指標。
不存在中間參考，因此無需遵守任何不變條件：指標可以是未對齊的和/或懸空的。
我們也為那些看起來像是程式設計師不必要地建立了中間參考的情況新增 lint，建議他們改用建立裸指標的方式來減少程式碼的假設。

## 入門說明
[guide-level-explanation]: #guide-level-explanation

在使用未對齊或可能懸空的指標時，務必始終使用裸指標而非參考：
參考帶有編譯器假設始終成立的保證，這些保證包括正確對齊和非懸空。
重要的是，這些保證必須在參考被建立但從未使用的情況下也要維護！
以下程式碼是未定義行為（UB）：

```rust
#[repr(packed)]
struct Packed {
    pad: u8,
    field: u16,
}
let packed = Packed { pad: 0, field: 0 };
let x = unsafe { &packed.field }; // `x` is not aligned -> undefined behavior
```

上述程式碼在任何情況下都是不正確的，因此在（過渡期之後）編寫此程式碼是一個嚴重錯誤。
這適用於大多數建立參考的方式，即如果 `X` 沒有正確對齊且可解參考，以下所有程式碼都是 UB：

```rust
fn foo() -> &T {
  &X
}

fn bar(x: &T) {}
bar(&X); // this is UB at the call site, not in `bar`

let &x = &X; // this is actually dereferencing the pointer, certainly UB
let _ = &X; // throwing away the value immediately changes nothing
&X; // different syntax for the same thing

let x = &X as *const T; // this is casting to raw but "too late", an intermediate reference has been created
```

建立指向未對齊或懸空位置的指標而不觸發未定義行為的唯一方式，是使用 `&raw`——它會在不經過中間參考的情況下建立裸指標。
以下程式碼是合法的：

```rust
let packed_cast = &raw const packed.field;
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

Rust 包含兩個執行位置到值轉換的運算子（對應 C 中的 `&`）：一個用於建立參考（具有給定的可變性），另一個用於建立裸指標（具有給定的可變性）。
在 MIR 中，這反映為獨立的 `Rvalue` 或現有 `Ref` 變體上的旗標。
降低到 MIR 時，不應在 `&raw mut <place>` 中為 `<place>` 插入隱式重新借用；該重新借用會斷言有效性，從而違背整個目的。
借用檢查器應對 `&raw` 中使用的位置執行常規檢查，但可以忽略此操作的結果，而新建立的「參考」可以具有任何生命週期。
將 MIR 翻譯為 LLVM 時，不需要進行任何特殊處理，因為參考和裸指標具有相同的 LLVM 型別；新操作的行為類似於 `Ref`。
在 Miri 引擎中解釋 MIR 時，引擎將知道不對 `&raw` 建立的裸指標強制執行任何不變條件。

此外，為了防止程式設計師在不想建立安全參考時意外地建立它，我們新增了一個 lint，用於識別程式設計師可能想要裸參考的情況，並在這種情況下建議進行顯式轉型。
一個可能的啟發式方法是：如果一個安全參考（共享或可變）僅用於建立裸指標，那麼它最初就可能是一個裸指標。
這方面的細節最好在本 RFC 的實作階段確定。
該 lint 至少應在 [語法糖擴展][future-possibilities] 所涵蓋的情況下觸發，並且當阻止其匹配語法糖的因素只是多餘的程式碼塊（例如 `{ &mut <place> } as *mut ?T`）時也應觸發。

## 缺點
[drawbacks]: #drawbacks

這為一個較小眾的操作在文法中引入了新的子句。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

引入新原始操作的一個替代方案，可能是以某種方式豁免「立即轉型為裸指標的參考」不受不變條件約束。
（基本上，是 lint 執行的靜態分析的「動態」版本。）
然而，我認為 MIR 程式的語義，包括它是否存在未定義行為，應該可以通過逐步執行來推導出來。
有鑑於此，目前尚不清楚「惰性」檢查參考的語義應如何運作，以及它如何與我們為 LLVM 發出的標註相容。

作為 `&raw const <place>` 的替代方案，人們可能希望使用 `&raw <place>` 以與共享參考更好地對稱。
然而，由於 `raw` 不是關鍵字，這會在解析器中引入歧義。
有關更多詳細資訊，請參閱[此處][syntax-1]、[此處][syntax-2]和[此處][syntax-3]的討論。

[syntax-1]: https://github.com/rust-lang/rfcs/pull/2582#issuecomment-465519395
[syntax-2]: https://github.com/rust-lang/rfcs/pull/2582#issuecomment-483439054
[syntax-3]: https://github.com/rust-lang/rfcs/pull/2582#issuecomment-489468105


## 先前技術
[prior-art]: #prior-art

我不知道有哪種語言同時擁有針對其參考型別的相對嚴格的不變條件，以及裸指標。
對取得裸參考的需求，正是源於 Rust 同時具備這兩個特性。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

或許 lint 還應涵蓋那些在表層語法中看起來像 `&[mut] <place> as *[mut|const] ?T`、但插入了方法呼叫從而具現化了參考（帶有相關保證）的情況。
如所述的 lint 不會觸發，因為參考實際上被如此使用（被傳遞給 `deref`）。
然而，lint 會建議改用什麼寫法呢？
根本就沒有辦法在不建立參考的情況下編寫這段程式碼。

## 未來可能性
[future-possibilities]: #future-possibilities

### 「語法糖」擴展

我們可以將 `&mut <place> as *mut _`/`&<place> as *const _` 視為以 `&raw` 撰寫，以避免在可能非刻意的情況下建立暫時參考。
當 `&mut <place>`/`& <place>` 用於型別轉換點並被強制轉型為裸指標時，我們也可以這樣做。

```rust
let x = &X as *const T; // this is fine now
let x: *const T; // this is fine if we also apply the "sugar" for coercions
let x = &X as &T as *const T; // this is casting to raw but "too late" even if we adapt [SUGAR]
let x = { &X } as *const T; // this is likely also too late (but should be covered by the lint)
let x: *const T = if b { &X } else { &Y }; // this is likely also too late (and hopefully covered by the lint)
```

請注意，這僅在沒有自動插入 `deref` 或 `deref_mut` 呼叫的情況下適用：
這些是接受參考的普通函式呼叫，因此在這種情況下會建立參考，且它必須滿足通常的保證。

此擴展的目的是保持現有程式碼的運作，並為專案在穩定化之前調整至這些規則提供方法。
此擴展的另一個充分理由是，程式碼可以在不必放棄對舊版 Rust 支援的情況下進行調整。

然而，令人驚訝的是，以下兩段程式碼並不等價：

```rust
// Variant 1
let x = unsafe { &packed.field }; // Undefined behavior!
let x = x as *const _;
// Variant 2
let x = unsafe { &packed.field as *const _ }; // good code
```

這至少部分地因 lint 會在變體 1 中觸發而得到緩解。

另一個問題是，如果 `as` 將來成為可重載的操作，`&packed.field as *const _` 的行為將*無法*通過分派到重載的 `as` 運算子來獲得。
呼叫該方法將斷言參考的有效性。

未來，如果 Rust 的型別標記最終執行強制轉型，這些強制轉型應像其他強制轉型一樣觸發裸參考運算子。
因此 `&packed.field: *const _` 將等同於 `&raw const packed.field`。
如果 Rust 未來為綁定器獲得帶有強制轉型的型別標記，同樣地，這些強制轉型在 `match &packed.field { x: *const _ => x }` 等情況下也將受這些規則約束。

### 在參考通常/肯定不正確的情況下鼓勵/要求使用 `&raw`

我們可以將不使用此新「裸參考」操作的 packed 欄位參考，在（過渡期之後）即使在 unsafe 程式碼塊中也設為*嚴重錯誤*。
這段程式碼在任何情況下都是不對的；它建立了一個違反基本不變條件的參考。
另一方面，取得 packed 欄位的裸參考是安全操作，因為裸指標不帶有任何特殊承諾。

有人建議[移除 `static mut`][static-mut]，因為它太容易意外建立具有 `'static` 生命週期的參考。
有了 `&raw`，我們可以改為限制 `static mut` 只允許取得裸指標（`&raw [mut|const] STATIC`），並在安全程式碼中完全禁止建立參考（`&[mut] STATIC`）（可能在未來的版本中實現；在舊版本中使用 lint）。

### 其他

**轉型的降低。** 目前，`mut_ref as *mut _` 會插入重新借用，即它被降低為 `&mut *mut_ref as *mut _`。
將其降低為 `&raw mut *mut_ref` 似乎是個好主意，以避免重新借用在允許別名方面可能產生的任何影響。
這帶來了一個副作用：可以從 MIR 中完全移除參考到指標的*轉型*；該轉換將改由「裸重新借用」完成（這與指標到參考的情況一致）。

**`offsetof` 困境。** 如上所述，諸如 `&raw mut x.field` 這樣的運算式仍然會觸發比預期更多的 UB——正如在野外發現的[一些人試圖實作 `offsetof`][offset-of] 的案例所見，他們使用類似以下的寫法：

```rust
let x: *mut Struct = NonNull::dangling().as_ptr();
let field: *mut Field = &mut (*x).field;
```

本 RFC 中描述的 lint 會引導人們改寫為

```rust
let x: *mut Struct = NonNull::dangling().as_ptr();
let field: *mut Field = &raw mut (*x).field;
```

這樣更好，但仍然是 UB：我們為 `.field` 偏移量計算發出了 `getelementptr inbounds`。
一個好主意可能是乾脆不這樣做——我們知道參考是沒問題的，但我們可以決定，當涉及可能懸空的裸指標時，我們不想僅僅因為正在計算偏移量就斷言任何事情。
然而，有人擔心普通的 `getelementptr` 不會得到充分優化，因為它還允許繞過位址空間末尾的算術。
LLVM 目前不支援 `getelementptr nowrap`（它禁止迴繞但允許跨分配算術），但如果可以新增，將其用於裸指標可以讓我們無需在欄位存取的語義中討論「無越界算術」規則（建立懸空參考所觸發的 UB 就已足夠）。
如果人們只是聽到「`&raw` 意味著我的指標可以是懸空的」，他們可能認為上述第二個版本實際上沒問題，卻忘記了欄位存取本身有其微妙的規則；消除這條規則將減少 unsafe 程式碼作者需要擔心的一個陷阱。

[static-mut]: https://github.com/rust-lang/rust/issues/53639
[offset-of]: https://github.com/rust-lang/rfcs/pull/2582#issuecomment-467629986
