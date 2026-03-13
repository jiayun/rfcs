> 本文為 [RFC 1040](https://rust-lang.github.io/rfcs/1040-duration-reform.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: duration
- Start Date: 2015-03-24
- RFC PR: [rust-lang/rfcs#1040](https://github.com/rust-lang/rfcs/pull/1040)
- Rust Issue: [rust-lang/rust#24874](https://github.com/rust-lang/rust/issues/24874)

## 摘要

本 RFC 建議將一個範疇縮減版的 `Duration` 型別穩定化，使其適合與各種需要逾時 (timeout) 的系統呼叫互通操作。它不穩定化 `Duration` 中大量具有細微注意事項的轉換方法，其目的是未來能更全面地重新審視這些轉換。

## 動機

「時間」有許多不同的概念，每種概念都有其不同的注意事項，也都可以針對其使用領域設計出最佳的人因工程。本提案專注於其中一個特定概念：以高精度單位表示的一段時間長度。

最終，有許多時間概念值得建立完整的 API。使用熱門 Java 時間函式庫 [JodaTime][joda-time] 的術語：

* `Duration`：一段時間長度，以高精度單位描述。
* `Period`：以人類可讀的方式描述的時間長度（「5 分鐘 27 秒」），只能相對於某個時間點解析成 `Duration`。
* `Instant`：以自某個紀元 (epoch) 起算的 `Duration` 表示的某個時間點。

[joda-time]: http://www.joda.org/joda-time/

閏秒、每月天數和閏年等人為複雜因素，以及 NTP 調整等機器複雜因素，使這些概念及其完整 API 比乍看之下更為複雜。本提案專注於設計足以用作逾時的 `Duration`，將其他時間概念留給未來的提案處理。

---

在大多數情況下，此型別用於溝通的系統 API 要麼使用 `timespec`（`u64` 秒加上 `u32` 奈秒），要麼接受以毫秒為單位的逾時值（Windows 上為 `u32`）。

> 例如，[`GetQueuedCompletionStatus`][iocp-ms-example] 是 Windows IOCP API 中的主要 API 之一，它接受一個 `dwMilliseconds` 參數，型別為 [`DWORD`][msdn-dword]，即 `u32`。部分 Windows API 使用「ticks」或 100 奈秒為單位。

[iocp-ms-example]: https://msdn.microsoft.com/en-us/library/windows/desktop/aa364986%28v=vs.85%29.aspx
[msdn-dword]: https://msdn.microsoft.com/en-us/library/cc230318.aspx

鑑於此，本提案有兩個主要目標：

* 定義一個可描述跨平台 API 的可移植逾時的型別
* 描述當一個較大的 `Duration` 被傳入不接受如此大逾時值的 API 時應如何處理

一般而言，本提案認為降低逾時的精確度（若只支援毫秒則捨去奈秒精確度）以及截斷非常大的逾時值是可接受的。

本提案保留現有 `Duration` 中的兩個欄位：

* `u64` 的秒數
* `u32` 的額外奈秒精確度

以毫秒定義的逾時 API 將截斷超過 `u32::MAX` 毫秒的 `Duration`，並降低奈秒欄位的精確度。

> `u32` 毫秒可支援超過 45 天的逾時。

未來支援更廣泛的 [Durations][joda-duration] API、[Period][joda-period] 和 [Instant][joda-instant] 型別，以及這些型別之間的強制轉換的 API，都將是本 RFC 相容的後續工作。

[joda-duration]: http://www.joda.org/joda-time/key_duration.html
[joda-period]: http://www.joda.org/joda-time/key_period.html
[joda-instant]: http://www.joda.org/joda-time/key_instant.html

## 詳細設計

`Duration` 表示以奈秒精確度計量的一段時間。它包含 `u64` 的秒數以及額外的 `u32` 奈秒。不存在負數 `Duration` 的概念。

> 負數 `Duration` 對許多可能希望接受 `Duration` 的 API 來說沒有意義，這意味著所有此類 API 都需要決定面對負數 `Duration` 時該怎麼做。因此，本提案專注於 `Duration` 的主要使用情境，在這些情境中，無號型別能消除許多注意事項和歧義。

```rust
pub struct Duration {
  secs: u64,
  nanos: u32 // may not be more than 1 billion
}

impl Duration {
    /// create a Duration from a number of seconds and an
    /// additional nanosecond precision. If nanos is one
    /// billion or greater, it carries into secs.
    pub fn new(secs: u64, nanos: u32) -> Timeout;

    /// create a Duration from a number of seconds
    pub fn from_secs(secs: u64) -> Timeout;

    /// create a Duration from a number of milliseconds
    pub fn from_millis(millis: u64) -> Timeout;

    /// the number of seconds represented by the Duration
    pub fn secs(self) -> u64;

    /// the number of additional nanosecond precision
    pub fn nanos(self) -> u32;
}
```

當 `Duration` 與期望 `u32` 毫秒的系統 API 搭配使用時，`Duration` 的精確度會被粗化至毫秒，且數值會被截斷至 `u32::MAX`。

一般而言，本 RFC 假設逾時 API 允許假性喚醒 (spurious wakeup)（例如參見 [pthread_cond_timedwait][pthread_cond_timedwait]，「Spurious wakeups from the pthread_cond_timedwait() or pthread_cond_wait() functions may occur」）。

[pthread_cond_timedwait]: http://pubs.opengroup.org/onlinepubs/009695399/functions/pthread_cond_timedwait.html

`Duration` 實作了：

* `Add`、`Sub`、`Mul`、`Div`，這些運算在應用於 `secs` 欄位時遵循 `u64` 的溢位和下溢規則（特別是，若結果為負數，`Sub` 會 panic）。奈秒必須小於 10 億且大於或等於 0，並進位到 `secs` 欄位。
* `Display`，以秒、毫秒和奈秒（若大於 0）列印。例如，一個 `Duration` 會被表示為 `"15 seconds, 306 milliseconds, and 13 nanoseconds"`
* `Debug`、`Ord`（以及 `PartialOrd`）、`Eq`（以及 `PartialEq`）、`Copy` 和 `Clone`，這些都是自動衍生 (derive) 的。

本提案目前不包含從 `weeks`、`days`、`hours` 或 `minutes` 實例化 `Duration` 的機制，因為這些單位各有其注意事項。特別是，閏秒的存在意味著只有在相對於特定起始點時，才能正確理解這些單位。

Java 中的 Joda-Time 函式庫在[其文件][joda-period-confusion]中對此問題有很好的說明：

[joda-period-confusion]: http://www.joda.org/joda-time/key_period.html

> Joda-Time 中的 duration 表示以毫秒計量的時間長度。duration 通常從 interval 中取得。Duration 是非常簡單的概念，其實作也很簡單。它們沒有年表 (chronology) 或時區，**且僅由毫秒時長組成。**

> Joda-Time 中的 period 表示以欄位定義的時間長度，例如 3 年 5 個月 2 天 7 小時。這與 duration 的不同之處在於，它在毫秒方面是不精確的。**period 只能透過指定其相對的時間點（包括年表和時區）才能解析為精確的毫秒數**。

簡而言之，這是說人們預期「23:50:00 + 10 分鐘」等於「00:00:00」，但除非知道確切的起始點以便考慮閏秒，否則無法確定這是否成立。

為了解決這個混淆，Joda-Time 的 Duration 有諸如 `standardDays`/`toStandardDays` 和 `standardHours`/`toStandardHours` 這樣的方法，這些方法旨在向使用者表明毫秒數是基於一個小時的標準毫秒數，而不是「小時」的通俗概念。

這樣的方式可能適用於 Rust，但本 RFC 刻意將範疇限制在沒有重大取捨的領域，以便讓最小化的解決方案能更快推進。

本提案不包含從 `Duration` 取得毫秒數的方法，因為毫秒數可能超過 `u64`，屆時必須決定是回傳 `Option`、panic，還是等待標準的大數 (bignum) 支援。為了將本提案限制在設計直觀的 API，本提案暫緩此方法。

## 缺點

本提案的主要缺點是它比現有的 `Duration` API 精簡得多。然而，此 API 對於逾時來說已相當足夠，且沒有現有 `Duration` API 的注意事項。

## 替代方案

我們可以穩定化現有的 `Duration` API。然而，它有許多嚴重的注意事項：

* 上述關於它所支援的部分單位的注意事項。
* 它支援將 `Duration` 轉換為微秒或奈秒數。由於這無法可靠地完成，這些方法回傳 `Option`，而需要將 `Duration` 轉換為奈秒的 API 必須重新暴露 `Option`（人因工程不佳）或 panic。
* 更一般而言，它的 API 介面相當龐大，幾乎每個方法都有一些注意事項，需要研究清楚才能穩定化。

---

我們也可以包含許多從其他單位轉換為 `Duration` 的便利 API。本提案假設其中一些便利方法最終會被加入。然而，每種便利方法的設計都存在歧義，因此不包含在本初始提案中。

---

最後，我們可以避免任何逾時 API，在標準函式庫中一律使用毫秒。然而，這有兩個缺點。

第一，它不允許我們在支援的系統上表示更高精確度的逾時。

第二，雖然本提案尚未包含便利方法，但它假設一旦設計空間被更充分地探索，未來應加入一些便利方法。從一個簡單的型別開始，給了我們成長的空間。

## 未解決的問題

* 我們應該實作所有列出的特徵 (trait) 嗎？還是其他的？
