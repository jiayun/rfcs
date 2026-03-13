> 本文為 [RFC 3463](https://rust-lang.github.io/rfcs/3463-crates-io-policy-update.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2023-07-24
- RFC PR: [rust-lang/rfcs#3463](https://github.com/rust-lang/rfcs/pull/3463)

## Summary
[summary]: #summary

Rust 社群已超越了現有的 crates.io 政策範疇。本 RFC 提出一套新的「使用條款」政策，以 PyPI、npm 和 GitHub 的既有成果為基礎。

## Motivation
[motivation]: #motivation

> 我們為什麼要這麼做？它支援哪些使用情境？預期的結果是什麼？

crates.io 有一個「[Package Policies](https://crates.io/policies)」頁面，描述了目前有機生長而來的政策。然而，許多支援請求或 crates.io 的可疑使用方式都需要 crates.io 團隊做出明確決策，因為很多情況目前並未被這些政策所涵蓋。此外，在沒有書面指引的情況下，團隊所做的決定可能會被視為任意而為。

圍繞名稱搶佔的問題近來也已達到難以為繼的程度，儘管[命名空間](https://github.com/rust-lang/rfcs/pull/3243)可能有助於解決部分問題，但屆時我們仍然需要針對命名空間名稱搶佔制定相應政策。

本 RFC 的主要動機是為 crates.io 團隊提供一套固定的規則，以判斷某個專案是否以合理的方式使用 crates.io，或者是否應向使用者發出警告並可能移除該專案。這在很大程度上是將團隊現有做法明文化，但在名稱搶佔方面會更加嚴格。

## Proposal
[guide-level-explanation]: #guide-level-explanation

以下是 crates.io 擬議的新「使用條款」政策，將取代 <https://crates.io/policies> 與 <https://crates.io/data-access>。

-------------------------------------------------------------------------------

## Terms of Use

**簡短版本：** _crates.io 是 Rust 生態系的重要資源，承載著來自各個不同使用者群體的各類套件。唯有當我們的使用者能夠以誠信的方式共同作為社群的一部分協作，這個資源才能真正發揮效用。在使用 crates.io 時，您必須遵守我們的可接受使用政策，其中包含對 crates.io 上涉及使用者安全、智慧財產權、隱私、真實性及其他方面的內容與行為的若干限制。簡而言之，請善待彼此！_

我們不允許 crates.io 上出現以下內容或活動：

- 違反 Rust 專案[行為準則](https://www.rust-lang.org/policies/code-of-conduct)
- 非法或宣揚非法活動，在 Rust 基金會官方運營的國家中引發法律責任
- 誹謗性、中傷性或欺詐性內容
- 構成網路釣魚或試圖網路釣魚
- 侵犯任何一方的任何專有權利，包括專利、商標、商業機密、著作權、公開權或其他權利
- 非法分享未經授權的產品授權金鑰、用於產生未經授權產品授權金鑰的軟體，或用於繞過產品授權金鑰檢查的軟體，包括在試用期後延伸免費授權
- 包含惡意程式碼，例如電腦病毒、電腦蠕蟲、rootkit、後門程式或間諜軟體，包括以研究目的提交的內容（明確設計並記錄為協助安全研究的工具是可以接受的，但使用 crates.io 登錄庫作為部署或傳遞媒介的漏洞利用程式和惡意軟體則不被允許）
- 使用混淆技術來隱藏或遮蔽功能
- 歧視、騷擾或虐待個人或群體
- 威脅或煽動對任何個人或群體的暴力，尤其是基於其身份
- 將 crates.io 作為在其他平台傳播濫用行為的平台
- 侵犯任何第三方的隱私，例如未經同意發布他人的個人資訊
- 無故描繪或美化暴力，包括暴力圖像
- 包含性猥褻內容或涉及性剝削或性虐待，包括對未成年人的（請參閱下文「性猥褻內容」章節）
- 偏離主題，或以顯著或反覆干擾其他使用者體驗的方式與平台功能互動
- 僅為長期保留名稱（通常稱為「名稱搶佔」）而存在，在對應的儲存庫中沒有任何實質功能、目的或重要的開發活動
- 涉及以金錢或其他報酬買賣或交易 crates.io 上的套件名稱或任何其他名稱
- 冒充任何個人或實體，包括透過與 crates.io 的虛假關聯，或透過欺詐性地虛報您的身份或網站目的
- 涉及不真實的互動，例如假帳號和自動化的不真實活動
- 使用我們的伺服器進行任何形式的過度自動化批量活動，透過自動化手段對我們的伺服器造成不當負擔，或透過我們的伺服器轉發任何形式的未經請求的廣告或招攬，例如快速致富計劃
- 使用我們的伺服器進行其他自動化過度批量活動或協調性不真實活動，例如
    - 垃圾郵件
    - 加密貨幣挖礦
- 與 cargo 建置工具不相容（例如，「套件」不能只是直接上傳到登錄庫的 PNG 或 JPEG 圖片、影片檔案或文字文件）
- 濫用套件索引於非預期用途

您有責任以符合所有適用法律、法規及我們所有政策的方式使用 crates.io。這些政策可能會不時更新。我們將以保護整體使用者為優先原則來解釋我們的政策並解決爭議。crates.io 團隊保留對每個情況逐案評估的可能性。

對於 DMCA 違規、商標及著作權侵害等問題，crates.io 團隊將尊重 [Rust 基金會](https://rustfoundation.org/) 作為提供 crates.io 服務的官方法律實體所做出的法律決定。


### Package Ownership

crates.io 對 crate 名稱採用先到先得的政策。發布套件後，發布者將成為 crates.io 上該套件的所有者。

如果您想接管一個套件，我們要求您首先嘗試直接聯繫目前的所有者。如果目前的所有者同意，他們可以將您新增為 crate 的所有者，之後您可以在必要時移除他們。如果目前的所有者無法聯繫或未發布任何聯絡資訊，crates.io 團隊可能會介入協助調解所有權轉移的流程。

為了盡可能保持登錄庫的不可變性，所有者無法刪除 crate。如果您想將您的 crate 標記為開放轉移所有權給他人，您可以發布新版本，並在 README 或描述中加入訊息，向 crates.io 支援團隊表明您同意將 crate 轉移給第一位提出要求的人：

> I consent to the transfer of this crate to the first person who asks
> help@crates.io for it.

crates.io 團隊可能會從登錄庫中刪除不符合本文件政策的 crate。在較大規模的搶佔攻擊案例中，這可能會在未事先通知作者的情況下發生，但在大多數情況下，團隊會先給作者機會說明 crate 的用途。


### Data Access

如果您需要存取 crates.io 資料庫的大量子集，我們建議您首先查看 **crates.io [index repository](https://github.com/rust-lang/crates.io-index)**。此儲存庫會在發布新版本時即時更新，包含 cargo 執行依賴關係解析演算法所需的所有資訊。

如果索引資料集不足以滿足您的需求，我們也每 24 小時發布一次**資料庫轉儲**。這包含我們資料庫中大部分的資料，但不含敏感的私人資訊。最新的資料庫轉儲可在 <https://static.crates.io/db-dump.tar.gz> 取得，使用內容的相關資訊包含在 tarball 中。請注意，雖然我們致力於保持資料結構的相對穩定，但我們無法對確切的資料庫表格佈局提供任何穩定性保證。

如果索引儲存庫和資料庫轉儲仍不足以滿足需求，您也可以直接使用 crates.io API，但 crates.io 有權封鎖任何過度使用。我們要求 crates.io API 的使用者將請求頻率限制在每秒最多 1 次。

我們也要求所有 API 使用者提供 user-agent 標頭，使我們能夠唯一識別您的應用程式。這讓我們能更準確地監控您的應用程式對我們服務可能造成的影響。提供僅能識別您的 HTTP 客戶端函式庫（例如 `reqwest/0.9.1`）的 user agent 會增加我們封鎖您流量的可能性。

建議在您的 user-agent 標頭中包含聯絡資訊：

- 不好：`User-Agent: reqwest/0.9.1`
- 較好：`User-Agent: my_bot`
- 最好：`User-Agent: my_bot (my_bot.com/info)` 或 `User-Agent: my_bot (help@my_bot.com)`

這讓我們在希望您更改應用程式行為時，能夠直接聯繫您，而無需封鎖您的流量。

我們保留封鎖任何我們認定違反本政策或對我們服務完整性造成影響的客戶端流量的權利。


### Security

安全性是 Rust 的核心原則之一，為此，我們希望確保 cargo 和 crates.io 具有安全的實作。若要了解更多關於揭露這些工具的安全漏洞的資訊，請參閱 [Rust 安全政策](https://www.rust-lang.org/policies/security)以獲取更多詳情。

請注意，本政策僅適用於 crates.io 和 cargo 等官方 Rust 專案，不適用於個別 crate。crates.io 團隊和安全回應工作群組不負責向特定 crate 揭露漏洞；如果發現任何問題，您應向個別 crate 所有者及其具體政策尋求指引。

感謝您花時間負責任地揭露您發現的任何問題。


### Sexually Obscene Content

我們不容忍與對他人的性剝削或性虐待相關的內容，包括涉及未成年人的情況。我們不允許除了引發色情或震驚反應外幾乎沒有其他目的的性主題或暗示性內容，尤其是當這類內容因其在個人資料或其他社交場合中的位置而被放大時。

這包括：

- 色情內容
- 未經同意的親密圖像
- 性行為的圖像描繪，包括照片、影片、動畫、繪畫、電腦生成圖像或文字內容

我們認識到並非所有與性相關的裸體或內容都是猥褻的。我們可能允許藝術、教育、歷史或新聞背景下的視覺和/或文字描繪，或與受害者倡導相關的內容。在某些情況下，免責聲明可以幫助說明專案的背景。


### Violations and Enforcement

crates.io 保留對違反這些政策的行為採取行動的完全裁量權，包括帳號暫停、帳號終止或移除內容。

然而，我們不會主動監控網站是否存在此類違規行為，而是依靠社群將其引起我們的注意。

雖然 Rust 社群中個人之間的大多數互動都符合我們的政策，但違規情況有時確實會發生。當違規發生時，crates.io 團隊可能需要採取執法行動以解決違規問題。在所有情況下，內容和帳號刪除均為永久性的，且沒有任何依據可以撤銷 crates.io 團隊採取的這些審核行動。但帳號暫停可由團隊自行決定解除，例如在某人的帳號遭到入侵的情況下。


### Credits & License

本政策部分基於 [PyPI 的可接受使用政策](https://github.com/pypi/warehouse/blob/3c404ada9fed7a03bbf7c3c74e86c383f705d96a/policies/acceptable-use-policy.md)，並在其原始形式上進行了修改。

依據 [Creative Commons Attribution 4.0 International
license](https://creativecommons.org/licenses/by/4.0/) 授權。

-------------------------------------------------------------------------------

## Prior art
[prior-art]: #prior-art

如「Credits & License」所述，擬議政策的主要靈感來源是 Python Package Index (PyPI) 的[可接受使用政策](https://pypi.org/policy/acceptable-use-policy/)。而 PyPI 的政策又是基於 GitHub 的[可接受使用政策](https://docs.github.com/en/site-policy/acceptable-use-policies/)。這兩項政策均依據 [Creative Commons Attribution 4.0 International license](https://creativecommons.org/licenses/by/4.0/) 授權，因此我們可以自由地重用它們。

[PEP 541](https://peps.python.org/pep-0541/)（Python 增強提案）也被融入了上述文件，特別是其中的[無效專案](https://peps.python.org/pep-0541/#invalid-projects)章節。

第三個材料來源是 npm 的「[Open-Source Terms](https://docs.npmjs.com/policies/open-source-terms)」，從中引入了更多關於「可接受內容」的規則。

RubyGems、Maven Central、Packagist (PHP) 和 Nuget (C#) 也經過調查，但它們似乎沒有在容易找到的地方發布書面規則。


## Unresolved questions
[unresolved-questions]: #unresolved-questions

- 「名稱保留」條款的措辭是否足以阻止未來的名稱搶佔行為？
- 目前 crates.io 是否存在任何合法的使用方式，會突然被這些新規則所禁止？
- crates.io 政策是否應禁止在 crate 檔案中嵌入可執行的二進位檔案？

## Future possibilities
[future-possibilities]: #future-possibilities

- [PEP 541](https://peps.python.org/pep-0541/) 也定義了廢棄專案的規則，以及人們如何繼續對其進行維護。然而，對 crates.io 來說，引入類似的機制將是一個很大的偏離，需要一份專門的 RFC。儘管如此，如果 Rust 社群的大多數人偏好擁有這樣的規則集，仍然值得考慮。
