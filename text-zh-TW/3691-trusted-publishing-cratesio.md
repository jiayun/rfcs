> 本文為 [RFC 3691](https://rust-lang.github.io/rfcs/3691-trusted-publishing-cratesio.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

# CI 發布至 crates.io 的安全性改善

- Feature Name: crates-io-trusted-publishing
- Start Date: 2024-09-10
- RFC PR: [rust-lang/rfcs#3691](https://github.com/rust-lang/rfcs/pull/3691)

## 摘要
[summary]: #summary

本 RFC 提議在 crates.io 中加入對[「可信任發布」](https://blog.trailofbits.com/2023/05/23/trusted-publishing-a-new-benchmark-for-packaging-security/)的支援。透過 [OpenID Connect (OIDC) 協定](https://openid.net/connect/)授予短期存取權杖，用來驗證身份並授權對 crates.io API 的操作。

本文中「可信任發布」一詞，指的是從受信任的 CI/CD 系統（例如 GitHub Actions，簡稱 GHA）發布 crate，無需手動設定 API 權杖。取而代之，透過 OIDC 流程建立一個通常有效期不超過一小時的存取權杖，用來向 crates.io 進行身份驗證。

> [!IMPORTANT]
> 我們將首先為 GitHub Actions 實作可信任發布，因為它涵蓋最廣大的使用者群。
>
> 在完成 GitHub Actions 之後，我們將建立基礎，並能夠為其他 CI/CD 可信任發布者新增支援，包括 GitLab 和 [CircleCI](https://circleci.com/docs/openid-connect-tokens/)。


## 動機
[motivation]: #motivation

支援可信任發布是為了透過_降低憑證洩漏風險並簡化發布工作流程_[^1]，來強化 Rust crate 發布供應鏈的安全態勢。此實作將跟隨 [PyPI 的腳步](https://blog.pypi.org/posts/2023-04-20-introducing-trusted-publishers/)，並與 [OpenSSF 套件儲存庫安全原則](https://repos.openssf.org/principles-for-package-repository-security#authorization)保持一致。

目前，crates.io 僅支援使用者建立的 API 權杖，用於手動發布（即從開發者機器執行 `cargo publish`）或自動化發布（即透過 CI/CD 系統）。

這些權杖有一些安全性缺陷：

1. 它們可以沒有過期時間（截至 2024 年 9 月 12 日，預設為 90 天）。
2. 它們可以從任何來源不受限制地使用。
    - 例如，同一個權杖可以從 GitHub Actions 工作流程或個人工作站使用。
3. 在自動化工作流程中使用這些權杖時，必須事先由人工建立並複製——增加了意外洩漏的風險。
4. 手動設定的 API 權杖在遭到洩漏後需要手動撤銷。
    - 從洩漏到撤銷之間的時間差提供了更多濫用機會。
    - 這在事件回應期間引入了更多手動且容易出錯的步驟。
    - GitHub 的 Secret Scanning 確實透過[自動偵測並回報給 crates.io](https://github.blog/changelog/2023-01-19-the-crate-io-registry-is-now-a-github-secret-scanning-integrator/) 部分緩解了權杖洩漏問題，但並非完整的緩解措施。

我們推行可信任發布的目標是緩解和/或消除這些風險。

相比使用 crates.io 的傳統 API 權杖，[OIDC](https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect) 和 GitHub Actions 將允許 crate 作者：

1. 避免手動建立 API 權杖。
    - OIDC 流程會建立一個有效期有限的存取權杖。例如，存取權杖可能在建立後僅 15 分鐘內有效。
2. 利用 OIDC 對聲明（assertions）和宣告（claims）的支援，可以將存取限制在已授權的來源。
    - 宣告可以與特定的 GitHub 組織、儲存庫、工作流程和環境相關聯。
3. 不再建立 API 權杖，而是使用[可信任發布者設定](#trusted-publisher-configuration-cratesio)來授權來自特定組織、儲存庫、工作流程和環境的 GitHub Actions 工作流程。
    - 永遠不會建立或複製任何憑證


## 引導層級說明
[guide-level-explanation]: #guide-level-explanation

### 術語
[terminology]: #terminology

- **OpenID Connect**：[OpenID Connect](https://openid.net/developers/how-connect-works/)（或稱「OIDC」）是建立在 OAuth 2.0 之上的聯合身份驗證協定。OIDC 允許不相關的第三方對身份進行加密簽署的聲明並加以驗證。
- **OpenID Connect 提供者**：OpenID Connect 提供者（OIDC Provider 或 OIDC IdP）是一個第三方服務（例如 GitHub Actions），用於建立 ID 權杖來證明其管轄範圍內的身份。例如，GitHub Actions 是對應 GitHub Actions 工作流程的 ID 權杖的 OIDC 提供者。OIDC 提供者既建立 ID 權杖，也提供驗證它們所需的公鑰。
- **依賴方（RP）**：這是依賴 OIDC IdP 來驗證使用者或機器身份的資源。例如，crates.io 是依賴 GitHub Actions OIDC 提供者來驗證傳入的_機器_（即 GHA 工作流程執行）身份的_依賴方_。
- **可信任發布者**：可信任發布者是被信任可以在套件索引上為某個專案發布的_特定_身份。例如，如果 `github.com/example/repo/.github/workflows/release.yml` 被註冊為 `https://crates.io/crates/example` 的發布者，我們就說前者是後者的可信任發布者。
- **身份權杖**：通常稱為 _ID token_。ID 權杖是對身份（機器或人類）的加密簽署表示。在 OIDC 和可信任發布的背景下，ID 權杖被結構化為 JSON Web Token，代表 CI/CD 工作流程的身份，例如 `github.com/example/repo/.github/workflows/release.yml`。
- **存取權杖**：在 OIDC 的背景下，ID 權杖經過驗證後可以兌換為存取權杖。存取權杖的使用方式如同 API 權杖，實際上允許對 crates.io 執行 API 操作。這個兌換過程詳述如下。
- **JSON Web Key Sets (JWKS)**：OIDC 提供者提供的公鑰，_依賴方/資源伺服器_使用這些公鑰來驗證加密簽署的 ID 權杖的有效性。通常可在 OIDC 提供者的 `/.well-known/jwks` URI 路徑，或 `/.well-known/openid-configuration` 的 `jwks_url` 鍵中找到。
- **身份驗證（AuthN）**：指的是驗證某人或某物是否_確實_是他們所聲稱的那個人/物的過程。這個身份驗證過程可以透過許多不同方式進行，包括但不限於使用者名稱/密碼組合、共享密鑰，甚至是生物特徵辨識。
- **授權（AuthZ）**：指的是已驗證身份的使用者/機器_可以做什麼_。例如，他們被允許在 crates.io 上_發布_新的 crate 版本，但不被允許_撤回_現有的 crate 版本。

<details>
    <summary>（選讀）：OpenID Connect (OIDC) 概覽</summary>

### OpenID Connect (OIDC) 概覽
[overview-of-openid-connect]: #overview-of-openid-connect

我們將在此盡力提供 OIDC 的入門知識，以及足夠的背景資訊，協助您深入理解本 RFC。

如果您想了解更多關於 OIDC 的詳細資訊，以下是一些額外資源：

- [OpenID Connect 的運作方式](https://openid.net/developers/how-connect-works/)
- [OpenID Authentication 2.0 規範](https://openid.net/specs/openid-authentication-2_0.html)
- OAuth 2.0 RFC [6749](https://www.ietf.org/rfc/rfc6749.txt) 和 [6750](https://www.ietf.org/rfc/rfc6750.txt)
    - _OpenID 建立在 OAuth 2.0 之上_
- [使用 GitHub Actions 的 OIDC 實作](https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect)

典型的機器對機器 OIDC 流程將遵循以下步驟：

1. 客戶端機器向 OIDC IdP 進行身份驗證並請求 ID 權杖。
2. OIDC IdP 在驗證客戶端身份後，發出一個加密簽署的 ID 權杖，用於證明客戶端的身份。
3. 客戶端將 ID 權杖發送至_資源伺服器_（又稱_依賴方_）進行身份驗證並請求_存取權杖_。
4. 被設定為將身份驗證外包給 OIDC IdP 的_資源伺服器_，將使用 IdP 在其 JSON Web Key Sets (JWKS) 中提供的公鑰驗證 ID 權杖的加密簽署。
5. 驗證通過後，資源伺服器將建立並回傳一個可供客戶端使用的_存取權杖_。
6. 客戶端使用存取權杖存取資源伺服器的 API。

```mermaid
sequenceDiagram
    participant C as Client
    participant O as OIDC Provider
    participant R as Resource Server

    C->>+O: 1. Authenticate and request ID token
    O-->>-C: 2. Return signed ID token
    C->>+R: 3. Send ID token & request access token
    R-->>R: 4. Verify validity of ID token using the OIDC Provider's public keys
    R-->>-C: 5. Return temporary access token
    C->>R: 6. Use access token to authenticate to APIs
```


### GitHub Actions OIDC 與 crates.io
[oidc-flow-gha-cratesio]: #oid-flow-gha-cratesio

使用 GitHub Actions 透過 OIDC 身份驗證向 crates.io 發布新的 crate 版本時，參與者包括：

- _客戶端_是 GitHub Actions 工作流程的某次執行。
- _OIDC 提供者_是 GitHub 專為 GitHub Actions 提供的自有提供者。
    - 其 OpenID 設定可在 https://token.actions.githubusercontent.com/.well-known/openid-configuration 找到。
- _資源伺服器/依賴方_是 crates.io。

> [!NOTE]
> crates.io 將由 crates.io 團隊設定為信任 GitHub 的 OIDC 提供者，使用其在 [`.well-known/openid-configuration`](https://token.actions.githubusercontent.com/.well-known/openid-configuration) 中宣告的設定。
>
> 實際上，這意味著 crates.io 伺服器將定期取得驗證加密簽署 ID 權杖有效性所需的公鑰。

完成可信任發布者設定之後，發布 crate 版本至 crates.io 的典型流程如下：

```mermaid
sequenceDiagram
    participant D as Developer
    participant GHA as GitHub Actions
    participant OIDC as GH OIDC Provider
    participant C as crates.io

    D->>GHA: 1. Trigger release workflow
    GHA->>+OIDC: 2. Authenticate & request signed ID token
    OIDC-->>-GHA: 3. Return signed ID token
    GHA->>+C: 4. Send ID token & request access token
    C-->>C: 5. Verify validity of ID token using GHA OIDC's public keys
    C-->>-GHA: 6. Return temporary access token
    rect rgb(253, 253, 150)
    note right of GHA: cargo publish
    GHA-->>GHA: 7. Build artifact
    GHA->>+C: 8. Publish artifact with access token
    C-->>-GHA: Publish success
    end
    GHA->>+C: 9. Request revocation of access token
    C-->>-GHA: Confirm revocation of access token
```

1. 開發者可能在將 pull request 合併到預設分支後，觸發 GitHub Actions 發布工作流程。
    - 此工作流程的觸發方式可以是手動或自動，取決於 CI/CD 系統所支援的功能。可用於啟動 GitHub Actions 工作流程的觸發器可在[其說明文件](https://docs.github.com/en/actions/using-workflows/events-that-trigger-workflows)中找到。
2. GitHub Actions 工作流程向 GitHub Actions OIDC 提供者請求 _ID 權杖_。
    - 工作流程需要[在工作流程 YAML 中宣告 `id-token: write` 權限](https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect#adding-permissions-settings)，才能獲得此操作的授權。
3. GitHub Actions OIDC 提供者在驗證工作流程請求 ID 權杖的合法性後，回傳一個加密簽署的 ID 權杖（由其私鑰簽署）。
4. 發布工作流程將已簽署的 ID 權杖發送至 crates.io 以兌換存取權杖。
    - ID 權杖不用於授權 crates.io 上的任何操作，僅用於身份驗證。
5. crates.io 使用 GitHub Actions OIDC 提供者的公鑰，驗證已提交的已簽署 ID 權杖的簽署。
6. 驗證通過後，crates.io 生成一個臨時存取權杖並回傳給 GitHub Actions 發布工作流程。
7. 發布工作流程建立要發布的產出物（即 [`.crate` 檔案](https://doc.rust-lang.org/cargo/commands/cargo-package.html)）。
8. 發布工作流程使用從步驟 6 取得的存取權杖，向 crates.io 進行身份驗證並發布 crate 版本。
9. 作為良好的管理實踐，crate 成功發布後，工作流程任務將向 crates.io 請求撤銷存取權杖。
    - 存取權杖的有效期可能超過執行實際操作所需的時間。在完成後立即撤銷是一種良好實踐，可進一步降低意外洩漏的風險。

> [!NOTE]
> 步驟 7 和 8 在 `cargo publish` 指令中被抽象化。存取權杖將透過 `CARGO_REGISTRY_TOKEN` 環境變數傳遞。

</details>

### crates.io 上的可信任發布者設定
[trusted-publisher-configuration-cratesio]: #trusted-publisher-configuration-cratesio

在透過 GitHub Actions 工作流程發布 crate 之前，crate 作者需要透過 crates.io 的網頁介面建立一個_可信任發布者設定_。這是一個**每個 crate 需要進行一次**的設定。

> [!Note]
> _可信任發布者設定_只能在首次手動發布 crate 之後建立。
>
> 參見[未來可能性](#future-possibilities)，了解緩解此限制的未來計劃。

如果沒有對應的_可信任發布者設定_，任何來自 GitHub Actions 工作流程向 crates.io 兌換 ID 權杖以取得存取權杖的嘗試都將未獲授權並失敗。

_可信任發布者設定_的所需資訊會根據所使用的可信任發布者（例如 GitHub Actions、GitLab Pipelines 等）而有所不同。各 CI/CD 提供者在其 ID 權杖中所宣告的 claims 也各有差異。

對於 GitHub Actions，crate 作者需要提供：

1. （必要）擁有者的 GitHub 使用者名稱或組織名稱
2. （必要）儲存庫名稱
3. （必要）工作流程檔案名稱（必須位於 `.github/workflows/` 中）
4. （選用）[GitHub Actions 環境](https://docs.github.com/en/actions/deployment/targeting-different-environments/using-environments-for-deployment)名稱

> [!Note]
> 供應鏈攻擊仍然是可能發生的。因此，我們要求定義工作流程檔案名稱，以限制攻擊面。攻擊者需要入侵指定工作流程檔案中所使用的特定 action。
>
> 建議徹底審查發布工作流程中使用的所有 action。

### GitHub Actions 工作流程範例
[example-gha-workflow]: #example-gha-workflow

在建立_可信任發布者設定_之後，一個範例 GitHub Actions 工作流程可能如下所示：

```yaml
name: Publish Crate

# Some may opt to use a trigger based on a push with a tag instead
on:
  release:
    types: [published]

jobs:
  build:
    runs-on: ubuntu-latest

    # here we use a GitHub Actions _Environment_ that allows for more
    # control and steps to ensure security of the publishing
    # process
    #
    # See https://docs.github.com/en/actions/deployment/targeting-different-environments/using-environments-for-deployment
    environment: release

    permissions:
      id-token: write  # required in order to get a signed ID token
      contents: read

    steps:
    - name: Checkout code
      uses: actions/checkout@v4

    # The step below is not strictly required as `cargo publish`
    # will perform a build as well.
    - name: Install dependencies
      run: cargo build --release

    # This action does not exist currently.
    - name: Authenticate with crates.io
      id: auth
      uses: rust-lang/crates-io-auth-action@v1

    - name: Publish to crates.io
      run: cargo publish
      env:
        CARGO_REGISTRY_TOKEN: ${{ steps.auth.outputs.token }}

```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 必要設定參數
[configuration]: #configuration

如[crates.io 上的可信任發布者設定](#trusted-publisher-configuration-cratesio)章節所述，設定需要提供：

1. （必要）擁有者的 GitHub 使用者名稱或組織名稱
2. （必要）儲存庫名稱
3. （必要）工作流程檔案名稱（必須位於 `.github/workflows/` 中）
4. （選用）[GitHub Actions 環境](https://docs.github.com/en/actions/deployment/targeting-different-environments/using-environments-for-deployment)名稱

crate 擁有者需要指定特定的可信任發布者設定被允許發布哪個 crate。

以 JSON 格式表示，可信任發布者設定可能如下所示：

```json
{
    "name": "trusted-publisher-config-for-sampleproject",
    "required-claims": {
        "owner": "octo-org",
        "repo": "sampleproject",
        "workflow": "release.yml",
        "environment": "release"
    },
    "crate": "my-sample"
}
```

可信任發布者設定將由關聯的 crate 所_擁有_。crate 的任何擁有者都可以建立、刪除或編輯這些設定。

## 缺點
[drawbacks]: #drawbacks

### 為什麼我們不應該這樣做？
[why-should-we-not-do-this]: #why-should-we-not-do-this

> - _在 CI/CD 提供者和 crates.io 之間建立可信任關係時，存在一些初始的複雜性。_
> - _理解 OIDC 身份驗證流程及其原理需要一定的學習曲線，這可能會減慢採用速度。_

雖然這些是潛在的缺點，但我們相信其利大於弊。實際上，CI/CD 系統和套件儲存庫之間的 OIDC 身份驗證通常被快速採用。PyPI 發布可信任發布支援以來，自 2023 年 4 月起已有超過 13,000 個專案採用[^2]。

> - _對 GitHub OIDC 提供者的外部依賴可能影響從 GitHub Actions 到 crates.io 的身份驗證過程，並在發布過程中引入潛在的故障點。_

這是無法避免的，但 GitHub Actions 通常具有良好的可用性。他們最近一次在 2024 年 5 月發生的事故導致工作流程執行效能下降，但並未完全中斷[^3]。他們最近一次在 2024 年 4 月發生的較嚴重事故，可能導致部分 GitHub Actions 使用者中斷長達 77 分鐘[^4]。

> - _安全模型的變化需要在設定 GitHub Actions 工作流程和儲存庫權限時謹慎考量。_

[PyPI 很好地記錄了這些考量。](https://docs.pypi.org/trusted-publishers/security-model/)在我們執行 OIDC 身份驗證的 GitHub Action 中，我們將使用合理且安全的預設值。我們也將提供關於 GitHub Actions 工作流程建議安全設定的說明文件。


## 原理與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為什麼這個設計是所有可能設計中最佳的？
[why-best-design]: #why-best-design

這種向套件儲存庫進行身份驗證的模型已在其他社群中實作（參見[先前技術](#prior-art)）。隨著這種身份驗證模型變得更加普遍，開發者社群的採用將變得更容易。

OAuth 2.0 框架結合 OpenID Connect 協定被廣泛使用且有完善的說明文件。

我們可以從這些解決方案中內建的累積安全專業知識中受益。

### 還考慮了哪些其他設計，以及不選擇它們的原因是什麼？
[other-designs]: #other-designs

一些使用 OIDC 進行身份驗證的服務直接使用 _ID 權杖_本身來授權操作。

1. 不同發布提供者支援的 ID 權杖 claims 各有差異。
    - 這將使 crates.io 中用於實際 API 操作（例如透過我們現有 API 發布 crate）的授權程式碼變得複雜，因為需要為每個發布提供者編寫特定邏輯。
2. 身份提供者掌控 ID 權杖及其內容。這些內容的意外更改可能導致 crates.io 的身份驗證問題。
    - 將 ID 權杖兌換為 crates.io 權杖，確保我們在 crates.io API 的授權邏輯中保持一致性。
3. ID 權杖在 Secret Scanning 或撤銷方面的獲益不如存取權杖。它們是格式各異的 JWT，不如 crates.io API 權杖那樣適合。
    - 透過將 ID 權杖兌換為 crates.io 專屬的存取權杖，當存取權杖洩漏時，可以透過[現有的 Secret Scanning 整合](https://github.blog/changelog/2023-01-19-the-crate-io-registry-is-now-a-github-secret-scanning-integrator/)快速偵測並撤銷。

OpenSSF 安全軟體儲存庫工作組[提供了更詳細的理由](https://repos.openssf.org/trusted-publishers-for-all-package-repositories#oidc-id-tokens-and-repository-controlled-tokens)，說明應使用權杖兌換模型——即將有效的 ID 權杖兌換為套件儲存庫專屬的存取權杖。


### 不這樣做的影響是什麼？
[impact-of-not-doing]: #impact-of-not-doing

放棄與可信任發布提供者的 OIDC 整合將維持現狀。從 CI/CD 系統向 crates.io 進行身份驗證將繼續透過目前的 API 權杖實作來進行。

對安全性較為敏感的 crate 作者可以使用 API 權杖的過期選項，進一步降低洩漏 API 權杖的潛在影響。然而，這些 API 權杖需要定期重新生成，以避免中斷發布流程。

這些 API 權杖可能長期儲存在 GitHub Actions Secrets 或 AWS Secrets Manager 等密鑰管理器中，若設定不當可能導致密鑰洩漏。

> [!NOTE]
> 不使用可信任發布而持續存在的其他安全挑戰，詳見本文件的[動機](#motivation)章節。

## 先前技術
[prior-art]: #prior-art

其他套件儲存庫已實作類似的支援：

- [PyPI 的可信任發布](https://docs.pypi.org/trusted-publishers/)
- [RubyGems 的可信任發布](https://guides.rubygems.org/trusted-publishing/)
- [Dart 的自動化發布](https://dart.dev/tools/pub/automated-publishing)
- [OSSF 的「所有套件儲存庫的可信任發布者」部落格文章](https://repos.openssf.org/trusted-publishers-for-all-package-repositories)

## 未解決的問題
[unresolved-questions]: #unresolved-questions


- ~~crate 擁有者是否應該能夠為可信任發布者設定設定允許的權杖範圍？~~
    - ~~我們可以預設為 `publish-new` 和 `publish-update`，但或許允許進行設定更好？~~
    - _最初，所有可信任發布者設定將預設為 `publish-update`，且無法更改。在[未來可能性](#future-possibilities)中的部分實作完成後，可以擴展以允許設定其他範圍。_
- ~~從 ID 權杖兌換取得的存取權杖的有效期應該多長？~~
    - _最初我們將為存取權杖提供足夠長的有效期。我們也可能允許在可信任發布者設定中進行此設定。無論有效期長短，執行權杖兌換的 action 都將在工作流程結束時發出請求以撤銷權杖。_

### 超出範圍
[out-of-scope]: #out-of-scope

- 已發布 crate 的來源驗證（例如 sigstore 或其他簽署機制）。
- 討論/辯論下一步要支援的 CI/CD 提供者及其預期時間表。
- 在用於執行 OIDC 身份驗證的 GitHub Action 中支援其他 Rust 套件登錄。
- 在 `cargo` 中直接支援和實作權杖兌換流程。

### 正式發布前需解決的項目
[resolve-before-general-availability]: #resolve-before-general-availability

- 在 crates.io 正式支援來自 GitHub Actions 的 OIDC 身份驗證流程之前，我們將提供一個官方的 GitHub Action 來促進 OIDC 權杖兌換。
- crates.io 缺乏易於存取的使用說明文件。我們需要為可信任發布者的設定提供附截圖的說明文件，並提供 GitHub Actions 工作流程範例。
    - 也許一個好的位置是放在 [The Cargo Book](https://doc.rust-lang.org/cargo/index.html)？

## 未來可能性
[future-possibilities]: #future-possibilities

- 支援在首次發布 crate 之前，以 `PENDING` 狀態建立_可信任發布者設定_。
- 支援為可信任發布者設定定義最大允許範圍（例如 `publish-update`、`publish-new`、`yank` 等）。
- 支援可信任發布者設定的 `DEACTIVATED` 狀態，以允許切換來自對應可信任發布者的 crate 發布能力。
- 支援在 crates.io 介面中提供 crate 名稱清單，以簡化發布多個 crate 的 monorepo 設定。
- 支援其他可信任發布者（即 GitLab、CircleCI）。
- 支援對 OIDC ID 權杖宣告進行自訂聲明。
    - [GitHub Actions OIDC ID 權杖支援的其他宣告](https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect#understanding-the-oidc-token)
- 在 `cargo` 中實作身份驗證和權杖兌換支援，以最小化權杖的必要有效期。
    - 實作後，權杖的預設有效期可以大幅縮短，因為它將不再依賴 crate 的建置時間。
- 支援透過機器可存取的 API 設定可信任發布者設定。


[^1]: https://blog.trailofbits.com/2023/05/23/trusted-publishing-a-new-benchmark-for-packaging-security/
[^2]: https://repos.openssf.org/trusted-publishers-for-all-package-repositories#why-trusted-publishers
[^3]: https://github.blog/news-insights/company-news/github-availability-report-may-2024/
[^4]: https://github.blog/news-insights/company-news/github-availability-report-april-2024/
