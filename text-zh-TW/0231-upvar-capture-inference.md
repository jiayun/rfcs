> 本文為 [RFC 0231](https://rust-lang.github.io/rfcs/0231-upvar-capture-inference.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-09-09
- RFC PR：[rust-lang/rfcs#231](https://github.com/rust-lang/rfcs/pull/231)
- Rust Issue：[rust-lang/rust#16640](https://github.com/rust-lang/rust/issues/16640)

## 摘要

`||` unboxed 閉包形式應拆分為兩種形式——`||` 用於非逃逸閉包，`move ||` 用於逃逸閉包——並移除 capture clause 與 self type 指定符。

## 動機

必須為每個 unboxed 閉包指定 `ref` 和 capture mode 是不方便的（參見 Rust PR rust-lang/rust#16610）。如果閉包的型別和 upvar 的模式能被推導出來，對程式設計師而言會更方便。這也消除了像 `|&:|` 這樣的「行噪音」語法，這些語法可以說是不雅觀的。

然而，並非所有旋鈕都能移除——程式設計師必須手動指定每個閉包是逃逸的還是非逃逸的。要理解這一點，請觀察閉包 `|| (*x).clone()` 不存在合理的預設值：如果該函式是非逃逸的，它是一個每次都回傳 `x` 副本但不將 `x` 移入其中的閉包；如果該函式是逃逸的，它是一個回傳 `x` 副本並取得 `x` 所有權的閉包。

因此，我們需要兩種形式：一種用於*非逃逸*閉包，另一種用於*逃逸*閉包。非逃逸閉包是最常見的，所以它們使用我們現有的 `||` 語法，而新的 `move ||` 語法將被引入用於逃逸閉包。

## 詳細設計

對於以 `||` 指定的 unboxed 閉包，自由變數的 capture mode 按如下方式決定：

1. 任何被閉包捕獲且被可變借用的變數，以 by-reference 方式捕獲並進行可變借用。

2. 任何型別未實作 `Copy` 且在閉包內被移動的變數，以 by-value 方式捕獲。

3. 任何其他被閉包捕獲的變數，以 by-reference 方式捕獲並進行不可變借用。

unboxed 閉包所實作的 trait 為：如果有任何變數被移出閉包，則為 `FnOnce`；否則如果有任何被閉包捕獲且被可變借用的變數，則為 `FnMut`；否則為 `Fn`。

unboxed 閉包的 `ref` 前綴被移除，因為它現在基本上是隱含的。

我們引入一個新的文法產生式 `move ||`。`move ||` 回傳的值實作 `FnOnce`、`FnMut` 或 `Fn`，如上所述；因此，例如 `move |x: int, y| x + y` 會產生一個實作 `Fn(int, int) -> int` trait（以及透過繼承實作 `FnOnce(int, int) -> int` trait）的 unboxed 閉包。被 `move ||` 閉包引用的自由變數始終以 by-value 方式捕獲。

在 trait reference 文法中，我們將 `|&:|` 語法糖改為 `Fn()`，`|&mut:|` 語法糖改為 `FnMut()`，`|:|` 語法糖改為 `FnOnce()`。因此，先前寫作 `fn foo<F:|&mut: int, int| -> int>()` 的形式將變為 `fn foo<F:FnMut(int, int) -> int>()`。

重要的是要注意，trait reference 語法和閉包建構語法是刻意區分的。這是因為 `||` 形式或 `move ||` 形式都可以建構 `FnOnce`、`FnMut` 或 `Fn` 閉包。

## 缺點

1. 擁有兩種閉包語法可能被視為不理想。

2. `move` 成為關鍵字。

## 替代方案

1. 維持現狀：`|:|`/`|&mut:`/`|&:|` 是建立 unboxed 閉包的唯一方式，且必須使用 `ref` 來取得 by-reference upvar。

2. 使用 `move ||` 以外的語法來建立逃逸閉包。

3. 僅保留 `|:|`/`|&mut:`/`|&:|` 語法用於 trait reference 語法糖。

4. 使用 `fn()` 語法作為 trait reference 語法糖。

## 未解決的問題

在進行推導時可能會出現未預見的複雜情況。
