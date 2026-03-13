> 本文為 [RFC 3119](https://rust-lang.github.io/rfcs/3119-rust-crate-ownership.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

# Rust crate 所有權政策

- Feature Name: none
- Start Date: 2021-05-04
- RFC PR: [rust-lang/rfcs#3119](https://github.com/rust-lang/rfcs/pull/3119)
- Rust Issue: [rust-lang/rust#88867](https://github.com/rust-lang/rust/issues/88867)


## 摘要
[summary]: #summary

針對 Rust 專案發布的 crate，制定更具明確意圖的政策，並將其應用於我們現有及未來發布的所有 crate。

## 動機
[motivation]: #motivation

目前在 rust-lang GitHub 組織下維護並發布至 crates.io 的 crate 約有一百個。這些 crate 存在的理由各有不同：有些是為了讓更廣泛的 Rust 社群使用而明確發布的，有些是 rustc（或其他工具）的內部相依套件，還有些則只是實驗性質的產物。

由於官方 Rust 團隊的背書具有一定的分量，社群成員若需區分這兩者，可能會感到困惑，也容易產生錯誤的期望。長此以往，一些從未打算廣泛使用的 crate 可能逐漸成為生態系統中的關鍵相依套件。

此外，這些 crate 的所有者並不一定明確。有些由通用的 `rust-lang-owner` crates.io 帳號所有，有些由 GitHub 團隊（例如 `rust-lang/libs`）所有，還有些則只由個人帳號所有。我們應該在這方面建立一定的一致性。

## 參考層級說明

本 RFC 一旦通過，其政策部分應發布於 <https://forge.rust-lang.org/> 的「Rust-lang Crates 政策」章節；本 RFC 將不作為最新 crate 政策的正式所在地。

### 分類

我們提出以下已發布 crate 的分類方式：

 - **刻意發布的成品（Intentional artifacts）**：這些 crate 由某個團隊（通常是 libs 團隊）刻意發布，積極維護，供外部使用者使用，並具有官方意味。範例：[libc](https://crates.io/crates/libc)
 - **內部使用（Internal use）**：這些 crate 由某個「內部用戶端」（如 rustc、crates.io、docs.rs 等）使用。其主要目的並非供外部使用者使用，但維護它們的團隊（通常是其內部用戶端的團隊）可能希望該 crate 獲得更廣泛的採用。此類別與「刻意發布的成品」之間的界線可能模糊，最終取決於團隊的目標。範例：[conduit](https://crates.io/crates/conduit)、[measureme](https://crates.io/crates/measureme)。根據是否預期以傳遞相依的形式出現，可進一步細分為兩個子類別：
    - **傳遞性刻意（Transitively intentional）**：這些是刻意發布的成品函式庫的相依套件，即使不打算被_直接_使用，也會出現在使用者的相依樹中。Rust 專案仍需處理這些 crate 中的安全性問題，就_如同_它們是「刻意發布的成品」一般。
    - **非傳遞性刻意（Not transitively intentional）**：這些是已發布二進位檔、CI 工具、標準函式庫的相依套件，或預期不會出現在使用者相依樹中的其他套件。Rust 專案可能需要在_內部_處理這些 crate 中的安全性問題，但不一定需要向更廣泛的公眾傳達這些 crate 的安全性問題。若某個 crate 的安全性問題影響到已發布的二進位檔（或 crates.io 等），仍需作為該二進位檔或網站的錯誤來處理。
 - **實驗（Experiment）**：這是某個團隊進行的實驗，旨在讓使用者試用以提供回饋（例如 API 設計方面的改進），但不承諾長期維護。範例：[failure](https://crates.io/crates/failure)
 - **已棄用（Deprecated）**：曾經是「刻意發布的成品」（或實驗/內部使用），但現在已不再是。範例：[rustc-serialize](https://crates.io/crates/rustc-serialize)
 - **佔位符（Placeholder）**：非功能性 crate，用於保留官方工具等的 crate 名稱。範例：[rustup](https://crates.io/crates/rustup)
 - **移出官方（Expatriated）**：這可能曾是「刻意發布的成品」，外部使用者仍打算使用它，但已不再具有官方性質。在這種情況下，該 crate 不再由 Rust 專案擁有或管理。範例：[rand](https://crates.io/crates/rand)

### 政策

組織中的每個 crate 都必須在 crates.io 上由至少一個團隊擁有。團隊應為此使用 `rust-lang/foo` 團隊。未被移出官方的 crate 不得以個人帳號作為所有者；若 crate 需要不屬於團隊的額外所有者，則團隊應建立一個專案小組。請注意，這並不禁止非團隊（或專案小組）成員擁有對儲存庫的維護者存取權限；它只是禁止他們_發布_。

目前，crate 不可能_僅_由一個團隊所有；在這種情況下，可以使用 `rust-lang-owner` 帳號（或由基礎設施團隊決定的類似帳號）作為臨時措施。我們應盡可能逐步淘汰此帳號，以確保每個 crate 的負責人明確。對於自動發布的 crate，可使用 `rust-lang/publish-bots` 團隊（或個別機器人帳號）來允許機器人帳號發布 crate。

組織中的每個 crate 以及未來組織中的任何 crate，都必須根據上述分類方式決定自己所屬的類別。若在註冊 crate 時不確定類別為何，或尚不希望做出決定，請選擇「實驗」。

每個已發布的 crate 都必須包含 README。README 至少必須提及主要的所有者團隊。根據其類別，crate 還需在其 README 和文件根目錄中包含以下資訊：

#### 刻意發布的成品

「刻意發布的成品」crate 可以自行選擇其承諾，但應在其說明文字中清楚表明這些承諾是什麼。若且當一個團隊有章程時，該 crate 也應在章程中被提及為刻意發布的成品。棄用刻意發布的成品不應輕率為之，且需要一個 RFC。

此類說明文字的範例如下：

> This crate is maintained by The Rust \[team\] Team for use by the wider ecosystem. This crate is post-1.0 and follows [semver compatibility](https://doc.rust-lang.org/cargo/reference/semver.html) for its APIs.

這些 crate 中的安全性問題應由安全回應工作組（Security Response WG）以適當的重視程度和謹慎的溝通方式來處理，並應[依照專案的安全政策](https://www.rust-lang.org/policies/security)回報。

#### 內部使用

「內部使用」crate 應在 README/文件頂部附近包含以下文字：

> This crate is maintained by \[team\], primarily for use by \[rust project(s)\] and not intended for external use (except as a transitive dependency). This crate may make major changes to its APIs or be deprecated without warning.

若該 crate 是刻意發布的成品函式庫的相依套件（「傳遞性刻意」），則應包含「except as a transitive dependency」這段文字。

傳遞性刻意函式庫中的安全性問題應視同刻意發布的成品來處理。

#### 實驗

「實驗」crate 應說明它們是實驗性質的。實驗 crate 可能僅打算在有限範圍內使用；因此若打算使用，應清楚說明其保證的內容。

此類說明文字的範例如下：

> This crate is maintained by \[team\] as a part of an experiment around \[thingy\]. We encourage people to try to use this crate in their projects and provide feedback through \[method\], but do not guarantee long term maintenance.

或者，對於完全不打算使用的實驗：

> This crate is maintained by \[team\] and is an internal experiment. We do not guarantee stability or long term maintenance, use at your own risk.

理想情況下，為徵求回饋而發布的實驗性 crate 應有一份可供連結的文件，列出實驗的目的、大致時程和流程。

#### 已棄用

「已棄用」crate 應在 README/文件頂部附近包含以下文字：

> This crate is deprecated and not intended to be used.

#### 佔位符

「佔位符」crate 應在其已發布的 README/文件中包含以下文字：

> This crate is a functionally empty crate that exists to reserve the crate name of \[tool\]. It should not be used.

一般而言，發布空的佔位符 crate 比透過 yanking 來保留 crate 名稱更好，這樣才有 README 幫助人們了解為何該 crate 無法使用。

#### 移出官方

目前尚不清楚除了移除所有官方性質（包括 rust-lang/foo 團隊所有者）之外，是否還應採取任何行動。目前我們只有一個此類 crate（`rand`）。

這些 crate 大體上不應被視為「團隊管理」的 crate；此類別在本 RFC 中出現，是為了完整性，以便將移出官方作為一種最終狀態來討論。

### 轉換與新 crate

團隊可自由在上述任何類別中建立新 crate；但「刻意發布的成品」crate 必須附帶一個 RFC。隨著我們逐步建立團隊章程，此項可轉換為章程變更（可能需要 RFC 或採用其自身的流程）。團隊在建立此類 crate 時，應通知 core@rust-lang.org，以便核心團隊追蹤這些 crate 並確保本政策得到執行。

隨著時間推移，團隊對某個 crate 的規劃可能會改變：實驗可能結束，crate 可能需要棄用，或者團隊可能決定發布某些東西供更廣泛使用。

一般而言，當進行此類轉換時，團隊應通知 core@rust-lang.org。

任何_從_「刻意發布的成品」轉換出去的情況都需要一個 RFC。

任何轉換為「刻意發布的成品」的情況，理想上應附帶一個 RFC，並在有章程的情況下更新團隊章程。

移出官方基本上_永遠_不應再發生，但萬一確實有必要，它也需要一個 RFC 和核心團隊的批准。若一個團隊希望停止維護某個 crate，應將其棄用，並鼓勵社群 fork 它或自行構建。儲存庫可以被轉移，但 `crates.io` 上的名稱由 Rust 專案保留，新的維護者群體需要選擇一個新的 crate 名稱。

若「傳遞性刻意」的 crate 即將被棄用，應注意確保安全性問題仍能得到處理。

其他類型之間的轉換可以隨意進行，因為它們明確清楚地表明自己缺乏強力的穩定性/維護保證。

### 應用於現有 crate

應對所有現有的潛在「官方」crate 進行審計，將其彙整成清單，並大致確定其所屬團隊和類別。

（我們已有一份包含初步審計的清單，計畫很快將其發布至本 RFC 作為範例）

有了這份清單後，我們可以聯繫各團隊，附上 crate 清單，並請求其確認分類是否準確。某些 crate 可能需要較長時間，因為團隊可能需要釐清對特定 crate 的意圖。

然後，與團隊合作，對其文件進行相應修改。我們還確保所有 crate 都有適當的 `rust-lang/teamname` GitHub 所有者，並從所有者清單中移除個人帳號。

對於被廣大社群直接使用的 crate，若我們最終將其分類為「刻意發布的成品」以外的類別，應嘗試向社群宣布這一「變更」。雖然這些 crate 並未做出任何正式承諾，但模糊的官方感可能讓人們誤以為存在承諾，我們至少應嘗試糾正這一點，以免持續誤導人們。是否需要這樣做以及如何進行，可由各團隊自行決定。

這項工作的大部分可以並行進行，無需一次全部完成。

## 缺點
[drawbacks]: #drawbacks

這是大量的工作，但隨著我們朝著更有意識地構建專案結構邁進，這很可能是必要的工作。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

另一個替代方案主要是維持現狀。隨著我們新增越來越多的 crate，這將變得越來越難以為繼；內部 crate 成為生態系統所依賴的意外成品，這種風險將持續存在。

另一個替代方案是要求各團隊在其 crate 中清楚說明所提供的支援程度，而不標準化流程。這可能行得通，但可能導致跨團隊的可讀性較差，且更難追蹤。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

 - 我們應如何處理移出官方的 crate？
 - 是否有任何缺少的類別？
 - 各類別的說明文字應該是什麼？我們應強制規定特定的說明文字，還是只要求傳達大致概念並允許一定彈性？
