> 本文為 [RFC 0026](https://rust-lang.github.io/rfcs/0026-remove-priv.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-03-31
- RFC PR: [rust-lang/rfcs#26](https://github.com/rust-lang/rfcs/pull/26)
- Rust Issue: [rust-lang/rust#13535](https://github.com/rust-lang/rust/issues/13535)

## 摘要

本 RFC 提議從 Rust 語言中移除關鍵字 `priv` 的使用。

## 動機

完全移除 `priv` 後，可以大幅簡化可見性語意，也讓向新手說明時更加容易。目前唯一剩餘的使用情境——列舉變體的私有化——可以改寫如下：

```rust
// pub enum Foo {
//     Bar,
//     priv Baz,
// }

pub enum Foo {
    Bar,
    Baz(BazInner)
}

pub struct BazInner(());

// pub enum Foo2 {
//     priv Bar2,
//     priv Baz2,
// }

pub struct Foo2 {
    variant: FooVariant
}

enum FooVariant {
    Bar2,
    Baz2,
}
```

私有列舉變體是語言中極少使用的功能，普遍認為其重要性不足以為 `priv` 關鍵字的存在提供充分理由。

## 詳細設計

在 Rust 語言中，`priv` 可見性限定符目前只剩一個使用情境，即將列舉變體設為私有。例如，現在可以撰寫如下型別：

```rust
pub enum Foo {
    Bar,
    priv Baz
}
```

在此範例中，變體 `Bar` 為公開，而變體 `Baz` 為私有。本 RFC 將移除擁有私有列舉變體的能力。

除了禁止在列舉變體上使用 `priv` 關鍵字之外，本 RFC 也將完全禁止在列舉變體前使用任何可見性限定符，因為它們已不再具有任何用途。

### 識別符 `priv` 的狀態

本 RFC 將把識別符 `priv` 從關鍵字降格為保留關鍵字（以備將來找到使用時機）。

## 替代方案

* 保留現有的私有列舉變體功能，維持現狀。
* 為 `enum` 新增一個關鍵字，表示「所有變體均為私有」，並提供讓特定變體公開的控制機制。

## 未解決的問題

* 「私有列舉變體極少被使用」這個斷言是否屬實？是否有合理的使用情境支持保留 `priv` 關鍵字？
