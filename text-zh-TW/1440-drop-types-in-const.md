> 本文為 [RFC 1440](https://rust-lang.github.io/rfcs/1440-drop-types-in-const.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `drop_types_in_const`
- Start Date: 2016-01-01
- RFC PR: [rust-lang/rfcs#1440](https://github.com/rust-lang/rfcs/pull/1440)
- Rust Issue: [rust-lang/rust#33156](https://github.com/rust-lang/rust/issues/33156)

## 摘要
[summary]: #summary

允許在 `static` 項目、`const` 項目以及 `const` 函式中使用具有解構子（destructor）的型別。

## 動機
[motivation]: #motivation

部分集合型別在建構為空時不會配置任何記憶體（最明顯的例子是 `Vec`）。隨著讓記憶體洩漏成為安全行為的改動，對於含有解構子的 `static` 或 `const` 項目的限制，已不再需要作為硬性錯誤（hard error）存在——因為這些解構子可能永遠不會執行，這在語義上是安全且被接受的。

允許在 `const` 函式中直接使用具有解構子的型別，或將其儲存於 `static` 或 `const` 中，將可消除對全域變數進行執行期初始化的需求。

## 詳細設計
[design]: #detailed-design

- 取消對在 `static` 或 `const` 項目中使用具有解構子之型別的限制。
  - 包含 Drop 型別的 `static` 在程式／執行緒結束時不會執行解構子。
  - 包含 Drop 型別的 `const` _會_ 在程式中適當的位置執行解構子。
  - （可選擇性地加入 lint，警告可能發生資源洩漏的情況）
- 允許在常數運算式（constant expression）中實例化具有解構子的結構體。
- 允許 `const fn` 回傳具有解構子的型別。
- 禁止在編譯期常數求值過程中需要執行解構子的常數運算式（例如：在 `const fn` 中呼叫 `drop(foo)`）。

### 範例

假設 `RwLock` 和 `Vec` 都有 `const fn new` 方法，以下範例即可行，且可避免執行期的有效性檢查。

```rust
/// Logging output handler
trait LogHandler: Send + Sync {
    // ...
}
/// List of registered logging handlers
static S_LOGGERS: RwLock<Vec< Box<LogHandler> >> = RwLock::new( Vec::new() );

/// Just an empty byte vector.
const EMPTY_BYTE_VEC: Vec<u8> = Vec::new();
```

不允許的程式碼

```rust
static VAL: usize = (Vec::<u8>::new(), 0).1;	// The `Vec` would be dropped

const fn sample(_v: Vec<u8>) -> usize {
	0	// Discards the input vector, dropping it
}
```

## 缺點
[drawbacks]: #drawbacks

`static` 項目的解構子（依設計）不會執行，因此當某個型別的解構子對程式外部有副作用時（例如：RAII 暫存資料夾的 handle，在 drop 時會刪除該資料夾），可能導致非預期的行為。不過，這種情況已可透過 `lazy_static` crate 發生。

`const` 項目的解構子 _會_ 在每個使用該 `const` 項目的位置執行。若某個 `const` 項目從未被使用，其解構子也永遠不會執行。這些行為可能出乎意料。

## 替代方案
[alternatives]: #alternatives

- 可改用對原始指標（raw pointer）進行執行期初始化的方式（如同 `lazy_static` crate 目前在 stable 上的做法）。
- 在 nightly 版本上，可利用 `static` 與 `UnsafeCell<Option<T>>` 相關的一個 bug 來消除動態配置。
  - 以上兩種替代方案都需要執行期初始化，且在後續存取時會產生額外的檢查開銷。
- 物件的洩漏問題可透過支援 C++ 風格的 `.dtors` 來解決。
  - 此方案並不理想，因為它會在解構子執行順序上引入混淆。

## 未解決問題
[unresolved]: #unresolved-questions

- 待定
