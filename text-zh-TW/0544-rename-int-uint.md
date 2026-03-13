> 本文為 [RFC 0544](https://rust-lang.github.io/rfcs/0544-rename-int-uint.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-12-28
- RFC PR #: [rust-lang/rfcs#544](https://github.com/rust-lang/rfcs/pull/544)
- Rust Issue #: [rust-lang/rust#20639](https://github.com/rust-lang/rust/issues/20639)

## 摘要

本 RFC 提議將指標大小的整數型別 `int/uint` 重新命名，以避免誤解與誤用。經過廣泛的社群討論以及本 RFC 數次修訂後，最終選定的名稱為 `isize/usize`。

## 動機

目前，Rust 定義了兩種[與機器相關的整數型別](http://doc.rust-lang.org/reference.html#machine-dependent-integer-types) `int/uint`，其位元數與目標平台的指標型別相同。這兩種型別用於多種用途：索引、計數、大小、偏移量等。

問題在於，`int/uint` *看起來*像是預設整數型別，但指標大小的整數並不適合作為預設型別，因此有必要阻止人們過度使用它們。

而且，相當普遍的看法是，阻止其使用的最佳方式就是重新命名。

先前最新的重新命名嘗試 [RFC PR 464](https://github.com/rust-lang/rfcs/pull/464) 已遭拒絕。（本 RFC 的部分內容基於該 RFC。）[A tale of two's complement](http://discuss.rust-lang.org/t/a-tale-of-twos-complement/1062) 陳述了以下原因：

- 更改名稱將影響每一個曾經撰寫的 Rust 程式。
- 調整指南和教學在幫助人們選擇正確型別方面同樣有效。
- 所有建議的替代名稱都有嚴重的缺點。

然而：

Rust 過去和現在都正在進行相當多的破壞性變更。儘管 `int/uint` 的重新命名將「打破整個世界」，但這並非前所未有，而且主要是「搜尋與取代」的工作。此外，可以提供一個過渡期，在此期間 `int/uint` 可以被棄用，而新名稱可以有時間取代它們。因此，「避免打破整個世界」不應該阻止重新命名。

`int/uint` 有悠久的傳統作為預設整數型別名稱，因此程式設計師*將*被誘使在 Rust 中使用它們，即使是有經驗的人，無論文件怎麼說。`int/uint` 在 Rust 中的語義與許多其他主流語言中的語義相當不同。更糟糕的是，深受 Rust 影響的 Swift 程式語言，擁有 `Int/UInt` 型別，其語義與 Rust 的 `int/uint` *幾乎*相同，但它*積極鼓勵*程式設計師盡可能使用 `Int`。來自 [Swift 程式設計語言](https://developer.apple.com/library/prerelease/ios/documentation/Swift/Conceptual/Swift_Programming_Language/TheBasics.html#//apple_ref/doc/uid/TP40014097-CH5-ID319)：

> Swift provides an additional integer type, Int, which has the same size as the current platform's native word size: ...

> Swift also provides an unsigned integer type, UInt, which has the same size as the current platform's native word size: ...

> Unless you need to work with a specific size of integer, always use Int for integer values in your code. This aids code consistency and interoperability.

> Use UInt only when you specifically need an unsigned integer type with the same size as the platform's native word size. If this is not the case, Int is preferred, even when the values to be stored are known to be non-negative.

因此，新手很可能會來到 Rust，期望 `int/uint` 是偏好的整數型別，*即使他們知道這些是指標大小的型別*。

不重新命名 `int/uint` 違反了最少驚訝原則，且對新手不友善。

在 [RFC PR 464](https://github.com/rust-lang/rfcs/pull/464) 被拒絕之前，社群大體上已確定了兩對候選名稱：`imem/umem` 和 `iptr/uptr`。如先前討論所述，這些名稱有一些難以接受的缺點。（詳情請參閱 [A tale of two's complement](http://discuss.rust-lang.org/t/a-tale-of-twos-complement/1062) 及相關討論。）

本 RFC 最初提議了一對新的替代名稱 `intx/uintx`。

然而，鑒於對本 RFC 先前修訂版本的討論，以及 [Restarting the `int/uint` Discussion](http://discuss.rust-lang.org/t/restarting-the-int-uint-discussion/1131) 中的討論，本 RFC 作者（@CloudiDust）現在認為 `intx/uintx` 並不理想。相反，應該從其他替代方案中選擇一對。最終選定的名稱為 `isize/usize`。

## 詳細設計

- 將 `int/uint` 重新命名為 `isize/usize`，並以其本身作為字面量後綴。
- 更新程式碼和文件，使指標大小的整數更嚴格地用於其預期用途。提供棄用期以進行這些更新。

`usize` 的實際使用：

```rust
fn slice_or_fail<'b>(&'b self, from: &usize, to: &usize) -> &'b [T]
```

關於使用哪些字面量後綴，有不同的看法。以下章節將討論各種替代方案。

### 選擇字面量後綴：

#### `isize/usize`：

* 優點：與型別名稱相同，與其他整數基本型別高度一致。
* 缺點：對某些人來說作為後綴太長，且可能過於突出。不過，阻止人們過度使用 `isize/usize` 正是本 RFC 的目的。而如果不被過度使用，這在實際上就不會是個問題。

#### `is/us`：

* 優點：作為後綴相當簡潔。
* 缺點：它們是實際的英文單字，`is` 在許多程式語言中是關鍵字，而 `us` 是 "unsigned"（丟失資訊）或 "microsecond"（誤導）的縮寫。此外，`is/us` 可能*過於*簡短（比 `i64/u64` 還短）且*過於*好用，這可能是個問題。

注意：無論最終選擇哪種後綴，將 `is` 保留為關鍵字可能是有益的，但這超出了本 RFC 的範疇。

#### `iz/uz`：

* 優缺點：與 `is/us` 類似，只是 `iz/uz` 不是實際的單字，這是額外的優點。然而，`iz/uz` 是 `isize/usize` 的縮寫這一點可能不夠直觀。

#### `i/u`：

* 優點：非常簡潔。
* 缺點：它們*過於*簡潔，並帶有「預設整數型別」的含義，這是不理想的。

#### `isz/usz`：

* 優點：介於 `isize/usize` 和 `is/us` 之間的折衷，既不太長也不太短。它們不是實際的英文單字，且很明顯是 `isize/usize` 的縮寫。
* 缺點：並非所有人都喜歡 `isz/usz` 的外觀，但這對所有候選名稱都適用。

經過社群討論後，認為直接使用 `isize/usize` 作為後綴是合適的選擇，無需引入其他後綴。

### `isize/usize` 的優點：

- 名稱指示了其常見的使用情境（容器大小/索引/偏移量），因此人們會知道在哪裡使用它們，而不是到處過度使用。
- 名稱遵循了所有其他基本整數型別（如 `i32/u32`）所使用的 `i/u + {後綴}` 模式。
- 名稱對新手友善，相比幾乎所有其他替代方案都更具熟悉感優勢。
- 名稱賞心悅目。

請參閱**替代方案 B 至 L**，了解已被拒絕的 `isize/usize` 替代方案。

## 缺點

### 重新命名的一般性缺點：

- 重新命名 `int`/`uint` 需要更改大量現有程式碼。另一方面，這是修復整數可攜性錯誤的絕佳機會。

### `isize/usize` 的缺點：

- 名稱未能指示型別的精確語義——*指標大小的整數*。（而且它們並未盡可能忠實地遵循 `i32/u32` 的模式，因為 `32` 表示型別的確切大小，但 `isize/usize` 中的 `size` 在這方面是模糊的。）
- 名稱偏向於型別的某些使用情境而非其他情境。
- 名稱讓人聯想到 C 的 `ssize_t/size_t`，但 `isize/usize` 與 C 型別的語義並不完全相同。

熟悉度在這裡是把雙刃劍。選擇 `isize/usize` 並非因為它們是完美的，而是因為它們在語義準確性、熟悉度和程式碼可讀性之間取得了良好的折衷。有了良好的文件，這裡列出的缺點在實際上可能不會造成太大影響，而熟悉度與可讀性的組合優勢超過了所有這些缺點。

## 替代方案

### A. 維持現狀：

從長遠來看可能有害，尤其是當至少有一個（未來的？）知名語言（受 Rust 啟發）採取與 Rust 相反立場的情況下。

以下替代方案各有不同的取捨，選擇哪個相當主觀。但它們都比維持現狀要好。

### B. `iptr/uptr`：

- 優點：「指標大小的整數」，正是它們的本質。
- 缺點：C/C++ 有 `intptr_t/uintptr_t`，這些通常*只*用於儲存轉型後的指標值。我們不希望人們將 Rust 型別與 C/C++ 型別混淆，因為 Rust 的型別有更典型的使用情境。此外，人們可能會疑惑為什麼所有資料結構的方法簽名中都有「指標」。除了「看起來奇怪」這個方面，名稱可能在那裡帶有錯誤的「指標操作和不安全的東西」含義，因為 `ptr` 在安全的 Rust 程式碼中通常不常見。

在以下程式碼片段中：

```rust
fn slice_or_fail<'b>(&'b self, from: &uptr, to: &uptr) -> &'b [T]
```

感覺像是在操作指標，而非整數。

### C. `imem/umem`：

最初提議時，`mem`/`m` 被解釋為「記憶體數字」（參見 @1fish2 在 [RFC PR 464](https://github.com/rust-lang/rfcs/pull/464) 中的評論）：

> `imem`/`umem` are "memory numbers." They're good for indexes, counts, offsets, sizes, etc. As memory numbers, it makes sense that they're sized by the address space.

然而這種解釋似乎模糊且不太具有說服力，特別是當 Rust 中所有其他整數型別都以「`i`/`u` + `{大小}`」模式精確命名，沒有任何「間接性」時。所謂「記憶體大小」究竟是什麼？不過事實上，它們可以被解釋為**_mem_ory-pointer-sized（記憶體指標大小）**，就像 `ptr` 一樣，是精確的大小說明符。

- 優點：主流語言中不存在具有類似名稱的型別，因此人們不會做出錯誤的假設。
- 缺點：`mem` -> *記憶體指標大小* 顯然不如 `ptr` -> *指標大小* 那麼直觀。對不熟悉的人來說可能會讓新手對 Rust 望而卻步。

此外，對某些人而言，`imem/umem` 無論如何解釋都不像整數，尤其在某些情況下。在以下程式碼片段中：

```rust
fn slice_or_fail<'b>(&'b self, from: &umem, to: &umem) -> &'b [T]
```

`umem` 在這裡仍然感覺像是一個指標式的結構（從「某個記憶體」到「另一個記憶體」），即使其名稱中沒有 `ptr`。

### D. `intp/uintp` 和 `intm/uintm`：

替代方案 B 和 C 的變體。不同之處在於它們強調 `int` 或 `uint` 部分，而非 `ptr` 或 `mem` 部分。

如果知道在哪裡分割單字，它們比 `iptr/uptr` 或 `imem/umem` 更像整數。

問題在於它們並非嚴格遵循 `i/u + {大小}` 的模式，長度不一，而且更常用的型別 `uintp`（`uintm`）有更長的名稱。當然，這個問題在 `int/uint` 中已經存在，但那兩個是每個人都熟悉的名稱。

因此它們可能不如 `iptr/uptr` 或 `imem/umem` 那麼美觀。

```rust
fn slice_or_fail<'b>(&'b self, from: &uintm, to: &uintm) -> &'b [T]
fn slice_or_fail<'b>(&'b self, from: &uintp, to: &uintp) -> &'b [T]
```

### E. `intx/uintx`：

本 RFC 最初提議的名稱，其中 `x` 表示「未知/可變/平台相關」。

它們與 `intp/uintp` 和 `intm/uintm` 存在相同的問題，而且*另外*還不夠具體。畢竟還有其他種類的平台相關整數型別（如暫存器大小的型別），那麼哪些才是 `intx/uintx`？

### F. `idiff/usize`：

`isize` 有個問題：它很可能讓人聯想到 C/C++ 的 `ssize_t`。但 `ssize_t` 是 POSIX 標準中的型別，而非 C/C++ 標準，且根據 POSIX，*並非用於索引偏移量*。C99 中表示索引偏移量的正確型別是 `ptrdiff_t`，因此對於表示偏移量的型別，`idiff` 可能是更好的名稱。

然而，`isize/usize` 具有對稱性的優勢，而且最終即使有像 `idiff` 這樣的名稱，`idiff` 與 `ptrdiff_t` 之間仍然存在某些語義不匹配。此外，對於儲存轉型後的指標值，名為 `isize` 的型別比名為 `idiff` 的型別更合適。（儘管兩者都輸給了 `iptr`。）

### G. `iptr/uptr` *和* `idiff/usize`：

將 `int/uint` 重新命名為 `iptr/uptr`，並以 `idiff/usize` 作為別名並用於容器方法簽名。

這是為了解決「未涵蓋足夠多使用情境」的問題。乍看之下兩全其美。

`iptr/uptr` 將用於儲存轉型後的指標值，而 `idiff/usize` 將分別用於偏移量和大小/索引。

`iptr/uptr` 和 `idiff/usize` 甚至可以被視為不同的型別，以防止人們意外混用。

這將使 Rust 型別名稱與標準 C99 型別名稱相當接近，從熟悉度的角度來看可能是個加分項。

然而，這種設置會帶來兩組具有相同底層表示的型別。C 區分 `size_t`/`uintptr_t`/`intptr_t`/`ptrdiff_t` 不僅因為它們在不同情況下使用，還因為這四種型別在某些架構上可能具有*彼此*潛在不同的表示。Rust 假設平坦記憶體位址空間，且其 `int/uint` 型別在嚴格遵循 C 標準的情況下，與任何 C 型別都沒有完全相同的語義。

因此，即使引入四個名稱也無法解決「無法表達型別精確語義」的問題。Rust 根本不需要，也*不應該*區分 `iptr/idiff` 和 `uptr/usize`，這樣做將帶來很多混亂，而收益卻非常可疑。

### H. `isiz/usiz`：

`isize/usize` 的一對變體。本作者認為，缺少的那個 `e` 可能足以警告人們這些不是帶有「Rust 化」名稱的 `ssize_t/size_t`。但同時，`isiz/usiz` 大致上保留了 `isize/usize` 的熟悉感。

然而，`isiz/usiz` 仍然隱藏了型別的實際語義，而且從一個單字中省略僅僅一個字母確實感覺太過取巧。

```rust
fn slice_or_fail<'b>(&'b self, from: &usiz, to: &usiz) -> &'b [T]
```

### I. `iptr_size/uptr_size`：

名稱非常清楚地表達了語義，但也不規則、太長且格格不入。

```rust
fn slice_or_fail<'b>(&'b self, from: &uptr_size, to: &uptr_size) -> &'b [T]
```

### J. `iptrsz/uptrsz`：

語義清晰，但仍然有點太長（雖然比 `iptr_size/uptr_size` 好），且 `ptr` 部分仍然有些令人擔憂（雖然比 `iptr/uptr` 少得多）。另一方面，「有點太長」在這裡可能不是缺點。

```rust
fn slice_or_fail<'b>(&'b self, from: &uptrsz, to: &uptrsz) -> &'b [T]
```

### K. `ipsz/upsz`：

現在（且僅在現在，這正是問題所在）才清楚這對替代方案的來源。

通過將 `ptr` 縮短為 `p`，`ipsz/upsz` 不再以任何方式強調「指標」部分。相反，`sz` 或「大小」部分（相對地）被強調。有趣的是，`ipsz/upsz` 看起來與 `isiz/usiz` 相似。

因此，這對名稱實際上既反映了「指標大小整數」的精確語義，也反映了它們通常用於「大小」的事實。然而，

```rust
fn slice_or_fail<'b>(&'b self, from: &upsz, to: &upsz) -> &'b [T]
```

`ipsz/upsz` 走得太遠了。沒有文件的情況下，它們完全無法理解。許多人理所當然地不喜歡字母湯。這裡唯一的優點是，沒有人很可能認為自己在操作指標。`iptrsz/uptrsz` 在可理解性方面更勝一籌。

### L. 其他：

本 RFC 未涵蓋的其他替代方案。詳情請參閱本 RFC 的評論和 [RFC PR 464](https://github.com/rust-lang/rfcs/pull/464)。

## 未解決的問題

無。關於 Rust 一般整數型別政策的必要決定已在 [Restarting the `int/uint` Discussion](http://discuss.rust-lang.org/t/restarting-the-int-uint-discussion/1131) 中做出。

## 歷史

由 [RFC 573][573] 修訂，將後綴從 `is` 和 `us` 更改為
`isize` 和 `usize`。此修訂的追蹤 issue 為
[rust-lang/rust#22496](https://github.com/rust-lang/rust/issues/22496)。

[573]: https://github.com/rust-lang/rfcs/pull/573
