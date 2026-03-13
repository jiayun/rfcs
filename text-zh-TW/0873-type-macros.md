> 本文為 [RFC 0873](https://rust-lang.github.io/rfcs/0873-type-macros.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: macros_in_type_positions
- Start Date: 2015-02-16
- RFC PR: [rust-lang/rfcs#873](https://github.com/rust-lang/rfcs/pull/873)
- Rust Issue: [rust-lang/rust#27245](https://github.com/rust-lang/rust/issues/27245)

## 摘要

允許在型別位置使用巨集。

## 動機

巨集目前允許用於運算式、項目和模式配對的語法片段，但不允許用於型別。本 RFC 提議取消這一限制。

1. 這將允許巨集更靈活地使用，在某些情況下避免對更複雜的項目層級巨集或插件的需求。例如，在使用巨集建立特徵實作時，有時能夠使用巢狀型別巨集來定義關聯型別會很有用，但目前這樣做存在問題。

2. 啟用更多程式設計模式，特別是在型別層級程式設計方面。型別位置的巨集提供了一種方便的方式來表達遞迴和選擇。雖然可以純粹透過關聯型別的程式設計來達到相同的效果，但產生的程式碼讀寫起來可能相當繁瑣。

## 詳細設計

### 實作

提議的功能已在[此分支](https://github.com/freebroccolo/rust/commits/feature/type_macros)進行原型開發。實作方式直接明瞭，變更的影響範圍僅限於巨集系統。型別檢查和編譯的其他階段應不受影響。

此功能引入的最重大變更是為 `Ty_` 列舉新增了一個 [`TyMac`](https://github.com/freebroccolo/rust/blob/f8f8dbb6d332c364ecf26b248ce5f872a7a67019/src/libsyntax/ast.rs#L1274-L1275) 變體，使解析器能夠標示型別位置的巨集呼叫。換言之，`TyMac` 被加入 AST，並以類似 `ExprMac`、`ItemMac` 和 `PatMac` 的方式處理。

### 範例：異質串列

異質串列是一個透過型別巨集表達遞迴非常有用的例子。它們可以作為元組的替代方案，或與元組結合使用。其遞迴結構提供了一種對元數（arity）進行抽象的方式，並能以附加、取得長度、新增／移除元素、計算排列等操作來處理任意型別的乘積。

異質串列可以如此定義：

```rust
#[derive(Copy, Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct Nil; // empty HList
#[derive(Copy, Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct Cons<H, T: HList>(H, T); // cons cell of HList

// trait to classify valid HLists
trait HList: MarkerTrait {}
impl HList for Nil {}
impl<H, T: HList> HList for Cons<H, T> {}
```

然而，在程式碼中撰寫 HList 的項（term）並不方便：

```rust
let xs = Cons("foo", Cons(false, Cons(vec![0u64], Nil)));
```

在項層級，使用巨集可以輕易解決這個問題：

```rust
// term-level macro for HLists
macro_rules! hlist {
    {} => { Nil };
    {=> $($elem:tt),+ } => { hlist_pat!($($elem),+) };
    { $head:expr, $($tail:expr),* } => { Cons($head, hlist!($($tail),*)) };
    { $head:expr } => { Cons($head, Nil) };
}

// term-level HLists in patterns
macro_rules! hlist_pat {
    {} => { Nil };
    { $head:pat, $($tail:tt),* } => { Cons($head, hlist_pat!($($tail),*)) };
    { $head:pat } => { Cons($head, Nil) };
}

let xs = hlist!["foo", false, vec![0u64]];
```

不幸的是，這個解決方案並不完整，因為我們只讓 HList 的項更容易撰寫。HList 型別仍然不方便：

```rust
let xs: Cons<&str, Cons<bool, Cons<Vec<u64>, Nil>>> = hlist!["foo", false, vec![0u64]];
```

如本 RFC 所提議，允許型別巨集將讓我們能夠使用 Rust 的巨集來改善 HList 型別的撰寫方式。完整範例如下：

```rust
// term-level macro for HLists
macro_rules! hlist {
    {} => { Nil };
    {=> $($elem:tt),+ } => { hlist_pat!($($elem),+) };
    { $head:expr, $($tail:expr),* } => { Cons($head, hlist!($($tail),*)) };
    { $head:expr } => { Cons($head, Nil) };
}

// term-level HLists in patterns
macro_rules! hlist_pat {
    {} => { Nil };
    { $head:pat, $($tail:tt),* } => { Cons($head, hlist_pat!($($tail),*)) };
    { $head:pat } => { Cons($head, Nil) };
}

// type-level macro for HLists
macro_rules! HList {
    {} => { Nil };
    { $head:ty } => { Cons<$head, Nil> };
    { $head:ty, $($tail:ty),* } => { Cons<$head, HList!($($tail),*)> };
}

let xs: HList![&str, bool, Vec<u64>] = hlist!["foo", false, vec![0u64]];
```

HList 上的操作可以透過遞迴來定義，在型別層級使用帶有關聯型別輸出的特徵，在項層級使用實作方法。

以 HList 的附加操作作為範例。型別巨集被用來讓在型別層級撰寫附加操作（見 `Expr!`）比手動指定關聯型別投影更方便：

```rust
use std::ops;

// nil case for HList append
impl<Ys: HList> ops::Add<Ys> for Nil {
    type Output = Ys;

    fn add(self, rhs: Ys) -> Ys {
        rhs
    }
}

// cons case for HList append
impl<Rec: HList + Sized, X, Xs: HList, Ys: HList> ops::Add<Ys> for Cons<X, Xs> where
    Xs: ops::Add<Ys, Output = Rec>,
{
    type Output = Cons<X, Rec>;

    fn add(self, rhs: Ys) -> Cons<X, Rec> {
        Cons(self.0, self.1 + rhs)
    }
}

// type macro Expr allows us to expand the + operator appropriately
macro_rules! Expr {
    { ( $($LHS:tt)+ ) } => { Expr!($($LHS)+) };
    { HList ! [ $($LHS:tt)* ] + $($RHS:tt)+ } => { <Expr!(HList![$($LHS)*]) as std::ops::Add<Expr!($($RHS)+)>>::Output };
    { $LHS:tt + $($RHS:tt)+ } => { <Expr!($LHS) as std::ops::Add<Expr!($($RHS)+)>>::Output };
    { $LHS:ty } => { $LHS };
}

// test demonstrating term level `xs + ys` and type level `Expr!(Xs + Ys)`
#[test]
fn test_append() {
    fn aux<Xs: HList, Ys: HList>(xs: Xs, ys: Ys) -> Expr!(Xs + Ys) where
        Xs: ops::Add<Ys>
    {
        xs + ys
    }
    let xs: HList![&str, bool, Vec<u64>] = hlist!["foo", false, vec![]];
    let ys: HList![u64, [u8; 3], ()] = hlist![0, [0, 1, 2], ()];

    // demonstrate recursive expansion of Expr!
    let zs: Expr!((HList![&str] + HList![bool] + HList![Vec<u64>]) +
                  (HList![u64] + HList![[u8; 3], ()]) +
                  HList![])
        = aux(xs, ys);
    assert_eq!(zs, hlist!["foo", false, vec![], 0, [0, 1, 2], ()])
}
```

## 缺點

將此功能作為現有巨集機制的擴充來實作，似乎缺點甚少。這些變更為[解析器](https://github.com/freebroccolo/rust/commit/a224739e92a3aa1febb67d6371988622bd141361)和[轉換](https://github.com/freebroccolo/rust/commit/9341232087991dee73713dc4521acdce11a799a2)增加了少量額外的複雜性，但變更幅度極小。

與所有功能提案一樣，未來對巨集系統或型別系統的擴充設計有可能與此功能產生干擾，但除非是重大的破壞性變更，否則這種情況似乎不太可能發生。

## 替代方案

沒有任何_直接_替代方案。資料種類（data kinds）、單例（singletons）以及其他形式的分段程式設計（即所謂的 CTFE）等型別系統擴充，在某些情況下可能會減少對型別巨集的需求，然而它們不太可能提供全面的替代方案，特別是在涉及插件的情況下。

不實作此功能意味著放棄一些讓某些程式設計模式更容易實現的合理低成本步驟。這可能帶來的一個潛在後果是，會有更大的壓力去大幅擴充型別系統和語言的其他面向來作為補償。

## 未解決的問題

### 型別中巨集呼叫的替代語法

有一個問題是，型別巨集是否應允許使用 `<` 和 `>` 作為呼叫的定界符，例如 `Foo!<A>`。這將引發許多額外的複雜性，對於本 RFC 來說可能不需要考慮。如果社群認為有此需求，應另行提出獨立的提案。

### 衛生性與型別巨集

本 RFC 也未涉及型別中巨集的衛生性（hygiene）議題。目前尚不清楚此處是否存在問題，但或許值得進一步詳細考量。
