> 本文為 [RFC 3834](https://rust-lang.github.io/rfcs/3834-export-visibility.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `export_visibility`
- Start Date: 2025-06-12
- RFC PR: [rust-lang/rfcs#3834](https://github.com/rust-lang/rfcs/pull/3834)
- Rust Issue:[rust-lang/rust#151425](https://github.com/rust-lang/rust/issues/151425)

# 摘要
[summary]: #summary

[`#[no_mangle]`](https://doc.rust-lang.org/reference/abi.html#the-no_mangle-attribute)
的文件指出，預設情況下 `#[no_mangle]` 函式（或 `static`）
將會「從產生的函式庫或目標檔案中公開匯出」。
本 RFC 提議一個新的 `#[export_visibility = ...]` 屬性
來覆蓋此行為。
這意味著，如果同一個 `#[no_mangle]` 函式也加上了
`#[export_visibility = "target_default"]` 裝飾，
則它將改用目標平台的預設可見性
（可以使用
[`-Zdefault-visibility=...`](https://doc.rust-lang.org/beta/unstable-book/compiler-flags/default-visibility.html)
命令列旗標來覆蓋）。

# 動機
[motivation]: #motivation

## 背景：啟用未混淆、未匯出的符號

使用
[`#[no_mangle]`](https://doc.rust-lang.org/reference/abi.html#the-no_mangle-attribute)
或
[`#[export_name = ...]`](https://doc.rust-lang.org/reference/abi.html#the-export_name-attribute)
裝飾的 Rust 項目（函式或 `static`）
預設會被公開匯出。
https://github.com/rust-lang/rust/issues/98449 指出這意味著
「在 Rust 中無法定義未混淆且未匯出的符號」。
本 RFC 提議的新屬性將使此事成為可能——進而
可能實現以下各小節描述的好處。

## 背景：對 FFI 工具的影響

`#[no_mangle]` 和 `#[export_name = ...]` 是唯一能指定
精確符號名稱的方式，可從 Rust 外部使用（例如從 C/C++）
來參照 Rust 中定義的項目（函式或 `static`）。
這意味著 FFI 函式庫和工具無法真正避免
由無意的公開匯出所造成的問題。
這將本 RFC 與其中一個 `rust-project-goals` 連結：
https://github.com/rust-lang/rust-project-goals/issues/253。
採納本 RFC 應能改善跨語言互通性的這個面向。

## 好處：更小的二進位檔

不必要的公開匯出的一個不良後果是二進位檔大小膨脹。
特別是，https://github.com/rust-lang/rust/issues/73958 指出：

> [...] 跨語言 LTO 應該將 FFI 函式內聯到其呼叫端。
> 然而，匯出它們也意味著保留這些副本。
> 此外，未使用的 FFI 函式無法作為死碼被消除。

## 好處：更快的載入速度

不必要地龐大的動態載入符號表
對執行時效能有負面影響。
例如，GCC wiki
[指出](https://gcc.gnu.org/wiki/Visibility)
隱藏不必要的匯出
「能非常顯著地改善您的 DSO（動態共享物件）的載入時間」。

## 好處：防止濫用內部函式

以 Rust 和其他語言混合實作的共享函式庫，可能會使用
`#[export_name = ...]` 或 `#[no_mangle]` 來啟用從
其他語言呼叫 Rust 函式。這些函式中有一些將是函式庫的內部實作
細節。使用 `#[export_visibility = ...]` 隱藏這些
函式將防止其他程式碼依賴這些內部細節。

## 好處：與 C++ 對等

C++ 開發者可以透過以下方式控制其符號的可見性：

* `-fvisibility=...` 命令列旗標可在
  [Clang](https://clang.llvm.org/docs/ClangCommandLineReference.html#cmdoption-clang-fvisibility)
  或
  [GCC](https://gcc.gnu.org/onlinedocs/gcc/Code-Gen-Options.html#index-fvisibility)
  中使用
* 每個項目的 `__attribute__ ((visibility ("default")))` 由
  [Clang](https://clang.llvm.org/docs/AttributeReference.html#visibility)
  和
  [GCC](https://gcc.gnu.org/onlinedocs/gcc/Common-Function-Attributes.html#index-visibility-function-attribute)
  識別

Rust 有等效的命令列旗標（
[`-Zdefault-visibility=...`](https://doc.rust-lang.org/beta/unstable-book/compiler-flags/default-visibility.html)，
在 https://github.com/rust-lang/rust/issues/131090 追蹤）。
另一方面，Rust 沒有等效的屬性。
採納本 RFC 將是縮小這一差距的一步。

## 背景：命名衝突導致的未定義行為
[ub-intro]: #context-undefined-behavior-caused-by-naming-collisions

以下小節試圖提供關於重複符號定義導致未定義
行為（UB）風險的詳細資訊。

### UB 風險的存在

命名衝突可能導致 UB 的事實，記載在
[`#[export_name =
...]`](https://doc.rust-lang.org/reference/abi.html#the-export_name-attribute)
的文件中，其中指出「此屬性是 `unsafe` 的，因為具有自訂名稱的符號
可能與另一個同名符號（或眾所周知的符號）衝突，
導致未定義行為」。類似的 UB 風險也記載在
[`#[no_mangle]`](https://doc.rust-lang.org/reference/abi.html#the-no_mangle-attribute)
屬性中。

### UB 風險的範圍
[scope-of-naming-collision-risk]: #scope-of-ub-risk

命名衝突的風險是由
`#[export_name = ...]` 和 `#[no_mangle]` 的兩個獨立行為造成的：

* 關閉混淆（例如參見
  [這裡](https://github.com/rust-lang/rust/blob/3d8c1c1fc077d04658de63261d8ce2903546db13/compiler/rustc_symbol_mangling/src/lib.rs#L240-L243)）
  引入了命名衝突的_可能性_。
* 以公開可見性匯出符號（例如參見
  [這裡](https://github.com/rust-lang/rust/blob/8111a2d6da405e9684a8a83c2c9d69036bf23f12/compiler/rustc_monomorphize/src/partitioning.rs#L930-L937)）
  增加了可能命名衝突的_範圍_（涵蓋所有 DSO）。

### UB 的起源

識別和/或解釋 UB 的確切起源
和/或機制不在本 RFC 的範圍之內。儘管如此，與本 RFC 相關的討論可能
受益於從高層次概述 UB 可能如何發生，因此這個主題
在下方的折疊詳細資訊區段中進行探討。

<details>

本 RFC 的作者不知道有更具權威性的來源能夠
解釋在命名衝突存在時可能導致 UB 的機制。
作者推測：

* 編譯器可能假設每個符號只定義一次（且違反
  此假設可能導致 UB）。此類假設的範例：
    - C++ 記載了[單一定義規則
      （ODR）](https://en.cppreference.com/w/cpp/language/definition.html#One_Definition_Rule)。
      此規則必然延伸至將 C++ 編譯產物與 `rustc` 產物連結的二進位檔
      （即使官方 Rust 文件據我所知沒有討論此規則）。
    - LLVM 最佳化傳遞假設，如果它們看到符號的定義，
      則這就是將實際使用的定義（對於具有正常連結的符號
      ——非 weak、odr 等）。LLVM 支援透過 [SemanticInterposition
      功能](https://clang.llvm.org/docs/ClangCommandLineReference.html#cmdoption-clang-fsemantic-interposition)
      抑制此假設，
      但 `rustc` 不使用此 LLVM 功能（例如參見
      [這裡](https://github.com/rust-lang/rfcs/pull/3834#discussion_r2395618137)）。
      特別感謝 @jyknight 指出這一點。
* 當存在多個定義時，連結器不會定義將使用哪個確切定義
    - LLVM 明確
      [記載](https://llvm.org/docs/LangRef.html#linkage-types) 了 `linkonce_odr`
      和 `weak_odr` 的情況，說明「其中一個定義將_非確定性地_被選擇執行」（_強調_為我所加）。
    - 當存在多個定義時，動態連結似乎也可能是非確定性的。例如，
      定義的選擇似乎可能取決於 DSO 的連結順序
      （將此順序視為非確定性的，或至少超出程式碼作者的直接控制，似乎是合理的）。

</details>

## 好處：避免未定義行為

使用 `#[export_visibility = ...]` 降低符號可見性可用於
減少或消除前一個 [ub-intro] 區段中描述的未定義行為（UB）風險。

由高符號可見性導致的 UB 不僅僅是假設性的風險——此風險
實際上已造成難以診斷的症狀，記載在
https://crbug.com/418073233。關於此錯誤的更多資訊可以在
下方的折疊詳細資訊區段中找到。

<details>

在 https://crrev.com/c/6580611/1 的較小復現中，我們看到以下情況：

* 在沒有本 RFC 的情況下，[`cxx`](https://cxx.rs) 函式庫無法避免公開
  匯出從 C++ 呼叫的符號。特別是，以下
  兩個符號從名為 `rust_lib` 的靜態函式庫中公開匯出：
    - `rust_lib$cxxbridge1$get_string`（由 `#[cxx::bridge]` proc macro 產生，
      用於為
      [`rust_lib::get_string`](https://chromium-review.googlesource.com/c/chromium/src/+/6580611/1/build/rust/tests/test_unexpected_so_hop_418073233/src/lib.rs)
      產生 FFI/C-ABI 友好的 thunk）
    - `cxxbridge1$string$drop` 從
      [`cxx/src/symbols/rust_string.rs`](https://github.com/dtolnay/cxx/blob/07d2bca38b7bfbbe366a9e844d3d66b80820d339/src/symbols/rust_string.rs#L83C18-L86) 匯出
* 在復現案例中，`rust_lib` 被靜態連結到主測試
  可執行檔**及** `.so` 中。這導致了命名衝突，
  因為現在 `rust_lib$cxxbridge1$get_string` 和 `cxxbridge1$string$drop` 各自
  有兩個定義——一個在測試可執行檔中，一個在 `.so` 中。
* 測試可執行檔呼叫 `rust_lib$cxxbridge1$get_string`，然後
  呼叫 `cxxbridge1$string$drop`。
    - 補充說明：`.so` 靜態連結了 `rust_lib`，但實際上並未使用
      它。（在原始復現中，`.so` 使用了更大的靜態連結「基礎」函式庫的一小部分，
      也實際上沒有使用 Rust 的 `cxx` 相關符號。
      參見 https://crrev.com/c/6504932，它移除了 `.so` 對「基礎」函式庫的依賴，
      作為此問題的解決方案。）
* 由於命名衝突導致 UB（參見上方的 [ub-intro] 區段），
  呼叫 `rust_lib$cxxbridge1$get_string` 最終將呼叫測試可執行檔中的定義
  還是 `.so` 中的定義，是不確定的。`cxxbridge1$string$drop` 的呼叫也存在類似的 UB。
* 前一項的 UB 在以下情況導致記憶體不安全：
    - 從測試可執行檔到 `rust_lib$cxxbridge1$get_string` 的呼叫
      最終呼叫了 `.so` 中的定義，而不是可執行檔中的定義。
      這意味著 `get_string` 所做的分配使用了**一組**
      配置器的全域符號——`.so` 中的副本。
    - 從測試可執行檔到 `cxxbridge1$string$drop` 的呼叫
      最終呼叫了可執行檔中的定義，而不是 `.so` 中的定義。
      這意味著釋放前一個分配使用了**另一組**
      配置器的全域符號——可執行檔中的符號。
    - 使用錯誤的全域符號意味著可執行檔的配置器試圖
      釋放一個它一無所知的分配（因為此
      分配是由 `.so` 中的配置器所做的）。在除錯
      版本中，這被一個斷言捕獲。在發佈版本中，這將導致
      記憶體不安全。

</details>

# 指南級說明
[guide-level-explanation]: #guide-level-explanation

## `export_visibility` 屬性

[`#[no_mangle]`](https://doc.rust-lang.org/reference/abi.html#the-no_mangle-attribute)
或
[`#[export_name = ...]`](https://doc.rust-lang.org/reference/abi.html#the-export_name-attribute)
屬性可用於匯出
Rust [函式](https://doc.rust-lang.org/reference/items/functions.html)
或
[靜態項目](https://doc.rust-lang.org/reference/items/static-items.html)。
`#[export_visibility = ...]` 屬性覆蓋
此類已匯出符號的可見性。

`#[export_visibility = ...]` 屬性使用
[MetaNameValueStr](https://doc.rust-lang.org/reference/attributes.html#meta-item-attribute-syntax)
語法來指定所需的可見性。以下各節描述
可使用的字串值。

### 預設目標平台可見性

`#[export_visibility = "target_default"]` 使用
目標平台的預設可見性。

注意：夜間版本的 `rustc` 編譯器
支援使用
[`-Zdefault-visibility=...`](https://doc.rust-lang.org/beta/unstable-book/compiler-flags/default-visibility.html)
命令列旗標覆蓋目標平台的可見性。

#### 端到端範例

考慮以下範例程式碼：

    ```
    #![feature(export_visibility)]

    #[unsafe(export_name = "test_fn_no_attr")]
    unsafe extern "C" fn test_fn_with_no_attr() -> u32 {
        line!()  // `line!()` avoids identical code folding (ICF)
    }

    #[unsafe(export_name = "test_fn_target_default")]
    #[export_visibility = "target_default"]
    unsafe extern "C" fn test_fn_asks_for_target_default() -> u32 {
        line!()  // `line!()` avoids identical code folding (ICF)
    }
    ```

當上述程式碼被建置成 DSO 時，
`-Zdefault-visiblity=hidden` 將影響第 2 個函式的可見性
並防止其從 DSO 中匯出。
請參見以下範例，了解如何在 Linux 系統上觀察到這一點：

    ```
    $ rustc ~/scratch/export_visibility_end_to_end_test.rs \
        --crate-type=cdylib \
        -o ~/scratch/export_visibility_end_to_end_test_with_hidden_default_visibility.so \
        -Zdefault-visibility=hidden

    $ readelf \
            --dyn-syms \
            --demangle \
            ~/scratch/export_visibility_end_to_end_test_with_hidden_default_visibility.so \
        | grep test_fn

        55: 0000000000035920     6 FUNC    GLOBAL DEFAULT   15 test_fn_no_attr
    ```

#### LLVM 層級範例

[與本 RFC 相關的原型](https://github.com/rust-lang/rust/commit/1e1924bdac60b3b522ecffefbedfef94e4aa79d5#diff-25436b0328a03fca2c8be8a36152e30d58272315d690d9b3b6b5f0b5ebf35269)
中提議的 `tests/codegen-llvm/export-visibility.rs`
對前一節範例中的測試函式（使用 `-Zdefault-visibility=hidden`）
有以下期望：

```
// HIDDEN: define noundef i32 @test_fn_no_attr
// HIDDEN: define hidden noundef i32 @test_fn_target_default
```

# 參考級說明
[reference-level-explanation]: #reference-level-explanation

## 修改 `#[no_mangle]` 參考文件

如果本 RFC 被採納（並穩定化），則
https://doc.rust-lang.org/reference/abi.html#r-abi.no_mangle.publicly-exported
應予以修改。

舊文字：

    > Additionally, the item will be publicly exported from the produced library
    > or object file, similar to the used attribute.

新文字：

    > Unless overridden by `#[export_visibility = …]`, the item will be publicly
    > exported from the produced library or object file, similar to the used
    > attribute.

## 修改 `#[export_name]` 參考文件

如果本 RFC 被採納（並穩定化），則
https://doc.rust-lang.org/reference/abi.html#r-abi.export_name 應予以修改。

舊文字未提及符號可見性或匯出。

新文字/段落：

    > Unless overridden by `#[export_visibility = …]`, the item will be publicly
    > exported from the produced library or object file, similar to the used
    > attribute.

## `#[export_visibility = …]` 的新章節

如果本 RFC 被採納（並穩定化），則
https://doc.rust-lang.org/reference/abi.html 應新增一個章節：

    > # The `export_visibility` attribute
    >
    > Intro-tag: The _`export_visibility` attribute_ overrides if or how the
    > item is exported from the produced library or object file.
    > The `export_visibility` attribute can only be applied to
    > items with `#[no_mangle]` or `#[export_name = ...]` attributes.
    >
    > Syntax-tag: The export_visibility attribute uses the MetaNameValueStr
    > syntax to specify the symbol name.
    >
    > Target-default-tag: Currently only `#[export_visibility =
    > "target_default"]` is supported.  When used, it means that the item will
    > be exported with the default visibility of the target platform (which may
    > be overridden by the unstable `-Zdefault-visibility=...` command-line
    > flag.

注意，上方提議的適用性措辭基於以下因素：

* 希望只將 `#[export_visibility = ...]` 屬性應用於項目
  定義中，其中
  [`contains_extern_indicator`](https://github.com/rust-lang/rust/blob/3bc767e1a215c4bf8f099b32e84edb85780591b1/compiler/rustc_middle/src/middle/codegen_fn_attrs.rs#L174-L184)
  為 `true`。目前這涵蓋：
    - 所有使用 `#[no_mangle]` 屬性的項目
    - 所有使用 `#[export_name = ...]` 屬性的項目
    - 所有使用 `#[rustc_std_internal_symbol]` 屬性的項目
    - 一些使用 `#[linkage = ...]` 的項目
      （注意此屬性尚未
      [穩定化](https://doc.rust-lang.org/beta/unstable-book/language-features/linkage.html?highlight=linkage#linkage)，
      這就是為什麼它尚未在上方提議的參考文字中提及）
- 希望禁止在可能增加項目可見性的情況下
  應用 `#[export_visibility = ...]` 屬性。
    - 這就是為什麼 `#[rustc_std_internal_symbol]` 故意被省略，
      以及為什麼 RFC 提議將 `#[export_visibility = ...]` 用於
      `#[rustc_std_internal_symbol]` 項目應為錯誤。另請參見
      [why-new-attr-cant-increase-visibility] 區段。

## 其他細節

其他細節（可能不夠重要而無需包含在官方
Rust 參考文件中）：

* 本 RFC 中的提議已在
  https://github.com/anforowicz/rust/tree/export-visibility 中進行了原型實作



# 缺點
[drawbacks]: #drawbacks

目前尚未發現任何缺點。

# 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

## 背景：為什麼新屬性不能增加可見性
[why-new-attr-cant-increase-visibility]: #context-why-the-new-attribute-cannot-increase-visibility

`#[export_visibility = ...]` 屬性只能應用於具有「extern」指示符的項目
定義，如 [`fn
contains_extern_indicator`](https://github.com/rust-lang/rust/blob/3bc767e1a215c4bf8f099b32e84edb85780591b1/compiler/rustc_middle/src/middle/codegen_fn_attrs.rs#L174-L184) 所檢查的那樣。

基於上述，`#[export_visibility = ...]` 屬性永遠不能
_增加_符號的可見性。這是因為：

* `#[no_mangle]` 和 `#[export_name = ...]` 強制執行
  _最大_可能的可見性。參見
  [這裡](https://github.com/rust-lang/rust/blob/8111a2d6da405e9684a8a83c2c9d69036bf23f12/compiler/rustc_monomorphize/src/partitioning.rs#L930-L937)
* `#[linkage = ...]` 似乎對符號可見性沒有影響
* 一個已知的例外是 `#[rustc_std_internal_symbol]`——參見
  [這裡](https://github.com/rust-lang/rust/blob/8111a2d6da405e9684a8a83c2c9d69036bf23f12/compiler/rustc_codegen_ssa/src/back/symbol_export.rs#L527-L542)。
  RFC 透過禁止將 `#[export_visibility = ...]` 與
  `#[rustc_std_internal_symbol]` 一起使用來避免此例外。

## 不支援 `interposable` 可見性的理由

上方的 [why-new-attr-cant-increase-visibility] 區段意味著
`#[export_visibility = "interposable"]` 將是無操作的。因此，
`"interposable"` 可見性值不受
`#[export_visibility = ...]` 屬性支援。

> 補充說明：「interposable」可見性有時被稱為
> 「default」[連結器]可見性（參見 [LLVM 文件
> 這裡](https://llvm.org/docs/LangRef.html#visibility-styles)），
> 或「public」或「exported」可見性。

不支援 `"interposable"` 可見性意味著本 RFC 避免了
關於與 `__declspec(dllexport)` 互動的潛在開放問題，以及/或
`rustc` 是否需要啟用 [LLVM SemanticInterposition
功能](https://clang.llvm.org/docs/ClangCommandLineReference.html#cmdoption-clang-fsemantic-interposition)。

## 使用新屬性時不要求 `unsafe` 的理由

### 命名衝突

命名衝突的風險是由缺乏混淆引入的
（例如由 `#[no_mangle]` 或 `#[export_name = ...]`
屬性的存在引起）。`#[export_visibility = ...]` 的存在不會
_引入_此風險。

上方的 [scope-of-naming-collision-risk] 區段指出，符號
可見性影響命名衝突所導致的未定義行為（UB）風險的_範圍_。`#[export_visibility = ...]` 永遠不會增加此風險，
因為上方的 [why-new-attr-cant-increase-visibility] 區段顯示
`#[export_visibility = ...]` 永遠不能_增加_符號的可見性。

### 遺失符號

下方的 [hidden-vs-dylibs] 區段指出，使用
`#[export_visibility = ...]` 可能破壞 `dylib`。此問題
被追蹤為一個開放問題，但這種破壞是
有明確定義的，不會導致未定義行為。

特別是，可以理解，從 `dylib` 隱藏符號可能導致
連結失敗（找不到符號 X）。此風險與忘記寫
`pub mod` 而非 `mod` 的風險相當類似（我們不要求寫
`unsafe mod`）。

## 替代方案：`#[rust_symbol_export_level]`

本 RFC 中提議的 `#[export_visibility = ...]` 支援直接
控制符號的精確可見性層級。一個替代方案是
間接控制可見性，利用 `#[no_mangle]`
和 `#[export_name = ...]` 符號目前公開僅因為以下原因：

* 此類符號被視為 `SymbolExportLevel::C`：
  https://github.com/rust-lang/rust/blob/3048886e59c94470e726ecaaf2add7242510ac11/compiler/rustc_codegen_ssa/src/back/symbol_export.rs#L593-L605
* `SymbolExportLevel::C` 轉換為公開可見性，但
  `SymbolExportLevel::Rust` 的可見性可透過
  `-Zdefault-visibility=...` 控制：
  https://github.com/rust-lang/rust/blob/3048886e59c94470e726ecaaf2add7242510ac11/compiler/rustc_monomorphize/src/partitioning.rs#L941-L948

特別感謝 @bjorn3 在
https://github.com/rust-lang/rfcs/pull/3834#issuecomment-2978073435
中提議此替代方案

此替代方案已在
https://github.com/rust-lang/rust/commit/9dd4d3f6b2beecb85ff4220502a8c7f61edca839
中進行了原型實作，並測試確認它也能解決 https://crbug.com/418073233
（使用與該錯誤 #comment12 中類似的測試/復現步驟，但使用
https://crrev.com/c/6580611/3）。

其他說明：

* 優點：
    - 更簡單
      （`#[rust_symbol_export_level]` 對比 `#[export_visibility = "<某個值>"]`）
      無論對使用者還是對實作都是如此。
    - 它避免了與 `#[export_visibility = ...]` 相關的一些問題和開放問題：
        - 沒有 `dylib` 麻煩（參見 [hidden-vs-dylibs]）
        - 不需要定義特定可見性的行為——此問題
          推遲到 `-Zdefault-visibility=...`。
          另請參見 [cross-platform-behavior]。
* 缺點：
    - 不能提供與 C++ 屬性相同的控制層級
* 開放問題：
    - 此替代方案中提議的屬性名稱在提出更好的名稱時會
      更改。
* 可能的後續行動（但可能超出本 RFC 的範圍）：
    - @chorman0773 在
      https://github.com/rust-lang/rfcs/pull/3834#issuecomment-2981459636
      中指出，在某些情況下也可能需要反向屬性
      （例如 `c_symbol_export_level`）。

## 替代方案：版本腳本

使用
[連結器版本腳本](https://sourceware.org/binutils/docs/ld/VERSION.html)
已被提議作為控制 Rust 定義符號可見性的方式
（例如這是
https://github.com/rust-lang/rust/issues/18541 中指出的解決方案）。
特別是，使用版本腳本確實是避免
https://crbug.com/418073233 中未定義行為的可行方式。

與本 RFC 提議的基於 `#[export_visibility = ...]` 的方法相比，
使用版本腳本有以下缺點：

* 使用屬性允許編譯器比使用版本腳本時
  多做一些最佳化程式碼
  （基於
  [此 Stack Overflow 答案](https://stackoverflow.com/a/58527480/24042981)）
* 使用版本腳本意味著符號的可見性定義在一個
  集中位置，遠離符號的源程式碼。
    - 將符號定義從 `.rs` 檔案複製到新函式庫不足以
      保留符號可見性（為此，版本腳本也必須複製）。
    - 版本腳本和符號定義可能出現分歧
      （例如在 `.rs` 檔案中重命名符號名稱後，必須記住
      檢查版本腳本是否也需要更新）。
* 版本腳本並非在所有目標平台上都有效。特別是，
  它們在 GNU `ld` 和 LLVM `lld` 中有效，但原生的 Microsoft Visual C++
  連結器（`link.exe`）不直接支援 GNU 風格的版本腳本。
  相反，MSVC 使用 `.def`（模組定義）檔案來控制符號匯出
  和 DLL 建立的其他面向。使用
  [`.def` 檔案](https://learn.microsoft.com/en-us/cpp/build/reference/exports?view=msvc-170)
  與版本腳本相比有幾個額外缺點：
    - 必須支援兩種格式
    - 缺乏萬用字元支援意味著無法隱藏
      匹配像 `*cxxbridge*` 這樣的模式的所有符號，而 `cxx` 在
      自動產生的 FFI thunk 中使用了此模式。
* 使用版本腳本是修復 https://crbug.com/418073233 的一種方式。
  此修復方法要求每個未來共享函式庫的作者都了解
  該問題並使用版本腳本。這與使用
  `-Zdefault-visibility=hidden` 和 `#[export_visibility = "target_default"]`
  用於 `cxx` 符號形成對比，後者只需集中執行一次，就能自動
  避免給定建置環境中所有依賴 `cxx` 的函式庫出現此問題。
  （公平地說，使用命令列旗標也需要意識到並選擇加入，但
  在全域適用的建置設定中附加 `-Zdefault-visibility=hidden`
  到預設 `rustflags` 似乎比修改建置工具以要求所有共享函式庫
  使用連結器腳本更容易。事實上，Chromium
  [已使用 `-Zdefault-visibility=...` 旗標建置](https://source.chromium.org/chromium/chromium/src/+/main:build/config/gcc/BUILD.gn;l=34-35;drc=ee3900fd57b3c580aefff15c64052904d81b7760)。）

## 替代方案：引入 `-Zdefault-visibility-for-c-exports=...`

引入並使用 `-Zdefault-visibility-for-c-export=hidden`
可以實現「動機」部分中概述的大多數好處
（C/C++ 對等性除外）。
特別是，這是避免 https://crbug.com/418073233 中未定義行為的
可行方式。

主要缺點是它不支援將 Rust 定義符號的子集設為公開，
同時隱藏另一個子集。這仍然是可以實現的，
但需要借助 C/C++ 來匯出某些符號
（即在 Rust 中定義 `foo_hidden`，然後從 C/C++ 中定義的公開
匯出 `foo` 呼叫它）。

## 替代方案：在未來的語言版次中更改 `#[no_mangle]` 的行為

過去的一些提議建議在未來的 Rust 語言版次中更改
`#[no_mangle]`（和 `#[export_name = ...]`）屬性的行為。
例如，這是
https://github.com/rust-lang/rust/issues/73958#issuecomment-2889126604
中提議的內容（雖然這個提議似乎不能幫助解決
https://crbug.com/418073233，因為它似乎只影響
`rustc` 驅動連結的情況）。
其他版次邊界更改也可能被考慮——例如
只是將 `#[no_mangle]` 的預設效果從
（偽程式碼）`#[export_visibility = "interposable"]` 更改為
`#[export_visibility = "target_default"]`
（結合 `-Zdefault-visibility=hidden` 應能解決
https://crbug.com/418073233）。

似乎上方提議的新版次行為仍然受益於
擁有一種偏離 `#[no_mangle]` 符號預設可見性行為的方式。
因此，本 RFC 提議的 `#[export_visibility = ...]` 屬性
不僅在當前 Rust 版次中有用，
在假設的未來 Rust 版次中也有用。

## 理由：對 Rust 標準函式庫沒有影響是可以接受的

本 RFC 將 Rust 標準函式庫符號的可見性視為超出範圍。
`-Zdefault-visibility=...` 仍然是控制 Rust 標準函式庫符號可見性的
唯一方式（假設可以使用此命令列旗標重新建置它）。
這是可以接受的——即使有此有限的

範圍，RFC 也是有益的。

關於從 Rust 標準函式庫匯出的符號的更多細節可以在
下方的折疊詳細資訊區段中找到：

<details>

### 從 Rust 標準函式庫匯出的符號

目前 Rust 標準函式庫最終可能匯出兩種符號。
一種是使用 `#[rustc_std_internal_symbol]` 屬性的符號
（類似於 `#[no_mangle]`，因此理論上 `#[export_visibility = ...]`
屬性可以應用於此類符號）。
下面可以找到一個範例：

```
$ git clone git@github.com:guidance-ai/llguidance.git
$ cd llguidance/parser
$ cargo rustc -- --crate-type=staticlib
...
$ nm --demangle --defined-only ../target/debug/libllguidance.a 2>/dev/null | grep __rustc::
0000000000000000 T __rustc::__rust_alloc
0000000000000000 T __rustc::__rust_dealloc
0000000000000000 T __rustc::__rust_realloc
0000000000000000 T __rustc::__rust_alloc_zeroed
0000000000000000 T __rustc::__rust_alloc_error_handler
0000000000000000 B __rustc::__rust_alloc_error_handler_should_panic
00000000 T __rustc::__rust_probestack
```

但非 `#[rustc_std_internal_symbol]` 的符號（例如
[`String::new`](https://github.com/rust-lang/rust/blob/9c4ff566babe632af5e30281a822d1ae9972873b/library/alloc/src/string.rs#L439-L446)）
也可以最終被公開匯出：

```
$ nm --demangle --defined-only ../target/debug/libllguidance.a 2>/dev/null \
    | grep alloc::string::String::new
0000000000000000 T alloc::string::String::new
0000000000000000 T alloc::string::String::new
0000000000000000 T alloc::string::String::new
0000000000000000 t alloc::string::String::new
0000000000000000 T alloc::string::String::new
0000000000000000 T alloc::string::String::new
0000000000000000 T alloc::string::String::new
```

> **免責聲明**：上面的範例可以用其他 crate 來說明。
> 使用 `llguidance` 是因為：
>
> 1. 它暴露了 C API
>    （因此將其建置為 `staticlib` 是潛在有用的）
> 2. 它恰好被 Chromium 使用，所以 RFC 作者對
>    這個 crate 有些熟悉
> 3. RFC 作者在以這種方式建置 `rustc-demangle-capi` 時遇到了麻煩
>    （遇到了 `#[panic_handler]` 相關錯誤）。

### 依賴 `-Zdefault-visibility=...` 的理由

可以透過使用 `-Zdefault-visibility=hidden` 重新建置 Rust 標準函式庫
來隱藏符號。

重新建置標準函式庫還有其他充分理由
用於建置給定專案。
例如，這是使用全域一致的 `-C` 選項
如 `-Cpanic=abort`、
[`-Clto=no`](https://source.chromium.org/chromium/chromium/src/+/main:build/config/compiler/BUILD.gn;l=1115-1118;drc=26d51346374a0d16b0ba2243ef83c015a944d975)
等的方式。

重新建置標準函式庫是可能的，
雖然目前它被支援為一個**不穩定的**
[`-Zbuild-std`](https://doc.rust-lang.org/cargo/reference/unstable.html#build-std)
`cargo` 命令列旗標。
順帶一提，Chromium 目前確實重新建置標準函式庫
（使用自動化
[工具](https://source.chromium.org/chromium/chromium/src/+/main:tools/rust/gnrt_stdlib.py;drc=628c608971bc01c96193055bb0848149cccde645)
將標準函式庫的 `Cargo.toml` 檔案轉換為
[等效的 `BUILD.gn` 規則](https://source.chromium.org/chromium/chromium/src/+/main:build/rust/std/rules/BUILD.gn;drc=35fb76c686b55acc25b53f7e5c9b58e56dca7f4a)），
這是本 RFC 是 https://crbug.com/418073233 的可行 UB 修復的原因之一。

</details>

# 先行技術
[prior-art]: #prior-art

## 其他語言

本 RFC 相當直接地基於 C/C++ 如何支援
每個項目的 `__attribute__ ((visibility ("default")))`（至少在
[Clang](https://clang.llvm.org/docs/AttributeReference.html#visibility)
和
[GCC](https://gcc.gnu.org/onlinedocs/gcc/Common-Function-Attributes.html#index-visibility-function-attribute)
中）。
使用組合語言，也可以使用 `.hidden` 指令
（例如參見
[這裡](https://docs.oracle.com/cd/E26502_01/html/E28388/eoiyg.html#:~:text=.hidden%20symbol1%2C%20symbol2%2C%20...%2C%20symbolN)）。

到目前為止，其他編譯為原生二進位程式碼的語言似乎尚未引入類似功能：

* 目前尚不清楚 GoLang 是否有明確指定可見性的方式。
  使用 `#pragma GCC visibility push(hidden)` 已被提議作為解決方案
  （參見
  [這裡](https://github.com/golang/go/issues/28340#issuecomment-466645246)）。
* Haskell 函式庫可以說
  `foreign export ccall some_function_name :: Int -> Int`
  來匯出函式（參見
  [Haskell wiki](https://wiki.haskell.org/Foreign_Function_Interface)）。
  據推測此類函式是公開匯出的
  （就像 Rust 的 `#[no_mangle]` 一樣）。
* 有一個[提議](https://forums.swift.org/t/current-status-of-swift-symbol-visibility/66949)
  讓 Swift 語言利用
  [the `package` access modifier](https://github.com/swiftlang/swift-evolution/blob/main/proposals/0386-package-access-modifier.md)
  作為指定公開可見性的方式。
* 有一個開放的 issue 追蹤為 Zig 新增類似機制：
  https://github.com/ziglang/zig/issues/9762

## Rust 語言

[`#[linkage...]` 屬性](https://github.com/rust-lang/rust/issues/29603)
過去已被提議用於指定符號的
[連結類型](https://llvm.org/docs/LangRef.html#linkage-types)
（例如 `weak`、`linkonce_odr` 等）。
連結類型與本 RFC 關注的
[連結可見性](https://llvm.org/docs/LangRef.html#visibility-styles)
相關但不同。

`#[export_visibility = ...]` 屬性之前已在
https://github.com/rust-lang/compiler-team/issues/881 的
重大變更提議（MCP）中涵蓋，但有人指出
「編譯器 MCP 並不完全是正確的途徑，
因為屬性是語言的一部分。」

# 未解決的問題
[unresolved-questions]: #unresolved-questions

目前沒有未解決的問題。

# 未來可能性
[future-possibilities]: #future-possibilities

## 提供支援的可見性層級的參考級定義

`#[export = "target_default"]` 將實際可見性層級的選擇推遲至：

1. [`SymbolVisibility::Interposable`](https://github.com/rust-lang/rust/blob/910617d84d611e9ba508fd57a058c59b8a767697/compiler/rustc_session/src/session.rs#L551-L557)
   的工作階段範圍預設值
2. 除非由目標平台在
   [`rustc_target::spec::TargetOptions`](https://github.com/rust-lang/rust/blob/910617d84d611e9ba508fd57a058c59b8a767697/compiler/rustc_target/src/spec/mod.rs#L2225-L2230)
   中指定的預設可見性覆蓋，
3. 或由
   [`-Zdefault-visibility=...`](https://doc.rust-lang.org/beta/unstable-book/compiler-flags/default-visibility.html)
   命令列旗標覆蓋。

這意味著_本_ RFC 不一定需要
定義支援的可見性層級的確切語義和行為。
另一方面，此類定義在未來可能是可取的：

* 如果/當穩定化 `-Zdefault-visibility=...` 時
* 如果/當擴展 `#[export_visibility = ...]` 以支援特定可見性
  層級時（即如果屬性不僅支援 `"target_default"`
  可見性值，還支援 `"hidden"`、`"protected"` 和/或
  `"interposable"`）。

提供此類定義的一種方式是將不同的可見性層級
映射到受支援的第 1 層平台上的特定行為。這可以限於
記錄 ELF、Mach-O 和 PE 二進位檔的影響，因為所有
[第 1 層目標三元組](https://doc.rust-lang.org/beta/rustc/platform-support.html#tier-1-with-host-tools)
使用這三種二進位格式之一：

* `aarch64-apple-darwin`：MachO（記載
  [這裡](https://doc.rust-lang.org/beta/rustc/platform-support/apple-darwin.html#binary-format)）
* `aarch64-pc-windows-msvc`：PE/COFF（記載
  [這裡](https://doc.rust-lang.org/beta/rustc/platform-support/windows-msvc.html#platform-details)）
* `aarch64-unknown-linux-gnu`：ELF
* `i686-pc-windows-msvc`：PE/COFF（與上方相同的文件）
* `i686-unknown-linux-gnu`：ELF
* `x86_64-pc-windows-gnu`：PE（記載
  [這裡](https://doc.rust-lang.org/beta/rustc/platform-support/windows-gnu.html#requirements)）
* `x86_64-unknown-linux-gnu`：ELF

臨時的手動測試（例如參見
[這裡](https://github.com/rust-lang/rfcs/pull/3834#issuecomment-3403039933)）
的 `#[export_visibility = "target_default"]` 提供了一些
保證，此類定義在未來應該是可能的。
另一方面，當未來的 RFC 或 PR 考慮實作特定可見性層級時，
它們最好能附帶：

* 驗證 `#[export_visibility = …]` 如何轉換為
  LLVM 語法的 Codegen 測試
* 涵蓋 ELF、Mach-O 和 PE 二進位檔的 3 個平台的端到端測試。
  此類測試中的驗證很可能不得不依賴任意
  開發者工具（例如
  [`readelf`](https://man7.org/linux/man-pages/man1/readelf.1.html) 或
  [`dumpbin`](https://learn.microsoft.com/en-us/cpp/build/reference/dumpbin-reference?view=msvc-170)），
  因此此類測試很可能必須是
  基於 `make` 的。

## 支援隱藏可見性

未來，我們可能考慮支援 `#[export_visibility = "hidden"]`。
就內部 `rustc` API 而言，這將映射到
[`rustc_target::spec::SymbolVisibility::Hidden`](https://github.com/rust-lang/rust/blob/910617d84d611e9ba508fd57a058c59b8a767697/compiler/rustc_target/src/spec/mod.rs#L884)。
隱藏可見性對第 1 層二進位檔有以下影響：

* ELF 二進位檔：符號被標記為
  [`STV_HIDDEN`](https://man7.org/linux/man-pages/man5/elf.5.html#:~:text=specific%20hidden%20class.-,STV_HIDDEN,-Symbol%20is%20unavailable)
* PE 二進位檔：符號不被匯出（即符號未列在
  [`.edata` 區段](https://learn.microsoft.com/en-us/windows/win32/debug/pe-format#the-edata-section-image-only)中）
* MachO 二進位檔：符號不被匯出（即符號未列在
  [匯出 trie](https://github.com/apple-oss-distributions/xnu/blob/8d741a5de7ff4191bf97d57b9f54c2f6d4a15585/EXTERNAL_HEADERS/mach-o/loader.h#L1369) 中）

### 開放問題：`#[export_visibility = "hidden"]` 與 `dylib`
[hidden-vs-dylibs]: #interaction-between-export_visibility--hidden-vs-dylibs

#### 問題描述

https://github.com/rust-lang/rust/issues/73958#issuecomment-2635015556
指出使用 `#[export_visibility = "hidden"]` 可能破壞一些 `dylib`
情景。

例如，假設一個名為 `rlib` 的 crate 被編譯成具有
以下函式的 `rlib`：

```rust
/// Let's say that this is an internal helper that is only intended to be called
/// from code within this library.  To facilitate this, this function is *not*
/// `pub`.
///
/// To also enable calling the helper from a friendly (also internal-only),
/// supporting C/C++ library we may use `#[no_mangle]`.  To keep this function
/// internal and only enable directly calling this helper from statically-linked
/// C/C++ libraries we may /// use `#[export_visibility = "hidden"]`.  We will
/// see below how the hidden visibility may have some undesirable
/// interactions with `dylib`s.
#[no_mangle]
#[export_visibility = "hidden"]
fn internal_helper_called_from_rust_or_cpp() { todo!() }

/// This is a public (`pub`) Rust function - it may be called from other Rust
/// crates.
///
/// This function may internally (say, as an implementation detail) call
/// `fn internal_helper_called_from_rust_or_cpp` above.  If this public function
/// gets inlined into another `dylib` then the call to the internal helper
/// will cross `dylib` boundaries - this will **not** work if the internal
/// helper is hidden from dynamic linking.
#[inline]
pub fn public_function() {
    internal_helper_called_from_rust_or_cpp()
}
```

#### 潛在答案

以下選項已被確定為
回答 `dylib` 與 `hidden` 可見性問題的潛在方式：

* 不穩定化 `#[export_visibility = "hidden"]`（初始？永遠？）
* 支援 `#[export_visibility = "hidden"]`，但
    - 記錄 `hidden` 可見性可能破壞 `dylib` 的連結
      （參見指南級說明中上方的「隱藏可見性」部分）
    - 記錄建議可重用 crate 不應使用硬編碼
      可見性
* 如果內聯程式碼最終從另一個 `dylib` 呼叫隱藏符號，
  則避免內聯
    - 目前防止內聯是有問題的，因為 `#[inline]` 將
      阻止函式在原始 crate 中被 codegen，除非被使用（感謝
      [@chorman0773](https://github.com/rust-lang/rfcs/pull/3834#issuecomment-3352655525) 的提示）。
      另一方面，這不一定是一個硬性阻礙（即也許這個
      行為可以改變）。
    - 泛型也無法在原始 crate 中產生程式碼，因為
      codegen 需要知道泛型參數。但泛型在這裡似乎
      無關緊要，因為 `#[export_visibility = ...]` _不_適用於
      泛型。特別是，`#[no_mangle]`
      （[Rust
      playground](https://play.rust-lang.org/?version=stable&mode=debug&edition=2024&gist=ac8f26f9b05471c2480b3185388c05e8)）
      和 `#[export_name = ...]` 不能與泛型一起使用，因為符號的名稱
      （在單態化期間產生的）需要根據泛型參數而不同。
    - 避免內聯的一個主要問題是在 codegen 期間，尚不知道
      兩個 crate 是否最終會被連結到相同或
      不同的 dylib 中。這意味著需要為任何跨 crate 呼叫
      隱藏符號的情況抑制內聯。這將抑制許多
      合法的最佳化。（感謝
      [@bjorn3](https://github.com/rust-lang/rfcs/pull/3834#issuecomment-3352658642)）
* 新增一個 lint/警告，檢測何時不當使用 `#[export_visibility = ...]`
    - 子想法 1：當從可能被內聯到另一個 crate 的呼叫端
      呼叫隱藏函式時。（感謝
      [@tmandry](https://github.com/rust-lang/rfcs/pull/3834#issuecomment-3282373591)）
        - 這個想法是有問題的，因為使用可內聯性來限制
          源程式的編寫方式意味著要承諾 rustc 的 codegen 策略的
          實作細節。例如，`rustc` 目前有一些邏輯，在 codegen
          目的上將小函式視為 `#[inline]`，即使它們在
          源程式碼中沒有如此宣告。（感謝
          [@hanna-kruppe](https://github.com/rust-lang/rfcs/pull/3834#discussion_r2395437679)）
    - 子想法 2：當從另一個 Rust 函式_完全_呼叫隱藏函式時
        - 這看起來非常極端，但在實踐中 `#[no_mangle]` 通常
          只從_另一種非 Rust_ 語言呼叫。對於本 RFC 中
          用作動機範例之一的 FFI thunk，情況絕對是如此。

## 支援受保護的可見性

未來，我們可能考慮支援 `#[export_visibility = "protected"]`。

開放問題：

* 需要澄清 `protected` 與 `interposable` 可見性在
  第 1 層平台上的工作方式。特別是，PE 和 Mach-O 二進位格式
  似乎可能無法區分 `protected` 和 `interposable`
  可見性（後者是 `#[no_mangle]` 符號不
  附帶 `#[export_visibility = ...]` 時的預設值）。
