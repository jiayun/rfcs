> 本文為 [RFC 1824](https://rust-lang.github.io/rfcs/1824-crates.io-default-ranking.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: crates_io_default_ranking
- Start Date: 2016-12-19
- RFC PR: [rust-lang/rfcs#1824](https://github.com/rust-lang/rfcs/pull/1824)
- Rust Issue: [rust-lang/rust#41616](https://github.com/rust-lang/rust/issues/41616)

## Summary
[summary]: #summary

Crates.io 擁有許多用於各種用途的實用函式庫，但要找到適合特定用途的 crate，並在可用的 crate 中決定哪個最適合特定情境，是相當困難的事。[分類][cat-pr]與[徽章][badge-pr]即將加入 crates.io；分類有助於找到一組值得考慮的 crate，而徽章則有助於傳達 crate 的屬性。

**本 RFC 旨在為某個分類或關鍵字下的 crate 列表建立預設排序，以便向 crate 使用者推薦哪些 crate 值得進一步手動評估。**

[cat-pr]: https://github.com/rust-lang/crates.io/pull/473
[badge-pr]: https://github.com/rust-lang/crates.io/pull/481

## Motivation
[motivation]: #motivation

尋找與評估 crate 是相當耗時的工作。熟悉 Rust 生態系的人通常清楚哪些 crate 最適合哪些用途，但我們希望將這些知識與所有人分享。例如，某人正在尋找能幫助建立解析器的 crate，應該能夠前往對應的分類，並取得一份值得考慮的 crate 列表。這份列表會包含 [nom][] 和 [peresil][] 等 crate，而它們出現的順序應該是有意義的，有助於在這個分類中的 crate 之間做出選擇。

[nom]: https://crates.io/crates/nom
[peresil]: https://crates.io/crates/peresil

這有助於實現 [Rust 2017 路線圖][roadmap] 中所述「Rust 應提供對高品質 crate 的便捷存取」的目標。

[roadmap]: https://github.com/rust-lang/rfcs/pull/1774

## Detailed design
[design]: #detailed-design

有關其他套件管理器網站如何解決此問題的方式，請參閱[附錄：比較研究][comparative-research]章節；有關我們針對人們如何手動評估 crate 所進行的使用者研究調查結果，請參閱[附錄：使用者研究][user-research]章節。

我們做出了一些假設：

- 可自動測量的指標優先於需要管理員、策展人或社群花時間手動處理的指標。
- 無論 crate 選擇何種版本控制系統、儲存庫主機或 CI 服務，均可測量的指標，優先於僅在使用 git、GitHub、Travis 和 Appveyor 時才可用或更容易取得的指標。我們的考量是，當這些額外資訊可用時，最好以徽章形式顯示，因為這是有價值的資訊，但不應影響 crate 的排名。
- 有些指標，例如「是否適合當前任務」或「我是否喜歡 crate 的實作方式」，是 crates.io 不應嘗試評估的，因為對同一個人來說，在不同情境下搜尋 crate 時可能會有不同答案。
- 我們假設能夠在合理的時間內按需或透過在 crate 發布時啟動的背景任務來計算這些指標，並適當儲存於資料庫中。我們認為所提出的指標不會對發布或瀏覽 crate 的效能產生明顯影響。若事實並非如此，我們將必須調整公式。

### 依最近下載次數排序

在本 RFC 的多次迭代過程中，針對如何排序 crate 以使其有用、易於理解、不易被操弄，且不需要策展人、審查者或版主的工作，始終未能達成共識。此外，不同情境下的不同人可能會重視 crate 的不同方面。

我們不嘗試以大多數人會排列的方式為 crate 排序，而是提議採用更粗略的指標，在分類或關鍵字的第一頁展示值得進一步考慮的 crate 集合。之後，尋找 crate 的人可以使用頁面上的其他指標，決定哪些 crate 最符合他們的需求。

**分類或關鍵字中 crate 的預設排序將改為過去 90 天的下載次數。**

雖然較為粗略，但下載次數顯示了有多少人或其他 crate 認為此 crate 值得使用。限制在過去 90 天內，可以避免存在最久的 crate 相較於可能更好的新 crate 佔有優勢。位於「堆疊」較低層的 crate，例如 `libc`，由於有大量其他 crate 將低層 crate 作為依賴項，其下載次數將永遠高於堆疊較高層的 crate。然而，在同一分類或關鍵字中，crate 可能來自堆疊的同一層次，因此其下載次數具有可比性。

目前 crate 按全時期下載次數排序，排序選項按鈕顯示「Downloads」。我們將：

- 將排序改為過去 90 天的下載次數
- 將每個 crate 顯示的下載次數改為過去 90 天的下載次數
- 將排序選項按鈕文字改為「Recent Downloads」。

「All-time Downloads」可以成為選單中的另一個排序選項，與「Alphabetical」並列。

### 新增更多徽章、篩選器和排序選項

Crates.io 目前已有主分支 CI 狀態的徽章，並且[即將加入顯示特定版本在哪些 Rust 版本上成功建置的徽章][build-info]。

[build-info]: https://github.com/rust-lang/crates.io/pull/540

為了讓人們能夠縮小相關 crate 的範圍，找到最符合其需求的 crate，我們將新增更多徽章和指標。**徽章不會影響 crate 排序**。

某些徽章可能需要使用 GitHub 等第三方服務。我們認識到並非每個人都使用這些服務，但請注意，特定徽章只是人們可以考慮的眾多因素之一。

透過[我們進行的調查][user-research]，我們發現人們在評估 crate 時，主要尋找以下方面的訊號：

- 易用性
- 維護狀況
- 品質

用於推斷上述主要訊號的次要訊號：

- 流行程度（由預設的最近下載次數排序所涵蓋）
- 可信度

#### 易用性

迄今為止，調查中人們最常提及的屬性是 crate 是否有良好的文件。在討論文件時，人們頻繁提到希望能快速找到如何使用該 crate 的範例。

這將透過兩種方式來解決。

##### 在 crate 頁面渲染 README

[在 crates.io 的 crate 頁面渲染 README 檔案][render-readme]，讓人們能夠快速查看 crate 作者選擇在其 README 中提供的資訊。我們可以透過在 [`cargo new` 產生的內容][cargo-new]中新增包含 Examples 章節的 README 範本，來鼓勵在 README 中包含範例。

[render-readme]: https://github.com/rust-lang/crates.io/issues/81
[cargo-new]: https://github.com/rust-lang/cargo/issues/3506

##### 「文件完善」徽章

對於每個發布的 crate，在背景任務中解壓縮 crate 檔案，並按照以下方式計算文件行數與程式碼行數的比例：

- 找出 Rust 檔案中的文件行數：
  `grep -r "//[!/]" --binary-files=without-match --include=*.rs . | wc -l`
- 找出 Cargo.toml 中指定的 README 檔案的行數（若有指定）
- 找出 Rust 檔案中的行數：`find . -name '*.rs' | xargs wc -l`

我們將 README 的行數加到文件行數中，從總程式碼行數中減去文件行數，然後將文件行數除以非文件行數，得到文件與程式碼的比例。測試程式碼（及測試程式碼內的任何文件）*也包含*在此計算中。

任何進入所有 crate 前 20% 的 crate 將獲得「文件完善」徽章。

如果某個 crate 新增了許多符合文件正規表達式但不提供有意義內容的行（例如 `/// lol`），則此指標是可被操弄的。雖然這可能容易實作，但查看使用此技術的 crate 文件的人，立即就能看出作者試圖操弄系統並予以拒絕。如果這成為普遍問題，我們可以重新評估此情況，但我們相信 crate 作者社群真心希望為 crate 使用者提供出色的文件。我們希望鼓勵並獎勵文件完善的 crate，這一點超過了系統被潛在操弄的風險。

* combine：
  * 1,195 行文件
  * 99 行 README.md
  * 5,815 行 Rust
  * (1195 + 99) / (5815 - 1195) = 1294/4620 = .28

* nom：
  * 2,263 行文件
  * 372 行 README.md
  * 15,661 行 Rust
  * (2263 + 372) / (15661 - 2263) = 2635/13398 = .20

* peresil：
  * 159 行文件
  * 20 行 README.md
  * 1,341 行 Rust
  * (159 + 20) / (1341 - 159) = 179/1182 = .15

* lalrpop：（[儲存庫中的 /lalrpop 目錄][lalrpop-repo]）
  * 742 行文件
  * 110 行 ../README.md
  * 94,104 行 Rust
  * (742 + 110) / (94104 - 742) = 852/93362 = .01

* peg：
  * 3 行文件
  * Cargo.toml 中未指定 readme
  * 1,531 行 Rust
  * (3 + 0) / (1531 - 3) = 3/1528 = .00

[lalrpop-repo]: https://github.com/nikomatsakis/lalrpop/tree/master/lalrpop

如果我們假設這些是此範例中 crates.io 上的所有 crate，那麼 combine 是前 20%，將獲得徽章。

#### 維護狀況

我們將新增一種方式，讓維護者能夠傳達其預期的維護和支援程度。我們將新增來自各種程式碼託管服務的問題解決指標。

##### 自我回報的維護意向

我們將在 Cargo.toml 中新增一個可選屬性，供 crate 作者自我回報其維護意向。有效值大致如下，並將按照呈現順序影響排名：

<dl>
  <dt>Actively developed</dt>
  <dd>
    正在新增新功能並修復錯誤。
  </dd>

  <dt>Passively maintained</dt>
  <dd>
    沒有新功能的計劃，但維護者打算回應提交的問題。
  </dd>

  <dt>As-is</dt>
  <dd>
    該 crate 功能已完整，維護者不打算繼續開發或提供支援，但它能夠達到其設計目的。
  </dd>

  <dt><i>none（無）</i></dt>
  <dd>
    不顯示任何內容。由於維護者尚未選擇說明其意向，潛在的 crate 使用者需要自行調查。
  </dd>

  <dt>Experimental</dt>
  <dd>
    作者希望與社群分享，但不打算滿足任何人的特定使用情境。
  </dd>

  <dt>Looking for maintainer</dt>
  <dd>
    目前的維護者希望將 crate 轉讓給其他人。
  </dd>
</dl>

這些將以徽章形式顯示在 crate 列表中。

這些等級不會附帶任何時間承諾——希望每 6 個月批量發布一次的維護者，可以和每 6 週發布一次的維護者同樣回報「actively developed」。這需要清晰地傳達，以正確設定 crate 使用者的期望。

這本質上也是 crate 作者對當前意向的聲明，可能會隨著時間推移與 crate 實際維護狀況不同步。

如果我要猜測解析 crate 維護者的狀況，我會假設：

* nom：actively developed
* combine：actively developed
* lalrpop：actively developed
* peg：actively developed
* peresil：passively maintained

##### GitHub 問題徽章

[isitmaintained.com][] 提供顯示 GitHub 問題解決時間和開放 GitHub 問題百分比的徽章。

[isitmaintained.com]: http://isitmaintained.com/

我們將允許維護者將這些徽章新增到其 crate 中。

| Crate | Issue Resolution | Open Issues |
|-------|------------------|-------------|
| combine | [![Average time to resolve an issue](http://isitmaintained.com/badge/resolution/Marwes/combine.svg)](http://isitmaintained.com/project/Marwes/combine "Average time to resolve an issue") | [![Percentage of issues still open](http://isitmaintained.com/badge/open/Marwes/combine.svg)](http://isitmaintained.com/project/Marwes/combine "Percentage of issues still open") |
| nom | [![Average time to resolve an issue](http://isitmaintained.com/badge/resolution/Geal/nom.svg)](http://isitmaintained.com/project/Geal/nom "Average time to resolve an issue") | [![Percentage of issues still open](http://isitmaintained.com/badge/open/Geal/nom.svg)](http://isitmaintained.com/project/Geal/nom "Percentage of issues still open") |
| lalrpop | [![Average time to resolve an issue](http://isitmaintained.com/badge/resolution/nikomatsakis/lalrpop.svg)](http://isitmaintained.com/project/nikomatsakis/lalrpop "Average time to resolve an issue") | [![Percentage of issues still open](http://isitmaintained.com/badge/open/nikomatsakis/lalrpop.svg)](http://isitmaintained.com/project/nikomatsakis/lalrpop "Percentage of issues still open") |
| peg | [![Average time to resolve an issue](http://isitmaintained.com/badge/resolution/kevinmehall/rust-peg.svg)](http://isitmaintained.com/project/kevinmehall/rust-peg "Average time to resolve an issue") | [![Percentage of issues still open](http://isitmaintained.com/badge/open/kevinmehall/rust-peg.svg)](http://isitmaintained.com/project/kevinmehall/rust-peg "Percentage of issues still open") |
| peresil | [![Average time to resolve an issue](http://isitmaintained.com/badge/resolution/shepmaster/peresil.svg)](http://isitmaintained.com/project/shepmaster/peresil "Average time to resolve an issue") | [![Percentage of issues still open](http://isitmaintained.com/badge/open/shepmaster/peresil.svg)](http://isitmaintained.com/project/shepmaster/peresil "Percentage of issues still open") |

#### 品質

我們將允許維護者新增 [Coveralls][] 徽章，以指示 crate 的測試覆蓋率。如果有其他服務提供測試覆蓋率報告和徽章，我們也會新增對這些服務的支援，但目前這是我們所知唯一提供適用於 Rust 專案的程式碼覆蓋率報告的服務。

[Coveralls]: https://coveralls.io

這不包括無法使用 Coveralls 的專案，Coveralls 目前僅支援託管在 GitHub 或 BitBucket 上，並在 Travis、CircleCI、Jenkins、Semaphore 或 Codeship 上使用 CI 的儲存庫。

nom 已設定 coveralls.io：[![Coverage Status](https://coveralls.io/repos/Geal/nom/badge.svg?branch=master)](https://coveralls.io/r/Geal/nom?branch=master)

#### 可信度

我們有[一個「最愛作者」列表的構想][favs]，認為這有助於表示可信度。透過此提議的功能，每個人可以為自己定義「可信度」，使此指標較不易被操弄，也較不像人氣競賽。

[favs]: https://github.com/rust-lang/crates.io/issues/494

### 範圍外

此提案不主張更改**搜尋結果**的預設順序；搜尋結果應仍依據索引內容與查詢的相關性排序。我們將新增按最近下載次數排序搜尋結果的功能。

## Evaluation

如果按最近下載次數排序並提供更多指標沒有幫助，我們預期會從社群收到錯誤回報，以及在使用者論壇、reddit、IRC 等地方獲得反饋。

在預定於 2017 年 5 月前後進行的社群調查中，我們將詢問人們對 crates.io 所提供資訊的滿意度。

如果需要進行重大更改，我們將開啟新的 RFC。如果只需要進行較小的調整，流程將透過 crates.io 的 issue 追蹤系統管理。我們將與工具團隊和核心團隊商議，以確定更改是否重大到需要新的 RFC。

## How do we teach this?

我們將把預設排序按鈕的標籤從「Downloads」改為「Recent Downloads」。

徽章將在滑鼠懸停時顯示工具提示，提供額外資訊。

我們還將在 doc.crates.io 新增一個頁面，詳細列出所有可能的指標及其值，並向 crate 作者說明如何設定或獲得不同的徽章。

## Drawbacks
[drawbacks]: #drawbacks

我們可能會建立一個激勵對 Rust 生態系無用甚至有害屬性的系統。例如，文件百分比可能透過為所有公開項目添加一行無資訊的文件來被操弄，從而得到 100% 的分數，卻沒有完整文件帶來的價值。我們希望整個社群都會認同這些屬性是值得以善意對待的，而試圖操弄徽章的行為將很容易被發現。我們可以建立一個舉報試圖人為獲取徽章的 crate 的機制，並實作一種方式讓管理員從這些 crate 中移除徽章。

## Alternatives
[alternatives]: #alternatives

### 人工策展

1. 我們可以保持預設排序為下載次數，將進一步的策展留給 [Awesome Rust][] 等網站。

[Awesome Rust]: https://github.com/kud1ing/awesome-rust

2. 我們可以在 crates.io 中建立完全人工的排名，如同 [Ember Observer][] 所做的。這需要由某人完成大量工作，但可能會產生更高品質的評估，並且較不易被操弄。

[Ember Observer]: https://emberobserver.com/about

3. 我們可以以點讚/點踩、1-5 顆星和/或自由文字的形式新增使用者評分或評論，並給予較新的評分更高的權重。這可能會出現線上評分系統的常見問題，例如垃圾評論、付費評論、受個人分歧影響的評分等。

### 更多排序和篩選選項

除了本 RFC 目前提議的內容外，與 crates.io 擁有的中繼資料互動還有更多選項。例如：

1. 我們可以為中繼資料新增篩選選項，以便每個使用者可以選擇，例如「只顯示能在 stable 上運作的 crate」或「只顯示版本大於 1.0 的 crate」。

2. 我們可以在現有的字母順序和下載次數之外，新增獨立的排序維度，例如按擁有者數量或最新版本發布日期排序。

我們可能會希望為每個使用者實作已儲存的搜尋設定，這樣人們就不必每次想做類似搜尋時重新輸入條件。

## Unresolved questions
[unresolved]: #unresolved-questions

所有問題現已解決。

## Appendix: Comparative Research
[comparative-research]: #appendix-comparative-research

以下是其他套件託管網站如何處理分類內預設排序的方式。

### Django Packages

[Django Packages][django] 有 [grids][] 的概念，即特定分類套件的大型表格。每個套件是一欄，每一行是套件的某個屬性。由左到右的預設排序似乎是 GitHub stars。

[django]: https://djangopackages.org/
[grids]: https://djangopackages.org/grids/

<img src="http://i.imgur.com/YAp9WYf.png" alt="Example of a Django Packages grid" width="800" />

### Libhunt

[Libhunt][libhunt] 從 [Awesome Rust][] 提取函式庫和分類，然後新增一些中繼資料和導覽。

預設排名是相對流行度，以 GitHub stars 衡量，並以相較於最受歡迎 crate 的 10 分制分數呈現。另一個排序選項是開發活躍度，同樣是 10 分制分數，相對於所有其他 crate，透過給予較新提交更高權重來計算。

[libhunt]: https://rust.libhunt.com/

<img src="http://i.imgur.com/Yv6diFU.png" alt="Example of a Libhunt category" width="800" />

您也可以選擇比較兩個函式庫的多個屬性：

<img src="http://i.imgur.com/HBtCH2E.png" alt="Example of comparing two crates on Libhunt" width="800" />

### Maven Repository

[Maven Repository][mvn] 似乎按反向依賴數量（「# usages」）排序：

[mvn]: http://mvnrepository.com

<img src="http://i.imgur.com/nZEQdAr.png" alt="Example of a maven repository category" width="800" />

### Pypi

[Pypi][pypi] 允許您選擇多個分類，這些分類不僅基於主題，還基於函式庫穩定性和作業系統等其他屬性：

[pypi]: https://pypi.python.org/pypi?%3Aaction=browse

<img src="http://i.imgur.com/Y3llc5m.png" alt="Example of filtering by Pypi categories" width="800" />

選擇分類並點擊「show all」連結後，套件按字母順序排列……但字母表會重新開始好幾次……從介面上不清楚為何如此。

<img src="http://i.imgur.com/xEKGTsQ.jpg" alt="Example of Pypi ordering" width="800" />

### GitHub Showcases

更有趣的是，GitHub 有針對各種主題的 [showcases][] 概念，並且有[套件管理器的 showcase][show-pkg]。預設排名是 GitHub stars（cargo 目前排名 27 個中的第 17 位）。

[showcases]: https://github.com/showcases
[show-pkg]: https://github.com/showcases/package-managers

<img src="http://i.imgur.com/SCvKQi2.png" alt="Example of a GitHub showcase" width="800" />

### Ruby toolbox

[Ruby toolbox][rb] 按相對流行度分數排序，該分數由 GitHub stars/watchers 和下載次數的組合計算得出：

[rb]: https://www.ruby-toolbox.com

<img src="http://i.imgur.com/5Qt03n3.png" alt="How Ruby Toolbox's popularity ranking is calculated" width="800" />

分類頁面有一個顯示該分類頂級 gem 的長條圖，這看起來是快速查看相對流行度差異的實用方式。例如，這顯示 nokogiri 是迄今最受歡迎的 HTML 解析器：

<img src="http://i.imgur.com/tj8emlu.png" alt="Example of Ruby Toolbox ordering" width="800" />

值得注意的還有預設顯示的資訊量，以及一個放大鏡圖示，在懸停或點擊時無需載入頁面即可顯示更多資訊：

<img src="http://i.imgur.com/0NPi6ct.png" alt="Expanded Ruby Toolbox info" width="800" />

### npms

雖然 [npms][] 沒有分類，但其搜尋似乎會對查詢進行精確匹配，然後按三個不同分數的[加權][weighted]對其餘結果排名：

* score-effect:14：設定套件分數對最終搜尋分數的影響，預設為 15.3
* quality-weight:1：設定品質對每個套件分數的權重，預設為 1.95
* popularity-weight:1：設定流行度對每個套件分數的權重，預設為 3.3
* maintenance-weight:1：設定品質對每個套件分數的權重，預設為 2.05

[npms]: https://npms.io
[weighted]: https://api-docs.npms.io/

<img src="http://i.imgur.com/aWMeNv5.png" alt="Example npms search results" width="800" />

三個分數中有[許多因素][many factors]，未來還計劃新增更多。實作細節可在[架構文件][architecture documentation]中查看。

[many factors]: https://npms.io/about
[architecture documentation]: https://github.com/npms-io/npms-analyzer/blob/master/docs/architecture.md

<img src="http://i.imgur.com/0i897ts.png" alt="Explanation of the data analyzed by npms" width="800" />

### Package Control (Sublime)

[Package Control][] 適用於 Sublime Text 套件。它有 Label，大致相當於分類：

[Package Control]: https://packagecontrol.io/

<img src="http://i.imgur.com/81PGbFM.png" alt="Package Control homepage showing Labels like language syntax, snippets" width="800" />

在 label 中唯一可用的排序是字母順序，但每個結果都有下載次數，以及 Sublime Text 版本相容性、作業系統相容性、前 25/100 名和新品/熱門的徽章：

<img src="http://i.imgur.com/KtWcOXV.png" alt="Sample Package Control list of packages within a label, sorted alphabetically" width="800" />

## Appendix: User Research
[user-research]: #appendix-user-research

### 人口統計

我們進行了為期 1 週的調查，收到 134 份回覆。我們收到的回覆似乎代表了目前的 Rust 社群：大量偏向更有經驗的程式設計師，Rust 使用經驗在 1.0 之前、自 1.0 起、最近一年和最近 6 個月之間大致平均分佈，略微偏向較長使用經驗。0 位 Graydon 回應了調查。

<img src="http://i.imgur.com/huSYPyd.png" width="800" alt="Distribution of programming experience of survey repsondents, over half have been programming for over 10 years" />

<img src="http://i.imgur.com/t3kVXy9.png" width="800" alt="Distribution of Rust experience of survey respondents, slightly biased towards those who have been using Rust before 1.0 and since 1.0 over those with less than a year and less than 6 months" />

由於這與我們對 Rust 社群的預期大致相符，我們認為此調查具有代表性。考慮到偏向更有經驗的程式設計師，我們認為這些答案值得用於為 crates.io 對所有經驗程度的程式設計師提供的建議提供參考。

### Crate 排名一致性

調查中呈現的 5 個 crate，社群針對解析用途的試用順序排名如下：

1.) nom

2.) combine

3.) 和 4.) peg 和 lalrpop，順序不定

5.) peresil

此圖表顯示有多少人將 crate 排在每個位置：

<img src="http://i.imgur.com/x5SOTps.png" width="800" alt="Raw votes for each crate in each slot, showing that nom and combine are pretty clearly 1 and 2, peresil is clearly 5, and peg and lalrpop both got slotted in 4th most often" />

此圖表顯示累計投票數：每個位置包含每個 crate 在該排名或更高排名獲得的票數。

<img src="http://i.imgur.com/QsfwVNj.png" width="800" alt="" />

無論我們在本 RFC 中提出何種預設排名公式，應用於這 5 個 crate 時，應產生與社群排序一致的 crate 順序。此外，並非所有人都會同意 crates.io 的排名，因此我們應顯示其他資訊並提供替代篩選和排序機制，使重視不同屬性的人能夠找到他們所尋求的內容。

### 排名 crate 時考慮的因素

下表顯示兩個自由回答部分中提及最多的前 25 個因素。我們詢問了「請說明您用於評估 crate 的資訊以及該資訊如何影響您的排名」和「是否有您希望獲取的資訊，或者需要超過 15 分鐘才能獲取的資訊？」，但某些相同的因素被認為需要太長時間才能找出或不易獲取，而其他人則確實考慮了這些因素，因此我們按這兩個問題中提及這些因素的總次數排名。

遠超其他因素，良好的文件是人們用於評估選擇哪些 crate 的最常提及因素。

|    | 功能特性                                                                        | 用於評估   | 不可用/需要太多時間 | 總計                     | 備註                 |
|----|--------------------------------------------------------------------------------|----------------------|------------------------------------|---------------------------|-----------------------|
| 1  | 良好的文件                                                                     | 94                   | 10                                 | 104                       |                       |
| 2  | README                                                                         | 42                   | 19                                 | 61                        |                       |
| 3  | 下載次數                                                                       | 58                   | 0                                  | 58                        |                       |
| 4  | 最新版本日期                                                                   | 54                   | 0                                  | 54                        |                       |
| 5  | 明顯/易於找到的使用範例                                                        | 37                   | 14                                 | 51                        |                       |
| 6  | 儲存庫中的範例                                                                 | 38                   | 6                                  | 44                        |                       |
| 7  | 作者聲譽                                                                       | 36                   | 3                                  | 39                        |                       |
| 8  | 描述或 README 包含介紹/目標/價值主張/使用案例                                 | 29                   | 5                                  | 34                        |                       |
| 9  | 反向依賴數量（依賴此 crate 的數量）                                           | 23                   | 7                                  | 30                        |                       |
| 10 | 版本 >= 1.0.0                                                                  | 30                   | 0                                  | 30                        |                       |
| 11 | 提交活躍度                                                                     | 23                   | 6                                  | 29                        | 取決於 VCS            |
| 12 | 符合使用案例                                                                   | 26                   | 3                                  | 29                        | 情境依賴              |
| 13 | 依賴項數量（越多越差）                                                         | 28                   | 0                                  | 28                        |                       |
| 14 | 開放問題數量、問題活躍度                                                       | 22                   | 6                                  | 28                        | 取決於 GitHub         |
| 15 | 易於使用或理解                                                                 | 27                   | 0                                  | 27                        | 情境依賴              |
| 16 | 曝光度（部落格文章、reddit、urlo、「我是否聽說過它」）                        | 25                   | 0                                  | 25                        |                       |
| 17 | 最新提交日期                                                                   | 17                   | 5                                  | 22                        | 取決於 VCS            |
| 18 | 實作細節                                                                       | 22                   | 0                                  | 22                        | 情境依賴              |
| 19 | 良好的 API                                                                     | 22                   | 0                                  | 22                        | 情境依賴              |
| 20 | 提到使用/想要使用 docs.rs                                                     | 8                    | 13                                 | 21                        |                       |
| 21 | 教學                                                                           | 18                   | 3                                  | 21                        |                       |
| 22 | 已發布版本的數量或頻率                                                         | 19                   | 1                                  | 20                        |                       |
| 23 | 維護者/貢獻者數量                                                              | 12                   | 6                                  | 18                        | 取決於 VCS            |
| 24 | CI 結果                                                                        | 15                   | 2                                  | 17                        | 取決於 CI 服務        |
| 25 | crate 是否能在 nightly、stable 或特定 stable 版本上運作                      | 8                    | 8                                  | 16                        |                       |

### 激勵我們選擇因素的相關引言

#### 易於使用

> 1) crates.io 上連結的文件  2) 文件在首頁包含合適的範例

-----

> 3. 「文件覆蓋率」資訊——我不確定現在是否有辦法獲取，但這幾乎比測試覆蓋率更重要。

-----

> rust docs：頂層頁面是否有介紹和範例？rustdoc 範例是否足夠詳細以涵蓋各種使用情境？我是否可以避免閱讀 examples 資料夾中的檔案？

-----

> 文件：
> - 是否有 README？它是否給了我函式庫的使用範例？是否指向更多細節？
> - 函式本身是否有文件說明？
> - 文件是否看起來是最新的？

-----

> GitHub 儲存庫頁面，因為 crates.io 上沒有範例或詳細描述。從 GitHub readme，我首先檢查 readme 本身是否有程式碼範例，以了解函式庫的感覺。然後我尋找文件或教學和範例的連結。沒有這些的 crate 我立即捨棄。

-----

> 在評估 crates.io 的任何函式庫時，我首先點擊儲存庫連結——通常 readme 就足以讓我知道是否喜歡實際的函式庫結構。對我個人而言，函式庫的易用性遠比效能考量重要，因此我尋找展示如何使用函式庫的程式碼範例。在給出的範例中，只有 peresil 讓我必須查看實際文件才能找到使用範例。對於入門指南，我希望在 readme 中看到比「查看文件」更多的內容。

-----

> 我希望每個套件的完整 README.md 都能在 crates.io 上顯示。我希望形成一種文化，讓每個 README.md 都包含可執行的範例。

-----

好的，這個不是來自調查，而是來自[2015 年 9 月的 internals 討論串][a Sept 2015 internals thread]：

[a Sept 2015 internals thread]: https://users.rust-lang.org/t/lets-talk-about-ecosystem-documentation/2791/24?u=carols10cents

>> 在 Crates.io 上應該有指標顯示有多少程式碼被文件化，這將有助於選擇完善的套件。
>
> 我非常喜歡這個想法！在每個 crate 旁邊顯示公開項目中至少有一些文件的比例百分比或小進度條，將是一個很好的起點。

#### 維護狀況

> 在 nom 的 crates.io 頁面，我查看了版本（2.0.0）以及最新版本發布的時間（不到一個月前）。我知道跨 crate 的版本命名不一致，但當 crate 的版本 >= 1.0 時我會感到放心，因為這通常表示作者相信 crate 已準備好用於生產環境。我也喜歡看到多個相對近期的發布，因為這表示作者認真對待維護工作。

-----

> 回答「是」得分：crates.io 頁面：crate 的主要版本是否 >= 1？最近是否有發布，甚至可能是穩定的小版本或修補版本發布流？

-----

> 從 github：
> * 提交次數和貢獻者數量（提交次數少（< 100）且貢獻者少（< 3）通常是個人專案的跡象，可能除了作者本人外很少有人使用。在其他條件相同的情況下，我傾向於偏好活躍的專案。）；

#### 品質

> 測試：
> - 關鍵功能是否有良好的測試？
> - 整個套件是否有良好的測試？
> - 測試是否清晰且具描述性？
> - 我能否根據這些測試重新實作函式庫？
> - 專案是否有 CI？
> - master 是否是綠色的？

#### 流行度/可信度

> 2) 我查看下載次數。如果太小（~ <1000），我假設 crate 尚未達到良好品質。nom 引起了我的注意，因為它有 20 萬次下載：我假設它是一個高品質的 crate。

-----

> 1. 比較下載次數：下載次數越多 = 越受歡迎 = 應該是最好的

-----

> 流行度：——雖然不是主要因素，但當其他因素相近時，若一個比另一個更受歡迎或支援更好，它可以幫助傾向某一方。

#### 整體

> 我無法選出最重要的特質，因為某些特質組合在一起時會比其他更重要，等等。即下載次數還可以，但可能只是表明它存在的時間最長。依賴它的 crate 數量也是如此（這可能會推高下載次數）。我喜歡文件完善、用戶群大（依賴此 crate 的數量 + 下載次數 + stars）、版本在 1.0 後、活躍（即過去 6 個月內有發布？）的 crate，而且當它是知名作者時會有所幫助（但我認為這是一個不公平的指標）。

### 其他反饋的相關 Bug

調查回覆中有大量好的想法和反饋，但並非所有內容都直接與 crate 排名相關。常見的改進建議，可以大幅提升 crates.io 的可用性和實用性，包括：

* [在 crates.io 上渲染 README](https://github.com/rust-lang/crates.io/issues/81)
* [如果 crate 未指定 Documentation 連結，則連結到 docs.rs](https://github.com/rust-lang/crates.io/pull/459)
* [`cargo doc` 應渲染 crate 範例並在主要文件頁面連結到它們](https://github.com/rust-lang/cargo/issues/2760)
* [`cargo doc` 可支援建置/測試獨立 markdown 檔案](https://github.com/rust-lang/cargo/issues/739)
* [允許從外部檔案讀取文件](https://github.com/rust-lang/rust/issues/15470)
* [新增「最愛作者」功能並在 crate 列表中突出顯示您最愛作者的 crate](https://github.com/rust-lang/crates.io/issues/494)
* [在連結旁邊顯示反向依賴數量](https://github.com/rust-lang/crates.io/issues/496)
* [反向依賴預設應按下載次數排序](https://github.com/rust-lang/crates.io/issues/495)
