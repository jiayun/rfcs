> 本文為 [RFC 3123](https://rust-lang.github.io/rfcs/3123-rustdoc-scrape-examples.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `rustdoc_scrape_examples`
- Start Date: 2021-05-09
- RFC PR: [rust-lang/rfcs#3123](https://github.com/rust-lang/rfcs/pull/3123)
- Rust Issue: [rust-lang/rust#88791](https://github.com/rust-lang/rust/issues/88791)

## 摘要
[summary]: #summary

本 RFC 提議對 Rustdoc 進行擴充，自動從專案的 `examples/` 目錄中擷取程式碼範例。

可於此處查看線上示範：https://willcrichton.net/example-analyzer/warp/trait.Filter.html#method.and

## 動機
[motivation]: #motivation

程式碼範例是程式設計師理解函式庫運作方式的重要工具。範例具有**具體性**與**情境性**：它們引用實際的值而非抽象的參數，並展示如何在周圍程式碼的情境中使用某個函式。

為了說明範例的價值，我最近進行了一項小型使用者研究，觀察兩位 Rust 程式設計師學習使用 [warp](https://github.com/seanmonstar/warp) 函式庫完成基本任務的過程。Warp 圍繞著一個泛型的 [`Filter`](https://docs.rs/warp/0.3.1/warp/trait.Filter.html) 抽象概念設計。兩位參與者都發現 `Filter` 方法的文件既令人望而生畏，又過於泛型而難以實用。例如，[`Filter::and`](https://docs.rs/warp/0.3.1/warp/trait.Filter.html#method.and)：


<img width="600" alt="Rustdoc documentation for Filter::and in the warp crate" src="https://user-images.githubusercontent.com/663326/117592915-fe07b880-b0ff-11eb-97e9-43197fbcb2a7.png">

函式庫作者也附上了程式碼範例，但兩位參與者都因為缺乏情境而無法理解該範例。

<img width="450" alt="Example code for Filter::and" src="https://user-images.githubusercontent.com/663326/117593130-a87fdb80-b100-11eb-9a11-ef57ec0d4872.png">

對 Rust 較不熟悉的參與者難以閱讀文件，最終未能完成任務。相比之下，對 Rust 較為熟悉的參與者知道要去 `examples/` 目錄尋找，在那裡他們發現了豐富的各函式使用範例，這些範例與文件相輔相成。例如，[`rejection.rs`](https://github.com/seanmonstar/warp/blob/bf8bfc4134035dbff882f9b26cb9d1aa57f2c338/examples/rejections.rs) 展示了 `and` 與 `map` 組合使用的方式：

```rust
let math = warp::path!("math" / u16);
let div_with_header = math
    .and(warp::get())
    .and(div_by())
    .map(|num: u16, denom: NonZeroU16| {
        warp::reply::json(&Math {
            op: format!("{} / {}", num, denom),
            output: num / denom.get(),
        })
    });
```

本 RFC 的目標是透過協助使用者在 Rustdoc 中找到相關範例，來縮短自動生成文件與程式碼範例之間的落差。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

Rustdoc 的 `scrape-examples` 功能會尋找特定函式被呼叫的程式碼範例。例如，若我們正在為 [`Filter::and`](https://willcrichton.net/example-analyzer/warp/trait.Filter.html#method.and) 生成文件，且檔案 [`examples/returning.rs`](https://github.com/seanmonstar/warp/tree/bf8bfc4134035dbff882f9b26cb9d1aa57f2c338/examples/returning.rs) 中包含對 `and` 的呼叫，那麼對應的 Rustdoc 文件將如下所示：



<img width="982" alt="UI for scraped examples shown with Filter::and" src="https://user-images.githubusercontent.com/663326/120575286-a3e3d580-c3d5-11eb-9183-c65aa89f5250.png">

在 doc-comment 中使用者提供的文件之後，`scrape-examples` 會插入一個程式碼範例（若存在的話）。該程式碼範例以視窗形式展示原始碼檔案的片段，並以黃色高亮顯示函式呼叫處。程式碼檢視器右上角的圖示可讓使用者將程式碼範例展開至完整檔案，或瀏覽同一檔案中的其他呼叫處。範例上方的連結會導向 Rustdoc 生成的 `src/` 目錄中的完整列表，與其他 `[src]` 連結類似。

此外，使用者可以點擊「更多範例」來查看來自 `examples/` 目錄的所有範例，如下所示：

<img width="956" alt="Additional examples are shown indented under the main example" src="https://user-images.githubusercontent.com/663326/120575318-ae05d400-c3d5-11eb-9a25-990591c1a075.png">

若要使用 `scrape-examples` 功能，只需加入 `--scrape-examples` 旗標，如下所示：

```
cargo doc --scrape-examples
```


## 參考級說明

我已實作了 `scrape-examples` 功能的原型，包含對 rustdoc 和 cargo 的修改。您可以查看草稿 PR：
* rustdoc: https://github.com/rust-lang/rust/pull/85833
* cargo: https://github.com/rust-lang/cargo/pull/9525

該功能使用以下高階流程，並在必要時附加技術細節。

1. 使用者將 `--scrape-examples` 作為引數傳遞給 `cargo doc`。
2. Cargo 執行相當於 `cargo rustdoc --examples` 的操作（[原始碼](https://github.com/willcrichton/cargo/blob/9c9f86772cbcf49f77119b7471021989e72c9936/src/cargo/ops/cargo_compile.rs#L596-L655)）。
    * 具體而言，在建構 `BuildContext` 時，Cargo 現在會遞迴地對所有符合 `--examples` 篩選條件的檔案呼叫 `rustdoc`。
    * 每次呼叫都包含旗標 `--scrape-examples <output path>`，指示 rustdoc 將輸出寫入特定位置的檔案。
3. 每個範例都會執行一個 rustdoc 實例，找出所有呼叫位置並將其匯出至 JSON 檔案（[原始碼](https://github.com/willcrichton/rust/blob/20044cd72dc220e787b081ae2139df49c2320471/src/librustdoc/scrape_examples.rs)）。
    * 一個訪問器（visitor）會遍歷 HIR 以找出解析至特定可連結函式的呼叫位置。
    * 作為此步驟的一部分，rustdoc 也會為範例生成原始碼檔案，例如 `target/doc/src/example/foo.rs`，這些檔案在渲染時會被連結。
    * 生成的 JSON 格式為 `{function: {file: {locations: [list of spans], other metadata}}}`。請參考 [`AllCallLocations`](https://github.com/willcrichton/rust/blob/20044cd72dc220e787b081ae2139df49c2320471/src/librustdoc/scrape_examples.rs#L24-L32) 型別。
4. 接著以正常方式為待文件化的套件呼叫 Rustdoc，但加入了 `--with-examples <path/to/json>` 旗標，每個生成的 JSON 檔案對應一個旗標。Rustdoc 從磁碟讀取 JSON 資料並將其儲存於 `RenderOptions` 中。
5. Rustdoc 將呼叫位置渲染至 HTML（[原始碼](https://github.com/willcrichton/rust/blob/20044cd72dc220e787b081ae2139df49c2320471/src/librustdoc/html/render/mod.rs#L2433-L2508)）。
    * 這涉及從磁碟讀取原始碼檔案，以將範例嵌入頁面。
6. Rustdoc 的 Javascript 在頁面載入時為範例添加互動性（[原始碼](https://github.com/willcrichton/rust/blob/20044cd72dc220e787b081ae2139df49c2320471/src/librustdoc/html/static/main.js#L965-L1135)）。
    * 此處大部分邏輯是為程式碼檢視器擴充額外功能，例如在程式碼片段/完整檔案之間切換、在呼叫位置之間導覽，以及在原位高亮顯示程式碼。

此功能的主要使用情境將是 docs.rs。我預期 docs.rs 會使用 `--scrape-examples` 旗標，所有托管於此的文件都將包含擷取的範例。

## 缺點
[drawbacks]: #drawbacks

1. 我認為此功能最大的缺點是它為 Rustdoc 介面增加了更多複雜性。Rustdoc 本身已包含大量資訊，擔心此功能會使使用者（尤其是 Rust 新手）感到資訊過載。
2. 此功能需要將大量資訊預先載入至 HTML 頁面中。若要保留「檢視完整檔案」功能，則每個被引用範例的完整原始碼都需要嵌入至每個頁面中，這將增加生成檔案的大小，進而延長頁面載入時間。
3. 此功能需要為 Cargo 和 Rustdoc 兩者都增加更多功能，提高了這兩個工具的複雜性。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

* 從最高層次來看，此工具可以作為獨立的資料庫（將函式對應至範例）從 Rustdoc 中分離出來單獨建構。我認為將函式到範例的連結整合至 Rustdoc 中更為理想，這樣使用者需要的工具愈少愈好，便能理解 Rust 函式庫。此外，Rustdoc 生成的頁面是 Google 搜尋 Rust 函式庫相關說明時出現的主要結果，對程式設計師來說最容易找到。
* 從較低層次來看，此功能可以透過替代介面來實作。例如，範例可以成為 Rustdoc 介面的獨立部分。我不確定這樣的介面會是什麼樣子——將範例內嵌顯示是我能想到的唯一合理介面。

更多設計空間的討論請參見「未解決問題」。

## 先前藝術
[prior-art]: #prior-art

我從未見過具有此確切功能的文件生成器。曾有一些 HCI 研究，例如 [Jadeite](https://dl.acm.org/doi/pdf/10.1145/1520340.1520678) 和 [Apatite](https://dl.acm.org/doi/pdf/10.1145/1753326.1753525)，使用程式碼範例來擴充生成的文件，例如按使用頻率排序方法。其他研究原型則對程式碼範例進行聚類，以展示廣泛的使用模式，例如 [Examplore](https://dl.acm.org/doi/pdf/10.1145/3173574.3174154)。

## 未解決問題
[unresolved-questions]: #unresolved-questions

主要未解決的問題是關於 UI：將範例內嵌顯示的最佳 UI 是什麼？我的原型代表了我在草稿上的最佳努力，但我歡迎建議。例如：

1. 預設顯示 1 個範例是否是最佳做法？或者擷取的範例預設應隱藏？
2. 能夠查看完整檔案情境的功能是否值得增加頁面大小？
3. 範例應如何排序？是否有辦法判斷哪些是最「優質」的範例優先顯示？


## 未來可能性
[future-possibilities]: #future-possibilities

在我看來，此功能主要的未來擴充方向為：
1. **更多範例：** 範例可以從程式碼庫本身擷取（例如，這對在大型程式碼庫（如 rustc）上工作的開發者非常有用），或從整個生態系統中擷取。
2. **範例排序：** 隨著範例增多，如何向使用者呈現所有範例的問題也隨之而來。若範例數量過多（例如超過 10 個），應當有辦法最大化範例的多樣性（或類似的方法）。
