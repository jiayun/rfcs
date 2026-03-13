> 本文為 [RFC 3027](https://rust-lang.github.io/rfcs/3027-infallible-promotion.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: infallible_lifetime_extension
- Start Date: 2020-11-08
- RFC PR: [rust-lang/rfcs#3027](https://github.com/rust-lang/rfcs/pull/3027)
- Rust Issue: [rust-lang/rust#80619](https://github.com/rust-lang/rust/issues/80619)

## 摘要
[summary]: #summary

將（隱式）[提升（promotion）][rfc1414]（例如右值的生命週期延伸）限制為不可失敗的運算。

[rfc1414]: https://github.com/rust-lang/rfcs/blob/master/text/1414-rvalue_static_promotion.md

## 動機
[motivation]: #motivation

### 提升與生命週期延伸的背景

右值提升（rvalue promotion，其原始稱呼）描述的是將一個可在編譯期計算的右值「提升」為常數，使得指向該右值的參考可以擁有 `'static` 生命週期的過程。此機制由 [RFC 1414][rfc1414] 引入。多年來，究竟哪些情境下會進行提升的範圍以臨時方式不斷擴展，而提升的底層機制（將較大程式碼主體的一部分抽取為獨立常數）現在也被用於使參考具有 `'static` 生命週期以外的目的。為此，const-eval 工作組[就以下術語達成共識][promotion-status]：
* 使參考具有 `'static` 生命週期稱為「生命週期延伸（lifetime extension）」。
* 將部分程式碼抽取為常數的底層機制稱為「提升（promotion）」。

提升目前用於四種編譯器功能：
* 生命週期延伸
* 非 `Copy` 的陣列重複運算式
* 某些引數必須在編譯期已知的函式（`#[rustc_args_required_const]`）
* `asm!` 的 `const` 運算元

這些提升的使用場景分為兩類：
* *顯式*提升是指不提升根本不可行的情況：`#[rustc_args_required_const]` 和 `asm!` *要求*此運算式的值在編譯期已知。
* *隱式*提升是指可能不必要的提升：一個參考可能實際上不需要 `'static` 生命週期，而陣列重複運算式可能是 `Copy`（或重複次數不大於 1）。

更多詳情，請參閱 [const-eval 工作組的說明][promotion-status]。

### 隱式提升的問題

顯式提升基本上沒有問題。本 RFC 關注的是隱式提升。隱式提升的問題最好透過以下範例說明：

```rust
fn make_something() {
  if false { &(1/0) }
}
```

如果編譯器決定在此進行隱式提升，程式碼會被轉換為類似以下的形式：

```rust
fn make_something() {
  if false {
    const VAL: &i32 = &(1/0);
    VAL
  }
}
```

然而，這段程式碼將無法編譯！在為函式進行程式碼生成時，其所有常數都必須被求值，包括死碼中的常數，因為一般而言我們無法得知正在編譯的是死碼。（事實上，甚至有程式碼[依賴失敗的常數來中止編譯](https://github.com/rust-lang/rust/issues/67191)。）在對 `VAL` 求值時，因除以零而觸發 panic，因此任何需要知道 `VAL` 值的程式碼都會卡住，因為根本不存在這樣的值。

這是個問題，因為原始程式碼（提升前）完全正常：除法從未實際發生。只是因為編譯器決定將除法抽取為一個獨立求值的常數，才使其成為問題。請注意，這個問題只存在於隱式提升，因為對於顯式提升，該值*必須*在編譯期已知——所以如果無法確定值則中止編譯是正確的行為。

為解決此問題，編譯器中處理常數的每個部分都需要能夠處理常數*沒有定義值*的情況，並以某種正確的方式繼續執行。這很難做對，多年來已導致許多問題：
* 至少出現過一個[健全性問題](https://github.com/rust-lang/rust/issues/50814)。
* 仍有未解決的[診斷問題](https://github.com/rust-lang/rust/issues/61821)。
* 提升在常數值驗證中需要特殊的[例外處理](https://github.com/rust-lang/rust/issues/67534)。
* 所有處理常數的程式碼都必須承擔[支援提升的額外複雜度](https://github.com/rust-lang/rust/issues/75461)。

本 RFC 提議透過將隱式提升限制為那些求值不會失敗的運算式來一次解決所有這些問題。這是一系列持續相當長時間的變更中的最後一步，從引入 `#[rustc_promotable]` 屬性[開始](https://github.com/rust-lang/rust/pull/53851)，以控制哪些函式呼叫可以進行隱式提升（原始 RFC 表示所有對 `const fn` 的呼叫都應被提升，但隨著使用者定義的 `const fn` 越來越接近穩定，由於求值 `const fn` 可能失敗的各種方式，這個想法看起來越來越不理想）。加上[對普通常數求值的一些計劃中變更](https://github.com/rust-lang/rust/issues/71800)，這意味著所有 CTFE 失敗都可以成為硬性錯誤，大幅簡化觸發常數求值並處理結果值或錯誤的編譯器部分。

更多詳情，請參閱[此 RFC 之前的 MCP](https://github.com/rust-lang/lang-team/issues/58)。

[promotion-status]: https://github.com/rust-lang/const-eval/blob/33053bb2c9a0c6a17acd3116dd47bbb360e060db/promotion.md

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

（基於 [RFC 1414][rfc1414]）

在函式主體的區塊內：

- 如果對一個 constexpr 右值取了共享參考（`&<constexpr>`），
- 且該 constexpr 不包含 `UnsafeCell { ... }` 建構式，
- 且該 constexpr 僅由在編譯期求值時肯定會成功的運算組成，
- 且結果值不需要 drop，
- 則不將該值轉換到堆疊插槽，而是將其轉換到靜態記憶體位置，並給予結果參考 `'static` 生命週期。

在撰寫本 RFC 時，肯定會成功的運算包括：
- 任何類型的字面值
- 建構式（結構體/列舉/聯合/元組）
- 結構體/元組欄位存取
- 不涉及除法的算術和邏輯運算子：`+`/`-`/`*`、所有位元運算和位移運算子、所有一元運算子

請注意，算術溢位不是問題：除錯模式下的加法被編譯為永不失敗的 `CheckedAdd` MIR 運算，回傳一個 `(<int>, bool)`，後接對該 `bool` 的檢查以可能觸發 panic。我們只提升 `CheckedAdd`，因此即使運算溢位，提升的求值也永遠不會失敗。例如，`&(1 + u32::MAX)` 會轉換為類似以下的形式：
```rust
const C: (u32, bool) = CheckedAdd(1, u32::MAX); // evaluates to (0, true).
assert!(C.1 == false);
&C.0
```
更多詳情請參閱[此先前 RFC](https://github.com/rust-lang/rfcs/blob/master/text/1211-mir.md#overflow-checking)。

然而，也請注意，運算子不可失敗比看起來更微妙。特別是，它要求所有整數型別的常數（甚至所有常數中整數型別的欄位）都是正確的整數，而非強制轉型為整數的指標。以下程式碼展示了一個有問題的範例：
```rust
const FOO: usize = &42 as *const i32 as usize;
let x: &usize = &(FOO * 3);
```
`FOO*3` 在 CTFE 期間無法求值，因此為了確保乘法不可失敗，我們需要確保提升中使用的所有常數都是正確的整數。這目前由對每個常數最終值執行的「有效性檢查」來確保：該檢查遞迴地遍歷常數的型別，並確保資料與型別相符。

可能失敗的運算包括：
- `/`/`%`
- `panic!`（包括 `Checked*` 算術後確保沒有溢位的斷言）
- 陣列/切片索引
- 任何 unsafe 運算
- `const fn` 呼叫（因為它們可能執行上述任何操作）

值得注意的是，對參考的解參考（dereference）不在*以上兩個*清單的任一個中。這個運算原則上是不可失敗的——但由於上述關於常數有效性的考量，它只有在常數中的有效性檢查能夠遍歷參考時才是不可失敗的。目前，當碰到指向靜態的參考時，檢查就會停止，因此目前，解參考一個參考*不能*被視為提升目的的不可失敗運算。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

請參閱上文以了解（希望是）所有必要的細節。哪些運算最終可以被提升的確切規則將取決於實驗，以避免破壞太多現有程式碼，如下所述。

## 缺點
[drawbacks]: #drawbacks

最大的缺點是這會破壞一些現有的程式碼。與現狀相比，這意味著以下運算式不再被隱式提升：
* 除法、取模、陣列/切片索引
* `const`/`static` 主體中的 `const fn` 呼叫（在 `fn` 和 `const fn` 主體中，`const fn` 已不被隱式提升）

如果程式碼依賴這些運算的隱式提升，將無法編譯。應在整個過程中使用 Crater 執行，以確保損害是可接受的。語言團隊將透過 FCP 參與每個破壞性變更以做出此判斷。如果破壞了太多程式碼，削弱此提案的各種方式（以更多技術債為代價，有時跨越編譯器的多個部分）已在[下方說明][rationale-and-alternatives]。

長期計劃是讓此類程式碼改用[行內 `const` 運算式](2920-inline-const.md)。然而，行內 `const` 運算式仍在實作過程中，目前規定不支援依賴上下文中泛型參數的程式碼，這與隱式提升相比是表達能力的損失。使用關聯 `const` 可以實現更複雜的解決方案，但可能會相當繁瑣。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

理由已在動機中描述。

除非我們想無限期地繼續支援可失敗的常數求值，否則主要替代方案是設計更精確的分析來確定某個運算是否不可失敗。例如，如果除數是非零字面值，我們仍然可以對除法和取模進行隱式提升。我們也可以有 `CheckedDiv` 和 `CheckedMod` 運算，類似於 `CheckedAdd` 等運算，始終回傳正確型別的結果以及一個說明結果是否有效的 `bool`。如果索引是常數且在界限內，我們仍然可以對*陣列*索引進行提升。對於切片，我們可以有分析來預測切片的（最小）長度。請注意，提升發生在泛型程式碼中，可能依賴關聯常數，因此一般而言我們無法*求值*隱式提升候選者來檢查是否造成任何錯誤。

我們也可以決定在 `const` 和 `static` 的主體中仍然對潛在可失敗的運算進行隱式提升。（這意味著 RFC 只改變 `fn` 和 `const fn` 主體中隱式提升的行為。）這是可行的，因為該程式碼不受程式碼生成的影響，只由 CTFE 引擎解釋。引擎只會求值實際執行的程式碼部分，因此可以避免在死碼中求值被提升的部分。然而，這意味著此程式碼的所有其他消費者（例如美化列印和最佳化）必須*不*求值它們遇到的被提升部分，因為該求值可能失敗。這將在所有這些地方產生技術債，因為我們需要仔細確保不急切求值所有遇到的常數。我們還需要小心仍然求值死碼中被提升部分內的所有使用者定義常數（因為，請記住，程式碼可能依賴於如果函式中語法上使用的任何常數求值失敗則編譯將失敗）。請注意，這對於程式碼生成（即 `fn` 和 `const fn` 中的程式碼）來說*不是*一個選項：所有程式碼都需要轉換為 LLVM，即使是可能的死碼，因此我們必須求值所遇到的所有常數。

如果有一些標準函式庫的 `const fn` 求值永遠不會失敗，且它們構成了被隱式提升的函式呼叫的大部分，我們可以為它們添加 `#[rustc_promotable]` 屬性來啟用隱式提升。然而，如果有大量程式碼依賴使用者定義 `const fn` 的隱式提升，這將無濟於事。

相反地，如果這個計劃全部成功，一個走得更遠的替代提案是將隱式提升限制為模式中允許的運算式。這將避免在「模式」和「const-evaluable（可常數求值）」之間添加新的運算式類別。另一方面，這更具限制性（基本上只允許字面值和建構式），並且實際上對簡化編譯器沒有幫助。

## 先前技術
[prior-art]: #prior-art

過去已有一些變更落地，逐步引導我們朝向本 RFC 所概述的目標：
* 將 `const fn` 與 `fn` 一樣對待以確定可提升性：https://github.com/rust-lang/rust/pull/75502、https://github.com/rust-lang/rust/pull/76411
* 不提升 `union` 欄位存取：https://github.com/rust-lang/rust/pull/77526

## 未解決的問題
[unresolved-questions]: #unresolved-questions

主要的開放問題是現有程式碼在多大程度上依賴可失敗運算的生命週期延伸，即我們是否能按照此處概述的計劃進行。（生命週期延伸目前是隱式提升唯一穩定的形式，因此是唯一與向後相容性相關的形式。）在 `fn` 和 `const fn` 中，只剩幾個可失敗的運算：除法、取模和切片/陣列索引。在 `const` 和 `static` 中，我們額外提升對任意 `const fn` 的呼叫，這當然可能以任意方式失敗——Crater 實驗將必須顯示程式碼是否實際依賴此行為。若此 RFC 會破壞太多程式碼，備用計劃已在[上方描述][rationale-and-alternatives]。

## 未來可能性
[future-possibilities]: #future-possibilities

此 RFC 之後潛在的下一步可能是解決剩餘的主要提升「hack」：`#[rustc_promotable]` 屬性。我們現在確切知道這個屬性表達的是什麼：這個 `const fn` 求值永遠不會失敗（特別是，它不能 panic）。這為此屬性的穩定化提供了理論路徑，由確保函式確實不會 panic 的分析來支撐。（然而，一旦具有泛型參數的行內 `const` 運算式穩定化，這實際上不會帶來任何額外的表達能力，只是略微提升了便利性。）
