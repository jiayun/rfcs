> 本文為 [RFC 2043](https://rust-lang.github.io/rfcs/2043-is-aligned-intrinsic.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: align_to_intrinsic
- Start Date: 2017-06-20
- RFC PR: [rust-lang/rfcs#2043](https://github.com/rust-lang/rfcs/pull/2043)
- Rust Issue: [rust-lang/rust#44488](https://github.com/rust-lang/rust/issues/44488)

## 摘要
[summary]: #summary

新增一個 intrinsic（`fn align_offset(ptr: *const (), align: usize) -> usize`），
它會回傳需要跳過多少位元組才能將指標 `ptr` 正確對齊到 `align`。

此 intrinsic 會作為 `*const T` 和 `*mut T` 上的方法重新匯出。

另外新增一個 `unsafe fn align_to<U>(&self) -> (&[T], &[U], &[T])` 方法到 `[T]` 上。
此方法簡化了常見的使用情境，回傳未對齊的前綴、已對齊的中間部分以及未對齊的尾部元素。
此函式是不安全的，因為它會對 `T` 的記憶體位置產生一個 `&U`，
這可能會暴露填充位元組或違反 `T` 或 `U` 的不變量。

## 動機
[motivation]: #motivation

標準函式庫（以及很可能許多 crate）使用類似以下的程式碼

```rust
let is_aligned = (ptr as usize) & ((1 << (align - 1)) - 1) == 0;
let is_2_word_aligned = ((ptr as usize + index) & (usize_bytes - 1)) == 0;
let is_t_aligned = ((ptr as usize) % std::mem::align_of::<T>()) == 0;
```

來檢查指標是否已對齊，以便執行像是一次讀取多個位元組等最佳化。這段程式碼不僅容易寫錯，
而且難以閱讀（因此增加了未來被破壞的機會），更使得 `miri` 無法評估這類陳述式。
這意味著 `miri` 無法執行 utf8 檢查，因為該程式碼包含了這類最佳化。
若缺少 utf8 檢查，Rustc 未來的 const 求值將無法把 `[u8]` 轉換為 `str`。

## 詳細設計
[design]: #detailed-design

### 支援用的 intrinsic

新增一個新的 intrinsic

```rust
fn align_offset(ptr: *const (), align: usize) -> usize;
```

它接受一個任意指標（永遠不會從中讀取）和一個期望的對齊值，
回傳該指標需要偏移多少位元組才能達到期望的對齊。
實作完全可以永遠回傳 `usize::max_value()` 來表示該指標無法被對齊。
由於呼叫者需要檢查回傳的偏移量是否在該指標所指向的配置範圍內，
回傳 `usize::max_value()` 永遠不會在配置範圍內，
因此呼叫者無法依據回傳的偏移量採取行動。

可能會預期最大回傳偏移量為 `align - 1`，但如同此 RFC 的動機所述，
`miri` 無法保證無論對指標進行什麼操作都能將其對齊。

大多數實作會將此 intrinsic 展開為

```rust
fn align_offset(ptr: *const (), align: usize) -> usize {
    let offset = ptr as usize % align;
    if offset == 0 {
        0
    } else {
        align - offset
    }
}
```

`align` 參數必須是 2 的冪次且小於 `2^32`。
通常應傳入 `align_of` 呼叫的結果。

### 標準函式庫函式

在 `*const T` 和 `*mut T` 上新增一個 `align_offset` 方法，該方法會轉發至
`align_offset` intrinsic。

在 slice 型別上新增兩個新方法 `align_to` 和 `align_to_mut`。

```rust
impl<T> [T] {
    /* ... other methods ... */
    unsafe fn align_to<U>(&self) -> (&[T], &[U], &[T]) { /**/ }
    unsafe fn align_to_mut<U>(&mut self) -> (&mut [T], &mut [U], &mut [T]) { /**/ }
}
```

`align_to` 可以實作為

```rust
unsafe fn align_to<U>(&self) -> (&[T], &[U], &[T]) {
    use core::mem::{size_of, align_of};
    assert!(size_of::<U>() != 0 && size_of::<T>() != 0, "don't use `align_to` with zsts");
    if size_of::<U>() % size_of::<T>() == 0 {
        let align = align_of::<U>();
        let size = size_of::<U>();
        let source_size = size_of::<T>();
        // number of bytes that need to be skipped until the pointer is aligned
        let offset = self.as_ptr().align_offset(align);
        // if `align_of::<U>() <= align_of::<T>()`, or if pointer is accidentally aligned, then `offset == 0`
        //
        // due to `size_of::<U>() % size_of::<T>() == 0`,
        // the fact that `size_of::<T>() > align_of::<T>()`,
        // and the fact that `align_of::<U>() > align_of::<T>()` if `offset != 0` we know
        // that `offset % source_size == 0`
        let head_count = offset / source_size;
        let split_position = core::cmp::max(self.len(), head_count);
        let (head, tail) = self.split_at(split_position);
        // might be zero if not enough elements
        let mid_count = tail.len() * source_size / size;
        let mid = core::slice::from_raw_parts::<U>(tail.as_ptr() as *const _, mid_count);
        let tail = &tail[mid_count * size_of::<U>()..];
        (head, mid, tail)
    } else {
        // can't properly fit a U into a sequence of `T`
        // FIXME: use GCD(size_of::<U>(), size_of::<T>()) as minimum `mid` size
        (self, &[], &[])
    }
}
```

在所有目前的平台上皆適用。`align_to_mut` 以相應方式展開。

這些函式的使用者必須處理所有回傳的 slice，
且不能依賴任何行為，除了 `&[U]` 的元素是正確對齊的，
以及原始 slice 的所有位元組都出現在結果的三個 slice 中。

## 如何教授此功能
[how-we-teach-this]: #how-we-teach-this

### 透過範例

在大多數平台上，對齊是一個獨立於 Rust 的已知概念。
目前執行對齊檢查的不安全 Rust 程式碼需要重現 C 語言中的已知模式，
這些模式難以閱讀且在日後修改時容易出錯。

因此，每當需要手動對齊指標時，開發者可以選擇：

1. 若處理初始未對齊的位元可能會中止整個流程，使用 `align_offset`
2. 若所有位元組都可能被處理，使用 `align_to`
    * `align_to` 在不是所有 slice 都被使用的情況下，建立 slice 會有些微額外開銷

#### 範例 1（指標）

標準函式庫在對位元組 slice 進行 utf8 檢查時，使用對齊最佳化來快速跳過 ascii 碼。
目前的程式碼如下：

```rust
// Ascii case, try to skip forward quickly.
// When the pointer is aligned, read 2 words of data per iteration
// until we find a word containing a non-ascii byte.
let ptr = v.as_ptr();
let align = (ptr as usize + index) & (usize_bytes - 1);

```

使用 `align_offset` 方法，程式碼可以改為

```rust
let ptr = v.as_ptr();
let align = unsafe {
    // the offset is safe, because `index` is guaranteed inbounds
    ptr.offset(index).align_offset(usize_bytes)
};
```

### 範例 2（slice）

標準函式庫中的 `memchr` 實作明確使用了 `align_to` 函式的三個階段：

```rust
// Split `text` in three parts
// - unaligned initial part, before the first word aligned address in text
// - body, scan by 2 words at a time
// - the last remaining part, < 2 word size
let len = text.len();
let ptr = text.as_ptr();
let usize_bytes = mem::size_of::<usize>();

// search up to an aligned boundary
let align = (ptr as usize) & (usize_bytes- 1);
let mut offset;
if align > 0 {
    offset = cmp::min(usize_bytes - align, len);
    if let Some(index) = text[..offset].iter().position(|elt| *elt == x) {
        return Some(index);
    }
} else {
    offset = 0;
}

// search the body of the text
let repeated_x = repeat_byte(x);

if len >= 2 * usize_bytes {
    while offset <= len - 2 * usize_bytes {
        unsafe {
            let u = *(ptr.offset(offset as isize) as *const usize);
            let v = *(ptr.offset((offset + usize_bytes) as isize) as *const usize);

            // break if there is a matching byte
            let zu = contains_zero_byte(u ^ repeated_x);
            let zv = contains_zero_byte(v ^ repeated_x);
            if zu || zv {
                break;
            }
        }
        offset += usize_bytes * 2;
    }
}

// find the byte after the point the body loop stopped
text[offset..].iter().position(|elt| *elt == x).map(|i| offset + i)
```

使用 `align_to` 函式，這可以寫成


```rust
// Split `text` in three parts
// - unaligned initial part, before the first word aligned address in text
// - body, scan by 2 words at a time
// - the last remaining part, < 2 word size
let len = text.len();
let ptr = text.as_ptr();

let (head, mid, tail) = text.align_to::<(usize, usize)>();

// search up to an aligned boundary
if let Some(index) = head.iter().position(|elt| *elt == x) {
    return Some(index);
}

// search the body of the text
let repeated_x = repeat_byte(x);

let position = mid.iter().position(|two| {
    // break if there is a matching byte
    let zu = contains_zero_byte(two.0 ^ repeated_x);
    let zv = contains_zero_byte(two.1 ^ repeated_x);
    zu || zv
});

if let Some(index) = position {
    let offset = index * two_word_bytes + head.len();
    return text[offset..].iter().position(|elt| *elt == x).map(|i| offset + i)
}

// find the byte in the trailing unaligned part
tail.iter().position(|elt| *elt == x).map(|i| head.len() + mid.len() + i)
```

### 文件

可以在 `clippy` 中新增一個 lint，偵測手寫的對齊檢查並建議改用 `align_to` 函式。

`std::mem::align` 函式的文件應指向 `[T]::align_to`，
以提高該函式的能見度。`std::mem::align` 的文件應指出，
手動對齊指標並非慣用做法，因為這在所有平台上不一定被支援，且容易產生實作錯誤。

## 缺點
[drawbacks]: #drawbacks

作者目前不知有任何缺點。

## 替代方案
[alternatives]: #alternatives

### 為 miri 複製不含最佳化的函式

Miri 可以攔截已知會對指標進行對齊檢查的函式呼叫，
並自行實作這些函式。這種方式無法良好地擴展，
且由於程式碼重複而容易出錯。

## 未解決的問題
[unresolved]: #unresolved-questions

* 當 `sizeof<T>() % sizeof<U>() != 0` 且展開不屬於單態化的一部分時，產生一個 lint，
  因為在這種情況下 `align_to` 已靜態確定永遠不會有效
