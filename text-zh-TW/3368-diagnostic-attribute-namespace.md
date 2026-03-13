> 本文為 [RFC 3368](https://rust-lang.github.io/rfcs/3368-diagnostic-attribute-namespace.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: The `#[diagnostic]` attribute namespace
- Start Date: 2023-01-06
- RFC PR: [rust-lang/rfcs#3368](https://github.com/rust-lang/rfcs/pull/3368)
- Rust Issue: [rust-lang/rust#111996](https://github.com/rust-lang/rust/issues/111996)


## 摘要
[summary]: #summary

本 RFC 提議新增一個穩定的 `#[diagnostic]` 屬性命名空間，其中包含用於影響編譯器發出之錯誤訊息的屬性。此外，本 RFC 也提議新增 `#[diagnostic::on_unimplemented]` 屬性，以影響在特徵約束未滿足時編譯器所發出的錯誤訊息。

## 動機
[motivation]: #motivation

Rust 以在出錯時能產生有用的錯誤訊息著稱。儘管如此，仍有許多錯誤訊息有改善空間。在 Rust 生態系中，一個常見的例子是使用型別系統在編譯期驗證特定不變量的 crate 所產生的錯誤訊息。雖然這些 crate 為這些不變量提供了額外的保證，但有時在出錯時會產生大量難以理解的錯誤訊息，無法清楚指出問題所在。知名的例子包括 bevy、axum 或 diesel 等 crate。在某些情況下，特定的錯誤訊息總是對應某個特定的問題。透過提供此類 crate 的作者控制編譯器發出之錯誤訊息的工具，他們可以自行改善這種情況。

## 指引層級的說明
[guide-level-explanation]: #guide-level-explanation

此功能有兩種可能的使用者群體：

* 撰寫程式碼並使用編譯器錯誤訊息的使用者
* 撰寫涉及複雜型別階層的 crate 的使用者

第一類使用者群體將透過編譯器發出的錯誤訊息與此提議功能互動。因此，我預期此群體不需要大量文件說明。不過，我們可能會想指出某個特定的錯誤訊息是透過本文所描述的功能集提供，而非由編譯器本身產生，以避免使用者就不良錯誤訊息在編譯器的 issue tracker 中提交問題。

第二類使用者群體透過屬性與本文所描述的功能互動。這些屬性讓他們能夠提示編譯器在特定情況下發出特定的錯誤訊息。`#[diagnostic]` 屬性命名空間為此類屬性能做與不能做的事提供了一個通用框架。因此，使用者不會直接與屬性命名空間本身互動。

`#[diagnostic::on_unimplemented]` 屬性允許提示編譯器在某個特徵未被實作時發出特定的錯誤訊息。此屬性應提供以下介面：

```rust
#[diagnostic::on_unimplemented(
    message="message",
    label="label",
    note="note"
)]
trait MyIterator<A> {
    fn next(&mut self) -> A;
}


fn iterate_chars<I: MyIterator<char>>(i: I) {
    // ...
}
fn main() {
    iterate_chars(&[1, 2, 3][..]);
}
```

這可能會導致編譯器發出以下錯誤訊息：

```
error[E0277]: message
  --> <anon>:14:5
   |
14 |     iterate_chars(&[1, 2, 3][..]);
   |     ^^^^^^^^^^^^^ label
   |
   = note: note
   = help: the trait `MyIterator<char>` is not implemented for `&[{integer}]`
   = note: required by `iterate_chars`
```

我預期新屬性將被記錄在 Rust 參考手冊現有的 [Diagnostics](https://doc.rust-lang.org/reference/attributes/diagnostics.html) 屬性頁面上，類似於現有的屬性，例如 `#[deprecated]`。


## 參考層級的說明
[reference-level-explanation]: #reference-level-explanation

### `#[diagnostic]` 屬性命名空間

本 RFC 提議引入一個新的內建 `#[diagnostic]` 工具屬性命名空間。此命名空間旨在包含各種屬性，讓使用者能夠提示編譯器在特定情況（如型別不匹配、未滿足的特徵約束或類似情況）下發出特定的診斷訊息。將此類屬性收集在一個共同的命名空間中，使使用者更容易找到有用的屬性，也使語言團隊更容易為這些屬性建立一套通用規則。這也為日後將特定屬性的設計委託給其他團隊開啟了可能性。

此命名空間中的屬性通常預期採用以下形式：
```rust
#[diagnostic::attribute(option)]
```
其中可以在同一個屬性中出現多個 `option` 項目。`option` 預期在該位置是有效的屬性引數。

此命名空間中的任何屬性均可以：

* 提示編譯器在特定情況下發出特定的診斷訊息
* 只影響編譯器發出的訊息

此命名空間中的任何屬性均不得：

* 改變編譯結果，這意味著套用此類屬性，只要語法有效，就不應導致編譯錯誤
* 以使用者可以依賴的方式，從診斷來源傳遞資訊。例如，此類屬性不應允許使用者保持編譯成功，同時轉儲關於 `extern` 區塊的資訊以生成 C 標頭檔

編譯器允許：

* 忽略以下提示：
    + 特定屬性
    + 特定選項
* 隨時更改對特定屬性或選項的支援

編譯器不得：

* 更改屬性或選項的語義
* 對格式錯誤的屬性發出硬性錯誤

編譯器應當：

* 實作對無法識別的屬性或選項發出預設警告的 lint

目前，在 `#[diagnostic]` 命名空間中新增屬性或選項由語言團隊決定。語言團隊可以在無需新 RFC 的情況下，將這些決定部分或全部委託給其他團隊。

### `#[diagnostic::on_unimplemented]` 屬性

本節描述 `on_unimplemented` 屬性的語法及其預期工作方式。此屬性的規格部分作為 `#[diagnostic]` 屬性命名空間的範例和動機而提供。此外，它的提供是為了給本 RFC 一個具體的用途，使我們不僅僅是定義一個空的屬性命名空間。

```rust
#[diagnostic::on_unimplemented(
    message="message",
    label="label",
    note="note",
)]
trait MyIterator<A> {
    fn next(&mut self) -> A;
}
```


`message`、`label` 和 `note` 這三個選項都是可選的。它們以逗號分隔，結尾的逗號也是可選的。指定任何一個選項都會提示編譯器將通常發出的錯誤訊息部分替換為所提供的字串。至少需要存在其中一個選項，每個選項最多出現一次。這些選項可以透過使用 `{Self}` 或 `{A}`（其中 `A` 對應定義中的泛型型別名稱）來包含 `Self` 型別或任何泛型型別的型別資訊。這些佔位符會由編譯器替換為實際的型別名稱。

此外，`on_unimplemented` 屬性提供了透過 `if()` 選項指定應為哪些確切型別發出特定訊息的機制。它接受一組篩選選項。篩選選項由特徵定義中的泛型參數名稱以及應與之比對的型別路徑組成。此型別路徑可以是完整限定路徑，也可以引用當前作用域中的任何型別。作為一個特殊的泛型參數名稱，新增了 `Self` 以引用特徵實作的 `Self` 型別。如果特徵定義中對應的泛型參數與指定的型別匹配，則篩選選項求值為 `true`。只有在篩選操作求值為 `true` 時，所提供的 `message`/`note`/`label` 選項才會被發出。

`any` 和 `all` 選項允許組合多個篩選選項。`any` 選項在其中一個提供的篩選選項求值為 `true` 時匹配，`all` 選項要求所有提供的篩選選項均求值為 `true`。`not` 允許對給定的篩選選項取反，當內部篩選選項求值為 `false` 時，它求值為 `true`。這些選項可以嵌套以構建複雜的篩選器。

`on_unimplemented` 屬性可以多次套用於同一個特徵定義。多個屬性按順序求值，每個 `message`/`label`/`note` 選項的第一個匹配的實例會被發出。編譯器應當為被忽略的變體提供預設警告的 lint，這與 `match` 分支的情況類似。
```rust
#[diagnostic::on_unimplemented(
    if(Self = std::string::String),
    note = "That's only emitted if Self == std::string::String"
)]
#[diagnostic::on_unimplemented(
    if(A = String), // Refers to whatever `String` is in the current scope
    note = "That's only emitted if A == String",
)]
#[diagnostic::on_unimplemented(
    if(any(A = i32, Self = i32)),
    note = "That's emitted if A or Self is a i32",
)]
// this attribute will not have any affect as
// the attribute above will always match before
#[diagnostic::on_unimplemented(
    if(all(A = i32, Self = i32)),
    note = "That's emitted if A and Self is a i32"
)]
#[diagnostic::on_unimplemented(
    if(not(A = String)),
    // and implicitly `A` is not a `i32` as that case is
    // matched earlier
    note = "That's emitted if A is not a `String`"
)]
#[diagnostic::on_unimplemented(
    message="message",
    label="label",
    note="That's emitted if neither of the condition above are meet",
)]
trait MyIterator<A> {
    fn next(&mut self) -> A;
}
```

## 缺點
[drawbacks]: #drawbacks

一個可能的缺點是此功能為編譯器實作增加了額外的複雜性。編譯器需要處理一個額外的屬性命名空間以及至少一個額外的屬性。

另一個缺點是 crate 可能會提示比編譯器本身更低品質的錯誤訊息。從技術上講，編譯器可以自由忽略此類提示，但實際上，我認為以自動化方式判斷此類錯誤訊息的品質是不可能的。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

本提案旨在改善 rustc 所產生的錯誤訊息。它將賦予 crate 作者一個工具，以影響在特定情況下發出何種錯誤訊息，因為他們有時希望針對特定錯誤條件提供具體的細節說明。不實作本提案將維持現狀。目前，編譯器始終顯示「通用」錯誤訊息，即使顯示額外細節會更有幫助。

關於 `#[diagnostic]` 命名空間的命名，有以下替代方案：

* 使用 `#[rustc]` 命名空間作為這些屬性的命名空間。這將表明它們是 rustc 專有的擴充。由於我們可能希望鼓勵其他 Rust 實作也利用這些資訊，因此更通用的屬性命名空間似乎是更好的解決方案。

關於所提議的 `on_unimplemented` 屬性，有以下替代設計方案：

* 基於 `if()` 的篩選可能可以透過將屬性放在負特徵實作上來取代。這將把如下的篩選器

```rust
#[diagnostic::on_unimplemented(
    on(Self = `String`, message = "Strings do not implement `IntoIterator` directly")
)]
trait IntoIterator {}
```

轉換為以下負特徵實作：
```rust
#[diagnostic::on_unimplemented(message = "Strings do not implement `IntoIterator` directly")]
impl !IntoIterator for String {}
```

這將簡化所提議屬性的語法，但反過來會將基於型別的篩選實作阻塞在 `negative_impls` 的穩定化上。另一方面，這可能會簡化撰寫只匹配特定泛型型別集合的更複雜篩選器，並且透過重用現有的特徵系統，可以避免「重複」篩選邏輯。為了表達複雜的篩選邏輯，這可能至少需要對負特徵實作提供某種形式的 `specialization`。此方案的第二個缺點是，它將錯誤訊息與 crate 的公開 API 耦合在一起。移除一個負特徵實作是一個破壞性變更，而移除一個 `#[on_unimplemented]` 屬性只是對所發出編譯器錯誤的一項更改。


## 先前技術
[prior-art]: #prior-art

* [rustc_on_unimplemented](https://rustc-dev-guide.rust-lang.org/diagnostics.html#rustc_on_unimplemented) 已以 rustc 內部屬性的形式提供了所描述的功能。它被用於改善各種標準函式庫 API 的錯誤訊息。[此儲存庫](https://github.com/weiznich/rust-foundation-community-grant/) 包含了如何在外部 crate 中使用此屬性以改善其錯誤訊息的若干範例。
* [GHC](https://ghc.gitlab.haskell.org/ghc/doc/users_guide/exts/type_errors.html) 提供了一種用於指定自訂編譯期錯誤的 Haskell 機制。

值得注意的是，所有列出的類似功能都是非官方的語言擴充。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

在屬性命名空間穩定化之前，釐清各種潛在變更的處理程序：

* `on_unimplemented` 屬性的確切語法
    + `Self` 是否可以在該位置被接受，或者我們需要另一個名稱？
    + `if()` 在所提議的位置是否是有效的識別符？

## 未來的可能性
[future-possibilities]: #future-possibilities

* 新增版本控制方案
   + 針對特定屬性，透過 `#[diagnostic::attribute(version = 42)]`
   + 針對命名空間，透過 crate 層級的 `#[diagnostic::v{version_number}]` 屬性
   + 基於版次（editions）
   + 自訂版本控制方案
   + （若需要，以上每種變體均可以向後相容的方式新增）
* 更多屬性，如 `#[diagnostics::on_type_error]`
* 擴充 `#[diagnostics::on_unimplemented]` 屬性以納入 `#[do_not_recommend]` 的語義，或提供一個獨立的 `#[diagnostics::do_not_recommend]` 屬性
* 取消 `#[do_not_recommend]` 的 RFC 要求？
* 將 `#[diagnostics::on_unimplemented]` 套用於型別而非特徵
* 擴充 `if()` 篩選語法以允許更複雜的篩選運算式
* 允許 `#[diagnostic::on_unimplemented]` 放置於型別而非特徵上。這將允許第三方 crate 為 crate 外的特徵所觸發的未滿足特徵約束自訂錯誤訊息。
