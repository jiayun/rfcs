> 本文為 [RFC 3477](https://rust-lang.github.io/rfcs/3477-cargo-check-lang-policy.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cargo-check-lang-policy`
- Start Date: 2023-08-22
- RFC PR: [rust-lang/rfcs#3477](https://github.com/rust-lang/rfcs/pull/3477)

## 摘要
[summary]: #summary

本 RFC 旨在將 T-lang 關於 `cargo check` 與 `cargo build` 的政策正式化。

這是一份政策性 RFC，而非語言本身的變更，因此一經接受即「立即穩定」。編譯器中沒有對應的功能，也不需要後續的穩定化報告。

## 動機
[motivation]: #motivation

在 GitHub issues 中經常出現關於 Cargo 的 `check` 和 `build` 命令之間*確切*界線應該在哪裡、使用者應該期待什麼等討論。

本 RFC 從 T-lang 的角度提供了一個明確的政策，使 Rust 專案中的其他團隊以及 Rust 專案的使用者都能有一致的期待。

## 決策
[decision]: #decision

* `cargo build` 會捕捉所有 Rust 編譯錯誤。
* `cargo check` 只會捕捉部分可能的編譯錯誤。
* 一個 Rust 程式**必須**能夠通過 `cargo build` 編譯，才受 Rust 標準穩定性保證的涵蓋。

具體而言，如果某個 Rust 程式無法通過 `cargo build` 編譯，那麼它可能通過也可能無法通過 `cargo check`。如果一個程式無法通過 `cargo build` 編譯但通過了 `cargo check`，它在未來版本的 Rust 中仍可能無法通過 `cargo check`。當 `cargo build` 無法運作時，`cargo check` 結果的變更不被視為 Rust 的破壞性變更。

`cargo check` **應該**盡可能捕捉更多錯誤，但 `cargo check` 的重點在於提供「快速」的回答，而非「完整」的回答。
如果你需要一個涵蓋所有可能錯誤的完整回答，你**必須**使用 `cargo build`。
其理由在於，提供「完整」的回答需要（除其他事項外）進行完整的單態化（monomorphization）（因為某些錯誤，例如與關聯常數相關的錯誤，只能在單態化過程中被捕捉）。
單態化的成本很高：每個函式不再只需檢查一次，而是需要針對該 crate 所需的所有泛型參數選擇各檢查一次。
考慮到這個效能成本，以及單態化過程中的錯誤相當罕見，`cargo check` 選擇了速度優先而非完整性。

最佳化層級可能影響程式是否通過 `cargo check` 和/或 `cargo build` 的情況，除非有經 T-lang 批准的書面政策例外，否則視為錯誤。這類例外的一個例子是 [RFC #3016](https://rust-lang.github.io/rfcs/3016-const-ub.html)，該 RFC 指出 const 函式中的未定義行為無法總是被靜態偵測到（特別是最佳化可能導致未定義行為無法被偵測到）。

## 常見問題

### 為什麼 `check` 不能捕捉所有錯誤？

這裡最簡單的例子是連結器錯誤。在不實際完成所有產出物的生成並真正呼叫連結器的情況下，沒有實際的方法可以確認連結是否能正常運作，但到了那個階段，不如直接執行 `build`。

讓 `check` 比 `build` 更快的一個重要因素，正是*不做*那些事情。而且在純 Rust 程式碼中，連結器錯誤很少見，因此這通常是一個合理的取捨。

### 為什麼不在最佳化建置中允許更多東西通過？

Rust 非常重視[沒有停滯的穩定性][stability without stagnation]。我們希望確保之前能編譯的東西繼續能編譯，但我們也希望能夠持續改進 Rust，而不會受到如此嚴格的限制以至於事實上變得不可能。

如果某個最佳化可能允許更多東西通過編譯，這意味著對該最佳化的每一個微小調整都需要仔細審查，確認它*永遠*承諾支援什麼，這會對 rustc 的開發者造成極大的負擔。避免這種情況的最好方式，是讓最佳化只關乎讓程式更快，而非關乎什麼東西*能不能*編譯。

對於人們希望獲得某種行為的情況，那應該是作為有意的語言語意來保證的，我們可以適當地加以限制，使其無論有無最佳化都可行。

舉例來說，有各種 *lint* 在執行最佳化時能偵測到更多情況，但這也正是它們作為 lint 的原因之一——lint 從根本上來說是*不保證*的——而非作為語言的一部分的*錯誤*。

[stability without stagnation]: https://blog.rust-lang.org/2014/10/30/Stability.html#the-plan

## 未解決的問題
[unresolved-questions]: #unresolved-questions

* 是否存在我們*希望*允許最佳化層級影響程式通過或失敗建置的情況？這似乎不太可能。

## 未來的可能性
[future-possibilities]: #future-possibilities

* 本政策的任何未來變更都需要一份新的 RFC，以使此類變更盡可能清晰且可見。
