> 本文為 [RFC 2539](https://rust-lang.github.io/rfcs/2539-cfg_attr-multiple-attrs.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cfg_attr_multi`
- Start Date: 2018-09-10
- RFC PR: [rust-lang/rfcs#2539](https://github.com/rust-lang/rfcs/pull/2539)
- Rust Issue: [rust-lang/rust#54881](https://github.com/rust-lang/rust/issues/54881)

## 摘要
[summary]: #summary

修改 `cfg_attr`，使其在組態謂詞之後允許多個屬性，而非只允許一個。當組態謂詞為真時，將該屬性展開為所有後續屬性。

## 動機
[motivation]: #motivation

簡而言之，是為了人體工學性與表達意圖。當你今天需要將多個屬性放在同一個謂詞條件下時，必須重複整個謂詞。而當你閱讀這樣的程式碼時，還必須逐一核對每個謂詞是否一致。允許多個屬性可以消除這種重複，並明確表達作者希望這些屬性都受到同一個謂詞控制的意圖。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

`cfg_attr` 屬性接受一個組態謂詞，以及一個在謂詞為真時生效的屬性清單。

以多個屬性為例，假設我們希望同時套用兩個屬性巨集（`sparkles` 和 `crackles`），但只在 `feature = "magic"` 啟用時才套用。我們可以這樣寫：

```rust,ignore
#[cfg_attr(feature = "magic", sparkles, crackles)]
fn bewitched() {}
```

當功能旗標啟用時，它會展開為：

```rust,ignore
#[sparkles]
#[crackles]
fn bewitche() {}
```

屬性清單可以是空的，但若原始碼中出現空清單，會發出警告。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

以下章節取代了條件編譯章節中關於 `cfg_attr` 屬性的內容。此說明涵蓋了現有與新的行為，主要是因為目前的參考資料需要改進。

### `cfg_attr` 屬性

`cfg_attr` 屬性根據組態謂詞有條件地包含屬性。

其語法為 `cfg_attr` 後接 `(`、一個以逗號分隔的 metaitem 序列，再加上 `)`。該 metaitem 序列包含一個或多個 metaitem。第一個是條件謂詞，其餘的則是同時也是屬性的 metaitem。屬性後允許加上尾隨逗號。以下列舉皆為合法寫法：

* `cfg_attr(predicate, attr)`
* `cfg_attr(predicate, attr_1, attr_2)`
* `cfg_attr(predicate, attr,)`
* `cfg_attr(predicate, attr_1, attr_2,)`
* `cfg_attr(predicate,)`

> 注意：`cfg_attr(predicate)` 是不允許的。那個逗號在語義上與屬性後的逗號有所不同，因此我們要求必須加上它。

當組態謂詞為真時，此屬性會為每個屬性 metaitem 展開成對應的屬性。例如，以下模組會根據目標平台從 `linux.rs` 或 `windows.rs` 中尋找：

```rust,ignore
#[cfg_attr(linux, path = "linux.rs")]
#[cfg_attr(windows, path = "windows.rs")]
mod os;
```

以多個屬性為例，假設我們希望同時套用兩個屬性巨集，但只在 `feature = "magic"` 啟用時才套用。我們可以這樣寫：

```rust,ignore
#[cfg_attr(feature = "magic", sparkles, crackles)]
fn bewitched() {}
```

當功能旗標啟用時，該屬性展開為：

```rust,ignore
#[sparkles]
#[crackles]
fn bewitche() {}
```

注意：`cfg_attr` 可以展開為另一個 `cfg_attr`。例如，
`#[cfg_attr(linux, cfg_attr(feature = "multithreaded", some_other_attribute))`
是合法的。此範例等同於
`#[cfg_attr(all(linux, feaure ="multithreaded"), some_other_attribute)]`。

### 零屬性時的警告

此 RFC 允許 `#[cfg_attr(predicate,)]`，這是為了讓巨集可以產生此形式。若原始碼中出現此形式，會發出 `unused_attributes` 警告。

### 屬性語法的機會成本

這將是屬性第一次被允許出現在以逗號分隔的清單中。因此，這增加了一個限制：屬性不能包含未被括號包圍的逗號。

目前，屬性可以是以下形式：

* `name`
* ``name(`TokenStream`)``
* ``name = `TokenTree` ``

其中 `TokenStream` 是一個 token 序列，唯一的限制是括號必須匹配；`TokenTree` 則是單一識別字、字面值、標點符號，或是一個有括號的 `TokenStream`。

接受此 RFC 後，以下形式將永遠無法被解析為屬性：

* `name, option`
* `name = some, options`

可以說，我們可以允許 `(name, option)`，但我們不應該這樣做。

若我們日後希望在單一 `#[]` 容器中放置多個屬性（此需求已有人提出，但本 RFC 不處理此問題），這個限制同樣有其用處。

## 缺點
[drawbacks]: #drawbacks

這是另一件需要學習的事，儘管如此，不過是學習該屬性接受 1 個以上而非恰好 1 個屬性。

這限制了未來屬性語法的可能性。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

我們可以要求多個屬性必須包含在括號內，使頂層始終只有兩個引數。例如，`#[cfg_attr(predicate, [attr, attr])]`。雖然這可能提高清晰度，但大多數情況下只會增加雜訊。在多行情況下，將謂詞放在第一行、各屬性縮排的寫法已經相當清楚了。

不進行此更改的預設替代方案也是可行的，只是意味著有條件地包含屬性會比原本略為不便。

我們也可以修改屬性容器語法以允許多個屬性，然後規定 `cfg_attr` 使用不含 `#[]` 部分的屬性容器語法。雖然這可能是一個理想的最終狀態，但這是一個更大膽的改動，有更多缺點。我們可能有充分的理由讓 `cfg_attr` 接受多個屬性，但不接受屬性容器。因此，我傾向先採取保守的方式進行修改。

此 RFC 的原始草案只允許一個或多個屬性，不允許尾隨逗號。由於尾隨逗號有助於巨集使用，且與語言其他部分的慣例一致，現在已允許這種寫法。

## 先前技藝
[prior-art]: #prior-art

我想不到任何具體的先前技藝，但將某個東西從只接受一個改為接受一個或多個，是相當常見的做法。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無。
