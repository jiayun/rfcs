> 本文為 [RFC 1228](https://rust-lang.github.io/rfcs/1228-placement-left-arrow.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: place_left_arrow_syntax
- Start Date: 2015-07-28
- RFC PR: [rust-lang/rfcs#1228](https://github.com/rust-lang/rfcs/pull/1228)
- Rust Issue: [rust-lang/rust#27779](https://github.com/rust-lang/rust/issues/27779)

## 本 RFC 已獲批准，但後來**撤回**

詳情請見[摘要評論]。

[摘要評論]: https://github.com/rust-lang/rust/issues/27779#issuecomment-378416911

## 摘要

與其試圖找出一個巧妙的語法來利用 `in` 關鍵字實作置放式建立（placement-new），不如改用語法 `PLACE_EXPR <- VALUE_EXPR`。

這利用了 `<-` 因歷史意外而被保留為 token 的事實（這次意外難得地對我們有利）。

## 動機

一句話：語法 `a <- b` 簡短、可無歧義地解析，且已與賦值（assignment）有強烈的語意聯繫。

進一步說明（本質上是歷史背景）：

關於置放式建立應使用何種語法，存在大量爭論。我們最初使用 `box (PLACE_EXPR) VALUE_EXPR`，後來轉向利用 `in` 關鍵字取代 `box`，得出 `in (PLACE_EXPR) VALUE_EXPR`。

許多人不喜歡 `in (PLACE_EXPR) VALUE_EXPR` 語法（見 [RFC 809] 的討論）。

[RFC 809]: https://github.com/rust-lang/rfcs/pull/809

為回應那次討論（也出於個人偏好），我提出了替代語法 `in PLACE_EXPR { BLOCK_EXPR }`，這也是 [RFC 809] 合併後所採用的語法。

然而值得注意的是，這個替代語法實際上未能解決許多反對意見（其中部分意見也適用於原始的 `in (PLACE_EXPR) VALUE_EXPR` 語法）：

 * [kennytm](https://github.com/rust-lang/rfcs/pull/809#issuecomment-73071324)

   > While in (place) value is syntactically unambiguous, it looks
   > completely unnatural as a statement alone, mainly because there
   > are no verbs in the correct place, and also using in alone is
   > usually associated with iteration (for x in y) and member
   > testing (elem in set).

 * [petrochenkov](https://github.com/rust-lang/rfcs/pull/809#issuecomment-73142168)

   > As C++11 experience has shown, when it's available, it will
   > become the default method of inserting elements in containers,
   > since it's never performing worse than "normal insertion" and
   > is often better. So it should really have as short and
   > convenient syntax as possible.

 * [p1start](https://github.com/rust-lang/rfcs/pull/809#issuecomment-73837430)

   > I'm not a fan of `in <place> { <stmts> }`, simply because the
   > requirement of a block suggests that it's some kind of control
   > flow structure, or that all the statements inside will be
   > somehow run 'in' the given `<place>` (or perhaps, as @m13253
   > seems to have interpreted it, for all box expressions to go
   > into the given place). It would be our first syntactical
   > construct which is basically just an operator that has to
   > have a block operand.

我相信 `PLACE_EXPR <- VALUE_EXPR` 語法解決了上述所有顧慮。

因此，像是配置到 arena 中這類情況（需要接收 arena 本身和一個值運算式作為輸入，並回傳配置於 arena 中的項目的參照或控制代碼——即*不能*回傳 unit），看起來會像這樣：

```rust
let ref_1 = arena <- value_expression;
let ref_2 = arena <- value_expression;
```

與之相對，在 [RFC 809] 下的寫法如下：

```rust
let ref_1 = in arena { value_expression };
let ref_2 = in arena { value_expression };
```

## 詳細設計

擴展解析器以解析 `EXPR <- EXPR`。左箭頭運算子是右結合的，其優先權高於賦值和二元運算賦值（binop-assignment），但低於其他二元運算子。

`EXPR <- EXPR` 被解析成一種 AST 形式，其去語法糖（desugar）的方式與 `in EXPR { BLOCK }` 或 `box (EXPR) EXPR` 大致相同（見 [PR 27215]）。

因此，`PLACE_EXPR <- VALUE_EXPR` 的靜態與動態語意*等同於* `box (PLACE_EXPR) VALUE_EXPR`。即，它仍然是一種運算式形式，其操作如下：
 1. 將 `PLACE_EXPR` 求值為一個置放位置（place）
 2. 將 `VALUE_EXPR` 直接求值到所建構的置放位置中
 3. 回傳最終完成的置放位置值

（更多細節請見 [RFC 809] 中記載的協定。）

[PR 27215]: https://github.com/rust-lang/rust/pull/27215

這個解析形式可以單獨設定功能閘（feature gate）（本 RFC 撰寫時假設會採用這個流程）。然而，由於置放式 `in` 是在近期才落地（[PR 27215]）且仍在功能閘控制下，我們也可以直接將這個變更併入現有的 `placement_in_syntax` 功能閘（儘管這樣做可能不直覺，因為關鍵字 `in` 已不再是語法形式的一部分）。

此功能已有原型實作，見 [place-left-syntax 分支]。

[place-left-syntax 分支]: https://github.com/rust-lang/rust/compare/rust-lang:master...pnkfelix:place-left-syntax

接下來，（在足夠的快照時間過後）移除以下語法：

 * `box (PLACE_EXPR) VALUE_EXPR`
 * `in PLACE_EXPR { VALUE_BLOCK }`

也就是說，`PLACE_EXPR <- VALUE_EXPR` 將成為表達置放式建立的「唯一正確方式」。

（請注意，對 `box VALUE_EXPR` 的支援將保留，事實上，`(box ())` 運算式將變得無歧義，因此我們可以使其合法。因為，你知道，那些 unit 的 box 有著非常重要的語法需要最佳化。）

最後，作為此過程的一部分，實際上修訂 [RFC 809] 本身的文字以使用 `a <- b` 語法，可能是個好主意。至少，許多人似乎將 RFC 作為參考來源，即使它們後來已過時。（不過，一個更簡單的選擇可能是，如果本 RFC 獲得接受，直接在 [RFC 809] 中加入對本 RFC 的前向參照。）

## 缺點

我所知道的唯一缺點是這則[來自 nikomataskis 的評論](https://github.com/rust-lang/rfcs/pull/809#issuecomment-73903777)：

> the intent is less clear than with a devoted keyword.

但請注意，這是針對假設性的 `=` 運算子多載而說的（至少這是我的理解）。

我認為使用 `<-` 運算子可以被視為足夠「專用」（即獨立的）的語法，足以平息上述顧慮。

## 替代方案

見 [RFC 809] 替代方案中的[不同表面語法]。

[不同表面語法]: https://github.com/pnkfelix/rfcs/blob/fsk-placement-box-rfc/text/0000-placement-box.md#same-semantics-but-different-surface-syntax

此外，如果我們想要清楚表明這不*只是*賦值，可以結合 `in` 和 `<-`，例如：

```rust
let ref_1 = in arena <- value_expression;
let ref_2 = in arena <- value_expression;
```

### 優先權

最後，此運算子的優先權可以定義為從低於賦值/二元運算賦值（一組具有最低優先權的右結合運算子）到語言中最高的任何值。最主要的選擇有：

1. 低於賦值：

    假設 `()` 永遠不會成為 `Placer`，這解決了一個常見的抱怨——`x = y <- z` 這樣的陳述式不清晰或不可讀，透過強制程式設計師撰寫 `x = (y <- z)` 才能讓程式碼通過型別檢查。然而，這會在 `let x =` 和 `x =` 的解析之間引入不一致：`let x = (y <- z)` 但 `(x = z) <- y`。

2. 與賦值和二元運算賦值相同：

    `x = y <- z = a <- b = c = d <- e <- f` 解析為
    `x = (y <- (z = (a <- (b = (c = (d <- (e <- f))))))))`。這是目前在編譯器中最容易實作的選項。

3. 高於賦值和二元運算賦值，但低於任何其他運算子：

    這是本 RFC 目前提出的方案。這允許涉及等號符號和 `<-` 的各種運算式被合理且一致地解析。例如，`x = y <- z += a <- b <- c` 將被解析為 `x = ((y <- z) += (a <- (b <- c)))`。

4. 高於任何運算子：

    這個選項不是特別有趣，但仍是一個選項。如果我們想要強制人們大多數時候將運算子兩側括在括號中，這個選項會很好用。這個選項會將 `x <- y <- z * a` 解析為 `(x <- (y <- z)) * a`。

## 未解決的問題

**`<-` 運算子的優先權應該是什麼？** 特別是，如 [這些][huon1][評論][huon2] 所論述，讓它與 `=` 具有相同的優先權可能有意義。這裡的最終答案可能取決於 `a <- b` 的結果是否常被組合使用以及如何組合，因此決定推遲最終決定，直到有更多實際使用案例為止。

[huon1]: https://github.com/rust-lang/rfcs/pull/1319#issuecomment-206627750
[huon2]: https://github.com/rust-lang/rfcs/pull/1319#issuecomment-207090495

## 變更日誌

**2016.04.22.** 由 [rust-lang/rfcs#1319](https://github.com/rust-lang/rfcs/pull/1319) 修訂，以調整優先權。
