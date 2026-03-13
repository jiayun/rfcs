> 本文為 [RFC 0123](https://rust-lang.github.io/rfcs/0123-share-to-threadsafe.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-06-15
- RFC PR #：[rust-lang/rfcs#123](https://github.com/rust-lang/rfcs/pull/123)
- Rust Issue #：[rust-lang/rust#16281](https://github.com/rust-lang/rust/issues/16281)

## 摘要

將 `Share` 特徵重新命名為 `Sync`

## 動機

由於內部可變性（interior mutability）的存在，用「不可變指標」來稱呼型別為 `&T` 的值並不完全準確。取而代之的是，「共享參考」（shared reference）一詞正逐漸流行，用以指稱型別為 `&T` 的值。「shared」這個詞的用法與 `Share` 特徵產生了衝突，因為 `Share` 特徵的用途是標示那些可以透過共享參考安全地進行並行共享的型別。

## 詳細設計

將 `std::kinds` 中的 `Share` 特徵重新命名為 `Sync`。文件將把 `&T` 稱為共享參考（shared reference），而「shared」的概念僅表示「多個參考」，`Sync` 則意味著在多個執行緒之間共享是安全的。

## 缺點

`Sync` 這個名稱可能會讓人聯想到 Java 等語言中的「synchronized」（同步），即使用鎖的機制，而非「可在多個任務之間安全地以共享方式存取」的含義。

## 替代方案

如同任何腳踏車棚問題（bikeshed），這個特徵有許多其他可能的名稱：

* `Concurrent`
* `Synchronized`
* `Threadsafe`
* `Parallel`
* `Threaded`
* `Atomic`
* `DataRaceFree`
* `ConcurrentlySharable`

## 未解決的問題

無。
