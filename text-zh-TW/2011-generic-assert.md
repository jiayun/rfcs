> 本文為 [RFC 2011](https://rust-lang.github.io/rfcs/2011-generic-assert.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `generic_assert`
- Start Date: 2017-05-24
- RFC PR: [rust-lang/rfcs#2011](https://github.com/rust-lang/rfcs/pull/2011)
- Rust Issue: [rust-lang/rust#44838](https://github.com/rust-lang/rust/issues/44838)

## 摘要
[summary]: #summary

讓 `assert!` 巨集能識別更多運算式（利用程序式巨集的能力），並擴展除錯輸出的可讀性。

## 動機
[motivation]: #motivation

雖然 clippy 會警告應該以 `assert_eq!` 取代的 `assert!` 用法，但進行遷移相當麻煩。

C++ 的單元測試框架如 [Catch](https://github.com/philsquared/Catch) 已透過使用巨集實現了很好的訊息輸出效果。

## 詳細設計
[design]: #detailed-design

我們將解析 AST 並依運算子拆解（排除 `.`（點，成員存取運算子））。函式呼叫和括號包圍的區塊視為一個整體，不會被展開。確切的展開規則應在實作時決定，此處僅提供範例供參考。

斷言失敗時，運算式本身會被字串化，並另起一行輸出中間值。這些值應以 `Debug` 方式輸出，若下列條件不符則退回純文字輸出：
- 該型別未實作 `Debug`。
- 該運算子為非比較運算子（即 `std::ops` 中的運算子），且型別（可能也是參考）未實作 `Copy`。

為確保不產生副作用（例如對 `Iterator` 呼叫兩次 `next()`），每個值應儲存為暫時變數，並在斷言失敗時輸出。

新的斷言訊息可能產生較長的程式碼，在 release 建置中可能會簡化（若基準測試確認存在效能下降）。

### 範例

以下範例純粹供參考，實作者可自由更改規則。

```rust
let a = 1;
let b = 2;
assert!(a == b);
```

```
thread '<main>' panicked at 'assertion failed:
Expected: a == b
With expansion: 1 == 2'
```

加法運算子：

```rust
let a = 1;
let b = 1;
let c = 3;
assert!(a + b == c);
```

```
thread '<main>' panicked at 'assertion failed:
Expected: a + b == c
With expansion: 1 + 1 == 3'
```

僅有布林值：
```rust
let v = vec![0u8;1];
assert!(v.is_empty());
```

```
thread '<main>' panicked at 'assertion failed:
Expected: v.is_empty()'
```

短路求值：
```rust
assert!(true && false && true);
```

```
thread '<main>' panicked at 'assertion failed:
Expected: true && false && true
With expansion: true && false && (not evaluated)'
```

括號區塊：
```rust
let a = 1;
let b = 1;
let c = 3;
assert!({a + b} == c);
```

```
thread '<main>' panicked at 'assertion failed:
Expected: {a + b} == c
With expansion: 2 == 3'
```

退回純文字：
```rust
let a = NonDebug{};
let b = NonDebug{};
assert!(a == b);
```
```
thread '<main>' panicked at 'assertion failed:
Expected: a == b
With expansion: (a) == (b)'
```


## 如何教學
[how-we-teach-this]: #how-we-teach-this

- 將文件（以及可選的編譯器原始碼）移植為使用 `assert!`。
- 將舊有巨集（`assert_{eq,ne}!`）標記為已棄用。

## 缺點
[drawbacks]: #drawbacks

- 這將產生大量棄用警告，使用者需付出遷移成本。不過，只要不移除已棄用的巨集，這並不意味著向後不相容。
- 由於在堆疊（或暫存器）上建立更多暫時變數，複雜運算式可能存在效能退化的風險。若透過基準測試確認有明顯影響，應在 release 建置中採用某種替代實作。

## 替代方案
[alternatives]: #alternatives

- 曾考慮透過 `macro_rules!` 定義，但遞迴巨集常會達到遞迴限制。
- 曾考慮對運算子取反（`!=` 改為 `==`），但並非所有型別都支援全序排列，因此不適用於所有情況。

## 未解決的問題
[unresolved]: #unresolved-questions

以下問題應在實作過程中確定。

### 錯誤訊息
- 是否應將 AST 以格式化形式輸出？
- 如何處理多行運算式？

### 運算子
- 是否應處理非比較運算子？
