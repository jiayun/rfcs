> 本文為 [RFC 1721](https://rust-lang.github.io/rfcs/1721-crt-static.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `crt_link`
- Start Date: 2016-08-18
- RFC PR: [rust-lang/rfcs#1721](https://github.com/rust-lang/rfcs/pull/1721)
- Rust Issue: [rust-lang/rust#37406](https://github.com/rust-lang/rust/issues/37406)

## 摘要
[summary]: #summary

透過引入三個相互獨立且通用的功能，使編譯器能夠選擇以動態或靜態方式連結平台的標準 C 執行時期（"CRT"）。其中一個功能很可能永遠不會穩定化，可視為 std 的實作細節。這些功能不需要編譯器或語言本身具備對 C 執行時期存在的內建知識。

最終結果是 rustc 將能夠重複使用現有的 MSVC 和 musl 目標標準函式庫二進位檔，以建置靜態或動態連結 libc 的程式碼。

本設計也為改善 dllimport/dllexport 的支援以及 CPU 特定功能鋪路，特別是在與 [std-aware cargo] 結合使用時。

[std-aware cargo]: https://github.com/rust-lang/rfcs/pull/1133

## 動機
[motivation]: #motivation

目前所有 rustc 目標都硬性編碼了連結原生 C 執行時期的方式。例如 `x86_64-unknown-linux-gnu` 目標動態連結到 glibc，`x86_64-unknown-linux-musl` 靜態連結到 musl，而 `x86_64-pc-windows-msvc` 則動態連結到 MSVCRT。然而在許多使用情境下，這些預設決策並不適用。例如 Alpine Linux 上的二進位檔希望動態連結到 musl，而在 Windows 上建立可攜式二進位檔最簡單的方式就是靜態連結到 MSVCRT。

目前 rustc 除了定義全新的目標規格並為其發布一份標準函式庫建置之外，沒有其他機制來完成這件事。由於目標規格必須以目標三元組（target triple）描述，而目標三元組有既定的命名慣例，這種方案並不符合其中，因此我們一直避免這樣做。

## 詳細設計
[design]: #detailed-design

本 RFC 向編譯器和 Cargo 引入三個獨立的功能。結合使用時，它們將使編譯器能夠改變 C 標準函式庫以動態或靜態方式連結。單獨來看，每個功能都是現有功能的自然延伸，且各自都具有獨立的實用性。

一個關鍵洞見是：就實際目的而言，_標準函式庫的_目的碼（object code）不需要根據 C 執行時期的連結方式而改變；儘管在 Windows 上確實_通常_很重要，需要根據連結類型正確管理 dllimport/dllexport 屬性的使用，而 C 程式碼也需要根據連結類型以特定選項編譯。因此，透過正確地操控傳遞給連結器的參數，技術上是可以從單一 std 二進位檔產生靜態或動態連結 libc 的 Rust 執行檔和動態函式庫的。

第二個洞見是，現有許多尚未解決的使用情境需要設定硬體架構、底層平台或執行時期的功能 [1]，這些情境要求整個「世界」（可能包含 std）以特定方式編譯。C 執行時期連結方式就是這類需求的另一個例子。

[1]: https://internals.rust-lang.org/t/pre-rfc-a-vision-for-platform-architecture-configuration-specific-apis/3502

基於這些觀察，我們可以設計一個跨平台的解決方案，橫跨 Cargo 和編譯器，使 Rust 程式能夠僅使用單一 std 二進位檔連結到動態或靜態 C 函式庫。作為未來工作，本 RFC 討論了所提方案如何擴展以針對特定 C 連結情境重新建置 std（這在 Windows 上可能因 dllimport 和 dllexport 問題而有些微優勢）；以及此方案如何自然地延伸至在修改過的 CPU 功能下重新編譯 std。

本 RFC *不*提議統一各平台的 C 執行時期連結方式（例如一律動態或一律靜態），而是將該決策留給各目標以及未來工作處理。

總結新機制如下：

- 透過 `-C target-feature=+crt-static` 或 `-C target-feature=-crt-static` 指定 C 執行時期連結方式。這將 `-C target-feature` 的含義從 LLVM 式的「CPU 功能」擴展至「Rust 目標功能」。此旗標現有的幾個特性——能夠以 `+` 新增或以 `-` 移除功能，以及自動降階為 `cfg` 值——對設計的後續面向至關重要。此目標功能將透過編譯器目標規格的小幅擴充加入各目標。
- 將 `cfg` 值降階為 Cargo 建置腳本環境變數。這將使建置腳本能夠了解目標的所有已啟用功能（如上述的 `crt-static`），以便例如在 MSVC 上正確編譯 C 程式碼。
- 延遲連結屬性（lazy link attributes）。此功能僅供 std 自有的 libc crate 使用，而且僅因為 std 以二進位形式發布，且在 Cargo 本身能夠重新建置 std 之前可能還需要很長時間。

### 指定動態/靜態 C 執行時期連結

編譯器現在將為相關目標支援新的 `target-feature` 旗標：`crt-static`。可在編譯器中透過以下方式啟用或停用：

```
rustc -C target-feature=+crt-static ...
rustc -C target-feature=-crt-static ...
```

目前所有 `target-feature` 旗標都直接傳遞給 LLVM，但本提案將 `target-feature` 的含義擴展至 Rust 目標特定功能。目標規格將能夠指定可定義的自訂目標功能，且大多數現有目標將定義一個預設關閉的新 `crt-static` 功能（musl 除外）。

`crt-static` 的預設值因目標而異。例如 `x86_64-unknown-linux-musl` 預設啟用，而 `arm-unknown-linux-musleabi` 預設關閉。

### 將 `cfg` 值降階為 Cargo 建置腳本環境變數

Cargo 將開始把編譯器的 `cfg` 值轉發至建置腳本。目前編譯器支援 `--print cfg` 旗標以列印內部 cfg 指令，Cargo 使用這些指令來實作平台特定的依賴。

當 Cargo 執行建置腳本時，它已會設定[若干環境變數][cargo-build-env]，現在還會額外設定一組 `CARGO_CFG_*` 環境變數。對於 `rustc --print cfg` 輸出的每個鍵，Cargo 都會設定對應的環境變數供建置腳本讀取。

[cargo-build-env]: http://doc.crates.io/environment-variables.html#environment-variables-cargo-sets-for-build-scripts

例如在本機上 `rustc --print cfg` 輸出：

```
target_os="linux"
target_family="unix"
target_arch="x86_64"
target_endian="little"
target_pointer_width="64"
target_env="gnu"
unix
debug_assertions
```

透過此機制，Cargo 會為此目標的建置腳本呼叫設定以下環境變數：

```
export CARGO_CFG_TARGET_OS=linux
export CARGO_CFG_TARGET_FAMILY=unix
export CARGO_CFG_TARGET_ARCH=x86_64
export CARGO_CFG_TARGET_ENDIAN=little
export CARGO_CFG_TARGET_POINTER_WIDTH=64
export CARGO_CFG_TARGET_ENV=gnu
export CARGO_CFG_UNIX
export CARGO_CFG_DEBUG_ASSERTIONS
```

如前一節所述，C 標準函式庫的連結方式將以目標功能指定，並降階為 `cfg` 值，從而使建置腳本能夠根據 C 標準函式庫連結方式修改編譯選項。這裡有一個重要的複雜情況：Rust 中的 `cfg` 值可被定義多次，目標功能就是如此。當 `cfg` 值被多次定義時，Cargo 會建立一個以逗號分隔值列表的單一環境變數。

因此對於啟用了以下功能的目標：

```
target_feature="sse"
target_feature="crt-static"
```

Cargo 會將其轉換為以下環境變數：

```
export CARGO_CFG_TARGET_FEATURE=sse,crt-static
```

透過此方法，建置腳本將能夠得知 C 標準函式庫的連結方式。這對 MSVC 目標尤為重要，因為該目標的程式碼需要根據 C 函式庫的連結方式以不同方式編譯。

此功能還附帶了通知建置腳本已選 CPU 功能的額外好處。例如一旦 `target_feature` 的 `#[cfg]` 穩定化，建置腳本就能知道它們可能要編譯的 C 程式碼是否啟用了 SSE/AVX 等功能。

在此變更之後，gcc-rs crate 將被修改以檢查 `CARGO_CFG_TARGET_FEATURE` 指令，並將其解析為已啟用功能的列表。若未啟用 `crt-static` 功能，它將在 MSVC 目標上以 `/MD` 編譯 C 程式碼，表示動態連結。否則若值為 `static`，則以 `/MT` 編譯程式碼，表示靜態連結。由於目前 MSVC 目標使用動態連結而 gcc-rs 以 `/MD` 編譯 C 程式碼，gcc-rs 將與現有及未來的 Rust MSVC 工具鏈保持前向和後向相容性，直到決定將 MSVC 工具鏈預設改為 `+crt-static`。

### 延遲連結屬性

將加入編譯器的最後一個功能是能夠「延遲」解讀原生函式庫的連結需求，根據下游 crate 的編譯時期 `cfg` 值（而非含有 `#[link]` 指令的 crate）來決定。此功能無意穩定化，而是以不穩定的實作細節形式存在於連結到 `std` 的 `libc` crate（但_不包含_部署到 crates.io 的穩定 `libc` crate）。

具體來說，`#[link]` 屬性將擴充接受新的參數 `cfg(..)`，例如：

```rust
#[link(name = "foo", cfg(bar))]
```

此 `cfg` 告訴編譯器，`#[link]` 標註僅在 `bar` 指令匹配時才適用。此解讀不在含有 `#[link]` 指令的 crate 編譯時進行，而在最終執行連結的 crate 編譯時進行。編譯器將以兩種方式使用此資訊：

* 當需要套用 `dllimport` 或 `dllexport` 時，它會評估最終編譯單元的 `#[cfg]` 指令，判斷上游 `#[link]` 指令是否適用。

* 當決定哪些原生函式庫應被連結時，編譯器會根據最終編譯的 `#[cfg]` 指令和上游 `#[link]` 指令來評估是否應連結。

### 自訂 C 執行時期的連結方式

有了上述功能，將進行以下修改，以在編譯時為下游 crate 選擇 C 執行時期的連結方式。

首先，`libc` crate 將被修改，加入如下的程式碼區塊：

```rust
cfg_if! {
    if #[cfg(target_env = "musl")] {
        #[link(name = "c", cfg(target_feature = "crt-static"), kind = "static")]
        #[link(name = "c", cfg(not(target_feature = "crt-static")))]
        extern {}
    } else if #[cfg(target_env = "msvc")] {
        #[link(name = "msvcrt", cfg(not(target_feature = "crt-static")))]
        #[link(name = "libcmt", cfg(target_feature = "crt-static"))]
        extern {}
    } else {
        // ...
    }
}
```

這告知編譯器：對於 musl 目標，若 CRT 靜態連結，則名為 `c` 的函式庫以靜態方式包含在 libc.rlib 中；若 CRT 動態連結，則名為 `c` 的函式庫以動態方式連結。MSVC 同理，靜態 CRT 意味著連結 `libcmt`，動態 CRT 意味著連結 `msvcrt`（如同今日的做法）。

最後，為 MSVC 編譯並靜態連結到 C 執行時期的範例如下：

```
set RUSTFLAGS=-C target-feature=+crt-static
cargo build --target x86_64-pc-windows-msvc
```

同樣地，為 musl 編譯但動態連結到 C 執行時期的範例如下：

```
RUSTFLAGS='-C target-feature=-crt-static' cargo build --target x86_64-unknown-linux-musl
```

### 未來工作

此處提議的功能旨在提供設定 C 執行時期連結方式所需的最低限度支援。然而主要缺點是選擇非預設 CRT 連結方式有些繁瑣。同樣地，選擇非預設的目標 CPU 功能也很繁瑣，兩者情況非常相似。最終，預期會有一種更符合人體工學的方法，讓使用者告知編譯器和 Cargo 所有「編譯程式碼生成選項」，而不必依賴今日的 `RUSTFLAGS`。

此外，可以說對於 Rust 而言，在 MSVC 上預設靜態連結到 CRT 而非動態連結會是「更正確」的選擇。儘管由於 C 元件的編譯方式，今日這樣做會是一個破壞性變更，但若本 RFC 得到實作，則在經過合理的過渡期後，未來變更預設值不應是破壞性變更。

本 RFC 中的支援意味著我們正在發布的確切構件將可同時用於動態和靜態連結 CRT。然而遺憾的是，在 MSVC 上，程式碼的編譯方式因是否連結到動態函式庫而有所不同。標準函式庫對 MSVCRT 的使用很少，所以目前這在實踐中不是問題，但存在未來受到限制的風險。不過預期 Cargo [最終將支援自訂編譯標準函式庫][std-aware cargo]。`crt-static` 功能將只是此邏輯的另一個輸入，因此若與上游構件不同，Cargo 會自訂編譯標準函式庫，從而解決此問題。

### 參考資料

- [關於 MSVCRT 靜態連結的 Issue]
  (https://github.com/rust-lang/libc/issues/290)
- [關於 musl 動態連結的 Issue]
  (https://github.com/rust-lang/rust/issues/34987)
- [關於全域程式碼生成設定問題的討論]
  (https://internals.rust-lang.org/t/pre-rfc-a-vision-for-platform-architecture-configuration-specific-apis/3502)
- [std-aware Cargo RFC]
  (https://github.com/rust-lang/libc/issues/290).
  一份教導 Cargo 建置標準函式庫的提案。未來 std 的重新建置很可能會受 `-C target-feature` 影響。
- [Cargo 關於建置腳本環境變數的文件]
  (https://github.com/rust-lang/libc/issues/290)

## 缺點
[drawbacks]: #drawbacks

* 使用 `RUSTFLAGS` 可能有些繁瑣，但如上所述，預計最終會有更符合人體工學的設定方法，涵蓋 `target-cpu` 等其他程式碼生成選項，同時也包含 CRT 的連結方式。

* 新增一個無意穩定化的功能（`#[link(.., cfg(..))]`）雖有些遺憾，但能夠繞過其運作方式中較棘手的問題。穩定的*語意*將是：對於某些目標，`--cfg crt_link=...` 指令會影響 CRT 的連結方式，無論如何這似乎都是值得追求的目標。

* `#[link(cfg(..))]` 的延遲語意從名稱上看並不那麼直觀（沒有其他 `cfg` 屬性以此方式處理）。但由於此功能服務於單一的實作特定目的且無意穩定化，這似乎是個次要問題。

## 替代方案
[alternatives]: #alternatives

* 一個替代方案是新增全新的目標，例如 `x86_64-pc-windows-msvc-static`。然而我們對此沒有很好的命名慣例，而且它也無法擴展到 `target-cpu` 等其他程式碼生成選項。此外，新增目標是個相當重量級的解決方案，我們必須開始發布新的構件等。

* 另一種可能性是開始在「目標名稱」中儲存元資料，例如 `x86_64-pc-windows-msvc+static`。然而這是一個相當廣泛的設計空間，可能與 Cargo 和建置腳本不相容，因此目前傾向於盡可能避免這個設計上的兔子洞。

* 最後，編譯器可以簡單地使用一個環境變數來指示 CRT 連結方式。建置腳本和編譯器都會讀取此變數，且編譯器會有自己的後門用於改變 C 函式庫的連結方式，類似上述的 `#[link(.., cfg(..))]`。

* 另一種方法[最近已被提出][rfc-1684]，由 rustc 定義一個環境變數來指定 C 執行時期種類。

[rfc-1684]: https://github.com/rust-lang/rfcs/pull/1684

* 與其將 `-C target-feature` 的語意擴展到「CPU 功能」之外，我們也可以新增一個專用旗標，例如 `-C custom-feature`。

## 未解決的問題
[unresolved]: #unresolved-questions

* 當 `cfg` 轉換為環境變數時，包含逗號的值該如何處理？這是一個不常見的邊界情況，建置腳本不應依賴此類值，但需要妥善處理。

* 延遲連結是否真的只有 std 的 libc 才需要？在我們發布比 std 更多預編譯二進位檔的世界中呢？
