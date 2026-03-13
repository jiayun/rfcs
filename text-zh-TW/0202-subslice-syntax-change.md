> 本文為 [RFC 0202](https://rust-lang.github.io/rfcs/0202-subslice-syntax-change.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-08-15
- RFC PR：[rust-lang/rfcs#202](https://github.com/rust-lang/rfcs/pull/202)
- Rust Issue：[rust-lang/rust#16967](https://github.com/rust-lang/rust/issues/16967)

## 摘要

將 subslice 模式配對的語法從 `..xs` 改為 `xs..`，
使其與語言其餘部分更加一致，
並允許未來進行向後相容的改進。

簡短範例：

```rust
match slice {
    [xs.., _] => xs,
    [] => fail!()
}
```

這基本上是 [RFC 101](https://github.com/rust-lang/rfcs/pull/101) 的大幅精簡版本。

## 動機

在 Rust 中，`..` token 之後的符號通常描述事物的數量，
例如 `[T, ..N]` 型別或 `[e, ..N]` 表達式。
但在以下模式中：`[_, ..xs]`，`xs` 並不描述任何數量，
而是整個 subslice。

我提議將點號移到右邊，理由如下（包含上述提到的原因）：

1. 看起來更自然（但這可能是主觀的）。
2. 與語言其餘部分一致。
3. C++ 在 variadic template 中使用 `args...`。
4. 這允許如 [RFC 101](https://github.com/rust-lang/rfcs/pull/101) 所述擴展 slice 模式配對。

## 詳細設計

Slice 模式配對的文法將改為（假設使用尾隨逗號；
文法語法如 Rust 手冊所示）：

    slice_pattern : "[" [[pattern | subslice_pattern] ","]* "]" ;
    subslice_pattern : ["mut"? ident]? ".." ["@" slice_pattern]? ;

作為比較，目前的寫法如下：

    slice_pattern : "[" [[pattern | subslice_pattern] ","]* "]" ;
    subslice_pattern : ".." ["mut"? ident ["@" slice_pattern]?]? ;

## 缺點

不向後相容。

## 替代方案

完全不做這項變更。

## 未解決的問題

Subslice 模式配對結合 `@` 時應寫為 `xs.. @[1, 2]`
還是以另一種方式：`xs @[1, 2]..`。
