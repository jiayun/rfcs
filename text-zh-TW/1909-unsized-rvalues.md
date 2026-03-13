> 本文為 [RFC 1909](https://rust-lang.github.io/rfcs/1909-unsized-rvalues.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: unsized_locals
- Start Date: 2017-02-11
- RFC PR: [rust-lang/rfcs#1909](https://github.com/rust-lang/rfcs/pull/1909)
- Rust Issue: [rust-lang/rust#48055](https://github.com/rust-lang/rust/issues/48055)

## 摘要
[summary]: #summary

允許區域變數、函式參數以及某些運算式擁有未定大小（unsized）的型別，並透過在可變大小的 alloca 中儲存暫存值來實作此功能。

讓長度捕獲區域變數的重複運算式成為這類運算式，回傳 `[T]` 切片。

提供若干最佳化保證，確保不必要的暫存值不會產生多餘的 alloca。

## 動機
[motivation]: #motivation

本 RFC 有兩個主要動機：

1. 通常會希望能夠以傳值方式將未定大小的值（例如特徵物件）傳入函式。目前這必須透過 `Box<T>` 搭配不必要的記憶體配置來實現。

  一個特別常見的例子是在不使用單態化（monomorphization）的情況下，傳遞會消耗其環境的閉包。理想上希望以下程式碼能夠運作：

  ```Rust
  fn takes_closure(f: FnOnce()) { f(); }
  ```

  但目前必須使用一些變通方法，例如接受 `Box<FnBox<()>>`。

2. 在某些使用情境下，在堆疊上配置執行時期大小的變數對於良好的效能至關重要——請參閱 RFC #1808，本 RFC 旨在取代該提案。

## 詳細設計
[design]: #detailed-design

### 未定大小右值——語言層面

移除要求所有區域變數和右值必須擁有已定大小（sized）型別的規則。改為要求以下條件：

1. 下列運算式必須始終回傳 Sized 型別：
    1. 函式呼叫、方法呼叫、運算子運算式
        - 為函式呼叫實作未定大小的回傳值，將需要*被呼叫的函式*在我們的堆疊框架中執行 alloca。
    2. ADT 運算式
        - 請參閱替代方案章節。
    3. 轉型（cast）運算式
        - 這似乎是為了實作上的簡便性。這類轉型只能是平凡轉型。
2. 賦值運算式的右側必須始終擁有 Sized 型別。
    - 賦值未定大小的型別是不可能的，因為我們不知道目標位置有多少可用記憶體。這適用於 ExprAssign 賦值，而不適用於 StmtLet let 語句。

這同時允許以傳值方式將未定大小的值傳入函式，ABI 的行為如同傳遞了一個 `&move` 指標（即一個 `(by-move-data, extra)` 的配對）。這也意味著以傳值方式接受 `self` 的方法具有物件安全性（object-safe），儘管有時需要 vtable shim 來轉換 ABI（由於被呼叫端有意不將 `extra` 傳遞給 vtable 中的函式，若 vtable 函式本身已間接接受其參數，則不需要 vtable shim）。

例如：

```Rust
struct StringData {
    len: usize,
    data: [u8],
}

fn foo(s1: Box<StringData>, s2: Box<StringData>, cond: bool) {
    // this creates a VLA copy of either `s1.1` or `s2.1` on
    // the stack.
    let mut s = if cond {
        s1.data
    } else {
        s2.data
    };
    drop(s1);
    drop(s2);
    foo(s);
}

fn example(f: for<'a> FnOnce(&'a X<'a>)) {
    let x = X::new();
    f(x); // aka FnOnce::call_once(f, (x,));
}
```

### VLA 運算式

允許重複運算式從其所在的環境中捕獲變數。若重複運算式捕獲了這樣的變數，其型別為 `[T]`，長度在執行時期求值。若重複運算式未捕獲任何變數，則長度在編譯期求值。例如：
```Rust
extern "C" {
   fn random() -> usize;
}

fn foo(n: usize) {
    let x = [0u8; n]; // x: [u8]
    let x = [0u8; n + (random() % 100)]; // x: [u8]
    let x = [0u8; 42]; // x: [u8; 42], like today
    let x = [0u8; random() % 100]; //~ ERROR constant evaluation error
}
```
「捕獲變數」——如 RFC #1558 中所定義——被用作判斷回傳型別是否為 `[T]` 的條件，因為這個判斷方式簡單易懂，且不會引入型別檢查上的複雜性。

最後一條錯誤訊息可以附帶一個對使用者有幫助的提示，例如「若您想要一個可變長度陣列，請將長度提取到一個區域變數中」。

### 未定大小右值——MIR 層面

此功能在 MIR 中的實作方式是允許運算元（operand）、右值以及暫存值為未定大小型別。未定大小的運算元始終以「傳引用」的方式處理。未定大小的右值為 `Use` 或 `Repeat` 兩種形式，兩者都可以輕易轉換。

未定大小的區域變數在一個作用域內不能被重新賦值。在首次賦值給未定大小的區域變數時，會以正確的大小進行堆疊配置。

MIR 的建構方式保持不變。

### 保證性暫存值消除

MIR 由於 OOE 的原因傾向於建立大量暫存值。我們應以保證的方式在以下情況下將其最佳化消除（FIXME：是否將這些保證延伸至區域變數，即 NRVO？）。

TODO: 補充問題描述與解決方案。

## 如何教導此功能
[teach]: #how-we-teach-this

向函式傳值的方式應該不難教導。我希望 VLA 能夠在書籍中被提及。

「保證性暫存值消除」規則需要更多心力來教導。或許更好的做法是提出全新的規則。

## 缺點
[drawbacks]: #drawbacks

在 Unsafe 程式碼中，很容易不小心產生意外的暫存值，例如：
```Rust
unsafe fn poke(ptr: *mut [u8]) { /* .. */ }
unsafe fn foo(mut a: [u8]) {
    let ptr: *mut [u8] = &mut a;
    // here, `a` must be copied to a temporary, because
    // `poke(ptr)` might access the original.
    bar(a, poke(ptr));
}
```

如果我們讓 `[u8]` 實作 `Copy`，這種情況會更加容易發生，因為即便是在函式呼叫之後對 `poke(ptr);` 的使用，也可能潛在地存取 `a` 背後理應有效的資料。

即便沒那麼容易發生，在安全程式碼中也有可能不小心產生暫存值。

未定大小的暫存值具有危險性——它們很容易因堆疊溢位而導致程式中止。

## 替代方案
[alternatives]: #alternatives

### 外觀討論（Bikeshed）

VLA 語法有幾種替代選項。

1. RFC 的選擇：`[t; φ]` 在 `φ` 未捕獲任何變數時型別為 `[T; φ]`，在 φ 捕獲了變數時型別為 `[T]`。
    - 優點：只需透過「HIR」/名稱解析即可理解。
    - 優點：不需要額外語法。
    - 缺點：乍看之下可能令人困惑。
    - 缺點：`[t; foo()]` 需要先將長度提取到一個區域變數。
2. 「寬鬆」選擇：`[t; φ]` 在 `φ` 為常數運算式（constexpr）時型別為 `[T; φ]`，否則型別為 `[T]`。
    - 優點：允許最多的程式碼形式。
    - 優點：不需要額外語法。
    - 缺點：取決於什麼確切地算是常數運算式。這是一個重大問題，因為其定義是非本地的，且可能在不同 rustc 版本間變動。
3. 使用期望型別——`[t; φ]` 在被求值的情境期望該型別時（例如 `[t; foo()]: [T]`）型別為 `[T]`，否則型別為 `[T; _]`。
    - 優點：在大多數情況下對人類非常顯而易見。
    - 優點：不需要額外語法。
    - 缺點：依賴「期望型別」的概念。雖然我認為我們在 `&foo` 借用運算式的 unsafe 程式碼語義中*確實*需要依賴這個概念（即借用是被視為「安全」還是「不安全」的借用——我之後會補充更多細節），但最好不要過度依賴期望型別。
4. 使用明確語法，例如 `[t; virtual φ]`。
    - 外觀討論：確切的語法。
    - 優點：非常明確且顯眼。
    - 缺點：增加了更多語法。
5. 使用內建函式，例如 `std::intrinsics::repeat(t, n)` 或類似形式。
    - 優點：理論上將對語言的變更最小化。
    - 缺點：需要從內建函式回傳未定大小的值。
    - 缺點：使用起來不符合人體工學。

### 未定大小 ADT 運算式

允許未定大小 ADT 運算式將使得未定大小結構體無需使用 unsafe 程式碼即可被建構，例如：
```Rust
let len_ = s.len();
let p = Box::new(PascalString {
    length: len_,
    data: *s
});
```

然而，若沒有某種方式保證這可以在不使用 alloca 的情況下完成，這可能是一個重大的陷阱。

### 可複製切片

一個有些正交的提案是讓 `Clone`（以及 `Copy`）不再依賴 `Sized`，並讓 `[u8]` 實作 `Copy`，做法是將 `Self: Sized` 約束從特徵移至方法上，即使用以下宣告：
```Rust
pub trait Clone {
    fn clone(&self) -> Self where Self: Sized;
    fn clone_from(&mut self, source: &Self) where Self: Sized {
        // ...
    }
}
```

這將是一個破壞向下相容性的變更，因為今日 `T: Clone + ?Sized`（或在特徵情境中的 `Self: Clone`，且沒有隱含的 `Self: Sized`）意味著 `T: Sized`，但其影響或許小到可以接受（即便不然，對於 Rust 2.0 而言也可能值得這樣做）。

## 未解決的問題
[unresolved]: #unresolved-questions

我們如何降低意外產生未定大小或過大 alloca 的風險？請注意，這個問題在今日已存在於大型結構體/陣列中。針對大型或可變堆疊大小的 MIR lint 可能有助於使用者避免這些堆疊溢位。我們是否希望將其放入 Clippy 或 rustc 中？

當我們真正遇到完全未定大小的 DST 時，該如何處理？理論上它們可以傳入函式，但永遠無法放入暫存值中。

累積式 alloca（即 `'fn` 借用）超出了本 RFC 的範疇。

請參閱替代方案章節。
