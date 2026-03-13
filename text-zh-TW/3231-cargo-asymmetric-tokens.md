> 本文為 [RFC 3231](https://rust-lang.github.io/rfcs/3231-cargo-asymmetric-tokens.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cargo_asymmetric_tokens`
- Start Date: 2022-02-02
- RFC PR: [rust-lang/rfcs#3231](https://github.com/rust-lang/rfcs/pull/3231)
- Cargo Issue: [rust-lang/cargo#10519](https://github.com/rust-lang/cargo/issues/10519)

## 摘要
[summary]: #summary

新增 Cargo 支援，讓使用者在不透過網路傳送機密的情況下向套件倉儲進行身份驗證。

## 動機
[motivation]: #motivation

本文件中將大量使用「令牌」（token）一詞。為求清晰，在此 RFC 之前既有運作方式所建立的令牌將被稱為「秘密令牌」，而本 RFC 所描述方案中建立的令牌則稱為「非對稱令牌」。另一方面，「硬體令牌」是指儲存金鑰對並提供 API 與其互動，且不提供任何方式取得原始私鑰的實體裝置。

當 Cargo 向套件倉儲進行身份驗證時，會傳遞一個令牌。這個秘密令牌既透過網路傳輸，又足以完成身份驗證。持久性共享機密充滿了出錯的機會。以下是一些例子：

- 使用者可能會無意間分享包含令牌的檔案。這在儲存於 `.cargo/config` 時不幸地相當常見，這也是為何現在預設改為儲存在 `credentials.toml` 中。
- 包含令牌的檔案可能在靜態儲存時被讀取。檔案權限用於保護它，但只能達到一定程度。如果使用了[憑證程序（Credential processes）](https://github.com/rust-lang/rfcs/blob/161ce8a26e70226a88e0d4d43c7914a714050330/text/2730-cargo-token-from-process.md)，可以做得更好。
- 如果令牌曾被記錄在日誌中且日誌是公開的，那麼令牌就是公開的。在 CI 環境中，這很容易意外發生。Cargo 現在會在自己的日誌中遮蔽令牌，但如果網路流量被記錄，仍然存在問題。
- 如果使用者將自訂套件倉儲設定為使用 `http` 而非 `https`，那麼網路上的任何人都可以看到令牌的傳輸。
- 如果使用者錯誤地將令牌傳送到錯誤的套件倉儲（打字錯誤、同形字攻擊或複製貼上錯誤），那麼接收方就擁有了該令牌。
- 如果套件倉儲未能充分保護其令牌副本，資料庫洩露可能會洩漏所有使用者的令牌。（[參見：crates.io 安全公告](https://blog.rust-lang.org/2020/07/14/crates-io-security-advisory.html)）
- 如果您有一個不在此列表上的奇特問題，那麼這裡可能不是討論它的合適場合。（[安全通報政策](https://www.rust-lang.org/policies/security)）

從根本上說，這些問題之所以存在，是因為一旦攻擊者看到了秘密令牌，他們就擁有了代表該使用者行事所需的一切。攻擊者使用秘密令牌就足以呼叫 publish 或 yank。即使攻擊者看到的請求只是一個簡單的讀取操作（假設 ["Cargo alternative registry auth #3139"](https://github.com/rust-lang/rfcs/blob/f3aecb96eeb95542d81d6dc6b0a22c1245383604/text/0000-cargo-alternative-registry-auth.md) 被接受），一旦攻擊者擁有令牌，一切就結束了。

使用非對稱密碼學時，重要的機密（私鑰）永遠不會離開使用者的電腦。透過憑證提供程序，機密材料甚至可以保存在硬體令牌上。此外，非對稱令牌只能用於預期的操作，且只能在短暫的時間窗口內使用。重放攻擊的機會更小，且可由套件倉儲根據其威脅模型進行收緊。（詳細比較非對稱令牌如何解決各個問題，請參閱[附錄：威脅模型](#threat-model)。）非對稱令牌過期後，透過網路傳送的資料可以公開，而不會危及私密材料。套件倉儲可以保留或發布非對稱令牌的稽核日誌，而不必擔心它們被重複使用，以便安全稽核員查找異常或不尋常的行為。

不同的套件倉儲針對不同的使用者群體，有不同的使用案例。因此，它們需要有不同的行為。所以，套件倉儲有許多決策需要做，而本 RFC 對此沒有意見。一些例子：

- 信任啟動（Bootstrapping trust）：套件倉儲如何決定信任新使用者？
- 金鑰產生：金鑰對在哪裡以及如何生成？
- 金鑰輪換：現有使用者多久需要建立新的金鑰對？
- 撤銷：套件倉儲如何決定停止信任現有的金鑰對？

為了讓 crates.io 支援非對稱令牌，這些問題都需要為 crates.io 解答。crates.io 是否以及如何實作與這些新令牌的相容性，將留待後續討論/RFC。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

需要身份驗證的私有套件倉儲使用非對稱密碼學作為 Cargo 登入的更安全方式。每個套件倉儲的運作方式略有不同，但最常見的工作流程是：

1. 產生金鑰對。（對於許多套件倉儲，您可以使用 cargo 指令 `cargo login --registry=name --generate-keypair` 產生金鑰對，它會列印出供下一步使用的公鑰。）
2. 登入套件倉儲的網站。
3. 前往「登記金鑰對」頁面，上傳您的公鑰，並取得該金鑰對的使用者 ID。

大多數套件倉儲不需要，但有些套件倉儲需要額外的步驟：

4. 如果套件倉儲提供了 `key-subject`，則在命令列執行 `cargo login --registry=name --key-subject="提供的資料"`

有一些憑證程序可用於使用儲存在硬體令牌上的金鑰對。查看 crates.io，看看是否有適合您硬體的憑證程序。每個程序略有不同，但一般工作流程是：

1. `cargo install credential-process-for-your-hardware-token`
2. 執行 `cargo credential-process-for-your-hardware-token setup registryURL` 以取得您的公鑰。
3. 編輯 `credentials.toml`，按照 `credential-process-for-your-hardware-token` 文件的描述添加 `credential-process` 欄位。（憑證程序指令可能會幫您完成此操作。）
4. 登入套件倉儲的網站。
5. 前往「登記金鑰對」頁面，上傳您的公鑰。

某些套件倉儲優先考慮使用者體驗而非最嚴格的安全性。它們可以透過在瀏覽器中提供金鑰產生來簡化流程。如果您的套件倉儲以這種方式運作，工作流程將是：

1. 登入套件倉儲的網站。
2. 前往「產生金鑰對」頁面，複製它為您產生的指令。當您離開頁面時，它會消失，伺服器不會保留私鑰的副本！
3. 在命令列執行它。它看起來像 `cargo login --registry=name --private-key`，會提示您輸入金鑰值。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 設定和儲存登入資訊

在 [`config.toml`](https://doc.rust-lang.org/cargo/reference/config.html) 和 `credentials.toml` 檔案中有一個名為 `private-key` 的欄位，它是以 [`PASERK` 的 secret 子集](https://github.com/paseto-standard/paserk/blob/master/types/secret.md)格式化的私鑰，用於簽署非對稱令牌。

可以使用 `cargo login --generate-keypair` 產生金鑰對，這將會：
- 以目前建議的方式產生公私金鑰對。
- 將私鑰儲存在 `credentials.toml` 中。
- 以 [PASERK public](https://github.com/paseto-standard/paserk/blob/master/types/public.md) 格式列印公鑰。

建議將 `private-key` 儲存在 `credentials.toml` 中。它也支援儲存在 `config.toml` 中，主要是為了可以使用相關的環境變數進行設定，這是在 CI 環境中提供它的建議方式。這種設定與我們為 `token` 欄位設定秘密令牌的方式相同。

還有一個可選欄位 `private-key-subject`，它是套件倉儲選擇的字串。此字串將作為非對稱令牌的一部分包含在內，且不應為機密。它適用於罕見的使用案例，例如「中央 CA 伺服器授權此操作的密碼學證明」。Cargo 要求它是非空白的可列印 ASCII 字元。需要非 ASCII 資料的套件倉儲應使用 base64 編碼。

兩個欄位都可以使用 `cargo login --registry=name --private-key --private-key-subject="subject"` 設定，這將提示您輸入金鑰值。

一個套件倉儲最多只能設定 `private-key`、`token` 或 `credential-process` 其中一個。

### 身份驗證過程

#### Cargo 如何產生非對稱令牌

在向套件倉儲進行身份驗證時，Cargo 將以 [v3.public 格式](https://github.com/paseto-standard/paseto-spec/blob/master/docs/01-Protocol-Versions/Version3.md)產生一個 PASETO。此格式使用 P-384 和 384 位元的 ECDSA 私鑰，與儲存在當代硬體令牌中的金鑰相容。產生的 PASETO 將包含特定的「宣告」（claims，即 PASETO JSON 酬載中的鍵值對）。

所有 PASETO 都會包含 `iat`，即 ISO 8601 格式的當前時間。Cargo 將視情況包含以下內容：
- `sub` 一個可選的非機密字串，由套件倉儲選擇，預期在每個請求中都會被宣告。其值將是 `config.toml` 檔案中的 `private-key-subject`。
- `mutation` 如果存在，表示此請求是一個變更操作（或者如果不存在則為唯讀操作），必須是字串 `publish`、`yank` 或 `unyank` 之一。
  - `name` 與此請求相關的 crate 名稱。
  - `vers` 與此請求相關的 crate 版本字串。
  - `cksum` crate 內容的 SHA256 雜湊值，以 64 個小寫十六進位數字的字串表示，僅在 `mutation` 等於 `publish` 時才需存在。
- `challenge` 本次會話中從此伺服器的 401/403 回應收到的挑戰字串。發出挑戰的套件倉儲必須追蹤已發出/使用的挑戰，且在相同有效期內絕不接受同一個挑戰超過一次（避免追蹤每個曾經發出的挑戰）。

「頁腳」（footer，它是簽名的一部分）將是 UTF-8 的 JSON 字串，並包含：
- `url` Cargo 取得 config.json 檔案的 RFC 3986 合規 URL，
  - 如果這是使用 HTTP 索引的套件倉儲，則這是所有索引查詢所相對的基礎 URL。
  - 如果這是使用 GIT 索引的套件倉儲，則是 Cargo 用於複製索引的 URL。
- `kid` 用於簽署請求的私鑰識別碼，使用 [PASERK IDs](https://github.com/paseto-standard/paserk/blob/master/operations/ID.md) 標準。

PASETO 包含了已簽署的訊息，因此伺服器不必從請求中重建確切的字串來驗證簽名。伺服器需要檢查簽名對 PASETO 中的字串是否有效，以及該字串的內容是否與請求相符。如果某個宣告對於該請求應當存在但在 PASETO 中缺失，則必須拒絕該請求。

#### 套件倉儲伺服器如何驗證非對稱令牌

套件倉儲伺服器將驗證 PASETO，並檢查頁腳和宣告：

- PASETO 為 v3.public 格式。
- PASETO 使用根據 `key ID` 查找到的公鑰進行驗證。
- URL 與套件倉儲基礎 URL 相符（確保發送到一個套件倉儲的 PASETO 不能用於向另一個套件倉儲進行身份驗證，並防止打字錯誤/同形字攻擊）。
- PASETO 仍在其有效時間段內（限制重放攻擊）。建議設定 15 分鐘的限制，但套件倉儲可以使用更短的時間來進一步降低可重放性。或者使用更長的時間以更好地適應時鐘偏差。
- 如果宣告 `v` 已設定，則其值應為 `1`。（這為較新 RFC 中的重大變更提供了前向相容性。）
- 如果伺服器發出了挑戰，該挑戰尚未被回應。發出挑戰的套件倉儲必須追蹤已發出/使用的挑戰，且在相同有效期內絕不接受同一個挑戰超過一次（避免追蹤每個曾經發出的挑戰）。
- 如果操作是變更操作：
  - 操作與 `mutation` 欄位相符，且為 `publish`、`yank` 或 `unyank` 之一。
  - 套件和版本與請求相符。
  - 如果變更操作是 `publish`，則該版本尚未發布，且雜湊值與請求相符。
- 如果操作是讀取操作，則 `mutation` 欄位未設定。

請參閱[附錄：令牌範例](#token-examples)以了解構建一些令牌的詳細說明。

建議使用挑戰來防止某些重放攻擊。例如，如果我不小心對某個版本執行了 `unyank`，然後意識到錯誤並再次執行了 `yank`，持有流量副本的攻擊者可以重放 `unyank` 請求，撤銷我的 `yank`。這種重放攻擊應通過使用套件倉儲在使用後必須使其失效的一次性挑戰來防止。

### 憑證程序

[RFC 2730](https://github.com/rust-lang/rfcs/pull/2730) 中定義的憑證程序（Credential Processes）是 Cargo 可以呼叫的外部程式，用於更改機密的儲存位置和方式。該 RFC 定義了放在 `credential-process` 欄位中的「特殊字串」，用於描述程序從 Cargo 中需要哪些資料。本 RFC 新增了 `{claims}`。如果使用，Cargo 將用應包含在產生令牌中的 JSON 編碼鍵值對集合替換它。Cargo 將檢查此類程序的輸出是否看起來像 Cargo 會產生的有效 PASETO v3.public 令牌，以及 PASETO 令牌是否包含 Cargo 提供的所有宣告。憑證程序可以添加額外的宣告（例如 2fa、TOTP），只要它們嵌套在 `custom` 中。

一些可能對使用者開發有用的憑證程序包括：
- 在作業系統特定的安全飛地（secure enclaves）中儲存金鑰的功能。
- 使用嵌入在常見硬體令牌中的金鑰的功能。
- 讀取其他工具（GPG、SSH、PKCS#12 等）所使用格式之金鑰的功能。

### 穩定性注意事項

這只是提醒您檢查是否有較新的 RFC 需要棄用、移除或取代本 RFC 的部分內容。RFC 始終可以被新的 RFC 調整。一般來說，Rust 社群非常重視向後相容性，因此如果某個 RFC 說您可以做某件事，未來的 RFC 不太可能說您不能做那件事。但這種情況確實發生過，RFC 已被後續 RFC 修訂或更改。本 RFC 的內容充滿了具有安全影響的細節。在人類事務的進程中，需要對其進行更改並不罕見。希望這些更改可以通過放寬限制或支援新格式來實現。但是，由於涉及安全性，Rust 社群可能比我們的慣例更願意打破向後相容性。

## 缺點
[drawbacks]: #drawbacks

這讓 Cargo 涉入套件倉儲所使用的密碼學標準，給我們帶來了很多複雜性。現在 Rust 團隊需要參與關於替代套件倉儲選擇使用哪些密碼學標準的討論。

此外，本 RFC 試圖同時開始解決幾個問題。可能隨著時間的推移，我們會發現這些問題需要分別解決。如果我們最終為程式碼簽署和授權各自建立了獨立的系統，那麼一種更簡單直接的身份驗證方法可能是更好的選擇。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

繼續使用現有的秘密令牌。希望提供這類功能的私有套件倉儲可以為其確切需求建立客製化系統。例如，只產生短期令牌，讓使用者每天登入。實際上，我懷疑許多套件倉儲不會這樣做，導致生態系統中大多數套件倉儲使用不太安全的身份驗證，為使用者帶來更多風險。某些安全屬性（例如不支援在另一個套件倉儲使用來自某個套件倉儲的令牌）在所有套件倉儲都支援時效果更好。

我們可以使用 PASETO `v4.public` 而不是 `v3.public`。`v4` 標準使用基於 Ed25519 的更現代密碼學。遺憾的是，大多數現有的硬體令牌不支援 Ed25519。通過使用基於 P-384 的 `v3.public`，我們允許 `credential-process` 將金鑰保存在硬體上。

我們可以使用 [Amazon 的 SigV4](https://docs.aws.amazon.com/general/latest/gr/signature-version-4.html)。在 SigV4 中，客戶端從請求（URL、標頭和主體）構建一個字串。客戶端簽署該字串。它只發送簽名作為請求的身份驗證。重要的是，客戶端不發送構建的字串。伺服器查看收到的請求並構建字串的新副本。然後它檢查收到的簽名對於它構建的字串是否有效。這種方案意味著無論簽署了多少內容，身份驗證欄位保持相同大小。此外，請求中發送的任何大型資料都不會在身份驗證標頭中重複。最重要的是，伺服器不可能出現忘記檢查令牌中某些欄位與它所附請求不匹配的 bug！遺憾的是，這種方案比看起來要複雜得多。「構建一個字串」中隱藏了很多複雜性。SigV4 並沒有讓我們免於必須精確指定每個請求的哪些欄位是重要的。此外，HTTP 標頭和 URL 可能由網路上的不同中間節點以不同方式規範化。在呼叫 Amazon 服務時，Amazon 提供了客戶端函式庫，承擔了確保欄位在客戶端和伺服器上以相同方式規範化的繁重工作，當且僅當請求是針對相同資源時。這種複雜性的很大一部分已在 [HTTP Message Signatures](https://www.ietf.org/archive/id/draft-ietf-httpbis-message-signatures-08.html) 草案規範中被標準化和泛化。遺憾的是，該規範的實作目前還不廣泛可用。

變更操作包括已簽署的證明，表明非對稱令牌旨在用於該套件、版本和雜湊值。為什麼不對讀取操作做同樣的事情？當從基於 HTTP 的索引讀取時，我們可能需要快速連續請求許多檔案，而無法提前列舉它們。當使用憑證程序與需要每次簽署操作都需要人工互動的硬體令牌通訊時，我們不希望要求數百次互動。

使用 [Biscuit](https://www.biscuitsec.org/) 代替 PASETO。Biscuit 是一種格式，它在令牌所具有的其他屬性之上添加了委派和基於邏輯的策略引擎，用於細化和細粒度的使用控制。Biscuit 邏輯語言提供了一個集中的地方來進行授權。作為令牌格式的一部分，例如，可以建立只能在特定日期發布一個 crate 的令牌（適合 CI/CD 使用案例），或只能 yank 特定 crate 的令牌（適合給安全掃描器使用）。一旦採用了 biscuit 作為令牌格式，[crates.io 令牌作用域 RFC](https://github.com/rust-lang/rfcs/pull/2947) 就很容易實作了。具有有限作用域的令牌授權絕對是更廣泛使用的套件倉儲應該支援的。如果我們使用 Biscuit，任何人能要求的所有控制都只是系統的一部分。

然而：
- 在這裡引入它用於身份驗證意味著所有套件倉儲都需要使用 biscuit 語言進行授權。對於一些小型套件倉儲，這將比它們所需要的控制多得多。對於大型套件倉儲，它們將需要在現有的任何授權系統與其 biscuit 實作之間建立相容性。
- Biscuit 語言有一些相當複雜的原始操作，包括正規表達式。需要對所有與 Auth 相關的程式碼進行徹底正確性稽核的套件倉儲可能會發現這非常昂貴。
- 目前的 biscuit 規範（2.0）沒有豐富的身份驗證模型。如果您有一個被授權執行您嘗試執行之操作的令牌，那麼您必定是被允許執行該操作的人。這與本 RFC 動機部分所概述的現有秘密令牌系統有很多相同的限制。
- 不使用 biscuit 也仍然可以實現令牌的作用域。可以為每個授權角色建立一個使用者 ID，然後伺服器可以確保所使用的使用者 ID 被授權執行預期的操作。

## 先前技術
[prior-art]: #prior-art

NuGet 支援[作者簽署](https://github.com/NuGet/Home/wiki/Author-Package-Signing)，可用於確保發布只能由擁有私鑰的人完成。此系統允許僅透過查看下載的 crate 來驗證真實性。然而，為了參與，作者必須擁有來自「受信任根憑證機構」的「程式碼簽署憑證」，使參與門檻對大多數使用者而言過高，當然也過高以至於無法被視為社群規範。

Maven Central [要求](https://maven.apache.org/repository/guide-central-repository-upload.html#pgp-signature)所有上傳都必須[由 PGP 簽署](https://central.sonatype.org/publish/requirements/gpg/)，並且金鑰必須在公鑰伺服器上登記。遵循 UNIX 哲學，他們將實際的簽署行為留給獨立的 PGP 實作。要解釋如何將所有這些不同的部分正確連接在一起，需要大量文件。此外，GPG 簽名和用於上傳的 Maven Central 令牌代表同一身份並未得到任何保證。

npm 客戶端可以在命令列傳遞 `otp` 選項，作為 [2FA 的證明](https://docs.npmjs.com/configuring-two-factor-authentication#sending-a-one-time-password-from-the-command-line)。這為 npm 套件倉儲提供了本 RFC 的很多「在線傳輸」優勢，但事後不能由第三方用來驗證上傳的身份。

[TUF](https://theupdateframework.io/) 專門處理透過鏡像下載套件的客戶端如何確保它們來自未受損的套件倉儲副本。這不是本 RFC 所要解決的問題。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

如何積極地推動人們放棄秘密令牌？本 RFC 並未移除私有套件倉儲中現有的秘密令牌用於發布和 yank 的功能，也未建議 crates.io 使用非對稱令牌的時程。有一個 [RFC 允許在更多操作上進行身份驗證](https://github.com/rust-lang/rfcs/blob/f3aecb96eeb95542d81d6dc6b0a22c1245383604/text/0000-cargo-alternative-registry-auth.md)，預期是我們將要求對這個新功能使用非對稱令牌。這是一個我們必須在實作和穩定化過程中決定的問題。

`cargo login --generate-keypair` 應該使用什麼預設設定？隨著最佳實踐的變化，應該使用什麼流程來更改這些預設值？私鑰應該放在哪裡？

更一般地說，所有新 CLI 標誌的使用者體驗是否完全正確？預期這些在實作後使用時需要更改和調整。

## 未來可能性
[future-possibilities]: #future-possibilities

確定 crates.io 應如何以及何時支援這類令牌，留待後續討論/RFC。動機部分描述了一些需要解決的事情。

只有在 crates.io 不再使用秘密令牌之後，我們才應考慮在私有套件倉儲中移除對它們的支援（以及 cargo 中支援它的程式碼）。

之後，關於哪些令牌被用於在 crates.io 上發布以及為什麼該令牌被信任的稽核日誌，可能會是識別被入侵帳戶的豐富資料來源。同時使端對端簽名驗證成為可能：我下載的 crate 檔案與索引中的 `cksum` 相符；索引與稽核日誌中的 `cksum` 相符；稽核日誌中使用的公鑰是我所預期的那個。

這個方案可以被擴充以允許使用多種簽署技術。我們需要添加一種方式讓套件倉儲表達它將接受哪些格式。我們需要添加程式碼讓 cargo 檢查憑證提供者是否遵循了其中一種接受的格式。我們需要添加程式碼讓 cargo 產生額外的格式。但這些都不是不可能的，所以在需要演算法靈活性時，有一條清晰的前進道路。

## 附錄

### 威脅模型
[threat-model]: #threat-model

如果一個套件倉儲被設定為僅使用新的非對稱令牌，它會如何處理動機部分中的問題？

> 使用者可能會無意間分享包含令牌的檔案。這在儲存於 `.cargo/config` 時不幸地相當常見，這也是為何現在預設改為儲存在 `credentials.toml` 中。

`credentials.toml` 的名稱表明它不應被分享。遺憾的是，本 RFC 在這方面沒有改善。

> 包含令牌的檔案可能在靜態儲存時被讀取。檔案權限用於保護它，但只能達到一定程度。如果使用了[憑證程序](https://github.com/rust-lang/rfcs/blob/161ce8a26e70226a88e0d4d43c7914a714050330/text/2730-cargo-token-from-process.md)，可以做得更好。

比起能保護任意秘密令牌，可以保護私鑰的安全硬體裝置類型要多得多。硬體裝置可以儲存私鑰並僅使用該金鑰執行操作，而不使金鑰本身可取得。

> 如果令牌曾被記錄在日誌中且日誌是公開的，那麼令牌就是公開的。在 CI 環境中，這很容易意外發生。Cargo 現在會在自己的日誌中遮蔽令牌，但如果網路流量被記錄，仍然存在問題。

某人仍然有可能記錄私鑰。然而，已簽署的非對稱令牌並不是機密。因此所有其他內容（例如網路流量）都可以安全地記錄。

> 如果使用者將自訂套件倉儲設定為使用 `http` 而非 `https`，那麼網路上的任何人都可以看到令牌的傳輸。

透過網路共享的內容並不是機密。重放攻擊的機會受到顯著限制。如果操作是變更操作，則令牌只能用於預期的操作。如果是讀取操作，如果請求返回有意義的結果，那麼攻擊者已經可以在不重用令牌的情況下看到它。但是，由於令牌包含 URL，它不能用於 `https` 位址。

> 如果使用者錯誤地將令牌傳送到錯誤的套件倉儲（打字錯誤、同形字攻擊或複製貼上錯誤），那麼接收方就擁有了該令牌。

非對稱令牌包含 URL，因此簽名只對該 URL 有效，令牌對真實的套件倉儲無效。

> 如果套件倉儲未能充分保護其令牌副本，資料庫洩露可能會洩漏所有使用者的令牌。（[參見：crates.io 安全公告](https://blog.rust-lang.org/2020/07/14/crates-io-security-advisory.html)）

套件倉儲根本沒有理由查看私鑰。即使套件倉儲想為其使用者產生金鑰，也不需要儲存私鑰。公鑰的洩露不是安全風險，因為它們不能用於簽署新的非對稱令牌。

公平地說，基於秘密令牌的套件倉儲也沒有理由以可恢復的格式儲存它們。套件倉儲可以改為儲存秘密令牌的雜湊值，在不給使用者帶來不便的情況下避免這個問題。由於秘密令牌本身已經是隨機的，您可以避免許多儲存密碼的複雜性。

以明文儲存秘密令牌只是實踐中的問題，而非理論上的問題。然而，連結是 crates.io 在這方面出錯的例子。我只能假設，如果我們已經看到一個套件倉儲犯了這個錯誤，那麼還有其他的，而且未來還會有更多。

> 從根本上說，這些問題之所以存在，是因為一旦攻擊者看到了秘密令牌，他們就擁有了代表該使用者行事所需的一切。

沒有私鑰，非對稱令牌只能用於預期的套件倉儲、預期的操作，且只能在有限的時間內使用。這降低了洩露的風險。

### 令牌範例
[token-examples]: #token-examples

#### 簡單讀取操作

例如：如果 Cargo 需要為簡單的讀取操作構建非對稱令牌，它將收集一些基本資訊：
- 私鑰（[`PASERK` secret 格式](https://github.com/paseto-standard/paserk/blob/master/types/secret.md)）：`"k3.secret.fNYVuMvBgOlljt9TDohnaYLblghqaHoQquVZwgR6X12cBFHZLFsaU3q7X3k1Zn36"`
- 當前時間：`"2022-02-28T18:33:24+00:00"`
- 索引根目錄的 URL：`"https://registry.com/crate-index"`

然後它將推導出：
- 私鑰的公鑰（[`PASERK` public 格式](https://github.com/paseto-standard/paserk/blob/master/types/public.md)）：`"k3.public.AmDwjlyf8jAV3gm5Z7Kz9xAOcsKslt_Vwp5v-emjFzBHLCtcANzTaVEghTNEMj9PkQ"`
- 公鑰的 [`PASERK ID`](https://github.com/paseto-standard/paserk/blob/master/operations/ID.md)：`"k3.pid.QB3WNBP-5j-0XQV2MOuvuOcLlJ8uz-pmqtIZus1x3YTu"`

然後它將以 [v3.public 格式](https://github.com/paseto-standard/paseto-spec/blob/master/docs/01-Protocol-Versions/Version3.md)構建一個 PASETO。在此情況下：
```
v3.public.eyJpYXQiOiAiMjAyMi0wMi0yOFQxODozMzoyNCswMDowMCJ99q655qLlH5HYwCh86OGvPvY26X0rrd7Ibci3fmHz6MgAKK3RugUQ1rvNRjBEJZvfWqqq2WxEOrjMujkuk8jpmJ2B_i3BTIzYYZZRhjZeWAi0erCNqmtFZMeC3_2oqSka.eyJ1cmwiOiAiaHR0cHM6Ly9yZWdpc3RyeS5jb20vY3JhdGUtaW5kZXgiLCAia2lkIjogImszLnBpZC5RQjNXTkJQLTVqLTBYUVYyTU91dnVPY0xsSjh1ei1wbXF0SVp1czF4M1lUdSJ9
```

伺服器將驗證這看起來像是格式正確的 `v3.public` PASETO。它將解碼頁腳並得到：
```
{"url": "https://registry.com/crate-index", "kid": "k3.pid.QB3WNBP-5j-0XQV2MOuvuOcLlJ8uz-pmqtIZus1x3YTu"}
```
它將檢查：
- `url` 是否為該請求所針對之套件倉儲的索引。
- `kid` 是否為其記錄中的某個公鑰。
- PASETO 簽名是否可以使用與 `kid` 相關的公鑰進行驗證。

然後它可以解碼酬載並得到：
```
{"iat": "2022-02-28T18:33:24+00:00"}
```
它將檢查 `iat` 是否在伺服器選擇的有效時間段內。由於沒有 mutation 宣告，它將檢查該請求是否為讀取操作。（一個讀取令牌可以用於多個請求。請參閱[理由與替代方案](#rationale-and-alternatives)了解原因。）此時伺服器已驗證了 PASETO，接下來應確定與此公鑰關聯的使用者是否應被允許讀取此物件。

#### 複雜發布操作

例如：如果 Cargo 需要為複雜的發布操作構建非對稱令牌，它將收集一些基本資訊：
- 私鑰（[`PASERK` secret 格式](https://github.com/paseto-standard/paserk/blob/master/types/secret.md)）：`"k3.secret.fNYVuMvBgOlljt9TDohnaYLblghqaHoQquVZwgR6X12cBFHZLFsaU3q7X3k1Zn36"`
- 該金鑰的 `private-key-subject`：`"private-key-subject"`
- 當前時間：`"2022-02-28T18:33:24+00:00"`
- 索引根目錄的 URL：`"https://registry-challenge-subject.com/crate-index"`
- 從本次會話最近的 401/403 收到的挑戰：`"challenge"`

由於這是一個發布操作，cargo 也將收集：
- crate 名稱：`"foo"`
- crate 版本：`"0.0.0"`
- `.crate` 檔案的雜湊值：`"f7dbb6acfeff1d490fba693a402456f76b344fea77a5e7cae43b5970c3332b8f"`

然後它將推導出：
- 私鑰的公鑰（[`PASERK` public 格式](https://github.com/paseto-standard/paserk/blob/master/types/public.md)）：`"k3.public.AmDwjlyf8jAV3gm5Z7Kz9xAOcsKslt_Vwp5v-emjFzBHLCtcANzTaVEghTNEMj9PkQ"`
- 公鑰的 [`PASERK ID`](https://github.com/paseto-standard/paserk/blob/master/operations/ID.md)：`"k3.pid.QB3WNBP-5j-0XQV2MOuvuOcLlJ8uz-pmqtIZus1x3YTu"`

然後它將以 [v3.public 格式](https://github.com/paseto-standard/paseto-spec/blob/master/docs/01-Protocol-Versions/Version3.md)構建一個 PASETO。在此情況下：
```
v3.public.eyJjaGFsbGVuZ2UiOiAiY2hhbGxlbmdlIiwgIm11dGF0aW9uIjogInB1Ymxpc2giLCAibmFtZSI6ICJmb28iLCAidmVycyI6ICIwLjAuMCIsICJja3N1bSI6ICJmN2RiYjZhY2ZlZmYxZDQ5MGZiYTY5M2E0MDI0NTZmNzZiMzQ0ZmVhNzdhNWU3Y2FlNDNiNTk3MGMzMzMyYjhmIiwgInN1YiI6ICJwcml2YXRlLWtleS1zdWJqZWN0IiwgImlhdCI6ICIyMDIyLTAyLTI4VDE4OjMzOjI0KzAwOjAwIn36ifmVYCSBYcjHVjQ_JD6R16dcWPEjHYVFOR7QRx3riOLiH7o-m236uNs2NEu-NzOCDZZbsVXvxhop-aUKRc9D-jphV5KFuC8y6mNLklfg1PpH37QeDsyzJDZy604gZ5c.eyJ1cmwiOiAiaHR0cHM6Ly9yZWdpc3RyeS1jaGFsbGVuZ2Utc3ViamVjdC5jb20vY3JhdGUtaW5kZXgiLCAia2lkIjogImszLnBpZC5RQjNXTkJQLTVqLTBYUVYyTU91dnVPY0xsSjh1ei1wbXF0SVp1czF4M1lUdSJ9
```

伺服器將驗證這看起來像是格式正確的 `v3.public` PASETO。它將解碼頁腳並得到：
```
{"url": "https://registry-challenge-subject.com/crate-index", "kid": "k3.pid.QB3WNBP-5j-0XQV2MOuvuOcLlJ8uz-pmqtIZus1x3YTu"}
```
它將檢查：
- `url` 是否為該請求所針對之套件倉儲的索引。

然後它可以解碼酬載並得到：
```
{"challenge": "challenge", "mutation": "publish", "name": "foo", "vers": "0.0.0", "cksum": "f7dbb6acfeff1d490fba693a402456f76b344fea77a5e7cae43b5970c3332b8f", "sub": "private-key-subject", "iat": "2022-02-28T18:33:24+00:00"}
```

它將檢查：
- `iat` 是否在伺服器選擇的有效時間段內。
- `sub` 和 `kid` 是否為其記錄中的某個公鑰。
- PASETO 簽名是否可以使用該公鑰進行驗證。
- `challenge` 是否由此伺服器發出且尚未被撤銷。

由於存在 mutation 宣告，它將檢查：
- 請求是否為 `publish`。
- 請求是否要發布名稱與 `name` 相同的 crate。
- 請求是否要發布版本與 `vers` 相同的 crate。
- 請求是否要發布雜湊值與 `cksum` 相同的 crate。

此時伺服器已驗證了 PASETO，接下來應確定與此公鑰關聯的使用者是否應被允許發布此物件。
