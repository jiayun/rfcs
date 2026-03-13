> 本文為 [RFC 1574](https://rust-lang.github.io/rfcs/1574-more-api-documentation-conventions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: More API Documentation Conventions
- Start Date: 2016-03-31
- RFC PR: [rust-lang/rfcs#1574](https://github.com/rust-lang/rfcs/pull/1574)
- Rust Issue: N/A

## 摘要
[summary]: #summary

[RFC 505] 引入了關於 Rust 專案文件撰寫的若干慣例。本 RFC 在其基礎上進行補充，並在下方提供了舊版 RFC 結合本次修改的完整文字。

[RFC 505]: https://github.com/rust-lang/rfcs/blob/master/text/0505-api-comment-conventions.md

## 動機
[motivation]: #motivation

文件是任何專案極為重要的組成部分。保持文件的一致性至關重要。

本 RFC 大多提出的是目前已遵循的準則，但也嘗試對其加以說明與釐清。

## 詳細設計
[design]: #detailed-design

### 英文
[english]: #english

本節適用於 `rustc` 和標準函式庫。

### 使用 Markdown
[using-markdown]: #using-markdown

常用標題的更新清單如下：

* Examples（範例）
* Panics（恐慌）
* Errors（錯誤）
* Safety（安全性）
* Aborts（中止）
* Undefined Behavior（未定義行為）

RFC 505 建議始終使用 `rust` 格式指令：

    ```rust
    println!("Hello, world!");
    ```

    ```ruby
    puts "Hello"
    ```

但在 API 文件中，可以自由依賴預設為 `rust` 的行為：

    /// For example:
    ///
    /// ```
    /// let x = 5;
    /// ```

其他地方無論如何都不知道如何對其進行語法高亮，因此不必特別明確指定。

RFC 505 建議參考資料與引用應採用「參考連結」樣式。這仍是推薦做法，但建議省略第二個 `[]`：

```
[Rust website]

[Rust website]: http://www.rust-lang.org
```

優於

```
[Rust website][website]

[website]: http://www.rust-lang.org
```

不過，若連結文字很長，使用後者形式也是可以接受的。

### API 文件中的範例
[examples-in-api-docs]: #examples-in-api-docs

所有內容都應該有範例。以下是撰寫範例的示範：

```
/// # Examples
///
/// ```
/// use op;
///
/// let s = "foo";
/// let answer = op::compare(s, "bar");
/// ```
///
/// Passing a closure to compare with, rather than a string:
///
/// ```
/// use op;
///
/// let s = "foo";
/// let answer = op::compare(s, |a| a.chars().is_whitespace().all());
/// ```
```

### 參照型別
[referring-to-types]: #referring-to-types

談及某個型別時，使用其完整名稱。換言之，若該型別是泛型，應寫 `Option<T>` 而非 `Option`。例外情況是型別界限。寫 `Cow<'a, B>` 而非 `Cow<'a, B> where B: 'a + ToOwned + ?Sized`。

另一種可能是以小寫搭配更通用的術語來描述。也就是說，'string' 可以指 `String` 或 `&str`，而 'an option' 可以是 'an `Option<T>`'。

### 為所有內容加上連結
[link-all-the-things]: #link-all-the-things

Markdown 的一大缺點是無法在 API 文件中自動連結型別。請使用參考連結語法自行完成，以便閱讀：

```
/// The [`String`] passed in lorum ipsum...
///
/// [`String`]: ../string/struct.String.html
```

### 模組層級文件 vs 型別層級文件
[module-level-vs-type-level-docs]: #module-level-vs-type-level-docs

模組層級文件與型別層級文件之間長期存在一種張力。例如，在今日的標準函式庫中，各種 `*Cell` 的文件在每個型別的頁面中都寫著「參閱模組層級文件以了解更多細節」。

取而代之的做法是：模組層級文件應提供模組內所有內容的高層次摘要，而每個型別應完整地自我說明。此處有少量重複是可以接受的。模組層級文件應涵蓋廣泛而不深入細節，細節留給型別文件來說明。

## 範例
[example]: #example

以下是一個遵循這些規則撰寫文件的完整 crate。我大致以我的 [ref_slice] crate 為基礎，因為它夠小，但我並不聲稱這裡的程式碼品質有多好。重點在於文件，而非程式碼。

[ref_slice]: https://crates.io/crates/ref_slice

在 lib.rs 中：

```rust
//! Turning references into slices
//!
//! This crate contains several utility functions for taking various kinds
//! of references and producing slices out of them. In this case, only full
//! slices, not ranges for sub-slices.
//!
//! # Layout
//!
//! At the top level, we have functions for working with references, `&T`.
//! There are two submodules for dealing with other types: `option`, for
//! &[`Option<T>`], and `mut`, for `&mut T`.
//!
//! [`Option<T>`]: http://doc.rust-lang.org/std/option/enum.Option.html

pub mod option;

/// Converts a reference to `T` into a slice of length 1.
///
/// This will not copy the data, only create the new slice.
///
/// # Panics
///
/// In this case, the code won't panic, but if it did, the circumstances
/// in which it would would be included here.
///
/// # Examples
///
/// ```
/// extern crate ref_slice;
/// use ref_slice::ref_slice;
///
/// let x = &5;
///
/// let slice = ref_slice(x);
///
/// assert_eq!(&[5], slice);
/// ```
///
/// A more complex example. In this case, it's the same example, because this
/// is a pretty trivial function, but use your imagination.
///
/// ```
/// extern crate ref_slice;
/// use ref_slice::ref_slice;
///
/// let x = &5;
///
/// let slice = ref_slice(x);
///
/// assert_eq!(&[5], slice);
/// ```
pub fn ref_slice<T>(s: &T) -> &[T] {
    unimplemented!()
}

/// Functions that operate on mutable references.
///
/// This submodule mirrors the parent module, but instead of dealing with `&T`,
/// they're for `&mut T`.
mod mut {
    /// Converts a reference to `&mut T` into a mutable slice of length 1.
    ///
    /// This will not copy the data, only create the new slice.
    ///
    /// # Safety
    ///
    /// In this case, the code doesn't need to be marked as unsafe, but if it
    /// did, the invariants you're expected to uphold would be documented here.
    ///
    /// # Examples
    ///
    /// ```
    /// extern crate ref_slice;
    /// use ref_slice::mut;
    ///
    /// let x = &mut 5;
    ///
    /// let slice = mut::ref_slice(x);
    ///
    /// assert_eq!(&mut [5], slice);
    /// ```
    pub fn ref_slice<T>(s: &mut T) -> &mut [T] {
        unimplemented!()
    }
}
```

在 `option.rs` 中：

```rust
//! Functions that operate on references to [`Option<T>`]s.
//!
//! This submodule mirrors the parent module, but instead of dealing with `&T`,
//! they're for `&`[`Option<T>`].
//!
//! [`Option<T>`]: http://doc.rust-lang.org/std/option/enum.Option.html

/// Converts a reference to `Option<T>` into a slice of length 0 or 1.
///
/// [`Option<T>`]: http://doc.rust-lang.org/std/option/enum.Option.html
///
/// This will not copy the data, only create the new slice.
///
/// # Examples
///
/// ```
/// extern crate ref_slice;
/// use ref_slice::option;
///
/// let x = &Some(5);
///
/// let slice = option::ref_slice(x);
///
/// assert_eq!(&[5], slice);
/// ```
///
/// `None` will result in an empty slice:
///
/// ```
/// extern crate ref_slice;
/// use ref_slice::option;
///
/// let x: &Option<i32> = &None;
///
/// let slice = option::ref_slice(x);
///
/// assert_eq!(&[], slice);
/// ```
pub fn ref_slice<T>(opt: &Option<T>) -> &[T] {
    unimplemented!()
}
```

## 缺點
[drawbacks]: #drawbacks

RFC 505 已足夠完善，而如此詳細的規範或許並不合適。

## 替代方案
[alternatives]: #alternatives

我們可以沿用前一個 RFC 更為精簡的慣例。

## 未解決的問題
[unresolved]: #unresolved-questions

無。

## 附錄 A：完整慣例文字

以下是 RFC 505 加上本 RFC 修改內容的組合，供參考使用。

### 摘要句
[summary-sentence]: #summary-sentence

在 API 文件中，第一行應為單行簡短句子，提供程式碼的摘要說明。此行會在 Rustdoc 的輸出中作為摘要描述使用，因此保持簡短是個好主意。

摘要行應以第三人稱單數現在直陳式撰寫。基本上，這意味著寫 'Returns'（回傳）而非 'Return'。

### 英文
[english]: #english

本節適用於 `rustc` 和標準函式庫。

標準函式庫的所有文件均以美式英語為標準，包含拼寫、語法和標點符號慣例。語言會隨時間演變，因此這並不意味著每個語法問題都有唯一正確答案，但通常會有某種形式的正式共識。

### 使用行內註解
[use-line-comments]: #use-line-comments

避免使用區塊註解，改用行內註解：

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

僅在撰寫 crate 和模組層級文件時使用內部文件註解 `//!`，其他情況一律不用。使用 `mod` 區塊時，建議在區塊外使用 `///`：

```rust
/// This module contains tests
mod tests {
    // ...
}
```

優於

```rust
mod tests {
    //! This module contains tests

    // ...
}
```

### 使用 Markdown
[using-markdown]: #using-markdown

在文件註解中，使用 Markdown 來格式化文件。

使用頂層標題（`#`）標示註解中的各個章節。常用標題：

* Examples（範例）
* Panics（恐慌）
* Errors（錯誤）
* Safety（安全性）
* Aborts（中止）
* Undefined Behavior（未定義行為）

範例：

```rust
/// # Examples
```

即使只有一個範例，也使用複數形式：'Examples' 而非 'Example'。這樣未來的工具處理起來更方便。

使用反引號（`` ` ``）標示句子中的程式碼片段。

使用三個反引號（` ``` `）撰寫較長的範例，如下所示：

    This code does something cool.

    ```rust
    let x = foo();

    x.bar();
    ```

在適當情況下，善用 Rustdoc 的修飾符。在三個反引號的區塊中標註適當的格式指令。

    ```rust
    println!("Hello, world!");
    ```

    ```ruby
    puts "Hello"
    ```

在 API 文件中，可以自由依賴預設為 `rust` 的行為：

    /// For example:
    ///
    /// ```
    /// let x = 5;
    /// ```

在長篇文件中，務必明確指定：

    For example:

    ```rust
    let x = 5;
    ```

這將在不預設為 `rust` 的地方（例如 GitHub）啟用語法高亮。

Rustdoc 能夠測試文件中嵌入的所有 Rust 範例，因此標記非 Rust 的內容非常重要，以免測試失敗。

參考資料與引用應採用「參考連結」樣式。建議使用

```
[Rust website]

[Rust website]: http://www.rust-lang.org
```

而非

```
[Rust website](http://www.rust-lang.org)
```

若文字很長，可以自由使用縮短形式：

```
This link [is very long and links to the Rust website][website].

[website]: http://www.rust-lang.org
```

### API 文件中的範例
[examples-in-api-docs]: #examples-in-api-docs

所有內容都應該有範例。以下是撰寫範例的示範：

```
/// # Examples
///
/// ```
/// use op;
///
/// let s = "foo";
/// let answer = op::compare(s, "bar");
/// ```
///
/// Passing a closure to compare with, rather than a string:
///
/// ```
/// use op;
///
/// let s = "foo";
/// let answer = op::compare(s, |a| a.chars().is_whitespace().all());
/// ```
```

### 參照型別
[referring-to-types]: #referring-to-types

談及某個型別時，使用其完整名稱。換言之，若該型別是泛型，應寫 `Option<T>` 而非 `Option`。例外情況是型別界限。寫 `Cow<'a, B>` 而非 `Cow<'a, B> where B: 'a + ToOwned + ?Sized`。

另一種可能是以小寫搭配更通用的術語來描述。也就是說，'string' 可以指 `String` 或 `&str`，而 'an option' 可以是 'an `Option<T>`'。

### 為所有內容加上連結
[link-all-the-things]: #link-all-the-things

Markdown 的一大缺點是無法在 API 文件中自動連結型別。請使用參考連結語法自行完成，以便閱讀：

```
/// The [`String`] passed in lorum ipsum...
///
/// [`String`]: ../string/struct.String.html
```

### 模組層級文件 vs 型別層級文件
[module-level-vs-type-level-docs]: #module-level-vs-type-level-docs

模組層級文件與型別層級文件之間長期存在一種張力。例如，在今日的標準函式庫中，各種 `*Cell` 的文件在每個型別的頁面中都寫著「參閱模組層級文件以了解更多細節」。

取而代之的做法是：模組層級文件應提供模組內所有內容的高層次摘要，而每個型別應完整地自我說明。此處有少量重複是可以接受的。模組層級文件應涵蓋廣泛而不深入細節，細節留給型別文件來說明。

## 範例
[example]: #example

以下是一個遵循這些規則撰寫文件的完整 crate。我大致以我的 [ref_slice] crate 為基礎，因為它夠小，但我並不聲稱這裡的程式碼品質有多好。重點在於文件，而非程式碼。

[ref_slice]: https://crates.io/crates/ref_slice

在 lib.rs 中：

```rust
//! Turning references into slices
//!
//! This crate contains several utility functions for taking various kinds
//! of references and producing slices out of them. In this case, only full
//! slices, not ranges for sub-slices.
//!
//! # Layout
//!
//! At the top level, we have functions for working with references, `&T`.
//! There are two submodules for dealing with other types: `option`, for
//! &[`Option<T>`], and `mut`, for `&mut T`.
//!
//! [`Option<T>`]: http://doc.rust-lang.org/std/option/enum.Option.html

pub mod option;

/// Converts a reference to `T` into a slice of length 1.
///
/// This will not copy the data, only create the new slice.
///
/// # Panics
///
/// In this case, the code won't panic, but if it did, the circumstances
/// in which it would would be included here.
///
/// # Examples
///
/// ```
/// extern crate ref_slice;
/// use ref_slice::ref_slice;
///
/// let x = &5;
///
/// let slice = ref_slice(x);
///
/// assert_eq!(&[5], slice);
/// ```
///
/// A more complex example. In this case, it's the same example, because this
/// is a pretty trivial function, but use your imagination.
///
/// ```
/// extern crate ref_slice;
/// use ref_slice::ref_slice;
///
/// let x = &5;
///
/// let slice = ref_slice(x);
///
/// assert_eq!(&[5], slice);
/// ```
pub fn ref_slice<T>(s: &T) -> &[T] {
    unimplemented!()
}

/// Functions that operate on mutable references.
///
/// This submodule mirrors the parent module, but instead of dealing with `&T`,
/// they're for `&mut T`.
mod mut {
    /// Converts a reference to `&mut T` into a mutable slice of length 1.
    ///
    /// This will not copy the data, only create the new slice.
    ///
    /// # Safety
    ///
    /// In this case, the code doesn't need to be marked as unsafe, but if it
    /// did, the invariants you're expected to uphold would be documented here.
    ///
    /// # Examples
    ///
    /// ```
    /// extern crate ref_slice;
    /// use ref_slice::mut;
    ///
    /// let x = &mut 5;
    ///
    /// let slice = mut::ref_slice(x);
    ///
    /// assert_eq!(&mut [5], slice);
    /// ```
    pub fn ref_slice<T>(s: &mut T) -> &mut [T] {
        unimplemented!()
    }
}
```

在 `option.rs` 中：

```rust
//! Functions that operate on references to [`Option<T>`]s.
//!
//! This submodule mirrors the parent module, but instead of dealing with `&T`,
//! they're for `&`[`Option<T>`].
//!
//! [`Option<T>`]: http://doc.rust-lang.org/std/option/enum.Option.html

/// Converts a reference to `Option<T>` into a slice of length 0 or 1.
///
/// [`Option<T>`]: http://doc.rust-lang.org/std/option/enum.Option.html
///
/// This will not copy the data, only create the new slice.
///
/// # Examples
///
/// ```
/// extern crate ref_slice;
/// use ref_slice::option;
///
/// let x = &Some(5);
///
/// let slice = option::ref_slice(x);
///
/// assert_eq!(&[5], slice);
/// ```
///
/// `None` will result in an empty slice:
///
/// ```
/// extern crate ref_slice;
/// use ref_slice::option;
///
/// let x: &Option<i32> = &None;
///
/// let slice = option::ref_slice(x);
///
/// assert_eq!(&[], slice);
/// ```
pub fn ref_slice<T>(opt: &Option<T>) -> &[T] {
    unimplemented!()
}
```
