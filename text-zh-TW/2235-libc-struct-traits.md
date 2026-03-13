> 本文為 [RFC 2235](https://rust-lang.github.io/rfcs/2235-libc-struct-traits.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `libc_struct_traits`
- Start Date: 2017-12-05
- RFC PR: [rust-lang/rfcs#2235](https://github.com/rust-lang/rfcs/pull/2235)
- Rust Issue: [rust-lang/rust#57715](https://github.com/rust-lang/rust/issues/57715)

## 摘要
[summary]: #summary

擴展 `libc` crate 中結構體所實作的特徵，加入 `Debug`、`Eq`、`Hash` 與 `PartialEq`。

## 動機
[motivation]: #motivation

此改動將讓下游 crate 能夠輕鬆地在其提供的任何包含 `libc` 結構體的型別上支援類似操作。此外，[Rust API 指引](https://rust-lang-nursery.github.io/api-guidelines/checklist.html) 指出，盡可能公開標準函式庫中的特徵是有益的做法。為了推動這些指引的落實，官方 Rust 函式庫應以身作則。

對於其中許多特徵，下游 crate 可以透過 newtype 包裝器輕鬆地為這些型別實作。舉個具體例子，`nix` crate 提供了包裝 `timespec` 結構體的 `TimeSpec` 包裝型別。這個包裝型別可以輕易地透過比較結構體中的兩個欄位來實作 `Eq`。

然而，有許多結構體體積龐大，且在不同平台之間差異顯著。`nix` 使用的其中一些結構體有 `dqblk`、`utsname` 和 `statvfs`。這些結構體的欄位及欄位型別在各平台間不盡相同。由於 `nix` 目標是支援與 `libc` 相同的多個平台，這種差異使得手動在包裝型別上實作這些特徵既耗時又容易出錯。

## 使用者導向說明
[guide-level-explanation]: #guide-level-explanation

在 `libc` 函式庫中新增 `extra_traits` 功能旗標，啟用後可為所有結構體啟用 `Debug`、`Eq`、`Hash` 與 `PartialEq` 的實作。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

若啟用了對應的功能旗標，`Debug`、`Eq`/`PartialEq` 與 `Hash` 特徵將作為自動 derive 加入 `src/macros.rs` 中的 `s!` 巨集。由於自動 derive 對超過 32 個元素的陣列無法運作，部分型別將需要手動實作。以提交 `bbda50d20937e570df5ec857eea0e2a098e76b2d` 上的 `x86_64-unknown-linux-gnu` 平台為基準，`libc` 中需要手動實作的結構體數量如下：

 * `Debug` - 17 個
 * `Eq`/`PartialEq` - 46 個
 * `Hash` - 17 個

## 缺點
[drawbacks]: #drawbacks

雖然大多數結構體能夠自動 derive 這些實作，但部分結構體無法做到（例如包含超過 32 個元素陣列的結構體）。這將使向 `libc` 新增某些結構體變得更加困難。

這個額外的特徵也將提高 `libc` 的測試需求。

## 理由與替代方案
[alternatives]: #alternatives

在單一功能旗標背後新增這些特徵實作，是以下列出的所有可能替代方案中，在實用性與易用性之間取得最佳平衡的選擇：

### 始終啟用，無功能旗標

這個方案被認為不適合，因為它會使編譯時間增加 100-200%。`libc` 的編譯時間測試在提交 `bbda50d20937e570df5ec857eea0e2a098e76b2d` 上進行，並修改為在 `extra_traits` 功能下（不啟用其他功能）加入此處討論的特徵 derive。部分型別因特定欄位無法 derive 這些特徵，因此從結構體宣告中移除。下表列出編譯時間：

|                              建置參數                                                        | 時間  |
|----------------------------------------------------------------------------------------------|-------|
| `cargo clean && cargo build --no-default-features`                                           | 0.84s |
| `cargo clean && cargo build --no-default-features --features extra_traits`                   | 2.17s |
| `cargo clean && cargo build --no-default-features --release`                                 | 0.64s |
| `cargo clean && cargo build --no-default-features --release --features extra_traits`         | 1.80s |
| `cargo clean && cargo build --no-default-features --features use_std`                        | 1.14s |
| `cargo clean && cargo build --no-default-features --features use_std,extra_traits`           | 2.34s |
| `cargo clean && cargo build --no-default-features --release --features use_std`              | 0.66s |
| `cargo clean && cargo build --no-default-features --release --features use_std,extra_traits` | 1.94s |

### 預設啟用的功能旗標

對於在依賴鏈中位於 `libc` 兩層以上的 crate 而言，它們將無法選擇退出。使用預設關閉的功能旗標也可能發生同樣的情況，但函式庫作者更可能將其作為功能旗標一併公開。

### 多個功能旗標

與其使用單一的 `extra_traits` 功能，不如提供該功能以及針對各個特徵的獨立功能旗標，例如：

 * `trait_debug` - 為所有結構體啟用 `Debug`
 * `trait_eg` - 為所有結構體啟用 `Eq` 與 `PartialEq`
 * `trait_hash` - 為所有結構體啟用 `Hash`
 * `extra_traits` - 透過依賴功能啟用上述所有特徵

這項改動應能在不需要所有特徵時縮短編譯時間。缺點是它會使 CI 變得更複雜。若日後編譯時間或使用者需求有所變化，可以以向後相容的方式在稍後加入。

## 待解問題
[unresolved]: #unresolved-questions
