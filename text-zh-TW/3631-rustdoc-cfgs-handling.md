> 本文為 [RFC 3631](https://rust-lang.github.io/rfcs/3631-rustdoc-cfgs-handling.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

# Rustdoc：穩定化 `doc(cfg*)` 屬性

- 功能名稱：`doc_cfg`
- 開始日期：2022-12-07
- RFC PR：[rust-lang/rfcs#3631](https://github.com/rust-lang/rfcs/pull/3631)
- Rust Issue：[rust-lang/rust#43781](https://github.com/rust-lang/rust/issues/43781)


## 摘要
[summary]: #summary

本 RFC 旨在為 rustdoc 使用者提供在渲染文件中加入視覺標記的功能，以便了解某個項目在哪些條件下可用（目前可透過以下不穩定功能實現：`doc_cfg`、`doc_auto_cfg` 和 `doc_cfg_hide`）。

本 RFC 不旨在讓同一個具有不同 `cfg` 的項目在生成的文件中出現超過一次。

本 RFC 也不旨在為在當前配置下*非活躍*的項目（即被 "`cfg` 排除"的項目）生成文件。詳情請見[未解決問題章節](#unresolved-questions)。

## 動機
[motivation]: #motivation

本 RFC 的目標是穩定化在渲染文件中加入視覺標記的功能，使使用者能了解某個項目在哪些條件下可用。

為使用者提供此資訊將解決一個常見問題：「為什麼我能在文件中看到這個項目，卻無法在程式碼中使用它？」。最終目標是自動提供此資訊，使文件維護成本不會增加。


## 使用者指南說明
[guide-level-explanation]: #guide-level-explanation

本 RFC 提議新增以下屬性：

  * `#[doc(auto_cfg)]`／`#[doc(auto_cfg = true)]`／`#[doc(auto_cfg = false)]`

    當此功能開啟時（使用 `doc(auto_cfg)` 或 `doc(auto_cfg = true)`），`#[cfg]` 屬性會在文件中顯示，就如同指定了 `#[doc(cfg)]` 屬性一樣。預設情況下，`auto_cfg` 將會啟用。

  * `#[doc(cfg(...))]`

    此屬性用於記錄項目可用的作業系統、功能旗標和建置設定檔。例如，`#[doc(cfg(unix))]` 將在項目上加入一個標籤，說明「此功能僅在 **unix** 上支援」。

    此屬性的語法與用於條件編譯的 [`#[cfg()]` 屬性][cfg attribute] 語法相同。

  * `#![doc(auto_cfg(hide(...)))]`／`#[doc(auto_cfg(show(...)))]`

    這些屬性可抑制或取消抑制特定配置述詞的 `auto_cfg` 行為。

    例如，[`windows` crate] 的較新版本中可使用 `#[doc(auto_cfg(hide(windows)))]` 來防止「此功能僅在 **windows** 上支援」標籤顯示在每個項目上。使用這些屬性也會在此位置重新啟用 `doc(auto_cfg)`（如果它已被停用）。

[cfg attribute]: https://doc.rust-lang.org/reference/conditional-compilation.html
[`windows` crate]: https://docs.rs/windows/latest/windows/

所有這些屬性都可以加入到模組或 crate 根目錄，除非有其他屬性覆蓋，否則子項目將繼承它們。這就是為什麼提供了像 `auto_cfg(hide(...))` 和 `auto_cfg(show(...))` 這樣的「相反」屬性：它們允許子項目覆蓋其父項目的設定。

## 參考說明
[reference-level-explanation]: #reference-level-explanation

### 屬性

#### `#[doc(auto_cfg)]`／`#[doc(auto_cfg = true)]`／`#[doc(auto_cfg = false)]`

預設情況下，`#[doc(auto_cfg)]` 在 crate 層級啟用。啟用後，Rustdoc 將自動顯示 `cfg(...)` 相容性資訊，就如同指定了相同的 `#[doc(cfg(...))]` 一樣。

此屬性影響其所使用的項目及其後代。

以前面的範例為例：

```rust
#[cfg(feature = "futures-io")]
pub mod futures {}
```

不需要將 `cfg` 「複製」為 `doc(cfg())` 來讓 Rustdoc 顯示它。

在某些情況下，用於實作功能的詳細條件編譯規則可能不適合作為良好的文件（例如，支援的平台列表可能很長，在一個地方記錄它們可能更好）。若要關閉此功能，請在項目上加入 `#[doc(auto_cfg = false)]` 屬性。

如果未指定引數（即 `#[doc(auto_cfg)]`），則與撰寫 `#[doc(auto_cfg = true)]` 相同。

#### `#[doc(cfg(...))]`

此屬性提供標準化格式來覆蓋 `#[cfg()]` 屬性，以記錄條件可用的項目。範例：

```rust
// 真正的 cfg 條件
#[cfg(feature = "futures-io")]
// 使 `doc(cfg())` 向讀者顯示
#[doc(cfg(feature = "futures-io"))]
pub mod futures {}
```

這將在此模組的文件中顯示：

![This is supported on feature="futures-io" only.](https://user-images.githubusercontent.com/81079/89731116-d7b7ce00-da44-11ea-87c6-022d192d6eca.png)

無論是否有 `#[cfg()]` 屬性，您都可以使用它在生成的文件中顯示資訊：

```rust
#[doc(cfg(feature = "futures-io"))]
pub mod futures {}
```

其顯示效果與前述程式碼完全相同。

此屬性與條件編譯語法相同，但它只會使文件被新增。這意味著 `#[doc(cfg(not(windows)))]` 不會導致您的文件在非 Windows 目標上被隱藏，即使 `#[cfg(not(windows))]` 會這樣做。

如果項目上啟用了 `doc(auto_cfg)`，`doc(cfg)` 無論如何都會覆蓋它，因此在前兩個範例中，即使啟用了 `doc(auto_cfg)` 功能，顯示的內容仍然相同。

此屬性適用於模組和項目。

#### `#[doc(auto_cfg(hide(...)))]`

此屬性用於防止某些 `cfg` 被生成到視覺標記中。它只適用於 `#[doc(auto_cfg = true)]`，不適用於 `#[doc(cfg(...))]`。以前面的範例為例：

```rust
#[cfg(any(unix, feature = "futures-io"))]
pub mod futures {}
```

目前這會在文件中同時顯示 `unix` 和 `feature = "futures-io"`，這並不理想。若要防止 `unix` cfg 被顯示，您可以在 crate 根層級使用此屬性：

```rust
#![doc(auto_cfg(hide(unix)))]
```

或直接在某個項目／模組上使用，因為它涵蓋該項目的所有後代：

```rust
#[doc(auto_cfg(hide(unix)))]
#[cfg(any(unix, feature = "futures-io"))]
pub mod futures {
    // `futures` 及其所有後代的 cfg 中都不會顯示 "unix"。
}
```

如此一來，`unix` cfg 就永遠不會顯示在文件中。

Rustdoc 目前預設隱藏 `doc` 和 `doctest` 屬性，並保留更改「預設隱藏」屬性列表的權利。

此屬性僅接受識別符號或鍵／值項目的列表。因此您可以這樣寫：

```rust
#[doc(auto_cfg(hide(unix, doctest, feature = "something")))]
#[doc(auto_cfg(hide()))]
```

但不能這樣寫：

```rust
#[doc(auto_cfg(hide(not(unix))))]
```

因此，如果我們使用 `doc(auto_cfg(hide(unix)))`，這意味著它將隱藏所有提及 `unix` 的地方：

```rust
#[cfg(unix)] // 不顯示任何內容
#[cfg(any(unix))] // 不顯示任何內容
#[cfg(any(unix, windows))] // 僅顯示 `windows`
```

然而，它只影響 `unix` cfg，不影響功能旗標：

```rust
#[cfg(feature = "unix")] // 顯示 `feature = "unix"`
```

如果在同一個項目上使用 `cfg_auto(show(...))` 和 `cfg_auto(hide(...))` 來顯示／隱藏相同的 `cfg`，將會發出錯誤。範例：

```rust
#[doc(auto_cfg(hide(unix)))]
#[doc(auto_cfg(show(unix)))] // 錯誤！
pub fn foo() {}
```

使用此屬性將在此位置重新啟用 `auto_cfg`（如果它已被停用）：

```rust
#[doc(auto_cfg = false)] // 停用 `auto_cfg`
pub fn foo() {}
```

而使用 `doc(auto_cfg)` 將重新啟用它：

```rust
#[doc(auto_cfg = false)] // 停用 `auto_cfg`
pub mod module {
    #[doc(auto_cfg(hide(unix)))] // `auto_cfg` 被重新啟用。
    pub fn foo() {}
}
```

然而，在同一個項目上同時使用 `doc(auto_cfg = ...)` 和 `doc(auto_cfg(...))` 將發出錯誤：

```rust
#[doc(auto_cfg = false)]
#[doc(auto_cfg(hide(unix)))] // 錯誤
pub fn foo() {}
```

背後的原因是 `doc(auto_cfg = ...)` 啟用或停用功能，而 `doc(auto_cfg(...))` 則無條件啟用它，使得第一個屬性變得無用，因為它將被後續的 `doc(auto_cfg)` 屬性覆蓋。

#### `#[doc(auto_cfg(show(...)))]`

此屬性與 `#[doc(auto_cfg(hide(...)))]` 的效果相反：如果您使用了 `#[doc(auto_cfg(hide(...)))]` 並想在某個項目及其後代上恢復其效果，可以使用 `#[doc(auto_cfg(show(...)))]`。
它只適用於 `#[doc(auto_cfg = true)]`，不適用於 `#[doc(cfg(...))]`。

例如：

```rust
#[doc(auto_cfg(hide(unix)))]
#[cfg(any(unix, feature = "futures-io"))]
pub mod futures {
    // `futures` 及其所有後代的 cfg 中都不會顯示 "unix"。
    #[doc(auto_cfg(show(unix)))]
    pub mod child {
        // `child` 及其所有後代的 cfg 中都會顯示 "unix"。
    }
}
```

此屬性僅接受識別符號或鍵／值項目的列表。因此您可以這樣寫：

```rust
#[doc(auto_cfg(show(unix, doctest, feature = "something")))]
#[doc(auto_cfg(show()))]
```

但不能這樣寫：

```rust
#[doc(auto_cfg(show(not(unix))))]
```

如果在同一個項目上使用 `auto_cfg(show(...))` 和 `auto_cfg(hide(...))` 來顯示／隱藏相同的 `cfg`，將會發出錯誤。範例：

```rust
#[doc(auto_cfg(show(unix)))]
#[doc(auto_cfg(hide(unix)))] // 錯誤！
pub fn foo() {}
```

使用此屬性將在此位置重新啟用 `auto_cfg`（如果它已被停用）：

```rust
#[doc(auto_cfg = false)] // 停用 `auto_cfg`
#[doc(auto_cfg(show(unix)))] // `auto_cfg` 被重新啟用。
pub fn foo() {}
```

### 繼承

Rustdoc 會將父模組的 `cfg` 屬性合併到其子項目。例如，在此情況下，`non_unix` 模組將描述該模組完整的相容性矩陣，而不僅是直接附加的資訊：

```rust
#[doc(cfg(any(windows, unix)))]
pub mod desktop {
    #[doc(cfg(not(unix)))]
    pub mod non_unix {
        //
    }
}
```

> ![Available on (Windows or Unix) and non-Unix only.](https://hackmd.io/_uploads/SJrmwYeF2.png)

[未來版本的 rustdoc][boolean simplification] 可能會將此顯示簡化為「僅在 **Windows** 上可用」。

#### 重新匯出與內嵌

重新匯出的 `cfg` 屬性永遠不會與被重新匯出的項目屬性合併，除非重新匯出具有 `#[doc(inline)]` 屬性。在此情況下，被重新匯出項目的 `cfg` 將與重新匯出的 `cfg` 合併。

所謂「屬性合併」，是指如果重新匯出有 `#[cfg(unix)]` 而被重新匯出的項目有 `#[cfg(feature = "foo")]`，您只會在重新匯出上看到 `cfg(unix)`，只在被重新匯出的項目上看到 `cfg(feature = "foo")`，除非重新匯出有 `#[doc(inline)]`，此時您只會看到被重新匯出的項目同時具有 `cfg(unix)` 和 `cfg(feature = "foo")`。

範例：

```rust
#[doc(cfg(any(windows, unix)))]
pub mod desktop {
    #[doc(cfg(not(unix)))]
    pub mod non_unix {
        // 程式碼
    }
}

#[doc(cfg(target_os = "freebsd"))]
pub use desktop::non_unix as non_unix_desktop;
#[doc(cfg(target_os = "macos"))]
#[doc(inline)]
pub use desktop::non_unix as inlined_non_unix_desktop;
```

在此範例中，`non_unix_desktop` 只會顯示 `cfg(target_os = "freebsd")`，不會顯示來自 `desktop::non_unix` 的任何 `cfg`。

相反地，`inlined_non_unix_desktop` 將同時具有來自重新匯出和被重新匯出項目的 cfg。

這也意味著，如果一個 crate 重新匯出了外部項目，除非具有 `#[doc(inline)]`，否則 `cfg` 和 `doc(cfg)` 屬性將不可見：

```rust
// dep：
#[cfg(feature = "a")]
pub struct S;

// 使用 dep 的 crate：

// 文件中不會提及 `feature = "a"`。
pub use dep::S as Y;
```

## 缺點
[drawbacks]: #drawbacks

一個潛在的缺點是它增加了更多屬性，使文件變得更複雜。


## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為什麼不預設合併 cfg 和 doc(cfg) 屬性？

這個問題曾在 [rust-lang/rust#113091](https://github.com/rust-lang/rust/pull/113091) 中討論並實作。

當重新匯出具有不同 cfg 的項目時，可能會發生兩種情況：

 1. 重新匯出使用 cfg 的子集，此子集已足夠，項目將精確地以該子集顯示
 2. 重新匯出使用非子集的 cfg，如以下程式碼：
   ```rust
    #![feature(doc_auto_cfg)]

    #[cfg(target_os = "linux")]
    mod impl_ {
        pub fn foo() { /* impl for linux */ }
    }

    #[cfg(target_os = "macos")]
    mod impl_ {
        pub fn foo() { /* impl for darwin */ }
    }

    pub use impl_::foo;
   ```
   如果非子集的 cfg 是活躍的（例如在 Windows 上編譯此範例），那麼這將是一個編譯錯誤，因為項目不存在以供重新匯出。如果子集 cfg 是活躍的，則行為如第 1 點所述。


## 未解決的問題
[unresolved-questions]: #unresolved-questions

### 被 `cfg` 排除的項目

Rustdoc 不考慮被 `cfg` 排除的項目。此限制的原因是 Rustdoc 只能存取 rustc 的資訊：被 `cfg` 排除的項目雖然仍然存在，但沒有足夠的資訊讓 rustdoc 在生成文件時使用，因此不會被處理。

所以對於以下 crate，`function` 不會顯示在生成的文件中，除非您實際上向 Rustdoc 傳遞了 `--cfg special`：

```rust
#[cfg(special)]
pub fn function() {}
```

因此，常見的官方解決方案是使用半特殊的 cfg `doc`：

```rust
#[cfg(any(doc, special))]
pub fn function() {}
```

關於 Rustdoc 如何解決此問題有一些思路，但它們都有很大的缺點，因此本 RFC 不解決此問題，但未來（有望）會解決。

## 未來可能性
[future possibilities]: #future-possibilities


### 布林簡化
[boolean simplification]: #boolean-simplification

> ![Available on (Windows or Unix) and non-Unix only.](https://hackmd.io/_uploads/SJrmwYeF2.png)

當然，上面的範例等同於「僅在 **Windows** 上可用」。

我們可能不想對 rustdoc 是否會這樣做做出任何承諾，但為了相容性，Rustdoc 確實承諾 `#[doc(cfg(false))]` 不會隱藏文件。這意味著可以加入簡化功能，且不會導致文件神秘地消失。

此功能在 issue [rust-lang/rust#104991](https://github.com/rust-lang/rust/issues/104991) 中追蹤。
