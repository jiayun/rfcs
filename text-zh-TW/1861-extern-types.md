> 本文為 [RFC 1861](https://rust-lang.github.io/rfcs/1861-extern-types.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: extern_types
- Start Date: 2017-01-18
- RFC PR: [rust-lang/rfcs#1861](https://github.com/rust-lang/rfcs/pull/1861)
- Rust Issue: [rust-lang/rust#43467](https://github.com/rust-lang/rust/issues/43467)

## 摘要
[summary]: #summary

新增 `extern type` 語法，用於宣告對 Rust 型別系統而言不透明的型別。

## 動機
[motivation]: #motivation

在與外部函式庫互動時，我們經常需要處理指向未知大小或記憶體佈局的資料之指標。

在 C 語言中，可以宣告一個型別但不定義它。這些不完整的型別只能透過指標使用，若使用者嘗試以需要編譯器知道其記憶體佈局的方式使用它們，將會產生編譯錯誤。

在 Rust 中，我們沒有這個功能。取而代之的是幾種有問題的替代做法。

其一是將型別定義為無法被實例化的型別（uninhabited type），例如：

```rust
enum MyFfiType {}
```

另一種是定義一個具有私有欄位且沒有任何建構方法的型別：

```rust
struct MyFfiType {
    _priv: (),
}
```

這兩種作法的目的都是防止使用者直接建立或操作該型別的實例。然而，這兩種型別都無法準確反映實際情況。

第一種定義在邏輯上有問題，因為它定義了一個永遠不可能存在的型別。這意味著對該型別的參考在邏輯上也永遠不可能存在，且指向該型別的原始指標（raw pointer）必然是無效的。

第二種定義則表示該型別是零大小型別（ZST），我們可以將它儲存在堆疊上，並且可以對它呼叫 `ptr::read`、`mem::size_of` 等函式。但這些當然都是無效的操作。

關於如何表示外部型別的爭議甚至延伸到了標準函式庫；請參閱 [libc_types RFC PR](https://github.com/rust-lang/rfcs/pull/1783) 中的討論。

本 RFC 提出了一種方式，可以直接表達「某個型別存在，但 Rust 對其一無所知」。

最後，在 2017 年路線圖中，[與其他語言的整合](https://github.com/rust-lang/rfcs/blob/master/text/1774-roadmap-2017.md#integration-with-other-languages)被列為優先事項。就像聯合體（union）一樣，這是一個不安全（unsafe）功能，對於以正確且易於理解的方式處理遺留程式碼是必要的。

## 詳細設計
[design]: #detailed-design

新增一種新的型別宣告方式——extern 型別：

```rust
extern {
    type Foo;
}
```

這些型別具有 FFI 安全性。它們也是動態大小型別（DST），意即它們不實作 `Sized`。作為 DST，它們無法存放在堆疊上，只能透過指標和參考存取，且無法被移動（move）。

在 Rust 中，指向 DST 的指標會攜帶關於被指向物件的元資料。對於字串和切片而言，這是緩衝區的長度；對於特徵物件（trait object）而言，這是物件的虛函式表（vtable）。對於 extern 型別，元資料單純為 `()`。這意味著指向 extern 型別的指標大小與 `usize` 相同（即它不是「胖指標」）。這也意味著，如果我們將 extern 型別存放在容器（例如結構體或元組）的末尾，指向該容器的指標也會與原始指標相同（儘管整個容器是無固定大小的）。這有助於支援某些 C API 中的模式——結構體在傳遞時末尾附加了任意資料，例如：

```rust
extern {
    type OpaqueTail;
}

#[repr(C)]
struct FfiStruct {
    data: u8,
    more_data: u32,
    tail: OpaqueTail,
}
```

作為 DST，`size_of` 和 `align_of` 無法使用，但我們也必須注意 `size_of_val` 和 `align_of_val` 同樣不能使用，因為在執行期也不一定有辦法取得 extern 型別的大小。在初始實作中，這些方法可以直接 panic，但在穩定化之前，應該透過某種特徵約束（trait bound）或類似機制在靜態分析時就阻止其使用。確切的機制更屬於自訂 DST RFC（[RFC 1524](https://github.com/rust-lang/rfcs/pull/1524)）的範疇，因此將此機制的設計委託給該 RFC 處理。

C 語言的「指標 `void`」（不是 `()`，而是 `void*` 等用途中的 `void`）目前在兩個官方地方定義：[`std::os::raw::c_void`](https://doc.rust-lang.org/stable/std/os/raw/enum.c_void.html) 和 [`libc::c_void`](https://doc.rust-lang.org/libc/x86_64-unknown-linux-gnu/libc/enum.c_void.html)。統一這兩者超出了本 RFC 的範疇，但這個功能應該用於它們的定義，以取代目前的替代技巧。嚴格來說，這是一個破壞性變更（breaking change），但 `std` 文件明確表示 `void` 不應在沒有間接層的情況下使用。而 `libc` 在最壞的情況下可以進行破壞性變更。

## 如何教授此功能
[how-we-teach-this]: #how-we-teach-this

實際上，問題在於「*沒有*這個功能時，我們要如何教學」。如前所述，現有的替代做法都是錯誤的。此外，這些做法相當進階，涉及許多語言的高階角落：零大小型別和無法被實例化的型別，是很少有來自主流語言的程式設計師曾經接觸過的概念。從其他 RFC、issue 和內部討論串中，可以感受到兩個問題：

首先，即使在熱心參與這些論壇的 Rust 程式設計師群體中，外部型別的語義也不被廣泛理解。

其次，令人感到惱火的是，由於現有的各種替代做法都有各自的缺陷，沒有一種能夠成為標準。

相比之下，`extern type` 完全做到了人們想要的效果，語法直觀且易於猜測，無需強迫使用者立即理解為何*這些*語義確實是正確的。當他們嘗試各種操作失敗時——例如移動（move）、堆疊變數——他們可以逐步探索這些語義。其優點如此顯著，使得它很快就會取代現有的替代做法，透過一致使用這種模式讓實際的程式碼更具可讀性。

本功能應在 Rust 書籍的外部函式介面（FFI）章節中教授，取代目前告訴人們使用無法被實例化的列舉的部分（哎！）。

## 缺點
[drawbacks]: #drawbacks

對語言增加了些微的複雜度。

這個語法可能會被誤解為引入型別別名（type alias），而不是一個新的具名型別。此處使用 `extern` 也有些名不符實，因為型別的名稱並不指向任何 Rust 外部的東西。

## 替代方案
[alternatives]: #alternatives

不實作此功能。

另一種替代方案是，與其提供建立不透明型別的方式，不如只提供一個特殊型別（例如 `std::mem::OpaqueData` 之類的）。然後，若要建立新的不透明型別，使用者只需宣告一個含有 `OpaqueData` 型別成員的結構體。這樣做的優點是不引入新語法，且 FFI 相容性等問題也能從現有規則中自然推導出來。

另一種替代方案是移除 `extern`，允許宣告寫成 `type A;`。這消除了（可說是名不副實的）`extern` 關鍵字的使用，但這樣的語法看起來更像是型別別名。

## 未解決的問題
[unresolved]: #unresolved-questions

- 我們是否應該允許在 extern 型別上使用泛型生命週期（lifetime）和型別參數（type parameter）？若是，它們對型別的變異性（variance）有何影響？

- [在 std 的原始碼中](https://github.com/rust-lang/rust/blob/164619a8cfe6d376d25bd3a6a9a5f2856c8de64d/src/libstd/os/raw.rs#L59-L64)，有提到 LLVM 對 C 的 `void*` 預期使用 `i8*`。我們需要繼續為 std 和 libc 中的兩個 `c_void` 進行這樣的處理。但或許這應該全面套用到所有 extern 型別？有人應該去確認 Clang 的做法。
