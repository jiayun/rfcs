> 本文為 [RFC 2318](https://rust-lang.github.io/rfcs/2318-custom-test-frameworks.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `custom_test_frameworks`
- Start Date: 2018-01-25
- RFC PR: [rust-lang/rfcs#2318](https://github.com/rust-lang/rfcs/pull/2318)
- Rust Issue: [rust-lang/rust#50297](https://github.com/rust-lang/rust/issues/50297)

## 摘要
[summary]: #summary

這是一份*實驗性 RFC*，用於在 Rust 中新增整合自訂測試/基準測試等框架（「測試框架」）的能力。

## 動機
[motivation]: #motivation

目前，Rust 允許使用 `#[test]` 屬性撰寫單元測試。我們也有一個不穩定的 `#[bench]` 屬性可用來撰寫基準測試。

一般來說，使用自訂測試策略並不容易。在 `#[test]` 屬性框架內實作某些功能是可行的（`quickcheck` 透過巨集達成了這一點），但想要改變整體策略卻很困難。例如，如果能以下列方式使用，`quickcheck` 的效果會更好：

```rust
#[quickcheck]
fn test(input1: u8, input2: &str) {
    // ...
}
```

如果你想做的事不只是測試，那就沒辦法了——只有測試、基準測試和範例才能從 `cargo` 獲得以正確方式建置輔助二進位檔的整合支援。[cargo-fuzz] 必須透過建立一個以正確方式連接的特殊 fuzzing crate 來繞過這個問題，並在其中操作。理想情況下，人們應該能夠直接在 `fuzz/` 下撰寫模糊測試目標。

[Compiletest]（rustc 的測試框架）是另一種很適合以這種方式實作的東西。目前它透過手動執行 `rustc` 來編譯測試案例，但它和 cargo-fuzz 有相同的問題——要把這些旗標設定正確非常困難。這也可以實作為自訂測試框架。

效能分析框架可能想要使用這個模式，以某種方式對二進位檔進行插樁。我們已經可以透過程序巨集（proc macro）來做到這一點，但如果能透過 `cargo test` 掛鉤的話就更棒了。

整體而言，擁有一個通用框架來支援建置後步驟是很有價值的，它能支援 `#[test]`（包括內建的和 quickcheck）、`#[bench]`（包括內建的和自訂的，如 [criterion]）、`examples` 以及模糊測試等使用案例。雖然我們不一定要用新框架重寫內建的測試/基準測試/範例基礎設施，但應該是可以做到的。

主要提出的兩個功能是：

 - 一套供 crate 生成自訂二進位檔的 API，包括對目標 crate 的內省能力。
 - 一個 `cargo` 整合機制，使自訂測試框架在建置流程方面與 `test` 或 `bench` 擁有相同程度的整合。

 [cargo-fuzz]: https://github.com/rust-fuzz/cargo-fuzz
 [criterion]: https://github.com/japaric/criterion.rs
 [Compiletest]: http://github.com/laumann/compiletest-rs

## 詳細提案
[detailed-proposal]: #detailed-proposal

（作為 eRFC，我目前先合併「引導層級/參考層級」的拆分；當我們有更具體的想法後，可以再決定如何框架，屆時這個拆分才會更有意義）

基本想法是，crate 可以定義測試框架，指定如何轉換收集到的測試函式並建構一個 `main()` 函式，然後使用這些框架的 crate 可以在其 Cargo.toml 中宣告它們，這將讓 crate 開發者能夠使用該框架呼叫各種類似測試的步驟。


### 新測試框架的程序巨集

測試框架類似於一個程序巨集，在目標 crate 中所有其他巨集都被求值之後才被求值。確切的機制留待實驗階段決定，不過本 RFC 末尾有一些提案。

一個 crate 只能定義一個框架。

### Cargo 整合

替代框架需要與 cargo 整合。特別是，當 crate `a` 使用提供框架的 crate `b` 時，`a` 需要能夠指定何時應使用 `b` 的框架。此外，cargo 需要理解當使用 `b` 的框架時，`b` 的依賴項也必須被連結。

定義測試框架的 crate 必須在其 `Cargo.toml` 中包含 `[testing.framework]` 鍵。它們不能作為一般依賴項使用。此區段的運作方式如下：

```rust
[testing.framework]
kind = "test" # or bench
```

`lib` 指定此框架預設是否存在 `--lib` 模式，而 `folders` 指定框架適用於哪些目錄。兩者都可以被使用方覆寫。

`single-target` 表示每次只能使用此框架執行單一目標（某些工具，如 cargo-fuzz，會永遠執行，因此指定多個目標沒有意義）。

希望*使用*自訂測試框架的 crate，可以在其 `Cargo.toml` 的新 `[[testing.frameworks]]` 區段下引入框架：

```toml
[[testing.frameworks]]
provider = { quickcheck = "1.0" }
```

這會從「quickcheck」crate 中引入框架。預設情況下，以下框架已被定義：

```toml
[[testing.frameworks]]
provider = { test = "1.0" }
```

（我們可能在未來為基準測試定義一個預設框架）

宣告測試框架將取代現有的預設框架。你不能宣告超過一個測試或基準測試框架。

要呼叫特定框架，使用者執行 `cargo test` 或 `cargo bench`。任何額外的參數都會傳遞給測試二進位檔。按照慣例，第一個位置參數應允許過濾要執行哪些目標（測試/基準測試等）。

### 待設計事項

這裡包含我們應該在實驗過程中嘗試解決的事情，此 eRFC 目前尚未提供具體提案。

### 程序巨集設計

我們有一些具體的提案，但尚未選定一個。

#### 帶有測試收集器的 main() 函式生成

一種可能的設計是讓程序巨集簡單地生成 `main()`

它會接收目標 crate 中每個具有測試框架已登記關注之屬性集的元素的 `TokenStream`。例如，宣告一個叫做 `mytest` 的測試框架：

```rust
extern crate proc_macro;
use proc_macro::{TestFrameworkContext, TokenStream};

// attributes() is optional
#[test_framework]
pub fn test(context: &TestFrameworkContext) -> TokenStream {
    // ...
}
```

其中

```rust
struct TestFrameworkContext<'a> {
    items: &'a [AnnotatedItem],
    // ... (may be added in the future)
}

struct AnnotatedItem
    tokens: TokenStream,
    span: Span,
    attributes: TokenStream,
    path: SomeTypeThatRepresentsPathToItem
}
```

這裡的 `items` 包含目標 crate 中每個具有 `attributes` 中宣告的屬性之一的元素的 `AnnotatedItem`，以及與框架名稱相同的屬性（這裡是 `test`——函式必須命名為 `test` 或 `bench`）。

被標注的函式對於測試框架*必須*命名為「test」，對於基準測試框架必須命名為「bench」。我們目前不支援任何其他類型的框架，但未來可能會支援。

因此，一個轉換範例是接受如下內容：

```rust
#[test]
fn foo(x: u8) {
    // ...
}

mod bar {
    #[test]
    fn bar(x: String, y: u8) {
        // ...
    }
}
```

並輸出一個執行如下操作的 `main()`：

```rust
fn main() {
    // handles showing failures, etc
    let mut runner = quickcheck::Runner();

    runner.iter("foo", |random_source| foo(random_source.next().into()));
    runner.iter("bar::bar", |random_source| bar::bar(random_source.next().into(),
                                                     random_source.next().into()));
    runner.finish();
}
```

編譯器將使被標記的元素變為 `pub(crate)`（即透過讓其所有父模組變為公開來實現）。`#[test]` 和 `#[bench]` 元素只在 `--cfg test`（或 bench）的情況下存在，當執行測試時會自動設定此旗標。


#### 整個 crate 的程序巨集

另一個提案是暴露一個極其通用的整個 crate 程序巨集：

```rust
#[test_framework(attributes(foo, bar))]
pub fn mytest(crate: TokenStream) -> TokenStream {
    // ...
}
```

然後我們可以維護一個樹外的輔助 crate，使用 `syn` 來提供更友好的 API，也許像這樣：

```rust
fn clean_entry_point(tree: syn::ItemMod) -> syn::ItemMod;

trait TestCollector {
    fn fold_function(&mut self, path: syn::Path, func: syn::ItemFn) -> syn::ItemFn;
}

fn collect_tests<T: TestCollector>(collector: &mut T, tree: syn::ItemMod) -> ItemMod;
```

這讓我們可以繼續在樹外開發，而不必永久穩定化一個 API；同時也讓我們可以透過輔助 crate 提供更友好的 API。

這也讓像 `cargo-fuzz` 這樣的 crate 可以引入 `#![no_main]` 屬性或進行其他操作。

最後，它還能處理動機中提到的「效能分析框架」的使用案例。另一方面，這些工具通常在不同的抽象層次上操作，所以可能並不必要。

此提案的一個主要缺點是它非常通用，可能過於強大。我們目前在 eRFC 中使用更聚焦的 API，如果在實驗過程中出現迫切需求，可能會切換到此方案。

#### 具最少編譯器更動的替代程序巨集

上述提案可以進一步通用化，最大程度減少對編譯器的影響。

這假設 `#![foo]`（「內部屬性」）巨集可以作用於模組和 crate。

其想法是編譯器不定義任何新的程序巨集介面，而是僅暴露一個 `--attribute` 旗標。這個旗標與 `-Zextra-plugins` 類似，讓你在編譯前將程序巨集屬性附加到整個 crate。（這個旗標實際上將編譯器已有的一些旗標進行了通用化）

測試 crate 現在只是程序巨集屬性：

```rust
#[test_framework(attributes(test, foo, bar))]
pub fn harness(crate: TokenStream) -> TokenStream {
  // ...
}
```

cargo 的功能基本上是用正確的依賴項和 `--attribute=your_crate::harness` 來編譯檔案。


#### 標準化輸出

我們可能應該提供一個包含有用輸出格式化工具等功能的 crate，這樣如果測試框架有需要，就可以使用與一般測試相同的輸出格式。這也提供了一個集中位置來標準化 JSON 輸出等事項。

@killercup 正在就此撰寫提案，我會嘗試將其納入。

## 缺點
[drawbacks]: #drawbacks

 - 這為 `Cargo.toml` 增加了更多區段。
 - 這使 cargo 的執行路徑變得更複雜，因為它現在需要了解測試框架。
 - 測試和基準測試的旗標與命令列參數現在將因測試框架而異，這可能會讓使用者在不同 crate 之間切換時感到困惑。

## 理由與替代方案
[alternatives]: #alternatives

我們可以穩定化 `#[bench]` 並以設置/拆卸和其他所請求的功能來擴充 libtest。這將使樹內的 libtest 更加複雜，為社群貢獻設置障礙，並阻礙其他形式的測試或基準測試。

## 未解決問題
[unresolved]: #unresolved-questions

這些問題主要打算在實驗性功能的過程中解決。其中許多都有初步提案——與本 RFC 其餘部分不同，這些提案尚未經過充分討論。如果大家覺得其中某些問題已有共識，我們可以將它們移入 RFC 主體。

### 與文件測試的整合

文件測試（doctest）有些特殊，因為它們不容易表示為 `TokenStream` 操作。在第一個實例中，正確的做法可能是有一個隱式定義的框架，稱為 `doctest`，它預設包含在測試集 `test` 中（如上面所提議的）。

推遲處理文件測試的另一個理由是，它們的目的是展示函式庫使用者會撰寫的程式碼。它們用於記錄*某事應如何被使用*，因此在這種情況下，擁有不同的「執行方式」意義就稍微小一些。

### 標準化輸出

我們可能應該提供一個包含有用輸出格式化工具等功能的 crate，這樣如果測試框架有需要，就可以使用與一般測試相同的輸出格式。這也提供了一個集中位置來標準化 JSON 輸出等事項。

### 命名空間

目前，兩個框架可以同時宣告對相同屬性的關注。我們如何處理衝突（例如，大多數測試 crate 都會想要 `#[test]` 屬性）？我們是否應該以框架名稱為屬性加上命名空間（例如 `#[mytest::test]`）？是否要求它們在 `#[cfg(mytest)]` 後面？

### 執行期依賴項和旗標

框架生成的程式碼本身可能有依賴項。目前框架沒有辦法指定這些。一個提案是讓 crate 透過以下方式指定框架的*執行期*依賴項：

```toml
[testing.framework.dependencies]
libfuzzer-sys = ...
```

如果某個 crate 目前正在執行此框架，其 dev-dependencies 將與框架的 `framework.dependencies` 進行語義版本合併。然而，這可能並非嚴格必要。自訂衍生（custom derive）有類似的問題，它們透過要求使用者匯入正確的 crate 來解決。

### 命名

通用語法和 TOML 相關內容應在此 eRFC 合併之前大致確定，但之後可以迭代。為此功能命名很困難，一些候選名稱是：

 - testing framework（測試框架）
 - post-build context（建置後情境）
 - build context（建置情境）
 - execution context（執行情境）

這些都不是特別好，歡迎提供想法。

### 基準測試器

我們是否應該預設附帶一個基準測試器（即在 libtest 中）？我們是否可以改為讓 `cargo bench` 預設使用 `rust-lang-nursery` 的 `bench` crate？

如果本 RFC 通過而 [RFC 2287] 被拒絕，我們應該嘗試以某種形式穩定化 `test::black_box`（可能是 `mem::black_box` 和 `mem::clobber`，如[此修訂案][this amendment]中詳述）。

### Cargo 整合

本 RFC 的先前版本允許測試框架宣告新屬性和目錄，因此 `cargo test --kind quickcheck` 會在 `quickcheck/` 目錄下查找以 `#[quickcheck]` 標注的測試。

目前已不再是這種情況，但我們可能希望重新加入此功能。

 [RFC 2287]: https://github.com/rust-lang/rfcs/pull/2287
 [this amendment]: https://github.com/Manishearth/rfcs/pull/1
