> 本文為 [RFC 1048](https://rust-lang.github.io/rfcs/1048-rename-soft-link-to-symlink.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `rename_soft_link_to_symlink`
- Start Date: 2015-04-09
- RFC PR: [rust-lang/rfcs#1048](https://github.com/rust-lang/rfcs/pull/1048)
- Rust Issue: [rust-lang/rust#24222](https://github.com/rust-lang/rust/pull/24222)

## 摘要

將 `std::fs::soft_link` 棄用，改以平台專屬版本取代：
`std::os::unix::fs::symlink`、`std::os::windows::fs::symlink_file`，以及
`std::os::windows::fs::symlink_dir`。

## 動機

Windows Vista 引入了建立符號連結（symbolic link）的能力，目的是為了
[提供與從 Unix 移植之應用程式的相容性](https://msdn.microsoft.com/en-us/library/windows/desktop/aa365680%28v=vs.85%29.aspx)：

> 符號連結的設計旨在協助從 UNIX 作業系統遷移並提升應用程式相容性。
> Microsoft 已將其符號連結的行為實作得與 UNIX 連結相同。

然而，Windows 上的符號連結與 Unix 家族作業系統上的符號連結行為差異頗大，
一般來說無法假設在一個平台上可運作的程式碼在另一個平台上也能正常運作。
在 Unix 家族作業系統上，符號連結可以指向目錄或檔案，而指向哪一種類型是在
解析到實際檔案時才決定的。在 Windows 上，你必須在建立符號連結時就指定它
指向的是檔案還是目錄。

此外，Windows 上任意的行程並不被允許建立符號連結；你需要擁有
[特定的權限][1] 才能這樣做；而在 Unix 上，一般使用者就可以建立符號連結，
任何額外的安全性原則（例如 [Grsecurity][2]）通常是限制應用程式是否
能夠跟隨符號連結，而非限制使用者是否能建立它們。

[1]: https://technet.microsoft.com/en-us/library/cc766301%28WS.10%29.aspx
[2]: https://en.wikibooks.org/wiki/Grsecurity/Appendix/Grsecurity_and_PaX_Configuration_Options#Linking_restrictions

因此，在 Windows 上需要有辦法區分這兩種操作，但這種區分在 Unix 上毫無意義，
而且任何處理 Windows 符號連結的程式碼都需要依賴適當的權限，
或是有某種方式取得適當的權限，這些都相當依賴特定平台。

這兩個事實意味著，任意處理符號連結的程式碼在 Windows 和 Unix 之間
具有可攜性的可能性很低。與其試圖在單一 API 下同時支援兩者，
不如提供平台專屬的 API，讓可攜性問題在檢視程式碼時就更加一目瞭然。

此外，目前的名稱 `soft_link` 相當不標準。在 rust-lang/rfcs#517 被拆分的某個時間點，
`std::fs::symlink` 被更名為 `sym_link`，再更名為 `soft_link`。

這個新名稱令人感到意外，而且不容易找到。在調查了多個不同平台和語言之後，
每一個都使用 `symlink`、`symbolic_link`，或這些詞的駝峰式命名變體來稱呼
等效的 API。在所有找到的正式文件中，無論是 Windows 還是各種類 Unix 平台，
在敘述文字中都一律使用「symbolic link」這個詞。

以下是我在各種平台、函式庫和語言中找到的此功能名稱：

* [POSIX/Single Unix Specification](http://pubs.opengroup.org/onlinepubs/009695399/functions/symlink.html): `symlink`
* [Windows](https://msdn.microsoft.com/en-us/library/windows/desktop/aa365680%28v=vs.85%29.aspx): `CreateSymbolicLink`
* [Objective-C/Swift](https://developer.apple.com/library/ios/documentation/Cocoa/Reference/Foundation/Classes/NSFileManager_Class/index.html#//apple_ref/occ/instm/NSFileManager/createSymbolicLinkAtPath:withDestinationPath:error:): `createSymbolicLinkAtPath:withDestinationPath:error:`
* [Java](https://docs.oracle.com/javase/7/docs/api/java/nio/file/Files.html): `createSymbolicLink`
* [C++ (Boost/draft standard)](http://en.cppreference.com/w/cpp/experimental/fs): `create_symlink`
* [Ruby](http://ruby-doc.org/core-2.2.0/File.html): `symlink`
* [Python](https://docs.python.org/2/library/os.html#os.symlink): `symlink`
* [Perl](http://perldoc.perl.org/functions/symlink.html): `symlink`
* [PHP](https://php.net/manual/en/function.symlink.php): `symlink`
* [Delphi](http://docwiki.embarcadero.com/Libraries/XE7/en/System.SysUtils.FileCreateSymLink): `FileCreateSymLink`
* PowerShell 沒有官方版本，但有幾個社群 cmdlet（[一個範例](http://stackoverflow.com/questions/894430/powershell-hard-and-soft-links/894651#894651)、[另一個範例](https://gallery.technet.microsoft.com/scriptcenter/New-SymLink-60d2531e)）命名為 `New-SymLink`

「soft link」這個詞，可能是相對於「hard link」（硬連結）的對比，
在非正式描述中很常見，但幾乎都是以括號補充替代詞的形式出現，
例如「a symbolic link (or soft link)」。我找不到任何正式文件或 API
在 Rust 以外使用這個詞。

選擇 `soft_link` 這個名稱是為了比 `symbolic_link` 更短，
同時不使用像 `symlink` 這樣特定於 Unix 的術語，以避免偏向某個平台。
然而，根據上述證據，它作為此概念或 API 的正式名稱並無任何先例。

此外，即使在 Windows 上，用於表示符號連結的 [reparse point 標籤][3]
名稱也是 `IO_REPARSE_TAG_SYMLINK`。

[3]: https://msdn.microsoft.com/en-us/library/windows/desktop/aa365511%28v=vs.85%29.aspx

如果你在 Google 搜尋「[windows symbolic link](https://www.google.com/search?q=windows+symbolic+link&ie=utf-8&oe=utf-8)」或「[windows soft link](https://www.google.com/search?q=windows+soft+link&ie=utf-8&oe=utf-8)」，
許多找到的文件在介紹概念後都會開始使用「symlink」，
因此這似乎是全名的相當通用的縮寫，即使是在 Windows 開發者和使用者之間也是如此。

## 詳細設計

將 `std::fs::soft_link` 移至 `std::os::unix::fs::symlink`，並建立
`std::os::windows::fs::symlink_file` 和 `std::os::windows::fs::symlink_dir`，
以適當的參數呼叫 `CreateSymbolicLink`。

保留一個已棄用的相容性包裝器 `std::fs::soft_link`，根據平台分別包裝
`std::os::unix::fs::symlink` 或 `std::os::windows::fs::symlink_file`
（因為這是 `std::fs::soft_link` 目前的行為，即建立一個檔案符號連結）。

## 缺點

這在 1.0.0 beta 期間棄用了一個穩定的 API，留下了一個額外的包裝器。

## 替代方案

* 提供跨平台的 `symlink` 和 `symlink_dir`，在 Unix 上行為相同，在 Windows 上行為不同。
  這樣做的缺點是存在隱性的相容性風險；在 Unix 上使用 `symlink` 可以正常運作的程式碼，
  在 Windows 上可能會悄然失敗，因為建立了錯誤類型的符號連結可能會成功，
  但一旦另一種類型的目標檔案被建立後，它可能就無法被正確解析。
* 提供一個跨平台的 `symlink`，在 Windows 上自動偵測目標的類型。
  但這並非總是可行的，因為建立懸空（dangling）符號連結是合法的。
* 讓 `symlink`、`symlink_dir` 和 `symlink_file` 全部跨平台，
  其中第一個根據目標檔案類型進行分派，後兩個在呼叫時若目標檔案類型不符則 panic。
  同樣，這並非總是可行的，因為建立懸空符號連結是合法的。
* 與其在 Windows 上使用兩個獨立的函式，可以在 Windows 上使用一個額外的參數
  來指定要建立的連結類型；例如 `symlink("a", "b", FILE_SYMLINK)` 對比
  `symlink("a", "b", DIR_SYMLINK)`。然而，讓 `symlink` 在 Unix 和 Windows 上
  擁有不同的參數數量可能會令人困惑，而且由於只有這兩種選擇，
  使用兩個獨立的函式似乎是更簡單的解決方案。

命名慣例的其他選擇包括：

* 維持現狀：`soft_link`
* rust-lang/rfcs#517 的原始提案：`sym_link`
* 完整名稱：`symbolic_link`

第一個選擇對於來自 Windows 或 Unix 的人來說都不直觀，
是一個讓所有人都不滿意的折衷方案。

`sym_link` 與互補的 `hard_link` 函式稍微更一致，
且將「sym link」視為兩個獨立的詞在某些以 Windows 為目標的 API（Delphi 和一些觀察到的 PowerShell cmdlet）中有一些先例。
然而，我沒有找到任何其他使用蛇形命名法（snake case）的 API 這樣做，
也只有少數幾個 Windows 專用的 API 在駝峰式命名中使用它；
大多數用法偏好使用單詞「symlink」而非兩個詞的「sym link」作為縮寫。

完整名稱 `symbolic_link` 與 API 的其餘大部分相比略顯冗長，
但明確清晰，且是各地在敘述文字中描述此概念時所使用的詞，
因此不應該偏向任何一個平台。然而，與所有其他建立檔案或目錄的操作
（`open`、`create`、`create_dir` 等）不同，它是一個名詞，而非動詞。
用作動詞時，應稱為「symbolically link」，但在 API 的脈絡中聽起來相當奇怪：
`symbolically_link("a", "b")`。另一方面，「symlink」可以同時作為名詞或動詞使用。

可以在上述任何讀起來像名詞的形式前加上 `create_` 前綴，
例如 `create_symlink`、`create_sym_link`、`create_symbolic_link`。
這進一步增加了冗長性，雖然這與 `create_dir` 一致；你可能還需要
將 `hard_link` 重新命名為 `create_hard_link` 以保持一致性，
而這對於幾乎沒有收益的改動來說似乎引入了大量的變動和額外的冗長，
因為 `symlink` 和 `hard_link` 本身已經可以作為動詞使用。
如果選擇這個方向，那麼 Windows 版本就需要命名為 `create_file_symlink` 和
`create_dir_symlink`（或使用 `sym_link` 或 `symbolic_link` 的變體）。

## 未解決的問題

如果我們現在在 beta 週期早期棄用 `soft_link`，在 1.0.0 之前
直接移除它而非棄用是否可以接受？這樣可以避免一個永久穩定卻已棄用的 API 從一開始就存在。
