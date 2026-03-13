> 本文為 [RFC 0911](https://rust-lang.github.io/rfcs/0911-const-fn.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：const_fn
- 開始日期：2015-02-25
- RFC PR：[rust-lang/rfcs#911](https://github.com/rust-lang/rfcs/pull/911)
- Rust Issue：[rust-lang/rust#24111](https://github.com/rust-lang/rust/issues/24111)

## 摘要

允許將自由函式和固有方法標記為 `const`，使其能在常數上下文中以常數引數呼叫。

## 動機

就目前而言，`UnsafeCell` 是一個穩定化和安全性的隱患：它本應封裝的欄位是公開的。這樣做僅僅是出於初始化包含原子操作、互斥鎖等的 static 項目的需要——例如：

```rust
#[lang="unsafe_cell"]
struct UnsafeCell<T> { pub value: T }
struct AtomicUsize { v: UnsafeCell<usize> }
const ATOMIC_USIZE_INIT: AtomicUsize = AtomicUsize {
    v: UnsafeCell { value: 0 }
};
```

這種方式是脆弱的，而且組合性不好——考慮一下用 `usize::MAX` 來初始化一個 `AtomicUsize` 的 static——你需要為每個可能的值建立一個 `const`。

此外，像 `AtomicPtr<T>` 或 `Cell<T>` 這樣的型別*完全沒有辦法*在常數上下文中初始化，導致過度使用 `UnsafeCell` 或 `static mut`，忽視了型別安全和適當的抽象。

在實作過程中，我發現最嚴重的問題出在 `std::thread_local`：`std::thread_local::imp::Key` 的所有欄位都是公開的，以便巨集能填入它們——而且它們也被標記為「穩定」（由於巨集中缺乏穩定性隔離）。

一個關於移除危險的（且經常被誤用的）`static mut` 的 pre-RFC 收到了正面回饋，但前提條件是能夠在 `const` 和 `static` 項目中建立和使用抽象。

另一個關注點是能在常數運算式中使用某些內建函式，例如 `size_of`，包括固定長度陣列型別。與基於關鍵字的替代方案不同，`const fn` 提供了一個可擴展且可組合的建構模組來實現這類功能。

設計應盡可能簡單，同時保留足夠的功能來解決上述問題。

本 RFC 的意圖是引入一個最小的變更，使安全抽象能夠類似於在常數之外編寫的程式碼。編譯期純常數（現有的 `const` 項目）加上對型別和值（引數）的參數化應該就足夠了。

本 RFC 明確不引入通用的 CTFE（編譯期函式求值）機制。特別是，條件分支和虛擬分派在常數運算式中仍不被支援，這對可以表達的內容施加了嚴格的限制。

## 詳細設計

函式和固有方法可以被標記為 `const`：
```rust
const fn foo(x: T, y: U) -> Foo {
    stmts;
    expr
}
impl Foo {
    const fn new(x: T) -> Foo {
        stmts;
        expr
    }

    const fn transform(self, y: U) -> Foo {
        stmts;
        expr
    }
}
```

特徵、特徵實作及其方法不能是 `const`——這允許我們妥善設計一個與特徵良好互動的 constness/CTFE 系統——更多細節請參閱*替代方案*。

引數中僅允許簡單的按值綁定，例如 `x: T`。雖然按參考綁定和解構可以被支援，但它們並非必要，而且只會使實作複雜化。

函式主體的檢查方式如同它是 `const` 內的一個區塊：
```rust
const FOO: Foo = {
    // 目前，這裡只允許項目「陳述式」。
    stmts;
    // 函式的引數和常數運算式可以自由組合。
    expr
}
```

由於目前的 `const` 項目尚未被正式規範（還沒有），因此需要擴展 `const` 值（純編譯期常數）的規則，而不是讓它們保持隱式：
* 目前已實作的運算式集合為：原始字面值、ADT（元組、陣列、結構體、列舉變體）、原始型別的一元/二元運算、轉型、欄位存取/索引、無捕獲的閉包、參考和區塊（僅限項目陳述式和尾端運算式）
* 無副作用（賦值、非 `const` 函式呼叫、行內組合語言）
* 如果結構體/列舉的型別實作了 `Drop`，則不允許建立其值，但這不是遞移的，允許（完全無害地）建立例如 `None::<Vec<T>>`（附帶一提，此規則可用於允許即使 `x` 的型別非 `Copy` 時也能使用 `[x; N]`，但這超出本 RFC 的範圍）
* 參考是真正不可變的，不能將具有內部可變性的值放在參考後面，而且可變參考只能從零大小的值建立（例如 `&mut || {}`）——這允許參考僅以其值來表示，對記憶體中的實際位址沒有保證
* 原始指標只能從整數、參考或另一個原始指標建立，且不能被解參考或轉型回整數，這意味著任何常數原始指標都可以用常數整數或參考來表示
* 由於沒有任何副作用，迴圈只會影響終止行為，這沒有實際價值，因此保持未實作狀態
* 雖然比迴圈更有用，條件控制流（`if`/`else` 和 `match`）也保持未實作狀態，且只有 `match` 會帶來挑戰
* 區塊中的不可變 `let` 綁定與 `if`/`else` 具有相同的狀態和實作難度，而且它們都缺乏需求（區塊最初是為 `const`/`static` 引入的，用於限定僅在全域初始化器中使用的項目的作用域）。

為了右值提升（到 static 記憶體）的目的，引數被視為可能變化的，因為函式仍然可以在執行時以非常數值呼叫。

`const` 函式和方法可以從任何常數運算式中呼叫：
```rust
// 獨立範例。
struct Point { x: i32, y: i32 }

impl Point {
    const fn new(x: i32, y: i32) -> Point {
        Point { x: x, y: y }
    }

    const fn add(self, other: Point) -> Point {
        Point::new(self.x + other.x, self.y + other.y)
    }
}

const ORIGIN: Point = Point::new(0, 0);

const fn sum_test(xs: [Point; 3]) -> Point {
    xs[0].add(xs[1]).add(xs[2])
}

const A: Point = Point::new(1, 0);
const B: Point = Point::new(0, 1);
const C: Point = A.add(B);
const D: Point = sum_test([A, B, C]);

// 假設這裡使用的 Foo::new 方法是 const 的。
static FLAG: AtomicBool = AtomicBool::new(true);
static COUNTDOWN: AtomicUsize = AtomicUsize::new(10);
#[thread_local]
static TLS_COUNTER: Cell<u32> = Cell::new(1);
```

型別參數及其約束不受限制，但特徵方法不能被呼叫，因為在本設計中它們永遠不是 `const`。存取特徵方法仍然可以是有用的——例如，它們可以被轉換為函式指標：
```rust
const fn arithmetic_ops<T: Int>() -> [fn(T, T) -> T; 4] {
    [Add::add, Sub::sub, Mul::mul, Div::div]
}
```

`const` 函式也可以是 unsafe 的，允許建構需要維護不變量的型別（例如 `std::ptr::Unique` 要求非空指標）：
```rust
struct OptionalInt(u32);
impl OptionalInt {
    /// 值必須為非零
    const unsafe fn new(val: u32) -> OptionalInt {
        OptionalInt(val)
    }
}
```

## 缺點

* 一個不夠保守的設計可能會產生向後相容性的隱患，這些隱患可能只有在 1.0 之後提出更廣泛的 CTFE 提案時才會被發現。

## 替代方案

* 雖然這不是替代方案，而是一個潛在的擴展，但我想指出只有一種方式可以讓 `const fn` 與特徵協作（在一個未經測試的設計中）：用 `const` 限定特徵實作和約束。這對於與運算子多載特徵的有意義互動是必要的：
```rust
const fn map_vec3<T: Copy, F: const Fn(T) -> T>(xs: [T; 3], f: F) -> [T; 3] {
    [f([xs[0]), f([xs[1]), f([xs[2])]
}

const fn neg_vec3<T: Copy + const Neg>(xs: [T; 3]) -> [T; 3] {
    map_vec3(xs, |x| -x)
}

const impl Add for Point {
    fn add(self, other: Point) -> Point {
        Point {
            x: self.x + other.x,
            y: self.y + other.y
        }
    }
}
```
擁有 `const` 特徵方法（所有實作都是 `const`）看似有用，但它本身無法支援上述用例。具有 `const` 方法的特徵實作（而不是整個 `impl` 都是 `const`）可以允許直接呼叫，但如何編寫一個對實作了某個特徵的型別泛型的函式，並要求該特徵的某個方法以 `const` 實作，這一點並不明顯。

## 未解決的問題

* 保留遞迴還是暫時禁止？保守地選擇不允許遞迴的 `const fn` 不會影響本 RFC 預期的用例。如果我們確實允許遞迴，我們可能需要一個遞迴限制，和/或一個*至少*能處理尾遞迴的求值演算法。此外，目前實際上無法編寫遞迴的 `const fn`，因為常數尚未實作任何控制流原語，但這不能視為理所當然，至少 `if`/`else` 最終應該能運作。

## 歷史

- 本 RFC 於 2015-04-06 被接受。討論中提出的主要關注點涉及 CTFE，以及 `const fn` 策略是否會將我們鎖定在一個不理想的方案上。

## 被接受後的更新

自被接受以來，本 RFC 已進行以下更新：

1. 允許 `const unsafe fn`
