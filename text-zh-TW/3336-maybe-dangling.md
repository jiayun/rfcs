> 本文為 [RFC 3336](https://rust-lang.github.io/rfcs/3336-maybe-dangling.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

## `maybe_dangling`

- Feature Name: `maybe_dangling`
- Start Date: 2022-09-30
- RFC PR: [rust-lang/rfcs#3336](https://github.com/rust-lang/rfcs/pull/3336)
- Tracking Issue: [rust-lang/rust#118166](https://github.com/rust-lang/rust/issues/118166)

## 摘要
[summary]: #summary

宣告新型別 `MaybeDangling` 內部的參考（reference）與 `Box` 不需要滿足任何與記憶體相關的有效性屬性（例如 `dereferenceable` 與 `noalias`）。

## 動機
[motivation]: #motivation

### 範例一

有時必須處理已被釋放或可能被提早釋放的參考或 box。
這種情況在使用 `ManuallyDrop` 時特別常見。
例如，以下程式碼在撰寫此 RFC 時屬於未定義行為（UB）：

```rust
fn id<T>(x: T) -> T { x }

fn unsound(x: Box<i32>) {
    let mut x = ManuallyDrop::new(x);
    unsafe { x.drop() };
    id(x); // or `let y = x;` or `mem::forget(x);`.
}

unsound(Box::new(42));
```
這是未定義行為，因為我們將一個懸空（dangling）的 `ManuallyDrop<Box<i32>>` 傳遞給 `id`。
就語言所要求的不變量（「有效性不變量」）而言，`ManuallyDrop` 是一個普通的結構體（struct），所以它的所有欄位都必須有效，這表示 `Box` 也必須有效，特別是它必須指向已配置的記憶體——但當 `id` 被呼叫時，`Box` 已經被釋放了。
鑑於 `ManuallyDrop` 本來就是為了允許提早 drop `Box` 而設計的，這是一個很大的陷阱（人們確實[在實際使用中遇到了此問題](https://github.com/rust-lang/miri/issues/1508)）。

### 範例二

這個問題還有更複雜的版本，涉及 Rust 別名（aliasing）要求中一個微妙的面向（目前文件記載仍不完整）：
當一個參考作為引數傳遞給函式時（包括巢狀於結構體中），該參考在整個函式執行期間必須保持存活。
（以 LLVM 術語而言：我們為該參考加上了 `dereferenceable` 標記，表示「在整個函式呼叫期間都可解參考」）。在 [issue #101983](https://github.com/rust-lang/rust/issues/101983) 中，這導致了 `scoped_thread` 中的一個錯誤。
該情境中有一個函式會呼叫使用者提供的 `impl FnOnce` 閉包（closure），大致如下：
```rust
// Not showing all the `'lifetime` tracking, the point is that
// this closure might live shorter than `thread`.
fn thread(control: ..., closure: impl FnOnce() + 'lifetime) {
    closure();
    control.signal_done();
    // A lot of time can pass here.
}
```
該閉包具有非 `'static` 的生命週期（lifetime），這意味著客戶端可以捕獲指向堆疊資料的參考。
外部程式碼確保 `'lifetime` 至少會持續到 `signal_done` 被觸發，這保證了閉包永遠不會存取懸空資料。

然而，請注意 `thread` 在 `signal_done` 之後仍繼續執行！現在考慮如果閉包捕獲了一個生命週期為 `'lifetime` 的參考，會發生什麼：
- `closure` 的型別是一個結構體（隱含的不可命名閉包型別），其中有一個 `&'lifetime mut T` 欄位。
  傳遞給函式的參考必須在整個呼叫期間保持存活。
- 閉包執行，`signal_done` 執行。
  接著——可能——此執行緒（thread）被排程器切走，主執行緒開始執行，看到訊號後回到使用者程式碼。
    現在 `'lifetime` 結束，參考所指向的記憶體可能被釋放。
- 此時就產生了 UB！傳遞給 `thread` 的那個參考承諾在整個函式執行期間保持存活，但實際上在函式仍在執行時就被釋放了。

### 範例三

第三個範例，考慮一個想要儲存「指標連同從該指標借用（borrow）的資料」的型別，類似 `owning_ref` crate。這通常會歸結為如下形式：

```rust
unsafe trait StableDeref: Deref {}

struct OwningRef<U, T: StableDeref<Target=U>> {
    buffer: T,
    ref_: NonNull<U>, // conceptually borrows from `buffer`.
}
```

當 `T` 為 `&mut U` 或 `Box<U>` 時，這樣的型別是不健全（unsound）的，因為編譯器假設這些型別是唯一的（unique），所以每次傳遞 `OwningRef` 時，編譯器都可以假設 `buffer` 是一個唯一指標——而這段程式碼破壞了這個假設，因為 `ref_` 指向了相同的記憶體！

### 本 RFC 的目標

本 RFC 的目標是：
- 讓第一個範例在不修改程式碼的情況下不再是 UB
- 讓第二個範例在不需要添加 `unsafe` 程式碼的情況下不再是 UB
- 使定義類似第三個範例的型別成為可能

（在不修改程式碼的情況下讓第二個範例無 UB 會對整個生態系產生成本，詳見下方討論的替代方案。）

上述範例遠非人為構造，以下是一些現實世界中需要 `MaybeDangling` 來確保健全性的 crate（有些目前以 `MaybeUninit` 粗略地繞過此問題，但這並不令人滿意）：
- [Yoke](https://github.com/unicode-org/icu4x/issues/3696) 與 [Yoke again](https://github.com/unicode-org/icu4x/issues/2095)（前者需要為 yoke 退出 `dereferenceable`，後者需要為 yoke 和 cart 退出 `noalias`）
- [ouroboros](https://github.com/joshua-maros/ouroboros/issues/88)

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

為了處理這類情況，Rust 提供了一個特殊型別 `MaybeDangling<P>`：`P` 中的參考和 box *不需要*滿足可解參考性（dereferenceable）或別名保證（aliasing guarantees）。
這也適用於 `P` 內部巢狀的參考/box。
它們仍然必須是非空（non-null）且對齊（aligned）的，並且至少在*概念上*有可能存在有效資料在該參考後面（也就是說，`MaybeDangling<&!>` 仍然是無效的）。
還需注意，安全程式碼通常仍可假設它遇到的每個 `MaybeDangling<P>` 都是有效的 `P`，但在 `unsafe` 程式碼中，這使得以任意型別儲存資料而不做出參考保證成為可能（這類似於 `ManuallyDrop`）。
換句話說，`MaybeDangling<P>` 完全等同於 `P`，只是當指標未被主動使用時，關於 `P` 中指標所指向記憶體內容的規則（可解參考性與別名限制）被暫停。
你可以將 `P` 想像成處於「暫停」或「惰性」狀態。

`ManuallyDrop<T>` 型別在內部將 `T` 包裝在一個 `MaybeDangling` 中。

這意味著第一個範例實際上是沒問題的：
懸空的 `Box` 是在 `ManuallyDrop` 內部傳遞的，因此沒有 UB。

第二個範例可以通過將閉包包裝在 `MaybeDangling` 中來修正：
```rust
// Argument is passed as `MaybeDangling` since we might actually keep
// it around after its lifetime ends (at which point the caller can
// start dropping memory it points to).
fn thread(control: ..., closure: MaybeDangling<impl FnOnce() + 'lifetime>) {
    closure.into_inner()();
    control.signal_done();
    // A lot of time can pass here.
}
```

第三個範例可以通過將 `buffer` 儲存在 `MaybeDangling` 中來修正，這會停用其別名要求：

```rust
struct OwningRef<U, T: StableDeref<Target=U>> {
    buffer: MaybeDangling<T>,
    ref_: NonNull<U>, // conceptually borrows from `buffer`.
}
```

只要 `buffer` 欄位未被使用，儲存在 `ref_` 中的指標將保持有效。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

標準函式庫包含一個型別 `MaybeDangling<P>`，它可與 `P` 安全地相互轉換（即安全不變量相同），具有與 `P` 相同的所有 niche，但允許在 `unsafe` 程式碼中傳遞懸空的 box 和參考。
`MaybeDangling<P>` 會傳播自動特徵（auto traits），在 drop 時也會 drop `P`，並且（至少）具有 `derive(Copy, Clone, Debug)`。

「被視為未定義行為的行為」調整如下：

```diff
  * Breaking the [pointer aliasing rules]. `Box<T>`, `&mut T` and `&T` follow LLVM's
    scoped noalias model, except if the `&T` contains an [`UnsafeCell<U>`].
    References must not be dangling while they are live. (The exact liveness
    duration is not specified, but it is certainly upper-bounded by the syntactic
    lifetime assigned by the borrow checker. When a reference is passed to a
    function, it is live at least as long as that function call, again except if
    the `&T` contains an [`UnsafeCell<U>`].) All this also applies when values of
    these types are passed in a (nested) field of a compound type, but not behind
-   pointer indirections.
+   pointer indirections and also not for values inside a `MaybeDangling<_>`.
[...]
   * Producing an invalid value, even in private fields and locals.
     "Producing" a value happens any time a value is assigned to or
     read from a place, passed to a function/primitive operation or
     returned from a function/primitive operation. The following
     values are invalid (at their respective type):
[...]
-  * A reference or Box<T> that is dangling, unaligned, or points to an
-    invalid value.
+  * A reference or `Box<T>` that is unaligned or null, or whose pointee
+    type `T` is uninhabited. Furthermore, except when this value occurs
+    inside a `MaybeDangling`, if the reference/`Box<T>` is dangling or points
+    to an invalid value, it is itself invalid.
```

*注意：此 diff 基於[參考文件的更新版本](https://github.com/rust-lang/reference/pull/1290)。*

另一種思考方式是：大多數型別只有「依值（by-value）」的有效性要求，即它們只要求位元模式（bit pattern）具有特定形狀。
參考和 box 是唯一的例外，它們還要求所指向記憶體的某些屬性（例如，需要可解參考）。
`MaybeDangling<T>` 是一種將 `T` 「截斷」為其依值不變量的方式，對大多數型別而言這沒有任何改變，但這意味著只要參考和 box 的位元模式是正確的（對齊且非空），並且*在概念上有可能存在*使其有效的記憶體狀態（`T` 是有居民的（inhabited）），它們就是被允許的。

程式碼產生（codegen）調整如下：

- 在計算 LLVM 屬性時，我們會穿透 newtype 進行遍歷，使得 `Newtype<&mut i32>` 被標記為 `dereferenceable(4) noalias aligned(4)`。
  當遍歷到 `MaybeDangling` 以下時，不會發出記憶體相關屬性，例如 `dereferenceable` 或 `noalias`。其他與值相關的屬性（例如 `aligned`）仍會發出。（實際上，這發生在計算函式 ABI 中的 `ArgAttributes` 時，那是需要調整的程式碼。）

Miri 調整如下：

- 在 Stacked Borrows 重新標記（retagging）期間，當遞迴遍歷值以搜尋要重新標記的參考和 box 時，遇到 `MaybeDangling` 時停止遍歷。
  （請注意，預設情況下，Miri 不會進行任何此類遞迴，只會重新標記裸參考（bare references）。
  但這並不健全，因為我們確實為 newtype 包裝的參考和 box 發出了 `noalias`。
  `-Zmiri-retag-fields` 旗標使重新標記「深入」複合型別，以重新標記所有能找到的參考。
  此旗標需要成為預設值，以使 Miri 能夠實際偵測我們產生的 LLVM IR 中的所有 UB。此 RFC 指出該遍歷在 `MaybeDangling` 處停止。）

### 與其他影響別名的型別比較

- `UnsafeCell`：停用共享參考後面的別名（並影響但不完全停用 dereferenceable），即 `&UnsafeCell<T>` 是特殊的。`UnsafeCell<&T>`（依值、完全擁有）完全不特殊，基本上等同於 `&T`；`&mut UnsafeCell<T>` 也不特殊。
- [`UnsafePinned`](https://github.com/rust-lang/rfcs/pull/3467)：停用可變參考後面的別名（並影響但不完全停用 dereferenceable），即 `&mut UnsafePinned<T>` 是特殊的。`UnsafePinned<&mut T>`（依值、完全擁有）完全不特殊，基本上等同於 `&mut T`；`&UnsafePinned<T>` 也不特殊。
- `MaybeDangling`：停用*所有直接在其內部的參考（和 box）*的別名和 dereferenceable，即 `MaybeDangling<&[mut] T>` 是特殊的。`&[mut] MaybeDangling<T>` 完全不特殊，基本上等同於 `&[mut] T`。


## 缺點
[drawbacks]: #drawbacks

- 對於不需要此例外的 `ManuallyDrop` 使用者，如果我們開始允許範例一，可能會錯失一些最佳化機會。
- 我們正在累積相當多這類標記型別（marker types）來控制 Rust 有效性和別名規則的各個面向：
  我們已經有了 `UnsafeCell` 和 `MaybeUninit`，而且我們可能還需要一個 `UnsafeCell` 的「可變參考版本」來正確處理自我參照型別（self-referential types）。
  在這片型別的海洋中很容易迷失，搞混它們各自的作用對象和方式。
  特別是，很容易誤以為應該使用 `&mut MaybeDangling<T>`（這是無用的，應該是 `MaybeDangling<&mut T>`）——這個型別的使用方式與 `UnsafeCell` 完全相反（`UnsafeCell` 使用 `&UnsafeCell<T>`，而 `UnsafeCell<&T>` 是無用的）。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

- 最顯而易見的替代方案是宣告 `ManuallyDrop` 為具有記憶體模型例外的魔法型別。
  這樣做的缺點是，當你只是想傳遞某個 `T` 的資料而不維護參考存活性時，會有記憶體洩漏的風險。
    例如，第三個範例必須記得對 `buffer` 呼叫 `drop`。
    這個替代方案的優點是我們避免引入另一個型別，並且與未來將 `ManuallyDrop` 的這個面向分解為專用型別保持前向相容性。
- 另一個替代方案是改變記憶體模型，使範例程式碼本身就是合法的。
  這有幾種變體：
    - [讓所有範例合法] 所有 newtype 包裝器的行為都如本 RFC 中指定的 `MaybeDangling` 一樣。
      這意味著不可能對參考和 box 進行零成本的 newtype 包裝，這與 Rust 的零成本抽象理念相悖。
      型別語義通過 newtype 包裝器被改變，對於型別語義而言也是一個非組合性的意外。
    - [讓範例一和二合法] 或者保持 newtype 包裝器不變，但規定 box（和參考）實際上不需要可解參考。
      這只是列出來作為完整性考量，移除所有這些最佳化不太可能讓我們的 codegen 人員滿意。而且這對範例三也不夠，範例三涉及的是別名，而不是可解參考性。
    - [只讓第二個範例合法] 我們可以移除關於參考在至少傳遞給函式期間必須保持存活的規定。
      這對應於將 LLVM 的 `dereferenceable` 屬性替換為（已計劃但尚未實作的）`dereferenceable-on-entry`，這符合 C++ 中參考的語義。
      但這無法解決 `MaybeUninit<Box<_>>` 陷阱問題，即第一個範例。
      （我們必須為此改變 `Box` 的規則，說它根本不需要可解參考。）
      這對第三個範例也沒有幫助。
      此外，這還會失去一些非常理想的最佳化，例如
        ```rust
        fn foo(x: &i32) -> i32 {
            let val = *x;
            bar();
            return val; // optimize to `*x`, avoid saving `val` across the call.
        }
        ```
        在調整後的規則下，`x` 可能在 `foo` 執行中途停止存活，所以當執行到 `return` 時它可能不再存活。
        因此編譯器不允許在那裡插入對 `x` 的新使用。
- 我們可以更直接地使用依值包裝器（by-value wrappers）暴露操作底層 LLVM 屬性（`dereferenceable`、`noalias`）的方式。
  （當調整指向對象型別（pointee type）時，例如 `&UnsafeCell<T>`，我們已經提供了一批細粒度的控制。）
  然而，存在其他後端，而 LLVM 屬性是為 C/C++/Swift 設計的，而非 Rust。作者認為我們應該先思考我們想要的語義，然後再尋找在 LLVM 中最佳表達它們的方式，而不是反過來。
  雖然可以設想只想停用 `noalias` 或只停用 `dereferenceable` 的情況，但不清楚它們是否值得增加額外的複雜性。
  （在指向對象側，Rust 曾經有一個 `Unique` 型別，它在標準函式庫內部仍然存在，其目的是提供 `noalias` 而不帶任何形式的 `dereferenceable`。後來認為不暴露它更好。）
- 我們可以不要求所有複合型別的所有欄位都必須遵守別名規則，而是將此限制為 `repr(transparent)` 型別的欄位。
  這樣可以在不修改程式碼的情況下解決第二和第三個範例。
  這將使得以保留別名保證完整有效的方式封裝多個參考（在具有多個參考型別欄位的結構體中）成為不可能。
  目前，我們*確實*為第二和第三個範例發出了 `noalias`，因此在這種替代方案下，現有型別的 codegen 必須被更改。
  這對第一個範例沒有幫助。
- 最後，我們可以什麼都不做，宣告所有範例都是有意的 UB。
  第二和第三個範例可以使用 `MaybeUninit` 以無 UB 的方式傳遞閉包/緩衝區。
  但這需要 `unsafe` 程式碼，且 `ManuallyDrop<Box<T>>` 的陷阱（第一個範例）仍然存在。

## 先前技術
[prior-art]: #prior-art

作者想不到其他語言中有先例；這個問題源於 Rust 獨特的組合：強大的安全保證，以及像 `ManuallyDrop` 這樣以非常精確方式管理記憶體配置的底層型別。

在 Rust 內部，我們確實有包裝器型別改變語言語義的先例；最典型的是 `UnsafeCell` 和 `MaybeUninit`。
請注意，`UnsafeCell` 作用於「參考後面」，而 `MaybeDangling` 如同 `MaybeUninit` 一樣，作用於「參考周圍」：`MaybeDangling<&T>` 對比 `&UnsafeCell<T>`。

有一個 [crate](https://docs.rs/maybe-dangling) 通過 `MaybeUninit` 在穩定版 Rust 上提供了這些語義。
（這不是「先前」技術，它是在此 RFC 發布後才出版的。「相關工作」更為貼切。無奈，RFC 範本強制我們採用這種結構。）

## 未解決問題
[unresolved-questions]: #unresolved-questions

- 這個型別應該叫什麼名字？
  `MaybeDangling` 有些誤導性，因為*安全*不變量仍然要求一切都可解參考，只有可解參考性和 noalias 的*有效性*要求被放寬了。
  這有點像 `ManuallyDrop`，它通過一個 `unsafe` 函式支援 drop，但其安全不變量說資料未被 drop（這樣它就可以實作 `Deref`、`DerefMut` 和安全的 `into_inner`）。
  此外，這個型別還允許可能別名的參考，而不只是可能懸空的參考。
  其他可能的名稱可以是 `InertPointers` 或 `SuspendedPointers` 之類。
- `MaybeDangling` 是否應該像 `ManuallyDrop` 一樣實作 `Deref` 和 `DerefMut`，或者存取內部資料是否應該更加明確——因為那才是別名和可解參考性要求完全恢復的時刻？

## 未來可能性
[future-possibilities]: #future-possibilities

- 這個提案的一個問題是「又一個包裝器型別」症候群，它導致了大量語法噪音，也意味著失去了特殊的 `Box` 魔法（例如從欄位中移出）。
  這可以通過提供一個屬性（attribute）將 `MaybeDangling` 語義附加到任意型別，或者通過讓 `Box` 的魔法更廣泛可用（`DerefMove`/`DerefPure` 風格的特徵）來緩解。
  不過這兩者在很大程度上與 `MaybeDangling` 正交，即使屬性存在，我們可能也希望 `MaybeDangling` 型別作為「標準」型別（例如，對於範例二這樣的情況）。
