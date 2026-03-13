> 本文為 [RFC 1869](https://rust-lang.github.io/rfcs/1869-eprintln.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: eprintln
- Start Date: 2017-01-23
- RFC PR: [rust-lang/rfcs#1869](https://github.com/rust-lang/rfcs/pull/1869)
- Rust Issue: [rust-lang/rust#40528](https://github.com/rust-lang/rust/issues/40528)

## 摘要
[summary]: #summary

本 RFC 提議將兩個巨集加入全域 prelude：`eprint!` 與 `eprintln!`。它們與 `print!` 和 `println!` 的功能完全相同，差別僅在於輸出目標是標準錯誤（standard error）而非標準輸出（standard output）。

目前已有一份[實作][implementation]存在。

## 動機
[motivation]: #motivation

本提案將改善 Rust 語言在開發命令列工具及「後端」/「運算核心」程式時的人體工學。此類程式需要區分兩種輸出：_主要輸出_（會被傳遞給運算「管線」的下一個元件）以及_狀態報告_（應直接呈現給使用者）。慣例上，主要輸出應寫入標準輸出，狀態報告則應寫入標準錯誤。

目前，利用 `print(ln)!` 巨集將文字寫入標準輸出非常容易，但將文字寫入標準錯誤則需要多得多的工夫，比較以下兩者：

    println!("out of cheese error: {}", 42);
    writeln!(stderr(), "out of cheese error: {}", 42).unwrap();

後者還可能需要在檔案頂端加入 `use std::io::stderr` 和/或 `use std::io::Write;`。

由於寫入 stderr 需要更多工夫，也需要引入更多概念，語言的所有教學文件都以 `println!` 來輸出錯誤訊息，這養成了不好的習慣。

## 詳細設計
[design]: #detailed-design

兩個巨集將被加入全域 prelude。`eprint!` 與 `print!` 完全相同，`eprintln!` 與 `println!` 完全相同，差別僅在於兩者都將輸出寫入標準錯誤而非標準輸出。「標準錯誤」的定義為「與 `panic!` 寫入訊息相同的地方」。特別是，使用 `set_panic` 改變 panic 訊息的輸出目標，也會同時影響 `eprint!` 和 `eprintln!`。

先前的討論已就這兩個巨集都有其用途達成共識，但尚未對名稱取得一致意見。此時需要一個執行層面的決策。作者認為 `eprint!` 與 `eprintln!` 是最有說服力的選擇，理由如下：(a) 長度幾乎與 `print!` 和 `println!` 相同，(b) 仍與它們有明顯的視覺差異，(c) 這是數位自行為內部使用而實作這些巨集的第三方 crate 作者所選用的名稱。

## 教學方式
[how-we-teach-this]: #how-we-teach-this

我們需要在參考手冊中，尤其是教學文件中，新增說明「主要輸出」與「狀態報告」差異的內容，讓程式設計師了解何時應使用 `println!`、何時應使用 `eprintln!`。應逐一檢視所有現有範例與教學文件，找出以 `println!` 輸出狀態報告的情況，並將這些案例改為使用 `eprintln!`；`print!` 的情況亦同。

## 缺點
[drawbacks]: #drawbacks

將巨集加入 prelude 的一般缺點同樣適用。在這個情況下，我認為最值得關注的問題是選擇不太可能與現有函式庫 crate 的_匯出_巨集發生衝突的名稱。（相反地，具有相同名稱與語義的_內部_巨集，恰恰說明所選名稱是適當的。）

`eprintln!` 和 `eprint!` 這兩個名稱相當簡短，與 `println!` 和 `print!` 僅差一個字母，乍看之下開頭的 `e` 代表什麼並不顯而易見。（「太晦澀難懂」是不喜歡 `eprintln!` 的人最常提出的抱怨。）然而，一旦了解其含義後，這個名稱相當容易記憶，而且任何已熟悉 stdout 與 stderr 的人都很可能猜出其含義。

教學負擔有所增加——但這是看待問題的錯誤方式。The Book 與參考手冊_本來就應該_一直教導「主要輸出」與「狀態報告」之間的差異。這是程式設計師為了撰寫能融入更大生態系的程式所必須了解的知識。任何可能是新進程式設計師首次接觸「標準輸出」概念的文件，都有責任解釋「標準錯誤」的存在，以及各自的使用時機。

## 替代方案
[alternatives]: #alternatives

引入行為不完全對應現有 print-to-stdout 巨集的 print-to-stderr 巨集是不適當的；此可能性不再進一步討論。

我們可以只提供 `eprintln!`，省略無換行符號的變體。大多數_錯誤_訊息應為一行或多行完整的文字，因此 `eprint!` 的必要性並不明顯。然而，標準錯誤也是傳送_進度_訊息的適當場所，而在進度訊息中輸出不完整的行是很常見的需求，這是表達「耗時運算正在執行中」的自然方式。[例如][progress-ex]：

```
Particle        0 of      200: (0.512422, 0.523495, 0.481173)  ( 1184 ms)
Particle        1 of      200: (0.521386, 0.543189, 0.473058)  ( 1202 ms)
Particle        2 of      200: (0.498974, 0.538118, 0.488474)  ( 1146 ms)
Particle        3 of      200: (0.546846, 0.565138, 0.500004)  ( 1171 ms)
Particle        4 of      200: _
```

我們可以選擇不同的名稱。在 [pre-RFC][] 和 [RFC][] 討論中曾提出相當多其他可能性，大致可分為三大類：

 * `error(ln)!` 和 `err(ln)!` 因與第三方 crate 發生衝突的可能性太高而被排除。`error!` 特別是已被 [`log` crate][log-crate] 使用。

 * `println_err!`、`printlnerr!`、`errprintln!` 及此主題的其他幾個變體雖然較不簡短，但打字也較多。作者個人認為，在此情境下盡量減少額外的打字量是一件好事。人們確實能接受 C 語言中的 `fprintf(stderr, ...)`，但另一方面，有大量粗製濫造的 C 程式碼將錯誤訊息送往 stdout。我希望盡量降低在已知其含義後_使用_ `eprintln!` 的阻力。

   此外，非常希望將區別標籤放在巨集名稱的_開頭_，因為這樣在略讀程式碼時差異更加突出。

 * `aprintln!`、`dprintln!`、`uprintln!`、`println2!` 等名稱並不比 `eprintln!` 更直觀，而標準 I/O 串流 2 的官方名稱是「標準_錯誤_」，儘管它不僅限於錯誤用途，因此 `e` 是最佳選擇。

最後，我們可以思考某種改善 `writeln!` 人體工學的方法，從而完全不需要新的巨集。然而，這個方向有四個根本問題：

1. `writeln!(stderr(), ...)` 的打字量永遠會比 `eprintln!(...)` 多。（同樣地，人們確實能接受 C 語言的 `fprintf(stderr, ...)`，但同樣地，減少使用阻力是非常值得追求的。）

1. 類似地，使用 `writeln!` 需要 `use std::io::Write`，而 C 語言中只需 `#include <stdio.h>` 即可同時使用 `printf` 和 `fprintf`。不過我不確定在複雜程式中，這是否常常是 `writeln!` 的_唯一_使用情況。

1. `writeln!` 回傳一個 `Result`，必須被消費；這對 `writeln!` 的預期核心用途是適當的，但在每次用於輸出診斷訊息時都必須在結尾加上 `.unwrap()`（如果輸出診斷訊息失敗，幾乎永遠沒有比直接崩潰更合理的處理方式）。

1. `writeln!(stderr(), ...)` 不受 `set_panic()` 影響（正如 `writeln!(stdout(), ...)` 不受 `set_print()` 影響）。這可以說是一個錯誤（bug），但另一方面，也可以說這正是正確的行為。

## 未解決的問題
[unresolved]: #unresolved-questions

請參閱上述討論。

[pre-RFC]: https://internals.rust-lang.org/t/extremely-pre-rfc-eprintln/4635/10
[RFC]: https://github.com/rust-lang/rfcs/pull/1869
[progress-ex]: https://github.com/rust-lang/rfcs/pull/1869#issuecomment-274609380
[log-crate]: https://crates.io/crates/log
[implementation]: https://github.com/rust-lang/rust/pull/39229/files
