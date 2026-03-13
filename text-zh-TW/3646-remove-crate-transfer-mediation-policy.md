> 本文為 [RFC 3646](https://rust-lang.github.io/rfcs/3646-remove-crate-transfer-mediation-policy.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `remove_crate_transfer_mediation_policy`
- Start Date: 2024-05-24
- RFC PR: [rust-lang/rfcs#3646](https://github.com/rust-lang/rfcs/pull/3646)
- Rust Issue:

## Summary
[summary]: #summary

[crates.io 套件所有權政策目前規定](https://crates.io/policies#package-ownership)：

> 如果您希望接管一個套件，我們要求您先嘗試直接聯繫當前所有者。如果當前所有者同意，
> 他們可以將您新增為該 crate 的所有者，然後您可以在必要時移除他們。如果當前所有者
> 無法聯繫上，或未公開任何聯絡資訊，crates.io 團隊可能會介入協助調解所有權移轉的流程。

crates.io 團隊希望移除該段落的最後一句，並停止嘗試調解 crate 的所有權移轉。

## Motivation
[motivation]: #motivation

隨著 crates.io 上的 crate 數量持續增長，實際上已被棄置的 crate 數量也隨之增加，
我們收到的支援請求也越來越多——這些請求要求我們嘗試聯繫 crate 所有者，詢問他們
是否願意移轉其 crate。處理這些請求耗費大量時間，而且往往並不成功。crates.io 團隊
希望將時間花在網站開發上，而非提供這項 crate 調解服務。

## Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

如果有人希望使用目前已被占用的 crate 名稱，而他們尋找當前所有者聯絡資訊或嘗試
獲得回應的努力均未成功，他們將需要為自己的 crate 選擇一個不同的名稱。任何要求
crates.io 團隊進行調解的請求都將被拒絕。

## Drawbacks
[drawbacks]: #drawbacks

部分原本可以在 crates.io 團隊協助下完成的 crate 移轉將無法實現，這可能導致生態系統
中出現不必要的更替——使用者原本可以繼續使用演進後的既有 crate，卻不得不尋找並切換
至新的 crate。目前尚不清楚成功移轉的數量是否足以證明 crates.io 團隊所花費時間的
代價是值得的。

## Rationale and alternatives
[rationale-and-alternatives]: #rationale-and-alternatives

### 直接透過 crates.io 網站請求所有權

另一個方案是，crates.io 可以在網站上建立一套機制，讓某位使用者能夠在不暴露電子郵件
地址的情況下向另一位使用者請求 crate 的所有權。然而，這需要相當大量的設計工作和複雜
的實作，以防止濫用——例如一群人同時請求移轉同一個 crate，作為騷擾的手段。這樣的工程
投入最好花費在其他地方。

此外，目前使用者是否同意被任何 crates.io 的使用者聯繫，也尚不明確。
[隱私政策](https://foundation.rust-lang.org/policies/privacy-policy/#crates.io) 目前
規定：

> 我們（Rust 基金會與 crates.io 團隊）僅會使用您的電子郵件地址來就您的帳號事宜與您聯繫。

鑑於這種模糊性，我們認為任何聯絡功能都需要採用選擇加入（opt-in）的方式，這將進一步
限制其潛在效用。

### 為 crate 所有權裁決設立獨立委員會

[eRFC #2614](https://github.com/rust-lang/rfcs/pull/2614) 曾提議設立一個獨立委員會，
以對 crate 所有權相關事宜作出裁決。然而，隨著請求數量增加，這個委員會最終也將面臨
與現在相同的頻寬不足和倦怠問題。

## Prior art
[prior-art]: #prior-art

- [PyPI](https://pypi.org/) 依據 [PEP 541](https://peps.python.org/pep-0541/) 制定了相關政策，但[他們無法跟上請求的數量](https://github.com/pypi/support/issues?q=is%3Aissue+is%3Aopen+pep+541)。
- [npm 有一套爭議解決流程](https://docs.npmjs.com/policies/disputes)，但[「因特定名稱缺乏活動而提出的爭議請求不適用此流程」](https://docs.npmjs.com/policies/disputes#when-not-to-use-this-process)。

## Unresolved questions
[unresolved-questions]: #unresolved-questions

- 目前無已知問題

## Future possibilities
[future-possibilities]: #future-possibilities

- 目前無已知方向
