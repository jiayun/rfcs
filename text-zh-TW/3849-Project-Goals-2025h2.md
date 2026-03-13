> 本文為 [RFC 3849](https://rust-lang.github.io/rfcs/3849-Project-Goals-2025h2.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: (fill me in with today's date, YYYY-MM-DD)
- RFC PR: [rust-lang/rfcs#3849](https://github.com/rust-lang/rfcs/issues/3849)
- Rust Issue: N/A

## 摘要
[summary]: #summary

提出 2025H2 的 41 項目標提案。

## 動機

2025h2 目標清單包含 41 個專案目標，我們從中選出了一部分作為**旗艦目標（flagship goals）**。旗艦目標代表各 Rust 團隊當前最優先推進的工作。


## 使用者導向說明
[guide-level-explanation]: #guide-level-explanation

### Rust 的使命

我們的目標是為了進一步實現 Rust 的使命——讓撰寫和維護*基礎軟體（foundational software）*變得更加觸手可及。所謂基礎軟體，是指支撐其他一切的軟體：開發者依賴的 CLI 工具與開發基礎設施、執行應用程式的雲端平台、我們身邊嵌入式裝置中的系統，以及日益重要的作業系統核心與作業系統本身。

基礎軟體有特別嚴苛的要求：可靠性至關重要，因為當基礎崩潰，建立在其上的一切也會跟著崩潰。效能開銷必須降至最低，因為它成為上層能夠達到的效能下限。傳統上，要滿足這些要求，只能在 C/C++ 的強大但危險，與高階語言在特定限制下的安全但受限之間作出取捨。

Rust 改變了這種平衡，它將零成本抽象（zero-cost abstractions）與記憶體安全保證結合在一起，讓你往往能以低階效能撰寫高階程式碼。雖然 Rust 的主要關注點仍是基礎軟體，我們也認識到支援高階應用程式有助於找出人體工學改進方向，使所有使用者受益，並讓開發者得以在整個技術棧中使用 Rust。

### 旗艦目標

本期我們有 12 個旗艦目標，分為四個主題：

* [超越 `&`](#超越-)，讓使用者定義的智慧指標（smart pointers）能像 Rust 內建的參考 `&` 一樣易於使用。
* [解鎖休眠的 trait](#解鎖休眠的-trait)，擴展 Rust trait 系統的核心功能，解除語言互通、借用迭代器等長期期盼功能的阻礙。
* [更靈活、更快速的編譯](#更靈活更快速的-rust-編譯)，加快 Rust 程式的建置速度，並改善嵌入式使用、消毒器（sanitizers）等特殊建置情境的支援。
* [更高階的 Rust](#更高階的-rust)，讓 Rust 中的高階使用模式更加方便。

#### 「超越 `&`」

| 目標 | 負責人 | 團隊與推動者 |
| :-- | :-- | :-- |
| [重新借用 trait（Reborrow traits）](https://rust-lang.github.io/rust-project-goals/2025h2/autoreborrow-traits.html) | [Aapo Alasuutari][] | [compiler] ([Oliver Scherer][])、[lang] ([Tyler Mandry][]) |
| [設計解決欄位投影（Field Projections）的語言特性](https://rust-lang.github.io/rust-project-goals/2025h2/field-projections.html) | [Benno Lossin][] | [lang] ([Tyler Mandry][]) |
| [繼續試驗 Pin 人體工學](https://rust-lang.github.io/rust-project-goals/2025h2/pin-ergonomics.html) | [Frank King][] | [compiler] ([Oliver Scherer][])、[lang] ([TC][]) |


Rust 的核心價值主張之一是它是一門「以函式庫為基礎的語言」——函式庫可以建立看起來像內建語言功能的抽象，即使它們其實不是。`Rc` 和 `Arc` 等智慧指標型別就是最好的例子，它們純粹以標準函式庫實作，卻感覺像是原生語言特性。然而，Rust 的內建參考型別（`&T` 和 `&mut T`）具有使用者定義的智慧指標無法複製的特殊能力。這造成了「二等公民」問題——自訂指標型別無法提供與內建參考相同的人體工學體驗。

「超越 `&`」計畫旨在讓 `&` 的特殊能力可被共用，使函式庫作者能夠建立在語法和人體工學上真正與內建參考無從區分的智慧指標。這將使跨語言互通（例如對 C++ 或 Python 等其他語言物件的參考）中的智慧指標更具人體工學，也讓 Rust for Linux 等使用智慧指標來表達特定資料結構的底層專案受益。

#### 「解鎖休眠的 trait」

| 目標 | 負責人 | 團隊與推動者 |
| :-- | :-- | :-- |
| [演進 trait 層次結構（Evolving trait hierarchies）](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html) | [Taylor Cramer][] | [compiler]、[lang] ([Taylor Cramer][])、[libs-api]、[types] ([Oliver Scherer][]) |
| [就地初始化（In-place initialization）](https://rust-lang.github.io/rust-project-goals/2025h2/in-place-initialization.html) | [Alice Ryhl][] | [lang] ([Taylor Cramer][]) |
| [下一代 trait 求解器（Next-generation trait solver）](https://rust-lang.github.io/rust-project-goals/2025h2/next-solver.html) | [lcnr][] | [types] ([lcnr][]) |
| [Nightly 上可穩定化的 Polonius 支援](https://rust-lang.github.io/rust-project-goals/2025h2/polonius.html) | [Rémy Rakic][] | [types] ([Jack Huey][]) |


Rust 的 trait 系統是其最強大的特性之一，但它有許多長期存在的限制，阻礙了新模式的採用。此類別的目標解除了以下幾項新功能的阻礙：

* [Polonius](https://rust-lang.github.io/rust-project-goals/2025h2/./polonius.html) 將啟用新的借用模式，特別是[解除「借用迭代器（lending iterators）」的阻礙](https://github.com/rust-lang/rust/issues/92985)。在過去幾個目標週期中，我們確定了一個能解決最重要情況、相對簡單且可最佳化的 Polonius「alpha」版本。2025H2 的目標是以可在 2026 年穩定化的形式實作此演算法。
* [下一代 trait 求解器](https://rust-lang.github.io/rust-project-goals/2025h2/./next-solver.html)是重構後的 trait 求解器，除了修正許多現有的錯誤和不健全問題，還解除了對隱含約束（implied bounds）、負向 impl 等眾多語言特性的改進阻礙。在過去幾個目標週期中，trait 求解器從早期原型發展到在一致性（coherence）中正式投入生產使用。2025H2 的目標是為其穩定化做準備。
* [演進 trait 層次結構](https://rust-lang.github.io/rust-project-goals/2025h2/./evolving-traits.html)的工作將使我們能夠將現有 trait 的某些部分重構為新的父 trait（supertrait），以便單獨使用。這解除了現有 trait 不夠通用的一些特性阻礙，特別是穩定化對自訂接收器型別（custom receiver types）的支援——這是一個先前因依賴此重構而受阻的專案目標。這也將使在標準函式庫中提供穩定的 trait 更加安全，同時保留未來演進的能力。
* [擴展 Rust 的 `Sized` 層次結構](https://rust-lang.github.io/rust-project-goals/2025h2/./scalable-vectors.html)的工作將允許我們表達既非 `Sized` 也非 `?Sized` 的型別，例如外部型別（無大小）或 ARM 可擴展向量擴展（SVE，大小在執行時才已知，而非編譯時）。此目標建立在前幾個專案目標週期中撰寫的 [RFC #3729](https://github.com/rust-lang/rfcs/pull/3729) 和 [RFC #3838](https://github.com/rust-lang/rfcs/pull/3838) 之上。
* [就地初始化](https://rust-lang.github.io/rust-project-goals/2025h2/./in-place-initialization.html)允許建立與記憶體中特定位置綁定的結構體和值。雖然直接對進行進階 C 互通的專案很有用，它也解除了將 `dyn Trait` 擴展以支援 `async fn` 和 `-> impl Trait` 方法的阻礙，因為編譯此類方法需要被呼叫方能夠回傳一個呼叫方不知道大小的 future。

#### 「更靈活、更快速的 Rust 編譯」

| 目標 | 負責人 | 團隊與推動者 |
| :-- | :-- | :-- |
| [build-std](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html) | [David Wood][] | [cargo] ([Eric Huss][])、[compiler] ([David Wood][])、[libs] ([Amanieu d'Antras][]) |
| [推廣平行前端（Promoting Parallel Front End）](https://rust-lang.github.io/rust-project-goals/2025h2/parallel-front-end.html) | [Sparrow Li][] | [compiler] |
| [生產就緒的 cranelift 後端](https://rust-lang.github.io/rust-project-goals/2025h2/production-ready-cranelift.html) | [Folkert de Vries][] | [compiler]、[wg-compiler-performance] |


「更靈活、更快速的編譯」計畫專注於改善 Rust 的建置系統，以更好地服務特殊使用情境和日常開發工作流程：

* 我們正透過以下方式改善編譯效能：（1）[編譯器前端的平行編譯](https://rust-lang.github.io/rust-project-goals/2025h2/./parallel-front-end.html)，可帶來 20-30% 的建置加速；（2）[讓 Cranelift 後端在開發使用中達到生產就緒狀態](https://rust-lang.github.io/rust-project-goals/2025h2/./production-ready-cranelift.html)，相較 LLVM，在 debug 建置的程式碼生成速度上約提升 20%。
* 我們正在努力[穩定化 `-Zbuild-std` 功能的核心 MVP](https://rust-lang.github.io/rust-project-goals/2025h2/./build-std.html)，該功能允許開發者以自訂編譯器旗標從原始碼重新建置標準函式庫。這解除了嵌入式開發者和 Rust for Linux 等底層專案的關鍵使用情境阻礙，同時也啟用了改進，例如在標準函式庫中使用消毒器，或以除錯資訊建置 `std`。

#### 「更高階的 Rust」

| 目標 | 負責人 | 團隊與推動者 |
| :-- | :-- | :-- |
| [穩定化 cargo-script](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-script.html) | [Ed Page][] | [cargo] ([Ed Page][])、[compiler]、[lang] ([Josh Triplett][])、[lang-docs] ([Josh Triplett][]) |
| [人體工學參考計數（Ergonomic ref-counting）：RFC 決策與預覽](https://rust-lang.github.io/rust-project-goals/2025h2/ergonomic-rc.html) | [Niko Matsakis][] | [compiler] ([Santiago Pastorino][])、[lang] ([Niko Matsakis][]) |


人們通常因基礎使用情境而開始使用 Rust，在這些情境中，對效能或可靠性的要求使 Rust 成為顯而易見的選擇。但一旦習慣了它，他們往往發現自己甚至在較高階的使用情境中——例如腳本撰寫、Web 服務，甚至 GUI 應用程式——也會轉向 Rust。對於這些高階使用情境，Rust 往往「出乎意料地順手」，除了一些特定的痛點之外——這些痛點雖然影響所有 Rust 使用者，但在高階使用情境中尤為突出。我們計畫在本期於此領域推進兩個旗艦目標：

* 我們的目標是穩定化 [cargo script](https://rust-lang.github.io/rust-project-goals/2025h2/./cargo-script.html)，此功能允許單一檔案的 Rust 程式嵌入其依賴項，使得撰寫小型工具、分享程式碼範例以及建立可重現的 bug 報告時，無需完整 Cargo 專案的額外負擔。
* 我們的目標是最終確定[人體工學參考計數（ergonomic ref-counting）](https://rust-lang.github.io/rust-project-goals/2025h2/./ergonomic-rc.html)的設計，並最終確定實驗性實作功能，使其準備好進行 beta 測試。人體工學參考計數讓使用 `Rc` 和 `Arc` 等參考計數型別（尤其是在閉包中）變得不那麼繁瑣。

### 專案目標

完整的專案目標清單如下。這些目標都已確定了負責人，他們將推動工作向前推進，且擁有可行的工作計畫。目標包含對所列 Rust 團隊的請求，這些請求在下方的[參考層次說明](#reference-level-explanation)章節中有詳細記錄。

**受邀目標（Invited goals）。** 以下部分目標為「受邀目標」，這意味著要實現該目標，需要有人挺身而出擔任負責人。要找到受邀目標，請查看下表中的 ![Help wanted][] 徽章。受邀目標已為團隊預留了容量和導師，因此如果你正在尋找幫助 Rust 進步的方式，它們是參與的好管道。

| 目標 | 負責人 | 團隊與推動者 |
| :-- | :-- | :-- |
| [開發保持 FLS 更新的能力](https://rust-lang.github.io/rust-project-goals/2025h2/FLS-up-to-date-capabilities.html) | [Pete LeVasseur][] | [bootstrap] ([Jakub Beránek][])、[lang] ([Niko Matsakis][])、[opsem]、[spec] ([Pete LeVasseur][])、[types] |
| [將 Rust for Linux 引入穩定版 Rust：編譯器特性](https://rust-lang.github.io/rust-project-goals/2025h2/Rust-for-Linux-compiler.html) | [Tomas Sedovic][] | [compiler] ([Wesley Wiser][]) |
| [將 Rust for Linux 引入穩定版 Rust：語言特性](https://rust-lang.github.io/rust-project-goals/2025h2/Rust-for-Linux-language.html) | [Tomas Sedovic][] | [lang] ([Josh Triplett][])、[lang-docs] ([TC][]) |
| [在 a-mir-formality 中進行借用檢查](https://rust-lang.github.io/rust-project-goals/2025h2/a-mir-formality.html) | [Niko Matsakis][] | [types] ([Niko Matsakis][]) |
| [重新借用 trait（Reborrow traits）](https://rust-lang.github.io/rust-project-goals/2025h2/autoreborrow-traits.html) | [Aapo Alasuutari][] | [compiler] ([Oliver Scherer][])、[lang] ([Tyler Mandry][]) |
| [build-std](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html) | [David Wood][] | [cargo] ([Eric Huss][])、[compiler] ([David Wood][])、[libs] ([Amanieu d'Antras][]) |
| [Prototype Cargo 建置分析](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-build-analysis.html) | [Weihang Lo][] | [cargo] ([Weihang Lo][]) |
| [重新設計 Cargo 建置目錄結構](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-build-dir-layout.html) | [Ross Sullivan][] | [cargo] ([Weihang Lo][]) |
| [Prototype 一套新的 Cargo「底層（plumbing）」指令](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-plumbing.html) | ![Help Wanted][] | [cargo] |
| [穩定化 cargo-script](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-script.html) | [Ed Page][] | [cargo] ([Ed Page][])、[compiler]、[lang] ([Josh Triplett][])、[lang-docs] ([Josh Triplett][]) |
| [繼續解決將 `cargo-semver-checks` 合併入 cargo 的阻礙](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-semver-checks.html) | [Predrag Gruevski][] | [cargo] ([Ed Page][])、[rustdoc] ([Alona Enraght-Moony][]) |
| [在程式碼生成中發出 Retag](https://rust-lang.github.io/rust-project-goals/2025h2/codegen_retags.html) | [Ian McCormack][] | [compiler] ([Ralf Jung][])、[opsem] ([Ralf Jung][]) |
| [Rust 的全面 niche 檢查](https://rust-lang.github.io/rust-project-goals/2025h2/comprehensive-niche-checks.html) | [Bastian Kersting][] | [compiler] ([Ben Kimock][])、[opsem] ([Ben Kimock][]) |
| [常數泛型（Const Generics）](https://rust-lang.github.io/rust-project-goals/2025h2/const-generics.html) | [Boxy][] | [lang] ([Niko Matsakis][]) |
| [人體工學參考計數：RFC 決策與預覽](https://rust-lang.github.io/rust-project-goals/2025h2/ergonomic-rc.html) | [Niko Matsakis][] | [compiler] ([Santiago Pastorino][])、[lang] ([Niko Matsakis][]) |
| [演進 trait 層次結構](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html) | [Taylor Cramer][] | [compiler]、[lang] ([Taylor Cramer][])、[libs-api]、[types] ([Oliver Scherer][]) |
| [設計解決欄位投影的語言特性](https://rust-lang.github.io/rust-project-goals/2025h2/field-projections.html) | [Benno Lossin][] | [lang] ([Tyler Mandry][]) |
| [完成 std::offload 模組](https://rust-lang.github.io/rust-project-goals/2025h2/finishing-gpu-offload.html) | [Manuel Drehwald][] | [compiler] ([Manuel Drehwald][])、[lang] ([TC][]) |
| [在 Rust CI 中為 GCC 後端執行更多測試](https://rust-lang.github.io/rust-project-goals/2025h2/gcc-backend-tests.html) | [Guillaume Gomez][] | [compiler] ([Wesley Wiser][])、[infra] ([Marco Ieni][]) |
| [就地初始化](https://rust-lang.github.io/rust-project-goals/2025h2/in-place-initialization.html) | [Alice Ryhl][] | [lang] ([Taylor Cramer][]) |
| [C++/Rust 互通問題空間映射](https://rust-lang.github.io/rust-project-goals/2025h2/interop-problem-map.html) | [Jon Bauman][] | [compiler] ([Oliver Scherer][])、[lang] ([Tyler Mandry][])、[libs] ([David Tolnay][])、[opsem] |
| [完成 libtest json 輸出實驗](https://rust-lang.github.io/rust-project-goals/2025h2/libtest-json.html) | [Ed Page][] | [cargo] ([Ed Page][])、[libs-api]、[testing-devex] |
| [MIR 移動消除（MIR move elimination）](https://rust-lang.github.io/rust-project-goals/2025h2/mir-move-elimination.html) | [Amanieu d'Antras][] | [compiler]、[lang] ([Amanieu d'Antras][])、[opsem]、[wg-mir-opt] |
| [下一代 trait 求解器](https://rust-lang.github.io/rust-project-goals/2025h2/next-solver.html) | [lcnr][] | [types] ([lcnr][]) |
| [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h2/open-namespaces.html) | ![Help Wanted][] | [cargo] ([Ed Page][])、[compiler] ([b-naber][])、[crates-io] ([Carol Nichols][]) |
| [推廣平行前端](https://rust-lang.github.io/rust-project-goals/2025h2/parallel-front-end.html) | [Sparrow Li][] | [compiler] |
| [繼續試驗 Pin 人體工學](https://rust-lang.github.io/rust-project-goals/2025h2/pin-ergonomics.html) | [Frank King][] | [compiler] ([Oliver Scherer][])、[lang] ([TC][]) |
| [Nightly 上可穩定化的 Polonius 支援](https://rust-lang.github.io/rust-project-goals/2025h2/polonius.html) | [Rémy Rakic][] | [types] ([Jack Huey][]) |
| [生產就緒的 cranelift 後端](https://rust-lang.github.io/rust-project-goals/2025h2/production-ready-cranelift.html) | [Folkert de Vries][] | [compiler]、[wg-compiler-performance] |
| [穩定化公開/私有依賴項](https://rust-lang.github.io/rust-project-goals/2025h2/pub-priv.html) | ![Help Wanted][] | [cargo] ([Ed Page][])、[compiler] |
| [擴展 Rust 參考文件以規範更多語言層面](https://rust-lang.github.io/rust-project-goals/2025h2/reference-expansion.html) | [Josh Triplett][] | [lang-docs] ([Josh Triplett][])、[spec] ([Josh Triplett][]) |
| [反射與 comptime](https://rust-lang.github.io/rust-project-goals/2025h2/reflection-and-comptime.html) | [Oliver Scherer][] | [compiler] ([Oliver Scherer][])、[lang] ([Scott McMurray][])、[libs] ([Josh Triplett][]) |
| [重新連結而非重新建置（Relink don't Rebuild）](https://rust-lang.github.io/rust-project-goals/2025h2/relink-dont-rebuild.html) | [Jane Lusby][] | [cargo]、[compiler] |
| [Rust 願景文件](https://rust-lang.github.io/rust-project-goals/2025h2/rust-vision-doc.html) | [Niko Matsakis][] | [leadership-council] |
| [rustc-perf 改進](https://rust-lang.github.io/rust-project-goals/2025h2/rustc-perf-improvements.html) | [James][] | [compiler]、[infra] |
| [穩定化 rustdoc `doc_cfg` 功能](https://rust-lang.github.io/rust-project-goals/2025h2/rustdoc-doc-cfg.html) | [Guillaume Gomez][] | [rustdoc] ([Guillaume Gomez][]) |
| [為 rustdoc 團隊新增團隊章程](https://rust-lang.github.io/rust-project-goals/2025h2/rustdoc-team-charter.html) | [Guillaume Gomez][] | [rustdoc] ([Guillaume Gomez][]) |
| [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html) | [David Wood][] | [compiler] ([David Wood][])、[lang] ([Niko Matsakis][])、[libs] ([Amanieu d'Antras][])、[types] |
| [Rust MemorySanitizer 和 ThreadSanitizer 支援穩定化](https://rust-lang.github.io/rust-project-goals/2025h2/stabilization-of-sanitizer-support.html) | [Jakob Koschel][] | [bootstrap]、[compiler]、[infra]、[project-exploit-mitigations] |
| [型別系統文件](https://rust-lang.github.io/rust-project-goals/2025h2/typesystem-docs.html) | [Boxy][] | [types] ([Boxy][]) |
| [不安全欄位（Unsafe Fields）](https://rust-lang.github.io/rust-project-goals/2025h2/unsafe-fields.html) | [Jack Wrenn][] | [compiler] ([Jack Wrenn][])、[lang] ([Scott McMurray][]) |


## 參考層次說明
[reference-level-explanation]: #reference-level-explanation

### 依推動者分類的目標

誰在推動哪些目標？

| 推動者 | 數量 | 目標 |
| :-- | :-- | :-- |
| [Amanieu d'Antras][] | 3 | ° [MIR 移動消除](https://rust-lang.github.io/rust-project-goals/2025h2/mir-move-elimination.html)<br>° [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html)<br>° [build-std](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html) |
| [Guillaume Gomez][] | 2 | ° [為 rustdoc 團隊新增團隊章程](https://rust-lang.github.io/rust-project-goals/2025h2/rustdoc-team-charter.html)<br>° [穩定化 rustdoc `doc_cfg` 功能](https://rust-lang.github.io/rust-project-goals/2025h2/rustdoc-doc-cfg.html) |
| [Pete LeVasseur][] | 1 | ° [開發保持 FLS 更新的能力](https://rust-lang.github.io/rust-project-goals/2025h2/FLS-up-to-date-capabilities.html) |
| [Ralf Jung][] | 1 | ° [在程式碼生成中發出 Retag](https://rust-lang.github.io/rust-project-goals/2025h2/codegen_retags.html) |
| [Wesley Wiser][] | 2 | ° [將 Rust for Linux 引入穩定版 Rust：編譯器特性](https://rust-lang.github.io/rust-project-goals/2025h2/Rust-for-Linux-compiler.html)<br>° [在 Rust CI 中為 GCC 後端執行更多測試](https://rust-lang.github.io/rust-project-goals/2025h2/gcc-backend-tests.html) |
| [Manuel Drehwald][] | 1 | ° [完成 std::offload 模組](https://rust-lang.github.io/rust-project-goals/2025h2/finishing-gpu-offload.html) |
| [Alona Enraght-Moony][] | 1 | ° [繼續解決將 `cargo-semver-checks` 合併入 cargo 的阻礙](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-semver-checks.html) |
| [b-naber][] | 1 | ° [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h2/open-namespaces.html) |
| [Boxy][] | 1 | ° [型別系統文件](https://rust-lang.github.io/rust-project-goals/2025h2/typesystem-docs.html) |
| [Carol Nichols][] | 1 | ° [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h2/open-namespaces.html) |
| [Taylor Cramer][] | 2 | ° [演進 trait 層次結構](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html)<br>° [就地初始化](https://rust-lang.github.io/rust-project-goals/2025h2/in-place-initialization.html) |
| [David Wood][] | 2 | ° [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html)<br>° [build-std](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html) |
| [David Tolnay][] | 1 | ° [C++/Rust 互通問題空間映射](https://rust-lang.github.io/rust-project-goals/2025h2/interop-problem-map.html) |
| [Eric Huss][] | 1 | ° [build-std](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html) |
| [Ed Page][] | 5 | ° [繼續解決將 `cargo-semver-checks` 合併入 cargo 的阻礙](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-semver-checks.html)<br>° [完成 libtest json 輸出實驗](https://rust-lang.github.io/rust-project-goals/2025h2/libtest-json.html)<br>° [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h2/open-namespaces.html)<br>° [穩定化 cargo-script](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-script.html)<br>° [穩定化公開/私有依賴項](https://rust-lang.github.io/rust-project-goals/2025h2/pub-priv.html) |
| [Jack Huey][] | 1 | ° [Nightly 上可穩定化的 Polonius 支援](https://rust-lang.github.io/rust-project-goals/2025h2/polonius.html) |
| [Josh Triplett][] | 4 | ° [擴展 Rust 參考文件以規範更多語言層面](https://rust-lang.github.io/rust-project-goals/2025h2/reference-expansion.html)<br>° [將 Rust for Linux 引入穩定版 Rust：語言特性](https://rust-lang.github.io/rust-project-goals/2025h2/Rust-for-Linux-language.html)<br>° [穩定化 cargo-script](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-script.html)<br>° [反射與 comptime](https://rust-lang.github.io/rust-project-goals/2025h2/reflection-and-comptime.html) |
| [Jack Wrenn][] | 1 | ° [不安全欄位](https://rust-lang.github.io/rust-project-goals/2025h2/unsafe-fields.html) |
| [Jakub Beránek][] | 1 | ° [開發保持 FLS 更新的能力](https://rust-lang.github.io/rust-project-goals/2025h2/FLS-up-to-date-capabilities.html) |
| [lcnr][] | 1 | ° [下一代 trait 求解器](https://rust-lang.github.io/rust-project-goals/2025h2/next-solver.html) |
| [Marco Ieni][] | 1 | ° [在 Rust CI 中為 GCC 後端執行更多測試](https://rust-lang.github.io/rust-project-goals/2025h2/gcc-backend-tests.html) |
| [Niko Matsakis][] | 5 | ° [在 a-mir-formality 中進行借用檢查](https://rust-lang.github.io/rust-project-goals/2025h2/a-mir-formality.html)<br>° [常數泛型](https://rust-lang.github.io/rust-project-goals/2025h2/const-generics.html)<br>° [開發保持 FLS 更新的能力](https://rust-lang.github.io/rust-project-goals/2025h2/FLS-up-to-date-capabilities.html)<br>° [人體工學參考計數：RFC 決策與預覽](https://rust-lang.github.io/rust-project-goals/2025h2/ergonomic-rc.html)<br>° [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html) |
| [Oliver Scherer][] | 5 | ° [C++/Rust 互通問題空間映射](https://rust-lang.github.io/rust-project-goals/2025h2/interop-problem-map.html)<br>° [繼續試驗 Pin 人體工學](https://rust-lang.github.io/rust-project-goals/2025h2/pin-ergonomics.html)<br>° [演進 trait 層次結構](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html)<br>° [重新借用 trait](https://rust-lang.github.io/rust-project-goals/2025h2/autoreborrow-traits.html)<br>° [反射與 comptime](https://rust-lang.github.io/rust-project-goals/2025h2/reflection-and-comptime.html) |
| [Vadim Petrochenkov][] | 1 | ° [委派（Delegation）](https://rust-lang.github.io/rust-project-goals/2025h2/delegation.html) |
| [Ben Kimock][] | 1 | ° [Rust 的全面 niche 檢查](https://rust-lang.github.io/rust-project-goals/2025h2/comprehensive-niche-checks.html) |
| [Scott McMurray][] | 2 | ° [不安全欄位](https://rust-lang.github.io/rust-project-goals/2025h2/unsafe-fields.html)<br>° [反射與 comptime](https://rust-lang.github.io/rust-project-goals/2025h2/reflection-and-comptime.html) |
| [Santiago Pastorino][] | 1 | ° [人體工學參考計數：RFC 決策與預覽](https://rust-lang.github.io/rust-project-goals/2025h2/ergonomic-rc.html) |
| [Tyler Mandry][] | 4 | ° [C++/Rust 互通問題空間映射](https://rust-lang.github.io/rust-project-goals/2025h2/interop-problem-map.html)<br>° [設計解決欄位投影的語言特性](https://rust-lang.github.io/rust-project-goals/2025h2/field-projections.html)<br>° [在程式碼生成中發出 Retag](https://rust-lang.github.io/rust-project-goals/2025h2/codegen_retags.html)<br>° [重新借用 trait](https://rust-lang.github.io/rust-project-goals/2025h2/autoreborrow-traits.html) |
| [TC][] | 3 | ° [繼續試驗 Pin 人體工學](https://rust-lang.github.io/rust-project-goals/2025h2/pin-ergonomics.html)<br>° [完成 std::offload 模組](https://rust-lang.github.io/rust-project-goals/2025h2/finishing-gpu-offload.html)<br>° [將 Rust for Linux 引入穩定版 Rust：語言特性](https://rust-lang.github.io/rust-project-goals/2025h2/Rust-for-Linux-language.html) |
| [Weihang Lo][] | 2 | ° [Prototype Cargo 建置分析](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-build-analysis.html)<br>° [重新設計 Cargo 建置目錄結構](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-build-dir-layout.html) |


### 團隊請求

下表重點說明各受影響團隊的請求事項。
欄位中的「負責人」是預期執行設計/實作工作並由團隊審核的人員。


#### bootstrap 團隊
| 目標 | [指定 r?][valid_team_asks] |
| :-- | :-- |
| [開發保持 FLS 更新的能力](https://rust-lang.github.io/rust-project-goals/2025h2/FLS-up-to-date-capabilities.html) | |
| [Rust MemorySanitizer 和 ThreadSanitizer 支援穩定化](https://rust-lang.github.io/rust-project-goals/2025h2/stabilization-of-sanitizer-support.html) | ✅ |

#### cargo 團隊
| 目標 | [設計會議][valid_team_asks] | [RFC][valid_team_asks] |
| :-- | :-- | :-- |
| [繼續解決將 `cargo-semver-checks` 合併入 cargo 的阻礙](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-semver-checks.html) | | |
| [完成 libtest json 輸出實驗](https://rust-lang.github.io/rust-project-goals/2025h2/libtest-json.html) | | |
| [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h2/open-namespaces.html) | | |
| [Prototype Cargo 建置分析](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-build-analysis.html) | | |
| [Prototype 一套新的 Cargo「底層」指令](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-plumbing.html) | | |
| [重新連結而非重新建置](https://rust-lang.github.io/rust-project-goals/2025h2/relink-dont-rebuild.html) | | |
| [重新設計 Cargo 建置目錄結構](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-build-dir-layout.html) | | |
| [穩定化 cargo-script](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-script.html) | | |
| [穩定化公開/私有依賴項](https://rust-lang.github.io/rust-project-goals/2025h2/pub-priv.html) | | |
| [build-std](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html) | \*1 | ✅ |


\*1: 審查初始 RFC 草稿（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html)）

#### compiler 團隊
| 目標 | [指定 r?][valid_team_asks] | [實驗][valid_team_asks] | [設計會議][valid_team_asks] | [RFC][valid_team_asks] | [MCP][valid_team_asks] | [穩定化][valid_team_asks] | [政策][valid_team_asks] |
| :-- | :-- | :-- | :-- | :-- | :-- | :-- | :-- |
| [C++/Rust 互通問題空間映射](https://rust-lang.github.io/rust-project-goals/2025h2/interop-problem-map.html) | | | | | | | |
| [Rust 的全面 niche 檢查](https://rust-lang.github.io/rust-project-goals/2025h2/comprehensive-niche-checks.html) | [Ben Kimock][] | | | | \*5 | | |
| [繼續試驗 Pin 人體工學](https://rust-lang.github.io/rust-project-goals/2025h2/pin-ergonomics.html) | | | | | | | |
| [在程式碼生成中發出 Retag](https://rust-lang.github.io/rust-project-goals/2025h2/codegen_retags.html) | \*1 | | ✅ | ✅ | | | |
| [人體工學參考計數：RFC 決策與預覽](https://rust-lang.github.io/rust-project-goals/2025h2/ergonomic-rc.html) | | | | | | | |
| [演進 trait 層次結構](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html) | | | | | | | |
| [完成 std::offload 模組](https://rust-lang.github.io/rust-project-goals/2025h2/finishing-gpu-offload.html) | | | | | | | |
| [將 Rust for Linux 引入穩定版 Rust：編譯器特性](https://rust-lang.github.io/rust-project-goals/2025h2/Rust-for-Linux-compiler.html) | | | | | | | |
| ↳ 完成並穩定化某個 `-Z...` 旗標 | | | | | | ✅ | |
| [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h2/open-namespaces.html) | | | | | | | |
| [MIR 移動消除](https://rust-lang.github.io/rust-project-goals/2025h2/mir-move-elimination.html) | | | | ✅ | | | |
| [生產就緒的 cranelift 後端](https://rust-lang.github.io/rust-project-goals/2025h2/production-ready-cranelift.html) | \*2 | | | | | | |
| [推廣平行前端](https://rust-lang.github.io/rust-project-goals/2025h2/parallel-front-end.html) | | | | | | | |
| [重新借用 trait](https://rust-lang.github.io/rust-project-goals/2025h2/autoreborrow-traits.html) | | | | | | | |
| [重新連結而非重新建置](https://rust-lang.github.io/rust-project-goals/2025h2/relink-dont-rebuild.html) | | | ✅ | | | | |
| [在 Rust CI 中為 GCC 後端執行更多測試](https://rust-lang.github.io/rust-project-goals/2025h2/gcc-backend-tests.html) | | | | | | | |
| [Rust MemorySanitizer 和 ThreadSanitizer 支援穩定化](https://rust-lang.github.io/rust-project-goals/2025h2/stabilization-of-sanitizer-support.html) | | | | | | ✅ | |
| [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html) | | \*6 | | | | | |
| [穩定化 cargo-script](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-script.html) | | | | | | | |
| ↳ 實作語言特性 `frontmatter` | | | | | | | |
| [穩定化公開/私有依賴項](https://rust-lang.github.io/rust-project-goals/2025h2/pub-priv.html) | | | | | | | |
| [不安全欄位](https://rust-lang.github.io/rust-project-goals/2025h2/unsafe-fields.html) | | | | | | | |
| [build-std](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html) | | | \*3 | ✅ | | | |
| [反射與 comptime](https://rust-lang.github.io/rust-project-goals/2025h2/reflection-and-comptime.html) | | | | | | | |
| ↳ 實作語言特性 | | | | | | | |
| [rustc-perf 改進](https://rust-lang.github.io/rust-project-goals/2025h2/rustc-perf-improvements.html) | | | | | | | \*4 |


\*1: 我們的大部分變更在 `rustc_codegen_ssa` 內，但若有熟悉 Miri 的 [`borrow_tracker`](https://doc.rust-lang.org/nightly/nightly-rustc/miri/borrow_tracker/index.html) 模組中 retag 處理方式的人提供反饋將很有幫助。（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/codegen_retags.html)）


\*2: 對 `rustc_codegen_ssa` 的較大變更。雖然不是嚴格必需，但我們認為指定審查者會加快我們的進度。（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/production-ready-cranelift.html)）


\*3: 審查初始 RFC 草稿（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html)）


\*4: 更新效能衰退政策（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/rustc-perf-improvements.html)）


\*5: 插入檢查的位置 / 帶檢查的載入（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/comprehensive-niche-checks.html)）


\*6: 核准 [rfcs#3838] 的實驗（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html)）

#### crates-io 團隊
| 目標 |
| :-- |
| [實作開放 API 命名空間支援](https://rust-lang.github.io/rust-project-goals/2025h2/open-namespaces.html) |

#### infra 團隊
| 目標 | [部署][valid_team_asks] |
| :-- | :-- |
| [在 Rust CI 中為 GCC 後端執行更多測試](https://rust-lang.github.io/rust-project-goals/2025h2/gcc-backend-tests.html) | |
| [Rust MemorySanitizer 和 ThreadSanitizer 支援穩定化](https://rust-lang.github.io/rust-project-goals/2025h2/stabilization-of-sanitizer-support.html) | |
| [rustc-perf 改進](https://rust-lang.github.io/rust-project-goals/2025h2/rustc-perf-improvements.html) | \*1 |


\*1: rustc-perf 改進，測試基礎設施（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/rustc-perf-improvements.html)）

#### lang 團隊
| 目標 | [實驗][valid_team_asks] | [設計會議][valid_team_asks] | [RFC][valid_team_asks] | [穩定化][valid_team_asks] |
| :-- | :-- | :-- | :-- | :-- |
| [C++/Rust 互通問題空間映射](https://rust-lang.github.io/rust-project-goals/2025h2/interop-problem-map.html) | | | | |
| [常數泛型](https://rust-lang.github.io/rust-project-goals/2025h2/const-generics.html) | | \*3 | | |
| [繼續試驗 Pin 人體工學](https://rust-lang.github.io/rust-project-goals/2025h2/pin-ergonomics.html) | | ✅ | | |
| [設計解決欄位投影的語言特性](https://rust-lang.github.io/rust-project-goals/2025h2/field-projections.html) | \*5 | \*4 | | |
| [開發保持 FLS 更新的能力](https://rust-lang.github.io/rust-project-goals/2025h2/FLS-up-to-date-capabilities.html) | | | | |
| [人體工學參考計數：RFC 決策與預覽](https://rust-lang.github.io/rust-project-goals/2025h2/ergonomic-rc.html) | | \*7 | \*8 | |
| [演進 trait 層次結構](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html) | | | | \*6 |
| [完成 std::offload 模組](https://rust-lang.github.io/rust-project-goals/2025h2/finishing-gpu-offload.html) | ![Complete][] | | | |
| [將 Rust for Linux 引入穩定版 Rust：語言特性](https://rust-lang.github.io/rust-project-goals/2025h2/Rust-for-Linux-language.html) | | | | |
| ↳ 完成並穩定化 `arbitrary_self_types` 和 `derive_coerce_pointee` | | | | ✅ |
| [就地初始化](https://rust-lang.github.io/rust-project-goals/2025h2/in-place-initialization.html) | | 兩次設計會議 | | |
| [MIR 移動消除](https://rust-lang.github.io/rust-project-goals/2025h2/mir-move-elimination.html) | | | ✅ | |
| [重新借用 trait](https://rust-lang.github.io/rust-project-goals/2025h2/autoreborrow-traits.html) | \*2 | | | |
| [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html) | | | \*9 \*10 | |
| [穩定化 cargo-script](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-script.html) | | | | |
| ↳ 穩定化語言特性 `frontmatter` | | | | ✅ |
| [不安全欄位](https://rust-lang.github.io/rust-project-goals/2025h2/unsafe-fields.html) | | ✅ | ✅ | |
| [反射與 comptime](https://rust-lang.github.io/rust-project-goals/2025h2/reflection-and-comptime.html) | | | | |
| ↳ 設計解決問題的語言特性 | \*1 | | | |
| ↳ 實作語言特性 | | ✅ | | |


\*1: 需要 libstd 資料結構（lang items）使特化資料可被存取（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/reflection-and-comptime.html)）


\*2: 允許在 RFC 前撰寫程式碼；僅限受信任的貢獻者（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/autoreborrow-traits.html)）


\*3: 議題：`adt_const_params` 設計（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/const-generics.html)）


\*4: 可能需要超過一次，以及在 Zulip 上的討論。（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/field-projections.html)）


\*5: [Ding Xiang Fei][]、[Benno Lossin][]（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/field-projections.html)）


\*6: 穩定化 `arbitrary_self_types`。因新的 `Receiver` API 而解除阻礙。（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html)）


\*7: 評估兩種方式的兩次會議（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/ergonomic-rc.html)）


\*8: 在最大限度添加式與無縫整合式之間選擇（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/ergonomic-rc.html)）


\*9: 語言團隊決定是否接受 [rfcs#3729]（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html)）


\*10: 編譯器/函式庫團隊決定是否接受 [rfcs#3838]（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html)）

#### lang-docs 團隊
| 目標 | [參考文字][valid_team_asks] |
| :-- | :-- |
| [擴展 Rust 參考文件以規範更多語言層面](https://rust-lang.github.io/rust-project-goals/2025h2/reference-expansion.html) | |
| [將 Rust for Linux 引入穩定版 Rust：語言特性](https://rust-lang.github.io/rust-project-goals/2025h2/Rust-for-Linux-language.html) | |
| ↳ 完成並穩定化 `arbitrary_self_types` 和 `derive_coerce_pointee` | ✅ |
| [穩定化 cargo-script](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-script.html) | |
| ↳ 穩定化語言特性 `frontmatter` | [Eric Huss][] |

#### leadership-council 團隊
| 目標 |
| :-- |
| [Rust 願景文件](https://rust-lang.github.io/rust-project-goals/2025h2/rust-vision-doc.html) |

#### libs 團隊
| 目標 | [實驗][valid_team_asks] | [設計會議][valid_team_asks] | [RFC][valid_team_asks] |
| :-- | :-- | :-- | :-- |
| [C++/Rust 互通問題空間映射](https://rust-lang.github.io/rust-project-goals/2025h2/interop-problem-map.html) | | | |
| [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html) | \*3 | | |
| [build-std](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html) | | \*2 | ✅ |
| [反射與 comptime](https://rust-lang.github.io/rust-project-goals/2025h2/reflection-and-comptime.html) | | | |
| ↳ 設計解決問題的語言特性 | \*1 | | |


\*1: 需要 libstd 資料結構（lang items）使特化資料可被存取（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/reflection-and-comptime.html)）


\*2: 審查初始 RFC 草稿（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/build-std.html)）


\*3: 核准 [rfcs#3838] 的實驗（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html)）

#### libs-api 團隊
| 目標 | [穩定化][valid_team_asks] |
| :-- | :-- |
| [演進 trait 層次結構](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html) | \*1 |
| [完成 libtest json 輸出實驗](https://rust-lang.github.io/rust-project-goals/2025h2/libtest-json.html) | |


\*1: 穩定化 `Receiver`。因實作而解除阻礙。（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html)）

#### opsem 團隊
| 目標 | [指定 r?][valid_team_asks] | [設計會議][valid_team_asks] | [RFC][valid_team_asks] |
| :-- | :-- | :-- | :-- |
| [C++/Rust 互通問題空間映射](https://rust-lang.github.io/rust-project-goals/2025h2/interop-problem-map.html) | | | |
| [Rust 的全面 niche 檢查](https://rust-lang.github.io/rust-project-goals/2025h2/comprehensive-niche-checks.html) | [Ben Kimock][] | | |
| [開發保持 FLS 更新的能力](https://rust-lang.github.io/rust-project-goals/2025h2/FLS-up-to-date-capabilities.html) | | | |
| [在程式碼生成中發出 Retag](https://rust-lang.github.io/rust-project-goals/2025h2/codegen_retags.html) | \*1 | ✅ | ✅ |
| [MIR 移動消除](https://rust-lang.github.io/rust-project-goals/2025h2/mir-move-elimination.html) | | ✅ | |


\*1: 我們的大部分變更在 `rustc_codegen_ssa` 內，但若有熟悉 Miri 的 [`borrow_tracker`](https://doc.rust-lang.org/nightly/nightly-rustc/miri/borrow_tracker/index.html) 模組中 retag 處理方式的人提供反饋將很有幫助。（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/codegen_retags.html)）

#### project-exploit-mitigations 團隊
| 目標 | [指定 r?][valid_team_asks] |
| :-- | :-- |
| [Rust MemorySanitizer 和 ThreadSanitizer 支援穩定化](https://rust-lang.github.io/rust-project-goals/2025h2/stabilization-of-sanitizer-support.html) | ✅ |

#### rustdoc 團隊
| 目標 | [組織][valid_team_asks] |
| :-- | :-- |
| [為 rustdoc 團隊新增團隊章程](https://rust-lang.github.io/rust-project-goals/2025h2/rustdoc-team-charter.html) | 撰寫團隊章程 |
| [繼續解決將 `cargo-semver-checks` 合併入 cargo 的阻礙](https://rust-lang.github.io/rust-project-goals/2025h2/cargo-semver-checks.html) | |
| [穩定化 rustdoc `doc_cfg` 功能](https://rust-lang.github.io/rust-project-goals/2025h2/rustdoc-doc-cfg.html) | |

#### spec 團隊
| 目標 |
| :-- |
| [開發保持 FLS 更新的能力](https://rust-lang.github.io/rust-project-goals/2025h2/FLS-up-to-date-capabilities.html) |
| [擴展 Rust 參考文件以規範更多語言層面](https://rust-lang.github.io/rust-project-goals/2025h2/reference-expansion.html) |

#### testing-devex 團隊
| 目標 |
| :-- |
| [完成 libtest json 輸出實驗](https://rust-lang.github.io/rust-project-goals/2025h2/libtest-json.html) |

#### types 團隊
| 目標 | [指定 r?][valid_team_asks] | [FCP][valid_team_asks] |
| :-- | :-- | :-- |
| [在 a-mir-formality 中進行借用檢查](https://rust-lang.github.io/rust-project-goals/2025h2/a-mir-formality.html) | \*2 | |
| [開發保持 FLS 更新的能力](https://rust-lang.github.io/rust-project-goals/2025h2/FLS-up-to-date-capabilities.html) | | |
| [演進 trait 層次結構](https://rust-lang.github.io/rust-project-goals/2025h2/evolving-traits.html) | | |
| [下一代 trait 求解器](https://rust-lang.github.io/rust-project-goals/2025h2/next-solver.html) | | \*1 |
| [AArch64 上的 SVE 和 SME](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html) | \*3 | |
| [Nightly 上可穩定化的 Polonius 支援](https://rust-lang.github.io/rust-project-goals/2025h2/polonius.html) | | |
| [型別系統文件](https://rust-lang.github.io/rust-project-goals/2025h2/typesystem-docs.html) | | |


\*1: 針對必要的重構（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/next-solver.html)）


\*2: 為 Polonius Alpha 模型實作指定具體審查者（[Rémy Rakic][]）（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/a-mir-formality.html)）


\*3: 審查 Sized 層次結構實作的第二部分（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/scalable-vectors.html)）

#### wg-compiler-performance 團隊
| 目標 | [部署][valid_team_asks] |
| :-- | :-- |
| [生產就緒的 cranelift 後端](https://rust-lang.github.io/rust-project-goals/2025h2/production-ready-cranelift.html) | \*1 |


\*1: 如果可能，追蹤並顯示 `rustc_codegen_cranelift` 的效能。詳見下方說明。（[參見此處](https://rust-lang.github.io/rust-project-goals/2025h2/production-ready-cranelift.html)）

#### wg-mir-opt 團隊
| 目標 | [設計會議][valid_team_asks] |
| :-- | :-- |
| [MIR 移動消除](https://rust-lang.github.io/rust-project-goals/2025h2/mir-move-elimination.html) | ✅ |


### 定義

以上使用術語的定義：

* *撰寫 RFC* 和*實作（Implementation）* 意指實際撰寫程式碼、文件等內容。
* *設計會議（Design meeting）* 意指召開同步會議以審查提案並提供反饋（不預期作出決定）。
* *RFC 決策* 意指審查 RFC 並決定是否接受。
* *組織決策* 意指就組織或政策事項達成決定。
* *RFC 次要審查* 意指團隊「間接」參與 RFC，預期會進行簡短審查。
* *穩定化* 意指審查穩定化報告並決定是否穩定化。
* *標準審查* 指對儲存庫 PR 的審查；這些 PR 預計不會過於龐大或複雜。
* 其他類型的決策：
    * [Lang 團隊實驗（Lang team experiments）](https://lang-team.rust-lang.org/how_to/experiment.html)用於新增尚未有 RFC 的夜間版（nightly）功能。它們僅限受信任的貢獻者，用於解決設計細節，以便能夠撰寫 RFC。
    * 編譯器[重大變更提案（MCP，Major Change Proposal）](https://forge.rust-lang.org/compiler/mcp.html)用於提出「比平均規模更大」的變更並從編譯器團隊獲取反饋。
    * 函式庫 [API 變更提案（ACP，API Change Proposal）](https://std-dev-guide.rust-lang.org/development/feature-lifecycle.html)描述對標準函式庫的變更。

## 常見問題

### 專案目標如何提出？

**專案目標**由**負責人**以自下而上的方式提出，負責人是願意投入資源（時間、金錢、領導力）來推動工作完成的人。負責人確定他們想要解決的問題，並草擬解決方案的方向。他們也確定需要 Rust 團隊提供的支援（通常是審查頻寬或 RFC 反饋等）。團隊隨後閱讀目標並提供反饋。若目標獲批，團隊即承諾支援負責人的工作。

### 哪些目標未被接受？

以下目標因無人挺身而出擔任推動者而未被接受。這不應被視為對其底層構想的拒絕，但可能表示頻寬限制或對範疇的疑慮。

| 目標 | 負責人 | 團隊與推動者 |
| :-- | :-- | :-- |
| [委派（Delegation）](https://rust-lang.github.io/rust-project-goals/2025h2/delegation.html) | [Vadim Petrochenkov][] | [compiler] ([Vadim Petrochenkov][])、[lang] |


### 接受目標是否意味著工作一定會發生？

不。接受目標並非承諾接受 RFC、穩定化某個功能或採取任何其他具有約束力的行動。而是意味著團隊希望該目標取得進展，並承諾投入時間完成目標中描述的「團隊請求」。舉些具體例子：當編譯器團隊接受一個目標時，他們承諾確保審查得以完成，但並非承諾在程式碼不符合標準時給出 `r+`。同樣地，語言團隊同意討論 RFC 並提供可執行的反饋，但不一定會接受它。

### 什麼是「團隊推動者（team champion）」？他們做什麼？

團隊推動者是自願追蹤目標進展、並在目標所有人與團隊之間充當聯絡人的人。他們承諾支援目標所有人，以避免目標陷入某種程序性僵局。例如，目標推動者可能確保目標在會議中得到討論，或幫助為卡在審查佇列中的 PR 尋找審查者。（在目標所有人同時也是團隊成員的情況下，他們可以擔任自己的推動者。）

## 欄位名稱如「Ded. r?」是什麼意思？

[valid_team_asks]: #欄位名稱如ded-r是什麼意思

這些欄位名稱指的是可以向團隊提出的具體請求：

| 請求 | 縮寫 | 說明 |
| :-- | :-- | :-- |
| "Allocate funds" | Alloc funds | 分配資金 |
| "Discussion and moral support" | Good vibes | 認可此方向，並準備好在 Zulip 或其他地方進行輕度討論 |
| "Deploy to production" | Deploy | 將程式碼部署到生產環境（例如 crates.io） |
| "Standard reviews" | r? | 審查 PR（PR 預計不會過於龐大或複雜） |
| "Dedicated reviewer" | Ded. r? | 指定特定人員（或多人）審查一系列 PR，適用於大型或複雜的請求 |
| "Lang-team experiment" | Experiment | 開始一項 [lang 團隊實驗](https://lang-team.rust-lang.org/how_to/experiment.html)，在撰寫 RFC 之前授權對語言變更進行實驗性實作；僅限受信任的貢獻者 |
| "Design meeting" | Design mtg. | 召開同步會議以審查提案並提供反饋（不預期作出決定） |
| "RFC decision" | RFC | 審查 RFC 並決定是否接受 |
| "RFC secondary review" | RFC rev. | 簡短審查 RFC，無需正式決定 |
| "Org decision" | Org | 就組織或政策事項達成決定 |
| "MCP decision" | MCP | 接受[重大變更提案](https://forge.rust-lang.org/compiler/mcp.html) |
| "ACP decision" | ACP | 接受 [API 變更提案](https://std-dev-guide.rust-lang.org/development/feature-lifecycle.html) |
| "Review/revise Reference PR" | Reference text | 指定 lang-docs 團隊聯絡人以最終確定對 Rust 參考文件的編輯 |
| "Stabilization decision" | Stabilize. | 就穩定化提案達成決定 |
| "Policy decision" | Policy | 就團隊政策相關事項作出決定 |
| "FCP decision(s)" | FCP | 作出需要「勾選方塊」和 FCP（最終評論期，Final Comment Period）的正式決定 |
| "Blog post approval" | Blog | 核准在 Rust 主部落格上發佈相關文章 |
| "Miscellaneous" | Misc | 執行說明中描述的一次性行動 |


### 目標必須有推動者才能被接受嗎？

是的——要被接受，目標需要一些推動者。他們不一定需要為*每個*團隊都有推動者，特別是那些請求較少的團隊，但他們確實需要有足夠的推動者，使目標所有人能夠獲得充分支援。這些推動者也不能負荷過重。

### 我們如何避免承擔過多目標？

這確實很棘手。設置推動者的部分原因就是幫助我們篩選目標——如果某個推動者擁有太多目標，或沒有人願意推動某個目標，這就是個不好的跡象。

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
[book]: https://github.com/rust-lang/book
[bootstrap]: https://github.com/rust-lang/rust
[cargo]: https://github.com/rust-lang/cargo
[clippy]: https://github.com/rust-lang/rust-clippy
[clippy-contributors]: https://github.com/rust-lang/rust-clippy
[cloud-compute]: https://www.rust-lang.org/governance/teams
[codegen-c-maintainers]: https://github.com/rust-lang/rustc_codegen_c
[community]: https://github.com/rust-community/team
[community-content]: https://github.com/rust-community/content-team
[community-events]: https://github.com/rust-community/events-team
[community-localization]: https://github.com/rust-lang/community-localization
[community-rustbridge]: https://github.com/rustbridge/team
[community-survey]: https://github.com/rust-lang/surveys
[compiler]: http://github.com/rust-lang/compiler-team
[compiler-fcp]: http://github.com/rust-lang/compiler-team
[compiler-ops]: https://www.rust-lang.org/governance/teams
[content]: https://github.com/rust-lang/content-team
[cookbook]: https://github.com/rust-lang-nursery/rust-cookbook/
[council-librarians]: https://www.rust-lang.org/governance/teams
[crate-maintainers]: https://www.rust-lang.org/governance/teams
[crates-io]: https://github.com/rust-lang/crates.io
[crates-io-admins]: https://www.rust-lang.org/governance/teams
[crates-io-infra-admins]: https://www.rust-lang.org/governance/teams
[crates-io-on-call]: https://www.rust-lang.org/governance/teams
[devtools]: https://github.com/rust-dev-tools/dev-tools-team
[docker]: https://github.com/rust-lang/docker-rust/
[docs-rs]: https://github.com/rust-lang/docs.rs
[docs-rs-reviewers]: https://github.com/rust-lang/docs.rs
[edition]: http://github.com/rust-lang/edition-team
[emacs]: https://www.rust-lang.org/governance/teams
[emscripten]: https://www.rust-lang.org/governance/teams
[expect-test]: https://www.rust-lang.org/governance/teams
[foundation-board-project-directors]: https://www.rust-lang.org/governance/teams
[foundation-email-redirects]: https://www.rust-lang.org/governance/teams
[fuchsia]: https://www.rust-lang.org/governance/teams
[goal-owners]: https://www.rust-lang.org/governance/teams
[goals]: https://github.com/rust-lang/rust-project-goals
[gsoc-contributors]: https://www.rust-lang.org/governance/teams
[hiring]: https://www.rust-lang.org/governance/teams
[infra]: https://github.com/rust-lang/infra-team
[infra-admins]: https://www.rust-lang.org/governance/teams
[infra-bors]: https://github.com/rust-lang/bors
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
[mentors]: https://www.rust-lang.org/governance/teams
[mentorship]: https://www.rust-lang.org/governance/teams
[miri]: https://github.com/rust-lang/miri
[mods]: https://github.com/rust-lang/moderation-team
[mods-discourse]: https://www.rust-lang.org/governance/teams
[mods-venue]: https://www.rust-lang.org/governance/teams
[opsem]: https://github.com/rust-lang/opsem-team
[ospp]: https://www.rust-lang.org/governance/teams
[ospp-contributors]: https://www.rust-lang.org/governance/teams
[project-async-crashdump-debugging]: https://github.com/rust-lang/async-crashdump-debugging-initiative
[project-const-generics]: https://github.com/rust-lang/project-const-generics
[project-const-traits]: https://github.com/rust-lang/project-const-traits
[project-dyn-upcasting]: https://github.com/rust-lang/dyn-upcasting-coercion-initiative
[project-exploit-mitigations]: https://github.com/rust-lang/project-exploit-mitigations
[project-generic-associated-types]: https://github.com/rust-lang/generic-associated-types-initiative
[project-goal-reference-expansion]: https://www.rust-lang.org/governance/teams
[project-group-leads]: https://www.rust-lang.org/governance/teams
[project-impl-trait]: https://github.com/rust-lang/impl-trait-initiative
[project-keyword-generics]: https://github.com/rust-lang/keyword-generics-initiative
[project-negative-impls]: https://github.com/rust-lang/negative-impls-initiative
[project-portable-simd]: https://www.rust-lang.org/governance/teams
[project-stable-mir]: https://github.com/rust-lang/project-stable-mir
[project-trait-system-refactor]: https://github.com/rust-lang/types-team
[project-vision-doc-2025]: https://github.com/rust-lang/vision-doc-2025
[regex]: https://github.com/rust-lang/regex
[release]: https://github.com/rust-lang/release-team
[release-publishers]: https://github.com/rust-lang/release-team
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
[rustlings]: https://github.com/rust-lang/rustlings/
[rustup]: https://github.com/rust-lang/rustup
[social-media]: https://www.rust-lang.org/governance/teams
[spec]: https://github.com/rust-lang/spec
[spec-contributors]: https://github.com/rust-lang/spec
[style]: https://github.com/rust-lang/style-team
[team-repo-admins]: https://www.rust-lang.org/governance/teams
[testing-devex]: https://www.rust-lang.org/governance/teams
[triagebot]: https://github.com/rust-lang/triagebot
[twir]: https://github.com/rust-lang/this-week-in-rust
[twir-reviewers]: https://github.com/rust-lang/this-week-in-rust
[types]: https://github.com/rust-lang/types-team
[types-fcp]: https://github.com/rust-lang/types-team
[vim]: https://www.rust-lang.org/governance/teams
[wasi]: https://www.rust-lang.org/governance/teams
[wasm]: https://www.rust-lang.org/governance/teams
[web-presence]: https://www.rust-lang.org/governance/teams
[website]: https://github.com/rust-lang/www.rust-lang.org/
[wg-allocators]: https://github.com/rust-lang/wg-allocators
[wg-async]: https://github.com/rust-lang/wg-async
[wg-bindgen]: https://github.com/rust-lang/rust-bindgen
[wg-cli]: https://www.rust-lang.org/governance/teams
[wg-compiler-performance]: https://github.com/rust-lang/rustc-perf
[wg-const-eval]: https://github.com/rust-lang/const-eval
[wg-diagnostics]: https://forge.rust-lang.org/compiler/working-areas.html
[wg-embedded]: https://github.com/rust-embedded/wg
[wg-embedded-arm]: https://www.rust-lang.org/governance/teams
[wg-embedded-core]: https://www.rust-lang.org/governance/teams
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
[wg-inline-asm]: https://github.com/rust-lang/project-inline-asm
[wg-leads]: https://www.rust-lang.org/governance/teams
[wg-llvm]: https://forge.rust-lang.org/compiler/working-areas.html
[wg-macros]: https://github.com/rust-lang/wg-macros
[wg-mir-opt]: https://forge.rust-lang.org/compiler/working-areas.html
[wg-parallel-rustc]: https://forge.rust-lang.org/compiler/working-areas.html
[wg-polonius]: https://forge.rust-lang.org/compiler/working-areas.html
[wg-rustc-dev-guide]: https://forge.rust-lang.org/compiler/working-areas.html
[wg-safe-transmute]: https://github.com/rust-lang/project-safe-transmute
[wg-secure-code]: https://github.com/rust-secure-code/wg
[wg-security-response]: https://github.com/rust-lang/wg-security-response
[wg-triage]: https://www.rust-lang.org/governance/teams
[windows]: https://www.rust-lang.org/governance/teams


[Bastian Kersting]: https://github.com/1c3t3a
[Amanieu d'Antras]: https://github.com/Amanieu
[Benno Lossin]: https://github.com/BennoLossin
[Boxy]: https://github.com/BoxyUwU
[Alice Ryhl]: https://github.com/Darksonn
[Guillaume Gomez]: https://github.com/GuillaumeGomez
[James]: https://github.com/Jamesbarford
[Pete LeVasseur]: https://github.com/PLeVasseur
[Ralf Jung]: https://github.com/RalfJung
[Sparrow Li]: https://github.com/SparrowLii
[Wesley Wiser]: https://github.com/WesleyWiser
[Manuel Drehwald]: https://github.com/ZuseZ4
[Aapo Alasuutari]: https://github.com/aapoalas
[Alona Enraght-Moony]: https://github.com/adotinthevoid
[b-naber]: https://github.com/b-naber
[Jon Bauman]: https://github.com/baumanj
[Boxy]: https://github.com/boxyuwu
[Carol Nichols]: https://github.com/carols10cents
[Taylor Cramer]: https://github.com/cramertj
[David Wood]: https://github.com/davidtwco
[Ding Xiang Fei]: https://github.com/dingxiangfei2009
[David Tolnay]: https://github.com/dtolnay
[Eric Huss]: https://github.com/ehuss
[Ed Page]: https://github.com/epage
[Folkert de Vries]: https://github.com/folkertdev
[Frank King]: https://github.com/frank-king
[Ian McCormack]: https://github.com/icmccorm
[Jack Huey]: https://github.com/jackh726
[Jakob Koschel]: https://github.com/jakos-sec
[Josh Triplett]: https://github.com/joshtriplett
[Jack Wrenn]: https://github.com/jswrenn
[Jakub Beránek]: https://github.com/kobzol
[lcnr]: https://github.com/lcnr
[Rémy Rakic]: https://github.com/lqd
[Marco Ieni]: https://github.com/marcoieni
[Niko Matsakis]: https://github.com/nikomatsakis
[Predrag Gruevski]: https://github.com/obi1kenobi
[Oliver Scherer]: https://github.com/oli-obk
[Vadim Petrochenkov]: https://github.com/petrochenkov
[Ross Sullivan]: https://github.com/ranger-ross
[Ben Kimock]: https://github.com/saethlin
[Scott McMurray]: https://github.com/scottmcm
[Santiago Pastorino]: https://github.com/spastorino
[Tyler Mandry]: https://github.com/tmandry
[Tomas Sedovic]: https://github.com/tomassedovic
[TC]: https://github.com/traviscross
[Weihang Lo]: https://github.com/weihanglo
[Jane Lusby]: https://github.com/yaahc


[Complete]: https://img.shields.io/badge/Complete-green
[Help wanted]: https://img.shields.io/badge/Help%20wanted-yellow
[Not funded]: https://img.shields.io/badge/Not%20yet%20funded-red
[TBD]: https://img.shields.io/badge/TBD-red
[Team]: https://img.shields.io/badge/Team%20ask-red
