> 本文為 [RFC 3673](https://rust-lang.github.io/rfcs/3673-rustdoc-types-maintainers.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2023-10-3
- RFC PR: [rust-lang/rfcs#3505](https://github.com/rust-lang/rfcs/pull/3505)

## 摘要
[summary]: #summary

[rustdoc-types](https://crates.io/crates/rustdoc-types) crate 將從個人維護轉變為由 rustdoc 團隊正式維護。

## 動機
[motivation]: #motivation

[`rustdoc-types`](https://crates.io/crates/rustdoc-types) 是一個發布在 crates.io 上的 crate。它被不穩定的 [rustdoc JSON](https://github.com/rust-lang/rust/issues/76578) 後端的使用者用來提供一個代表 `rustdoc --output-format json` 輸出的型別。它發布在 crates.io 上，供以 rustdoc-json 作為輸入的樹外工具使用。例如：

| 名稱 | 用途 |
|--|--|
| [awslabs/cargo-check-external-types] | [RFC 1977] 「私有依賴」的自製版本。檢查私有依賴中的型別是否被用於 crate 的公開 API 中。 |
| [Enselic/cargo-public-api] | 比較兩個 crate 的公開 API。用於檢查 semver 違規情況。 |
| [obi1kenobi/trustfall-rustdoc-adapter] | 用於查詢 Rust API 的更高層次類資料庫 API。被 [obi1kenobi/cargo-semver-checks] 使用。 |

[awslabs/cargo-check-external-types]: https://github.com/awslabs/cargo-check-external-types/blob/dc15c5ee7674a495d807481402fee46fdbdbb140/Cargo.toml#L16

[Enselic/cargo-public-api]: https://github.com/Enselic/cargo-public-api/blob/19f15ce4146835691d489ec9db3518e021b638e8/public-api/Cargo.toml#L27

[obi1kenobi/trustfall-rustdoc-adapter]: https://github.com/obi1kenobi/trustfall-rustdoc-adapter/blob/92cbbf9bc6c9dfaf40bba8adfbc56c0bb7aff12f/Cargo.toml#L15

[obi1kenobi/cargo-semver-checks]: https://github.com/obi1kenobi/cargo-semver-checks

[RFC 1977]: https://rust-lang.github.io/rfcs/1977-public-private-dependencies.html

目前我（[`@aDotInTheVoid`](https://github.com/aDotInTheVoid/)）在[我個人的 GitHub](https://github.com/aDotInTheVoid/rustdoc-types/) 上維護 `rustdoc-types` crate。沒有其他人擁有 GitHub 或 crates.io 的權限。這意味著如果我無法（或更可能是失去興趣）繼續維護，這個 crate 將不會得到更新。

此外，如果在我長時間離開電腦期間 `rustdoc-json-types` 發生更新，這個更新在 crates.io 上的發布將會延遲。這種情況發生在 format_version 29 上，它於 [4 月 8 日](https://github.com/rust-lang/rust/commit/537aab7a2e7fe9cdf50b5ff18485e0793cd8db62)合併，但由於個人原因，直到 [4 月 19 日](https://github.com/aDotInTheVoid/rustdoc-types/commit/ad92b911488dd42681e3dc7e496f777f556a94f6)才發布到 crates.io。[這種情況此前也差點發生過](https://github.com/aDotInTheVoid/rustdoc-types/issues/25)，但由於當時 bors 佇列較為空閒而得以避免。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

此事涉及：

1. 將 [github.com/aDotInTheVoid/rustdoc-types](https://github.com/aDotInTheVoid/rustdoc-types/) 倉庫遷移到 `rust-lang` 組織，並使 `rust-lang/rustdoc` 的維護者/擁有者。
2. 將 crates.io 上 `rustdoc-types` 的所有權轉移給 rustdoc 團隊。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

`rustdoc-types` 是樹內 [`rustdoc-json-types`](https://github.com/rust-lang/rust/tree/b8536c1aa1973dd2438841815b1eeec129480e45/src/rustdoc-json-types) crate 的重新發布版本。`rustdoc-json-types` 是 `librustdoc` 的依賴項，是 rustdoc-json 輸出格式的規範性真實來源。格式的變更以 PR 的形式提交到 `rust-lang/rust`，並會修改 `src/rustdoc-json-types`、`src/librustdoc/json` 和 `tests/rustdoc-json`。這些部分不會有任何變化。

將 `rustdoc-json-types` 重新發布為 `rustdoc-types` 是通過[一個腳本](https://github.com/aDotInTheVoid/rustdoc-types/blob/17cbe9f8f07de954261dbb9536c394381770de7b/update.sh)完成的，以使維護工作盡可能輕量。這也確保了所有格式/文件的變更都在 rust-lang/rust 倉庫中進行，並通過正常的審查流程。

更新/發布流程將移交給 T-rustdoc。在中期內，我（`@aDotInTheVoid`）仍將負責此工作，但：
- 以正式身份進行
- 為我停止維護時提供巴士因子保障。

我們（T-rustdoc）將在每次上游實作發生變更時繼續發布新版本的 `rustdoc-types` crate，並以正常的 SemVer 進行版本管理。`rust-lang/rust` 中對 rustdoc-json 的變更，若會導致無法發布 `rustdoc-types`（例如：使用 `rustc_*` crate 或 nightly 特性），將不會被接受。

### 遷移的實際機制

#### GitHub

GitHub 有一份[要求清單](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository)用於轉移倉庫。T-infra 將處理將倉庫遷移到 rust-lang GitHub 組織的權限問題。

完成後，我們應將 [`aDotInTheVoid/rustdoc-types`] 倉庫遷移至 rust-lang GitHub 組織中。T-rustdoc 將擁有 `maintain` 權限（通過 [team repo](https://github.com/rust-lang/team/)）。

#### crates.io

crates.io 的所有權通過[命令列](https://doc.rust-lang.org/cargo/reference/publishing.html#cargo-owner)管理。

我將執行以下命令來轉移所有權。

```
cargo owner --add github:rust-lang:rustdoc
cargo owner --add rust-lang-owner
cargo owner --remove aDotInTheVoid
```

之所以需要 `rust-lang-owner`，是因為團隊擁有者無法新增新的擁有者。

## 缺點
[drawbacks]: #drawbacks

- 為 rustdoc 團隊增加額外的維護負擔。
- 為 infra 團隊增加支援遷移的一次性維護負擔。


## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

- 我們可以繼續將 `rustdoc-types` 作為個人專案維護。這維持了現狀（如果本 RFC 或類似提案未被採納，情況將保持如此）。這是不理想的，因為：
      - 巴士因子：如果我無法或不願意維護 `rustdoc-types`，當它與樹內的 `rustdoc-json-types` 失去同步時，會造成大量不必要的混亂。
- 我們可以通過 rustup 捆綁 `rustdoc-types`。這是不理想的，因為這意味著使用者無法在穩定版 Rust 中依賴它，也無法依賴多個版本。
- 我們可以直接從 `rust-lang/rust` 發布 `rustdoc-json-types`。然而：
   - `rust-lang/rust` 目前不向 crates.io 發布。
   - `rustdoc-json-types` 目前不會更新 `Cargo.toml` 中的版本欄位。
   - 未來可能希望對 rustdoc 序列化與使用者反序列化使用不同的型別。

     這樣做的理由：
     - 可以通過避免分配到字串來實現效能優化
     - 可以幫助穩定化：
       - 允許將結構體/列舉標記為 `#[non_exhaustive]`
       - 允許潛在地支援多個格式版本。
   - `rustdoc-types` 是一個更友好的名稱，也是人們已經依賴的名稱。

## 先前技藝
[prior-art]: #prior-art

- [Rust RFC 3119](https://rust-lang.github.io/rfcs/3119-rust-crate-ownership.html) 建立了 Rust crate 所有權政策。在其分類下，`rustdoc-types` 屬於**刻意產出的製品（intentional artifact）**。
- [一些關於為何建立 `rustdoc-json-types` 的舊 zulip 討論。](https://rust-lang.zulipchat.com/#narrow/stream/266220-t-rustdoc/topic/JSON.20Format/near/223685843)當時的說法是，如果 T-Rustdoc 想要發布一個 crate，需要通過 RFC。這就是本 RFC。
- [`cargo
  metadata`](https://doc.rust-lang.org/cargo/commands/cargo-metadata.html)
  命令提供關於 cargo 套件的 JSON 資訊。
  [cargo-metadata](https://docs.rs/cargo_metadata/latest/cargo_metadata/) crate
  提供對此的存取介面。它不是 cargo 端型別宣告的匯出，而是手動撰寫的，且並非正式維護。這在過去曾[導致相容性問題](https://github.com/oli-obk/cargo_metadata/issues/240)。
  儘管是穩定版，確切的相容性情況[尚未確定](https://github.com/rust-lang/cargo/issues/12377)。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

目前無。

## 未來可能性
[future-possibilities]: #future-possibilities

當 rustdoc-json 特性穩定後，我們應向 crates.io 發布 1.0.0 版本。穩定後如何演進格式是一個尚未解答的問題。這是穩定化的阻礙因素，但不是本 RFC 的阻礙因素。
