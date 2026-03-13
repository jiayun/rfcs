> 本文為 [RFC 0517](https://rust-lang.github.io/rfcs/0517-io-os-reform.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-12-07
- RFC PR: [rust-lang/rfcs#517](https://github.com/rust-lang/rfcs/pull/517)
- Rust Issue: [rust-lang/rust#21070](https://github.com/rust-lang/rust/issues/21070)

## 摘要
[Summary]: #summary

本 RFC 提議對 `std::io` 和 `std::os` 模組進行重大重新設計，以準備 API 穩定化。重新設計所針對的具體問題列於下方的[問題]一節，設計的核心思路則列於 [IO 願景]一節。

## RFC 結構說明

本 RFC 最初以單一整體式檔案發布，使得各部分難以分開討論。

現已將其拆分為一個骨架，涵蓋：(1) 問題陳述、(2) 整體願景與組織架構，以及 (3) `std::os` 模組。

RFC 的其他部分標記為 `(stub)`，將作為後續 PR 提交。

## 目錄
[Table of contents]: #table-of-contents
* [摘要]
* [目錄]
* [問題]
    * [原子性與 `Reader`/`Writer` 特徵]
    * [逾時]
    * [Posix 和 libuv 偏向]
    * [Unicode]
    * [stdio]
    * [過度高層的抽象]
    * [錯誤串鏈模式]
* [詳細設計]
    * [IO 願景]
        * [目標]
        * [設計原則]
            * [跨平台的含義]
            * [與系統層級 API 的關係]
            * [平台特定的選擇性啟用]
        * [提議的組織架構]
    * [修訂 `Reader` 和 `Writer`]
        * [Read]
        * [Write]
    * [字串處理]
        * [關鍵觀察]
        * [設計：`os_str`]
        * [未來展望]
    * [截止時間] (stub)
    * [分割串流與取消] (stub)
    * [模組]
        * [core::io]
            * [轉接器]
            * [自由函式]
            * [定位]
            * [緩衝]
            * [Cursor]
        * [std::io 外觀]
            * [錯誤]
            * [通道轉接器]
            * [stdin、stdout、stderr]
            * [列印函式]
        * [std::env]
        * [std::fs]
            * [自由函式]
            * [檔案]
            * [檔案種類]
            * [檔案權限]
        * [std::net]
            * [TCP]
            * [UDP]
            * [位址]
        * [std::process]
            * [Command]
            * [Child]
        * [std::os]
    * [其他細節]
        * [io 預載模組]
* [缺點]
* [替代方案]
* [未解決的問題]

## 問題
[Problems]: #problems

`io` 和 `os` 模組是 `std` 中最後需要穩定化的大型 API 介面。儘管這些模組提供的基本功能大致上是傳統的，但多年來 API 中出現了許多問題。本 RFC 在下方討論了最重要的問題。

本節僅涵蓋現有函式庫的具體問題；高層級的觀點請參見 [IO 願景]一節。

### 原子性與 `Reader`/`Writer` 特徵
[Atomicity and the `Reader`/`Writer` traits]: #atomicity-and-the-readerwriter-traits

`std::io` 最迫切——但也最微妙——的問題之一，是 `Reader` 和 `Writer` 特徵缺乏*原子性*。

例如，`Reader` 特徵提供了 `read_to_end` 方法：

```rust
fn read_to_end(&mut self) -> IoResult<Vec<u8>>
```

執行此方法可能涉及對底層 `read` 方法的多次呼叫。前幾次呼叫可能成功，但某次呼叫回傳 `Err`——例如 `TimedOut`，代表一個暫時性的問題。不幸的是，根據上述簽名，別無選擇，只能直接*捨棄這些資料*。

`Writer` 特徵存在更根本的問題，因為其主要方法 `write` 實際上可能涉及對底層系統的多次呼叫——若發生失敗，無法得知已寫入多少資料。

現有的阻塞式 API 都必須處理這個問題，Rust 可以且應該遵循現有的傳統做法。提議的解決方案請參見[修訂 `Reader` 和 `Writer`]。

### 逾時
[Timeouts]: #timeouts

`std::io` 模組透過 `set_timeout` 方法為幾乎所有 IO 物件支援「逾時」。在此設計中，每個 IO 物件（檔案、socket 等）都有一個可選的逾時與之關聯，而 `set_timeout` 會修改該關聯的逾時。所有後續的阻塞式操作都隱式受到此逾時的限制。

此 API 選擇存在兩個問題，一個是表面上的，另一個則更深層：

* 「逾時」[實際上是一個*截止時間*](https://github.com/rust-lang/rust/issues/15802)，應相應地命名。

* 有狀態的 API 可組合性差：將 IO 物件的可變參考傳遞給另一個函式時，截止時間可能已被更改。換句話說，API 的使用者很容易在無意間互相干擾。

提議的解決方案請參見[截止時間]。

### Posix 和 libuv 偏向
[Posix and libuv bias]: #posix-and-libuv-bias

目前的 `io` 和 `os` 模組最初是在 `librustuv` 提供 IO 支援時設計的，在某種程度上反映了 `libuv` 的能力和慣例——而 `libuv` 本身又大致基於 Posix。

因此，這些模組從跨平台的角度來看並不總是理想的，既有將 Windows 程式設計強行套入 Posix 模型的問題，也有提供在所有平台上實際上無法使用的 API 的問題。

這些模組歷史上也*完全沒有*提供平台特定的 API。

本 RFC 的目標之一是為 `std` 中的跨平台和平台特定 API 制定清晰且可擴充的策略。詳情請參見[設計原則]。

### Unicode
[Unicode]: #unicode

Rust 採用了 [utf8 everywhere](http://utf8everywhere.org/) 的字串處理方式。然而，在與平台 API 的邊界處，現實揭示了世界並非處處都是 UTF-8（甚至不是 Unicode）。

目前我們對平台 API 的處理策略是：假設它們可以接受或回傳 Unicode 字串（適當編碼），或是未解釋的位元組序列。遺憾的是，這種方式*並不*真正涵蓋所有平台需求，且目前的實作在人體工學上也不夠理想。（考慮 `os::getenv` 會引入替換字元（!），而 `os::getenv_as_bytes` 則產生 `Vec<u8>`；兩者都不理想。）

此主題在 [Path Reform RFC](https://github.com/rust-lang/rfcs/pull/474) 中有詳細討論，但本 RFC 在[字串處理]一節中給出了更通用的說明。

### `stdio`
[stdio]: #stdio

`stdio` 模組提供了對 `stdin`、`stdout` 和 `stderr` 的讀取器/寫入器存取，這是基本功能。然而，它*還*提供了更改「stdout」等的方法——但兩者之間毫無關聯！特別是，`set_stdout` 只影響 `println!` 等巨集使用的寫入器，而 `set_stderr` 則影響 `panic!`。

此模組需要澄清。詳細設計請參見 [std::io 外觀]和[移至其他位置的功能]。

### 過度高層的抽象
[Overly high-level abstractions]: #overly-high-level-abstractions

有幾個地方 `io` 對系統服務提供了高層次的抽象，卻未同時提供更直接存取服務的方式。例如：

* `Writer` 特徵的 `write` 方法——IO 的基石——實際上對應於對底層 IO 物件的無限次寫入呼叫。本 RFC 將 `write` 修改為遵循更標準的低層次做法；請參見[修訂 `Reader` 和 `Writer`]。

* 諸如 `TcpStream` 之類的物件是 `Clone`，這涉及相當多的支援基礎設施。本 RFC 更直接地解決了 `Clone` 試圖解決的問題；請參見[分割串流與取消]。

降低層次的動機在下方的[設計原則]中有所描述。

### 錯誤串鏈模式
[The error chaining pattern]: #the-error-chaining-pattern

`std::io` 模組有些與眾不同，因為其提供的大部分功能是透過幾個關鍵特徵（如 `Reader`）使用的，這些特徵反過來又「提升」到 `IoResult` 上：

```rust
impl<R: Reader> Reader for IoResult<R> { ... }
```

這種提升以及其他提升使得可以串鏈可能產生錯誤的 IO 操作，而無需顯式提及錯誤處理：

```rust
File::open(some_path).read_to_end()
                      ^~~~~~~~~~~ 可能產生錯誤
      ^~~~ 可能產生錯誤
```

這樣的串鏈結果要麼是結果的 `Ok`，要麼是第一個錯誤的 `Err`。

雖然這種模式在人體工學上非常方便，但它與我們不斷發展的錯誤處理策略（[互通](https://github.com/rust-lang/rfcs/pull/201)或 [try 區塊](https://github.com/rust-lang/rfcs/pull/243)）不太契合，且它是 `std` 中唯一遵循此模式的模組。

最終，我們希望能寫成：

```rust
File::open(some_path)?.read_to_end()
```

以利用 `FromError` 基礎設施，融入錯誤處理控制流，並為*所有* Rust API 提供良好的串鏈人體工學——同時透過 `?` 運算子讓這種處理稍微更顯式。（大致方向請參見 https://github.com/rust-lang/rfcs/pull/243 。）

在此期間，本 RFC 提議逐步廢棄 `IoResult` 的 `impl` 使用。這暫時需要使用 `try!`。

（注意：這可能會給在 1.0 正式版之前至少先落地基本的 `?` 而非今天的 `try!` 帶來一些額外壓力。）

## 詳細設計
[Detailed design]: #detailed-design

這裡有很多內容，因此 RFC 從高層次目標、原則和組織架構開始，然後依次說明各個相關模組。

### IO 願景
[Vision for IO]: #vision-for-io

Rust 的 IO 策略經歷了重大演變，從 `libuv` 風格的純綠色執行緒模型，到綠色/原生雙模型，再到現在的[純原生模型](https://github.com/rust-lang/rfcs/pull/230)。鑒於這段歷史，明確說明 `std::io` 的範疇內外是很值得的。

#### 目標
[Goals]: #goals

對於 Rust 1.0，目標是：

* 提供一個直接基於原生作業系統為原生執行緒提供的服務之*阻塞式* API。

  這些 API 應涵蓋基礎功能（檔案、基本網路、基本程序管理等），並足以按照經典的 Apache 每連接一執行緒模型編寫伺服器。它們應對底層 OS 服務產生近乎零的額外成本；除非為了跨平台相容性需要更多，否則核心 API 應對應到單一系統呼叫。

* 提供基本的阻塞式抽象和建構區塊（各種串流和緩衝類型及轉接器），基於傳統的阻塞式 IO 模型，但適配以符合 Rust 的風格。

* 提供與低層次和/或平台特定 API 整合的鉤子。

* 確保與未來非同步 IO 模型的合理前向相容性。

明確*不*在此時支援非同步程式設計模型或非阻塞 IO，也不是目標讓阻塞式 API 最終在非阻塞「模式」或風格下使用。

而是希望檔案、路徑、socket 等基本抽象最終能直接在非同步 IO 程式設計模型和/或非阻塞 API 中使用。大多數現有語言都是如此，它們提供多種互通的 IO 模型。

從*長遠*來看，當然有意以某種形式支援非同步 IO，但這樣做需要新的研究和實驗。

#### 設計原則
[Design principles]: #design-principles

既然範疇已釐清，就必須為 `io` 和 `os` 模組制定一些廣泛的原則。這些原則中有許多已在某種程度上被遵循，但本 RFC 使它們更加明確，並更一致地加以應用。

##### 跨平台的含義
[What cross-platform means]: #what-cross-platform-means

歷史上，Rust 的 `std` 一直是「跨平台」的，但如[Posix 和 libuv 偏向]中所討論的，這並非總是完美的。提議的策略如下。**有了這些策略，API 大體上應該感覺像是「Rust」的一部分，而非任何遺留系統的一部分，它們應能實現真正可攜式的程式碼**。

除了明確的選擇性啟用（參見下方的[平台特定的選擇性啟用]），`std` 中的所有 API 都應是跨平台的：

* API 應**僅公開在所有平台上都受支援的服務或組態**，且這些平台上的語義相同或可以做到大致相當。（後者需要進行一些判斷。）平台特定功能可單獨處理（[平台特定的選擇性啟用]），並與正常的 `std` 抽象互通。

  此策略排除了像 `chown` 這樣的函式，這些函式在 Unix 上有明確含義，但在 Windows 上沒有清晰的對應；所有權和權限模型*非常*不同。

* API 應**遵循 Rust 的慣例**，包括命名，應使用平台中立的名稱。

  此策略排除了像 `fstat` 這樣源自特定平台家族遺留的名稱。

* API 應**絕不直接公開底層平台類型的表示**，即使這些類型在目前支援的平台上恰好相同。`std` 中的跨平台類型應使用 newtype 封裝。

  此策略排除了直接將錯誤號碼公開為整數類型。

下一小節詳細說明這些 API 與系統服務的關係。

##### 與系統層級 API 的關係
[Relation to the system-level APIs]: #relation-to-the-system-level-apis

Rust API 應如何對應到系統服務？這個問題沿著幾個相互矛盾的軸展開：

* **保證**。主線 `io` 模組提供的 API 應主要是安全的，偶爾有 `unsafe` 函式。特別是，表示應被充分隱藏，使得大多數使用案例可以透過構造保證安全。除了記憶體安全，API 還應努力提供清晰的多執行緒語義（使用 `Send`/`Sync` 種類），並在合理的人體工學條件下利用 Rust 的類型系統排除各種 bug（遵循通常的 Rust 慣例）。

* **人體工學**。API 應呈現 Rust 的視角，利用特徵系統、newtype 等，使系統服務與 Rust 的其餘部分良好配合。

* **抽象/成本**。另一方面，`std` 中引入的抽象不得對系統服務產生重大額外成本——或至少必須有一種方法可以安全地直接存取服務而不承擔這種代價。當有用的抽象會帶來額外成本時，它們必須是「按需付費」的。

綜合以上要點，**抽象必須是安全的，且應在不產生額外負擔的前提下盡可能高層次**。

* **覆蓋範圍**。最後，`std` API 應隨時間努力達到對非小眾、跨平台能力的完整覆蓋。

##### 平台特定的選擇性啟用
[Platform-specific opt-in]: #platform-specific-opt-in

Rust 是一門系統語言，因此它應提供對系統服務無縫、零/低成本的存取。然而，在許多情況下，這無法以跨平台方式完成，因為某個服務僅在部分平台上可用，或者提供跨平台抽象的成本太高。

本 RFC 提議*平台特定的選擇性啟用*：`os` 的子模組以平台命名，並透過 `#[cfg]` 開關提供。例如，`os::unix` 可提供僅在 Unix 系統上可用的 API，而 `os::linux` 可進一步深入到 Linux 專有的 API。（甚至可以想象按作業系統版本細分。）這是「選擇性啟用」的，因為就像 `unsafe` 關鍵字一樣，很容易審查潛在的平台特定性：只需搜尋 `os::anyplatform`。此外，透過分離出 `linux` 等子集，平台依賴的具體程度就很清楚了。

這些子模組中的 API 旨在與其他 `io` API 具有相同的風格，並與跨平台類型無縫互通，但：

* 當存在緊密對應關係時，它們應按照底層系統服務命名。

* 若抽象不能帶來任何好處，它們可以直接公開底層 OS 類型。

例如，`os::unix` 模組可以提供一個 `stat` 函式，接受標準的 `Path` 並產生一個自定義結構體。更有趣的是，`os::linux` 可能包含一個 `epoll` 函式，它可以直接在許多 `io` 類型（例如各種 socket 類型）上操作，而無需顯式轉換為檔案描述符；這就是「無縫」的含義。

每個平台模組將提供一個自定義的 `prelude` 子模組，用於 glob 引入，其中包含所有應用於標準 IO 物件的擴充特徵。

這些模組的精確設計仍處於非常早期的階段，可能會在一段時間內保持 `#[unstable]`。

#### 提議的組織架構
[Proposed organization]: #proposed-organization

`io` 模組目前是 `std` 中最大的模組，下方有整個層次結構；它將通用抽象/工具與特定 IO 物件混合在一起。`os` 模組目前有些像是不適合放入 `io` 類別的設施的集散地。

本 RFC 提議透過扁平化層次結構並釐清每個模組的角色來重新組織：

```
std
  env           環境操作
  fs            檔案系統
  io            核心 io 抽象/轉接器
    prelude     io 預載模組
  net           網路
  os
    unix        平台特定 API
    linux         ..
    windows       ..
  os_str        平台敏感的字串處理
  process       程序管理
```

特別是：

* `os` 的內容將大部分移至 `env`，這是一個新的模組，用於檢查和更新「環境」（包括環境變數、CPU 數量、`main` 的參數等）。

* `io` 模組將包含 `Reader` 和 `BufferedWriter` 等——整個 IO 所需的跨領域抽象。

  `prelude` 子模組將導出所有特徵和大部分 IO 相關 API 的類型；單一的 glob 引入應足以為 IO 工作做好準備。（注意：這與*移除*目前在預載模組中的 `io` 部分相輔相成，如[最近提議的](https://github.com/rust-lang/rfcs/pull/503)。）

* 根 `os` 模組純粹用於容納[上文](#platform-specific-opt-in)討論的平台子模組。

* `os_str` 模組是解決 Unicode 問題的方案之一；請參見下方的[字串處理]。

* `process` 模組隨時間將擴展以包括查詢/操作已運行的程序，而不僅僅是產生新程序。

### 修訂 `Reader` 和 `Writer`
[Revising `Reader` and `Writer`]: #revising-reader-and-writer

`Reader` 和 `Writer` 特徵是 IO 的骨幹，分別代表從 IO 物件拉取位元組和將位元組推送到 IO 物件的能力。這些特徵提供的核心操作遵循阻塞式 IO 的悠久傳統，但它們仍然出人意料地微妙——且需要修訂。

* **原子性和資料遺失**。如[上文](#atomicity-and-the-reader-writer-traits)所討論，`Reader` 和 `Writer` 特徵目前公開了涉及多次實際讀寫的方法，且當部分（但非全部）操作完成後發生錯誤時，資料會遺失。

  對於 `Reader` 操作，提議的策略是：(1) 將各種反序列化方法分離到單獨的框架中，(2) 在錯誤發生時內部 `read` 實作*絕不*迴圈，(3) 減少非原子讀取操作的數量，以及 (4) 在可能的情況下調整剩餘操作以提供更多靈活性。

  對於寫入器，主要變更是讓 `write` 只執行單次底層寫入（成功時回傳寫入的位元組數），並提供單獨的 `write_all` 方法。

* **解析/序列化**。`Reader` 和 `Writer` 特徵目前提供了大量預設方法，用於將各種整數類型以給定的位元組序序列化/反序列化。不幸的是，這些操作也存在原子性問題（例如，在讀取 `u32` 值所需的兩個位元組後，讀取可能失敗）。

  不是讓這些方法的簽名複雜化，而是完全移除（反）序列化基礎設施——改為最終引入一個更豐富的解析/格式化/（反）序列化框架，與 `Reader` 和 `Writer` 無縫配合。

  這樣的框架超出了本 RFC 的範疇，但位元組序敏感的功能將在其他地方提供（可能在樹外）。

有了這些通用要點，讓我們看看細節。

#### `Read`
[Read]: #read

更新後的 `Reader` 特徵（及其擴充）如下：

```rust
trait Read {
    fn read(&mut self, buf: &mut [u8]) -> Result<usize, Error>;

    fn read_to_end(&mut self, buf: &mut Vec<u8>) -> Result<(), Error> { ... }
    fn read_to_string(&self, buf: &mut String) -> Result<(), Error> { ... }
}

// 物件安全所需的擴充特徵
trait ReadExt: Read {
    fn bytes(&mut self) -> Bytes<Self> { ... }

    ... // RFC 後面還有更多
}
impl<R: Read> ReadExt for R {}
```

遵循[特徵命名慣例](https://github.com/rust-lang/rfcs/pull/344)，特徵被重命名為 `Read`，反映了它提供的清晰主要方法。

`read` 方法不應涉及內部迴圈（即使是像 `EINTR` 這樣的錯誤）。它旨在忠實地表示對底層系統 API 的單次呼叫。

`read_to_end` 和 `read_to_string` 方法現在接受顯式緩衝區作為輸入。這有多個好處：

* 效能。當已知讀取將涉及大量位元組時，可以預先配置緩衝區。

* 「原子性」考量。對於 `read_to_end`，可以使用此 API 在中途 `read` 失敗時保留迄今為止收集的資料。對於 `read_to_string`，情況並非如此，因為在這種情況下無法確保 UTF-8 有效性；但如果需要中間結果，可以使用 `read_to_end` 並僅在最後轉換為 `String`。

這樣的便利方法在 `EINTR` 時會重試。這部分基於以下假設：在實踐中，`EINTR` 最常在與更改訊號處理器的其他程式碼介接時出現。由於這些互動的全域性，這樣的更改可能突然導致您自己的程式碼收到與之無關的錯誤，而程式碼可能應該在這些情況下直接重試。在您明確使用 `EINTR` 的情況下，`read` 和 `write` 可用於處理（您始終可以在其上建立自己的抽象）。

##### 移除的方法

提議的 `Read` 特徵比現今的 `Reader` 要精簡得多。絕大多數移除的方法都是解析/反序列化，如上所述。

其餘方法（`read_exact`、`read_at_least`、`push`、`push_at_least`）因各種原因被移除：

* `read_exact`、`read_at_least`：這些是較為晦澀的便利方法，由於缺乏原子性，其健壯性不足。

* `push`、`push_at_least`：這些是處理 `Vec` 的特殊情況，本 RFC 提議以下文描述的更通用機制取代。

為了以更具組合性的方式提供部分功能，擴充 `Vec<T>` 加入一個 `unsafe` 方法：

```rust
unsafe fn with_extra(&mut self, n: uint) -> &mut [T];
```

此方法等同於呼叫 `reserve(n)`，然後提供從 `len()` 個條目之後開始的記憶體切片。使用此方法，`Read` 的使用者可以輕鬆恢復 `push` 方法。

#### `Write`
[Write]: #write

`Writer` 特徵被削減至更小的尺寸：

```rust
trait Write {
    fn write(&mut self, buf: &[u8]) -> Result<uint, Error>;
    fn flush(&mut self) -> Result<(), Error>;

    fn write_all(&mut self, buf: &[u8]) -> Result<(), Error> { .. }
    fn write_fmt(&mut self, fmt: &fmt::Arguments) -> Result<(), Error> { .. }
}
```

這裡最大的變化是 `write` 的語義。它不再反覆寫入底層 IO 物件直到 `buf` 的所有內容都被寫入，而是嘗試*單次*寫入，成功時回傳寫入的位元組數。這遵循阻塞式 IO 的悠久傳統，是比現有的迴圈寫入更基礎的構建區塊。如 `read` 一樣，它會傳播 `EINTR`。

為了方便，`write_all` 恢復了今天 `write` 的行為，迴圈直到整個緩衝區被寫入或發生錯誤。若要有意義地從中間錯誤中恢復並繼續寫入，程式碼應直接使用 `write`。如 `Read` 的便利方法一樣，`EINTR` 會導致重試。

`write_fmt` 方法與 `write_all` 一樣，將迴圈直到整個輸入被寫入或發生錯誤。

其他方法包括位元組序轉換（由序列化涵蓋）和一些便利方法，如 `write_str` 用於其他基本類型。後者至少已透過 `write!` 巨集統一（且可擴充）地涵蓋了。其他輔助方法，與 `Read` 一樣，應遷移到更通用的（反）序列化函式庫中。

### 字串處理
[String handling]: #string-handling

Rust 全面擁抱 UTF-8 字串的根本問題在於：並非所有系統 API 接受或回傳的字串都是 Unicode，更不用說 UTF-8 編碼了。

過去，`std` 假設所有字串要麼是某種形式的 Unicode（Windows），要麼只是 `u8` 序列（Unix）。不幸的是，這是錯誤的，實際情況更為微妙：

* Unix 平台確實使用任意的 `u8` 序列（不含內部 null），現今的平台通常在顯示時將其解釋為 UTF-8。

* 然而，Windows 使用*任意的 `u16` 序列*，大致被解釋為 UTF-16，但實際上可能不是有效的 UTF-16——這種「編碼」通常被稱為 UCS-2；更多詳情請參見 http://justsolve.archiveteam.org/wiki/UCS-2 。

這意味著所有 Rust 的目標平台都超出了 Unicode 的範疇，但它們以不同且不相容的方式做到這一點。

目前同時提供 `str` 和 `[u8]` 版本 API 的解決方案因此存在多個問題。首先，**`[u8]` 版本並非真正跨平台**——即使現在，在 Windows 上給定非 UTF-8 資料時也會 panic，這是平台特定的行為。但它們也是不完整的，因為在 Windows 上你應該能夠直接使用 UCS-2 資料。

#### 關鍵觀察
[Key observations]: #key-observations

幸運的是，有一種解決方案既能與 Rust 的 UTF-8 字串配合，又能提供平台特定 API 的可能性。

**觀察 1**：可以以與 UTF-8 相容的方式重新編碼 UCS-2 資料。這就是 Simon Sapin 提議的 [WTF-8 編碼格式](http://simonsapin.github.io/wtf-8/)。這種編碼具有一些顯著的特性：

* 有效的 UTF-8 資料是有效的 WTF-8 資料。解碼為 UCS-2 時，結果與直接從 UTF-8 到 UTF-16 的結果完全相同。換句話說，用一些虛構的方法：

  ```rust
  my_ut8_data.to_wtf8().to_ucs2().as_u16_slice() == my_utf8_data.to_utf16().as_u16_slice()
  ```

* 重新編碼為 WTF-8 的有效 UTF-16 資料產生對應的 UTF-8 資料：

  ```rust
  my_utf16_data.to_wtf8().as_bytes() == my_utf16_data.to_utf8().as_bytes()
  ```

這兩個特性意味著，在處理 Unicode 資料時，WTF-8 編碼與 UTF-8 *和* UTF-16 高度相容。特別是，從 Rust 字串轉換為 WTF-8 字串是無操作的，反方向的轉換只是一個驗證。

**觀察 2**：所有平台都能*消費* Unicode 資料（適當重新編碼），也可以驗證它們產生的資料是否為 Unicode 並加以提取。

**觀察 3**：各平台上的非 Unicode 空間深度不相容：沒有標準方法將非 Unicode 資料從一個平台移植到另一個平台。因此，唯一的跨平台 API 是那些完全使用 Unicode 的 API。

#### 設計：`os_str`
[The design: `os_str`]: #the-design-os_str

上述觀察引導出一種對字串的新穎處理方式，最初在 [Path Reform RFC](https://github.com/rust-lang/rfcs/pull/474) 中提議。本 RFC 提議引入新的字串和字串切片類型，它們（不透明地）代表*平台敏感的字串*，放置在 `std::os_str` 模組中。

`OsString` 類型類似於 `String`，而 `OsStr` 類似於 `str`。它們的底層實作是平台相關的，但提供跨平台的 API：

```rust
pub mod os_str {
    /// 擁有所有權的 OS 字串
    struct OsString {
        inner: imp::Buf
    }
    /// OS 字串的切片
    struct OsStr {
        inner: imp::Slice
    }

    // 平台特定的實作細節：
    #[cfg(unix)]
    mod imp {
        type Buf = Vec<u8>;
        type Slice = [u8];
        ...
    }

    #[cfg(windows)]
    mod imp {
        type Buf = Wtf8Buf; // 參見 https://github.com/SimonSapin/rust-wtf8
        type Slice = Wtf8;
        ...
    }

    impl OsString {
        pub fn from_string(String) -> OsString;
        pub fn from_str(&str) -> OsString;
        pub fn as_slice(&self) -> &OsStr;
        pub fn into_string(Self) -> Result<String, OsString>;
        pub fn into_string_lossy(Self) -> String;

        // 最終還有通常在向量上找到的其他功能，
        // 但關鍵是沒有 as_bytes
    }

    impl Deref<OsStr> for OsString { ... }

    impl OsStr {
        pub fn from_str(value: &str) -> &OsStr;
        pub fn as_str(&self) -> Option<&str>;
        pub fn to_string_lossy(&self) -> CowString;

        // 最終還有通常在切片上找到的其他功能，
        // 但關鍵是沒有 as_bytes
    }

    trait IntoOsString {
        fn into_os_str_buf(self) -> OsString;
    }

    impl IntoOsString for OsString { ... }
    impl<'a> IntoOsString for &'a OsStr { ... }

    ...
}
```

這些 API 使 OS 字串看起來大致像不透明的向量（您無法直接看到位元組表示），並且始終可以從 Unicode 資料開始產生。它們使得可以將 `getenv` 和 `getenv_as_bytes` 等函式合併為一個產生 OS 字串的函式，讓使用者決定如何（或是否）提取 Unicode 資料。將能夠進行諸如串聯 OS 字串之類的操作，而無需透過 Unicode。

也可能能夠進行諸如搜尋 Unicode 子字串之類的操作。API 的確切細節留待開放，並可能隨時間增長。

除了上述 API 外，還將有平台特定的方式來查看或構建 OS 字串，以揭示更多可能值的空間：

```rust
pub mod os {
    #[cfg(unix)]
    pub mod unix {
        trait OsStringExt {
            fn from_vec(Vec<u8>) -> Self;
            fn into_vec(Self) -> Vec<u8>;
        }

        impl OsStringExt for os_str::OsString { ... }

        trait OsStrExt {
            fn as_byte_slice(&self) -> &[u8];
            fn from_byte_slice(&[u8]) -> &Self;
        }

        impl OsStrExt for os_str::OsStr { ... }

        ...
    }

    #[cfg(windows)]
    pub mod windows{
        // 以下擴充特徵提供 OS 字串的 UCS-2 視圖

        trait OsStringExt {
            fn from_wide_slice(&[u16]) -> Self;
        }

        impl OsStringExt for os_str::OsString { ... }

        trait OsStrExt {
            fn to_wide_vec(&self) -> Vec<u16>;
        }

        impl OsStrExt for os_str::OsStr { ... }

        ...
    }

    ...
}
```

透過將這些 API 放在 `os` 下，使用它們需要明確*選擇*平台特定功能。

#### 未來展望
[The future]: #the-future

引入額外的字串類型有些令人卻步，因為許多現有 API 只接受和消費標準 Rust 字串。今天的解決方案要求假設或轉換來自 OS 的字串為 Unicode，提議的 API 繼續允許這樣做（具有更明確和細粒度的控制）。

然而，從長遠來看，健壯的應用程式可能會在系統邊界之外對 OS 字串進行不透明的工作，以避免資料遺失並確保最大相容性。如果這種情況變得普遍，應該可以引入對各種字串類型的抽象，並將大多數使用 `String`/`str` 的函式一般化為改用泛型。本 RFC *不*提議現在採取這樣的步驟——但重要的是，如果 Rust 的標準字串最終不夠用且 OS 字串變得普遍，我們*可以*在以後這樣做。

### 截止時間
[Deadlines]: #deadlines

> 將在後續 PR 中添加。

### 分割串流與取消
[Splitting streams and cancellation]: #splitting-streams-and-cancellation

> 將在後續 PR 中添加。

### 模組
[Modules]: #modules

既然我們已涵蓋了整個 IO 中使用的核心原則和技術，我們可以繼續詳細探索各個模組。

#### `core::io`
[core::io]: #coreio

理想情況下，`io` 模組將被拆分為可以放入 `libcore` 的部分（大部分）和在 `std::io` 外觀中添加的部分。這部分組織是非規範性的，因為它需要對今天的 `IoError`（目前參考 `String`）進行更改；如果這些更改無法執行，這裡的所有內容都將放在 `std::io` 中。

##### 轉接器
[Adapters]: #adapters

目前的 `std::io::util` 模組提供了許多 `Reader` 和 `Writer` 的「轉接器」。本 RFC 重構設計，更緊密地遵循 `std::iter`。同時，它將 `by_ref` 轉接器一般化：

```rust
trait ReadExt: Read {
    // ... 省略上文已描述的方法

    // `(&mut self)` 的後綴版本
    fn by_ref(&mut self) -> &mut Self { ... }

    // 先從 `self` 讀取所有內容，然後再從 `next` 讀取
    fn chain<R: Read>(self, next: R) -> Chain<Self, R> { ... }

    // 將 `self` 調整為只產生前 `limit` 個位元組
    fn take(self, limit: u64) -> Take<Self> { ... }

    // 每次從 `self` 讀取時，將讀取的位元組推送到 `out`
    #[unstable] // 「操作進行到一半時」錯誤語義不確定
    fn tee<W: Write>(self, out: W) -> Tee<Self, W> { ... }
}

trait WriteExt: Write {
    // `(&mut self)` 的後綴版本
    fn by_ref<'a>(&'a mut self) -> &mut Self { ... }

    // 每次向 `self` 寫入位元組時，也向 `other` 寫入
    #[unstable] // 「操作進行到一半時」錯誤語義不確定
    fn broadcast<W: Write>(self, other: W) -> Broadcast<Self, W> { ... }
}

// 將 `Iterator<u8>` 轉換為 `Read` 的轉接器。
pub struct IterReader<T> { ... }
```

與 `std::iter` 一樣，這些轉接器是物件不安全的，因此被放置在具有全面 `impl` 的擴充特徵中。

##### 自由函式
[Free functions]: #free-functions

目前的 `std::io::util` 模組還包含許多原始讀取器和寫入器，以及 `copy`。這些更新如下：

```rust
// 不產生任何位元組的讀取器
fn empty() -> Empty; // 理論上只回傳 `impl Read`

impl Read for Empty { ... }

// 反覆產生 `byte` 的讀取器（一般化了今天的 ZeroReader）
fn repeat(byte: u8) -> Repeat;

impl Read for Repeat { ... }

// 忽略寫入其中的位元組的寫入器（/dev/null）
fn sink() -> Sink;

impl Write for Sink { ... }

// 將所有資料從 `Read` 複製到 `Write`，回傳複製的資料量。
pub fn copy<R, W>(r: &mut R, w: &mut W) -> Result<u64, Error>
```

與 `write_all` 一樣，`copy` 方法在任何錯誤時都會丟棄已寫入的資料量，並在 `write` 錯誤時丟棄任何部分讀取的資料。此方法旨在作為便利使用，如果不希望這樣做，應直接使用 `write`。

##### 定位
[Seeking]: #seeking

定位基礎設施與現今大致相同，只是移除了 `tell` 並且 `seek` 簽名以更精確的類型重構：

```rust
pub trait Seek {
    // 回傳定位後的新位置
    fn seek(&mut self, pos: SeekFrom) -> Result<u64, Error>;
}

pub enum SeekFrom {
    Start(u64),
    End(i64),
    Current(i64),
}
```

舊的 `tell` 函式可透過 `seek(SeekFrom::Current(0))` 恢復。

##### 緩衝
[Buffering]: #buffering

目前的 `Buffer` 特徵將重命名為 `BufRead` 以求清晰（並為未來某個時間點的 `BufWrite` 打開大門）：

```rust
pub trait BufRead: Read {
    fn fill_buf(&mut self) -> Result<&[u8], Error>;
    fn consume(&mut self, amt: uint);

    fn read_until(&mut self, byte: u8, buf: &mut Vec<u8>) -> Result<(), Error> { ... }
    fn read_line(&mut self, buf: &mut String) -> Result<(), Error> { ... }
}

pub trait BufReadExt: BufRead {
    // Split 是 Result<Vec<u8>, Error> 的迭代器
    fn split(&mut self, byte: u8) -> Split<Self> { ... }

    // Lines 是 Result<String, Error> 的迭代器
    fn lines(&mut self) -> Lines<Self> { ... };

    // Chars 是 Result<char, Error> 的迭代器
    fn chars(&mut self) -> Chars<Self> { ... }
}
```

`read_until` 和 `read_line` 方法改為接受顯式的可變緩衝區，原因與 `read_to_end` 類似。（注意，緩衝區重用對 `read_line` 尤其常見。）這些函式在產生的字串中包含分隔符號，既為了跨平台相容性（對於 `read_line`），也為了便於不失真地複製資料（特別是區分最後一行是否包含最終分隔符號）。

`split` 和 `lines` 方法提供了 `read_until` 和 `read_line` 的基於迭代器的版本，且在輸出中*不*包含分隔符號。這符合其他地方的慣例（如字串的 `split`），通常在使用迭代器時是你想要的。

`BufReader`、`BufWriter` 和 `BufStream` 類型基本保持現今的樣子，除了對串流和寫入器，`into_inner` 方法在寫入錯誤時回傳結構體，其行為澄清為在不沖刷底層讀取器的情況下寫出緩衝的資料：

```rust
// 如果寫入失敗，你會取回未寫入的資料
fn into_inner(self) -> Result<W, IntoInnerError<Self>>;

pub struct IntoInnerError<W>(W, Error);

impl IntoInnerError<T> {
    pub fn error(&self) -> &Error { ... }
    pub fn into_inner(self) -> W { ... }
}
impl<W> FromError<IntoInnerError<W>> for Error { ... }
```

##### `Cursor`
[Cursor]: #cursor

許多應用程式希望將記憶體中的資料視為 `Read` 或 `Write` 的實作者。這在組合串流或建立測試案例時通常很有用。此功能主要來自以下實作：

```rust
impl<'a> Read for &'a [u8] { ... }
impl<'a> Write for &'a mut [u8] { ... }
impl Write for Vec<u8> { ... }
```

雖然高效，但這些實作都不支援定位（透過 `Seek` 特徵的實作）。當需要使用 `Seek` 時，這些類型的 `Read` 和 `Write` 實作效率不太高，因此 `Seek` 能力將透過新的 `Cursor` 結構體以選擇性啟用方式提供，具有以下 API：

```rust
pub struct Cursor<T> {
    pos: u64,
    inner: T,
}
impl<T> Cursor<T> {
    pub fn new(inner: T) -> Cursor<T>;
    pub fn into_inner(self) -> T;
    pub fn get_ref(&self) -> &T;
}

// 指示定位到負偏移量的錯誤。
pub struct NegativeOffset;

impl Seek for Cursor<Vec<u8>> { ... }
impl<'a> Seek for Cursor<&'a [u8]> { ... }
impl<'a> Seek for Cursor<&'a mut [u8]> { ... }

impl Read for Cursor<Vec<u8>> { ... }
impl<'a> Read for Cursor<&'a [u8]> { ... }
impl<'a> Read for Cursor<&'a mut [u8]> { ... }

impl BufRead for Cursor<Vec<u8>> { ... }
impl<'a> BufRead for Cursor<&'a [u8]> { ... }
impl<'a> BufRead for Cursor<&'a mut [u8]> { ... }

impl<'a> Write for Cursor<&'a mut [u8]> { ... }
impl Write for Cursor<Vec<u8>> { ... }
```

範例實作可在 [gist][cursor-impl] 中找到。使用一個 `Cursor` 結構體可以強調唯一新增的能力是 `Seek` 的實作，同時仍允許對各種類型緩衝區進行所有可能的 I/O 操作。

[cursor-impl]: https://gist.github.com/alexcrichton/8224f57ed029929447bd

目前不提議透過特徵統一這些實作。例如，`Cursor<Rc<[u8]>>` 是一個合理的實例，但標準函式庫一開始不會列出其實作。將這些各種 `impl` 區塊透過特徵統一被認為是向後相容的添加。

以下類型將從標準函式庫中移除，替換如下：

* `MemReader` -> `Cursor<Vec<u8>>`
* `MemWriter` -> `Cursor<Vec<u8>>`
* `BufReader` -> `Cursor<&[u8]>` 或 `Cursor<&mut [u8]>`
* `BufWriter` -> `Cursor<&mut [u8]>`

#### `std::io` 外觀
[The std::io facade]: #the-stdio-facade

`std::io` 模組將大部分是 `core::io` 的外觀，但它將添加一些只能放在 `std` 中的功能。

##### 錯誤
[Errors]: #error

`IoError` 類型將重命名為 `std::io::Error`，遵循我們的[非前綴慣例](https://github.com/rust-lang/rfcs/pull/356)。它將基本保持現今的樣子，但其欄位將設為私有。它最終可能會增加一個欄位來追蹤底層 OS 錯誤碼。

`std::io::IoErrorKind` 類型將變為 `std::io::ErrorKind`，`ShortWrite` 將被移除（新的 `Write` 語義不再需要它），這應該會減小其佔用。`OtherIoError` 變體將變為 `Other`，因為現在 `enum` 是有命名空間的。隨時間可能會添加其他變體，例如 `Interrupted`，當更多錯誤從系統中被分類出來時。

`EndOfFile` 變體將被移除，改為在檔案結尾時從 `read` 回傳 `Ok(0)`（或在空切片的情況下從 `write` 回傳）。這種方式澄清了 `read` 回傳值的含義，符合 Posix API，並使在「真正的」錯誤應被傳播的情況下更容易使用 `try!`。（主要缺點是使用 `Result<T, IoError>`（其中某個 `T != usize`）的高層次操作若希望轉發意外的 EOF，可能需要將 `IoError` 包裝在進一步的列舉中。）

##### 通道轉接器
[Channel adapters]: #channel-adapters

`ChanReader` 和 `ChanWriter` 轉接器將保持現今的樣子，並保持 `#[unstable]`。通道轉接器目前存在一些問題，其中一些對設計而言是固有的：

* 構造有些不符合人體工學。首先必須建立一個 `mpsc` 通道對，然後需要建立讀取器/寫入器的各半部分。
* 每次呼叫 `write` 都需要將記憶體移到堆上發送，這並不一定高效。
* `std::sync::mpsc` 的設計允許未來添加更多通道，但不清楚我們是否希望繼續為每個添加到 `std::sync` 的通道提供讀取器/寫入器轉接器。

這些類型總體上感覺像是來自 Rust 的不同時代（確實如此！），可能需要一些時間才能融入當前的標準函式庫。在 I/O 重新設計以及最近的 `std::sync` 重新設計塵埃落定後，可以重新考慮它們的穩定化。但目前，本 RFC 建議它們保持不穩定。

##### `stdin`、`stdout`、`stderr`
[stdin, stdout, stderr]: #stdin-stdout-stderr

目前的 `stdio` 模組將被移除，改為 `io` 模組中的這些建構子：

```rust
pub fn stdin() -> Stdin;
pub fn stdout() -> Stdout;
pub fn stderr() -> Stderr;
```

* `stdin` - 回傳進程的**全域共享**標準輸入的句柄，該句柄也被緩衝。由於此句柄的全域共享性質，直接在 `Stdin` 上的所有操作將在內部獲取鎖，以確保對共享緩衝區的存取是同步的。此實作細節也透過 `lock` 方法公開，該方法可以明確鎖定句柄一段時間，這樣就不需要反覆重新鎖定。

  `Read` 特徵將直接實作在回傳的 `Stdin` 句柄上，但 `BufRead` 特徵不會（由於同步考量）。`Stdin` 的鎖定版本（`StdinLock`）將提供 `BufRead` 的實作。

  設計將大體上與今天 `old_io` 模組中的相同。

  ```rust
  impl Stdin {
      fn lock(&self) -> StdinLock;
      fn read_line(&mut self, into: &mut String) -> io::Result<()>;
      fn read_until(&mut self, byte: u8, into: &mut Vec<u8>) -> io::Result<()>;
  }
  impl Read for Stdin { ... }
  impl Read for StdinLock { ... }
  impl BufRead for StdinLock { ... }
  ```

* `stderr` - 回傳進程標準錯誤輸出串流的**非緩衝**句柄。每次呼叫 `write` 大致對應一次系統呼叫，將資料輸出到 `stderr`。此句柄像 `stdin` 一樣被鎖定，以確保例如 `write_all` 的呼叫彼此之間是原子的。還將有一個 RAII 守衛來鎖定句柄並將結果作為 `Write` 的實例使用。

  ```rust
  impl Stderr {
      fn lock(&self) -> StderrLock;
  }
  impl Write for Stderr { ... }
  impl Write for StderrLock { ... }
  ```

* `stdout` - 回傳當前進程標準輸出的**全域緩衝**句柄。緩衝量可以在運行時決定，以適應不同情況，例如附加到 TTY 或重定向到輸出檔案。`Write` 特徵將為此句柄實作，像 `stderr` 一樣，也可以鎖定它並將結果作為 `Write` 的實例使用。

  ```rust
  impl Stdout {
      fn lock(&self) -> StdoutLock;
  }
  impl Write for Stdout { ... }
  impl Write for StdoutLock { ... }
  ```

##### Windows 和 stdio
[Windows stdio]: #windows-and-stdio

在 Windows 上，標準輸入和輸出句柄可以根據運行時的狀態使用任意的 `[u8]` 或 `[u16]`。例如，附加到控制台的程式將使用任意的 `[u16]`，但附加到管道的程式將使用任意的 `[u8]`。

為了處理這種差異，將對上述標準原語強制執行以下行為：

* 如果附加到管道，則不會嘗試編碼或解碼，資料將作為 `[u8]` 傳輸。

* 如果附加到控制台，則 `stdin` 將嘗試將所有輸入解釋為 UTF-16，重新編碼為 UTF-8 並回傳 UTF-8 資料。這意味著資料將在內部緩衝，以處理部分讀取/寫入。無效的 UTF-16 將被簡單丟棄，並回傳一個解釋原因的 `io::Error`。

* 如果附加到控制台，則 `stdout` 和 `stderr` 將嘗試將輸入解釋為 UTF-8，重新編碼為 UTF-16。如果輸入不是有效的 UTF-8，則回傳錯誤且不寫入任何資料。

##### 原始 stdio
[Raw stdio]: #raw-stdio

> **注意**：本節旨在勾勒可能的原始 stdio 支援方案，但目前不計劃實作或穩定化此實作。

上述標準輸入/輸出句柄都涉及某種形式的鎖定或緩衝（或兩者兼有）。這種成本並不總是需要的，因此將提供原始變體。由於 Unix/Windows 之間的平台差異，將支援以下結構：

```rust
mod os {
    mod unix {
        mod stdio {
            struct Stdio { .. }

            impl Stdio {
                fn stdout() -> Stdio;
                fn stderr() -> Stdio;
                fn stdin() -> Stdio;
            }

            impl Read for Stdio { ... }
            impl Write for Stdio { ... }
        }
    }

    mod windows {
        mod stdio {
            struct Stdio { ... }
            struct StdioConsole { ... }

            impl Stdio {
                fn stdout() -> io::Result<Stdio>;
                fn stderr() -> io::Result<Stdio>;
                fn stdin() -> io::Result<Stdio>;
            }
            // StdioConsole 有相同的建構子

            impl Read for Stdio { ... }
            impl Write for Stdio { ... }

            impl StdioConsole {
                // 回傳已讀取內容的切片
                fn read<'a>(&self, buf: &'a mut OsString) -> io::Result<&'a OsStr>;
                // 回傳 `buf` 中尚未寫入的部分
                fn write<'a>(&self, buf: &'a OsStr) -> io::Result<&'a OsStr>;
            }
        }
    }
}
```

與今天的 API 有一些關鍵差異：

* 在 Unix 上，API 變化不大，只是句柄被整合到一個實作了 `Read` 和 `Write` 的類型中（雖然向 stdin 寫入可能會產生錯誤）。
* 在 Windows 上，有兩組句柄，代表「控制台模式」和非控制台模式（例如管道）的差異。非控制台時，實作了正常的 I/O 特徵（委託給 `ReadFile` 和 `WriteFile`）。控制台模式操作使用 `OsStr`，以展示它們在底層如何與 UCS-2 配合工作。

##### 列印函式
[Printing functions]: #printing-functions

目前的 `print`、`println`、`print_args` 和 `println_args` 函式將[透過加上 `__` 前綴並標記 `#[doc(hidden)]`][gh22607]「從公開介面中移除」。這些都是 `print!` 和 `println!` 巨集的實作細節，不需要在公開介面中公開。

[gh22607]: https://github.com/rust-lang/rust/issues/22607

`set_stdout` 和 `set_stderr` 函式將被移除而不提供替代。目前不清楚這些函式是否應該控制執行緒本地句柄而非全域句柄，以及它們是否首先合理。允許這種輸出重定向是一個向後相容的擴充，可以在需求出現時考慮。

#### `std::env`
[std::env]: #stdenv

今天 `std::os` 中可用的大部分內容將移至 `std::env`，並且簽名將按照本 RFC 的[設計原則]更新如下。

**參數**：

* `args`：如果可能，改為產生迭代器而非向量；無論如何，它應該產生 `OsString`。

**環境變數**：

* `vars`（從 `env` 重命名）：產生 `(OsString, OsString)` 對的向量。
* `var`（從 `getenv` 重命名）：接受以 `AsOsStr` 為界的值，允許方便地傳入 Rust 字串和切片。產生 `Option<OsString>`。
* `var_string`：接受以 `AsOsStr` 為界的值，回傳 `Result<String, VarError>`，其中 `VarError` 表示非 Unicode 的 `OsString` 或「不存在」的值。
* `set_var`（從 `setenv` 重命名）：接受兩個以 `AsOsStr` 為界的值。
* `remove_var`（從 `unsetenv` 重命名）：接受一個以 `AsOsStr` 為界的值。

* `join_paths`：接受 `IntoIterator<T>`（其中 `T: AsOsStr`），產生 `Result<OsString, JoinPathsError>`。
* `split_paths`：接受 `AsOsStr`，產生 `Iterator<Path>`。

**工作目錄**：

* `current_dir`（從 `getcwd` 重命名）：產生 `PathBuf`。
* `set_current_dir`（從 `change_dir` 重命名）：接受 `AsPath` 值。

**重要位置**：

* `home_dir`（從 `homedir` 重命名）：以 `PathBuf` 回傳主目錄
* `temp_dir`（從 `tmpdir` 重命名）：以 `PathBuf` 回傳暫存目錄
* `current_exe`（從 `self_exe_name` 重命名）：以 `io::Result` 中的 `PathBuf` 而非 `Option` 回傳當前二進位檔案的完整路徑。

**結束狀態**：

* `get_exit_status` 和 `set_exit_status` 保持原樣，但更新文件以反映這些只影響 `std::rt::start` 的回傳值。目前它們將保持 `#[unstable]`，未來的 RFC 將決定其穩定性。

**架構資訊**：

* `num_cpus`、`page_size`：保持原樣，但保持 `#[unstable]`。未來的 RFC 將決定其穩定性和語義。

**常數**：

* 穩定化 `ARCH`、`DLL_PREFIX`、`DLL_EXTENSION`、`DLL_SUFFIX`、`EXE_EXTENSION`、`EXE_SUFFIX`、`FAMILY` 保持原樣。
* 將 `SYSNAME` 重命名為 `OS`。
* 移除 `TMPBUF_SZ`。

這使常數與其他地方的命名慣例保持一致。

##### 移至 `os::platform` 的項目

* `pipe` 將移至 `os::unix`。它目前主要用於與子程序的 IO 掛鉤，現在將透過特徵物件抽象完成。

##### 移除的項目

* `errno`、`error_string` 和 `last_os_error` 提供冗餘的、平台特定的功能，暫時移除。它們可能稍後以修改後的形式重新出現在 `os::unix` 和 `os::windows` 中。
* `dll_filename`：棄用，改為直接使用常數。
* `_NSGetArgc`、`_NSGetArgv`：這些本不應該是公開的。
* `self_exe_path`：棄用，改為使用 `current_exe` 加路徑操作。
* `make_absolute`：棄用，改為顯式與工作目錄合併。
* 所有 `_as_bytes` 變體：棄用，改為產生 `OsString` 值

#### `std::fs`
[std::fs]: #stdfs

`fs` 模組將提供其現今大部分功能，但具有更強的跨平台方向性。

注意，所有接受路徑的函式現在將接受 `AsPath` 為界的參數，以符合人體工學（例如，這將允許直接傳入 Rust 字串和字面值）。

##### 自由函式
[Free functions]: #free-functions

**檔案**：

* `copy`。接受 `AsPath` 界。
* `rename`。接受 `AsPath` 界。
* `remove_file`（從 `unlink` 重命名）。接受 `AsPath` 界。

* `metadata`（從 `stat` 重命名）。接受 `AsPath` 界。產生一個新的結構體 `Metadata`，沒有公開欄位，但有 `len`、`is_dir`、`is_file`、`perms`、`accessed` 和 `modified` 存取子。各種 `os::platform` 模組將提供此結構體的擴充方法。

* `set_perms`（從 `chmod` 重命名）。接受 `AsPath` 界和一個 `Perms` 值。`Perms` 類型將重新設計為具有私有實作的結構體；詳情見下。

**目錄**：

* `create_dir`（從 `mkdir` 重命名）。接受 `AsPath` 界。
* `create_dir_all`（從 `mkdir_recursive` 重命名）。接受 `AsPath` 界。
* `read_dir`（從 `readdir` 重命名）。接受 `AsPath` 界。產生一個 newtype 迭代器，產生新類型 `DirEntry`，它有一個 `Path` 的存取子，但最終也會提供其他資訊（可能透過平台特定擴充）。
* `remove_dir`（從 `rmdir` 重命名）。接受 `AsPath` 界。
* `remove_dir_all`（從 `rmdir_recursive` 重命名）。接受 `AsPath` 界。
* `walk_dir`。接受 `AsPath` 界。產生 `IoResult<DirEntry>` 的迭代器。

**連結**：

* `hard_link`（從 `link` 重命名）。接受 `AsPath` 界。
* `soft_link`（從 `symlink` 重命名）。接受 `AsPath` 界。
* `read_link`（從 `readlink` 重命名）。接受 `AsPath` 界。

##### 檔案
[Files]: #files

`File` 類型將基本保持現今的樣子，只是它將在所有地方使用 `AsPath` 界。

`stat` 方法將重命名為 `metadata`，產生一個 `Metadata` 結構體（如上所述），並接受 `&self`。

`fsync` 方法將重命名為 `sync_all`，`datasync` 將重命名為 `sync_data`。（雖然後者在 Windows 上不可用，但它可以被視為 `flush` 的優化，在 Windows 上行為與 `sync_all` 相同，就像在某些 Unix 檔案系統上一樣。）

`path` 方法將保持 `#[unstable]`，因為我們尚未準備好確定其 API。

`open_mode` 函式將被移除，改為接受一個 `OpenOptions` 結構體，該結構體將包含今天的 `FileMode` 和 `FileAccess`，並支援建構器風格的 API。

##### 檔案種類
[File kinds]: #file-kinds

`FileType` 類型將被移除。如上所述，`is_file` 和 `is_dir` 將直接在 `Metadata` 上提供；其他類型需要審核以確認跨平台相容性。平台特定的種類將被移至 `std::os::platform` 中的擴充特徵。

未來可能會添加一個[可擴充的](https://github.com/rust-lang/rfcs/pull/757) `Kind`。

##### 檔案權限
[File permissions]: #file-permissions

Unix 和 Windows 上的權限模型差異很大——即使在同一作業系統內的不同檔案系統之間也是如此。與其提供在某些平台上毫無意義的 API，我們最初將在 `std::fs` 中提供一個非常有限的 `Perms` 結構體，然後在 `std::os::unix` 和 `std::os::windows` 中提供豐富的擴充特徵。隨著時間的推移，如果出現清晰的跨平台模式以支援更豐富的權限，我們可以擴展 `Perms` 結構體。

在 Unix 方面，`Perms` 的建構子和存取子將類似於我們今天擁有的旗標；細節留待實作。

在 Windows 方面，最初不會有擴充，因為 Windows 有非常複雜的權限模型，需要一些時間來構建。

對於 `std::fs` 本身，`Perms` 將提供「全球可讀」的建構子和存取子——就這些。目前，這是已知在 Rust 支援的所有平台上都相容的。

##### `PathExt`
[PathExt]: #pathext

此特徵基本上將保持原樣（從 `PathExtensions` 重命名），遵循對 `fs` 自由函式進行的相同更改。

##### 移至 `os::platform` 的項目

* `lstat` 將移至 `os::unix` 並保持 `#[unstable]`，*暫時*如此，因為它尚未在 Windows 上實作。

* `chown` 將移至 `os::unix`（它目前在 Windows 上*什麼都不做*），最終 `os::windows` 將增加對 Windows 權限模型的支援。如果在某個時候找到合理的交集，我們將在 `std::fs` 中重新引入跨平台函式。

* 一般來說，將所有 `stat` 欄位作為 `Metadata` 上的擴充特徵提供（例如 `os::unix::MetadataExt`）。

#### `std::net`
[std::net]: #stdnet

`std::io::net` 子模組 `tcp`、`udp`、`ip` 和 `addrinfo` 的內容將被保留，但移至單一的 `std::net` 模組；其他模組正在移動或移除，在其他地方描述。

##### SocketAddr

此結構體將代表 `sockaddr_in` 或 `sockaddr_in6`，通常只是 IP 位址和連接埠的配對。

```rust
enum SocketAddr {
    V4(SocketAddrV4),
    V6(SocketAddrV6),
}

impl SocketAddrV4 {
    fn new(addr: Ipv4Addr, port: u16) -> SocketAddrV4;
    fn ip(&self) -> &Ipv4Addr;
    fn port(&self) -> u16;
}

impl SocketAddrV6 {
    fn new(addr: Ipv6Addr, port: u16, flowinfo: u32, scope_id: u32) -> SocketAddrV6;
    fn ip(&self) -> &Ipv6Addr;
    fn port(&self) -> u16;
    fn flowinfo(&self) -> u32;
    fn scope_id(&self) -> u32;
}
```

##### Ipv4Addr

代表第 4 版 IP 位址。具有以下介面：

```rust
impl Ipv4Addr {
    fn new(a: u8, b: u8, c: u8, d: u8) -> Ipv4Addr;
    fn any() -> Ipv4Addr;
    fn octets(&self) -> [u8; 4];
    fn to_ipv6_compatible(&self) -> Ipv6Addr;
    fn to_ipv6_mapped(&self) -> Ipv6Addr;
}
```

##### Ipv6Addr

代表第 6 版 IP 位址。具有以下介面：

```rust
impl Ipv6Addr {
    fn new(a: u16, b: u16, c: u16, d: u16, e: u16, f: u16, g: u16, h: u16) -> Ipv6Addr;
    fn any() -> Ipv6Addr;
    fn segments(&self) -> [u16; 8]
    fn to_ipv4(&self) -> Option<Ipv4Addr>;
}
```

##### TCP
[TCP]: #tcp

目前的 `TcpStream` 結構體將從現今的樣子精簡到以下介面：

```rust
// TcpStream，同時包含讀取器和寫入器

impl TcpStream {
    fn connect<A: ToSocketAddrs>(addr: &A) -> io::Result<TcpStream>;
    fn peer_addr(&self) -> io::Result<SocketAddr>;
    fn local_addr(&self) -> io::Result<SocketAddr>;
    fn shutdown(&self, how: Shutdown) -> io::Result<()>;
    fn try_clone(&self) -> io::Result<TcpStream>;
}

impl Read for TcpStream { ... }
impl Write for TcpStream { ... }
impl<'a> Read for &'a TcpStream { ... }
impl<'a> Write for &'a TcpStream { ... }
#[cfg(unix)]    impl AsRawFd for TcpStream { ... }
#[cfg(windows)] impl AsRawSocket for TcpStream { ... }
```

* `clone` 已被替換為 `try_clone` 函式。`try_clone` 的實作將在 Unix 平台上映射到 `dup`，在 Windows 平台上映射到 `WSADuplicateSocket`。`TcpStream` 本身在底層將不再使用參考計數。
* `close_{read,write}` 都被移除，改為直接在 socket 上綁定 `shutdown` 函式。這將在 Unix 和 Windows 上都映射到 `shutdown` 函式。
* `set_timeout` 暫時被移除（以及其他逾時相關函式）。它可能很快作為 `setsockopt` 到 `SO_RCVTIMEO` 和 `SO_SNDTIMEO` 選項的綁定重新出現。但本 RFC 目前不提議添加它們。
* 為 `&TcpStream` 提供了 `Read` 和 `Write` 的實作。這些實作在呼叫時不一定符合人體工學（需要顯式取參考），但它們表達了可以並發地對 `TcpStream` 進行讀寫的能力。

各種其他選項，如 `nodelay` 和 `keepalive`，暫時保持 `#[unstable]`。`TcpStream` 結構體也將同時遵守 `Send` 和 `Sync`。

`TcpAcceptor` 結構體將被移除，所有功能都將折疊到 `TcpListener` 結構體中。具體來說，結果 API 如下：

```rust
impl TcpListener {
    fn bind<A: ToSocketAddrs>(addr: &A) -> io::Result<TcpListener>;
    fn local_addr(&self) -> io::Result<SocketAddr>;
    fn try_clone(&self) -> io::Result<TcpListener>;
    fn accept(&self) -> io::Result<(TcpStream, SocketAddr)>;
    fn incoming(&self) -> Incoming;
}

impl<'a> Iterator for Incoming<'a> {
    type Item = io::Result<TcpStream>;
    ...
}
#[cfg(unix)]    impl AsRawFd for TcpListener { ... }
#[cfg(windows)] impl AsRawSocket for TcpListener { ... }
```

與今天的 API 相比，一些重要變化包括：

* `TcpAcceptor` 和 `TcpListener` 之間的靜態區分已被移除（更多內容在 [socket][Sockets] 一節中）。
* `clone` 功能已被移除，改為 `try_clone`（與 `TcpStream` 相同的注意事項）。
* `close_accept` 功能被完全移除。這目前不是透過 `shutdown` 實作的（在各平台上支援不佳），而是透過 `select` 實作的。此功能可以在以後以更健壯的介面重新出現。
* `set_timeout` 功能也被移除，以便以後以 `select` 的更健壯方式重新引入。
* `accept` 函式不再接受 `&mut self` 並回傳 `SocketAddr`。改變可變性是為了表達可以並發地進行多個 `accept` 呼叫。
* 為方便起見，迭代器不產生 `accept` 的 `SocketAddr`。

`TcpListener` 類型也將遵守 `Send` 和 `Sync`。

##### UDP
[UDP]: #udp

UDP 基礎設施將像 TCP 基礎設施一樣進行改造：

```rust
impl UdpSocket {
    fn bind<A: ToSocketAddrs>(addr: &A) -> io::Result<UdpSocket>;
    fn recv_from(&self, buf: &mut [u8]) -> io::Result<(usize, SocketAddr)>;
    fn send_to<A: ToSocketAddrs>(&self, buf: &[u8], addr: &A) -> io::Result<usize>;
    fn local_addr(&self) -> io::Result<SocketAddr>;
    fn try_clone(&self) -> io::Result<UdpSocket>;
}

#[cfg(unix)]    impl AsRawFd for UdpSocket { ... }
#[cfg(windows)] impl AsRawSocket for UdpSocket { ... }
```

一些重要注意事項：

* `send` 和 `recv` 函式接受 `&self` 而非 `&mut self`，以表明它們可以在並發上下文中安全呼叫。
* 所有組態選項，如 `multicast` 和 `ttl`，暫時保持 `#[unstable]`。
* 所有逾時支援都被移除。這可能以 `setsockopt` 的形式（與 TCP 串流一樣）或以更通用的 `select` 實作重新出現。
* `clone` 功能已被替換為 `try_clone`。

`UdpSocket` 類型將同時遵守 `Send` 和 `Sync`。

##### Sockets
[Sockets]: #sockets

`TcpStream`、`TcpListener` 和 `UdpSocket` 的目前建構子在很大程度上是「便利建構子」，因為它們不公開 socket 在綁定、連接或監聽之前可以被組態的底層細節。更常見的組態選項之一是 `SO_REUSEADDR`，它目前預設為 `TcpListener` 設定。

本 RFC 將如何最佳實作此預組態留作開放問題。無論如何，今天的建構子可能會保留作為便利建構子，而新結構體將實作消費方法以將自身轉換為各種 `TcpStream`、`TcpListener` 和 `UdpSocket`。

但本 RFC 確實建議不要為各種類型添加多個建構子來設定各種組態選項。此模式最好透過未來某個日期要添加的靈活 socket 類型來表達。

##### 位址
[Addresses]: #addresses

對於目前的 `addrinfo` 模組：

* `get_host_addresses` 應重命名為 `lookup_host`。
* 所有其他內容都應移除。

對於目前的 `ip` 模組：

* `ToSocketAddr` 特徵應變為 `ToSocketAddrs`
* 預設的 `to_socket_addr_all` 方法應移除。

以下 `ToSocketAddrs` 的實作將可用：

```rust
impl ToSocketAddrs for SocketAddr { ... }
impl ToSocketAddrs for SocketAddrV4 { ... }
impl ToSocketAddrs for SocketAddrV6 { ... }
impl ToSocketAddrs for (Ipv4Addr, u16) { ... }
impl ToSocketAddrs for (Ipv6Addr, u16) { ... }
impl ToSocketAddrs for (&str, u16) { ... }
impl ToSocketAddrs for str { ... }
impl<T: ToSocketAddrs> ToSocketAddrs for &T { ... }
```

#### `std::process`
[std::process]: #stdprocess

目前 `std::io::process` 僅用於產生新程序。重新構想的 `std::process` 最終將支援檢查當前運行的程序，儘管本 RFC 不提議任何立即支援這樣做——它只是讓模組具有前瞻性。

##### `Command`
[Command]: #command

`Command` 類型是程序的建構器 API，大體上狀態良好，只需少量調整：

* 將 `ToCStr` 界替換為 `AsOsStr`。
* 將 `env_set_all` 替換為 `env_clear`
* 將 `cwd` 重命名為 `current_dir`，接受 `AsPath`。
* 將 `spawn` 重命名為 `run`
* 將 `uid` 和 `gid` 移至 `os::unix` 中的擴充特徵
* 讓 `detached` 接受一個 `bool`（而非始終將命令設定為分離模式）。

`stdin`、`stdout`、`stderr` 方法將經歷更重大的變化。預設情況下，相應的選項將被視為「未設定」，其解釋取決於程序如何啟動：

* 對於 `run` 或 `status`，預設情況下這些將從當前程序繼承。
* 對於 `output`，預設情況下這些將擷取到新的讀取器/寫入器。

`StdioContainer` 類型將重命名為 `Stdio`，不會直接作為列舉公開（以便隨時間增長和變化）。它將提供一個 `Capture` 建構子用於擷取輸入或輸出，一個 `Inherit` 建構子（意味著使用當前的 IO 物件——不接受參數），以及一個 `Null` 建構子。今天的 `InheritFd` 等效項將在稍後添加。

##### `Child`
[Child]: #child

我們提議將 `Process` 重命名為 `Child`，以便稍後可以添加更通用的非子程序 `Process` 概念（每個 `Child` 都能給你一個 `Process`）。

* `stdin`、`stdout` 和 `stderr` 將作為公開欄位保留，但它們的類型將更改為 newtype 讀取器和寫入器，以隱藏內部管道基礎設施。
* `kill` 方法被移除，`id` 和 `signal` 將移至 `os::platform` 擴充特徵。
* `signal_exit`、`signal_kill`、`wait` 和 `forget` 將保持原樣。
* `set_timeout` 將更改為使用 `with_deadline` 基礎設施。

模組還有一些其他相關變化：

* 將 `ProcessOutput` 重命名為 `Output`
* 將 `ProcessExit` 重命名為 `ExitStatus`，並隱藏其表示。移除 `matches_exit_status`，添加一個產生 `Option<i32>` 的 `status` 方法
* 移除 `MustDieSignal`、`PleaseExitSignal`。
* 移除 `EnvMap`（這本不應該被公開）。

#### `std::os`
[std::os]: #stdos

最初，此模組將是空的，除了平台特定的 `unix` 和 `windows` 模組。預計隨時間將增加更多特定的平台子模組（如 `linux`、`macos`）。

### 其他細節
[Odds and ends]: #odds-and-ends

> 將在後續 PR 中擴充。

#### `io` 預載模組
[The io prelude]: #the-io-prelude

`prelude` 子模組將包含本 RFC 中討論的大部分特徵、類型和模組；它旨在在處理任何類型的 IO 時提供最大便利。模組的確切內容留作開放問題。

## 缺點
[Drawbacks]: #drawbacks

本 RFC 主要關於清理、規範化和穩定化我們的 IO 函式庫——這是必須完成的工作，但也代表非平凡的動盪。

然而，實際涉及的實作工作估計相當有限，因為所有功能都已以某種形式存在（包括 `os_str`，得益於 @SimonSapin 的 [WTF-8 實作](https://github.com/SimonSapin/rust-wtf8)）。

## 替代方案
[Alternatives]: #alternatives

主要的替代設計是繼續在命名和功能方面遵循 Posix 傳統（在其他一些語言中有先例）。然而，Rust 以其 `std` 中強大的跨平台相容性而聞名，使函式庫更加 Windows 友好只會增加其吸引力。

更根本不同的設計（在不同的設計原則或願景方面）超出了本 RFC 的範疇。

## 未解決的問題
[Unresolved questions]: #unresolved-questions

> 將在後續 PR 中擴充。

### 寬字串表示

（來自 @SimonSapin 的文字）

不使用 WTF-8，Windows 上的 `OsStr` 和 `OsString` 可以使用潛在格式不良的 UTF-16（又稱「寬」字串），具有不同的成本權衡。

優點：
* `OsStr` / `OsString` 與 OS 呼叫之間無需轉換。

缺點：
* `OsStr` / `OsString` 與 `str` / `String` 之間的轉換成本更高。
* 這些轉換在不同平台上的效能特性不一致。（在 Windows 上需要配置記憶體，但在 Unix 上不需要。）
* 其中一些回傳 `Cow`，在人體工學上有所損失。

API（僅列出不同的部分）可能如下：

```rust
pub mod os_str {
    #[cfg(windows)]
    mod imp {
        type Buf = Vec<u16>;
        type Slice = [u16];
        ...
    }

    impl OsStr {
        pub fn from_str(&str) -> Cow<OsString, OsStr>;
        pub fn to_string(&self) -> Option<CowString>;
        pub fn to_string_lossy(&self) -> CowString;
    }

    #[cfg(windows)]
    pub mod windows{
        trait OsStringExt {
            fn from_wide_slice(&[u16]) -> Self;
            fn from_wide_vec(Vec<u16>) -> Self;
            fn into_wide_vec(self) -> Vec<u16>;
        }

        trait OsStrExt {
            fn from_wide_slice(&[u16]) -> Self;
            fn as_wide_slice(&self) -> &[u16];
        }
    }
}
```
