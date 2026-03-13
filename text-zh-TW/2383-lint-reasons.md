> 本文為 [RFC 2383](https://rust-lang.github.io/rfcs/2383-lint-reasons.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `lint_reasons`
- Start Date: 2018-04-02
- RFC PR: [rust-lang/rfcs#2383](https://github.com/rust-lang/rfcs/pull/2383)
- Rust Issue: [rust-lang/rust#54503](https://github.com/rust-lang/rust/issues/54503)

## 摘要
[summary]: #summary

Rust 擁有許多程式碼 lint，包括編譯器內建的以及透過外部工具提供的，它們為程式碼風格提供了指引。Linter 的行為可以透過在程式碼區域附加屬性來自訂，以允許（allow）、警告（warn）或禁止（forbid）特定的 lint 檢查。

允許、警告或禁止特定 lint 的決策，偶爾會以註解的形式放置在屬性上方，但更常見的情況是完全沒有說明。本 RFC 提議在 lint 屬性中加入語法，以編碼 lint 配置選擇背後的原因。

## 動機
[motivation]: #motivation

一個專案、團隊或公司的風格指南所涵蓋的範圍遠不止語法排版。關於程式碼庫語義形態的規則以自然語言記錄，並且通常也會透過自動化檢查程式來實施，例如 Rust 編譯器和 Clippy。因為關於要遵循或忽略哪些規則的決策會塑造程式碼庫及其成長方向，所以這些決策值得直接儲存在專案中，與它們所影響的設定放在一起。

一個常見的認知是：只有環境能讀取的文字才會保持真實；環境忽略的文字會隨時間與程式碼脫節——如果它們一開始就是同步的話。Lint 設定應該有使用說明來解釋為何被選擇，以及它們在何處適用或不適用。由於它們是某些 lint 程式所讀取的文字，所以有機會包含說明，類似於 Rust 文件作為程式碼上的一級屬性一樣。

RFC 範本為動機提出三個問題：

- 我們為什麼要這樣做？

我們加入這個行為是為了給專案提供一種機制，以工具可以追蹤和使用的方式來儲存人類關於程式碼的設計決策，從而賦能人類的工作。例如，編譯器可以在發出 lint 訊息時使用 lint 說明的內容，或者文件生成器可以將它們收集成一組程式碼風格資訊。

- 它支援哪些使用場景？

這支援了專案、團隊或組織使用超出 Rust 預設值的特定程式碼風格指南的場景。這也使得建立和維護可被標準化利用的文件化實踐和偏好成為可能。此外，這提供了一種標準化的方式，在必須違反風格指南時透過在特定項目上附加覆蓋性的 lint 屬性來解釋決策。

- 預期結果是什麼？

本 RFC 的預期結果是，專案將擁有更多關於專案決策和期望的資訊，並且可以從工具獲得支持來維護和告知這些決策。全域和特定的選擇可以由工具來檢查和維護其資訊，而 Rust 生態系統可以擁有一種更加統一的方式來建立程式碼指南和實踐。

我預期 Clippy 將是本 RFC 的重要受益者，因為 Clippy 的 lint 比編譯器 lint 更加具體且數量更多，而且根據個人經驗，更可能需要解釋其使用或停用的原因。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

當 lint 工具（例如編譯器或 Clippy）遇到一個它們判定違反了某條規則的程式碼片段時，它們會發出一條訊息指出問題所在，並且通常會指出如何修復。這些訊息解釋了如何讓 linter 程式滿意，但對於從人類角度來看程式碼為何可能有問題，幾乎沒有提供任何資訊。

這些 lint 可以透過在觸發 lint 的程式碼片段上使用修改屬性，或者透過為模組或 crate 設定 linter 行為，來從預設設定中進行配置，使用 `#[allow(rule)]` 和 `#![deny(rule)]` 之類的屬性。

通常來說，解釋為何設定某些規則是一個好的做法，這樣在專案上工作的程式設計師就能知道專案對他們工作的期望。這些解釋可以透過 `reason = "Your reasoning here"` 屬性直接嵌入到 lint 屬性中。

例如，如果你正在為一個 enum 實作 `Ord`，而其判別值的順序並非正確的排序，你可能會有如下程式碼：

```rust
enum Severity { Red, Blue, Green, Yellow }
impl Ord for Severity {
    fn cmp(&self, other: &Self) -> Ordering {
        use Severity::*;
        use Ordering::*;
        match (*self, *other) {
            (Red, Red) |
            (Blue, Blue) |
            (Green, Green) |
            (Yellow, Yellow) => Equal,

            (Blue, _) => Greater,
            (Red, _) => Less,

            (Green, Blue) => Less,
            (Green, _) => Greater,

            (Yellow, Red) => Greater,
            (Yellow, _) => Less,
        }
    }
}
```

match 分支左側的順序是有意義的，這使得 match arm 的數量得以精簡。然而，如果你使用 Clippy，這會觸發 `match_same_arms` lint！你可以在這個位置靜默該 lint，並提供一個說明表示你是刻意這樣做的，方法是在 `match` 行上方放置此屬性：

```rust
#[allow(match_same_arms, reason = "The arms are order-dependent")]
```

現在，當 lint 執行時，不會對這個特定的實例發出任何警告，並且在 lint 指令中直接有一個說明解釋你為何停用了該 lint。

同樣地，如果你想提高某個 lint 的嚴格程度，你可以直接在其中解釋為何認為該 lint 值得警告或禁止：

```rust
#![deny(float_arithmetic, reason = "This code runs in a context without floats")]
```

使用警告或拒絕標記時，當 lint 工具遇到這樣的 lint 陷阱時，它會發出其內建診斷訊息，同時也會在輸出中包含原因。

例如，使用上述的 Clippy lint 和一些浮點數算術程式碼將產生以下 lint 輸出：

```text
error: floating-point arithmetic detected
reason: This code runs in a context without floats
 --> src/lib.rs:4:2
  |
4 |     a + b
  |     ^^^^^
  |
note: lint level defined here
 --> src/lib.rs:1:44
  |
1 | #![cfg_attr(deny(float_arithmetic, reason = "..."))]
  |                  ^^^^^^^^^^^^^^^^
  = help: for further information visit ...
```

### `expect` Lint 屬性

本 RFC 新增了一個 `expect` lint 屬性，其功能與 `allow` 完全相同，但當它裝飾的程式碼***沒有***觸發 lint 警告時，會導致發出一個 lint。此 lint 的靈感來自 Yehuda Katz：

> [@ManishEarth](https://twitter.com/ManishEarth) has anyone ever asked for
> something like #[expect(lint)] which would basically be like #[allow(lint)]
> but give you a lint warning if the problem ever went away?
>
> I basically want to mark things as ok while doing initial work, but I need to
> know when safe to remove
>
> — Yehuda Katz ([@wycats](https://twitter.com/wycats))
>
> [March 30, 2018](https://twitter.com/wycats/status/979742693378019329)

當 lint pass 執行時，`expect` 屬性會抑制由其附加的程式碼片段所產生的 lint。它不會吞掉任何其他被觸發的 lint，而當它沒有收到一個需要抑制的 lint 時，它自身會觸發一個 lint 警告。`expect` 可以接受一個 `reason` 欄位，當 lint 被觸發時會被印出，就像 `allow`/`warn`/`deny` 標記一樣。

這在原型開發和使用目前會產生 lint 的程式碼時很有用，但這些程式碼最終會被重構並停止產生 lint，因此不再需要該許可。

```rust
#[expect(unused_mut, reason = "Everything is mut until I get this figured out")]
fn foo() -> usize {
    let mut a = Vec::new();
    a.len()
}
```

在你不修改 `a` 的期間會保持靜默，但當你寫了修改它的程式碼，或決定不需要它是可變的而去掉了 `mut`，`expect` lint 就會觸發並通知你該範圍內不存在未使用的可變性。

```rust
#[expect(unused_mut, reason = "...")]
fn foo() {
    let a = Vec::new();
    a.len()
}
```

將會發出

```text
warning: expected lint `unused_mut` did not appear
reason: Everything is mut until I get this figured out
 --> src/lib.rs:1:1
  |
1 | #[expect(unused_mut, reason = "...")]
  |   -------^^^^^^^^^^-----------------
  |   |
  |   help: remove this `#[expect(...)]`
  |
  = note: #[warn(expectation_missing)] on by default
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 為三個 lint 屬性新增了一個 `reason = STRING` 元素。編譯器和其他 lint 工具（如 Clippy）中的診斷發射器需要被更新以感知此元素，以便它們能在診斷文字中發出它。

本 RFC 還新增了 `expect(lint_name, reason = STRING)` lint 屬性。`expect` 屬性使用與 `allow` 相同的 lint 抑制機制，但當它所預期的 lint 沒有出現時，會觸發一個新的 lint `expectation_missing`（名稱可能變更）。

`expectation_missing` lint 本身受到更高範圍中 `allow`/`expect`/`warn`/`deny` 屬性的控制，因此可以抑制預期失敗、在沒有預期失敗發生時發出 lint，或在發生時使建置失敗。預設設定為 `#![warn(expectation_missing)]`。

技術細節大致就是這些。

### 選用——又一種註解語法

lint 文字的語法糖「可以」（MAY）是行註解 `//#` 或區塊註解 `/*# #*/`，以 `U+0023 # NUMBER SIGN` 作為標識字元。這些註解「必須」（MUST）被放置在 lint 屬性的正上方。它們會被收集成單一字串，並使用與文件註解（`///` 和 `//!` 及其區塊變體）目前使用的相同處理邏輯，摺疊為它們所裝飾的屬性的文字內容。範例：

```rust
//# Floating Point Arithmetic Unsupported
//#
//# This crate is written to be run on an AVR processor which does not have
//# floating-point capability in hardware. As such, all floating-point work is
//# done in software routines that can take a significant amount of time and
//# space to perform. Rather than pay this cost, floating-point work is
//# statically disabled. All arithmetic is in fixed-point integer math, using
//# the `FixedPoint` wrapper over integer primitives.
#![deny(float_arithmetic)]
```

`#` 字元被選為標識字元是為了提供未來擴展的空間——這些註解「可以」（MAY）在未來被重新用途為撰寫宣告字串參數之屬性文字的語法糖，而這些參數可以接受此類註解。

這種註解語法已經觸及本 RFC 範圍的邊界，而所有屬性的擴展當然超出了範圍。

實作這種註解語法需要擴展現有的轉換 pass，該 pass 會將文件註解替換為文件屬性。具體而言，該轉換 pass 需要確保所有 lint 註解直接附加到 lint 屬性上，然後使用文件註解所經歷的去除和修剪方法，移除註解標記並將多個連續註解片段中的註解文字摺疊成單一字串，再作為 `reason = STRING` 插入到屬性中。

鑑於這是大量的工作和對註解語法的巨大增補，作者並不預期它會被包含在主要 RFC 中，撰寫它純粹是為了在未來需要此功能時作為已發布的先例。

## 缺點
[drawbacks]: #drawbacks

為什麼我們*不應該*這樣做？

相對於所花費的努力，可能增加的價值較低。

## 理由與替代方案
[alternatives]: #alternatives

- 為什麼這個設計是可能設計空間中最好的？

    屬性接受描述性文字在 Rust 中是一種常見的模式。

- 考慮了哪些其他設計，為什麼沒有選擇它們？

    無。

- 不這樣做會有什麼影響？

    無。

## 先例
[prior-art]: #prior-art

`stable` 和 `unstable` 屬性都接受描述性文字參數，這些參數會出現在診斷和文件輸出中。

## 未解決的問題
[unresolved]: #unresolved-questions

- 你預期透過 RFC 流程在合併前解決設計的哪些部分？

    `reason` 參數的名稱。

- 你預期透過此功能的實作在穩定化前解決設計的哪些部分？

    `reason` 參數的使用位置。

- 你認為哪些相關問題超出本 RFC 的範圍，但可以在未來獨立於本 RFC 的解決方案來處理？

    填入 `reason` 參數的方式，或者像 `rustdoc` 這樣的工具會如何處理它們。
