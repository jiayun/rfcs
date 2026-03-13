> 本文為 [RFC 2730](https://rust-lang.github.io/rfcs/2730-cargo-token-from-process.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cargo_token_from_process`
- Start Date: 2019-07-22
- RFC PR: [rust-lang/rfcs#2730](https://github.com/rust-lang/rfcs/pull/2730)
- Cargo Issue: [rust-lang/cargo#8933](https://github.com/rust-lang/cargo/issues/8933)

## 摘要
[summary]: #summary

新增一個 Cargo 設定，透過呼叫外部程序來取得套件倉儲的身份驗證權杖。

## 動機
[motivation]: #motivation

與套件倉儲的某些互動需要身份驗證權杖，而 Cargo 目前將這類權杖以明文形式儲存在 [`.cargo/credentials`][creds] 檔案中。雖然 Cargo 已適當地為該檔案設定權限，僅允許目前使用者讀取，但這仍不足以防止同一使用者執行的其他程序讀取該權杖。

本 RFC 旨在提供一種方式，讓使用者可以設定 Cargo 改從任意密鑰儲存系統（例如密碼管理器或系統金鑰環）取得權杖。

[creds]: https://doc.rust-lang.org/stable/cargo/reference/config.html#credentials

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

假設使用者將身份驗證權杖存放在密碼管理器中，而該密碼管理器提供了一個指令 `/usr/bin/cargo-creds`，可以安全地解密並印出該權杖。使用者可以在自己的 Cargo 設定中加入以下片段，以此方式向 crates.io 進行身份驗證，而無需以明文儲存權杖：

```toml
[registry]
credential-process = "/usr/bin/cargo-creds"
```

當需要身份驗證時，Cargo 將執行該指令以取得權杖，且 Cargo 永遠不會將權杖儲存在磁碟上。

`credential-process` 可用於 crates.io 和其他替代套件倉儲。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

設定檔的 `[registry]` 和 `[registries.NAME]` 區段將新增一個鍵值 `credential-process`。若同時存在 `token` 鍵值，後者將優先於 `credential-process` 以維持向下相容性，並會顯示警告通知使用者。

`registry.credential-process` 的值將套用至所有套件倉儲。若特定套件倉儲在 `registries` 表格中指定了該值，則以該值優先。

`credential-process` 鍵值接受包含可執行檔和引數的字串，或是包含可執行檔名稱和引數的陣列。這遵循 Cargo 在設定中定義可執行檔的慣例。

`credential-process` 中有一些特殊字串，Cargo 會將其替換為對應的值：

* `{name}` — 套件倉儲的名稱。
* `{api_url}` — API 的 URL。
* `{action}` — 身份驗證動作（詳述如下）。

```toml
[registry]
credential-process = 'cargo osxkeychain {action}'

[registries.my-registry]
credential-process = ['/path/to/myscript', '{name}']
```

Cargo 支援兩種不同類型的權杖程序。簡單的「基本」類型僅在 Cargo 需要權杖時才會被呼叫，適合與密碼管理器進行簡單且便捷的整合，通常可利用現有工具。更進階的「Cargo」類型支援以命令列引數傳遞不同的動作，旨在提供更佳的整合體驗，但代價是需要一個專屬於 Cargo 的程序來對接密碼管理器。Cargo 根據 `credential-process` 的定義來判斷支援哪種類型：若包含 `{action}` 引數，則使用進階樣式；否則假設僅支援「基本」類型。

### 基本身份驗證器

基本身份驗證器是一個將權杖輸出至標準輸出（stdout）的程序。換行符號將被去除。該程序繼承使用者的標準輸入（stdin）和標準錯誤（stderr）。成功時應以退出碼 0 結束，發生錯誤時則以非零退出碼結束。

在此形式下，`cargo login` 和 `cargo logout` 不受支援，若使用將會回傳錯誤。

### Cargo 身份驗證器

Cargo 與程序之間的協定非常基本，目的是讓憑證程序盡可能保持簡單。Cargo 將以 `{action}` 引數執行程序，指示應執行的動作：

* `store` — 將給定的權杖儲存至安全儲存空間。
* `get` — 從儲存空間取得權杖。
* `erase` — 從儲存空間移除權杖。

`cargo login` 指令將使用 `store` 來儲存權杖。需要身份驗證的指令（如 `cargo publish`）將使用 `get` 來取得權杖。將新增一個指令 `cargo logout`，使用 `erase` 指令來移除權杖。

該程序繼承使用者的標準錯誤（stderr），因此程序可以顯示訊息。部分值透過環境變數傳入（詳見下方）。預期的互動如下：

* `store` — 權杖透過程序的標準輸入（stdin）傳送，並以換行符號結尾。程序應以套件倉儲名稱為索引鍵儲存該權杖。若程序失敗，應以非零退出狀態結束。

* `get` — 程序應將權杖傳送至其標準輸出（stdout）（尾部換行符號將被去除）。程序繼承使用者的標準輸入（stdin），以便在需要時接收輸入。

  若程序無法完成請求，應以非零退出碼結束。

* `erase` — 程序應移除與套件倉儲名稱相關聯的權杖。若找不到該權杖，程序應以退出狀態 0 結束。

### 環境變數

以下環境變數將提供給被執行的指令：

* `CARGO` — 執行該指令的 `cargo` 二進位檔路徑。
* `CARGO_REGISTRY_NAME` — 身份驗證權杖所屬套件倉儲的名稱。
* `CARGO_REGISTRY_API_URL` — 套件倉儲 API 的 URL。

## 缺點
[drawbacks]: #drawbacks

*目前尚無已知缺點。*

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

本 RFC 提出的解決方案不依賴任何特定的密鑰儲存服務，可適應使用者所依賴的幾乎任何密鑰儲存系統，同時相對易於理解和使用。

## 先前技術
[prior-art]: #prior-art

多個命令列工具實作了此系統或類似系統，用於取得身份驗證權杖或其他密鑰：

* [awscli][awscli] 包含 `credentials_process` 設定，可呼叫一個帶有使用者提供引數的程序，該程序預期輸出包含存取金鑰的 JSON。
* [Docker CLI][docker] 提供「憑證儲存」功能，Docker CLI 以特定引數呼叫程式並期望獲得 JSON 輸出。已為常見儲存系統提供實作，並為想要與自訂系統整合的使用者提供了協定文件。
* [Ansible Vault][ansible] 允許指定可執行檔作為解密密碼，在需要時執行它。
* [Git] 具有使用 store/get/erase 引數的憑證機制，並透過 `key=value` 參數與程序進行發送和接收。

[awscli]: https://docs.aws.amazon.com/cli/latest/userguide/cli-configure-sourcing-external.html
[docker]: https://docs.docker.com/engine/reference/commandline/login/#credentials-store
[ansible]: https://docs.ansible.com/ansible/latest/user_guide/vault.html#providing-vault-passwords
[git]: https://git-scm.com/docs/gitcredentials#_custom_helpers

## 未解決的問題
[unresolved-questions]: #unresolved-questions

*目前尚無已知未解決的問題。*

## 未來可能性
[future-possibilities]: #future-possibilities

為了為常用密鑰儲存系統的使用者提供更佳的使用體驗，Cargo 可以為常見系統提供內建支援。提案是帶有 `cargo:` 前綴的 `credential-process` 將使用某些內部支援，例如 `credential-process = 'cargo:system-keychain'`。

此外，社群可以建立實作不同儲存系統的 Cargo 外掛程式。例如，一個假設的 Cargo 外掛程式可以指定為 `credential-process = 'cargo credential-1password {action}'`。

加密已儲存的權杖或替代身份驗證方法超出本 RFC 的範疇，但未來可以提出以為使用者提供額外的安全性。

未來引入 Cargo 使用的新類型密鑰（例如雙因素驗證碼）的 RFC，也可以新增從程序取得這些密鑰的支援，方式與本 RFC 類似。不過，定義其運作方式超出了本 RFC 的範疇。
