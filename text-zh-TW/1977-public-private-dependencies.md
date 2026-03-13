> 本文為 [RFC 1977](https://rust-lang.github.io/rfcs/1977-public-private-dependencies.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `public_private_dependencies`
- Start Date: 2017-04-03
- RFC PR: [rust-lang/rfcs#1977](https://github.com/rust-lang/rfcs/pull/1977)
- Rust Issue: [rust-lang/rust#44663](https://github.com/rust-lang/rust/issues/44663)

## 摘要
[summary]: #summary

為 crate 的相依套件引入公開/私有的區分機制。

## 動機
[motivation]: #motivation

自 Rust 1.0 以來，crates 生態系已大幅擴展。隨之而來，相依套件的幾種使用模式對 Cargo 和 Rust 現有的相依套件宣告系統形成了挑戰。最常見的問題是：crate `A` 相依於另一個 crate `B`，但 crate `B` 的某些型別卻透過 crate `A` 的 API 暴露出去。若相依套件 `B` 同時也被使用者的程式碼所使用，且各處對 crate `B` 解析出不同版本，而兩個 crate `B` 實例的型別值又需要一起使用卻不相容，這在實務上就會造成問題。在這種情況下，使用者的程式碼將拒絕編譯，因為要求了不同版本的函式庫，而且編譯器的錯誤訊息也不夠清楚。

明確區分公開相依與私有相依可以解決其中一些問題。這個區分同時也能讓我們放寬某些限制，使一些原本無法編譯的程式碼得以編譯。

**Q：什麼是公開相依？**<br>
A：若某個相依套件的部分型別或特徵本身透過主 crate 的公開 API 匯出，則該相依套件為公開相依。最常見的情況是回傳值和函式參數。同樣的情況也適用於特徵實作及其他許多地方。由於「公開」對使用者來說可能不容易判斷，本 RFC 提議擴展編譯器基礎設施以偵測「公開相依」的概念。這將幫助使用者理解此概念，避免在 `Cargo.toml` 中犯錯。

實際上，其概念是：如果你升級了某個公開相依的版本，這對你*自己的* crate 來說是一個破壞性變更。

**Q：什麼是私有相依？**<br>
A：另一方面，私有相依被包含在你的 crate 內部，對於你的 crate 的使用者而言實際上是不可見的。因此，私有相依可以在相依套件圖中自由地被複製，且不會造成編譯錯誤。這個區分也將使放寬 Cargo 中某些現有限制成為可能，這些限制有時會妨礙 crate 的編譯。

**Q：公開相依之後可以變成私有相依嗎？**<br>
A：公開相依在可達子圖中是公開的，但如果某個 crate 停止暴露公開相依，它就可以變成私有的。例如，有一組 crate 都相依於一個提供共用型別的工具 crate，對它們來說這是公開相依，這是很常見的。然而，如果你自己的 crate 最終是這個工具 crate 的使用者，但其型別或特徵都不會成為你自己 API 的一部分，那麼這個工具 crate 的相依關係就被標記為私有。

**Q：公開/私有是在哪裡定義的？**<br>
相依套件預設為私有，透過在 `Cargo.toml` 的相依項目上設定 `public` 旗標來使其成為公開。這也意味著在本 RFC 實作之前建立的 crate，其所有相依套件都將是私有的。

**Q：如何處理向下相容性？**<br>
A：「洩漏」相依套件仍將是允許的（甚至有些使用情境確實需要如此），但若私有相依成為公開 API 的一部分，編譯器或 Cargo 將發出警告。之後，發布新 crate 時可能必須明確消除這些警告或將相依套件標記為公開，否則將無法發布。

**Q：我可以將私有相依的型別以自己的型別名稱匯出嗎？**<br>
A：目前，私有相依於某個 crate 並將其型別作為自己的型別匯出，在嚴格意義上是不允許的。原因是目前無法強制使該型別有所區別。這意味著 crate 的使用者可能會不小心開始依賴於那個型別的相容性，當使用者開始相依於實際實作該型別的 crate 時。前一個回答中的限制同樣適用（例如：你目前可以覆蓋這些限制）。

**Q：語意版本控制與相依套件如何互動？**<br>
A：變更自己的相依套件已經需要對自己的函式庫進行語意版本升級，因為你對外部的 API 合約已改變。然而本 RFC 使得此需求僅適用於公開相依，並將允許 Cargo 防止發布違反語意版本規範的新 crate 版本。

## 詳細設計
[design]: #detailed-design

這個 RFC 需要在幾個方面進行變更：

* 需要擴展編譯器以理解 crate 相依套件何時被視為公開相依
* 需要擴展 `Cargo.toml` 清單以支援宣告公開相依。這將首先作為僅在 nightly 版本上可用的不穩定 Cargo 功能提供，需要透過選擇啟用。
* 相依套件的 `public` 屬性需要出現在 Cargo 索引中，以便 Cargo 在版本解析期間使用
* Cargo 的版本解析需要更改，以拒絕兩個版本的 crate 可以公開互相到達的 crate 圖解析結果
* `cargo publish` 流程需要更改，對具有未宣告公開相依的 crate 發出警告（或阻止發布）
* `cargo publish` 將把相依套件解析到*最低*可能版本，以檢查 `Cargo.toml` 中指定的最低版本是否正確
* Crates.io 應該比私有相依更突出地顯示公開相依

### 編譯器變更

對編譯器的主要變更是接受 Cargo 提供的一個新參數，該參數是公開相依的列表。該旗標將被稱為 `--extern-public`。然後，如果編譯器遇到私有相依洩漏到 crate 的公開 API 中，就會發出警告。`cargo publish` 可能在其 lint 步驟中將此警告轉為錯誤。

此外，之後這個警告可以轉為一般性的硬錯誤。

在某些情況下，可能有必要允許私有相依成為公開 API 的一部分。在這種情況下，可以使用 `#[allow(external_private_dependency)]` 來允許這種行為。這在與 `#[doc(hidden)]` 和其他現有技巧配合使用時特別有用。

這對於 Rust 本身中 `libcore` 和 `libstd` 的更複雜關係也可能是必要的。

### `Cargo.toml` 的變更

`Cargo.toml` 文件將被修改，以支援相依套件上的新 `public` 參數。舊版 Cargo 在遇到此鍵時會發出警告，但其他部分繼續運作。由於相依套件的預設值是私有的，公開相依需要被標記，這應該是少數情況。

這將首先作為僅在 nightly 版本上可用的不穩定 Cargo 功能，作者需要透過在 `Cargo.toml` 中指定的功能選擇啟用，Cargo 才會開始使用 `public` 屬性來改變版本解析方式。Cargo 的不穩定功能將開啟對應的 rustc 不穩定功能，用於上述的編譯器變更。

相依套件範例：

```toml
[dependencies]
url = { version = "1.4.0", public = true }
```

### Cargo 索引的變更

Cargo 在解析版本時使用的 [Cargo 索引](https://github.com/rust-lang/crates.io-index)將包含 `Cargo.toml` 中指定的相依套件的 `public` 屬性。例如，一個名為 `example` 的 crate 公開相依於 `url` crate 的索引條目看起來像這樣（為了可讀性，JSON 已格式化）：

```json
{
    "name":"example",
    "vers":"0.1.0",
    "deps":[
        {
            "name":"url",
            "req":"^1.4.0",
            "public":"true",
            "features":[],
            "optional":false,
            "default_features":true,
            "target":null,
            "kind":"normal"
        }
    ]
}
```

### Cargo 版本解析的變更

Cargo 將明確拒絕包含同一個 crate 的兩個不同版本被公開相依且可以互相到達的圖。這將防止今天可能在版本解析時（而不是在編譯時）出現的奇怪錯誤。

運作方式如下：

* 首先，解析圖有一堆節點。這些節點是「套件 ID」，它們是 (名稱, 來源, 版本) 的三元組。基本上這意味著同一個 crate 的不同版本是不同的節點，同名但不同來源（例如 git 和 crates.io）也是不同的節點。
* 節點之間有*有向邊*。有向邊代表一個相依關係。例如，如果 A 相依於 B，那麼從 A 到 B 就有一條有向邊。
* 有了公開/私有相依，我們現在可以說每條邊都被標記為公開或私有。
* 這意味著我們可以有一組純粹由公開相依邊連接的子圖。子圖中公開相依邊的方向性並不重要。這些子圖中的每一個都代表一個相互公開相依的 crate「生態系統」。這些子圖是「公開型別池」，如果你可以訪問該子圖，你就可以訪問該型別池中的所有型別。
* 我們可以施加一個約束，要求每個「公開連接子圖」在其內部對所有 crate 恰好有一個版本。例如，每個子圖只能有一個版本的 Hyper。
* 最後，我們可以考慮解析圖中一個節點發出的所有邊的配對。如果這兩條邊指向*上述兩個不同的公開連接子圖*，且這些子圖包含同一個 crate 的兩個不同版本，我們就認為這是一個錯誤。這基本上意味著，如果你私有相依於 Hyper 0.3 和 Hyper 0.4，那就是一個錯誤。

### Cargo Publish 的變更：警告

當發布新的 crate 版本時，Cargo 將對編譯器判定為公開但不來自公開相依的型別和特徵發出警告。目前，應該仍然可以繼續發布，但在未來某個時期，將必須明確將所有公開相依標記為公開，或明確使用 `#[allow(external_private_dependency)]` 標記它們。

### Cargo Publish 的變更：最低版本解析

今天一個非常常見的情況是，人們在 `Cargo.toml` 中寫下相依套件的初始版本，但在使用新版本的新功能時，從不費心更新它。這樣做通常沒問題，因為：(1) Cargo 通常會使用它能找到的符合約束的最大版本，以及 (2) 約束的上限（至少在特定小版本內）相對少見。這意味著，特別是 `Cargo.toml` 並不是版本相依資訊的完整準確圖像；一般來說，它頂多只是一個下限。可能存在「隱性」相依，它們不會導致解析失敗，但隨著 API 演進可能會造成編譯錯誤。

公開相依加劇了上述問題，因為你可能最終依賴了一個你甚至不知道自己所相依的 crate 的「新 API」功能！例如：

- A 相依於：
  - B 1.0，其公開相依於 C ^1.0
  - D 1.0，沒有相依套件
- 當 A 最初被建置時，它解析到 B 1.0 和 C 1.1。
  - 由於 C 的 API 可透過 B 中的重新匯出供 A 使用，A 現在實際上相依於 C 1.1，即使 B 只聲稱相依於 C ^1.0
  - 特別是，A 中的程式碼可能依賴只在 C 1.1 中才有的 API
  - 然而，如果 A 是一個函式庫，我們不會為它簽入任何鎖定文件，所以這個資訊會丟失。
- 現在我們將 A 更改為相依於 D 1.1，D 1.1 相依於 C =1.0
  - A 的新副本在建置時，現在將把 crate 圖解析為 B 1.0、D 1.1、C 1.0
  - 但現在 A 可能突然無法編譯，因為它通過 B 隱式地相依於 C 1.1 的功能。

這個例子和類似的例子都依賴一個共同要素：某處的 crate 使用了一個只在比 `Cargo.toml` 中列出的版本更新的 crate 中才有的 API。

為了更早暴露這個問題，`cargo publish` 將嘗試在選擇符合約束的最小版本時解析圖。如果 crate 在這個解析圖中建置失敗，發布將失敗。

## 如何教導使用者
[how-we-teach-this]: #how-we-teach-this

從使用者的角度來看，RFC 的初始範圍將相當透明，但對於使用者而言，它肯定會以新限制意味著什麼的問題形式出現。特別是，大多數 crate 洩漏型別 API 的一種常見方式是錯誤處理。使用者將其他函式庫的錯誤包裝在自己的型別中是非常常見的。識別型別洩漏發生的常見情況並在 lint 中提供如何處理的提示可能是有意義的。

我預期需要單獨說明的情況：

* 通過錯誤的型別洩漏：這對 lint 來說應該很容易發現，因為包裝型別將實作 `std::error::Error`。建議最可能是鼓勵包裝內部錯誤。
* 來自其他 crate 的特徵：特別是 serde 和一些其他常見 crate 將頻繁出現。分別說明型別和特徵可能是有意義的。
* 通過 derive 的型別洩漏：使用者在推導特徵時（想想 `serde_derive`）可能不知道他們對某個型別有相依關係。lint 可能需要單獨指出這一點。

該功能將被稱為 `public_private_dependencies`，並附帶一個名為 `external_private_dependency` 的 lint 旗標。在所有意義上，這應該是初期引入的新術語的範圍。然而，本 RFC 為之後提供別名功能奠定了基礎，使得私有相依可以被強制重新匯出為 crate 自己的型別。因此，考慮如何稱呼這個功能可能是有意義的。

假設由於 crate 生態系統中已經存在的模式，該功能最終將變得相當流行。它最初可能會引發一些負面意見。因此，使用 cargobomb/crater 進行一次測試以了解新 linter 警告的實際影響以及距離將其變為錯誤還有多遠，將是一個好主意。

Crates.io 應該更新以分別呈現公開和私有相依。

## 終端使用者體驗
[end-user-experience]: #end-user-experience

### 具有一個相依套件的 crate 作者

假設今天一個函式庫 crate `onedep` 的作者相依於 `url` crate，且 `url::Url` 型別暴露在 `onedep` 的公開 API 中。

`onedep` 的 `Cargo.toml`：

```toml
[package]
name = "onedep"
version = "0.1.0"

[dependencies]
url = "1.0.0"
```

`onedep` 的 `src/lib.rs`：

```rust
extern crate url;
use url::Origin;

use std::collections::HashMap;

#[derive(Default)]
pub struct OriginTracker {
    origin_counts: HashMap<Origin, usize>,
}

impl OriginTracker {
    pub fn log_origin(&mut self, origin: Origin) {
        let counter = self.origin_counts.entry(origin).or_insert(0);
        *counter += 1;
    }
}
```

當 `onedep` 的作者升級 Rust/Cargo 到完全實作本 RFC 的版本時，作者將注意到兩個變化：

1. 當他們執行 `cargo build` 時，建置將成功，但他們會收到一個警告，說明某個私有相依（具體是 `url` crate）被使用在他們的公開 API 中（具體是 `pub fn log_origin` 函式中的 `url::Origin` 型別），並且他們應該考慮在 `Cargo.toml` 中添加 `public = true`。理想情況下，警告會說類似這樣的內容：

    ```
        consider changing dependency:

        ```
        url = "1.0.0"
        ```

        to:

        ```
        url = { version = "1.0.0", public = true }
        ```
    ```

    警告也可以鼓勵作者升級其 crate 的主版本號，因為添加公開相依是一個破壞性變更。

2. 當他們執行 `cargo publish` 時，打包後的建置檢查將失敗，發布也將失敗。這是因為[在 url crate v1.5.1 之前，`url::Origin` 上沒有 derive `Hash`](https://github.com/servo/rust-url/commit/42603254fac8d4c446183cba73bbaeb2c3b416c2)。`onedep` 的作者定期執行 `cargo update`，他們的 `Cargo.lock` 中有 url 1.5.1，但他們從未更新 `Cargo.toml` 來表明他們有了新的下限。由於 `cargo publish` 將嘗試把相依套件解析到最低可能版本，它將選擇 url crate 的 1.0.0 版本，而那個版本在 `Origin` 上沒有實作 `Hash`。

    對於這種情況應該有一個清晰的錯誤訊息，說明 Cargo 已將 crate 解析到最低可能版本，這可能是編譯失敗的原因，並且作者應該調查 `Cargo.toml` 中的相依套件版本，看看是否應該更新。此命令應更改 `Cargo.lock`，以便執行 `cargo build` 時能夠重現錯誤供作者修復。

### 具有多個相依套件的 crate 作者

`twodep` 的 `Cargo.toml`：

```toml
[package]
name = "twodep"
version = "0.1.0"

[dependencies]
// this is the version of onedep above using a public dep on url 1.5.1
onedep = "1.0.0"
url = "1.0.0"
```

`twodep` 的 `src/main.rs`：

```rust
extern crate url;
use url::Origin;

extern crate onedep;

fn main() {
    let mut origin_tracker = onedep::OriginTracker::default();

    loop {
        println!("Please enter a URL!");
        // pseudocode because I'm lazy
        let url = stdin::readline().unwrap();
        let url = Url::parse(url).unwrap();
        origin_tracker.log_origin(url.origin());
        // other stuff
    }
    println!("Here are all the origins you mentioned: {:#?}", origin_tracker);
}
```

在將 Rust/Cargo 升級到實作本 RFC 的版本之前，如果 Cargo 將對 url crate 的直接相依解析到與 onedep 所解析的不同版本，此程式碼可能會出現編譯錯誤。或者，如果版本解析結果相同，也可能正常解析和編譯。

在升級 Rust/Cargo 之後，如果此程式碼之前有編譯錯誤，現在將有一個版本解析問題，Cargo 將自動解決，或者提示使用者更改版本約束/執行 `cargo update` 來解決。如果程式碼之前可以編譯，那必定意味著之前的解析圖是好的，所以升級後什麼都不會改變。

這個 crate 是一個二進位檔案，沒有公開 API，所以不會收到關於 crate 未被標記為公開的任何警告。

如果作者在升級 Rust/Cargo 後發布到 crates.io，由於 onedep 對 url 的公開相依現在有 1.5.1 的下限，Cargo 將生成的唯一有效圖將是 url 1.5.1 或更高版本，這也與 url 1.0.0 的直接相依相容。發布將正常工作，不會出現任何錯誤或需要進一步更改。

## 缺點
[drawbacks]: #drawbacks

我認為如果實作良好（假設有好的 linter 和錯誤訊息），不存在缺點。

## 替代方案
[alternatives]: #alternatives

對我來說，本 RFC 最大的替代方案是其中一個變體，其中型別和特徵別名立即成為其一部分。這意味著一個 crate 可以有私有相依，並將其重新匯出為自己的型別，隱藏其原始來源。這對使用者來說可能更容易教導，並可以消除一些使用者可能陷入的「死胡同」情況，在這些情況下，他們目前唯一的出路是引入公開相依。假設如果特徵和型別別名可用，`external_public_dependency` 將不需要存在。

## 未解決的問題
[unresolved]: #unresolved-questions

關於如何最好地接入編譯器和 Cargo 基礎設施，還有一些開放問題：

* 這個變更的影響會是什麼？這很可能可以通過執行 cargobomb/crater 來回答。
* 由於更改公開相依的固定版本/範圍需要更改語意版本，探索 Cargo 是否可以防止使用者發布違反該約束的新 crate 版本可能是值得的。
* 如果這是在[棄用 `extern crate` 的 RFC](https://github.com/rust-lang/rfcs/pull/2126) 之前實作的，如果你沒有使用 `--extern`，這將如何工作？
