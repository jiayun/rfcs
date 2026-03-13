> 本文為 [RFC 0179](https://rust-lang.github.io/rfcs/0179-and-mut-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 23-07-2014
- RFC PR: [rust-lang/rfcs#179](https://github.com/rust-lang/rfcs/pull/179)
- Rust Issue: [rust-lang/rust#20496](https://github.com/rust-lang/rust/issues/20496)

## 摘要

將對 `&mut T` 進行模式配對的語法從目前的 `&<pat>` 改為 `&mut <pat>`。

## 動機

模式配對幾乎對所有型別都與建構方式一致，*唯獨* `&mut` 例外——它以 `&mut <expr>` 建構，卻以 `&<pat>` 解構。這幾乎可以肯定是不必要的不一致性。

這種不一致確實會造成混淆，因為人們預期模式語法與建構方式相符，但像 `&mut (ref mut x, _)` 這樣的模式目前實際上是語法錯誤：

```rust
fn main() {
    let &mut (ref mut x, _);
}
```

```
and-mut-pat.rs:2:10: 2:13 error: expected identifier, found path
and-mut-pat.rs:2     let &mut (ref mut x, _);
                          ^~~
```

另一種（較為少見的）令人困惑的情況是模式 `&mut x`。人們預期這會將 `x` 綁定到 `&mut T` 指標的內容……確實如此，但這是一個可變綁定（它被解析為 `&(mut x)`），因此像這樣的程式碼

```rust
for &mut x in some_iterator_over_and_mut {
    println!("{}", x)
}
```

會產生「未使用的可變性」警告。注意：直接透過模式配對將名稱綁定到 `&mut` 的內容，這種情況其實相當少見（因為持有 `&mut` 通常是為了修改它所指向的值，而這個模式是以位元組複製的方式取出資料，在此變更前後皆然），但在某種型別只提供 `&mut` 迭代器時可能會發生，即對某些型別而言，`&` 迭代器並不比 `&mut` 迭代器更具彈性。

## 詳細設計

在模式語法中加入 `<pat> := &mut <pat>`，並要求在對 `&mut T` 進行配對時使用此語法。

## 缺點

這讓透過 `&mut` 進行配對更加冗長：`for &mut (ref mut x, p_) in v.mut_iter()` 取代了原本的 `for &(ref mut x, _) in v.mut_iter()`。

希望對 `&` 或 `&mut` 都能進行模式配對的巨集，需要分別處理各種情況，而無法以單一個 `&` 同時處理兩者。然而，若這類巨集需要命名這些型別，或使用 `ref` 與 `ref mut` 子模式，原本就需要特別區分 `mut` 與非 `mut` 的情況。

此外，這也讓取得目前行為（將可變參考的內容以值的方式綁定到本地可變變數）變得稍微麻煩。對於 `&mut T`，模式會變成 `&mut mut x`；而目前對於 `&T`，必須先以 `&x` 配對，再用 `let mut x = x;` 重新綁定（因為像 `&(mut x)` 這樣的消歧義寫法目前尚無法使用）。不過，根據對 Rust 程式碼庫的粗略搜尋，這兩種情況都非常罕見。

## 替代方案

無。

## 未解決的問題

無。
