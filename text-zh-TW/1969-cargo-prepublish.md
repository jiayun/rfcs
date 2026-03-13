> 本文為 [RFC 1969](https://rust-lang.github.io/rfcs/1969-cargo-prepublish.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: prepublish
- Start Date: 2017-03-22
- RFC PR: [rust-lang/rfcs#1969](https://github.com/rust-lang/rfcs/pull/1969)
- Rust Issue: N/A

## Summary
[summary]: #summary

本 RFC 提出了 Cargo 的 *修補來源 (patching sources)* 概念。來源中現有版本的 crate 可以被不同的副本替換，也可以透過加入來源中尚不存在的 crate 版本來「預發布 (prepublish)」crate。相依性解析將 *如同* 這些額外或替換的 crate 實際存在於原始來源中一樣運作。

此功能所啟用的主要特性之一，是能夠將 crate「預發布」到 crates.io。預發布使得在將任何內容發布到 crates.io 之前，能夠在大型 crate 相依圖中進行整合測試，且不需要將相依性從 crates.io 索引切換到 git 分支。它在一定程度上可以模擬跨大量 crate 和儲存庫的「原子性」變更，然後再以逐步、非原子性的方式實際落地。

## Motivation
[motivation]: #motivation

大型 Rust 專案通常會從 crates.io 引入數十或數百個 crate，而那些 crate 彼此之間也經常存在相依關係。如果專案作者想要對深埋在相依圖中的某個 crate（例如 `xml-rs`）貢獻變更，他們會面臨幾個相關的挑戰：

- 在向 `xml-rs` 提交上游 PR 之前，他們通常會想在自己的專案中嘗試整合該變更，以確保它確實符合需求且不會導致意外問題。如果相依圖中有多個 crate 依賴 `xml-rs`，這可能涉及一連串的變更。在送出 PR 之前，他們要如何進行這種整合工作？

- 如果對上游 `xml-rs` crate 的變更是破壞性的（需要新的主版本），就必須仔細追蹤相依圖中哪些 crate 已成功更新到此版本，哪些仍停留在舊版本（並可以留在那裡）。這個問題與[私有相依性](https://github.com/rust-lang/cargo/issues/2064)的概念有關，應該在不久的將來有單獨的 RFC。

- 一旦他們對 `xml-rs` 的變更（以及任何其他中間 crate）感到滿意，他們就需要提交 PR 並請求發布到 crates.io。但與此同時，他們希望能夠繼續乾淨地進行本地開發，並在每個 PR 落地、每個 crate 發布時輕鬆完成遷移。

### 金髮姑娘問題

Cargo 現有的幾個功能可能已經浮現在腦海中，作為上述挑戰的潛在解決方案。但現有功能存在金髮姑娘問題（不是太多就是太少）：

- 你可能會使用 git（甚至是路徑）相依性。例如，這意味著將 crate 相依圖中的 `xml-rs` 相依性從 crates.io 切換為指向 github 上某個 fork 的副本。問題在於**這種方法提供的相依性統一程度不夠**：如果 crate 相依圖的其他部分引用 crates.io 版本的 `xml-rs`，它會被視為完全獨立的函式庫，並因此被單獨編譯。這意味著相依圖中使用這兩個不同版本的 crate 將無法相互傳遞 `xml-rs` 的型別（即使那些型別是相同的）。

- 你可能認為 `[replace]` 正是為上述使用場景而設計的。但**它提供了過多的相依性統一**：它將特定現有 crate 版本的所有使用都重新路由到 crate 的新來源，即使涉及破壞性變更。這個功能是為了對特定相依版本進行精確修補而設計的。

預發布相依性為這個工具庫添加了另一個工具，提供了恰到好處的相依性統一：正是你在發布到 crates.io 後所能獲得的精確程度。

## Detailed design
[design]: #detailed-design

設計本身相對直接。`Cargo.toml` 檔案將支援一個新的區段，用於修補 crate 的來源：

```toml
[patch.crates-io]
xml-rs = { path = "path/to/fork" }
```

列出的相依性與一般 `[dependencies]` 區段具有相同的語法，但它們必須全部來自與被修補來源不同的來源。例如，你不能用 crates.io 的其他 crate 來修補 crates.io！Cargo 將載入這些 crate 並提取每個相依性名稱的版本資訊，以找到的版本來補充指定的來源。如果被修補來源中*已經*存在相同的名稱/版本對，則其行為與 `[replace]` 相同，將其來源替換為 `[patch]` 區段中指定的來源。

與 `[replace]` 相同，`[patch]` 區段只對根 crate（或工作區根）有效；允許它在 crate 相依圖的任何地方累積會為相依性解析帶來難以處理的問題。

`[patch]` 的子表（上面使用 `crates-io` 的地方）用於指定被修補的來源。Cargo 會事先知道一個識別碼，字面上就是 `crates-io`，但除此之外，這個欄位目前將被解釋為來源的 URL。名稱 `crates-io` 對應到 crates.io 索引，其他 URL（例如 git 儲存庫）也可以指定進行修補。最終我們打算在這裡增加對多個登錄庫（registries）的支援，並提供各自的識別碼，但現在只允許字面上的 `crates-io` 和其他 URL。

### Examples

透過幾個範例來了解這個功能的運作方式是最簡單的。

假設 `xml-rs` 目前在 crates.io 上的版本是 `0.9.1`，並且我們有以下相依性設置：

- Crate `foo` 列出相依性 `xml-rs = "0.9.0"`
- Crate `bar` 列出相依性 `xml-rs = "0.9.1"`
- Crate `baz` 列出相依性 `xml-rs = "0.8.0"`
- Crate `servo` 以 `foo`、`bar` 和 `baz` 為相依性。

在這個設置下，Servo 的相依圖將包含 *兩個* 版本的 `xml-rs`：`0.9.1` 和 `0.8.0`。這是因為次要版本會被合併；`0.9.1` 被視為 `0.9.0` 的次要版本，而 `0.9.0` 和 `0.8.0` 則是不相容的。

#### 情境：以錯誤修復進行修補

假設在開發 `foo` 時，我們的鎖定檔案指向 `xml-rs` `0.9.0`，並且我們找到了自發布以來未曾更動的 `xml-rs` `0.9.0` 分支。然後我們在 `xml-rs` 的 0.9.0 版本中發現了一個想要修復的錯誤。

首先，我們在本地檢出 `foo` 並實作我們認為能修復此錯誤的方案，接下來，我們修改 `foo` 的 `Cargo.toml`：

```toml
[patch.crates-io]
xml-rs = { path = "../xml-rs" }
```

編譯 `foo` 時，Cargo 將像以前一樣將 `xml-rs` 相依性解析為 `0.9.0`，但該版本已被我們的本地副本替換。版本為 0.9.0 的本地路徑相依性優先於在登錄庫中找到的版本。

一旦確認修復了錯誤，我們就繼續在 `xml-rs` 本身中執行測試，然後向主要的 `xml-rs` 儲存庫發送 PR。這將引導我們進入下一節，`xml-rs` 的新版本即將登場！

#### 情境：預發布新的次要版本

現在，假設 `foo` 需要對 `xml-rs` 進行一些變更，但我們希望在推送變更之前確保整個 Servo 都能編譯。

首先，我們修改 `foo` 的 `Cargo.toml`：

```toml
[patch.crates-io]
xml-rs = { git = "https://github.com/aturon/xml-rs", branch = "0.9.2" }

[dependencies]
xml-rs = "0.9.2"
```

對於 `servo`，我們也需要記錄預發布，但不需要修改或引入任何 `xml-rs` 相依性；使用 `foo` 的 fork 就足夠了，這無論如何都是我們會做的：

```toml
[patch.crates-io]
xml-rs = { git = "https://github.com/aturon/xml-rs", branch = "0.9.2" }
foo = { git = "https://github.com/aturon/foo", branch = "fix-xml" }
```

注意，如果 Servo 直接依賴 `foo`，也可以這樣做：

```toml
[patch.crates-io]
xml-rs = { git = "https://github.com/aturon/xml-rs", branch = "0.9.2" }

[dependencies]
foo = { git = "https://github.com/aturon/foo", branch = "fix-xml" }
```

在這個設置下：

- 編譯 `foo` 時，Cargo 將把 `xml-rs` 相依性解析為 `0.9.2`，並從指定的 git 分支取得來源。

- 編譯 `servo` 時，Cargo 將再次解析出 `xml-rs` 的*兩個*版本，這次是 `0.9.2` 和 `0.8.0`，前者將使用 git 分支的來源。

這裡需要變更的 `Cargo.toml` 檔案，從實際關心新版本的 crate（`foo`）一路向上延伸到我們想要進行整合測試的 crate 的根（`servo`）；兄弟 crate 無需變更。

一旦 `xml-rs` 版本 `0.9.2` 實際發布，我們可能就可以移除 `[patch]` 區段了。然而，這是 crate 作者必須主動採取的離散步驟（例如不會自動發生），因為實際發布的 0.9.2 可能與我們預期的不完全相同。例如可能合併了更多變更，或者可能並未實際修復錯誤，等等。

#### 情境：預發布破壞性變更

如果 `foo` 需要對 `xml-rs` 進行破壞性變更，會發生什麼？工作流程是相同的。對於 `foo`：

```toml
[patch.crates-io]
xml-rs = { git = "https://github.com/aturon/xml-rs", branch = "0.10.0" }

[dependencies]
xml-rs = "0.10.0"
```

對於 `servo`：

```toml
[patch.crates-io]
xml-rs = { git = "https://github.com/aturon/xml-rs", branch = "0.10.0" }

[dependencies]
foo = { git = "https://github.com/aturon/foo", branch = "fix-xml" }
```

然而，當我們編譯時，我們將得到 `xml-rs` 的*三個*版本：`0.8.0`、`0.9.1`（從先前的鎖定檔案保留）以及 `0.10.0`。假設 `xml-rs` 是用於 `foo` 和 `bar` 之間通訊的公開相依性，這將導致編譯錯誤，因為它們使用的是不同版本的 `xml-rs`。要解決這個問題，我們需要更新 `bar` 以也使用新的 `0.10.0` 預發布版本的 `xml-rs`。

（注意，[私有相依性](https://github.com/rust-lang/cargo/issues/2064)的區別將有助於在 Cargo 層面捕獲此問題，並提供最具資訊性的錯誤訊息）。

### Impact on `Cargo.lock`

使用 `[patch]` 將對 `Cargo.lock` 進行向後不相容的修改，這意味著使用 `[patch]` 將阻止舊版 Cargo 解釋鎖定檔案。Cargo 將無條件地將 `[patch]` 區段中的所有項目解析為精確相依性，無論是否被使用，都將全部編碼到鎖定檔案中。

依賴 `[patch]` 中列出的 crate 所形成的相依性，將直接列在 `Cargo.lock` 中，而原本列出的 crate 則不會被列出。在上面的範例中：

- Crate `foo` 列出相依性 `xml-rs = "0.9.0"`
- Crate `bar` 列出相依性 `xml-rs = "0.9.1"`
- Crate `baz` 列出相依性 `xml-rs = "0.8.0"`

然後我們更新 crate `foo`，使其相依性為 `xml-rs = "0.10.0"`。這會導致 Cargo 在鎖定檔案中編碼 `foo` 直接依賴包含 `0.10.0` 的 `xml-rs` git 儲存庫，但**不會**提到 `foo` 依賴 crates.io 版本的 `xml-rs-0.10.0`（它不存在！）。但是請注意，鎖定檔案仍然會提到 `xml-rs-0.8.0` 和 `xml-rs-0.9.1`，因為 `bar` 和 `baz` 依賴它們。

為了以 TOML 來說明，假設我們依賴 `env_logger`，但我們使用 `[patch]` 來依賴 `log` crate 的 git 版本，而 `log` 是 `env_logger` 的相依性。首先，我們的 `Cargo.toml` 包含：

```toml
# Cargo.toml
[dependencies]
env_logger = "0.4"
```

這樣我們將在 `Cargo.lock` 中看到以下內容，值得注意的是所有內容都來自 crates.io：

```toml
# Cargo.lock
[[package]]
name = "env_logger"
version = "0.4.2"
source = "registry+https://github.com/rust-lang/crates.io-index"
dependencies = [
 "log 0.3.7 (registry+https://github.com/rust-lang/crates.io-index)",
]

[[package]]
name = "log"
version = "0.3.7"
source = "registry+https://github.com/rust-lang/crates.io-index"
```

接下來，我們將 `[patch]` 區段加入到 crates.io：

```toml
# Cargo.toml
[patch.crates-io]
log = { git = 'https://github.com/rust-lang-nursery/log' }
```

這將產生一個（大致上）如下所示的鎖定檔案：

```toml
# Cargo.lock
[[package]]
name = "env_logger"
version = "0.4.2"
source = "registry+https://github.com/rust-lang/crates.io-index"
dependencies = [
 "log 0.3.7 (git+https://github.com/rust-lang-nursery/log)",
]

[[package]]
name = "log"
version = "0.3.7"
source = "git+https://github.com/rust-lang-nursery/log#cb9fa28812ac27c9cadc4e7b18c221b561277289"
```

值得注意的是，來自 crates.io 的 `log` *完全沒有被提到*，而且這至關重要！此外，Cargo 已擁有 `log` 修補程式的完整解析版本，精確到要檢出的 sha。

當 Cargo 從這個 `Cargo.lock` 重新建置時，它不會查詢登錄庫以獲取 `log` 的版本，而是看到（從 `Cargo.lock` 中）對 git 儲存庫有精確的相依性，且該儲存庫被列為修補程式，因此它將遵循那個指標。

### Impact on `[replace]`

Manifest 中的 `[patch]` 區段在許多方面可以被視為「replace 2.0」。它實際上在表達能力上嚴格優於現有的 `[replace]` 區段！例如，這兩個區段是等效的：

```toml
[replace]
'log:0.3.7' = { git = 'https://github.com/rust-lang-nursery/log' }

# 等同於...

[patch.crates-io]
log = { git = 'https://github.com/rust-lang-nursery/log' }
```

這並非偶然！`[patch]` 功能的初始開發實際上聚焦於預發布相依性，並被稱為 `[prepublish]`，但在討論過程中得出的結論是，`[prepublish]` 已經允許替換登錄庫中的現有版本，只是在這樣做時會發出警告。結果發現，不帶警告的話，我們最終就有了一個完整的 `[replace]` 替代品！

然而，目前並不打算廢棄 `[replace]` 區段，也不會移除它。在 `[patch]` 區段實作之後，如果它最終運作良好，這種情況可能會改變。如果在穩定版本經過幾個週期後 `[patch]` 區段看起來運作良好，我們可以發出官方廢棄通知，並在仍然使用 `[replace]` 時列印警告。

然而，文件將立即開始建議使用 `[patch]` 而非 `[replace]`。

## How We Teach This
[how-we-teach-this]: #how-we-teach-this

修補是一個為大型專案（橫跨多個儲存庫和 crate）設計的功能，適用於想要對這些儲存庫進行類似原子性變更的場景。因此，它應該在 Cargo 大規模使用的專屬章節中說明，該章節也將涵蓋建置系統整合和其他相關主題。

這個機制本身足夠直接，通常幾個範例（如本 RFC 中所示）就足以說明清楚。在文件中，這些範例應該以更詳細的方式說明。

然而，最值得注意的是，Cargo 文件的[覆蓋相依性][over]章節將被改寫，主要提及 `[patch]`，但仍會提到 `[replace]`，並建議盡可能改用 `[patch]`。

[over]: http://doc.crates.io/specifying-dependencies.html#overriding-dependencies

## Drawbacks
[drawbacks]: #drawbacks

此功能為 Cargo 獲取來源和版本資訊的方式增加了另一個調整旋鈕。特別是，如果它運作良好，基本上就是在廢棄 `[replace]`，而廢棄主要穩定功能通常是件遺憾的事。

幸運的是，由於這些功能的設計是相對少用、更少提交到版本控制、只用於非常大型的專案，且無法發布到 crates.io，這些旋鈕對絕大多數 Cargo 使用者來說基本上是不可見的，他們不會受到影響。

## Alternatives
[alternatives]: #alternatives

解決本 RFC 動機的主要替代方案是放寬 `[replace]` 的限制，允許它任意更改被替換 crate 的版本。

然而，如動機章節所述，這種方法並不能完全解決所需的工作流程，原因如下：

- 它無法追蹤相依圖中哪些 crate 已成功升級到被替換相依性的新主要版本，這可能會遮蔽重要的*行為性*破壞變更（這些變更仍然允許 crate 編譯）。

- 它無法提供一個易於理解的畫面，說明相關相依性發布後 crate 的可能樣貌。特別是，你無法使用通常的解析演算法來理解版本解析的情況。一個很好的例子是上面的「破壞性變更」情境，在我們的預發布版本之後最終得到了三個版本的 `xml-rs`。0.9.1 仍然在鎖定檔案中是至關重要的，因為我們尚未更新對 0.9.1 的那個相依性，所以它還沒有準備好使用 0.10.0。然而，使用 `[replace]`，我們只能可能地將所有 0.9.1 的使用替換為 0.10.0，而沒有漸進式的解決方案。

## Unresolved questions
[unresolved]: #unresolved-questions

- 提供一個一流的工作流程會非常有幫助：用於 fork 相依性並對 `Cargo.toml` 進行必要的預發布變更，以及在實際發布發生時進行修復。這應該不難實現，但超出了本 RFC 的範圍。
