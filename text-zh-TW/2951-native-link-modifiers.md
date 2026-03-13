> 本文為 [RFC 2951](https://rust-lang.github.io/rfcs/2951-native-link-modifiers.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `native_link_modifiers`
- Start Date: 2020-06-12
- RFC PR: [rust-lang/rfcs#2951](https://github.com/rust-lang/rfcs/pull/2951)
- Rust Issue: [rust-lang/rust#81490](https://github.com/rust-lang/rust/issues/81490)

## 摘要
[summary]: #summary

提供一個可擴充的機制，用於調整原生函式庫的連結行為，
可在 `#[link]` 屬性中使用（`#[link(modifiers = "+foo,-bar")]`），
也可在命令列上使用（`-l static:+foo,-bar=mylib`）。

## 動機
[motivation]: #motivation

有時候需要對原生函式庫的連結行為進行微調，
但目前沒有辦法套用這些調整。

舉例來說，某些靜態函式庫可能需要以完整封存（whole archive）的方式連結，
不丟棄任何物件檔案，因為其中某些符號看似未被使用，
實際上卻有某些效果。\
本 RFC 引入修飾符 `whole-archive` 來解決這個問題。

在其他情況下，我們需要連結位於特定路徑或不符合預設命名慣例的函式庫。\
本 RFC 引入修飾符 `verbatim`，讓連結器直接使用這類函式庫名稱。

本 RFC 也將 `static-nobundle` 連結類型重新表述為修飾符 `bundle`，
從而提供機會在未來某個版次（edition）邊界將靜態連結預設值改為非打包（non-bundling），
並有望使其穩定化。

通用語法提供了一種在未來新增更多此類修飾符的方式，
而無需引入新的連結類型。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

這是一個進階功能，預期不會被普遍使用。
如果您知道自己需要使用這些修飾符，請參閱參考層級說明。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 連結屬性與選項的現有語法

- 屬性：`#[link(name = "string", kind = "string", cfg(predicate))]`
（部分元件為選填。）
- 命令列選項：`-l kind=name:rename`（部分元件為選填。）

### 語法的提議擴充

- 屬性：`#[link(/* same */, modifiers = "+foo,-bar")]`。
- 命令列選項：`-l kind:+foo,-bar=name:rename`。

修飾符為布林值，且僅套用於 `name` 所指定的單一函式庫。\
`+` 代表啟用，`-` 代表停用，多個選項可以用逗號分隔，
對同一修飾符指定的最後一個布林值將生效。\
此符號借鑑自
[目標特性（target features）](https://doc.rust-lang.org/rustc/codegen-options/index.html#target-feature)
，語意應相同。

如果在命令列上指定了 `:rename` 元件，則除了名稱和連結類型之外，
修飾符也會被更新（使用串接方式）。

### 具體修飾符

#### `bundle`

僅與 `static` 連結類型相容。

`+bundle` 表示靜態函式庫中的物件檔案會被打包進產生的 crate
（例如 rlib），並在之後連結最終二進位檔時從該 crate 中使用。

`-bundle` 表示靜態函式庫以「名稱方式」被包含進產生的 rlib，
其物件檔案僅在連結最終二進位檔時才被引入，
而依名稱搜尋檔案也是在最終連結時進行。

此修飾符旨在取代由
[RFC 1717](https://github.com/rust-lang/rfcs/pull/1717) 定義的 `static-nobundle` 連結類型。

此修飾符目前的預設值為 `+bundle`，
但未來可能在某個版次邊界時更改。

#### `verbatim`

`+verbatim` 表示 `rustc` 本身不會在函式庫名稱上加上任何目標指定的前綴或後綴
（如 `lib` 或 `.a`），
並將盡力要求連結器也做同樣的事。

對於類 `ld` 的連結器，`rustc` 在傳遞函式庫時會使用 `-l:filename` 語法（注意冒號），
因此連結器也不會加上任何前綴或後綴。\
詳情請參閱 `ld` 文件中的 [`-l namespec`](https://sourceware.org/binutils/docs/ld/Options.html)。\
對於不支援任何 verbatim 修飾符的連結器（例如 `link.exe` 或 `ld64`），
函式庫名稱將原樣傳遞。

此修飾符的預設值為 `-verbatim`。

本 RFC 更改了由
[RFC 2627](https://github.com/rust-lang/rfcs/pull/2627) 指定的 `raw-dylib` 連結類型的行為。
`.dll` 後綴（或其他目標對應的後綴）現在會自動加上。\
如果您的 DLL 沒有 `.dll` 後綴，可以使用 `+verbatim` 來指定。

#### `whole-archive`

僅與 `static` 連結類型相容。

`+whole-archive` 表示靜態函式庫以完整封存方式連結，不丟棄任何物件檔案。

此修飾符對類 `ld` 的連結器轉換為 `--whole-archive`，
對 `link.exe` 轉換為 `/WHOLEARCHIVE`，對 `ld64` 轉換為 `-force_load`。\
對不支援此修飾符的連結器，此修飾符不產生任何效果。

此修飾符的預設值為 `-whole-archive`。

此修飾符的使用動機範例可在
[issue #56306](https://github.com/rust-lang/rust/issues/56306) 中找到。

#### `as-needed`

僅與 `dynamic` 和 `framework` 連結類型相容。

`+as-needed` 表示函式庫只有在命令列上指定的那個位置能滿足某些未定義符號時，
才會實際被連結，使其行為在這方面類似靜態函式庫。

此修飾符對類 `ld` 的連結器轉換為 `--as-needed`，
對 `ld64` 轉換為 `-dead_strip_dylibs` / `-needed_library` / `-needed_framework`。\
對不支援此修飾符的連結器（例如 `link.exe`），此修飾符不產生任何效果。

此修飾符的預設值目前尚不明確，部分目標目前指定為 `+as-needed`，部分則否。
我們可能希望嘗試將 `+as-needed` 設為所有目標的預設值。

此修飾符的使用動機範例可在
[issue #57837](https://github.com/rust-lang/rust/issues/57837) 中找到。

### 穩定性說明

修飾符語法可以獨立於任何具體修飾符進行穩定化。

所有具體修飾符起初均為不穩定（unstable），
可在有足夠需求時各自獨立進行穩定化。

### `-l` 與 `-Clink-arg(s)` 選項的相對順序

本 RFC 也提議保證 `rustc` 命令列選項中 `-l` 和 `-Clink-arg(s)` 的相對順序，
在傳遞給連結器時得以保留。\
（目前它們是獨立傳遞的，順序無法保證。）

這提供了在命令列上使用原始連結器選項調整個別函式庫連結行為的能力。\
對等的保序 `-Clink-arg`，但以屬性形式呈現的版本，目前尚未提供。

## 缺點
[drawbacks]: #drawbacks

解析修飾符並將其轉換為適合連結器格式的過程會增加一些額外複雜度。

並非所有修飾符都適用於所有目標和連結器，
但這對許多現有的 `-C` 選項來說同樣如此。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives


### 替代方案：依賴原始連結器選項

對於（相對跨平台的）`whole-archive` 和 `as-needed` 修飾符，
主要的替代方案是更多地依賴較針對目標的原始連結器選項。

（請注意，原始連結器選項無法涵蓋屬於 `rustc` 專有的 `bundle` 和 `verbatim` 修飾符。）

從命令列選項中移除修飾符支援後，
可以透過類似下面的方式達到所需效果：
```sh
-Clink-arg=-Wl,--whole-archive -lfoo -Clink-arg=-Wl,--no-whole-archive
```

注意，使用 `gcc` 作為連結器時需要 `-Wl,`，
但直接使用類 `ld` 連結器時則不需要。
因此這個解決方案不僅更針對目標，也更針對特定連結器。

不過，`-Wl,` 部分有可能自動加上，CMake 在這方面有一些先例，
請參閱 [`target_link_options`](https://cmake.org/cmake/help/git-stage/command/target_link_options.html)
中的 `LINKER:` 修飾符。

在使用屬性連結時依賴原始連結器選項，將需要引入一個新屬性，
請參閱「未來可能性」中關於 `#[link(arg = "string")]` 的段落。

### 替代方案：在屬性中將修飾符合併至類型

`#[link(kind = "static", modifiers = "+foo,-bar")]` -> `#[link(kind = "static:+foo,-bar")]`。

這讓屬性更接近命令列形式，但目前不清楚這是否是我們想追求的目標。
例如，我們在命令列上已經寫 `kind=name`，
但在屬性中則寫 `kind = "...", name = "..."`。

## 先前技藝
[prior-art]: #prior-art

`gcc` 提供了 `-Wl,foo` 命令列語法（以及其他類似選項），
用於將任意選項直接傳遞給連結器。

`-Wl` 選項與連結函式庫的 `-l` 選項的相對順序會被保留。

`cl.exe` 提供了 `/link link-opts` 以將選項直接傳遞給連結器，
但 `link.exe` 支援的選項通常與順序無關，
因此與類 `ld` 連結器相比，對修改特定函式庫的行為並不那麼相關。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

目前沒有。

## 未來可能性
[future-possibilities]: #future-possibilities

### 新修飾符

#### `dedup`

`rustc` 目前
[通常](https://github.com/rust-lang/rust/issues/73319)
不會對連結的函式庫進行去重。

原因是*有時候*連結的函式庫需要在命令列上重複出現。

然而，這類情況並不常見，我們可能希望預設對函式庫進行去重，
但提供 `-dedup` 修飾符作為這些罕見情況的退出選項。

以目前的 `-dedup` 預設值引入 `dedup` 修飾符意義不大。

### 除修飾符之外支援 `#[link(arg = "string")]`

`ld` 支援一些其他小眾的每函式庫選項，例如 `--copy-dt-needed-entries`。

`ld` 也支援依序的選項，例如 `--start-group`/`--end-group`，
適用於函式庫群組。

我們可能希望避免為所有此類情況新增修飾符，
而是提供一個保序的 `-C link-arg` 類比，但以屬性形式呈現。\
這也可能解決現有不穩定屬性
[`#[link_args]`](https://github.com/rust-lang/rust/issues/29596)
的問題，並作為其替代品。

上述
[CMake 的 `LINKER:`](https://cmake.org/cmake/help/git-stage/command/target_link_options.html)
的某種類比可以改善此處的可移植性。
