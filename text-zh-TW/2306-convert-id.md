> 本文為 [RFC 2306](https://rust-lang.github.io/rfcs/2306-convert-id.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `convert_identity`
- Start Date: 2018-01-19
- RFC PR: [rust-lang/rfcs#2306](https://github.com/rust-lang/rfcs/pull/2306)
- Rust Issue: [rust-lang/rust#53500](https://github.com/rust-lang/rust/issues/53500)

## 摘要
[summary]: #summary

在 `core::convert::identity` 新增一個恆等函式 `pub const fn identity<T>(x: T) -> T { x }`。此函式也會重新匯出至 `std::convert::identity`。

## 動機
[motivation]: #motivation

### 恆等函式的實用性

雖然定義一個只是將輸入原樣回傳的函式看似奇怪，但在某些情況下這樣的函式確實很有用。

#### 在映射函式集合中使用 `identity` 作為空操作

當你擁有如下方的映射函式集合（例如 map 或陣列），並需要分派至其中某個函式時，有時候需要恆等函式來表示「不對輸入做任何轉換」。你可以使用恆等函式來達成這個目的。

```rust
// Let's assume that this and other functions do something non-trivial.
fn do_interesting_stuff(x: u32) -> u32 { .. }

// A dispatch-map of mapping functions:
let mut map = HashMap::new();
map.insert("foo", do_interesting_stuff);
map.insert("bar", other_stuff);
map.insert("baz", identity);
```

#### 在條件式中使用 `identity` 作為空操作函式

這個思路同樣適用於如下方更簡單的是/否分派情境：

```rust
let mapper = if condition { some_manipulation } else { identity };

// do more interesting stuff inbetween..

do_stuff(42);
```

#### 使用 `identity` 串接迭代器的迭代器

我們可以利用恆等函式將一個包含多個迭代器的迭代器串接成單一迭代器。

```rust
let vec_vec = vec![vec![1, 3, 4], vec![5, 6]];
let iter_iter = vec_vec.into_iter().map(Vec::into_iter);
let concatenated = iter_iter.flat_map(identity).collect::<Vec<_>>();
assert_eq!(vec![1, 3, 4, 5, 6], concatenated);
```

雖然標準函式庫近期新增了 `Iterator::flatten`（你應優先使用它來達成相同的語意），但類似的情境在實際使用中仍然常見，此時 `identity` 函式便可派上用場。

#### 使用 `identity` 保留迭代器中 `Option<T>` 的 `Some` 變體

我們可以透過 `iter.filter_map(identity)` 保留所有可能有值的變體。

```rust
let iter = vec![Some(1), None, Some(3)].into_iter();
let filtered = iter.filter_map(identity).collect::<Vec<_>>();
assert_eq!(vec![1, 3], filtered);
```

#### 明確表達你有意使用恆等轉換

如果你在需要恆等轉換時改用閉包 `|x| x`，就不那麼清楚這是有意為之的。使用 `identity` 則能讓意圖更加明確。

### 以 `drop` 函式作為先例

`core::mem` 中的 `drop` 函式定義為 `pub fn drop<T>(_x: T) { }`。相同的效果可以透過撰寫 `{ _x; }` 來達成。這為我們提供了一個先例：即使這類簡單的函式可以輕鬆地在使用者的 crate 中自行撰寫，標準函式庫仍然認為它們有足夠的價值而將其納入。

### 避免在使用者 crate 中重複定義

以下是一些自行定義並使用恆等函式的範例：

+ https://docs.rs/functils/0.0.2/functils/fn.identity.html
+ https://docs.rs/tool/0.2.0/tool/fn.id.html
+ https://github.com/hephex/api/blob/ef67b209cd88d0af40af10b4a9f3e0e61a5924da/src/lib.rs

類似的範例還有不少。為了減少重複定義，應將其提供於標準函式庫中作為統一的定義來源。

### 其他語言的先例

其他語言的標準函式庫中也包含恆等函式，其中包括：

+ [Haskell](http://hackage.haskell.org/package/base-4.10.1.0/docs/Prelude.html#v:id)，同時也將其匯出至 prelude。
+ [Scala](https://www.scala-lang.org/api/current/scala/Prelude$.html#identity[A](x:A):A)，同時也將其匯出至 prelude。
+ [Java](https://docs.oracle.com/javase/8/docs/api/java/util/function/Function.html#identity--)，一個廣泛使用的語言。
+ [Idris](https://www.idris-lang.org/docs/1.0/prelude_doc/docs/Prelude.Basics.html)，同時也將其匯出至 prelude。
+ [Ruby](http://ruby-doc.org/core-2.5.0/Object.html#method-i-itself)，將其匯出至相當於頂層型別的層級。
+ [Racket](http://docs.racket-lang.org/reference/values.html)
+ [Julia](https://docs.julialang.org/en/release-0.4/stdlib/base/#Base.identity)
+ [R](https://stat.ethz.ch/R-manual/R-devel/library/base/html/identity.html)
+ [F#](https://msdn.microsoft.com/en-us/visualfsharpdocs/conceptual/operators.id%5B%27t%5D-function-%5Bfsharp%5D)
+ [Clojure](https://clojuredocs.org/clojure.core/identity)
+ [Agda](http://www.cse.chalmers.se/~nad/repos/lib/src/Function.agda)
+ [Elm](http://package.elm-lang.org/packages/elm-lang/core/latest/Basics#identity)

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

恆等函式是一種將某型別映射至自身的函式，使得輸出與輸入相同。換句話說，對於某個型別 `T`，恆等函式 `identity : T -> T` 定義為 `identity(x) = x`。本 RFC 為 Rust 中所有 `Sized` 型別在 libcore 的 `core::convert` 模組中新增了這樣一個函式，其定義如下：

```rust
pub const fn identity<T>(x: T) -> T { x }
```

此函式也會重新匯出至 `std::convert::identity`。

需要特別注意的是，傳入函式的輸入 `x` 會被移動（move），因為 Rust 預設使用移動語意。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

定義為 `pub const fn identity<T>(x: T) -> T { x }` 的恆等函式存在於 `core::convert::identity`。此函式也會重新匯出為 `std::convert::identity`。

需要注意的是，恆等函式並不總是等同於 `|x| x` 這樣的閉包，因為閉包可能會將 `x` 強制轉換（coerce）成不同的型別，而恆等函式永遠不會改變型別。

## 缺點
[drawbacks]: #drawbacks

在使用者程式碼中已經可以透過以下方式達成相同效果：

+ 使用恆等閉包：`|x| x`。
+ 自行撰寫本 RFC 中定義的 `identity` 函式。

這些方式與將該函式納入標準函式庫的[動機][motivation]形成對比。

## 理由與替代方案
[alternatives]: #alternatives

將其納入 `convert` 而非 `mem` 的理由在於，前者通常處理各種轉換，而「恆等轉換」是一個常用的術語。相比之下，`mem` 與 `identity` 的關聯僅在於兩者都涉及移動語意，並不恰當。因此 `convert` 是更好的選擇。將其納入 `mem` 仍是一個替代方案，但正如所解釋的，那樣並不合適。

將函式命名為 `id` 而非 `identity` 是一種可能性。然而，`id` 這個名稱容易與「識別碼（identifier）」混淆，且不夠清晰，因此最終選擇了 `identity`。

## 未解決的問題
[unresolved]: #unresolved-questions

目前沒有未解決的問題。

## 可能的未來工作

本 RFC 的前一版本提議將 `identity` 函式新增至 libcore 和 libstd 的 prelude 中。然而，函式庫團隊決定暫時不接受此項納入。隨著我們累積更多使用此函式的經驗，若團隊日後改變立場，可以在未來重新討論此議題。

以下章節為了留存紀錄，詳述了先前在[動機][motivation]中支持納入 prelude 的論述。

### 支持納入 prelude 的理由

假設每個字元的輸入成本相同，讓我們比較各種方式所需的輸入量。

```rust
use std::convert::identity; iter.filter_map(identity)

fn identity<T>(x: T) -> T { x } iter.filter_map(identity)

iter.filter_map(::std::convert::identity)

iter.filter_map(identity)
```

比較這幾行的長度，我們可以看到自行定義函式與匯入或使用絕對路徑在長度上差異不大。但使用 prelude 的版本則明顯更短。因此，將其匯出至 prelude 是鼓勵使用此函式的好做法。

此外，還有一個來自相似性的論據：`core::convert` 中的其他項目以及 `drop` 都位於 prelude 中。這一點在 `drop` 的情況下尤其相關，因為它同樣是一個簡單的函式。
