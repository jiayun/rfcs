> 本文為 [RFC 1860](https://rust-lang.github.io/rfcs/1860-manually-drop.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `manually_drop`
- Start Date: 2017-01-20
- RFC PR: [rust-lang/rfcs#1860](https://github.com/rust-lang/rfcs/pull/1860)
- Rust Issue: [rust-lang/rust#40673](https://github.com/rust-lang/rust/issues/40673)

## 摘要
[summary]: #summary

將 `ManuallyDrop` 包裝器加入 `core::mem`。

## 動機
[motivation]: #motivation

目前 Rust 並未規範解構函式（destructor）的執行順序，而且這個順序會因上下文不同而有所差異。RFC issue [#744](https://github.com/rust-lang/rfcs/issues/744) 揭露了一個事實：目前雖未規範但實際存在的行為被依賴於程式碼的正確性，且在現實程式碼中至少存在幾個這樣的案例。

雖然穩定並記錄解構函式求值順序在技術上可以解決上述問題，但還有另一個重要面向需要考量——隱含性。考慮以下程式碼：

```rust
struct FruitBox {
    peach: Peach,
    banana: Banana,
}
```

這個結構體是否依賴 `Peach` 的解構函式在 `Banana` 之前執行才能正確運作？或許反過來才對，是 `Banana` 的解構函式必須先執行？在一般情況下，結構體的欄位之間並沒有這樣的依賴關係，因此在將上面的程式碼改成下面的片段時（例如為了讓欄位按名稱排序），很容易忽略這樣的依賴關係。

```rust
struct FruitBox {
    banana: Banana,
    peach: Peach,
}
```

對於欄位之間存在依賴關係的結構體，能夠明確標注這些依賴關係是很有價值的。

## 詳細設計
[design]: #detailed-design

本 RFC 提議將以下 `struct` 作為新的語言項目（lang item）加入 `core::mem`（以及延伸的 `std::mem`）模組。`mem` 模組是此型別最合適的位置，因為該模組已經是用途非常相似的函式的所在地：`drop` 和 `forget`。

```rust
/// Inhibits compiler from automatically calling `T`'s destructor.
#[lang = "manually_drop"]
#[unstable(feature = "manually_drop", reason = "recently added", issue = "0")]
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct ManuallyDrop<T> {
    value: T,
}

impl<T> ManuallyDrop<T> {
    /// Wraps a value to be manually dropped.
    #[unstable(feature = "manually_drop", reason = "recently added", issue = "0")]
    pub fn new(value: T) -> ManuallyDrop<T> {
        ManuallyDrop { value }
    }

    /// Extracts the value from the ManuallyDrop container.
    #[unstable(feature = "manually_drop", reason = "recently added", issue = "0")]
    pub fn into_inner(slot: ManuallyDrop<T>) -> T {
        slot.value
    }

    /// Manually drops the contained value.
    ///
    /// # Unsafety
    ///
    /// This function runs the destructor of the contained value and thus makes any further action
    /// with the value within invalid. The fact that this function does not consume the wrapper
    /// does not statically prevent further reuse.
    #[unstable(feature = "manually_drop", reason = "recently added", issue = "0")]
    pub unsafe fn drop(slot: &mut ManuallyDrop<T>) {
        ptr::drop_in_place(&mut slot.value)
    }
}

impl<T> Deref for ManuallyDrop<T> {
    type Target = T;
    // ...
}

impl<T> DerefMut for ManuallyDrop<T> {
    // ...
}
```

這個語言項目將被編譯器特殊處理，不為此型別產生任何 drop glue（釋放膠合程式碼）。

讓我們將 `ManuallyDrop` 應用於動機中稍微擴展的範例：

```rust
struct FruitBox {
    // Immediately clear there's something non-trivial going on with these fields.
    peach: ManuallyDrop<Peach>,
    melon: Melon, // Field that's independent of the other two.
    banana: ManuallyDrop<Banana>,
}

impl Drop for FruitBox {
    fn drop(&mut self) {
        unsafe {
            // Explicit ordering in which field destructors are run specified in the intuitive
            // location – the destructor of the structure containing the fields.
            // Moreover, one can now reorder fields within the struct however much they want.
            ManuallyDrop::drop(&mut self.peach);
            ManuallyDrop::drop(&mut self.banana);
        }
        // After destructor for `FruitBox` runs (this function), the destructor for Melon gets
        // invoked in the usual manner, as it is not wrapped in `ManuallyDrop`.
    }
}
```

本 RFC 提議將這個模式成為結構體欄位必須以特定順序釋放時的慣用做法。

## 教學方式
[how-we-teach-this]: #how-we-teach-this

預期此 RFC 新增的函式和包裝器在實際使用上會是少見的情況。

除了一般的 API 文件之外，`ManuallyDrop` 應當在參考手冊（reference）、死靈書（nomicon）或其他地方被提及，作為希望明確控制結構體欄位釋放順序時的解決方案。

<!--
# Drawbacks
[drawbacks]: #drawbacks
--
No drawbacks known at the time.
-->

## 替代方案
[alternatives]: #alternatives

* 穩定某種 drop 順序，讓人們撰寫難以一眼看懂的程式碼；
* 對此議題進行顏色自行車棚討論（bikeshed）；
* 穩定 union 並讓人們自行實作此功能：
    * 這樣會妨礙（或使其更難）將此模式推薦為實作具有依賴關係的解構函式的慣用方式。

## 未解決的問題
[unresolved]: #unresolved-questions

目前無已知問題。
