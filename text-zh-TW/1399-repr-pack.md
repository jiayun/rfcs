> 本文為 [RFC 1399](https://rust-lang.github.io/rfcs/1399-repr-pack.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `repr_packed`
- Start Date: 2015-12-06
- RFC PR: [rust-lang/rfcs#1399](https://github.com/rust-lang/rfcs/pull/1399)
- Rust Issue: [rust-lang/rust#33158](https://github.com/rust-lang/rust/issues/33158)

## 摘要
[summary]: #summary

擴展現有 `struct` 上的 `#[repr]` 屬性，加入 `packed = "N"` 選項以為 `struct` 型別指定自訂的封裝對齊。

## 動機
[motivation]: #motivation

許多 C/C++ 編譯器允許為結構體指定封裝對齊，這實際上會降低結構體及其欄位的對齊要求（例如 MSVC 的 `#pragma pack(N)`）。這種封裝在某些 C/C++ 函式庫中被大量使用（例如 Windows API 就普遍使用它，使得編寫像 `winapi` 這樣的 Rust 函式庫變得相當困難）。

目前，在缺乏適當的 `#[repr(packed = "N")]` 屬性的情況下，唯一的解決辦法是使用 `#[repr(packed)]` 再手動填入填充位元組，這是一項繁瑣的工作。即便如此，結果也不完全正確，因為整個結構體的對齊會變成 1，而實際需要的是 N（或者在 N 大於預設對齊時取預設值），所以這填補了目前在 Rust 中無法實現的缺口。

## 詳細設計
[design]: #detailed-design

`struct` 上的 `#[repr]` 屬性將擴展為接受如下形式：

```rust
#[repr(packed = "2")]
struct LessAligned(i16, i32);
```

這個結構體的對齊為 2，大小為 6，第二個欄位相對於結構體起始位址的偏移量為 2 而非 4。相較之下，若不加此屬性，結構體的對齊為 4，大小為 8，第二個欄位的偏移量為 4。

在語法上，`repr` 的 meta list 將擴展為接受名稱為 "packed"、值為可解析為 `u64` 字串的 name/value pair。此屬性的適用限制與接受值規則如下：

* 目前自訂封裝對齊僅能指定在 `struct` 宣告上。對 `enum` 或 `type` 定義指定不同封裝應屬於向後相容的擴展。
* 封裝值必須為 2 的冪次方。

指定此屬性後，結構體的對齊將為指定封裝值與結構體預設對齊兩者中的較小值。在計算欄位位置時，每個結構體欄位的對齊也將取指定封裝值與該欄位型別對齊兩者中的較小值。若指定的封裝值大於或等於結構體的預設對齊，則結構體的對齊與佈局不受影響。

與 `#[repr(C)]` 組合使用時，結構體的大小、對齊與佈局應與 C 中對應的結構體一致。

`#[repr(packed)]` 與 `#[repr(packed = "1")]` 的行為應完全相同。

由於這與 `#[repr(packed)]` 一樣會降低欄位的有效對齊（這曾導致 [issue #27060][gh27060]），存取欄位應為安全操作，但借用欄位應為不安全操作。

同時指定 `#[repr(packed)]` 與 N 不為 1 的 `#[repr(packed = "N")]` 應產生錯誤。

同時指定 `#[repr(packed = "A")]` 與 `#[repr(align = "B")]`，應仍按指定的封裝值對欄位進行封裝，再將整體對齊提升至指定的對齊值。此功能依賴 [RFC #1358][rfc1358] 的落地。

## 缺點
[drawbacks]: #drawbacks

## 替代方案
[alternatives]: #alternatives

* 替代方案是不實作此功能，繼續強制使用者使用 `#[repr(packed)]` 加手動填充，但這類結構體的對齊永遠為 1，這在很多情況下是錯誤的。
* 另一個替代方案是使用新屬性，例如 `#[pack]`。

## 待解決問題
[unresolved]: #unresolved-questions

* 此處描述的行為至少應與 MSVC 的行為一致。它是否也與其他 C/C++ 編譯器的行為一致？
* 借用對齊小於或等於指定封裝值的欄位是否應仍為安全操作，還是所有欄位借用都應為不安全操作？

[gh27060]: https://github.com/rust-lang/rust/issues/27060
[rfc1358]: https://github.com/rust-lang/rfcs/pull/1358
