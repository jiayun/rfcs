> 本文為 [RFC 1623](https://rust-lang.github.io/rfcs/1623-static.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: static_lifetime_in_statics
- Start Date: 2016-05-20
- RFC PR: [rust-lang/rfcs#1623](https://github.com/rust-lang/rfcs/pull/1623)
- Rust Issue: [rust-lang/rust#35897](https://github.com/rust-lang/rust/issues/35897)

## 摘要
[summary]: #summary

讓 `static` 和 `const` 宣告中的生命週期預設為 `'static`。

## 動機
[motivation]: #motivation

目前，在 `static` 和 `const` 宣告中使用參考相當繁瑣，因為必須明確寫出 `&'static ..`。此外，冗長的生命週期名稱會造成大量的向右縮排，使得程式碼難以排版得賞心悅目。

舉例來說，若將生命週期預設為 `'static`，可以將：
```rust
static my_awesome_tables: &'static [&'static HashMap<Cow<'static, str>, u32>] = ..
```
轉換為：
```rust
static my_awesome_table: &[&HashMap<Cow<str>, u32>] = ..
```

型別宣告仍然會造成一些向右縮排，但至少所有包含的資訊都是有用的。此規則有一個例外：函式簽名的生命週期省略將維持現有行為（請見下方範例）。

## 詳細設計
[design]: #detailed-design

RFC #599 為 trait 物件所設立的預設規則，同樣適用於 `static` 和 `const` 宣告。在這些宣告中，若未明確給定生命週期，編譯器將假設所有參考生命週期（包括透過泛型替換所得到的參考生命週期）皆為 `'static`。

請注意，此 RFC 並不禁止明確撰寫生命週期，它僅設定在未給定時的預設值。因此，此變更不會造成任何相容性中斷，是向後相容的。實作此 RFC 也極不可能限制我們日後對 `static` 和 `const` 定義的設計空間。

`'static` 預設值*不會*覆蓋函式簽名中的生命週期省略，而是與之並存：

```rust
static foo: fn(&u32) -> &u32 = ...;  // for<'a> fn(&'a u32) -> &'a u32
static bar: &Fn(&u32) -> &u32 = ...; // &'static for<'a> Fn(&'a u32) -> &'a u32
```

使用泛型時，其行為與其他地方相同，同樣區分函式生命週期與參考生命週期。值得注意的是，仍然可以明確寫出生命週期。

```rust
trait SomeObject<'a> { .. }
static foo: &SomeObject = ...; // &'static SomeObject<'static>
static bar: &for<'a> SomeObject<'a> = ...; // &'static for<'a> SomeObject<'a>
static baz: &'static [u8] = ...;

struct SomeStruct<'a, 'b> {
    foo: &'a Foo,
    bar: &'a Bar,
    f: for<'b> Fn(&'b Foo) -> &'b Bar
}

static blub: &SomeStruct = ...; // &'static SomeStruct<'static, 'b> for any 'b
```

在函式型別中，若*不符合*省略條件，省略生命週期仍然是錯誤，例如：

```rust
static blobb: FnMut(&Foo, &Bar) -> &Baz = ...; //~ ERROR: missing lifetimes for
                                               //^ &Foo, &Bar, &Baz
```

這確保了那些真正複雜、需要完整型別文件的情況不會被不恰當地縮寫。

另外值得注意的是，由於 `static` 和常數沒有 `self` 型別，省略只對不同的輸入生命週期，或單一輸入加輸出生命週期的情況有效。

## 缺點
[drawbacks]: #drawbacks

此變更沒有已知的缺點。

## 替代方案
[alternatives]: #alternatives

* 維持現狀。所有使用靜態參考的人都對必須加上 `'static` 卻對可讀性毫無幫助感到厭煩。若有大量資源需要處理，人們將會訴諸編寫巨集。
* 撰寫前述的巨集。這在使用者體驗方面較差。依據實作方式，是否能為泛型中的生命週期設定預設值可能有所不同。
* 將所有未省略的生命週期設為 `'static`。這樣做的缺點是會產生難以察覺的錯誤（這些錯誤可能還會出現在錯誤的位置），並造成使用者混淆。
* 將所有未宣告的生命週期設為 `'static`。這因為與生命週期省略相互干擾，而不具向後相容性。
* 為 `static` 推斷型別。省略型別使得程式碼更難推理，因此即使日後要為 `static` 實作型別推斷，將生命週期設為預設值仍有助於將成本效益比推向更明確的程式碼方向。因此，即使日後可能實作型別推斷，也建議先進行此項變更。

## 未解決的問題
[unresolved]: #unresolved-questions

* 是否有第三方的 Rust 程式碼處理工具需要更新以因應此變更？
