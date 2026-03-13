> 本文為 [RFC 0453](https://rust-lang.github.io/rfcs/0453-macro-reform.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-11-05
- RFC PR：[rust-lang/rfcs#453](https://github.com/rust-lang/rfcs/pull/453)
- Rust Issue：[rust-lang/rust#20008](https://github.com/rust-lang/rust/issues/20008)

## 摘要

在 1.0 標準化之前，對巨集進行各種增強。

**注意**：這並非 Rust 巨集系統的最終設計。相反地，它是在 1.0 有限的時間框架內，解決最大的可用性問題。我希望長期而言，這些問題中的許多可以用更好的方式解決（下文會有一些相關討論）。

## 動機

`macro_rules!` 有[許多粗糙的邊角](https://github.com/rust-lang/rfcs/issues/440)。其中幾個主要問題：

- 無法重新匯出巨集
- 即使可以重新匯出，重新匯出的巨集所產生的名稱也不會跟隨重新匯出
- 無法在 crate 內部使用和匯出同一個巨集，除非使用「奇妙的內部模組」技巧
- 完全沒有命名空間
- 無法控制從某個 crate 匯入哪些巨集
- 匯入巨集需要使用被功能閘控的 `#[phase(plugin)]`

這些問題是我們有機會在 1.0 之前解決的。本 RFC 包含了相應的計畫。

## 語意變更

這些是巨集系統的實質變更。範例中也使用了後文描述的改進語法。

### `$crate`

第一個變更是禁止從非 crate 根的 `extern crate` 匯入巨集。在這種情況下，如果

```rust
extern crate "bar" as foo;
```

匯入了巨集，那麼它同時也引入了形如 `::foo::...` 的一般路徑。我們稱 `foo` 為 `extern crate` 的 *crate 識別符*。

我們引入了一個特殊的巨集元變數 `$crate`，當巨集是透過 crate 識別符 `foo` 匯入時，它會展開為 `::foo`；當巨集是在定義它的 crate 中被展開時，它會展開為空。`$crate::bar::baz` 無論哪種情況都會是一個絕對路徑。

此功能消除了對「奇妙的內部模組」的需求，同時也啟用了巨集重新匯出（見下文）。它已經[實作並測試](https://github.com/kmcallister/rust/commits/macro-reexport)，但需要 rebase。

我們可以新增一個 lint，對匯出的巨集中路徑不是以絕對路徑加 crate 或 `$crate` 相對路徑的情況發出警告。這會有一些（希望是罕見的）誤報。

### 巨集範圍

在本文中，「語法環境」指的是在 crate 中某個位置可以呼叫的語法擴展集合。語法環境中的名稱是簡單的非限定識別符，如 `panic` 和 `vec`。非正式地，我們可以寫成 `vec!` 來與一般項目區分。然而，驚嘆號實際上是呼叫語法的一部分，而非名稱的一部分，並且某些語法擴展的呼叫不需要驚嘆號，例如項目裝飾器 `deriving`。

我們引入了一個屬性 `macro_use`，用以指定應從外部 crate 匯入哪些巨集到語法環境中：

```rust
#[macro_use(vec, panic="fail")]
extern crate std;

#[macro_use]
extern crate core;
```

要匯入的巨集清單是可選的。省略清單會匯入所有巨集，類似於 glob `use`。（這也是 `std` 將其巨集注入到每個非 `no_std` crate 的機制。）

支援重新命名匯入是本提案的可選部分，僅在時間允許時才會在 1.0 中實作。

以這種方式匯入的巨集可以在 `extern crate` 項目之後的模組中任何地方使用，包括子模組。由於匯入巨集的 `extern crate` 必須出現在 crate 根，且視圖項目先於其他項目，這實際上意味著匯入的巨集在整個 crate 中都可見。

巨集之間的任何名稱衝突，無論是匯入的還是在 crate 內定義的，都是硬錯誤。

許多巨集在展開時使用其他「輔助巨集」作為實作細節。例如，librustc 的 `declare_lint!` 使用了 `lint_initializer!`。用戶不應該知道這個巨集，儘管它仍然需要被匯出以供跨 crate 使用。因此，我們允許在巨集定義上使用 `#[macro_use]`。

```rust
/// Not to be imported directly.
#[macro_export]
macro_rules! lint_initializer { ... }

/// Declare a lint.
#[macro_export]
#[macro_use(lint_initializer)]
macro_rules! declare_lint {
    ($name:ident, $level:ident, $desc:expr) => (
        static $name: &'static $crate::lint::Lint
            = &lint_initializer!($name, $level, $desc);
    )
}
```

從與 `declare_lint!` 相同 crate 匯入的巨集 `lint_initializer!`，只在進一步展開 `declare_lint!` 的呼叫結果時可見。

`macro_rules` 上的 `macro_use` 是本提案的可選部分，僅在時間允許時才會在 1.0 中實作。如果沒有它，使用輔助巨集的函式庫將需要在文件中列出它們，以便使用者能夠匯入。

程序式巨集需要它們自己的方式來操作語法環境，但那是一個不穩定的內部 API，因此不在本 RFC 的範圍內。

## 新語法

我們也清理了巨集語法，以配合上述語意變更。

### `#[macro_use(...)] mod`

`macro_use` 屬性也可以應用在 `mod` 項目上。指定的巨集將「逃逸」出模組，在封閉模組的其餘部分（包括任何子模組）中可見。一個 crate 可能以此開頭：

```rust
#[macro_use]
mod macros;
```

為整個 crate 定義一些巨集，而不需將這些定義放在 `lib.rs` 中。

注意，`#[macro_use]`（不帶名稱清單）等同於目前的 `#[macro_escape]`。然而，新的慣例是使用外部屬性，放在受影響的語法環境所在的檔案中，而不是在定義巨集的檔案中使用內部屬性。

### 巨集匯出與重新匯出

目前在 Rust 中，以 `#[macro_export]` 修飾的巨集定義可以被其他 crate 使用。我們在新系統中保留此行為。以 `#[macro_export]` 修飾的巨集可以作為 `#[macro_use(...)]` 的目標，且當 `#[macro_use]` 不帶名稱清單時會自動匯入。

`#[macro_export]` 對目前 crate 的語法環境沒有影響。

我們也可以重新匯出從另一個 crate 匯入的巨集。例如，libcollections 定義了一個 `vec!` 巨集，現在看起來會像這樣：

```rust
#[macro_export]
macro_rules! vec {
    ($($e:expr),*) => ({
        let mut _temp = $crate::vec::Vec::new();
        $(_temp.push($e);)*
        _temp
    })
}
```

目前，libstd 在自己的 `macros.rs` 中複製了這個巨集。現在它可以這樣做：

```rust
#[macro_reexport(vec)]
extern crate collections;
```

只要模組 `std::vec` 與 `collections::vec` 的介面相容即可。

（實際上，目前 libstd 的 `vec!` 為了效率而完全不同，但這只是一個範例。）

因為巨集以字串形式匯出在 crate 元資料中，巨集重新匯出在 `$crate` 可用後就「自然運作」了。它作為上述 `$crate` 分支的一部分已被實作。

### `#[plugin]` 屬性

`#[phase(plugin)]` 變成了單純的 `#[plugin]`，且仍然受功能閘控。它僅控制是否搜尋並執行外掛程式註冊函式。外掛程式本身會透過呼叫 `Registry` 方法來決定是否在執行時期連結。

`#[plugin]` 可以選擇性地接受任何 [meta items](http://doc.rust-lang.org/syntax/ast/enum.MetaItem_.html) 作為「引數」，例如：

```rust
#[plugin(foo, bar=3, baz(quux))]
extern crate myplugin;
```

rustc 本身不會解讀這些引數，但會透過 `Registry` 方法將它們提供給外掛程式。這有助於外掛程式配置。在許多情況下，替代方案是使用程序式巨集之間的交互副作用，而這更難以推理。

### 語法慣例

`macro_rules!` 已經允許使用 `{ }` 作為巨集本體，但慣例上不知為何使用 `( )`。在接受本 RFC 後，我們將改為使用 `{ }` 慣例，以與語言的其餘部分保持一致。

### 保留 `macro` 作為關鍵字

本 RFC 中討論的許多語法替代方案涉及 `macro` 關鍵字。共識是巨集目前還太不完善，不值得現在使用該關鍵字。然而，我們應該為未來的巨集系統保留它。

## 實作與過渡

我將協調本 RFC 的實作，並預計自己撰寫大部分程式碼。

為了簡化過渡，我們可以將舊語法保留為已棄用的同義詞，在 1.0 之前移除。

## 缺點

這是在 1.0 前不久對一個主要功能進行的大幅變動。

我們可以以向後相容的方式推出改進版本的 `macro_rules!`（理論上；我希望在 1.0 之前驗證這個想法）。所以我們可以將大部分改革推遲到 1.0 之後。不這樣做的主要原因是巨集的匯入／匯出。目前，你匯入的每個巨集都會使用你本地的 `macro_rules!` 副本展開，而不管巨集作者的意圖。

## 替代方案

我們可以嘗試在巨集中實作適當的衛生性 crate 名稱擷取。這會很棒，但我不認為我們能在 1.0 之前完成。

我們必須在巨集定義時實際解析巨集的右側，找到它想要發出的所有路徑（以某種方式），然後將這些路徑中的每個 crate 引用轉換為一個全域唯一的東西，使其在另一個 crate 中展開時仍然有效。目前 libsyntax 對 librustc 的名稱解析規則一無所知，而這些規則在巨集展開完成之前無法套用，因為（例如）巨集可以展開為一個 `use` 項目。

nrc 建議在此次改革中移除 `#![macro_escape]` 功能。這可能有兩種結果：

- *所有*巨集在整個 crate 中都可見。這似乎不好；我依賴模組範圍來在使用巨集時保持（勉強的）理智。你可以在兩個不同的模組中擁有私有的輔助巨集，而不用擔心名稱會衝突。

- 只有 crate 根的巨集在整個 crate 中可見。我也反對這點，因為我喜歡讓 `lib.rs` 保持為 crate、模組等的宣告式描述，而不包含任何實際程式碼。強迫使用者決定某段程式碼放在哪個檔案似乎不符合 Rust 的風格。

## 未解決的問題

是否應該禁止在非匯出的巨集中使用 `$crate`？它似乎沒有用處，然而我認為我們應該允許它，以鼓勵對本地 crate 的任何引用都使用 `$crate::` 的習慣。

`#[macro_reexport]` 是否應該支援 `#[macro_use]` 不帶名稱清單時的「glob」行為？

## 致謝

本提案由 Keegan McAllister 編輯。它經過與以下人士的許多深入討論而精煉：

* Brian Anderson、Shachaf Ben-Kiki、Lars Bergstrom、Nick Cameron、John Clements、Alex Crichton、Cathy Douglass、Steven Fackler、Manish Goregaokar、Dave Herman、Steve Klabnik、Felix S. Klock II、Niko Matsakis、Matthew McPherrin、Paul Stansifer、Sam Tobin-Hochstadt、Erick Tryzelaar、Aaron Turon、Huon Wilson、Brendan Zabarauskas、Cameron Zwarich
* *GitHub*：`@bill-myers` `@blaenk` `@comex` `@glaebhoerl` `@Kimundi` `@mitchmindtree` `@mitsuhiko` `@P1Start` `@petrochenkov` `@skinner`
* *Reddit*：`gnusouth` `ippa` `!kibwen` `Mystor` `Quxxy` `rime-frost` `Sinistersnare` `tejp` `UtherII` `yigal100`
* *IRC*：`bstrie` `ChrisMorgan` `cmr` `Earnestly` `eddyb` `tiffany`

如果我遺忘了你、使用了你不偏好的名稱，或不小心將你歸類為幾個不同的人，我深感抱歉。歡迎提交 Pull Request :)
