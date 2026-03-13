> 本文為 [RFC 1102](https://rust-lang.github.io/rfcs/1102-rename-connect-to-join.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `rename_connect_to_join`
- Start Date: 2015-05-02
- RFC PR: [rust-lang/rfcs#1102](https://github.com/rust-lang/rfcs/pull/1102)
- Rust Issue: [rust-lang/rust#26900](https://github.com/rust-lang/rust/issues/26900)

## 摘要

將 `SliceConcatExt` 中的 `.connect()` 重新命名為 `.join()`。

## 動機

Rust 在 `SliceConcatExt` 中有一個名為 `.connect()` 的字串串接方法。然而，這與其他語言的慣例並不一致。如下所示，大多數語言都使用 `.join()` 來達到相同目的。

這可能是因為在早期的 Rust 中，`join` 是用來合併 task 的關鍵字。不過，`join` 已於 2011 年透過 commit rust-lang/rust@d1857d3 從關鍵字中移除。雖然 `.connect()` 在技術上並無問題，但這個名稱對於主流語言的使用者來說可能無法直觀聯想到。Reddit 上曾有[一則討論]涉及此問題。

[一則討論]: http://www.reddit.com/r/rust/comments/336rj3/whats_the_best_way_to_join_strings_with_a_space/

使用 `join` 這個名稱的語言有：

- Python：[str.join](https://docs.python.org/3/library/stdtypes.html#str.join)
- Ruby：[Array.join](http://ruby-doc.org/core-2.2.0/Array.html#method-i-join)
- JavaScript：[Array.prototype.join](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/Array/join)
- Go：[strings.Join](https://golang.org/pkg/strings/#Join)
- C#：[String.Join](https://msdn.microsoft.com/en-us/library/dd783876%28v=vs.110%29.aspx?f=255&MSPPError=-2147217396)
- Java：[String.join](http://docs.oracle.com/javase/8/docs/api/java/lang/String.html#join-java.lang.CharSequence-java.lang.Iterable-)
- Perl：[join](http://perldoc.perl.org/functions/join.html)

未使用 `join` 的語言如下。有趣的是，它們都偏向函數式風格。

- Haskell：[intercalate](http://hackage.haskell.org/package/text-1.2.0.4/docs/Data-Text.html#v:intercalate)
- OCaml：[String.concat](http://caml.inria.fr/pub/docs/manual-ocaml/libref/String.html#VALconcat)
- F#：[String.concat](https://msdn.microsoft.com/en-us/library/ee353761.aspx)

值得注意的是，Rust 在 `SliceConcatExt` 中也有 `.concat()`，它是 `.connect()` 的特化版本，以空字串作為分隔符。

另一個理由是，「join」這個詞在標準函式庫中已有類似的用法。`std::path::Path::join` 和 `std::env::join_paths` 都用於合併路徑。

## 詳細設計

雖然 `SliceConcatExt` trait 本身是不穩定的，但 `.connect()` 方法本身已被標記為穩定。因此我們需要：

1. 棄用 `.connect()` 方法。
2. 新增 `.join()` 方法。

或者，若要實現[不穩定性保證]，由於仍在 1.0 之前，我們可以直接移除舊方法。不過，作者認為這可能需要更廣泛的共識。

[不穩定性保證]: https://github.com/rust-lang/rust/issues/24928

## 缺點

在一個剛誕生的語言中存在棄用的方法並不理想。

如果移除 `.connect()` 方法，語言會變得更整潔，但同時也會破壞穩定性保證。

## 替代方案

維持現狀。改善文件的可搜尋性將有助於新手找到合適的方法。

## 未解決的問題

是否還有更聰明的方法命名？例如 `.homura()` 或 `.madoka()` 如何？
