> 本文為 [RFC 1242](https://rust-lang.github.io/rfcs/1242-rust-lang-crates.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2015-07-29
- RFC PR: [rust-lang/rfcs#1242](https://github.com/rust-lang/rfcs/pull/1242)
- Rust Issue: N/A

## 摘要

本 RFC 提出一項關於 rust-lang GitHub 組織下，不屬於 Rust 發行版（編譯器或標準函式庫）的 crate 的管理政策。概括而言，提案內容如下：

- 以類似標準函式庫的方式治理；
- 維持與標準函式庫相近的維護水準，包含平台支援；
- 嚴格把關品質。

## 動機

本 RFC 背後有三項主要動機。

**保持 `std` 精簡**。普遍希望將標準函式庫維持在合理的精簡範圍內，這是有充分理由的：`std` 所作出的穩定性承諾與 Rust 本身的版本號掛鉤，更新亦然，這意味著標準函式庫的彈性遠比其他 crate 受到更多限制。雖然我們*確實*計劃持續擴充 `std`，且確有些 API 有正當理由置於其中，但我們仍計劃採取最小化的方針。詳情請參閱[此討論](https://internals.rust-lang.org/t/what-should-go-into-the-standard-library/2158)。

保持 `std` 精簡的願望，與提供*屬於整個 Rust 社群*、涵蓋更廣泛功能的高品質函式庫之間存在張力。最典型的例子是 [regex crate](https://github.com/rust-lang/regex)，它提供了至關重要的功能，卻不屬於標準函式庫或 Rust 基本發行版——而它原則上是由整個 Rust 社群共同擁有的。

本 RFC 透過將 `rust-lang` crate 視為某種意義上的「標準函式庫其餘部分」，來化解「自帶電池」的 Rust 與精簡 `std` 之間的矛盾。雖然這無法解決整個函式庫生態系統的策展問題，但對於我們希望承諾的部分最重要、最核心的功能而言，這是一大進步。

**`std` 的分段推進**。在我們確實希望擴充標準函式庫的情況下，我們當然希望在穩定化之前對 API 進行充分審查。過去我們的做法是將 API 直接放入 `std`，但標記為不穩定，限制其只能在 nightly Rust 中使用。然而在許多情況下，新的 `std` API 完全可以以外部 crate 的形式開始其生命週期，可在穩定版 Rust 上使用，最終整批穩定化。最近的 [`std::net` RFC](https://github.com/rust-lang/rfcs/pull/1158) 便是這種模式的好例子。

讓這種「`std` 分段推進」模式得以運作的主要挑戰，在於在函式庫穩定化之前獲得足夠的曝光度、集中管理以及社群認同。當有廣泛意願以某種方式擴充 `std` 時，本 RFC 提議該擴充可以外部 rust-lang crate 的形式開始其生命週期（理想上可在穩定版 Rust 上使用），並提出最終遷入 `std` 的路徑。

**整理清理**。在 `std` 穩定化過程中，有相當數量的功能被移出並以 crate 形式託管於 rust-lang GitHub 組織下。這些 crate 的品質和前景參差不齊，我們希望開始對它們進行整理與清理。

## 詳細設計

### rust-lang crate 的生命週期

首先，提案新增兩個 GitHub 組織：

- rust-lang-nursery
- rust-lang-deprecated

新的 crate 以 `0.X` 系列的形式在 rust-lang-nursery 中開始其生命週期。處於此狀態的 crate 並不代表 Rust 維護者的重大承諾，而是代表一段試用期。當 (1) 已有可運作的代碼主體，且 (2) 函式庫子團隊批准申請時，crate 便進入 nursery。申請形式不拘（不需要 RFC），可以是一篇討論文章，說明動機和若干高層次設計原則，並附上可運作代碼的連結。

若函式庫團隊接受某個 crate 進入 nursery，即表示他們*有意願*最終將該 crate 宣傳為「Rust 核心的一部分」，並永久維護它。在 nursery 的 0.X 系列期間，原始 crate 作者保有對該 crate 的控制權，負責審核 PR 等事宜，但函式庫子團隊和更廣泛的社群也預期會積極參與。如下文所述，nursery crate 將會被宣傳（雖然方式與完整的 rust-lang crate 不同），從而增加該 crate 在晉升至下一階段之前受到審查的機會。

最終，nursery crate 要麼失敗（並移至 rust-lang-deprecated），要麼達到適合發布 1.0 的程度。失敗的情況將透過 RFC 決定。

另一方面，若某函式庫達到 1.0 的里程碑，則準備晉升至正式的 rust-lang 組織。為此，必須撰寫一份 RFC，概述該 crate 的動機、社群擁有的重要性，並深入探討 API 設計及其設計理由。這些 RFC 預期遵循與標準函式庫 1.0 前穩定化 RFC（例如 [collections](https://github.com/rust-lang/rfcs/pull/235) 或 [Duration](https://github.com/rust-lang/rfcs/pull/1040)）相近的路線——這些 RFC 在穩定化之前改善 API 設計方面非常成功。一旦「1.0 RFC」獲得 libs 團隊批准，crate 便移入 rust-lang 組織，此後由整個 Rust 社群共同治理。這特別意味著重大變更（肯定包括需要大版本號升級的變更，以及其他重要的 PR）需由函式庫子團隊審核，且可能需要 RFC。另一方面，社群已廣泛同意永久維護該函式庫（除非日後被棄用）。同樣如下文所述，晉升後的 crate 將作為「Rust 核心」套件的一部分，以非常顯眼的方式進行宣傳。

晉升至 1.0 要求在所有第一等級平台上提供一流支援，特定平台的函式庫除外。

rust-lang 中的 crate 可以發布新的大版本，就像其他任何 crate 一樣，但此類變更應經過 RFC 流程。雖然函式庫子團隊負責 1.0 後對函式庫的重大決策，但原始作者當然會發揮巨大影響力，其意見在共識過程中將受到應有的重視。

#### 與 `std` 的關係

在許多情況下，上述 crate 生命週期的描述已經完整。但部分 rust-lang crate 的命運是進入 std。通常這一點從一開始就會很清楚。

當一個預定進入 std 的 crate 達到足夠的成熟度後，libs 子團隊可以宣布「最終意見徵集期」，決定是否將其移入正式的 `std`。假設沒有阻礙性的反對意見，代碼便移入 `std`，原始倉庫保持完整，並進行以下變更：

- 小版本號升級，
- *有條件地*將所有定義替換為來自 `std` 的 `pub use`（這需要能夠根據功能/API 可用性進行 `cfg` 切換——這本身就是一個被廣泛期待的功能）。

透過在 `std` 可用時將函式庫重新路由至 `std`，我們在外部使用函式庫的使用者和在 `std` 中使用之間提供了無縫相容性。特別是，在 crate 中定義的特徵和型別，無論透過哪種方式匯入都能相互相容。

#### 棄用

在某些時候，一個函式庫可能會過時——要麼是因為它未能從 nursery 畢業，要麼是因為它被更優秀的函式庫所取代。Nursery 和 rust-lang crate 只能透過 RFC 來棄用。這預期是罕見的情況。

被棄用的 crate 移至 rust-lang-deprecated，此後以最低限度進行維護。或者，若有人自願維護該 crate，所有權可以對外移轉。

### 宣傳推廣

設立 rust-lang crate 的部分原因，是要有一份清晰、簡短的函式庫清單，涵蓋廣泛實用、經過審查且有人維護的函式庫。但這份清單應該出現在哪裡？

本 RFC 未規定完整細節，但提出基本方向：

- rust-lang 中的 crate 應出現在隨 Rust 一起發行的核心 rustdoc 文件側邊欄中，與標準函式庫並列。（對於 nightly 版本，我們也應包含 nursery crate。）

- 這些 crate 也應在 crates.io 上發布，並以某種方式加上*徽章*標示。但 crates.io 的徽章/策展系統設計不在本 RFC 的範疇之內。

### 現有 crate 的處理計劃

rust-lang 中已有若干非 `std` 的 crate。以下列出完整清單及建議處理方式：

#### 移轉所有權

若有興趣接手以下任一 crate，歡迎自願！

- rlibc
- semver
- threadpool

#### 移至 rust-lang-nursery

- bitflags
- getopts
- glob
- libc
- log
- rand（注意，@huonw 正在進行重大改版）
- regex
- rustc-serialize（但最終可能被 serde 或其他方案取代）
- tempdir（重構後預定進入 `std`）
- uuid

#### 移至 rust-lang-deprecated

- fourcc：極度小眾
- hexfloat：小眾
- num：本質上是 1.0 穩定化時的垃圾場；需要完全重新思考。
- term：API 需要全面改寫
- time：需要全面改寫，預定進入 std
- url：已由 https://github.com/servo/rust-url 取代

## 缺點

本 RFC 的缺點主要是社群層面的：

* 強調 rust-lang crate 可能會疏遠 Rust 社群的部分人士，因為這意味著某些函式庫獲得特殊的「認可」。由於這些函式庫同時也成為整個社群所擁有的資產，這一問題因此得到緩解。

* 另一方面，要求將所有權/治理權移轉給函式庫子團隊，可能會對函式庫作者產生抑制作用，因為他們失去了對自己函式庫的單方面控制。但這是政策設計的固有特性，而函式庫大幅提升的曝光度很可能是足以克服此缺點的強烈誘因。

## 替代方案

主要的替代方案是不在 rust-lang 傘下維護其他 crate，而是提供某種其他的策展機制（後者無論如何都是必要的）。

然而，那將是一個錯失的機會；Rust 的治理和維護模式迄今非常成功，考量到我們對標準函式庫的最小化計劃，能夠以*某種*其他方式動員整個 Rust 社群來照顧更多 crate，是非常吸引人的。

## 未解決的問題

Rust 維護標準的一部分是 CI 基礎設施，包括 bors/homu。我們應為這些 crate 提供何種程度的 CI，以及如何實現？
