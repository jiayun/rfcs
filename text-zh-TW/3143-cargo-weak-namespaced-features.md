> 本文為 [RFC 3143](https://rust-lang.github.io/rfcs/3143-cargo-weak-namespaced-features.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `weak-dep-features` and `namespaced-features`
- Start Date: 2021-06-10
- RFC PR: [rust-lang/rfcs#3143](https://github.com/rust-lang/rfcs/pull/3143)
- Tracking Issues: [rust-lang/cargo#5565](https://github.com/rust-lang/cargo/issues/5565) and [rust-lang/cargo#8832](https://github.com/rust-lang/cargo/issues/8832)

## 摘要

本 RFC 提議將 `weak-dep-features` 和 `namespaced-features` 這兩項 Cargo 增強功能正式穩定化。這些增強功能在 Cargo 的[特性系統][feature system]中引入了以下新增內容：

弱依賴特性（Weak dependency features）新增了一種能力，可以指定[可選依賴][optional dependency]的特性僅在該可選依賴已被其他特性啟用的情況下才會被啟用。

命名空間特性（Namespaced features）將依賴名稱與特性名稱的命名空間分離。

這些增強功能已經完成實作，但由於其語法僅在 nightly 頻道可用，且目前不允許在 [crates.io] 上使用，因此測試較為有限。
有關如何在 nightly 上使用它們的更多資訊，請參閱[弱依賴特性][Weak dependency features]和[命名空間特性][Namespaced features]。

[feature system]: https://doc.rust-lang.org/cargo/reference/features.html
[crates.io]: https://crates.io/
[Weak dependency features]: https://doc.rust-lang.org/cargo/reference/unstable.html#weak-dependency-features
[Namespaced features]: https://doc.rust-lang.org/cargo/reference/unstable.html#namespaced-features
[optional dependency]: https://doc.rust-lang.org/cargo/reference/features.html#optional-dependencies

## 動機

這些對 Cargo 特性系統的增強功能，解鎖了表達某些目前難以或無法實現的特性規則的能力。
許多使用可選依賴的專案都可能遇到這些問題，這些都是廣為人知的痛點。
引入這些增強功能可以緩解其中部分痛點。

### 弱依賴特性的使用情境

有時候，套件可能希望將某個特性「轉發」給其依賴。這可以透過在 `[features]` 表格中使用 `dep_name/feat_name` 語法來實現。
然而，有一個缺點是：如果該依賴是可選依賴，這樣做會隱式地啟用該依賴，這可能不是你想要的結果。
弱依賴語法提供了一種方式，可以控制在這種情況下是否自動啟用該可選依賴。

例如，如果你的 crate 有可選的 `std` 支援，你可能也需要在依賴上啟用 `std` 支援。
但你可能不希望僅因為啟用了 `std` 就啟用那些依賴。

```toml
[dependencies]
serde = { version = "1.0", optional=true, default-features = false }

[features]
# This will also enable serde, which is probably not what you want.
std = ["serde/std"]
```

### 命名空間特性的使用情境

目前，可選依賴會自動獲得一個同名的特性來啟用該依賴。
然而，這會造成相容性隱患，因為該可選依賴的存在可能是套件不想對外暴露的內部細節。
雖然可以透過文件說明來稍加緩解，但這仍是一個令人不安的問題——使用者可能會啟用你不希望他們直接控制的可選依賴。
命名空間特性提供了一種「隱藏」可選依賴的方式，讓使用者無法直接啟用可選依賴，只能透過其他明確定義的特性來啟用。

此外，移除特性名稱不能與依賴名稱衝突的限制，讓你可以使用更自然的特性名稱。例如，如果你對 `serde` 有可選依賴，並且希望同時在其他依賴上啟用 `serde`，目前你無法定義一個名為 `serde` 的特性，而必須指定一個替代名稱，例如 `serde1`：

```toml
[features]
# This is an awkward name to use because dependencies and features
# share the same namespace.
serde1 = ["serde", "chrono/serde"]
```

另一個例子，這裡 `lazy_static` 在使用 `regex` 時是必要的，但你不希望使用者知道 `lazy_static` 的存在。

```toml
[dependencies]
# This implicitly exposes both `regex` and `lazy_static` externally. However,
# enabling just `regex` will fail to compile without `lazy_static`.
regex = { version = "1.4.1", optional = true }
lazy_static = { version = "1.4.0", optional = true }

[features]
# Another circumstance where you have to pick a name that doesn't conflict,
# which may be confusing.
regexp = ["regex", "lazy_static"]
```

## 指南層級說明

以下是對[特性指南][features guide]中對應章節的替換內容。

[features guide]: https://doc.rust-lang.org/cargo/reference/features.html

### 可選依賴

依賴可以被標記為「可選的」，這意味著它們預設不會被編譯。
然後可以在 `[features]` 表格中以 `dep:` 前綴指定它們，表示當給定的特性被啟用時應該建置這些依賴。
例如，假設為了支援 AVIF 圖片格式，我們的函式庫需要啟用另外兩個依賴：

```toml
[dependencies]
ravif = { version = "0.6.3", optional = true }
rgb = { version = "0.8.25", optional = true }

[features]
avif = ["dep:ravif", "dep:rgb"]
```

在這個例子中，`avif` 特性將會啟用列出的兩個依賴。

如果可選依賴未在 `[features]` 表格中的任何地方被指定，Cargo 將會自動定義一個同名的特性。
例如，假設我們的 2D 圖片處理函式庫使用一個外部套件來處理 GIF 圖片。
這可以這樣表示：

```toml
[dependencies]
gif = { version = "0.11.1", optional = true }
```

如果 `dep:gif` 未在 `[features]` 表格中被指定，Cargo 將會自動定義一個如下所示的特性：

```toml
[features]
# Cargo automatically defines this if "dep:gif" is not specified anywhere else.
gif = ["dep:gif"]
```

如果你想將可選依賴的名稱直接暴露給套件使用者，這是一個便利的做法。
如果你不希望使用者直接啟用可選依賴，那麼請將 `dep:` 字串放在另一個你確實想暴露的特性中，例如上面的 `avif` 範例。

你接下來可以使用 `cfg` 巨集有條件地使用這些特性，就像使用任何其他特性一樣。
例如，`cfg(feature = "gif")` 或 `cfg(feature = "avif")` 可以用來有條件地包含這些圖片格式的介面。

> **注意**：另一種有條件地引入依賴的方式是使用[平台特定依賴][platform-specific dependencies]。
> 這些是基於目標平台的條件判斷，而非使用特性。

[platform-specific dependencies]: https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html#platform-specific-dependencies

#### `[features]` 表格中的依賴特性

依賴的特性也可以在 `[features]` 表格中啟用。
這可以透過 `dependency-name/feature-name` 語法來完成，表示為該依賴啟用指定的特性。例如：

```toml
[dependencies]
jpeg-decoder = { version = "0.1.20", default-features = false }

[features]
# Enables parallel processing support by enabling the "rayon" feature of jpeg-decoder.
parallel = ["jpeg-decoder/rayon"]
```

如果該依賴是可選依賴，此語法也會同時啟用該依賴。
如果你不想要這種行為，替代語法 `dependency-name?/feature-name`（使用 `?` 字元）告訴 Cargo 只有在該依賴已被其他特性啟用的情況下，才啟用給定的特性。
例如：

```toml
[dependencies]
# Defines an optional dependency.
serde = { version = "1.0", optional=true, default-features = false }

[features]
# This "std" feature enables the "std" feature of serde, but only if serde is enabled.
std = ["serde?/std"]
```

## 參考層級說明

### 索引變更

作為參考，目前的索引格式記載於[此處](https://doc.rust-lang.org/cargo/reference/registries.html#index-format)。

在套件描述中新增了一個 `"features2"` 欄位，其形式與 `"features"` 欄位相同，是一個物件。
在讀取索引時，Cargo 會將 `"features2"` 中找到的值合併到 `"features"` 中。
這有助於避免破壞早於 1.19 版本（發布於 2017-07-20）的 Cargo，這些舊版本在遇到新語法時會回傳錯誤，即使存在 `Cargo.lock` 檔案也是如此。
這些舊版本將會*忽略* `"features2"` 欄位，讓它們在有 `Cargo.lock` 檔案（或它們所需的套件未使用新語法）的情況下能夠正常運作。

在發布時，[crates.io] 負責在將條目儲存到索引之前，將新語法分離到 `"features2"` 物件中。
其他套件倉庫無需費心處理此問題，因為早於 1.19 版本的 Cargo 不支援其他套件倉庫（但如果它們願意，也可以進行分離）。

Cargo 在發布時不會將可選依賴的「隱式」特性新增到特性表格中，這些仍會在讀取索引時自動推斷。

此外，在索引套件結構中新增了一個 `"v"` 欄位，這是一個整數，表示所使用的 schema 的「版本」。
如果未指定，預設值為 `1`，表示新增 `"features2"` 之前的 schema。
值 `2` 表示該套件包含新的特性語法，且可能包含 `"features2"` 鍵。
在發布時，套件倉庫負責根據新特性語法的存在與否來設定 `"v"` 欄位。

版本欄位的新增有助於防止舊版 Cargo 更新到它無法理解的更新版本套件。
自 1.51 版本起，Cargo 已支援 `"v"` 欄位，並會忽略任何 `"v"` 值大於 1 的條目。
這意味著使用早於 1.51 版本（發布於 2021-03-25）的 Cargo 執行 `cargo update` 時，在更新開始使用新語法的套件時可能無法正常運作。這可能會出現以下任一情況：

1. 它會更新到新版本並正常運作，如果實際上沒有使用新的特性語法。
2. 如果某些需求要求使用新特性之一，它會跳過該套件。
3. 它會更新並成功建置，但使用了錯誤的特性（因為新特性未被正確啟用）。
4. 它會更新，但建置會失敗，因為所需的新特性未被啟用。
5. 如果找不到符合的版本，更新會失敗，因為所需的特性不可用。

希望支援早於 1.51 版本 Cargo 的套件作者，可能需要避免使用新的特性語法。

### 內部解析器變更

在內部，Cargo 將切換為始終使用「新」特性解析器，如果套件使用 `resolver="1"`（這是 2021 版次之前的預設值），該解析器可以模擬舊解析器的行為。
這對使用者來說應該是不可感知的，但這是 Cargo 的一個重大架構變更。

## 缺點

* 這為特性語法增加了複雜性。對於不熟悉 `Cargo.toml` 格式的人來說，理解這種語法可能很困難，而且在網路和文件中搜尋特殊符號也可能很困難。
* 這可能會鼓勵繼續為特性運算式增加複雜性。Cargo 團隊希望避免使用只有專家才能理解的語法，而像這樣的新增功能讓我們在這條路上走得更遠。
* Cargo 長期以來都將可選依賴視為與特性共享同一命名空間。資深 Rust 開發者可能需要一些時間來掌握新語法，並改變對 Cargo 過去工作方式的認知。
* 早於 1.51 版本的 Cargo 在嘗試使用採用新語法的依賴時可能產生令人困惑的錯誤。
* 由於 `dep:` 語法不再明確啟用同名的特性，可能會出現某些情境，使得撰寫 `cfg` 運算式來精確定位開發者想要設定條件的內容變得困難。
  例如：

  ```toml
  [features]
  foo = ["dep:a", "dep:b"]
  bar = ["dep:b"]
  ```

  在這裡，開發者可能想撰寫以 `b` 依賴是否存在為條件的程式碼。
  使用這個新系統，他們可能需要撰寫 `cfg(any(feature="foo", feature="bar"))` 而不是之前較簡單的 `cfg(feature="b")` 語法。
  預計未來 [`cfg(accessible(::b))`](https://github.com/rust-lang/rust/issues/64797) 等語法將有助於簡化這種情況。
  另一個替代方案是重新安排特性，例如在上面的例子中讓 `foo` 依賴於 `bar`，然後使用 `cfg(feature="bar")` 來檢查 `b` 是否存在。
* 新的特性解析器可能無法完美模擬舊解析器的行為。
  已經進行了大量測試以確保其工作方式相同，但仍有一些不常見的配置未被涵蓋。
  這可能會引入解析器行為的非預期變更或其他錯誤，風險相當程度地存在。

## 理由與替代方案

* Cargo 團隊考慮了這裡所表達語法的許多不同變體。
  我們認為這在表達能力和簡潔性之間達到了理想的平衡，但它肯定不會是每個人的完美選擇。
* Cargo 可以不引入 `dep:` 語法，而是繼續保持依賴和特性在同一命名空間，並改為引入其他機制，例如「私有」特性來隱藏可選依賴。
  然而，有幾位人士認為將它們分割到不同命名空間具有概念上的優勢，這也為防止暴露可選依賴以及使用更自然的特性名稱提供了一條途徑。
* 可以新增一個新的發布 API（端點 `api/v2/crates/new`），以確保 Cargo 不是在與不理解新語法的套件倉庫通訊。
  這在 [PR #9111](https://github.com/rust-lang/cargo/pull/9111) 中曾被嘗試，但被認為沒有必要。
  [crates.io] 是唯一能支援舊版 Cargo 的套件倉庫。
  不支援新語法的其他套件倉庫可能會拒絕使用新語法發布（如果它們進行驗證），或者可能會接受（如果它們不進行驗證），在這種情況下應該可以正常運作。
  `"v"` 欄位的新增只對 1.51 版本到本功能穩定化之間的 Cargo 版本是必要的，而其他套件倉庫的大多數使用情境通常預期對所使用的 Cargo 版本有更嚴格的控制。

## 先前技術

[RFC 2957](https://rust-lang.github.io/rfcs/2957-cargo-features2.html#prior-art) 包含了對其他工具中與 Cargo 特性系統類似的系統的調查。
有些工具將「特性」和「依賴」的等效概念放在一起處理，有些則分開處理。

### 先前議題

以下是 Cargo 議題追蹤器中涵蓋最初需求和提案的議題，這些議題促成了此設計：

* [#8832](https://github.com/rust-lang/cargo/issues/8832) 弱依賴特性的追蹤議題
    * [#3494](https://github.com/rust-lang/cargo/issues/3494) 最初提議弱依賴特性的議題
* [#5565](https://github.com/rust-lang/cargo/issues/5565) 命名空間特性的追蹤議題
    * [#1286](https://github.com/rust-lang/cargo/issues/1286) 最初提議命名空間特性的議題

## 未解決的問題
[unresolved-questions]: #unresolved-questions

目前無。

## 未來可能性
[future-possibilities]: #future-possibilities

* `package-name/feature-name` 語法未來可能會被棄用。新語法更具彈性，透過鼓勵僅使用新語法，可以幫助簡化學習材料，並確保開發者不會在使用舊語法時犯錯。
