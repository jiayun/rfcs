> 本文為 [RFC 2585](https://rust-lang.github.io/rfcs/2585-unsafe-block-in-unsafe-fn.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `unsafe_block_in_unsafe_fn`
- Start Date: 2018-11-04
- RFC PR: [rust-lang/rfcs#2585](https://github.com/rust-lang/rfcs/pull/2585)
- Rust Issue: [rust-lang/rust#71688](https://github.com/rust-lang/rust/issues/71668)

## 摘要
[summary]: #summary

不再將 `unsafe fn` 的函式本體視為一個 `unsafe` 區塊。為了避免破壞性變更，目前這是一個警告，未來可能在新的版次中成為錯誤。

## 動機
[motivation]: #motivation

將函式標記為 `unsafe` 是 Rust 防範未定義行為的關鍵保護措施之一：即使程式設計師沒有閱讀文件，在 `unsafe` 區塊之外呼叫 `unsafe` 函式（或執行其他不安全操作）將會導致編譯錯誤，進而（希望能）促使開發者閱讀文件。

然而，當我們撰寫 `unsafe fn` 時，目前會完全失去這層保護：舉例來說，如果我不小心呼叫了 `offset` 而非 `wrapping_offset`，或者我誤將原始指標當作參考來解參考，在撰寫 `unsafe fn` 時這些都不會有任何額外的提示，因為 `unsafe fn` 的函式本體被視為一個 `unsafe` 區塊。

例如，請注意[這個 PR](https://github.com/rust-lang/rust/pull/55043/files) 如何大幅增加了執行緒建立函式中被視為在 `unsafe` 區塊內的程式碼量。

這種行為的最初理由（據我所知）是：呼叫這個函式本身就是不安全的，所以允許*它*執行不安全操作也無傷大雅。確實，目前的情況*確實*提供了「沒有 `unsafe` 的程式不會產生未定義行為」的保證。然而，這忽略了我上面描述的 `unsafe` 的另一個面向：讓程式設計師意識到他們正踏入危險地帶，即使他們可能沒有意識到自己正在這樣做。

事實上，`unsafe fn` 中 `unsafe` 的這種雙重角色（使其既是不安全可呼叫的，又使其能夠呼叫其他不安全操作）混淆了 `unsafe` 在 Rust 中扮演的兩個*對偶*角色。一方面，有些地方*定義*了證明義務，使得某些事情「呼叫/執行起來是不安全的」（例如，語言定義指出解參考原始指標要求它不能是懸空的）。另一方面，有些地方*履行*了證明義務，這些就是「不安全的程式碼區塊」（例如，解參考原始指標的不安全程式碼必須在局部論證為何它不會是懸空的）。

`unsafe {}` 區塊是關於*履行*義務，但 `unsafe fn` 是關於*定義*義務。`unsafe fn` 的函式本體也被隱式地當作區塊處理，這使得[即使是經驗豐富的 Rust 開發者][unsafe-dual]也難以認識到這種對偶性。（為了完整起見，`unsafe Trait` 也定義了一個義務，由 `unsafe impl` 來履行。有趣的是，`unsafe trait` *不會*隱式地將其內部定義的預設函式本體全部視為不安全區塊，從這個角度來看，這與 `unsafe fn` 的行為有些不一致。）

[unsafe-dual]: https://github.com/rust-lang/rfcs/pull/2585#issuecomment-577852430

## 指南級別說明
[guide-level-explanation]: #guide-level-explanation

Rust 中的 `unsafe` 關鍵字有兩個相關的用途。

當你執行一個「呼叫起來不安全」的操作時，例如解參考原始指標或呼叫 `unsafe fn`，你必須將該程式碼包在 `unsafe {}` 區塊中。這樣做的目的是承認你在這裡執行的操作*未經*編譯器檢查，你有責任自行維護 Rust 的安全保證。一般來說，不安全操作都附有詳細的文件說明執行該操作時必須滿足的條件；你有責任確認所有這些條件確實都已滿足。

當你撰寫的函式本身有額外的條件來確保安全性時（例如，它存取某些資料而不進行某些必要的邊界檢查，或者它接受某些原始指標作為引數並基於它們執行記憶體操作），你應該將其標記為 `unsafe fn`，並且你有責任記錄引數必須滿足的條件。`unsafe` 關鍵字的這種用法使你的函式本身成為「呼叫起來不安全」的。

同樣的對偶性也可以在 trait 中觀察到：`unsafe trait` 類似於 `unsafe fn`；它使得實作這個 trait 成為「呼叫起來不安全」的操作，而定義該 trait 的人有責任精確記錄其中哪些部分是不安全的。`unsafe impl` 類似於 `unsafe {}`，它承認這裡有額外的要求未經編譯器檢查，程式設計師有責任維護這些要求。

因此，`unsafe fn` 內部的「呼叫起來不安全」的操作必須像其他地方一樣包含在 `unsafe {}` 區塊中。這些函式的作者必須確保操作的要求得到滿足。為此，作者當然可以假設 `unsafe fn` 的呼叫者也會維護他們自己的要求。

基於向後相容性的考量，`unsafe fn` 內部的不安全性檢查由一個 lint `unsafe_op_in_unsafe_fn` 控制。透過設定 `#[deny(unsafe_op_in_unsafe_fn)]`，編譯器對 `unsafe fn` 內部的不安全操作會像其他地方一樣嚴格。

這個 lint 最初預設為 allow，最終將在所有版次中預設為 warn。在未來的版次中，它可能變為預設 deny，甚至成為硬性錯誤。

## 參考級別說明
[reference-level-explanation]: #reference-level-explanation

新的 `unsafe_op_in_unsafe_fn` lint 會在不安全操作於 `unsafe fn` 內部但在 `unsafe {}` 區塊外部使用時觸發。因此，以下程式碼將發出警告：

```rust
#[warn(unsafe_op_in_unsafe_fn)]
unsafe fn get_unchecked<T>(x: &[T], i: usize) -> &T {
  x.get_unchecked(i)
}
```

此外，若且唯若 `unsafe_op_in_unsafe_fn` lint 未被設為 `allow`，我們不再對直接巢狀在 `unsafe fn` 內部的 `unsafe` 區塊發出不必要的警告。因此，以下程式碼編譯時不會產生任何警告：

```rust
#[warn(unsafe_op_in_unsafe_fn)]
unsafe fn get_unchecked<T>(x: &[T], i: usize) -> &T {
  unsafe { x.get_unchecked(i) }
}
```

然而，巢狀的 `unsafe` 區塊仍然是多餘的，因此以下程式碼會產生警告：

```rust
#[warn(unsafe_op_in_unsafe_fn)]
unsafe fn get_unchecked<T>(x: &[T], i: usize) -> &T {
  unsafe { unsafe { x.get_unchecked(i) } }
}
```

## 缺點
[drawbacks]: #drawbacks

許多 `unsafe fn` 實際上相當短（不超過 3 行），最終會變成一整個 `unsafe` 區塊。這項變更會使撰寫此類函式變得不那麼方便，它們可能會變成：

```rust
unsafe fn foo(...) -> ... { unsafe {
  // 程式碼放在這裡
} }
```

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

為了達成動機章節中提出的目標，所提議的方法是侵入性最小的，因為它避免引入新的關鍵字，而是依賴現有的 lint 機制來進行轉換。

一個替代方案始終是什麼都不做，維持現狀。

我們可以避免將 `unsafe` 用於雙重目的，而是使用 `unsafe_to_call fn` 來表示「呼叫起來不安全」但其函式本體中不會隱式包含 `unsafe {}` 區塊的函式。為了一致性，我們可能也需要 `unsafe_to_impl trait` 用於 trait，儘管其行為與 `unsafe trait` 相同。

我們可以引入具名的證明義務（由 @Centril 提議），使編譯器能夠（在某種程度上）判斷 `unsafe fn` 所做的假設是否足以履行不安全操作的要求。

我們可以將在 `unsafe fn` 中使用 `unsafe` 區塊的要求限制為僅適用於那些包含至少一個 `unsafe` 區塊的 `unsafe fn`，這意味著簡短的 `unsafe fn` 將繼續像現在一樣編譯。

當然，lint 名稱也可以進一步討論。

## 先前技術
[prior-art]: #prior-art

據我所知，唯一具有 `unsafe` 區塊和 `unsafe` 函式概念的其他語言是 C#。[看起來](https://docs.microsoft.com/en-us/dotnet/csharp/language-reference/keywords/unsafe)在 C# 中，不安全操作可以在 `unsafe` 函式內自由使用，而不需要額外的 `unsafe` 區塊。然而，根據 @Ixrec 的經驗，`unsafe` 在 C# 生態系統中幾乎沒有什麼角色，他們也沒有以證明義務的角度來思考這個問題的文化。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

新增此 lint 以及提高其預設級別的時程為何？預設級別是否應該取決於版次？

我們是否應該在未來的版次中將其設為預設 deny 甚至硬性錯誤？

在將其設為預設 warn 之前，我們是否應該要求 `cargo fix` 能夠對此警告*做些什麼*？（在未來版次中將其設為預設 deny 或硬性錯誤之前，我們當然需要做些什麼。）`cargo fix` 可以在每個 `unsafe fn` 的整個函式本體周圍加上大的 `unsafe {}` 區塊。這不會改善已修復程式碼中對不安全性的謹慎程度，但它會提供一種漸進改善大型函式的方式，而之後新撰寫的函式從一開始就會受到適當程度的注意。`rustfmt` 也可能被教導以一種避免雙重縮排的方式來格式化包裹整個函式本體的 `unsafe` 區塊。「函式本體作為表達式」將啟用類似 `unsafe fn foo() = unsafe { body }` 的格式。

一個 lint 的行為是否依賴於另一個 lint 是否可行，目前尚不完全清楚（儘管很可能是可行的）。如果不可行，我們應該嘗試找到其他機制來選擇加入 `unsafe fn` 函式本體的新處理方式。
