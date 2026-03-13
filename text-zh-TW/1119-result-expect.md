> 本文為 [RFC 1119](https://rust-lang.github.io/rfcs/1119-result-expect.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `result_expect`
- Start Date: 2015-05-13
- RFC PR: [rust-lang/rfcs#1119](https://github.com/rust-lang/rfcs/pull/1119)
- Rust Issue: [rust-lang/rust#25359](https://github.com/rust-lang/rust/pull/25359)

## 摘要

為 Result 型別新增一個 `expect` 方法，限定 `E: Debug`。

## 動機

雖然 `Result::unwrap` 已經存在，但它無法在 panic 訊息中附加所嘗試的操作說明（例如正在開啟哪個檔案）。這與 `Option` 不一致，因為 `Option` 同時包含 `unwrap` 和 `expect`（後者接受任意的失敗訊息）。

## 詳細設計

在與 `Result::unwrap` 相同的 `impl` 區塊中新增一個方法，接受一個 `&str` 訊息並在 `Result` 為 `Ok` 時回傳 `T`。若 `Result` 為 `Err`，則同時以提供的訊息和錯誤值觸發 panic。

錯誤訊息的格式在文件中不作定義，但最可能的形式如下：

```
panic!("{}: {:?}", msg, e)
```

## 缺點

- 這會為核心的 Rust 型別新增一個方法。
- panic 訊息的格式不如 `Option::expect` 那麼直觀（`Option::expect` 的 panic 訊息就是傳入的訊息本身）。

## 替代方案

- 我們完全可以選擇不這麼做。
- 可以引入一個巨集來填補相同的角色（這將允許對 panic 訊息進行任意格式化）。

## 未解決的問題

所提議的 panic 字串格式是否存在任何問題？
