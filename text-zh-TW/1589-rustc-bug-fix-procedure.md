> 本文為 [RFC 1589](https://rust-lang.github.io/rfcs/1589-rustc-bug-fix-procedure.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2016-04-22
- RFC PR: [rust-lang/rfcs#1589](https://github.com/rust-lang/rfcs/pull/1589)
- Rust Issue: N/A

## 摘要
[summary]: #summary

定義處理編譯器中錯誤修正或健全性修正的最佳實踐流程，這些修正可能導致現有程式碼無法繼續編譯。

## 動機
[motivation]: #motivation

我們有時需要在編譯器中進行錯誤修正、健全性修正或其他變更，這些變更會導致現有程式碼無法編譯。當這種情況發生時，以能讓 Rust 使用者平順過渡的方式處理變更非常重要。我們希望避免的是：現有程式突然無法編譯，且只顯示難以理解的錯誤訊息。我們更傾向於提供一段逐步的警告期，清楚說明問題所在、如何修正，以及為什麼要進行這項變更。本 RFC 描述了我們一直以來為處理重大變更所制定的流程，旨在實現這種平順的過渡。

此政策的關鍵要點之一是：(a) 盡可能先發出警告而非硬性錯誤，以及 (b) 每一個導致現有程式碼無法編譯的變更都必須有對應的追蹤 issue。此 issue 提供一個收集該變更結果相關意見的管道。有時變更會產生意外的重大影響，或者可能存在原先未考慮到的替代方案。在這些情況下，我們可能會決定改變方向並回滾變更，或尋找其他解決方案（若使用的是警告，則這樣做特別容易）。

### 什麼情況符合錯誤修正的資格？

請注意，本 RFC 並不試圖定義何時允許進行重大變更。這在 [RFC 1122][] 中已有涵蓋。本文件假設所進行的變更符合那些政策。以下是 RFC 1122 中相關條件的摘要：

- **健全性變更：** 修正型別系統中發現的漏洞。
- **編譯器錯誤：** 編譯器未實作 RFC 或語言團隊決議中所規定語義的情況。
- **未明確定義的語言語義：** 釐清灰色地帶，這些地帶中編譯器行為不一致，且先前未作出正式的行為決定。

詳情請參閱 [RFC][RFC 1122]！

## 詳細設計
[design]: #detailed-design

進行重大變更的流程如下（以下每個步驟都有更詳細的說明）：

0. 執行 **crater 測試**以評估變更的影響。
1. 建立一個專屬於此變更的**特殊追蹤 issue**。
2. 不要立即回報錯誤。改為**發出前向相容性 lint 警告**。
   - 有時這並不容易。請參閱下文中我們過去採用的不同技術建議。
   - 對於警告不可行的情況：
     - 回報錯誤，但盡一切努力提供有針對性的錯誤訊息，引導使用者前往追蹤 issue
     - 向所有已知受影響的 crate 提交 PR 以修正問題
       - 或者至少通知這些 crate 的維護者此問題，並引導他們前往追蹤 issue
3. 一旦變更在外部存在至少一個週期後，我們可以**穩定化該變更**，將那些警告轉換為錯誤。

最後，對於 libsyntax 中會影響插件的變更，一般政策是批次處理這些變更。詳情請見下文。

### 追蹤 issue

每個重大變更都應附有一個**專屬追蹤 issue**。此 issue 的主要內容應描述所進行的變更，重點說明使用者必須如何修正其程式碼。該 issue 應易於理解且具實用性；可以引導使用者前往 RFC 或其他 issue 以了解完整細節。此 issue 同時作為使用者提問或表達其他疑慮的場所。

下文提供這類重大變更追蹤 issue 的模板。此類 issue 應有的樣貌範例可[在此查閱][breaking-change-issue]。

該 issue 應至少標記 `B-unstable` 和 `T-compiler`。

### 追蹤 issue 模板

以下為追蹤 issue 的模板。

---------------------------------------------------------------------------

This is the **summary issue** for the `YOUR_LINT_NAME_HERE`
future-compatibility warning and other related errors. The goal of
this page is describe why this change was made and how you can fix
code that is affected by it. It also provides a place to ask questions
or register a complaint if you feel the change should not be made. For
more information on the policy around future-compatibility warnings,
see our [breaking change policy guidelines][guidelines].

[guidelines]: LINK_TO_THIS_RFC

#### What is the warning for?

*Describe the conditions that trigger the warning and how they can be
fixed. Also explain why the change was made.**

#### When will this warning become a hard error?

At the beginning of each 6-week release cycle, the Rust compiler team
will review the set of outstanding future compatibility warnings and
nominate some of them for **Final Comment Period**. Toward the end of
the cycle, we will review any comments and make a final determination
whether to convert the warning into a hard error or remove it
entirely.

---------------------------------------------------------------------------

### 發出前向相容性警告

處理重大變更的最佳方式是從發出前向相容性警告開始。這些是一種特殊類別的 lint 警告。新增前向相容性警告的方式如下。

```rust
// 1. Define the lint in `src/librustc/lint/builtin.rs`:
declare_lint! {
    pub YOUR_ERROR_HERE,
    Warn,
    "illegal use of foo bar baz"
}

// 2. Add to the list of HardwiredLints in the same file:
impl LintPass for HardwiredLints {
    fn get_lints(&self) -> LintArray {
        lint_array!(
            ..,
            YOUR_ERROR_HERE
        )
    }
}

// 3. Register the lint in `src/librustc_lint/lib.rs`:
store.register_future_incompatible(sess, vec![
    ...,
    FutureIncompatibleInfo {
        id: LintId::of(YOUR_ERROR_HERE),
        reference: "issue #1234", // your tracking issue here!
    },
]);

// 4. Report the lint:
tcx.sess.add_lint(
    lint::builtin::YOUR_ERROR_HERE,
    path_id,
    binding.span,
    format!("some helper message here"));
```

#### 實用技術

要從舊有的既存錯誤中篩選出新警告，往往頗具挑戰性。過去使用過的一種技術是：不加修改地執行舊程式碼並收集其所回報的錯誤，然後針對任何原始錯誤集合中未出現的錯誤發出警告。另一種方式是在原始程式碼執行完成後若有錯誤就中止編譯：這樣你就能確保新程式碼只會在之前沒有錯誤時才執行。

#### Crater 與 crates.io

我們應始終執行 crater 測試以評估影響。至少通知受影響 crate 的作者關於此重大變更是禮貌且體貼的做法。如果我們能提交 PR 來修正問題，那就更好了。

#### 直接發出錯誤是否可行？

對於被認為影響可以忽略不計的變更，可以直接發出錯誤。一個經驗法則是對照 `crates.io` 進行檢查：如果發現受影響的專案總計少於 10 個（**非**根錯誤數），我們可以直接發出錯誤。在這種情況下，我們仍應像之前一樣建立「重大變更」頁面，並確保錯誤訊息引導使用者前往此頁面。換句話說，一切應保持相同，只是使用者會收到錯誤而非警告。此外，我們應向受影響的專案提交 PR（理想情況下在實作變更的 PR 進入 rustc 之前）。

若影響被認為不可忽略（例如，受影響的 crate 超過 10 個），則必須使用警告（除非編譯器團隊同意在特定情況下給予特殊豁免）。若實作警告不可行，則應採取積極策略，在落地變更之前先遷移 crate，以降低受影響 crate 的數量。以下是處理此情境的一些技術：

1. 針對問題的子部分發出警告，並將新錯誤保留給你能縮小的最小案例集合。
2. 嘗試提供非常精確的錯誤訊息，建議如何修正問題並引導使用者前往追蹤 issue。
3. 也可以考慮分層修正：
   - 首先，盡可能新增警告，在繼續發出錯誤之前先讓那些警告落地。
   - 與受影響 crate 的作者合作，確保修正後的版本在修正落地*之前*就已可用，讓下游使用者能夠使用這些版本。


### 穩定化

變更完成後，我們將使用與不穩定功能相同的流程來**穩定化**該變更：

- 在新版本發布後，我們將檢視對應重大變更的未解決追蹤 issue，並提名其中一些進入**最終評論期**（FCP）。
- 此類 issue 的 FCP 持續一個週期。在週期的最後一兩週，我們將審查意見並做出最終決定：
  - 轉為錯誤：應將變更轉為硬性錯誤。
  - 回滾：應移除警告並繼續允許舊程式碼編譯。
  - 延後：尚無法決定，等待更長時間，或嘗試其他策略。

理想情況下，重大變更在最終確定之前應已落地於編譯器的**穩定分支**。

### 批次處理 libsyntax 的重大變更

由於缺乏穩定的插件，對 libsyntax 進行變更目前可能對依賴插件的生態系統造成相當大的干擾。為了減輕這種痛苦，我們通常嘗試批次處理此類變更，使其一次性發生，而非零散地進行。實際上，這意味著你應該在 PR 中加入：

    cc #31645 @Manishearth

並避免直接合併。未來我們可能會在此制定更完善的流程，但希望這只是相對暫時的狀況。

## 缺點
[drawbacks]: #drawbacks

遵循此政策可能需要大量的工作，並且會減慢變更最終確定所需的時間。然而，這與避免生態系統遭受劇烈干擾的好處相比，是完全值得的。

## 替代方案
[alternatives]: #alternatives

此政策中顯然有許多可以調整的地方：

- 取消追蹤 issue。
- 更改穩定化時程。

另外兩個明顯（且相當極端）的替代方案是：不制定政策，以及完全不進行任何重大變更：

- 完全不制定政策（如同現今的狀況）會導致對 issue 的處理方式不一致。
- 完全不進行任何重大變更將意味著 Rust 必須停止演進，否則就會相當頻繁地發布新的主要版本，造成不必要的干擾。

## 未解決的問題
[unresolved]: #unresolved-questions

N/A

<!-- -Links--------------------------------------------------------------------- -->

[RFC 1122]: https://github.com/rust-lang/rfcs/blob/master/text/1122-language-semver.md
[breaking-change-issue]: https://gist.github.com/nikomatsakis/631ec8b4af9a18b5d062d9d9b7d3d967
