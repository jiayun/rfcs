> 本文為 [RFC 0921](https://rust-lang.github.io/rfcs/0921-entry_v3.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: entry_v3
- Start Date: 2015-03-01
- RFC PR: [rust-lang/rfcs#921](https://github.com/rust-lang/rfcs/pull/921)
- Rust Issue: [rust-lang/rust#23508](https://github.com/rust-lang/rust/issues/23508)

## 摘要

以 `Entry::or_insert` 和 `Entry::or_insert_with` 取代 `Entry::get`，以獲得更好的人體工學設計與更清晰的程式碼。

## 動機

`Entry::get` 的引入是為了減少簡單 Entry 使用中大量的樣板程式碼。其中有兩種極為常見的模式特別值得關注：

```
match map.entry(key) => {
    Entry::Vacant(entry) => { entry.insert(1); },
    Entry::Occupied(entry) => { *entry.get_mut() += 1; },
}
```

```
match map.entry(key) => {
    Entry::Vacant(entry) => { entry.insert(vec![val]); },
    Entry::Occupied(entry) => { entry.get_mut().push(val); },
}
```

這段程式碼顯得冗餘，而且明顯地與 Entry API 有些抗拒，例如必須抑制 `insert` 的回傳值。它需要將 `Entry` 列舉匯入作用域，也要求使用者學習一套全新的 API。此外，它還帶來了「多種做法」的風格歧義：

```
match map.entry(key) => {
    Entry::Vacant(entry) => entry.insert(vec![]),
    Entry::Occupied(entry) => entry.into_mut(),
}.push(val);
```

`Entry::get` 嘗試透過類似 `Result::ok` 的方式來解決部分問題。它將 Entry 映射為更熟悉的 `Result`，同時自動將 Occupied 情況轉換為 `&mut V`。使用方式如下：

```
*map.entry(key).get().unwrap_or_else(|entry| entry.insert(0)) += 1;
```

```
map.entry(key).get().unwrap_or_else(|entry| entry.insert(vec![])).push(val);
```

這確實*更好一些*。不需要匯入任何東西，Occupied 情況已被處理，也更接近「只有一種做法」。然而這仍然相當繁瑣且晦澀。`get` 對於所做的事情幾乎沒有任何語義表達；`unwrap_or_else` 冗長且聽起來令人生畏；而 `VacantEntry` 字面上*只*支援 `insert`，因此還要呼叫它顯得多此一舉。

## 詳細設計

以下列兩個方法取代 `Entry::get`：

```
    /// Ensures a value is in the entry by inserting the default if empty, and returns
    /// a mutable reference to the value in the entry.
    pub fn or_insert(self, default: V) -> &'a mut V {
        match self {
            Occupied(entry) => entry.into_mut(),
            Vacant(entry) => entry.insert(default),
        }
    }

    /// Ensures a value is in the entry by inserting the result of the default function if empty,
    /// and returns a mutable reference to the value in the entry.
    pub fn or_insert_with<F: FnOnce() -> V>(self, default: F) -> &'a mut V {
        match self {
            Occupied(entry) => entry.into_mut(),
            Vacant(entry) => entry.insert(default()),
        }
    }
```

這使得以下寫法成為可能：

```
*map.entry(key).or_insert(0) += 1;
```

```
// vec![] doesn't even allocate, and is only 3 ptrs big.
map.entry(key).or_insert(vec![]).push(val);
```

```
let val = map.entry(key).or_insert_with(|| expensive(big, data));
```

看看這一切帶來的人體工學提升。*看看它*。這將我們進一步推向「唯一正確做法」的境地，因為這比完整的 `match` 或濫用 `Result` 都要明確、清晰且容易。初學者幾乎不需要完整學習 Entry API。他們可以先學習 `.entry(key).or_insert(value)` 這個慣用法，之後再逐漸進階到更複雜的用法。

哦，順帶一提，這整個 RFC 已經實作完成，`rust-lang/rust` 中所有的 `entry` 使用都已經過審查和更新：https://github.com/rust-lang/rust/pull/22930

## 缺點

以更多特定目的的方法取代了直接映射為 `Result` 的可組合性。基於 RFC 中所陳述的理由，這幾乎算不上是缺點。也許有人真的以某種特殊方式充分利用了 `Result` 的特性，但那很可能是對 API 的濫用。無論如何，對於 API 的使用者而言，`get` 方法是很容易自行撰寫的。

## 替代方案

繼續使用 `Result` 的平庸方式，或者完全放棄這個語法糖。這些才是真正比死亡更糟糕的命運。

## 未解決的問題

無。
