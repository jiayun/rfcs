> 本文為 [RFC 2872](https://rust-lang.github.io/rfcs/2872-github-access-policy.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: rust-lang_github_org_access_policy
- Start Date: 2020-03-02

## 摘要
[summary]: #summary

本 RFC 提議一套管理 [Rust-Lang GitHub 組織](https://www.github.com/rust-lang)及其下各儲存庫權限的政策。

本 RFC 由治理工作組（Governance Working Group）與基礎設施團隊（Infrastructure Team）共同磋商撰寫。大部分討論發生於[這個 issue](https://github.com/rust-lang/wg-governance/issues/4) 以及[這個 pull request](https://github.com/rust-lang/wg-governance/pull/42)。

## 動機
[motivation]: #motivation

[Rust-Lang GitHub 組織](https://www.github.com/rust-lang)及其下各儲存庫的存取控制，目前透過 [rust-lang 團隊資料庫][db] 或由組織擁有者（org owners）透過 GitHub 介面臨時管理。我們需要一套政策來定義這些存取權限的授予與管理方式。此舉將讓我們對 GitHub 組織的權限更具安全性，並對存取管理方式提供透明度與清晰度。

[db]: https://github.com/rust-lang/team/

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### Rust-Lang GitHub 權限政策

本政策適用於 [Rust-Lang GitHub 組織](https://github.com/rust-lang/)及該組織下的所有儲存庫。

#### Rust-Lang 組織

Rust-Lang GitHub 組織的存取權限透過 [rust-lang 團隊資料庫][db] 進行管理。團隊資料庫由 [team-repo-admins] 負責維護，其相關政策詳見 [Team Maintenance] 文件。

[基礎設施團隊][Infrastructure Team] 中經過遴選的成員，如其工作有所需要，亦可擔任組織擁有者。

所有用於與 Rust-Lang GitHub 組織互動的 GitHub 帳號（無論是否為擁有者）都必須啟用雙重驗證（2FA）。

[team-repo-admins]: https://github.com/rust-lang/team/blob/master/teams/team-repo-admins.toml
[Team Maintenance]: https://forge.rust-lang.org/infra/team-maintenance.html
[Infrastructure Team]: https://github.com/rust-lang/team/blob/master/teams/infra.toml

#### Rust-Lang 儲存庫

Rust-Lang 組織內各儲存庫的存取與權限，必須透過 [rust-lang 團隊資料庫][db] 來管理。權限應授予團隊或群組，而非個人。

GitHub 為儲存庫存取提供了多個權限等級。各等級的詳細說明及其所能執行的操作，請參閱 [GitHub 文件](https://help.github.com/en/github/setting-up-and-managing-organizations-and-teams/repository-permission-levels-for-an-organization)。

Rust-Lang 組織中的儲存庫應遵循以下權限指引：

* **Admin（管理員）** --- 除組織擁有者外，任何使用者或團隊均不應擁有此權限等級。
* **Maintain（維護）** --- 團隊可自行決定是否為其負責的儲存庫使用此權限等級。
  使用 [bors] 機器人的儲存庫，可考慮改用 *write* 權限等級，以停用 PR 上的「Merge」按鈕，強制所有合併操作都透過 bors 進行。
* **Write（寫入）** --- 負責某儲存庫的團隊至少應擁有此權限等級。
* **Triage（分類）** --- 若團隊希望將部分權限開放給其他團隊（例如協助問題分類），可使用此角色。但此角色無法讓貢獻者編輯 issue 的描述或標題，因此在這方面的用途有限。
* **Read（讀取）** --- 此角色並無必要，不應使用（通常僅與私有儲存庫相關，而我們目前沒有此類使用情境）。

負責某儲存庫的團隊，可自行決定是否對其他團隊開放存取權限。

團隊或群組若需建立新儲存庫以滿足其需求，可向 [團隊儲存庫][db] 提交 PR 提出申請。是否批准建立儲存庫由 team-repo-admins 決定。需要從 rust-lang 組織外部轉移的現有儲存庫，應與基礎設施團隊協商以完成轉移。

預設情況下，儲存庫應公開且允許所有人讀取。在必要時（例如與安全性相關的儲存庫），部分儲存庫可以限制讀取存取。

部分團隊（例如管理團隊）需要對 Rust-Lang 公開儲存庫擁有廣泛的存取權限。第一種管理方式是透過 [團隊儲存庫][db] 建立 GitHub 團隊，並授予該團隊對相應儲存庫的適當權限。另一種方式是開發工具，讓管理團隊成員能夠在需要時，選擇性且暫時性地取得所需的存取權限（例如刪除留言或 issue）。目前，我們採用透過 GitHub 團隊管理管理員存取儲存庫的方式，但若有需要，我們可以開發工具，實作更細緻且有時效限制的存取控制。

由基礎設施團隊控制的機器人帳號（例如 [triagebot]），可在基礎設施團隊的裁量下，被授予其運作所需的任何存取等級。

[bors]: https://github.com/rust-lang/homu
[triagebot]: https://forge.rust-lang.org/triagebot/index.html

### 實作

領導委員會（Leadership Council）、基礎設施團隊及 team-repo-admins 有責任完成遷移以實作本政策。可能需要建立新的團隊，但這超出本 RFC 的定義範疇。

## 缺點
[drawbacks]: #drawbacks

某些特殊情況下，團隊可能希望將儲存庫存取權限授予某個人，以協助其工作。要求他們加入或建立團隊才能執行該工作，可能會造成相當大的不便。若團隊發現頻繁需要這樣做，應考慮為此目的建立一個「contributors」子團隊，或研究其他工具來滿足其需求。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 這些規則是否應適用於 [Rust-Lang GitHub 組織](https://www.github.com/rust-lang)以外、但與 Rust-Lang 相關的儲存庫和組織，例如 [rust-embedded](https://github.com/rust-embedded)？

## 未來可能性

- 可以建立[自訂 GitHub 角色](https://docs.github.com/en/enterprise-cloud@latest/organizations/managing-user-access-to-your-organizations-repositories/managing-repository-roles/about-custom-repository-roles)，以應對現有角色無法滿足的使用情境。
- 擴充工具（例如 [triagebot]），以提供通常無法使用的進階權限（例如，目前已提供[標籤功能](https://forge.rust-lang.org/triagebot/labeling.html)）。
