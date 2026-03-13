> 本文為 [RFC 2834](https://rust-lang.github.io/rfcs/2834-cargo-report-future-incompat.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2019-12-10
- RFC PR: [rust-lang/rfcs#2834](https://github.com/rust-lang/rfcs/pull/2834)
- Rust Issue: [rust-lang/rust#71249](https://github.com/rust-lang/rust/issues/71249)

## 概述
[summary]: #summary

Cargo 應該提醒開發者，其上游相依套件觸發了未來不相容性警告（future-incompatibility warnings）。即使這些警告已被抑制（例如透過 cap-lints 或 `#[allow(..)]` 屬性），Cargo 仍應列出這些相依套件。

Cargo 還可以額外提供建議，指引下游 crate 的維護者如何處理此問題（本 RFC 不指定也不強制規定具體的處理方式）。

## 動機
[motivation]: #motivation

來自 [rust-lang/rust#34596][]：

> 如果你維護了一個被廣泛使用的函式庫，但目前並未積極使用它，你可能不會注意到它將在未來版本中編譯失敗——更糟的是，你的使用者也不會發現，因為 cargo 在將你的函式庫作為相依套件建置時，會限制 lint 等級。

[rust-lang/rust#34596]: https://github.com/rust-lang/rust/issues/34596

目前，cargo 在將函式庫作為相依套件建置時，會限制 lint 等級（cap lints）。這個行為包含了未來不相容性的 lint。

以下以一個持續性範例說明：假設我們有一個 crate `unwary`，它上游相依了 `brash`，而 `brash` 有程式碼觸發了未來不相容性的 lint——在此範例中，是對 packed field 的借用 `&x.data.0`（參見 [rust-lang/rust#46043][]，「safe packed borrows」）。

[rust-lang/rust#46043]: https://github.com/rust-lang/rust/issues/46043

如果 `brash` 是 `unwary` 的非路徑相依套件，那麼建置 `unwary` 時，會在診斷輸出中抑制與 `brash` 相關的警告，因為建置 `brash` 時，`rustc` 的呼叫會加上 `--cap-lints=allow`。這意味著未來版本的 Rust 將無法編譯 `unwary` 專案，而 `unwary` 的開發者完全不會收到任何警告。

目前行為的範例（此時 `brash` 是 `unwary` 的非路徑相依套件）：

```
crates % cd unwary
unwary % cargo build                                                # no warning issued about problem in the `brash` dependency.
   Compiling brash v0.1.0
   Compiling unwary v0.1.0 (/tmp/unwary)
    Finished dev [unoptimized + debuginfo] target(s) in 0.30s
unwary % cd ../brash
brash % cargo build                                                 # (but a `brash` developer will see it when they build.)
   Compiling brash v0.1.0 (/tmp/brash)
warning: borrow of packed field is unsafe and requires unsafe function or block (error E0133)
  --> src/lib.rs:13:9
   |
13 | let y = &x.data.0;
   |         ^^^^^^^^^
   |
   = note: `#[warn(safe_packed_borrows)]` on by default
   = warning: this was previously accepted by the compiler but is being phased out; it will become a hard error in a future release!
   = note: for more information, see issue #46043 <https://github.com/rust-lang/rust/issues/46043>
   = note: fields of packed structs might be misaligned: dereferencing a misaligned pointer or even just creating a misaligned reference is undefined behavior
    Finished dev [unoptimized + debuginfo] target(s) in 0.30s
brash %
```

Cargo 傳遞 `--cap-lints=allow` 給上游相依套件是有充分理由的，這在 [Rust RFC 1193][] 以及 [rust-lang/rust#59658][] 的討論串中有所討論。對於未來不相容性的 lint 而言，由於這類警告對 crate 長期可用性的影響更為嚴重，我們需要向 `unwary` 的維護者提供某種回饋。

但這個回饋不應該僅僅是 `brash` 的原始診斷輸出！像 `unwary` 這樣的 crate 開發者，在短期內通常無法對上游 crate 發出的警告採取任何行動：

 * （`unwary` 的開發者確實可以向 `brash` 提交 issue，甚至貢獻修正程式碼，但在 `brash` 的維護者發布新版本之前，這並不能立即解決問題。）

因此，從 `unwary` 維護者的角度來看，建置上游 `brash` 所產生的診斷訊息通常只是雜訊。

[Rust RFC 1193]: https://github.com/rust-lang/rfcs/blob/master/text/1193-cap-lints.md

[rust-lang/rfcs#1193]: https://github.com/rust-lang/rfcs/pull/1193

[rust-lang/rust#59658]: https://github.com/rust-lang/rust/issues/59658

[rust-lang/rust#27260]: https://github.com/rust-lang/rust/pull/27260

[rust-lang/cargo#1830]: https://github.com/rust-lang/cargo/pull/1830

因此，我們希望繼續為上游相依套件傳遞 `--cap-lints=allow`。但我們也希望 `rustc` 能透過某種管道告知 `cargo` 何時觸發了未來不相容性的 lint，並希望 `cargo` 能提供一份簡明的觸發報告。

本 RFC 建議將這份回饋以摘要的形式，附加在 cargo 完成 `unwary` 建置的末尾，如下方說明所示。

此外，我們希望回饋能提供指引，說明 `unwary` 的維護者可以如何解決這個問題。以下是一些額外指引的可能形式：

 * cargo 可以回應未來不相容性的信號，查詢本地索引以確認是否有上游 crate 的更新版本可用。如果有更新版本，可以建議使用者升級。如果升級可以透過 `cargo update` 完成，輸出訊息也可以順便建議這個指令。

   （這只是一個啟發性的做法，並不會嘗試預先確認新版本是否真的解決了問題。）

   這個想法的進一步改進是：如果 cargo 不在「離線模式」下執行，可以查詢 `crates.io` 本身。但在實務上，查詢本地索引可能就已經足夠了。

 * Cargo 可以建議 `unwary` 的維護者在觸發未來不相容性警告的上游 crate 的原始碼儲存庫中提交 bug（或搜尋已提交的 bug）。（也就是說，`brash` 的作者可能並不知道這個問題；例如，如果他們最後一次更新 crate 的時間早於該 lint 被部署到 Rust 編譯器之前。）

 * `rustc` 本身可以為每個未來不相容性的 lint 內嵌具體的時程，說明 Rust 開發者何時會將該 lint 轉為硬性錯誤。這將讓 `unwary` 的維護者了解，在被迫處理該問題（例如向上游提交 PR，或切換到 `brash` 的 fork 等）之前，還有多少時間。


## 指南級說明
[guide-level-explanation]: #guide-level-explanation

在 cargo 完成 crate 及其上游相依套件的編譯後，可能會在末尾附加一個關於*未來不相容性*的最終警告。

未來不相容性（future incompatibility）是指已排定在未來某個 Rust 版本中被移除的程式碼模式。此類程式碼模式通常是可能表現出未定義行為（即不健全）或沒有明確語意的構造，但由於已廣泛使用，因此在被移除前需要一段寬限期。

如果任何 crate 或其上游相依套件的程式碼觸發了未來不相容性警告，但整體編譯沒有發生錯誤，那麼 cargo 將在編譯結束時報告所有具有未來不相容性的 crate 實例。在可能的情況下，此報告會包含我們預期 Rust 將停止編譯相關程式碼的未來日期或版本號。

範例：

```
crates % cd unwary
unwary % cargo build
   Compiling brash v0.1.0
   Compiling bold v0.1.0
   Compiling rash v0.1.0
   Compiling unwary v0.1.0
    Finished dev [unoptimized + debuginfo] target(s) in 0.30s

    warning: the crates brash, bold, and rash contain code that will be rejected by a future version of Rust.
    note: the crate rash will stop compiling in Rust 1.50 (scheduled for February 2021).
    note: to see what the problems were, invoke `cargo describe-future-incompatibilities`
unwary %
```

如果目前 crate 的相依圖中包含同一個 crate 的多個版本，且該 crate 出現在最終報告中，則報告應包含是哪個版本（或哪些版本）導致 lint 觸發。

執行 `cargo describe-future-incompatibilities` 指令，將讓 cargo 查詢上次建置所快取的資訊，並印出更詳細的診斷訊息：

```
unary % cargo describe-future-incompatibilities
The `brash` crate currently triggers a future incompatibility warning with Rust,
with the following diagnostic:

> warning: borrow of packed field is unsafe and requires unsafe function or block (error E0133)
>   --> src/lib.rs:12:9
>    |
> 12 | let y = &x.data.0; // UB, also future-compatibility warning
>    |         ^^^^^^^^^
>    |
>    = note: `#[warn(safe_packed_borrows)]` on by default
>    = warning: this was previously accepted by the compiler but is being phased out; it will become a hard error in a future release!
>    = note: for more information, see issue #46043 <https://github.com/rust-lang/rust/issues/46043>
>    = note: fields of packed structs might be misaligned: dereferencing a misaligned pointer or even just creating a misaligned reference is undefined behavior


The `bold` crate currently triggers a future incompatibility warning with Rust,
with the following diagnostic:

> warning: private type `foo::m::S` in public interface (error E0446)
>  --> src/lib.rs:5:5
>   |
> 5 |     pub fn f() -> S { S }
>   |     ^^^^^^^^^^^^^^^^^^^^^
>   |
>   = note: `#[warn(private_in_public)]` on by default
>   = warning: this was previously accepted by the compiler but is being phased out; it will become a hard error in a future release!
>   = note: for more information, see issue #34537 <https://github.com/rust-lang/rust/issues/34537>


The `rash` crate currently triggers a future incompatibility warning with Rust,
with the following diagnostic:

> error: defaults for type parameters are only allowed in `struct`, `enum`, `type`, or `trait` definitions.
>  --> src/lib.rs:4:8
>   |
> 4 | fn bar<T=i32>(x: T) { }
>   |        ^
>   |
>   = note: `#[deny(invalid_type_param_default)]` on by default
>   = warning: this was previously accepted by the compiler but is being phased out; it will become a hard error in a future release!
>   = note: for more information, see issue #36887 <https://github.com/rust-lang/rust/issues/36887>
```

如此一來，想要瞭解問題的開發者有辦法獲得更多資訊，而不會讓所有人的診斷輸出都充斥著他們在本地開發中無法使用的資訊。


重新建置 `unwary` 時，即使上游相依套件沒有被重新建置，報告仍然會被輸出。

範例：

```
unwary % touch src/main.rs
unwary % cargo build
   Compiling unwary v0.1.0
    Finished dev [unoptimized + debuginfo] target(s) in 0.30s

    warning: the crates brash, bold, and rash contain code that will be rejected by a future version of Rust.
    note: the crate rash will stop compiling in Rust 1.50 (scheduled for February 2021).
unwary %
    note: to see what the problems were, invoke `cargo describe-future-incompatibilities`
```

為了保持使用者體驗的一致性，即使根 crate 本身是不相容 lint 的唯一觸發者，我們也應該在末尾輸出相同的警告。

```
crates % cd brash
brash % cargo build
   Compiling brash v0.1.0 (/tmp/brash)
warning: borrow of packed field is unsafe and requires unsafe function or block (error E0133)
  --> src/lib.rs:13:9
   |
13 | let y = &x.data.0;
   |         ^^^^^^^^^
   |
   = note: `#[warn(safe_packed_borrows)]` on by default
   = warning: this was previously accepted by the compiler but is being phased out; it will become a hard error in a future release!
   = note: for more information, see issue #46043 <https://github.com/rust-lang/rust/issues/46043>
   = note: fields of packed structs might be misaligned: dereferencing a misaligned pointer or even just creating a misaligned reference is undefined behavior
    Finished dev [unoptimized + debuginfo] target(s) in 0.30s

    warning: the crate brash contains code that will be rejected by a future version of Rust.
brash % cargo build
    Finished dev [unoptimized + debuginfo] target(s) in 0.00s

    warning: the crate brash contains code that will be rejected by a future version of Rust.
    note: to see what the problems were, invoke `cargo describe-future-incompatibilities`
brash %
```

如你所預期的，如果沒有發出未來不相容性警告，則 `cargo` 的輸出與現今沒有任何變化。範例：

```
crates % cd unwary
unwary % cargo build
   Compiling brash v0.2.0
   Compiling bold2 v0.1.0
   Compiling unwary v0.2.0
    Finished dev [unoptimized + debuginfo] target(s) in 0.30s
unwary %
```

在此，unwary crate 已更新了其 `brash` 的版本，切換到 `bold2`（`bold` 的 fork），並將其內部對 `rash` 的使用替換為一些本地程式碼，從而完全消除了所有目前的未來不相容性 lint 觸發。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

如上所述，我們希望繼續抑制對上游相依套件的正常 lint 檢查。因此，Cargo 將繼續為非路徑上游相依套件傳遞 `--cap-lints=allow`。

同時，我們希望盡量減少對現有 Rust 使用者的干擾。

因此，與 lint 直接互動的旗標（如 `-Dwarnings`）的行為，不會因本 RFC 而改變。

以 `unwary` 的持續性範例來說：
  * 執行 `cargo rustc -- -Dwarnings` 或 `RUSTFLAGS=-Dwarnings cargo build` 時，`rustc` 的呼叫方式與現今相同，且每次 `rustc` 呼叫所輸出的診斷集合也與現今各個情況相同。
  * 因此，下游 `brash` 非路徑相依套件中的警告 lint 仍然會被限制，而與該 `rustc` 呼叫相關的未來不相容性警告將被隱藏。
  * 當 `cargo` 在建置末尾輸出未來不相容性報告，並報告 `brash` 包含將被未來版本的 Rust 拒絕的程式碼時，此報告*不是* lint，且*不*與 `-Dwarnings` 互動。
  * 總結：當你將 `-Dwarnings` 傳遞給 `rustc` 時，收到未來不相容性報告*不會*導致建置失敗。

然而，Rust 編譯器的行為*確實*會有些許改變。即使啟用了 `--cap-lints=allow`，我們也需要 Cargo 知道何時觸發了未來不相容性的 lint。

Cargo 與 Rust 編譯器之間的職責劃分可能有點微妙：

Rust 編譯器（`rustc`）的職責：

  * `rustc` 必須區分未來不相容性的 lint（參見 [PR #59658："Minimum Lint Levels"][rust-lang/rust#59658]）與其他預計永遠只會是警告的 lint。

  * `rustc` 需要有一種新的操作模式——本 RFC 稱之為*未來不相容性檢查模式*——在此模式下，無論是否同時設定了 `--cap-lints=allow`，它都會檢查未來不相容性 lint 的實例。

    * 在未來不相容性檢查模式下，`rustc` 還需要檢查這些 lint，*無論*程式碼是否在該 lint 的 `#[allow(..)]` 屬性範圍內。

    * 在未來不相容性檢查模式下，診斷本身的*輸出*仍然可以按照 `--cap-lints=allow` 或 `#[allow(..)]` 屬性的規定被靜默。

    * 也就是說，這些旗標和標注應被 `rustc` 解讀為靜默診斷報告，但*不*靜默關於 crate 原始碼中存在某個 lint 觸發實例的回饋。

    * 未來不相容性檢查模式旨在解決 [rust-lang/rust#34596][] 問題的主要部分。

Cargo 的職責：

  * Cargo 負責以啟用未來不相容性檢查模式的方式呼叫 `rustc`。無論在編譯 crate 時是否同時傳遞了 `--cap-lints=allow`，此呼叫模式都*一律*使用。

  * Cargo 負責擷取來自未來不相容性檢查模式的任何輸出，並在整個建置結束時加以彙總。

  * Cargo 負責將每個 crate 的未來不相容性狀態記錄儲存在 `target/` 目錄的某處，以便在根 crate 的後續重新建置中，無需重新建置 crate 也能輸出相同的報告。

  * Cargo 負責向使用者建議解決問題的方法。本 RFC 並未強制規定構建此類建議的具體方式，但提出了一些想法作為[未來可能性][future-possibilities]。

### 實作策略：善用 JSON 錯誤格式

實作上述職責劃分且不干擾*非 cargo* 的 `rustc` 使用情境，最簡潔的方式可能是進行以下變更：

 * `rustc` 應將 `--error-format=json` 視為應該為該 crate 輸出未來不相容性摘要報告的信號。

擴充 `rustc` 的 JSON 輸出以包含一筆新的紀錄（記載在編譯給定 crate 時所觸發的任何未來不相容性 lint），相對容易實作。

 * 然而，本 RFC 並*不規定*此實作策略的選擇。（其他選項包括：使用某個環境變數來選擇加入 `rustc` 輸出的變更，或讓 `rustc` 將未來不相容性的後設資料輸出到檔案系統。）

部分（但非全部）未來不相容性的 lint 將有具體的時程，規定何時應成為硬性錯誤。（本 RFC 不指定此類時程的建立細節或需滿足的限制；只是設定它們*將*透過某種方式建立。）每個未來不相容性 lint 的後設資料應包含預計成為硬性錯誤的 Rust 版本（若已知）。

 * 這增加了使用 JSON 格式診斷的動機：JSON 紀錄更易於擴充，因此能以穩健的方式支援新增此類回饋。

由於 `cargo` 預計在上游相依套件未重新建置的情況下仍繼續輸出報告，Cargo 將在檔案系統的 `target/` 目錄中，為每個 crate 儲存一份未來不相容性狀態的紀錄。（就目前而言，這應該是一個微不足道的限制：nightly 頻道的 Cargo 已經在本地快取了建置上游路徑相依套件時發出的警告。）


### 煩擾程度調節

在問題解決之前，每次 cargo 呼叫都輸出警告，對某些使用者來說可能過於頻繁。

特別是，某些人在短期內可能沒有條件解決被標記的問題。

為了讓使用者可以選擇不在每次建置時都收到未來不相容性問題的警告，本 RFC 提議擴充 `.cargo/config` 檔案，新增一些鍵值，讓使用者可以微調 cargo 輸出報告的頻率。例如：

```
[future_incompatibility_report]
# This setting can be used to reduce the frequency with which Cargo will report
# future incompatibility issues.
#
# The possible values are:
# * "always" (default): always emit the report if any future incompatibility
#                       lint fires,
# * "never": never emit the report,
# * "post-cargo-update": emit the report the first time we encounter a given
#                         future incompatibility lint after the most recent
#                         `cargo update` run for a crate,
# * "daily": emit the report the first time any particular lint fires each day,
# * "weekly": emit the report the first time any particular lint fires
#             each week (starting from Monday, following ISO 8601),
# * "lunar": emit the report the first time any particular lint fires every
#            four weeks. (We recommend using this value in tandem with
#            an IDE that presents the current phase of the moon in its UI.)
frequency = "always"

# This allows a further fine-tuning for lints that have been given an
# explicit schedule for when they will be turned into hard errors.
#
# If false, such scheduled lints are treated the same as unscheduled ones.
#
# If true, such scheduled lints issue their report more frequently
# as time marches towards the release date when the warning becomes an error.
#
# Specifically,
# * 6 weeks before that release, the report is emitted at least once per week,
# * 2 weeks before that release, the report is emitted on every build.
#
# (Note that a consequence of the above definition, this value of this setting
# has no effect if the `future_incompat_report_frequency` is "always".)
telescoping_schedule = true
```

（本 RFC 並未實際規定上述鍵值的確切集合。我們信任 Cargo 團隊來決定向使用者公開的適當調節旋鈕。）

### 政策問題

我們可能不希望盲目地將所有 lint 轉換為使用此系統。此處建議的機制可能不適合目前在 Rust 儲存庫中被歸類為 `C-future-incompatility` 的每一個 lint。這個決定是相關團隊的政策事項，而此類政策的形式超出了本 RFC 的範疇。

無論政策採取何種形式，值得注意的是：遇到上游未來不相容性問題的使用者，可能既沒有空閒時間，也沒有外部開發資源可以動用。rustc 的開發者在決定*何時*應開始透過此機制報告未來不相容性的 lint 時，需要謹慎。

 * 如果我們的主要目標是盡量減少使用者對我們的工具和生態系統的挫折感，那麼特定 lint 的未來不相容性報告，應該在 crate 生態系統的大部分都有了新的修正版本之後，才開始啟用。換句話說，我們應該致力於達成一種穩定狀態：使用者對未來不相容性報告的典型回應，是執行 `cargo update`，或請求合併一個已存在的 PR。

## 缺點
[drawbacks]: #drawbacks

如上所述的變更需要同時修訂 `rustc` 和 `cargo`，協調起來可能有些棘手。

本 RFC 建議一種兩端變更相對鬆散耦合的方式：使用 `--error-format=json` 將啟用未來相容性檢查模式。這避免了需要在 `rustc` 中新增一個穩定的命令列旗標；但對於任何使用 `--error-format=json` 的非 cargo `rustc` 客戶端而言，這也可能是一個令人困惑的編譯器語意變更。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 不需要任何改變？

有些人認為「我們目前的方法」一直運作良好，因此無需在此進行任何變更。然而，我的反論是：我們之所以到目前為止還不需要解決這個問題，唯一的原因是編譯器和語言團隊被迫在將現有未來不相容性 lint 轉為硬性錯誤時非常保守，因為這類轉換需要付出大量精力（很大程度上**正是因為**此處描述的問題）。

在編譯器和語言團隊將此類 lint 轉為硬性錯誤的案例中，團隊花費了大量時間透過 crater 評估破壞情況，然後處理這些破壞。此處建議的變更，有望鼓勵更多*編譯器和語言團隊以外的* Rust 使用者來解決未來相容性的破壞問題。

### 有更簡單的方法嗎？

人們可能會問：本 RFC 是否過度設計？難道沒有更簡單的方式來解決這個問題嗎？

以下是我嘗試列舉對我而言顯而易見的簡單解決方案。我們將看到，這些方法都有嚴重的缺點。

#### 能只在 Cargo 中實作嗎？

在實作上，我們可以避免嘗試修改 `rustc` 本身，而將實作隔離在 `cargo` 中。我能想到的主要方式是停止傳遞 `--cap-lints=allow`，然後讓 Cargo 擷取編譯器的所有診斷輸出，並對其進行後處理以確定哪些 lint 是未來不相容性的警告。然而，這有幾個問題：

 * 它很脆弱，因為它依賴 Cargo 對編譯器診斷輸出進行後處理。

 * 它效率低下，因為編譯器現在將始終對 crate 的所有相依套件執行所有 lint 檢查，但我們只關心一小部分的 lint。

 * 它不夠充分，因為它只處理 `--cap-lints` 的情況；它無法捕捉上游相依套件在原始碼中使用 `#[allow(..)]` 屬性來規避警告的情況。

   * 如果我們透過無條件地修改 `rustc`，使其始終輸出關於未來不相容性的回饋（無論 `--cap-lints=allow` 還是 `#[allow(..)]`），來解決這個不足，那可能會讓那些期望這些旗標/標注能保持診斷輸出安靜的人感到不滿。

   * （換句話說，這會是「編譯器不聽我的！」的情況。）

   * 這就是為什麼本 RFC 提議 `--cap-lints=allow` 和 `#[allow(..)]` 應繼續靜默這些旗標和標注所列出的 lint 的診斷報告，並將回饋僅限於最終警告的形式，如「the crate brash contains code that will be rejected by a future version of Rust.」

#### 能只在 Rust 中實作嗎？

PR [rust-lang/rust#59658][]「Minimum Lint Levels」在編譯器中實作了一個解決方案，將未來不相容性的 lint 標記為特殊情況，使其不會被 `--cap-lints` 或 `#[allow(..)]` 靜默。該 PR 的討論中描述了許多問題；本質上，人們擔心會被下游開發者實際上無能為力的 lint 訊息淹沒。

該 PR 的討論最終得出結論：可能可以重新設計，透過為每個相依套件只報告一個 lint 實例（而不是對該相依套件中每個觸發 lint 的*表達式*都產生一個單獨的診斷）來減少干擾量。

 * 後者確實是對 [PR 59658][rust-lang/rust#59658] 的改進，但仍不是理想的使用者體驗。本 RFC 所建議的變更刻意將未來不相容性 lint 的出現與正常診斷分開處理：這是值得 Cargo 特別對待的嚴重事件，例如可以進行線上查詢以確認是否存在該 crate 的更新版本。我們希望讓開發者盡可能輕鬆地修復這些問題，而要做到這一點，需要 Cargo 的幫助。

 * 我們完全有可能希望推進最小 lint 等級，獨立於本 RFC。那裡提出的機制與我在此提出的不衝突；我只是說，它不足以解決眼前的問題。

### 擴充 cap-lints 是否更好？

本 RFC 的一個撰寫目標是盡量減少對 Rust 生態系統的影響。因此，它不改變預設輸出錯誤格式的行為，而是善用 `--error-format=json`。但這可能是一種過於微妙的方式。

另一種仍能盡量減少影響的方式，是擴充 `--cap-lints` 的階層，使其看起來像這樣：

```
allow
warn-future-incompat
warn
deny-future-incompat
deny
```

現在，傳遞 `--cap-lints=warn-future-incompat` 將意味著允許（不發出警告）所有非未來不相容的 lint，並對未來不相容的 lint 發出警告。

同樣地，`--cap-lints=deny-future-incompat` 將意味著對所有非未來不相容的 lint 發出警告，並對未來不相容的 lint 報錯。

最後（也是最關鍵的），我們將把 `cargo build` 的預設值改為 `cap-lints=warn-future-incompat`。如此一來，開發者預設就能更直接地被告知其相依套件中的未來不相容性。

我選擇不在本 RFC 提出的設計中採用這種方式，因為我懷疑它會遭遇與 ["minimum lint levels"][rust-lang/rust#59658] 相同的問題：它會呈現出一堆開發者無法立即在本地解決的診斷。（然而，這仍然可能是一個值得新增到 `rustc` 和 `cargo` 的合理功能！）

## 先前技術
[prior-art]: #prior-art

據我所知，沒有，但我樂於受教。

（Python 在從 Python 2 遷移到 Python 3 的過程中是否做過類似的事情？我短暫地進行了一些網路搜尋，但沒有找到多少有用的資訊。）

## 未解決的問題
[unresolved-questions]: #unresolved-questions

cargo 本身也有未來不相容性的警告，例如在 [rust-lang/cargo#6313 (comment)][cargo 6313 comment] 中討論的那些。我認為加入對此類 lint 的支援不需要太多工夫，但我尚未明確處理或認真研究過這個問題。

[cargo 6313 comment]: https://github.com/rust-lang/cargo/issues/6313#issuecomment-505626509

### 實作問題

* 使用 `--error-format=json` 作為將 `rustc` 切換到未來不相容性檢查模式的方式是否合理？

  * 此策略的一個變體：我們可以使用 `rustrc` 的 `--json CONFIG` 選項，作為 `cargo` 選擇加入此功能的方式。這樣一來，已經使用 `--error-format=json` 的客戶端就不需要知道這個變更。

## 未來可能性
[future-possibilities]: #future-possibilities

我預見本 RFC 的主要後續工作，是 Cargo 就這些問題所給予的回饋內容。

Cargo 負責向使用者建議他們如何解決未來不相容性 lint 的實例。

以下是一些建議的想法。

### 查詢 crate 的更新版本或替代版本

當 crate 觸發未來不相容性警告時，Cargo 可以在 crates.io 上尋找相依套件的更新版本。

範例：

```
crates % cd unwary
unwary % cargo build
   Compiling brash v0.1.0
   Compiling bold v0.1.0
   Compiling rash v0.1.0
   Compiling unwary v0.1.0
    Finished dev [unoptimized + debuginfo] target(s) in 0.30s

    warning: the crates brash, bold, and rash contain code that will be rejected by a future version of Rust.
    note: the crate rash will stop compiling in Rust 1.50 (scheduled for February 2021).
    note: newer versions of bold and rash are available; upgrading to them via `cargo update` may resolve their problems.
unwary %
```

這個建議僅涵蓋升級到更新版本。但在 crates.io 本身更多的幫助下，我們甚至可以更進一步：可以建議上游 crate 的潛在 *fork*，讓使用者考慮切換。這在處理廢棄軟體時可能很有用。

### 建議提交 bug 報告

如果觸發 lint 的 crate 沒有更新版本可用，Cargo 可以輸出一個使用者可以向上游 crate 提交的 bug 報告模板。

範例：

```
crates % cd unwary
unwary % cargo build
   Compiling brash v0.1.0
   Compiling unwary v0.1.0
    Finished dev [unoptimized + debuginfo] target(s) in 0.30s

    warning: the crate brash contains code that will be rejected by a future version of Rust.
    note: the following gist contains a bug report you might consider filing with the maintainer of brash.
          https://gist.github.com/pnkfelix/ae03d3ea95160fb71a797b15e05f8d49
unwary %
```

在此範例中，模板被發布到 `gist`（此 gist 使用我自己的 GitHub 帳號；說實話，我不確定我們是否能以這種方式從 cargo 匿名發布 gist，但我們應該能找到*某個* pastebin 服務來用於此目的）。

為了方便參考，以下是位於上述 gist URL 的文字：

> This crate currently triggers a future incompatibility warning with Rust.
>
> In src/lib.rs:13:9, there is the following code:
>
> ```rust
> let y = &x.data.0;
> ```
>
> This causes `rustc` to issue the following diagnostic, from https://github.com/rust-lang/rust/issues/46043
>
> ```
> warning: borrow of packed field is unsafe and requires unsafe function or block (error E0133)
>   --> src/lib.rs:13:9
>    |
> 13 | let y = &x.data.0;
>    |         ^^^^^^^^^
>    |
>    = note: `#[warn(safe_packed_borrows)]` on by default
>    = warning: this was previously accepted by the compiler but is being phased out; it will become a hard error in a future release!
>    = note: for more information, see issue #46043 <https://github.com/rust-lang/rust/issues/46043>
>    = note: fields of packed structs might be misaligned: dereferencing a misaligned pointer or even just creating a misaligned reference is undefined behavior
> ```
>
> Since this construct is going to become a hard error in the future, we should eliminate occurrences of it.

這個想法的進一步改進：如果我們確實開始建議 bug 報告模板，那麼 Cargo 也可以在該 crate 的儲存庫上*搜尋*描述與模板相符的 issue，並建議使用者檢查該 bug 報告以了解其目前狀態，而不是向上游 crate 提交一個新的 bug——這對那些維護者來說可能很煩人。
