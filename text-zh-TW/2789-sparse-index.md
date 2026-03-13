> 本文為 [RFC 2789](https://rust-lang.github.io/rfcs/2789-sparse-index.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: sparse_index
- Start Date: 2019-10-18
- RFC PR: [rust-lang/rfcs#2789](https://github.com/rust-lang/rfcs/pull/2789)
- Tracking Issue: [rust-lang/cargo#9069](https://github.com/rust-lang/cargo/issues/9069)

## 摘要
[summary]: #summary

透過 HTTP 選擇性下載 crates-io 索引，類似於 Ruby 的 Bundler 所採用的解決方案。將傳輸方式從預先進行的 Git clone 改為按需進行的 HTTP fetch。索引現有的結構和內容可以保持不變。最重要的是，所提出的解決方案僅需靜態檔案，不需要自訂的伺服器端 API。

## 動機
[motivation]: #motivation

完整的 crate 索引相對較大，下載速度較慢。隨著 crates.io 的成長，索引將持續增大，使問題愈加嚴重。下載完整索引的需求拖慢了 Cargo 的首次使用速度。在無狀態的 CI 環境中，這個問題尤其緩慢且浪費——這類環境會下載完整索引，卻只使用其中極小的一部分，然後丟棄。在託管 CI 環境中對索引進行快取既困難（`.cargo` 目錄很大），效果也往往不佳（例如，在 Travis CI 中上傳和下載大型快取幾乎和重新下載索引一樣慢）。

索引中儲存的資料類型並不適合 git 協議。索引內容（截至 eb037b4863）作為未壓縮的 tarball 需要 176MiB，使用 `gzip -1` 壓縮後為 16MiB，使用 `xz -6` 壓縮後為 10MiB。Git clone 回報下載了 215MiB。這不僅超過了未壓縮的最新索引內容，更是壓縮 tarball 的 **20 倍以上**。

淺層 clone（shallow clone）或壓縮 git 歷史只是臨時的解決方案。除了 GitHub 表示他們[不希望支援大型儲存庫的淺層 clone](http://blog.cocoapods.org/Master-Spec-Repo-Rate-Limiting-Post-Mortem/)，以及 libgit2 尚不支援淺層 clone 之外，這些方案仍然無法解決客戶端必須下載*所有* crate 的索引資料這個問題。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

將索引以純文字檔案的形式透過 HTTP 公開。公開現有的索引佈局（如 raw.githubusercontent.com 的視圖）就已足夠，但 HTTP 情況下的 URL 方案也可以簡化。

為了瞭解 crate 資訊並解析相依性，Cargo（或任何其他客戶端）會向每個需要瞭解的相依項目發出已知 URL 的請求，例如 `https://index.example.com/se/rd/serde`。對於每個相依項目，客戶端還需要遞迴地請求其相依項目的資訊，直到所有相依項目都在本地被取得（並快取）為止。

相依項目檔案的請求可以並行進行，因此這種相依性解析的最壞情況延遲受限於相依性樹的最大深度。實際上延遲會更短，因為相依項目在樹中多個位置出現，允許更早發現並提高並行化程度。此外，若存在鎖定檔（lock file），其中列出的所有相依項目可以並行地進行預測性檢查。

### 離線支援

所提出的解決方案完全保留了 Cargo 的離線工作能力。在線上取得 crate 時，必然會下載足夠使用它們的索引資料，這些資料都會被快取，供離線使用。

### 頻寬節省

Cargo 支援 HTTP/2，可以有效率地處理許多類似的請求。

所有已取得的相依性檔案都可以被快取，並透過條件式 HTTP 請求（使用 `Etag` 或 `If-Modified-Since` 標頭）進行更新，以避免重新下載未變更的檔案。

相依性檔案壓縮效果良好。目前 `rustc-ap-rustc_data_structures` 的最大檔案使用 Brotli 從 1MiB 壓縮至 26KiB。許多伺服器支援透明地提供預先壓縮的檔案（即對 `/rustc-ap-rustc_data_structures` 的請求可以使用帶有適當 content encoding 標頭的 `rustc-ap-rustc_data_structures.gz` 來回應），因此索引可以使用高壓縮等級而不會增加檔案服務的 CPU 成本。

即使在逐個檔案下載整個索引的最壞情況下，其頻寬使用也應顯著低於 git clone（個別壓縮的檔案目前加總約為 39MiB）。

「增量變更日誌」檔案（在「未來可能性」中說明）可用於避免許多條件式請求。

### 處理已刪除的 crate

若有必要，所提出的方案可支援刪除 crate。當客戶端檢查已刪除的 crate 的新鮮度時，它將向伺服器發出請求，並收到 404/410/451 HTTP 狀態碼。客戶端可以相應地採取行動，並清理本地資料（包括 tarball 和原始碼 checkout）。

如果客戶端不關心已刪除的 crate，它就不會去檢查，但很可能它從未檢查過，也沒有下載過。如果主動清除已刪除 crate 快取的能力很重要，那麼「增量變更日誌」功能可以擴展為通知關於刪除的事件。

## 缺點
[drawbacks]: #drawbacks

* crates-io 計劃在 HTTPS 之上的額外保護層上為索引添加密碼學簽章。對 git 索引進行密碼學驗證很直觀，但對稀疏 HTTP 索引進行簽章可能具有挑戰性。
* 沒有增量變更日誌的基本解決方案，需要許多請求才能更新索引。這可能比 git fetch 有更高的延遲。然而，在初步基準測試中，如果 CDN 支援足夠多（>60）的並行請求，它似乎比 git fetch 更快。對於 GitHub 託管的索引，Cargo 有一條快速路徑，可以透過 GitHub API 檢查 master 分支是否有變更。有了增量變更日誌檔案，可以透過對變更日誌檔案發出條件式 HTTP 請求（即檢查 `ETag` 或 `Last-Modified`）來實作相同的快速路徑。
* 此解決方案的高效能實作依賴於並行發出許多小型請求。伺服器上的 HTTP/2 支援使檢查速度比 HTTP/1.1 快一倍，但 HTTP/1.1 的速度仍然合理。
* `raw.githubusercontent.com` 不適合用作 CDN。稀疏索引必須在其他地方進行快取/託管。
* 由於替代登錄（alternative registries）功能已穩定，基於 git 的索引協議已穩定，無法被移除。
* 執行索引模糊搜尋的工具（例如 `cargo add`）可能需要發出多個請求或使用其他方法。URL 已標準化為小寫，因此大小寫不敏感不需要額外請求。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 查詢 API

一個顯而易見的替代方案是建立一個 web API，可以在伺服器端執行相依性解析（即接受相依性列表並回傳鎖定檔或類似內容）。然而，這需要在伺服器端執行相依性解析演算法。維護一個對幾乎所有 Rust 使用者每日使用至關重要的動態 API，比提供靜態檔案要困難且昂貴得多。

所提出的解決方案不需要任何自訂的伺服器端邏輯。索引可以託管在靜態檔案 CDN 上，並且可以輕鬆地被使用者快取和鏡像。不需要改變索引的填充方式。索引的正規版本可以作為具有完整歷史的 git 儲存庫保留。這使得與舊版 Cargo 以及使用現有格式的第三方工具保持向後相容性變得容易。

### 來自 rustup 的初始索引

Rust/Cargo 的安裝可以捆綁一個初始版本的索引。這樣當 Cargo 執行時，它不需要透過 git 下載完整索引，只需從種子版本進行差異更新。索引需要單獨打包，並由 rustup 智慧地處理，以避免在升級或安裝多個版本的 Cargo 時多次下載索引。這將使索引的下載和壓縮效果大幅改善，使當前實作能使用更長的時間，但無法阻止索引無限增長。

所提出的解決方案擴展性更好，因為 Cargo 只需下載和快取索引的「工作集」，而未使用/廢棄/垃圾 crate 不會產生任何成本。

### Rsync

rsync 協議需要掃描和校驗來源與目標檔案，這會產生大量不必要的 I/O，而且它需要在伺服器上執行 SSH 或自訂守護程序，這限制了索引的託管選項。

## 先前藝術
[prior-art]: #prior-art

<https://andre.arko.net/2014/03/28/the-new-rubygems-index-format/>

Bundler 曾經像 Cargo 一樣預先下載完整索引，直到索引變得太大。然後它使用了集中式查詢 API，直到這變得難以支援。之後它切換到了一種類似於本文所提出解決方案的增量下載扁平檔案索引格式。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 如何設定索引（包括替代登錄）應透過 git 還是新的 HTTP 方式取得？目前的語法對 git-over-HTTP 使用 `https://` URL。
* 我們如何確保切換到 HTTP 登錄不會導致所有鎖定檔產生大量差異？
* 現有的解析器如何調整以啟用索引檔案的並行取得？它目前要求每個索引檔案同步可用，這排除了並行化的可能。

## 實作可行性

此 RFC 使用簡單「貪婪」演算法取得索引檔案的實作已在 https://github.com/rust-lang/cargo/pull/8890 中測試，並展示了良好的效能，特別是對於全新建置。該實驗性實作的 PR 也提出了一個修改解析器的策略，以消除貪婪取得階段的需求。

## 未來可能性
[future-possibilities]: #future-possibilities

### 增量 crate 檔案

Bundler 對個別相依性檔案使用僅追加（append-only）格式，以便在可能的情況下只增量下載新版本的資訊。Cargo 的格式幾乎是僅追加（除了 yanking 操作），因此如果個別相依性檔案的增長成為問題，應該可以解決。然而，目前每日發布版本的最大 crate `rustc-ap-rustc_data_structures` 每個版本增長約 44 位元組（壓縮後），因此即使 10 年後也只需要 190KB（壓縮後），這似乎還不嚴重到需要解決方案的程度。

### 增量變更日誌

目前描述的方案在更新索引時，必須向伺服器重新驗證每個索引檔案的新鮮度，即使許多檔案並未改變。索引更新發生在執行 `cargo update` 時，但也可能因其他原因發生，例如當專案尚無鎖定檔時，或當添加新相依項目時。雖然 HTTP/2 流水線（pipelining）和條件式 GET 請求使請求許多未變更的檔案[相當有效率](https://github.com/rust-lang/cargo/pull/8890#issuecomment-737472043)，但如果能避免那些多餘的請求、只請求真正變更的索引檔案，那就更好了。

實現這一目標的一種方法是讓索引提供一個摘要，讓客戶端快速判斷給定的本地索引檔案是否已過期。為了讓客戶端不必取得整個索引樹的快照，索引可以維護一個僅追加的變更日誌。對於每個變更（crate 版本發布或 yanked），日誌會追加一條記錄（一行），其中包含：epoch 編號（下面說明）、最後修改時間戳、已變更 crate 的名稱，以及未來可能需要的其他中繼資料。

由於日誌是僅追加的，客戶端可以使用 `Range` HTTP 請求增量更新它。客戶端不必下載完整日誌就能開始使用它；它可以只下載任意比例直到檔案末尾，這可以直接透過 `Range` 請求實現。當在日誌中找到一個 crate（從末尾搜尋），且修改日期與本地快取的 crate 修改日期相同時，客戶端就不需要為該檔案發出 HTTP 請求。

當日誌變得太大時，epoch 編號可以遞增，日誌重置為空。epoch 編號讓客戶端能夠偵測到日誌已被重置，即使其請求的 `Range` 對新日誌檔案恰好有效。

最終，此 RFC 不建議採用這樣的方案，因為變更日誌本身引入了[相當大的複雜性](https://github.com/rust-lang/cargo/commit/bda120ad837e6e71edb334a44e64533119402dee)，而收益相對[較為罕見](https://github.com/rust-lang/rfcs/pull/2789#issuecomment-738194824)，且[相對於「樸素」fetch 的絕對值也相當小](https://github.com/rust-lang/cargo/pull/8890#issuecomment-738316828)。如果索引快照的支援後來因登錄簽章等原因而落地，此 RFC 的實作可以利用這樣的快照，就像可以利用變更日誌一樣。

### 處理不一致的 HTTP 快取

索引不要求所有檔案形成一個統一的快照。索引一次更新一個檔案，只需保持更新的部分順序。從 Cargo 的角度來看，相依項目始終允許獨立更新。

過期快取可能造成問題的唯一情況是：當某個 crate 的新版本依賴於一個新發布的相依項目的最新版本，而父 crate 的快取在相依項目之前過期時。Cargo 要求具有足夠版本的相依項目已在索引中可見，且不會發布「損壞的」crate。

然而，CDN 快取總有可能過期或以「錯誤的」順序過期。如果 Cargo 偵測到其本地快取的索引副本已過期（即它發現某個 crate 依賴的相依項目似乎尚未出現在索引中），它可以透過在 URL 後附加「快取破壞器」（例如當前時間戳）重新請求索引中的檔案來從這種情況中恢復。這能可靠地繞過過期的快取，即使 CDN 不遵守請求中的 `cache-control: no-cache`。
