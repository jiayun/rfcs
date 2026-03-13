> 本文為 [RFC 2837](https://rust-lang.github.io/rfcs/2837-demote-apple-32bit.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `demote_apple_32bit`
- Start Date: 2019-12-10
- RFC PR: [rust-lang/rfcs#2837](https://github.com/rust-lang/rfcs/pull/2837)
- Rust Issue: [rust-lang/rust#67724](https://github.com/rust-lang/rust/issues/67724)

## 摘要
[summary]: #summary

本 RFC 提議將 `i686-apple-darwin` rustc 目標從 Tier 1 降級至 Tier 3，並將 `armv7-apple-ios`、`armv7s-apple-ios` 及 `i386-apple-ios` rustc 目標從 Tier 2 降級至 Tier 3。

## 動機
[motivation]: #motivation

Apple [公開宣布][macos-announcement] macOS 10.14 Mojave 是最後一個支援執行 32 位元二進位檔案的作業系統，而 macOS 10.15（及後續版本）完全禁止執行這類程式。距離最後一台 32 位元 Apple 硬體售出已有多年，因此提供 64 位元二進位檔案應能覆蓋大多數 macOS 使用者。

Apple [同樣宣布][ios-announcement] iOS 10 是最後一個支援執行 32 位元應用程式的版本，這些應用程式在 iOS 11 及更新版本上將完全無法執行。iPhone 5 和 iPhone 5C 之後的所有 iPhone 皆支援 64 位元應用程式，這意味著所有仍受支援的機型都能執行這類程式。

隨著棄用決定，Apple 自 Xcode 10 起移除了建置 32 位元二進位檔案的支援，這使得在專案 CI 上建置 rustc 本身變得更加困難（因為我們受限於仍提供 Xcode 9 的服務商）。

對於 Rust 團隊而言，持續為上游廠商已棄用的平台提供支援意義不大，尤其是這需要我們在基礎設施方面付出額外的努力。

[macos-announcement]: https://support.apple.com/en-us/HT208436
[ios-announcement]: https://developer.apple.com/documentation/uikit/app_and_environment/updating_your_app_from_32-bit_to_64-bit_architecture

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

在本 RFC 合併後的第一個發布版本，將是最後一個對 `i686-apple-darwin` 目標提供 Tier 1 支援、以及對 `armv7-apple-ios`、`armv7s-apple-ios` 和 `i386-apple-ios` 目標提供 Tier 2 支援的版本。此後的下一個版本將把這些目標降級至 Tier 3，這意味著將不再有官方建置版本，也不會再由 CI 進行測試。

本 RFC 合併後，將在 Rust 官方部落格發布一篇文章宣布此變更，以提醒這些目標的使用者注意降級一事。在最後一個提供 Tier 1 和 Tier 2 支援的版本發布公告，以及第一個提供 Tier 3 支援的版本發布公告中，也都會提及此次降級。

本 RFC **不**提議從程式碼庫中完全移除這些目標：那將由另一個專門針對這些目標的 RFC，或是定義 Tier 3 目標移除通用政策的 RFC 來決定。

一旦目標被降級至 Tier 3，在其他平台上已安裝這些目標的 `rust-std` 的使用者，在移除該目標之前將無法更新工具鏈。而以 Apple 32 位元編譯器作為主機平台的使用者，則將完全無法進行更新，因為不再有新的二進位工件可供使用。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

`i686-apple-darwin`、`armv7-apple-ios`、`armv7s-apple-ios` 和 `i386-apple-ios` 目標將從本 RFC 合併後的第二個發布版本起被視為 Tier 3。編譯器中支援這些目標的程式碼不會被移除，但我們不保證它能繼續正常運作。

以下 CI 建置器將被移除：

- `dist-i686-apple`
- `i686-apple`

此外，`armv7-apple-ios`、`armv7s-apple-ios` 和 `i386-apple-ios` 目標也將從 `dist-x86_64-apple` 建置器中移除。

## 缺點
[drawbacks]: #drawbacks

使用者可能依賴這些目標，而批准本 RFC 意味著他們將永遠停留在舊版編譯器上，除非他們自行建置編譯器並修復新版本中引入的迴歸問題。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

對 Apple 目標建置 32 位元二進位檔案的支援正隨時間逐漸萎縮：Apple 最新的 SDK 完全不支援建置這類檔案，而 CI 服務商也正逐步開始升級其最低支援的 SDK 版本：

* Azure Pipelines（rustc 目前使用的服務商）沒有任何關於 Xcode 9 何時將被棄用的公開資訊。
* GitHub Actions 完全不支援 Xcode 9。
* Travis CI 在 2018 年 7 月[棄用了早於 9.2 的 Xcode 版本][travis-ci-xcode-deprecation]。

若本 RFC 未獲接受，我們終將到達一個節點，屆時需要在金錢和時間上付出相當大的投資，才能繼續在 Apple 32 位元上進行建置。

[travis-ci-xcode-deprecation]: https://blog.travis-ci.com/2018-07-19-xcode9-4-default-announce

## 先前技藝
[prior-art]: #prior-art

專案內部沒有將 Tier 1 目標棄用至 Tier 3 的先例。

Go 語言正採取[與我們類似的做法][go-34749]，記錄了最後一個支援 Apple 32 位元的版本將是 Go 1.14（下一個版本），而對該目標的支援將在 Go 1.15 中被捨棄。

[go-34749]: https://github.com/golang/go/issues/34749

## 未解決的問題
[unresolved-questions]: #unresolved-questions

*無。*

## 未來可能性
[future-possibilities]: #future-possibilities

*無。*
