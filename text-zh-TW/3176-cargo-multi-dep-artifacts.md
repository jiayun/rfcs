> 本文為 [RFC 3176](https://rust-lang.github.io/rfcs/3176-cargo-multi-dep-artifacts.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: (`multidep`)
- Start Date: 2021-09-14
- RFC PR: [rust-lang/rfcs#3176](https://github.com/rust-lang/rfcs/pull/3176)
- Tracking Issue: [rust-lang/cargo#10030](https://github.com/rust-lang/cargo/issues/10030)

## 摘要
[summary]: #summary

允許 Cargo 套件以不同的依賴名稱多次依賴同一個 crate，以支援針對多個目標平台的製品依賴（artifact dependencies）。

## 動機
[motivation]: #motivation

[RFC 3028](https://github.com/rust-lang/rfcs/blob/HEAD/text/3028-cargo-binary-dependencies.md)
定義了「製品依賴」（artifact dependencies），允許 crate 依賴由另一個 crate 提供、針對特定目標平台編譯的二進位檔案。

某些 crate 需要依賴多個目標平台的二進位檔案；例如，一個支援執行多種目標平台的虛擬機器，可能需要每個目標平台的韌體。有時這些二進位檔案可能來自不同的 crate，但有時這些二進位檔案可能來自同一個 crate，只是針對不同目標平台編譯。

本 RFC 透過允許對同一 crate 的同一版本建立多個依賴（只要每個依賴都重新命名為不同的名稱）來支援這種使用情境。這使得可以針對不同目標平台，對同一個 crate 建立多個製品依賴。

請注意，本 RFC 仍然不允許依賴同一 crate 的不同語義版本相容版本，只允許對同一 crate 完全相同版本的多個依賴。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

通常，您只能對給定 crate 的同一版本建立一個依賴。您可以依賴同一 crate 的不同不相容版本（例如，版本 `0.1.7` 和 `1.2.4`），但如果您指定對同一版本的 crate 建立兩個或更多依賴，Cargo 將把這視為錯誤。

然而，Cargo 允許[重新命名依賴](https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html#renaming-dependencies-in-cargotoml)，以不同於發佈時的名稱來參照 crate。如果您使用此功能，則可以對同一 crate 的同一版本建立多個依賴，只要這些依賴具有不同的名稱即可。例如：

```toml
[dependencies]
example1 = { package = "example", version = "1.2.3" }
example2 = { package = "example", version = "1.2.3" }
```

如果您需要在程式碼的不同部分以兩個不同的名稱參照同一個 crate，這會很有用。

此功能在為不同目標平台指定製品依賴時特別有價值。您可以對同一個 crate 針對不同目標平台指定多個製品依賴，只要這些依賴具有不同的名稱即可：

```toml
[dependencies]
example_arm = { package = "example", version = "1.2.3", artifact = "bin", target = "aarch64-unknown-none" }
example_riscv = { package = "example", version = "1.2.3", artifact = "bin", target = "riscv64imac-unknown-none-elf" }
example_x86 = { package = "example", version = "1.2.3", artifact = "bin", target = "x86_64-unknown-none" }
```

Cargo 將使每個製品的二進位檔案以指定的名稱提供。例如，在此範例中，針對 `riscv64imac_unknown_none_elf` 建置的 `example` 的二進位檔案將出現在環境變數 `CARGO_BIN_DIR_EXAMPLE_RISCV` 所指定的目錄中，而針對 `aarch64-unknown-none` 建置的 `example` 的二進位檔案將出現在 `CARGO_BIN_DIR_EXAMPLE_ARM` 所指定的目錄中。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

Cargo 允許對同一個 crate 指定多個依賴，只要所有此類依賴都解析為相同的版本，並且指定了不同的依賴名稱。Cargo 將以每個指定的名稱提供該依賴。

對同一 crate 的多個製品依賴可以具有不同的 `target` 欄位。在這種情況下，cargo 將針對每個指定的 `target` 建置依賴，並透過對應的依賴名稱提供每個建置結果。

Cargo 為每個製品依賴提供標準的環境變數集合：`CARGO_<ARTIFACT-TYPE>_DIR_<DEP>` 用於包含製品的目錄（例如 `CARGO_BIN_DIR_EXAMPLE`），`CARGO_<ARTIFACT-TYPE>_FILE_<DEP>_<NAME>` 用於按名稱存取每個製品（例如 `CARGO_BIN_FILE_EXAMPLE_mybin`）。請注意，您給依賴的名稱決定了 `<DEP>`，但不影響該依賴中每個製品的 `<NAME>`。

Cargo 將統一所有種類依賴的版本，包括多個製品依賴，就像它對整個依賴樹中同一 crate 的多個依賴所做的那樣。依賴樹中只能包含給定 crate 的一個語義版本相容版本，但可以包含給定 crate 的多個語義版本不相容版本。依賴版本不需要文字上完全相同，只要它們解析為相同的版本即可。

Cargo 不會統一不同目標平台依賴的特性（features）。一個依賴樹可以同時擁有普通依賴以及對同一 crate 的多個製品依賴，且普通依賴和針對不同目標平台的製品依賴可以啟用不同的特性。

為多個目標平台建置製品依賴可能需要建置其他依賴的多個副本，這些副本同樣必須在依賴樹中統一。

對同一 crate 的多個依賴可以為 `artifact` 指定不同的值（例如，建置函式庫和/或多個特定二進位檔案），也可以為 `target` 指定不同的值。Cargo 將合併給定 `target` 的所有條目，並為該目標建置所有指定的製品。為某個目標請求特定製品不會影響為另一個目標建置的製品。

[Profile 覆寫](https://doc.rust-lang.org/cargo/reference/profiles.html#overrides)是以原始 crate 名稱（而非依賴名稱）來指定的；因此，Cargo 目前不支援對不同的製品依賴分別覆寫 profile 設定。

在此功能穩定化之前，需要向 `cargo` 指定僅限 nightly 的選項 `-Z multidep`。如果 `cargo` 遇到對同一 crate 的多個依賴且未指定此選項，它將繼續回報錯誤。

## 缺點
[drawbacks]: #drawbacks

此功能將要求 Cargo 處理單一 crate 依賴中同一 crate 的多個副本。雖然 Cargo 已支援處理完整依賴樹中同一 crate 的多個副本，但 Cargo 目前會拒絕單一 crate 依賴中存在同一 crate 的多個副本，改變這一點可能需要重新處理 Cargo 程式碼庫某些部分所做的假設。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

Cargo 已允許依賴樹中包含對同一 crate 的多個依賴（無論是作為製品依賴還是其他形式），方法是引入一個中間 crate。此功能在單一 crate 的依賴中提供了這種能力，這樣應該可以避免為每個目標平台乘數式地引入（以及可能發佈）瑣碎的中間 crate。

本 RFC 透過要求每個目標平台使用不同的依賴名稱，來處理為多個目標平台建置製品依賴的情況。作為替代方案，我們可以允許在 `target` 欄位中指定目標平台列表。這將提供更簡短的語法，但它需要 Cargo 將目標平台名稱納入為製品依賴提供的環境變數中。這樣做會使製品依賴變得相當複雜，也會使 Cargo 的內部實作複雜化。在不同名稱下分離這些依賴使其更易於管理和參照，無論是在 Cargo 內部還是在指定依賴的 crate 程式碼中。

雖然本 RFC 以製品依賴為主要使用情境，但它也允許以不同名稱對同一 crate 指定多個非製品依賴。這似乎是一個無害的擴展，等同於 `use name1 as name2;` 之類的操作。然而，如果這增加了任何實質性的複雜度，我們可以輕鬆地將此功能僅限於製品依賴，而不會對主要使用情境造成任何損害。

## 未來可能性
[future-possibilities]: #future-possibilities

本 RFC 未提供為對同一 crate 的不同依賴指定不同 profile 覆寫的方式。此機制未來的擴展可以將依賴名稱或目標平台納入考量，並允許為每個依賴指定不同的 profile 覆寫。

在為目標平台建置製品依賴時，依賴方 crate 可能希望指定更多關於 crate 建置方式的細節，包括目標平台特定的選項（例如目標特性或目標平台特定的二進位佈局選項）。Cargo 目前透過 `.cargo/config.toml` 提供此類選項，但不透過 `Cargo.toml`。如果我們提供透過 `Cargo.toml` 指定此類選項的方式，我們需要允許不僅按依賴名稱，也按目標平台來指定這些選項。
