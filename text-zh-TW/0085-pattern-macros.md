> 本文為 [RFC 0085](https://rust-lang.github.io/rfcs/0085-pattern-macros.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-05-21
- RFC PR：[rust-lang/rfcs#85](https://github.com/rust-lang/rfcs/pull/85)
- Rust Issue：[rust-lang/rust#14473](https://github.com/rust-lang/rust/issues/14473)

## 摘要

允許在 pattern 中展開 macro，例如：

~~~ .rs
match x {
    my_macro!() => 1,
    _ => 2,
}
~~~

## 動機

這與允許在 expression 等位置使用 macro 是一致的。這也是一個已存在一年的[開放 issue](https://github.com/mozilla/rust/issues/6830)。

我已經[實作](https://github.com/mozilla/rust/pull/14298)了這個功能，並且正在我撰寫的 [HTML parser](https://github.com/kmcallister/html5) 中[使用它](https://github.com/kmcallister/html5/blob/937684f107090741c8e87135efc6e5476489857b/src/tree_builder/mod.rs#L111-L117)來[精簡](https://github.com/kmcallister/html5/blob/937684f107090741c8e87135efc6e5476489857b/src/tree_builder/mod.rs#L261-L269)一些普遍存在的 pattern。這使得程式碼更簡潔，也更容易與規格書進行交叉參照。

## 缺點／替代方案

在這個位置的 macro 呼叫：

~~~ .rs
match x {
    my_macro!()
~~~

可能展開為以下三種不同的語法元素之一：

* 一個 pattern，例如 `Foo(x)`
* `match` arm 的左側，例如 `Foo(x) | Bar(x) if x > 5`
* 一整個 `match` arm，例如 `Foo(x) | Bar(x) if x > 5 => 1`

本 RFC 僅提議第一種，但其他種類在某些情況下會更有用。同時支援上述多種形式將會顯著增加複雜度。

另一個替代方案是對整個 `match` expression 使用 macro，例如：

~~~ .rs
my_match!(x {
    my_new_syntax => 1,
    _ => 2,
})
~~~

這不需要任何語言變更，但需要撰寫一個複雜的 procedural macro。（我持續嘗試使用 MBE macro 來做類似的事情，但都失敗了。）或許我可以透過一個用於撰寫類 `match` macro 的函式庫，或更好地利用 `libsyntax` 中現有的 parser 來減輕一些痛苦。

`my_match!` 的方式在組合性方面也不太好。

另一個小缺點：`rustdoc` [無法記錄](https://github.com/kmcallister/rust/blob/af65e3e9824087a472de3fea3c7cb1efcec4550b/src/librustdoc/clean.rs#L1287-L1291)由 pattern macro 產生的函式參數名稱。

## 未解決的問題

據我所知，沒有。
