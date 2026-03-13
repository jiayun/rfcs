> 本文為 [RFC 2388](https://rust-lang.github.io/rfcs/2388-try-expr.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `try_expr`
- Start Date: 2018-04-04
- RFC PR: [rust-lang/rfcs#2388](https://github.com/rust-lang/rfcs/pull/2388)
- Rust Issue: [rust-lang/rust#50412](https://github.com/rust-lang/rust/issues/50412)

## 摘要
[summary]: #summary

[RFC 243]: https://github.com/rust-lang/rfcs/blob/master/text/0243-trait-based-exception-handling.md#choice-of-keywords

[RFC 243] 將 `catch { .. }` 運算式的關鍵字選擇留待解決。本 RFC 確定了關鍵字的選擇。具體而言，它：

1. 在 2018 版次（edition 2018）中將 `try` 保留為關鍵字。
2. 將 `do catch { .. }` 替換為 `try { .. }`。
3. **不**將 `catch` 保留為關鍵字。

## 動機
[motivation]: #motivation

[catch_rfc]: https://github.com/rust-lang/rfcs/blob/master/text/0243-trait-based-exception-handling.md

[catch_rfc_motivation]: https://github.com/rust-lang/rfcs/blob/master/text/0243-trait-based-exception-handling.md#catch-expressions

本 RFC 不涉及 `catch { .. }` 或 `try { .. }` 運算式的動機說明。若要閱讀相關動機，請參閱[原始 `catch` RFC][catch_rfc_motivation]。

### 保留關鍵字的理由

無論選擇哪個關鍵字，它都不能是上下文關鍵字（contextual keyword）。

與 `catch { .. }` 相同，語法形式 `<word> { .. }` 中若 `<word>` 替換為任何可能的關鍵字，會與同名結構體（struct）產生衝突，如以下在 Rust 2015 中完全合法的程式碼片段所示，其中 `<word>` 已替換為 `try`：

```rust
struct try;
fn main() {
    try {
    };
}
```

#### 附注：

上述程式碼片段會產生以下警告：

```
warning: type `try` should have a camel case name such as `Try`
```

`catch` 也會有同樣的警告。這個警告降低了生態系中有人將型別命名為 `try` 的可能性，這對我們是有利的。

### 特別保留 `try` 的理由

此議題在 [`try` 的理由][rationale for try] 中有所討論。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

關鍵字 `try` 將被保留。這將允許你撰寫如下的運算式：

```rust
try {
    let x = foo?;
    let y = bar?;
    // 注意：此處假設使用 OK 包裝（OK-wrapping），但本 RFC 的目標
    // 並非決定是否支援 OK 包裝。
    x + y
}
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

[list of keywords]: https://doc.rust-lang.org/book/second-edition/appendix-01-keywords.html#keywords-currently-in-use

在 Rust 2018 版次及後續版次中，`try` 一字被保留為[關鍵字列表][list of keywords]中的關鍵字。

關鍵字 `try` 用於 `try { .. }` 形式的「try 運算式」。

## 缺點
[drawbacks]: #drawbacks

`try` 關鍵字主要有兩個缺點。

### 與例外處理的關聯——優缺點並存

> 我認為有一種信念——我有時也持有這種信念——認為除非語義完全吻合，否則使用熟悉的關鍵字並無幫助，因為擔心這會建立一種直覺，進而誤導人們。我認為這確實是個風險，但它是雙向的：這些直覺也有助於人們理解，尤其是在早期階段。所以這是個「你能靠直覺走多遠，差異才開始顯現」以及「誤解一段時間的代價有多大」的問題。
>
> [..]
>
> Rust 有很多概念需要學習。若要成功，人們必須能夠一次學習一點，而不是一次接收所有內容。我認為我們應該時刻留意可以借助其他語言直覺的地方；不需要 100% 相符才有用。

\- [Niko Matsakis](https://internals.rust-lang.org/t/bikeshed-rename-catch-blocks-to-fallible-blocks/7121/4)

對某些人而言，`try { .. } catch { .. }` 在 Java 等語言以及[先前技術][prior-art]章節中列出的語言的關聯，對可教性（teachability）並無助益，因為他們認為 Rust 中顯式、具體化且手動傳播的例外，與 Java 等語言中更隱式的例外處理方式有著很大的不同。

[`ExceptT`]: https://hackage.haskell.org/package/mtl-2.2.2/docs/Control-Monad-Except.html#t:ExceptT

然而，我們認為其他同樣具有顯式且具體化例外（如 Rust）的語言也使用例外詞彙。值得注意的是，Haskell 將用於添加例外的 monad transformer 稱為 [`ExceptT`]。

我們也認為，即使我們是手動傳播例外，我們也遵循了傳統，因為其他語言對例外概念有著截然不同的表述方式。

如 Niko 所言，熟悉感的好處即使不是完美契合也有其價值，有助於學習，尤其是對於本就不缺概念需要學習的 Rust 而言。

[`try!`]: https://doc.rust-lang.org/nightly/std/macro.try.html

### [`try!`] 巨集的破壞性影響

引入 `try` 作為關鍵字的一個可能後果是，舊的 `try!` 巨集將會損壞。這在技術上或許可以避免，但代價極高。

考慮到破壞 [`try!`] 的可能性，有幾點值得注意：

1. `?` 運算子於 2016 年 11 月的 1.13 版本中穩定化，距本 RFC 撰寫日期大約是 1.4 年前。
2. `try!` 自此之後已被「棄用」，因為：
   > `?` 運算子的加入是為了取代 `try!`，應改用 `?`。
3. `try!(expr)` 在幾乎所有情況下都可以透過 `rustfix` 自動轉換為 `expr?`。
4. Stack Overflow 上幾乎沒有提及 `try!` 的問題。
5. ["The Rust Programming Language", 第 2 版](https://doc.rust-lang.org/book/second-edition/)（書籍）和「Rust by Example」都已移除所有對 `try!` 的提及。

> 因此，我認為將 `try!` 巨集降級為歷史遺跡是可行的，不會對 Rust 新手造成積極的困擾。

\- [kornel](https://internals.rust-lang.org/t/bikeshed-rename-catch-blocks-to-fallible-blocks/7121/49)

然而，

1. 仍有大量資料提及 `try!`。
2. `try!` 本質上是 `try { .. }` 的反義。

> 從「Rustacean 和 Rust 資料的集體記憶」中清除並非易事。

\- [Manish Goregaokar](https://internals.rust-lang.org/t/bikeshed-rename-catch-blocks-to-fallible-blocks/7121/50)

然而，就 RFC 作者的觀點而言，`try { .. }` 的整體優點似乎超過了從集體記憶中清除 [`try!`] 的困難所帶來的缺點。

### `?` 的語義反向性

`?` 後置運算子有時被稱為「try 運算子」，可以視為與 `try { .. }` 具有反向語義。

對許多人而言，這是一個缺點。對另一些人而言，這使 `?` 和 `try { .. }` 運算式形式更緊密相關，因此更容易相互發現。

目前有一些關於將 `?` 運算子重新命名為「try 運算子」以外名稱的討論。這可能有助於緩解選擇 `try` 作為關鍵字所帶來的影響。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 審查考量

在選擇關鍵字時，考量因素（依重要性排序）如下：

1. 對構造實際行為的忠實度。

2. 現有語言的先例
    1. 這些語言的普及度。
    2. 對這些語言中行為的忠實度。
    3. 對其類比構造的熟悉度。

   請參閱[先前技術][prior-art]和 [try 的理由][rationale for try]以獲得更多關於先例的討論。

2. 簡潔性。

[`Try`]: https://doc.rust-lang.org/nightly/std/ops/trait.Try.html

4. 與相關標準函式庫函式命名慣例的一致性。

5. 與用於 `?` 之特徵（[`Try`] 特徵）命名的一致性。
   由於 `Try` 特徵尚不穩定，且 `?` 運算子在溝通中的命名仍未確定，因此這點不被認為非常重要。

6. 破壞的程度 / 風險。

7. 與舊學習資料的一致性。

    1. 反之：舊學習資料的範圍。

   即與 `?` 和 `try!()` 巨集的（不）一致性。
   若第一個子句稱為 `try`，則 `try { }` 和 `try!()` 在語義上基本上是相反的。

### `try` 的理由
[rationale for try]: #rationale-for-try

1. **對構造實際行為的忠實度：** 非常高
2. **現有語言的先例：** 豐富，請參閱[先前技術][prior-art]
    1. **這些語言的普及度：** 累積主導地位龐大
    2. **對這些語言中行為的忠實度：** 非常高
    3. **對其類比構造的熟悉度：** 非常高
3. **簡潔性 / 長度：** 3
4. **與相關標準函式庫函式命名慣例的一致性：** 一致
5. **與用於 `?` 之特徵命名的一致性：** 一致
6. **破壞風險：** 高（假設 `try!` 會損壞，否則：低）
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=try)，`std::try!`，但在技術上可以不破壞此巨集。（不穩定：`std::intrinsics::try`，因此無關緊要）
    - **作為 crate 使用？** [*是*](https://crates.io/crates/try)。無反向依賴。描述為：*「抗棄用警告的 try 巨集」*
    - **使用情況 (sourcegraph)：** **27** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+try\s+=|(fn|impl|mod|struct|enum|union|trait)\s+try)\b
    ```
7. **與舊學習資料的一致性：** 不一致（[`try!`]）

#### 審查

這是我們選擇的關鍵字，因為它：

1. 在熱門及較不知名的語言中均具有龐大的主導地位，且在語義上對這些語言中 `try` 的含義足夠忠實。因此，我們可以充分利用人們的直覺，不必消耗太多複雜度預算。
2. 與標準函式庫的 `Try` 特徵及 `try_` 前綴方法一致。
3. 它很簡潔。
4. 它對試圖傳達的概念具有高度忠實性（`?` 的例外邊界）。這種高忠實性是從程式設計師的意圖角度出發，即：「我想在這個區塊中嘗試一堆操作」。
5. 若有需要，它可以進一步擴展加入 `catch { .. }` 處理器。

### 替代方案：保留 `catch`

1. **對構造實際行為的忠實度：** 高
2. **現有語言的先例：** Erlang 和 Tcl，請參閱[先前技術][prior-art]
3. **簡潔性 / 長度：** 6
4. **與相關標準函式庫函式命名慣例的一致性：** 稍微一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=catch)
    - **作為 crate 使用？** [*否*](https://crates.io/crates/catch)。
    - **使用情況 (sourcegraph)：** **21** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+catch\s+=|(fn|impl|mod|struct|enum|union|trait)\s+catch)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

#### 審查

我們認為 `catch` 是不好的關鍵字選擇，因為它：

1. 在其他語言中很少用於標示可能產生例外路徑的主體區塊。相反地，它幾乎只用於 `catch(pat) { recover_expr }` 形式的例外處理器。
4. 用 `catch` 擴展處理器時，如果我們想要 `catch { .. } handler(e) { .. }` 語義，就需要使用不同的詞如 `handler`。與許多其他語言相比，這種反轉只會損害語言的可教性，並消耗大量的「奇異度預算」（strangeness budget）。
2. 它不如 `try` 簡潔。
3. 與標準函式庫中方法的一致性較低——只有 `catch_unwind`，但那與恐慌（panic）有關，而非 `Try` 風格的例外。

然而，`catch` 在「捕獲」（catching）`try { .. }` 區塊中任何例外的操作語義上具有高度忠實性。

### 替代方案：保留 `do catch { .. }`

1. **對構造實際行為的忠實度：** 中等
2. **現有語言的先例：**
    + `do`：Haskell、Idris
    + `catch`：Erlang 和 Tcl，請參閱[先前技術][prior-art]
3. **簡潔性 / 長度：** 8
4. **與相關標準函式庫函式命名慣例的一致性：** 稍微一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 不可能（已是保留關鍵字）
    - **在 std 中使用：** *否*，`$ident $ident` 形式不是合法的識別符。
    - **作為 crate 使用？** *否*，同上。
    - **使用情況 (sourcegraph)：** **0** 個正規表達式：不適用
7. **與舊學習資料的一致性：** 未曾教授

一個替代方案是直接使用我們在夜間編譯器（nightly compiler）中已有的 `do catch { ... }` 語法。然而，這個語法並不在已接受的 `catch` RFC 中，只是 `catch { .. }` 無法運作時的臨時解決方案。

### 替代方案：`do try { .. }`

1. **對構造實際行為的忠實度：** 高
2. **現有語言的先例：**
    + `do`：Haskell、Idris
    + `try`：豐富，請參閱[先前技術][prior-art]
    1. **這些語言的普及度：** 累積主導地位龐大
    2. **對這些語言中行為的忠實度：** 高
    3. **對其類比構造的熟悉度：** 高
3. **簡潔性 / 長度：** 6（含空格）
4. **與相關標準函式庫函式命名慣例的一致性：** 中等一致
5. **與用於 `?` 之特徵命名的一致性：** 中等一致
6. **破壞風險：** 不可能（已是保留關鍵字）
    - **在 std 中使用：** *否*，`$ident $ident` 形式不是合法的識別符。
    - **作為 crate 使用？** *否*，同上。
    - **使用情況 (sourcegraph)：** **0** 個正規表達式：不適用
7. **與舊學習資料的一致性：** 未曾教授

#### 審查

我們實際上可以決定保留 `do` 前綴，但將後綴改為 `try`。這樣做有兩個好處：

+ 不需要引入關鍵字 `try`，因為 `do` 已是關鍵字。
  因此，`try!` 巨集不會損壞。

+ 由於 `do`，與 monad 產生關聯。這可以視為一個優點，因為 `try` 可以看作是錯誤 monad 家族的語法糖（modulo 命令式流程的細節），從而 `do` 前綴為引入更多 monad 時提供了通往通用化的道路。

缺點將是：

+ 對不熟悉 monad 的人而言，與 monad 的廣泛關聯可能是一個缺點。

+ `do try { .. }` 相較於 `try { .. }` 增加了一點人體工學（ergonomics）的負擔，但幅度不大（含空格 3 個字元）。然而，`try { .. }` 構造的使用頻率可能使得這個小負擔在大型程式碼庫中累積成顯著的負擔。

除此之外，`do try` 優於 `do catch` 的論點，歸根結底就是 `try` 優於 `catch` 的論點。

### 替代方案：使用 `do { .. }`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** Haskell、Idris
    1. **這些語言的普及度：** Haskell：Tiobe #42，PYPL #22
    2. **對這些語言中行為的忠實度：** 良好
    3. **對其類比構造的熟悉度：** 差
3. **簡潔性 / 長度：** 2
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 不可能（已是保留關鍵字）
7. **與舊學習資料的一致性：** 未曾教授

#### 審查

關鍵字 `do` 最初可能是為了兩個用途而保留的：

1. `do while { .. }`

2. 類 Haskell 的 monadic `do` 記法：

   ```haskell
   stuff = do
       x <- actionX
       y <- actionY x
       z <- actionZ
       sideEffect
       finalAction x y z
   ```

   這在偽 Rust 中會被翻譯為：

   ```rust
   let stuff = do {
       x <- actionX;
       y <- actionY(x);
       z <- actionZ;
       sideEffect;
       finalAction(x, y, z);
   };
   ```

   或者特別針對 `try { .. }` 的情況：

   ```rust
   let stuff = try {
       let x = actionX?;
       let y = actionY(x)?;
       let z = actionZ?;
       sideEffect?;
       finalAction(x, y, z)
   };
   ```

   Haskell 版本是以下程式碼的語法糖：

   ```haskell
   stuff =  actionX   >>=
      \x -> actionY x >>=
      \y -> actionZ   >>=
      \z -> sideEffect >>
      finalAction x y z
   ```

   或以 Rust 表示：

   ```rust
   let stuff =
       actionX.flat_map(|x| // 或 .and_then(..)
           actionY(x).flat_map(|y|
               actionZ.flat_map(|z|
                   sideEffect.flat_map(|_|
                       finalAction(x, y, z)
                   )
               )
           )
       );
   ```

   在 Haskell 版本中，`>>=` 定義於 `Monad` 型別類（typeclass，即特徵）中：

   ```haskell
   {-# LANGUAGE KindSignatures #-}

   class Applicative m => Monad (m :: * -> *) where
       return :: a -> m a
       (>>=)  :: m a -> (a -> m b) -> m b

       (>>)   :: m a -> m b -> m b
       (>>) = \ma mb -> ma >>= \_ -> mb
   ```

   `Monad` 的一些實例（instances，即實作）為：

   ```haskell
   -- | 與 Option<T> 相同
   data Maybe a = Nothing | Just a

   instance Monad Maybe where
       return = Just
       (Just a) >>= f = f a
       _        >>= _ = Nothing

   -- | `struct Norm<T> { value: T, normalized: bool }`
   data Norm a = Norm a Bool

   instance Monad Norm where
       return a = Norm a False
       (Norm a u) >>= f = let Norm b w = f a in  Norm b (u || w)
   ```

[`MonadError`]: http://hackage.haskell.org/package/mtl-2.2.2/docs/Control-Monad-Error-Class.html#t:MonadError

考慮到後者的 do 記法，我們看到了 `try { .. }` 和 `do { .. }` 的關係。實際上，`try { .. }` 是 [`Try`]（[`MonadError`]）monad 的特殊形式。還有更多形式的 monad 你可能想用 `do { .. }` 來表示，包括：Futures、Iterators。由於 monad 的種類多於基於 [`Try`] 的 monad，將 `do { .. }` 語法直接作為 `try { .. }` 的替代會有問題，因為它：

1. 混淆了所有熟悉 do 記法和 monad 的人。
2. 阻礙了將其用於一般 monad 的可能。
3. `do` 過於通用，在語義上不夠清晰。

### 替代方案：保留 `trap`

1. **對構造實際行為的忠實度：** 良好
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 4
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=trap)
    - **作為 crate 使用？** [*否*](https://crates.io/crates/trap)。
    - **使用情況 (sourcegraph)：** **4** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+trap\s+=|(fn|impl|mod|struct|enum|union|trait)\s+trap)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

#### 審查

可以說，這個候選關鍵字在某種程度上是個不錯的選擇。

「捕捉」（trap）一個錯誤在傳達我們希望表達的「例外邊界」語義上足夠清楚。

然而，`trap` 在至少一種語言中被用作錯誤處理器。

它也缺乏 `try` 所具備的熟悉感，且與標準函式庫的命名完全不一致。

### 替代方案：保留 `wrap`

1. **對構造實際行為的忠實度：** 還算良好
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 4
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=wrap)
    - **作為 crate 使用？** [*是*](https://crates.io/crates/wrap)，無反向依賴。
    - **使用情況 (sourcegraph)：** **37+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+wrap\s+=|(fn|impl|mod|struct|enum|union|trait)\s+wrap)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

#### 審查

使用 `wrap { .. }` 可以說它將區塊的結果「包裝」為 `Result` / `Option` 等，且與 `.unwrap()` 有邏輯關聯，然而 `.unwrap()` 是偏函式（partial function），因此這種聯想可能並不理想。

此外，`wrap` 可能被認為像 `do` 一樣過於通用，因為它可以適用於任何 monad。

### 替代方案：保留 `result`

1. **對構造實際行為的忠實度：** 還算良好
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 6
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常高
    - **在 std 中使用：** [*是*](https://doc.rust-lang.org/nightly/std/?search=result)，用於 `{std, core}::result` 模組。
    - **作為 crate 使用？** [*是*](https://crates.io/crates/result)。6 個反向依賴（遞移閉包）。
    - **使用情況 (sourcegraph)：** **43+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+result\s+=|(fn|impl|mod|struct|enum|union|trait)\s+result)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

### 審查

[final encoding]: http://okmij.org/ftp/tagless-final/course/lecture.pdf

`result` 的忠實度還算良好，因為它與 `Result` 型別有所關聯，而且 `Try` 是 `Result` 的[最終編碼][final encoding]。

然而，考慮到 `Option` 時，這種關聯就不那麼直接了，因此它不能很好地適用於 `Option` 和其他型別。

此外，破壞 `result` 模組是相當嚴重的問題，使得這個關鍵字選擇幾乎從一開始就被排除。

### 替代方案：其他可能的關鍵字

還有許多其他被建議的關鍵字。

#### `fallible`

在一個[內部討論串](https://internals.rust-lang.org/t/bikeshed-rename-catch-blocks-to-fallible-blocks/7121/)中，有人建議使用 `fallible`。然而，這個關鍵字缺乏 Rust 中慣用的動詞形式。打破這個慣例只應在有重大理由的情況下進行，而本案似乎並不存在這樣的理由。它也比 `try` 長得多（+5 個字元），而這對於常用構造而言是有影響的。

1. **對構造實際行為的忠實度：** 高
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 8
4. **與相關標準函式庫函式命名慣例的一致性：** 高度不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=fallible)
    - **作為 crate 使用？** [*是*](https://crates.io/crates/fallible)，有一些反向依賴（均由同一作者）。
    - **使用情況 (sourcegraph)** [*無*](https://sourcegraph.com/search?q=repogroup:crates+case:yes++%5Cb%28%28let%7Cconst%7Ctype%7C%29%5Cs%2Bfallible%5Cs%2B%3D%7C%28fn%7Cimpl%7Cmod%7Cstruct%7Cenum%7Cunion%7Ctrait%29%5Cs%2Bfallible%29%5Cb+max:400)
7. **與舊學習資料的一致性：** 未曾教授

#### `catch` 的同義詞：

有些 `catch` 的[同義詞被提出](https://internals.rust-lang.org/t/bikeshed-rename-catch-blocks-to-fallible-blocks/7121/2)：

##### `accept`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 6
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 中等
    - **在 std 中使用：** [*是*](https://doc.rust-lang.org/nightly/std/?search=accept)
    - **作為 crate 使用？** [*否*](https://crates.io/crates/accept)。
    - **使用情況 (sourcegraph)：** **79+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+accept\s+=|(fn|impl|mod|struct|enum|union|trait)\s+accept)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `capture`

1. **對構造實際行為的忠實度：** 良好。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 7
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=capture)
    - **作為 crate 使用？** [*是*](https://crates.io/crates/capture)，無反向依賴。
    - **使用情況 (sourcegraph)：** **6+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+capture\s+=|(fn|impl|mod|struct|enum|union|trait)\s+capture)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `collect`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 7
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常高
    - **在 std 中使用：** [*是*](https://doc.rust-lang.org/nightly/std/?search=collect)（`Iterator::collect`）
    - **作為 crate 使用？** [*是*](https://crates.io/crates/collect)，無反向依賴。
    - **使用情況 (sourcegraph)：** **35+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+collect\s+=|(fn|impl|mod|struct|enum|union|trait)\s+collect)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `recover`

1. **對構造實際行為的忠實度：** 良好
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 7
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=recover)
    - **作為 crate 使用？** [*否*](https://crates.io/crates/recover)
    - **使用情況 (sourcegraph)：** **4+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+recover\s+=|(fn|impl|mod|struct|enum|union|trait)\s+recover)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `resolve`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 7
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 低至中等
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=resolve)
    - **作為 crate 使用？** [*是*](https://crates.io/crates/resolve)，3 個反向依賴
    - **使用情況 (sourcegraph)：** **50+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+resolve\s+=|(fn|impl|mod|struct|enum|union|trait)\s+resolve)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `take`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 4
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 極高
    - **在 std 中使用：** [*是*](https://doc.rust-lang.org/nightly/std/?search=take)，`{Cell, HashSet, Read, Iterator, Option}::take`。
    - **作為 crate 使用？** [*是*](https://crates.io/crates/resolve)，大量反向依賴（遞移閉包）。
    - **使用情況 (sourcegraph)：** **62+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+take\s+=|(fn|impl|mod|struct|enum|union|trait)\s+take)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### 審查

在這些選項中，只有 `recover` 和 `capture` 在語義上似乎是合理的。但 `recover` 比 `catch` 更有問題，因為它強化了例外處理而非例外邊界的感覺。然而，`capture` 作為 `try` 的替代是合理的，但它顯得生僻，缺乏熟悉感，這被認為是一個重大缺點。

#### [以及其他一些關鍵字：](https://internals.rust-lang.org/t/bikeshed-rename-catch-blocks-to-fallible-blocks/7121/13)

##### `coalesce`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 8
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 中等（itertools）
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=coalesce)。
    - **作為 crate 使用？** [*是*](https://crates.io/crates/coalesce)，一個反向依賴。
    - **使用情況 (sourcegraph)：** **3+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+coalesce\s+=|(fn|impl|mod|struct|enum|union|trait)\s+coalesce)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `fuse`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 4
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 中等（libstd）
    - **在 std 中使用：** [*是*](https://doc.rust-lang.org/nightly/std/?search=fuse)，`Iterator::fuse`。
    - **作為 crate 使用？** [*是*](https://crates.io/crates/fuse)，8 個反向依賴（遞移閉包）。
    - **使用情況 (sourcegraph)：** **8+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+fuse\s+=|(fn|impl|mod|struct|enum|union|trait)\s+fuse)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `unite`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 5
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=unite)。
    - **作為 crate 使用？** [*否*](https://crates.io/crates/unite)。
    - **使用情況 (sourcegraph)：** **0+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+unite\s+=|(fn|impl|mod|struct|enum|union|trait)\s+unite)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `cohere`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 6
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=cohere)。
    - **作為 crate 使用？** [*否*](https://crates.io/crates/cohere)。
    - **使用情況 (sourcegraph)：** **0+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+cohere\s+=|(fn|impl|mod|struct|enum|union|trait)\s+cohere)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `consolidate`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 11
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=consolidate)。
    - **作為 crate 使用？** [*否*](https://crates.io/crates/consolidate)。
    - **使用情況 (sourcegraph)：** **0+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+consolidate\s+=|(fn|impl|mod|struct|enum|union|trait)\s+consolidate)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `unify`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 5
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=unify)。
    - **作為 crate 使用？** [*是*](https://crates.io/crates/unify)，無依賴
    - **使用情況 (sourcegraph)：** **1** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+take\s+=|(fn|impl|mod|struct|enum|union|trait)\s+take)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `combine`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 7
4. **與相關標準函式庫函式命名慣例的一致性：** 不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 中等
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=combine)。
    - **作為 crate 使用？** [*是*](https://crates.io/crates/combine)，17 個（直接依賴）
    - **使用情況 (sourcegraph)：** **6+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+combine\s+=|(fn|impl|mod|struct|enum|union|trait)\s+combine)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `resultof`

1. **對構造實際行為的忠實度：** 還算良好
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 8
4. **與相關標準函式庫函式命名慣例的一致性：** 非常不一致（非動詞）
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：** 非常低
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=resultof)。
    - **作為 crate 使用？** [*否*](https://crates.io/crates/resultof)。
    - **使用情況 (sourcegraph)：** **0+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+resultof\s+=|(fn|impl|mod|struct|enum|union|trait)\s+resultof)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### `returned`

1. **對構造實際行為的忠實度：** 完全沒有。
2. **現有語言的先例：** 無
3. **簡潔性 / 長度：** 8
4. **與相關標準函式庫函式命名慣例的一致性：** 非常不一致
5. **與用於 `?` 之特徵命名的一致性：** 不一致
6. **破壞風險：**
    - **在 std 中使用：** [*否*](https://doc.rust-lang.org/nightly/std/?search=returned)。
    - **作為 crate 使用？** [*否*](https://crates.io/crates/returned)。
    - **使用情況 (sourcegraph)：** **0+** 個正規表達式：
    ```
    repogroup:crates case:yes max:400
    \b((let|const|type|)\s+returned\s+=|(fn|impl|mod|struct|enum|union|trait)\s+returned)\b
    ```
7. **與舊學習資料的一致性：** 未曾教授

##### 審查

在這些選項中，只有 `resultof` 在語義上似乎有所描述，且獲得一些支持。然而，它有三個主要缺點：

+ 長度：與 `try` 相比，它多了 5 個字元（請參閱 `fallible` 的論述）。

+ 並非一個單詞：`resultof` 實際上是 `result` 和 `of` 的連接。這在 Rust 中感覺並不自然，因為我們習慣使用 `_` 分隔符。此外，目前使用中沒有任何關鍵字是兩個詞的連接。

+ 以 `Result<T, E>` 為中心：`resultof` 與 `Result<T, E>` 的關聯過於緊密，對 `Option<T>` 或其他實作 `Try` 的型別不夠適用。

## 先前技術
[prior-art]: #prior-art

以下列出的所有語言都有 `try { .. } <handler_kw> { .. }` 概念（不考慮佈局語法 / 大括號），其中 `<handler_kw>` 是以下之一：`catch`、`with`、`except`、`trap`、`rescue`。

總計這 29 種語言，根據 [TIOBE 指數](https://www.tiobe.com/tiobe-index/)，它們佔有龐大約 80% 的主導地位，[PYPL 指數](http://pypl.github.io/PYPL.html)中也大致相同。

+ [C++](http://en.cppreference.com/w/cpp/language/try_catch)
+ [D](https://tour.dlang.org/tour/en/basics/exceptions)
+ [C#](https://docs.microsoft.com/en-us/dotnet/csharp/language-reference/keywords/try-catch)
+ [Java](https://docs.oracle.com/javase/tutorial/essential/exceptions/try.html)
+ [Scala](https://stackoverflow.com/questions/18685573/try-catch-finally-return-value)
+ [Kotlin](https://kotlinlang.org/docs/reference/exceptions.html)
+ [JavaScript](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/try...catch)
+ [TypeScript](https://www.typescriptlang.org/docs/handbook/release-notes/typescript-2-5.html)
+ [ActionScript](https://help.adobe.com/en_US/ActionScript/3.0_ProgrammingAS3/WS5b3ccc516d4fbf351e63e3d118a9b90204-7ed1.html#WS5b3ccc516d4fbf351e63e3d118a9b90204-7ec5)
+ [Dart](https://www.dartlang.org/resources/dart-tips/dart-tips-ep-9)
+ [Python](https://docs.python.org/3/tutorial/errors.html)
+ [PHP](http://php.net/manual/en/language.exceptions.php)
+ [Matlab](https://se.mathworks.com/help/matlab/ref/try.html)
+ [Visual Basic](https://docs.microsoft.com/en-us/dotnet/visual-basic/language-reference/statements/try-catch-finally-statement)
+ [OCaml](https://ocaml.org/learn/tutorials/error_handling.html)
+ [F#](https://docs.microsoft.com/en-us/dotnet/fsharp/language-reference/exception-handling/the-try-with-expression)
+ [Objective C](https://developer.apple.com/library/content/documentation/Cocoa/Conceptual/ProgrammingWithObjectiveC/ErrorHandling/ErrorHandling.html#//apple_ref/doc/uid/TP40011210-CH9-SW3)
+ [Swift](https://developer.apple.com/library/content/documentation/Swift/Conceptual/Swift_Programming_Language/ErrorHandling.html)
+ [Delphi](https://stackoverflow.com/questions/6601147/how-to-correctly-write-try-finally-except-statements)
+ [Julia](https://docs.julialang.org/en/stable/manual/control-flow/#The-try/catch-statement-1)
+ [Elixir](https://elixir-lang.org/getting-started/try-catch-and-rescue.html)
+ [Erlang](http://erlang.org/doc/reference_manual/expressions.html#try)
+ [Clojure](https://clojuredocs.org/clojure.core/try)
+ [R](https://www.rdocumentation.org/packages/base/versions/3.0.3/topics/conditions)，略有語法差異。
+ [Powershell](https://docs.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_try_catch_finally?view=powershell-6)
+ [Tcl](http://wiki.tcl.tk/8293)
+ [Apex](https://developer.salesforce.com/page/An_Introduction_to_Exception_Handling)
+ [RPG](http://devnet.asna.com/documentation/Help102/AVR/_HTML/TRYCATCHFINALLY.htm)
+ [ABAP](https://help.sap.com/doc/abapdocu_751_index_htm/7.51/en-US/abaptry.htm)

`catch { .. }` 這種語法形式似乎相當罕見，與 `trap`、`rescue`、`except` 一起，只用於處理器。然而，我們希望引入的 `<kw> { .. }` 運算式並非處理器，而是我們希望進行 `try` 的運算式主體。

然而，有少數語言將 `catch { .. }` 用於可能失敗的部分，而非處理器，這些語言是：
+ [Erlang](http://erlang.org/doc/reference_manual/expressions.html#catch)
+ [Tcl](https://www.tcl.tk/man/tcl/TclCmd/catch.htm)

然而，這些語言的合計普及度，相較於 `try { .. }` 的普及度，並不顯著。

## 未解決的問題
[unresolved]: #unresolved-questions

目前尚無。
