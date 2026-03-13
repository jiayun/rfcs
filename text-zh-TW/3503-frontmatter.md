> 本文為 [RFC 3503](https://rust-lang.github.io/rfcs/3503-frontmatter.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `frontmatter`
- Start Date: 2023-09-26
- RFC PR: [rust-lang/rfcs#3503](https://github.com/rust-lang/rfcs/pull/3503)
- Rust Issue: [rust-lang/cargo#12207](https://github.com/rust-lang/cargo/issues/12207)


## 摘要
[summary]: #summary

為 Rust 新增前置元資料（frontmatter）語法，作為 [cargo 在原始碼中嵌入 manifest 的方式][RFC 3502]：
````rust
#!/usr/bin/env cargo
---
[dependencies]
clap = { version = "4.2", features = ["derive"] }
---

use clap::Parser;

#[derive(Parser, Debug)]
#[clap(version)]
struct Args {
    #[clap(short, long, help = "Path to config")]
    config: Option<std::path::PathBuf>,
}

fn main() {
    let args = Args::parse();
    println!("{:?}", args);
}
````

## 動機
[motivation]: #motivation

[「cargo script」][RFC 3502] 需要一種在原始碼中嵌入 manifest 的語法。
請參閱該 RFC 以了解其動機。

## 使用者指南說明
[guide-level-explanation]: #guide-level-explanation

靜態網站生成器使用前置元資料語法將元資料嵌入 markdown 檔案中：
```md
---
name: My Blog Post
---

## Stuff happened

Hello world!
```

我們將此概念引入 Rust，同時融合了 commonmark 圍欄式程式碼區塊的一些設計理念：
````rust
#!/usr/bin/env cargo
---
[dependencies]
clap = { version = "4.2", features = ["derive"] }
---

use clap::Parser;

#[derive(Parser, Debug)]
#[clap(version)]
struct Args {
    #[clap(short, long, help = "Path to config")]
    config: Option<std::path::PathBuf>,
}

fn main() {
    let args = Args::parse();
    println!("{:?}", args);
}
````

與 [commonmark 程式碼圍欄](https://spec.commonmark.org/0.30/#info-string) 類似，
在開頭的 `---` 後面允許加上資訊字串（info-string），供解譯該區塊的指令用來識別區塊的內容。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

在解析 Rust 原始碼時，rustc 會在剝除 shebang（`#!`）後，再剝除前置元資料：
- 可包含 0 個或多個空白行（空白字元 + 換行）
- 以 3 個或更多連字號開頭，後接 0 個或多個空白字元、一個可選的識別詞（一個或多個排除空白字元和逗號的字元）、0 個或多個空白字元，以及換行
  - 可變數量的連字號是一種跳脫機制，以防 `---` 出現在內容中
- `rustc` 會忽略所有內容，直到在一行開頭找到相同數量的連字號。
  該行必須以 0 個或多個空白字元結尾，然後換行。
- 與 commonmark 不同的是，若前置元資料未關閉則為錯誤，以便在流程早期偵測問題，因為主要內容是前置元資料之後的部分

這適用於任何執行 shebang 剝除的地方。
例如，若 [`include!`](https://doc.rust-lang.org/std/macro.include.html) 會剝除 shebang，則它也會剝除前置元資料。

由於 cargo 將是流程中第一個解析此語法的步驟，
提供高品質錯誤訊息的責任將主要落在 cargo 身上。

## 缺點
[drawbacks]: #drawbacks

- Rust 語法中的新概念，增加整體認知負擔
- 生態系工具需要更新以處理新語法

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

在此解決方案中，
我們曾考慮一開始只允許在根 `mod`（例如 `main.rs`）中使用此語法，
但決定允許在任何檔案中使用，主要是為了實作上的便利。
與 Python 類似，這允許套件中的任何檔案（有正確的相依性和 `mod`）都可以被執行，讓驗證行為時的互動體驗更加便利。

### 是否強制要求 Shebang

我們可以要求所有 cargo-script 都必須有 shebang。
這對 Windows 使用者的影響最大，因為 shebang 在 Windows 上是無操作的。
我們仍然關心 Windows，因為 cargo-script 仍可用於探索和原型開發，
即使它們無法直接作為即插即用的工具程式使用。

要求 shebang 的主要原因是為了明確識別相關的「直譯器」。
然而，靜態分析 shebang 是[複雜的](https://stackoverflow.com/questions/38059830/how-does-perl-avoid-shebang-loops)，
我們希望在核心工作流程中避免這樣做。
這並不是說像 rust-analyzer 這樣的工具可能不會選擇要求它來協助其工作流程。

### 空白行

最初，該提案將此區塊視為「屬於」shebang 的一部分，不允許它們之間有空白行。
然而，shebang 是可選的，且使用者可能會假設他們可以使用空白行
（參見 https://www.youtube.com/watch?v=S8MLYZv_54w）。

這可能造成排序混淆（文件註解 vs 屬性 vs 前置元資料）。

### 資訊字串

關於資訊字串的主要問題是它們是由工具定義還是由 rustc 定義。
曾經有一段時間，我們提議要求資訊字串並要求其為 `cargo`，作為推遲此決定的方式。

由於設計需求是面向外部工具的處理，而非 rustc，
我們改為透過讓資訊字串由工具定義，將此語法保留給外部工具使用。
Rust 工具鏈（rustc、clippy、rustdoc 等）已有屬性可供使用者提供內容。
如果它們需要更符合人體工學的方式來指定內容，我們應該為屬性更普遍地解決這個問題。

在此決定做出後，資訊字串可以是可選的。
它是否也可以延後推出？
可能可以，但我們將其保留，以應對不可預測的例外情況，以及使用者可能希望使語法對其編輯器更明確的情況（特別是當其不是 `cargo` 時，更簡單的編輯器實作可能會假設是 `cargo`）。
我們可能至少會延後資訊字串的穩定化。

資訊字串語法的選擇是為了允許檔案名稱（例如 `Cargo.lock`）。
額外的屬性留作未來的可能性。

### 語法

[RFC 3502] 列出了一些設計原則，包括：
- 單一檔案套件應該有一等公民的體驗
  - 提供更高品質的體驗（不感覺像是臨時湊合或附加上去的）
  - 可轉移的知識，無論是經驗、Stack Overflow 答案等
  - 在單一檔案和多檔案套件之間更容易進行無輔助的遷移
  - 工作流程越偏離，cargo 團隊的維護和支援成本越高

這促使我們希望在 Rust 程式碼中重用現有的 manifest 格式。
問題是嵌入的語法應該是什麼。

選擇語法時，我們關心的是：
- 新使用者看到它時的直覺程度
- 較新的使用者記住和打出它的難易程度
- `cargo add` 等工具對其進行機器可編輯的難易程度
- 需要是有效的 Rust 程式碼，以確保錯誤訊息的品質等
- 工具在不使用完整 Rust 解析器的情況下解析的語法簡單程度
  - 將 Rust 語法錯誤留給 rustc，而不是用品質較低的錯誤掩蓋它們
  - 理想情況下，我們允許隨機的 IDE 工具（例如 [`crates.nvim`](https://github.com/Saecki/crates.nvim)）仍然可以輕鬆存取 manifest
- 保留日後可能要重用此語法來嵌入 lockfile 的空間
- 保留單一檔案 `lib` 的空間

#### 為何要加入 Rust 語法，而不是讓 Cargo 處理

讓 cargo 處理此問題最簡單的方式是讓 cargo 剝除 manifest，將 Rust 檔案寫入暫存檔，然後進行編譯。
這是各種「cargo script」迭代版本傳統上一直在做的事情。

這提供了二等公民的體驗，與設計目標之一相違背：
- 錯誤訊息、`cargo metadata` 等指向帶有「奇怪」路徑的剝除後原始碼，而不是真正的原始碼
- 每個計劃支援它的工具都需要更新以執行剝除（`cargo fmt`、`cargo clippy` 等）

其中關鍵的一點是「計劃支援」。
我們需要建立工具對支援僅限 Cargo 語法的認同。
當該工具試圖與 Cargo 無關時，這變得更加困難。
透過在 Rust 中具有 Cargo 無關的外部工具語法，這在很大程度上變得透明了。

我們可以與 rustc 建立特殊關係來支援此語法。
例如，rustdoc 透過 stdin 將程式碼傳遞給 rustc，並設定 `UNSTABLE_RUSTDOC_TEST_PATH` 和 `UNSTABLE_RUSTDOC_TEST_LINE` 來控制錯誤的呈現方式。
然後我們也可以在 cargo 內部對這些訊息進行特殊處理。
這不僅增加了維持這個謊言之屋的重大支援負擔，而且在工具支援方面仍然不足。
現在，每個想要支援僅限 Cargo 語法的工具都必須建立自己的謊言之屋。

#### 前置元資料

此提案語法建立在 Rust 擁有專為外部工具設計的語法（用於 rustdoc 的文件註解）之先例上。
然而，這裡使用了一種新語法，而不是擴展註解語法，原因如下：
- 簡化了任意工具（cargo、vim 插件等）在不理解完整 Rust 語法的情況下進行解析
- 繞過了相容性問題，包括：
  使用者對註解語法鬆散性的期望（若支援此語法將使解析更加困難），
  以及任何現有的看起來像新結構化註解語法的註解

此語法與註解的不同之處在於，註解通常
面向人類，即使其中一個子集（文件註解）也能在某種程度上被程式處理，
而這個語法主要面向機器處理。

此提案反映了 YAML 前置元資料的位置（絕對第一個）。
隨著我們更多地了解其用途以及人們在實踐中遇到的問題，
我們可以評估是否要放寬任何規則。

與 YAML 前置元資料的差異包括：
- 可變數量的連字號（用於跳脫）
- 可選的前置元資料

與 commonmark 程式碼圍欄的差異（除了字元以外）包括：
- 圍欄式程式碼區塊沒有縮排
- 開頭/結尾必須是匹配的一對，而不是結尾「相同或更多」

優點：
- 視覺上/語法上輕量
- 使用者可以編輯/複製/貼上 manifest，無需處理前導字元
- 與 Rust 之外的想法有相似之處，建立在可能存在的外部知識之上
- cargo 和任何第三方工具都易於解析和修改
  - 由於 cargo 將在 rustc 之前進行解析，
    cargo 能夠基於簡化語法工作，對於確保
    cargo 不會以品質較低的錯誤掩蓋高品質的 rustc 錯誤至關重要
- 未來，這可以被其他建置系統或工具所利用

缺點：
- 熟悉的語法在不熟悉的用途中可能使使用者感到不安，不確定如何繼續（哪些有效，哪些無效）。
- 如果從註解的角度來看，它不像文件註解那樣是註解語法的變體

#### 替代方案 1：改變開頭/結尾字元

我們可以使用其他字元替代連字號，例如：
- 反引號，如 commonmark 程式碼圍欄
  - `~`，使用較少見的 markdown 程式碼圍欄字元
- `+`，如 [zola 和 hugo 的 TOML 前置元資料](https://www.getzola.org/documentation/getting-started/overview/#markdown-content)
- `=`
- 以 `>>>` 開頭，`<<<` 結尾，如 HEREDOC（或反過來）

實際效果（帶有資訊字串）：
````rust
#!/usr/bin/env cargo
```cargo
[package]
edition = "2018"
```

fn main() {
}
````
```rust
#!/usr/bin/env cargo
~~~cargo
[package]
edition = "2018"
~~~

fn main() {
}
```
```rust
#!/usr/bin/env cargo
+++cargo
[package]
edition = "2018"
+++

fn main() {
}
```
```rust
#!/usr/bin/env cargo
===cargo
[package]
edition = "2018"
===

fn main() {
}
```
```rust
#!/usr/bin/env cargo
>>>cargo
[package]
edition = "2018"
<<<

fn main() {
}
```
```rust
#!/usr/bin/env cargo
<<<cargo
[package]
edition = "2018"
>>>

fn main() {
}
```

缺點：
- 使用 `>>>` 時，它與 HEREDOC 不完全相同，無法減少額外負擔
- `>>>`、`<<<`、`|||`、`===` 在行首開始看起來像合併衝突，可能使外部工具混淆
- 反引號有一個問題，就是使用者在 markdown 中分享這些區塊時，需要知道如何以及記得如何跳脫。根據我自己（因實作過解析器而了解語法）的經驗，我大約 50/50 能正確跳脫。

注意：
- `"` 未被考慮，因為這可能過於熟悉，使用者可能帶入他們對字串工作方式的期望

#### 替代方案 2：擴展 Shebang

````rust
#!/usr/bin/env cargo
# ```cargo
# [dependencies]
# foo = "1.2.3"
# ```

fn main() {}
````
這是其他選項的一種變體，將其與 shebang 語法緊密結合。
希望我們能夠獲得其他語言的認同。
- shebang 剝除後的第一行是一個井字號加上 3 個或更多反引號，然後捕獲所有內容，直到專用行上的匹配反引號對。這將被捕獲到 `#![frontmatter(info = "cargo", content = "..."]` 中。`frontmatter` 屬性保留給 crate 根。3 個或更多配對是「以防萬一」TOML 多行字串中包含該語法。每個內容行必須縮排到至少與第一個反引號相同的層級。
  - 反引號是為了讓解析器知道避免將 `#[dependencies]` 解析為屬性
  - 這也允許資訊字串，因此這不只是 cargo 的功能
- 未來演進：允許 `cargo` 作為預設的 `info` 字串
- 未來演進：允許任何 `info` 字串，cargo 檢查 `content.starts_with(["cargo", "cargo,"])`
- 未來演進：允許在任何模組上使用 `frontmatter` 屬性

在語法上，這透過在詞法分析前被剝除來避免與屬性的混淆。
我們可以使用雙井字號使其更加明確。
````rust
#!/usr/bin/env cargo
## ```cargo
## [dependencies]
## foo = "1.2.3"
## ```

fn main() {}
````

優點：
- 視覺上與 shebang 相連
- 與 Rust 之外的想法有相似之處，建立在可能存在的外部知識之上
- cargo 易於解析和修改
- 未來可以被 buck2、meson 等輕鬆利用
- 也許我們可以讓其他人認同此語法

缺點：
- `#` 前綴加上 TOML `[heading]` 看起來太像 Rust `#[attribute]`。
- 比前置元資料解決方案在語法上更繁重
  - 視覺上
  - 輸入或在 cargo script 和一般 manifest 之間複製貼上需要更多工作
  - 更容易出錯

如果我們放棄額外內容的未來可能性，可以移除開頭/結尾語法，
在某些情況下大幅減少所需的最少語法。
````rust
#!/usr/bin/env cargo
## package.edition = "2018"

fn main() {}
````

#### 替代方案 3：文件註解

```rust
#!/usr/bin/env cargo

//! ```cargo
//! [package]
//! edition = "2018"
//! ```

fn main() {
}
```

優點：
- 有可用的解析器來實現此功能（例如 `syn`、`pulldown-cmark`）
- 對閱讀和撰寫都是熟悉的語法。
  - 與一位 Rust 作者討論時，他多次指出，很多時候人們會在程式碼前面加上指定相依性的註解（[範例](https://github.com/dtolnay/prettyplease#example)），這是同樣的概念，但可被 cargo 重用
  - 在論壇討論時，人們表示他們從未見過這種語法，但能立即理解它

缺點：
- **阻礙因素** 我們要麼暴露 `syn` 品質較低的解析錯誤，要麼跳過錯誤並推遲到 rustc，但這樣在不調用 rustc 的命令（如 `cargo metadata`）上會有錯誤的行為
  - 如果我們為了讓其更友善於工具而擴展額外限制，那麼我們就會偏離使用者對此語法工作方式的期望
- 與一位 Rust 速成課程老師討論時，他認為他的學生很難從頭開始學習撰寫這些 manifest
  - 需要向新使用者解釋概念的重載
  - 不可預測的位置（文件註解和其中的 cargo 程式碼區塊）
  - 視覺雜亂（而 Rust 中的雜亂已經讓人不堪重負）
- 進行編輯可能有點複雜（將 `toml_edit` span 中的位置轉換為 `syn` span 中的位置，特別是在不同的註解風格下）
- 需要引入完整的 markdown 解析器來提取 manifest
  - 格式不正確的 markdown 至多會導致缺少 manifest 和令人困惑的錯誤訊息，或者最壞情況下會發生靜默的錯誤行為

#### 替代方案 4：屬性

```rust
#!/usr/bin/env cargo

#![cargo(manifest = r#"
[package]
edition = "2018"
"#)]

fn main() {
}
```
- `cargo` 可以註冊此屬性，或者 `rustc` 可以獲得一個通用的 `metadata` 屬性
- 作為替代，`manifest` 可以是一個類型化程度較低的格式，但這樣
  cargo 更難解析和編輯，使用者在單一檔案和多檔案套件之間遷移更困難，以及知識和經驗的轉移也更困難

優點：
- 有可用的解析器來實現此功能（例如 `syn`）
- 使用者可以編輯/複製/貼上 manifest，無需處理前導字元

缺點：
- **阻礙因素** 我們要麼暴露 `syn` 品質較低的解析錯誤，要麼跳過錯誤並推遲到 rustc，但這樣在不調用 rustc 的命令（如 `cargo metadata`）上會有錯誤的行為
  - 如果我們為了讓其更友善於工具而擴展額外限制，那麼我們就會偏離使用者對此語法工作方式的期望
- 與一位 Rust 速成課程老師討論時，他認為他的學生很難從頭開始學習撰寫這些 manifest
  - 不可預測的位置（文件註解和其中的 cargo 程式碼區塊）
- 從與一位老師的交談中得知，使用者對不理解非結構化格式（文件註解/註解）中結構化資料的細節比較寬容，但對於看起來有意義的東西，他們會想要完全理解，需要處理所有相關概念
 - 屬性方法需要解釋多個「進階」主題：一位老師在其速成課程系列的第二級才開始教授任何屬性，兩位老師發現教導人們使用原始字串很困難
- 屬性看起來「令人畏懼」（在某些方面確實如此，因為它們所做的隱藏事情）

#### 替代方案 5：一般註解

簡單標頭：
```rust
#!/usr/bin/env cargo
/* Cargo.toml:
[package]
edition = "2018"
*/

fn main() {
}
```

HEREDOC：
```rust
#!/usr/bin/env cargo
/* Cargo.toml >>>
[package]
edition = "2018"
<<<
*/

fn main() {
}
```
manifest 可以是帶有標頭的一般註解。如果我們要支援
多種類型的內容（manifest、lockfile），我們可以使用多個
註解或 HEREDOC。
這並未規定所使用或支援的確切語法

優點：
- 自然地支援 `Cargo.lock`
- 在沒有既有包袱的情況下，可以使用副檔名，使使用者對其中的內容有更明確的聯想（對於熟悉 `Cargo.toml` 的人）
- 根據決定的確切語法，使用者可能可以編輯/複製/貼上 manifest，無需處理前導字元

缺點：
- **阻礙因素** 假設它無法使用 `syn` 解析，我們要麼需要撰寫一個足夠相容的註解解析器，要麼引入一個更大的 Rust 解析器來提取和更新註解。
  - 如果我們為了讓其更友善於工具而擴展額外限制，那麼我們就會偏離使用者對此語法工作方式的期望
  - 就像文件註解一樣，這應該對應到一個屬性，然後我們只需以該屬性開始 MVP
- 不熟悉的語法
- 與一位 Rust 速成課程老師討論時，他認為他的學生很難從頭開始學習撰寫這些 manifest
  - 需要向新使用者解釋概念的重載
  - 不可預測的位置（文件註解和其中的 cargo 程式碼區塊）
  - 視覺雜亂（而 Rust 中的雜亂已經讓人不堪重負）
- 生態系需要支援的新結構化註解風格，可能存在相容性問題，可能需要新版次（edition）

#### 替代方案 6：巨集

```rust
#!/usr/bin/env cargo

cargo! {
[package]
edition = "2018"
}

fn main() {
}
```

優點：
- 有可用的解析器來實現此功能（例如 `syn`）
- 使用者可以編輯/複製/貼上 manifest，無需處理前導字元

缺點：
- **阻礙因素** 我們要麼暴露 `syn` 品質較低的解析錯誤，要麼跳過錯誤並推遲到 rustc，但這樣在不調用 rustc 的命令（如 `cargo metadata`）上會有錯誤的行為
  - 如果我們為了讓其更友善於工具而擴展額外限制，那麼我們就會偏離使用者對此語法工作方式的期望
- 與一位 Rust 速成課程老師討論時，他認為他的學生很難從頭開始學習撰寫這些 manifest
  - 不可預測的位置（文件註解和其中的 cargo 程式碼區塊）
- `cargo` 巨集需要來自某個地方（`std`？），這意味著它承擔了 `cargo` 特定的知識
  - 一個我們可以探索的未知方向是 `meta!` 巨集（例如，我們需要在其中有格式標記）
- 許多工具/IDE 在處理巨集時有問題
- 自由格式的 Rust 程式碼使 cargo 更難對 manifest 進行編輯

Bazel 有一個 [import proc-macro](https://github.com/bazelbuild/rules_rust/pull/1142)，但它更多是為了簡化 `extern crate` 的撰寫。

#### 替代方案 7：展示流（Presentation Streams）

```rust
#!/usr/bin/env cargo

fn main() {
}

---Cargo.toml
[package]
edition = "2018"
```
YAML 允許多個文件使用
[展示流](https://yaml.org/spec/1.2.2/#323-presentation-stream)
串接在一起，這在靜態網站生成器中常用於為頁面新增前置元資料，因此可能看起來很熟悉。
如果我們將 Rust 的語法擴展為允許類似的東西呢？

優點：
- 靈活，適用於其他內容
- 使用者可以編輯/複製/貼上 manifest，無需處理前導字元

缺點：
- **阻礙因素** 在沒有類似 `syn` 的輔助下難以解析，因為我們需要區分什麼是流的開始，什麼是字串字面量的內容
- 作為一種新的檔案格式（「文字 tar」格式），有很多細節需要解決，包括：
  - 如何分隔和標記文件
  - 如何允許跳脫以避免與文件內容衝突
  - 可能需要一個在 Rust 中存取文件的 API
- 不熟悉的新語法，對較新的使用者的效果尚不清楚

## 先前藝術
[prior-art]: #prior-art

另請參閱[下載其依賴性的單一檔案腳本](https://dbohdan.com/scripts-with-dependencies)，
該文列舉了不同工具使用的語法。

### `cargo-script` 家族

有幾個 [cargo script](https://github.com/DanielKeep/cargo-script) 的分支。

文件註解：
```rust
#!/usr/bin/env run-cargo-script
//! This is a regular crate doc comment, but it also contains a partial
//! Cargo manifest.  Note the use of a *fenced* code block, and the
//! `cargo` "language".
//!
//! ```cargo
//! [dependencies]
//! time = "0.1.25"
//! ```
extern crate time;
fn main() {
    println!("{}", time::now().rfc822z());
}
```
簡寫形式：
```rust
// cargo-deps: time="0.1.25"
// You can also leave off the version number, in which case, it's assumed
// to be "*".  Also, the `cargo-deps` comment *must* be a single-line
// comment, and it *must* be the first thing in the file, after the
// hashbang.
extern crate time;
fn main() {
    println!("{}", time::now().rfc822z());
}
```

### RustExplorer

[Rust Explorer](https://users.rust-lang.org/t/rust-playground-with-the-top-10k-crates/75746)
使用註解語法來指定相依性。

範例：
```rust
/*
[dependencies]
actix-web = "*"
ureq = "*"
tokio = { version = "*", features = ["full"] }
*/

use actix_web::App;
use actix_web::get;
use actix_web::HttpResponse;
use actix_web::HttpServer;
use actix_web::post;
use actix_web::Responder;
use actix_web::web;
use tokio::spawn;
use tokio::sync::oneshot;
use tokio::task::spawn_blocking;
```

### PL/Rust

範例：
```sql
CREATE OR REPLACE FUNCTION randint() RETURNS bigint LANGUAGE plrust AS $$
[dependencies]
rand = "0.8"

[code]
use rand::Rng;
Ok(Some(rand::thread_rng().gen()))
$$;
```

參見[外部相依性](https://github.com/tcdi/plrust/blob/main/doc/src/dependencies.md)

### YAML 前置元資料

作為 [YAML 展示流](https://yaml.org/spec/1.2.2/#323-presentation-stream) 的一種特化，
靜態網站生成器使用前置元資料將 YAML 嵌入檔案頂部。
其他系統已將此擴展用於非 YAML 的用途，例如
[zola 使用 `+++` 來表示 TOML](https://www.getzola.org/documentation/content/page/#front-matter)。

### 提議的 Python 語法

目前草稿 [PEP 723](https://peps.python.org/pep-0723/) 提議允許在一般註解中使用開始/結束標記：

```python
# /// pyproject
# [run]
# requires-python = ">=3.11"
# dependencies = [
#   "requests<3",
#   "rich",
# ]
# ///

import requests
from rich.pretty import pprint

resp = requests.get("https://peps.python.org/api/peps.json")
data = resp.json()
pprint([(k, v["title"]) for k, v in data.items()][:10])
```

## 未解決的問題
[unresolved-questions]: #unresolved-questions

## 未來可能性
[future-possibilities]: #future-possibilities

- 支援資訊字串屬性
  - 我們需要更好地了解應如何擴展的使用案例，特別是語法應該是什麼（參見資訊字串語言）
  - 一些工具使用逗號分隔的屬性，另一些使用包裝在 `{}` 中的更詳細語法
  - 一個安全的起點可以是說空格或逗號將識別符與屬性分隔，其後的所有內容都被定義為「語言」的一部分
- 新增對 `#[frontmatter(info = "", content = "")]` 屬性的支援，此語法對應到該屬性。
  - 由於目前沒有任何東西會讀取這個，我們現在做還是未來做並不會有任何影響

### 多個前置元資料

至少對於 cargo 的使用案例，我們唯一考慮支援的另一個檔案是 `Cargo.lock`，
在我們甚至考慮多個前置元資料的想法之前，我們還有其他途徑想要探索作為未來可能性。

因此，**如果**我們決定需要嵌入額外的元資料，我們有幾個擴展前置元資料支援的選項。

獨立區塊，可能帶有換行：

````md
---Cargo.toml
---

---Cargo.lock
---
````

連續區塊：
````md
---Cargo.toml
---Cargo.lock
---
````

獨立區塊更像源自靈感的 markdown，
但有更多雜訊、更多出錯的地方以及語法問題
（換行）。

[RFC 3502]: https://github.com/rust-lang/rfcs/pull/3502
