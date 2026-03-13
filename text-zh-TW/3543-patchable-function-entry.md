> 本文為 [RFC 3543](https://rust-lang.github.io/rfcs/3543-patchable-function-entry.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `patchable_function_entry`
- Start Date: 2023-12-12
- RFC PR: [rust-lang/rfcs#3543](https://github.com/rust-lang/rfcs/pull/3543)
- Tracking Issue: [rust-lang/rust#123115](https://github.com/rust-lang/rust/issues/123115)

## 摘要
[summary]: #summary

本 RFC 提議支援 `patchable-function-entry`，此功能已存在於 [`clang`](https://clang.llvm.org/docs/ClangCommandLineReference.html#cmdoption-clang-fpatchable-function-entry) 和 [`gcc`](https://gcc.gnu.org/onlinedocs/gcc/Instrumentation-Options.html#index-fpatchable-function-entry) 中。此功能通常用於允許對程式碼進行熱修補（hotpatching）和插樁（instrumentation）。

## 動機
[motivation]: #motivation

Linux 核心大量使用 `-fpatchable-function-entry`，包括用於 [`ftrace`](https://www.kernel.org/doc/html/v6.6/trace/ftrace.html) 和 [x86 的 `FINEIBT`](https://github.com/torvalds/linux/blob/26aff849438cebcd05f1a647390c4aa700d5c0f1/arch/x86/Kconfig#L2464)。目前，若同時在 Rust 中啟用這些功能會導致令人困惑或損壞的行為（`ftrace` 在開發時將無法追蹤 Rust 函式，`FINEIBT` 將與 `kcfi` sanitizer 產生衝突，等等）。核心也使用 `clang` 和 `gcc` 的屬性 `patchable_function_entry` 來停用脆弱函式或用於插樁的函式上的填充。

透過允許大型專案請求對原生函式進行與 C 和 C++ 相同的處理，將 Rust 程式碼整合到這些以及其他期望所有原生程式碼具備這些 nop 緩衝區的大型專案中將變得更加容易。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

`patchable-function-entry` 提供可設定的 nop 填充，分別位於函式符號之前以及函式符號之後但在任何生成程式碼之前。我們將前者稱為 `prefix` 填充，後者稱為 `entry` 填充。例如，若我們有一個函式 `f`，其 `prefix_nops` 設為 3，`entry_nops` 設為 2，我們預期會看到：

```
nop
nop
nop
f:
nop
nop
// Code goes here
```

若要為 crate 中的所有函式進行設定，請使用 `-C patchable-function-entry=total_nops=m,prefix_nops=n`，其中 `total_nops = prefix_nops + entry_nops`。通常，您會希望從專案中傳遞給 C 編譯器的對應 `-fpatchable-function-entry=` 複製此值——`total_nops` 將與您的 C 編譯器使用的第一個參數相符，而傳遞給 C 編譯器的可選 `offset` 參數將與 `prefix_nops` 相符。

若要為特定函式進行設定，請使用 `#[patchable_function_entry(prefix_nops = m, entry_nops = n)]` 在符號前填充 m 個 nop，在符號後但在前言（prelude）前填充 n 個 nop。這將覆蓋旗標值。若要停用特定函式的填充（例如，因為它是插樁框架的一部分），請使用 `#[patchable_function_entry(entry_nops = 0, prefix_nops = 0)]`。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

`patchable-function-entry` 提供可設定的 nop 填充，分別位於函式符號之前以及函式符號之後但在任何生成程式碼之前。我們將前者稱為 `prefix` 填充，後者稱為 `entry` 填充。例如，若我們有一個函式 `f`，其 `prefix_nops` 設為 3，`entry_nops` 設為 2，我們預期會看到：

```
f_pad:
nop
nop
nop
f:
nop
nop
// Code goes here
```

並非所有架構都支援 nop 填充。在撰寫本文時，支援的架構包括：

- aarch64
- aarch64\_be
- loongarch32
- loongarch64
- riscv32
- riscv64
- i686
- x86\_64

每個已填充符號的 `f_pad` 位址會被彙整到產生的目標檔中的 `__patchable_function_entries` 區段。這不是一個真實的符號，只是一個收集到的位置。

### 編譯器旗標 `-C patchable-function-entry`

此旗標有兩種形式：

- `-C patchable-function-entry=total_nops=m,prefix_nops=n`
- `-C patchable-function-entry=total_nops=m`

後者中，`prefix_nops` 假設為零。`total_nops` 必須大於或等於 `prefix_nops`，否則將被拒絕。

若未指定，則維持當前行為，相當於此處的 `total_nops=0`。

此旗標設定 crate 中所有函式的預設 nop 填充。在大多數情況下，編譯中的所有 crate 應使用相同的 `-C patchable-function-entry` 值以減少混淆。若編譯圖中並非所有 crate 都共用相同的 `patchable-function-entry` 設定，編譯器可能會產生錯誤，*或者*使用圖中存在的任何可修補性規格作為任何函式的預設值。

`entry_nops` 的計算方式為 `total_nops - prefix_nops`。這種不尋常的規格模式旨在模仿 `clang` 和 `gcc` 的編譯器旗標，以便於建置系統整合。其旗標的第一個必要參數與 `total_nops` 相符，可選參數與 `prefix_nops` 相符。

為不支援此功能的後端或架構指定編譯器旗標將導致錯誤。某些後端/架構組合可能只支援 `entry_nops` 和 `prefix_nops` 的部分值，在這種情況下，無效值也會產生錯誤。

### 屬性 `#[patchable_function_entry]`

此屬性允許使用格式 `#[patchable_function_entry(prefix_nops = m, entry_nops = n)]` 指定 `prefix_nops` 或 `entry_nops` 值之一或兩者。若任一值未指定，則將其覆蓋為預設值 0。既不指定 `prefix_nops` 也不指定 `entry_nops` 是錯誤的，但允許將兩者都明確設為 0。

由於此功能是透過屬性指定的，它將跨 crate 邊界持久存在，不像編譯器旗標那樣。

在不支援此功能的後端或架構上，在屬性中指定任何非零數量的填充將導致錯誤。某些架構/後端組合可能只支援 prefix 和 entry nop 計數的子集，當請求其他計數時可能會產生錯誤。

### 最佳化注意事項

`#[patchable]` 和 `-C patchable-function-entry` 本身都不隱含對內聯（inlining）的任何限制。若關鍵的是在*每次*函式呼叫時都執行 `entry` 區段中已修補的程式碼（而不僅是作為建議性質），請在相關函式上額外標註 `#[inline(never)]`。

## 缺點
[drawbacks]: #drawbacks

目前尚未意識到除了新增任何事物所帶來的複雜性之外的其他缺點。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 實作層級
#### 維持現狀
若我們維持現狀，我們需要遍歷 Linux 核心，讓 Rust 支援停用一系列依賴此程式碼生成功能的特性。雖然我尚未完整盤點，但這包括除錯功能（例如 `ftrace`）和強化功能（例如 `FINEIBT`）。

這個替代方案有讓 Rust-for-Linux 實驗無法離開實驗狀態的風險，以及類似的具有自省功能的系統認為 Rust 不適合的風險。

這個設計的主要優點是它不需要我們做任何事。

#### 僅使用編譯器旗標
在這個設計中，我們只新增 `-C patchable-function-entry` 旗標而不新增屬性。這對於今天來說已經足夠——它將允許 Rust 參與這些方案，萬一使用者*極需要*一個未插樁的函式，他們可以將其建置為單獨的 crate。

這個設計有兩個缺點：

- 它要求使用者人為地將程式碼結構化作為一種標註形式。
- 圍繞多型函式使用其程式碼生成環境旗標的注意事項可能會很棘手或令人驚訝。

這個設計的主要優點是它純粹是一個編譯器功能，不需要對語言進行任何更改。

#### 編譯器旗標和無填充屬性
在這個設計中，我們新增編譯器旗標和一個將函式填充清零的屬性。這涵蓋了我在 Linux 核心中今天看到的所有使用案例，因此唯一真正的缺點是錯過了只需稍微多一點程式碼就能匹配 `gcc` 和 `clang` 能力的機會。

某些其他專案可能會使用每個函式的明確填充設定，但快速搜尋 github 只找到 `patchable_function_entry` 屬性被設為 `(0, 0)`，除了編譯器測試之外。

#### 全部實作（提議的設計）
我在這裡看到的唯一真正的缺點是為語言新增一件事所帶來的複雜性。

### 引數風格

今天使用的基本方式有兩種來指定此 nop 填充：

- `nop_count`,`offset`，由 `gcc` 和 `clang` 中的屬性和旗標使用。
- `prefix`, `entry`，由 *LLVM* 屬性在從語言層級屬性和旗標翻譯後使用。

第一種格式的主要優點是它在 `gcc` 和 `clang` 中使用。這意味著現有文件不會誤導使用者，工具也將更容易地將正確的旗標傳遞給 Rust。

第二種風格的優點是 `prefix` 和 `entry` 沒有有效性限制（`nop_count` 必須大於 `offset`），且使用者請求的內容更為明顯。

#### 全部複製 `gcc`/`clang` 風格

這種方式的優點是匹配所有現有文件，且轉過來的程式設計師不會感到困惑。

#### 全部使用 LLVM 風格

這種格式不需要驗證，對於尚未接觸過此概念的使用者來說可能更容易理解。

#### 旗標使用 `gcc`/`clang` 風格，引數使用 LLVM 風格（提議方案）

建置系統傾向於與我們的旗標介面互動，且它們已經為其 C 編譯器建構了 `nop_count,offset` 格式的旗標，因此這可能是它們最容易介面的方式。

使用者不太可能直接複製帶有手動屬性的程式碼，通常只是根據 github 搜尋屬性來停用填充。將填充設為 `(0, 0)` 在兩種風格中都相容，而對新使用者來說，手動設定 `prefix` 和 `entry` 可能更容易理解。

#### 旗標使用 `gcc`/`clang` 風格，引數支援兩種風格

我們的屬性系統比 `clang` 和 `gcc` 更強大，因此我們有選項支援：

- `prefix = n`
- `entry = n`
- `nop_count = n`
- `offset = n`

作為屬性的修飾符。我們可以讓 `prefix`/`entry` 與 `nop_count`/`offset` 成為互斥選擇，並同時支援兩者。這將提供允許熟悉另一種規格系統或從中複製程式碼的使用者繼續使用它的優點。缺點將是更複雜的屬性解析以及閱讀程式碼的人可能感到困惑。

#### 旗標和引數都支援兩種風格

除了在屬性中支援 `nop_count`/`offset` 之外，我們也可以在命令列上支援此格式。這將有兩種形式：

- `-C patchable-function-entry=nop_count=m,offset=n`（`nop_count=m`，`offset=n`，現代格式，offset 可選）
- `-C patchable-function-entry=prefix=m,entry=n`（`prefix=m`，`entry=n`，現代格式，兩者均可選）

這將有使更明確說明所指定內容並允許使用者在不與現有建置整合的情況下在命令列上採用更簡單格式的好處。

這的主要缺點是有許多方式來表達同一件事。

#### 旗標使用 LLVM 風格，引數使用 `gcc`/`clang` 風格

我不確定我們為什麼要這樣做。

### 內聯

內聯函式將阻止 `entry` 可修補區段中的程式碼被執行。這引出了我們是否應該針對此屬性或旗標抑制或 lint 關於內聯的問題。

`gcc` 和 `clang` 中的現有支援根本不抑制內聯，但 `rustc` 預設情況下比它們更大量地使用內聯，這使得我們可能想要做出不同的決定。

Linux 對此旗標的使用不認為抑制內聯是可取的。兩個主要使用案例是：

- 強化，其中只考慮間接呼叫，因此內聯不是問題
- 追蹤，其中內聯呼叫明確超出範圍，且 `noinline` 已明確添加到應被追蹤的 C 程式碼中。

除了是否存在任何填充之外，我們可以考慮的可能信號包括：

- `entry` 填充是否非零，不考慮 `prefix`——`prefix` 填充無論如何都不會被直接呼叫執行
- 填充是否由屬性或旗標指定
- 是否存在明確的內聯標註

我們可以採取的可能行動包括：

- 不採取任何行動
- 警告/lint
- 隱式抑制內聯

由於我們沒有將內聯「重設」為預設值的方法，任何涉及抑制內聯的計劃也需要附帶額外設定來抑制抑制本身。

#### 內聯抑制
若函式具有非零的 `entry` 填充，則阻止內聯。

新增 `-C allow-patchable-function-inlining` 以停用此行為。

新增 `#[patchable(inlinable = yes)]` 以在屬性中抑制內聯抑制。

這種方式的優點是任何插樁都將在函式被呼叫時始終觸發。

缺點：

- 當旗標被傳遞時，我們將*幾乎在所有地方*停用內聯。這對效能來說將是災難性的，考慮到 Rust 依賴內聯來優化的函式數量。
- 這與 C/C++ 行為不符，這意味著大多數現有使用案例將感到驚訝。
- 我們需要新增旗標複雜性以匹配現有使用案例。

我們可以透過僅針對屬性而非旗標抑制來緩解這種方式的部分缺點。這將阻止使用旗標來追蹤所有函式呼叫。

#### 在屬性上 lint
若函式透過屬性指定了非零的 `entry` 填充，且未明確設定 `#[inline]`，則觸發 lint。

使用 `#[allow]` 來接受可內聯性，與任何其他 lint 相同。

這種方式的優點是，若屬性被明確設定，它將提示使用者思考內聯。透過使用 lint，我們避免引入新語法，允許在需要時在 crate 範圍內忽略它，並避免使用者驚訝。

缺點：

- 在實際使用中，沒有任何使用非零 entry 填充的 C/C++ 側此屬性變體的實例，因此我們不知道此行為是否真的會出乎意料。
- 使用者無法在不標註每個函式的情況下在整個程式上使用關鍵性的 entry 填充。
- 當可修補性透過編譯旗標觸發時，使用者將不會收到通知。

#### 不抑制內聯（提議方案）
除了在參考中提及之外，不對內聯採取任何行動。

這種方式反映了 C/C++ 今天的做法。它不會關閉未來採取 lint 方式的門，但我們將來無法在不逆轉額外旗標語意的情況下進行抑制。

缺點：

- 使用者無法在不標註每個函式的情況下在整個程式上使用關鍵性的 entry 填充。
- 不熟悉 C/C++ 旗標使用方式的使用者可能會在 Rust 更積極的內聯在某些情況下未能執行 `entry` 前言時感到驚訝。

## 先前技藝
[prior-art]: #prior-art

- Linux 廣泛使用此旗標和屬性
- `clang` [實作了旗標](https://clang.llvm.org/docs/ClangCommandLineReference.html#cmdoption-clang-fpatchable-function-entry)
- `clang` [實作了屬性](https://clang.llvm.org/docs/AttributeReference.html#patchable-function-entry)
- `gcc` [實作了旗標](https://gcc.gnu.org/onlinedocs/gcc/Instrumentation-Options.html#index-fpatchable-function-entry)
- `gcc` [實作了屬性](https://gcc.gnu.org/onlinedocs/gcc/Common-Function-Attributes.html#index-patchable_005ffunction_005fentry-function-attribute)

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 我們應該為每個函式屬性使用 LLVM 還是 `gcc`/`clang` 風格？我們應該同時支援兩種風格嗎？
- 我們應該支援更明確的命令列引數風格嗎？
- 我們應該拒絕連結具有不同預設填充設定的 crate 嗎？

## 未來可能性
[future-possibilities]: #future-possibilities

我們可以潛在地使用這些功能進行 Rust 程式的動態追蹤，類似於今天 `tracing` crate 中的 `#[instrument]`，但具有更可設定的行為和更低的開銷（因為不需要檢查條件，只需沿著 nop sled 執行即可）。

我們可以考慮新增 `#[unpatchable]` 作為 `#[patchable_function_entry(entry_nops = 0, prefix-nops = 0)]` 的簡寫。

我們可以更精確地定義 crate 圖中不同預設可修補性的行為（要求硬性錯誤，或要求編譯器遵循宣告 crate 的填充規格）。
