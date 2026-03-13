> 本文為 [RFC 0040](https://rust-lang.github.io/rfcs/0040-libstd-facade.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-04-08
- RFC PR: [rust-lang/rfcs#40](https://github.com/rust-lang/rfcs/pull/40)
- Rust Issue: [rust-lang/rust#13851](https://github.com/rust-lang/rust/issues/13851)

## 摘要

將目前的 libstd 拆分為多個元件函式庫，並將 libstd 重建為這些元件函式庫的外觀（facade）。

## 動機

Rust 作為一門程式語言，非常適合用於受限環境，例如嵌入應用程式、在裸機硬體上執行，以及建構核心。然而，標準函式庫目前尚未像語言本身一樣具備高度可移植性。標準函式庫應盡可能在更多環境中發揮最大的可用性，同時不在任何環境下犧牲其可用性。

本 RFC 旨在將標準函式庫的可用性擴展至目前尚未能輕易運作的領域。

## 詳細設計

概括而言，以下函式庫將構成標準發行版的一部分。冒號後列出的每個函式庫均為其相依函式庫。

* libmini
* liblibc
* liballoc: libmini liblibc
* libcollections: libmini liballoc
* libtext: libmini liballoc libcollections
* librustrt: libmini liballoc liblibc
* libsync: libmini liballoc liblibc librustrt
* libstd: 以上全部

### `libmini`

> **注意**：`libmini` 這個名稱值得商榷。請將其視為此函式庫名稱的暫定佔位符。

此函式庫旨在成為*所有 Rust 程式*的核心元件。此函式庫幾乎沒有外部相依性，完全自給自足。

`std` 中構成 libmini 的現有模組列於下方。此清單是透過實際將 libstd 精簡至這些模組後整理而成，因此已知 libmini 可以在包含這些模組的情況下進行編譯。

* `atomics`
* `bool`
* `cast`
* `char`
* `clone`
* `cmp`
* `container`
* `default`
* `finally`
* `fmt`
* `intrinsics`
* `io`，精簡至核心部分
* `iter`
* `kinds`
* `mem`
* `num`（及相關模組），不含浮點數支援
* `ops`
* `option`
* `ptr`
* `raw`
* `result`
* `slice`，但不含任何 `~[T]` 方法
* `tuple`
* `ty`
* `unit`

這份清單可能有些出乎意料，其組成將在下文討論。請注意，此組成的選擇特別是為了消除令人頭疼的「一次性擴充特徵（extension trait）」的需求。這種模式雖然可行，但目前被認為是次佳方案，因為它會降低文件的可讀性，並將實作分散在許多地方。

#### 字串

在後 DST 的世界裡，字串型別實際上將是一個由函式庫定義的型別，稱為 `Str`（或類似名稱）。字串將不再是語言特性或語言定義的型別。這意味著字串上的任何方法都必須位於定義 `Str` 型別的相同 crate 中，或透過擴充特徵來實現。

本著減少擴充特徵的精神，`Str` 型別和模組被排除在 libmini 之外。libmini 不可能支援 `Str` 的所有方法，因此將其完全移除。

這個決定對 `libmini` 的實作有一定影響。

* 字串字面量是一個懸而未決的問題。理論上，建立字串字面量需要 `Str` lang item 存在，但 libmini 中並不存在。儘管如此，libmini 肯定會建立許多字面量字串（用於錯誤訊息等）。這可以透過以下方式來迴避：若字串 lang item 不存在，則讓字面量字串建立 `&'static [u8]` 型別的值。雖然使用上較為困難，但這或許能解決 90% 的問題。

* `fmt` 模組必須針對字串移除進行調整。唯一面向使用者的主要細節是，`Formatter` 上的 `pad` 函式將接受位元組切片和字元長度，而不處理精確度（該精確度會以字元數截斷位元組切片）。這可以透過為 `Formatter` 新增一個擴充特徵來克服，該特徵提供一個接受字串的真正 `pad` 函式，或者乾脆完全移除該函式，改用 `str.fmt(formatter)`。

* `IoError` 型別因字串的移除而受到影響。目前，此型別包含三個欄位：一個列舉、一個靜態描述字串，以及一個可選的已配置詳細字串。移除字串意味著 `IoError` 型別將只剩下列舉本身。這可能是一個可接受的折衷方案，在上游定義 `IoError` 型別，並提供從列舉到結構體的簡便建構函式。此外，`OtherIoError` 列舉變體將擴充一個 `i32` 負載，用來表示錯誤碼（若來自作業系統）。

* `ascii` 模組被省略，但它可能會定義在實作 `Str` 的 crate 中。

#### 格式化

雖然格式化通常不被認為是「超核心」功能，但此模組可能是必要的，因為印出型別資訊是一個基本問題，通常不需要任何相依性。

包含此模組也是 I/O 模組（或至少幾個特徵）被納入的原因，但此模組在其他方面可以在幾乎沒有相依性開銷的情況下被包含。

`print!` 和 `format!` 巨集都不會成為此函式庫的一部分，但 `write!` 巨集將會存在。

#### I/O

在 libmini crate 中定義 `io` 模組的主要原因是為了實作 `fmt` 模組。移除字串對 `IoError` 的影響已在前文討論過，但 `io` 模組要存在於 libmini 中，還需要進行其他修改：

* `Buffer`、`Listener`、`Seek` 和 `Acceptor` 特徵都將定義在上游，而非 libmini 中。libstd 中幾乎沒有使用這些特徵的地方，libmini 中也沒有任何東西需要它們。考慮到它們對所有 Rust 程式碼的適用性，它們的實用性也有待商榷。

* `Reader` 和 `Writer` 特徵上的部分擴充方法需要被移除。諸如 `push_exact`、`read_exact`、`read_to_end`、`write_line` 等方法，都需要擁有所有權的向量或類似未實作的執行期需求。這些方法很可能可以移至上游為所有讀取器和寫入器定義的擴充特徵中。請注意，這不適用於整數讀寫方法。這些方法偶爾會為了效能而被覆寫，但移除部分擴充方法會讓我強烈傾向移除這些方法。無論如何，剩餘的方法基本上可以存放在任何位置。

#### 切片

可變切片上唯一會失去的方法是排序方法。這可以透過實作不需要配置臨時緩衝區的排序演算法來解決。若需要密集使用排序演算法，Rust 可以提供一個 `libsort` crate，其中包含除預設排序演算法外的多種排序演算法。

#### FromStr

此特徵和模組被排除在外，因為字串被排除在外。libmini 中所有型別的 `FromStr` 實作都可以放在實作字串的 crate 中。

#### 浮點數

目前的設計完全將浮點數排除在 libmini 之外（包括特徵的實作等）。這是另一個有爭議的決定，但目前浮點數的實作嚴重依賴 libm 中定義的函式，因此這些函式不適合存在於 libmini 中。

浮點特徵等將由 libstd 或 libfloat crate 定義。

#### 錯誤處理（Failure）

`Option` 不能位於 libmini 之外是不可接受的，但 `unwrap` 不能存在於 `Option` 型別之外也是不可接受的。因此，這意味著 `libmini` 必須能夠觸發錯誤（fail）。

雖然 libmini 不可能*定義*錯誤處理，但它應該只需能夠*宣告*錯誤處理。雖然目前尚不可行，但可以透過「弱 lang item（weak lang items）」來擴充語言以實現此功能。

在實作層面上，錯誤處理 lang item 將有一個預先定義的符號，而*宣告*但不*定義*錯誤處理的函式庫只能以 rlib 格式存在。這意味著 libmini *只能*被建構為 rlib。請注意，目前的連結規則不允許這樣做（因為無法建構依賴 rlib 的 dylib），但規則可以調整以支援此使用場景。

簡言之：libmini 的實作可以使用錯誤處理，但不定義錯誤處理。所有使用 libmini 的程式碼都需要在某處有錯誤處理的實作。

### `liblibc`

此函式庫將提供與 libc 的綁定（bindings）。這是一個高度平台相關的函式庫，根據建構平台的不同，包含完全不同的 API。

此 crate 將用於提供所有形式的 C 語言綁定，本質上是一個巨大的元資料（metadata）blob。它在概念上代表包含所有 C 標頭檔。

請注意，此函式庫有個特殊名稱，是為了讓宣告方式為 `extern crate libc;` 而非 `extern crate c;`，後者被認為太過簡短而不夠自明。

請注意，此 crate 只能以 rlib 或 dylib 形式存在。

### `liballoc`

> **注意**：`liballoc` 這個名稱有待商榷，請將其視為暫定佔位符。

此函式庫將定義配置器（allocator）特徵，並綁定 libc 的 malloc/free（或若我們決定重新引入 jemalloc 則使用 jemalloc）。此 crate 將相依於 liblibc 和 libmini。

諸如 `~` 和 `Rc` 等指標將使用預設配置器移入此 crate。目前的 `Gc` 指標若可能的話將移至 libgc，否則暫時移至 librustrt（它們目前受到功能門控，不是特別緊迫）。

原則上，此函式庫假設配置失敗應觸發錯誤。這使得此函式庫不適合用於核心，但在其他幾乎所有地方都適用。

在今日的 libstd 中，此 crate 大部分可能由 `global_heap` 模組組成。其目的是定義編譯器所需的配置 lang item。

請注意，此 crate 只能以 rlib 形式存在。

### `libcollections`

此 crate 將*不*相依於 libstd，只相依於 liballoc 和 libmini。這兩個基礎 crate 應提供所有必要條件，以提供一套完整的容器（即今日你所期望的）。每個容器可能會有一個配置器參數，預設值為 liballoc 提供的預設配置器。

使用 libcollections 中的容器時，隱含假設所有配置都會成功，這將反映在每個集合的 API 中。

此 crate 的內容將包含今日 `libcollections` 的全部內容，以及標準函式庫中的 `vec` 模組。這也將實作 `~[T]` 所需的相關特徵。

請注意，此 crate 只能以 rlib 形式存在。

### `libtext`

此 crate 將定義 Rust 中所有與字串相關的功能。它將包含 `Str` 型別的定義，以及 `libmini` 中相關特徵在字串型別上的實作。

此 crate 的關鍵假設是配置不會失敗，其餘的字串功能可以建立在此基礎上。請注意，此 crate 將相依於 `libcollections` 以使用 `Vec` 型別作為字串緩衝區和字串型別的底層建構模塊。

此 crate 將由目前存在於 libstd 中的 `str`、`ascii` 和 `unicode` 模組組成，並允許擴充其他文字相關功能。

### `librustrt`

此函式庫將是幾乎完整實作 `rt` 模組的 crate。它將假設配置成功，並假設有 libc 實作可以執行。

作為此 crate 一部分實作的現有 libstd 模組將包括：

* `rt`
* `task`
* `local_data`

請注意，`comm` *不在*此清單中。此 crate 還將定義錯誤處理（作為每個任務的堆疊展開）。此 crate 可以以 rlib 和 dylib 兩種形式存在。

### `libsync`

此函式庫大體上將維持現狀，但 `comm` 的實作將移入此 crate。這樣做的目的是將所有並發相關的基本元件整合在此 crate 中，不遺漏任何一個。

此 crate 將相依於執行期以進行任務管理（排程和取消排程）。

### `libstd` 外觀

將建立一個新的標準函式庫，其主要用途是作為外觀，將底層 crate 公開為穩定的 API。此函式庫將相依於以上所有函式庫，主要由一組 `pub use` 陳述式組成。

此函式庫也將是包含 prelude 的函式庫，prelude 將包含來自前述 crate 的型別。標準函式庫的所有剩餘功能將作為此 crate 的一部分被填充。

請注意，所有 Rust 程式預設都會連結到 `libstd`，因此會傳遞連結到上述所有上游 crate。然而，更多的 API 將直接透過 `libstd` 公開，例如 `HashMap`、`Arc` 等。

此 crate 的確切組成將隨時間演變，但可以將其視為「現有的 libstd 加上更多」，而此 crate 將是 Rust 標準函式庫「電池已內含」特性的來源。標準函式庫的 API（重新匯出的路徑）不會隨時間變化。一旦一個路徑被重新匯出並發布了版本，所有路徑都將被強制保持不變。

建立此外觀的主要原因之一是為了提供重組底層 crate 的自由度。一旦建立了外觀，它就是唯一穩定的 API。以上所有 crate 的實際結構和組成在達成可接受的設計之前都是流動的。請注意，這種流動性不適用於 libstd，只適用於底層 crate 的結構。

### rustdoc 的更新

以今日的 rustdoc 而言，此 libstd 外觀的文件品質不如現在。外觀只會提供指回原始 crate 的超連結，而原始 crate 在導航、已實作特徵等方面的文件數量會減少。此外，這些重新匯出本意是作為實作細節，而非 API 的面向。因此，rustdoc 必須改變其渲染 libstd 文件的方式。

首先，rustdoc 將把跨 crate 的重新匯出視為文件的內聯（類似於它如何內聯私有型別的重新匯出）。這將允許 libstd 中的所有文件保持在同一位置（甚至相同的 URL！）。當整個模組樹被重新匯出時，這可能需要對 rustdoc 進行大規模修改。

其次，rustdoc 必須進行修改，以將重新匯出特徵的實作者集中在一處。當 libstd 重新匯出特徵 X 時，rustdoc 必須在 libstd 及其所有相依項中搜尋 X 的實作者，並明確列出它們。

這些對 rustdoc 的修改應使其呈現更佳，但這些修改是否足夠以及 rustdoc 還需要做多大的改變，仍是一個開放性問題。

### 剩餘的 crate

Rust 標準發行版中還有許多 crate，它們目前都相依於 libstd。這些 crate 將繼續相依於 libstd，就像大多數 Rust 函式庫一樣。

可能會出現一種新的努力，透過削減至核心相依性（若有必要）來減少對標準函式庫的相依。例如，`libnative` crate 目前相依於 `libstd`，但理論上它除了 `librustrt` 和 `liblibc` 之外不需要相依於太多其他東西。透過削減相依性，這些 crate 很可能會出現新的使用場景。

Rust 標準發行版之外的 crate 也可能希望連結到上述 crate（而非 libstd）。例如，只相依於 libmini 的 crate 很可能適合用於核心，而只相依於 liballoc 的 crate 則很適合嵌入其他語言。為 crate 在各種環境中的可用性提供清晰的界定似乎是有益的。

## 替代方案

* 對於上述 libstd 及其相依 crate 的分片方式，有許多替代方案。其中最為固定的可能是 libmini，但所有其他 crate 的內容相當靈活，可以四處移動。就此而言，剩餘 crate 的組織方式有相當多的替代方案。所提出的排序只是眾多方案之一。

* 編譯設定檔（Compilation profiles）。與其使用 crate 相依性來編碼 crate 的可用環境，crate 可以改由 `cfg(foo)` 屬性組成。理論上，會有一個 `libstd` crate（在原始碼層面），而這個 crate 可以用 `--cfg libc`、`--cfg malloc` 等旗標來編譯。這條路線可能存在「多個標準函式庫」的問題，即與「libc libstd」相容的程式碼不一定與「no libc libstd」相容。斷言一個 crate 與多個設定檔相容將需要多次編譯。

* 完全移除 libstd。如果標準函式庫只是一個外觀，編譯器理論上只需將少量 crate 注入 prelude，或甚至完全省略 prelude。這有助於消除「這是否屬於 libstd」的問題，但可能很難在大量 crate 中做出選擇，而原本只需查看 libstd 即可。

## 未解決的問題

* 編譯時間。每個 Rust crate 有如此多的上游 crate 可能會透過讀取元資料和呼叫系統連結器來增加編譯時間。分片 crate 還值得嗎？可能出現的問題能夠被克服嗎？這些 crate 中的額外單態化（monomorphization）最終會導致更多的二進位膨脹嗎？

* 二進位膨脹。擁有許多上游 crate 的另一個可能副作用是增加每個 Rust 程式的二進位膨脹。我們目前的連結模型意味著，如果你從某個 crate 中使用任何東西，你就會獲得該 crate 中的*一切*（就目的碼而言）。目前尚不清楚這將在多大程度上成為問題，以及在多大程度上可以被克服。

* 浮點數是否應該排除在 libmini 之外？這在很大程度上是一個關於浮點運算需要多少執行期支援的問題。理想情況下，格式化浮點數等功能應在 libmini 中，而三角函式等則應在依賴 libm 的外部 crate 中。

* 字串排除在 libmini 之外是否可接受？許多常見的字串操作不需要配置。這樣做目前是出於必須在其他地方定義 `Str` 型別的需要，但這對 libmini 的範疇而言可能被視為過於受限。

* liblibc 是否應處於相依性樹的如此底層？在提出的設計中，只有 libmini crate 不相依於 liblibc。然而，libtext 和 libcollections 等 crate 可以說對 libc 本身沒有相依性，它們只是需要某種形式的配置器。回答這個問題需要弄清楚如何打破 liballoc 對 liblibc 的相依，但這是否值得仍是一個開放性問題。

* 重新匯出巨集。目前標準函式庫定義了許多有用的巨集，這些巨集在 libstd 的實作中被廣泛使用。目前沒有辦法重新匯出巨集，因此核心函式庫要使用同一個巨集就需要多個相同巨集的實作。是否有更好的解決方案？這對整體有多大影響？
