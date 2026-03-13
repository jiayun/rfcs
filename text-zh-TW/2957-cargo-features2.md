> 本文為 [RFC 2957](https://rust-lang.github.io/rfcs/2957-cargo-features2.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cargo-features2`
- Start Date: 2020-05-09
- RFC PR: [rust-lang/rfcs#2957](https://github.com/rust-lang/rfcs/pull/2957)
- Cargo Issue: [rust-lang/cargo#8088](https://github.com/rust-lang/cargo/issues/8088)

## 摘要

本 RFC 旨在收集關於穩定化 Cargo 新 feature 解析器的最終意見回饋。這個新的 feature 解析器引入了一套新的演算法來計算[套件 feature][docs-old-features]，有助於避免目前解析器中一些不必要的統一化行為。此外，也包含了一些命令列啟用 feature 方式的變更。

這些變更已經實作完成，並可在 nightly 頻道以不穩定 feature 的形式使用。關於如何測試新解析器，請參閱[不穩定 feature 文件][unstable feature docs]；關於新的旗標行為，請參閱[不穩定套件旗標][unstable package flags]。

> *注意*：新的 feature 解析器並未解決所有關於 feature 解析的功能增強請求。其中部分列於下方的 [Feature 解析器增強功能](#feature-resolver-enhancements)一節，這些功能已明確延後至未來版本處理。

[docs-old-features]: https://doc.rust-lang.org/nightly/cargo/reference/features.html
[unstable feature docs]: https://doc.rust-lang.org/nightly/cargo/reference/unstable.html#features
[unstable package flags]: https://doc.rust-lang.org/nightly/cargo/reference/unstable.html#package-features

## 動機

### Feature 統一化

目前，當計算某個套件的 feature 時，Cargo 會在所有情境下將所有要求的 feature 取聯集。這相對容易理解，且確保在單次建置過程中每個套件只會被建置一次。然而，當 feature 引入不需要的行為、依賴關係或其他需求時，這種做法就會產生問題。以下三種情況說明了新解析器旨在解決的不必要 feature 統一化問題：

* 未使用的目標平台：若某個依賴在解析圖中出現多次，且其中一次是特定目標平台的依賴，則該特定目標平台依賴的 feature 將會在所有平台上啟用。請參閱下方[目標平台依賴](#target-dependencies)一節，了解此問題的解決方式。

* 開發依賴（dev-dependencies）：若某個依賴同時作為一般依賴和開發依賴使用，則在開發依賴上啟用的 feature 也會在作為一般依賴使用時出現。此情況僅適用於工作區套件；在 [crates.io] 等套件倉庫中，套件的開發依賴一向都會被忽略。`cargo install` 也一向忽略開發依賴。請參閱下方[開發依賴](#dev-dependencies)一節，了解此問題的解決方式。

* 建置主機依賴（host-dependencies）：與開發依賴類似，若建置依賴或 proc-macro 與一般依賴共用某個依賴，則其 feature 會與一般依賴的 feature 統一。請參閱下方[主機依賴](#host-dependencies)一節，了解此問題的解決方式。

[crates.io]: https://crates.io/

### 命令列 feature 選擇

Cargo 提供了幾個旗標供建置時選擇啟用哪些 feature。`--features` 可啟用個別 feature，`--all-features` 啟用所有 feature，而 `--no-default-features` 確保 "default" feature 不會被自動啟用。

在使用單一套件時，這些旗標相當直觀，但在工作區中，目前的行為有所侷限且容易造成混淆。在工作區中存在幾個問題：

* `cargo build -p other_member --features …` — 所列的 feature 是針對當前目錄中的套件，即使該套件並未被建置！這也使得同時以不同 feature 建置多個套件變得困難甚至不可能。
* 在虛擬工作區的根目錄中不允許使用 `--features` 和 `--no-default-features` 旗標。

關於這些問題的解決方式，請參閱下方[新命令列行為](#new-command-line-behavior)一節。

## 指南層級說明

### 新解析器行為

當啟用新的 feature 解析器時，在依賴圖中多次出現的依賴，其 feature 不一定會被統一。以下說明新的行為。

對於[目標平台依賴](#target-dependencies)和[開發依賴](#dev-dependencies)，一般規則是：若某個依賴不會被建置，則它不影響 feature 解析。對於[主機依賴](#host-dependencies)，一般規則是：用於建置的套件（如 proc-macro）不影響被建置的套件。

以下三節分別說明三種不同情況下的新行為。

#### 目標平台依賴

當某個套件在建置圖中多次出現，且其中一次是特定目標平台依賴時，該特定目標平台依賴的 feature 只有在當前正在為該目標平台建置時才會啟用。例如：

```toml
[dependency.common]
version = "1.0"
features = ["f1"]

[target.'cfg(windows)'.dependencies.common]
version = "1.0"
features = ["f2"]
```

當為非 Windows 平台建置此範例時，`f2` feature 將*不會*被啟用。

#### 開發依賴

當某個套件同時作為一般依賴和開發依賴使用時，開發依賴的 feature 只有在當前建置包含開發依賴時才會啟用。例如：

```toml
[dependencies]
serde = {version = "1.0", default-features = false}

[dev-dependencies]
serde = {version = "1.0", features = ["std"]}
```

在此情況下，普通的 `cargo build` 將會在不啟用任何 feature 的情況下建置 `serde`。當使用 `cargo test` 建置時，Cargo 將會以預設 feature 加上 "std" feature 來建置 `serde`。

請注意，這是一個全域決定。因此像 `cargo build --all-targets` 這樣的命令會包含範例和測試，從而啟用來自開發依賴的 feature。

#### 主機依賴

當某個套件同時作為一般依賴和建置依賴或 proc-macro 使用時，一般依賴的 feature 會與建置依賴或 proc-macro 的 feature 保持獨立。例如：

```toml
[dependencies]
log = "0.4"

[build-dependencies]
log = {version = "0.4", features=['std']}
```

在此情況下，`log` 套件在作為一般依賴時將以預設 feature 建置。作為建置依賴時，它將啟用 `std` feature。這表示 `log` 將被建置兩次：一次不含 `std`，一次含 `std`。

請注意，在建置依賴和 proc-macro 之間共用的依賴仍然會被統一。這是為了有助於縮短建置時間，且預期不太可能造成 feature 統一化通常會引起的問題，因為它們都是為主機平台建置，並且只在建置階段使用。

### 解析器選擇加入

已針對各種專案進行了測試。發現部分專案使用新解析器時無法編譯成功。這是因為某些依賴的編寫方式假設 feature 會從圖中的其他部分啟用。由於新解析器導致解析器行為出現向下不相容的變更，使用者必須主動選擇加入才能使用新解析器。這可以透過 `Cargo.toml` 中的 `resolver` 欄位來完成：

```toml
[package]
name = "my-package"
version = "1.0.0"
resolver = "2"
```

將解析器設定為 `"2"` 可切換 Cargo 使用新的 feature 解析器。這同時也啟用了[新命令列行為](#new-command-line-behavior)中詳述的向下不相容行為。值為 `"1"` 時使用舊的解析器行為，這也是未指定時的預設值。

該值為字串（而非整數），以便未來可能進行擴充。

`resolver` 欄位只在最頂層的套件或工作區中生效，在依賴中會被忽略。這是因為 feature 統一化本質上是一個全域決定。

若使用虛擬工作區，根定義應放在 `[workspace]` 表格中，如下所示：

```toml
[workspace]
members = ["member1", "member2"]
resolver = "2"
```

對於因缺少 feature 宣告而遇到問題的套件，補充缺少的 feature 是向下相容的做法。補充這些缺少的 feature 不應影響使用舊解析器的專案。

預計在未來的 Rust Edition 中，`resolver = "2"` 可能會成為預設設定。詳情請參閱下方["預設選擇加入"](#default-opt-in)一節。

### 新命令列行為

以下是對命令列選擇 feature 行為的變更。

* `--features` 旗標中列出的 feature 不再關注當前目錄中的套件，而是只為所選套件啟用給定的 feature。此外，只有當套件定義了給定的 feature 時，feature 才會被啟用。

  例如：

      cargo build -p member1 -p member2 --features foo,bar

  在此情況下，feature "foo" 和 "bar" 只有在給定的成員定義了該 feature 時才會被啟用。若所有選定套件均未定義某個給定的 feature，仍然是個錯誤。

* 可使用 `member_name/feature_name` 語法為個別套件啟用 feature。例如，`cargo build --workspace --feature member_name/feature_name` 將建置工作區中的所有套件，並只為指定成員啟用給定的 feature。

* `--features` 和 `--no-default-features` 旗標現在可以在虛擬工作區的根目錄中使用。

不允許為非工作區成員設定 feature，因為解析器從根本上不支援這種能力。

第一項變更只有在工作區清單中設定了 `resolver = "2"` 時才會啟用，因為這是一個向下不相容的變更。其他變更打算對所有人穩定化，因為它們只是擴充了先前無效的用法。

### `cargo metadata`

目前，`cargo metadata` 命令不會被修改以公開新的 feature 解析器。"features" 欄位將繼續顯示由原始依賴解析器計算的 feature。

適當地表達具有 feature 的依賴圖需要對 `cargo metadata` 進行多項變更，這些變更會增加介面的複雜度。例如，需要添加以下旗標才能正確顯示 feature 的選擇方式：

* 工作區選擇旗標（`-p`、`--workspace`、`--exclude`）。
* 是否包含開發依賴（`--dep-kinds`？）。

此外，目前的圖結構也未公開主機與目標平台的依賴關係，以及其他問題。

預計未來某個時間點會解決這個問題。關於 feature 資訊使用案例的意見回饋將有助於定義解決方案。一個可能的替代方案是穩定化 [`--unit-graph`] 旗標，它公開了 Cargo 的內部圖結構，能精確反映實際的依賴關係並使用新的 feature 解析器。

對於非可解析的輸出，`cargo tree` 將顯示來自新解析器的 feature。

[`--unit-graph`]: https://doc.rust-lang.org/nightly/cargo/reference/unstable.html#unit-graph

## 缺點

這種方法有若干缺點：

* 在某些情況下，先前只建置一次的依賴現在將被建置多次。這會導致兩個問題：建置時間增加，以及在過渡到新解析器時可能出現建置失敗。如果使用者希望將原本具有非統一 feature 的依賴建置一次，他們需要在依賴中添加 feature 宣告，使其再次具有相同的 feature。`cargo tree` 命令已被添加，以幫助使用者識別並解決這些情況。`cargo tree -d` 將列出被建置多次的依賴，而 `-e features` 旗標可用於查看哪些套件啟用了哪些 feature。

  遺憾的是，當先前假定已啟用的 feature 不再被啟用時，錯誤訊息並不十分清楚。這類錯誤通常以未解析路徑的形式出現。在目前的測試中，這種情況偶爾會出現，但通常很容易識別問題所在。一旦更多生態系統開始使用新解析器，這些錯誤應該會逐漸減少。

* 開發依賴的 feature 統一化作為全域決定，可能會導致某些建置產物包含不需要的 feature。例如，一個有執行檔且同時將某個共用依賴作為開發依賴和一般依賴使用的專案。執行 `cargo test` 時，執行檔將包含共用開發依賴的 feature。這與普通的 `cargo build --bin name` 相比，後者的執行檔在建置時不會包含這些 feature。這表示若用整合測試來測試執行檔，最終測試的東西與通常建置的並不相同。變更此行為有重大缺點：Cargo 的依賴圖建構需要進行根本性的變更才能支援這種情境。此外，這會有很高的風險，對許多不受影響或不在意可能啟用略微不同 feature 的專案增加建置時間。

* 這增加了 Cargo 的複雜度，並在 `Cargo.toml` 中添加了樣板程式碼。在使用不同設定的專案之間切換時也可能令人困惑。未來打算透過 "edition" 宣告讓新解析器成為預設值。這將消除額外的樣板程式碼，並希望大多數專案最終都會採用新版本，從而在專案之間保持一致性。詳情請參閱下方["預設選擇加入"](#default-opt-in)一節。

* 這可能未涵蓋我們可能希望對 feature 解析器所做的所有向下不相容變更。目前，我們沒有任何已知會造成問題的特定增強計劃，但存在額外的增強功能需要將解析器欄位版本升至 `"3"` 的風險，導致進一步的生態系統波動。由於目前並沒有任何我們已知會造成問題的具體變更即將到來，我不願意強迫新解析器等到某個不確定的未來時間點。請參閱[未來可能性](#future-possibilities)以了解可能的變更列表。

* 新解析器尚未經過廣泛測試。目前不清楚它是否涵蓋了促成它的大多數考量，或者是否存在缺陷或問題。要取得足夠的測試相當困難，特別是當它只作為不穩定 feature 提供時。

### 微妙行為

以下行為可能令人困惑或出乎意料，在此特別提出作為潛在關注點。

#### 可選依賴 feature 名稱

* `dep_name/feat_name` 將始終啟用 feature `dep_name`，即使它是一個非活躍的可選依賴（例如另一個平台的依賴）。這裡的目的是保持一致性：當明確寫出時，feature 始終會被啟用，但*依賴*本身不會被啟用。

* `--all-features` 會為非活躍的可選依賴啟用 feature（但不會啟用*依賴*本身）。這與 `--features foo` 啟用 `foo` 是一致的，即使 `foo` 依賴未被啟用。

需要為這類依賴使用 `cfg` 表達式的程式碼，應使用符合條件的 `cfg`（如 `cfg(windows)`），或在 `cfg(accessible(dep_name))` 語法穩定化後使用它。

這與即將到來的[命名空間 feature][namespaced features] 有些許交集。對於可選依賴，feature 與啟用依賴本身是解耦的。

#### 工作區中 proc-macro 的統一化

若工作區中有一個 proc-macro，且 proc-macro 與其他套件一同作為「根」套件包含在工作區中（例如使用 `cargo build --workspace`），則 proc-macro 與工作區其他成員之間可能發生令人意外的 feature 統一化。這是因為 proc-macro *可能*具有一般目標，如執行檔或測試，這些目標需要與工作區其他部分進行 feature 統一化。

此問題在 [issue #8312] 中有詳細說明。

目前尚無明確的解決方案。若遇到此問題，建議專案避免使用 `--workspace`，或使用 `--exclude`，或以其他方式避免同時建置多個工作區成員。這也與[工作區統一化問題][workspace unification issue]相關。

[namespaced features]: https://doc.rust-lang.org/nightly/cargo/reference/unstable.html#namespaced-features
[issue #8312]: https://github.com/rust-lang/cargo/issues/8312
[workspace unification issue]: https://github.com/rust-lang/cargo/issues/4463

## 原理與替代方案

* 這些變更可以強制對所有使用者生效，而無需選擇加入。預期破壞性影響不會很廣泛，儘管有限的測試顯示偶爾確實會發生。一般而言，Cargo 嘗試避免影響大量使用者的重大變更，我們認為破壞性情況發生的頻率已足以讓選擇加入成為最佳途徑。

* 另一種方式是讓使用者手動控制哪些特定依賴要統一、哪些不要。類似的選項還有 feature 遮罩。這可能是個繁瑣的過程，而本 RFC 的方式在常見情況下希望更加自動化和簡化。

## 先前技術

其他工具有各種控制條件式編譯的方式，但據我們所知沒有一種與 Cargo 完全相同。以下是一些具有類似功能工具的調查。

- [Ivy] 有[模組配置][ivy-conf]用於條件式選擇依賴，也有[可插拔解析器][ivy-resolvers]。
- [Maven] 有[可選依賴][maven-opt]，能夠表達排除關係。
- [Gradle] 有[功能變體][gradle-features]，以及表示所提供內容的[能力][gradle-capabilities]。[衝突][gradle-conflicts]可以用使用者定義的程式碼解決。
- [Bazel] 有[可配置建置屬性][bazel-select]，可在命令列更改建置規則。
- 多種建置工具（如 [make]）依賴使用者腳本來檢查變數，以決定建置設定。
- [Meson] 有[可選依賴][meson-deps]，若不可用則跳過。[建置選項][meson-opt]提供了設定不同設定的方式，包括啟用/停用/自動 feature。
- [go] 有[建置約束][go-constraints]，可條件式地包含檔案。
- [NuGet] 依賴可以使用 [PackageReference][nuget-reference] 指定包含條件。
- [Cabal] 有[條件式 feature][cabal-conditional] 來控制配置旗標。
- [Bundler] 可以使用任意 Ruby 程式碼定義條件。[可選依賴群組][bundler-optional]可由使用者切換。
- [pip] 依賴可以有[約束][pip-constraints]，也可以有能被依賴啟用的["extras"][pip-extras]。[環境標記][pip-env]也提供了進一步限制依賴使用時機的方式。
- [CPAN] [依賴][cpan-deps]使用 requires/recommends/suggests/conflicts 模型。[可選 feature][cpan-features] 也可使用。
- [npm] 和 [yarn] 有可選依賴，若安裝失敗則跳過。
- [Gentoo Linux Portage][gentoo] 是常見系統套件管理器中 feature 選擇能力最複雜的之一。其 [USE 旗標][gentoo-use]控制依賴和 feature。[依賴][gentoo-deps]可以指定 USE 旗標要求。[REQUIRED_USE][gentoo-required-use] 支援 USE 限制的表達式、互斥旗標等。[Profiles][gentoo-profiles] 提供了群組化 USE 旗標的方式。

[bazel-select]: https://docs.bazel.build/versions/master/configurable-attributes.html
[bazel]: https://www.bazel.build/
[bundler-optional]: https://bundler.io/guides/groups.html#optional-groups
[bundler]: https://bundler.io/
[cabal-conditional]: https://www.haskell.org/cabal/users-guide/developing-packages.html#resolution-of-conditions-and-flags
[cabal]: https://www.haskell.org/cabal/
[cpan-deps]: http://blogs.perl.org/users/neilb/2017/05/specifying-dependencies-for-your-cpan-distribution.html
[cpan-features]: https://metacpan.org/pod/CPAN::Meta::Spec#optional_features
[cpan]: https://www.cpan.org/
[gentoo-deps]: https://devmanual.gentoo.org/general-concepts/dependencies/index.html
[gentoo-profiles]: https://wiki.gentoo.org/wiki/Profile_(Portage)
[gentoo-required-use]: https://devmanual.gentoo.org/ebuild-writing/variables/#required_use
[gentoo-use]: https://wiki.gentoo.org/wiki/Handbook:X86/Working/USE
[gentoo]: https://wiki.gentoo.org/wiki/Portage
[go-constraints]: https://golang.org/pkg/go/build/#hdr-Build_Constraints
[go]: https://golang.org/
[gradle-capabilities]: https://docs.gradle.org/6.0.1/userguide/component_capabilities.html
[gradle-conflicts]: https://docs.gradle.org/current/userguide/dependency_capability_conflict.html
[gradle-features]: https://docs.gradle.org/current/userguide/feature_variants.html
[gradle]: https://gradle.org/
[ivy-conf]: http://ant.apache.org/ivy/history/latest-milestone/tutorial/conf.html
[ivy-resolvers]: https://ant.apache.org/ivy/history/latest-milestone/settings/resolvers.html
[ivy]: https://ant.apache.org/ivy/
[make]: https://www.gnu.org/software/make/manual/make.html
[maven-opt]: https://maven.apache.org/guides/introduction/introduction-to-optional-and-excludes-dependencies.html
[maven]: https://maven.apache.org/
[meson-deps]: https://mesonbuild.com/Dependencies.html
[meson-opt]: https://mesonbuild.com/Build-options.html
[meson]: https://mesonbuild.com/
[npm]: https://www.npmjs.com/
[nuget-reference]: https://docs.microsoft.com/en-us/nuget/consume-packages/package-references-in-project-files
[nuget]: https://docs.microsoft.com/en-us/nuget/
[pip-constraints]: https://setuptools.readthedocs.io/en/latest/setuptools.html#declaring-dependencies
[pip-env]: https://www.python.org/dev/peps/pep-0508/#environment-markers
[pip-extras]: https://setuptools.readthedocs.io/en/latest/setuptools.html#declaring-extras-optional-features-with-their-own-dependencies
[pip]: https://pypi.org/project/pip/
[yarn]: https://yarnpkg.com/

## 未解決問題

目前沒有未解決的問題。

## 動機性議題

Cargo 問題追蹤器包含了促成這些變更的部分請求的歷史背景：

- [#8088] Features 2.0 元追蹤議題。
- [#7914] -Z features=itarget 的追蹤議題
  - [#1197] 特定目標平台的 feature
  - [#2524] 基於目標平台的依賴 feature 條件式編譯無法運作
- [#7915] -Z features=host_dep 的追蹤議題
  - [#2589] 建置依賴混入一般依賴
  - [#4361] 共用的建置+目標平台依賴 crate 混合 feature
  - [#4866] 建置依賴和一般依賴的 feature 不應被統一
  - [#5730] 若依賴的 feature 在建置依賴中被啟用，則一般依賴也會啟用；這破壞了 no_std 函式庫
- [#7916] -Z features=dev_dep 的追蹤議題
  - [#1796] 不正確的開發依賴 feature 解析
  - [#4664] 不要將 `dev-dependencies` 的 `--features` 傳遞給 `dependencies`
- [#5364] `--feature` + `--package` 組合的新行為
  - [#4106] 以 feature 測試工作區套件時，期望根套件具有這些 feature
  - [#4753] 新增工作區建置中對 --features 和 --no-default-features 旗標的支援
  - [#5015] 建置工作區時無法使用 --features 旗標
  - [#5362] Cargo 有時不會解除 crate feature 的限制
  - [#6195] 以特定 crate 啟用的 feature 測試整個工作區

[#1197]: https://github.com/rust-lang/cargo/issues/1197
[#1796]: https://github.com/rust-lang/cargo/issues/1796
[#2524]: https://github.com/rust-lang/cargo/issues/2524
[#2589]: https://github.com/rust-lang/cargo/issues/2589
[#4106]: https://github.com/rust-lang/cargo/issues/4106
[#4361]: https://github.com/rust-lang/cargo/issues/4361
[#4664]: https://github.com/rust-lang/cargo/issues/4664
[#4753]: https://github.com/rust-lang/cargo/issues/4753
[#4866]: https://github.com/rust-lang/cargo/issues/4866
[#5015]: https://github.com/rust-lang/cargo/issues/5015
[#5362]: https://github.com/rust-lang/cargo/issues/5362
[#5364]: https://github.com/rust-lang/cargo/issues/5364
[#5730]: https://github.com/rust-lang/cargo/issues/5730
[#6195]: https://github.com/rust-lang/cargo/issues/6195
[#7914]: https://github.com/rust-lang/cargo/issues/7914
[#7915]: https://github.com/rust-lang/cargo/issues/7915
[#7916]: https://github.com/rust-lang/cargo/issues/7916
[#8088]: https://github.com/rust-lang/cargo/issues/8088

## 未來可能性

### Feature 解析器增強功能

以下是我們正在考慮但尚未完全成熟的變更。目前不確定它們是否需要向下不相容的變更。

* 工作區 feature 統一化。目前工作區中啟用的 feature 取決於哪些工作區成員被建置（以及這些成員的依賴樹）。有時專案希望確保某個依賴只被建置一次，無論哪個成員包含它，以避免重複建置或行為的意外變化。有時專案希望確保依賴*不*被統一，因為它們不希望不相關的工作區成員相互影響。這似乎可能需要明確的標記來控制行為，因此可能可以以向下相容的方式添加。此行為也有變通方法，因此並不那麼緊迫。
* 自動 feature。這允許依賴在圖中其他地方已被啟用的情況下自動啟用。[rfc#1787]
* Profile 和目標平台預設 feature。
* 命名空間 feature。[rust-lang/cargo#5565]
* 互斥 feature。[rust-lang/cargo#2980]
* 私有和不穩定 feature。
* 以及 Cargo 追蹤器中許多其他議題和增強功能：[A-features]

[rust-lang/cargo#5565]: https://github.com/rust-lang/cargo/issues/5565
[rfc#1787]: https://github.com/rust-lang/rfcs/pull/1787
[rust-lang/cargo#2980]: https://github.com/rust-lang/cargo/issues/2980
[A-features]: https://github.com/rust-lang/cargo/issues?q=is%3Aopen+is%3Aissue+label%3AA-features

### 預設選擇加入

我們計劃在下一個 Rust Edition 中讓 Cargo 自動使用新解析器。當工作區指定下一個 edition 時，它將假設你已指定 `resolver = "2"`。這可能有助於減少清單中的樣板程式碼，並讓首選行為成為新專案的預設值。Cargo 對此有一些先例，例如在 2018 edition 中變更了幾個預設值。目前尚不清楚這在虛擬工作區中如何運作，或是否會造成額外的混淆，因此這仍是留待未來探索的可能性。

### 預設 `cargo new`

短期內，`cargo new`（和 `init`）將不會設定 `resolver` 欄位。在此 feature 在穩定版上運行一段時間且更多專案積累了一定經驗之後，`cargo new` 的預設清單將被修改為設定 `resolver = "2"`。
