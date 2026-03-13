> 本文為 [RFC 0580](https://rust-lang.github.io/rfcs/0580-rename-collections.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-13
- RFC PR: [rust-lang/rfcs#580](https://github.com/rust-lang/rfcs/pull/580)
- Rust Issue: [rust-lang/rust#22479](https://github.com/rust-lang/rust/issues/22479)

## 摘要

重新命名（可能其中一個）標準集合型別，使名稱更一致。目前在所有方案中，將 `BinaryHeap` 改名為 `BinHeap` 是略微偏好的解決方案。

## 動機

在 /r/programming 的 [這則留言](http://www.reddit.com/r/programming/comments/2rvoha/announcing_rust_100_alpha/cnk31hf) 中，有人指出 Rust 的 std 集合型別命名不一致。這則留言出現在 Rust 1.0.0-alpha 的公告討論串中，特別是縮寫規則似乎不夠清晰。

目前的集合型別名稱（以及其完整形式）如下：

* `Vec` -> `Vector`
* `BTreeMap`
* `BTreeSet`
* `BinaryHeap`
* `Bitv` -> `BitVec` -> `BitVector`
* `BitvSet` -> `BitVecSet` -> `BitVectorSet`
* `DList` -> `DoublyLinkedList`
* `HashMap`
* `HashSet`
* `RingBuf` -> `RingBuffer`
* `VecMap` -> `VectorMap`

縮寫規則確實不夠明確。有時第一個單字被縮寫，有時是最後一個，也有些名稱完全不縮寫。`Bitv`、`BitvSet` 和 `DList` 乍看之下相當奇怪。這種不一致性是不理想的，因為 Rust 不應給人留下「一個有前途但標準集合命名慣例奇怪地不一致」的印象。

此外，值得注意的是，傳統上*環形緩衝區（ring buffer）*具有固定大小，但 Rust 的 `RingBuf` 並非如此。因此，最好將其重新命名為更清晰的名稱，以避免錯誤的假設和意外。

## 詳細設計

首先應建立一些通用的命名規則。

1. 至少在涉及縮寫時，維持模組層級的一致性。
2. 優先使用常見的縮寫。
3. 有疑問時，優先使用完整名稱而非縮寫。
4. 不要過於教條。

新的名稱如下：

* `Vec`
* `BTreeMap`
* `BTreeSet`
* `BinaryHeap`
* `Bitv` -> `BitVec`
* `BitvSet` -> `BitSet`
* `DList` -> `LinkedList`
* `HashMap`
* `HashSet`
* `RingBuf` -> `VecDeque`
* `VecMap`

應進行以下變更：

- 將 `Bitv`、`BitvSet`、`DList` 和 `RingBuf` 重新命名，並相應修改受影響的程式碼。
- 如有必要，將原始名稱重新定義為新名稱的別名，並標記為已棄用（deprecated）。經過一段過渡期後，完全移除原始名稱。

### 為何在有疑問時優先使用完整名稱？

命名規則不僅應適用於標準集合型別，也應適用於其他程式碼。透過在*有疑問時*優先使用完整名稱而非縮寫，較容易維持更高水準的命名一致性。因為給定一個完整名稱，可能有許多縮寫形式可供選擇，應該選擇哪個、為什麼？這很難以指南的形式寫下來。

例如，`BinaryBuffer` 這個名稱至少有三個令人信服的縮寫形式：`BinBuffer`/`BinaryBuf`/`BinBuf`。哪個最合適？很難說。但顯而易見的是，完整名稱 `BinaryBuffer` 並不是個糟糕的名稱。

然而，如果確實有令人信服的理由，就不應猶豫使用縮寫名稱。像 `BinBuffer/OctBuffer/HexBuffer` 這樣一系列名稱是非常自然的。此外，幾乎沒有人會認為 `AtomicallyReferenceCounted`（`Arc` 的完整名稱）是個好的型別名稱。

### 新名稱的優點：

- `Vec`：最常用的 Rust 集合型別名稱保持不變（以及延伸的 `VecMap`），因此變更範圍大幅縮小。`Vec` 是「優先使用完整名稱」規則的例外，因為它是 Rust *最重要*的集合型別。
- `BitVec`：`Bitv` 是 `BitVector` 非常不尋常的縮寫，但考慮到 `Vector` 被縮寫為 `Vec`，`BitVec` 是個好的縮寫。
- `BitSet`：技術上，`BitSet` 是 `BitVec(tor)` 的同義詞，但其名稱中包含 `Set`，可以被理解為底層位元陣列/向量的類集合「視圖（view）」，所以 `BitSet` 是個好名稱，不需要額外加 `v`。
- `LinkedList`：`DList` 並不能很清楚地表達其實際意義。`LinkedList` 不會太長（不像 `DoublyLinkedList`），而且它作為雙向鏈結串列遵循了 Java/C# 的傳統。
- `VecDeque`：這個名稱揭露了一些實作細節，並像 `HashSet` 一樣表明了其「介面」，同時也沒有 `RingBuf` 所帶有的「固定大小」含義。此外，`Deque` 通常比 `DoubleEndedQueue` 更為常見，因此顯然應該選擇前者。

## 缺點

- 這將對已標記為 `stable` 的標準集合型別造成重大破壞性變更。

## 替代方案

### A. 維持現狀：

如此一來，Rust 的標準集合型別將擁有一些奇怪的名稱，且沒有一致的命名規則。

### B. 同時將 `Vec` 重新命名為 `Vector`：

進而將 `Bitv` 改為 `BitVector`，`VecMap` 改為 `VectorMap`。

這意味著更大規模的破壞性變更。考慮到 `Vec` 是 Rust *最重要*的集合型別，我們可以在此為其設立例外。

### C. 將 `DList` 重新命名為 `DLinkedList`，而非 `LinkedList`：

這樣更清晰，但也因為使用了 `Doubly` 的單字母縮寫 `D`，而與其他名稱不一致。由於 Java/C# 也有雙向鏈結的 `LinkedList`，因此不必額外加上 `D`。

### D. 同時將 `BinaryHeap` 重新命名為 `BinHeap`。

`BinHeap` 也可能被解讀為 `BinomialHeap`，所以 `BinaryHeap` 在此是較好的名稱。

### E. 將 `RingBuf` 重新命名為 `RingBuffer`，或完全不重新命名 `RingBuf`。

這樣做無法阻止人們錯誤地假設 Rust 的 `RingBuf` 具有固定大小。

## 未解決的問題

無。
