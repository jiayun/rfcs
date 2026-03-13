> 本文為 [RFC 2977](https://rust-lang.github.io/rfcs/2977-stdsimd.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: stdsimd_project_group
- Start Date: 2020-08-28
- RFC PR: [rust-lang/rfcs#2977](https://github.com/rust-lang/rfcs/pull/2977)
- Rust Issue: [rust-lang/rust-libs#4](https://github.com/rust-lang/libs-team/issues/4)

## 摘要
[summary]: #summary

這是 [`lang-team#29`] 的專案小組 RFC 版本。

本 RFC 在 libs 團隊下成立一個新的專案小組，目標是在新的 `rust-lang/stdsimd` 儲存庫中打造一套可攜式 SIMD API，並以與 [`stdarch`] 相同的方式，透過標準函式庫中新增的 `std::simd`（以及 `core::simd`）模組對外公開。本專案小組的成果將是完成 [RFC 2948] 的定案，以及穩定化 `std::simd`。

## 動機
[motivation]: #motivation

目前穩定的 `core::arch` 模組由 [RFC 2325] 所描述，該 RFC 認為可攜式 API 是值得追求的，但超出了其範疇。現行的 [RFC 2948] 對此 API 提供了充分的動機說明。多年來，生態系統中出現了各種可攜式 SIMD 的實作，包括 [`packed_simd`] 和 [`wide`]，它們在實作上各有不同的取捨，但公開 API 仍保有一定的相似性。本小組將在標準函式庫中整合出一份「官方認可」的實作，並以穩定化為明確目標，對應 [2021 edition]。

## 章程
[charter]: #charter

### 目標

- 確定可攜式 SIMD API 的形態。
- 在標準函式庫中加入不穩定的 `std::simd` 與 `core::simd` API。這可能意味著將 `packed_simd` 更名為 `stdsimd` 並直接在其上進行開發，或是建立新的儲存庫並按需引入程式碼片段。
- 制定穩定化計劃，以便在 `std::simd` 的各部分準備就緒時逐步穩定化，並與其他不穩定功能協調配合。
- 回應使用者回饋並審查對 API 的貢獻。
- 根據最終 API 與穩定化計劃更新 [RFC 2948]。
- 穩定化 `std::simd`！

### 非目標

- 本小組並不直接致力於擴充更多 `core::arch` API。

### 成員要求

- 小組成員開放加入，任何有興趣的人都可以參與討論，持續貢獻者將被加入相應的團隊。

### 補充問題

#### 你需要 Rust 組織提供哪些支援，以及希望獲得哪些協助？

需要協助建立工作空間的基礎架構、將 `stdsimd` 整合進 `libcore`，以及熟悉此領域的工程師提供意見。

#### 為何應以專案小組而非社群努力的形式進行？

社群努力已產出正在使用中的函式庫，但要將這些函式庫整合進標準函式庫，需要一個擁有合併權限的小組。

#### 你預期與團隊之間的關係為何？

專案小組將定期向 libs 團隊更新進度，包括是否有任何阻礙。

#### 初始的牧羊人／領導者是誰？（建議 2 到 3 位，但不強制。）

- @BurntSushi
- @calebzulawski
- @hsivonen
- @KodrAus
- @Lokathor

#### 你的小組是長期運作還是臨時性質？

臨時性質

#### 若為臨時性質，預計運作多長時間？

直到 2021 edition，大約是 2021 年中。

#### 若適用，你預期與哪些其他小組或團隊有密切往來？

本專案小組將與以下團隊互動：

- libs
- compiler

#### 你的小組在哪些方面需要協助？

需要大量蒐集使用者回饋，以及編譯器開發者在實作方法上提供的建議。

[`packed_simd`]: https://github.com/rust-lang/packed_simd
[`wide`]: https://github.com/Lokathor/wide
[`stdarch`]: https://github.com/rust-lang/stdarch
[2021 edition]: https://github.com/rust-lang/rfcs/pull/2966
[RFC 2948]: https://github.com/rust-lang/rfcs/pull/2948
[RFC 2325]: https://rust-lang.github.io/rfcs/2325-stable-simd.html
[`lang-team#29`]: https://github.com/rust-lang/lang-team/issues/29
