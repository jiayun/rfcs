> 本文為 [RFC 3716](https://rust-lang.github.io/rfcs/3716-target-modifiers.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `target_modifiers`
- Start Date: 2024-10-24
- RFC PR: [rust-lang/rfcs#3716](https://github.com/rust-lang/rfcs/pull/3716)
- Rust Issue: None

## 摘要
[summary]: #summary

* 我們引入「目標修飾器」（target modifier）的概念。目標修飾器是一種旗標，若兩個編譯單元在該旗標上設定不一致並被連結在一起，可能會導致不健全的行為。
* 若 rustc 能看到兩個 Rust 編譯單元在目標修飾器旗標的確切集合上不一致，建置將會失敗。
* 目前已有幾個現有旗標可歸入此類別，未來也可能出現更多。
* 該錯誤可使用 `-Cunsafe-allow-abi-mismatch` 逃生艙旗標來靜默。
* 缺乏穩定的方式來建置標準函式庫 crate 並不會阻礙目標修飾器的穩定化。
* 作為未來的擴展，我們可能可以放寬規則，允許某些特定類型的不匹配。
* 本 RFC 不穩定化任何目標修飾器。這應在後續的 MCP/FCP/RFC 等流程中完成。

## 動機
[motivation]: #motivation

隨著 Rust 擴展到底層領域，將需要對程式碼的編譯方式進行精確控制。這通常表現為新的編譯器旗標。其中某些旗標若使用不當會觸發未定義行為，這與 Rust 的安全目標相衝突。本 RFC 提出一種新機制，允許使用此類旗標，同時防止未定義行為。

本 RFC 的主要目標是解除對目標修飾器旗標*穩定化*的阻礙。將它們作為不穩定（且不健全）的旗標添加，在沒有本 RFC 的情況下今天已經在發生。

### Linux 核心

Linux 核心遇到了少數必須調整核心中使用的 ABI 的情況。這通常根據配置選項有條件地完成。幾個例子：

* 使用 `CONFIG_SHADOW_CALLSTACK` 時，必須在 ABI 中使用 `-Zfixed-x18` 保留 x18 暫存器。
* `-Ctarget-feature=-neon` 旗標用於防止在 arm 上使用浮點數。
* 在 32 位元 x86 上，使用 `-Zreg-struct-return` 和 `-Zregparm=3`。
* 使用 `CONFIG_CFI_CLANG` 時，kCFI 消毒器（sanitizer）以 `-Zsanitizer=kcfi` 啟用。與大多數其他消毒器不同，此消毒器在生產環境中使用。
* 在幾種不同情況下，使用 `-Zpatchable-function-entry` 在函式入口點前後添加 nop 指令。當與 `-Zsanitizer=kcfi` 混合使用時，會有特殊考量，因為 kcfi 的工作原理是在函式入口點前放置標籤。
* 為支援 `MITIGATION_RETPOLINE` 和 `MITIGATION_SLS`，在 x86 上使用 `target.json`。

我們預計未來會有更多例子。

### 消毒器

目前[有一項持續進行的工作，嘗試穩定化部分消毒器][issue123615]。然而，這項工作明確旨在穩定可在不重新建置標準函式庫的情況下使用的消毒器。有了本 RFC，這不再是阻礙，因為其餘的消毒器可以被歸類為目標修飾器並進行穩定化。

[issue123615]: https://github.com/rust-lang/rust/issues/123615

### 嵌入式目標

目前，`thumb*` 或 `rv*` 等嵌入式平台使用獨立的目標來進行具有重大 ABI 變更的配置。對於 `thumb*` 目標，目前僅限於硬浮點與軟浮點之間的差異，這可能在連結時造成問題。然而，對於 RISC-V 目標，F（32 位元硬體浮點）、D（64 位元硬體浮點）和 Q（128 位元硬體浮點）擴展都[可能改變 ABI][riscv-float]，這將增加所需目標的數量。[E 擴展][riscv-e] 也可能透過限制 I（整數運算）擴展使用的暫存器數量來改變 ABI。

[riscv-float]: https://github.com/riscv-non-isa/riscv-elf-psabi-doc/blob/master/riscv-cc.adoc#named-abis
[riscv-e]: https://github.com/riscv/riscv-isa-manual/blob/main/src/rv32e.adoc

### 現有不健全的 -C 旗標

最近發現幾個現有的 `-C` 旗標會修改 ABI，使其不健全。例如：

* [`-Csoft-float`](https://github.com/rust-lang/rust/issues/129893)
* [`-Ctarget-feature=-neon`](https://github.com/rust-lang/rust/issues/131058)
* [`-Clinker-plugin-lto`](https://github.com/rust-lang/rust/issues/127979)
* [`-Cllvm-args`](https://github.com/rust-lang/rust/issues/131800#issuecomment-2418595757)
* 可能還有 `-Ccode-model` 和 `-Crelocation-model`

這個問題是最近才發現的，目前還不清楚如何解決。目標修飾器不能解決所有旗標的問題；[某些旗標根本無法修復，需要被移除][issue130968]。但我預計目標修飾器將是解決其中部分旗標的方案。

[issue130968]: https://github.com/rust-lang/rust/issues/130968

## 導引層級說明
[guide-level-explanation]: #guide-level-explanation

Rust 編譯器有許多旗標會影響原始碼如何轉換為機器碼。某些旗標可以針對專案中的每個 CU（編譯單元）單獨開啟或關閉，而其他旗標必須應用於整個應用程式。旗標屬於後一類的典型原因是它們會改變 ABI 的某些方面。例如，`-Zreg-struct-return` 改變了從函式呼叫返回結構的方式，即使在不同的 CU 中，呼叫者和被呼叫者都必須就此達成一致。

Rust 編譯器將偵測您是否錯誤使用了必須應用於整個應用程式的旗標。例如，如果您使用 `-Zreg-struct-return` 編譯標準函式庫，但在編譯相依套件時未傳遞此旗標，則您將收到以下錯誤：
```
error: mixing -Zreg-struct-return will cause an ABI mismatch

help: This error occurs because the -Zreg-struct-return flag modifies the ABI,
      and different crates in your project were compiled with inconsistent
      settings.
help: To resolve this, ensure that -Zreg-struct-return is set to the same value
      for all crates during compilation.
help: To ignore this error, recompile with the following flag:
      -Cunsafe-allow-abi-mismatch=reg-struct-return
```
作為逃生艙，您可以使用 `-Cunsafe-allow-abi-mismatch=reg-struct-return` 來停用此錯誤。使用此旗標是不安全的，因為 ABI 的錯誤使用是未定義行為。然而，在某些情況下，這項檢查可能過於嚴格，您可以在這些情況下使用此旗標繼續進行。

所有 CU 必須一致的要求包含標準函式庫 crate（core、alloc、std），因此使用這些旗標通常需要您使用 `-Zbuild-std` 或直接呼叫 `rustc` 來編譯自己的標準函式庫。不過，某些旗標（例如 `-Cpanic`）有機制可以避免這一要求。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

編譯器旗標可以被歸類為*目標修飾器*。當一個旗標是目標修飾器時，將兩個在該旗標上不一致的 CU 連結在一起可能是未定義行為。

為了避免混用目標修飾器造成不健全，rustc 將在每個 crate 的 metadata 中儲存正在使用的目標修飾器集合。每當 rustc 被呼叫時，它將檢查所有對它可見的 crate 的 metadata（通常是當前 crate 及其直接相依套件），並在任何 crate 有不匹配的目標修飾器時發出錯誤。

在編譯 crate 時可以使用 `-Cunsafe-allow-abi-mismatch=flagname` 旗標，以指示在檢查所有 crate 是否就 `flagname` 達成一致時，該 crate 不應被包含在列表中。

請注意，`-Cunsafe-allow-abi-mismatch=flagname` 應在編譯對 `flagname` 使用不相容值的 crate 時傳遞給 rustc，這可能與偵測到不匹配的 rustc 呼叫不同。例如，如果您建置四個 CU A、B、C、D，其中 D 依賴於 A、B、C，而 C 是唯一對 `flagname` 使用不同值的，那麼不匹配是在 rustc 編譯 D 時偵測到的，但 `-Cunsafe-allow-abi-mismatch` 應在編譯 C 時使用。

### 穩定化

即使目標修飾器在沒有 `-Zbuild-std` 等不穩定功能的情況下無法使用，也可以對其進行穩定化。

## 缺點
[drawbacks]: #drawbacks

### 教學
[teaching]: #teaching

我們應謹慎，不要引入太多終端使用者必須學習的概念。

本 RFC 的導引層級部分刻意未使用「目標修飾器」一詞。「目標修飾器」這個名稱並非旨在在編譯器內部和非常技術性的文件以外使用。編譯器錯誤不應說「error: trying to mix target modifiers」之類的話；錯誤應僅說明混用 `-Cfoo` 可能會導致 ABI 問題。

出於類似原因，用於靜默錯誤的旗標被稱為 `-Cunsafe-allow-abi-mismatch`，其中包含「ABI」一詞，以避免需要向使用者解釋不匹配的旗標或目標修飾器。

## 原理與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為何不像一般旗標一樣直接新增？

防止未定義行為是 Rust 專案的重要目標。如果我們新增改變 ABI 的旗標，那將直接與該目標相衝突，因為混用它們將導致未定義行為（UB）。

### 為何不直接新增新目標？

引發整個討論的旗標是 `-Zfixed-x18`。此旗標透過將 x18 暫存器從呼叫者儲存的臨時暫存器改為保留暫存器來改變 ABI。當時，人們建議新增一個新目標（例如 `aarch64-unknown-none-fixed18`），而不是新增專用的 `-Zfixed-x18` 旗標。

新增新目標的主要好處是它可以繞過 `-Zbuild-std` 不穩定的問題。每個新目標都會獲得預建的標準函式庫，從而避免了自行建置標準函式庫的需要。

本 RFC 不提議此解決方案，因為：

1. 主要好處是不受 `-Zbuild-std` 穩定化的阻礙。然而，我認為我們實際上並不受 `-Zbuild-std` 穩定化的阻礙。請參閱下方的[目標修飾器旗標的穩定化部分][stabilization]。
2. 目標修飾器有助於解決其他問題，例如解除消毒器穩定化的阻礙，以及解決因 ABI 問題而不健全的現有 `-C` 旗標問題。新增新目標將使這些問題保持未解決狀態。
3. 新增新目標有產生指數級數量目標的風險。在 x86 上的核心中，我們需要 8 個不同的目標來支援不同可能的核心配置。不難想像，尤其是考慮到其他嵌入式專案可能有自己的一套目標修飾器旗標，在不久的將來這個數字可能增長到 16 或 32 個目標。
4. 新增預建的標準函式庫實際上並不能幫助需要這些旗標的專案。即使為核心可能需要的每種 ABI 影響旗標組合提供預建的標準函式庫，核心也有其他需要建置自訂 `core` 的理由。

### 為何不使用 `target.json`

因為 `target.json` 功能是永久不穩定的，而本 RFC 主要關心的是解除這些旗標*穩定化*的阻礙。將目標修飾器作為不穩定旗標添加今天已經在發生。（然而，如果本 RFC 被接受，在沒有連接目標修飾器機制的情況下添加此類不穩定旗標將成為健全性錯誤。）

一種可能的替代方案是穩定化 `target.json` 的子集。然而，我認為這並沒有太多好處。這只是意味著您現在必須學習兩種不同的向編譯器傳遞旗標的方式。請參閱上方的[教學部分][teaching]。

在外部建置系統中使用也會很不方便。目前，核心像這樣傳遞 `-Zfixed-x18` 旗標：
```make
ifeq ($(CONFIG_SHADOW_CALL_STACK), y)
KBUILD_CFLAGS    += -ffixed-x18
KBUILD_RUSTFLAGS += -Zfixed-x18
endif
```
如果 `-Zfixed-x18` 必須在 `target.json` 檔案中指定，它需要在核心建置系統的完全不同部分中完成。將 rustc 旗標與 clang/gcc 旗標一起指定會更好。

### 目標修飾器的穩定化
[stabilization]: #stabilization-of-target-modifiers

在不重新建置 Rust 標準函式庫的情況下使用目標修飾器通常是不可能的。這意味著某些目標修飾器只能與 `-Zbuild-std` 配合使用，而 `-Zbuild-std` 目前是不穩定的。

然而，沒有理由*必須*將目標修飾器的穩定化阻礙在 `-Zbuild-std` 的穩定化上。如果目標修飾器 `-Cfoo` 被穩定化，那麼您可以以「我們改變了向 `core` 傳遞旗標的方式」為由破壞 `-Cfoo` 的使用者，但您不能以「我們將 `-Cfoo` 重新命名為 `-Cbar`；這是可以的，因為您也在使用 `-Zbuild-std`，儘管重新命名與 `-Zbuild-std` 無關」為由破壞使用者。

### 並非所有不匹配都不健全
[not-all-unsound]: #not-all-mismatches-are-unsound

本 RFC 表示，以任何方式不匹配目標修飾器都會導致建置錯誤。然而，有很多情況下實際規則比這更複雜。例如，對於以下三個 CU：

* CU A 使用 `-Zfixed-x18 -Zsanitizer=shadow-call-stack` 編譯。
* CU B 使用 `-Zfixed-x18` 編譯。
* CU C 未使用任何旗標編譯。

將 CU A 和 C 連結在一起是不健全的，但將 A 與 B 或 B 與 C 連結是健全的。

然而，現實世界中必須不匹配目標修飾器的情況相當少見。我所知道的唯一情況是消毒器的執行時期（runtime）。例如，當 ASAN（位址消毒器）偵測到錯誤時，它會呼叫特殊的 ASAN 失敗處理函式。處理 ASAN 失敗的函式本身不應被消毒。

使編譯器接受特定健全的不匹配超出了本 RFC 的範圍。此類決定將在後續決策（最可能是 MCP）中以旗標為基礎逐一做出。在此之前，終端使用者可以使用 `-Cunsafe-allow-abi-mismatch` 來處理此類情況。

### 未被捕獲的情況
[not-caught]: #cases-that-are-not-caught

本 RFC 提議在 crate metadata 中儲存資訊以偵測 ABI 不匹配。然而，這意味著有兩種情況可能導致不匹配被遺漏：

* 當 rustc 不進行最終連結時，不同的不相容葉節點模組可能無法被偵測到。例如，使用[上一節][not-all-unsound]中的 CU A、B、C，如果標準函式庫是 CU B，且有兩個葉節點 CU A 和 C，那麼 A 和 C 之間的不相容性將無法被偵測到，除非 rustc 執行最終連結。
* 使用動態連結時，您可能有兩個完全獨立編譯且具有不相容 ABI 的共享物件。

請注意，第一種情況在基本提案下永遠不會發生：如果我們要求完全匹配，那麼所有 CU 必須一致，因為所有 CU 都依賴 `core`。遺漏偵測要求我們不認為 AB 或 BC 不相容。這可能是支持不允許影子呼叫堆疊消毒器（shadow call stack sanitizer）任何不匹配的論據（實際上您也從不想混用它）。

動態連結的情況被認為是可接受的。偵測它超出了本 RFC 的範圍。

### 名稱修飾（Name Mangling）

有人提議可以將修改後的目標編碼在名稱修飾方案中，以幫助捕獲[上一節][not-caught]中的兩種情況。然而，這引發了一些未解決的問題：

1. 它可能無法幫助捕獲第一種情況。葉節點模組之間的動態函式呼叫無法被捕獲，因此這需要其中一個葉節點模組引用另一個葉節點模組定義的符號。然而，我難以想像這在現實世界中會發生，除非該符號標記了 `#[no_mangle]`。
2. 同樣地，如果兩個動態物件完全獨立編譯，它們可能除了標記 `#[no_mangle]` 的符號之外不相互引用。雖然它可能潛在地識別元件 A 依賴元件 B 而 B 使用不同 ABI 重新編譯同時使用舊版本 A 的情況，但由於 Rust 不穩定的 ABI，這種情況本就不受良好支援。
3. 某些影響 ABI 的旗標僅改變 C ABI，但這些符號通常使用 `#[no_mangle]`。
4. 我們真的想讓我們的符號名稱更長嗎？

基於上述原因，名稱修飾目前不作為偵測機制提出。然而，它可以是潛在的未來補充。

### 對可能不影響 ABI 的旗標的政策

某些旗標的狀態不明確，不清楚它是否影響 ABI。例如，`-Zpatchable-function-entry`（在函式入口點前後添加 nop 指令）通常不被認為影響 ABI，但如果與 `-Zsanitizer=kcfi` 結合使用，則確實如此，因為 kcfi 的工作原理是在函式入口點前放置函式簽名的雜湊值。由於 `-Zsanitizer=kcfi` *無論如何*都需要是目標修飾器，您可以爭辯說 `-Zpatchable-function-entry` 不需要成為目標修飾器。

然而，對於這些不確定的情況，我們採取保守的方式，將它們標記為目標修飾器。在未來的版本中放寬規則不會是破壞性的變更。

至於像 `-Cllvm-args` 這樣基本上可以做任何事情的旗標，將其重新命名為 `-Cunsafe-llvm-args` 可能比使用目標修飾器功能更有意義。

### 混用非目標修飾器的問題

我與其他社群（主要是核心和 C 社群）的人討論了這個提案，他們分享了幾個混用旗標是問題的情況。他們指出，有些旗標混用時真的很糟糕，應該被偵測到，但這不是 ABI 問題，本質上也不是不健全的。最常見的例子是漏洞利用緩解措施，混用旗標將會靜默地導致易受攻擊的二進位檔案。另一方面，ABI 不匹配通常以明顯的方式失敗，所以他們對此不太擔心。

以下部分描述了幾個此類情況。它們旨在為讀者提供額外的背景資訊，以便更好地理解問題空間。我們可能希望使用相同的基礎設施來偵測以下提到的一些不匹配，但精確的列表超出了本 RFC 的範圍。

由於以下情況不是不健全的，覆蓋它們的旗標不應包含「unsafe」一詞。

#### 漏洞利用緩解措施

有些緩解措施用於緩解 CPU 推測執行漏洞（例如 SPECTRE）或使漏洞利用更困難（例如控制流保護），其工作原理是告訴編譯器生成包含指令以防止 CPU 在某些特定位置進行推測執行的程式碼，或告訴編譯器生成檢查間接分支目標是否為控制流圖中有效目標之一的程式碼。這些緩解措施通常不會改變 ABI，因為它們只是改變函式內部的程式碼生成方式。

問題在於，您試圖緩解的攻擊涉及在某些特定位置強制 CPU 推測執行，或將控制流改變為任意攻擊者控制的位址。如果您的程式中任何地方有未保護的特定位置或未保護的間接分支，攻擊者仍然可以使用它，要麼在這些未保護的特定位置強制 CPU 推測執行，要麼通過更改這些未保護的間接分支使用的記憶體中的位址。這意味著如果您只將緩解措施應用於某些 CU，那麼缺少緩解措施的 CU 將完全不受保護，緩解措施可能可以被繞過。

#### 消毒器

此情況與漏洞利用緩解措施相當類似。

某些消毒器可以在 CU 之間混用而不破壞 ABI。例如，在 Android aarch64 目標上，影子呼叫堆疊消毒器不會改變 ABI，可以在 CU 之間自由混用。然而，消毒器不會在未啟用消毒器的 CU 中捕獲違規。

對於在生產中使用的消毒器（例如影子呼叫堆疊或 kcfi），這尤其有問題，因為消毒代碼中的漏洞可能允許跳轉到未消毒的代碼。

#### .note.gnu.property

在 BTI（`-Zbranch-protection=bti`）的情況下，緩解措施依賴於核心的 ELF 載入器在頁面表中設定特殊位元。然而，只有在所有地方都啟用 BTI 時，設定此位元才有效。編譯器將使用一個名為 `.note.gnu.property` 的節區來告訴連結器是否啟用了 BTI，而只有所有 CU 都同意時，連結器才會傳播 `.note.gnu.property`。這意味著如果一個 CU 缺少 BTI，連結器將為整個可執行檔停用它，核心的 ELF 載入器在載入機器碼時不會在頁面表中設定位元，使 BTI 失效。

#### 效能

另一個原因是效能。在某些目標上，預編譯的標準函式庫總是帶有 panic 著陸墊（landing pad），即使您使用 `-Cpanic=abort`。它通常也以非常小的目標特性集編譯，以獲得更高的相容性。這些差異可能對效能產生不可接受的影響。

#### 程式碼修補

您可能使用 `-Zbranch-protection=pac-ret` 或 `-Zpatchable-function-entry` 在所有函式的開頭/結尾插入特殊指令，以便以後可以使用執行時期程式碼修補來替換它們。正是由於執行時期程式碼修補邏輯，這些旗標才需要在所有地方使用。

#### 偵錯資訊

混用對 `-Cforce-unwind-tables`、`-Zdwarf-version` 或 `-Zdebuginfo-compression` 有不同選項的 CU，可能會導致您認為無效的二進位檔案，因為您可能無法讀取偵錯資訊。但這不會是 ABI 問題。

## 先前技藝
[prior-art]: #prior-art

### Panic 策略

Rust 編譯器*已經*有偵測旗標不匹配的基礎設施：旗標 `-Cpanic` 和 `-Zpanic-in-drop`。預建的標準函式庫根據使用哪種策略提供不同的部分，儘管使用 `-Cpanic=abort` 時 panic 著陸旗標並未完全移除，因為只有預建標準函式庫的一部分被替換。

### 全域目標修飾器

多次被提出的建議
（[1](https://github.com/rust-lang/rust/issues/116972)、
[2](https://github.com/rust-lang/rust/issues/116973)、
[3](https://github.com/rust-lang/rust/issues/121970#issuecomment-1978605782)）
是擁有 `-Ctarget-feature=` 的變體，必須全域應用，可以稱為 `-Cglobal-target-features=`。這與本 RFC 非常相似，雖然它更廣泛，因為「目標修飾器」概念可以應用於任何編譯器旗標，而不僅僅是單一的 `-Cglobal-target-features=` 旗標。

### 需要 nightly 功能的事物的穩定化

本 RFC 提議我們不應將目標修飾器的穩定化阻礙在穩定方式建置 libcore 上。在 rust 專案中，以這種方式解除穩定化阻礙是有先例的：當 `#![no_std]` 被穩定化時，[RFC][rfc1184] 說明了以下內容：

> 如上所述，libcore 庫需要三個獨立的語言項目才能正確連結。這些項目是：
>
> * `panic_fmt`
> * `stack_exhausted`
> * `eh_personality`
>
> 本 RFC 不嘗試穩定化這些語言項目，原因有幾個：
>
> * 這些語言項目的確切集合有些不確定，可能會隨時間改變。
> * 每個語言項目的簽名可能是平台特定的，或者只是「太奇怪」而難以穩定化。
> * 這些項目相當晦澀，很少有人知道它們是什麼或應該如何實現。
>
> 這些語言項目的穩定化（以任何形式）將在未來的 RFC 中考慮。

這意味著 no-std 實際上無法在不以某種其他方式提供這些符號的情況下使用。這樣做是不穩定的。

[rfc1184]: https://rust-lang.github.io/rfcs/1184-stabilize-no_std.html

### .note.gnu.property

之前討論的 `.note.gnu.property` 節區是 C 代碼在連結時偵測旗標不匹配的範例。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

本 RFC 不穩定化任何目標修飾器。此類決定應作為本 RFC 的後續工作，使用穩定化編譯器旗標的常規流程，以旗標為基礎逐一做出。

`-Cunsafe-allow-abi-mismatch` 旗標將在第一個目標修飾器穩定化時一起穩定化。

## 未來可能性
[future-possibilities]: #future-possibilities

一個可能的未來擴展是偵測 C 代碼和 Rust 代碼之間的 ABI 不一致。這將是一個有趣的擴展，但對於目標修飾器來說並非關鍵，因為呼叫 C 本身就是不安全的。同樣地，另一個可能的未來擴展是在使用動態連結時捕獲 ABI 不匹配。
