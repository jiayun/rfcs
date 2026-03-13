> 本文為 [RFC 2476](https://rust-lang.github.io/rfcs/2476-clippy-uno.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `clippy_uno`
- Start Date: 2018-06-14
- RFC PR: [rust-lang/rfcs#2476](https://github.com/rust-lang/rfcs/pull/2476)
- Rust Issue: [rust-lang-nursery/rust-clippy#3343](https://github.com/rust-lang-nursery/rust-clippy/issues/3343)

## 摘要
[summary]: #summary

發布 Clippy 1.0，為其透過 rustup 發布並最終在 Rust Stable 上提供做準備。

## 動機
[motivation]: #motivation

另見：[Clippy 的未來][future]

Clippy 是 Rust 的 linter，多年來一直是 Rust 的 nightly-only 外掛程式。在這段時間裡，它不斷成長壯大，但由於僅支援 nightly，使得它相當難以使用。

最終計畫是仿照 Rustfmt/RLS 的方式將其整合進 Rustup，讓你可以直接取得預先建置的二進位檔，並讓 `cargo clippy` 開箱即用 ™️。為此，我們希望確立關於其 lint 及分類的各項細節。

[future]: https://manishearth.github.io/blog/2018/06/05/the-future-of-clippy-the-rust-linter/

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### 使用方式與 lint 理念

我們預期 Clippy 透過 `cargo clippy` 使用。

Clippy 旨在遵循 Rust 的一般風格。在某些情況下，它可能有些固執己見。

一般來說，Clippy 設計上鼓勵自由地搭配 `#[allow()]` 和 `#[warn()]` 使用；_與 Clippy 的選擇意見相左是沒問題的_。這比 rustc 的 lint 背後的理念要寬鬆，在 rustc 中，調整 lint 通常代表處於非常特殊的情境。

### Lint 屬性

目前若要允許或拒絕 Clippy lint，你必須使用 `#[cfg_attr(clippy, allow(lintname))]`，這相當繁瑣。

編譯器應該支援類似 `#[allow(clippy::lintname)]` 的語法，在不執行 Clippy 時不會試圖對不存在的 lint 發出警告。

### 穩定性保證

Clippy 將採用與 rustc 相同的 lint 穩定性概念；本質上，我們不保證 `#[deny(lintname)]` 下的穩定性。這不成問題，因為 deny 只影響當前 crate（相依套件的 lint 會被限制上限），所以在 Rust 升級後，你最多只需要為自己的 crate 加上 `#[allow()]`。

這意味著我們絕不會移除 lint。我們可能會重新分類 lint，也可能「棄用」它們。棄用以「移除」功能並將其標記為已棄用的方式進行，這可能會產生額外的警告，但不會導致編譯器錯誤。

這也意味著我們不會對 lint 進行根本性的大幅變更。你可以預期啟用某個 lint 後，其行為在時間推移中大致保持一致，除非它被移除。我們會進行的變更類型包括：

 - 新增全新的 lint
 - 修復誤報（false positives）（lint 可能不再對有錯誤的情況發出警告）
 - 修復漏報（false negatives）（修正 lint _應該_ 發出警告但沒有的情況）
 - 錯誤修復（當 lint 發生 panic 或有其他完全損壞的行為時）

修復漏報時，通常是修復在文件/名稱所述的 lint 範疇內可被理解的情況。例如，針對 `Box<Vec<_>>` 類型的 lint 可能會被修改為同時捕捉 `Box<Vec<T>>`（其中 `T` 是泛型），但不會被修改為同時捕捉 `Box<String>`（雖然可以基於相同原因對其發出警告）。

有一個例外是「nursery」lint——Clippy 有一個針對尚未完善的 lint 的分類，稱為「nursery」，這些 lint 預設為 allow。這些 lint 可能經歷重大變更，但也絕不會被完全「移除」。

在 1.0 之前，我們也可能清除所有已棄用的 lint。

Clippy 的設定檔 clippy.toml 在本 RFC 中未被穩定化。相反，我們提議要求 clippy.toml 使用者設定 `clippy_toml_is_unstable_and_may_go_away` 選項。

`cargo-clippy` 的介面及其存在性在本 RFC 中也未被穩定化。我們將繼續透過 rustup 發布它，但未來可能會被整合的 `cargo lint` 命令取代。

### Lint 審查與分類

幾個月前，我們進行了 lint 審查，重新分類了所有 Clippy lint。[下方的參考級說明][cat]包含了目前分類的所有 lint 清單。

我們制定的分類為：

 - Correctness（Deny）：可能的錯誤，例如對 `&&T` 呼叫 `.clone()`，這會複製（`Copy` 的）參考而非實際型別
 - Style（Warn）：風格問題；修復通常不會從語義上改變程式碼，而是更改命名/格式。例如，有個名為 `into_foo()` 的方法卻沒有 by-move 地接收 `self`
 - Complexity（Warn）：用於偵測不必要的程式碼複雜度並幫助簡化。例如，有個 lint 要求你將 `.filter(..).next()` 替換為 `.find(..)`
 - Perf（Warn）：偵測潛在的效能陷阱，例如使用 `Box<Vec<T>>` 或呼叫 `.or(foo())` 而非 `or_else(foo)`
 - Pedantic（Allow）：有爭議或過於吹毛求疵的 lint
 - Nursery（Allow）：有缺陷或需要更多改進的 lint
 - Cargo（Allow）：關於 Cargo 設定的 lint
 - Restriction（Allow）：針對通常不是問題但在特定情況下可能需要禁止的事項的 lint
 - Internal（Allow）：此處無需關注
 - Deprecated（Allow）：空的 lint，在 lint 被棄用後確保 `#[allow(lintname)]` 仍然可以編譯

每個 lint 只能屬於一個 lint 群組，而 lint 群組定義了 lint 級別。style 和 complexity 群組之間有大量重疊——許多風格問題同時也是複雜度問題，反之亦然。我們分離這些群組是為了讓人們可以選擇加入 complexity lint 而無需同時加入 Clippy 的 style lint。

### 編譯器提升

編譯器歷來有「不新增 lint」的政策，部分原因是希望 lint 能在編譯器之外（通常在 Clippy 中）培育成長。現在似乎是探討提升這些 lint 的好時機。

本 RFC 尚_未_提議要提升哪些 lint，但目的是讓 RFC 討論過程能浮現社群認為_應該_被提升的 lint，讓我們可以將其列出。

這樣的提升可能會改變 lint 級別；correctness lint 在 Clippy 中預設為 Deny，但若被提升，可能會切換為 Warn，因為編譯器在這方面更為保守（使用 Clippy 本身就是選擇加入「請更嚴格地提醒我」的模式）。

我們也希望在此為未來的 lint 建立一個粗略的政策：某些 correctness lint 可能應該屬於編譯器，而 style/complexity 等 lint 則可能應該屬於 Clippy。lint 當然可以在 Clippy 中培育。

我認為編譯器不會想要_所有_ correctness lint，但如果某個 lint 針對的是足夠常見的情況，且_不是_錯誤的情況極為罕見（即誤報率非常低），那它可能應該屬於編譯器。

### 哪些 lint 屬於 Clippy？

本質上，我們認為分類本身就是邊界的定義——如果不符合這些類別，就不適合放在 clippy 中（或需要專門的 RFC）。

這本身並不完整，我們明確有一個定義較模糊的「pedantic」群組。

主要類別的規則（style/complexity/correctness/perf——預設為 warn 或 deny 的事項）為：

 - 主要類別的 lint 需要是社群普遍認同的事項。這_並不_意味著每個 lint 的新增都必須經過類似 RFC 的流程。相反，這應由維護者在審查 lint pull request 時判斷（考慮任何提出的反對意見）。如果 lint 在未來被證明有爭議，我們可以將其關閉或重新分類。
 - 一般而言，_如果_ lint 被觸發，對於_大多數_看到它的 Rust 程式設計師來說，這應該_有用_。
   - lint 處理通常不會被觸發的利基程式碼是可以的。lint 可以針對社群的子集，只要它不會隨機觸發給其他人即可。
   - lint 有一些誤報（它對實際上沒問題的事情發出警告的情況）是可以的，只要誤報不佔主導地位。
   - lint 對人們不認為值得修復的事情發出警告也是可以的——即程式設計師同意這是個問題，但不希望修復。使用 Clippy 本身就是選擇加入更挑剔的 lint。然而，這有時表明此類 lint 可能更適合放在 pedantic 群組。
 - Clippy 設計上鼓勵自由地使用 `allow`。如果在特定使用案例下 lint 不適用，解決方案是在其上加 `allow`，這是可以的。這樣的輕微誤報應當被容忍。同樣，style lint 允許針對很多人不在乎的事情（即他們不偏好_相反_的風格，他們只是無所謂）。
 - Clippy lint _確實_處理程式碼的視覺呈現，但僅限於 `rustfmt` 不處理或無法處理的事項。例如，rustfmt 不會要求你將 `if {} else { if {} }` 替換為 `if {} else if {}`，但 clippy 可能會。這個領域有一些重疊，我們預計會與 rustfmt 合作，精確確定各自的職責範圍。此類 lint 通常是 `style` lint 或 `complexity` lint。
 - Clippy lint 允許進行某些語義變更，但不是所有的：
   - 一般規則是 clippy 不會試圖改變它所認為的程式碼意圖，而是將程式碼修改為更接近意圖，或更好地實現該意圖
   - Clippy lint _確實_處理潛在的錯字和錯誤。例如，clippy 會偵測 `for x in y.next()`，這很可能是一個錯誤（你要麼是指 `if let`，要麼是想 unwrap）。此類 lint 通常是 `correctness` lint。
   - Clippy lint 也_確實_處理對 Rust 的誤解，例如程式碼中的 `foo == NaN` 是對 Rust 浮點數運作方式的誤解。這些通常也是 `correctness` lint。
   - Clippy lint _不_評論程式的業務邏輯。這源自上述的「感知意圖」規則——對業務邏輯的變更屬於對感知意圖的變更。
   - Clippy lint _確實_要求你進行語義變更，以可能更好的效能實現相同的_效果_。此類 lint 通常是 `perf` lint。

對於其他類別（這些預設為 allow）：

 - 「pedantic」lint 仍應大致符合主要類別之一，只是它們過於惱人（或可能有爭議）而不適合預設 warn。因此，pedantic lint 必須遵循上述所有規則，但允許「太挑剔而不值得修復」，且可能有較寬鬆的共識（即有些爭議）。
 - 「nursery」lint 的規則類似，但其預設為 allow 的原因是缺乏成熟度（即 lint 有缺陷或仍需思考）
 - 「restriction」lint 遵循所有關於語義變更的規則，但不受「對大多數 Rust 程式設計師有用」規則的約束。restriction lint 必須仍然有足夠的理由啟用它——「我不喜歡這樣的程式碼」是不夠的——但可能是大多數程式設計師希望在大部分程式碼中預設關閉的 lint。restriction lint 的目標是提供工具，讓你在非常特定的情況下（例如禁止某個程式碼區域出現 panic）補充語言檢查。
 - 「cargo」lint 遵循與 pedantic lint 相同的規則（我們目前只有一個，所以未來可能會在此進行實驗）

 [cat]: #lint-categorization

## 參考級說明
[reference-level-explanation]: #reference-level-explanation


### Lint 分類

此分類可以[線上][online]瀏覽。

 [online]: http://rust-lang-nursery.github.io/rust-clippy/current/

請對這些 lint 發表意見——它們的分類是否正確、它們是否應該存在，以及我們是否應該將它們提升至編譯器。

為便於審查，以下 lint 按原始 RFC 中列出的方式排列。提議的變更為：

 - 將 `shadow_unrelated` 從 `restriction` 移至 `pedantic`
 - 將各種 lint 提升至編譯器（並可能重新命名）。此進度追蹤於 https://github.com/rust-lang/rust/issues/53224
 - 將 `explicit_iter_loop` 和 `explicit_into_iter_loop` 從 `style` 移至 `pedantic`


## correctness（Deny）

- [for_loop_over_option](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#for_loop_over_option)：檢查 `for` 迴圈是否遍歷 `Option` 值。
- [eq_op](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#eq_op)：檢查比較、邏輯、位元、差值和除法二元運算子（`==`、`>` 等、`&&`、`||`、`&`、`|`、`^`、`-` 和 `/`）是否使用相等的運算元。
- [iter_next_loop](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#iter_next_loop)：檢查是否在 `x.next()` 上使用迴圈。
- [deprecated_semver](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#deprecated_semver)：檢查 `#[deprecated]` 標註是否有 `since` 欄位，且該欄位不是有效的語義版本。
- [drop_copy](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#drop_copy)：檢查是否對實作了 Copy trait 的值呼叫 `std::mem::drop`。
- [not_unsafe_ptr_arg_deref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#not_unsafe_ptr_arg_deref)：檢查是否有公開的函式解引用了原始指標參數，但未標記為 unsafe。
- [logic_bug](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#logic_bug)：檢查布林運算式是否包含可被消除的終端項。
- [clone_double_ref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#clone_double_ref)：檢查是否對 `&&T` 使用 `.clone()`。
- [almost_swapped](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#almost_swapped)：檢查 `foo = bar; bar = foo` 的序列。
- [possible_missing_comma](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#possible_missing_comma)：檢查陣列中是否可能缺少逗號。如果陣列元素是二元運算子運算式且跨越兩行，則發出 lint。
- [wrong_transmute](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#wrong_transmute)：檢查在任何架構上都不可能正確的 transmute。
- [invalid_regex](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#invalid_regex)：檢查 [regex](https://crates.io/crates/regex) 的建立（使用 `Regex::new`、`RegexBuilder::new` 或 `RegexSet::new`）是否使用正確的正則運算式語法。
- [bad_bit_mask](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#bad_bit_mask)：檢查比較中是否有不相容的位元遮罩。
- [drop_ref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#drop_ref)：檢查是否對參考而非擁有值呼叫 `std::mem::drop`。
- [derive_hash_xor_eq](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#derive_hash_xor_eq)：檢查是否派生了 `Hash` 但顯式實作了 `PartialEq`，或反之亦然。
- [useless_attribute](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#useless_attribute)：檢查 `extern crate` 和 `use` 項目是否標註了 lint 屬性。
- [temporary_cstring_as_ptr](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#temporary_cstring_as_ptr)：檢查是否獲取了臨時 `CString` 的內部指標。
- [min_max](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#min_max)：檢查使用 `std::cmp::min` 和 `max` 來限制值的運算式，但順序顛倒導致結果為常數。
- [unit_cmp](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unit_cmp)：檢查是否與 unit 進行比較。
- [reverse_range_loop](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#reverse_range_loop)：檢查是否在 `x` 和 `y` 都是常數且 `x` 大於或等於 `y` 的範圍 `x..y` 上使用迴圈，除非範圍被反轉或有負的 `.step_by(_)`。
- [erasing_op](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#erasing_op)：檢查消除操作，例如 `x * 0`。
- [suspicious_op_assign_impl](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#suspicious_op_assign_impl)：對 OpAssign 實作中的可疑操作發出 lint，例如在 AddAssign 實作中做減法。
- [float_cmp](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#float_cmp)：檢查浮點值的（不）等比較（除零外），在名為 `*eq*` 的函式（可能為涉及浮點數的類型實作等值比較）中除外。
- [zero_width_space](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#zero_width_space)：檢查程式碼中是否有 Unicode 零寬度空格。
- [fn_to_numeric_cast_with_truncation](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#fn_to_numeric_cast_with_truncation)：檢查函式指標是否被轉型為不足以儲存位址的數值型別。
- [suspicious_arithmetic_impl](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#suspicious_arithmetic_impl)：對算術運算子實作中的可疑操作發出 lint，例如在 Add 實作中做減法。
- [approx_constant](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#approx_constant)：檢查浮點字面量是否近似於 [`std::f32::consts`](https://doc.rust-lang.org/stable/std/f32/consts/#constants) 或 [`std::f64::consts`](https://doc.rust-lang.org/stable/std/f64/consts/#constants) 中定義的常數，建議使用預定義的常數。
- [while_immutable_condition](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#while_immutable_condition)：檢查 while 迴圈條件中使用的變數是否可以（且確實）在迴圈主體中被修改。
- [never_loop](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#never_loop)：檢查總是會 `break`、`return` 或 `continue` 外層迴圈的迴圈。
- [nonsensical_open_options](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#nonsensical_open_options)：檢查重複的開啟選項以及沒有意義的選項組合。
- [forget_copy](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#forget_copy)：檢查是否對實作了 Copy trait 的值呼叫 `std::mem::forget`。
- [if_same_then_else](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#if_same_then_else)：檢查 `if/else` 的 *then* 部分和 *else* 部分主體是否相同。
- [cast_ptr_alignment](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cast_ptr_alignment)：檢查從對齊要求較低的指標轉型為對齊要求較高的指標的情況。
- [ifs_same_cond](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#ifs_same_cond)：檢查連續的 `if` 是否有相同的條件。
- [out_of_bounds_indexing](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#out_of_bounds_indexing)：使用常數索引進行陣列越界存取的檢查。
- [modulo_one](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#modulo_one)：檢查是否取除以一的餘數。
- [inline_fn_without_body](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#inline_fn_without_body)：檢查 trait 方法是否有 `#[inline]` 但沒有主體。
- [cmp_nan](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cmp_nan)：檢查是否與 NaN 進行比較。
- [ineffective_bit_mask](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#ineffective_bit_mask)：檢查比較中的位元遮罩是否可以在不改變結果的情況下移除。
- [infinite_iter](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#infinite_iter)：檢查保證為無限的疊代。
- [mut_from_ref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#mut_from_ref)：此 lint 檢查接收不可變參考並返回可變參考的函式。
- [unused_io_amount](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unused_io_amount)：檢查未使用的寫入/讀取數量。
- [invalid_ref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#invalid_ref)：檢查是否建立了指向零值或未初始化記憶體的參考。
- [serde_api_misuse](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#serde_api_misuse)：檢查 serde API 的誤用。
- [forget_ref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#forget_ref)：檢查是否對參考而非擁有值呼叫 `std::mem::forget`。
- [absurd_extreme_comparisons](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#absurd_extreme_comparisons)：檢查關係一側是其型別的最小或最大值的比較，並在涉及永遠為真或永遠為假的情況時發出警告。只檢查整數和布林型別。
- [for_loop_over_result](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#for_loop_over_result)：檢查 `for` 迴圈是否遍歷 `Result` 值。
- [iterator_step_by_zero](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#iterator_step_by_zero)：檢查是否對疊代器呼叫 `.step_by(0)`，這會導致永遠不會終止。
- [enum_clike_unportable_variant](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#enum_clike_unportable_variant)：檢查 C 語言風格的枚舉是否有 `repr(isize/usize)` 且具有不適合 `i32` 的值。


## style（Warn）

- [inconsistent_digit_grouping](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#inconsistent_digit_grouping)：如果整數或浮點常數的分組不一致，則發出警告。
- [get_unwrap](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#get_unwrap)：檢查是否在實作了 `Index` 的標準函式庫型別上使用 `.get().unwrap()`（或 `.get_mut().unwrap`）。
- [match_bool](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#match_bool)：檢查 match 運算式是否為 `bool` 的 match。建議用 `if...else` 區塊替換。
- [cmp_null](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cmp_null)：此 lint 檢查與 `ptr::null` 的等值比較。
- [write_with_newline](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#write_with_newline)：當使用以換行符結尾的格式字串呼叫 `write!()` 時，此 lint 會發出警告。
- [unneeded_field_pattern](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unneeded_field_pattern)：檢查結構體欄位模式是否繫結到萬用字元。
- [new_without_default_derive](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#new_without_default_derive)：檢查具有 `fn new() -> Self` 方法但未實作 [`Default`](https://doc.rust-lang.org/std/default/trait.Default.html) 的型別，其中 `Default` 可以透過 `#[derive(Default)]` 派生。
- [zero_ptr](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#zero_ptr)：捕捉從 `0` 到某些指標型別的轉型。
- [wrong_self_convention](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#wrong_self_convention)：檢查具有特定名稱前綴但 self 的接收方式不相符的方法。
- [iter_skip_next](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#iter_skip_next)：檢查疊代器是否使用 `.skip(x).next()`。
- [large_digit_groups](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#large_digit_groups)：如果整數或浮點常數的數字被分組為過大的群組，則發出警告。
- [range_minus_one](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#range_minus_one)：檢查從上界減去 1 的包含範圍，例如 `x..=(y-1)`。
- [regex_macro](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#regex_macro)：檢查 `regex!(_)` 的使用，（目前）通常比 `Regex::new(_)` 慢，除非在迴圈中呼叫（無論如何這都是個壞主意）。
- [op_ref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#op_ref)：檢查傳給 `==` 的參數是否為了滿足約束而取了位址，建議改為解引用另一個參數。
- [question_mark](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#question_mark)：檢查可以用問號運算子替換的運算式。
- [redundant_closure](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#redundant_closure)：檢查只是呼叫另一個函式且可以直接呼叫該函式的閉包。忽略 `unsafe` 函式或型別需要調整的呼叫。
- [print_with_newline](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#print_with_newline)：當使用以換行符結尾的格式字串呼叫 `print!()` 時，此 lint 會發出警告。
- [match_ref_pats](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#match_ref_pats)：檢查所有分支都匹配參考的 match，建議移除參考並解引用被匹配的運算式。也檢查 `if let &foo = bar` 區塊。
- [ptr_arg](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#ptr_arg)：此 lint 檢查型別為 `&String` 或 `&Vec` 的函式參數（除非參考是可變的）。也建議將 `.clone()` 呼叫替換為適當的 `.to_owned()`/`to_string()` 呼叫。
- [chars_last_cmp](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#chars_last_cmp)：檢查是否在 `str` 上使用 `.chars().last()` 或 `.chars().next_back()` 來檢查是否以給定字元結尾。
- [assign_op_pattern](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#assign_op_pattern)：檢查 `a = a op b` 或 `a = b commutative_op a` 模式。
- [mixed_case_hex_literals](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#mixed_case_hex_literals)：對十六進位字面量中大小寫混用的字母數字發出警告。
- [blacklisted_name](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#blacklisted_name)：檢查是否使用了黑名單中的變數名稱，例如 `foo`。
- [double_neg](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#double_neg)：偵測 `--x` 形式的運算式。
- [unnecessary_fold](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unnecessary_fold)：檢查使用 `fold` 的情況，是否有更簡潔的替代方案。具體來說，檢查可以替換為 `any`、`all`、`sum` 或 `product` 的 `fold`。
- [let_unit_value](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#let_unit_value)：檢查是否繫結了 unit 值。
- [needless_range_loop](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#needless_range_loop)：檢查是否在某個集合的 `0..len` 範圍上進行迴圈，只是為了透過索引取得值。
- [excessive_precision](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#excessive_precision)：檢查浮點字面量的精度是否超過底層型別支援的精度。
- [duplicate_underscore_argument](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#duplicate_underscore_argument)：檢查函式參數是否有相似名稱，只差一個底線。
- [println_empty_string](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#println_empty_string)：當使用 `println!("")` 列印換行時，此 lint 會發出警告。
- [panic_params](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#panic_params)：檢查 `panic!` 中是否缺少參數。
- [writeln_empty_string](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#writeln_empty_string)：當使用 `writeln!(buf, "")` 列印換行時，此 lint 會發出警告。
- [infallible_destructuring_match](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#infallible_destructuring_match)：檢查是否使用 match 來解構單一變體枚舉或元組結構體，而 `let` 就足夠了。
- [block_in_if_condition_stmt](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#block_in_if_condition_stmt)：檢查 `if` 條件是否使用包含陳述式的區塊，或條件是否使用帶區塊的閉包。
- [unreadable_literal](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unreadable_literal)：如果較長的整數或浮點常數不包含底線，則發出警告。
- [unsafe_removed_from_name](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unsafe_removed_from_name)：檢查從項目名稱中移除「unsafe」的匯入。
- [builtin_type_shadow](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#builtin_type_shadow)：如果泛型遮蔽了內建型別，則發出警告。
- [option_map_or_none](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#option_map_or_none)：檢查 `_.map_or(None, _)` 的使用。
- [neg_multiply](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#neg_multiply)：檢查是否以乘以 -1 的方式進行取負。
- [const_static_lifetime](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#const_static_lifetime)：檢查具有顯式 `'static` 生命週期的常數。
- [explicit_iter_loop](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#explicit_iter_loop)：檢查是否在 `x.iter()` 上使用迴圈，而 `&x` 就足夠了，並建議使用後者。
- [single_match](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#single_match)：檢查只有一個分支的 match，通常 `if let` 就足夠了。
- [for_kv_map](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#for_kv_map)：檢查是否疊代 map（`HashMap` 或 `BTreeMap`）但忽略鍵或值。
- [if_let_some_result](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#if_let_some_result)：檢查 if let 中是否有不必要的 `ok()`。
- [collapsible_if](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#collapsible_if)：檢查可以透過 `&&` 合併條件來折疊的巢狀 `if` 陳述式，以及可以折疊為 `else if ...` 的 `else { if ... }` 運算式。
- [len_without_is_empty](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#len_without_is_empty)：檢查實作了 `.len()` 但未實作 `.is_empty()` 的項目。
- [unnecessary_mut_passed](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unnecessary_mut_passed)：偵測將可變參考傳給只需要不可變參考的函式。
- [useless_let_if_seq](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#useless_let_if_seq)：檢查變數宣告後緊跟條件賦值的情況。
- [new_ret_no_self](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#new_ret_no_self)：檢查 `new` 是否不返回 `Self`。
- [write_literal](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#write_literal)：此 lint 對使用字面量作為 `write!`/`writeln!` 參數發出警告。
- [block_in_if_condition_expr](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#block_in_if_condition_expr)：檢查 `if` 條件是否使用區塊包含運算式。
- [toplevel_ref_arg](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#toplevel_ref_arg)：檢查是否有標記為 `ref` 的函式參數和 let 繫結。
- [suspicious_else_formatting](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#suspicious_else_formatting)：檢查 `else if` 的格式。如果 `else` 和 `if` 不在同一行，或 `else` 似乎缺失，則發出 lint。
- [fn_to_numeric_cast](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#fn_to_numeric_cast)：檢查函式指標是否被轉型為除 `usize` 以外的數值型別。
- [let_and_return](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#let_and_return)：檢查隨後被返回的 `let` 繫結。
- [len_zero](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#len_zero)：檢查是否透過 `.len()` 取得長度僅為了與零比較，並建議在適用時使用 `.is_empty()`。
- [suspicious_assignment_formatting](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#suspicious_assignment_formatting)：檢查是否使用了不存在的 `=*`、`=!` 和 `=-` 運算子。
- [redundant_field_names](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#redundant_field_names)：檢查結構體字面量中可以使用簡寫的欄位。
- [string_lit_as_bytes](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#string_lit_as_bytes)：檢查是否對只包含 ASCII 字元的字串字面量呼叫 `as_bytes` 方法。
- [verbose_bit_mask](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#verbose_bit_mask)：檢查可以透過呼叫 `trailing_zeros` 替換的位元遮罩。
- [map_clone](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#map_clone)：檢查是否在疊代器上 map `clone()`。
- [new_without_default](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#new_without_default)：檢查具有 `fn new() -> Self` 方法但未實作 [`Default`](https://doc.rust-lang.org/std/default/trait.Default.html) 的型別。
- [should_implement_trait](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#should_implement_trait)：檢查應該放在 `std` trait 的 trait 實作中（參見 [llogiq 的部落格文章](http://llogiq.github.io/2015/07/30/traits.html)）而非固有實作中的方法。
- [match_wild_err_arm](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#match_wild_err_arm)：檢查用 `Err(_)` 匹配所有錯誤並採取激烈行動（如 `panic!`）的分支。
- [iter_cloned_collect](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#iter_cloned_collect)：檢查是否在切片上使用 `.cloned().collect()` 來建立 `Vec`。
- [module_inception](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#module_inception)：檢查模組名稱是否與其父模組相同。
- [many_single_char_names](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#many_single_char_names)：檢查是否有太多名稱為單個字元的變數。
- [enum_variant_names](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#enum_variant_names)：偵測具有相同字元前綴或後綴的枚舉變體。
- [string_extend_chars](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#string_extend_chars)：檢查是否在 `s` 是 `&str` 或 `String` 時使用 `.extend(s.chars())`。
- [needless_return](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#needless_return)：檢查區塊末尾的 return 陳述式。
- [print_literal](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#print_literal)：此 lint 對使用字面量作為 `print!`/`println!` 參數發出警告。
- [implicit_hasher](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#implicit_hasher)：檢查公開的 `impl` 或 `fn` 是否缺少對不同雜湊器的泛型化，而隱式使用預設雜湊演算法（SipHash）。
- [needless_pass_by_value](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#needless_pass_by_value)：檢查函式是否以值傳遞參數，但在函式主體中沒有消耗它。
- [trivial_regex](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#trivial_regex)：檢查瑣碎的 [regex](https://crates.io/crates/regex) 建立（使用 `Regex::new`、`RegexBuilder::new` 或 `RegexSet::new`）。
- [while_let_on_iterator](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#while_let_on_iterator)：檢查疊代器上的 `while let` 運算式。
- [redundant_pattern](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#redundant_pattern)：檢查 `name @ _` 形式的模式。
- [match_overlapping_arm](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#match_overlapping_arm)：檢查重疊的 match 分支。
- [just_underscores_and_digits](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#just_underscores_and_digits)：檢查是否有名稱只由底線和數字組成的變數。
- [ok_expect](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#ok_expect)：檢查 `ok().expect(..)` 的使用。
- [empty_loop](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#empty_loop)：檢查空的 `loop` 運算式。
- [explicit_into_iter_loop](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#explicit_into_iter_loop)：檢查是否在 `y.into_iter()` 上使用迴圈，而 `y` 就足夠了，並建議使用後者。
- [if_let_redundant_pattern_matching](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#if_let_redundant_pattern_matching)：對 `Result` 或 `Option` 的冗餘模式匹配發出 lint。


## complexity（Warn）

- [option_option](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#option_option)：檢查函式簽章和型別定義中是否使用了 `Option<Option<_>>`。
- [precedence](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#precedence)：檢查運算子優先順序可能不清楚的運算，並建議加上括號。目前捕捉以下情況：
  - 未加括號地混用算術和位元移位/合併運算子
  - 「負」數字字面量（實際上是一元 `-` 後跟數字字面量）後跟方法呼叫
- [useless_transmute](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#useless_transmute)：檢查 transmute 到物件原始型別的情況，以及可以用轉型替換的 transmute。
- [partialeq_ne_impl](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#partialeq_ne_impl)：檢查 `PartialEq::ne` 的手動重新實作。
- [redundant_closure_call](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#redundant_closure_call)：偵測在定義它們的同一運算式中被呼叫的閉包。
- [manual_swap](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#manual_swap)：檢查手動交換。
- [option_map_unit_fn](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#option_map_unit_fn)：檢查 `option.map(f)` 的使用，其中 `f` 是返回 unit 型別的函式或閉包。
- [overflow_check_conditional](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#overflow_check_conditional)：偵測傳統的下溢/溢位檢查。
- [transmute_ptr_to_ref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#transmute_ptr_to_ref)：檢查從指標 transmute 到參考的情況。
- [chars_next_cmp](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#chars_next_cmp)：檢查是否在 `str` 上使用 `.chars().next()` 來檢查是否以給定字元開頭。
- [transmute_bytes_to_str](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#transmute_bytes_to_str)：檢查從 `&[u8]` transmute 到 `&str` 的情況。
- [identity_conversion](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#identity_conversion)：檢查總是相同的 `Into`/`From` 轉換。
- [double_parens](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#double_parens)：檢查不必要的雙重括號。
- [zero_divided_by_zero](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#zero_divided_by_zero)：檢查 `0.0 / 0.0`。
- [useless_asref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#useless_asref)：檢查呼叫前後型別相同的 `.as_ref()` 或 `.as_mut()` 使用。
- [too_many_arguments](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#too_many_arguments)：檢查參數過多的函式。
- [range_zip_with_len](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#range_zip_with_len)：檢查是否將集合與 `0.._.len()` 的範圍 zip。
- [temporary_assignment](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#temporary_assignment)：檢查是否只是為了在其中賦值而建構結構體或元組。
- [no_effect](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#no_effect)：檢查沒有效果的陳述式。
- [short_circuit_statement](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#short_circuit_statement)：檢查是否將短路布林條件用作陳述式。
- [cast_lossless](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cast_lossless)：檢查數值型別之間可以用安全轉換函式替換的轉型。
- [unnecessary_operation](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unnecessary_operation)：檢查可以簡化為子運算式的運算式陳述式。
- [cyclomatic_complexity](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cyclomatic_complexity)：檢查具有高圈複雜度的方法。
- [while_let_loop](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#while_let_loop)：偵測用 `while let` 迴圈更容易撰寫的 `loop + match` 組合。
- [needless_update](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#needless_update)：檢查在所有欄位都被更改時，是否不必要地在更新中包含基礎結構體。
- [identity_op](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#identity_op)：檢查恆等操作，例如 `x + 0`。
- [search_is_some](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#search_is_some)：檢查疊代器搜尋（例如 `find()`、`position()` 或 `rposition()`）後跟 `is_some()` 呼叫的情況。
- [useless_format](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#useless_format)：檢查 `format!("無參數的字串字面量")` 和 `format!("{}", foo)`（其中 `foo` 是字串）的使用。
- [diverging_sub_expression](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#diverging_sub_expression)：檢查不是 match 分支或陳述式的發散呼叫。
- [transmute_ptr_to_ptr](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#transmute_ptr_to_ptr)：檢查從指標 transmute 到指標，或從參考 transmute 到參考的情況。
- [crosspointer_transmute](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#crosspointer_transmute)：檢查型別 `T` 和 `*T` 之間的 transmute。
- [needless_borrowed_reference](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#needless_borrowed_reference)：檢查無用的借用參考。
- [transmute_int_to_char](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#transmute_int_to_char)：檢查從整數 transmute 到 `char` 的情況。
- [nonminimal_bool](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#nonminimal_bool)：檢查可以更簡潔撰寫的布林運算式。
- [needless_bool](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#needless_bool)：檢查 `if c { true } else { false }` 形式（或反之）的運算式，並建議直接使用條件。
- [misrefactored_assign_op](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#misrefactored_assign_op)：檢查 `a op= a op b` 或 `a op= b op a` 模式。
- [neg_cmp_op_on_partial_ord](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#neg_cmp_op_on_partial_ord)：檢查是否在只實作了 `PartialOrd`（例如 `f64`）的型別上使用取負比較運算子。
- [zero_prefixed_literal](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#zero_prefixed_literal)：如果整數常數字面量以 `0` 開頭，則發出警告。
- [bool_comparison](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#bool_comparison)：檢查 `x == true` 形式（或反之）的運算式，並建議直接使用變數。
- [extra_unused_lifetimes](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#extra_unused_lifetimes)：檢查泛型中任何其他地方都未使用的生命週期。
- [int_plus_one](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#int_plus_one)：檢查區塊中 `x >= y + 1` 或 `x - 1 >= y`（以及 `<=`）的使用。
- [duration_subsec](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#duration_subsec)：檢查從其他 `Duration` 方法計算次秒微秒或毫秒的情況。
- [unnecessary_cast](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unnecessary_cast)：檢查轉型到相同型別的情況。
- [unused_label](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unused_label)：檢查未使用的標籤。
- [result_map_unit_fn](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#result_map_unit_fn)：檢查 `result.map(f)` 的使用，其中 `f` 是返回 unit 型別的函式或閉包。
- [clone_on_copy](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#clone_on_copy)：檢查在 `Copy` 型別上使用 `.clone()` 的情況。
- [unit_arg](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unit_arg)：檢查是否將 unit 值作為參數傳給函式，而不是使用 unit 字面量（`()`）。
- [transmute_int_to_float](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#transmute_int_to_float)：檢查從整數 transmute 到浮點數的情況。
- [double_comparisons](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#double_comparisons)：檢查可以簡化為單一運算式的雙重比較。
- [eval_order_dependence](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#eval_order_dependence)：檢查對同一變數的讀寫，其中讀取發生在寫入之前還是之後取決於子運算式的求值順序。
- [ref_in_deref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#ref_in_deref)：檢查使用自動解引用的運算式中的參考。
- [mut_range_bound](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#mut_range_bound)：檢查範圍邊界是可變變數的迴圈。
- [transmute_int_to_bool](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#transmute_int_to_bool)：檢查從整數 transmute 到 `bool` 的情況。
- [needless_lifetimes](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#needless_lifetimes)：檢查可以依靠生命週期省略移除的生命週期標註。
- [explicit_counter_loop](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#explicit_counter_loop)：檢查帶有顯式計數器的切片 `for` 迴圈，並建議使用 `.enumerate()`。
- [explicit_write](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#explicit_write)：檢查可以被 `(e)print!()` / `(e)println!()` 替換的 `write!()` / `writeln!()` 使用。
- [deref_addrof](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#deref_addrof)：檢查運算式中 `*&` 和 `*&mut` 的使用。
- [filter_next](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#filter_next)：檢查 `_.filter(_).next()` 的使用。
- [borrowed_box](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#borrowed_box)：檢查程式碼中任何地方是否使用了 `&Box<T>`。
- [type_complexity](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#type_complexity)：檢查結構體、參數和 `let` 宣告中超過一定複雜度閾值的型別。
- [match_as_ref](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#match_as_ref)：檢查用於向 `Option` 值新增參考的 match。
- [char_lit_as_u8](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#char_lit_as_u8)：檢查字元字面量被轉型為 `u8` 的運算式，並建議改用位元組字面量。


## perf（Warn）

- [mutex_atomic](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#mutex_atomic)：檢查可以用原子操作替代 `Mutex<X>` 的使用情況。
- [large_enum_variant](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#large_enum_variant)：檢查 `enum` 各變體之間是否有較大的大小差異。
- [manual_memcpy](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#manual_memcpy)：檢查手動在切片間複製項目的 for 迴圈，這些迴圈可以透過 memcpy 優化。
- [boxed_local](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#boxed_local)：檢查使用 `Box<T>` 但未裝箱的 `T` 就足夠的情況。
- [box_vec](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#box_vec)：檢查程式碼中任何地方是否使用了 `Box<Vec<_>>`。
- [useless_vec](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#useless_vec)：檢查使用 `&vec![..]` 而 `&[..]` 就足夠的情況。
- [map_entry](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#map_entry)：檢查在 `HashMap` 或 `BTreeMap` 上使用 `contains_key` + `insert` 的情況。
- [cmp_owned](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cmp_owned)：檢查僅為了比較而轉換為擁有值的情況。
- [or_fun_call](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#or_fun_call)：檢查對 `.or(foo(..))`、`.unwrap_or(foo(..))` 等的呼叫，並建議改用 `or_else`、`unwrap_or_else` 等，或 `unwrap_or_default`。
- [unused_collect](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unused_collect)：檢查是否在疊代器上使用 `collect()` 但不使用結果。
- [expect_fun_call](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#expect_fun_call)：檢查對 `.expect(&format!(...))` 、`.expect(foo(..))` 等的呼叫，並建議改用 `unwrap_or_else`。
- [naive_bytecount](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#naive_bytecount)：檢查樸素的位元組計數。
- [iter_nth](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#iter_nth)：檢查在具有 O(1) 元素存取的標準函式庫型別上使用 `.iter().nth()`（及相關的 `.iter_mut().nth()`）的情況。
- [single_char_pattern](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#single_char_pattern)：檢查接收單字元 `str` 作為參數的字串方法，例如 `_.split("x")`。


## pedantic（Allow）

- [expl_impl_clone_on_copy](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#expl_impl_clone_on_copy)：檢查 `Copy` 型別的顯式 `Clone` 實作。
- [result_map_unwrap_or_else](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#result_map_unwrap_or_else)：檢查 `result.map(_).unwrap_or_else(_)` 的使用。
- [maybe_infinite_iter](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#maybe_infinite_iter)：檢查可能為無限的疊代。
- [cast_possible_wrap](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cast_possible_wrap)：檢查從無符號型別轉型為相同大小的有符號型別的情況。對編譯器而言，這種轉型是「無操作」，即位元層面不發生任何改變，值的二進位表示被重新解釋。如果值對於目標有符號型別來說太大，可能導致迴繞。但由於轉型的行為如預期，此 lint 預設為 `Allow`。
- [cast_sign_loss](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cast_sign_loss)：檢查從有符號到無符號數值型別的轉型。在這種情況下，負值會迴繞為大的正值，這在實踐中可能相當令人驚訝。但由於轉型的行為如預期，此 lint 預設為 `Allow`。
- [enum_glob_use](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#enum_glob_use)：檢查 `use Enum::*` 的使用。
- [match_same_arms](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#match_same_arms)：檢查具有相同分支主體的 `match`。
- [single_match_else](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#single_match_else)：檢查有兩個分支的 match，通常 `if let` 就足夠了。
- [pub_enum_variant_names](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#pub_enum_variant_names)：偵測具有相同字元前綴或後綴的枚舉變體。
- [use_self](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#use_self)：檢查不必要地重複結構體名稱，而 `Self` 適用的情況。
- [option_map_unwrap_or_else](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#option_map_unwrap_or_else)：檢查 `_.map(_).unwrap_or_else(_)` 的使用。
- [items_after_statements](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#items_after_statements)：檢查在區塊中某些陳述式之後宣告的項目。
- [empty_enum](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#empty_enum)：檢查沒有變體的 `enum`。
- [needless_continue](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#needless_continue)：此 lint 檢查迴圈中出現的 `if` 陳述式，這些陳述式在主區塊或 `else` 區塊中包含 `continue` 陳述式，而省略 `else` 區塊（可能需要對程式碼進行一些重新排列）可以使程式碼更易於理解。
- [string_add_assign](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#string_add_assign)：檢查 `x = x + y` 形式的字串追加（不使用 `let`！）。
- [used_underscore_binding](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#used_underscore_binding)：檢查使用帶有單個前導底線的繫結。
- [cast_possible_truncation](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cast_possible_truncation)：檢查可能截斷大值的數值型別之間的轉型。這是預期的行為，因此轉型預設為 `Allow`。
- [doc_markdown](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#doc_markdown)：檢查文件中反引號之外的 `_`、`::` 或駝峰式命名的單詞。
- [unseparated_literal_suffix](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unseparated_literal_suffix)：如果字面量後綴沒有用底線分隔，則發出警告。
- [if_not_else](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#if_not_else)：檢查在帶有 else 分支的 if 條件中使用 `!` 或 `!=` 的情況。
- [filter_map](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#filter_map)：檢查 `_.filter(_).map(_)`、`_.filter(_).flat_map(_)`、`_.filter_map(_).flat_map(_)` 等的使用。
- [stutter](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#stutter)：偵測帶有所在模組名稱前綴或後綴的型別名稱。
- [similar_names](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#similar_names)：檢查非常相似因而容易混淆的名稱。
- [replace_consts](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#replace_consts)：檢查 `ATOMIC_X_INIT`、`ONCE_INIT` 和 `uX/iX::MIN/MAX` 的使用。
- [option_map_unwrap_or](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#option_map_unwrap_or)：檢查 `_.map(_).unwrap_or(_)` 的使用。
- [inline_always](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#inline_always)：檢查帶有 `#[inline(always)]` 標註的項目，除非標註的函式是空的或只是 panic。
- [linkedlist](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#linkedlist)：檢查任何 `LinkedList` 的使用，建議改用 `Vec` 或 `VecDeque`（以前稱為 `RingBuf`）。
- [mut_mut](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#mut_mut)：檢查 `mut mut` 參考的實例。
- [non_ascii_literal](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#non_ascii_literal)：檢查字串字面量中的非 ASCII 字元。
- [unicode_not_nfc](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unicode_not_nfc)：檢查字串字面量是否包含不等於其 [NFC 重組](http://www.unicode.org/reports/tr15/#Norm_Forms)形式的 Unicode。
- [cast_precision_loss](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#cast_precision_loss)：檢查從任何數值型別轉型為浮點型別，而接收型別無法儲存原始型別的所有值（不發生捨入誤差）的情況。這種可能的捨入是預期的，因此此 lint 預設為 `Allow`。
  基本上，這會對任何 32 位元或更多位元的整數轉型為 `f32`，或任何 64 位元整數轉型為 `f64` 發出警告。
- [invalid_upcast_comparisons](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#invalid_upcast_comparisons)：檢查關係總是為真或為假的比較，但其中一側已被向上轉型，使得比較成為必要。只檢查整數型別。


## nursery（Allow）

- [empty_line_after_outer_attr](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#empty_line_after_outer_attr)：檢查外部屬性後的空行。
- [needless_borrow](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#needless_borrow)：檢查將立即被編譯器解引用的取位址操作（`&`）。
- [mutex_integer](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#mutex_integer)：檢查 `X` 為整數型別的 `Mutex<X>` 使用情況。
- [range_plus_one](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#range_plus_one)：檢查在上界加 1 的獨占範圍，例如 `x..(y+1)`。
- [fallible_impl_from](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#fallible_impl_from)：檢查包含 `panic!()` 或 `unwrap()` 的 `From<..>` 實作。
- [unnecessary_unwrap](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unnecessary_unwrap)：檢查不可能失敗的 `unwrap[_err]()` 呼叫。


## restriction（Allow）

- [integer_arithmetic](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#integer_arithmetic)：檢查普通的整數算術。
- [shadow_reuse](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#shadow_reuse)：檢查是否有繫結遮蔽了範疇內其他繫結，同時重用了原始值。
- [option_unwrap_used](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#option_unwrap_used)：檢查 `Option` 上的 `.unwrap()` 呼叫。
- [assign_ops](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#assign_ops)：檢查複合賦值操作（`+=` 及類似的）。
- [shadow_unrelated](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#shadow_unrelated)：檢查是否有繫結遮蔽了範疇內其他繫結，無論是沒有初始化，還是初始化時甚至沒有使用原始值。
- [clone_on_ref_ptr](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#clone_on_ref_ptr)：檢查是否在參考計數指標（`Rc`、`Arc`、`rc::Weak` 或 `sync::Weak`）上使用 `.clone()`，並建議改用統一函式語法呼叫 Clone（例如 `Rc::clone(foo)`）。
- [wrong_pub_self_convention](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#wrong_pub_self_convention)：與 [`wrong_self_convention`](#wrong_self_convention) 相同，但適用於公開項目。
- [indexing_slicing](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#indexing_slicing)：檢查索引或切片的使用。
- [float_arithmetic](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#float_arithmetic)：檢查浮點數算術。
- [string_add](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#string_add)：檢查所有 `x + _`（其中 `x` 是 `String` 型別）的實例，但僅在 [`string_add_assign`](#string_add_assign) *不*匹配時。
- [else_if_without_else](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#else_if_without_else)：檢查帶有 `else if` 分支但沒有最終 `else` 分支的 if 運算式使用情況。
- [shadow_same](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#shadow_same)：檢查是否有繫結遮蔽了範疇內其他繫結，同時只改變了參考層級或可變性。
- [missing_docs_in_private_items](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#missing_docs_in_private_items)：如果任何可文件化的項目（公開或私有）缺少文件，則發出警告。
- [use_debug](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#use_debug)：檢查 `Debug` 格式化的使用。此 lint 的目的是捕捉除錯殘留。
- [mem_forget](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#mem_forget)：檢查 `t` 是 `Drop` 的 `std::mem::forget(t)` 使用情況。
- [unimplemented](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#unimplemented)：檢查 `unimplemented!` 的使用。
- [print_stdout](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#print_stdout)：檢查是否向 *stdout* 列印。此 lint 的目的是捕捉除錯殘留。
- [result_unwrap_used](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#result_unwrap_used)：檢查 `Result` 上的 `.unwrap()` 呼叫。
- [multiple_inherent_impl](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#multiple_inherent_impl)：檢查結構體是否有多個固有實作。
- [decimal_literal_representation](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#decimal_literal_representation)：如果數值字面量有更好的表示方式，則發出警告。
- [float_cmp_const](https://rust-lang-nursery.github.io/rust-clippy/master/index.html#float_cmp_const)：檢查浮點值和常數的（不）等比較，在名為 `*eq*` 的函式中除外（這些函式可能為涉及浮點數的型別實作等值比較）。


## 理由與替代方案
[alternatives]: #alternatives

我們並不特別_需要_ 1.0，但在前進的過程中，有一個里程碑和關於穩定性的總體概念是有益的。

讓社群參與 lint 設計/分類流程也很有價值，因為 Clippy 的 lint 既反映又影響著社群的整體風格。

## 未解決的問題
[unresolved]: #unresolved-questions

在本 RFC 的過程中，我們希望確定是否有 lint 需要被提升、重新分類或移除。
