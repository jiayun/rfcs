> 本文為 [RFC 1985](https://rust-lang.github.io/rfcs/1985-tiered-browser-support.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: tiered_browser_support
- Start Date: 2017-04-25
- RFC PR: [rust-lang/rfcs#1985](https://github.com/rust-lang/rfcs/pull/1985)
- Rust Issue: [rust-lang/rust#43035](https://github.com/rust-lang/rust/issues/43035)

## 摘要
[summary]: #summary

Rust 團隊為 Rust 使用者提供的官方網頁內容，應能在使用者造訪這些網站時所用的大多數瀏覽器中正常運作。Rust 編譯器因時間、專業知識和測試資源的限制，僅支援[有限數量的目標平台][forge]，且各平台的支援程度不同。同樣地，我們也沒有足夠的時間、專業知識和測試資源，來確保我們的網頁內容能在每種瀏覽器的每個版本中正常運作。我們應該列出瀏覽器和版本清單，並依不同的支援層級加以分類。

[forge]: https://forge.rust-lang.org/platform-support.html

## 動機
[motivation]: #motivation

[這個從 rustdoc 輸出中移除 JQuery 的 pull request][jquery-pr] 引發了關於瀏覽器支援限制的討論。這是我們社群尚未進行過的一項討論。

[jquery-pr]: https://github.com/rust-lang/rust/pull/41307

Crates.io 在不支援 flexbox 的瀏覽器（例如 [Windows Phone 8.1][win-phone]，一款已不再受支援的裝置）中無法正確顯示。我決定社群不值得花時間修復此問題，但我是否為社群做出了正確的取捨？

[win-phone]: https://github.com/rust-lang/crates.io/issues/56

以相同行為支援所有瀏覽器的所有版本，對於負責 Rust 網頁內容的少數人員而言是不可能的任務。Crates.io 目前並未進行任何跨瀏覽器測試；有一些 UI 的 JavaScript 測試是在 [PhantomJS][]（一個無介面的 WebKit）中執行。由於我們沒有進行測試，我們實際上並不清楚目前的網頁支援狀況，只能等使用者回報錯誤才知道。

[PhantomJS]: http://phantomjs.org/

為了在所有瀏覽器上進行完整測試以確保我們的支援狀況，我們要嘛需要具備所有裝置、作業系統、瀏覽器及版本，以及有時間和意願對這些進行手動測試的人員；要嘛需要在 [BrowserStack][] 等服務上執行自動化測試。BrowserStack 確實為開源專案提供免費方案，但尚不清楚開源方案能給我們多少平行測試數量，而且我們至少得花時間等待各平台上的測試結果。[BrowserStack 也並不支援每個平台][bs-support]，桌面版 Linux 是我們使用者群中在其平台上明顯缺席的一個重要部分。

[BrowserStack]: https://www.browserstack.com/pricing
[bs-support]: https://www.browserstack.com/support

## 詳細設計
[design]: #detailed-design

### Rust 網頁內容

官方產出的網頁內容包括：

- rust-lang.org
- blog.rust-lang.org
- play.rust-lang.org
- crates.io
- Rustdoc 輸出
- thanks.rust-lang.org

明確排除在外的：

- 供從事 Rust 本身開發的人員使用的內容，例如：
  - [The Rust Forge][]
  - [rusty-dash][]

[The Rust Forge]: https://forge.rust-lang.org/
[rusty-dash]: https://rusty-dash.com/

不完全在我們控制範圍內，但用於官方或準官方 Rust 網頁內容的項目：

- GitHub
- docs.rs
- Discourse（用於 [urlo][] 和 [irlo][]）
- [mdBook][] 輸出（用於書籍和其他文件）

[urlo]: https://users.rust-lang.org/
[irlo]: https://internals.rust-lang.org/
[mdBook]: https://github.com/azerupi/mdBook/

### 提議的瀏覽器支援層級

根據[實際使用數據][actual usage metrics]，並以有效運用時間為目標，瀏覽器支援層級定義如下：

[actual usage metrics]: #google-analytics-browser-usage-stats

瀏覽器列表採用 [browserslist][] 格式。

[browserslist]: https://github.com/ai/browserslist

#### 支援的瀏覽器

目標：確保我們的網頁內容對 80% 使用者正常運作。

瀏覽器：

```
last 2 Chrome versions
last 1 Firefox version
Firefox ESR
last 1 Safari version
last 1 iOS version
last 1 Edge version
last 1 UCAndroid version
```

[在 browserl.ist 上查看](http://browserl.ist/?q=last+2+Chrome+versions%2C+last+1+Firefox+version%2C+Firefox+ESR%2C+last+1+Safari+version%2C+last+1+iOS+version%2C+last+1+Edge+version%2C+last+1+UCAndroid+version)

支援方式：

- 我們透過 [BrowserStack][] 等服務，盡可能地為每款瀏覽器加入功能的自動化測試（並致力於為目前尚未測試的網頁內容（例如 rustdoc 輸出）加入此類自動化測試）。
- 影響這些瀏覽器中網站功能的錯誤會被列為高優先級處理。

#### 不支援的瀏覽器

目標：避免花費大量時間和增加程式碼複雜度來除錯，或為了規避較舊或較冷門瀏覽器的怪異行為而進行特殊處理。

瀏覽器：

- 上述未提及的所有瀏覽器

支援方式：

- 不為這些瀏覽器提供自動化測試。
- 針對這些瀏覽器的錯誤回報將以 WONTFIX 關閉。
- 修復這些瀏覽器功能的 pull request，僅在被認定不會增加過多複雜度或維護負擔時才接受（此為主觀判斷，由審閱者裁量）。

### 正交但相關的非提案事項

以下原則是我假設我們目前已在遵循，且無論最終採用何種瀏覽器支援政策，都應繼續努力維持的準則：

- 遵循無障礙存取的最佳實踐，修復來自視障使用者的錯誤回報，並主動聯繫社群中的視障使用者，了解網頁內容的無障礙存取可以如何改善。
  - 這包括支援 lynx/links，因為這些有時會與螢幕閱讀器一起使用。
- 遵循色盲友善的最佳實踐，例如透過顏色傳達的資訊，同時也透過圖示或文字來傳達。
- 遵循最佳實踐，讓內容在各種螢幕尺寸的行動裝置上均可使用。
- 在不需要 JavaScript 的情況下渲染內容（尤其是在 [crates.io][noscript]）。閱讀以外的附加功能（例如：搜尋、追蹤/取消追蹤 crate）可能需要 JavaScript，但我們將盡可能使用連結和表單來實現漸進增強。

[noscript]: https://github.com/rust-lang/crates.io/issues/204

如果您認為以上任何一點**不應**被視為預設前提，請留下意見，但請放心，本 RFC 並無意取消這些支援。

## 相關資料

[CanIUse.com][] 提供了一些關於全球瀏覽器和版本使用情況的統計數據，但我們的受眾（開發者）與一般大眾並不相同。

[CanIUse.com]: http://caniuse.com/usage-table

### Google Analytics 瀏覽器使用統計

我們在 crates.io 和 rust-lang.org 上都有 Google Analytics。關於上個月 crates.io 造訪量的瀏覽器、瀏覽器版本和作業系統的完整使用統計資料集，可在[此 Google 試算表][all-data]中取得。我選擇只使用 crates.io 的資料，是因為在初步分析後，rust-lang.org 前 90% 的造訪量比 crates.io 前 90% 的造訪量多樣性更低。

[all-data]: https://docs.google.com/spreadsheets/d/1qgszm-_-Tn8FLi2v3vicuvyct3Grzz74JWcroILRq8s/edit?usp=sharing

此資料不包含封鎖 Google Analytics 的使用者。

以下是按瀏覽器和主要瀏覽器版本彙整後的前 80% 資料：

| 瀏覽器          | 瀏覽器版本      | 工作階段 | 工作階段佔比 | 累計佔比 |
|-----------------|-----------------|----------|--------------|----------|
| Chrome          | 57              | 18,040   | 34.85        | 34.85    |
| Firefox         | 52              | 8,136    | 15.72        | 50.56    |
| Chrome          | 56              | 7302     | 14.11        | 64.67    |
| Safari          | 10.1 (macos)    | 1,592    | 3.08         | 67.74    |
| Safari          | 10 (ios)        | 1,437    | 2.78         | 70.52    |
| Safari          | 10.0.3 (macos)  | 851      | 1.64         | 72.16    |
| Firefox         | 53              | 767      | 1.48         | 73.65    |
| Chrome          | 55              | 717      | 1.39         | 75.03    |
| Firefox         | 45              | 693      | 1.34         | 76.37    |
| UC Browser      | 11              | 530      | 1.02         | 77.40    |
| Chrome          | 58              | 520      | 1.00         | 78.40    |
| Safari (in-app) | (not set) (ios) | 500      | 0.97         | 79.37    |
| Firefox         | 54              | 472      | 0.91         | 80.28    |

值得注意的是：Firefox 45 是目前最新的 [ESR](https://www.mozilla.org/en-US/firefox/organizations/all/) 版本（Firefox 52 也將成為 ESR，但剛剛才發布）。Firefox 52 是過去這個月大部分時間的當前主要版本；我猜測 53 和 54 的早期採用者很可能是 Mozilla 員工。

### 我們領域中的其他網站支援哪些瀏覽器？

- [GitHub][] — 最新版本的 Chrome、Firefox、Safari、Edge 和 IE 11。Firefox ESR 盡力支援。
- [Discourse][] — Chrome 32+、Firefox 27+、Safari 6.1+、IE 11+、iPad 3+、iOS 8+、Android 4.3+（未指定裝置上的瀏覽器，看起來這些數字已有一段時間未更新）

[GitHub]: https://help.github.com/articles/supported-browsers/
[Discourse]: https://github.com/discourse/discourse#requirements

## 如何推廣此政策
[how-we-teach-this]: #how-we-teach-this

我們應將此稱為「Rust 瀏覽器支援」，並以類似於 Rust 支援平台層級的方式，將各層級列在 Rust Forge 上。

我們應在開發 Rust 網頁內容的相關頁面以及 [Rust FAQ][] 中，加入指向分層瀏覽器支援頁面的連結。

[Rust FAQ]: https://www.rust-lang.org/en-US/faq.html

## 缺點
[drawbacks]: #drawbacks

我們排除了一些不願意或無法使用現代瀏覽器的使用者。

## 替代方案
[alternatives]: #alternatives

我們可以採用上述提議的層級，但使用不同的瀏覽器版本。

我們可以採用上述提議的瀏覽器，但使用不同的支援程度。

其他替代方案：

### 不設立官方瀏覽器支援層級（維持現狀）

不建立官方瀏覽器支援層級，我們將繼續維持現狀：關於 Rust 網頁內容在各瀏覽器中支援程度的討論和決策持續發生，但我們沒有任何達成共識的準則來引導這些討論和決策。

我們繼續不在多種瀏覽器上進行測試，而是依賴使用者的錯誤回報。從事相關工作的人員繼續以臨時方式決定某個修復是否值得進行。

### 支援所有瀏覽器的所有設定

我們可以選擇嘗試支援任何裝置上的任何版本的任何瀏覽器，並盡可能地進行測試。我們仍然需要依賴錯誤回報和社群的協助來測試某些設定，但我們不會因為重現問題所需的瀏覽器或版本而關閉任何錯誤回報或 pull request。

## 未解決的問題
[unresolved]: #unresolved-questions

- 是否有任何官方網頁內容是我遺漏的，且此政策應適用於它？
- 是否有可能為 rustdoc 加入瀏覽器測試，還是這只會讓目前冗長且不穩定的 rustc 建置狀況更加惡化？
