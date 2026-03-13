> 本文為 [RFC 0940](https://rust-lang.github.io/rfcs/0940-hyphens-considered-harmful.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `hyphens_considered_harmful`
- Start Date: 2015-03-05
- RFC PR: [rust-lang/rfcs#940](https://github.com/rust-lang/rfcs/pull/940)
- Rust Issue: [rust-lang/rust#23533](https://github.com/rust-lang/rust/issues/23533)

## 摘要

禁止在 Rust crate 名稱中使用連字號，但在 Cargo 套件中繼續允許使用。

## 動機

本 RFC 旨在調和兩種相互衝突的觀點。

第一點：crate 名稱中的連字號使用起來很不方便，且與語言的其他部分不一致。任何使用此類 crate 的人都必須在匯入時重新命名：

```rust
extern crate "rustc-serialize" as rustc_serialize;
```

本 RFC 的早期版本旨在透過完全移除連字號來解決這個問題。

然而，在套件名稱中保留 `-` 有大量的先例可循。GitHub、npm、RubyGems 和 Debian 等各種不同的系統都有使用連字號的既定慣例。禁止連字號將違背這些先例，並與更廣泛的社群產生摩擦。

幸運的是，Cargo 為我們提供了一個解決方案。它已經將*套件名稱*（由 Cargo 和 crates.io 使用）與 *crate 名稱*（由 rustc 和 `extern crate` 使用）這兩個概念分開。我們可以只禁止 crate 名稱中的連字號，同時在外層套件中仍然接受連字號。這既解決了可用性問題，又符合更廣泛的慣例。

## 詳細設計

### 禁止 crate 中的連字號（僅限此處）

在 **rustc** 中，強制要求所有 crate 名稱都是有效的識別符。

在 **Cargo** 中，繼續允許套件名稱中使用連字號。

差異在於 Cargo 傳遞給編譯器的 crate 名稱。如果 `Cargo.toml` 中*未*指定明確的 crate 名稱，則 Cargo 將使用套件名稱，但將所有 `-` 替換為 `_`。

例如，如果我有一個名為 `apple-fritter` 的套件，Cargo 將改為傳遞 `--crate-name apple_fritter` 給編譯器。

由於大多數套件不會自行設定 crate 名稱，這個對應規則將確保大多數含有連字號的套件能繼續在不修改的情況下建置。

### 在 crates.io 上識別 `-` 和 `_`

目前，crates.io 以不區分大小寫的方式比較套件名稱。這意味著，舉例來說，你無法上傳名為 `RUSTC-SERIALIZE` 的新套件，因為 `rustc-serialize` 已經存在。

在本提案下，我們將擴展此邏輯，同樣將 `-` 和 `_` 視為相同。

### 移除 `extern crate` 中的引號

修改 `extern crate` 的語法，使 crate 名稱不再需要加引號（例如 `extern crate photo_finish as photo;`）。現在所有 crate 名稱都是有效的識別符，此修改是可行的。

為了簡化過渡期，保留舊的 `extern crate` 語法，並透明地將所有連字號對應至底線。例如，`extern crate "silver-spoon" as spoon;` 將被解語法糖為 `extern crate silver_spoon as spoon;`。此語法將被標記為棄用，並在 1.0 之前移除。

## 缺點

### 套件與 crate 之間的不一致性

本提案使套件名稱和 crate 名稱不一致：前者接受連字號，後者則不接受。

然而，這個缺點在實踐中可能不成問題。如動機一節所暗示，大多數其他平台本來就對套件和 crate/模組使用不同的語法。由於套件系統與語言本身是正交的，兩者之間無需保持一致性。

### `-` 與 `_` 之間的不一致性

引用 @P1start 的說法：

> ……在選擇 crate 名稱時，還必須在 `-` 和 `_` 之間做出選擇，並記住某個特定的 crate 究竟使用哪一個，這也令人感到煩惱。

我認為，與其他命名問題一樣，這個問題可以透過慣例來解決。

## 替代方案

### 什麼都不做

與任何提案一樣，我們可以選擇什麼都不做。但基於上述原因，作者認為在 beta 版本發布之前解決這個問題非常重要。

### 同樣禁止套件名稱中的連字號

本 RFC 的早期版本提議同樣禁止套件中的連字號。這個想法的缺點已在動機一節中說明。

### 讓 `extern crate` 進行模糊匹配

另一個方案是，讓編譯器在查找 crate 時將連字號和底線視為相等。換句話說，crate `flim-flam` 可以同時匹配 `extern crate flim_flam` 和 `extern crate "flim-flam" as flim_flam`。

這比原始提案涉及更多的魔法，且不清楚它相對於原始提案有何優勢。

### 將連字號重新用作命名空間分隔符

另一個方案是將連字號視為 Rust 中的路徑分隔符。

例如，crate `hoity-toity` 可以透過以下方式匯入：

```rust
extern crate hoity::toity;
```

其解語法糖為：

```rust
mod hoity {
    mod toity {
        extern crate "hoity-toity" as krate;
        pub use krate::*;
    }
}
```

然而，在對本提案進行原型設計時，作者發現它過於複雜且充滿邊際案例。基於這些原因，作者選擇不推進此方案。

## 未解決的問題

目前尚無。
