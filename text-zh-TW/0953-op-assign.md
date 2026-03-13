> 本文為 [RFC 0953](https://rust-lang.github.io/rfcs/0953-op-assign.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：op_assign
- 開始日期：2015-03-08
- RFC PR：[rust-lang/rfcs#953](https://github.com/rust-lang/rfcs/pull/953)
- Rust Issue：[rust-lang/rust#28235](https://github.com/rust-lang/rust/issues/28235)

## 摘要

新增 `[Op]Assign` 特徵家族，以允許多載如 `a += b` 的賦值運算。

## 動機

我們已經允許使用者多載二元運算，讓他們多載賦值版本是下一個合理的步驟。此外，這種語法糖對於讓數學函式庫更易於使用非常重要。

## 詳細設計

將以下 **不穩定的** 特徵加入 libcore 並在 libstd 中重新匯出：

```
// `+=`
#[lang = "add_assign"]
trait AddAssign<Rhs=Self> {
    fn add_assign(&mut self, Rhs);
}

// the remaining traits have the same signature
// (lang items have been omitted for brevity)
trait BitAndAssign { .. }  // `&=`
trait BitOrAssign { .. }   // `|=`
trait BitXorAssign { .. }  // `^=`
trait DivAssign { .. }     // `/=`
trait MulAssign { .. }     // `*=`
trait RemAssign { .. }     // `%=`
trait ShlAssign { .. }     // `<<=`
trait ShrAssign { .. }     // `>>=`
trait SubAssign { .. }     // `-=`
```

為原始數值型別實作這些特徵，**不進行** 多載，即僅 `impl AddAssign<i32> for i32 { .. }`。

新增一個 `op_assign` 功能閘門。當功能閘門啟用時，編譯器在對 `a += b` 進行型別檢查時會考慮這些特徵。若未啟用功能閘門，編譯器會如同目前一樣，強制要求 `a` 和 `b` 必須是相同型別/類別的原始型別。

一旦我們對實作感到滿意，就會移除功能閘門並將這些特徵標記為穩定。這可以在 1.0 之後進行，因為此變更具有向後相容性。

### RHS：傳值 vs 傳參考

以傳值方式接收 RHS 更為靈活。傳值 RHS 所允許的實作是傳參考 RHS 所允許的實作的超集。一個需要以傳值方式接收 RHS 的範例是用於以迭代器擴展集合的運算子語法糖 [1]：`vec ++= iter`，其中 `vec: Vec<T>` 且 `iter impls Iterator<T>`。這無法用傳參考版本實作，因為在該情況下迭代器無法被推進。

[1] 其中 `++` 是已在[其他地方][elsewhere]提議的「合併」運算子。請注意，本 RFC 並不提議新增該特定運算子，也不提議將類似的多載運算（`vec += iter`）加入標準函式庫的集合中，但它為未來（如有需要）新增這些功能保留了可能性。

[elsewhere]: https://github.com/rust-lang/rfcs/pull/203

## 缺點

我想不到任何缺點。

## 替代方案

以傳參考方式接收 RHS。這比傳值方式較不靈活，但在某些情況下，當 RHS 是擁有的值而實作需要參考時，可以省去撰寫 `&rhs` 的麻煩。然而，如果我們為二元運算子實作自動參考化，這最後一點將變得無關緊要，因為若 `Lhs impls AddAssign<&Rhs>`，則 `lhs += rhs` 實際上會呼叫 `add_assign(&mut lhs, &rhs)`。

## 未解決的問題

我們是否應該多載 `ShlAssign` 和 `ShrAssign`，例如 `impl ShlAssign<u8> for i32`，因為我們已經多載了 `Shl` 和 `Shr` 特徵？

我們是否應該為參考多載所有特徵，例如 `impl<'a> AddAssign<&'a i32> for i32` 以允許 `x += &0;`？
