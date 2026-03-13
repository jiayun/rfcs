> 本文為 [RFC 3455](https://rust-lang.github.io/rfcs/3455-t-test.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: n/a
- Start Date: (2023-06-27)
- RFC PR: [rust-lang/rfcs#3455](https://github.com/rust-lang/rfcs/pull/3455)
- Rust Issue: n/a

## 摘要
[summary]: #summary

建立一個新的子團隊，專注於開發工作流程中的測試議題，並負責確保 Rust 擁有高品質的自動化測試體驗，涵蓋開發者在使用現代程式語言時所期待的各項功能。

## 動機
[motivation]: #motivation

目前，整體自動化測試體驗橫跨多個由 Rust 專案中不同團隊負責的元件（例如 T-cargo 負責 `cargo test`，這是大多數使用者最主要的接觸點；T-libs 負責 libtest；T-rustdoc 負責 doctests 等）。這使得建立統一願景並協調各方努力以實現該願景變得更加困難。然而，目前並沒有任何單一團隊從整體角度專注於測試的全貌。與此同時，這個領域中有許多廣為人知的需求和功能請求，都缺乏明確的負責人來推動工作完成。

舉例來說，長期以來一直有人要求在穩定版 Rust 上提供額外的測試輸出格式，例如 JSON（[#49359]）和 JUnit。雖然其中部分功能在 Nightly Rust 中作為不穩定特性提供，但在 [Rust 1.70.0](https://blog.rust-lang.org/2023/06/01/Rust-1.70.0.html) 中，修復了一個錯誤，使得不穩定的測試特性（如 `cargo test -- --format json`）必須使用 nightly 工具鏈，與其他不穩定特性的要求一致。這導致部分編輯器/IDE 和 CI 相關工具發生損壞，因為它們一直依賴先前的行為以程式化方式取得測試資料，而在過去 5 年中幾乎沒有任何進展（[#49359]）。

此外，改進測試體驗的興趣也日益增長，例如[更好的 CI 整合][ci]，以及對自訂測試框架和測試套件的更好支援等請求（例如 [#2318]）。

新的 Testing 團隊旨在建立全面的願景，並對這些領域提供專注的關注。

[#49359]: https://github.com/rust-lang/rust/issues/49359
[#50297]: https://github.com/rust-lang/rust/issues/50297
[#2318]: https://github.com/rust-lang/rfcs/pull/2318
[ci]: (https://internals.rust-lang.org/t/pre-rfc-implementing-test-binary-list-format-json-for-use-by-ide-test-explorers-runners/18308)

### 使命與職責
[mission]: #mission

此團隊將主要專注於迭代測試撰寫與分析體驗、`cargo test`，以及為 CI 或 IDE 等外部工具啟用整合點和功能。

待解決的議題範例：
- [穩定化對程式化（JSON）測試輸出的支援](https://github.com/rust-lang/rust/issues/49359)
- [cargo nextest](https://nexte.st/) 的哪些部分可以穩定化？
- 隨著測試框架的普及（例如 [rstest]、[trybuild]、[trycmd]、[cargo_test_support]、[criterion]），是否有潛在需求可以加以解決？

### 與其他團隊的關係

鑑於上述跨專案的廣泛範疇，Testing 團隊需要與許多其他團隊建立協作關係，在概念上它是 Libs 和 Dev Tools 團隊的子團隊。

rust-lang/team 儲存庫目前不支援雙親子團隊的表示方式，因此目前 Testing 團隊將主要隸屬於 Dev Tools 團隊。

T-devtools：這將是主要的頂層父團隊。

**T-cargo**：這是兄弟團隊，T-testing 需要與其合作，類似於與 T-rustfmt、T-clippy 等的合作方式。

**T-rustdoc**：這是兄弟團隊，若 doctest 的執行方式需要任何變更，T-testing 可能需要與其協調。

**T-IDEs and Editors**：這是兄弟團隊，T-testing 可能需要與其協調，以了解 IDE/編輯器在整合測試相關功能方面的需求。

**T-libs**：這將是第二個/次要的頂層父團隊，因為他們最終負責 libtest。

### 流程

在願景和方向的決策上，T-testing 將使用標準的 FCP 流程。在處理 `cargo test` 時，T-testing 將遵循 [T-cargo 的流程](https://doc.crates.io/contrib/team.html#decision-process)；在處理 libtest 時，遵循 T-libs 的流程。對於任何新開發的 crate 和函式庫，我們將遵循 [T-cargo 的流程](https://doc.crates.io/contrib/team.html#decision-process)。

### 成員資格

團隊成員應負責引導測試相關討論並對 FCP 進行投票。團隊成員資格與日常程式碼貢獻無關，但貢獻有助於累積相關經驗，並展現符合團隊成員資格的特質。

成員資格考量的資格條件包括：

- 此人是否具備判斷何時需要更大範圍共識的能力？
- 此人是否了解 `cargo test` 和 libtest 中向下相容性的限制，並在擴展相容性限制時保持謹慎？

任何人可透過請求審查或由現有成員提名來成為 Testing 團隊的成員。新成員的加入須獲得全體團隊成員的一致同意。團隊負責人或另一位團隊成員還需向協調團隊確認，對擬議的團隊成員不存在任何疑慮。

團隊負責人負責安排和主持團隊會議，並由團隊成員以共識方式選出。

Testing 團隊的初始成員為：
- 負責人：Caleb Cartwright（@calebcartwright）
- Ed Page（@epage）
- Weihang Lo（@weihanglo）
- Scott Schafer（@Muscraft）
- Thom Chiovoloni（@thomcc）

### 缺點

提議的 Testing 團隊與其他 Rust 團隊（例如 Types 團隊）有些相似之處，即它可能使特定問題的所有權變得複雜和模糊。例如，將有兩個團隊處理 `cargo test`，兩個團隊處理 libtest。

### 理由與替代方案

- 這可以是工作組而非團隊。然而，我們認為 [Types 團隊 RFC 中闡述的理由][team-not-wg] 同樣適用於此。這裡需要的是專注推動工作完成並承擔相關維護工作的持續努力，而非一個提出建議的短期計劃。
- Testing 團隊可以是雙親子團隊，但以 Libs 團隊作為主要親團隊。然而，我們認為 Dev Tools 是更合適的主要親團隊，因為 Testing 團隊的管轄範圍將遠超過 libtest。
- Testing 團隊可以是單親子團隊。我們認為與多個頂層團隊之間的重疊過多，不適合作為單親子團隊。
- 我們可以什麼都不做，既不組建新的子團隊，也不組建新的工作組。這將延續現狀，並很可能導致上述重點領域持續停滯/缺乏進展。


[team-not-wg]: https://rust-lang.github.io/rfcs/3254-types-team.html#why-a-team-and-not-a-working-group-what-is-the-difference-between-those-anyway
[rstest]: https://crates.io/crates/rstest
[trybuild]: https://crates.io/crates/trybuild
[trycmd]: https://crates.io/crates/trycmd
[cargo_test_support]: https://doc.rust-lang.org/nightly/nightly-rustc/cargo_test_support/
[criterion]: https://crates.io/crates/criterion
