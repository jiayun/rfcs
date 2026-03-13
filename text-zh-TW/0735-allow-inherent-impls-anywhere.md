> 本文為 [RFC 0735](https://rust-lang.github.io/rfcs/0735-allow-inherent-impls-anywhere.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-02-19
- RFC PR: [rust-lang/rfcs#735](https://github.com/rust-lang/rfcs/pull/735)
- Rust Issue: [rust-lang/rust#22563](https://github.com/rust-lang/rust/issues/22563)

## 摘要

允許在型別定義所在模組以外的地方撰寫固有實作（inherent implementations），實際上是撤銷 [RFC PR 155](https://github.com/rust-lang/rfcs/pull/155) 的限制。

## 動機

當初禁止此類 `impl` 區塊的主要動機，在於實作細節上需要建立假模組（fake modules）以解析 `Type::method`，而這只有在 `struct Type` 或 `enum Type` 與 `impl Type {...}` 定義於同一模組時才能正確運作。這套舊機制已被 UFCS 所取代——UFCS 會將 `Type::method` 展開為 `<Type>::method`，並改以基於型別的方法查找方式進行，路徑解析不再需要了解固有 `impl` 的存在——這一切都由 [rust-lang/rust#22172](https://github.com/rust-lang/rust/pull/22172) 實作完成。

除了使先前 RFC 的動機失效之外，處理受限固有 `impl` 的問題也值得一提：它會導致非 DRY 的單一用途擴充 trait，最嚴重的案例是 libsyntax 中的 `AstBuilder`，其中有將近 300 行多餘的方法定義。

## 詳細設計

移除現有限制，只要求 `impl` 的 `Self` 型別定義於同一個 crate 中即可。這允許將方法移至其他模組：

```rust
struct Player;

mod achievements {
    struct Achievement;
    impl Player {
        fn achieve(&mut self, _: Achievement) {}
    }
}
```

## 缺點

有人提到，一致性以及透過查看型別定義所在模組來輕鬆找到方法定義，是這項限制的優點。然而，trait 的 `impl` 早已存在同樣的問題，而單一用途的擴充 trait 可以說更糟糕。

## 替代方案

- 維持現狀。考量到我們已不再受限於實作細節，這似乎令人不滿意。

- 我們可以更進一步，允許為任何能在 crate 外部實作 trait 的型別新增固有方法：
  ```rust
  struct Point<T> { x: T, y: T }
  impl<T: Float> (Vec<Point<T>>, T) {
      fn foo(&mut self) -> T { ... }
  }
  ```

  此實作將重用與 trait `impl` 相同的一致性規則（coherence rules），並且在查找方法時，「型別定義到 impl」的對應表將被替換為從方法名稱到包含該方法的 `impl` 集合的對應表。

  *從技術上來說*，我不知道有任何公式能將固有方法限制在同一 crate 中的使用者自訂型別，而且這項額外支援的實作可能相當直接，不會帶來任何複雜性。不過我試圖呈現整體情況以避免未來的問題——儘管我並未察覺有任何向下相容性的問題，或任何與編譯器內部實作相關的問題。

## 未解決的問題

無。
