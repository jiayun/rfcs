> 本文為 [RFC 2707](https://rust-lang.github.io/rfcs/2707-dotdot-patterns.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `dotdot_patterns`
- Start Date: 2019-06-01
- RFC PR: [rust-lang/rfcs#2707](https://github.com/rust-lang/rfcs/pull/2707)
- Rust Issue: [rust-lang/rust#62254](https://github.com/rust-lang/rust/issues/62254)

## 摘要
[summary]: #summary

將 `..` 改為一個模式，而非其他模式的語法片段。

## 動機
[motivation]: #motivation

此變更簡化了模式文法，並簡化了在巨集中使用 `..` 的方式。
特別是，`pat` 巨集比對器現在將接受 `..` 和 `IDENT @ ..`。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

`..` 在語法上成為一個模式。
其主要影響列舉如下。

- `pat` 巨集比對器現在將接受 `..`，以及包含 `..` 的更複雜模式，
例如 `ref x @ ..`。

- 在元組結構體、元組或切片的模式配對中，`..` 後面可以接受尾隨逗號。
```rust
Variant(a, b, ..,) // OK
```

- 部分無意義的程式碼現在可以在 `cfg(FALSE)` 下被接受。
```rust
#[cfg(FALSE)]
Tuple(.., a, ..) // OK
```

`..` 出現在「不適當」的位置時，仍然會在語意層面被拒絕。
```rust
let .. = 10; // 語意錯誤，`..` 不是「列表」模式的一部分
let Option(.., ..) = 11; // 語意錯誤，單一「列表」模式中有多個 `..`
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

模式文法擴充了一個新的產生式：
```
PAT = ..
```
原先允許 `..` 出現在元組結構體、元組和切片模式中的特殊產生式，已被這個新的產生式所涵蓋並移除。

在語意上，`..` 模式可被接受的情形如下：
- 直接位於元組結構體／變體模式內 `Tuple(PAT, .., PAT)`
- 直接位於元組模式內 `(PAT, .., PAT)`
- 直接位於切片模式內 `[PAT, .., PAT]`
- 直接位於切片模式內的綁定模式中 `[PAT, BINDING @ .., PAT]`

若此模式用於任何其他位置，則會產生錯誤。

若在包含它的元組結構體／元組／切片模式中使用了超過一個 `..` 或 `BINDING @ ..` 模式，也會產生錯誤。

為了向後相容，`(..)` 仍然是一個元組模式，而非括號包住的 `..` 模式。

請注意，結構體模式中的 `..`，例如：
```rust
Struct { field1: PAT, field2, .. }
```
仍然不是一個模式，而是結構體模式語法的一個片段。

## 缺點
[drawbacks]: #drawbacks

在未執行語意檢查的 `cfg(FALSE)` 條件下，可能會有更多無意義的程式碼被接受。

## 原理與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

原理請參見「動機」一節。
維持現狀也是一個替代方案。

## 先例
[prior-art]: #prior-art

本 RFC 是 https://github.com/rust-lang/rfcs/pull/2359 的後續提案。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

目前沒有。

## 未來可能性
[future-possibilities]: #future-possibilities

在元組模式中接受 `BINDING @ ..`，例如 `(head, tail @ ..)`。
