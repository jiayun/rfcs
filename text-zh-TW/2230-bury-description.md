> 本文為 [RFC 2230](https://rust-lang.github.io/rfcs/2230-bury-description.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: optional_error_description
- Start Date: 2017-11-29
- RFC PR: [rust-lang/rfcs#2230](https://github.com/rust-lang/rfcs/pull/2230)
- Rust Issue:（留空）

## `Error::description()` 的預設實作
[summary]: #summary

為 `Error` trait 的 `description()` 方法提供預設實作，以省去使用者實作這個有缺陷方法的麻煩。

## 動機
[motivation]: #motivation

`description()` 方法對於 `Error` trait 的實作者和使用者來說都是浪費時間。description 與 `Display` 之間高度重疊，這造成了重複的實作工作，也讓人對這兩種顯示錯誤方式之間的關係感到困惑。

`description()` 方法無法輕易回傳包含每個實例錯誤描述的格式化字串。這對於與 borrow checker 搏鬥的新手使用者來說是個陷阱，對於嘗試顯示錯誤的使用者來說也是個陷阱，因為 `description()` 回傳的訊息會比 `Display` trait 提供的資訊更少。

## 指南級別說明
[guide-level-explanation]: #guide-level-explanation

讓我們引導使用者遠離 `description()` 方法。

1. 修改 `description()` 的文件，建議改用 `Display` trait。
2. 提供 `description()` 的預設實作，使得實作 `Error` trait 時不需要擔心這個方法。

## 參考級別說明
[reference-level-explanation]: #reference-level-explanation

`Error` trait 的使用者可以假裝這個方法不存在。

## 缺點
[drawbacks]: #drawbacks

當使用者開始省略自訂的 `description()` 實作時，仍在使用此方法的程式碼將開始收到預設字串，而非人工撰寫的描述。如果這成為問題，`description()` 方法也可以被正式棄用（使用 `#[deprecated]` 屬性）。然而，移除現有的 `description()` 實作並不緊迫，因此本 RFC 目前不提議正式棄用，以避免在過渡期間產生不必要的警告。

## 理由與替代方案
[alternatives]: #alternatives

- 不做任何改動，依賴第三方 crate 來改善錯誤的易用性（例如，各種提供 `Error` 實作巨集或 `Fail` trait 的 crate）。
- `description` 回傳的預設訊息可以不同。
    - 可以是硬編碼的通用字串，例如 `"error"`，
    - 可以回傳 `core::intrinsics::type_name::<Self>()`，
    - 可以嘗試更友善，例如使用型別的文件註解作為描述，或將型別名稱轉換為句子（`FileNotFoundError` -> "error: file not found"）。

## 未解決的問題
[unresolved]: #unresolved-questions

目前無。
