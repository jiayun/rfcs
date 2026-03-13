> 本文為 [RFC 2044](https://rust-lang.github.io/rfcs/2044-license-rfcs.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: license_rfcs
- Start Date: 2017-06-26
- RFC PR: [rust-lang/rfcs#2044](https://github.com/rust-lang/rfcs/pull/2044)
- Rust Issue: [rust-lang/rust#43461](https://github.com/rust-lang/rust/issues/43461)

## 摘要
[summary]: #summary

為 Rust RFCs 儲存庫引入雙重 MIT/Apache2 授權條款的轉移，要求所有新貢獻須遵循此授權，並請求先前的貢獻者同意採用新授權。

## 免責聲明
[disclaimer]: #disclaimer

本 RFC 並非由律師撰寫，因此其推論可能有誤。

## 動機
[motivation]: #motivation

目前，Rust RFCs 儲存庫處於未明確指定開放原始碼授權的狀態。

RFCs 儲存庫目前的法律基礎是來自 [Github 服務條款][Github ToS]`*` 的「授予其他使用者的授權」：

```
Any Content you post publicly, including issues, comments, and contributions to other Users' repositories, may be viewed by others. By setting your repositories to be viewed publicly, you agree to allow others to view and "fork" your repositories (this means that others may make their own copies of your Content in repositories they control).

If you set your pages and repositories to be viewed publicly, you grant each User of GitHub a nonexclusive, worldwide license to access your Content through the GitHub Service, and to use, display and perform your Content, and to reproduce your Content solely on GitHub as permitted through GitHub's functionality.
```

這些條款或許足以在 Github 上展示 RFCs 儲存庫，但它限制了貢獻與使用，甚至帶來了風險。

Github 服務條款授權僅適用於透過 Github 服務進行的複製。假設 Github 服務在未來某個時間點停止，且沒有合法的後繼服務提供替代服務，RFCs 可能就無法再被重新發佈。

其次，有些公司制定了相關政策，限制其員工在目前狀態下向 RFCs 儲存庫貢獻。

第三，Rust 有可能經歷標準化過程並產生描述該語言的規範性文件。此類文件的作者可能希望引用 RFCs 中的文字。

第四，Rust 專案的精神是開放原始碼，而目前的條款不符合任何主流的開放原始碼定義。

`*`：Github 服務條款採用 [創用 CC 姓名標示授權](https://creativecommons.org/licenses/by/4.0/) 授權。

[Github ToS]: https://help.github.com/articles/github-terms-of-service/#5-license-grant-to-other-users

## 詳細設計
[design]: #detailed-design

本 RFC 合併後，所有新的 RFC 將被要求採用 MIT/Apache2 雙重授權。這包括目前[正在考慮合併][considered for merging]的 RFC。

`README.md` 應加入說明，要求對此儲存庫的所有貢獻須採用新授權條款。

由於授權需要 RFC 創作者的同意，將在 rust-lang/rfcs 上建立一個 Issue，列出過去的所有貢獻者，請求每位貢獻者同意其貢獻採用上述條款授權。

關於此儲存庫中的非 RFC 檔案，目標是讓它們也獲得授權，而不僅限於 RFC 本身。因此，應請求貢獻者授權其對此儲存庫的*所有*貢獻，而非僅限於 RFC 檔案，且對此儲存庫的*所有*新貢獻都應被要求採用新條款授權。

[considered for merging]: https://github.com/rust-lang/rfcs/pulls

## 如何推廣此做法
[how-we-teach-this]: #how-we-teach-this

建立的 Issue 應 @-提及所有曾貢獻的 Github 使用者，為每位過去的貢獻者產生通知。

此外，本 RFC 合併後，所有在佇列中的 RFC 都將在其 Github PR 中收到留言，並被要求在其 RFC 檔案頂部加入版權聲明段落。

`README.md` 中的說明應告知新 PR 的作者，其貢獻所適用的授權條款。

## 缺點
[drawbacks]: #drawbacks

這會帶來額外的異動，並 ping 一大批人，他們可能不樂見此事。

## 替代方案
[alternatives]: #alternatives

或許可以選擇其他更適合文字內容的授權，例如 CC-BY 授權。然而，RFC 中經常包含程式碼片段，這些程式碼片段可能會被用於 rust-lang/rust，同樣地，RFC 也可能希望引用 rust-lang/rust 中的程式碼片段。CC-BY 授權或許允許此類共享，但也可能帶來複雜性。

此外，[swift-evolution](https://github.com/apple/swift-evolution) 儲存庫同樣採用 Apache 授權。

也許像這樣的事情不需要 RFC。然而，RFC 1636 為非技術性 RFC 提供了先例。此外，這個問題已存在多年，卻遲遲未有任何行動。若本 RFC 因過於瑣碎或離題而被關閉，但相關問題確實得到了處理，作者認為這仍是一次成功的嘗試。

## 先前討論的連結

* https://github.com/rust-lang/rfcs/issues/1259
* https://github.com/rust-lang/rust/issues/25664
* https://internals.rust-lang.org/t/license-the-rfcs-repo-under-the-cc-by-4-0-license/3870

## 待解決問題
[unresolved]: #unresolved-questions

不屬於著作權保護範圍的瑣碎貢獻是否應特殊處理？這最好在個案基礎上決定，且僅在貢獻者沒有回應或不同意新授權條款後才進行處理。
