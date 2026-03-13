> 本文為 [RFC 0556](https://rust-lang.github.io/rfcs/0556-raw-lifetime.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-06
- RFC PR: [rust-lang/rfcs#556](https://github.com/rust-lang/rfcs/pull/556)
- Rust Issue: [rust-lang/rust#21923](https://github.com/rust-lang/rust/issues/21923)

## 摘要

在核心函式庫中建立一套慣例，適用於從原始指標構造參考的不安全函式。目標是在提升可用性的同時，增進對推斷生命週期可能陷阱的認識。

## 動機

目前函式庫中，從原始指標構造借用值的函式慣例是以參考方式傳入指標，並將該參考的生命週期延續至回傳值。然而，原始指標的生命週期通常無法反映所指向資料的生命週期。因此，現狀既捨棄了從使用情境推斷生命週期的靈活性，又無法提供有意義的安全語意作為交換。

有一種典型的情境需要調整生命週期，那就是在與外部函式庫進行繫結時，回傳指向某物件內部值的參考（我們從函式庫的 API 契約得知，內部資料的生命週期與外層物件綁定）：

```rust
impl Outer {
    fn inner_str(&self) -> &[u8] {
        unsafe {
            let p = ffi::outer_get_inner_str(&self.raw);
            let s = std::slice::from_raw_buf(&p, libc::strlen(p));
            std::mem::copy_lifetime(self, s)
        }
    }
}
```

原始指標的轉型也會丟棄原本所指向值的生命週期。

## 詳細設計

`from_raw*` 建構子的簽名將改回以前的形式，改為以值傳遞指標：

```rust
unsafe fn from_raw_buf<'a, T>(ptr: *const T, len: uint) -> &'a [T]
```

回傳值上的生命週期由呼叫情境推斷。

現有的使用方式可以機械式地修改，但需留意可能的生命週期洩漏問題，必要時可透過提供安全的輔助函式來建立生命週期保證，如下所述。

### 記錄不安全性

在許多情況下，生命週期參數會從呼叫情境中標注或省略。上述範例調整為新慣例後，即便沒有任何明確標注，依然是安全的：

```rust
impl Outer {
    fn inner_str(&self) -> &[u8] {
        unsafe {
            let p = ffi::outer_get_inner_str(&self.raw);
            std::slice::from_raw_buf(p, libc::strlen(p))
        }
    }
}
```

在其他情況下，推斷出的生命週期可能不正確：

```rust
    let foo = unsafe { ffi::new_foo() };
    let s = unsafe { std::slice::from_raw_buf(foo.data, foo.len) };

    // Some lines later
    unsafe { ffi::free_foo(foo) };

    // More lines later
    let guess_what = s[0];
    // The lifetime of s is inferred to extend to the line above.
    // That code told you it's unsafe, didn't it?
```

由於該函式是不安全的，程式碼作者在使用時應當謹慎。然而，此處的陷阱並不會在無效使用發生的地方明確顯現，因此缺乏經驗的使用者很容易犯這種錯誤，或在後續編輯時不小心引入。

為降低此風險，從原始指標構造參考的函式之文件應包含警告，提醒可能的誤用並建議避免方式。當有可提供生命週期的「錨點」物件時，最佳做法是建立一個安全的輔助函式或方法，接受對錨點物件的參考作為生命週期參數的輸入，如上述範例所示。生命週期也可以透過 `std::mem::copy_lifetime` 或 `std::mem::copy_lifetime_mut` 明確指定，或在可能的情況下加以標注。

### 修正 copy_mut_lifetime

為了在需要明確指定生命週期時提升可組合性，`std::mem::copy_mut_lifetime` 的第一個參數應改為不可變參考。生命週期錨點沒有理由必須是可變的：指標的可變性通常才是相關的問題，而且這本身已經是一個不安全函式。這個缺陷可能在以下情況下產生繁瑣、過度使用 `mut` 或過度使用 `transmute` 的程式碼：例如，為可變視圖提供生命週期的容器本身不一定是可變的。

## 缺點

隱式推斷的生命週期可能以隱晦的方式造成不安全，因此在使用借用值時需要格外小心。

修改現有函式會造成 API 破壞性變更。

## 替代方案

本 RFC 的早期修訂版本曾提議新增一個通用輸入參數來決定回傳參考的生命週期：

```rust
unsafe fn from_raw_buf<'a, T, U: Sized?>(ptr: *const T, len: uint,
                                         life_anchor: &'a U)
                                        -> &'a [T]
```

然而，在呼叫情境中不一定總有具有適當生命週期的物件可用。與 Rust 函式庫傾向可組合性的整體趨勢一致，`std::mem::copy_lifetime` 和 `std::mem::copy_lifetime_mut` 應作為明確調整生命週期的主要方法。

## 未解決的問題

函式參數簽名的變更是否應在 1.0 之前完成？

## 致謝

感謝 Alex Crichton 以建設性且及時的方式引導本提案。他實際上已將慣例以現有形式加以理性化。
