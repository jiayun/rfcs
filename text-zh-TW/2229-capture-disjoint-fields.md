> 本文為 [RFC 2229](https://rust-lang.github.io/rfcs/2229-capture-disjoint-fields.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `capture_disjoint_fields`
- Start Date: 2017-11-28
- RFC PR: [rust-lang/rfcs#2229](https://github.com/rust-lang/rfcs/pull/2229)
- Rust Issue: [rust-lang/rust#53488](https://github.com/rust-lang/rust/issues/53488)

## 摘要
[summary]: #summary

本 RFC 提議閉包的捕獲應為最小化而非最大化。概念上，現有關於借用和移動不相交欄位的規則應適用於捕獲。若實作此提案，以下程式碼範例將變為合法：

```rust
let a = &mut foo.a;
|| &mut foo.b; // Error! cannot borrow `foo`
somefunc(a);
```

```rust
let a = &mut foo.a;
move || foo.b; // Error! cannot move `foo`
somefunc(a);
```

請注意，相關討論已在以下地方進行：
- rust-lang/rust#19004
- [Rust internals 論壇](https://internals.rust-lang.org/t/borrow-the-full-stable-name-in-closures-for-ergonomics/5387)

## 動機
[motivation]: #motivation

在目前的 Rust 語言中，任何在閉包中被命名的變數都會被完整捕獲。這樣的實作較為簡單，但與語言其他部分不一致，因為 Rust 通常允許同時借用不相交的欄位。記住這個例外增加了程式設計師的心智負擔，也使借用和所有權的規則更難學習。

以下寫法是允許的；為什麼閉包要被區別對待？

```rust
let _a = &mut foo.a;
loop { &mut foo.b; } // ok!
```

這在閉包經常需要從 `self` 借用資料時尤為惱人：

```rust
pub fn update(&mut self) {
    // cannot borrow `self` as immutable because `self.list` is also borrowed as mutable
    self.list.retain(|i| self.filter.allowed(i));
}
```

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

Rust 對 struct 有足夠的理解，知道可以同時借用一個 struct 的不相交欄位。Struct 也可以被解構並逐片段移動。此功能應在任何地方都可使用，包括閉包內部：

```rust
struct OneOf {
    text: String,
    of: Vec<String>,
}

impl OneOf {
    pub fn matches(self) -> bool {
        // Ok! destructure self
        self.of.into_iter().any(|s| s == self.text)
    }

    pub fn filter(&mut self) {
        // Ok! mutate and inspect self
        self.of.retain(|s| s != &self.text)
    }
}
```

Rust 會防止危險的重複使用：

```rust
struct FirstDuplicated(Vec<String>)

impl FirstDuplicated {
    pub fn first_count(self) -> usize {
        // Error! can't destructure and mutate same data
        self.0.into_iter()
            .filter(|s| &s == &self.0[0])
            .count()
    }

    pub fn remove_first(&mut self) {
        // Error! can't mutate and inspect same data
        self.0.retain(|s| s != &self.0[0])
    }
}
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 不提議對借用檢查器做任何變更。取而代之的是，閉包的 MIR 生成應被修改以產生最小捕獲。此外，可能會為閉包增加一個隱藏的 `repr`，透過對新捕獲規則的感知來減少閉包大小 *（見未解決問題）*。

從某種意義上說，當閉包被降階為 MIR 時，會建立一個「捕獲運算式」的列表，我們稱之為「捕獲集」。每個運算式都是閉包本體的某部分，為了捕獲外圍作用域的部分內容，必須在閉包建立時預先求值。運算式的輸出，我們稱之為「捕獲資料」，會儲存在實作 `Fn*` trait 的匿名 struct 中。如果一個繫結在閉包中被使用，捕獲集中必須存在至少一個借用或移動該繫結值的捕獲運算式。

目前，降階過程為每個被使用的繫結恰好建立一個捕獲運算式，以整體方式借用或移動其值。本 RFC 提議降階應改為建立最小捕獲，使每個運算式盡可能精確。

這個最小的捕獲運算式集合*可能*透過一種迭代精化的方式建立。我們會從捕獲所有區域變數開始，然後根據哪些路徑被使用以及如何使用，透過新增額外的解參考和路徑成分使每個路徑更加精確。對 struct 的參考會透過重新借用欄位變得更精確，而擁有所有權的 struct 則透過移動欄位變得更精確。

一個捕獲運算式是最小的，如果它產生的值被閉包完整使用（例如是原始型別、被傳遞到閉包外部等），或者要使運算式更精確需要以下之一：

- 呼叫一個非純函式
- 一個非法的移動（例如從 `Drop` 型別中移出）

在生成捕獲運算式時，我們必須決定輸出應該是擁有所有權的還是可以是參考。在非 `move` 閉包中，捕獲運算式*只有*在閉包本體需要資料的所有權時才會產生擁有所有權的資料。`move` 閉包*總是*產生擁有所有權的資料，除非被捕獲的繫結不具有所有權。

請注意，*所有*函式都被視為非純的（包括重載的 deref 實作）。而且就捕獲而言，所有索引操作都被視為非純的。重載的 `Deref::deref` 實作有可能透過使用新的 marker trait（如 `DerefPure`）或屬性（如 `#[deref_transparent]`）被標記為純函式。然而，這樣的方案應在另一個 RFC 中提議。在此期間，`<Box as Deref>::deref` 可以作為純函式的特例 *（見未解決問題）*。

另外請注意，因為捕獲運算式都是閉包本體的子集，本 RFC 不改變*什麼*被執行。它確實改變了某些操作的執行順序和次數，但由於這些操作必須是純的，順序和重複並不重要。只有生命週期的變更可能是破壞性的。具體來說，未被捕獲的資料的 drop 順序可能會改變。

我們可能會透過將包含未使用但實作了 `Drop` 的欄位的 struct 視為最小的來解決此問題。這將防止那些欄位的 drop 順序改變，但感覺奇怪且不正交 *（見未解決問題）*。遇到此情況時可以觸發一個警告，使這個額外規則可以暫時存在，但在下一個 epoch 中被移除 *（見未解決問題）*。

### 參考範例

以下是各種閉包及其捕獲集的範例。

```rust
let foo = 10;
|| &mut foo;
```

- `&mut foo`（原始型別，不需要所有權，整體使用）

```rust
let a = &mut foo.a;
|| (&mut foo.b, &mut foo.c);
somefunc(a);
```

- `&mut foo.b`（不需要所有權，整體使用）
- `&mut foo.c`（不需要所有權，整體使用）

借用檢查器通過，因為 `foo.a`、`foo.b` 和 `foo.c` 是不相交的。

```rust
let a = &mut foo.a;
move || foo.b;
somefunc(a);
```

- `foo.b`（所有權可用，整體使用）

借用檢查器通過，因為 `foo.a` 和 `foo.b` 是不相交的。

```rust
let hello = &foo.hello;
move || foo.drop_world.a;
somefunc(hello);
```

- `foo.drop_world`（所有權可用，無法更精確而不從 `Drop` 中移出）

借用檢查器通過，因為 `foo.hello` 和 `foo.drop_world` 是不相交的。

```rust
|| println!("{}", foo.wrapper_thing.a);
```

- `&foo.wrapper_thing`（不需要所有權，因為 `wrapper_thing` 上重載的 `Deref` 是非純的，無法更精確）

```rust
|| foo.list[0];
```

- `foo.list`（需要所有權，因為索引是非純的，無法更精確）

```rust
let bar = (1, 2); // struct
|| myfunc(bar);
```

- `bar`（需要所有權，整體使用）

```rust
let foo_again = &mut foo;
|| &mut foo.a;
somefunc(foo_again);
```

- `&mut foo.a`（不需要所有權，整體使用）

借用檢查器失敗，因為 `foo_again` 和 `foo.a` 相交。

```rust
let _a = foo.a;
|| foo.a;
```

- `foo.a`（需要所有權，整體使用）

借用檢查器失敗，因為 `foo.a` 已經被移動。

```rust
let a = &drop_foo.a;
move || drop_foo.b;
somefunc(a);
```

- `drop_foo`（所有權可用，無法更精確而不從 `Drop` 中移出）

借用檢查器失敗，因為 `drop_foo` 在被借用時無法被移動。

```rust
|| &box_foo.a;
```

- `&<Box<_> as Deref>::deref(&box_foo).b`（不需要所有權，`Box::deref` 是純的）

```rust
move || &box_foo.a;
```

- `box_foo`（所有權可用，無法更精確而不從 `Drop` 中移出）

```rust
let foo = &mut a;
let other = &mut foo.other;
move || &mut foo.bar;
somefunc(other);
```

- `&mut foo.bar`（所有權*不*可用，借用可以被拆分）


## 缺點
[drawbacks]: #drawbacks

本 RFC 確實破壞了「所有在閉包中被命名的變數都會被*完整*捕獲」的直覺。我認為這種直覺不夠普遍也不夠必要，不足以為額外的膠合程式碼辯護。

## 理由與替代方案
[alternatives]: #alternatives

本提案純粹是為了人體工學改善，因為存在完整且常見的替代方案。現有規則可以保持不變，Rust 使用者可以繼續預先借用或移動欄位。然而，當借用一個 struct 中的許多但非全部欄位時，這種替代方案會產生大量無用的膠合程式碼。它還會產生比必要更大的閉包，這在內聯時可能產生差異。

## 未解決問題
[unresolved]: #unresolved-questions

- 如何最佳化指標。是否可以將全部參考同一物件的不同部分的借用儲存為單一指標？此最佳化應如何實作（例如特殊的 `repr`、精化型別）？

- 如何表示一個函式是純的。這是否有需要或有人想要？語言中是否有其他地方可以受益？

- `Box` 是否應該特殊處理？

- 本 RFC 可能導致 drop 順序改變，這是否為真正的穩定性問題？應如何解決？
