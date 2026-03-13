> 本文為 [RFC 3325](https://rust-lang.github.io/rfcs/3325-unsafe-attributes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `unsafe_attributes`
- Start Date: 2022-10-11
- RFC PR: [rust-lang/rfcs#3325](https://github.com/rust-lang/rfcs/pull/3325)
- Tracking Issue: [rust-lang/rust#123757](https://github.com/rust-lang/rust/issues/123757)

## Summary
[summary]: #summary

將某些屬性視為「unsafe」，使其必須以如下方式使用：

```rust
#[unsafe(no_mangle)]
```

## Motivation
[motivation]: #motivation

我們的某些屬性，例如 `no_mangle`，可以在[沒有任何 `unsafe` 區塊的情況下導致未定義行為](https://github.com/rust-lang/rust/issues/28179)。如果這是普通程式碼，我們會要求它們被放置在 `unsafe {}` 區塊中，但由於它們是屬性，這樣做就不太合適了。因此我們需要「unsafe 屬性」的概念以及相應的語法，用來聲明使用者已意識到這裡的 UB 風險（並且最好加上 SAFETY 註解，說明為何這樣使用屬性是安全的）。

## Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

*以下以 `no_mangle` 為例說明；其他屬性需要類似的說明。*

當宣告如下函式時：

```rust
#[no_mangle]
pub fn write(...) { ... }
```

這會使 Rust 產生一個具有連結器/匯出名稱 `write` 的全域可見函式。因此，其他想要呼叫 [POSIX `write` 函式](https://pubs.opengroup.org/onlinepubs/9699919799/functions/write.html)的程式碼，可能會改而呼叫這個 `write`。這很容易導致未定義行為：
- 另一個 `write` 可能有錯誤的簽名，導致參數傳遞不正確。
- 另一個 `write` 可能沒有 [write](https://man7.org/linux/man-pages/man2/write.2.html) 的預期行為，導致依賴此行為的程式碼產生錯誤。

為避免這種情況，在將函式宣告為 `no_mangle` 時，確保函式名稱不與其他全域具名函式衝突至關重要。類似於 `unsafe { ... }` 區塊用於確認程式碼是危險的且需要手動檢查，`unsafe(no_mangle)` 確認 `no_mangle` 是危險的且需要手動檢查其正確性：

```rust
// SAFETY: there is no other global function of this name
#[unsafe(no_mangle)]
pub fn my_own_write(...) { ... }
```

請注意，在撰寫函式庫 crate 時，通常無法聲稱「沒有其他同名的全域函式」。這是全域連結命名空間的根本限制，也不是 Rust 目前能夠克服的問題。使用此類假設的函式庫理想上應在某處公開說明，表示它們保留某個命名空間（例如所有以 `_mycrate__` 開頭的函式）供自己專用。

## Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

某些屬性（例如 `no_mangle`、`export_name`、`link_section`——較完整的列表請見[此處](https://github.com/rust-lang/rust/issues/82499)）被視為「unsafe」屬性。unsafe 屬性只能在屬性宣告的 `unsafe(...)` 內使用，例如：

```rust
#[unsafe(no_mangle)]
```

出於向下相容的原因，在 `unsafe(...)` 外使用這些屬性只是一個 lint，而不是硬性錯誤。此 lint 名為 `unsafe_attr_outside_unsafe`，最初預設為 allow。未來新增的 unsafe 屬性可以從一開始就硬性要求 `unsafe`，因為不存在向下相容的顧慮。2024 edition 也預期會提高此 lint 的嚴重程度，甚至可能在某些 edition 上使其成為硬性錯誤。

在語法上，對於每個 unsafe 屬性 `attr`，我們現在在任何可以使用 `attr` 的地方（特別是在 `cfg_attr` 內部）也接受 `unsafe(attr)`。`unsafe` 不能巢狀、不能包含 `cfg_attr`，也不能包含任何其他（非 unsafe）屬性。`unsafe` 內只能使用單一屬性，即 `unsafe(foo, bar)` 是無效的。

`deny(unsafe_code)` lint 會拒絕在 `unsafe(...)` 區塊內外使用 unsafe 屬性。（該 lint 目前有特殊處理來拒絕這些屬性。一旦有了本 RFC 所提議的「unsafe 屬性」通用概念，就不再需要那些特殊處理了。）

即使函式宣告在 `unsafe` 區塊內，`unsafe(...)` 屬性區塊仍然是必要的。也就是說，以下是一個錯誤：

```rust
fn outer() {
  unsafe {
    #[no_mangle]
    fn write() {}
  }
}
```

這與運算式層級的 unsafe 不會被繼承到內部宣告的項目的事實一致。

## Drawbacks
[drawbacks]: #drawbacks

我認為，如果我們在 Rust 1.0 前後就想到這個問題，它應該不會有太大爭議。現在的情況是，這個提案會造成大量的變動，因為所有現有的 unsafe 屬性用法都需要調整。對於在 `unsafe(...)` 外使用 unsafe 屬性的警告，應該提供自動修正功能，以幫助簡化這裡的過渡過程。

## Rationale and alternatives
[rationale-and-alternatives]: #rationale-and-alternatives

- **什麼都不做。** 我們可以完全不採取行動，維持現狀。然而這樣我們就無法修復諸如 [`no_mangle` 不健全](https://github.com/rust-lang/rust/issues/28179)這樣的問題，而這是最古老的未解決健全性問題之一。
- **重新命名。** 我們可以將屬性重新命名為 `unsafe_no_mangle` 等形式。然而這與我們在運算式中處理 `unsafe` 的方式不一致，感覺更加缺乏系統性，更像是臨時解決方案。
- **`deny(unsafe_code)`。** 我們已經[開始了這個過程](https://github.com/rust-lang/rust/issues/82499)，即當使用 `deny(unsafe_code)` 時拒絕這些屬性。我們可以說這就足夠了。然而本 RFC 的作者認為這是不夠的，因為只有少數 crate 使用該 lint，而且這不是 Rust 的正確預設值（使用者必須主動選擇啟用一個健全性關鍵診斷——這完全違背了 Rust 的「預設安全」目標）。本 RFC 表示，`deny(unsafe_code)` 確實應該拒絕這些屬性，但我們應該更進一步，要求使用顯式的 `unsafe(...)` 屬性區塊才能使用它們。
- **項目層級的 unsafe 區塊。** 我們可以找到某種方式，在整個函式或模組周圍設置「unsafe 區塊」。然而，這會違背保持 `unsafe` 區塊盡量小的一般目標。大型 `unsafe` 區塊有可能在不知不覺中意外呼叫了 unsafe 操作。
- **其他語法。** 顯然我們可以為相同的概念選擇不同的語法，但這種語法似乎是將普通程式碼中 unsafe 區塊的概念與現有屬性語法結合的最自然方式。

## Prior art
[prior-art]: #prior-art

我們有 `unsafe` 區塊；這基本上就是「屬性 DSL」中的相同概念。

在屬性 DSL 中，我們已經有了一個「巢狀」結構：`cfg_attr`。它允許像 `#[cfg_attr(debug_assertions, deny(unsafe_code), allow(unused))]` 這樣的用法，因此在單一屬性內放置屬性列表是有先例的。

我不知道有其他語言會區分安全和 unsafe 屬性。

## Unresolved questions
[unresolved-questions]: #unresolved-questions

- **不同的 lint 分階段方式。** 對於在 `unsafe(...)` 外使用現有 unsafe 屬性（如 `no_mangle`）的 lint，可以以各種方式分階段推進：一開始可以是預設警告，或者等一段時間再這樣做；它可以依 edition 而定；最終可能成為預設拒絕或甚至在某些 edition 上成為硬性錯誤——這裡有很多細節，可以在流程中稍後再決定。

## Future possibilities
[future-possibilities]: #future-possibilities

- **Unsafe 屬性過程宏。** 我們可以想象類似這樣的東西：
    ```
    #[proc_macro_attribute(require_unsafe)]
    fn spoopy(args: TokenStream, input: TokenStream) -> TokenStream {…}
    ```
  用來宣告某個屬性過程宏是 unsafe 的，必須只作為 unsafe 宏使用。這種 unsafe 的屬性過程宏必須在註解中宣告其安全要求。（這裡的 `unsafe` 來自 `unsafe fn`，而本 RFC 其餘部分使用的是來自 `unsafe { ... }` 的 `unsafe`。）
- **Unsafe derive。** 我們可以使用 `#[unsafe(derive(Trait))]` 來衍生一個 `unsafe impl`，當衍生宏本身無法檢查所有必要的安全條件時（即這是「unsafe 的衍生」）。
- **Unsafe 工具屬性。** 與上述相同，但針對工具屬性。
- **語句上的 unsafe 屬性。** 目前我們擁有的 unsafe 屬性在語句層級上沒有意義。一旦我們確實有了 unsafe 語句屬性，就需要弄清楚在 `unsafe {}` 區塊內是否仍然需要寫 `unsafe(...)`。
- **列表與巢狀。** 我們可以規定 `unsafe(...)` 可以包含任意屬性（包括安全屬性）的列表，可以巢狀，並且可以包含適當展開的 `cfg_attr`。然而這可能會使未來一致支援非內建 unsafe 屬性變得棘手，因此本 RFC 提議暫時不這樣做。目前的方法與未來允許列表和巢狀是向前相容的。
- **Unsafe crates。** 某些屬性的要求無法在本地完全滿足。例如，如果一個函式庫 crate 使用了 `no_mangle`，這實際上給*最終二進位檔的作者*帶來了確保符號不衝突的負擔。未來若 Rust 工具能自動將此類要求呈現給下游程式碼，例如在 crate 生成的 rustdoc 中自動列出「已使用的 unsafe 屬性」，將會更好。
