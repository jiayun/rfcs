> 本文為 [RFC 0979](https://rust-lang.github.io/rfcs/0979-align-splitn-with-other-languages.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: n/a
- Start Date: 2015-03-15
- RFC PR: [rust-lang/rfcs#979](https://github.com/rust-lang/rfcs/pull/979)
- Rust Issue: [rust-lang/rust#23911](https://github.com/rust-lang/rust/issues/23911)

## 摘要

將 `SliceExt::splitn`、`StrExt::splitn` 及對應的反向變體的 `count` 參數語意，從*分隔符最多匹配次數*改為*最多回傳項目數*。

## 動機

大多數其他程式語言（見下方範例）將 `count` 參數視為最多回傳的項目數。Rust 已經有許多新手需要學習的概念，讓其他行為與其他語言保持一致有助於語言普及。

## 詳細設計

目前 `splitn` 使用 `count` 參數決定分隔符應被匹配幾次：

```rust
let v: Vec<_> = "a,b,c".splitn(2, ',').collect();
assert_eq!(v, ["a", "b", "c"]);
```

最簡單的修改方式是在建構函式中將 count 減一。若 count 變為零，則將回傳的迭代器標記為 `finished`。更優雅的遷移路徑請參見**未解決問題**。

### 使用範例

#### 字串

```rust
let input = "a,b,c";
let v: Vec<_> = input.splitn(2, ',').collect();
assert_eq!(v, ["a", "b,c"]);

let v: Vec<_> = input.splitn(1, ',').collect();
assert_eq!(v, ["a,b,c"]);

let v: Vec<_> = input.splitn(0, ',').collect();
assert_eq!(v, []);
```

#### 切片

```rust
let input = [1, 0, 2, 0, 3];
let v: Vec<_> = input.splitn(2, |&x| x == 0).collect();
assert_eq!(v, [[1], [2, 0, 3]]);

let v: Vec<_> = input.splitn(1, |&x| x == 0).collect();
assert_eq!(v, [[1, 0, 2, 0, 3]]);

let v: Vec<_> = input.splitn(0, |&x| x == 0).collect();
assert_eq!(v, []);
```

### `count` 代表最多回傳項目數的語言

#### C# ###

```c#
"a,b,c".Split(new char[] {','}, 2)
// ["a", "b,c"]
```

#### Clojure

```clojure
(clojure.string/split "a,b,c" #"," 2)
;; ["a" "b,c"]
```

#### Go

```go
strings.SplitN("a,b,c", ",", 2)
// [a b,c]
```

#### Java

```java
"a,b,c".split(",", 2);
// ["a", "b,c"]
```

#### Ruby

```ruby
"a,b,c".split(',', 2)
# ["a", "b,c"]
```

#### Perl

```perl
split(",", "a,b,c", 2)
# ['a', 'b,c']
```

### `count` 代表分隔符最多匹配次數的語言

#### Python

```python
"a,b,c".split(',', 2)
# ['a', 'b', 'c']
```

#### Swift

```swift
split("a,b,c", { $0 == "," }, maxSplit: 2)
// ["a", "b", "c"]
```

## 缺點

在不改變 `count` 參數*型別*的情況下改變其*語意*，必然會造成難以察覺的問題。請參見**未解決問題**。

迭代器最多只能回傳 2^64 個值；先前最多可回傳 2^64 + 1 個。這也可以視為優點，因為現在可以回傳空迭代器。

## 替代方案

1. 維持現狀。從許多其他語言遷移而來的使用者將持續感到困惑。

2. 新增一組平行的函式，明確表示 `count` 是最多回傳的項目數。

## 未解決問題

是否有更好的方式來改變 `count` 的行為，使得 `splitn` 的使用者在遷移時能獲得編譯期錯誤？

1. 新增一個虛設參數，並將這些方法標記為不穩定（unstable）。在 beta 週期接近尾聲時移除該參數，並重新標記為穩定。

2. 將這些方法從 `SliceExt` 和 `StrExt` 移至一個需要手動匯入的新特徵。完成遷移後，將方法移回並棄用（deprecate）該特徵。這樣不會破壞已遷移至新語意的使用者程式碼。
