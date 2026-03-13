> 本文為 [RFC 0240](https://rust-lang.github.io/rfcs/0240-unsafe-api-location.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-10-07
- RFC PR: [rust-lang/rfcs#240](https://github.com/rust-lang/rfcs/pull/240)
- Rust Issue: [rust-lang/rust#17863](https://github.com/rust-lang/rust/issues/17863)

## 摘要

這是一份*慣例 RFC*，用於確立 `unsafe` API 相對於其所操作的型別的位置，以及 `raw` 子模組的使用方式。

簡要摘要如下：

* Unsafe API 應在與 safe API 相同的情況下，成為方法或靜態函式。

* `raw` 子模組應僅用於*定義*明確的低階表示。

## 動機

許多資料結構提供 unsafe API，用於避免檢查或直接操作其（否則為私有的）內部表示。例如，`string` 提供：

* `String` 上的 `as_mut_vec` 方法，提供字串的 `Vec<u8>` 視圖。此方法讓操作字串的位元組表示變得容易，但也因此允許違反 utf8 的保證。

* 一個 `raw` 子模組，包含許多自由函式，例如 `from_parts`，可從原始指標表示建構 `String` 實例；`from_utf8` 的變體實際上不檢查 utf8 有效性，以此類推。其統一主題是：這些函式都避免檢查某些關鍵的不變條件（invariant）。

問題在於，目前沒有明確/一致的準則來說明哪些 API 應以方法/靜態函式的形式與型別關聯，哪些應放在 `raw` 子模組中。兩種形式都出現在標準函式庫中。

## 詳細設計

提議的慣例如下：

* 當一個 unsafe 函式/方法明確與某個型別「相關」時（作為建構、解構或修改該型別值的方式），它應該是該型別上的方法或靜態函式。這與 safe 函式/方法的放置慣例相同。因此，像 `string::raw::from_parts` 這樣的函式，將成為 `String` 上的靜態函式。

* `raw` 子模組應僅用於*定義*低階型別/表示（以及其上的方法/函式）。在高階型別和低階型別之間轉換的方法，應直接提供在高階型別上。範例：`core::raw`、`sync::raw`。

其優點為：

* *人體工學（Ergonomics）*。只需擁有該型別的值（或對靜態函式而言，匯入該型別），即可輕鬆存取 unsafe API。

* *一致性與簡潔性*。unsafe API 的放置規則與 safe API 相同。

此處的觀點是：將 API 標記為 `unsafe` 已足以阻止在一般情況下使用它們；不需要再透過放入獨立模組來進一步區分它們。

此外，還有一些命名慣例，用於搭配 unsafe 靜態函式和方法：

* 當一個 unsafe 函式/方法是某個 safe API 的未檢查變體時，應使用 `_unchecked` 後綴來標示。

  例如，`String` 模組應同時提供 `from_utf8` 和 `from_utf8_unchecked` 建構子，後者實際上不檢查 utf8 編碼。`string::raw::slice_bytes` 和 `string::raw::slice_unchecked` 函式應合併為字串上的單一 `slice_unchecked` 方法，既不檢查邊界，也不檢查 utf8 邊界。

* 當一個 unsafe 函式/方法產生或消耗某個資料結構的低階表示時，API 名稱中應包含 `raw`。具體而言，`from_raw_parts` 是用於從指標表示等方式建構值的典型名稱。

* 否則，*考慮*使用能暗示 API 為何 unsafe 的名稱。在某些情況下，例如 `String::as_mut_vec`，適用其他更強的慣例，而簽名上的 `unsafe` 限定符（加上 API 文件）就已足夠。

給定型別的 unsafe 方法和靜態函式，應放在定義該型別的模組末尾的獨立 `impl` 區塊中；這將確保它們在 rustdoc 中被分組顯示。（感謝 @lilyball 的建議。）

## 缺點

這些慣例的一個潛在缺點是，模組的文件將充斥著鮮少使用的 `unsafe` API，而 `raw` 子模組方式則能整齊地將這些 API 分組。但 rustdoc 可以輕易更改為預設隱藏或分離 `unsafe` API，而在此期間，`impl` 區塊分組應有所幫助。

更具體地說，將 unsafe 建構子放在 `raw` 中使其非常容易找到。但通常的 `from_` 慣例，加上上述建議的命名慣例，即使建構子直接作為靜態函式提供，也應相當容易找到。

更廣泛地說，這些慣例賦予 `unsafe` API 與 safe API 更平等的地位。這是否是一個*缺點*，取決於您對 unsafe 程式設計地位的看法。但在技術層面上，關鍵點在於 API 已標記為 `unsafe`，因此使用者仍然必須主動選擇使用它們。*編者按：從我的角度來看，低階/unsafe 程式設計是重要的支援目標，既然它本身是需要主動選擇的，就沒有理由在人體工學上加以懲罰。*

## 替代方案

有幾個替代方案：

* 與其直接將 unsafe API 作為方法/靜態函式提供，不如將它們分組到單一擴充特徵（extension trait）中。例如，`String` 型別可以搭配一個 `StringRaw` 擴充特徵，提供操作原始字串表示的 API。這樣可以清楚地將 unsafe API 分組，同時仍以方法/靜態函式的形式提供它們，並允許通過 `use std::string::StringRaw` 等方式輕鬆匯入。另一方面，這仍然進一步懲罰了原始 API（超出將其標記為 `unsafe` 的範疇），而鑑於 rustdoc 可以輕鬆提供 API 分組，其確切好處並不明確。

* （[@lilyball 的建議](https://github.com/rust-lang/rfcs/pull/240#issuecomment-55635468)）：

  > 對於建構型別值時不檢查一個或多個不變條件的函式，使用 `raw`。

  其優點是容易找到這類忽略不變條件的函式。缺點是它們的人體工學較差，因為必須單獨匯入或通過冗長的路徑引用：

  ```rust
  // 比較人體工學：
  string::raw::slice_unchecked(some_string, start, end)
  some_string.slice_unchecked(start, end)
  ```

* @lilyball 的另一個建議是保留 `raw` 子模組的基本結構，但使用關聯型別來改善人體工學。詳細資訊（以及優缺點的討論）見[此評論](https://github.com/rust-lang/rfcs/pull/240/files#r17572875)。

* 使用 `raw` 子模組將*所有*低階表示的操作集中在一起。`std` 中目前沒有模組這樣做；現有模組在 `raw` 中提供一些自由函式，在外部提供一些 unsafe 方法，沒有明確的驅動原則。將*所有東西*移入 `raw` 子模組中的自由函式，其人體工學相當差。

## 未解決的問題

`core::raw` 模組提供了公開表示等同於數個內建和函式庫型別（box、閉包、切片等）的結構體。目前尚不清楚此模組的名稱，或其內容的位置，是否應因本 RFC 而改變。該模組是一個特殊情況，因為它所處理的型別並非都有對應的模組/型別宣告——因此，將其相關決定留給 API 穩定化流程可能就已足夠。
