> 本文為 [RFC 1058](https://rust-lang.github.io/rfcs/1058-slice-tail-redesign.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `slice_tail_redesign`
- Start Date: 2015-04-11
- RFC PR: [rust-lang/rfcs#1058](https://github.com/rust-lang/rfcs/pull/1058)
- Rust Issue: [rust-lang/rust#26906](https://github.com/rust-lang/rust/issues/26906)

## 摘要

以新方法 `slice.split_first()`、`slice.split_last()` 取代 `slice.tail()`、`slice.init()`。

## 動機

`slice.tail()` 和 `slice.init()` 方法是切片 API 舊版本的遺留物，舊版本中包含 `head()` 方法。`slice` 現在已不再有 `head()`，取而代之的是回傳 `Option` 的 `first()`，以及同樣回傳 `Option` 的 `last()`。雖然索引 / 切片在超出邊界時發生 panic 普遍被接受，但 `tail()`/`init()` 是唯一在不接受明確索引的情況下仍會 panic 的方法。

較為保守的修改方式是直接將 `head()`/`tail()` 改為回傳 `Option`，但我認為可以做得更好。這些操作實際上是 `split_at()` 的特化版本，應該以回傳 `Option<(&T,&[T])>` 的方法來取代。這讓處理第一個 / 最後一個元素及串列剩餘部分的常見操作更加符合人體工學，且對只需要取得剩餘部分的程式碼影響極小（此類程式碼只需在運算式後加上 `.1`）。對於使用可變版本的程式碼，這個改變的效果更加顯著。

## 詳細設計

方法 `head()`、`tail()`、`head_mut()` 和 `tail_mut()` 將被移除，並加入新方法：

```rust
fn split_first(&self) -> Option<(&T, &[T])>;
fn split_last(&self) -> Option<(&T, &[T])>;
fn split_first_mut(&mut self) -> Option<(&mut T, &mut [T])>;
fn split_last_mut(&mut self) -> Option<(&mut T, &mut [T])>;
```

現有使用 `tail()` 或 `init()` 的程式碼可依下列方式轉換：

* `slice.tail()` 改為 `&slice[1..]`
* `slice.init()` 改為 `&slice[..slice.len()-1]` 或 `slice.split_last().unwrap().1`

預期許多使用 `tail()` 或 `init()` 的程式碼已在明確測試 `len()`，或使用 `first()` / `last()`，因此可以重構為以更符合人體工學的方式使用 `split_first()` / `split_last()`。舉例來說，以下來自 typeck 的程式碼：

```rust
if variant.fields.len() > 0 {
    for field in variant.fields.init() {
```

可以改寫為：

```rust
if let Some((_, init_fields)) = variant.fields.split_last() {
    for field in init_fields {
```

以及以下來自 compiletest 的程式碼：

```rust
let argv0 = args[0].clone();
let args_ = args.tail();
```

可以改寫為：

```rust
let (argv0, args_) = args.split_first().unwrap();
```

（`clone()` 最終變得不再必要）。

## 缺點

運算式 `slice.split_last().unwrap().1` 比 `slice.init()` 更為繁瑣。然而，這主要是因為需要 `.unwrap()` 而非 `.1`，即便是較為保守的解決方案（將回傳型別改為 `Option<&[T]>`）也同樣面臨此問題。此外，更慣用的轉換方式為 `&slice[..slice.len()-1]`，在切片已存於區域變數的情況下隨時可用。

## 替代方案

僅將回傳型別改為 `Option` 而不加入元組。這是上述較保守的修改方式，但在轉換現有程式碼時仍有需要 `.unwrap()` 的相同缺點，且函式的命名也不明確（目前的命名被認為並不理想）。

直接棄用現有方法而不新增替代品。這能立即移除那些不尋常的方法，但對於讓這些操作更安全地執行毫無幫助。
