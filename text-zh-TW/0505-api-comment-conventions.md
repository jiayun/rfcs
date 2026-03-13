> 本文為 [RFC 0505](https://rust-lang.github.io/rfcs/0505-api-comment-conventions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-12-08
- RFC PR: [rust-lang/rfcs#505](https://github.com/rust-lang/rfcs/pull/505)
- Rust Issue: N/A

## 注意事項

本 RFC 已由 [RFC 1574] 修訂，其中包含[慣例的整合版本][combined]。

[RFC 1574]: https://github.com/rust-lang/rfcs/blob/master/text/1574-more-api-documentation-conventions.md
[combined]: https://github.com/rust-lang/rfcs/blob/master/text/1574-more-api-documentation-conventions.md#appendix-a-full-conventions-text

## 摘要

本 RFC 是一份慣例規範，提供為 Rust 專案（包括 Rust 語言本身）撰寫 API 文件的指導方針。

## 動機

文件是任何專案中極為重要的一部分。確保我們的文件具有一致性是非常重要的。

在大多數情況下，本 RFC 所提出的準則已在現今實踐中被遵循，但本文嘗試進一步說明其動機並加以釐清。

## 詳細設計

以下是若干個別的準則。這些準則大多適用於任何 Rust 專案，但部分準則專門針對 `rustc` 本身及標準函式庫的文件撰寫。這些特殊情況在正文中會特別標注說明。

### 使用行內注解

避免使用區塊注解，改用行內注解：

```rust
// Wait for the main task to return, and set the process error code
// appropriately.
```

而非：

```rust
/*
 * Wait for the main task to return, and set the process error code
 * appropriately.
 */
```

僅使用內部文件注解 `//!` 來撰寫 crate 和模組層級的文件，其他情況不使用。在使用 `mod` 區塊時，優先在區塊外部使用 `///`：

```rust
/// This module contains tests
mod tests {
    // ...
}
```

而非

```rust
mod tests {
    //! This module contains tests

    // ...
}
```

### 格式規範

任何文件注解的第一行應為單行簡短句子，提供程式碼的摘要說明。此行在 Rustdoc 的輸出中全程作為摘要描述使用，因此保持簡短是個好主意。

所有文件注解，包括摘要行，都應正確標點。優先使用完整句子而非片段句。

摘要行應以第三人稱單數現在直說式撰寫。基本上，這意味著寫「Returns」而非「Return」。

### 使用 Markdown

在文件注解中，使用 Markdown 來格式化你的文件內容。

使用頂層標題 `#` 來標示注解中的各個章節。常見的標題包括：

* Examples（範例）
* Panics（恐慌）
* Failure（失敗）

即使只包含一個範例，也請使用複數形式：「Examples」而非「Example」。這樣對未來的工具處理較為方便。

使用反引號（`` ` ``）來標示句子中的程式碼片段。

使用三個反引號（` ``` `）來撰寫較長的範例，如下所示：

    This code does something cool.

    ```rust
    let x = foo();
    x.bar();
    ```

在適當的情況下，善用 Rustdoc 的修飾符。為三個反引號的程式碼區塊標注適當的格式指令。雖然在 Rustdoc 中預設為 Rust，但請明確標注，以便在 GitHub 等不使用 Rustdoc 的場所也能正確顯示語法高亮。

    ```rust
    println!("Hello, world!");
    ```

    ```ruby
    puts "Hello"
    ```

Rustdoc 能夠測試所有嵌入在文件中的 Rust 範例，因此務必標記非 Rust 的程式碼，以免你的測試失敗。

參考資料和引用應使用「參考式」連結。優先使用

```
[Rust website][1]

[1]: http://www.rust-lang.org
```

而非

```
[Rust website](http://www.rust-lang.org)
```

### 英文語言規範

本節適用於 `rustc` 和標準函式庫。

所有文件以美式英文為標準，包括拼字、文法和標點符號慣例。語言會隨時間演變，因此這並不意味著每個文法問題都有唯一的正確答案，但通常存在某種形式的正式共識。

## 缺點

無。

## 替代方案

不制定文件準則。

## 未解決的問題

無。
