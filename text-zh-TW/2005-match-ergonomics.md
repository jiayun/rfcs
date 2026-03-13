> 本文為 [RFC 2005](https://rust-lang.github.io/rfcs/2005-match-ergonomics.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：pattern-binding-modes
- 開始日期：2016-08-12
- RFC PR：[rust-lang/rfcs#2005](https://github.com/rust-lang/rfcs/pull/2005)
- Rust Issue：[rust-lang/rust#42640](https://github.com/rust-lang/rust/issues/42640)

## 摘要
[summary]: #summary

改善參照上的模式配對人體工學。

目前，配對參照需要使用 `ref` 和 `&` 模式進行一些繁瑣的操作：

```rust
let x: &Option<_> = &Some(0);

match x {
    &Some(ref y) => { ... },
    &None => { ... },
}

// or using `*`:

match *x {
    Some(ref x) => { ... },
    None => { ... },
}
```

在本 RFC 之後，上述形式仍然有效，但我們現在也允許更簡潔的形式：

```rust
let x: &Option<_> = &Some(0);

match x {
    Some(y) => { ... }, // `y` is a reference to `0`
    None => { ... },
}
```

這是透過自動解參照和引入預設繫結模式來實現的。

## 動機
[motivation]: #motivation

Rust 在區分值型別和參照型別時通常是嚴格的。特別是在區分借用資料和擁有資料方面。然而，[明確性和人體工學](https://blog.rust-lang.org/2017/03/02/lang-ergonomics.html)之間經常需要權衡，而 Rust 在一些精心選擇的地方偏向人體工學。值得注意的是，在使用點運算子呼叫方法和存取欄位時，以及在宣告閉包時。

配對運算式是一個極為常見的運算式，可以說是 Rust 中最重要的控制流機制。借用資料可能是語言中最常見的形式。然而，將配對運算式和借用資料一起使用可能會令人沮喪：要讓型別檢查器和借用檢查器都滿意，找到正確的 `*`、`&` 和 `ref` 組合是一個常見的問題，也是 Rust 初學者經常早期就會遇到的問題。這特別令人沮喪，因為看起來編譯器可以猜到需要什麼，卻給你錯誤訊息而不是幫助你。

例如，考慮以下程式：

```rust
enum E { Foo(...), Bar }

fn f(e: &E) {
    match e { ... }
}

```

很明顯我們想做什麼——我們想檢查 `e` 是哪個變體的參照。令人惱怒的是，我們有兩個有效的選擇：

```rust
match e {
    &E::Foo(...) => { ... }
    &E::Bar => { ... }
}
```

和

```rust
match *e {
    E::Foo(...) => { ... }
    E::Bar => { ... }
}
```

前者更明顯，但需要更多雜訊語法（每個分支都要加 `&`）。後者對新手來說可能顯得有些神奇——型別檢查器將 `*e` 視為值，但借用檢查器在配對期間將資料視為借用的。它也不適用於巢狀型別，例如 `match (*e,) ...` 是不允許的。

在任何一種情況下，如果我們進一步繫結變數，就必須確保不會嘗試移動資料，例如：

```rust
match *e {
    E::Foo(x) => { ... }
    E::Bar => { ... }
}
```

如果 `x` 的型別沒有 `Copy` 限制，那麼這將會產生借用檢查錯誤。我們必須使用 `ref` 關鍵字來取得參照：`E::Foo(ref x)`（或者如果我們配對 `e` 而不是 `*e`，則為 `&E::Foo(ref x)`）。

`ref` 關鍵字對 Rust 初學者來說是一個痛點，對其他人來說也是一個瑕疵。它違反了模式配對宣告的規則，在模式之外找不到它，而且經常與 `&` 混淆。（參見例如 https://github.com/rust-lang/rust-by-example/issues/390）。

配對運算式是程式設計師經常玩「型別俄羅斯方塊」的地方：不斷新增運算子直到編譯器停止抱怨，而不理解底層的問題。這幾乎沒有什麼好處——我們可以在不犧牲安全性或可讀性的情況下，讓配對運算式更符合人體工學。

配對人體工學已被強調為 2017 年的改進領域：[internals 討論串](https://internals.rust-lang.org/t/roadmap-2017-productivity-learning-curve-and-expressiveness/4097)和 [Rustconf 主題演講](https://www.youtube.com/watch?v=pTQxHIzGqFI&list=PLE7tQUdRKcybLShxegjn0xyTTDJeYwEkI&index=1)。


## 詳細設計
[design]: #detailed-design

本 RFC 是[配對人體工學 RFC](https://github.com/rust-lang/rfcs/pull/1944) 的改進版本。本 RFC 不使用自動解參照和自動參照，而是引入_預設繫結模式_，在參照值被非參照模式配對時使用。

換句話說，我們允許在模式配對期間自動解參照值。當自動解參照發生時，編譯器會自動將內部繫結視為 `ref` 或 `ref mut` 繫結。

範例：

```rust
let x = Some(3);
let y: &Option<i32> = &x;
match y {
  Some(a) => {
    // `y` is dereferenced, and `a` is bound like `ref a`.
  }
  None => {}
}
```

請注意，本 RFC 適用於所有模式配對的情況，不僅僅是 `match` 運算式：

```rust
struct Foo(i32);

let foo = Foo(6);
let foo_ref = &foo;
// `foo_ref` is dereferenced, and `x` is bound like `ref x`.
let Foo(x) = foo_ref;
```


### 定義

參照模式是任何可以在不需要強制轉換的情況下配對參照的模式。參照模式包括繫結、萬用字元（`_`）、參照型別的 `const` 以及以 `&` 或 `&mut` 開頭的模式。所有其他模式都是_非參照模式_。

_預設繫結模式_：此模式可以是 `move`、`ref` 或 `ref mut`，用於決定如何繫結新的模式變數。當編譯器看到未明確標記 `ref`、`ref mut` 或 `mut` 的變數繫結時，它會使用_預設繫結模式_來決定變數應如何繫結。目前，_預設繫結模式_始終為 `move`。在本 RFC 下，用_非參照模式_配對參照會將預設繫結模式轉換為 `ref` 或 `ref mut`。

### 繫結模式規則

_預設繫結模式_初始為 `move`。在配對模式時，編譯器從模式的外部開始向內部運作。每次使用_非參照模式_配對參照時，它會自動解參照值並更新預設繫結模式：

1. 如果遇到的參照是 `&val`，則將預設繫結模式設為 `ref`。
2. 如果遇到的參照是 `&mut val`：如果目前的預設繫結模式是 `ref`，則應保持 `ref`。否則，將目前的繫結模式設為 `ref mut`。

如果自動解參照後的值仍然是參照，則會再次解參照，並重複此過程。

```
                        Start
                          |
                          v
                +-----------------------+
                | Default Binding Mode: |
                |        move           |
                +-----------------------+
               /                        \
Encountered   /                          \  Encountered
  &mut val   /                            \     &val
            v                              v
+-----------------------+        +-----------------------+
| Default Binding Mode: |        | Default Binding Mode: |
|        ref mut        |        |        ref            |
+-----------------------+        +-----------------------+
                          ----->
                        Encountered
                            &val
```

請注意，`ref` 繫結模式沒有出口。這是因為 `&` 內部的 `&mut` 仍然是共享參照，因此不能用於修改底層的值。

另外請注意，使用明確的 `ref` 或 `ref mut` 繫結時不會發生轉換。_預設繫結模式_只在用非參照模式配對參照時才會改變。

上述規則和接下來的範例取自 @nikomatsakis 的[提出此設計的評論](https://github.com/rust-lang/rfcs/pull/1944#issuecomment-296133645)。

### 範例

無新行為：
```rust
match &Some(3) {
    p => {
        // `p` is a variable binding. Hence, this is **not** a ref-defaulting
        // match, and `p` is bound with `move` semantics
        // (and has type `&Option<i32>`).
    },
}
```

一個配對分支具有新行為：
```rust
match &Some(3) {
    Some(p) => {
        // This pattern is not a `const` reference, `_`, or `&`-pattern,
        // so this is a "non-reference pattern."
        // We dereference the `&` and shift the
        // default binding mode to `ref`. `p` is read as `ref p` and given
        // type `&i32`.
    },
    x => {
        // In this arm, we are still in `move`-mode by default, so `x` has type
        // `&Option<i32>`
    },
}

// Desugared:
match &Some(3) {
  &Some(ref p) => {
    ...
  },
  x => {
    ...
  },
}
```

使用「或」（`|`）模式的 `match`：
```rust
let x = &Some((3, 3));
match x {
  // Here, each of the patterns are treated independently
  Some((x, 3)) | &Some((ref x, 5)) => { ... }
  _ => { ... }
}

// Desugared:
let x = &Some((3, 3));
match x {
  &Some((ref x, 3)) | &Some((ref x, 5)) => { ... }
  None => { ... }
}
```

分別具有新舊行為的多重巢狀模式：
```rust
match (&Some(5), &Some(6)) {
    (Some(a), &Some(mut b)) => {
        // Here, the `a` will be `&i32`, because in the first half of the tuple
        // we hit a non-reference pattern and shift into `ref` mode.
        //
        // In the second half of the tuple there's no non-reference pattern,
        // so `b` will be `i32` (bound with `move` mode). Moreover, `b` is
        // mutable.
    },
    _ => { ... }
}

// Desugared:
match (&Some(5), &Some(6)) {
  (&Some(ref a), &Some(mut b)) => {
    ...
  },
  _  => { ... },
}
```

多重解參照的範例：
```rust
let x = (1, &Some(5));
let y = &Some(x);
match y {
  Some((a, Some(b))) => { ... }
  _ => { ... }
}

// Desugared:
let x = (1, &Some(5));
let y = &Some(x);
match y {
  &Some((ref a, &Some(ref b))) => { ... }
  _ => { ... }
}
```

巢狀參照的範例：
```rust
let x = &Some(5);
let y = &x;
match y {
    Some(z) => { ... }
    _ => { ... }
}

// Desugared:
let x = &Some(5);
let y = &x;
match y {
    &&Some(ref z) => { ... }
    _ => { ... }
}
```

新的可變參照行為範例：
```rust
let mut x = Some(5);
match &mut x {
    Some(y) => {
        // `y` is an `&mut` reference here, equivalent to `ref mut` before
    },
    None => { ... },
}

// Desugared:
match &mut x {
  &mut Some(ref mut y) => {
    ...
  },
  &mut None => { ... },
}
```

使用 `let` 的範例：
```rust
struct Foo(i32);

// Note that these rules apply to any pattern matching
// whether it be in a `match` or a `let`.
// For example, `x` here is a `ref` binding:
let Foo(x) = &Foo(3);

// Desugared:
let &Foo(ref x) = &Foo(3);
```


### 向後相容性

為了保證向後相容性，本提案僅在參照被非參照模式配對時修改模式配對的行為，而這在今天是一個錯誤。

這個推理要求編譯器知道被配對的型別是否為參照，但對於推斷變數來說並非總是如此。如果被配對的型別可能是也可能不是參照，_且_它正被_非參照模式_配對，那麼編譯器將預設假設它不是參照，在這種情況下繫結模式將預設為 `move`，行為與今天完全相同。

範例：

```rust
let x = vec![];

match x[0] { // This will panic, but that doesn't matter for this example

    // When matching here, we don't know whether `x[0]` is `Option<_>` or
    // `&Option<_>`. `Some(y)` is a non-reference pattern, so we assume that
    // `x[0]` is not a reference
    Some(y) => {

        // Since we know `Vec::contains` takes `&T`, `x` must be of type
        // `Vec<Option<usize>>`. However, we couldn't have known that before
        // analyzing the match body.
        if x.contains(&Some(5)) {
            ...
        }
    }
    None => {}
}
```

## 如何教授此功能
[how_we_teach_this]: #how_we_teach_this

本 RFC 使參照上的配對更容易且更不容易出錯。配對參照的文件應更新為使用本 RFC 中概述的風格。最終，文件和錯誤訊息應更新以逐步淘汰 `ref` 和 `ref mut`，改用新的、更簡潔的語法。

## 缺點
[drawbacks]: #drawbacks

本提案的主要缺點是它使模式配對邏輯變得更複雜。然而，這樣做讓常見情況可以「直接運作」，使初學者體驗更直觀，並減少手動參照操作的需要。

## 未來擴展
[future extensions]: #future_extensions
未來，本 RFC 可以擴展為支援使用 `Deref` 和 `DerefMut` trait 對自訂智慧指標型別進行自動解參照。

```rust
let x: Box<Option<i32>> = Box::new(Some(0));
match &x {
    Some(y) => { ... }, // y: &i32
    None => { ... },
}
```

此功能已從本 RFC 中省略。此功能的一些細節尚不清楚，特別是在考慮與未來的 `DerefMove` trait 或類似功能的互動時。

儘管如此，後續的 RFC 應該能夠以向後相容的方式新增對自訂可自動解參照型別的支援。

## 替代方案
[alternatives]: #alternatives

1. 我們可以僅推斷 `ref`，讓使用者手動指定 `ref mut` 繫結中的 `mut`。這樣做的優點是保持可變性的明確性。不幸的是，它也會產生一些不直觀的結果。`ref mut` 實際上不會產生可變繫結——它產生的是不可變繫結的可變參照。
```rust
// Today's behavior:
let mut x = Some(5);
let mut z = 6;
if let Some(ref mut y) = *(&mut x) {
    // `y` here is actually an immutable binding.
    // `y` can be used to mutate the value of `x`, but `y` can't be rebound to
    // a new reference.
    y = &mut z; //~ ERROR: re-assignment of immutable variable `y`
}

// With this RFC's behavior:
let mut x = Some(5);
let mut z = 6;
if let Some(y) = &mut x {
    // The error is the same as above-- `y` is an immutable binding.
    y = &mut z; //~ ERROR: re-assignment of immutable variable `y`
}

// If we modified this RFC to require explicit `mut` annotations:
let mut x = Some(5);
let mut z = 6;
if let Some(mut y) = &mut x {
    // The error is the same, but is now horribly confusing.
    // `y` is clearly labeled `mut`, but it can't be modified.
    y = &mut z; //~ ERROR: re-assignment of immutable variable `y`
}
```
此外，今天宣告不可變參照繫結時我們不需要 `mut`：
```rust
// Today's behavior:
let mut x = Some(5);
// `y` here isn't declared as `mut`, even though it can be used to mutate `x`.
let y = &mut x;
*y = None;
```
強制使用者在參照繫結中手動指定 `mut` 將與 Rust 目前的語意不一致，並會導致令人困惑的錯誤。

2. 我們可以支援如[原始配對人體工學 RFC](https://github.com/rust-lang/rfcs/pull/1944) 中建議的自動參照／解參照。這種方法在向後相容性方面存在棘手的互動問題，而且使用者更難以推斷他們是借用還是移動了一個值。
3. 我們可以允許在模式中撰寫 `move`。若沒有此功能，`move` 不像 `ref` 和 `ref mut`，將始終是隱式的，無法覆蓋 `ref` 或 `ref mut` 的預設繫結模式並將值從參照後面移動出來。然而，從共享或可變參照後面移動值只對 `Copy` 型別才有可能，因此這在實際中不會特別有用，而且會為語言增加不必要的複雜性。
