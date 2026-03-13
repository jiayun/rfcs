> 本文為 [RFC 0839](https://rust-lang.github.io/rfcs/0839-embrace-extend-extinguish.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: embrace-extend-extinguish
- Start Date: 2015-02-13
- RFC PR: [rust-lang/rfcs#839](https://github.com/rust-lang/rfcs/pull/839)
- Rust Issue: [rust-lang/rust#25976](https://github.com/rust-lang/rust/issues/25976)

## 摘要

讓所有集合實作 `impl<'a, T: Copy> Extend<&'a T>`。

這讓 `vec.extend(&[1, 2, 3])` 和 `vec.extend(&hash_set_of_ints)` 都能正常運作。
這在幾乎不損失任何人體工學的前提下，部分涵蓋了笨拙的 `Vec::push_all` 的使用情境，
同時善用了既有的 API。

## 動機

`Vec::push_all` 有點隨意且太過具體。雖然部分動機來自效能考量，
但主要只是為了避免像 `vec.extend([1, 2, 3].iter().cloned())` 這樣的寫法。
效能論點站不住腳（我們*必須*讓迭代器變快，而 `trusted_len` 應該能做到這點）。
人體工學論點倒是有說服力。在 Rust 中處理純舊資料（Plain Old Data）型別非常惱人，
因為泛型 API 和語意都是針對非 `Copy` 型別所設計的。

即便將 `Extend` 升級為接受 `IntoIterator`，對 `&[Copy]` 仍然無效，
因為切片無法被移出（move out）。集合必須接受 `IntoIterator<&T>`，
並從參考中複製資料。因此，就這麼做。

額外的好處是，這比 `push_all` 更具表達力，因為你可以傳入*任何*
集合的參考來複製其中的資料，而不只限於切片。

## 詳細設計

* 對於序列和集合：`impl<'a, T: Copy> Extend<&'a T>`
* 對於映射（map）：`impl<'a, K: Copy, V: Copy> Extend<(&'a K, &'a V)>`

例如：

```rust
use std::iter::IntoIterator;

impl<'a, T: Copy> Extend<&'a T> for Vec<T> {
    fn extend<I: IntoIterator<Item=&'a T>>(&mut self, iter: I) {
        self.extend(iter.into_iter().cloned())
    }
}


fn main() {
    let mut foo = vec![1];
    foo.extend(&[1, 2, 3, 4]);
    let bar = vec![1, 2, 3];
    foo.extend(&bar);
    foo.extend(bar.iter());

    println!("{:?}", foo);
}
```

## 缺點

* 越多泛型，越多魔法。使用者要怎麼發現這個功能？

* 這在泛型情境下會產生潛在令人困惑的行為。

考慮以下程式碼：

```rust
fn feed<'a, X: Extend<&'a T>>(&'a self, buf: &mut X) {
    buf.extend(self.data.iter());
}
```

人們合理預期 `X` 會包含 `&T`，但在此提案下，`X` 有可能改為包含 `T`。
在「真實」程式碼中，這是否真的會成為問題，目前尚不清楚。
不過這可能導致新手透過隱性複製意外繞過所有權機制。

此外，這也可能在某些其他情況下導致型別推導失敗，
因為 `Extend` 不一定足以確定 `vec![]` 的型別。

* 此設計無法完全取代 `push_all`，因為後者接受 `T: Clone`。

## 替代方案

### The Cloneian Candidate（克隆候選方案）

此提案刻意將自身限制在 `Copy` 而非完整的 `Clone`，
這是對 Rust 一般哲學——克隆應當明確——的一種讓步。
由於此提案主要是為了簡單地搬移基本型別，這樣已經足夠。
此外，由於 `Copy: Clone`，若未來需求夠高，升級為 `Clone` 仍具有向後相容性。

### 新方法方案

理論上可以在 `Extend` 中加入一個有預設實作的新方法 `extend_cloned`
來提供此功能。這消除了意外克隆的疑慮，並讓型別推導完全正常運作。
然而，此設計無法同時支援序列（Sequence）和映射（Map），
因為序列的函式簽名意味著映射只能透過 `&(K, V)` 而非 `(&K, &V)` 進行複製。
這將使得透過 `Extend` 對映射進行複製鏈變得不可能。

### 為何不用 `FromIterator`？

`FromIterator` 也可以用相同方式擴充，但因為以下兩個原因，這樣做用處較少：

* `FromIterator` 總是透過呼叫 `collect` 來使用，而 `IntoIterator` 在 `self` 位置並不真正「正常運作」。
* 在某些情況下會引入歧義。`let foo: Vec<_> = [1, 2, 3].iter().collect()` 是什麼？

當然，在許多情況下，上下文可以消除歧義，而且
`let foo: Vec<i32> = [1, 2, 3].iter().collect()` 也許仍然比
`let foo: Vec<_> = [1, 2, 3].iter().cloned().collect()` 更好看。


## 未解決的問題

無。
