> 本文為 [RFC 1415](https://rust-lang.github.io/rfcs/1415-trim-std-os.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2015-12-18
- RFC PR: [rust-lang/rfcs#1415](https://github.com/rust-lang/rfcs/pull/1415)
- Rust Issue: [rust-lang/rust#31549](https://github.com/rust-lang/rust/issues/31549)

## 摘要
[summary]: #summary

將 `std::os::$platform::raw` 中的型別別名與結構體棄用，改以基於特徵的存取器取代，這些存取器回傳 Rust 型別，而非等價的 C 型別別名。

## 動機
[motivation]: #motivation

[RFC 517][io-reform] 提出了標準函式庫中 `raw` 模組的願景，用於將各種 Rust 型別降階為其對應的平台等價物。例如，`fs::Metadata` 結構體可以降階為底層的 `sys::stat` 結構體。這樣做的理由是透過公開從作業系統取得的所有底層資料，使外部構建抽象成為可能。

[io-reform]: https://github.com/rust-lang/rfcs/blob/master/text/0517-io-os-reform.md

然而，此策略遇到了一些問題：

* 對於某些 libc 結構體，例如 `stat`，實際上並不存在唯一的標準定義。例如，在 32 位元 Linux 上，`stat` 的定義會根據是否啟用 [LFS][lfs]（透過 `-D_FILE_OFFSET_BITS` 巨集）而有所不同。這意味著若 std 將這些 `raw` 型別標榜為「與 libc FFI 相容」，在所有情況下實際上並不正確！
* 精密地公開底層原始介面（例如[從 `&fs::Metadata` 取得 `&stat`][std-as-stat]）使得隨時間推移更改實作變得困難。目前，32 位元 Linux 標準函式庫[未使用 LFS 函式][std-no-lfs]，因此無法開啟超過 4GB 的檔案。然而，要修正這個問題，需要[更改 `stat` 結構體][libc-stat-change]，可能難以實現。
* `raw` 模組中的特徵擴展試圖在所有平台上回傳 `libc` 別名型別，例如 [`DirEntryExt::ino`][std-ino] 回傳 `ino_t` 型別。`ino_t` 型別被宣稱為與 libc 的 `ino_t` 型別 FFI 相容，但並非所有平台都以 `ino_t` 型別儲存 `dirent` 中的 `d_ino` 欄位。例如在 Android 上，[`ino_t` 的定義][android-ino_t]為 `u32`，但[實際儲存的值卻是 `u64`][android-d_ino]。這意味著在 Android 上，我們實際上是在靜默地截斷回傳值！

[lfs]: http://users.suse.com/~aj/linux_lfs.html
[std-as-stat]: https://github.com/rust-lang/rust/blob/29ea4eef9fa6e36f40bc1f31eb1e56bf5941ee72/src/libstd/sys/unix/fs.rs#L81-L92
[std-no-lfs]: https://github.com/rust-lang/rust/issues/30050
[std-ino]: https://github.com/rust-lang/rust/blob/29ea4eef9fa6e36f40bc1f31eb1e56bf5941ee72/src/libstd/sys/unix/fs.rs#L192-L197
[libc-stat-change]: https://github.com/rust-lang-nursery/libc/blob/2c7e08c959e599ca221581b1670a9ecbbeac2dcb/src/unix/notbsd/linux/other/b32/mod.rs#L28-L71
[android-d_ino]: https://github.com/rust-lang-nursery/libc/blob/2c7e08c959e599ca221581b1670a9ecbbeac2dcb/src/unix/notbsd/android/mod.rs#L50
[android-ino_t]: https://github.com/rust-lang-nursery/libc/blob/2c7e08c959e599ca221581b1670a9ecbbeac2dcb/src/unix/notbsd/android/mod.rs#L11

隨著時間推移，公開 libc 那些有些雜亂的細節，也使標準函式庫本身變得有些混亂。然而，公開此功能（例如能夠存取所有欄位）確實非常有用！本 RFC 提議調整 `std::os::*::raw` 中擴展的設計，使其允許與今日相同程度的資訊公開，同時切斷一些 libc 與 std 之間的聯繫，給我們更多自由來更改這些實作細節，並在奇怪的平台上繞過問題。

## 詳細設計
[design]: #detailed-design

首先，`std::os::*::raw` 中的所有型別和型別別名都將被棄用。例如 `stat`、`ino_t`、`dev_t`、`mode_t` 等都將被棄用（建議改用 `libc` crate 中的定義）。注意，C 整數型別 `c_int` 及其同類不會被棄用。

其次，所有現有的擴展特徵將停止回傳平台特定的型別別名（例如 `DirEntryExt::ino` 函式）。除非能 100% 確定位元數已足夠，否則它們將一律回傳 `u64`。這將改善跨平台的一致性，並避免 Android 所遭遇的截斷問題。此外，這使 std 無需處理任何奇怪的 FFI 相容性問題，若值被傳回 C 時，則將此問題推給 libc crate 本身處理。

`std::os::*::fs::MetadataExt` 的 `as_raw_stat` 方法將被棄用，取而代之的是新增函式來存取底層 `stat` 結構體的所有相關欄位。這意味著現在每個平台都將有一個特徵來公開所有這些資訊。另請注意，所有方法都將根據上述修改，可能回傳 `u64`。

透過這些對 `std::os::*::raw` 包含內容及其定義方式的修改，應能輕鬆調整現有實作，確保值以無損的方式傳輸。然而，這些更改既是破壞性更改，也無法立即修復諸如在 Linux 上使用 LFS 之類的錯誤：

* 例如 `let a: ino_t = entry.ino()` 這樣的程式碼將會中斷，因為 `ino()` 函式將回傳 `u64`，但 `ino_t` 的定義在所有平台上可能不是 `u64`。
* 32 位元 Linux 上的 `stat` 結構體本身仍然使用 32 位元欄位（例如它並不映射到 libc 中的 `stat64`）。

為了解決這些問題，可以對平台特定模組進行更廣泛的修改。所有型別別名都可以切換為 `u64`，而在 Linux 上，`stat` 結構體可以簡單地重新定義為 `stat64`（同時保留相同的名稱）。然而，這將明確意味著 **std::os::raw 不再與 C 的 FFI 相容**。

不過，這種破壞性更改可以在棄用訊息中清楚地說明。此外，這符合 std 的[破壞性更改政策][api-evolution]，因為局部的 `as` 轉型應該是修補跨 Rust 版本中斷程式碼所需的全部操作。

[api-evolution]: https://github.com/rust-lang/rfcs/blob/master/text/1105-api-evolution.md

## 缺點
[drawbacks]: #drawbacks

如上所述，嚴格來說，本 RFC 是一個破壞性更改。預計不會有太多程式碼中斷，但目前沒有資料支持這一點。

在所有情況下都回傳 `u64` 在某些情況下可能令人困惑，因為它與底層 C 型別在有無符號性以及大小方面可能差異很大。將其轉換回適當型別存在繁瑣的風險，但理論上存取這些原始欄位的情況相當罕見，因為 std 主要應公開各個欄位的跨平台存取器。

## 替代方案
[alternatives]: #alternatives

* 可以修改 std 中 raw 模組的文件，說明其中包含的型別故意與 FFI 不相容，並且今日可以保留相同的結構體，將所有型別重寫為若本 RFC 實作後它們本應具有的值。例如，Android 上的 `ino_t` 將更改為 `u64`，而 32 位元 Linux 上的 `stat` 將更改為 `stat64`。然而，這樣做之後，不清楚我們為什麼還要保留所有 C 命名和結構體。

* 除了破壞現有功能外，還可以新增新的存取器和型別來取得型別的「無損」版本。例如，可以在 `DirEntryExt` 上新增一個回傳 `u64` 的 `ino64` 函式，對於 `stat` 可以新增 `as_raw_stat64`。然而，這將強制 `Metadata` 儲存兩個不同的 `stat` 結構體，而實際上這樣做導致的破壞性可能足夠小，不值得付出這麼大的代價。

## 未解決的問題
[unresolved]: #unresolved-questions

* 幾乎總是回傳 `u64` 的政策是否太嚴格？是否應允許 `mode_t` 之類的型別明確作為 `i32`？是否至少應嘗試始終保留符號？
