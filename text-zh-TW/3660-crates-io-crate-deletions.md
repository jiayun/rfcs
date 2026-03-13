> 本文為 [RFC 3660](https://rust-lang.github.io/rfcs/3660-crates-io-crate-deletions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2024-06-20
- RFC PR: [rust-lang/rfcs#3660](https://github.com/rust-lang/rfcs/pull/3660)

## 摘要

本 RFC 提議一套機制，讓 crate 作者在特定條件下得以從 crates.io 刪除其 crate。


## 動機

crate 作者可能基於多種原因希望從 crates.io 刪除 crate：

* 不小心發布了某個 crate。
* 想測試 crates.io 的功能。
* 發布了不打算公開的內容。
* 想要重新命名一個 crate。（重新命名套件的唯一方式是以新名稱重新發布）

目前的 [crates.io 使用政策](https://crates.io/policies) 規定：

> 為了盡可能維持 registry 的不可變性，crate 擁有者無法自行刪除 crate。

這項限制對於已發布一段時間且被廣泛使用的 crate 而言是合理的，但上述情境顯示，允許 crate 作者自行刪除 crate 是有正當需求的，而不必每次都聯絡 crates.io 團隊。

為了讓使用者的流程更加便利，同時減輕 crates.io 團隊處理此類支援請求的工作量，我們提議將現有的非正式規則整理成正式政策，允許 crate 作者在特定條件下自行刪除其 crate（詳見下文）。


## 提案

我們提議允許 crate 作者在以下條件下從 crates.io 刪除其 **crate**：

* 該 crate 發布時間不超過 72 小時，
* 或同時符合下列所有條件：
  * 該 crate 只有一位擁有者，
  * 該 crate 未被 crates.io 上的任何其他 crate 所依賴（即沒有反向依賴），
  * 該 crate 每個發布月份的下載次數均少於 100 次。

此 crate 擁有者操作將透過一個新的 API 端點啟用：

- `DELETE /api/v1/crates/:crate_id`


## 缺點

> 為什麼我們*不*應該這樣做？

本提案的主要缺點是會讓 crates.io registry 的不可變性降低。
如果某個 crate 被刪除，而有其他非發布於 crates.io 的專案依賴了它，可能會造成混亂。
然而，我們相信所提出的條件已足夠嚴格，加上額外的下載次數門檻，可以在實際情況中防止這種狀況發生。


## 理由與替代方案

> 為什麼這個設計在所有可能的設計中是最佳選擇？

本提案的設計基於 crates.io 團隊目前用來判斷是否刪除 crate 的非正式規則。
這些規則源自 npm registry 的類似政策（詳見下文）。
我們相信所提出的條件既能防止誤刪，又能在合理情境下允許 crate 作者刪除其 crate。

> 曾考慮過哪些其他設計，以及不選擇它們的理由？

我們曾考慮不限制反向依賴的數量，但由於這會使套件索引處於不一致的狀態，因此我們決定要求該 crate 沒有反向依賴。
像 [npm 上的 `everything` 套件](https://uncenter.dev/posts/npm-install-everything/) 這類情況無論如何都需要人工介入，因此我們決定維持嚴格的限制。

> 若不這樣做，會有什麼影響？

本提案的設計基於 crates.io 團隊目前用來判斷是否刪除 crate 或版本的非正式規則。若不實作本提案，我們將繼續仰賴 crates.io 團隊手動處理這些請求，既耗時又容易出錯。

## 先前技藝

### npm

本提案的主要靈感來自 npm registry，它對刪除套件和版本有類似的政策：

- https://docs.npmjs.com/policies/unpublish
- https://docs.npmjs.com/unpublishing-packages-from-the-registry

npm registry 起初採用更寬鬆的政策，但隨著時間推移不得不逐步收緊。
起初的政策允許套件擁有者隨時刪除其套件，但這導致了一些問題，[例如被其他套件依賴的套件遭到刪除](https://en.wikipedia.org/wiki/Npm_left-pad_incident)。
其政策後來修改為只允許在發布後 72 小時內刪除，[2020 年 1 月再次修改](https://blog.npmjs.org/post/190553543620/changes-to-npmunpublish-policy-january-2020)，允許在特定條件下於 72 小時視窗之外進行刪除。


### PyPI

Python 套件索引（PyPI）目前仍允許套件擁有者隨時刪除其套件（或已發布檔案的子集）。
PyPI 團隊的一位成員提議[停止允許從 PyPI 刪除任何內容](https://discuss.python.org/t/stop-allowing-deleting-things-from-pypi/17227)，原因與 npm registry 所面臨的問題相同。目前最新提議的規則集可在[此處](https://discuss.python.org/t/stop-allowing-deleting-things-from-pypi/17227/71)找到。

他們的提案同樣受到 npm registry 政策的啟發，但值得注意的是並未包含反向依賴限制。這似乎是因為 PyPI 目前可能未追蹤套件間的依賴關係，導致實作此限制較為困難。

### 其他

<https://discuss.python.org/t/stop-allowing-deleting-things-from-pypi/17227/59> 列出了其他套件 registry 及其刪除政策。


## 待解決問題

### 已刪除的 crate 名稱是否應被封鎖以防止重複使用？

封鎖的原因是防止他人以相同名稱重新發布 crate，這可能帶來潛在的安全問題。
不過，由於對下載次數和反向依賴有所限制，這種風險似乎較低。
允許他人重複使用這些名稱的好處是，可以將被搶注或佔位的 crate 名稱釋放回社群，而無需 crates.io 團隊手動介入。

npm registry 會封鎖已刪除套件的名稱 24 小時，禁止重複使用。


## 未來可能性

如果 crates.io 團隊發現所提出的限制過於嚴格或寬鬆，可以在未來調整這些限制。例如，可以根據提議規則集的實際運作情況來調整下載次數門檻。

一旦 crates.io 的後端更新以支援此功能，我們也可以考慮為 crate 擁有者新增一個 Web 介面，讓他們可以直接從 crates.io 網站刪除其 crate 和版本。同樣地，我們也可以為 `cargo` CLI 新增一個子命令，可以作為插件實作，或作為 `cargo` 主要程式碼庫的一部分。
