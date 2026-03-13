> 本文為 [RFC 0155](https://rust-lang.github.io/rfcs/0155-anonymous-impl-only-in-same-module.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-07-04
- RFC PR #: [rust-lang/rfcs#155](https://github.com/rust-lang/rfcs/pull/155)
- Rust Issue #: [rust-lang/rust#17059](https://github.com/rust-lang/rust/issues/17059)

## 概要

要求「匿名特徵實作」（即 `impl MyStruct`）只能出現在定義 `MyStruct` 的同一模組中。

## 動機

在說明此動機之前，我需要提供一些背景資訊，說明匿名特徵實作是如何被實作的，以及我們在目前行為下所看到的各種錯誤。結論是，我們實際上已經只在定義 `MyStruct` 的同一模組中支援 `impl MyStruct`，而將此作為規則將僅僅提供更清晰的錯誤訊息。

- 編譯器首先在解析階段看到 `impl MyStruct`，具體是在 `Resolver::build_reduced_graph()` 中，由 `src/librustc/middle/resolve.rs` 中的 `Resolver::resolve()` 呼叫。這在任何型別檢查（或型別解析）完成之前，因此編譯器暫時信任 `MyStruct` 是一個合法的型別。
- 如果 `MyStruct` 是一個具有超過一個片段的路徑，例如 `mymod::MyStruct`，它會被靜默忽略（這在程式碼撰寫時為什麼沒有被標記出來？？），這實際上導致此類 `impl` 中的靜態方法被丟棄。這裡有個好消息是，沒有任何東西被加入到目前模組命名空間中，所以在下一個項目中展示的遮蔽錯誤在這裡不適用。（要在程式碼中找到這個錯誤，請在 `resolve.rs` 中找到 `FIXME (#3785)` 注釋之後立即出現的 `match`。）這導致以下情況：
````
mod break1 {
    pub struct MyGuy;

    impl MyGuy {
        pub fn do1() { println!("do 1"); }
    }
}

impl break1::MyGuy {
    fn do2() { println!("do 2"); }
}

fn main() {
    break1::MyGuy::do1();
    break1::MyGuy::do2();
}
````
````
<anon>:15:5: 15:23 error: unresolved name `break1::MyGuy::do2`.
<anon>:15     break1::MyGuy::do2();
````
  如 @huonw 在 https://github.com/rust-lang/rust/issues/15060 中所注意到的。
- 如果不存在的話，編譯器會在目前模組中建立一個 `MyStruct` 子模組，其 `kind` 為 `ImplModuleKind`。靜態方法被放入此模組中。如果已存在這樣的模組，方法會被附加到其中，以支援同一模組中的多個 `impl MyStruct` 區塊。如果存在的模組不是 `ImplModuleKind`，編譯器會發出重複模組定義錯誤。
- 注意此時，如果有一個 `use MyStruct`，編譯器將表現得好像不知道這件事。這是因為匯入尚未解析（它們在緊隨 `Resolver::build_reduced_graph()` 呼叫之後的 `Resolver::resolve_imports()` 中解析）。在最終解析步驟中，`MyStruct` 將在目前模組的命名空間中搜尋，僅將匯入作為備選（且僅在某些上下文中），因此 `use MyStruct` 被有效地遮蔽。如果被匯入的檔案中有一個 `impl MyStruct`，使用者期望新的 `impl MyStruct` 會附加到那個，就像他們在原始檔案中一樣。這導致了原始錯誤報告 https://github.com/rust-lang/rust/issues/15060 。
- 事實上，即使沒有使用匯入中的任何方法，名稱 `MyStruct` 也不會與型別關聯，因此：
````
trait T {}
impl<U: T> Vec<U> {
    fn from_slice<'a>(x: &'a [uint]) -> Vec<uint> {
        fail!()
    }
}
fn main() { let r = Vec::from_slice(&[1u]); }
````
````
error: found module name used as a type: impl Vec<U>::Vec<U> (id=5)
impl<U: T> Vec<U>
````
  這是 @Ryman 在 https://github.com/rust-lang/rust/issues/15060 中注意到的。原因是在 `Resolver::resolve_crate()` 中（`Resolver::resolve()` 的最終步驟），匿名 `impl` 的型別由 `NameBindings::def_for_namespace(TypeNS)` 確定。此函式在命名空間 `TypeNS`（<i>不受</i>匯入影響）中搜尋型別；若失敗則嘗試找模組；若仍失敗則回傳 `None`。結果是當型別檢查執行時，它看到的是 `impl [模組名稱]` 而非 `impl [型別名稱]`。

此 RFC 的主要動機是清除這些錯誤，這些錯誤對語言使用者來說毫無意義（也讓我困惑了相當長的時間）。

次要動機是強制程式碼佈局的一致性；匿名特徵實作的使用方式類似於其他語言中類別方法的使用方式，而結構體的資料和方法應該定義在鄰近的地方。

## 詳細設計

我提議對語言進行三項變更：

- 不允許對多識別符路徑進行 `impl`，例如 `impl mymod::MyStruct`。由於這目前會令使用者感到意外——對靜態方法完全沒有效果——對此的支援已經損壞。
- `impl MyStruct` 必須出現在定義 `MyStruct` 的同一模組中。這是為了防止上述跨模組 `impl` 的問題。遷移路徑是讓使用者在原始碼檔案之間移動程式碼。

## 缺點

遠離定義處的 `impl` 中的靜態方法從未正常運作，而非靜態方法可以使用非匿名特徵來實作。因此，表達能力沒有損失。然而，在原本沒有特徵的地方使用特徵可能很笨拙，因為它可能沒有合適的名稱，而且必須由該特徵方法的所有使用者明確匯入。

例如，在標準函式庫的 `src/libstd/io/fs.rs` 中，我們看到 `impl path::Path` 程式碼，用來將（非靜態的）檔案系統相關方法附加到 `Path` 型別。這將必須透過一個 `FsPath` 特徵來完成，該特徵在 `Path` 上實作並與 `Path` 一起匯出到前置匯入（prelude）中。

值得注意的是，這是此 RFC 與標準函式庫或編譯器中目前使用方式衝突的唯一情況。

## 替代方案

- 保持現狀並直接修復這些錯誤。這非常困難。要正確地做到這一點，我們需要對解析器進行大規模重構。

## 未解決的問題

無。
