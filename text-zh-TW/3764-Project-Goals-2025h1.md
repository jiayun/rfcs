> 本文為 [RFC 3764](https://rust-lang.github.io/rfcs/3764-Project-Goals-2025h1.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2025-01-14
- RFC PR: [rust-lang/rfcs#3764](https://github.com/rust-lang/rfcs/pull/3764)
- Rust Issue: N/A

## 摘要

提出 2025H1 的 39 個專案目標，其中包含 3 個旗艦目標：

* 持續讓 Rust 更易於用於網路系統，[**使 Async Rust 的體驗更接近同步 Rust 的水準**](https://rust-lang.github.io/rust-project-goals/2025h1/./async.html)。在 2025H1 我們計劃：
    * 完整說明 trait 中 async fn 的使用方式，解除生態系廣泛採用的阻礙；
    * 改善 `Pin` 的人體工學，`Pin` 在底層非同步程式碼中被頻繁使用；以及
    * 準備在語言中支援非同步（及同步）生成器。
* 持續協助 Rust 支援底層專案，[**穩定化 Rust-for-Linux 專案所使用的編譯器選項與工具**](https://rust-lang.github.io/rust-project-goals/2025h1/./rfl.html)。在 2025H1 我們計劃：
    * 實作 [RFC #3716](https://github.com/rust-lang/rfcs/pull/3716)，以允許穩定化會修改 ABI 的編譯器旗標，用於控制程式碼產生、sanitizer 整合等；
    * 朝穩定化 [`build-std`](https://rust-lang.github.io/rust-project-goals/2025h1/https://doc.rust-lang.org/cargo/reference/unstable.html#build-std) 邁出第一步，[建立一個以特定編譯器選項重新建置 core 的穩定方式](./build-std.html)；
    * 新增 rustdoc 功能以提取和自訂 rustdoc 測試（`--extract-doctests`）；
    * 穩定化 clippy 設定，例如 `.clippy.toml` 和 `CLIPPY_CONF_DIR`；
    * 穩定化用於提取依賴資訊的編譯器旗標（例如 `-Zbinary-dep-depinfo=y`）以及在不需要在原始碼中指定的情況下設定 no-std 的旗標（例如 `-Zcrate-attr`）；
* 解決 Rust 維護者反映的最大問題——缺乏面對面互動——[**籌辦 Rust All-Hands 2025**](https://rust-lang.github.io/rust-project-goals/2025h1/./all-hands.html)。在 2025H1 我們計劃：
    * 召集 Rust 維護者，在 [RustWeek 2025](https://2025.rustweek.org) 共同慶祝 Rust 的十周年生日（與 [RustNL](https://2025.rustweek.org/about/) 共同籌辦）；
    * 撰寫 [Rust 願景文件](https://rust-lang.github.io/rust-project-goals/2025h1/./rust-vision-doc.html)的初稿並收集回饋。


## 動機

2025H1 目標清單包含 39 個專案目標，我們從中選出 3 個作為**旗艦目標**。旗艦目標代表預期具有最廣泛整體影響力的目標。

### 目標流程的運作方式

**專案目標**由**聯絡窗口**以由下而上的方式提出，聯絡窗口是願意投入資源（時間、金錢、領導力）以確保工作完成的人。聯絡窗口說明他們想解決的問題，以及他們計劃如何解決的方案輪廓。他們也會說明需要 Rust 各團隊提供哪些支援（通常是審查頻寬或對 RFC 的回饋等）。各團隊接著閱讀目標並提供回饋。若目標獲得批准，各團隊即承諾支援聯絡窗口的工作。

專案目標的範圍可以從只影響單一團隊的內部重構，到規模更大的跨領域計劃都有。無論範圍大小，接受一個目標絕不應被解讀為團隊承諾做出任何未來決策（例如，接受一份尚未撰寫的 RFC）。確切地說，這是一項承諾，代表團隊對目標目前的內容（包含設計公理與其他說明）達成共識，並將優先提供所需的回饋與支援。

在提出的目標中，路線圖負責人會從中選出一小部分作為**旗艦目標**。旗艦目標因其高影響力（許多 Rust 用戶將受益）以及執行就緒的特性（組織對具體計劃的共識高）而被選中。旗艦目標是最會在公開訊息中被突顯的目標，也是在需要時應由 Rust 各團隊優先處理的目標。

### Rust 的使命

我們選擇的目標，是為了推進 Rust 的使命——**讓每個人都能開發可靠且高效的軟體**。Rust 針對的是著重以下特性的程式：

* 可靠性與穩健性；
* 效能、記憶體用量和資源消耗；以及
* 長期維護性與可延伸性。

我們認為「三者中任兩者」是判斷 Rust 是否為有力競爭者或最佳選擇的合適啟發原則。

### 選擇目標的公理

我們相信……

* **Rust 必須兌現其對卓越效能和高可靠性的承諾。** Rust 最大的優勢在於需要卓越效能或底層系統能力的應用程式。我們必須持續在這些領域創新並優先提供支援。
* **Rust 的目標需要高度的生產力和人體工學。** 注重人體工學能讓更多重視可靠性和維護性、但對效能沒有嚴格要求的專案考慮使用 Rust，從而擴大 Rust 的影響力。
* **慢而穩者得勝。** 我們不想因不切實際、過於野心勃勃的目標而造成壓力。我們希望在每個目標期間，對重要問題穩定地取得進展。

## 指引層次說明
[guide-level-explanation]: #guide-level-explanation

### 旗艦目標

本路線圖提出的旗艦目標如下：

* 持續讓 Rust 更易於用於網路系統，[**使 Async Rust 的體驗更接近同步 Rust 的水準**](https://rust-lang.github.io/rust-project-goals/2025h1/./async.html)。在 2025H1 我們計劃：
    * 完整說明 trait 中 async fn 的使用方式，解除生態系廣泛採用的阻礙；
    * 改善 `Pin` 的人體工學，`Pin` 在底層非同步程式碼中被頻繁使用；以及
    * 準備在語言中支援非同步（及同步）生成器。
* 持續協助 Rust 支援底層專案，[**穩定化 Rust-for-Linux (RFL) 專案所使用的編譯器選項與工具**](https://rust-lang.github.io/rust-project-goals/2025h1/./rfl.html)。在 2025H1 我們計劃：
    * 實作 [RFC #3716](https://github.com/rust-lang/rfcs/pull/3716)，以允許穩定化會修改 ABI 的編譯器旗標，用於控制程式碼產生、sanitizer 整合等；
    * 朝穩定化 [`build-std`](https://doc.rust-lang.org/cargo/reference/unstable.html#build-std) 邁出第一步，[建立一個以特定編譯器選項重新建置 core 的穩定方式](https://rust-lang.github.io/rust-project-goals/2025h1/./build-std.html)；
    * 新增 rustdoc 功能以提取和自訂 rustdoc 測試（`--extract-doctests`）；
    * 穩定化 clippy 設定，例如 `.clippy.toml` 和 `CLIPPY_CONF_DIR`；
    * 穩定化用於提取依賴資訊的編譯器旗標（例如 `-Zbinary-dep-depinfo=y`）以及在不需要在原始碼中指定的情況下設定 no-std 的旗標（例如 `-Zcrate-attr`）；
* 解決 Rust 維護者反映的最大問題——缺乏面對面互動——[**籌辦 Rust All-Hands 2025**](https://rust-lang.github.io/rust-project-goals/2025h1/./all-hands.html)。在 2025H1 我們計劃：
    * 召集 Rust 維護者，在 [RustWeek 2025](https://2025.rustweek.org) 共同慶祝 Rust 的十周年生日（與 [RustNL](https://2025.rustweek.org/about/) 共同籌辦）；
    * 撰寫 [Rust 願景文件](https://rust-lang.github.io/rust-project-goals/2025h1/./rust-vision-doc.html)的初稿並收集回饋。

#### 為何選擇這些特定的旗艦目標？

[**非同步（Async）。**](https://rust-lang.github.io/rust-project-goals/2025h1/./async.html) 由於 Rust 能在維持低記憶體用量和嚴格尾部延遲的同時承受極高的負載，因此非常適合伺服器開發。[2023 年 Rust 調查](https://blog.rust-lang.org/2024/02/19/2023-Rust-Annual-Survey-2023-results.html)的 52% 受訪者表示他們使用 Rust 開發伺服器端或後端應用程式。在 [2025H1 我們的計劃](https://rust-lang.github.io/rust-project-goals/2025h1/./async.html)是：(a) 提供對 async-fn-in-traits 的改良支援，完整取代 [`async-trait` crate](https://crates.io/crates/async-trait) 的功能；(b) 推進同步與非同步生成器的進度，簡化迭代器和非同步資料流的建立；(c) 改善 `Pin` 的人體工學，使底層非同步程式設計更容易上手。這些項目共同開始解除在更廣泛生態系中創建下一代非同步函式庫的阻礙，因為這些進展一直受阻於缺乏穩定的 async trait 和串流解決方案。

[**Rust for Linux。**](https://rust-lang.github.io/rust-project-goals/2025h1/./rfl.html) [Linux 核心中的 Rust 開發實驗性支援][RFL.com]是 Rust 的重要里程碑，向世界證明了 Rust 確實是 C 語言的真正替代方案。目前 Linux 核心的支援依賴 Rust 中許多不穩定的功能；這些相同的功能也阻礙了其他嵌入式和底層系統應用程式的開發。我們正努力穩定化所有這些功能，使 RFL 能在穩定工具鏈上建置。由於我們已成功穩定化 RFL 使用的大多數語言功能，計劃在 2025H1 將重心轉移至編譯器旗標和工具選項。我們將：(a) 實作 [RFC #3716](https://github.com/rust-lang/rfcs/pull/3716)，該 RFC 規劃了修改 ABI 的旗標設計；(b) 朝穩定化 [`build-std`](https://doc.rust-lang.org/cargo/reference/unstable.html#build-std) 邁出第一步，[建立一個以特定編譯器選項重新建置 core 的穩定方式](https://rust-lang.github.io/rust-project-goals/2025h1/./build-std.html)；(c) 擴充 rustdoc、clippy 和編譯器，使其具備提取元資料以整合至其他建置系統（此例為核心的建置系統）的功能。

[**Rust All Hands 2025。**](https://rust-lang.github.io/rust-project-goals/2025h1/./all-hands.html) 2025 年 5 月 15 日是 Rust 1.0 發布的十周年紀念日；這也是 [Rust 子團隊創立](https://internals.rust-lang.org/t/announcing-the-subteams/2042)的十周年。彼時[共有 6 個 Rust 團隊，合計 24 人](http://web.archive.org/web/20150517235608/http://www.rust-lang.org/team.html)。如今已有 57 個團隊，共 166 人。面對面的 All Hands 聚會是幫助這些維護者相互認識、進行高頻寬討論的有效方式。今年，Rust 專案將聚集在 [RustWeek 2025](https://2025.rustweek.org)，這是一個與 [RustNL](https://2025.rustweek.org/about/) 共同籌辦的聯合活動。參與的專案團隊將利用這段時間分享知識、制定計劃，或只是更深入地相互認識。All Hands 的一個特定目標是審查 [Rust 願景文件](https://rust-lang.github.io/rust-project-goals/2025h1/./rust-vision-doc.html)的草稿，該文件旨在評估 Rust 的現況，並為未來幾年制定高層次目標。

[RFL.com]: https://rust-for-linux.com/
[RFL#2]: https://github.com/Rust-for-Linux/linux/issues/2

### 專案目標

以下是完整的專案目標清單。這些目標均已確定負責人，由其推動工作向前推進，並有可行的工作計劃。目標中包含對所列 Rust 團隊的請求，這些請求詳列於下方的[參考層次說明](#reference-level-explanation)章節。

**受邀目標。** 以下部分目標為「受邀目標」，意味著這些目標需要有人挺身而出擔任負責人才能實現。要找到受邀目標，請查找下表中的 ![Help wanted][] 標誌。受邀目標已為各團隊預留容量及指導者，如果您想協助 Rust 進步，這是參與的絕佳方式。

| 目標                                                                                                        | 聯絡窗口 | 團隊                                                           |
| :--                                                                                                         | :--              | :--                                                            |
| ["可穩定化" 的擴充 const 泛型原型](https://rust-lang.github.io/rust-project-goals/2025h1/min_generic_const_arguments.html)                      | [Boxy][]         | [lang], [types]                                                |
| [使 Async Rust 的體驗更接近同步 Rust 的水準](https://rust-lang.github.io/rust-project-goals/2025h1/async.html)                                 | [Tyler Mandry][]         | [compiler], [lang], [libs-api], [spec], [types]                |
| [持續解決 `cargo-semver-checks` 合併至 cargo 的阻礙](https://rust-lang.github.io/rust-project-goals/2025h1/cargo-semver-checks.html)          | [Predrag Gruevski][]      | [cargo], [rustdoc]                                             |
| [宣告式（`macro_rules!`）巨集改善](https://rust-lang.github.io/rust-project-goals/2025h1/macro-improvements.html)                                    | [Josh Triplett][]    | [lang], [wg-macros]                                            |
| [評估 C++ 與 Rust 無縫互通的方法](https://rust-lang.github.io/rust-project-goals/2025h1/seamless-rust-cpp.html)                       | [Tyler Mandry][]         | [compiler], [lang], [libs-api]                                 |
| [試驗更符合人體工學的引用計數](https://rust-lang.github.io/rust-project-goals/2025h1/ergonomic-rc.html)                                                   | [Santiago Pastorino][]      | [lang]                                                         |
| [公開用於 GPU 卸載的實驗性 LLVM 功能](https://rust-lang.github.io/rust-project-goals/2025h1/GPU-Offload.html)                                      | [Manuel Drehwald][]          | [compiler], [lang]                                             |
| [擴充 pubgrub 以符合 cargo 的依賴解析](https://rust-lang.github.io/rust-project-goals/2025h1/pubgrub-in-cargo.html)                                | [Jacob Finkelman][]          | [cargo]                                                        |
| [外部可實作項目（Externally Implementable Items）](https://rust-lang.github.io/rust-project-goals/2025h1/eii.html)                                                                    | [Mara Bos][]         | [compiler], [lang]                                             |
| [完成 libtest JSON 輸出實驗](https://rust-lang.github.io/rust-project-goals/2025h1/libtest-json.html)                                                | [Ed Page][]           | [cargo], [libs-api], [testing-devex]                           |
| [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h1/open-namespaces.html)                                                  | ![Help Wanted][] | [cargo], [compiler]                                            |
| [實作限制，為穩定化做準備](https://rust-lang.github.io/rust-project-goals/2025h1/restrictions.html)                                        | [Jacob Pratt][]         | [compiler], [lang], [spec]                                     |
| [改善狀態機的程式碼產生](https://rust-lang.github.io/rust-project-goals/2025h1/improve-rustc-codegen.html)                                                   | [Folkert de Vries][]      | [compiler], [lang]                                             |
| [為 Rust 標準函式庫加入安全性合約的插樁](https://rust-lang.github.io/rust-project-goals/2025h1/std-contracts.html)                              | [Celina G. Val][]        | [compiler], [libs]                                             |
| [使 compiletest 更易於維護：重構指令處理](https://rust-lang.github.io/rust-project-goals/2025h1/compiletest-directive-rework.html)       | [Jieyou Xu][]        | [bootstrap], [compiler], [rustdoc]                             |
| [指標計劃（Metrics Initiative）](https://rust-lang.github.io/rust-project-goals/2025h1/metrics-initiative.html)                                                                 | [Jane Lusby][]           | [compiler], [infra]                                            |
| [在 a-mir-formality 中對一致性（coherence）進行建模](https://rust-lang.github.io/rust-project-goals/2025h1/formality.html)                                                          | [Niko Matsakis][]    | [types]                                                        |
| [下一代 trait 求解器](https://rust-lang.github.io/rust-project-goals/2025h1/next-solver.html)                                                              | [lcnr][]            | [types]                                                        |
| [Nightly 支援符合人體工學的 SIMD 多版本化](https://rust-lang.github.io/rust-project-goals/2025h1/simd-multiversioning.html)                               | [Luca Versari][]        | [lang]                                                         |
| [在除錯建置中加入 null 和列舉識別碼的執行期檢查](https://rust-lang.github.io/rust-project-goals/2025h1/null-enum-discriminant-debug-checks.html)         | [Bastian Kersting][]          | [compiler], [lang], [opsem]                                    |
| [最佳化 Clippy 和靜態分析](https://rust-lang.github.io/rust-project-goals/2025h1/optimize-clippy-linting-2.html)                                                 | [Alejandra González][]         | [clippy]                                                       |
| [籌辦 Rust All-Hands 2025](https://rust-lang.github.io/rust-project-goals/2025h1/all-hands.html)                                                                | [Mara Bos][]         | [leadership-council]                                           |
| [準備 const trait 的穩定化](https://rust-lang.github.io/rust-project-goals/2025h1/const-trait.html)                                                    | [Oliver Scherer][]         | [compiler], [lang], [types]                                    |
| [推廣並行前端（Parallel Front End）](https://rust-lang.github.io/rust-project-goals/2025h1/parallel-front-end.html)                                                       | [Sparrow Li][]      | [compiler]                                                     |
| [為 Cargo 原型化一組新的「管道（plumbing）」指令](https://rust-lang.github.io/rust-project-goals/2025h1/cargo-plumbing.html)                                       | ![Help Wanted][] | [cargo]                                                        |
| [發布首個由 rust-lang 所有的 "FLS" 版本](https://rust-lang.github.io/rust-project-goals/2025h1/spec-fls-publish.html)                                       | [Joel Marcey][]      | [bootstrap], [spec]                                            |
| [在 crates.io 上發布首個 StableMIR 版本](https://rust-lang.github.io/rust-project-goals/2025h1/stable-mir.html)                                            | [Celina G. Val][]        | [compiler], [project-stable-mir]                               |
| [研究：如何在連結分別編譯的程式碼時實現安全性](https://rust-lang.github.io/rust-project-goals/2025h1/safe-linking.html)                    | [Mara Bos][]         | [compiler], [lang]                                             |
| [執行 2025H1 專案目標計劃](https://rust-lang.github.io/rust-project-goals/2025h1/stabilize-project-goal-program.html)                                    | [Niko Matsakis][]    | [leadership-council]                                           |
| [Rust 願景文件](https://rust-lang.github.io/rust-project-goals/2025h1/rust-vision-doc.html)                                                                  | [Niko Matsakis][]    | [leadership-council]                                           |
| [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h1/arm-sve-sme.html)                                                                    | [David Wood][]       | [compiler], [lang], [types]                                    |
| [Nightly 上的可擴展 Polonius 支援](https://rust-lang.github.io/rust-project-goals/2025h1/Polonius.html)                                                         | [Rémy Rakic][]             | [types]                                                        |
| [為 crates.io 建立基於安全法定人數的加密驗證與鏡像機制](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html) | [walterhpearce][]   | [cargo], [crates-io], [infra], [leadership-council], [release] |
| [穩定化公開/私有依賴](https://rust-lang.github.io/rust-project-goals/2025h1/pub-priv.html)                                                        | ![Help Wanted][] | [cargo], [compiler]                                            |
| [穩定化 Rust for Linux 所需的工具](https://rust-lang.github.io/rust-project-goals/2025h1/rfl.html)                                                        | [Niko Matsakis][]    | [cargo], [clippy], [compiler], [rustdoc]                       |
| [不安全欄位（Unsafe Fields）](https://rust-lang.github.io/rust-project-goals/2025h1/unsafe-fields.html)                                                                           | [Jack Wrenn][]         | [compiler], [lang]                                             |
| [使用 annotate-snippets 輸出 rustc 診斷訊息](https://rust-lang.github.io/rust-project-goals/2025h1/annotate-snippets.html)                                   | [Scott Schafer][]        | [compiler]                                                     |
| [build-std](https://rust-lang.github.io/rust-project-goals/2025h1/build-std.html)                                                                                   | [David Wood][]       | [cargo]                                                        |
| [rustc-perf 改善](https://rust-lang.github.io/rust-project-goals/2025h1/perf-improvements.html)                                                             | [David Wood][]       | [compiler], [infra]                                            |


## 參考層次說明
[reference-level-explanation]: #reference-level-explanation

以下表格列出每個受影響團隊的請求項目。
表格的列為目標，欄為[向各團隊提出的請求][valid_team_asks]。
每個儲存格的內容可能包含額外說明（有時為腳註）以提供更多詳情。
團隊通常會在說明中指出負責執行工作的團隊成員，例如。


### bootstrap 團隊
| 目標                                                                                                  | [認可][valid_team_asks] | [r?][valid_team_asks] |
| :--                                                                                                   | :-- | :-- |
| [使 compiletest 更易於維護：重構指令處理](https://rust-lang.github.io/rust-project-goals/2025h1/compiletest-directive-rework.html) | \*2 | \*3 |
| [發布首個由 rust-lang 所有的 "FLS" 版本](https://rust-lang.github.io/rust-project-goals/2025h1/spec-fls-publish.html)                                 |     | \*1 |


\*1: 針對任何工具整合（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/spec-fls-publish.html)）


\*2: 包含對所需測試行為和測試基礎設施使用方的諮詢（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/compiletest-directive-rework.html)）


\*3: 可能主要由 [bootstrap] 或對審查 [`compiletest`] 變更更感興趣的人員負責（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/compiletest-directive-rework.html)）

### cargo 團隊
| 目標                                                                                               | [認可][valid_team_asks] | [r?][valid_team_asks] | [專屬 r?][valid_team_asks] | [設計會議][valid_team_asks] |
| :--                                                                                                | :-- | :-- | :-- | :--     |
| [持續解決 `cargo-semver-checks` 合併至 cargo 的阻礙](https://rust-lang.github.io/rust-project-goals/2025h1/cargo-semver-checks.html) | ✅   |     |     |         |
| [Crates.io 鏡像](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)                                               |     |     | \*3 | \*1 \*2 |
| [擴充 pubgrub 以符合 cargo 的依賴解析](https://rust-lang.github.io/rust-project-goals/2025h1/pubgrub-in-cargo.html)                       | ✅   |     |     |         |
| [完成 libtest JSON 輸出實驗](https://rust-lang.github.io/rust-project-goals/2025h1/libtest-json.html)                                       | ✅   |     |     |         |
| [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h1/open-namespaces.html)                                         | ✅   |     |     |         |
| [為 Cargo 原型化一組新的「管道」指令](https://rust-lang.github.io/rust-project-goals/2025h1/cargo-plumbing.html)                              | ✅   |     |     |         |
| [Rust-for-Linux](https://rust-lang.github.io/rust-project-goals/2025h1/rfl.html)                                                                           | ✅   |     |     |         |
| [穩定化公開/私有依賴](https://rust-lang.github.io/rust-project-goals/2025h1/pub-priv.html)                                               | ✅   |     |     |         |
| [build-std](https://rust-lang.github.io/rust-project-goals/2025h1/build-std.html)                                                                          | ✅   | ✅   |     |         |


\*1: 1 小時的整體設計和威脅模型（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)）


\*2: 1 小時的索引驗證通用設計/實作（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)）


\*3: 1 小時的節省頻寬之新增量下載機制設計（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)）

### clippy 團隊
| 目標                                                        | [r?][valid_team_asks] | [穩定化][valid_team_asks] |
| :--                                                         | :-- | :-- |
| [最佳化 Clippy 和靜態分析](https://rust-lang.github.io/rust-project-goals/2025h1/optimize-clippy-linting-2.html) | ✅   |     |
| [Rust-for-Linux](https://rust-lang.github.io/rust-project-goals/2025h1/rfl.html)                                    |     |     |
| ↳ Clippy 設定                                      |     | ✅   |

### compiler 團隊
| 目標                                                                                                  | [認可][valid_team_asks] | [r?][valid_team_asks] | [專屬 r?][valid_team_asks] | [設計會議][valid_team_asks] | [RFC][valid_team_asks] | [穩定化][valid_team_asks] | [政策][valid_team_asks] |
| :--                                                                                                   | :-- | :--       | :-- | :-- | :-- | :-- | :-- |
| [非同步（Async）](https://rust-lang.github.io/rust-project-goals/2025h1/async.html)                                                                     |     |           |     |     |     |     |     |
| ↳ 可實作的 trait 別名                                                                         |     | ✅         |     |     |     |     |     |
| ↳ 回傳型別標記法                                                                                |     | ✅         |     |     |     |     |     |
| [評估 C++ 與 Rust 無縫互通的方法](https://rust-lang.github.io/rust-project-goals/2025h1/seamless-rust-cpp.html)                 | ✅   |           |     | \*4 |     |     |     |
| [公開用於 GPU 卸載的實驗性 LLVM 功能](https://rust-lang.github.io/rust-project-goals/2025h1/GPU-Offload.html)                                |     | ✅         |     |     |     |     |     |
| [外部可實作項目](https://rust-lang.github.io/rust-project-goals/2025h1/eii.html)                                                              |     | ✅         |     |     |     |     |     |
| [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h1/open-namespaces.html)                                            | ✅   |           |     |     |     |     |     |
| [實作限制，為穩定化做準備](https://rust-lang.github.io/rust-project-goals/2025h1/restrictions.html)                                  |     | ✅         |     |     |     |     |     |
| [改善狀態機的程式碼產生](https://rust-lang.github.io/rust-project-goals/2025h1/improve-rustc-codegen.html)                                             | ✅   | ✅         |     |     |     |     |     |
| [為 Rust 標準函式庫加入安全性合約的插樁](https://rust-lang.github.io/rust-project-goals/2025h1/std-contracts.html)                        |     |           |     |     |     |     |     |
| ↳ 實驗性合約屬性                                                                                    |     | ✅         |     | ✅   |     |     |     |
| [使 compiletest 更易於維護：重構指令處理](https://rust-lang.github.io/rust-project-goals/2025h1/compiletest-directive-rework.html) | \*5 | \*6       |     |     |     |     |     |
| [指標計劃](https://rust-lang.github.io/rust-project-goals/2025h1/metrics-initiative.html)                                                           | ✅   | ✅         |     |     |     |     |     |
| [在除錯建置中加入 null 和列舉識別碼的執行期檢查](https://rust-lang.github.io/rust-project-goals/2025h1/null-enum-discriminant-debug-checks.html)   |     | [Ben Kimock][] |     |     |     |     |     |
| [準備 const trait 的穩定化](https://rust-lang.github.io/rust-project-goals/2025h1/const-trait.html)                                              |     | ✅         |     |     |     |     |     |
| [推廣並行前端](https://rust-lang.github.io/rust-project-goals/2025h1/parallel-front-end.html)                                                 | ✅   |           |     |     |     |     |     |
| [在 crates.io 上發布首個 StableMIR 版本](https://rust-lang.github.io/rust-project-goals/2025h1/stable-mir.html)                                      | ✅   |           |     |     |     |     |     |
| [研究：如何在連結分別編譯的程式碼時實現安全性](https://rust-lang.github.io/rust-project-goals/2025h1/safe-linking.html)              |     | ✅         |     |     |     |     |     |
| [Rust-for-Linux](https://rust-lang.github.io/rust-project-goals/2025h1/rfl.html)                                                                              | ✅   |           |     |     |     |     |     |
| ↳ 修改 ABI 的編譯器旗標                                                                        |     | ✅         |     |     | \*1 | \*2 |     |
| ↳ 提取依賴資訊、外部設定 no-std                                                         |     | ✅         |     |     |     | ✅   |     |
| [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h1/arm-sve-sme.html)                                                              | ✅   |           |     |     |     |     |     |
| ↳ 擴充型別系統以支援可擴展向量                                                                   |     | ✅         |     |     |     |     |     |
| ↳ 研究 SME 支援                                                                             | ✅   |           |     |     |     |     |     |
| ↳ 落地 SVE 型別的 nightly 實驗                                                               |     | ✅         |     |     |     |     |     |
| [穩定化公開/私有依賴](https://rust-lang.github.io/rust-project-goals/2025h1/pub-priv.html)                                                  | ✅   |           |     |     |     |     |     |
| [不安全欄位](https://rust-lang.github.io/rust-project-goals/2025h1/unsafe-fields.html)                                                                     |     | ✅         |     |     |     |     |     |
| [使用 annotate-snippets 輸出 rustc 診斷訊息](https://rust-lang.github.io/rust-project-goals/2025h1/annotate-snippets.html)                             |     |           |     |     |     |     |     |
| ↳ 正式使用 annotate-snippets                                                                 |     |           | \*3 |     |     |     |     |
| ↳ 標準審查                                                                                    |     | ✅         |     |     |     |     |     |
| [rustc-perf 改善](https://rust-lang.github.io/rust-project-goals/2025h1/perf-improvements.html)                                                       |     |           |     |     |     |     | \*7 |


\*1: [RFC #3716](https://github.com/rust-lang/rfcs/pull/3716)，目前在 PFCP 中（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/rfl.html)）


\*2: 針對每個相關的編譯器旗標（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/rfl.html)）


\*3: [Esteban Kuber][] 將擔任審查者（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/annotate-snippets.html)）


\*4: 預計 2-3 次會議；全部涉及 lang（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/seamless-rust-cpp.html)）


\*5: 包含對所需測試行為和測試基礎設施使用方的諮詢（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/compiletest-directive-rework.html)）


\*6: 可能主要由 [bootstrap] 或對審查 [`compiletest`] 變更更感興趣的人員負責（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/compiletest-directive-rework.html)）


\*7: 更新效能回退政策（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/perf-improvements.html)）

### crates-io 團隊
| 目標                                                 | [設計會議][valid_team_asks] |
| :--                                                  | :--     |
| [Crates.io 鏡像](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html) | \*1 \*2 |


\*1: 1 小時的整體設計、威脅模型以及金鑰管理和法定人數的討論（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)）


\*2: 1 小時的自動化索引簽署通用設計/實作（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)）

### infra 團隊
| 目標                                                 | [認可][valid_team_asks] | [部署][valid_team_asks] | [r?][valid_team_asks] | [設計會議][valid_team_asks] |
| :--                                                  | :-- | :-- | :-- | :-- |
| [Crates.io 鏡像](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html) |     |     |     | \*1 |
| [指標計劃](https://rust-lang.github.io/rust-project-goals/2025h1/metrics-initiative.html)          | ✅   |     |     |     |
| [rustc-perf 改善](https://rust-lang.github.io/rust-project-goals/2025h1/perf-improvements.html)      | ✅   | \*2 | ✅   |     |


\*1: 3 小時的設計和威脅模型討論。具體的生產基礎設施設定將在初始概念驗證之後進行。（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)）


\*2: rustc-perf 改善、測試基礎設施（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/perf-improvements.html)）

### lang 團隊
| 目標                                                                                                | [認可][valid_team_asks] | [冠軍][valid_team_asks] | [實驗][valid_team_asks] | [設計會議][valid_team_asks] | [RFC][valid_team_asks] | [穩定化][valid_team_asks] | [政策][valid_team_asks] |
| :--                                                                                                 | :-- | :--           | :--           | :--                 | :--            | :-- | :-- |
| ["可穩定化" 的擴充 const 泛型原型](https://rust-lang.github.io/rust-project-goals/2025h1/min_generic_const_arguments.html)              | ✅   |               |               |                     |                |     |     |
| [非同步（Async）](https://rust-lang.github.io/rust-project-goals/2025h1/async.html)                                                                   |     |               |               |                     |                |     |     |
| ↳ 可實作的 trait 別名                                                                       |     | [Tyler Mandry][]      |               |                     | ✅              |     |     |
| ↳ Pin 人體工學                                                                                    |     | [Tyler Mandry][]      | ![Complete][] |                     |                |     |     |
| ↳ 回傳型別標記法                                                                              |     | [Niko Matsakis][] |               |                     | ![Complete][]  | ✅   |     |
| ↳ 同步生成器的 Trait                                                                       |     | [Tyler Mandry][]      |               | 預計 2 次會議 | ✅              |     |     |
| ↳ 不安全繫結器（Unsafe binders）                                                                    |     | \*2           |               |                     | 延伸目標   |     |     |
| ↳ `dyn Trait` 中的 `async fn`                                                                         |     | [Niko Matsakis][] |               |                     |                |     |     |
| [宣告式（`macro_rules!`）巨集改善](https://rust-lang.github.io/rust-project-goals/2025h1/macro-improvements.html)                            |     |               |               |                     |                |     | \*4 |
| ↳ 巨集片段欄位的設計與迭代                                                                    |     | [Josh Triplett][] |               | ✅                   | ✅              |     |     |
| ↳ 巨集元變數建構的設計                                                                          | ✅   |               |               |                     |                |     |     |
| ↳ `macro_rules!` 屬性                                                                         |     | [Josh Triplett][] |               |                     | ✅              |     |     |
| ↳ `macro_rules!` derives                                                                            |     | [Josh Triplett][] |               |                     | ✅              |     |     |
| [評估 C++ 與 Rust 無縫互通的方法](https://rust-lang.github.io/rust-project-goals/2025h1/seamless-rust-cpp.html)               | ✅   | [Tyler Mandry][]      |               | \*3                 |                |     |     |
| [試驗更符合人體工學的引用計數](https://rust-lang.github.io/rust-project-goals/2025h1/ergonomic-rc.html)                                           |     | [Niko Matsakis][] |               |                     |                |     |     |
| [公開用於 GPU 卸載的實驗性 LLVM 功能](https://rust-lang.github.io/rust-project-goals/2025h1/GPU-Offload.html)                              |     | [TC][]  | ![Complete][] |                     |                |     |     |
| [外部可實作項目](https://rust-lang.github.io/rust-project-goals/2025h1/eii.html)                                                            |     | [Niko Matsakis][] | ![Complete][] |                     |                |     |     |
| [實作限制，為穩定化做準備](https://rust-lang.github.io/rust-project-goals/2025h1/restrictions.html)                                | ✅   |               |               |                     |                | ✅   |     |
| [改善狀態機的程式碼產生](https://rust-lang.github.io/rust-project-goals/2025h1/improve-rustc-codegen.html)                                           |     | [TC][]  | ✅             |                     |                |     |     |
| [Nightly 支援符合人體工學的 SIMD 多版本化](https://rust-lang.github.io/rust-project-goals/2025h1/simd-multiversioning.html)                       |     |               | ✅             | ✅                   | ✅              |     |     |
| [在除錯建置中加入 null 和列舉識別碼的執行期檢查](https://rust-lang.github.io/rust-project-goals/2025h1/null-enum-discriminant-debug-checks.html) | ✅   |               |               |                     |                |     |     |
| [準備 const trait 的穩定化](https://rust-lang.github.io/rust-project-goals/2025h1/const-trait.html)                                            |     | [Niko Matsakis][] | ![Complete][] | \*1                 | （延伸目標） |     |     |
| [研究：如何在連結分別編譯的程式碼時實現安全性](https://rust-lang.github.io/rust-project-goals/2025h1/safe-linking.html)            | ✅   | [Niko Matsakis][] | [Niko Matsakis][] |                     |                |     |     |
| [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h1/arm-sve-sme.html)                                                            | ✅   |               |               |                     |                |     |     |
| ↳ 擴充型別系統以支援可擴展向量                                                                 |     | [David Wood][]    |               |                     | ✅              |     |     |
| ↳ 研究 SME 支援                                                                           | ✅   |               |               |                     |                |     |     |
| [不安全欄位](https://rust-lang.github.io/rust-project-goals/2025h1/unsafe-fields.html)                                                                   | ✅   | [Scott McMurray][]     |               | ✅                   | ✅              |     |     |


\*1: 第一次會議預計在 1 月舉行；可能需要第二次會議（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/const-trait.html)）


\*2: [Niko Matsakis][]（延伸）（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/async.html)）


\*3: 預計 2-3 次會議；全部涉及 lang（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/seamless-rust-cpp.html)）


\*4: 與 [Eric Holk][] 和 [Vincenzo Palazzo][] 討論；lang 將決定是否將特定事項委派給 wg-macros（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/macro-improvements.html)）

### leadership-council 團隊
| 目標                                                                     | [分配資金][valid_team_asks] | [組織][valid_team_asks] | [政策][valid_team_asks] | [其他][valid_team_asks] |
| :--                                                                      | :-- | :-- | :-- | :-- |
| [Crates.io 鏡像](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)                     |     |     | \*2 |     |
| [籌辦 Rust All-Hands 2025](https://rust-lang.github.io/rust-project-goals/2025h1/all-hands.html)                             | \*3 |     |     | \*4 |
| ↳ 團隊紀念品                                                              |     |     |     | \*5 |
| [執行 2025H1 專案目標計劃](https://rust-lang.github.io/rust-project-goals/2025h1/stabilize-project-goal-program.html) |     | \*6 |     |     |
| [Rust 願景文件](https://rust-lang.github.io/rust-project-goals/2025h1/rust-vision-doc.html)                               |     |     |     | \*1 |


\*1: 建立支援子團隊和 Zulip 頻道（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/rust-vision-doc.html)）


\*2: 1 小時的同步討論，涵蓋威脅模型、政策和法定人數機制。注意：對 Leadership Council 的請求不是詳細探討*如何*應對這些威脅模型；而是對威脅模型的陳述，以及一個政策決定，即專案關注這些威脅模型，並說明為何法定人數機制能解決這些威脅模型。（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)）


\*3: 活動用 ![Complete][]（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/all-hands.html)）


\*4: 準備一或兩場全體會議（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/all-hands.html)）


\*5: 決定團隊紀念品；非常歡迎提出建議！（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/all-hands.html)）


\*6: 批准建立新團隊（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/stabilize-project-goal-program.html)）

### libs 團隊
| 目標                                                                           | [認可][valid_team_asks] | [r?][valid_team_asks] |
| :--                                                                            | :-- | :-- |
| [為 Rust 標準函式庫加入安全性合約的插樁](https://rust-lang.github.io/rust-project-goals/2025h1/std-contracts.html) | ✅   |     |
| ↳ 標準函式庫合約                                                                   |     | ✅   |

### libs-api 團隊
| 目標                                                                                  | [認可][valid_team_asks] | [設計會議][valid_team_asks] | [RFC][valid_team_asks] |
| :--                                                                                   | :-- | :-- | :-- |
| [非同步（Async）](https://rust-lang.github.io/rust-project-goals/2025h1/async.html)                                                                     |     |     |     |
| ↳ 同步生成器的 Trait                                                                         |     |     | ✅   |
| [評估 C++ 與 Rust 無縫互通的方法](https://rust-lang.github.io/rust-project-goals/2025h1/seamless-rust-cpp.html) | ✅   | \*1 |     |
| [完成 libtest JSON 輸出實驗](https://rust-lang.github.io/rust-project-goals/2025h1/libtest-json.html)                          | ✅   |     |     |


\*1: 預計 2-3 次會議；全部涉及 lang（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/seamless-rust-cpp.html)）

### opsem 團隊
| 目標                                                                                                | [認可][valid_team_asks] | [r?][valid_team_asks] |
| :--                                                                                                 | :-- | :--       |
| [在除錯建置中加入 null 和列舉識別碼的執行期檢查](https://rust-lang.github.io/rust-project-goals/2025h1/null-enum-discriminant-debug-checks.html) | ✅   | [Ben Kimock][] |

### project-stable-mir 團隊
| 目標                                                             | [r?][valid_team_asks] |
| :--                                                              | :-- |
| [在 crates.io 上發布首個 StableMIR 版本](https://rust-lang.github.io/rust-project-goals/2025h1/stable-mir.html) | ✅   |

### release 團隊
| 目標                                                 | [認可][valid_team_asks] |
| :--                                                  | :-- |
| [Crates.io 鏡像](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html) | \*1 |


\*1: 非同步討論 release 團隊在信任鏈中的角色，以及對實驗性概念驗證的初步批准。整個 6 個月期間共約 1 小時的總時間。（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/verification-and-mirroring.html)）

### rustdoc 團隊
| 目標                                                                                                  | [認可][valid_team_asks] | [r?][valid_team_asks] | [RFC][valid_team_asks] | [穩定化][valid_team_asks] |
| :--                                                                                                   | :-- | :-- | :-- | :-- |
| [持續解決 `cargo-semver-checks` 合併至 cargo 的阻礙](https://rust-lang.github.io/rust-project-goals/2025h1/cargo-semver-checks.html)    | ✅   |     |     |     |
| [使 compiletest 更易於維護：重構指令處理](https://rust-lang.github.io/rust-project-goals/2025h1/compiletest-directive-rework.html) | \*1 |     |     |     |
| [Rust-for-Linux](https://rust-lang.github.io/rust-project-goals/2025h1/rfl.html)                                                                              | ✅   |     |     |     |
| ↳ 提取 doc test 的 rustdoc 功能                                                               |     | ✅   | ✅   | ✅   |


\*1: 包含對所需測試行為和測試基礎設施使用方的諮詢（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/compiletest-directive-rework.html)）

### spec 團隊
| 目標                                                                  | [認可][valid_team_asks] | [規格文字][valid_team_asks] |
| :--                                                                   | :-- | :--           |
| [非同步（Async）](https://rust-lang.github.io/rust-project-goals/2025h1/async.html)                                                     |     |               |
| ↳ 回傳型別標記法                                                |     | [Niko Matsakis][] |
| [實作限制，為穩定化做準備](https://rust-lang.github.io/rust-project-goals/2025h1/restrictions.html)  |     | [Joel Marcey][]   |
| [發布首個由 rust-lang 所有的 "FLS" 版本](https://rust-lang.github.io/rust-project-goals/2025h1/spec-fls-publish.html) | ✅   |               |

### testing-devex 團隊
| 目標                                                         | [認可][valid_team_asks] |
| :--                                                          | :-- |
| [完成 libtest JSON 輸出實驗](https://rust-lang.github.io/rust-project-goals/2025h1/libtest-json.html) | ✅   |

### types 團隊
| 目標                                                                                   | [認可][valid_team_asks] | [r?][valid_team_asks] | [RFC][valid_team_asks] | [RFC 審查][valid_team_asks] | [穩定化][valid_team_asks] | [FCP][valid_team_asks] |
| :--                                                                                    | :-- | :--            | :--          | :-- | :-- | :-- |
| ["可穩定化" 的擴充 const 泛型原型](https://rust-lang.github.io/rust-project-goals/2025h1/min_generic_const_arguments.html) | ✅   |                |              |     |     |     |
| [非同步（Async）](https://rust-lang.github.io/rust-project-goals/2025h1/async.html)                                                                      |     |                |              |     |     |     |
| ↳ 可實作的 trait 別名                                                                          |     | ✅              | ✅            |     |     |     |
| ↳ 回傳型別標記法                                                                                 |     | ✅              |              |     | ✅   |     |
| ↳ 不安全繫結器                                                                       |     |                | 延伸目標 |     |     |     |
| [在 a-mir-formality 中對一致性進行建模](https://rust-lang.github.io/rust-project-goals/2025h1/formality.html)                                     | ✅   |                |              |     |     |     |
| [下一代 trait 求解器](https://rust-lang.github.io/rust-project-goals/2025h1/next-solver.html)                                         | ✅   | ✅              |              |     |     | \*3 |
| [準備 const trait 的穩定化](https://rust-lang.github.io/rust-project-goals/2025h1/const-trait.html)                               |     |                |              | \*1 |     |     |
| ↳ 在 a-mir-formality 中正式化 const-traits                                            | \*2 |                |              |     |     |     |
| [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h1/arm-sve-sme.html)                                               | ✅   |                |              |     |     |     |
| ↳ 擴充型別系統以支援可擴展向量                                                    |     |                | ✅            |     |     |     |
| ↳ 研究 SME 支援                                                              | ✅   |                |              |     |     |     |
| ↳ 落地 SVE 型別的 nightly 實驗                                                                |     |                | ✅            |     |     |     |
| [Nightly 上的可擴展 Polonius 支援](https://rust-lang.github.io/rust-project-goals/2025h1/Polonius.html)                                    |     | [Matthew Jasper][] |              |     |     |     |


\*1: types 團隊需要驗證方法的可行性（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/const-trait.html)）


\*2: 在 types 團隊辦公室時間，我們將分享進度資訊。（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/const-trait.html)）


\*3: 針對必要的重構（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/next-solver.html)）

### wg-macros 團隊
| 目標                                                                     | [認可][valid_team_asks] | [政策][valid_team_asks] |
| :--                                                                      | :-- | :-- |
| [宣告式（`macro_rules!`）巨集改善](https://rust-lang.github.io/rust-project-goals/2025h1/macro-improvements.html) |     | \*1 |
| ↳ 巨集元變數建構的設計                               | ✅   |     |


\*1: 與 [Eric Holk][] 和 [Vincenzo Palazzo][] 討論；lang 將決定是否將特定事項委派給 wg-macros（[來源](https://rust-lang.github.io/rust-project-goals/2025h1/macro-improvements.html)）


## 定義

以上使用的術語定義：

* *撰寫 RFC* 和*實作*表示實際撰寫程式碼、文件等。
* *設計會議*表示召開同步會議以審查提案並提供回饋（不預期做出決定）。
* *RFC 決策*表示審查 RFC 並決定是否接受。
* *組織決策*表示就組織或政策事項達成決定。
* *RFC 次要審查*表示該團隊「間接」參與 RFC，應預期簡要地進行審查。
* *穩定化*表示審查穩定化報告並決定是否穩定化。
* *標準審查*指對存儲庫的 PR 進行審查；這些 PR 預期不會過於龐大或複雜。
* 其他類型的決策：
    * [Lang 團隊實驗](https://lang-team.rust-lang.org/how_to/experiment.html)用於新增尚未有 RFC 的 nightly 功能。僅限受信任的貢獻者，用於解決設計細節以便撰寫 RFC。
    * Compiler [主要變更提案（MCP）](https://forge.rust-lang.org/compiler/mcp.html)用於提出「高於平均水準」的變更並從 compiler 團隊獲取回饋。
    * Library [API 變更提案（ACP）](https://std-dev-guide.rust-lang.org/development/feature-lifecycle.html)描述對標準函式庫的變更。

[AGS]: ./Project-goal-slate.md
[AMF]: ./a-mir-formality.md
[Async]: ./async.md
[ATPIT]: ./ATPIT.md
[CS]: ./cargo-script.md
[CT]: ./const-traits.md
[ERC]: ./ergonomic-rc.md
[MGCA]: ./min_generic_const_arguments.md
[NBNLB]: ./Polonius.md
[NGS]: ./next-solver.md
[PET]: ./Patterns-of-empty-types.md
[PGC]: ./pubgrub-in-cargo.md
[RFL]: ./rfl_stable.md
[SBS]: ./sandboxed-build-script.md
[YKR]: ./yank-crates-with-a-reason.md
[SC]: ./Rust-for-SciComp.md
[OC]: ./optimize-clippy.md

## 常見問題

### 哪些目標未被接受？

以下目標已被提出，但最終因缺乏資源或共識而未被接受。在某些情況下，已準備了這些目標的縮小版本。

| 目標                                          | 聯絡窗口 | 進度            |
| :--                                           | :--          | :--                 |
| [欄位投影（Field Projections）](https://rust-lang.github.io/rust-project-goals/2025h1/field-projections.html)     | [Benno Lossin][]     | （無追蹤 issue） |
| [Rust 規格測試](https://rust-lang.github.io/rust-project-goals/2025h1/spec-testing.html) | [Connor Horman][] | （無追蹤 issue） |


### 「Ded. r?」等欄位名稱代表什麼意思？

[valid_team_asks]: #什麼是-ded-r-等欄位名稱的含義

這些欄位名稱指的是可以向各團隊提出的具體請求：

| 請求                            | 簡稱         | 描述                                                                                                                                                                                    |
| :--                            | :--         | :--                                                                                                                                                                                            |
| "分配資金"               | Alloc funds | 分配資金                                                                                                                                                                               |
| "討論與認可支持" | Good vibes  | 認可此方向，並準備好在 Zulip 或其他地方進行簡短討論                                                                                                           |
| "部署至生產環境"         | Deploy      | 將程式碼部署至生產環境（例如，在 crates.io 上）                                                                                                                                                  |
| "標準審查"             | r?          | 審查 PR（PR 預期不會過於龐大或複雜）                                                                                                                                                            |
| "專屬審查者"           | Ded. r?     | 指定特定人員（或多人）審查一系列 PR，適合規模龐大或複雜的請求                                                                                          |
| "Lang 團隊冠軍"           | Champion    | lang 團隊或顧問的成員，將在團隊內部為設計背書                                                                                                                       |
| "Lang 團隊實驗"         | Experiment  | 啟動 [lang 團隊實驗](https://lang-team.rust-lang.org/how_to/experiment.html)，授權在撰寫 RFC 之前對 lang 變更進行實驗性實作；僅限受信任的貢獻者 |
| "設計會議"               | Design mtg. | 召開同步會議以審查提案並提供回饋（不預期做出決定）                                                                                                                    |
| "RFC 決策"                 | RFC         | 審查 RFC 並決定是否接受                                                                                                                                                                        |
| "RFC 次要審查"         | RFC rev.    | 簡要審查 RFC，不需要正式決定                                                                                                                                                                   |
| "組織決策"                 | Org         | 就組織或政策事項達成決定                                                                                                                                                                       |
| "MCP 決策"                 | MCP         | 接受[主要變更提案](https://forge.rust-lang.org/compiler/mcp.html)                                                                                                                                |
| "ACP 決策"                 | ACP         | 接受 [API 變更提案](https://std-dev-guide.rust-lang.org/development/feature-lifecycle.html)                                                                                                        |
| "完成規格文字"  | Spec text   | 指定規格團隊聯絡人以完成對 Rust 參考/規格的編輯                                                                                                                                   |
| "穩定化決策"       | Stabilize.  | 就穩定化提案達成決定                                                                                                                                                                   |
| "政策決策"              | Policy      | 做出與團隊政策相關的決定                                                                                                                                                               |
| "FCP 決策"              | FCP         | 做出需要「勾選方塊」和最終評論期（FCP）的正式決定                                                                                                                                             |
| "部落格文章批准"           | Blog        | 批准在 Rust 主要部落格上發布相關文章                                                                                                                                                               |
| "其他"                | Misc        | 執行說明中描述的一次性動作                                                                                                                                                               |


<!-- Github usernames -->


[all]: https://www.rust-lang.org/governance/teams
[alumni]: https://www.rust-lang.org/governance/teams
[android]: https://www.rust-lang.org/governance/teams
[apple]: https://www.rust-lang.org/governance/teams
[arewewebyet]: https://www.rust-lang.org/governance/teams
[arm]: https://www.rust-lang.org/governance/teams
[arm-maintainers]: https://www.rust-lang.org/governance/teams
[book]: https://www.rust-lang.org/governance/teams
[bootstrap]: https://github.com/rust-lang/rust
[cargo]: https://github.com/rust-lang/cargo
[clippy]: https://github.com/rust-lang/rust-clippy
[clippy-contributors]: https://github.com/rust-lang/rust-clippy
[cloud-compute]: https://www.rust-lang.org/governance/teams
[codegen-c-maintainers]: https://www.rust-lang.org/governance/teams
[community]: https://www.rust-lang.org/governance/teams
[community-content]: https://github.com/rust-community/content-team
[community-events]: https://github.com/rust-community/events-team
[community-localization]: https://github.com/rust-lang/community-localization
[community-rustbridge]: https://github.com/rustbridge/team
[community-survey]: https://github.com/rust-lang/surveys
[compiler]: http://github.com/rust-lang/compiler-team
[compiler-fcp]: https://www.rust-lang.org/governance/teams
[council-librarians]: https://www.rust-lang.org/governance/teams
[crate-maintainers]: https://www.rust-lang.org/governance/teams
[crates-io]: https://github.com/rust-lang/crates.io
[crates-io-admins]: https://www.rust-lang.org/governance/teams
[crates-io-on-call]: https://www.rust-lang.org/governance/teams
[devtools]: https://github.com/rust-dev-tools/dev-tools-team
[docker]: https://www.rust-lang.org/governance/teams
[docs-rs]: https://github.com/rust-lang/docs.rs
[docs-rs-reviewers]: https://www.rust-lang.org/governance/teams
[edition]: http://github.com/rust-lang/edition-team
[emacs]: https://www.rust-lang.org/governance/teams
[emscripten]: https://www.rust-lang.org/governance/teams
[foundation-board-project-directors]: https://www.rust-lang.org/governance/teams
[foundation-email-redirects]: https://www.rust-lang.org/governance/teams
[fuchsia]: https://www.rust-lang.org/governance/teams
[goal-owners]: https://www.rust-lang.org/governance/teams
[gsoc-contributors]: https://www.rust-lang.org/governance/teams
[icebreakers-cleanup-crew]: https://www.rust-lang.org/governance/teams
[icebreakers-llvm]: https://www.rust-lang.org/governance/teams
[infra]: https://github.com/rust-lang/infra-team
[infra-admins]: https://www.rust-lang.org/governance/teams
[infra-bors]: https://www.rust-lang.org/governance/teams
[inside-rust-reviewers]: https://www.rust-lang.org/governance/teams
[lang]: http://github.com/rust-lang/lang-team
[lang-advisors]: https://www.rust-lang.org/governance/teams
[lang-docs]: https://www.rust-lang.org/governance/teams
[lang-ops]: https://www.rust-lang.org/governance/teams
[launching-pad]: https://www.rust-lang.org/governance/teams
[leadership-council]: https://github.com/rust-lang/leadership-council
[leads]: https://www.rust-lang.org/governance/teams
[libs]: https://github.com/rust-lang/libs-team
[libs-api]: https://www.rust-lang.org/governance/teams
[libs-contributors]: https://www.rust-lang.org/governance/teams
[loongarch]: https://www.rust-lang.org/governance/teams
[miri]: https://github.com/rust-lang/miri
[mods]: https://github.com/rust-lang/moderation-team
[mods-discord]: https://www.rust-lang.org/governance/teams
[mods-discourse]: https://www.rust-lang.org/governance/teams
[opsem]: https://github.com/rust-lang/opsem-team
[ospp]: https://www.rust-lang.org/governance/teams
[ospp-contributors]: https://www.rust-lang.org/governance/teams
[project-async-crashdump-debugging]: https://github.com/rust-lang/async-crashdump-debugging-initiative
[project-const-generics]: https://github.com/rust-lang/project-const-generics
[project-const-traits]: https://www.rust-lang.org/governance/teams
[project-dyn-upcasting]: https://github.com/rust-lang/dyn-upcasting-coercion-initiative
[project-exploit-mitigations]: https://github.com/rust-lang/project-exploit-mitigations
[project-generic-associated-types]: https://github.com/rust-lang/generic-associated-types-initiative
[project-group-leads]: https://www.rust-lang.org/governance/teams
[project-impl-trait]: https://github.com/rust-lang/impl-trait-initiative
[project-keyword-generics]: https://github.com/rust-lang/keyword-generics-initiative
[project-negative-impls]: https://github.com/rust-lang/negative-impls-initiative
[project-portable-simd]: https://www.rust-lang.org/governance/teams
[project-stable-mir]: https://github.com/rust-lang/project-stable-mir
[project-trait-system-refactor]: https://github.com/rust-lang/types-team
[regex]: https://github.com/rust-lang/regex
[release]: https://github.com/rust-lang/release-team
[release-publishers]: https://www.rust-lang.org/governance/teams
[relnotes-interest-group]: https://www.rust-lang.org/governance/teams
[risc-v]: https://www.rust-lang.org/governance/teams
[rust-analyzer]: https://github.com/rust-lang/rust-analyzer
[rust-analyzer-contributors]: https://github.com/rust-lang/rust-analyzer
[rust-by-example]: https://github.com/rust-lang/rust-by-example
[rust-for-linux]: https://www.rust-lang.org/governance/teams
[rustconf-emails]: https://www.rust-lang.org/governance/teams
[rustdoc]: https://github.com/rust-lang/rust
[rustdoc-frontend]: https://www.rust-lang.org/governance/teams
[rustfmt]: https://github.com/rust-lang/rustfmt
[rustlings]: https://www.rust-lang.org/governance/teams
[rustup]: https://github.com/rust-lang/rustup
[social-media]: https://www.rust-lang.org/governance/teams
[spec]: https://github.com/rust-lang/spec
[spec-contributors]: https://github.com/rust-lang/spec
[style]: https://github.com/rust-lang/style-team
[team-repo-admins]: https://www.rust-lang.org/governance/teams
[testing-devex]: https://www.rust-lang.org/governance/teams
[triagebot]: https://github.com/rust-lang/triagebot
[twir]: https://www.rust-lang.org/governance/teams
[twir-reviewers]: https://www.rust-lang.org/governance/teams
[types]: https://github.com/rust-lang/types-team
[types-fcp]: https://www.rust-lang.org/governance/teams
[vim]: https://www.rust-lang.org/governance/teams
[wasi]: https://www.rust-lang.org/governance/teams
[wasm]: https://www.rust-lang.org/governance/teams
[web-presence]: https://www.rust-lang.org/governance/teams
[website]: https://www.rust-lang.org/governance/teams
[wg-allocators]: https://github.com/rust-lang/wg-allocators
[wg-async]: https://github.com/rust-lang/wg-async
[wg-binary-size]: https://github.com/rust-lang/wg-binary-size
[wg-bindgen]: https://github.com/rust-lang/rust-bindgen
[wg-cli]: https://www.rust-lang.org/governance/teams
[wg-compiler-performance]: https://github.com/rust-lang/rustc-perf
[wg-const-eval]: https://github.com/rust-lang/const-eval
[wg-debugging]: https://www.rust-lang.org/governance/teams
[wg-diagnostics]: https://rust-lang.github.io/compiler-team/working-groups/diagnostics/
[wg-embedded]: https://github.com/rust-embedded/wg
[wg-embedded-core]: https://www.rust-lang.org/governance/teams
[wg-embedded-cortex-a]: https://www.rust-lang.org/governance/teams
[wg-embedded-cortex-m]: https://www.rust-lang.org/governance/teams
[wg-embedded-cortex-r]: https://www.rust-lang.org/governance/teams
[wg-embedded-hal]: https://www.rust-lang.org/governance/teams
[wg-embedded-infra]: https://www.rust-lang.org/governance/teams
[wg-embedded-libs]: https://www.rust-lang.org/governance/teams
[wg-embedded-linux]: https://www.rust-lang.org/governance/teams
[wg-embedded-msp430]: https://www.rust-lang.org/governance/teams
[wg-embedded-resources]: https://www.rust-lang.org/governance/teams
[wg-embedded-riscv]: https://www.rust-lang.org/governance/teams
[wg-embedded-tools]: https://www.rust-lang.org/governance/teams
[wg-embedded-triage]: https://www.rust-lang.org/governance/teams
[wg-ffi-unwind]: https://github.com/rust-lang/project-ffi-unwind
[wg-gamedev]: https://github.com/rust-gamedev
[wg-gcc-backend]: https://github.com/rust-lang/rustc_codegen_gcc
[wg-incr-comp]: https://www.rust-lang.org/governance/teams
[wg-inline-asm]: https://github.com/rust-lang/project-inline-asm
[wg-leads]: https://www.rust-lang.org/governance/teams
[wg-llvm]: https://rust-lang.github.io/compiler-team/working-groups/llvm/
[wg-macros]: https://github.com/rust-lang/wg-macros
[wg-mir-opt]: https://rust-lang.github.io/compiler-team/working-groups/mir-opt/
[wg-parallel-rustc]: https://rust-lang.github.io/compiler-team/working-groups/parallel-rustc/
[wg-polonius]: https://rust-lang.github.io/compiler-team/working-groups/polonius/
[wg-polymorphization]: https://rust-lang.github.io/compiler-team/working-groups/polymorphization/
[wg-prioritization]: https://rust-lang.github.io/compiler-team/working-groups/prioritization/
[wg-rustc-dev-guide]: https://rust-lang.github.io/compiler-team/working-groups/rustc-dev-guide/
[wg-rustc-reading-club]: https://rust-lang.github.io/rustc-reading-club/
[wg-safe-transmute]: https://github.com/rust-lang/project-safe-transmute
[wg-secure-code]: https://github.com/rust-secure-code/wg
[wg-security-response]: https://github.com/rust-lang/wg-security-response
[wg-self-profile]: https://rust-lang.github.io/compiler-team/working-groups/self-profile/
[wg-triage]: https://www.rust-lang.org/governance/teams
[windows]: https://www.rust-lang.org/governance/teams


[Bastian Kersting]: https://github.com/1c3t3a
[Boxy]: https://github.com/BoxyUwU
[Scott Schafer]: https://github.com/Muscraft
[Sparrow Li]: https://github.com/SparrowLii
[Manuel Drehwald]: https://github.com/ZuseZ4
[Alejandra González]: https://github.com/blyxyas
[Celina G. Val]: https://github.com/celinval
[Connor Horman]: https://github.com/chorman0773
[David Wood]: https://github.com/davidtwco
[Jacob Finkelman]: https://github.com/eh2406
[Eric Holk]: https://github.com/eholk
[Ed Page]: https://github.com/epage
[Esteban Kuber]: https://github.com/estebank
[Folkert de Vries]: https://github.com/folkertdev
[Jacob Pratt]: https://github.com/jhpratt
[Jieyou Xu]: https://github.com/jieyouxu
[Joel Marcey]: https://github.com/joelmarcey
[Josh Triplett]: https://github.com/joshtriplett
[Jack Wrenn]: https://github.com/jswrenn
[lcnr]: https://github.com/lcnr
[Rémy Rakic]: https://github.com/lqd
[Mara Bos]: https://github.com/m-ou-se
[Matthew Jasper]: https://github.com/matthewjasper
[Niko Matsakis]: https://github.com/nikomatsakis
[Predrag Gruevski]: https://github.com/obi1kenobi
[Oliver Scherer]: https://github.com/oli-obk
[Ben Kimock]: https://github.com/saethlin
[Scott McMurray]: https://github.com/scottmcm
[Santiago Pastorino]: https://github.com/spastorino
[Tyler Mandry]: https://github.com/tmandry
[TC]: https://github.com/traviscross
[Luca Versari]: https://github.com/veluca93
[Vincenzo Palazzo]: https://github.com/vincenzopalazzo
[walterhpearce]: https://github.com/walterhpearce
[Benno Lossin]: https://github.com/y86-dev
[Jane Lusby]: https://github.com/yaahc


[Complete]: https://img.shields.io/badge/Complete-green
[Help wanted]: https://img.shields.io/badge/Help%20wanted-yellow
[Not funded]: https://img.shields.io/badge/Not%20yet%20funded-red
[TBD]: https://img.shields.io/badge/TBD-red
[Team]: https://img.shields.io/badge/Team%20ask-red
