> 本文為 [RFC 3672](https://rust-lang.github.io/rfcs/3672-Project-Goals-2024h2.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2024-07-09
- RFC PR: [rust-lang/rfcs#3672](https://github.com/rust-lang/rfcs/pull/3672)
- Rust Issue: N/A

## 摘要

本 RFC 提出 2024H2 的 Rust 專案目標清單。清單共包含 26 個專案目標，我們從中選出 3 個作為「旗艦目標」：

* 發布 Rust 2024 edition（負責人：[TC][]）
* 使非同步 Rust 的體驗更接近同步 Rust 的水準（負責人：[Tyler Mandry][]、[Niko Matsakis][]）
* 解決阻礙 Linux 在穩定版 Rust 上建置的最大障礙（負責人：[Josh Triplett][]、[Niko Matsakis][]）

旗艦目標代表預期對整體影響最廣泛的目標。

**本 RFC 遵循一項[特殊的批准程序](https://rust-lang.zulipchat.com/#narrow/stream/435869-project-goals-2024h2/topic/Procedural.20next.20steps.20and.20timeline)。各團隊負責人被要求審查[其團隊的請求清單](#reference-level-explanation)，並確認其團隊的立場一致。負責人可以自由地與團隊成員商議，並代表他們提出關切。一旦所有團隊負責人簽署確認後，RFC 將進入 FCP（最終評論期）。**

## 動機

本 RFC 標誌著在 [RFC #3614](https://github.com/rust-lang/rfcs/pull/3614) 所描述的實驗性新路線圖流程下提出的第一個目標清單。它包含 26 個專案目標，其中我們選出了三個作為**旗艦目標**。旗艦目標代表預期對整體影響最廣泛的目標。

### 目標流程的運作方式

**專案目標**由**負責人**以自下而上的方式提出，負責人是願意投入資源（時間、資金、領導力）以確保工作完成的人。負責人確定他們想解決的問題，並草擬解決方案的大綱。他們也會確定需要 Rust 各團隊提供哪些支援（通常是審查帶寬或對 RFC 的反饋）。各團隊隨後閱讀目標並提供反饋。若目標被批准，各團隊即承諾支持負責人完成工作。

專案目標的範圍可以從僅影響單一團隊的內部重構，到更大規模的跨領域計畫不等。無論範圍大小，接受一個目標絕不應被解讀為團隊將做出任何未來決策的承諾（例如，接受一個尚未撰寫的 RFC）。相反地，這是一個承諾，表明團隊對目標迄今的內容（包括設計公理和其他說明）保持一致，並將在需要時優先提供反饋和支援。

在所提出的目標中，路線圖負責人選出一小部分作為**旗艦目標**。旗艦目標的選定標準是其高影響力（許多 Rust 使用者將受到影響）以及已具備可行條件（組織圍繞具體計畫已高度一致）。旗艦目標將在我們的公開訊息中佔據最重要的位置，並應在需要時由 Rust 各團隊優先處理。

### Rust 的使命

我們的目標旨在推進 Rust 的使命：**讓每個人都能建構可靠且高效的軟體**。Rust 的目標程式優先考量：

* 可靠性與健壯性；
* 效能、記憶體使用量及資源消耗；以及
* 長期維護性與可擴展性。

我們認為「三者中任兩者」是判斷 Rust 是強力競爭者或最佳選擇的合適啟發法。

### 選擇目標的公理

我們相信……

* **Rust 必須兌現其對頂尖效能和高可靠性的承諾。** Rust 的最大優勢在於需要頂尖效能或底層系統能力的應用程式。我們必須繼續在這些領域持續創新並提供支援，並將其置於首位。
* **Rust 的目標需要高生產力和良好的人體工學。** 重視人體工學可以讓 Rust 對重視可靠性和維護性但沒有嚴格效能要求的專案更具吸引力，從而擴大 Rust 的影響力。
* **穩健踏實才能致遠。** 在這第一輪目標中，我們希望有一個小而精的目標集，可以在不過度緊繃的情況下完成。隨著 Rust 開源組織的持續成長，目標集的規模也可以逐漸擴大。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

### 旗艦目標

本路線圖提出的旗艦目標如下：

* [**發布 Rust 2024 edition**](https://rust-lang.github.io/rust-project-goals/2024h2/./Rust-2024-Edition.html)，內容將包含：
    * `impl Trait` 捕獲邊界行為的變更（[RFC #3498](https://github.com/rust-lang/rfcs/pull/3498) 和 [RFC #3617](https://github.com/rust-lang/rfcs/pull/3617)）
    * 保留 `gen` 關鍵字以允許未來加入生成器（[RFC #3513](https://github.com/rust-lang/rfcs/pull/3513)）
    * never 型別的回退行為（[#123748](https://github.com/rust-lang/rust/issue/123748)）
    * 以及[其他數個潛在變更](https://github.com/rust-lang/rust/issues?q=label%3AC-tracking-issue+label%3AA-edition-2024+label%3AS-tracking-ready-to-stabilize%2CS-tracking-needs-documentation+-label%3AS-tracking-impl-incomplete%2CS-tracking-design-concerns)，若進展足夠順利則可能納入
* [**使非同步 Rust 的體驗更接近同步 Rust 的水準**](https://rust-lang.github.io/rust-project-goals/2024h2/./async.html)，途徑包括：
    * 解決「send bound 問題」，從而能夠實現基礎性的泛型 trait，如 Tower 的 [`Service`](https://docs.rs/tower-service/latest/tower_service/trait.Service.html) trait；
    * 穩定化非同步閉包，從而能夠實現更豐富的組合子 API，如同步 Rust 的 [`Iterator`](https://doc.rust-lang.org/std/iter/trait.Iterator.html)；
    * 重組非同步 WG，讓專案能夠受益於一群對該領域有深入了解的非同步 Rust 專家，並圍繞共同願景達成一致。
* [**解決阻礙 Linux 在穩定版 Rust 上建置的最大障礙**](https://rust-lang.github.io/rust-project-goals/2024h2/./rfl_stable.html)，途徑包括：
    * 穩定化對任意 `self` 型別和可取消大小（unsizeable）智慧指標的支援，從而允許在穩定版上對[就地鏈結串列](https://rust-for-linux.com/arc-in-the-linux-kernel)提供符合人體工學的支援；
    * 穩定化內聯組譯器中帶標籤 goto 的功能，以及擴展 `offset_of!` 支援，這些都是各種底層程式碼所需要的；
    * 在 Rust CI 上加入 Rust For Linux 專案，從而確保我們不會意外地為這個高知名度的專案引入迴歸（已完成！）；
    * 穩定化對常數中靜態指標的支援，允許為核心模組建構虛擬函式表（vtable）；

[MCP 727]: https://github.com/rust-lang/compiler-team/issues/727

#### 為什麼選擇這些特定的旗艦目標？

**2024 Edition。** 2024 年將是第四個 Rust edition，繼 2015、2018 和 2021 edition 之後。與 [2021 edition](https://rust-lang.github.io/rust-project-goals/2024h2/https://github.com/nikomatsakis/rfcs/blob/rfl-project-goal/text/3085-edition-2021.html) 類似，2024 edition 並非一個「重大行銷推廣活動」，而是一個修正 Rust 中小型人體工學問題的機會，這些修正將使 Rust 整體上更易於使用。2024 edition 計畫的變更將（1）通過對齊捕獲行為來支援 trait 中的 `-> impl Trait` 和 `async fn`；（2）通過保留 `gen` 關鍵字允許未來加入（非同步）生成器；以及（3）修改 `!` 型別的回退行為。

**Async（非同步）。** 在 2024 年，我們計畫交付幾個關鍵的非同步 Rust 基礎功能，最值得注意的是對*非同步閉包*和 *`Send` bounds* 的支援。這是一個多年計畫的一部分，旨在將「非同步 Rust」的撰寫體驗提升到與「同步 Rust」相同的品質水準。非同步 Rust 是一個關鍵的成長領域，[2023 年 Rust 調查](https://blog.rust-lang.org/2024/02/19/2023-Rust-Annual-Survey-2023-results.html)的受訪者中有 52% 表示他們使用 Rust 建構伺服端或後端應用程式。

**Rust for Linux。** [Linux 核心中對 Rust 開發的實驗性支援][RFL.com]是 Rust 的一個里程碑時刻，向世界證明了 Rust 確實能夠支援各種底層系統應用程式。然而，目前這種支援依賴於[許多不穩定的功能][RFL#2]，使得這項工作無法超越實驗性狀態。在 2024H2，我們將致力於縮小阻礙支援的最大差距。

[RFL.com]: https://rust-for-linux.com/
[RFL#2]: https://github.com/Rust-for-Linux/linux/issues/2


### 專案目標

其他專案目標清單如下。這些目標都有已確定的負責人來推動工作，以及可行的工作計畫。目標包含對列出的 Rust 各團隊的請求，這些請求在下方的[參考層級說明](#reference-level-explanation)章節中有詳細記錄。部分目標正在積極尋找志願者；這些目標以 ![Help wanted][] 標記。

| 目標                                                                                                      | 負責人                | 團隊                           |
| ---                                                                                                       | ---                  | ---                            |
| ["Stabilizable" prototype for expanded const generics](https://rust-lang.github.io/rust-project-goals/2024h2/min_generic_const_arguments.html)                    | [Boxy][]             | [lang], [types]                |
| [Administrator-provided reasons for yanked crates](https://rust-lang.github.io/rust-project-goals/2024h2/yank-crates-with-a-reason.html)                          | [二手掉包工程师][]           | [cargo], [crates-io]           |
| [Assemble project goal slate](https://rust-lang.github.io/rust-project-goals/2024h2/Project-goal-slate.html)                                                      | [Niko Matsakis][]        | [leadership-council]           |
| [Associated type position impl trait](https://rust-lang.github.io/rust-project-goals/2024h2/ATPIT.html)                                                           | [Oliver Scherer][]             | [lang], [types]                |
| [Begin resolving `cargo-semver-checks` blockers for merging into cargo](https://rust-lang.github.io/rust-project-goals/2024h2/cargo-semver-checks.html)           | [Predrag Gruevski][]          | [cargo]                        |
| [Const traits](https://rust-lang.github.io/rust-project-goals/2024h2/const-traits.html)                                                                           | [Deadbeef][]           | [lang], [types]                |
| [Ergonomic ref-counting](https://rust-lang.github.io/rust-project-goals/2024h2/ergonomic-rc.html)                                                                 | [Jonathan Kelley][]          | [compiler], [lang], [libs-api] |
| [Explore sandboxed build scripts](https://rust-lang.github.io/rust-project-goals/2024h2/sandboxed-build-script.html)                                              | [Weihang Lo][]           | [cargo], [compiler]            |
| [Expose experimental LLVM features for automatic differentiation and GPU offloading](https://rust-lang.github.io/rust-project-goals/2024h2/Rust-for-SciComp.html) | [Manuel Drehwald][]              | [compiler], [lang]             |
| [Extend pubgrub to match cargo's dependency resolution](https://rust-lang.github.io/rust-project-goals/2024h2/pubgrub-in-cargo.html)                              | [Jacob Finkelman][]              | [cargo]                        |
| [Implement "merged doctests" to save doctest time](https://rust-lang.github.io/rust-project-goals/2024h2/merged-doctests.html)                                    | [Guillaume Gomez][]      | [rustdoc]                      |
| [Make Rustdoc Search easier to learn](https://rust-lang.github.io/rust-project-goals/2024h2/rustdoc-search.html)                                                  | [Michael Howell][]           | [rustdoc], [rustdoc-frontend]  |
| [Next-generation trait solver](https://rust-lang.github.io/rust-project-goals/2024h2/next-solver.html)                                                            | [lcnr][]                | [rust-analyzer], [types]       |
| [Optimizing Clippy & linting](https://rust-lang.github.io/rust-project-goals/2024h2/optimize-clippy.html)                                                         | [Alejandra González][]             | [clippy]                       |
| [Patterns of empty types](https://rust-lang.github.io/rust-project-goals/2024h2/Patterns-of-empty-types.html)                                                     | [@Nadrieril][]           | [compiler], [lang]             |
| [Scalable Polonius support on nightly](https://rust-lang.github.io/rust-project-goals/2024h2/Polonius.html)                                                       | [Rémy Rakic][]                 | [types]                        |
| [Stabilize cargo-script](https://rust-lang.github.io/rust-project-goals/2024h2/cargo-script.html)                                                                 | [Ed Page][]               | [cargo], [lang]                |
| [Stabilize doc_cfg](https://rust-lang.github.io/rust-project-goals/2024h2/doc_cfg.html)                                                                           | [Guillaume Gomez][]      | [rustdoc]                      |
| [Stabilize parallel front end](https://rust-lang.github.io/rust-project-goals/2024h2/parallel-front-end.html)                                                     | [Sparrow Li][]          | [compiler]                     |
| [Survey tools suitability for Std safety verification](https://rust-lang.github.io/rust-project-goals/2024h2/std-verification.html)                               | [Celina V.][]            | [libs]                         |
| [Testing infra + contributors for a-mir-formality](https://rust-lang.github.io/rust-project-goals/2024h2/a-mir-formality.html)                                    | [Niko Matsakis][]        | [types]                        |
| [Use annotate-snippets for rustc diagnostic output](https://rust-lang.github.io/rust-project-goals/2024h2/annotate-snippets.html)                                 | [Esteban Kuber][], [Scott Schafer][] | [compiler]                     |


### 孤兒目標 ![Help wanted][]

本節中的目標已獲得團隊「預先批准」，但缺乏負責人。這些目標代表我們正在尋找有人願意挺身而出並協助將目標推進至完成的領域。每個孤兒目標都有人願意且能夠擔任導師，但缺乏時間或資源來真正地*擁有*這個目標。若您有興趣擔任其中一個孤兒目標的負責人，請聯繫列出的導師討論。孤兒目標也可以作為申請 Rust 基金會或其他地方補助金的基礎。

| 目標                                        | 負責人            | 團隊    |
| ---                                         | ---              | ---     |
| [User-wide build cache](https://rust-lang.github.io/rust-project-goals/2024h2/user-wide-cache.html) | ![Help wanted][] | [cargo] |


# 參考層級說明
[reference-level-explanation]: #reference-level-explanation

下表列出了各受影響團隊的請求。
欄位中的「負責人」是預期執行設計／實作工作並由團隊進行審批的人員。


### cargo 團隊
| 目標                                                                                                                        | 負責人            | 備註 |
| ---                                                                                                                         | ---              | --- |
| *Approve RFC*                                                                                                               |                  |  |
| ↳ [Yank crates with a reason](https://rust-lang.github.io/rust-project-goals/2024h2/yank-crates-with-a-reason.html#ownership-and-team-asks)                                         | [二手掉包工程师][]       |  |
| *Design meeting*                                                                                                            |                  |  |
| ↳ [User-wide caching](https://rust-lang.github.io/rust-project-goals/2024h2/user-wide-cache.html#ownership-and-team-asks)                                                           | ![Help wanted][] |  |
| *Discussion and moral support*                                                                                              |                  |  |
| ↳ [Explore sandboxed build scripts](https://rust-lang.github.io/rust-project-goals/2024h2/sandboxed-build-script.html#ownership-and-team-asks)                                      | [Weihang Lo][]       |  |
| ↳ [Extend pubgrub to match cargo's dependency resolution](https://rust-lang.github.io/rust-project-goals/2024h2/pubgrub-in-cargo.html#ownership-and-team-asks)                      | [Jacob Finkelman][]          |  |
| ↳ [Begin resolving `cargo-semver-checks` blockers for merging into cargo](https://rust-lang.github.io/rust-project-goals/2024h2/cargo-semver-checks.html#ownership-and-team-asks)   | [Predrag Gruevski][]      |  |
| *Stabilization decision*                                                                                                    |                  |  |
| ↳ [Stabilize cargo-script](https://rust-lang.github.io/rust-project-goals/2024h2/cargo-script.html#ownership-and-team-asks)                                                         | [Ed Page][]           |  |
| ↳ [Yank crates with a reason](https://rust-lang.github.io/rust-project-goals/2024h2/yank-crates-with-a-reason.html#ownership-and-team-asks)                                         | [二手掉包工程师][]       |  |
| *Standard reviews*                                                                                                          |                  |  |
| ↳ [User-wide caching](https://rust-lang.github.io/rust-project-goals/2024h2/user-wide-cache.html#ownership-and-team-asks)                                                           | ![Help wanted][] |  |
| ↳ [Explore sandboxed build scripts](https://rust-lang.github.io/rust-project-goals/2024h2/sandboxed-build-script.html#ownership-and-team-asks)                                      | [Weihang Lo][]       |  |

### clippy 團隊
| 目標                                                                | 負責人    | 備註 |
| ---                                                                 | ---      | --- |
| *Standard reviews*                                                  |          |  |
| ↳ [Optimization work](https://rust-lang.github.io/rust-project-goals/2024h2/optimize-clippy.html#ownership-and-team-asks)   | [Alejandra González][] |  |

### compiler 團隊
| 目標                                                                                                                                  | 負責人                | 備註                          |
| ---                                                                                                                                   | ---                  | ---                            |
| *Collaboration with GSoC proc-macro project*                                                                                          |                      |                                |
| ↳ [Explore sandboxed build scripts](https://rust-lang.github.io/rust-project-goals/2024h2/sandboxed-build-script.html#ownership-and-team-asks)                                                | [Weihang Lo][]           |                                |
| *Discussion and moral support*                                                                                                        |                      |                                |
| ↳ [Stabilize parallel front end](https://rust-lang.github.io/rust-project-goals/2024h2/parallel-front-end.html#ownership-and-team-asks)                                                       | [Sparrow Li][]          |                                |
| *Policy decision*                                                                                                                     |                      |                                |
| ↳ [~~RFL on Rust CI~~](https://rust-lang.github.io/rust-project-goals/2024h2/rfl_stable.html#ownership-and-team-asks)                                                                         | [Jakub Beránek][]              |                                |
| *Standard reviews*                                                                                                                    |                      |                                |
| ↳ [Patterns of empty types](https://rust-lang.github.io/rust-project-goals/2024h2/Patterns-of-empty-types.html#ownership-and-team-asks)                                                       | [@Nadrieril][]           |                                |
| ↳ [Async drop experiments](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                          | [Vadim Petrochenkov][]        |                                |
| ↳ [Arbitrary self types v2](https://rust-lang.github.io/rust-project-goals/2024h2/rfl_stable.html#ownership-and-team-asks)                                                                    | [Adrian Taylor][]           |                                |
| ↳ [Use annotate-snippets for rustc diagnostic output](https://rust-lang.github.io/rust-project-goals/2024h2/annotate-snippets.html#ownership-and-team-asks)                                   | [Esteban Kuber][], [Scott Schafer][] |                                |
| ↳ [Ergonomic ref-counting](https://rust-lang.github.io/rust-project-goals/2024h2/ergonomic-rc.html#ownership-and-team-asks)                                                                   | [Jonathan Kelley][]          |                                |
| ↳ [Expose experimental LLVM features for automatic differentiation and GPU offloading](https://rust-lang.github.io/rust-project-goals/2024h2/Rust-for-SciComp.html#ownership-and-team-asks)   | [Manuel Drehwald][]              |                                |
| *dedicated reviewer*                                                                                                                  |                      |                                |
| ↳ [Production use of annotate-snippets](https://rust-lang.github.io/rust-project-goals/2024h2/annotate-snippets.html#ownership-and-team-asks)                                                 | [Esteban Kuber][], [Scott Schafer][] | [Esteban Kuber][] will be the reviewer |

### crates-io 團隊
| 目標                                                                                  | 負責人      | 備註 |
| ---                                                                                   | ---        | --- |
| *Approve RFC*                                                                         |            |  |
| ↳ [Yank crates with a reason](https://rust-lang.github.io/rust-project-goals/2024h2/yank-crates-with-a-reason.html#ownership-and-team-asks)   | [二手掉包工程师][] |  |
| *Standard reviews*                                                                    |            |  |
| ↳ [Yank crates with a reason](https://rust-lang.github.io/rust-project-goals/2024h2/yank-crates-with-a-reason.html#ownership-and-team-asks)   | [二手掉包工程师][] |  |
| *Try it out in crates.io*                                                             |            |  |
| ↳ [Yank crates with a reason](https://rust-lang.github.io/rust-project-goals/2024h2/yank-crates-with-a-reason.html#ownership-and-team-asks)   | [二手掉包工程师][] |  |

### lang 團隊
| 目標                                                                                                                                  | 負責人            | 備註               |
| ---                                                                                                                                   | ---              | ---                 |
| *Design meeting*                                                                                                                      |                  |                     |
| ↳ [Async closures](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                                  | [Michael Goulet][] | 預計 2 次會議 |
| ↳ [Trait for async iteration](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                       | [Eric Holk][]           | 預計 2 次會議 |
| ↳ [Async drop experiments](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                          | [Vadim Petrochenkov][]    | 預計 2 次會議 |
| ↳ [Ergonomic ref-counting](https://rust-lang.github.io/rust-project-goals/2024h2/ergonomic-rc.html#ownership-and-team-asks)                                                                   | [Jonathan Kelley][]      | 預計 2 次會議 |
| *Discussion and moral support*                                                                                                        |                  |                     |
| ↳ [Const traits](https://rust-lang.github.io/rust-project-goals/2024h2/const-traits.html#ownership-and-team-asks)                                                                             | [Deadbeef][]       |                     |
| ↳ [Patterns of empty types](https://rust-lang.github.io/rust-project-goals/2024h2/Patterns-of-empty-types.html#ownership-and-team-asks)                                                       | [@Nadrieril][]       |                     |
| ↳ ["Stabilizable" prototype for expanded const generics](https://rust-lang.github.io/rust-project-goals/2024h2/min_generic_const_arguments.html#ownership-and-team-asks)                      | [Boxy][]         |                     |
| *Lang-team experiment*                                                                                                                |                  |                     |
| ↳ [Expose experimental LLVM features for automatic differentiation and GPU offloading](https://rust-lang.github.io/rust-project-goals/2024h2/Rust-for-SciComp.html#ownership-and-team-asks)   | [Manuel Drehwald][]          | （已批准）          |
| *Org decision*                                                                                                                        |                  |                     |
| ↳ [Async WG reorganization](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                         | [Niko Matsakis][]    |                     |
| *RFC decision*                                                                                                                        |                  |                     |
| ↳ ["Send bound" problem](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                            | [Niko Matsakis][]    | ![Complete][]       |
| ↳ [Async closures](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                                  | [Michael Goulet][] |                     |
| ↳ [Trait for async iteration](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                       | [Eric Holk][]           |                     |
| ↳ [Derive smart pointer](https://rust-lang.github.io/rust-project-goals/2024h2/rfl_stable.html#ownership-and-team-asks)                                                                       | [Alice Ryhl][]        | ![Complete][]       |
| ↳ [Ergonomic ref-counting](https://rust-lang.github.io/rust-project-goals/2024h2/ergonomic-rc.html#ownership-and-team-asks)                                                                   | [Jonathan Kelley][]      |                     |
| *Stabilization decision*                                                                                                              |                  |                     |
| ↳ [Stabilize cargo-script](https://rust-lang.github.io/rust-project-goals/2024h2/cargo-script.html#ownership-and-team-asks)                                                                   | [Ed Page][]           |                     |
| ↳ ["Send bound" problem](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                            | [Niko Matsakis][]    |                     |
| ↳ [Async closures](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                                                                  | [Michael Goulet][] |                     |
| ↳ [Arbitrary self types v2](https://rust-lang.github.io/rust-project-goals/2024h2/rfl_stable.html#ownership-and-team-asks)                                                                    | [Adrian Taylor][]       |                     |
| ↳ [Derive smart pointer](https://rust-lang.github.io/rust-project-goals/2024h2/rfl_stable.html#ownership-and-team-asks)                                                                       | [Alice Ryhl][]        |                     |
| ↳ [`asm_goto`](https://rust-lang.github.io/rust-project-goals/2024h2/rfl_stable.html#ownership-and-team-asks)                                                                                 | [Gary Guo][]        |                     |
| ↳ [Pointers to static in constants](https://rust-lang.github.io/rust-project-goals/2024h2/rfl_stable.html#ownership-and-team-asks)                                                            | [Niko Matsakis][]    |                     |
| ↳ [Rust 2024 Edition](https://rust-lang.github.io/rust-project-goals/2024h2/Rust-2024-Edition.html#ownership-and-team-asks)                                                                   | [TC][]     |                     |
| ↳ [Associated type position impl trait](https://rust-lang.github.io/rust-project-goals/2024h2/ATPIT.html#ownership-and-team-asks)                                                             | [Oliver Scherer][]         |                     |

### leadership-council 團隊
| 目標                                                                             | 負責人         | 備註                       |
| ---                                                                              | ---           | ---                         |
| *RFC decision*                                                                   |               |                             |
| ↳ [Assemble project goal slate](https://rust-lang.github.io/rust-project-goals/2024h2/Project-goal-slate.html#ownership-and-team-asks)   | [Niko Matsakis][] | ![Complete][]               |
| ↳ [Rust 2024 Edition](https://rust-lang.github.io/rust-project-goals/2024h2/Rust-2024-Edition.html#ownership-and-team-asks)              | [TC][]  | ![Complete][] ([RFC #3501](https://github.com/rust-lang/rfcs/pull/3501)) |

### libs 團隊
| 目標                                                                                                    | 負責人         | 備註                                                                 |
| ---                                                                                                     | ---           | ---                                                                   |
| *Discussion and moral support*                                                                          |               |                                                                       |
| ↳ [Survey tools suitability for Std safety verification](https://rust-lang.github.io/rust-project-goals/2024h2/std-verification.html#ownership-and-team-asks)   | [Celina V.][]     |                                                                       |
| *Org decision*                                                                                          |               |                                                                       |
| ↳ [Async WG reorganization](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)                                           | [Niko Matsakis][] |                                                                       |
| *Standard review*                                                                                       |               |                                                                       |
| ↳ [Survey tools suitability for Std safety verification](https://rust-lang.github.io/rust-project-goals/2024h2/std-verification.html#ownership-and-team-asks)   | [Celina V.][]     | 我們希望將添加到分支的合約貢獻回上游。 |

### libs-api 團隊
| 目標                                                                     | 負責人             | 備註 |
| ---                                                                      | ---               | --- |
| *RFC decision*                                                           |                   |  |
| ↳ [Trait for async iteration](https://rust-lang.github.io/rust-project-goals/2024h2/async.html#ownership-and-team-asks)          | [Eric Holk][]            |  |
| ↳ [Ergonomic ref-counting](https://rust-lang.github.io/rust-project-goals/2024h2/ergonomic-rc.html#ownership-and-team-asks)      | [Jonathan Kelley][]       |  |
| *Stabilization decision*                                                 |                   |  |
| ↳ [Extended `offset_of` syntax](https://rust-lang.github.io/rust-project-goals/2024h2/rfl_stable.html#ownership-and-team-asks)   | [Ding Xiang Fei][] |  |

### rust-analyzer 團隊
| 目標                                                                                          | 負責人 | 備註 |
| ---                                                                                           | ---   | --- |
| *Standard reviews*                                                                            |       |  |
| ↳ [Stabilize next-generation solver in coherence](https://rust-lang.github.io/rust-project-goals/2024h2/next-solver.html#ownership-and-team-asks)     | [lcnr][] |  |
| ↳ [Support next-generation solver in rust-analyzer](https://rust-lang.github.io/rust-project-goals/2024h2/next-solver.html#ownership-and-team-asks)   | [lcnr][] |  |

### rustdoc 團隊
| 目標                                                                                               | 負責人           | 備註 |
| ---                                                                                                | ---             | --- |
| *Discussion and moral support*                                                                     |                 |  |
| ↳ [Make Rustdoc Search easier to learn](https://rust-lang.github.io/rust-project-goals/2024h2/rustdoc-search.html#ownership-and-team-asks)                 | [Michael Howell][]      |  |
| *RFC decision*                                                                                     |                 |  |
| ↳ [Stabilize doc_cfg](https://rust-lang.github.io/rust-project-goals/2024h2/doc_cfg.html#ownership-and-team-asks)                                          | [Guillaume Gomez][] |  |
| *Standard reviews*                                                                                 |                 |  |
| ↳ [Stabilize doc_cfg](https://rust-lang.github.io/rust-project-goals/2024h2/doc_cfg.html#ownership-and-team-asks)                                          | [Guillaume Gomez][] |  |
| ↳ [Implement "merged doctests" to save doctest time](https://rust-lang.github.io/rust-project-goals/2024h2/merged-doctests.html#ownership-and-team-asks)   | [Guillaume Gomez][] |  |

### rustdoc-frontend 團隊
| 目標                                                                                  | 負責人      | 備註 |
| ---                                                                                   | ---        | --- |
| *Design meeting*                                                                      |            |  |
| ↳ [Improve on any discovered weaknesses](https://rust-lang.github.io/rust-project-goals/2024h2/rustdoc-search.html#ownership-and-team-asks)   | [Michael Howell][] |  |
| *FCP review*                                                                          |            |  |
| ↳ [Improve on any discovered weaknesses](https://rust-lang.github.io/rust-project-goals/2024h2/rustdoc-search.html#ownership-and-team-asks)   | [Michael Howell][] |  |
| *Standard reviews*                                                                    |            |  |
| ↳ [Improve on any discovered weaknesses](https://rust-lang.github.io/rust-project-goals/2024h2/rustdoc-search.html#ownership-and-team-asks)   | [Michael Howell][] |  |

### types 團隊
| 目標                                                                                                               | 負責人         | 備註          |
| ---                                                                                                                | ---           | ---            |
| *Discussion and moral support*                                                                                     |               |                |
| ↳ [Const traits](https://rust-lang.github.io/rust-project-goals/2024h2/const-traits.html#ownership-and-team-asks)                                                          | [Deadbeef][]    |                |
| ↳ [Next-generation trait solver](https://rust-lang.github.io/rust-project-goals/2024h2/next-solver.html#ownership-and-team-asks)                                           | [lcnr][]         |                |
| ↳ ["Stabilizable" prototype for expanded const generics](https://rust-lang.github.io/rust-project-goals/2024h2/min_generic_const_arguments.html#ownership-and-team-asks)   | [Boxy][]      |                |
| *FCP decisions*                                                                                                    |               |                |
| ↳ [Associated type position impl trait](https://rust-lang.github.io/rust-project-goals/2024h2/ATPIT.html#ownership-and-team-asks)                                          | [Oliver Scherer][]      |                |
| *Stabilization decision*                                                                                           |               |                |
| ↳ [Stabilize next-generation solver in coherence](https://rust-lang.github.io/rust-project-goals/2024h2/next-solver.html#ownership-and-team-asks)                          | [lcnr][]         |                |
| ↳ [Rust 2024 Edition](https://rust-lang.github.io/rust-project-goals/2024h2/Rust-2024-Edition.html#ownership-and-team-asks)                                                | [TC][]  |                |
| ↳ [Associated type position impl trait](https://rust-lang.github.io/rust-project-goals/2024h2/ATPIT.html#ownership-and-team-asks)                                          | [Oliver Scherer][]      |                |
| *Standard reviews*                                                                                                 |               |                |
| ↳ [Stabilize next-generation solver in coherence](https://rust-lang.github.io/rust-project-goals/2024h2/next-solver.html#ownership-and-team-asks)                          | [lcnr][]         |                |
| ↳ [Support next-generation solver in rust-analyzer](https://rust-lang.github.io/rust-project-goals/2024h2/next-solver.html#ownership-and-team-asks)                        | [lcnr][]         |                |
| ↳ [Scalable Polonius support on nightly](https://rust-lang.github.io/rust-project-goals/2024h2/Polonius.html#ownership-and-team-asks)                                      | [Rémy Rakic][]          | [Matthew Jasper][] |
| ↳ [Testing infra + contributors for a-mir-formality](https://rust-lang.github.io/rust-project-goals/2024h2/a-mir-formality.html#ownership-and-team-asks)                   | [Niko Matsakis][] |                |


## 術語定義

以下是上文使用的術語定義：

* *Author RFC* 和 *Implementation* 意指實際撰寫程式碼、文件等。
* *Design meeting* 意指舉行同步會議以審查提案並提供反饋（不預期做出決定）。
* *RFC decisions* 意指審查 RFC 並決定是否接受。
* *Org decisions* 意指就組織或政策事務做出決定。
* *Secondary review*（次要審查）一個 RFC 意指該團隊與 RFC「間接相關」，預期會簡短審查。
* *Stabilizations* 意指審查穩定化報告並決定是否穩定化。
* *Standard reviews* 指對儲存庫的 PR 進行審查；這些 PR 預計不會過於龐大或複雜。
* 其他類型的決定：
    * [Lang team experiments](https://lang-team.rust-lang.org/how_to/experiment.html)（語言團隊實驗）用於新增尚無 RFC 的 nightly 功能。這些實驗僅限於受信任的貢獻者，用於解決設計細節，以便能夠撰寫 RFC。
    * Compiler [Major Change Proposal (MCP)](https://forge.rust-lang.org/compiler/mcp.html)（編譯器重大變更提案）用於提出「超出平均規模」的變更並從編譯器團隊獲得反饋。
    * Library [API Change Proposal (ACP)](https://std-dev-guide.rust-lang.org/development/feature-lifecycle.html)（函式庫 API 變更提案）描述對標準函式庫的變更。

<!-- Goals -->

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
[community]: https://www.rust-lang.org/governance/teams
[community-content]: https://github.com/rust-community/content-team
[community-events]: https://github.com/rust-community/events-team
[community-localization]: https://github.com/rust-lang/community-localization
[community-rustbridge]: https://github.com/rustbridge/team
[community-survey]: https://github.com/rust-lang/surveys
[compiler]: http://github.com/rust-lang/compiler-team
[compiler-contributors]: http://github.com/rust-lang/compiler-team
[core]: https://www.rust-lang.org/governance/teams
[council-librarians]: https://www.rust-lang.org/governance/teams
[crate-maintainers]: https://www.rust-lang.org/governance/teams
[crates-io]: https://github.com/rust-lang/crates.io
[crates-io-admins]: https://www.rust-lang.org/governance/teams
[crates-io-on-call]: https://www.rust-lang.org/governance/teams
[devtools]: https://github.com/rust-dev-tools/dev-tools-team
[docker]: https://www.rust-lang.org/governance/teams
[docs-rs]: https://github.com/rust-lang/docs.rs
[docs-rs-reviewers]: https://www.rust-lang.org/governance/teams
[emacs]: https://www.rust-lang.org/governance/teams
[foundation-email-redirects]: https://www.rust-lang.org/governance/teams
[fuchsia]: https://www.rust-lang.org/governance/teams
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
[project-async-crashdump-debugging]: https://github.com/rust-lang/async-crashdump-debugging-initiative
[project-const-generics]: https://github.com/rust-lang/project-const-generics
[project-const-traits]: https://www.rust-lang.org/governance/teams
[project-dyn-upcasting]: https://github.com/rust-lang/dyn-upcasting-coercion-initiative
[project-edition-2024]: https://www.rust-lang.org/governance/teams
[project-error-handling]: https://www.rust-lang.org/governance/teams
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
[risc-v]: https://www.rust-lang.org/governance/teams
[rust-analyzer]: https://github.com/rust-lang/rust-analyzer
[rust-analyzer-contributors]: https://github.com/rust-lang/rust-analyzer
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
[twitter]: https://www.rust-lang.org/governance/teams
[types]: https://github.com/rust-lang/types-team
[vim]: https://www.rust-lang.org/governance/teams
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
[wg-pgo]: https://rust-lang.github.io/compiler-team/working-groups/pgo/
[wg-polonius]: https://rust-lang.github.io/compiler-team/working-groups/polonius/
[wg-polymorphization]: https://rust-lang.github.io/compiler-team/working-groups/polymorphization/
[wg-prioritization]: https://rust-lang.github.io/compiler-team/working-groups/prioritization/
[wg-rfc-2229]: https://rust-lang.github.io/compiler-team/working-groups/rfc-2229/
[wg-rust-by-example]: https://github.com/rust-lang/rust-by-example
[wg-rustc-dev-guide]: https://rust-lang.github.io/compiler-team/working-groups/rustc-dev-guide/
[wg-rustc-reading-club]: https://rust-lang.github.io/rustc-reading-club/
[wg-safe-transmute]: https://github.com/rust-lang/project-safe-transmute
[wg-secure-code]: https://github.com/rust-secure-code/wg
[wg-security-response]: https://github.com/rust-lang/wg-security-response
[wg-self-profile]: https://rust-lang.github.io/compiler-team/working-groups/self-profile/
[wg-triage]: https://www.rust-lang.org/governance/teams
[windows]: https://www.rust-lang.org/governance/teams


[Boxy]: https://github.com/BoxyUwU
[Alice Ryhl]: https://github.com/Darksonn
[Guillaume Gomez]: https://github.com/GuillaumeGomez
[Jakub Beránek]: https://github.com/Kobzol
[Scott Schafer]: https://github.com/Muscraft
[@Nadrieril]: https://github.com/Nadrieril
[Sparrow Li]: https://github.com/SparrowLii
[Manuel Drehwald]: https://github.com/ZuseZ4
[Adrian Taylor]: https://github.com/adetaylor
[Alejandra González]: https://github.com/blyxyas
[Celina V.]: https://github.com/celinval
[Michael Goulet]: https://github.com/compiler-errors
[Ding Xiang Fei]: https://github.com/dingxiangfei2009
[Jacob Finkelman]: https://github.com/eh2406
[Eric Holk]: https://github.com/eholk
[Ed Page]: https://github.com/epage
[Esteban Kuber]: https://github.com/estebank
[Deadbeef]: https://github.com/fee1-dead
[二手掉包工程师]: https://github.com/hi-rustin
[Jonathan Kelley]: https://github.com/jkelleyrtp
[Josh Triplett]: https://github.com/joshtriplett
[lcnr]: https://github.com/lcnr
[Rémy Rakic]: https://github.com/lqd
[Matthew Jasper]: https://github.com/matthewjasper
[Gary Guo]: https://github.com/nbdd0121
[Niko Matsakis]: https://github.com/nikomatsakis
[Michael Howell]: https://github.com/notriddle
[Predrag Gruevski]: https://github.com/obi1kenobi
[Oliver Scherer]: https://github.com/oli-obk
[Vadim Petrochenkov]: https://github.com/petrochenkov
[Tyler Mandry]: https://github.com/tmandry
[TC]: https://github.com/traviscross
[Weihang Lo]: https://github.com/weihanglo


[Complete]: https://img.shields.io/badge/Complete-green
[Help wanted]: https://img.shields.io/badge/Help%20wanted-yellow
[Not funded]: https://img.shields.io/badge/Not%20yet%20funded-red
[TBD]: https://img.shields.io/badge/TBD-red
[Team]: https://img.shields.io/badge/Team%20ask-red
