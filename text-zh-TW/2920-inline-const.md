> 本文為 [RFC 2920](https://rust-lang.github.io/rfcs/2920-inline-const.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `inline_const`
- Start Date: 2020-04-30
- RFC PR: [rust-lang/rfcs#2920](https://github.com/rust-lang/rfcs/pull/2920)
- Rust Issue: [rust-lang/rust#76001](https://github.com/rust-lang/rust/issues/76001)

## 摘要
[summary]: #summary

新增一個稱為「inline `const`」的語法元素，寫作 `const { ... }`，用以指示編譯器在編譯期執行區塊中的內容。Inline `const` 可作為運算式使用，也可用於模式中任何允許具名 `const` 的位置。

```rust
use std::net::Ipv6Addr;

fn mock_ip(use_localhost: bool) -> &'static Ipv6Addr {
    if use_localhost {
        &Ipv6Addr::LOCALHOST
    } else {
        const { &Ipv6Addr::new(0x2001, 0xdb8, 0, 0, 0, 0, 0, 0) }
    }
}

const MMIO_BIT1: u8 = 4;
const MMIO_BIT2: u8 = 5;

fn main() {
    match read_mmio() {
        0 => {}
        const { 1 << MMIO_BIT1 } => println!("FOO"),
        const { 1 << MMIO_BIT2 } => println!("BAR"),

        _ => unreachable!(),
    }
}
```

## 動機
[motivation]: #motivation

Rust 擁有 `const` 項目，這些項目保證在編譯期初始化。因此，它們能做到一般變數無法做到的事。例如，`const` 初始化器中的參考具有 `'static` 生命週期，而且即使陣列的型別不是 `Copy`，`const` 也可以作為陣列初始化器使用（參見 [RFC 2203]）。

[RFC 2203]: https://github.com/rust-lang/rfcs/pull/2203

```rust
fn foo(x: &i32) -> &i32 {
    const ZERO: &'static i32 = &0;
    if *x < 0 { ZERO } else { x }
}


fn foo() -> &u32 {
    const RANGE: Range<i32> = 0..5; // `Range` 不是 `Copy`
    let three_ranges = [RANGE; 3];
}
```

每次需要長生命週期的參考或非 `Copy` 陣列初始化器時都要寫出完整的 `const` 宣告可能很煩人。為了改善這個情況，[RFC 1414] 引入了 rvalue static promotion 來延長生命週期，[RFC 2203] 則將 promotion 的概念擴展到陣列初始化器。因此，前面的範例可以更簡潔地撰寫。

[RFC 1414]: https://github.com/rust-lang/rfcs/pull/1414

```rust
fn foo(x: &i32) -> &i32 {
    if *x < 0 { &0 } else { x }
}

fn foo() -> &u32 {
    let three_ranges = [0..5; 3];
}
```

然而，我們在編譯期執行陣列初始化器或 `&` 之後的運算式這件事，對使用者來說並不明顯。為了避免違反他們的預期，我們非常謹慎地只在使用者不可能察覺其程式碼並非在執行期運行的情況下才進行 promotion。這意味著需要一份[長長的規則清單][prom-rules]來決定運算式的可提升性（promotability），也意味著呼叫 `const fn` 或產生具有 `Drop` 實作之型別的運算式需要使用具名 `const` 宣告。

[prom-rules]: https://github.com/rust-lang/const-eval/blob/master/promotion.md#promotability

## 指引級說明
[guide-level-explanation]: #guide-level-explanation

本提案是一個折衷方案，比具名常數更簡潔，但比 promotion 更明確且更具表達力。在運算式語境中，其行為就像使用者寫了以下程式碼，其中 `Ty` 是 inline `const` 運算式內程式碼的推導型別（以省略號表示）：

```rust
{ const UNIQUE_IDENT: Ty = ...; UNIQUE_IDENT }
```

透過這個語言擴展，使用者可以確保其程式碼在編譯期執行，而無需宣告一個只使用一次的獨立 `const` 項目。

```rust
fn foo(x: &i32) -> &i32 {
  if *x < 0 { const { &4i32.pow(4) } } else { x }
}

fn foo() -> &u32 {
    let three_ranges = [const { (0..=5).into_inner() }; 3];
}
```

### 模式

模式是另一個在使用複雜運算式時需要具名 `const` 的語境。與運算式語境不同——在運算式語境中 promotion 有時適用——在模式中沒有其他選擇。

```rust
fn foo(x: i32) {
    const CUBE: i32 = 3.pow(3);
    match x {
        CUBE => println!("three cubed"),
        _ => {}
    }
}
```

如果該 `const` 只在單一模式中使用，使用 inline `const` 區塊來撰寫程式碼會更容易閱讀。

```rust
fn foo(x: i32) {
    match x {
        const { 3.pow(3) } => println!("three cubed"),
        _ => {}
    }
}
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 將[運算式的文法][grammar for expressions]擴展為：

[grammar for expressions]: https://doc.rust-lang.org/stable/reference/expressions.html#expressions

> ```
> ExpressionWithBlock :
>    OuterAttribute*†
>    (
>         BlockExpression
>       | AsyncBlockExpression
>       | UnsafeBlockExpression
>       | ConstBlockExpression // 新增
>       | LoopExpression
>       | IfExpression
>       | IfLetExpression
>       | MatchExpression
>    )
>
> ConstBlockExpression: `const` BlockExpression // 新增
> ```

本 RFC 將[模式的文法][grammar for patterns]擴展為：

[grammar for patterns]: https://doc.rust-lang.org/stable/reference/patterns.html

> ```
> Pattern :
>      LiteralPattern
>    | IdentifierPattern
>    | WildcardPattern
>    | RangePattern
>    | ReferencePattern
>    | StructPattern
>    | TupleStructPattern
>    | TuplePattern
>    | GroupedPattern
>    | SlicePattern
>    | PathPattern
>    | MacroInvocation
>    | ConstBlockExpression // 新增
>
> RangePatternBound :
>      CHAR_LITERAL
>    | BYTE_LITERAL
>    | -? INTEGER_LITERAL
>    | -? FLOAT_LITERAL
>    | PathInExpression
>    | QualifiedPathInExpression
>    | ConstBlockExpression // 新增
> ```

在運算式和模式語境中，inline `const` 的行為就像使用者在包含它的作用域中宣告了一個具有唯一名稱的常數並加以參考。

### 泛型參數

目前，inline `const` 運算式和模式無法參考作用域內的泛型參數。截至撰寫本文時，同樣的限制也適用於陣列長度運算式，這似乎是本 RFC 的良好先例。據我所知，這只是暫時性的限制；長期目標是允許陣列長度運算式使用泛型參數。當這個目標實現時，inline `const` 運算式和模式也將被允許參考作用域內的泛型。

```rust
fn foo<T>() {
    let x = [4i32; std::mem::size_of::<T>()];   // 目前不允許
    let x = const { std::mem::size_of::<T>() }; // 目前不允許
}
```

### 包含的 `unsafe`

目前，外層的 `unsafe` 區塊不適用於其內部的陣列長度運算式：

```rust
fn bar() {
    let x = unsafe {
        [4i32; std::intrinsics::unchecked_add(2i32, 3i32)] // 錯誤
    };
}
```

我覺得這有點奇怪，但一致性很重要，所以 inline `const` 運算式應該有相同的行為。以下程式碼同樣無法編譯：

```rust
fn bar() {
    let x = unsafe {
      const { std::intrinsics::unchecked_add(2i32, 3i32) } // 錯誤
    };
}
```

如果 [#72359] 被視為 bug 並解決，該變更也會適用於 inline `const` 運算式和模式。

[#72359]: https://github.com/rust-lang/rust/issues/72359

## 缺點
[drawbacks]: #drawbacks

這排除了 `const` 關鍵字在運算式和模式中的其他用途。我不知道有任何其他提案會利用到這一點。

這也將是 const 初始化器首次使用型別推導。具名常數的型別推導曾在 [RFC 1349] 中被提議。我不認為其阻礙因素是技術性的，所以我認為這是可行的。

[RFC 1349]: https://github.com/rust-lang/rfcs/issues/1349

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

主要的替代方案是維持現狀。維持現狀可能會導致 promotion 被用於更多的場景。語言團隊決定[探索這個方法](https://github.com/rust-lang/rust/pull/70042#issuecomment-612221597)作為替代。

也可以將本 RFC 中與模式相關的部分分離出來，以便單獨決定。

## 先前技術
[prior-art]: #prior-art

Zig 有 `comptime` 關鍵字，當它出現在區塊之前時[運作方式類似][zig]。

我不知道其他語言中有等效的功能。

據我所知，這最初由 **@scottmcm** [提出][first proposed]。

[zig]: https://kristoff.it/blog/what-is-zig-comptime/#compile-time-function-calls
[first proposed]: https://internals.rust-lang.org/t/quick-thought-const-blocks/7803/9

## 未解決問題
[unresolved-questions]: #unresolved-questions

### 命名

我偏好 inline `const` 這個名稱，因為它表明具名 `const` 和 inline 的之間沒有差異。

**@scottmcm** 偏好「`const` block」，這更接近語法，並且與目前 `async` block 和 `unsafe` block 的術語相呼應。它也避免了與不相關的 `#[inline]` 屬性的意外混淆。此外，它不能很好地擴展到在[未來可能性][future possibilities]中討論的單一運算式變體。

**@RalfJung** 偏好「anonymous `const`」。**@scottmcm** 在 Zulip 上提到這可能與 [RFC 2526] 中引入的 `const _: () = ...;` 語法混淆。參考文件將這些稱為「unnamed」常數。

[RFC 2526]: https://github.com/rust-lang/rfcs/pull/2526

### 關於 inline `const` 放置位置的 lint

Inline `const` 在隱式語境中符合 promotion 的條件（就像具名 `const` 一樣），因此以下寫法都保證可以運作：

```rust
let x: &'static i32 = &const { 4i32.pow(4) };
let x: &'static i32 = const { &4i32.pow(4) };

// 如果 RFC 2203 被穩定化
let v = [const { Vec::new() }; 3];
let v = const { [Vec::new(); 3] };
```

我對於哪個版本應該被偏好沒有強烈的看法。**@RalfJung** 指出 `&const { 4 + 2 }` 比 `const { &(4 + 2) }` 更具可讀性。

請注意，RFC 2203 可能在 `T: !Copy` 時使用顯式的可提升性規則。在這種情況下，上述範例的最後一部分可以簡單地寫成 `[Vec::new(); 3]`。

Inline `const` 在 `const` 和 `static` 初始化器內是允許的，就像我們目前允許巢狀 `const` 宣告一樣。是否要對 `const` 或 `static` 內的 inline `const` 運算式發出 lint 警告也是一個待解決的問題。

## 未來可能性
[future possibilities]: #future-possibilities

可以允許 `const expr` 語法用於由單一運算式組成的 inline `const`。這類似於 closure 的單一運算式變體：`|| 42`。這與目前的提案向後相容。

在某個時間點（edition 邊界？），我們可能會想縮小符合隱式 promotion 條件的運算式範圍。Inline `const` 運算式將是不再符合條件之運算式的建議替代方案。
