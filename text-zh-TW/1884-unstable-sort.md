> 本文為 [RFC 1884](https://rust-lang.github.io/rfcs/1884-unstable-sort.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `sort_unstable`
- Start Date: 2017-02-03
- RFC PR: [rust-lang/rfcs#1884](https://github.com/rust-lang/rfcs/pull/1884)
- Rust Issue: [rust-lang/rust#40585](https://github.com/rust-lang/rust/issues/40585)

## 摘要
[summary]: #summary

在 libcore 中加入非穩定排序（unstable sort）。

## 動機
[motivation]: #motivation

目前在 libstd 中唯一的排序函式是 `slice::sort`。它是穩定排序（stable sort），會配置額外記憶體，且在 `#![no_std]` 環境中無法使用。

這個排序函式是穩定的，這是一個良好但保守的預設選擇。然而，穩定性在實際應用中鮮少是必要的特性，排序演算法的其他特性，例如更高的效能或更低的記憶體開銷，通常更為實用。

在 libcore 中提供一個高效能、不配置記憶體的非穩定排序函式，可以滿足這些需求。目前 Rust 並未將此作為內建功能（只有 crate 提供），這對系統程式語言來說並不尋常。

**問：什麼是穩定性？**<br>
答：若排序函式不會重新排列相等元素的相對順序，則稱為穩定排序。例如：
```rust
let mut orig = vec![(0, 5), (0, 4)];
let mut v = orig.clone();

// Stable sort preserves the original order of equal elements.
v.sort_by_key(|p| p.0);
assert!(orig == v); // OK!

/// Unstable sort may or may not preserve the original order.
v.sort_unstable_by_key(|p| p.0);
assert!(orig == v); // MAY FAIL!
```

**問：穩定性在何時有用？**<br>
答：不太常見。典型的例子是在互動式 GUI 表格中對欄位排序。例如你想依欄位 X 排序列，並以欄位 Y 打破同分情況，因此先點擊欄位 Y 再點擊欄位 X。這是穩定性重要的使用場景。

**問：能用非穩定排序實現穩定排序嗎？**<br>
答：可以。如果我們將 `[T]` 轉換為 `[(T, usize)]`，將每個元素與其索引配對，然後執行非穩定排序，最後移除索引，結果將等同於穩定排序。

**問：為什麼 `slice::sort` 是穩定的？**<br>
答：因為穩定性是個良好的預設值。程式設計師可能在未查閱文件確認穩定與否的情況下呼叫排序函式。假設穩定性是直覺的，因此若 `slice::sort` 執行非穩定排序可能會造成不愉快的意外。
請參閱這個[故事](https://web.archive.org/web/20181006113551/https://medium.com/@topLayoutGuide/a-swift-sorting-problem-e0ebfc4e46d4)作為範例。

**問：為什麼 `slice::sort` 需要配置記憶體？**<br>
答：雖然可以實作不配置記憶體的穩定排序，但速度會慢得多。

**問：為什麼 `slice::sort` 與 `#![no_std]` 不相容？**<br>
答：因為它需要配置額外記憶體。

**問：非穩定排序能快多少？**<br>
答：使用 [pdqsort][stjepang-pdqsort]（一種非穩定排序實作）對 1000 萬個 64 位元整數排序，比使用 `slice::sort` **快 45%**。
詳細的基準測試在[這裡](https://web.archive.org/web/20170316050341/https://github.com/stjepang/pdqsort#extensive-benchmarks)。

**問：非穩定排序能從記憶體配置中受益嗎？**<br>
答：一般而言不行。電腦科學中沒有基本原則支持這一點，且實際上也從未出現過此情況。零配置與非穩定性是相輔相成的。

## 詳細設計
[design]: #detailed-design

API 將由三個函式組成，以對應 libstd 中現有的排序函式：

1. `core::slice::sort_unstable`
2. `core::slice::sort_unstable_by`
3. `core::slice::sort_unstable_by_key`

相比之下，C++ 有 `std::sort` 和 `std::stable_sort` 兩個函式，預設方向相反。

#### 介面

```rust
pub trait SliceExt {
    type Item;

    // ...

    fn sort_unstable(&mut self)
        where Self::Item: Ord;

    fn sort_unstable_by<F>(&mut self, compare: F)
        where F: FnMut(&Self::Item, &Self::Item) -> Ordering;

    fn sort_unstable_by_key<B, F>(&mut self, mut f: F)
        where F: FnMut(&Self::Item) -> B,
              B: Ord;
}
```

#### 範例

```rust
let mut v = [-5i32, 4, 1, -3, 2];

v.sort_unstable();
assert!(v == [-5, -3, 1, 2, 4]);

v.sort_unstable_by(|a, b| b.cmp(a));
assert!(v == [4, 2, 1, -3, -5]);

v.sort_unstable_by_key(|k| k.abs());
assert!(v == [1, 2, -3, 4, -5]);
```

#### 實作

提議的實作可在 [pdqsort][stjepang-pdqsort] crate 中找到。

**問：為什麼選擇這個特定的排序演算法？**<br>
答：首先，讓我們分析其他語言使用的非穩定排序演算法：

* C：快速排序（quicksort）
* C++：introsort
* D：introsort
* Swift：introsort
* Go：introsort
* Crystal：introsort
* Java：雙軸快速排序（dual-pivot quicksort）

最流行的排序演算法無疑是 introsort。Introsort 是快速排序的一種實作，它限制了遞迴深度。一旦深度超過 `2 * log(n)`，就切換到堆積排序（heapsort）以保證 `O(n log n)` 的最壞情況。這種方法兼具兩種演算法的優點：快速排序的優異平均效能，以及堆積排序的優異最壞情況效能。

Java（指的是 `Arrays.sort`，而非 `Collections.sort`）使用雙軸快速排序。這是快速排序的一種改進，選擇兩個軸進行更細粒度的分區，在實際應用中提供更好的效能。

Introsort 的近期改進是 [pattern-defeating quicksort][orlp-pdqsort]，在常見情況下速度大幅提升。pdqsort 使用的關鍵技巧之一是 [BlockQuicksort][blockquicksort] 論文中描述的區塊分區（block partitioning）。這個演算法尚未被任何程式語言的標準函式庫內建，但已有計劃將其納入某些 C++ 實作中。

在所有這些演算法中，pdqsort 是明顯的贏家。一些基準測試可在[這裡](https://web.archive.org/web/20170316050341/https://github.com/stjepang/pdqsort#a-simple-benchmark)找到。

**問：`slice::sort` 有時會比 pdqsort 更快嗎？**<br>
答：有，存在少數情況下它更快。例如，如果切片（slice）由數個預先排序的序列依次串接而成，則 `slice::sort` 很可能更快。另一個情況是使用代價較高的比較函式時，例如對字串排序。`slice::sort` 非常善於優化比較次數，而 pdqsort 則以稍多的比較次數換取較少的記憶體寫入。除此之外，`slice::sort` 通常應該比 pdqsort 慢。

**問：基數排序（radix sort）呢？**<br>
答：基數排序通常對切片中的模式視而不見。它對完全隨機和部分排序的情況處理方式相同。雖然可能透過結合其他技術加以改進，但這並不簡單。此外，基數排序與基於比較的排序不相容，使其成為通用 API 的尷尬選擇。在此之上，它甚至並未比 pdqsort 快多少。

## 教學方式
[how-we-teach-this]: #how-we-teach-this

穩定性（stability）是個令人困惑且含義豐富的術語。函式 `slice::sort_unstable` 可能被誤解為具有不穩定 API 的函式。也就是說，對於「非穩定排序」沒有更不令人困惑的替代說法。文件應清楚說明「穩定」和「非穩定」的含義。

`slice::sort_unstable` 將在 `slice::sort` 的文件中被提及，作為更快速、不配置記憶體的替代方案。`slice::sort_unstable` 的文件也必須清楚說明它保證不進行記憶體配置。

## 缺點
[drawbacks]: #drawbacks

排序演算法的程式碼量將增加，需要審查的程式碼也會增多。

發現 `slice::sort` 在某些情況下比 `slice::sort_unstable` 更快可能令人驚訝。然而，這些特殊情況可以在文件中加以說明。

## 替代方案
[alternatives]: #alternatives

對基本整數進行排序時，非穩定排序與穩定排序無法區分。可以對 `slice::sort` 進行特化，在此情況下回退到 `slice::sort_unstable`。這在大多數情況下能改善基本整數的效能，但針對不同型別以不同演算法進行修補，會使效能更加不一致且難以預測。

非穩定排序保證不配置記憶體。除了命名為 `slice::sort_unstable` 之外，也可以命名為 `slice::sort_noalloc` 或 `slice::sort_unstable_noalloc`。這可能略微提高清晰度，但感覺更加不自然。

非穩定排序也可以作為獨立 crate 提供，而非納入標準函式庫。然而，其他每種系統程式語言的標準函式庫中都有快速的非穩定排序，Rust 為何不應該也有？

## 未解決的問題
[unresolved]: #unresolved-questions

無。

[orlp-pdqsort]: https://github.com/orlp/pdqsort
[stjepang-pdqsort]: https://web.archive.org/web/20170316050341/https://github.com/stjepang/pdqsort
[blockquicksort]: https://drops.dagstuhl.de/opus/volltexte/2016/6389/pdf/LIPIcs-ESA-2016-38.pdf
