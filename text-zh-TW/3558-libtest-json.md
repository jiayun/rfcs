> 本文為 [RFC 3558](https://rust-lang.github.io/rfcs/3558-libtest-json.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `libtest-json`
- Start Date: 2024-01-18
- Pre-RFC: [Internals](https://internals.rust-lang.org/t/path-for-stabilizing-libtests-json-output/20163)
- eRFC PR: [rust-lang/rfcs#3558](https://github.com/rust-lang/rfcs/pull/3558)
- Tracking Issue: [rust-lang/testing-devex-team1](https://github.com/rust-lang/testing-devex-team/issues/1)

## 摘要
[summary]: #summary

本 eRFC 為[穩定化 libtest 的程式化輸出](https://github.com/rust-lang/rust/issues/49359)奠定路徑。

## 動機
[motivation]: #motivation

[libtest](https://github.com/rust-lang/rust/tree/master/library/test)
是 cargo 專案中預設使用的測試框架。
它提供 cargo 所呼叫的 CLI，並負責列舉與執行該二進位檔中所發現的測試。
它隨 rustup 一同發布，並具有與標準函式庫相同的相容性保證。

在 1.70 版之前，任何人都可以傳入 `--format json`，即使此功能尚不穩定。
當此問題被修正為需要 nightly 版本後，
這有助於顯示[人們已多麼依賴程式化輸出](https://www.reddit.com/r/rust/comments/13xqhbm/announcing_rust_1700/jmji422/)。

Cargo 也可以從程式化測試輸出中獲益，以改善使用者互動，包括：
- [希望能平行執行測試二進位檔](https://github.com/rust-lang/cargo/issues/5609)，如 `cargo nextest`
- [缺乏跨所有二進位檔的摘要](https://github.com/rust-lang/cargo/issues/4324)
- [雜亂的測試輸出](https://github.com/rust-lang/cargo/issues/2832)（另見 [#5089](https://github.com/rust-lang/cargo/issues/5089)）
- [令人困惑的命令列互動](https://github.com/rust-lang/cargo/issues/1983)（另見 [#8903](https://github.com/rust-lang/cargo/issues/8903)、[#10392](https://github.com/rust-lang/cargo/issues/10392)）
- [過濾器不匹配時缺乏清楚的提示訊息](https://github.com/rust-lang/cargo/issues/6151)
- [更智慧的測試執行順序](https://github.com/rust-lang/cargo/issues/6266)（另見 [#8685](https://github.com/rust-lang/cargo/issues/8685)、[#10673](https://github.com/rust-lang/cargo/issues/10673)）
- [執行多個測試二進位檔時 JUnit 輸出不正確](https://github.com/rust-lang/rust/issues/85563)
- [測試二進位檔意外退出時缺乏失敗提示](https://github.com/rust-lang/rust/issues/87323)

大多數情況涉及將職責從測試框架移交給測試執行器，其副作用包括：
- 讓自訂測試執行器（如 [`cargo nextest`](https://crates.io/crates/cargo-nextest)）能進行更強大的實驗，因為它們將擁有更多可操作的資訊
- 降低自訂測試框架（如 [`libtest-mimic`](https://crates.io/crates/libtest-mimic)）的門檻，因為 UI 職責已移交給測試執行器（`cargo test`）

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

本次實驗的預期成果為：
- 更新 libtest 的不穩定輸出格式
- 使用 [T-libs-api](https://www.rust-lang.org/governance/teams/library#Library%20API%20team) 所選擇的流程提交穩定化請求

我們期望的額外成果包括：
- 為 [T-cargo](https://www.rust-lang.org/governance/teams/dev-tools#Cargo%20team) 提出變更提案，使 `cargo test` 和 `cargo bench` 能在程式化輸出之上提供自己的使用者體驗
- 為 [T-cargo](https://www.rust-lang.org/governance/teams/dev-tools#Cargo%20team) 提出變更提案，允許自訂測試框架的使用者透過程式化輸出選擇加入新的使用者體驗

儘管具備演進計畫可以減輕格式設計的部分負擔，
我們仍應進行適當的盡職調查，以確保格式能適合我們的預期用途。
我們對審查提案的初步計畫為：
1. 建立一個實驗性測試框架，其中每個 `--format <mode>` 都是通用內部 `serde` 結構的介面，模擬 `libtest` 與 `cargo` 之間的關係，以便在較小規模上進行更快速的迭代
2. 將 libtest 過渡到此提議的介面
3. 為 cargo 新增實驗性支援，使其能透過不穩定的程式化輸出與測試二進位檔互動
4. 為 T-libs-api 建立程式化輸出的穩定化報告，並為自訂測試框架選擇加入此新協定建立 cargo RFC

預期實驗性測試框架應與 `libtest` 具有功能對等性，包括：
- 忽略的測試
- 平行執行測試
- 基準測試同時作為基準與測試使用
- 測試探索

我們應針對不同生態系統的測試執行器功能評估設計，以確保格式對自訂測試框架或 `cargo test` 可能執行的操作具有足夠的擴展性，包括：
- 能夠在其之上實作不同的格式模式
  - 測試執行模式與 `--list` 模式
- 能夠平行執行測試框架
- [具有多個失敗的測試](https://docs.rs/googletest/0.10.0/googletest/prelude/macro.expect_that.html)
- 基準測試支援
- 靜態與動態[參數化測試／測試固定裝置](https://crates.io/crates/rstest)
- 靜態與[動態測試跳過](https://doc.crates.io/contrib/tests/writing.html#cargo_test-attribute)
- [測試標記](https://docs.pytest.org/en/7.4.x/example/markers.html#mark-examples)
- 文件測試（doctests）
- 測試位置（供 IDE 使用）
- 收集與測試相關的指標
  - 耗用時間
  - 暫存目錄大小
  - 亂數種子（RNG seed）

**警告：** 這並不意味著它們都會在初始穩定化中獲得支援，而是我們有信心格式將能支援它們。

我們還需要評估如何支援格式的演進。
一個重要的考量是我們對自訂測試框架所施加的編譯時間負擔，
因為這將是影響人們是否願意引入它們的重要因素，
而 `libtest` 目前是預先編譯的。

自訂測試框架對本次討論非常重要，原因如下：
- 今天已有許多現有框架，直接或勉強建立在 `libtest` 之上，例如：
  - [libtest-mimic](https://crates.io/crates/libtest-mimic)
  - [criterion](https://crates.io/crates/criterion)
  - [divan](https://crates.io/crates/divan)
  - [cargo-test-support](https://doc.rust-lang.org/nightly/nightly-rustc/cargo_test_support/index.html)
  - [rstest](https://crates.io/crates/rstest)
  - [trybuild](https://crates.io/crates/trybuild)
- libtest 的相容性保證意味著透過自訂測試框架開發新想法更為容易

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 資源

針對 libtest 格式所提出的意見：
- [格式過於複雜](https://github.com/rust-lang/rust/issues/49359#issuecomment-467994590)（另見 [1](https://github.com/rust-lang/rust/issues/49359#issuecomment-1531369119)）
- [基準測試需要改進](https://github.com/rust-lang/rust/issues/49359#issuecomment-467994590)
- [type 欄位被過度使用](https://github.com/rust-lang/rust/issues/49359#issuecomment-467994590)
- [缺少 Suite/child 關係](https://github.com/rust-lang/rust/issues/49359)
- [缺少測試套件名稱導致難以從 Cargo 使用程式化輸出](https://github.com/rust-lang/rust/issues/49359#issuecomment-533154674)（另見 [1](https://github.com/rust-lang/rust/issues/49359#issuecomment-699691296)）
- [格式規格不足](https://github.com/rust-lang/rust/issues/49359#issuecomment-706566635)
- ~~[缺少忽略原因](https://github.com/rust-lang/rust/issues/49359#issuecomment-715877950)~~ （[已解決？](https://github.com/rust-lang/rust/issues/49359#issuecomment-1531369119)）
- [缺少 `rendered` 欄位](https://github.com/rust-lang/rust/issues/49359#issuecomment-1531369119)

## 缺點
[drawbacks]: #drawbacks

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

另見：
- https://internals.rust-lang.org/t/alternate-libtest-output-format/6121
- https://internals.rust-lang.org/t/past-present-and-future-for-rust-testing/6354

## 先前技術
[prior-art]: #prior-art

現有格式：
- junit
- [subunit](https://github.com/testing-cabal/subunit)
- [TAP](https://testanything.org/)

## 未解決的問題
[unresolved-questions]: #unresolved-questions

## 未來可能性
[future-possibilities]: #future-possibilities

### 改善自訂測試框架體驗

由於對自訂測試框架的負擔減少，
我們可以更輕鬆地探索將它們打造成一流體驗所需的條件。

參見：
- [eRFC 2318: Custom Test Frameworks](https://rust-lang.github.io/rfcs/2318-custom-test-frameworks.html)
- [Blog Post: Iterating on Test](https://epage.github.io/blog/2023/06/iterating-on-test/)
