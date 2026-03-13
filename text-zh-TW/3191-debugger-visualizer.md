> 本文為 [RFC 3191](https://rust-lang.github.io/rfcs/3191-debugger-visualizer.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `debugger_visualizer`
- Start Date: 2021-11-01
- RFC PR: [rust-lang/rfcs#3191](https://github.com/rust-lang/rfcs/pull/3191)
- Rust Issue: [rust-lang/rust#95939](https://github.com/rust-lang/rust/issues/95939)

## 摘要
[summary]: #summary

本 RFC 旨在透過讓 Rust 開發者能夠將除錯器視覺化腳本與其 crate 一同打包，來改善 Rust 開發者的除錯體驗。

## 動機
[motivation]: #motivation

大多數（若非全部）Rust 開發者在某個時間點都需要對其 crate 中的問題進行除錯。嘗試以型別在記憶體中的實際排列方式來檢視它們，並不總是最直觀的方式。此外，當檢視來自外部 crate 的型別時，資訊更難以解讀。

許多語言和除錯器讓開發者能夠控制型別在除錯器中的顯示方式。這些被稱為「除錯器視覺化」或「除錯器檢視」。除錯器檢視對某些型別來說只是便利功能，例如 `Vec<T>`，但對於 `HashMap<T>` 這類型別則至關重要，因為需要非簡單的邏輯才能正確顯示型別的內容。

例如，給定以下 `HashMap<T>` 實例：
```rust
fn main() {
    let mut map = HashMap::new();
    map.insert(1, 1);
    map.insert(2, 2);
    map.insert(3, 3);
}
```

在 Windows 除錯器（WinDbg）下檢視，會顯示以下內容：
```text
> Variables
  > map: [Type: std::collections::hash::map::HashMap<i32,i32,std::collections::hash::map::RandomState>]
    > [+0x000] base: [Type: hashbrown::map::HashMap<i32,i32,std::collections::hash::map::RandomState,alloc::alloc::Global>]
      > [+0x000] hash_builder: [Type: std::collections::hash::map::RandomState]
      > [+0x010] table: [Type: hashbrown::raw::RawTable<tuple$<i32,i32>,alloc::alloc::Global>]
        > [+0x000] table: [Type: hashbrown::raw::RawTableInner<alloc::alloc::Global>]
          > [+0x000] bucket_mask: 0x3 [Type: unsigned __int64]
          > [+0x008] ctrl [Type: core::ptr::non_null::NonNull<u8>]
          > [+0x010] growth_left: 0x0 [Type: unsigned __int64]
          > [+0x018] items: 0x3 [Type: unsigned __int64]
          > [+0x000] alloc: [Type: alloc::alloc::Global]
        > [+0x000] marker: [Type: core::marker::PhantomData<tuple$<i32,i32> >]
        ...
```

套用 Natvis 後，WinDbg 結果如下：
```text
> Variables
  > map: { len=0x1 } [Type: std::collections::hash::map::HashMap<i32,i32,std::collections::hash::map::RandomState>]
    > [<Raw View>] [Type: std::collections::hash::map::HashMap<i32,i32,std::collections::hash::map::RandomState>]
    > [len]: 0x1 [Type: unsigned __int64]
    > [capacity]: 0x3
    > [state]: [Type: std::collections::hash::map::RandomState]
    > ["1"]: 1 [Type: int]
    > ["2"]: 2 [Type: int]
    > ["3"]: 3 [Type: int]
```

目前，Rust 透過 Natvis 檔案或 Python 腳本的 pretty printer，為其標準函式庫中定義的少數型別提供視覺化。然而，這種支援缺乏彈性；更新它需要修改 Rust 工具鏈本身，並且需要使用工具鏈的本地建置版本，或者等待新的上游工具鏈建置。對於普通 crate 的開發者而言，僅為了為其 crate 添加視覺化就去更新 Rust 工具鏈是不切實際的。

本 RFC 的預期成果是設計一種方式，讓開發者能夠將除錯器視覺化與其 crate 無縫整合。這意味著：

* 任何開發者都可以為其 crate 添加除錯器視覺化。
* 如果 Rust 開發者使用了包含除錯器視覺化的 crate，那麼在除錯器下檢視時，這些外部 crate 的視覺化將「直接運作」，無需任何手動設定。
* 支援現有的除錯視覺化系統。我們不建議定義新的除錯器視覺化系統；那將是一項龐大的工程，並且會忽視現有系統的價值。
* 對程式碼品質或大小沒有影響。
* 對不使用除錯器視覺化的 crate 沒有影響。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

本 RFC 探討透過 Natvis 和（或）pretty printer 讓 Rust 的除錯器視覺化可擴展。我們想要實現的場景是：

* Alice 發布了一個 crate，例如 `cool_stuff`。Alice 為 `cool_stuff` 編寫了除錯器視覺化，並將其包含在 crate 中。
* Bob 正在撰寫一個新的 Rust 應用程式。在 Bob 應用程式的 crate 依賴圖深處，某個 crate 使用了 `cool_stuff`。
  （Bob 甚至不知道除錯器視覺化的存在。）
* 當 Bob 在除錯應用程式並檢查資料結構時，
  他在除錯器中遇到了 `cool_stuff::CoolType` 的一個實例。
  由於 Rust 編譯器已將 Alice 編寫的 Natvis 視覺化嵌入到二進位檔的除錯資訊中，且除錯器能夠載入並提供 Natvis 視覺化，`CoolType` 的值會使用其定義的除錯器檢視顯示。Bob 不需要事先了解除錯器視覺化的工作原理，也不需要知道 Alice 是否編寫了任何除錯器視覺化。從 Bob 的角度來看，對 `CoolType` 的除錯「直接就能運作」。

同樣的概念也應適用於在 LLDB 和 GDB 下定義和檢視的 pretty printer。

### 範例：`regex` crate

為了讓這個說明不那麼抽象，讓我們考慮一個重要的社群 crate，一個將受益於除錯器視覺化的 crate，例如 `regex` crate。Carol 正在撰寫一個使用 `regex` 掃描大型輸入檔案的應用程式。應用程式程式碼大致如下：

```rust
// search for "#define FOO nnn"
fn find_c_defines(input: &str) {
    let rx = Regex::new(r#"^#define\s+(\w+)\s+([0-9]+)\s*(//(.*))?"#).unwrap();
    for captures in rx.captures_iter(input) {
        let my_match: Match = captures.get(1).unwrap();
        do_some_work(my_match.as_str());
    }
}
```

假設 Carol 正在除錯這個應用程式，`do_some_work()` 中有一個問題（也許某個程式碼路徑觸發了 panic）。Carol 想要查看應用程式在 `find_c_defines` 函式內部的狀態，她特別想看看 `captures` 的狀態。於是她選取 `find_c_defines` 呼叫框架並查看區域變數視窗。

不幸的是，除錯器對 `captures` 變數的檢視完全沒有提供任何有用的資訊。它只顯示類似這樣的內容：

```text
> Variables
  > captures: {...}
    > text: "...the entire input text..."
    > locs: {...}
      > __0: (4) vec![None, None, None, None]
      > named_groups: (refs:2) size=0, capacity=1
        > [raw]: alloc::sync::Arc<std::collections::hash::map::HashMap<...>>
          > ptr: {pointer:0xNNNNNNNN}
            > pointer: {...}
              > strong: {...}
              > weak: {...}
              > data: size=0, capacity=1
                > base: {...}
                  > hash_builder: {...}
        ...
```

除錯器顯示的是資料的結構，而非其含義。這對 Carol 而言並不實用。即使是 `regex` 的實作者也很難知道如何解讀這些內容。實際上，在嘗試理解 captures 變數的狀態時，`Captures` 型別定義了幾個方法，能以 Rust 開發者希望從這個變數中提取的資訊角度呈現真實情況。為了有意義地理解 `Captures` 型別真正想告訴我們的內容，在除錯器中以不同方式視覺化這些資料將非常有幫助。

我們_想要_的是類似這樣的結果：

```text
> Variables:
  > captures: {...}
    > 1: "SOME_CONSTANT"
    > 2: "42"
    > 3: "// some developer comment"
```

本 RFC 將說明如何支援添加 Natvis 以及 GDB 的 pretty printer。

Natvis 受以下工具支援：

* Windows 除錯器（WinDbg）
* Visual Studio 除錯器

Pretty printer 受以下工具支援：

* GDB
* LLDB

對 Rust 開發者來說，為其 crate 添加除錯器視覺化應該是容易的。

### 支援 Natvis

本節說明 Microsoft 的 Natvis 如何在 Rust 中獲得支援。

要使用 Natvis，開發者需要撰寫 XML 文件，使用 natvis 結構描述描述除錯器型別應如何顯示。（參見：https://docs.microsoft.com/en-us/visualstudio/debugger/create-custom-views-of-native-objects?view=vs-2019）Natvis 檔案提供模式，用於比對型別名稱，並針對比對到的型別說明如何顯示這些型別。這允許對泛型型別提供有限的支援。

Rust 開發者可以在其 crate 中添加一個或多個 Natvis 檔案。透過使用新的 Rust 屬性 `#![debugger_visualizer]`，如果目標是 `rlib`，編譯器將把 Natvis 檔案的內容編碼到 crate 中繼資料中。如果目標是 `dll` 或 `exe`，則會為每個 Natvis 檔案設定 `/NATVIS` MSVC 連結器旗標，這將把 Natvis 視覺化嵌入到 PDB 中。

要提供 Natvis 檔案，開發者需要使用 Natvis XML 語法建立一個檔案，並透過本 RFC 所提議的新屬性 `#![debugger_visualizer]` 來參照它。

以如何使用此屬性為例，考慮一個具有以下目錄結構的 crate `foo`：

```text
/Cargo.toml
/Foo.natvis (注意：Natvis 檔案不必與 crate 名稱相符。)
  +-- src
      +-- main.rs
```

其中 `main.rs` 包含：

```rust
#![debugger_visualizer(natvis_file = "../Foo.natvis")]

/// A rectangle in first quadrant
struct FancyRect {
    pub x: f32,
    pub y: f32,
    pub dx: f32,
    pub dy: f32,
}

fn main() {
    let mut fancy_rect = FancyRect::new(10.0, 10.0, 5.0, 5.0);
    println!("FancyRect: {:?}", fancy_rect);
}
```

而 `Foo.natvis` 包含：

```xml
<?xml version="1.0" encoding="utf-8"?>
<AutoVisualizer xmlns="http://schemas.microsoft.com/vstudio/debugger/natvis/2010">
    <Type Name="foo::FancyRect">
      <DisplayString>({x},{y}) + ({dx}, {dy})</DisplayString>
      <Expand>
        <Synthetic Name="LowerLeft">
          <DisplayString>({x}, {y})</DisplayString>
        </Synthetic>
        <Synthetic Name="UpperLeft">
          <DisplayString>({x}, {y + dy})</DisplayString>
        </Synthetic>
        <Synthetic Name="UpperRight">
          <DisplayString>({x + dx}, {y + dy})</DisplayString>
        </Synthetic>
        <Synthetic Name="LowerRight">
          <DisplayString>({x + dx}, {y})</DisplayString>
        </Synthetic>
      </Expand>
    </Type>
</AutoVisualizer>
```

在 WinDbg 下檢視時，`fancy_rect` 變數將顯示如下：

```text
> Variables:
  > fancy_rect: (10, 10) + (5, 5)
    > LowerLeft: (10, 10)
    > UpperLeft: (10, 15)
    > UpperRight: (15, 15)
    > LowerRight: (15, 10)
```

### 支援 Pretty Printer

本節說明 GDB 的 pretty printer 如何在 Rust 中獲得支援。

要使用 pretty printer，開發者需要撰寫 Python 腳本，描述在 GDB/LLDB 中載入時型別應如何顯示。（參見：https://sourceware.org/gdb/onlinedocs/gdb/Pretty-Printing.html#Pretty-Printing）Pretty printer 提供模式，用於比對型別名稱，並針對比對到的型別描述如何顯示這些型別。（關於如何撰寫 pretty printer，參見：https://sourceware.org/gdb/onlinedocs/gdb/Writing-a-Pretty_002dPrinter.html#Writing-a-Pretty_002dPrinter）。

Rust 開發者可以在其 crate 中添加一個或多個 pretty printer。這是在 Rust 編譯器中透過 Python 腳本完成的。透過使用本 RFC 所提議的新 Rust 屬性 `#![debugger_visualizer]`，編譯器將確保所指定的 pretty printer 內容被添加到所產生的 `ELF` 的 `.debug_gdb_scripts` 區段中。

要提供 pretty printer，開發者需要使用上述語法建立一個 pretty printer，並透過 `#![debugger_visualizer]` 屬性參照它，如下所示：

```rust
#![debugger_visualizer(gdb_script_file = "../foo.py")]
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

在 rustc 中，將添加一個新的內建屬性 `#[debugger_visualizer]`，它會指示編譯器取得除錯器視覺化工具的指定檔案路徑，並將其添加到正在建置的當前二進位檔中。所指定的檔案路徑必須相對於屬性所在位置，其解析方式與 `include_str!` 巨集中路徑的解析方式相同。此屬性將直接以模組為目標，這意味著當放置在模組層級時，`#![debugger_visualizer]` 語法同樣有效。這也允許將此屬性用作 crate 層級屬性，當放置在頂層 crate 檔案 `lib.rs` 或 `main.rs` 時，它與一般模組項目不同。

例如，以下屬性的使用方式是有效的：

其中 `main.rs` 包含：

```rust
#![debugger_visualizer(natvis_file = "../main.natvis")]

#[debugger_visualizer(natvis_file = "../foo.natvis")]
mod foo;
```

而 `bar.rs` 包含：

```rust
#![debugger_visualizer(natvis_file = "../bar.natvis")]
```

在第一種情況下，屬性使用頂層 crate 原始檔的內部屬性語法，作為 crate 層級屬性套用於 crate。它也使用外部屬性語法套用到模組 foo。在第二種情況下，屬性使用內部屬性語法套用到模組 bar，這同樣有效，因為它仍然以一個模組為目標。

此屬性的唯一有效目標是模組或作為 crate 層級屬性使用。在任何其他目標上使用此屬性（例如型別或函式）將導致 rustc 引發需要解決的編譯器錯誤。

`#[debugger_visualizer]` 屬性將保留多個鍵，以便能夠指定正在套用的視覺化工具類型。以下鍵將作為本 RFC 的一部分被保留：

* `natvis_file`
* `gdb_script_file`

隨著更多視覺化方案的出現，未來可能會添加更多鍵，以確保 Rust 社群認為合適的任何除錯器都能有良好的除錯體驗。

例如，要指定 Natvis 檔案應被包含在正在建置的二進位檔中，應在 Rust 原始碼中添加以下屬性：

```rust
#![debugger_visualizer(natvis_file = "../foo.natvis")]
```

同樣可以指定一個 GDB Python 除錯腳本：

```rust
#![debugger_visualizer(gdb_script_file = "../foo.py")]
```

根據 Rust 目標，將選擇正確的除錯器視覺化工具並嵌入到輸出中。

Rust 編譯器將序列化透過 `#![debugger_visualizer]` 屬性所指定檔案的內容，並將其儲存在 crate 中繼資料中。此屬性可以多次使用，以允許為每個 crate 嵌入多個除錯器視覺化工具檔案。在產生最終二進位檔時，視覺化工具檔案的內容將從 crate 中繼資料中提取並寫入臨時目錄。

對於 Natvis 檔案的情況，`#![debugger_visualizer(natvis_file = "../foo.natvis")]`，如果使用 MSVC 工具鏈，編譯器將為當前 crate 以及其傳遞依賴項所指定的每個 Natvis 檔案設定 `/NATVIS:{.natvis file}` MSVC 連結器旗標。此連結器旗標確保所指定的 Natvis 檔案被嵌入到為正在建置的二進位檔所產生的 PDB 中。任何會產生 PDB 的 crate 類型都會嵌入所有適用的 Natvis 檔案。

對於 GDB pretty printer 的情況，`#![debugger_visualizer(gdb_script_file = "../foo.py")]`，編譯器將確保所指定的 pretty printer 集合被添加到所產生的 `ELF` 的 `.debug_gdb_scripts` 區段。`.debug_gdb_scripts` 區段採用以 null 結尾的項目列表，這些項目指定要在 GDB 中載入的腳本。此區段支援列出要直接載入的檔案，或嵌入將被執行的腳本內容。Rust 編譯器目前透過 `.debug_gdb_scripts` 區段使用前一種方法，為標準函式庫中的部分型別嵌入視覺化工具。此屬性將嵌入除錯腳本的內容，這樣就不需要在搜尋路徑中參照一個檔案。這已被證明是比依賴檔案路徑更可靠的方式，因為檔案路徑有時可能不穩定。

將傳入 rustc 的視覺化工具檔案內容序列化並編碼到 crate 中繼資料中，有幾個原因。

首先，Cargo 並不是唯一與 Rust 一起使用的建置系統。還有其他建置系統，例如 Bazel 和 Meson，它們支援直接驅動 Rust。對於更廣泛的社群而言，這可能是個小問題，但對於在這些系統上工作的人來說，透過 crate 中繼資料傳遞這些資訊是有益的。這樣一來，資訊只在葉節點進入依賴圖，建構依賴圖的程式碼不需要知道資訊如何或為何流過依賴圖。

其次，社群中也有人對支援二進位 crate 套件感興趣。也就是說，將 crate 編譯為 rlib，然後直接傳遞 rlib 而不重新建置整個函式庫。在確保 Natvis 檔案始終與 rlib 一起傳遞方面可能會變得非常困難，尤其是當 GDB 的除錯腳本和 WinDbg 的 JavaScript 除錯腳本等其他除錯視覺化也獲得支援時。將這些內容打包到 `rlib` 的 `rmeta` 中既簡單、可靠，而且似乎是「正確」的做法。

Rust 編譯器將負責收集透過 `#![debugger_visualizer]` 屬性在所有傳遞 crate 依賴項中指定的整組視覺化工具檔案，並將它們嵌入到 `.debug_gdb_scripts` 區段（用於 pretty printer），或傳遞給 `/NATVIS` MSVC 連結器旗標。例如，對於 Natvis 檔案的情況，所指定的 Natvis 檔案內容將被寫入臨時目錄中的新檔案，這些檔案將從該目錄被引入。這些檔案在臨時目錄中的路徑就是將被傳遞給 `/NATVIS` MSVC 連結器旗標的內容。

## 缺點
[drawbacks]: #drawbacks

這裡有一個缺點，那就是許多型別實作了 Debug trait，它已經指定了在除錯時應如何檢視型別。實作本 RFC 意味著 Rust 開發者必須手動為可能已經實作了 Debug trait 的型別指定 Natvis，這將是多餘的。目前，在除錯器中直接執行 Debug trait 是不可能的，因此需要手動定義才能獲得除錯器檢視。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 理由

此設計提供了一種簡單的機制，用於為給定的 crate 指定除錯器視覺化工具檔案，並根據目標將它們嵌入到產生的 PDB 或 ELF 中。使用此 crate 的 Rust 開發者不需要任何手動介入，就能在支援所指定視覺化工具的除錯器下查看時使除錯體驗正常運作。

此設計不會破壞 rustc 的任何現有用法。這個新功能將嚴格採用選擇性啟用（opt-in）的方式。Natvis 或 GDB pretty printer 語法可能對許多 Rust 開發者不熟悉，這可能導致需要一段時間來學習語法。由於此功能是可選的，使用具有型別除錯器視覺化工具的 crate 的消費者不需要經歷這個學習曲線。

### 替代方案

#### 替代方案 1：現有的 -C link-arg 旗標

支援此選項意味著不需要對 rustc 進行更改。更改將限於 Cargo，Cargo 將負責收集 Natvis 檔案集合並為每個 Natvis 檔案傳遞 `-Clink-arg=/NATVIS:{file-path}`。

此選項的缺點是它只會收集最頂層 manifest 的 Natvis 檔案。它不會遍歷依賴圖並找到所有相關的 Natvis 檔案，因此這只適用於產生 `DLL` 或 `EXE` 的目標，而不適用於 `.rlib`。

#### 替代方案 2：自訂建置腳本來設定 /NATVIS 連結器旗標

支援此選項意味著不需要對 Cargo 和 rustc 進行更改。每個獨立的 crate 都能夠建立一個自訂建置腳本，為每個 Natvis 檔案設定 rustc `link-arg` 旗標 `cargo:rustc-link-arg=/NATVIS:{file-path}`。

此選項的缺點是它會強迫所有 Rust 開發者手動建立建置腳本，並確保每次更新 Natvis 檔案集合時都保持最新。此選項也存在與上述相同的缺點，使用建置腳本只能為頂層 crate 設定添加 Natvis 的連結器引數。任何依賴項或傳遞依賴項都無法設定該連結器引數，以便將 Natvis 嵌入到產生的 PDB 中。此外，對於產生 `rlib` 的 crate，這也會遇到問題，因為 `rlib` 不會產生 PDB。

#### 替代方案 3：僅透過屬性內嵌 Natvis XML 片段

支援此選項意味著不需要對 Cargo 進行更改。此選項可以透過屬性和（或）過程巨集實作，它們可以存在於編譯器之外，並透過外部 crate 引入。Rustc 需要進行一些更改，以便從原始碼中收集所有屬性用法，並建立臨時檔案，這些臨時檔案可以透過 `/NATVIS` 連結器引數傳遞給 MSVC 連結器。對於 crate 依賴項，Natvis 片段可以合併並嵌入到 crate 中繼資料中，這樣 Natvis 仍然可以嵌入到最終產生的 PDB 中。

此選項的缺點是，如果只支援屬性語法，它將直接在 Rust 原始碼中添加大量冗餘內容。對於具有許多欄位的型別，或需要大量 Natvis 才能在除錯器中以有意義的方式視覺化的型別，這可能會分散對程式碼內容的注意力。如果無法將一些更複雜的 Natvis 描述提取到單獨的獨立 Natvis 檔案中，原始碼的可讀性可能會出現問題。此外，如果未來支援其他除錯視覺化格式，直接在原始碼中嵌入來自多個結構描述的大量視覺化腳本可能會使原始碼變得非常難以閱讀。

#### 替代方案 4：miri 在除錯器中執行 Debug impl 的 MIR

支援此選項意味著不需要對 Cargo 和 rustc 進行更改。這將帶來充分利用現有 `Debug` trait 實作的額外好處。許多 Rust 開發者已經實作了 `Debug` trait，用於格式化型別的顯示方式，這只會在任何除錯器下提升 Rust 的除錯品質。此選項還有一個額外的好處，即不需要 Rust 開發者對 crate 進行任何更改，因為它利用了現有的 `Debug` impl。

此選項的缺點是尚未對其可行性進行充分研究。這可能是一個很棒的潛在功能，可以簡化 Rust 的除錯，但如果沒有具體的資料來推動這個方向成為潛在的 RFC，我認為支援 Rust 社群已大量使用的系統中的除錯具有更高的優先順序。如果此選項在未來變得更可行，沒有任何阻礙它成為真正功能的因素。

#### 替代方案 5：使用 #[link] 屬性實作此功能

```rust
#[cfg_attr(target_platform="msvc",link(file="foo.natvis", arg="/NATVIS"))]
struct Foo;
```

支援此選項意味著 rustc 不需要新的屬性。此屬性目前已存在，在此屬性之上實作此功能將創建一種簡單的方式，在未來需要時放棄對此功能的支援。

此選項的缺點是在使用者體驗方面似乎不夠理想。它要求作者在較低的抽象層次進行操作，必須使用更通用的屬性並為其添加注解來處理特定的使用案例。使用更具針對性的屬性，即 `#![debugger_visualizer]`，允許作者簡單地指定應包含哪個除錯器視覺化工具檔案，並讓編譯器在幕後選擇正確的一個。

### 影響

如果不實作本 RFC 所描述的功能，Rust 的除錯品質，尤其是在 Windows 上，將繼續是一個困難的體驗。目前存在的視覺化工具只針對標準函式庫的部分內容。被使用的外部 crate 將沒有可用的除錯視覺化工具，這將使理解正在除錯的內容變得困難。

## 先前技術
[prior-art]: #prior-art

許多除錯器和語言已經解決了這個問題，其中一些的解決方式比其他的更靈活。

以下我們簡要介紹一些已知的除錯器檢視系統：

* Windows 除錯器（WinDbg）
* Visual Studio 除錯器（VS 除錯器）
* GDB/LLDB

### Windows 除錯器（WinDbg）

Natvis 是一個框架，用於自訂原生型別在除錯器下的顯示方式。Visual Studio Natvis 框架在 WinDbg 上開箱即用地受到支援。除錯器能夠透過 `.nvload` 命令載入 Natvis 檔案，並將其直接套用於已載入模組中的型別。WinDbg 也能夠載入已嵌入到二進位檔 PDB 中的 `.natvis` 檔案，並在套用這些視覺化工具後提供結果檢視。這允許非常流暢的除錯體驗，不依賴於手動載入 Natvis 檔案。

### Visual Studio 除錯器（VS 除錯器）

Visual Studio 除錯器也支援 Natvis。與 WinDbg 類似，VS 除錯器也能夠透過載入使用者指定的 `.natvis` 檔案即時套用 Natvis。與 WinDbg 一樣，它也支援載入嵌入在二進位檔 PDB 中的 `.natvis` 檔案，並自動將 Natvis 視覺化工具套用到來自該二進位檔的型別。

在使用 Visual Studio 建置 C++ 專案時，開發者可以透過 `.vcxproj` 檔案添加 Natvis 檔案。要將 Natvis 檔案添加到專案中，可以在 `.vcxproj` 檔案中添加以下內容：

```text
<ItemGroup>
  <Natvis Include="Foo.natvis" />
</ItemGroup>
```

### GDB/LLDB

GDB 和 LLDB 也支援除錯器檢視，但方式與 WinDbg 和 VS 除錯器不同。Natvis 不受 GDB 或 LLDB 支援，但它們支援 pretty printer。Pretty printer 的工作方式與 Natvis 類似，它們告訴除錯器在除錯器中查看型別時提供特定的視覺化。Pretty printer 以 Python 腳本的形式撰寫，然後必須匯入到除錯器中。當在除錯器中查看具有 pretty printer 的型別時，該檢視會自動顯示。Rust 編譯器目前為標準函式庫中有限的幾種型別定義了 pretty printer。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無。

## 未來可能性
[future-possibilities]: #future-possibilities

### 透過屬性內嵌 Natvis XML 片段

Rust 的除錯器視覺化支援可以透過添加對在原始碼中透過 `#![debugger_visualizer]` 屬性或新屬性定義視覺化的支援來改進。範例：

```rust
/// A rectangle in first quadrant
#![debugger_visualizer(
    natvis(r#"
        <DisplayString>({x},{y}) + ({dx}, {dy})</DisplayString>
        <Item Name="LowerLeft">({x}, {y})</Item>
        <Item Name="UpperLeft">({x}, {y + dy})</Item>
        <Item Name="UpperRight">({x + dx}, {y + dy})</Item>
        <Item Name="LowerRight">({x + dx}, {y})</Item>
    "#))]
struct FancyRect {
    x: f32,
    y: f32,
    dx: f32,
    dy: f32,
}
```

目前 `#[debugger_visualizer]` 屬性只允許以模組為目標，這包括當以頂層 `*.rs` 原始檔為目標時用作 crate 層級屬性。如果要重用同一個屬性來支援這一點，可以更新它以允許以型別為目標。

### 透過巨集內嵌 Natvis XML 片段

我們可能希望允許開發者使用偽巨集呼叫語法來提供 Natvis 描述，而不是屬性。使用屬性的一個缺點是，從語法角度來看，屬性必須在型別的定義處指定。由於 Natvis 描述可能相當龐大，這將使在閱讀或編輯型別定義的同時查看 rustdoc 注釋變得困難。

為了解決這個問題，我們可以定義一個 `natvis!` 巨集，並像這樣使用它：

```rust
use std::dbgvis::natvis;

/// A rectangle in first quadrant
struct FancyRect {
    x: f32,
    y: f32,
    dx: f32,
    dy: f32,
}

natvis!(FancyRect, r#"
    <DisplayString>({x},{y}) + ({dx}, {dy})</DisplayString>
    <Item Name="LowerLeft">({x}, {y})</Item>
    <Item Name="UpperLeft">({x}, {y + dy})</Item>
    <Item Name="UpperRight">({x + dx}, {y + dy})</Item>
    <Item Name="LowerRight">({x + dx}, {y})</Item>
"#);
```

`natvis!` 呼叫將指定視覺化套用到的型別名稱，以及 XML 片段。這將讓開發者能夠自由地將視覺化放置在 crate 中的任何位置，而不是在每個型別的定義處。

## 參考資料

* Natvis
  + [Create custom views of C++ objects in the debugger using the Natvis framework](https://docs.microsoft.com/en-us/visualstudio/debugger/create-custom-views-of-native-objects)
  + [Visual Studio native debug visualization (natvis) for C++/WinRT](https://docs.microsoft.com/en-us/windows/uwp/cpp-and-winrt-apis/natvis)
  + https://docs.microsoft.com/en-us/windows-hardware/drivers/debugger/native-debugger-objects-in-natvis

* Pretty Printer
  + [Writing a Pretty Printer](https://sourceware.org/gdb/onlinedocs/gdb/Writing-a-Pretty_002dPrinter.html#Writing-a-Pretty_002dPrinter)
  + [The .debug_gdb_scripts section](https://sourceware.org/gdb/onlinedocs/gdb/dotdebug_005fgdb_005fscripts-section.html)
