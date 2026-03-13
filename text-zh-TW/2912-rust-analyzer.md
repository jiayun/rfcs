> 本文為 [RFC 2912](https://rust-lang.github.io/rfcs/2912-rust-analyzer.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: (fill me in with a unique ident, `my_awesome_feature`)
- Start Date: 2020-04-20
- RFC PR: [rust-lang/rfcs#2912](https://github.com/rust-lang/rfcs/pull/2912)
- Rust Issue: [rust-analyzer/rust-analyzer#4224](https://github.com/rust-analyzer/rust-analyzer/issues/4224)

## 摘要
[summary]: #summary

本 RFC 提出了一項將 rust-analyzer 採納為 Rust 官方 LSP 實作的計劃。過渡至 rust-analyzer 將分幾個階段進行：

* **回饋階段** -- 鼓勵使用者試用 rust-analyzer 並回報問題
* **棄用期** -- 宣告 RLS 已棄用，並鼓勵使用者遷移至 rust-analyzer
* **最終過渡** -- 停止支援舊版 RLS

如下文所述，rust-analyzer 目前面臨的一個主要問題是它與 rustc 共用的程式碼非常少。為避免造成難以維護的負擔，本 RFC 提議提取共用函式庫，供 rustc 與 rust-analyzer 雙方使用（即「函式庫化」），最終應使 rustc 與 rust-analyzer 成為共用程式碼庫的兩個前端。

## 動機
[motivation]: #motivation

### 現狀：RLS 與 rust-analyzer

目前，希望使用支援 Microsoft 語言伺服器協定（LSP）之編輯器的 Rust 使用者有兩種選擇：

* 使用 RLS，即 Rust 語言的官方 IDE 專案。
* 使用 rust-analyzer，這是一個較具實驗性的非官方專案，近期正逐漸受到重視。

理想情況下，我們希望集中精力支援單一實作。

### 架構分歧：save-analysis 與按需查詢

這兩個專案之間的關鍵技術差異在於，RLS 是圍繞 rustc 的「save-analysis」資料所設計的，這基本上意味著編譯器在編譯完成後，可以將它所編譯的程式碼的各種資訊傾印至檔案中。這些檔案可由 RLS 載入，用於顯示錯誤、處理跳躍至定義等各種功能。這種架構的優點在於它建立在 rustc 本身之上，因此通常是最新且準確的。然而，產生 save-analysis 檔案速度較慢，且這種架構不被認為適合處理如自動補全這類對延遲有高要求的功能。

相較之下，rust-analyzer 以完全增量、按需的方式重新實作了 Rust 編譯器。這與 rustc 一直在緩慢演進的架構方向相同。這種架構能帶來更快的回應時間，原則上也能處理如完全型別正確的自動補全等功能。然而，由於 rust-analyzer 尚未完整，目前它還無法提供幾項關鍵功能，例如回報錯誤或精確的「尋找所有使用位置」。

即使處於目前的實驗性階段，許多使用者仍能從 rust-analyzer 中獲益。許多使用者將其用於日常 IDE 開發，它對於大型程式碼庫（如編譯器本身）尤為有用。

### 待解決的挑戰

目前有幾項我們希望改進的問題：

* 我們希望集中精力支援一個 LSP 伺服器，而不是同時維護 RLS 和 rust-analyzer。
    * 此外，長期以來的目標是採用類似 rust-analyzer 所使用的查詢式架構。
* 我們希望（最終）避免維護兩個 Rust 編譯器實作，一個在 rustc，另一個在 rust-analyzer。
* 我們希望償還編譯器內部的技術負債，並使其更易於接觸。
    * 為此，我們一直在致力於建立獨立函式庫，例如 miri 或 chalk。具有更強 API 邊界的較小函式庫不僅更易於理解，也為人們參與編譯器開發提供了更便捷的途徑。

然而，在從現有 RLS 設置過渡至 rust-analyzer 的過程中，我們必須謹慎避免造成使用者困惑。特別是，我們希望讓「管理編輯器」的體驗對以下兩類使用者都能順暢：

* 現有的 RLS 使用者（需要從 RLS 遷移至 rust-analyzer），以及
* 新的 Rust 使用者（需要首次尋找並安裝 rust-analyzer）。

### 獨立目標：透過「函式庫化」使編譯器更易於接觸

獨立於 IDE 需求，編譯器團隊一直在推動「函式庫化」的過程，即將 rustc 從單體式程式碼庫轉換為具有明確定義函式庫和相對穩定 API 邊界的架構。您可以在 [2019-09-13 的設計會議][2019-09-13]中找到更多詳情。最終目標是讓 rustc 和 rust-analyzer 都成為圍繞相同核心程式碼庫的輕量包裝，同時透過定義明確、可獨立學習的模組來提升 rustc 程式碼庫的可及性。

[2019-09-13]: https://rust-lang.github.io/compiler-team/minutes/design-meeting/2019-09-13-rust-analyzer-and-libraryification/

截至目前，rust-analyzer 和 rustc 共用同一個詞法分析器，該分析器已作為此過程的一部分從 rustc 中提取。與此同時，rust-analyzer 依賴 [chalk] 進行特徵求解，而將 chalk 整合至 rustc 以共用特徵求解器的工作也正在進行中。類似地，我們也在致力於[提取用於表示型別的共用函式庫][chalk-ty]。

[chalk]: https://github.com/rust-lang/chalk
[chalk-ty]: https://rust-lang.github.io/compiler-team/minutes/design-meeting/2020-03-12-shared-library-for-types/

### 觀察：批次編譯與 IDE 的需求並不總是相同

我們長期以來的一項觀察是，批次編譯與 IDE 互動的需求有些不同。我們希望盡可能共用程式碼，但也可能希望對某些方面進行專門化處理。

例如，編譯器目前會對所有型別進行暫存（intern），並在編譯結束時一次性釋放。這種方式效率極高，但對於長期運行的行程未必合適，因為隨著時間推移可能導致記憶體用量極高。相較之下，IDE 可能傾向於使用不同的策略，例如參考計數或甚至垃圾回收。

同樣地，在 rustc 中，我們一直在朝著一種模型演進：查詢之間的相依圖會在產生後立即串流至磁碟，而不儲存在記憶體中。這是因為相依資訊只有在啟動*下一次*編譯時才需要。但在 IDE 中，這些相依資訊在下一次按鍵時就立即需要，因此將其串流至磁碟並不合適。

函式庫化可以透過兩個不同的「宿主行程」以不同方式使用共用函式庫來解決這些問題。例如，以型別為例，我們可以對型別是否被暫存或以其他指標形式儲存做泛型化處理。同樣地，查詢基礎架構可能有兩種模式或實作策略。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

高層次計劃實際上是將 rust-analyzer 採納為 Rust 專案的主要 LSP 實作，並積極推進「函式庫化」以消除程式碼重複。最終願景是編譯器邏輯的大部分應存在於共用函式庫中，這些函式庫有兩個「前端」，分別來自 rustc 和 rust-analyzer。

### 將 rust-analyzer 採納為主要 LSP 實作

#### 今日安裝 rust-analyzer

今日，[在 VSCode 中安裝 rust-analyzer][r-a-install]，只需安裝 rust-analyzer 外掛程式。該外掛程式將下載 rust-analyzer LSP 實作，並自動保持更新（目前每週發布一次）。該外掛程式還會將 `rust-src` 元件添加至 rustup。

[r-a-install]: https://rust-analyzer.github.io/manual.html#installation

其他編輯器安裝 rust-analyzer 的體驗則較為不一致。目前 rust-analyzer 專案僅直接支援 VSCode，而其他編輯器的外掛程式則由各自獨立維護。在 rust-analyzer 仍處於大力開發階段的這段時期，這是合理的做法。隨著 rust-analyzer 趨於成熟，我們或許會重新評估，並直接參與其開發，或在 rust-lang 組織內進行維護。

#### 過渡時間表

過渡將分三個階段進行：

* **回饋階段：** 在第一階段，我們將發布部落格文章，鼓勵 RLS 使用者試用 rust-analyzer，並了解其是否適合自己。如果遇到意外的阻礙問題，或有使用者認為 rust-analyzer 在使用體驗上明顯退步，我們可能會在完全取代現有 RLS 之前嘗試修復這些問題。
* **棄用期：** 宣告 RLS 的支援已棄用。我們開始建置工具，協助現有使用者從 RLS 遷移。
* **最終過渡：** 我們不再以舊有形式支援 RLS 外掛程式，也不再透過 rustup 發布 RLS。

#### rust-analyzer 的二進制檔案如何發布

目前，rust-analyzer 二進制檔案由 rust-analyzer 專案每週發布。外掛程式偵測到新版本時會自動升級。我們預計將該二進制檔案的發布方式過渡為使用 rustup。這項改用 rustup 的變更應在回饋期間完成。

#### 符合 LSP 協定

在棄用期開始之前，rust-analyzer 應完全符合 LSP 協定。

此外，rust-analyzer 有時會對核心 LSP 協定進行擴充，以啟用核心 LSP 尚不支援的功能。部分範例包括：

* 執行特定測試 (https://github.com/microsoft/language-server-protocol/issues/944)
* 內嵌提示 (https://github.com/microsoft/vscode-languageserver-node/pull/609)

在某些情況下，這些擴充最終會成為標準協定的一部分，例如以下兩個擴充：

* 擴充選取範圍 (https://github.com/microsoft/language-server-protocol/issues/613)
* 語法高亮 (https://github.com/microsoft/vscode-languageserver-node/issues/576)

rust-analyzer 將記錄這些擴充的狀態與穩定性。此外，具破壞性或不穩定的擴充在適合廣泛使用之前，將設為需主動啟用（透過客戶端設定）。然而，若某些擴充看起來不夠理想而予以移除，我們不認為這構成「語意化版本違規」，因為 LSP 協定本身已允許客戶端與伺服器之間就所支援的擴充進行協商。

#### 過渡計劃為何？

精確的過渡計劃不在本 RFC 的範圍之內。我們將根據收到的回饋以及已手動從 RLS 遷移的使用者數量，在進入棄用期時確定並公告。我們將盡力使體驗盡可能順暢，但可能需要一些手動步驟。

#### 品牌塑造：未來如何談論 rust-analyzer/RLS？

* 我們建議至少在過渡期間保留「rust-analyzer」這個名稱。
* 依照[提議的 rust-lang GitHub 存取政策](https://github.com/rust-lang/rfcs/pull/2872)，來自 [rust-analyzer GitHub 組織](https://github.com/rust-analyzer)的儲存庫將被整合，然後合併至 [rust-lang GitHub 組織](https://github.com/rust-lang)。
    * 它們將由編譯器團隊維護，並設有專屬工作小組。
    * 基礎設施團隊將與 rust-analyzer 合作，整合二進制檔案的發布與升級流程。
* [rust-analyzer.github.io](https://rust-analyzer.github.io/) 網站將重新導向至 `rust-lang.github.io/rust-analyzer`。

## 缺點
[drawbacks]: #drawbacks

此計劃的主要缺點在於，短期內 rust-analyzer 和 rustc 代表著兩個執行本質上相同功能的獨立程式碼庫。我們確實希望透過提取兩者都能使用的共用函式庫來解決這個問題，但這需要一些時間。在此期間，我們必須同時維護兩者。這可能意味著，rustc 獲得某些新語法支援後，相同的支援進入 IDE 之間會有更多的「延遲」。

次要缺點是，rust-analyzer 目前有時會在現有 RLS 能提供精確結果的情況下使用近似答案。例如，在跳躍至定義時就可能發生這種情況。這種情況將持續存在，直到我們在解析和名稱解析的函式庫化方面取得進展為止。

更廣泛地說，將官方 IDE 從 RLS 切換至 rust-analyzer 會給使用者帶來工具更換的成本，且短期內不會是嚴格意義上的改善（儘管預期整體上將會顯著更好）。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 在 rustc 內重新實作 rust-analyzer

主要考慮的替代方案是停止 rust-analyzer 的工作，轉而嘗試將其開發過程中的經驗移植到 rustc 中。實際上，這個想法是基於 rustc 本身建立一個 LSP 伺服器。

這個計劃的主要吸引力在於始終只有一個程式碼庫。此外，rustc 的基本架構一直在穩步朝著 rust-analyzer 也採用的按需驅動、IDE 友善設計演進（兩者確實相互影響），因此這將是該工作的自然延伸。

然而，採用這種方法存在幾個實際問題。其中一個問題是，對於 rust-analyzer 的現有使用者來說，這代表功能退步。rust-analyzer 將不再可用（或至少不再更新），而 rustc 達到功能相當需要一段時間。此外，實際經驗表明，重構 rustc 可能進展相對緩慢，原因在於程式碼庫的歷史、涉及的程式碼量，以及複雜的非標準建置流程。

此外，「重新實作」的方法會對我們工作的執行順序形成限制。例如，在本 RFC 提出的設計中，rust-analyzer 已能使用 chalk 函式庫。這之所以可行，是因為 rust-analyzer 內嵌了 Rust 名稱解析引擎和型別檢查器的「存根」版本——這個型別檢查器並不完美，但足以驅動 chalk 並積累有用的經驗。這使我們能夠更早建立端到端的 IDE 使用者體驗。

相較之下，如果我們嘗試在 rustc 內重建 rust-analyzer，即使讓 rustc 採用 chalk 或其他 IDE 友善的特徵解析演算法，在我們同時將名稱解析演算法和型別檢查器升級為 IDE 友善版本之前，這對 IDE 使用者也不會有任何用處。簡而言之，在 rust-analyzer 中存在這些演算法的「原型」版本既是優點也是缺點：它意味著我們需要維護兩個版本，但也意味著使用者能更快獲益，開發者能更自由地進行實驗。

### 要求現有 RLS 與 rust-analyzer 之間的功能對等

本 RFC 的關鍵要點之一是，與 RLS 的功能對等並非嚴格要求。雖然 rust-analyzer 提供了許多 RLS 不支援的功能，但在以下三個特定方面仍落後於 RLS：

* 不支援在未儲存的情況下回報錯誤或程式碼提示
* 不支援精確的尋找所有使用位置、跳躍至定義或重新命名，在某些情況下會退回到近似結果
* 不將資料持久化到磁碟，這可能導致較長的啟動時間

這些限制的原因在於，以「正確方式」（即使用 rust-analyzer 正在開創的按需驅動方法）實作這些功能需要一些時間。最初，我們預期需要完整的功能對等，但我們意識到這將導致我們建立「一次性」程式碼來暫時彌補這些限制，進而拖慢實現最終目標的進度。因此，我們決定不強制要求功能對等，而是選擇設置「回饋」期來評估最大的痛點，並研究我們能做些什麼來緩解這些問題。

## 先前技藝
[prior-art]: #prior-art

當前提案是基於現有 RLS 的經驗以及 rustc 中查詢式編譯的實踐。此外，rust-analyzer 大量借鑒了開發 IntelliJ Rust 過程中積累的經驗教訓。

有趣的是，許多編譯器都經歷過並行實作的階段，以獲得出色的 IDE 支援：

* 對於 C#，[Roslyn](https://github.com/dotnet/roslyn) 專案是從頭開始的全新實作。
* [Dart 長期以來對命令列和互動式編譯器使用不同的前端](https://youtu.be/WjdrUphF5l4?t=2204)
* [Swift 正在透過「單獨重新實作，然後替換」的方式過渡至新的語法樹函式庫](https://medium.com/@kitasuke/deep-dive-into-integrating-libsyntax-into-the-compiler-pipeline-2d478c8600a1)

值得注意的例外：

* Kotlin、TypeScript——這些語言從一開始就以 IDE 為考量進行設計實作
* OCaml 搭配 merlin/[ocaml-lsp] 以及 C++ 搭配 clangd——擁有標頭檔和前向宣告的語言，使傳統編譯器架構更容易適應某些 IDE 任務，例如自動補全

[ocaml-lsp]: https://github.com/ocaml/ocaml-lsp

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 我們將如何以及何時完成從現有 RLS 至 rust-analyzer 的過渡？
    * 如上所述，這將根據我們在回饋階段收到的意見來確定。

## 未來的可能性
[future-possibilities]: #future-possibilities
