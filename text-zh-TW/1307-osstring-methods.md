> 本文為 [RFC 1307](https://rust-lang.github.io/rfcs/1307-osstring-methods.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `osstring_simple_functions`
- Start Date: 2015-10-04
- RFC PR: [rust-lang/rfcs#1307](https://github.com/rust-lang/rfcs/pull/1307)
- Rust Issue: [rust-lang/rust#29453](https://github.com/rust-lang/rust/issues/29453)

## 摘要

為 `OsString` 和 `OsStr` 新增一些額外的實用方法。

## 動機

`OsString` 和 `OsStr` 目前功能極為精簡；增加一些實用方法可以讓它們更易於使用。所提議的方法集合取自 `String`，且不對實作增加任何額外限制。

我認為這些提議的方法都不具爭議性。

## 詳細設計

為 `OsString` 新增以下方法：

```rust
/// Creates a new `OsString` with the given capacity. The string will be able
/// to hold exactly `capacity` bytes without reallocating. If `capacity` is 0,
/// the string will not allocate.
///
/// See main `OsString` documentation information about encoding.
fn with_capacity(capacity: usize) -> OsString;

/// Truncates `self` to zero length.
fn clear(&mut self);

/// Returns the number of bytes this `OsString` can hold without reallocating.
///
/// See `OsString` introduction for information about encoding.
fn capacity(&self) -> usize;

/// Reserves capacity for at least `additional` more bytes to be inserted in the
/// given `OsString`. The collection may reserve more space to avoid frequent
/// reallocations.
fn reserve(&mut self, additional: usize);

/// Reserves the minimum capacity for exactly `additional` more bytes to be
/// inserted in the given `OsString`. Does nothing if the capacity is already
/// sufficient.
///
/// Note that the allocator may give the collection more space than it
/// requests. Therefore capacity can not be relied upon to be precisely
/// minimal. Prefer reserve if future insertions are expected.
fn reserve_exact(&mut self, additional: usize);
```

為 `OsStr` 新增以下方法：

```rust
/// Checks whether `self` is empty.
fn is_empty(&self) -> bool;

/// Returns the number of bytes in this string.
///
/// See `OsStr` introduction for information about encoding.
fn len(&self) -> usize;
```

## 缺點

`len()` 的含義可能有些令人困惑，因為它回傳的是 Windows 上內部表示的大小，而這個細節對使用者來說並不是直接可見的。

## 替代方案

無。

## 未解決的問題

無。
