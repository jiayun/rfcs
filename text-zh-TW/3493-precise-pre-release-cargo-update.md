> 本文為 [RFC 3493](https://rust-lang.github.io/rfcs/3493-precise-pre-release-cargo-update.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: precise-pre-release-cargo-update
- Start Date: 2023-09-20
- RFC PR: [rust-lang/rfcs#3493](https://github.com/rust-lang/rfcs/pull/3493)
- Tracking Issue: [rust-lang/cargo#13290](https://github.com/rust-lang/cargo/issues/13290)

## 摘要
[summary]: #summary

本 RFC 提議擴充 `cargo update`，使其在搭配 `--precise` 旗標明確要求時，允許更新至預發布版本。
例如，`cargo` 使用者可以呼叫 `cargo update -p dep --precise 0.1.1-pre.0`，只要其專案及其相依套件對 `dep` 的版本要求與 `0.1.1` 語意版本相容即可。
這實際上將 `cargo` 中相容性的概念一分為二。
當版本透過 `--precise` 被明確要求時，預發布版本可被視為相容。
Cargo 不會在執行一般 `cargo update` 時自動選取該版本。

另一種思考方式是：我們將版本要求語法從「需要明確選擇加入才能匹配較高版本的預發布版本」，改為「解析器像對待已撤回套件一樣忽略預發布版本，但提供覆蓋旗標」。

## 動機
[motivation]: #motivation

目前，版本要求預設會忽略預發布版本，因此 `1.0.0` 無法與 `1.1.0-alpha.1` 搭配使用。
在版本要求中指定預發布版本會產生兩個效果：
- 指定最低相容的預發布版本。
- 選擇加入版本要求的匹配（限於同一版本內）

然而，將這兩個關注點耦合在一起使得試用預發布版本變得困難，因為相依樹中的每個相依套件都必須選擇加入。
舉例來說，一位維護者請其中一位使用者在大型專案中試用 `dep = "0.1.1-pre.0"` 中新增的 API，以便使用者在維護者穩定這些新 API 之前提供回饋。
不幸的是，由於 `dep = "0.1.0"` 是大型專案中多個相依套件的間接相依，`cargo` 拒絕了此升級，表示 `0.1.1-pre.0` 與 `0.1.0` 不相容。
除非使用者能夠說服所有間接使用 `dep` 的相依套件也各自發布預發布版本，否則將沒有任何升級至預發布版本的路徑。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

當 Cargo 考量 `Cargo.toml` 中的相依套件要求時，它始終優先選取穩定版本而非預發布版本。
當規格本身是預發布版本時，Cargo 將一律選取預發布版本。
若 `Cargo.toml` 規格要求預發布版本，但其任何相依套件要求的是穩定版本，則 Cargo 無法解析該專案。

若使用者確實想選取預發布版本，可以透過明確要求 Cargo 更新至該版本來達成。
做法是將 `--precise` 旗標傳遞給 Cargo。
Cargo 將拒絕選取與專案 `Cargo.toml` 中要求「不相容」的預發布版本。
對於精確升級而言，若預發布版本的主、次、修訂版本號與要求相容（忽略其預發布版本標籤），則視為相容。
當使用 `--precise` 明確要求時，若 `x.y.z` 與 `a.b.c` 語意版本相容且 `a.b.c` `!=` `x.y.z`，則 `x.y.z-pre.0` 視為與 `a.b.c` 相容。

考慮以下包含此 `[dependencies]` 段落的 `Cargo.toml`

```
[dependencies]
example = "1.0.0"
```

可以更新至 `1.2.0-pre.0`，因為 `1.2.0` 與 `1.0.0` 語意版本相容

```
> cargo update -p example --precise 1.2.0-pre.0
    Updating crates.io index
    Updating example v1.0.0 -> v1.2.0-pre.0
```

無法更新至 `2.0.0-pre.0`，因為 `2.0.0` 與 `1.0.0` 不具語意版本相容性

```
> cargo update -p example --precise 2.0.0-pre.0
    Updating crates.io index
error: failed to select a version for the requirement `example = "^1"`
candidate versions found which didn't match: 2.0.0-pre.0
location searched: crates.io index
required by package `tmp-oyyzsf v0.1.0 (/home/ethan/.cache/cargo-temp/tmp-OYyZsF)`
```

| Cargo.toml     | Cargo.lock    | 目標版本      | 不使用 `--precise` 可選取 | 使用 `--precise` 可選取    |
| ---------------| --------------| --------------| -------------------------- | ---------------------------|
| `^1.0.0`       | `1.0.0`       | `1.0.0-pre.0` | ❌                         | ❌                         |
| `^1.0.0`       | `1.0.0`       | `1.2.0`       | ✅                         | ✅                         |
| `^1.0.0`       | `1.0.0`       | `1.2.0-pre.0` | ❌                         | ✅                         |
| `^1.0.0`       | `1.2.0-pre.0` | `1.2.0-pre.1` | ❌                         | ✅                         |
| `^1.2.0-pre.0` | `1.2.0-pre.0` | `1.2.0-pre.1` | ✅¹                        | ✅                         |
| `^1.2.0-pre.0` | `1.2.0-pre.0` | `1.3.0`       | ✅¹                        | ✅                         |

✅：將升級

❌：不升級

¹ 此行為被部分人士視為不理想，可能依照 [RFC: Precise Pre-release Deps](https://github.com/rust-lang/rfcs/pull/3263) 中的提議進行變更。
本 RFC 保留此行為以維持向後相容性。
由於本 RFC 關注的是 `cargo update --precise` 的行為，未來 RFC 中對一般 `cargo update` 所做的變更不應影響本提案。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 版本要求

版本要求運算子的語意將改變以涵蓋預發布版本，與先前預發布版本的存在會改變匹配模式的行為不同。
這也將更好地與部分運算子相關的數學性質對齊（見已關閉的 [RFC 3266](https://github.com/rust-lang/rfcs/pull/3266)）。

因此，原本的

```
1.2.3  -> ^1.2.3 -> >=1.2.3, <2.0.0 (with implicit holes excluding pre-release versions)
```

將改為

```
1.2.3  -> ^1.2.3 -> >=1.2.3, <2.0.0-0
```

請注意，舊語法隱式排除了 `2.0.0-<prerelease>`，我們現在必須透過明確引用最小可能的預發布版本 `-0` 來顯式排除。

此變更適用於所有運算子。

### 相依套件解析

其用意是鏡像目前已撤回版本的處理行為。

解析 `Cargo.lock` 時，任何預發布版本都會被追蹤至允許清單中。
解析時，我們會將所有預發布版本排除在考量之外，除非：
- 它在允許清單中
- 它在舊版預發布版本要求語意下符合版本要求

### `cargo update`

透過 `--precise` 傳入的版本將被加入允許清單。

**注意：** 透過此機制覆蓋已撤回版本並非本提案的預設用途。
使用 `--precise` 選取已撤回版本的支援應與本 RFC 分開決定，詳見 [rust-lang/cargo#4225](https://github.com/rust-lang/cargo/issues/4225)。

### [`semver`](https://crates.io/crates/semver)

`cargo` 將需要同時支援新舊兩種行為。
為降低生態系中的工具無意間匹配預發布版本的風險（儘管它們仍需要明確選擇加入），
`semver` 套件以不同名稱提供此新匹配行為或許是合理的
（例如 `VersionReq::matches_prerelease`，相對於現有的 `VersionReq::matches`）
（同時避免破壞性變更）。
然而，我們將確切的 API 細節留給 `semver` 套件的維護者決定。

## 缺點
[drawbacks]: #drawbacks

- 預發布版本僅在鎖定檔中指定時不易進行稽核。
  使用預發布版本的變更在程式碼審查時可能不會被注意到，因為審查者不一定會檢查鎖定檔的變更。
- 需要預發布版本的函式庫 crate 支援不佳，因為其使用者會忽略它們的鎖定檔（見 [future-possibilities]）。
- 這是對 cargo 的一項影響廣泛的變更，存在相當的 bug 風險。這也延伸至生態系中處理相依套件版本的套件。
- 解析器的錯誤訊息可能受到負面影響，且由於解析器目前的設計，我們在修正上可能受到限制。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 一次性選擇加入

使用本提案，預發布版本的處理方式類似已撤回版本：
在 `Cargo.lock` 中有 `foo@1.2.3-alpha.0` 並不隱含你可以使用 `foo@1.2.3-alpha.1`。
若要在預發布版本之間更新，你必須再次使用 `--precise`。

另一種做法是讓鎖定檔識別 `foo@1.2.3-alpha.0` 是預發布版本，並允許更新至任何 `1.2.3` 預發布版本。
`cargo update` 的重點在於相容性更新，而預發布版本之間不一定彼此相容
（另見 [RFC: Precise Pre-release Deps](https://github.com/rust-lang/rfcs/pull/3263)）。
或者，[future-possibilities] 中的 `cargo update -p foo --allow-prerelease` 將是一種明確的更新方式。

### 使用覆蓋

可以改用 `[patch]` 的 Cargo 覆蓋功能。
這提供了與預發布版本類似的體驗，但它要求函式庫的程式碼以某種方式在登錄外部進行托管，通常透過 git。
這在 CI 環境中可能會造成問題，因為任務可能有權限從私有登錄獲取，但無法從私有 git 儲存庫獲取。
解決無法從登錄獲取預發布版本的問題通常會浪費大量時間。

### 擴充 `[patch]`

可以在 `[patch]` 的基礎上進行建構，以[允許其使用登錄中已發布的 crate](https://github.com/rust-lang/cargo/issues/9227)。
這可以與[版本覆蓋](https://github.com/rust-lang/cargo/issues/5640)結合，假裝預發布 crate 是穩定版本。

我對此方法的顧慮在於，它沒有引入相容預發布版本的概念。
這將允許任何版本偽裝成另一個版本。
若沒有相容預發布版本的概念，就不會有在函式庫 crate 中表達預發布版本要求的路徑。
這在 [future-possibilities] 中有進一步探討。

### 使用 `--precise` 時修改 `Cargo.toml` 而非 `Cargo.lock`

這項[已接受的提案](https://github.com/rust-lang/cargo/issues/12425)允許 cargo 在版本不相容時更新專案的 `Cargo.toml`。

此處的問題在於 cargo 無法將預發布版本與穩定版本統一。
若被更新的 crate 被廣泛使用，這很可能導致解析器錯誤。
這使得此替代方案不適合我們的[動機][motivation]。

[已接受的提案](https://github.com/rust-lang/cargo/issues/12425)受本 RFC 影響，
即當預發布版本在 `Cargo.lock` 中可被視為相容升級時，它將不會更新 `Cargo.toml`。

### `Cargo.toml` 中的預發布版本

另一個替代方案是，即使另一個相依套件指定了穩定版本，也在 `Cargo.toml` 中解析預發布版本。
這在 [future-possibilities] 中有進一步探討。
這將需要對解析器進行重大變更，因為最新相容版本將取決於相依樹其他部分所要求的版本。
本 RFC 可能是朝向這個方向的一個墊腳石，因為它奠定了預發布版本相容性規則的基礎，但我認為詳述這樣的變更超出了本 RFC 的範疇。

## 先前技藝
[prior-art]: #prior-art

[RFC: Precise Pre-release Deps](https://github.com/rust-lang/rfcs/pull/3263) 旨在解決一個類似但不同的問題，即 `cargo update` 選擇將預發布版本升級到新的預發布版本（當新版本發布時）。

在實作上，這與已撤回套件的處理方式非常相似：
- 在正常情況下不被選取
- 一旦進入鎖定檔，就會受到尊重並保留在鎖定檔中

唯一的區別在於 `--precise` 不允許覆蓋「忽略撤回」的行為
（儘管[有些人希望如此](https://github.com/rust-lang/cargo/issues/4225)）。

關於 `--precise` 強制採用某版本，我們在[一個已批准但未實作的提案](https://github.com/rust-lang/cargo/issues/12425)中有先例，
該提案讓 `cargo update --precise` 透過修改 `Cargo.toml` 來強制採用不相容版本。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

## 帶有預發布上界的版本範圍

[如前所述](#reference-level-explanation)，本 RFC 提議語意版本語意改變以涵蓋預發布版本。

```
^1.2.3 -> >=1.2.3, <2.0.0-0
```

隱式加入 `-0` 會排除 `2.0.0-<prerelease>` 版本。
當使用者明確指定多版本要求範圍時，也會進行此轉換。

```
>=1.2.3, <2.0.0 -> >=1.2.3, <2.0.0-0
```

這為 `>=0.14-0, <0.14.0` 留下了一個邊角案例。
使用者直覺上可能預期此範圍會匹配所有 `0.14` 預發布版本，但由於第二個版本要求上的隱式 `-0`，此範圍將不匹配任何版本。
有兩種方式可以解決此問題。

- 僅在下界沒有預發布版本時，才對上界加入隱式 `-0`。
- 接受此意外行為的存在。

無論如何，為此情況引入專用警告可能是可取的。

## 未來可能性
[future-possibilities]: #future-possibilities

### 預發布相依套件「允許」各處使用預發布版本

如果 cargo 能夠將預發布版本要求與穩定版本統一，那將會很好。

以下列相依樹為例。

```
example
├── a ^0.1.0
│   └── b =0.1.1-pre.0
└── b ^0.1.0
```

由於 crate 會忽略其相依套件的鎖定檔，`a` 無法向 `example` 表明它需要 `b = 0.1.1-pre.0` 的特性，而不破壞 `example` 對 `b` 的直接相依。
為了實現這一點，我們可以在 `Cargo.toml` 中使用相同的相容預發布版本概念，而不僅僅是 `Cargo.lock`。
這將要求預發布版本以 `=` 指定，並允許在相依樹的任何位置要求預發布版本，而不會導致解析器拋出錯誤。

### `--allow-prerelease`

我們可以支援 `cargo update --package foo --allow-prerelease`，而非使用 `--precise` 手動選取版本。

若我們讓此旗標在不搭配 `--package` 的情況下也能運作，還可以將其擴充至 `cargo generate-lockfile`。
