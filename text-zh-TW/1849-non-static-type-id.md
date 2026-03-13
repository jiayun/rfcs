> 本文為 [RFC 1849](https://rust-lang.github.io/rfcs/1849-non-static-type-id.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: non_static_type_id
- Start Date: 2017-01-08
- RFC PR: [rust-lang/rfcs#1849](https://github.com/rust-lang/rfcs/pull/1849)
- Rust Issue: [rust-lang/rust#41875](https://github.com/rust-lang/rust/issues/41875)

## 更新

語言團隊最終[決定撤回此 RFC][retraction]。此 RFC 從未被實作。撤回的理由是該變更太容易被誤用，且未能提供足夠的效益。

[retraction]: https://github.com/rust-lang/rust/issues/41875#issuecomment-623023056

## 摘要
[summary]: #summary

移除 `type_id` 內建函式的 `'static` 限制，讓使用者能夠嘗試以下使用情境：生命週期與型別檢查無關，或生命週期正確性由程式中的其他部分保證。

## 動機
[motivation]: #motivation

有時候將型別編碼以便在執行期檢查是很有用的。這可以透過 `type_id` 內建函式來達成，它會給出一個保證在程式中所有可用型別間唯一的 id 值。缺點是它只對 `'static` 的型別有效，因為具體的生命週期並未被編碼在 id 中。在大多數情況下這是合理的，否則編碼後的型別可能被用來表示在其無效的生命週期中的資料。然而，有些情況下生命週期可以在型別 id 之外被正確地檢查，因此不可能錯誤地表示資料的有效性。這些情況目前無法使用型別 id，它們需要依賴變通方法。其中一種變通方法是定義一個帶有關聯型別的 trait，該關聯型別預期是實作者的 `'static` 版本：

```rust
unsafe trait Keyed {
	type Key: 'static;
}

struct NonStaticStruct<'a> {
	a: &'a str
}
unsafe impl <'a> Keyed for NonStaticStruct<'a> {
	type Key = NonStaticStruct<'static>;
}
```

這需要額外的樣板程式碼，如果實作不正確或未保持更新，可能會導致未定義行為。

此 RFC 提議簡單地移除 `type_id` 內建函式的 `'static` 限制，同時保持穩定的 `TypeId` 和 `Any` trait 不變。這樣，選擇使用不穩定內建函式的使用者可以建構他們所需的型別相等保證，而不必等待穩定 API 的支援。

這是擴展使用者在執行期推理其資料的可用工具的重要第一步。有了為非靜態型別取得保證唯一的型別 id 的能力，使用者可以建構自己的 `TypeId` 或 `Any` trait。

## 詳細設計
[design]: #detailed-design

移除 `libcore` 中 `type_id` 內建函式的 `'static` 限制。

允許非靜態型別的型別 id 會暴露具體生命週期未被納入考量的事實。這意味著 `SomeStruct<'a, 'b>` 的型別 id 將與 `SomeStruct<'b, 'a>` 相同，即使它們是不同的型別。

使用者需要非常小心地直接使用 `type_id`，因為如果生命週期未被正確驗證，很容易導致未定義行為。

## 如何教授此功能
[how-we-teach-this]: #how-we-teach-this

這變更了一個不穩定的編譯器內建函式，所以我們不需要教授它。此變更確實需要附帶充分的警告，說明它對於型別檢查是不健全的，且不能用來產生類似帶有生命週期參數的 `Any` trait。

## 缺點
[drawbacks]: #drawbacks

移除 `'static` 限制意味著呼叫者現在可能會依賴 `type_id` 不考慮具體生命週期的事實，即使這可能不是其最終預期的行為。

## 替代方案
[alternatives]: #alternatives

- 建立一個名為 `runtime_type_id` 的新內建函式，專門設計用來忽略具體的生命週期，就像 `type_id` 目前的做法。擁有一個完全獨立的內建函式意味著 `type_id` 未來可以變更為考慮生命週期，而不會影響那些特意忽略生命週期的使用情境。
- 不做此變更。繼續使用現有的變通方法來取得非靜態型別的 `TypeId`。

## 未解決的問題
[unresolved]: #unresolved-questions
