> 本文為 [RFC 0550](https://rust-lang.github.io/rfcs/0550-macro-future-proofing.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-12-21
- RFC PR：[550](https://github.com/rust-lang/rfcs/pull/550)
- Rust Issues：
  - [20563](https://github.com/rust-lang/rust/pull/20563)
  - [31135](https://github.com/rust-lang/rust/issues/31135)

## 摘要

透過要求配對器中非終結符後面必須跟隨特定的定界符，來為 MBE 的輸入形式進行前瞻性防護（future-proof）。未來如有需要，可以向後相容地放寬這些限制。

## 關鍵術語

- `macro`（巨集）：在原始碼中任何可以 `foo!(...)` 形式呼叫的東西。
- `MBE`：macro-by-example，透過 `macro_rules!` 定義的巨集。
- `matcher`（配對器）：`macro_rules!` 呼叫中規則的左側，或其子部分。
- `macro parser`（巨集語法剖析器）：Rust 語法剖析器中負責使用由所有配對器衍生出的文法來解析輸入的部分。
- `fragment`（片段）：給定配對器將接受（或「配對」）的 Rust 語法類別。
- `repetition`（重複）：遵循規律重複模式的片段。
- `NT`：非終結符（non-terminal），可以出現在配對器中的各種「元變數」或重複配對器，在 MBE 語法中以前導的 `$` 字元指定。
- `simple NT`（簡單 NT）：「元變數」非終結符（下文進一步討論）。
- `complex NT`（複雜 NT）：重複配對的非終結符，透過 Kleene 閉包運算子（`*`、`+`）指定。
- `token`（標記）：配對器的原子元素；即識別符、運算子、開/閉定界符，*以及*簡單 NT。
- `token tree`（標記樹）：由標記（葉節點）、複雜 NT 和有限的標記樹序列所形成的樹結構。
- `delimiter token`（定界標記）：用於分隔一個片段的結尾和下一個片段的開頭的標記。
- `separator token`（分隔標記）：複雜 NT 中的可選定界標記，用於分隔配對重複中的每對元素。
- `separated complex NT`（帶分隔的複雜 NT）：擁有自己分隔標記的複雜 NT。
- `delimited sequence`（定界序列）：在序列的開頭和結尾具有適當的開定界符和閉定界符的標記樹序列。
- `empty fragment`（空片段）：分隔標記的不可見 Rust 語法類別，即空白字元，或（在某些詞法語境中）空標記序列。
- `fragment specifier`（片段指定符）：簡單 NT 中指定該 NT 接受哪種片段的識別符。
- `language`（語言）：上下文無關語言。

範例：

```rust
macro_rules! i_am_an_mbe {
    (start $foo:expr $($i:ident),* end) => ($foo)
}
```

`(start $foo:expr $($i:ident),* end)` 是一個配對器。整個配對器是一個定界序列（開定界符和閉定界符分別為 `(` 和 `)`），而 `$foo` 和 `$i` 是簡單 NT，其片段指定符分別為 `expr` 和 `ident`。

`$(i:ident),*` *也*是一個 NT；它是一個配對以逗號分隔的識別符重複的複雜 NT。`,` 是這個複雜 NT 的分隔標記；它出現在配對片段的每對元素之間（如果有的話）。

另一個複雜 NT 的範例是 `$(hi $e:expr ;)+`，它配對任何形如 `hi <expr>; hi <expr>; ...` 的片段，其中 `hi <expr>;` 至少出現一次。注意這個複雜 NT 沒有專用的分隔標記。

（注意 Rust 的語法剖析器確保定界序列總是具有正確的標記樹結構巢狀和正確的開閉定界符配對。）

## 動機

在目前的 Rust（版本 0.12；即 1.0 之前），`macro_rules!` 語法剖析器對配對器中接受的內容非常寬鬆。這可能導致問題，因為有可能撰寫出對應於歧義文法的 MBE。當 MBE 被呼叫時，如果巨集語法剖析器在解析過程中遇到歧義，它會以「局部歧義」（local ambiguity）錯誤退出。以下是一個範例：

```rust
macro_rules! foo {
    ($($foo:expr)* $bar:block) => (/*...*/)
};
```

嘗試呼叫這個 MBE 永遠不會成功，因為巨集語法剖析器在面對歧義時總是會發出歧義錯誤而非做出選擇。具體來說，它需要決定何時停止接受 `foo` 的表達式並開始尋找 `bar` 的區塊（注意區塊是合法的表達式）。這類情況是巨集系統固有的。另一方面，也可能撰寫出原本無歧義的配對器，但因為各種片段的語法變更而變得有歧義。以下是一個具體範例：

```rust
macro_rules! bar {
    ($in:ty ( $($arg:ident)*, ) -> $out:ty;) => (/*...*/)
};
```

當型別語法擴展到包含 unboxed closure traits 時，像 `FnMut(i8, u8) -> i8;` 這樣的輸入變得有歧義了。本提案的目標是透過要求 NT 後面跟隨特定的「定界標記」來防止未來出現這類情況。在未來擴展 Rust 的語法時，只需要考慮與這些定界符集合的組合是否會產生歧義，而不必考慮任何可能的任意配對器。

----

另一個激發限定「定界標記」集合的潛在語言擴展範例是（[已延後][Postponed 961]的）[RFC 352][]，「允許迴圈回傳 `()` 以外的值」，其中 `break` 表達式現在將接受一個可選的輸入表達式：`break <expr>`。

 * 這個提議的語言擴展，結合 `break` 和 `{ <stmt> ... <expr>? }` 是 Rust 表達式的事實，意味著 `{` 不應該在 `expr` 片段指定符的後續集合中。

 * 因此在一個稍微更理想的世界中，以下程式不應被接受，因為如果我們接受 RFC 352，巨集的解讀可能會改變：

   ```rust
   macro_rules! foo {
       ($e:expr { stuff }) => { println!("{:?}", $e) }
   }

   fn main() {
       loop { foo!(break { stuff }); }
   }
   ```

   （在我們不太理想的世界中，這個程式在 Rust 1.0 到至少 1.4 版本中是合法的）

[RFC 352]: https://github.com/rust-lang/rfcs/pull/352

[Postponed 961]: https://github.com/rust-lang/rfcs/issues/961

## 詳細設計

我們傾向於使用變數「M」代表一個配對器，變數「t」和「u」代表任意單個標記，變數「tt」和「uu」代表任意標記樹。（使用「tt」確實存在與其作為片段指定符的額外角色之間的潛在歧義；但從上下文可以清楚判斷指的是哪種解讀。）

「SEP」將涵蓋分隔標記，「OP」涵蓋 Kleene 運算子 `*` 和 `+`，「OPEN」/「CLOSE」涵蓋圍繞定界序列的配對標記對（例如 `[` 和 `]`）。

我們也使用希臘字母「α」「β」「γ」「δ」代表可能為空的標記樹序列。（然而，希臘字母「ε」（epsilon）在本文中有特殊角色，不代表標記樹序列。）

 * 這個希臘字母慣例通常僅在序列的存在是技術細節時使用；特別是，當我想要*強調*我們正在操作標記樹序列時，我會使用「tt ...」的記法來表示序列，而非使用希臘字母。

注意配對器僅僅是一個標記樹。如上所述的「簡單 NT」是一個元變數 NT；因此它是非重複的。例如，`$foo:ty` 是一個簡單 NT，但 `$($foo:ty)+` 是一個複雜 NT。

也請注意，在本 RFC 的語境中，「標記」一詞通常*包含*簡單 NT。

最後，讀者需要記住的是，根據本 RFC 的定義，沒有簡單 NT 配對空片段，同樣也沒有標記配對 Rust 語法的空片段。（因此，*唯一*能配對空片段的 NT 是複雜 NT。）

### 配對器不變式

本 RFC 為合法的配對器建立了以下兩部分不變式：

 1. 對於配對器 `M` 中任何兩個連續的標記樹序列（即 `M = ... tt uu ...`），我們必須滿足
    FOLLOW(`... tt`) ⊇ FIRST(`uu ...`)

 2. 對於配對器中任何帶分隔的複雜 NT，`M = ... $(tt ...) SEP OP ...`，
    我們必須滿足
    `SEP` ∈ FOLLOW(`tt ...`)。

第一部分表示，在配對器之後實際出現的任何標記都必須在預定的後續集合中。這確保了合法的巨集定義在新的語法形式加入語言時，仍然會對 `... tt` 的結束位置和 `uu ...` 的開始位置做出相同的判定。

第二部分表示，帶分隔的複雜 NT 必須使用屬於其內部內容預定後續集合的分隔標記。這確保了合法的巨集定義在新的語法形式加入語言時，仍然會將輸入片段解析為相同的 `tt ...` 定界序列。

（當然，這是假設所有此類變更都按照下面 FOLLOW 的定義進行適當限制。）

上述不變式只有在知道 FIRST 和 FOLLOW 代表什麼時才有形式意義。我們在以下章節中說明這一點。

### FIRST 和 FOLLOW，非正式描述

FIRST 和 FOLLOW 定義如下。

給定的配對器 M 映射到三個集合：FIRST(M)、LAST(M) 和 FOLLOW(M)。

這三個集合中的每一個都由標記組成。FIRST(M) 和 LAST(M) 還可以包含一個特殊的非標記元素 ε（「epsilon」），表示 M 可以配對空片段。（但 FOLLOW(M) 總是純粹的標記集合。）

非正式地：

 * FIRST(M)：收集在將片段配對到 M 時可能首先使用的標記。

 * LAST(M)：收集在將片段配對到 M 時可能最後使用的標記。

 * FOLLOW(M)：允許緊跟在 M 配對的某個片段之後的標記集合。

   換句話說：t ∈ FOLLOW(M) 若且唯若存在（可能為空的）標記序列 α、β、γ、δ 使得：
   * M 配對 β，
   * t 配對 γ，且
   * 串接 α β γ δ 是一個可解析的 Rust 程式。

我們使用簡寫 ANYTOKEN 表示所有標記的集合（包含簡單 NT）。

 * （例如，如果任何標記都可以合法地出現在配對器 M 之後，則 FOLLOW(M) = ANYTOKEN。）

（為了檢驗對上述非正式描述的理解，讀者此時可能想先跳到 [FIRST/LAST 範例][examples-of-first-and-last]，再閱讀其正式定義。）

### FIRST、LAST

以下是 FIRST 和 LAST 的正式歸納定義。

「A ∪ B」表示集合聯集，「A ∩ B」表示集合交集，「A \ B」表示集合差（即 A 中所有不在 B 中的元素）。

FIRST(M)，透過對序列 M 及其第一個標記樹（如果有的話）的結構進行分情況分析來定義：

  * 如果 M 是空序列，則 FIRST(M) = { ε }，

  * 如果 M 以標記 t 開頭，則 FIRST(M) = { t }，

    （注意：這涵蓋了 M 以定界標記樹序列開頭的情況，`M = OPEN tt ... CLOSE ...`，此時 `t = OPEN`，因此 FIRST(M) = { `OPEN` }。）

    （注意：這關鍵地依賴於沒有簡單 NT 配對空片段的性質。）

  * 否則，M 是以複雜 NT 開頭的標記樹序列：
    `M = $( tt ... ) OP α`，或 `M = $( tt ... ) SEP OP α`，
    （其中 `α` 是配對器其餘部分的（可能為空的）標記樹序列）。

    * 令 sep_set = { SEP }（如果 SEP 存在）；否則 sep_set = {}。

    * 如果 ε ∈ FIRST(`tt ...`)，則 FIRST(M) = (FIRST(`tt ...`) \ { ε }) ∪ sep_set ∪ FIRST(`α`)

    * 否則如果 OP = `*`，則 FIRST(M) = FIRST(`tt ...`) ∪ FIRST(`α`)

    * 否則（OP = `+`），FIRST(M) = FIRST(`tt ...`)

注意：上面的 ε 情況，

> FIRST(M) = (FIRST(`tt ...`) \ { ε }) ∪ sep_set ∪ FIRST(`α`)

看起來可能很複雜，所以讓我們花點時間來分解它。在 ε 情況下，序列 `tt ...` 可能為空。因此我們的第一個標記可能是 `SEP` 本身（如果存在的話），或者可能是 `α` 的第一個標記；這就是結果包含「sep_set ∪ FIRST(`α`)」的原因。也請注意，如果 `α` 本身可以配對空片段，那麼 FIRST(`α`) 將確保 ε 被包含在我們的結果中，反之，如果 `α` 不能配對空片段，那麼我們必須*確保* ε *不*被包含在我們的結果中；這兩個事實合在一起就是為什麼我們可以且應該無條件地從 FIRST(`tt ...`) 中移除 ε。

----

LAST(M)，透過對 M 本身（一個標記樹序列）進行分情況分析來定義：

  * 如果 M 是空序列，則 LAST(M) = { ε }

  * 如果 M 是單一標記 t，則 LAST(M) = { t }

  * 如果 M 是重複零次或多次的單一複雜 NT，
    `M = $( tt ... ) *`，或 `M = $( tt ... ) SEP *`

    * 令 sep_set = { SEP }（如果 SEP 存在）；否則 sep_set = {}。

    * 如果 ε ∈ LAST(`tt ...`)，則 LAST(M) = LAST(`tt ...`) ∪ sep_set

    * 否則，序列 `tt ...` 必須非空；LAST(M) = LAST(`tt ...`) ∪ { ε }

  * 如果 M 是重複一次或多次的單一複雜 NT，
     `M = $( tt ... ) +`，或 `M = $( tt ... ) SEP +`

    * 令 sep_set = { SEP }（如果 SEP 存在）；否則 sep_set = {}。

    * 如果 ε ∈ LAST(`tt ...`)，則 LAST(M) = LAST(`tt ...`) ∪ sep_set

    * 否則，序列 `tt ...` 必須非空；LAST(M) = LAST(`tt ...`)

  * 如果 M 是定界標記樹序列 `OPEN tt ... CLOSE`，則 LAST(M) = { `CLOSE` }

  * 如果 M 是非空的標記樹序列 `tt uu ...`，

    * 如果 ε ∈ LAST(`uu ...`)，則 LAST(M) = LAST(`tt`) ∪ (LAST(`uu ...`) \ { ε })。

    * 否則，序列 `uu ...` 必須非空；則 LAST(M) = LAST(`uu ...`)

注意：SEP 的存在與否*確實*與上述定義相關，但僅在複雜 NT 的內部可以為空（即 ε ∈ FIRST(interior)）的情況下才相關。（我在第一輪原型實作中忽略了這個事實。）

注意：上述 LAST 的定義假設我們保留既有的規則，即複雜 NT 中的分隔標記*僅僅*用於分隔元素；也就是說，這類 NT 不配對*以*分隔標記*結尾*的片段。如果我們未來選擇取消這個限制，上述定義將需要相應修訂。

### FIRST 和 LAST 的範例
[examples-of-first-and-last]: #first-和-last-的範例

以下是 FIRST 和 LAST 的一些範例。
（特別注意特殊的 ε 元素如何基於輸入各部分之間的交互而被引入和消除。）

我們的第一個範例以樹狀結構呈現，以詳細說明配對器分析如何組合。（一些較簡單的子樹已被省略。）

    INPUT:  $(  $d:ident   $e:expr   );*    $( $( h )* );*    $( f ; )+   g
                ~~~~~~~~   ~~~~~~~                ~
                    |         |                   |
    FIRST:   { $d:ident }  { $e:expr }          { h }


    INPUT:  $(  $d:ident   $e:expr   );*    $( $( h )* );*    $( f ; )+
                ~~~~~~~~~~~~~~~~~~             ~~~~~~~           ~~~
                           |                      |               |
    FIRST:          { $d:ident }               { h, ε }         { f }

    INPUT:  $(  $d:ident   $e:expr   );*    $( $( h )* );*    $( f ; )+   g
            ~~~~~~~~~~~~~~~~~~~~~~~~~~~~    ~~~~~~~~~~~~~~    ~~~~~~~~~   ~
                           |                       |              |       |
    FIRST:        { $d:ident, ε }            {  h, ε, ;  }      { f }   { g }


    INPUT:  $(  $d:ident   $e:expr   );*    $( $( h )* );*    $( f ; )+   g
            ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~
                                            |
    FIRST:                       { $d:ident, h, ;,  f }

因此：

 * FIRST(`$($d:ident $e:expr );* $( $(h)* );* $( f ;)+ g`) = { `$d:ident`, `h`, `;`, `f` }

但請注意：

 * FIRST(`$($d:ident $e:expr );* $( $(h)* );* $($( f ;)+ g)*`) = { `$d:ident`, `h`, `;`, `f`, ε }

以下是類似的範例，但針對 LAST。

 * LAST(`$d:ident $e:expr`) = { `$e:expr` }
 * LAST(`$( $d:ident $e:expr );*`) = { `$e:expr`, ε }
 * LAST(`$( $d:ident $e:expr );* $(h)*`) = { `$e:expr`, ε, `h` }
 * LAST(`$( $d:ident $e:expr );* $(h)* $( f ;)+`) = { `;` }
 * LAST(`$( $d:ident $e:expr );* $(h)* $( f ;)+ g`) = { `g` }

 再次，改變配對器的結尾部分會顯著改變其 last 集合：

 * LAST(`$( $d:ident $e:expr );* $(h)* $($( f ;)+ g)*`) = { `$e:expr`, ε, `h`, `g` }

### FOLLOW(M)

最後，`FOLLOW(M)` 的定義建立在更基本的函式之上。

我們首先假設一個基本映射，`FOLLOW(NT)`（定義在[下方][follow-nt]），從簡單 NT 到該 NT 片段指定符所允許的標記集合。

其次，我們將 FOLLOW 推廣到標記：如果 t 是（簡單的）NT，則 FOLLOW(t) = FOLLOW(NT)。否則，t 必定是某個其他（非 NT）標記；在此情況下 FOLLOW(t) = ANYTOKEN。

最後，我們透過組合上述基本函式將 FOLLOW 推廣到任意配對器：

```
FOLLOW(M) = FOLLOW(t1) ∩ FOLLOW(t2) ∩ ... ∩ FOLLOW(tN)
            where { t1, t2, ..., tN } = (LAST(M) \ { ε })
```

FOLLOW 的範例（以集合等式關係表示，以避免在這些範例中納入 FOLLOW(NT) 的細節）：

 * FOLLOW(`$( $d:ident $e:expr )*`) = FOLLOW(`$e:expr`)
 * FOLLOW(`$( $d:ident $e:expr )* $(;)*`) = FOLLOW(`$e:expr`) ∩ ANYTOKEN = FOLLOW(`$e:expr`)
 * FOLLOW(`$( $d:ident $e:expr )* $(;)* $( f |)+`) = ANYTOKEN

### FOLLOW(NT)
[follow-nt]: #follownt

以下是 FOLLOW(NT) 的定義，它根據 NT 的片段指定符將每個簡單 NT 映射到允許跟隨其後的標記集合。

目前合法的片段指定符為：`item`、`block`、`stmt`、`pat`、`expr`、`ty`、`ident`、`path`、`meta` 和 `tt`。

- `FOLLOW(pat)` = `{FatArrow, Comma, Eq, Or, Ident(if), Ident(in)}`
- `FOLLOW(expr)` = `{FatArrow, Comma, Semicolon}`
- `FOLLOW(ty)` = `{OpenDelim(Brace), Comma, FatArrow, Colon, Eq, Gt, Semi, Or, Ident(as), Ident(where), OpenDelim(Bracket), Nonterminal(Block)}`
- `FOLLOW(stmt)` = `FOLLOW(expr)`
- `FOLLOW(path)` = `FOLLOW(ty)`
- `FOLLOW(block)` = 任何標記
- `FOLLOW(ident)` = 任何標記
- `FOLLOW(tt)` = 任何標記
- `FOLLOW(item)` = 任何標記
- `FOLLOW(meta)` = 任何標記

（注意關閉定界符在任何 NT 之後都是合法的。）

### 合法與不合法配對器的範例

有了上述規範，我們可以論證為什麼特定的配對器是合法的而其他的不是。

 * `($ty:ty < foo ,)`：不合法，因為 FIRST(`< foo ,`) = { `<` } ⊈ FOLLOW(`ty`)

 * `($ty:ty , foo <)`：合法，因為 FIRST(`, foo <`) = { `,` } ⊆ FOLLOW(`ty`)。

 * `($pa:pat $pb:pat $ty:ty ,)`：不合法，因為 FIRST(`$pb:pat $ty:ty ,`) = { `$pb:pat` } ⊈ FOLLOW(`pat`)，而且 FIRST(`$ty:ty ,`) = { `$ty:ty` } ⊈ FOLLOW(`pat`)。

 * `( $($a:tt $b:tt)* ; )`：合法，因為 FIRST(`$b:tt`) = { `$b:tt` } ⊆ FOLLOW(`tt`) = ANYTOKEN，FIRST(`;`) = { `;` } 亦同。

 * `( $($t:tt),* , $(t:tt),* )`：合法（但任何實際嘗試使用此巨集都會在展開期間發出局部歧義錯誤）。

 * `($ty:ty $(; not sep)* -)`：不合法，因為 FIRST(`$(; not sep)* -`) = { `;`, `-` } 不在 FOLLOW(`ty`) 中。

 * `($($ty:ty)-+)`：不合法，因為分隔符 `-` 不在 FOLLOW(`ty`) 中。


## 缺點

這確實限制了 MBE 的輸入，但定界符的選擇提供了合理的自由度，且未來可以擴展。

## 替代方案

1. 固定片段可以解析的語法。這會造成一種情況，即未來的 MBE 可能無法接受某些輸入，因為輸入使用了比 1.0 時固定的片段更新的功能。例如，在上面的 `bar` MBE 中，如果 `ty` 片段在 unboxed closure 語法糖引入之前就被固定了，該 MBE 將無法接受這種型別。雖然這種方法可行，但當使用者無法將某些完全合法的 Rust 程式碼放入 MBE 的輸入時，會對未來的 MBE 使用者造成不必要的困惑。版本化的片段可以避免這個問題，但僅適用於新程式碼。
2. 保持 `macro_rules!` 不穩定。鑒於 `macro_rules!` 提供的強大語法抽象能力，如果它在 Rust 的正式版本中無法使用將是很可惜的。如果 `macro_rules!` 要被穩定化，同樣的問題也會出現。
3. 什麼都不做。這非常危險，有可能因為害怕意外破壞巨集而實質上凍結 Rust 的語法。

## 編輯歷史

- 由 https://github.com/rust-lang/rfcs/pull/1209 更新，將分號加入型別的後續集合。

- 由 https://github.com/rust-lang/rfcs/pull/1384 更新：
  * 將詳細設計替換為以規範為導向的呈現方式，而非以實作為導向的演算法。
  * 修正了規範中的一些疏漏，這些疏漏導致像 `$e:expr { stuff }` 這樣的配對器被接受（它配對如 `break { stuff }` 的片段，顯著限制了未來的語言擴展）。
  * 擴展了 `ty` 的後續集合以包含 `OpenDelim(Brace), Ident(where), Or`（因為 Rust 的文法已經要求 `|foo:TY| {}`、`fn foo() -> TY {}` 和 `fn foo() -> TY where {}` 都能運作）。
  * 擴展了 `pat` 的後續集合以包含 `Or`（因為 Rust 的文法已經要求 `match (true,false) { PAT | PAT => {} }` 和 `|PAT| {}` 都能運作）；另見 [RFC issue 1336][]。也將 `If` 和 `In` 加入 `pat` 的後續集合（使規範與舊的實作一致）。

[RFC issue 1336]: https://github.com/rust-lang/rfcs/issues/1336

- 由 https://github.com/rust-lang/rfcs/pull/1462 更新，將開方括號加入型別的後續集合。

- 由 https://github.com/rust-lang/rfcs/pull/1494 更新，調整型別的後續集合以包含 block 非終結符。

## 附錄

### 附錄 A：辨識合法配對器的演算法

上述詳細設計僅旨在提供合法配對器的*規範*（透過定義 FIRST、LAST 和 FOLLOW，並指定所有合法配對器的 FIRST 和 FOLLOW 之間的不變式關係）。

上述規範可以高效地實作；我們在此提供一個辨識合法配對器的範例演算法。

 * 這不是唯一可能的演算法；例如，可以透過相應地擴充下面的 `FirstSet` 來預計算一個將每個標記樹序列的每個後綴映射到其 FIRST 集合的表。

   或者可以在預計算期間儲存此類資訊的子集，例如僅儲存複雜 NT 的 FIRST 集合，然後使用該表來指導輸入的*正向掃描*。

   後者實際上就是我的原型實作所做的；我必須強調的一點是，此處的演算法並非強制性的。

 * 本 RFC 的意圖是，上述 FIRST 和 FOLLOW 的規範將優先於此演算法，如果發現兩者產生不一致的結果。

辨識合法配對器 `M` 的演算法名為 ValidMatcher。

要定義它，我們需要一個從 M 的子配對器到該子配對器的 FIRST 集合的映射；這由 `FirstSet` 處理。

#### 程序 FirstSet(M)

*輸入*：代表配對器的標記樹 `M`

*輸出*：`FIRST(M)`

```
Let M = tts[1] tts[2] ... tts[n].
Let curr_first = { ε }.

For i in n down to 1 (inclusive):
  Let tt = tts[i].

  1. If tt is a token, curr_first := { tt }

  2. Else if tt is a delimited sequence `OPEN uu ... ClOSE`,
     curr_first := { OPEN }

  3. Else tt is a complex NT `$(uu ...) SEP OP`

     Let inner_first = FirstSet(`uu ...`) i.e. recursive call

     if OP == `*` or ε ∈ inner_first then
         curr_first := curr_first ∪ inner_first
     else
         curr_first := inner_first

return curr_first
```

（注意：如果我們在此程序中預計算完整的表，我們將需要在 for 迴圈的步驟 2 中對 (uu ...) 進行遞迴呼叫。）

#### 謂詞 ValidMatcher(M)

為了簡化規範，我們在此處的呈現中假設所有簡單 NT 都具有合法的片段指定符（即在上述 FOLLOW(NT) 表中有對應條目的）。

此演算法透過在配對器 M = α β 上正向掃描來運作（其中 α 是我們已掃描的前綴，β 是尚待掃描的後綴）。我們在掃描過程中維護 LAST(α)，並使用它來計算 FOLLOW(α) 並與 FIRST(β) 進行比較。

*輸入*：一個標記樹 `M`，以及可能跟隨其後的標記集合 `F`。

*輸出*：LAST(M)（且在 M 無效時發出失敗信號）

```
Let last_of_prefix = { ε }

Let M = tts[1] tts[2] ... tts[n].

For i in 1 up to n (inclusive):
  // For reference:
  // α = tts[1] .. tts[i]
  // β = tts[i+1] .. tts[n]
  // γ is some outer token sequence; the input F represents FIRST(γ)

  1. Let tt = tts[i].

  2. Let first_of_suffix; // aka FIRST(β γ)

  3. let S = FirstSet(tts[i+1] .. tts[n]);

  4. if ε ∈ S then
     // (include the follow information if necessary)

     first_of_suffix := S ∪ F

  5. else

     first_of_suffix := S

  6. Update last_of_prefix via case analysis on tt:

     a. If tt is a token:
        last_of_prefix := { tt }

     b. Else if tt is a delimited sequence `OPEN uu ... CLOSE`:

        i.  run ValidMatcher( M = `uu ...`, F = { `CLOSE` })

       ii. last_of_prefix := { `CLOSE` }

     c. Else, tt must be a complex NT,
        in other words, `NT = $( uu .. ) SEP OP` or `NT = $( uu .. ) OP`:

        i. If SEP present,
          let sublast = ValidMatcher( M = `uu ...`, F = first_of_suffix ∪ { `SEP` })

       ii. else:
          let sublast = ValidMatcher( M = `uu ...`, F = first_of_suffix)

      iii. If ε in sublast then:
           last_of_prefix := last_of_prefix ∪ (sublast \ ε)

       iv. Else:
           last_of_prefix := sublast

  7. At this point, last_of_prefix == LAST(α) and first_of_suffix == FIRST(β γ).

     For each simple NT token t in last_of_prefix:

     a. If first_of_suffix ⊆ FOLLOW(t), then we are okay so far. </li>

     b. Otherwise, we have found a token t whose follow set is not compatible
        with the FIRST(β γ), and must signal failure.

// After running the above for loop on all of `M`, last_of_prefix == LAST(M)

Return last_of_prefix
```

此演算法應在每個 `macro_rules!` 呼叫中的每個配對器上執行，其中 `F` = { `EOF` }。如果它拒絕了一個配對器，應發出錯誤並且編譯不應完成。
