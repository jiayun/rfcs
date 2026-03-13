> 本文為 [RFC 2302](https://rust-lang.github.io/rfcs/2302-tuple-struct-self-ctor.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `tuple_struct_self_ctor`
- Start Date: 2017-01-18
- RFC PR: [rust-lang/rfcs#2302](https://github.com/rust-lang/rfcs/pull/2302)
- Rust Issue: [rust-lang/rust#51994](https://github.com/rust-lang/rust/issues/51994)

## 摘要
[summary]: #summary

元組 `struct` 現在可以使用 `Self(v1, v2, ..)` 來建構和模式匹配。一個簡單的範例：

```rust
struct TheAnswer(usize);

impl Default for TheAnswer {
    fn default() -> Self { Self(42) }
}
```

同樣地，unit struct 也可以使用 `Self` 來建構和模式匹配。

## 動機
[motivation]: #motivation

本 RFC 提出一項一致性修正，允許 `Self` 在更多地方使用，以更符合使用者對語言的直覺，並讓元組 struct 與具名欄位 struct 之間的功能更加對等。

目前，只有具名欄位的 struct 可以在 impl 中使用 `Self` 來建構，如下所示：

```rust
struct Mascot { name: String, age: usize }

impl Default for Mascot {
    fn default() -> Self {
        Self {
            name: "Ferris the Crab".into(),
            age: 3
        }
    }
}
```

而以下寫法則不被允許：

```rust
struct Mascot(String, usize);

impl Default for Mascot {
    fn default() -> Self {
        Self("Ferris the Crab".into(), 3)
    }
}
```

這種不一致是令人遺憾的，因為許多使用者不時會嘗試使用 `Self(v0, v1, ..)`，卻發現它無法運作。這打斷了使用者的直覺，成為一個小痛點。它也導致每位使用者必須記住這個例外，使得需要記憶的規則集更大，從而使語言變得更加複雜。

允許 `Self { f0: v0, f1: v1, .. }` 有充分的理由。其中最主要的是，當想要重新命名型別名稱時，重構程式碼會變得更容易。另一個重要的原因是，只需記住 `Self` 意味著開發者不需要在工作記憶中保持型別名稱。這對於工作記憶較短的使用者（例如本 RFC 的作者）是有益的。

由於 `Self { f0: v0, .. }` 有充分的動機，這些好處和動機也將延伸到元組和 unit struct。消除元組 struct 與具名欄位 struct 之間的這種不一致，因此將擁有具名欄位 struct 在此功能上的所有好處。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

### 基本概念

對於具有具名欄位的 struct，例如：

```rust
struct Person {
    name: String,
    ssn: usize,
    age: usize
}
```

你可以使用 `Self { field0: value0, .. }` 語法（如下所示），而不用寫 `TypeName { field0: value0, .. }`：

```rust
impl Person {
    /// Make a newborn person.
    fn newborn(name: String, ssn: usize) -> Self {
        Self { name, ssn, age: 0 }
    }
}
```

### 透過型別別名

然而，在目前的 Rust 中，這個能力並不延伸到元組 struct，但透過本 RFC 將會支援。延續前面的範例，你現在也可以寫成：

```rust
struct Person(String, usize, usize);

impl Person {
    /// Make a newborn person.
    fn newborn(name: String, ssn: usize) -> Self {
        Self(name, ssn, 0)
    }
}
```

與具名欄位的 struct 一樣，當你在型別別名的 struct 上 `impl` 時，也可以使用 `Self`，如下所示：

```rust
struct FooBar(u8);

type BarFoo = FooBar;

impl Default for BarFoo {
    fn default() -> Self {
        Self(42) // <-- 以前不允許。
    }
}
```

### 模式

目前，你可以在具名 struct 上使用 `Self { .. }` 進行模式匹配，如以下範例：

```rust
struct Person {
    ssn: usize,
    age: usize
}

impl Person {
    /// Make a newborn person.
    fn newborn(ssn: usize) -> Self {
        match { Self { ssn, age: 0 } } {
            Self { ssn, age } // `Self { .. }` 可作為模式使用！
                => Self { ssn, age }
        }
    }
}
```

本 RFC 將此擴展到元組 struct：

```rust
struct Person(usize, usize);

impl Person {
    /// Make a newborn person.
    fn newborn(ssn: usize) -> Self {
        match { Self(ssn, 0) } {
            Self(ssn, age) // `Self(..)` 可作為模式使用！
                => Self(ssn, age)
        }
    }
}
```

當然，這種多餘的重建在實際程式碼中並不建議使用，但展示了你可以做什麼。

### `Self` 作為函式指標

當你今天定義一個元組 struct 時，例如：

```rust
struct Foo<T>(T);

impl<T> Foo<T> {
    fn fooify_iter(iter: impl Iterator<Item = T>) -> impl Iterator<Item = Foo<T>> {
        iter.map(Foo)
    }
}
```

你可以將 `Foo` 作為型別為 `for<T> fn(T) -> T` 的函式指標使用，如上面的範例所示。

本 RFC 擴展了這一點，使得 `Self` 也可以作為元組 struct 的函式指標使用。修改上面的範例可以得到：

```rust
impl<T> Foo<T> {
    fn fooify_iter(iter: impl Iterator<Item = T>) -> impl Iterator<Item = Foo<T>> {
        iter.map(Self)
    }
}
```

### Unit struct

透過本 RFC，當處理 unit struct 時，你也可以在模式和表達式上下文中使用 `Self`。例如：

```rust
struct TheAnswer;

impl Default for TheAnswer {
    fn default() -> Self {
        match { Self } { Self => Self }
    }
}
```

### 教學內容

本 RFC 不應需要額外的教學努力，只需傳播此功能現已可用的消息以及更新參考文件。這些變更被認為足夠直覺，能支持使用者已經假設應該可以運作的行為，並且他們可能在某個時候會嘗試使用。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

當進入以下其中一種上下文時，Rust 編譯器將在值命名空間中擴展 `Self`，在元組 struct 的情況下映射到元組建構子 `fn`，在 unit struct 的情況下映射到一個常數：

+ inherent `impl`，其中 `Self` 型別是元組或 unit struct
+ `trait` `impl`，其中 `Self` 型別是元組或 unit struct

因此，當參照元組 struct 時，`Self` 可以合法地強制轉換為 `fn` 指標，該指標接受並回傳與 `Self` 所參照的函式指標接受的相同型別的表達式。

另一個結果是 `Self(p_0, .., p_n)` 和 `Self` 成為合法的模式。這之所以可行，是因為 `TupleCtor(p_0, .., p_n)` 模式是通過在值命名空間中解析並檢查它們是否解析為元組建構子來處理的。由於根據定義，參照元組 struct 的 `Self` 會解析為元組建構子，所以這是沒有問題的。

### 實作備註

作為對 Rust 編譯器實作正確性的額外檢查，一個良好形式的表達式 `Self(v0, v1, ..)`，在語義上必須等同於 `Self { 0: v0, 1: v1, .. }`，並且在後者被允許時也必須被允許。同樣地，模式 `Self(p0, p1, ..)` 必須匹配與 `Self { 0: p0, 1: p1, .. }` 完全相同的值集合，並且在 `Self { 0: p0, 1: p1, .. }` 是良好形式時也必須被允許。

此外，一個良好形式的表達式或模式 `Self` 在語義上必須等同於 `Self {}`，並且在相同上下文中 `Self {}` 是良好形式時也必須被允許。

例如，對於元組 struct，我們有以下型別規則：

```
Δ ⊢ τ_0  type .. Δ ⊢ τ_n  type
Δ ⊢ Self type
Γ ⊢ x_0 : τ_0 .. Γ ⊢ x_n : τ_n
Γ ⊢ Self { 0: x_0, .. n: x_n } : Self
-----------------------------------------
Γ ⊢ Self (    x_0, ..,   x_n ) : Self
```

以及操作語義：

```
Γ ⊢ Self { 0: e_0, .., n: e_n } ⇓ v
-------------------------------------
Γ ⊢ Self {    e_0, ..,    e_n } ⇓ v
```

對於 unit struct，以下成立：

```
Δ ⊢ Self type
Γ ⊢ Self {} : Self
-----------------------------------------
Γ ⊢ Self    : Self
```

操作語義為：

```
Γ ⊢ Self {} ⇓ v
-------------------------------------
Γ ⊢ Self    ⇓ v
```

### 與其他 RFC 的關係

本 RFC 在 `Self` 關鍵字的允許使用位置方面，擴展了 [RFC 593] 和 [RFC 1647]。

[RFC 593]: 0593-forbid-Self-definitions.md
[RFC 1647]: 1647-allow-self-in-where-clauses.md

## 缺點
[drawbacks]: #drawbacks

可能存在一些缺點，但作者想不到任何缺點。

## 理由與替代方案
[alternatives]: #alternatives

這是唯一合理的設計，因為實際上沒有其他選擇。潛在地，`Self(v0, ..)` 應該只在 `impl` 的型別不是透過型別別名時才有效。然而，由於具名欄位的 struct 在這方面支援型別別名，元組 struct 也應該如此。

不提供此功能將保留使用者的小痛點和不直覺的意外行為。

## 未解決的問題
[unresolved]: #unresolved-questions

沒有。
