> 本文為 [RFC 0526](https://rust-lang.github.io/rfcs/0526-fmt-text-writer.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-12-30
- RFC PR: [rust-lang/rfcs#526](https://github.com/rust-lang/rfcs/pull/526)
- Rust Issue: [rust-lang/rust#20352](https://github.com/rust-lang/rust/issues/20352)

## 摘要

透過移除任意的 `write` 方法，改以 `write_str` 方法取代，從而靜態強制 `std::fmt` 模組只能產生有效的 UTF-8 資料。

## 動機

目前約定俗成地認為，`format!` 等巨集以及 `Show` 的實作只會產生有效的 UTF-8 資料。然而這並非靜態強制執行的。因此，`.to_string()` 方法在回傳 `String` 之前必須執行 `str::is_utf8` 檢查。

這個 `str::is_utf8` 檢查目前是格式化子系統中[耗費最多成本的部分之一][bench1]，而通常情況下它只是一個多餘的檢查。

[bench1]: https://gist.github.com/alexcrichton/162a5f8f93062800c914

此外，靜態強制執行「`Show` 只處理有效 Unicode」這一慣例是可行的，因此應該探索這樣做的可能性。

## 詳細設計

`std::fmt::FormatWriter` 特徵將重新定義為：

```rust
pub trait Writer {
    fn write_str(&mut self, data: &str) -> Result;
    fn write_char(&mut self, ch: char) -> Result {
        // default method calling write_str
    }
    fn write_fmt(&mut self, f: &Arguments) -> Result {
        // default method calling fmt::write
    }
}
```

與現有特徵相比，有幾項主要差異：

* 名稱依照 [RFC 356][rfc356] 更改為 `Writer`
* `write` 方法的參數從 `&[u8]` 改為 `&str`。
* 新增了 `write_char` 方法。

[rfc356]: https://github.com/rust-lang/rfcs/blob/master/text/0356-no-module-prefixes.md

`Formatter` 結構上對應的方法也將一併調整以符合這些簽名。

此 API 的核心理念在於 `Writer` 特徵只操作 Unicode 資料。`write_str` 方法在靜態層面強制了 UTF-8 性，而使用 `write_char` 同樣如此，因為 `char` 只能是有效的 Unicode 碼位。

有了這個特徵定義，`Vec<u8>` 的 `Writer` 實作將被移除（注意這*並非* `io::Writer` 的實作），改以直接在 `String` 上實作。`.to_string()` 方法（以及 `format!`）將隨之修改，直接寫入 `String`，完全繞過之後的所有 UTF-8 有效性檢查。

這項變更[已在我的分支中實作][branch]，並且如預期般，[基準測試數字在處理較大文字時有所改善][bench2]。

[branch]: https://github.com/alexcrichton/rust/tree/fmt-text
[bench2]: https://gist.github.com/alexcrichton/182ccef5d8c2583a2423

請注意，實作變更的一個重要點是：對任意 `io::Writer` 呼叫 `write!` 仍然有效，因為它依舊只是位元組的接收端。本 RFC 所概述的變更只會影響 `Show` 及其他格式化特徵的實作。從範例實作可以看出，對標準函式庫其餘部分的影響相當有限。

## 缺點

本 RFC 的前一個版本曾[因故暫緩][rfc57]，但此版本在泛型 `TextWriter` 支援方面的野心小得多。目前 `fmt::Writer` 的設計刻意保持保守。

[rfc57]: https://github.com/rust-lang/rfcs/pull/57

目前有一些使用案例會將 `&mut Formatter` 解讀為 `&mut Writer`，例如 `Json` 的 `Show` 實作。這在本倉庫之外無疑也被廣泛使用，會破壞所有依賴舊版 `FormatWriter` 二進位功能的使用者。

## 替代方案

另一個針對效能問題的可能解決方案是在 `Formatter` 上設置一個 `unsafe` 旗標，用以表示只有有效的 UTF-8 資料被寫入，若所有格式化子部分都設置了此旗標，則可假設資料為 UTF-8。一般而言，依賴 `unsafe` API 比依賴型別系統「純粹」度較低。

`fmt::Writer` 特徵也可以改放在 `io::TextWriter` 位置，以強調其與 I/O 未來可能的關聯，不過目前並沒有具體計劃來發展這些關聯。

## 未解決的問題

* 目前尚不清楚 `fmt::Writer` 需要在多大程度上與 `io::Writer` 及各種介面卡/緩衝區互動。例如，若要使用 `fmt::Writer`，就必須自行實作 `BufferedWriter`。
