> 本文為 [RFC 0832](https://rust-lang.github.io/rfcs/0832-from-elem-with-love.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: 直接進入穩定版，因為此 RFC 修改的是一個穩定的巨集
- Start Date: 2015-02-11
- RFC PR: [rust-lang/rfcs#832](https://github.com/rust-lang/rfcs/pull/832)
- Rust Issue: [rust-lang/rust#22414](https://github.com/rust-lang/rust/issues/22414)

## 摘要

透過改善 `vec![x; n]` 語法糖，使其能與可 `Clone` 的 `x` 及執行時期的 `n` 搭配使用，以恢復 `Vec::from_elem` 的功能。

## 動機

主要是因為需求量高。目前有幾種方式可以達到 `Vec::from_elem(elem, n)` 的效果：

```
// #1
let vec = Vec::new();
for i in range(0, n) {
    vec.push(elem.clone())
}
```

```
// #2
let vec = vec![elem; n]
```

```
// #3
let vec = Vec::new();
vec.resize(elem, n);
```

```
// #4
let vec: Vec<_> = (0..n).map(|_| elem.clone()).collect()
```

```
// #5
let vec: Vec<_> = iter::repeat(elem).take(n).collect();
```

這些方式都無法與以下寫法在便利性、功能性和效能上相提並論：

```
let vec = Vec::from_elem(elem, n)
```

* `#1` 既冗長又慢，因為每次 `push` 都需要進行容量檢查。
* `#2` 只適用於 `Copy` 的 `elem` 以及編譯期常數 `n`。
* `#3` 需要一個暫時變數，但在效能上應與其他方式相當。
* `#4` 和 `#5` 被認為過於冗長且雜亂。它們還比其他方式多執行一次 clone。

然而，`#2` 的限制完全是人為造成的，只是將實作轉發給相同的陣列語法所產生的副作用。我們只需讓 `vec!` 巨集中的程式碼更完善即可。這自然地將編譯期的 `[x; n]` 陣列語法糖延伸至 Vec 更具執行時期語意的使用情境，而不需要引入「另一種做法」。

`vec![100; 10]` 比 `from_elem(100, 10)` 稍微不易產生歧義，因為 `[T; n]` 語法是開發者應該熟悉的語言特性，而 `from_elem` 只是一個引數順序任意的函式。

`vec![x; n]` 也比 `from_elem` 酷炫了 47%，而 `from_elem` 當然也是因為不夠酷炫才被棄用的。

## 詳細設計

將現有的 `vec!` 巨集升級為以下定義：

```rust
macro_rules! vec {
    ($x:expr; $y:expr) => (
        unsafe {
            use std::ptr;
            use std::clone::Clone;

            let elem = $x;
            let n: usize = $y;
            let mut v = Vec::with_capacity(n);
            let mut ptr = v.as_mut_ptr();
            for i in range(1, n) {
                ptr::write(ptr, Clone::clone(&elem));
                ptr = ptr.offset(1);
                v.set_len(i);
            }

            // No needless clones
            if n > 0 {
                ptr::write(ptr, elem);
                v.set_len(n);
            }

            v
        }
    );
    ($($x:expr),*) => (
        <[_] as std::slice::SliceExt>::into_vec(
            std::boxed::Box::new([$($x),*]))
    );
    ($($x:expr,)*) => (vec![$($x),*])
}
```

（注意：僅修改了 `[x; n]` 分支）

這使得以下所有寫法都能正常運作：

```
fn main() {
    println!("{:?}", vec![1; 10]);
    println!("{:?}", vec![Box::new(1); 10]);
    let n = 10;
    println!("{:?}", vec![1; n]);
}
```

## 缺點

比 `from_elem` 更不易被發現。巨集相對於靜態方法所具有的所有問題。

## 替代方案

直接還原刪除的 `from_elem`。

## 未解決的問題

無。
