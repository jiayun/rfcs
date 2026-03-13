> 本文為 [RFC 1665](https://rust-lang.github.io/rfcs/1665-windows-subsystem.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: Windows Subsystem
- Start Date: 2016-07-03
- RFC PR: [rust-lang/rfcs#1665](https://github.com/rust-lang/rfcs/pull/1665)
- Rust Issue: [rust-lang/rust#37499](https://github.com/rust-lang/rust/issues/37499)

## 摘要
[summary]: #summary

為 Windows 編譯的 Rust 程式在啟動時，總是會建立一個主控台視窗。這個行為是透過傳遞給連結器的 `SUBSYSTEM` 參數來控制的，因此*可以*透過特定的編譯器旗標來覆寫。然而，這樣做會繞過 `libstd` 中 Rust 專屬的初始化程式碼，因為在使用 MSVC 工具鏈時，進入點必須命名為 `WinMain`。

本 RFC 提議明確支援此情境，使 `libstd` 能夠繼續正確地完成初始化。

## 動機
[motivation]: #motivation

`WINDOWS` 子系統在 Windows 上被廣泛使用：桌面應用程式通常不希望在啟動時彈出主控台視窗。

目前，從 Rust 使用 `WINDOWS` 子系統沒有相關文件，而且在以 MSVC 工具鏈為目標時，這個過程並不簡單。目前有幾種方法，各有其缺點：

### 定義 WinMain 符號

必須宣告一個具有特定引數和回傳型別的新符號 `pub extern "system" WinMain(...)`，它將成為程式的新進入點。

這樣做是不安全的，並且會跳過 `libstd` 中的初始化程式碼。

GNU 工具鏈會接受任一進入點。

### 透過連結器選項覆寫進入點

此方法與本 RFC 中將描述的方法相同。然而，這會導致建置腳本也被編譯為 `WINDOWS` 子系統，在編譯過程中可能會彈出額外的主控台視窗，使系統在建置進行時無法正常使用。

## 詳細設計
[design]: #detailed-design

當可執行檔在編譯 Windows 目標平台時被連結，它會針對特定的*子系統*進行連結。子系統決定作業系統如何執行該可執行檔，並影響程式的執行環境。

實際上，最常用的只有兩個子系統：`CONSOLE` 和 `WINDOWS`，從使用者的角度來看，它們決定程式啟動時是否會自動建立主控台。

### 新的 crate 屬性

本 RFC 提議兩項變更來解決這個問題。第一項是新增一個頂層的 crate 屬性，用於指定要使用的子系統：

`#![windows_subsystem = "windows"]`

初始時，可能的值集合為 `{windows, console}`，但未來可依需求擴充。

在非可執行 crate 中使用此屬性將會產生編譯器警告。若編譯目標為非 Windows 平台，該屬性將被靜默忽略。

### 額外的連結器引數

對於 GNU 工具鏈，上述措施已足夠。然而，對於 MSVC 工具鏈，連結器會期望一個 `WinMain` 符號，但這個符號並不存在。

使用 `WINDOWS` 子系統時，預期不同進入點的方式有一定的複雜性。首先，C 執行時期函式庫匯出了兩個設計為進入點的符號：
```
mainCRTStartup
WinMainCRTStartup
```

`LINK.exe` 會使用子系統來決定在未被覆寫的情況下，要使用哪個符號作為預設進入點。

每個符號都會執行一些未指定的 CRT 初始化，然後再呼叫程式中定義的符號（分別為 `main` 或 `WinMain`）。

解決方案的第二部分是在以 MSVC 工具鏈為目標時，傳遞一個額外的連結器選項：
`/ENTRY:mainCRTStartup`

這會將進入點覆寫為永遠使用 `mainCRTStartup`。對於主控台子系統的程式，這不會產生任何影響，因為它本來就是預設值；但對於 `WINDOWS` 子系統的程式，這將消除需要定義 `WinMain` 符號的必要性。

無論 `windows_subsystem` crate 屬性是否存在，這個命令列選項都會始終傳遞給連結器，除非使用者在連結器引數中指定了自己的進入點。這將需要 `rustc` 對連結器選項進行一些基本解析。

## 缺點
[drawbacks]: #drawbacks

- 新增一個平台特定的 crate 屬性。
- 手動呼叫 Rust 初始化程式碼的困難是一個潛在的更普遍問題，而這僅解決了一個特定（雖然常見）的情境。
- 子系統必須在嚴格要求之前更早指定：在編譯 C/C++ 程式碼時，實際上只有連結器（而非編譯器）需要知道子系統。
- 假設兩個 CRT 進入點所執行的初始化是相同的。目前看來確實如此，而且不太可能改變，因為這項技術似乎被廣泛使用。

## 替代方案
[alternatives]: #alternatives

- 根據新的命令列選項，讓 `rustc` 只輸出 `WinMain` 或 `main` 其中之一。

  此命令列選項僅在編譯可執行檔時適用，且僅限於 Windows 平台。其他受支援的平台沒有需要針對設計為搭配圖形化使用者介面執行的程式使用不同進入點或額外連結器引數的情況。

  `rustc` 會對此命令列選項作出回應，將進入點的匯出名稱更改為 `WinMain`，並向連結器傳遞額外引數以配置正確的子系統。若兩者不匹配，將會產生連結器錯誤。

  `Cargo.toml` 也需要新增一個類似的選項，以盡可能簡化使用流程。

  確切的命令列介面還有一些細節可以討論，以下是一個可能的選項。

  Rustc 用法：
  `rustc foo.rs --crate-subsystem windows`

  Cargo.toml
  ```toml
  [package]
  # ...

  [[bin]]
  name = "foo"
  path = "src/foo.rs"
  subsystem = "windows"
  ```

  `crate-subsystem` 命令列選項在所有平台上都會存在，但在為非 Windows 目標編譯時會被忽略，以支援交叉編譯。若未編譯二進位 crate，無論目標平台為何，指定此選項都是錯誤的。

## 未解決的問題
[unresolved]: #unresolved-questions

無
