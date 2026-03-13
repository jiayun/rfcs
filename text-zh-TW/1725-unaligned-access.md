> 本文為 [RFC 1725](https://rust-lang.github.io/rfcs/1725-unaligned-access.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`unaligned_access`
- 開始日期：2016-08-22
- RFC PR：[rust-lang/rfcs#1725](https://github.com/rust-lang/rfcs/pull/1725)
- Rust Issue：[rust-lang/rust#37955](https://github.com/rust-lang/rust/issues/37955)

## 摘要
[summary]: #summary

新增兩個函式 `ptr::read_unaligned` 和 `ptr::write_unaligned`，允許對未對齊的指標進行讀取/寫入。所有其他存取記憶體的函式（`ptr::{read,write}`、`ptr::copy{_nonoverlapping}` 等）都要求指標必須針對其型別適當對齊。

## 動機
[motivation]: #motivation

一個主要的使用場景是讓操作 packed 結構體更加容易：

```rust
#[repr(packed)]
struct Packed(u8, u16, u8);

let mut a = Packed(0, 1, 0);
unsafe {
    let b = ptr::read_unaligned(&a.1);
    ptr::write_unaligned(&mut a.1, b + 1);
}
```

其他使用場景通常涉及解析某些使用未對齊值的檔案格式或網路協定。

## 詳細設計
[design]: #detailed-design

這些函式的實作是對 `ptr::copy_nonoverlapping` 的簡單包裝。指標會被轉型為 `u8`，以確保 LLVM 不會對對齊方式做出任何假設。

```rust
pub unsafe fn read_unaligned<T>(p: *const T) -> T {
    let mut r = mem::uninitialized();
    ptr::copy_nonoverlapping(p as *const u8,
                             &mut r as *mut _ as *mut u8,
                             mem::size_of::<T>());
    r
}

pub unsafe fn write_unaligned<T>(p: *mut T, v: T) {
    ptr::copy_nonoverlapping(&v as *const _ as *const u8,
                             p as *mut u8,
                             mem::size_of::<T>());
}
```

## 缺點
[drawbacks]: #drawbacks

這些函式並非*嚴格*必要，因為它們只是對 `ptr::copy_nonoverlapping` 的便利包裝。

## 替代方案
[alternatives]: #alternatives

我們可以選擇不新增這些函式，但要弄清楚如何正確進行未對齊存取是非常不直覺的：你需要將指標轉型為 `*mut u8`，然後呼叫 `ptr::copy_nonoverlapping`。

## 未解決的問題
[unresolved]: #unresolved-questions

無
