> 本文為 [RFC 2124](https://rust-lang.github.io/rfcs/2124-option-filter.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: option_filter
- Start Date: 2017-08-21
- RFC PR: [rust-lang/rfcs#2124](https://github.com/rust-lang/rfcs/pull/2124)
- Rust Issue: [rust-lang/rust#45860](https://github.com/rust-lang/rust/issues/45860)

## 摘要
[summary]: #summary

在標準函式庫中新增 `Option::filter<P>(self, predicate: P) -> Self` 方法。此方法可依據給定的述詞（predicate）輕鬆捨棄 `Some` 值。呼叫 `opt.filter(p)` 等同於 `opt.into_iter().filter(p).next()`。

```rust
assert_eq!(Some(3).filter(|_| true)), Some(3));
assert_eq!(Some(3).filter(|_| false)), None);
assert_eq!(None.filter(|_| true), None);
```

## 動機
[motivation]: #motivation

`Option` 型別擁有相當豐富的方法，每一個方法都是為了協助使用者撰寫簡潔的程式碼來處理這個無所不在的型別。如果我們不重視使用 `Option` 時的便利性，這個型別就不會擁有如此多的方法。

如同其他方法一樣，`filter()` 在*某些*情境下是個相當實用的方法。雖然它的重要性遠不及 `map()`，但在許多場合都非常好用。[對應的 `rfcs` issue][issue] 中的回饋清楚地顯示，許多人都曾遇到 `filter()` 能夠派上用場的情境。

考慮以下這個簡單的例子：

```rust
let api_key = std::env::arg("APIKEY").ok()
    .filter(|key| key.starts_with("api"));
```

以下是另一個使用佇列進行樹狀結構走訪的例子：

```rust
let mut queue = VecDeque::new();
queue.push_back(tree.root());

// We want to visit all nodes in breadth first search order, but stop
// immediately once we found a leaf node.
while let Some(node) = queue.pop_front().filter(|node| !node.is_leaf()) {
    queue.extend(node.children());
}
```

此外，新增 `filter()` 可以讓 `Option` 與 `Iterator` 的介面更加一致。這兩個型別已經共用了多個名稱和功能相同的方法，其中最重要的是 `map()`。再新增一個這樣的方法，能讓整體介面更具一致性。

在下面這個例子中，若程式設計師決定允許 `-j` 參數出現在任意位置，可以輕鬆地交換 `nth()` 與 `filter()` 的呼叫順序。

```rust
let num_threads = std::env::args()
    .nth(1)
    .filter(|arg| arg.starts_with("-j"))
    .and_then(|arg| arg[2..].parse().ok());

```

`filter()` 在整合至現有的方法鏈時特別有用。以下是一個稍微複雜一些的例子，取自某個真實 Web 應用程式的 session 管理。注意每一行都引入了一個拒絕 session 的新理由。

```rust
// Check if there is a session-cookie
let session = cookies.get(SESSION_COOKIE_NAME)
    // Try to decode the cookie's value as hexadecimal string
    .and_then(|cookie| hex::decode(cookie.value()).ok())
    // Make sure the session id has the correct length
    .filter(|session_id| session_id.len() == SESSION_ID_LEN)
    // Try to find the session with the given ID in the database
    .and_then(|session_id| db.find_session_by_id(session_id));
```

這些例子在沒有 `filter()` 的情況下都會變得較難閱讀。達成與 `filter(p)` 等效效果的主要方式有兩種：

- `opt.into_iter().filter(p).next()`：明顯較長，且 `next()` 在語意上感覺有些奇怪。
- `opt.and_then(|v| if p(&v) { Some(v) } else { None })`：明顯較長，且使用了一個值得商榷的單行 `if-else`。


[issue]: https://github.com/rust-lang/rfcs/issues/1485

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

此方法可能的文件說明如下：

> ```rust
> fn filter<P>(self, predicate: P) -> Self
>     where P: FnOnce(&T) -> bool
> ```
>
> 若 option 為 `None` 則回傳 `None`，否則以包裹的值呼叫 `predicate` 並回傳：
>
> - 若 `predicate` 回傳 `true` 則回傳 `Some(t)`（其中 `t` 為包裹的值），
> - 若 `predicate` 回傳 `false` 則回傳 `None`。
>
> 此函式的運作方式類似於 `Iterator::filter()`。可以將 `Option<T>` 想像成一個包含零或一個元素的迭代器，`filter()` 讓你決定要保留哪些元素。
>
> ## 範例
>
> ```rust
> fn is_even(n: i32) -> bool {
>     n % 2 == 0
> }
>
> assert_eq!(None.filter(is_even), None);
> assert_eq!(Some(3).filter(is_even), None);
> assert_eq!(Some(4).filter(is_even), Some(4));
> ```
>

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

從上述說明中，`filter()` 預期的運作方式應已足夠清楚。以下是一個範例實作：

```rust
impl<T> Option<T> {
    pub fn filter<P>(self, predicate: P) -> Self
        where P: FnOnce(&T) -> bool
    {
        match self {
            Some(x) => {
                if predicate(&x) {
                    Some(x)
                } else {
                    None
                }
            }
            None => None,
        }
    }
}
```

## 缺點
[drawbacks]: #drawbacks

這會讓標準函式庫的體積略微增加。

## 理由與替代方案
[alternatives]: #alternatives

- 不做任何改動。

## 未解決的問題
[unresolved]: #unresolved-questions

### 也許 `filter()` 不會被大量使用。

本 RFC 提案的功能已在 [`option-filter` crate][crate] 中實作。此 crate 的使用量並不算多（在撰寫本文時約有 1500 次下載）。因此，有理由詢問人們是否真的會使用 `filter()` 方法。不過，不使用此 crate 有許多其他原因：

- 程式設計師不知道這個 crate 的存在
- 程式設計師知道這個 crate，但不想在專案中引入太多微小的相依套件
- 程式設計師知道這個 crate，但認為使用它所需的工作量太多。

  簡單估算：使用此 crate 需要在至少 2 個、很可能是 3 個檔案中新增約 80 個字元（`option-filter = "*"` + `extern crate option_filter;` + `use option_filter::OptionFilterExt;`）。另一方面，使用上述 `.and_then()` 變通方案只需比 `filter()` 多 39 個字元，且不需要開啟其他檔案。

根據本 RFC 作者的評估，上述 crate 使用率低的原因與 `filter()` 本身的實用性無關。

閱讀 [此討論串][rfcs-issue] 中的留言和回饋，可以清楚看到至少有部分人公開要求此功能。舉一個具體的例子：本 RFC 的作者想使用 `filter()` 的頻率，遠高於他使用 `Option` 的某些其他方法（例如 `map_or_else()` 和 `ok_or_else()`）的頻率。


[crate]: https://crates.io/crates/option-filter
[rfcs-issue]: https://github.com/rust-lang/rfcs/issues/1485
