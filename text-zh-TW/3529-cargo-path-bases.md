> 本文為 [RFC 3529](https://rust-lang.github.io/rfcs/3529-cargo-path-bases.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `path_bases`
- Start Date: 2023-11-13
- RFC PR: [rust-lang/rfcs#3529](https://github.com/rust-lang/rfcs/pull/3529)
- Rust Issue: [rust-lang/cargo#14355](https://github.com/rust-lang/cargo/issues/14355)

## 摘要
[summary]: #summary

在 Cargo 設定檔中引入路徑「基底」（bases）表，可用於為 `path` 依賴項和 `patch` 項目加上路徑前綴。

此功能不支援在 manifest 檔案中宣告路徑基底，以避免額外的設計複雜性，但未來可能會加入此功能。

## 動機
[motivation]: #motivation

隨著專案規模的增長，有必要將其拆分為更小的子專案，並以具有明確邊界的層次架構進行組織。

強制執行這些邊界的方法之一是使用不同的 Git 儲存庫（即「多儲存庫」）。Cargo 對多儲存庫專案有良好的支援，可使用 `git` 依賴項，或者開發者若想明確發布程式碼，或需要對子專案進行預處理（例如產生程式碼）後才能使用，也可以使用私有 registry。

如果所有程式碼都保存在單一 Git 儲存庫中（即「單一儲存庫」），則必須以不同的方式強制執行這些邊界：要麼在建置過程中利用工具檢查分層，要麼要求子專案明確從某個中間目錄發布和使用。Cargo 對單一儲存庫的支援不佳：唯一可行的機制是 `path` 依賴項，但這些依賴項需要使用相對路徑（這使得重構和移動子專案非常困難），而且如果單一儲存庫需要從中間目錄發布和使用（因為這可能因主機或建置目標而異），則根本無法運作。

本 RFC 提出在 `config.toml` 檔案中指定路徑基底的機制，可用於在 `path` 依賴項前加上路徑。這允許單一儲存庫指定相對於根目錄的依賴項，從而允許使用方專案自由移動（無需更新相對路徑），並且只需簡單的尋找替換即可處理生產方專案的移動。此外，可以將特定主機或特定目標的中間目錄指定為 `base`，允許使用 `path` 依賴項從那裡使用程式碼。

#### 範例

如果我們有一個依賴三個其他子專案的子專案：

* `foo`：位於單一儲存庫的不同層。
* `bar_with_generated`：必須從中間目錄使用，因為它包含特定目標的產生程式碼。
* `baz`：位於目前層。

我們可能有一個如下所示的 `Cargo.toml` 片段：

```toml
[dependencies]
foo = { path = "../../../other_layer/foo" }
bar_with_generated = { path = "../../../../intermediates/x86_64/Debug/third_layer/bar_with_generated" }
baz = { path = "../baz" }
```

這有許多問題：

* 移動目前子專案可能需要更改所有這些相對路徑。
* `bar_with_generated` 只有在建置 x86_64 Debug 時才能運作。
* `bar_with_generated` 假設 `intermediates` 目錄與我們的原始碼目錄同層，而不是在其他地方（例如，出於效能考量放在不同的磁碟機）。
* 移動 `foo` 或 `baz` 需要搜尋每個可能的相對路徑（例如 `../../../other_layer/foo` 和 `../foo`），如果有另一個子專案在同名目錄中，可能容易出錯。

相反地，如果我們可以在 `config.toml` 中將這些常用路徑指定為路徑基底（可由外部建置系統產生，進而呼叫 Cargo）：

```toml
[path-bases]
sources = "/home/user/dev/src"
intermediates = "/home/user/dev/intermediates/x86_64/Debug"
```

那麼 `Cargo.toml` 就可以使用這些路徑基底並避免相對路徑：

```toml
[dependencies]
foo = { path = "other_layer/foo", base = "sources" }
bar_with_generated = { path = "third_layer/bar_with_generated", base = "intermediates" }
baz = { path = "this_layer/baz", base = "sources" }
```

這解決了我們之前遇到的問題：

* 目前專案可以移動而完全不需要修改 `Cargo.toml`。
* `bar_with_generated` 適用於所有目標（假設 `config.toml` 是產生出來的）。
* `intermediates` 目錄可以放在任何位置。
* 移動 `foo` 或 `baz` 只需搜尋相對於路徑基底的正規形式即可。

### 其他用途

對於在同一根目錄中使用大量 `path` 依賴項的開發者來說，能夠為 `path` 依賴項使用路徑基底非常方便。他們可以在 `config.toml` 中將相同的路徑片段指定一次作為路徑基底，然後在每個 `path` 依賴項中使用該路徑基底，而不是在 `Cargo.toml` 中多次重複相同的路徑片段。

Cargo 也會提供內建的基底路徑，例如 `workspace`，指向工作區的根目錄。這允許工作區成員相互引用，而無需先用 `../` 返回到工作區根目錄。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

如果你經常使用具有相同父目錄的多個路徑依賴項，或者你想避免在 `Cargo.toml` 中放置長路徑，你可以在[設定](https://doc.rust-lang.org/cargo/reference/config.html)中定義路徑「基底目錄」（base directories）。然後你的路徑依賴項就可以相對於這些基底目錄來指定。

例如，假設你在 `/home/user/dev/rust/libraries/` 中簽出了許多專案。你可以在 `~/.cargo/config.toml` 中將其定義為「基底」路徑，而不是在 `Cargo.toml` 檔案中使用該路徑：

```toml
[path-bases]
dev = "/home/user/dev/rust/libraries/"
```

現在，你可以使用以下方式在 `Cargo.toml` 中指定對該目錄中函式庫 `foo` 的路徑依賴項：

```toml
[dependencies]
foo = { path = "foo", base = "dev" }
```

與其他路徑依賴項一樣，請記住，在你想要使用相同 `Cargo.toml` 建置專案的任何其他主機上，基底「和」路徑都必須存在。

你也可以在指定 `[patch]` 時將 `base` 與 `path` 一起使用。在 `[patch]` 上指定 `path` 和 `base` 等同於僅指定包含完整路徑（包括前置基底）的 `path`。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 指定依賴項

#### 路徑基底

`path` 依賴項可以選擇性地透過將 `base` 鍵設定為[設定](https://doc.rust-lang.org/cargo/reference/config.html#path-bases)中 `[path-bases]` 表或[內建路徑基底](#built-in-path-bases)之一的路徑基底名稱來指定基底。該路徑基底的值會加在 `path` 值之前（如有必要，加上路徑分隔符號），以產生 Cargo 查找依賴項的實際位置。

例如，如果 `Cargo.toml` 包含：

```toml
[dependencies]
foo = { path = "foo", base = "dev" }
```

給定設定中包含以下內容的 `[path-bases]` 表：

```toml
[path-bases]
dev = "/home/user/dev/rust/libraries/"
```

這將產生位於 `/home/user/dev/rust/libraries/foo` 的 `path` 依賴項 `foo`。

路徑基底可以是絕對路徑或相對路徑。相對路徑基底是相對於宣告該路徑基底的設定檔的父目錄。

路徑基底的名稱只能使用[字母數字](https://doc.rust-lang.org/std/primitive.char.html#method.is_alphanumeric)字元、`-` 或 `_`，必須以[字母](https://doc.rust-lang.org/std/primitive.char.html#method.is_alphabetic)字元開頭，且不能為空。

如果依賴項中使用的路徑基底名稱既不在設定中，也不是內建路徑基底之一，則 Cargo 將引發錯誤。

##### 內建路徑基底

Cargo 提供隱式路徑基底，無需在 `[path-bases]` 表中指定即可使用。

* `workspace`：如果專案是[工作區或工作區成員](https://doc.rust-lang.org/cargo/reference/workspaces.html)，則此路徑基底定義為工作區根目錄 `Cargo.toml` 的父目錄。

如果內建路徑基底名稱也在設定中宣告，則 Cargo 將優先使用設定中的值。這允許 Cargo 新增內建路徑基底而不會造成相容性問題（因為現有的用法將遮蔽內建名稱）。

### 設定

`[path-bases]`

* 型別：字串
* 預設值：見下方
* 環境變數：`CARGO_PATH_BASES_<name>`

`[path-bases]` 表定義了一組路徑前綴，可用於在 `path` 依賴項的位置前加上路徑。詳細資訊請參閱[指定依賴項](https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html#path-bases)文件。

### cargo add

#### 概要

`cargo add` *[options]* `--path` *path* [`--base` *base*]

#### 選項

##### 來源選項

`--base` *base*

從本機 crate 新增時使用的[路徑基底](https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html#path-bases)。

### 工作區

路徑基底可以在工作區的 `[dependencies]` 表中使用。

如果成員正在繼承依賴項（即使用 `workspace = true`），則在成員 manifest 中不能同時為該依賴項指定 `base` 鍵。也就是說，成員將使用工作區 manifest 中指定的 `path` 依賴項，且無法覆蓋正在使用的基底路徑（如果有的話）。

## 缺點
[drawbacks]: #drawbacks

1. 現在有一種額外的方式可以在 `Cargo.toml` 中指定依賴項，但當其他人嘗試建置相同專案時，這種方式可能無法存取。具體來說，現在可能出現這樣的情況：其他主機上的 `path` 依賴項與 `Cargo.toml` 項目的作者一樣，可以從相對於 `Cargo.toml` 的相同相對路徑存取，但沒有定義路徑基底（或將其定義為其他值）。

   同時，這可能使路徑依賴項在主機間「更具」可重用性，因為開發者可以只指定哪些「基底」需要存在，而不是哪些「路徑」需要存在。這將允許不同的開發者將其路徑依賴項託管在與原始作者不同的位置。
2. 開發者仍然需要知道每個路徑基底「內部」的路徑。我們可以改為定義路徑「別名」，但那樣整個機制看起來更像是一種特殊的「本地路徑 registry」。
3. 這引入了另一種用於分組本地依賴項的機制。我們已經有[本地 registry、目錄 registry](https://doc.rust-lang.org/cargo/reference/source-replacement.html) 和 [`[paths]` 覆寫](https://doc.rust-lang.org/cargo/reference/overriding-dependencies.html#paths-overrides)。但這些都是為強制版本控制的不可變本地依賴項副本設計的，而不是作為可變的路徑依賴項。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

選擇此設計主要是因為其簡單性——無論是在 API 介面還是機制方面，它在我們今天所擁有的基礎上增加的內容都非常少。但也存在其他方法。

開發者可以讓他們的 `path` 依賴項指向目前目錄中的符號連結，然後告知其他開發者設定這些符號連結以指向其系統上的適當位置。這種方法有兩個主要缺點：在 Windows 上更難使用，因為它們[需要特殊權限](https://docs.microsoft.com/en-us/windows/security/threat-protection/security-policy-settings/create-symbolic-links)；而且它們會污染使用者的專案目錄。

對於建置系統的情況，建置系統可以直接將 vendored 依賴項放入原始碼目錄中的已知位置，但這意味著如果這些依賴項的原始碼發生變化，使用者必須重新執行建置系統（而不是僅執行 `cargo`）來重新整理 vendored 依賴項。而且這種方法也會污染使用者的原始碼目錄。

設計的早期迭代版本避免在依賴項中新增新欄位，而是使用 `path = "base::relative/path"` 的形式將基底名稱內嵌到路徑中。這樣做的優點是不在 `Cargo.toml` 中引入另一個特殊關鍵字，但代價是使 `::` 在路徑中非法，這被認為代價太大。

或者，我們可以新增對在 `Cargo.toml` 值中展開環境變數（或任意設定值？）的支援。這樣路徑可以寫成 `path = "${base.name}/relative/path"`。雖然這樣可行，但它不是完全向後相容的，當使用者嘗試在路徑中展開其他隨機設定變數時可能會造成混亂，並且「似乎」是邊緣情況的潘朵拉盒子。

[`[paths]` 功能](https://doc.rust-lang.org/cargo/reference/overriding-dependencies.html#paths-overrides)可以更新以解除其目前關於新增依賴項和要求依賴項在 crates.io 上可用的限制。這將允許使用者在更多情況下避免 `path` 依賴項，但使替換更加隱式而非顯式。這種變更也更可能破壞現有使用者，並涉及對現有機制的大量重構。

我們可以新增另一種在 `Cargo.toml` 中明確宣告的本地 registry 類型，然後從中提取本地依賴項。類似這樣：

```toml
[registry.local]
path = "/path/to/path/registry"
```

這會使指定依賴項更加方便（`version = "1", registry = "local"`），並確保本地依賴項位置的標準佈局。但是，以這種方式使用本地依賴項需要更多設定來安排正確的 registry 佈局，而且我們實際上是在引入一個可變的 registry，這是 Cargo 迄今為止一直避免的。

即使採用這種方法，不將複雜路徑放入 `Cargo.toml` 也有好處，因為這些路徑在其他建置主機上可能有所不同。因此，透過路徑名稱進行間接存取的機制可能仍然是可取的。

最終，如果沒有一種命名路徑的機制存在於 `Cargo.toml` 之外，我們就是在強迫開發者協調他們的檔案系統佈局而不給他們提供任何機制。或者讓他們透過要求開發者在策略位置新增符號連結來解決缺乏機制的問題，從而造成目錄混亂。提出的機制簡單易懂且易於使用，同時涵蓋了廣泛的使用案例。

### 支援在 manifest 中宣告路徑基底

目前路徑基底只支援在設定中宣告，而不支援在 manifest 中宣告。雖然未來可以新增在 manifest 中宣告路徑基底的支援（這需要指定是偏好 manifest 還是設定中的宣告，以及工作區與成員宣告如何運作），但很難為在功能的初始實作中增加此功能的額外複雜性找到正當理由。

可以提出這樣的論點：在 manifest 中指定路徑基底是一個便利功能，允許將多個本地依賴項存在的常用路徑指定為路徑基底，從而使各個路徑依賴項更短。然而，在依賴項的某個父目錄中新增設定檔同樣容易，而且這樣更有用，因為這些依賴項很可能也會在其他本地套件中使用，從而避免在多個 manifest 中重複路徑基底表。

也可以提出這樣的論點：在 manifest 中指定路徑基底是為路徑依賴項設定「預設值」（例如，指向一個子模組）的一種方式，開發者可以在其本地設定檔中覆寫這些值。雖然這可能有用，但這種情境已經由 Cargo 中的 `patch` 功能處理了。

## 先前技術
[prior-art]: #prior-art

Python 透過按定義順序遍歷 `sys.path` 來搜尋依賴項，`sys.path` [來自](https://docs.python.org/3/tutorial/modules.html#the-module-search-path)目前目錄、`PYTHONPATH` 和系統範圍的函式庫目錄列表。因此，所有導入都是相對於 `sys.path` 中的每個目錄。這使得只需在 `sys.path` 的早期插入路徑，就可以輕鬆注入本地開發依賴項。在 Python 中，路徑依賴項從未在任何地方明確指定。我們「可以」採用類似的方法，宣告一個環境變數 `CARGO_PATHS`，其中每個 `path` 都被認為是相對於 `CARGO_PATHS` 中的每個路徑，直到找到存在的路徑。但是，如果 `foo` 在 `CARGO_PATHS` 中的多個路徑中存在並選擇了第一個，這可能會引起使用者混亂（儘管也許可以作為警告？）。

NodeJS（使用 npm）與 Python 非常相似，不同之處在於依賴項也可以像 Cargo 的 `path` 依賴項一樣使用相對路徑[指定](https://nodejs.org/api/modules.html#modules_all_together)。對於非路徑依賴項，它在[每個父目錄中的 `node_modules/`](https://nodejs.org/api/modules.html#modules_loading_from_node_modules_folders) 以及 [`NODE_PATH` 搜尋路徑](https://nodejs.org/api/modules.html#modules_loading_from_the_global_folders)中搜尋。沒有標準機制可以指定相對於其他地方命名的路徑的路徑依賴項。使用 CommonJS 模組時，JavaScript 開發者能夠直接將變數展開到他們的 `require` 引數中，因此可以實作自訂方案來獲取可自訂的路徑。

Ruby 的 `Gemfile` [路徑依賴項](https://bundler.io/man/gemfile.5.html#PATH)只能是絕對路徑或相對於 `Gemfile` 位置的路徑，因此與 Rust 目前的 `path` 依賴項類似。

Go 的 `go.mod` [替換依賴項](https://golang.org/doc/modules/managing-dependencies#tmp_10)也是如此，它只允許絕對或相對路徑。

由此可見，其他主要語言沒有完全類似的功能。這可能是因為路徑依賴項被認為是短暫的和本地的，因此特定於主機通常已經足夠。然而，正如本 RFC 的動機部分所概述的，仍然存在簡單的名稱間接機制能夠提供幫助的使用案例。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 我們應該為表（`path-bases`）和欄位名稱（`base`）使用什麼確切名稱？
* 還有哪些其他內建基底路徑可能有用？
  * `package` 或 `current-dir` 用於目前專案的目錄？
  * `home` 或 `user_home` 用於使用者的家目錄？
  * `sysroot` 用於目前的 rustc sysroot？

## 未來可能性
[future-possibilities]: #future-possibilities

### 新增在 manifest 中宣告路徑基底的支援

如[上文](#support-for-declaring-path-bases-in-the-manifest)所述，宣告路徑基底目前只支援在設定中進行。

可以新增在 manifest 中宣告路徑基底的支援，但需要回答以下設計問題：

* `[path-bases]` 是套件還是工作區欄位？
* 如果它是套件欄位，它是否支援工作區繼承？或者我們是否會引入新的機制（例如，某個版本的 RFC 引入了「搜尋順序」，使 Cargo 在套件 manifest 中、然後在工作區 manifest 中、然後在設定中、最後在內建列表中搜尋路徑基底）？
* 工作區 manifest 中的相對路徑基底是相對於該 manifest，還是相對於使用它的套件？
* 如果使用繼承，路徑基底應該隱式還是顯式繼承？（例如，需要 `[base-paths] workspace = true`）

### 相對於其他路徑基底的路徑基底

我們可以允許定義相對於另一個路徑基底的路徑基底：

```toml
[path-bases]
base1 = "/dev/me"
base2 = { base = "base1", path = "some_subdir" } # /dev/me/some_subdir
```

### 僅有基底的路徑依賴項

我們可以允許僅使用 `base` 定義路徑依賴項，使 `cratename = { base = "thebase" }` 等同於 `cratename = { base = "thebase", path = "cratename" }`。這將簡化許多常見情況，即 crate 在基底中出現在以 crate 命名的目錄中。

### Git 依賴項

將路徑基底擴展到 `git` 依賴項似乎是合理的，例如：

```toml
[path-bases]
gh = "https://github.com/jonhoo"
```

```toml
[dependency]
foo = { git = "foo.git", base = "gh" }
```

但是，如果有人同時指定 `git`、`path` 「和」 `base`，這可能會變得複雜。
