> 本文為 [RFC 2196](https://rust-lang.github.io/rfcs/2196-metabuild.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `metabuild`
- Start Date: 2017-10-31
- RFC PR: [rust-lang/rfcs#2196](https://github.com/rust-lang/rfcs/pull/2196)
- Rust Issue: [rust-lang/rust#49803](https://github.com/rust-lang/rust/issues/49803)

## 摘要

為 Cargo crate 引入一種機制，使其能夠使用宣告式建置腳本。這些腳本來自一或多個依賴項，而非透過 `build.rs` 檔案取得。支援在 crates.io 生態系中對宣告式建置腳本進行實驗。

## 動機

Cargo 為其建置流程規劃了許多潛在的理想改進，包括將 Cargo 建置流程與原生依賴項整合，以及與更廣泛的建置系統或專案整合，例如大型 mono-repo 建置系統或 Linux 發行版。

目前，這類系統面臨的最大問題在於 `build.rs` 腳本及其可執行的任意操作。此類建置系統通常需要更多關於嵌入在 `build.rs` 中的原生依賴項資訊，以便提供自己版本的依賴項，或以另一種元資料格式（例如其封裝系統或建置系統的依賴項）來編碼適當的依賴關係。目前，這類系統往往必須自行覆蓋 `build.rs` 腳本，並手動進行自訂的每個 crate 整合工作；沒有任何方法可以內省 `build.rs` 的行為，或取得建置腳本的宣告式語意描述。

與此同時，我們尚未擁有足夠精確的資訊來了解這類系統的需求，以便在首次嘗試時就設計出理想的 Cargo 元資料集。與其從一開始就嘗試構建完美的解決方案（並可能造成需要長期支援的中間狀態），我們建議在 crates.io 生態系中允許對宣告式建置系統進行實驗，透過提供類似 `build.rs` 腳本的模組化元件的 crate 來實現。按照慣例，此類腳本通常應從 `Cargo.toml` 讀取所需的任何參數和元資料，且格式也應讓其他與建置相關的軟體能夠讀取。

## 使用指南說明

在 `Cargo.toml` 的 `[package]` 區段中，你可以指定一個 `metabuild` 欄位，其值應為一個字串或字串列表，每個字串都必須與 `[build-dependencies]` 區段中指定的某個依賴項名稱完全相符。若你指定了 `metabuild`，就不得指定 `build`，Cargo 也會忽略任何存在的 `build.rs` 檔案。

當 Cargo 建置一個指定了 `metabuild` 欄位的 crate 時，在原本會建置並執行 `build.rs` 的時間點，它會改為依序呼叫各個指定 crate 的 `metabuild()` 函式。

實際上，Cargo 的行為就好像存在一個 `build.rs` 檔案，其中依序包含每個字串的 `extern crate` 行，以及一個依序呼叫每個 crate 中 `metabuild` 函式的 `main` 函式。例如，若 crate 包含 `metabuild = ["pkgc", "parsegen"]`，則等效的 `build.rs` 如下所示：

```rust
extern crate pkgc;
extern crate parsegen;

fn main() {
    pkgc::metabuild();
    parsegen::metabuild();
}
```

請注意，`metabuild` 函式刻意不接受任何參數；它們應從 `Cargo.toml` 取得所需的任何參數。在 crates.io 生態系中已有多個可解析 `Cargo.toml` 的 crate 存在。

另請注意，`metabuild` 函式不回傳錯誤型別；若發生失敗，它們應使用 panic。

未來與 Cargo 整合程度更高的介面版本，可能會加入讓 Cargo 傳遞從 `Cargo.toml` 預先解析的資料的方式，或讓 `metabuild` 函式回傳語意錯誤資訊的方式。Metabuild 介面也可能希望平行執行腳本、提供腳本之間的依賴關係，或以其他多種方式協調執行。這個最小化規格允許在 crates.io 生態系中對此類介面進行實驗，方法是透過提供原始 metabuild 介面的轉接器來實現。

## 參考級別說明

Cargo 呼叫 `build.rs` 的邏輯應檢查 `metabuild` 鍵，若存在，則按上述說明建立並呼叫一個臨時的 `build.rs`。在初始實作中，Cargo 可以在需要時於 `target` 目錄中產生並快取該 `build.rs`，與腳本的已編譯版本放在一起。

對於 Cargo 架構版本控制而言，使用 `metabuild` 鍵會導致 crate 要求足夠新的 Cargo 版本才能理解 `metabuild`。這應從不穩定的 Cargo 功能開始；在實驗和穩定化的過程中，此功能的實作可能會改變，因此需要調整實驗性建置腳本。

若 `metabuild` 中提到的任何字串與建置依賴項不相符，Cargo 應產生錯誤（在嘗試產生並編譯 `build.rs` 腳本*之前*）。但是，若某字串符合條件式建置依賴項（例如基於 feature 或 target 的條件），則 Cargo 只應在這些條件適用時呼叫該建置依賴項的 `metabuild` 函式。

Cargo 關於 `metabuild` 的文件應推薦一個用於從 `Cargo.toml` 解析資料的首選 crate，以避免每個 metabuild 函式的提供者都需要自行重新實作。

隨著我們為 metabuild crate 的開發和實作制定其他最佳實踐，我們應將這些實踐的通用程式碼提取並標準化為 crate。

## 缺點

雖然 Cargo 在功能仍不穩定時可以任意更改此介面，但一旦穩定化，Cargo 就必須永遠支援它，即使我們在未來開發出新的建置/metabuild 介面也是如此。

## 理由與替代方案

`metabuild` 可以只指向單一 crate，而不支援 crate 名稱列表；crates.io 生態系中的某個 crate 可以輕鬆提供「crate 名稱列表」功能，以及更進階的 crate 之間資訊流。然而，許多簡單的情況只需要依序呼叫一列 crate，在 Cargo 中處理這一種情況將簡化初始實驗，同時仍允許透過 crates.io 生態系中的其他 crate 實作更複雜的邏輯。

`metabuild()` 函式可以接受參數、回傳錯誤，或使用特徵。然而，這需要為所有這些提供適當的型別和特徵，以及提供這些型別和特徵的輔助 crate，而我們尚不知道需要或想要哪些介面。我們建議先透過 crates.io 生態系進行實驗，再考慮這類介面。

Cargo 可以編譯並執行一個獨立的類 `build.rs` 腳本來分別執行每個 metabuild 函式，而不是用一個腳本呼叫所有函式。

我們可以避免引入可擴充機制，改為在 Cargo 本身中逐一引入各個語意建置介面。然而，這會大幅妨礙實驗和開發，特別是這會讓評估任何給定建置功能的多種潛在方式變得更加困難。這樣的介面也無法為支援程式碼產生器提供明確的路徑。
