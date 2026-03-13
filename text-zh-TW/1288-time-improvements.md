> 本文為 [RFC 1288](https://rust-lang.github.io/rfcs/1288-time-improvements.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `time_improvements`
- Start Date: 2015-09-20
- RFC PR: [rust-lang/rfcs#1288](https://github.com/rust-lang/rfcs/pull/1288)
- Rust Issue: [rust-lang/rust#29866](https://github.com/rust-lang/rust/issues/29866)

## 摘要

本 RFC 提出數個新型別及相關 API，用於在 Rust 中處理時間。主要的新型別為 `Instant`，用於處理保證單調遞增的時間；以及 `SystemTime`，用於處理單一系統上跨行程的時間（通常在內部以自某個紀元起算的秒數表示）。

## 動機

本 RFC 的主要動機是充實一組更完整的 API，用於表示時間點與時間長度。

基於本 RFC 將探討的各種原因，與時間相關的 API 相當容易出錯，並存在許多程式設計師意料之外的注意事項。

Rust 的 API 傾向於透過介面揭露這類注意事項，以幫助程式設計師了解並處理邊緣案例。然而，不夠符合人體工學的 API 反而可能妨礙這個目標。

本 RFC 試圖在「揭露常見陷阱並幫助程式設計師處理邊緣案例」與「避免設置過多障礙以致有用的注意事項反被忽視」之間取得平衡。

從整體層面來看，本 RFC 涵蓋與時間相關的兩個概念：

* 時間點（Instants）：某個特定時刻
* 時間長度（Durations）：兩個時間點之間的時間量

我們希望能對這些時間點進行一些基本操作：

* 比較兩個時間點
* 在一個時間點上加上一段時間
* 從一個時間點減去一段時間
* 將一個時間點與「現在」比較，以得知已過去的時間

然而，在嘗試定義這些型別和操作時，會遇到一些問題。

首先，除了使用系統 API 建立且保證單調遞增的時間點（因為它們是在單一行程內建立，或在上次開機後建立）之外，時間點並不具有單調性。一個簡單的例子是：若一個程式依序建立兩個檔案，它不能假設第二個檔案的建立時間晚於第一個檔案的建立時間。

這是因為 NTP（網路時間協定）可以任意更改系統時鐘，甚至**讓時間倒流**。這種時間旅行意味著「系統時間軸」並非連續且單調的，而這正是程式設計師在撰寫涉及機器時間的程式碼時非常容易忘記的事情。

本設計試圖幫助程式設計師避免這種「時間旅行」所帶來的一些最嚴重且意料之外的後果。

---

閏秒無法預測，這意味著不可能可靠地將一定秒數加到以人類日期和時間表示的特定時刻上（「從 2015-09-20 午夜起算的 100 萬秒後」）。

這也意味著看似簡單的概念（例如「1 分鐘」）根據使用方式不同會有不同的注意事項。與閏秒相關的注意事項會造成真實世界的程式錯誤，因為閏秒非常罕見，程式設計師幾乎不會將「12:00:60」視為有效的時間。

某些看似簡單的操作在所有情況下可能都不合理。例如，將「1 年」加到 2012 年 2 月 29 日會得到 2013 年 2 月 29 日，但這不是一個有效的日期。將「1 個月」加到 2015 年 8 月 31 日會得到 2015 年 9 月 31 日，這也不是一個有效的日期。

某些人類對時間長度的描述，例如「1 個月又 35 天」，本身就沒有意義；而「1 個月又 5 天」這樣的描述在進行運算時則具有模糊的意義（是先加 1 個月再加 5 天，還是相反？）。

基於這些原因，本 RFC 不嘗試定義包含年、日或月欄位的人類可讀時間長度型別。這樣的時間長度型別在進行運算時將很難使用，且需要難以記憶的排序規則。

基於這些原因，本 RFC 不提議與人類概念的日期和時間相關的 API。本 RFC 刻意保持與此類擴充功能的向前相容性。

---

最後，許多**接受** `Duration` 的 API 只能對正值做出有意義的處理。例如，一個逾時 API 不會知道如何等待負數量的時間才逾時。即使不考慮程式碼錯誤的可能性，系統時鐘時間旅行的問題也意味著程式設計師經常產生他們意料之外的負值時間長度，而自由接受負值時間長度的 API 只會讓錯誤進一步蔓延。

因此，本 RFC 做出了一些簡化假設，這些假設可以隨著時間推移透過額外的型別或進一步的 RFC 來放寬：

本 RFC 提供便利的方法，用於從較大的時間單位（分鐘、小時、天）構建 `Duration`，但為它們取了類似 `Duration.from_standard_hour` 這樣的名稱。一個「標準小時」始終等於 3600 秒，不論閏秒如何。

本 RFC 提供預期會產生正值 `Duration` 的 API，並期望像逾時這樣的 API 也接受正值 `Duration`（這也是 Rust 標準函式庫目前的做法）。這些 API 幫助程式設計師發現系統時鐘時間旅行的可能性，並明確地處理錯誤，或至少避免將問題傳播到其他 API（透過使用 `unwrap`）。

本 RFC 將單調時間（`Instant`）與源自系統時鐘的時間（`SystemTime`）分離，後者必須考慮時間旅行的可能性。這讓與單調時間相關的方法可以沒有注意事項，而處理系統時鐘則有更多回傳 `Result` 的方法。

本 RFC 不嘗試定義行事曆 DateTime 的型別，也不直接處理時區問題。

## 提案

### 型別

```rust
pub struct Instant {
  secs: u64,
  nanos: u32
}

pub struct SystemTime {
  secs: u64,
  nanos: u32
}

pub struct Duration {
  secs: u64,
  nanos: u32
}
```

#### Instant

`Instant` 是代表時間點的型別中最簡單的一個。它代表一個不透明（不可序列化！）的時間戳記，保證在與另一個 `Instant` 比較時具有單調性。

> 在此脈絡中，單調性意味著在真實世界時間中較晚建立的時間戳記，永遠不會小於較早建立的時間戳記。

`Duration` 型別可以與 `Instant` 搭配使用，這些操作不具有通常與時間相關的注意事項。

* 將一個 `Duration` 加到一個 `Instant`，產生一個新的 `Instant`
* 比較兩個 `Instant`
* 從較晚的 `Instant` 減去較早的 `Instant`，產生一個 `Duration`
* 詢問自某個 `Instant` 起已過去的時間量，產生一個 `Duration`

詢問自給定 `Instant` 起已過去的時間量是一個非常常見的操作，保證產生正值 `Duration`。當正確使用時，詢問較早和較晚 `Instant` 之間的差值也會產生正值 `Duration`。

本設計並不假設負值 `Duration` 永遠無用，而是認為 `Duration` 最常見的用途不需要負值。與其要求每個接受 `Duration` 的 API 在收到負值時產生 `Err`（或 `panic!`），本設計針對廣泛實用的正值 `Duration` 進行最佳化。

```rust
impl Instant {
  /// Returns an instant corresponding to "now".
  pub fn now() -> Instant;

  /// Panics if `earlier` is later than &self.
  /// Because Instant is monotonic, the only time that `earlier` should be
  /// a later time is a bug in your code.
  pub fn duration_from_earlier(&self, earlier: Instant) -> Duration;

  /// Panics if self is later than the current time (can happen if a Instant
  /// is produced synthetically)
  pub fn elapsed(&self) -> Duration;
}

impl Add<Duration> for Instant {
  type Output = Instant;
}

impl Sub<Duration> for Instant {
  type Output = Instant;
}

impl PartialEq for Instant;
impl Eq for Instant;
impl PartialOrd for Instant;
impl Ord for Instant;
```

為了方便起見，`Duration` 增加了幾個新的建構子。由於任何大於秒的單位都有與閏秒相關的注意事項，所有的建構子都使用「標準」單位。例如，「標準分鐘」是 60 秒，而「標準小時」是 3600 秒。

「標準」術語來自 [JodaTime][joda-time-standard]。

[joda-time-standard]: http://joda-time.sourceforge.net/apidocs/org/joda/time/Duration.html#standardDays(long)

```rust
impl Duration {
  /// a standard minute is 60 seconds
  /// panics if the number of minutes is larger than u64 seconds
  pub fn from_standard_minutes(minutes: u64) -> Duration;

  /// a standard hour is 60 standard minutes
  /// panics if the number of hours is larger than u64 seconds
  pub fn from_standard_hours(hours: u64) -> Duration;

  /// a standard day is 24 standard hours
  /// panics if the number of days is larger than u64 seconds
  pub fn from_standard_days(days: u64) -> Duration;
}
```

#### SystemTime

**此型別不應用於行程內的時間戳記，例如基準測試（benchmark）中使用的時間戳記。**

`SystemTime` 代表本機上源自系統時鐘（以 UTC 表示）的時間。例如，它用於表示檔案系統上的 `mtime`。

`SystemTime` 最重要的注意事項是它**不具有單調性**。這意味著你可以先儲存一個檔案到檔案系統，再儲存另一個檔案，**而第二個檔案的 `mtime` 可能早於第一個檔案**。

> **這意味著在真實時間中發生在另一個操作之後的操作，可能有更早的 `SystemTime`！**

實際上，大多數程式設計師不會想到系統時鐘的這種「時間旅行」，一旦這個錯誤假設在系統中蔓延就會導致奇怪的錯誤。

本設計試圖在錯誤蔓延之前，幫助程式設計師捕捉這類最嚴重的錯誤（意料之外的**時間倒流**）。

```rust
impl SystemTime {
  /// Returns the system time corresponding to "now".
  pub fn now() -> SystemTime;

  /// Returns an `Err` if `earlier` is later
  pub fn duration_from_earlier(&self, earlier: SystemTime) -> Result<Duration, SystemTimeError>;

  /// Returns an `Err` if &self is later than the current system time.
  pub fn elapsed(&self) -> Result<Duration, SystemTimeError>;
}

impl Add<Duration> for SystemTime {
  type Output = SystemTime;
}

impl Sub<Duration> for SystemTime {
  type Output = SystemTime;
}

// An anchor which can be used to generate new SystemTime instances from a known
// Duration or convert a SystemTime to a Duration which can later then be used
// again to recreate the SystemTime.
//
// Defined to be "1970-01-01 00:00:00 UTC" on all systems.
const UNIX_EPOCH: SystemTime = ...;

// Note that none of these operations actually imply that the underlying system
// operation that produced these SystemTimes happened at the same time
// (for Eq) or before/after (for Ord) than the other system operation.
impl PartialEq for SystemTime;
impl Eq for SystemTime;
impl PartialOrd for SystemTime;
impl Ord for SystemTime;

impl SystemTimeError {
    /// A SystemTimeError originates from attempting to subtract two SystemTime
    /// instances, a and b. If a < b then an error is returned, and the duration
    /// returned represents (b - a).
    pub fn duration(&self) -> Duration;
}
```

與 `Instant` 設計的主要差異在於，即使產生某個 `SystemTime` 的操作在真實時間中發生於過去，也無法確定該 `SystemTime` 是否在過去。

---

###### 說明性範例：

若一個程式請求代表某個檔案 `mtime` 的 `SystemTime`，然後寫入一個新檔案並請求其 `SystemTime`，它可能預期第二個 `SystemTime` 晚於第一個。

使用 `duration_from_earlier` 將提醒程式設計師「時間旅行」是可能發生的，並讓處理該情況變得容易。一如往常，程式設計師可以在原型階段使用 `.unwrap()` 來避免立即處理邊緣案例，同時保留一個提醒——這個邊緣案例是可能發生的。

## 缺點

本 RFC 定義了兩個新的時間描述型別，並假設第三個型別來完善整體圖像。乍看之下，擁有三個不同的時間處理 API 可能顯得過於複雜。

然而，只能向前推進的時間與可以向前或向後移動的時間之間存在顯著差異。以自某個紀元起算的數字表示的時間與以人類術語表示的時間之間也存在顯著差異。

因此，本 RFC 選擇明確呈現這些差異，允許人體工學且無注意事項地使用單調時間，並在處理可以前後移動的時間時設置一個小小的緩衝。

## 替代方案

一個替代設計是嘗試使用單一統一的時間型別。不這樣做的理由已在「缺點」一節中說明。

另一個可能的替代方案是允許時間點之間自由進行數學運算，而非提供比較較晚時間點與較早時間點的操作。

實際上，絕大多數**接受** `Duration` 的 API 期望只有正值的 `Duration`，因此將一個時間從另一個時間中減去的程式碼通常需要正值 `Duration`。

這個問題在使用 `SystemTime` 時尤為嚴重，因為「自我建立這個檔案以來已過去多少時間」這樣的問題可能回傳負值 `Duration`！

本 RFC 試圖在負值 `Duration` 產生的地方捕捉相關錯誤，而不是要求所有**接受** `Duration` 的 API 都防範負值。

由於 `Ord` 在 `SystemTime` 和 `Instant` 上均有實作，因此可以先比較兩個任意時間點，然後可靠地使用 `duration_from_earlier` 來獲得正值 `Duration`。

## 未解決的問題

本 RFC 將與人類日期和時間表示相關的型別留給未來的提案處理。
