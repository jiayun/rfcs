> 本文為 [RFC 1679](https://rust-lang.github.io/rfcs/1679-panic-safe-slicing.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `panic_safe_slicing`
- Start Date: 2015-10-16
- RFC PR: [rust-lang/rfcs#1679](https://github.com/rust-lang/rfcs/pull/1679)
- Rust Issue: [rust-lang/rfcs#35729](https://github.com/rust-lang/rust/issues/35729)

## 概要

新增「panic 安全」或「全域性」的替代方案，以取代現有會觸發 panic 的索引語法。

## 動機

`SliceExt::get` 與 `SliceExt::get_mut` 可視為簡單索引語法 `a[idx]` 的不觸發 panic 版本，而 `SliceExt::get_unchecked` 與 `SliceExt::get_unchecked_mut` 則可視為省略邊界檢查的 unsafe 版本。然而，對於 `a[start..end]`、`a[start..]` 或 `a[..end]` 並沒有對應的等效方法。本 RFC 提議新增此類方法以填補這個空缺。

## 詳細設計

`get`、`get_mut`、`get_unchecked` 與 `get_mut_unchecked` 將被泛型化，使其能夠接受 `usize` 以及 `usize` 的各種範圍類型，就如同切片的 `Index` 實作目前所支援的一樣。這將允許例如 `a.get(start..end)` 的用法，其行為類比於 `a[start..end]`。

由於方法無法像特徵那樣以 ad-hoc 方式進行多載，我們引入了 `SliceIndex` 特徵，由能夠對切片進行索引的型別來實作：

```rust
pub trait SliceIndex<T> {
    type Output: ?Sized;

    fn get(self, slice: &[T]) -> Option<&Self::Output>;
    fn get_mut(self, slice: &mut [T]) -> Option<&mut Self::Output>;
    unsafe fn get_unchecked(self, slice: &[T]) -> &Self::Output;
    unsafe fn get_mut_unchecked(self, slice: &[T]) -> &mut Self::Output;
    fn index(self, slice: &[T]) -> &Self::Output;
    fn index_mut(self, slice: &mut [T]) -> &mut Self::Output;
}

impl<T> SliceIndex<T> for usize {
    type Output = T;
    // ...
}

impl<T, R> SliceIndex<T> for R
    where R: RangeArgument<usize>
{
    type Output = [T];
    // ...
}
```

接著修改 `Index`、`IndexMut`、`get`、`get_mut`、`get_unchecked` 與 `get_mut_unchecked` 的實作，使其對 `SliceIndex` 進行泛型化：

```rust
impl<T> [T] {
    pub fn get<I>(&self, idx: I) -> Option<I::Output>
        where I: SliceIndex<T>
    {
        idx.get(self)
    }

    pub fn get_mut<I>(&mut self, idx: I) -> Option<I::Output>
        where I: SliceIndex<T>
    {
        idx.get_mut(self)
    }

    pub unsafe fn get_unchecked<I>(&self, idx: I) -> I::Output
        where I: SliceIndex<T>
    {
        idx.get_unchecked(self)
    }

    pub unsafe fn get_mut_unchecked<I>(&mut self, idx: I) -> I::Output
        where I: SliceIndex<T>
    {
        idx.get_mut_unchecked(self)
    }
}

impl<T, I> Index<I> for [T]
    where I: SliceIndex<T>
{
    type Output = I::Output;

    fn index(&self, idx: I) -> &I::Output {
        idx.index(self)
    }
}

impl<T, I> IndexMut<I> for [T]
    where I: SliceIndex<T>
{
    fn index_mut(&self, idx: I) -> &mut I::Output {
        idx.index_mut(self)
    }
}
```

## 缺點

- `SliceIndex` 特徵並不理想——它是針對其所使用的那組方法量身訂製的。它存在的原因僅是因為固有方法無法像特徵實作那樣進行多載。它很可能會無限期地維持不穩定狀態。
- 文件可能會受到影響。Rustdoc 的輸出目前會明確顯示每一種對切片進行索引的方式，而此變更後將只剩下一個單一的泛型實作。不過這或許不是太嚴重的問題。目前文件區塊提供給新手最有價值的資訊，相較於特徵約束，這些資訊在此變更後仍然會保留。

## 替代方案

- 維持現狀。
- 本 RFC 的前一個版本引入了新的 `get_slice` 等方法，而非多載 `get` 等方法。這樣可以避免引入工具性特徵，但人體工學性稍差。
- 除了用一個特徵來整合所有必要方法之外，也可以為每個方法各建立一個特徵。這將為穩定這些特徵開啟一扇更合理的大門，但會增加相當多的表面積。以一個集合取代不穩定的 `SliceIndex` 特徵是向後相容的。

## 未解決的問題

無
