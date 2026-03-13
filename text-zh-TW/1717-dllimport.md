> 本文為 [RFC 1717](https://rust-lang.github.io/rfcs/1717-dllimport.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: dllimport
- Start Date: 2016-08-13
- RFC PR: [rust-lang/rfcs#1717](https://github.com/rust-lang/rfcs/pull/1717)
- Rust Issue: [rust-lang/rust#37403](https://github.com/rust-lang/rust/issues/37403)

## 摘要
[summary]: #summary

讓編譯器了解裝飾 `extern` 區塊的函式庫名稱與區塊內定義之符號之間的關聯。新增屬性與命令列開關以利用此關聯。

## 動機
[motivation]: #motivation

大多數情況下，連結指令只需要告知連結器哪些原生函式庫需要被連結進程式中。然而在某些平台上，編譯器需要更詳細地了解從何處連結了哪些內容，以確保符號能正確連線。

在 Windows 上，當符號從動態函式庫匯入時，存取該符號的程式碼產生方式必須與從靜態函式庫匯入的符號不同。

目前編譯器並不了解函式庫與從中匯入之符號之間的關聯，因此無法根據函式庫種類來改變程式碼產生方式。

## 詳細設計
[design]: #detailed-design

### 函式庫 <-> 符號關聯

編譯器應假設 extern 區塊內定義的符號，是從裝飾該區塊之 `#[link]` 屬性所提及的函式庫中匯入的。

### 程式碼產生的變更

在 Windows 以外的平台上，上述關聯不會產生任何效果。然而在 Windows 上，`#[link(..., kind="dylib")` 將被視為連結到 dll，而 `#[link(..., kind="static")` 則表示靜態連結。在前者的情況下，所有與該函式庫關聯的符號都將被標記為 LLVM [dllimport][1] 儲存類別。

[1]: http://llvm.org/docs/LangRef.html#dll-storage-classes

### 函式庫名稱與種類的變化

許多原生函式庫是透過命令列的 `-l` 旗標來連結，這些旗標是透過 Cargo 建置腳本傳入的，而非直接寫在原始碼中。簡單回顧一下，原生函式庫的名稱可能會因平台或發行版而不同，或者在某些情況下動態連結、某些情況下靜態連結，這也是為何要利用建置腳本來做這些動態決策。為了支援這種動態性，提出以下修改：

- 將 `-l` 旗標的語法擴充為 `-l [KIND=]lib[:NEWNAME]`。`NEWNAME` 部分可用於覆寫原始碼中指定的函式庫名稱。
- 為 `KIND` 部分新增新含義：若原始碼中已指定 "lib"，此旗標將以 KIND 覆寫其種類。請注意，此覆寫僅適用於當前 crate 中定義的函式庫。

範例：

```rust
// mylib.rs
#[link(name="foo", kind="dylib")]
extern {
    // dllimport applied
}

#[link(name="bar", kind="static")]
extern {
    // dllimport not applied
}

#[link(name="baz")]
extern {
    // kind defaults to "dylib", dllimport applied
}
```

```sh
rustc mylib.rs -l static=foo # change foo's kind to "static", dllimport will not be applied
rustc mylib.rs -l foo:newfoo # link newfoo instead of foo, keeping foo's kind as "dylib"
rustc mylib.rs -l dylib=bar # change bar's kind to "dylib", dllimport will be applied
```

### 非捆綁靜態函式庫（選用）

有人指出，有時可能希望連結到靜態系統函式庫（即連結器始終可用的函式庫），而無需將其捆綁進 .lib 和 .rlib 中。針對此使用情境，我們將引入另一種函式庫「種類」——`"static-nobundle"`。此類函式庫的處理方式與 `"static"` 相同，但不會被捆綁進目標 .lib/.rlib 中。

## 缺點
[drawbacks]: #drawbacks

為了讓函式庫在 MSVC 上穩健運作，必須加上正確的 `#[link]` 標註。由於編譯器強烈傾向靜態連結，大多數情況在 MSVC 上會「直接運作」，但任何從動態函式庫匯入或匯出為 Rust 動態函式庫的符號都需要適當標記，以確保在所有情況下都能正常運作。更糟糕的是，`extern` 區塊上的 `#[link]` 標註在其他任何平台上都不是必需的，這意味著開發者很常會不小心省略這些屬性。

## 替代方案
[alternatives]: #alternatives

- 與其增強 `#[link]`，可以新增 `#[linked_from = "foo"]` 標註。然而此方案的缺點是，無法輕鬆處理名稱在各平台間無法預測的原生函式庫。此外，它還會向編譯器新增一個先前不存在的額外屬性。

- 在 extern 區塊（或個別符號，或兩者）上支援 `#[dllimport]`。然而此方案有以下缺點：
  - 此屬性會重複 `#[link(kind="...")]` 已提供的資訊。
  - 並非總是能知道是否需要 `#[dllimport]`。原生函式庫是否動態或靜態連結並非總是已知（例如，這是由建置腳本決定的），因此 `dllimport` 需要由 `cfg_attr` 來保護。

- 在連結原生函式庫時，編譯器可以嘗試在檔案系統上定位每個函式庫，並探查其內容以了解哪些符號名稱從該原生函式庫匯出。然後可以將此清單與程式中本地宣告的所有符號進行交叉比對，以了解哪些符號來自 dylib，哪些是靜態連結的。此方案的一些缺點可能包括：

    - 不清楚這是否是一個高效能的操作，以及是否會在編譯期間造成不必要的執行時額外負擔。

    - 在 Windows 上，連結到 DLL 需要連結到其「匯入函式庫」，因此可能難以確定符號是否真的來自 DLL。

    - 在系統上定位函式庫可能很困難，因為系統連結器通常內建了編譯器不知道的搜尋路徑。

- 如前所述，「種類」覆寫只能影響當前 crate 的程式碼產生。為此目的而重載 `-l` 旗標可能會令開發者感到困惑。新的 codegen 旗標可能更適合，例如 `-C libkind=KIND=LIB`。

## 未解決問題
[unresolved]: #unresolved-questions

- 我們是否應允許透過 `-l lib:`（即「重新命名為空」）從連結中刪除原始碼中指定的函式庫？
