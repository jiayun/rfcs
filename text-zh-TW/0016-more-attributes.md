> 本文為 [RFC 0016](https://rust-lang.github.io/rfcs/0016-more-attributes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-03-20
- RFC PR: [rust-lang/rfcs#16](https://github.com/rust-lang/rfcs/pull/16)
- Rust Issue: [rust-lang/rust#15701](https://github.com/rust-lang/rust/issues/15701)

## 摘要

允許在函式內部更多地方使用屬性（attribute），例如陳述式（statement）、區塊（block）和運算式（expression）。

## 動機

有時候我們希望對函式內部的事物加上標注，例如 lint 的 `#[allow]`、條件編譯的 `#[cfg]`，甚至是提供給外部工具使用的額外語意標注。

對於 lint 而言，目前只能在函式層級啟用 lint，這個範圍可能比實際需要的還要大，因此可能讓其他「不良」的情況意外地溜過。例如：

```rust
#[allow(uppercase_variable)]
let L = List::new(); // lowercase looks like one or capital i
```

對於條件編譯，目前的替代方案是複製整個包含函式並加上 `#[cfg]`，或是將條件程式碼拆成獨立的函式。這代表所有變數都需要明確作為參數傳入。

其他任意標注可以做到的事情包括：

```rust
#[allowed_unsafe_actions(ffi)]
#[audited="2014-04-22"]
unsafe { ... }
```

然後可以使用外部工具來檢查該 `unsafe` 區塊的不安全操作是否只限於 FFI，或是列出自上次稽核以來已修改或從未被稽核過的區塊。

最基本的實用功能是支援在區塊和 `let` 陳述式上使用屬性，因為這些結構足夠靈活，能夠實現相對精確的屬性處理。

## 詳細設計

在 `let` 陳述式、區塊和運算式上使用一般的屬性語法。

```rust
fn foo() {
    #[attr1]
    let x = 1;

    #[attr2]
    {
        // code
    }

    #[attr3]
    unsafe {
        // code
    }
    #[attr4] foo();

    let x = #[attr5] 1;

    qux(3 + #[attr6] 2);

    foo(x, #[attr7] y, z);
}
```

屬性的結合優先度高於任何運算子，也就是說 `#[attr] x op y` 永遠會被解析為 `(#[attr] x) op y`。

### `cfg`

在非陳述式的運算式上放置 `#[cfg]` 屬性肯定是錯誤的，也就是說，`attr1`--`attr4` 可能是 `#[cfg(foo)]`，但 `attr5`--`attr7` 不行，因為將程式碼縮減成 `let x = ;` 沒有任何意義。

然而，就像 C/C++ 中的 `#ifdef` 一樣，廣泛使用 `#[cfg]` 可能是一種使程式碼難以閱讀的反模式（antipattern）。本 RFC 只是增加了在特定位置放置屬性的能力，並不強制要求 `#[cfg]` 在那些位置實際生效（但若被忽略則應視為錯誤）。

### 內部屬性

內部屬性可以放置在區塊頂端（以及其他包含區塊的結構），並套用於該區塊。

```rust
{
    #![attr11]

    foo()
}

match bar {
    #![attr12]

    _ => {}
}

// are the same as

#[attr11]
{
    foo()
}

#[attr12]
match bar {
    _ => {}
}
```

### `if`

目前暫不允許在 `if` 上使用屬性，因為與 `if`/`else` 鏈的互動方式很奇特，且可以用其他方式模擬。

```rust
#[cfg(not(foo))]
if cond1 {
} else #[cfg(not(bar))] if cond2 {
} else #[cfg(not(baz))] {
}
```

這段程式碼有兩種可能的解讀方式，取決於是否將屬性視為附加到整個 `if ... else` 鏈（「外部」）或只附加到其所在的分支（「內部」）。

- `--cfg foo`：可能是移除整個鏈（外部），或等同於 `if cond2 {} else {}`（內部）。
- `--cfg bar`：可能是 `if cond1 {}`（外部）或 `if cond1 {} else {}`（內部）。
- `--cfg baz`：等同於 `if cond1 {} else if cond2 {}`（無歧義）。
- `--cfg foo --cfg bar`：可能是移除整個鏈（外部），或移除兩個 `if` 分支（只留下 `else` 分支）（內部）。

（這適用於任何具有某種範圍概念的屬性，不只是 `#[cfg]`，例如用於 lint 的 `#[allow]` 和 `#[warn]`。）

因此，為了避免混淆，`if` 上不支援屬性。替代方案包括使用區塊：

```rust
#[attr] if cond { ... } else ...
// becomes, for an exterior attribute,
#[attr] {
    if cond { ... } else ...
}
// and, for an interior attribute,
if cond {
    #[attr] { ... }
} else ...
```

如果屬性是要與實際的分支行為相關聯（例如一個假設的 `#[cold]` 屬性，用來標示某個分支不太可能執行），可以標注 `match` 的分支臂（arm）：

```rust
match cond {
    #[attr] true => { ... }
    #[attr] false => { ... }
}
```

## 缺點

這開始將屬性與幾乎任意的程式碼混合在一起，可能大幅限制與屬性相關的語法變更。例如，曾經有人考慮使用 `@` 作為屬性符號，此變更可能使這成為不可能（尤其是如果 `@` 被重新用於其他用途，例如 Python 正在[將其用於矩陣乘法](http://legacy.python.org/dev/peps/pep-0465/)）。這也可能使 `#` 無法用於其他用途。

如上所述，允許到處使用 `#[cfg]` 可能使程式碼更難以推理，但（同樣如上所述），本 RFC 並不是為了讓這類 `#[cfg]` 生效，只是在語言語法層面開放這種可能性。

## 替代方案

這些情況可能可以用巨集（macro）和輔助函式近似模擬，但效果有限（例如，如何標注一個一般的 `unsafe` 區塊）。

只允許在「陳述式運算式」（即區塊頂層的運算式）上使用屬性，這有些限制；但我們可以在未來以向下相容的方式擴展以支援其他情境。

`if`/`else` 的問題或許可以透過在 `if` 上引入明確的「內部」和「外部」屬性來解決：將 `#[attr] if cond { ...` 視為外部屬性（套用於整個 `if`/`else` 鏈），而 `if cond #[attr] { ...` 視為內部屬性（只套用於當前的 `if` 分支）。對於 `else {` 分支，內部和外部之間沒有差異，因此 `else #[attr] {` 即已足夠。

## 未解決的問題

允許在任意運算式上使用屬性所帶來的複雜性，是否值得其所帶來的好處？
