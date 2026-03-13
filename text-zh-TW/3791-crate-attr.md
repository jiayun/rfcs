> 本文為 [RFC 3791](https://rust-lang.github.io/rfcs/3791-crate-attr.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `crate-attr`
- Start Date: 2025-03-16
- RFC PR: [rust-lang/rfcs#3791](https://github.com/rust-lang/rfcs/pull/3791)
- Rust Issue: [rust-lang/rust#138287](https://github.com/rust-lang/rust/issues/138287)

## 摘要
[summary]: #summary

`--crate-attr` 允許透過命令列注入 crate 層級的屬性。
所有官方 rustc 驅動程式均支援此功能：Rustc、Rustdoc、Clippy、Miri 以及 Rustfmt。
Rustdoc 將其延伸至 doctests，詳情請見下文。
建議（但非強制）外部 `rustc_driver` 工具也支援此旗標。

## 動機
[motivation]: #motivation

主要有三項動機。

1. CLI 旗標更容易一次為整個工作區進行設定。
2. 在設計新功能時，我們不必在屬性與旗標之間作選擇；新增一個屬性後，自動就能透過旗標來設定。
3. 需要特定屬性的工具可以自動傳遞該屬性。

每一項各自對應不同的利害關係人群體。第一項對應到撰寫 Rust 程式碼的開發者。對這個群體而言，隨著程式碼規模增大並拆分成多個 crate，要為整個工作區設定屬性變得越來越困難；這些屬性必須重複複製到每個 crate 的根部。一些可能需要在工作區層級設定的屬性包括：
- `no_std`
- `feature`（特別是一次為整個工作區啟用不穩定的 lint）
- [`doc(html_{favicon,logo,playground,root}_url}`][doc-url]
- [`doc(html_no_source)`]
- `doc(attr(...))`

Cargo 有設定工作區旗標的功能（RUSTFLAGS、`target.<name>.rustflags`、`profile.<name>.rustflags`），但對 crate 層級的屬性並不存在這樣的機制。

此外，某些現有的 CLI 選項原本也可以作為屬性使用。這引出了第二個群體：Rust 語言的維護者。我們常常需要在屬性與旗標之間作出抉擇；要嘛在兩者之間重複功能（lint、`crate-name`、`crate-type`），要嘛讓利害關係人群體 1 更難設定選項。

第三個群體是外部工具的作者。此功能的[最初動機][impl]來自 Crater，它希望在所有編譯的 crate 中啟用一個 rustfix 功能，而不需要修改原始碼。其他動機包括目前尚不穩定的 [`register-tool`]，有了本 RFC 後，它可以作為屬性由外部工具傳遞（或在工作區中設定），以及 [build-std]，它希望將 `no_std` 注入到所有正在編譯的 crate 中。

[impl]: https://github.com/rust-lang/rust/pull/52355
[`register-tool`]: https://github.com/rust-lang/rust/issues/66079#issuecomment-1010266282
[doc-url]: https://doc.rust-lang.org/rustdoc/write-documentation/the-doc-attribute.html#at-the-crate-level
[`doc(html_no_source)`]: https://github.com/rust-lang/rust/issues/75497
[build-std]: https://github.com/rust-lang/rfcs/pull/3791#discussion_r1998684847

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

`--crate-attr` 旗標允許你將屬性注入 crate 根部。
例如，`--crate-attr=crate_name="test"` 的效果就如同 `#![crate_name="test"]` 出現在 crate 根部第一行原始碼之前。

若要注入多個屬性，請多次傳遞 `--crate-attr`。

此功能讓你可以一次將屬性傳遞給整個工作區，即使 rustc 原生不支援將它們作為旗標使用。
例如，你可以透過在 `.cargo/config.toml` 中加入
`build.rustflags = ["--crate-attr=feature(strict_provenance_lints)", "-Wfuzzy_provenance_casts", "-Wlossy_provenance_casts"]`
來為所有 crate 設定 `strict_provenance_lints`。

此功能同樣適用於 doctests。
執行（例如）`RUSTDOCFLAGS="--crate-attr='feature(strict_provenance_lints)' -Wfuzzy_provenance_casts" cargo test --doc` 將會為所有執行的 doctests 啟用 `fuzzy_provenance_casts`。

（此片段改編自 [the unstable book]。）

[the unstable book]: https://doc.rust-lang.org/nightly/unstable-book/compiler-flags/crate-attr.html#crate-attr

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 語意

任何 crate 層級的屬性都可以合法地傳遞給 `--crate-attr`。

正式而言，展開行為如下：

1. crate 根部（傳遞給 rustc 的初始檔案）在解析時視為 `--crate-attr` 不存在。
2. `--crate-attr` 中的屬性被解析。
3. 這些屬性被注入到 crate 根部的頂端（關於與現有屬性的相對排序，請見下文）。
4. 編譯照常繼續進行。

因此，此功能不影響 [shebang 解析][shebang parsing]，也不能影響或被出現在第一行原始碼上的注釋所影響。

另一個後果是 `--crate-attr` 的引數在語法上與 crate 的其餘部分相互隔離；`--crate-attr=/*` 永遠是錯誤的，無法開始一個多行注釋。

`--crate-attr` 被視為 Rust 原始碼，這意味著空白、區塊注釋和原始字串都是合法的：`'--crate-attr= crate_name /*foo bar*/ = r#"my-crate"# '` 等同於 `--crate-attr=crate_name="my-crate"`。

`--crate-attr` 的引數被視為被 `#![ ]` 包圍，亦即它必須是一個內部屬性，且不能包含多個屬性，也不能是 [`Attr`] 以外的任何語法產生式。
特別地，這意味著 doc 注釋的 `//!` 語法是不允許的（但 `doc = "..."` 是可以的）。

如果屬性已存在於原始碼中，其行為與在原始碼中重複兩次完全相同。
例如，重複 `no_std` 是冪等的；重複 `crate_type` 會產生兩種型別；而重複 `crate_name` 在名稱相同時是冪等的，否則就是一個硬性錯誤。
建議（但非強制）實作在冪等屬性上不發出警告，即使通常會警告重複屬性未使用。

如果需要，編譯器可以自由地調換上述步驟 1 和步驟 2 的順序。
這除了診斷訊息的變化外，不應對使用者產生任何可觀察到的影響。

### Doctests

`--crate-attr` 也是 rustdoc 的旗標。對於正在編譯的主 crate，Rustdoc 的行為與 rustc 完全相同。
對於 doctests，預設情況下，`--crate-attr` 同時適用於主 crate 和產生的 doctest。
這可以透過 `--crate-attr=doc(test(attr(...)))` 為 doctest 進行覆蓋。
`--crate-attr=doc(...)` 屬性永遠不會套用到產生的 doctest，只套用到主 crate（`doc(test(attr(...)))` 例外，它套用的是內部的 `...` 屬性，而非 doc 屬性本身）。

[shebang parsing]: https://doc.rust-lang.org/nightly/reference/input-format.html#shebang-removal
[`Attr`]: https://doc.rust-lang.org/nightly/reference/attributes.html

### 排序

屬性按照在命令列上給定的順序套用；因此 `--crate-attr=warn(unused) --crate-attr=deny(unused)` 等同於 `deny(unused)`。
`crate-attr` 屬性在原始碼屬性之前套用。
例如，以下檔案在使用 `crate-attr=deny(unused)` 編譯時，不會以錯誤失敗，而只會發出警告：

```rust
#![warn(unused)]
fn foo() {}
```

此外，所有現有的 `-A -W -D -F` 旗標都成為 `--crate-attr` 的別名（分別對應 `allow`、`warn`、`deny` 和 `forbid`）。特別地，這意味著以下 CLI 旗標組合完全等價：
- `-D unused`
- `-A unused -D unused`
- `--crate-attr=allow(unused) -D unused`

`--force-warn` 沒有等價的屬性，不受本 RFC 影響。

本節所描述的「等價」之所以成立，是因為 lint 屬性被定義為具有優先順序。
其他屬性，例如 doc 注釋，沒有這樣的優先順序定義。這些屬性的含義由它們自身對順序的定義決定。
例如，對一個第一行有 `#![doc = "My awesome crate"]` 的 crate 傳遞 `'--crate-attr=doc = "Compiled on March 18 2025"'`，將會為 crate 根部產生如下文件：
```
Compiled on March 18 2025
My awesome crate
```

### Span、模組與版本

`include!`、`include_str!` 和 `module_path!` 的行為與在 crate 根部頂端以原始碼撰寫時完全相同。也就是說，`--crate-attr` 屬性中任何模組或路徑相對解析，都應視為發生在 crate 根部內。

`--crate-attr` 與 crate 共用同一個版本（即受 `--edition` 影響）。這可能是可觀察到的，因為 `doc` 屬性可以呼叫任意巨集。考慮以下使用 [indoc] 的情況：
```
--crate-attr='doc = indoc::indoc! {"
    test
    this
"}'
```
版本相關的程序巨集 token 傳遞方式的變更，可能需要考量 `crate-attr` 受到的影響。

`--crate-attr` 屬性*內部*的 `file!`、`line!`、`column!` 使用合成的檔案名稱（例如，`file` 可能是 `<cli-arg>`）。這避免了 span 與磁碟上現有檔案的實際位元組重疊所造成的歧義，並與其他工具鏈的慣例一致，例如，參見 clang 對命令列 `--include` 的輸出：

```shell
$ touch t.h
$ clang t.h --include foo.h
<built-in>:1:10: fatal error: 'foo.h' file not found
    1 | #include "foo.h"
      |          ^~~~~~~
1 error generated.
```

行號和欄號在理想情況下應相對於個別的 `--crate-attr` 命令列旗標，不過這被視為診斷品質的盡力而為細節。它們不會受到解析屬性時所注入的 `#![` 的影響。

原始碼解析（即傳遞給 rustc 的檔案）不受注入屬性的影響，實際上，它們被視為發生在檔案起始處佔用 0 個位元組的地方。

[indoc]: https://docs.rs/indoc/latest/indoc/

## 缺點
[drawbacks]: #drawbacks

這使得 Rust 開發者更難判斷慣用做法是使用旗標還是屬性。
實際上，對於 `crate_name` 和 `crate_type` 而言，這並不是一個重大缺點，儘管對 lint 而言可能稍微明顯一些，因為它們最近才在 Cargo 中穩定下來。

使用此功能可能使 crate 中的程式碼依賴透過建置系統提供的屬性，導致程式碼在重新組織或複製到另一個專案時無法建置。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

- 我們可以要求 `--crate-attr=#![foo]` 的形式。這更為冗長且需要大量的 shell 引號轉義，獲益不多。不過，這確實解決了關於 `column!` 的疑慮（將 `#![` 包含在欄號中），並且看起來更接近原始碼中的語法。
- 我們可以禁止屬性中出現注釋。這或許使設計不那麼令人意外，但為了很少的好處卻使實作複雜化。
- 我們可以在原始碼屬性*之後*套用 `--crate-attr`，而非之前。這有兩個缺點：
    1. 它與現有 A/W/D 旗標對 lint 的行為不同，因此這些旗標在語意上無法與 `crate-attr` 統一。我們將會增加又一個優先順序群組。
    2. 它不允許為工作區設定「預設」選項，然後在單一 crate 中覆蓋它。
- 我們可以增加一種在單一 CLI 旗標中傳遞多個屬性的語法。我們必須找到一種語法，既能避免歧義，又不會錯誤解析字串字面量內的資料（亦即選擇一個固定字串，例如 `|`，是行不通的，因為必須考慮引號的巢狀結構）。這使得實作大幅複雜化，獲益卻甚少。此外，我們已有 `@file` 語法可以從檔案中讀取引數，若這確實有用，可作為一個逃生艙口。

這無法在函式庫或巨集中實現。它可以在外部工具中實現，但只能透過直接修改原始碼的方式，這需要先對其進行解析，且通常比這種方法更加脆弱（例如，防止引數注入一個未終止的區塊注釋，或注入非屬性的語法產生式，會變得困難得多）。

在作者看來，透過此機制注入原始碼，並不會使程式碼比已穩定的現有旗標更難閱讀（特別是 `-C panic` 和 `--edition` 浮現在腦海中）。

## 先前技術
[prior-art]: #prior-art

- HTML 允許 `<meta http-equiv=...>` 來模擬 HTTP 標頭，這對於使用無法控制伺服器的託管基礎設施非常有用。
- bash 允許 `-x` 等選項來模擬 `set -x`（適用於所有 `set` 引數）。它也允許 `-O shopt_...` 用於所有 `shopt ...` 引數。
- tmux 的設定語法與其 CLI 語法相同（例如，`tmux set-option ...` 與在 `tmux.conf` 中寫 `set-option ...` 大體相同，但有一些關於啟動順序和繼承選項的差異）。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- `--crate-name` 等同於 `--crate-attr=crate_name` 嗎？就目前的實作而言，答案是否定的。修正這個問題很困難；請參見 https://github.com/rust-lang/rust/issues/91632 和 https://github.com/rust-lang/rust/pull/108221#issuecomment-1435765434（這些並未直接回答原因，但我不知道有任何文件對此有所說明）。

## 未來可能性
[future-possibilities]: #future-possibilities

此提案將使外部工具更容易與 [`#![register_tool]`][`register-tool`] 搭配使用，因為它們可以一次為整個工作區設定，而不需要逐一設定；且可以在不修改原始碼的情況下進行設定。

我們可能會想允許[在 crate 根部使用程序巨集](https://github.com/rust-lang/rust/issues/54726)。屆時我們必須決定這些巨集是否能看到 `--crate-attr`。我*認為*這不應該是個問題，因為屬性是前置而非後置的，但這需要更多研究。
