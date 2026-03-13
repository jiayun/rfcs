> 本文為 [RFC 3243](https://rust-lang.github.io/rfcs/3243-packages-as-optional-namespaces.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `packages_as_namespaces`
- Start Date: 2022-03-09
- RFC PR: [rust-lang/rfcs#3243](https://github.com/rust-lang/rfcs/pull/3243)
- Rust Issue: [rust-lang/rust#122349](https://github.com/rust-lang/rust/issues/122349)

## 摘要

C++ 等語言擁有開放式命名空間，任何人都可以在任意命名空間中撰寫程式碼。以 C++ 為例，這包括 `std` 命名空間，僅受慣例限制。相較之下，Rust 擁有封閉式命名空間，只能包含來自原始命名空間定義（crate）中的程式碼。

本提案擴充 Rust，使其具備部分開放的命名空間，允許 crate 所有者建立如 `parent::foo` 的 crate，這些 crate 將作為 `parent` crate 命名空間的一部分提供。為保護開放命名空間的使用，`parent` 的所有者對在該命名空間下發布 crate 擁有專屬存取權。

## 動機

雖然 Rust crate 的大小實際上不受限制，但組織將專案拆分為多個 crate 是常見的模式，尤其是當他們預期使用者只需要其中一部分的 crate，或是不同部分有不同的向後相容保證時。

例如，[unic](https://crates.io/search?page=1&per_page=10&q=unic-)、[tokio](https://crates.io/search?page=1&per_page=10&q=tokio-)、[async-std](https://crates.io/search?page=1&per_page=10&q=async-)、[rusoto](https://crates.io/search?q=rusoto) 都採用類似的方式，有許多 `projectname-foo` 形式的 crate。目前，名為 `projectname-foo` 的 crate 不一定由 `projectname` 維護，而且在某些情況下這甚至是所期望的！例如 `serde` 就有許多第三方的「插件」crate，如 [serde-xml-rs](https://github.com/RReverser/serde-xml-rs)。同樣地，[async-tls](https://crates.io/crates/async-tls) 是一個通用 crate，並非特定於 async-std 生態系。

無論如何，能夠表達「這些都是屬於同一個專案的 crate，你可以同等信任它們」並探索這些相關 crate 是很好的。在啟動 [ICU4X](https://github.com/unicode-org/icu4x/) 時，我們遇到了這個問題：我們希望能夠以極其模組化的 `icu-foo` 或 `icu4x-foo` crate 系統發布 ICU4X，但如果第三方 crate 也能在那裡存在（或佔用我們想使用的名稱），對使用者來說會很令人困惑。

值得花一些時間討論「專案」和「組織」，儘管這些術語比較模糊。這個功能**主要**是由「專案」的需求所驅動的。我所指的是一個作為多個 crate 開發的_單一_ Rust API，例如 `serde` 和 `serde::derive`，或 `icu` 和 `icu::provider`，或 `servo::script` 和 `servo::layout`。按照專案組織的規範，人們會期望這類「專案」存放在單一 Git 倉儲中；它們在邏輯上是一個單一的專案和 API，即使它們由多個 crate 組成。

這裡建議的功能不太可能被「組織」使用，因為這會將獨立的關注點放在同一個 Rust API 中。我所說的「組織」是指一群人聚在一起建立可能相關的 crate，在同一個「品牌」下，通常在 GitHub 組織的多個倉儲中開發。

這裡的動機與佔位（squatting）的一般問題不同——對於一般的佔位，其他人可能在你之前想到一個很棒的 crate 名稱。然而，對於 `projectname-foo` crate 來說，更像是第三方在「搶佔」你已經選擇並在使用的名稱。

## 指南級說明

`foo` crate 的所有者可以在 `foo` 命名空間下提供其他 crate，如 `foo::bar`。對使用者而言，這使其官方地位更加清晰，也更易於探索。

使用者在 Cargo.toml 中照常匯入這些 crate：

```toml
[dependencies]
"foo" = "1.0.42"
"foo::bar" = "3.1"
```

然後他們將透過由 `foo` 和所有 `foo::*` crate 組成的外觀（facade）來存取這些 crate，例如：

```rs
let baz = foo::bar::Baz::new();
foo::render(baz);
```

`foo` 的所有者考慮使用命名空間的一些理由：
- 避免與第三方作者發生名稱衝突（因為它們是保留的）
- 提高官方 crate 的可發現性
- 作為可選子系統的功能旗標（feature flags）的替代方案
- 當 API 的不同部分可能有不同的相容性保證時

在考慮這一點時，請記住：
- 在 `foo` 外觀中呈現這個新 crate 是否合理？
- 一個 crate 移入或移出命名空間的可能性有多大？
  - 將 crate 移入或移出命名空間是一個破壞性變更，雖然可以透過讓舊 crate 重新匯出新 crate 來解決，但這確實會增加額外的摩擦。
  - 目前沒有機制能向使用者提醒 crate 已移入或移出命名空間，你可能最終會讓部分使用者落後。
- 如果使用者同時匯入 `foo` 和 `foo::bar`，但 `foo` 的 API 中也有一個 `bar` 項目，且該項目並非只是重新匯出 crate `foo::bar`，那麼 rustc 將會報錯。

只有 `foo` 的所有者才能_建立_ `foo::bar` crate（且 `foo` 的所有者都隱式地是 `foo::bar` 的所有者）。`foo::bar` crate 建立後，可以新增額外的每個 crate 發布者，他們將能夠像往常一樣發布後續版本。

## 參考級說明

_本節將區分「套件」（crates.io 套件）和「crate」（實際的 Rust 函式庫）。RFC 的其餘部分不嘗試做這種區分_

`::` 現在被認為在 Crates.io 的套件名稱中是有效的。目前，我們將套件名稱限制為只有一個 `::`，不在名稱的開頭或結尾，但這可以在未來更改。

發布套件 `foo::bar` 時，如果該套件不存在，以下條件必須成立：

 - `foo` 必須存在
 - 發布套件的使用者必須是 `foo` 的所有者

對於套件 `foo::bar`，`foo` 的所有者始終被視為 `foo::bar` 的所有者，但可以新增額外的所有者。從 `foo` 所有權中移除的人也將失去對 `foo::bar` 的存取權，除非他們被明確新增為 `foo::bar` 的所有者。

Crates.io 以名稱 `foo::bar` 顯示 `foo::bar` 套件，但可能在樣式上將 `foo` 部分連結到 `foo` 套件。

[registry index trie](https://doc.rust-lang.org/nightly/cargo/reference/registries.html#index-format) 可以透過將 `foo::bar` 直接放置為 `foo::bar` 來表示子套件。

`rustc` 需要一些更改。當傳入 `--extern foo::bar=crate.rlib` 時，`rustc` 將在解析過程中包含這個 crate，就好像它是位於 crate `foo` 下的模組 `bar` 一樣。如果 crate `foo` 也在作用域中，這不會自動觸發任何錯誤，除非 `foo::bar` 被參照、`foo` 有一個 `bar` 模組，且該模組不只是重新匯出 crate `foo::bar`。

此類 crate 自動生成的 `lib.name` 鍵將只是 `bar`（葉子 crate 名稱），預期是要使用此類 crate，_必須_使用 `--extern foo::bar=bar.rlib` 語法。這裡可能有一些更好的方式，也許可以使用 `foo_bar`。


## 缺點


### 命名空間根被佔用
並非所有現有專案都能過渡到使用命名空間。例如，`unicode` crate 已被保留，因此 `unicode-rs` 無法將其用作命名空間，儘管它擁有大多數 `unicode-foo` crate。在其他情況下，「命名空間根」`foo` 可能由不同於 `foo-bar` crate 的一組人所有，人們可能需要進行協商（`async-std` 就有這個問題，它管理 `async-foo` crate，但根 `async` crate 由其他人所有）。當然，沒有人被強迫切換到使用命名空間，所以這裡的損害是有限的，但如果每個人都能夠過渡就更好了。


### 緩慢的遷移

希望使用此功能的現有專案可能需要手動遷移。例如，`unic-langid` 可能變成 `unic::langid`，`unic` 專案維護 `unic-langid` 作為具有相同版本號的重新匯出 crate。讓人們遷移可能需要一些工作，此外，在（可能很長的）過渡期間維護重新匯出 crate 也需要一些工作。當然，沒有義務維護過渡 crate，但如果你不維護，使用者將停止獲得更新。

一個可能的前進路徑是允許人們註冊別名，即 `unic-langid` 是 `unic::langid` 的別名。


### 需要 rustc 變更

下面有一些替代方案不需要_語言_變得更複雜，可以純粹在 Cargo 層面完成。不幸的是，它們有其他缺點。


## 理由與替代方案

這個變更以一種大多數專案可以緩慢過渡的方式解決了所有權問題。

### 斜線作為分隔符

**關於分隔符選擇的討論，請在[這個 issue](https://github.com/Manishearth/namespacing-rfc/issues/1) 中討論，以避免淹沒主要 RFC 討論串。**

RFC 的前一個版本使用 `/` 作為分隔符。它會在原始碼中將其轉換為 `foo_bar`，並在功能語法中以 `foo/bar/` 與 `foo/bar` 作區分。它有以下缺點：


#### 斜線
到目前為止，斜線作為「分隔符」在 Rust 中不存在。在 crates.io 上允許另一個非識別字元，但在 Rust 程式碼中不允許，這可能會造成不一致。短橫線對新使用者來說已經令人困惑了。當路徑開頭遇到 `/` 時，可以透過適當的診斷訊息來緩解部分問題。


此外，斜線在功能說明符（feature specifiers）中是有歧義的（雖然上面已提出解決方案）：

```toml
[dependencies]
"foo" = "1"
"foo/std" = { version = "1", optional = true }

[features]
# 這是啟用 crate "foo/std"，還是 crate "foo" 的功能 "std"？
default = ["foo/std"]
```

#### 短橫線佔位攻擊

此提案無法阻止任何人在你發布 `foo/bar` 後佔用 `foo-bar`。由於 `foo/bar` 的 Rust crate 匯入語法是 `foo_bar`，與 `foo-bar` 相同，使用者完全有可能在 `Cargo.toml` 中意外輸入 `foo-bar` 而非 `foo/bar`，並引入錯誤的、被佔位的 crate。

我們目前防止 `foo-bar` 和 `foo_bar` 同時存在。我們_可以_在這裡也這樣做，但它只會朝一個方向：如果 `foo/bar` 存在，則不允許發布 `foo-bar` 或 `foo_bar`。然而，如果 `foo-bar` 或 `foo_bar` 存在，我們會選擇允許發布 `foo/bar`，因為我們不想因命名空間外部存在的 crate 而限制 crate 命名空間內的名稱使用。這將「損害」限制在有人在你發布 `foo/bar` 之前預先佔用 `foo-bar` 的情況下，如果你確實關心這個攻擊向量，在發布時檢查是否存在此類衝突 crate 可以減輕損害。其中有一些需要探索的取捨。

可以緩解 `foo/bar` 對應到可能模糊的 `foo_bar` 的一種方式是在匯入語法中使用類似 `foo::crate::bar`、`~foo::bar` 或 `foo::/bar` 的東西。



#### 在 Cargo.toml 和 Rust 原始碼中使用相同的語法

`/` 提案不需要更改 Rust 編譯器以允許斜線語法（或其他）解析為 Rust 路徑。這樣的更改是可以進行的（但不能使用斜線語法，因為存在解析歧義，請參見[下方](#separator-choice)的更多選項）；本 RFC 試圖將其對 rustc 的影響降至最低。

然而，Cargo.toml 和 rustc 語法之間的差異確實有複雜性成本，可能會讓一些使用者感到困惑。此外，它增加了[短橫線佔位攻擊](#dash-typosquatting)奏效的機率。

`foo/bar` 的一些潛在對應方式可以是：

 - `foo::bar`
 - `foo::crate::bar`
 - `foo::/bar`
 - `~foo::bar`

以及類似的方式。

### Rust 原始碼中使用完整 crate 名稱與葉子 crate 名稱


**關於分隔符選擇的討論，請在[這個 issue](https://github.com/Manishearth/namespacing-rfc/issues/1) 中討論，以避免淹沒主要 RFC 討論串。**

在 Rust 原始碼中只使用葉子 crate 名稱可能會更好。例如，從 Cargo.toml 使用 crate `foo/bar` 時，Rust 程式碼只需使用 `bar::`。Cargo 已支援[重新命名依賴項](https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html#renaming-dependencies-in-cargotoml)，可用於處理這裡的潛在歧義。這也有不需要擔心分隔符無法解析為有效 Rust 的額外好處。

這種方法的一個主要缺點是，雖然它很好地解決了「命名空間是組織」的使用案例（例如 `unicode/segmentation` 對 `unicode/line-break` 以及 `rust-lang/libc` 對 `rust-lang/lazy-static` 等），但這對於「命名空間是_專案_」的情況（例如 `serde` 對 `serde/derive`，`icu/datetime` 對 `icu/provider` 等）較不適合，在這些情況下，crate 不僅因來源相關。在這種情況下，使用者可能希望重新命名 crate 以避免程式碼中的混淆。這可能是可以接受的代價。

### 分隔符選擇


**關於分隔符選擇的討論，請在[這個 issue](https://github.com/Manishearth/namespacing-rfc/issues/1) 中討論，以避免淹沒主要 RFC 討論串。**

不同的分隔符可能更有意義。請參見[前一節](#slash-as-a-separator)了解更多關於原始提案中 `/` 作為分隔符的內容。

我們可以繼續使用 `/`，但也使用 `@`，即將 crate 命名為 `@foo/bar`。這大致上是 npm 的做法，看起來效果不錯。`@` 不會出現在原始碼中，但能在 Cargo.toml 和 URL 中充分區分 crate 和功能。

我們也許可以讓發布 `foo` 時自動保留 `foo-*`，如 https://internals.rust-lang.org/t/pre-rfc-hyper-minimalist-namespaces-on-crates-io/13041 中所述。我認為這可能導致不幸的情況，即傳統上由一個專案使用的命名空間（例如 `async-*`）突然被交給另一個專案（`async` crate）。此外，使用者無法信任 `foo-bar` 是由 `foo` 所有，因為我們將有大量被祖父條款保護的 crate。

三重冒號可以奏效。人們可能會覺得令人困惑，但 `foo:::bar` 使人聯想到 Rust 路徑，且不會模糊。

我們可以使用 `~`，這使 Rust 程式碼能夠直接命名有命名空間的套件（因為 `~` 在任何有效的 Rust 語法中都不再使用）。然而，它看起來非常奇怪。

我們可以使用點（`foo.bar`）。這確實與 Rust 語法有些相似，但存在歧義：Rust 程式碼中的 `foo.bar` 可能表示「本地/靜態 `foo` 的欄位 `bar`」，也可能表示「crate `foo.bar`」。

注意，未加引號的點在 TOML 中有語義意義，允許未加引號的點將凍結允許的依賴子欄位列表（如 `version`、`git`、`branch`、`features` 等）。


我們可以反轉順序並使用 `@`，即 `foo/bar` 變成 `bar@foo`。這可能有點令人困惑，而且不清楚如何最好地在原始碼中呈現這一點。


### 使用者/組織命名空間

處理命名空間的另一種方式是依賴使用者名稱和 GitHub 組織作為命名空間根。這將 `crates.io` 與 GitHub 緊密綁定——目前雖然 GitHub 是唯一的登入方式，但沒有什麼可以阻止添加其他登入方式。

此外，使用者名稱是可變的，這可能導致一系列問題。

本 RFC 的主要目標是_專案_所有權，而非_組織_所有權，因此無論如何都無法乾淨地對應。

### 功能旗標

此提案允許可選子系統。今天可以透過功能旗標實現，方法是將依賴項新增為可選並重新匯出它。

功能旗標的缺點：
- 文件化功能旗標的解決方案有限
- 功能旗標對使用者來說可能很麻煩
- 可選子系統 crate 中的語義版本破壞也是命名空間 crate 中的語義版本破壞
- 可選子系統 crate 不能依賴命名空間 crate
- crate 作者測試功能組合的工具有限，特別是在工作區（workspaces）中具有功能統一時，而且速度很慢（即使不相關也會重新執行所有測試）

## 先前技藝

本提案基本上與 https://internals.rust-lang.org/t/pre-rfc-packages-as-namespaces/8628 和 https://internals.rust-lang.org/t/pre-rfc-idea-cratespaces-crates-as-namespace-take-2-or-3/11320 相同。

命名空間已在 https://internals.rust-lang.org/t/namespacing-on-crates-io/8571 、https://internals.rust-lang.org/t/pre-rfc-domains-as-namespaces/8688 、https://internals.rust-lang.org/t/pre-rfc-user-namespaces-on-crates-io/12851 、https://internals.rust-lang.org/t/pre-rfc-hyper-minimalist-namespaces-on-crates-io/13041 、https://internals.rust-lang.org/t/blog-post-no-namespaces-in-rust-is-a-feature/13040/4 、https://internals.rust-lang.org/t/crates-io-package-policies/1041/37 、https://internals.rust-lang.org/t/crates-io-squatting/8031 及其他許多地方進行了討論。

Python 在頂層命名空間和模組與檔案系統之間有類似的耦合。來自其他套件系統（如 Perl）的使用者希望能夠在一個公共命名空間下拆分套件。Python 2.3 中加入了支援此功能的鉤子（見 [PEP 402](https://peps.python.org/pep-0402/#the-problem)）。在 [PEP 420](https://peps.python.org/pep-0420/) 中，他們正式化了套件選擇共享命名空間的慣例。差異：
- Python 沒有套件名稱和頂層命名空間之間的耦合，因此不需要擴充套件名稱格式或擴充其 registry 的權限支援能力。
- 在 Python 中，命名空間套件中不能有任何內容，而本 RFC 允許命名空間套件也提供 API。

## 未解決的問題

延後至追蹤 issue 以在穩定化前解決：
- Cargo.toml 中的 `lib.name` 鍵在這個世界中應該如何精確運作，以及它如何與 `--extern`、`-L` 和 sysroots 整合？
- 我們是否應該在 Cargo.toml 中允許像 `"foo::bar" = { package = "foo_bar", version = "1.0" }` 這樣的重新命名？
- 這在 index trie 中應該如何精確表示？
- 我們應該如何命名 `.crate` 檔案/下載 URL？

第三方（如 Linux 發行版）將需要根據各自的規則決定如何在其發行版套件名稱中編碼 cargo 套件名稱。與他們打包的現有帶有命名空間的生態系相比，唯一新的難題是可以有 0-1 層命名空間。

## 未來可能性

如果人們需要，我們可以允許多層嵌套。

## 常見問題

### 如果我不想在命名空間下發布我的 crate，怎麼辦？

你不必這樣做，命名空間在發布時是完全可選的。

### 這能阻止人們佔用 `coolcratename` 嗎？

不，本提案無意解決佔位的一般問題（參見 [crates.io 的政策](https://crates.io/policies#squatting)，這已被多次討論）。相反，它允許擁有現有 crate 的人在同一命名空間下發布子 crate。換句話說，如果你擁有 `coolcratename`，它可以阻止人們佔用 `coolcratename::derive`。
