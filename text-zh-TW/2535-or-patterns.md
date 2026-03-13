> 本文為 [RFC 2535](https://rust-lang.github.io/rfcs/2535-or-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `or_patterns`
- Start Date: 2018-08-29
- RFC PR: [rust-lang/rfcs#2535](https://github.com/rust-lang/rfcs/pull/2535)
- Rust Issue: [rust-lang/rust#54883](https://github.com/rust-lang/rust/issues/54883)

## Summary
[summary]: #summary

允許 `|` 任意巢狀於模式之中，使得 `Some(A(0) | B(1 | 2))` 成為合法的模式。

## Motivation
[motivation]: #motivation

本 RFC 所提議的內容在表達能力上並未新增任何東西。
相反地，其目的是讓我們已有的能力更易於使用。
例如，我們希望改善人體工學、可讀性以及心智模型。

### 不要重複自己

考慮一個如 (1) 的 match 分支範例：

```rust
Some(Enum::A) | Some(Enum::B) | Some(Enum::C) | Some(Enum::D) => ..
```

在這裡，我們重複了 `Some($pat)` 三次。

將 (1) 與使用本 RFC 後的寫法 (2) 比較：

```rust
Some(Enum::A | Enum::B | Enum::C | Enum::D) => ..
```

我們可以看到這明顯更短，而且需要額外付出的工作量會隨著我們提到的內部變體數量線性增長。
以這種方式巢狀模式的能力因此帶來了更好的撰寫人體工學。

### 心智模型

然而，我們都知道，程式碼被閱讀的次數遠多於被撰寫的次數。那麼我們是否在以可讀性換取更好的人體工學呢？我們認為並非如此。
相反地，本 RFC 旨在透過減少需要掃描的冗餘資訊量來改善程式碼的可讀性。

此外，我們旨在讓 Rust 更貼近*人類*的心智模型以及我們通常說話和溝通的方式。

想想看，如果你想問某人他的*車*是什麼*顏色*的，你會更傾向於問：

> 你的車是紅色、白色還是藍色？

還是你會改問：

> 你的車是紅色、你的車是白色，還是你的車是藍色？

[CNF]: https://en.wikipedia.org/wiki/Conjunctive_normal_form

[DNF]: https://en.wikipedia.org/wiki/Disjunctive_normal_form

在為本 RFC 進行研究時，詢問了許多人，他們都偏好第一種方式。這個使用者測試對程式設計師和非程式設計師都進行了，包括以下語言的使用者：英語、德語 (2)、瑞典語 (3)、法語 (2)、葡萄牙語 (1)、西班牙語 (2)、波斯語 (3)、芬蘭語 (1)、世界語 (1) 以及日語 (1)。

因此，我們推測人類在溝通時更常不展開，而是使用類似*合取正規形式* ([CNF]) 的方式。
這可能導致的一個常見後果是，理解以*析取正規形式* ([DNF]) 表述的片段 (1) 時，會先在腦中將其重構為 CNF，然後再理解模式的含義。

透過允許使用者以他們思考的方式來編碼邏輯，而不必經過更迂迴的途徑，我們可以改善程式碼的可理解性。

### 以一致性降低複雜度

程式語言積累複雜度的一個主要方式是不斷添加越來越多的規則，讓程式設計師必須記在腦中才能撰寫或理解程式做了什麼。這樣做的後果是，各種注意事項和邊緣情況往往使語言更難學習、理解和撰寫。為了避免這類注意事項，我們必須盡量讓語言保持一致，而不是讓它越來越不一致。
這是讓使用者獲得更多表達能力同時限制每個功能從我們複雜度預算中取用的成本的重要手段。

透過本 RFC，我們試圖透過擴展一個已經存在的、許多使用者已知的功能到另一個地方，來降低語言的複雜度。從某種意義上說，給使用者更多能力反而會使複雜度負成長。

[RFC 2175]: https://github.com/rust-lang/rfcs/pull/2175

具體來說，在此之前我們只允許在 `match` 的頂層以及[類似構造][RFC 2175]中使用 `pat | pat` 形式的模式，這是語言的特例處理，而現在我們在任何可以出現模式的地方都允許 `pat | pat`，從而簡化了語言的規則集。
事實上，已有使用者嘗試這樣做，預期它能正常運作，卻發現它並不支援。

此外，允許模式文法中出現 `pat | pat` 也讓巨集能夠產生如 `$p | $q` 的析取。

### 真實世界的使用案例

沒有具體使用案例的 RFC 是不完整的。雖然 `pat | pat` 能夠派上用場的情況不是特別多，但確實存在一些。讓我們來看幾個例子。

[precursor]: https://github.com/rust-lang/rfcs/blob/de235887a80555427314c7eb25c6214523d50cce/text/0000-pipe-in-patterns.md

1. 本 RFC 的[前身][precursor]中提到的一個範例是建立一個在 `chars_indices` 上迭代的狀態機：

   ```rust
   match iter.next() {
       Some(_, ' ' | '\n' | '\r' | '\u{21A1}') => {
           // Change state
       }
       Some(index, ch) => {
           // Look at char
       }
       None => return Err(Eof),
   }
   ```

[GHC proposal]: https://github.com/osa1/ghc-proposals/blob/77ee8e615aa28fbf2d0ef2be876a852c4e63c53b/proposals/0000-or-patterns.rst#real-world-examples

2. 其他範例列於等效的 [GHC proposal] 中。

3. [前身][precursor] RFC 中提供的另一個範例是：

   ```rust
   for event in event_pump.poll_iter() {
       use sdl2::event::Event;
       use sdl2::keyboard::Keycode::{Escape, Q};
       match event {
           Event::KeyDown { keycode: Some(Escape | Q), ... } => break 'game,
           _ => {},
       }
       ...
   }
   ```

4. 其他請求此功能的案例包括：
   + <https://github.com/rust-lang/rust/issues/15219>
   + <https://github.com/rust-lang/rust/issues/14516>

[alercah_discord]: https://discordapp.com/channels/442252698964721669/448237931136679936/483325957130813440

5. [@alercah][alercah_discord] 提供的另一個使用案例是：

   ```rust
   pub fn is_green(self) -> bool {
       match self {
           | Tile::Suited(Suit::Souzu, 2 | 3 | 4 | 6 | 8)
           | Tile::Dragon(Dragon::Green) => true,
           _ => false,
       }
   }
   ```

6. 透過 sourcegraph 找到的一些進一步範例：

   來自 [cc-rs](https://github.com/alexcrichton/cc-rs/blob/74ce606aa227a30a97d7c1990c1e8d322e01c6d8/src/lib.rs#L1307-L1319)：

   ```rust
    match (self.cpp_set_stdlib.as_ref(), cmd.family) {
        (None, _) => {}
        (Some(stdlib), ToolFamily::Gnu | ToolFamily::Clang) => {
            cmd.push_cc_arg(format!("-stdlib=lib{}", stdlib).into());
        }
        _ => {
            ...
        }
    }
   ```

   來自 [capnproto](https://github.com/capnproto/capnproto-rust/blob/35027494bb6e741aa478597358bac8ac92108a30/capnp/src/private/layout.rs#L1979-L2002)：

   ```rust
   // Check whether the size is compatible.
   match expected_element_size {
       None | Some(Void | InlineComposite) => (),
       Some(Bit) => { ... }
       Some(Byte | TwoBytes | FourBytes | EightBytes) => { ... },
       ...
   }
   ```

   來自 [chrono](https://github.com/chronotope/chrono/blob/94b43fa2e8bd43e7f42bb5b67afd1c3415b27683/src/format/parsed.rs#L271-L308)：

   ```rust
   fn resolve_year(y: Option<i32>, q: Option<i32>,
                   r: Option<i32>) -> ParseResult<Option<i32>> {
       match (y, q, r) {
           (y, None, None) => Ok(y),
           (Some(y), q, r @ (Some(0...99) | None)) => { ... },
           ...
       }
   }
   ```

   來自 maidsafe 的 [routing](https://github.com/maidsafe/routing/blob/0081a48d59e4fe3fb86b20da1fceb8f757855112/src/states/node.rs#L2138-L2180)：

   ```rust
   match self.peer_mgr.connection_info_received(...) {
       ...,
       Ok(IsProxy | IsClient | IsJoiningNode) => { ... },
       Ok(Waiting | IsConnected) | Err(_) => (),
   }
   ```

   同樣來自 [routing](https://github.com/maidsafe/routing/blob/0081a48d59e4fe3fb86b20da1fceb8f757855112/src/states/node.rs#L2215-L2245)：

   ```rust
        match self.peer_mgr.connection_info_received(...) {
            Ok(Ready(our_info, their_info)) => { ... }
            Ok(Prepare(_) | IsProxy | IsClient | IsJoiningNode) => { ... }
            Ok(Waiting | IsConnected) | Err(_) => (),
        }

   ```

   來自 [termion](https://github.com/redox-os/termion/blob/d2945cd36c452824aeabd5d7c13980d9567eb8a2/src/input.rs#L143-L153)：

   ```rust
   for c in self.bytes() {
       match c {
           Err(e) => return Err(e),
           Ok(0 | 3 | 4) => return Ok(None),
           Ok(0x7f) => { buf.pop(); }
           Ok(b'\n' | b'\r') => break,
           Ok(c) => buf.push(c),
       }
   }
   ```

7. 其他一些使用案例：

   在使用 git2-rs 的程式碼中：

   ```rust
   match obj.kind() {
       Some(Commit | Tag | Tree) => ...
       Some(Blob) => ...
       None => ...
   }
   ```

   來自 [debcargo](https://salsa.debian.org/rust-team/debcargo/blob/4355097810264644cb08ddaa8f7464d5887275f1/src/debian/dependency.rs#L234-291)：

   ```rust
   match (op, &mmp.clone()) {
       (&Lt, &(M(0) | MM(0, 0) | MMP(0, 0, 0))) => debcargo_bail!(
           "Unrepresentable dependency version predicate: {} {:?}",
           dep.name(),
           p
       ),
       (&Tilde, &(M(_) | MM(_, _))) => {
           vr.constrain_lt(mmp.inclast());
           vr.constrain_ge(mmp);
       }
       (&Compatible, &(MMP(0, minor, _) | MM(0, minor))) => {
           vr.constrain_lt(MM(0, minor + 1));
           vr.constrain_ge(mmp);
       }
       (&Compatible, &(MMP(major, _, _) | MM(major, _) | M(major))) => {
           vr.constrain_lt(M(major + 1));
           vr.constrain_ge(mmp);
       }
       ...,
   }
   ```

8. 來自 rustc，我們有：

   在 `src/librustc_mir/interpret/eval_context.rs` 中：
   ```rust
   Some(Def::Static(..) | Def::Const(..) | Def::AssociatedConst(..)) => {},
   ```

   在 `src/librustc_mir/util/borrowck_errors.rs` 中：
   ```rust
   (&ty::TyArray(_, _), Some(true) | None) => "array",
   ```

   在 `src/librustc/middle/reachable.rs` 中：
   ```rust
   Some(Def::Local(node_id) | Def::Upvar(node_id, ..)) => { .. }
   ```

   在 `src/librustc/infer/error_reporting/mod.rs` 中：
   ```rust
   Some(hir_map::NodeBlock(_) | hir_map::NodeExpr(_)) => "body",
   ```

   在 `src/libfmt_macros/lib.rs` 中：
   ```rust
   Some((_, '>' | '<' | '^')) => { .. }
   ```

   在 `src/librustc/traits/select.rs` 中：
   ```rust
   ty::TyInfer(ty::IntVar(_) | ty::FloatVar(_)) | .. => { .. }
   ```

   在 `src/librustc_typeck/check/mod.rs` 中：
   ```rust
   ty::TyInt(ast::IntTy::I8 | ast::IntTy::I16) | ty::TyBool => { .. }

   ...

   ty::TyUint(ast::UintTy::U8 | ast::UintTy::U16) => { .. }
   ```

   在 `src/tools/cargo/src/cargo/sources/path.rs` 中：
   ```rust
   Some("Cargo.lock" | "target") => continue,
   ```

   在 `src/libsyntax_ext/format_foreign.rs` 中：
   ```rust
   ('h' | 'l' | 'L' | 'z' | 'j' | 't' | 'q', _) => {
       state = Type;
       length = Some(at.slice_between(next).unwrap());
       move_to!(next);
   },

   ...

   let width = match self.width {
       Some(Num::Next) => {
           // NOTE: Rust doesn't support this.
           return None;
       }
       w @ Some(Num::Arg(_) | Num::Num(_)) => w,
       None => None,
   };
   ```

   在 `src/libsyntax/parse/token.rs` 中：

   ```rust
   BinOp(Minus | Star | Or | And) | OrOr => true,
   ```

## Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

簡單來說，`$p | $q`（其中 `$p` 和 `$q` 是某些模式）現在本身就是合法的模式。

這意味著你可以例如這樣寫：

```rust
enum Foo<T> {
    Bar,
    Baz,
    Quux(T),
}

fn main() {
    match Some(Foo::Bar) {
        Some(Foo::Bar | Foo::Baz) => { .. },
        _ => { .. },
    }
}
```

因為 `$p | $q` 本身就是一個模式，這意味著你可以任意巢狀：

```rust
fn main() {
    match Some(Foo::Bar) {
        Some(Foo::Bar | Foo::Quux(0 | 1 | 3)) => { .. },
        _ => { .. }
    }
}
```

請注意，運算子 `|` 的優先順序較低。這意味著如果你想要與 `foo @ 1 | foo @ 2 | foo @ 3` 相同的結果，你必須寫 `foo @ (1 | 2 | 3)` 而不是 `foo @ 1 | 2 | 3`。
這在[理由][alternatives]中有所討論。

你也可以在以下地方使用 `p | q`：

1. `if let` 運算式：

   ```rust
   if let Foo::Bar | Foo::Quux(1 | 2) = some_computation() {
       ...
   }
   ```

1. `while let` 運算式：

   ```rust
   while let Ok(1 | 2) | Err(3) = different_computation() {
       ...
   }
   ```

3. `let` 陳述式：

   ```rust
   let Ok(x) | Err(x) = another_computation();
   ```

   在這種情況下，模式必須是不可反駁的，就像 `Ok(x) | Err(x)` 一樣。

4. `fn` 參數：

   ```rust
   fn foo((Ok(x) | Err(x)): Result<u8, u8>) {
       ...
   }
   ```

   在這裡，模式同樣必須是不可反駁的。

5. 閉包參數：

   ```rust
   let closure = |(Ok(x) | Err(x))| x + 1;
   ```

   請注意，在這種情況下，我們必須將模式用括號包起來。
   目前強制執行此限制是為了避免回溯，但未來可能根據文法的其他發展而解除。

6. 範例巨集：

   ```rust
   macro_rules! foo {
       ($p:pat) => { ... }
   }

   foo!((Ok(x) | Err(x)));
   ```

   在這裡我們必須將模式用括號包起來，因為 `$p:pat | $q:pat` 在模式中已經是合法的。

## Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

### 文法

我們以是否允許頂層 `pat | pat` 為選擇參數化 `pat` 文法。然後將模式文法改為：

```rust
pat<allow_top_alt>
: pat<allow_top_alt> '|' pat<allow_top_alt>
| ...
;

pat<no_top_alt>
: "(" pat<allow_top_alt> ")"
| ...
;
```

在這裡，`|` 具有最低的優先順序。
特別是，運算子 `@` 的結合性比 `|` 更緊密。
因此，`i @ p | q` 會關聯為 `(i @ p) | q`，而不是 `i @ (p | q)`。

注意：`pat<T>` 並不意味著 Rust 的文法是上下文相關的，因為我們在下面對參數化進行了「單型化」。

然後我們引入一個產生規則：

```rust
top_pat : '|'? pat<allow_top_alt> ;
```

然後我們將 `let` 陳述式的文法（與 [RFC 2175] 相比）改為：

```rust
let : LET top_pat maybe_ty_ascription maybe_init_expr ';' ;
```

我們將 `if let` 運算式的文法改為：

```rust
expr_if_let : IF LET top_pat '=' expr_nostruct block (ELSE block_or_if)? ;
```

以及 `while let` 運算式：

```rust
expr_while_let : maybe_label WHILE LET top_pat '=' expr_nostruct block ;
```

對於 `for` 迴圈運算式，我們現在有：

```rust
expr_for : maybe_label FOR top_pat IN expr_nostruct block ;
```

對於 `match` 運算式，我們現在有：

```rust
expr_match : MATCH expr_nostruct '{' match_clause* nonblock_match_clause? '}' ;
match_clause : nonblock_match_clause ',' | block_match_clause ','? ;
nonblock_match_clause : match_arm (nonblock_expr | block_expr_dot) ;
block_match_clause : match_arm (block | block_expr) ;

match_arm : maybe_outer_attrs top_pat (IF expr_nostruct)? FAT_ARROW ;
```

換句話說，在目前所有接受模式的情境中，編譯器現在將接受形式為 `p | q` 的模式交替，其中 `p` 和 `q` 是任意模式。

對於 `fn` 參數的模式，我們現在有：

```rust
param : pat<no_top_alt> ':' ty_sum ;
```

對於閉包，我們現在有：

```rust
inferable_param : pat<no_top_alt> maybe_ty_ascription ;
```

最後，`pat` 巨集片段指示符也將匹配 `pat<no_top_alt>` 產生規則，而不是 `pat<allow_top_alt>`。

#### 錯誤訊息

如前所述，運算子 `|` 的優先順序低於運算子 `@`。這導致 `i @ p | q` 被解釋為 `(i @ p) | q`。
這反過來會導致一個錯誤，因為 `i` 並未在所有交替中定義。舉例如下：

```rust
fn main() {
    match 1 {
        i @ 0 | 1 => {},
    }
}
```

這將導致：

```rust
error[E0408]: variable `i` is not bound in all patterns
 --> src/main.rs:3:17
  |
3 |         i @ 0 | 1 => {},
  |         -       ^ pattern doesn't bind `i`
  |         |
  |         variable not in all patterns
```

然而，寫了 `i @ p | q` 的使用者很可能希望 `i @ (p | q)` 的語意，因為那將是唯一構成良構模式的寫法。為了引導使用者，我們建議針對這種情況特殊處理錯誤訊息，例如：

```rust
error[E0408]: variable `i` is not bound in all patterns
 --> src/main.rs:3:17
  |
3 |         i @ 0 | 1 => {},
  |         -       ^ pattern doesn't bind `i`
  |         |
  |         variable not in all patterns
  |
  | hint: if you wanted `i` to cover both cases, try adding parentheses around:
  |
  |         i @ 0 | 1
  |             ^^^^^
```

此類錯誤訊息的具體設計留給各實作決定。

### 靜態語意

1. 對於在某深度出現的模式 `p | q`，其中 `p` 和 `q` 是任意模式，若發生以下情況，該模式被視為不良構：

   + 推斷出的 `p` 的型別與推斷出的 `q` 的型別無法統一，或
   + `p` 和 `q` 中引入的繫結集合不同，或
   + `p` 和 `q` 中具有相同名稱的任意兩個繫結在型別或繫結模式方面無法統一。

   [type coercions]: https://doc.rust-lang.org/reference/type-coercions.html

   前述所有情況中，型別的統一都是精確的，不適用隱式[型別強制轉換][type coercions]。

2. 對運算式 `match e_s { a_1 => e_1, ... a_n => e_n }` 進行型別檢查時，對於每個包含形式為 `p_i | q_i` 的模式的 match 分支 `a_i`，若在其存在的深度 `d` 上，`e_s` 在深度 `d` 的運算式片段的型別無法與 `p_i | q_i` 統一，則模式 `p_i | q_i` 被視為不良構。

3. 關於窮盡性檢查，模式 `p | q` 被視為同時覆蓋 `p` 以及 `q`。對於某個建構子 `c(x, ..)`，分配律適用，使得 `c(p | q, ..rest)` 與 `c(p, ..rest) | c(q, ..rest)` 覆蓋相同的值集合。這可以遞迴地應用，直到除了頂層之外不再有形式為 `p | q` 的巢狀模式。

   請注意，這裡所說的*「建構子」*並非指元組結構體模式，而是指任何乘積型別的模式。
   這包括列舉變體、元組結構體、具名欄位的結構體、陣列、元組和切片。

### 動態語意

1. 在深度 `d` 將被審查運算式 `e_s` 與模式 `c(p | q, ..rest)` 進行模式配對的動態語意（其中 `c` 是某個建構子，`p` 和 `q` 是任意模式，`rest` 是 `c` 中可選的任何剩餘潛在因素），定義為與 `c(p, ..rest) | c(q, ..rest)` 相同。

### 實作說明

關於靜態和動態語意，將模式 `c(p | q)` 從 CNF 去語法糖為其在 DNF 中的等效形式（即 `c(p) | c(q)`）始終是有效的。

然而，以純粹去語法糖為 `c(p) | c(q)` 的方式實作 `c(p | q)` 可能並非最佳選擇，因為去語法糖可能導致模式的乘法性膨脹。
此類膨脹的範例可見於：

```rust
match expr {
    (0 | 1, 0 | 1, 0 | 1, 0 | 1) => { ... },
}
```

如果我們將其天真地展開為 DNF，我們會得到：

```rust
match expr {
    | (0, 0, 0, 0)
    | (0, 0, 0, 1)
    | (0, 0, 1, 0)
    | (0, 0, 1, 1)
    | (0, 1, 0, 0)
    | (0, 1, 0, 1)
    | (0, 1, 1, 0)
    | (0, 1, 1, 1)
    | (1, 0, 0, 0)
    | (1, 0, 0, 1)
    | (1, 0, 1, 0)
    | (1, 0, 1, 1)
    | (1, 1, 0, 0)
    | (1, 1, 0, 1)
    | (1, 1, 1, 0)
    | (1, 1, 1, 1)
    => { ... },
}
```

相反地，一步式案例分析更有可能更有效率。

使用哪種實作技術留給各個 Rust 編譯器決定。

## Drawbacks
[drawbacks]: #drawbacks

1. 一些解析器將需要進行微小的重寫；
   我們在語言的任何語法變更時都會這樣做，因此
   應該不會有任何問題。

## Rationale and alternatives
[alternatives]: #rationale-and-alternatives

關於為何應按照本 RFC 提議進行此更改，在[動機][motivation]中有所討論。

### 語法

由於我們已經在頂層使用 `|` 表示交替，巢狀模式中交替的唯一一致運算子語法將是 `|`。
因此，關於此更改*如何*完成，而不是*是否*完成，並沒有太多設計選擇。

### 優先順序

關於 `|` 的優先順序，我們不能將 `i @ p | q` 解釋為 `i @ (p | q)`，因為在模式頂層寫 `i @ p | j @ q` 已經是合法的。因此，如果我們說 `|` 結合更緊密，那麼 `i @ p | j @ q` 將關聯為 `i @ (p | j @ q)`，這與我們目前的含義不同，從而造成破壞性變更。

即使我們可以將 `i @ p | q` 關聯為 `i @ (p | q)`，也有一個充分的理由說明我們不應該這樣做。簡單來說，我們應該將 `@` 理解為模式/集合交集運算子，而將 `|` 理解為聯集運算子。這類似於乘法與加法，以及邏輯中的合取與析取。在這些領域中，乘法和合取習慣上結合更緊密。也就是說，我們將 `a * b + c` 解釋為 `(a * b) + c` 而非 `a * (b + c)`。類似地，我們將 `p ∧ q ∨ r` 解釋為 `(p ∧ q) ∨ r` 而非 `p ∧ (q ∨ r)`。

### 前導 `|`

我們確實需要做出的唯一真正選擇是，新添加到模式文法的內容應該是 `pat : .. | pat "|" pat ;` 還是 `pat : .. | "|"? pat "|" pat ;`。我們選擇了前者，有 4 個原因：

1. 如果我們選擇前者，我們以後可以改為後者，但反之則不行。
   因此這是保守的選擇。

2. 由於 [OCaml][ocaml] 的存在，此決定有先例。

3. 對巨集的好處令人存疑，因為它們不必產生前導交替。

4. 在模式中使用前導交替被認為是不良風格。

然而，允許巢狀模式中出現前導 `|` 有一個值得注意的優點：

1. 像 `syn` 這樣的函式庫或工具解析 Rust 文法時會*稍微*容易一些。

### `fn` 參數

在本 RFC 中，我們允許在 `fn` 參數的模式中使用 `p | q`。
其理由僅僅是與 `let` 保持一致，`let` 同樣允許這些，並且在本 RFC 之前已透過 [RFC 2175] 在頂層支援。

### 巨集和閉包

請參閱[未解決][unresolved]問題部分的簡短討論。

## Prior art
[prior-art]: #prior-art

### CSS4 選擇器

[CSS4]: https://drafts.csswg.org/selectors/#matches

在 [CSS4]（草案提案）中，可以寫出選擇器 `div > *:matches(ul, ol)`，它等同於 `div > ul, div > ol`。
在 Rust 中，道德上等效的寫法是：`Div(Ul | Ol)`。

### 正規表達式

[regex]: https://en.wikipedia.org/wiki/Regular_expression

大多數[正規表達式][regex]形式主義至少支援以下操作（其中 `a`、`b` 和 `c` 是任意正規表達式）：

+ 串接：*「`a` 後跟 `b`」*。
  通常直接寫成 `ab`。

+ 交替：*「先匹配 `a` 或否則匹配 `b`」*
  通常寫成 `a | b`。
  `|` 的結合比串接更鬆散。

+ 分組：用於定義運算子適用的範圍。
  通常寫成 `(a)`。

形式上，我們需要的最小形式主義是：

```rust
pat : terminal | pat pat | pat "|" pat | "(" pat ")" ;
```

給定此形式主義，就可以對正規表達式進行編碼：

```rust
a(b | c)
```

根據分配律，我們可以將其改寫為：

```rust
ab | ac
```

### OCaml
[ocaml]: #ocaml

[ocaml_support]: https://caml.inria.fr/pub/docs/manual-ocaml/patterns.html#sec108

OCaml [支援此功能][ocaml_support]。
來自「Real World OCaml」的範例是：

```ocaml
let is_ocaml_source s =
  match String.rsplit2 s ~on:'.' with
  | Some (_, ("ml" | "mli")) -> true
  | _ -> false
```

雖然 OCaml 允許以下寫法：

```ocaml
let foo =
  match Some(1) with
  | Some(1 | 2) -> true
  | _ -> false
```

但 OCaml 編譯器會拒絕：

```ocaml
let foo =
  match Some(1) with
  | Some(| 1 | 2) -> true (* Note in particular the leading | in Some(..). *)
  | _ -> false
```

我們選擇與 OCaml 相同的限制，即不允許在巢狀模式交替中使用前導 `|`。

### F#

[fsharp_patterns]: https://docs.microsoft.com/en-us/dotnet/fsharp/language-reference/pattern-matching

一個與 OCaml 非常相似的語言是 F#。
關於[模式配對][fsharp_patterns]，我們可以寫：

```fsharp
let detectZeroOR point =
    match point with
    | (0, 0) | (0, _) | (_, 0) -> printfn "Zero found."
    | _ -> printfn "Both nonzero."
```

F# 將這些稱為「OR 模式」，並在模式文法中包含 `pattern1 | pattern2`。

### Haskell

[ghc_proposal_43]: https://github.com/ghc-proposals/ghc-proposals/pull/43

[等效提案][ghc_proposal_43]目前正在討論是否納入 Haskell。

### Lisp

[lisp_libs]: https://stackoverflow.com/a/3798659/1063961

[各種 Lisp 函式庫][lisp_libs]中有對 or 模式的支援。

## Unresolved questions
[unresolved]: #unresolved-questions

1. 我們是否應該在 `inferable_param` 中允許 `top_pat` 或 `pat<allow_top_alt>`，使得閉包允許 `|Ok(x) | Err(x)|` 而無需先用括號包起來？

   我們將此決定推遲到穩定化，因為它可能取決於實驗結果。
   我們目前的傾向是保持 RFC 不變，因為這種歧義不僅存在於編譯器中；對人類來說，它同樣可能造成歧義，因此更難閱讀。

   這也適用於函式，雖然看起來不那麼歧義，但從與閉包更好的一致性中受益。關於函式參數，還有一個問題是不用括號消歧義會使型別標注究竟適用於整個 or 模式還是只適用於最後一個交替變得不夠清晰。

2. `pat` 巨集片段指示符是否應該在不同的 Rust 版次中匹配 `top_pat`，或者應該像目前規定的那樣匹配 `pat<no_top_alt>`？
   我們將此類決定推遲到穩定化，因為這取決於 crater 執行的結果，以了解破壞的程度。

盡可能避免在更多地方使用 `pat<no_top_alt>` 的好處是文法一致性和更少的使用者意外。
缺點是對閉包可能存在歧義或回溯，以及對巨集可能造成破壞。
