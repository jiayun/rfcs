> 本文為 [RFC 0380](https://rust-lang.github.io/rfcs/0380-stabilize-std-fmt.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-12
- RFC PR: [rust-lang/rfcs#380](https://github.com/rust-lang/rfcs/pull/380)
- Rust Issue: [rust-lang/rust#18904](https://github.com/rust-lang/rust/issues/18904)

## Summary（摘要）

穩定化 `std::fmt` 模組，以及相關的巨集和格式化語言語法。高層摘要如下：

* 保留格式語法不變。
* 移除一些多餘的格式化特徵（並在過程中重新命名部分特徵）。

## Motivation（動機）

本 RFC 的主要動機是需要穩定化 `std::fmt`。過去穩定化不需要 RFC，但本模組所設想的變更影響深遠，並修改了語言的某些部分（格式語法），因此得出結論：此次穩定化工作需要提交 RFC。

## Detailed design（詳細設計）

`std::fmt` 模組所涵蓋的範圍不僅限於其中定義的結構體/特徵/函式等，還包括許多巨集以及用於描述格式字串的格式化語言語法。以下將依序說明模組的各項功能。

### Formatting Language Syntax（格式化語言語法）

[已記載的語法](http://doc.rust-lang.org/std/fmt/#syntax) 將維持現狀不作修改。以下所有功能將被全部接受（視為穩定）：

* 使用 `{}` 作為「在此格式化某內容」的佔位符
* `{{` 作為 `{` 的轉義（`}` 同理）
* 各種格式指定符
  * 對齊用的填充字元
  * 實際對齊方式：靠左（`<`）、置中（`^`）、靠右（`>`）
  * 要顯示的符號（`+` 或 `-`）
  * 要列印文字的最小寬度
    * 包含字面量計數以及格式字串的執行時期參數
  * 精度或最大寬度
    * 包含字面量計數、格式字串中特定的執行時期參數，以及「下一個」執行時期參數
  * 「替代格式」（`#`）
  * 前導零（`0`）
* 指定格式化目標的整數指定符（`{0}`）
* 具名參數（`{foo}`）

#### Using Format Specifiers（使用格式指定符）

雖然格式指定符有時非常實用，但目前並無靜態保證確保格式化特徵的任何實作確實遵守傳入的格式指定符。例如，以下程式碼不一定能如預期運作：

```rust
#[deriving(Show)]
struct A;

format!("{:10}", A);
```

Rust 的所有基本型別（字串、整數等）都有遵守這些格式化旗標的 `Show` 實作，但幾乎沒有其他實作會如此做（特別是透過 `deriving` 產生的那些）。

儘管如此，本 RFC 仍提議穩定化這些格式化旗標。理論上存在一些替代方案，可以靜態保證當提供格式指定符時，某型別確實遵守它，並在型別不遵守時產生編譯期錯誤。然而，這些替代方案似乎過於繁重，被認為是過度設計。

一般來說，如果實作委派給基本型別，或者以某種方式持有待格式化內容的緩衝區，則遵守格式指定符是很容易的。為了涵蓋這兩種使用情境，傳遞的 `Formatter` 結構體提供了輔助方法來協助處理這些情況。然而，落入這兩種情境之一的情況相當罕見，因此指定符大多被忽略（直接對格式化器使用 `write!`）。

#### Named Arguments（具名參數）

目前 Rust 除了格式字串之外，在任何地方都不支援具名參數。格式字串之所以能這樣做，是因為它們都是巨集呼叫的一部分（與 Rust 其他語法不同）。

穩定化格式化語言的具名參數語法的顧慮在於：如果 Rust 日後採用了*不同的*語法作為具名參數，那麼擁有兩套系統將會相當奇怪。

最近提出的[關鍵字參數 RFC](https://github.com/rust-lang/rfcs/pull/257) 在呼叫語法上使用了 `:`，而不是格式化目前使用的 `=`。此外，今天的 `foo = bar` 是一個有效的運算式，其值的型別為 `()`。

基於這些顧慮，可以採取以下兩條路線之一：

1. 可以在語言層面禁止 `expr = expr` 語法。這可以完全禁止，或只允許該運算式作為函式參數出現。在兩種情況下，這可能都會被視為 Rust 語法的「瑕疵」。
2. 可以在巨集中允許 `foo = bar` 語法，並預先知道 Rust 的預設參數語法（如果日後開發出來）很可能會有所不同。這意味著格式化巨集中的 `foo = bar` 語法在未來很可能會被視為瑕疵。

考量這兩種情況，明確的選擇似乎是接受格式化巨集本身的瑕疵。未來很可能可以擴充巨集以支援任何已開發的具名參數語法，而舊語法也可以被接受一段時間。

### Formatting Traits（格式化特徵）

目前共有 16 個格式化特徵。每個特徵代表一種「類型」的格式化，對應格式語法中的 `[type]` 產生式。回顧一下歷史，最初的設計意圖是讓每個特徵宣告它所使用的指定符，允許使用者在新的 crate 中添加更多指定符。例如，`time` crate 可以提供 `{:time}` 格式化特徵。然而，這個設計被認為過於複雜，因此未被採用。不過，這也在某種程度上解釋了為何今天每個格式指定符都對應一個特徵。

這 16 個格式化特徵及其格式指定符為：

* *無* ⇒ `Show`
* `d` ⇒ `Signed`
* `i` ⇒ `Signed`
* `u` ⇒ `Unsigned`
* `b` ⇒ `Bool`
* `c` ⇒ `Char`
* `o` ⇒ `Octal`
* `x` ⇒ `LowerHex`
* `X` ⇒ `UpperHex`
* `s` ⇒ `String`
* `p` ⇒ `Pointer`
* `t` ⇒ `Binary`
* `f` ⇒ `Float`
* `e` ⇒ `LowerExp`
* `E` ⇒ `UpperExp`
* `?` ⇒ `Poly`

本 RFC 提議移除以下特徵：

* `Signed`
* `Unsigned`
* `Bool`
* `Char`
* `String`
* `Float`

注意，本 RFC 亦希望移除 `Poly`，但該問題由[另一份 RFC](https://github.com/rust-lang/rfcs/pull/379) 涵蓋。

目前迄今最常用的格式化特徵是 `Show`，而這些格式化特徵的實用性隨時間已逐漸降低。本 RFC 提議移除的特徵僅是對所提供型別確實實作了相關格式化特徵的斷言，已知幾乎沒有這些特徵的實作在實作方式上有所不同。

此外，還有兩個繼承自古老 C 語言的奇特之處：

* `d` 和 `i` 都連結到 `Signed`
* 人們可能合理地期望 `Binary` 特徵使用 `b` 作為其指定符

本 RFC 建議保留其餘特徵。其理由是，它們一般代表基本型別的替代表示形式，並且在使用 C/Python/Ruby 等其他格式語法時也常常被預期支援。

當然，以向後相容的方式重新添加這些特徵是可能的。

#### Format type for `Binary`（`Binary` 的格式類型）

隨著 `Bool` 特徵的移除，本 RFC 建議將 `Binary` 的指定符從 `t` 改名為 `b`。

#### Combining all traits（合併所有特徵）

一個可能的替代方案是用一個特徵取代多個特徵，例如：

```rust
pub trait Show {
    fn fmt(...);
    fn hex(...) { fmt(...) }
    fn lower_hex(...) { fmt(...) }
    ...
}
```

這個設計有許多優點：

* 無需考慮眾多特徵，只需考慮一個特徵。
* 所有型別自動實作全部格式類型，或完全不實作。
* 在假設性的世界中，若可以在執行時期構建格式字串，這將簡化此類函式的簽名。所有參數的具體型別將為 `&Show`，然後若執行時期的格式字串提供了 `:x` 或 `:o`，它將直接委派給相關的特徵方法。

這個設計也有許多缺點，這促使本 RFC 建議保持現有特徵的分離。

* 型別實作了相關格式化特徵的「靜態斷言」幾乎不復存在，因為所有型別要麼實作所有格式化特徵，要麼一個都不實作。
* `Show` 特徵的文件變得有些令人不知所措，因為不再能立即清楚地看出應為哪個目的覆寫哪個方法。
* 假設性的執行時期格式字串構建可以找到不同的參數接收系統。

#### Method signature（方法簽名）

目前每個格式化特徵的簽名如下：

```rust
fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result;
```

這意味著所有格式化都被視為串流導向的操作，其中 `f` 是一個接收位元組的接收端。`fmt::Result` 型別表示發生了某種「寫入錯誤」，但不傳遞任何額外資訊。

這個 API 有一些奇特之處：

* `Formatter` 型別有固有的 `write` 和 `write_fmt` 方法，用於配合 `write!` 巨集，並回傳一個 `fmt::Result` 的實例。
* `Formatter` 型別也實作了 `std::io::Writer` 特徵，以便能夠傳遞 `&mut Writer`。
* 這依賴巨集的鴨子型別，以及固有的 `write_fmt` 方法優先於 `Writer` 的 `write_fmt` 方法，以便回傳正確型別的錯誤。
* `Result` 回傳型別是一個列舉，恰好只有一個變體：`FormatError`。

整體來說，這個簽名在「給我一個接收端讓我寫入，並讓我在發生錯誤時回傳錯誤」的意義上似乎是合適的。基於此，本 RFC 建議將所有格式化特徵標記為 `#[unstable]`。

### Macros（巨集）

有許多前置巨集與格式語法互動：

* `format_args`
* `format_args_method`
* `write`
* `writeln`
* `print`
* `println`
* `format`
* `fail`
* `assert`
* `debug_assert`

除了 `format_args` 和 `format_args_method` 之外，所有這些都是以 `macro_rules!` 定義的巨集。

#### Common syntax（通用語法）

所有這些巨集都接受某種形式的前綴，而尾部後綴始終是格式語法的某種實例化。後綴部分建議視為 `#[stable]`，以下各節將詳細討論每個巨集的前綴及語義。

#### format_args

這個巨集的基本用途是產生一個型別為 `&fmt::Arguments` 的值，代表一個待處理的格式計算。這個結構體之後可以在某個時機傳遞給 `std::fmt` 中的方法來實際執行格式化。

此巨集的前綴是某個「可呼叫的東西」，可以是頂層函式或閉包。它無法呼叫方法，因為 `foo.bar` 不是在 `foo` 上呼叫 `bar` 方法的「可呼叫東西」。

理想情況下，這個巨集不需要前綴，可以像這樣呼叫：

```rust
use std::fmt;

let args = format_args!("Hello {}!", "world");
let hello_world = fmt::format(args);
```

不幸的是，若沒有 [RFC 31][rfc-31] 的實作，這是不可能的。因此，本 RFC 提議對此巨集及其語法採取 `#[stable]` 考量。

[rfc-31]: https://github.com/rust-lang/rfcs/blob/master/active/0031-better-temporary-lifetimes.md

#### format_args_method

這個巨集的用途是解決 `format_args` 巨集未能涵蓋的「呼叫此方法」情況。引入這個巨集相當晚，是為了解決當時不允許 `&*trait_object` 的問題。然而，現在（由於 DST）已經允許了。

本 RFC 提議立即移除這個巨集。此巨集的主要使用者是 `write!`，這意味著以下目前能編譯的程式碼將需要重寫：

```rust
let mut output = std::io::stdout();
// note the lack of `&mut` in front
write!(output, "hello {}", "world");
```

`write!` 巨集將被重新定義為：

```rust
macro_rules! write(
    ($dst:expr, $($arg:tt)*) => ({
        let dst = &mut *$dst;
        format_args!(|args| { dst.write_fmt(args) }, $($arg)*)
    })
)
```

這裡的目的是在閉包*外部*借用 `$dst`，以確保閉包不會借用過多內容。否則，像這樣的程式碼將被禁止：

```rust
write!(&mut my_struct.writer, "{}", my_struct.some_other_field);
```

#### write/writeln

這兩個巨集以「某個指向 writer 的指標」作為參數前綴，然後將資料格式化寫入 writer（並回傳 `write_fmt` 的回傳值）。這些巨集最初設計為第一個參數需要 `&mut T`，但今天由於使用了 `format_args_method`，它們可以接受任何能回應 `write_fmt` 的 `T`。

本 RFC 建議在進行上述修改（移除 `format_args_method`）後，將這兩個巨集標記為 `#[stable]`。`writeln` 的 `ln` 後綴將在稍後討論。

#### print/println

這兩個巨集不需要前綴，其語義是列印到*任務本地的* stdout 串流。任務本地串流的用途是提供某種形式的緩衝，使 stdout 列印具有一定效能。

本 RFC 建議將這兩個巨集標記為 `#[stable]`。

##### The `ln` suffix（`ln` 後綴）

`println` 這個名稱是 Rust 中少數幾個接受類似 C 的縮寫而非更冗長但清晰的 `print_line` 的地方之一（舉例而言）。由於其他語言的壓倒性先例（甚至 Java 也使用 `println`！），這被視為該規則可接受的特殊情況。

#### format

這個巨集不需要前綴，並回傳一個 `String`。

在早期的 Rust 中，這個巨集被稱為其較短的名稱 `fmt`。此外，`format` 這個名稱與模組名稱 `fmt` 在某種程度上不一致。儘管如此，本 RFC 建議將此巨集視為 `#[stable]`，因為它委派給 `std::fmt` 模組中的 `format` 方法，類似於 `write!` 巨集委派給 `fmt::write` 的方式。

#### fail/assert/debug_assert

這些巨集的格式字串部分建議作為本 RFC 的一部分視為 `#[stable]`。這些巨集本身的穩定性不在本 RFC 的考量範圍之內。

### Freestanding Functions（獨立函式）

`std::fmt` 模組中有許多[獨立函式](http://doc.rust-lang.org/std/fmt/index.html#functions)需要考慮是否穩定化。

* `fn format(args: &Arguments) -> String`

  本 RFC 建議標記為 `#[experimental]`。這個方法在很大程度上是此模組的實作細節，應改以下列方式使用：

  ```rust
  let args: &fmt::Arguments = ...;
  format!("{}", args)
  ```

* `fn write(output: &mut FormatWriter, args: &Arguments) -> Result`

  令人驚訝的是，這個函式的參數不是 `Writer`，而是 `FormatWriter`。從技術上來說，這是由於 core/std 的分離以及此函式在 core 中定義而 `Writer` 在 std 中定義所致。

  本 RFC 建議將此函式標記為 `#[experimental]`，因為 `Writer` 上存在 `write_fmt` 方法來執行對應的操作。因此，我們可能希望移除這個函式，改用 `FormatWriter` 上的 `write_fmt` 方法。

  理想情況下，應將此方法從公開 API 中移除，因為它只是 `write!` 巨集的實作細節。

* `fn radix<T>(x: T, base: u8) -> RadixFmt<T, Radix>`

  這個函式有些格格不入，因為它是一個建構子，但並不遵循現有的 `Type::new` 慣例。這個函式的用途是提供以任意進位格式化數字的能力。預設格式指定符 `:o`、`:x` 和 `:t` 本質上是這個函式的簡寫，只是這些格式類型對每個進位有專門的實作，而非通用實作。

  本 RFC 提議將此函式視為 `#[unstable]`，因為其位置和命名有些令人質疑，但其功能是有需求的。

### Miscellaneous items（其他項目）

* `trait FormatWriter`

  這個特徵目前是格式化的實際實作策略，在 libcore 中有特殊定義。它很少在 libcore 之外使用。建議標記為 `#[experimental]`。

  有可能將 `Reader` 和 `Writer` 移至 libcore，並以關聯項目作為錯誤型別，這樣就可以完全消除 `FormatWriter` 特徵。由於這種可能性的存在，在探索替代方案的同時，這個特徵暫時維持實驗性狀態。

* `struct Argument`、`mod rt`、`fn argument`、`fn argumentstr`、
   `fn argumentuint`、`Arguments::with_placeholders`、`Arguments::new`

  這些是 `Arguments` 結構體以及 `format_args!` 巨集展開的實作細節。建議將它們標記為 `#[experimental]` 和 `#[doc(hidden)]`。理想情況下，應有某種形式的基於巨集的私有衛生機制，讓這些真正成為私有的，但很可能最終這些只是變得穩定，我們必須永遠與它們共存。

* `struct Arguments`

  這是「待處理格式字串」的表示，可用於安全地在其上執行 `Formatter`。本 RFC 建議標記為 `#[stable]`。

* `struct Formatter`

  此實例被傳遞給所有格式化特徵方法，並包含用於遵守格式化旗標的輔助方法。本 RFC 建議標記為 `#[unstable]`。

  本 RFC 也建議棄用所有公開欄位，改以存取器方法取代。這有助於提供未來的擴充性，同時防止未來不必要的修改。

* `enum FormatError`

  這個列舉只有一個實例 `WriteError`。建議改為 `struct` 並重新命名為 `Error`。其用途是表示格式化過程中發生了錯誤，但除了「發生了錯誤」之外，它不提供通用方法來傳遞任何其他資訊，以維持今天使用的人體工學。強烈建議 `Show` 及其相關特徵的實作是不可失敗的，只有當底層 `Formatter` 本身回傳錯誤時才產生錯誤。

* `Radix`/`RadixFmt`

  與 `radix` 函式相同，本 RFC 建議對這兩個功能都採取 `#[unstable]` 的態度。

## Drawbacks（缺點）

今天的巨集系統必然需要匯出格式化系統的許多實作細節，這是令人遺憾的。

## Alternatives（替代方案）

詳細描述中已針對各個方面列出了許多替代方案。

## Unresolved questions（未解決的問題）

* 考慮到本 RFC 中建議的穩定性等級，在執行時期構建格式字串的可行性和重要性有多高？
