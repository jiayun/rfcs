> 本文為 [RFC 0404](https://rust-lang.github.io/rfcs/0404-change-prefer-dynamic.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-01
- RFC PR: [#404](https://github.com/rust-lang/rfcs/pull/404)
- Rust Issue: [#18499](https://github.com/rust-lang/rust/issues/18499)

## 摘要

當編譯器產生動態函式庫時，修改預設行為，改為優先將所有相依項目靜態連結，而非最大化動態函式庫的數量。此行為可透過現有的 `-C prefer-dynamic` 旗標來停用。

## 動機

很久以前，rustc 只能產生動態函式庫，因此所有 Rust 函式庫都以動態形式發布和使用。隨著時間推移，編譯器學會了建立靜態函式庫（稱為 rlib）。有了這項能力，編譯器必須具備根據可用格式，選擇以靜態或動態方式連結函式庫的能力。

今日的啟發式演算法已[記載於編譯器中][linkage]，其基本概念是：一旦「靜態連結所有相依項目」失敗，編譯器就會最大化動態相依項目的數量。目前也沒有辦法在原始碼中精確指示編譯器應以何種形式連結中間函式庫。連結方式可以透過傳遞 `--extern` 旗標來「控制」，每個相依項目只傳遞一個，並指定所需的格式。

[linkage]: https://github.com/rust-lang/rust/blob/master/src/librustc/middle/dependency_format.rs

雖然這些啟發式規則能正常運作，但它們無法表達一個重要的使用情境：將動態函式庫作為最終產品（而非中間 Rust 函式庫）建置，同時將所有相依項目靜態連結至最終的動態函式庫。這個使用情境在實際場景中已出現多次，目前的替代方案是產生一個 `staticlib`，再直接呼叫連結器將其轉換為 `dylib`（這依賴於 rustc 預設產生 PIC 物件）。

此 RFC 的目的是在大致保留編譯器現有能力的同時，解決這個使用情境。

## 詳細設計

簡言之，編譯器將修改產生動態函式庫時的啟發式規則。在此情況下，它將嘗試靜態連結所有相依項目；若失敗，則繼續最大化動態連結的函式庫數量。

編譯器也將重新定義 `-C prefer-dynamic` 旗標，以表示不希望採用上述行為，而是應該最大化動態相依項目，不管其他條件為何。

就程式碼而言，以下修補程式將套用至編譯器：

```patch
diff --git a/src/librustc/middle/dependency_format.rs b/src/librustc/middle/dependency_format.rs
index 8e2d4d0..dc248eb 100644
--- a/src/librustc/middle/dependency_format.rs
+++ b/src/librustc/middle/dependency_format.rs
@@ -123,6 +123,16 @@ fn calculate_type(sess: &session::Session,
             return Vec::new();
         }

+        // Generating a dylib without `-C prefer-dynamic` means that we're going
+        // to try to eagerly statically link all dependencies. This is normally
+        // done for end-product dylibs, not intermediate products.
+        config::CrateTypeDylib if !sess.opts.cg.prefer_dynamic => {
+            match attempt_static(sess) {
+                Some(v) => return v,
+                None => {}
+            }
+        }
+
         // Everything else falls through below
         config::CrateTypeExecutable | config::CrateTypeDylib => {},
     }
```

## 缺點

目前沒有缺點，但下一節的替代方案列出了幾種可能達成相同目標的其他方法。

## 替代方案

### 禁止中間動態函式庫

解決此問題的一種可能方案是完全禁止將動態函式庫作為 Rust 函式庫的中間格式。這將解決上述問題，因為編譯器永遠不需要做出選擇。此方案還能將發布大小大約減半，因為只需發布 rlib，而不需要發布 dylib。

支持此方案的另一個論點是，今日的編譯器中，Rust 動態函式庫（供 Rust 使用）的情況也有所欠缺。函式庫的 ABI 經常因不相關的變更而改變，因此期望在不重新編譯下游消費者的情況下，就地更新動態 Rust 函式庫是不切實際的。透過禁止動態函式庫作為 Rust 的中間格式，可以清楚表明 Rust 函式庫不能依賴另一個動態 Rust 函式庫。這將把目前「靜態連結所有 Rust 程式碼」的慣例編入編譯器本身。

此方案的主要缺點是，這樣就無法用 Rust 為 Rust 撰寫外掛程式。例如，編譯器外掛程式將無法運作，因為標準函式庫會被靜態連結至 `rustc` 執行檔以及正在載入的外掛程式中。

在一般情況下，同一行程中函式庫的重複通常不會產生不良副作用，但某些較特殊的功能往往會與重複情況產生不良互動，例如：

* 具有重要位址的全域變數（`static`）。這些全域變數都會被複製，並且根據你所操作的函式庫不同而具有不同的位址。
* TLS/TLD。任何「執行緒本地」或「任務本地」的概念都會在行程中的每個函式庫中被複製。

標準函式庫中目前的執行時期設計，導致靜態連結標準函式庫的動態載入外掛程式在執行任何與執行時期相關的操作後很快就會失敗。然而需要注意的是，標準函式庫的執行時期可能很快就會被逐步淘汰，但此 RFC 認為上述缺點是不採取此做法的理由。

### 允許細粒度的連結控制

另一種可能的替代方案是允許在編譯器中進行細粒度控制，以明確指定每個函式庫的連結方式（相對於全面性的優先動態或不優先動態）。

近期在 Cargo 中處理原生函式庫的嘗試得出結論：將連結方式硬編碼至原始碼中往往是一個隱患，並且在後期會造成問題。函式庫連結方式的最終決定通常不由作者決定，而是由函式庫本身的開發者或建置者決定。

這導致了一個結論：這種形式的連結控制應該透過命令列來控制，而這在今日基本上已經可以實現（透過 `--extern`）。Cargo 本質上已經這樣做了，但標準函式庫是以 dylib/rlib 格式發布的，導致了動機一節中列出的痛點。

因此，此 RFC 不建議深入追求此替代方案，而是認為上述對編譯器啟發式規則的修改，目前已經足夠滿足需求。

## 未解決的問題

目前沒有！
