> 本文為 [RFC 2700](https://rust-lang.github.io/rfcs/2700-associated-constants-on-ints.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `assoc_int_consts`
- Start Date: 2019-05-13
- RFC PR: [rust-lang/rfcs#2700](https://github.com/rust-lang/rfcs/pull/2700)
- Rust Issue: [rust-lang/rust#68490](https://github.com/rust-lang/rust/issues/68490)

## 摘要
[summary]: #summary

在標準函式庫的數值型別上新增對應的關聯常數，並考慮廢棄對應的（原本就預計是暫時性的）原始數值模組與關聯函式的時程。

## 動機
[motivation]: #motivation

所有具有有界整數的程式語言都會為其最大值和最小值提供數值常數。在 Rust 中，[這些常數](https://github.com/rust-lang/rust/pull/23549)在 Rust 1.0 發布前的最後關頭才穩定化（字面上就是 2015 年 4 月 1 日 1.0-beta 分支建立的前一天），而且帶有一些已知的不理想特性。特別是當時關聯常數尚未實作（有趣的是，它們在 1.0-beta 後一個月、1.0-stable 前兩週才落地），因此十二個數值型別各自在標準函式庫中擁有了自己的頂層模組，其內容完全只是這些常數（所有相關的非常數都直接定義在各型別的固有實作中）。然而，在 1.0-beta 前的更最後關頭，人們意識到這個方案對於那些需要在使用 `c_int` 等型別時參照這些常數的人來說毫無用處——這些型別被定義為型別別名，因此可以存取固有實作，但無法存取那些碰巧與原始型別同名的模組；於是，[一個緊急 PR](https://github.com/rust-lang/rust/pull/23947) 也在最後一刻新增了冗餘的 `max_value` 和 `min_value` 固有函式作為應急方案。這個 PR 本身就記錄了這個補救措施有多令人不滿：

> 將這些凍結為方法實在令人遺憾，但等我們能提供固有關聯常數時，這些方法就可以廢棄了。[aturon，2015 年 4 月 1 日]

與此同時，關聯常數補丁的作者[感嘆](https://github.com/rust-lang/rust/pull/23606#issuecomment-88541583)自己差一點就趕上了截止日期：

> @nikomatsakis 試圖在 beta 前讓這個功能合入的最初動機，是為了去掉 Int/Float 中所有處理常數的函式，然後去掉 std::i64 之類只存放常數的模組。如果使用固有實作而非將常數關聯到特徵，我們本可以繞過大多數問題（ICE 和泛型程式碼設計）。但由於 [#23549](https://github.com/rust-lang/rust/pull/23549) 稍早進來並在 beta 前穩定化了更多這些常數，而本 PR 還沒有落地，唉。[quantheory，2015 年 4 月 1 日]

預料到這種情況，RFC 倉庫中提交了一個[議題](https://github.com/rust-lang/rfcs/issues/1099)，討論將這些模組的內容移入關聯常數：

> 我認為將常數移過去並廢棄 u8、u16 等模組是一個足夠小的破壞性變更。至於完全移除這些模組我就不太確定了，我個人很樂意這樣做，但這會破壞所有使用 `use` 引入它們的程式碼。[petrochenkov，2015 年 4 月 29 日]

最後，這個方案如此顯而易見，以至於[關聯項目的原始 RFC](https://github.com/nox/rust-rfcs/blob/master/text/0195-associated-items.md#expressiveness) 就以數值常數作為關聯常數功能的唯一動機範例：

> 舉例來說，今日的 Rust 包含各種數值特徵，包括 Float，它目前必須將常數暴露為靜態函式 [...] 關聯常數將允許這些常數直接存在於特徵之上

儘管意圖顯而易見，1.0 還是如期發布了，大家的注意力都放在其他許多事情上。現在，距離 Rust 四週年不到兩天，讓我們重新審視這個問題。我們提議廢棄所有前述的函式和常數，改用定義在對應型別上的關聯常數，並額外廢棄直接位於 `std` 中 `i8`、`i16`、`i32`、`i64`、`i128`、`isize`、`u8`、`u16`、`u32`、`u64`、`u128`、`usize`、`f32` 和 `f64` 模組中的所有常數。這樣做的好處：

1. 與語言其他部分保持一致。如上述引言所示，關聯常數自從在 Rust 中實作之前便已是表達這些概念的自然方式；這種做法符合最小驚訝原則。

2. 文件。在[標準函式庫 API 文件](https://doc.rust-lang.org/std/index.html)首頁，標準函式庫 60 個模組中有 12 個（20%）是前述的數值模組，它們存在的唯一目的只是為兩個常數提供命名空間。隨著新數值原始型別加入 Rust，這個數字還會增加，從 `i128` 和 `u128` 的加入就可見一斑。雖然已廢棄的模組無法輕易從 std 中移除，但可以從文件中移除，使標準函式庫 API 文件更簡潔、更易於瀏覽。

3. 初學者體驗。對於初學者來說，發現兩種達成同一目的的方式會立刻引發「為什麼？」的疑問，而答案說到底既無趣又（略顯）尷尬。即便如此，「該用哪個？」的問題仍然無解；目前兩種方式都稱不上更慣用。如前所述，廢棄的項目可以從文件中移除，從而降低 Rust 新手摸不著頭腦、投以難以置信的側目的可能性。

4. 消除原始型別與同名模組之間的歧義。目前如果你引入一個整數模組，並同時存取模組中的常數和型別上的方法，看起來毫無跡象表明哪些東西來自哪裡：
```rust
use std::u32;
assert_eq!(u32::MAX, u32::max_value());
```
這種對原始型別的遮蔽居然可以正常運作，這一點即使是有經驗的 Rust 程式設計師也會感到驚訝；而標準函式庫似乎在鼓勵這種模式，更是讓人吃驚。透過這項改變，我們將能夠移除標準函式庫中所有名稱遮蔽整數型別的模組。

5. 消除一個令人惱火的小問題。即使是有經驗的 Rust 程式設計師也容易踢到這塊石頭，不得不被提醒 Rust 1.0 中一個奇異而突兀的歷史遺留問題。移除這些遺留物能讓使用 Rust 的體驗對所有人都更加愉快。

## 引導層級說明
[guide-level-explanation]: #guide-level-explanation

1. 在標準函式庫的相關型別上新增以下關聯常數，其定義取自對應的舊版模組層級常數：
    - i8::{MAX, MIN}
    - i16::{MAX, MIN}
    - i32::{MAX, MIN}
    - i64::{MAX, MIN}
    - i128::{MAX, MIN}
    - isize::{MAX, MIN}
    - u8::{MAX, MIN}
    - u16::{MAX, MIN}
    - u32::{MAX, MIN}
    - u64::{MAX, MIN}
    - u128::{MAX, MIN}
    - usize::{MAX, MIN}
    - f32::{DIGITS, EPSILON, INFINITY, MANTISSA_DIGITS, MAX, MAX_10_EXP, MAX_EXP, MIN, MIN_10_EXP, MIN_EXP, MIN_POSITIVE, NAN, NEG_INFINITY, RADIX}
    - f64::{DIGITS, EPSILON, INFINITY, MANTISSA_DIGITS, MAX, MAX_10_EXP, MAX_EXP, MIN, MIN_10_EXP, MIN_EXP, MIN_POSITIVE, NAN, NEG_INFINITY, RADIX}

2. 以步驟 1 中新增的關聯常數重新定義以下模組層級常數：
    - std::i8::{[MIN](https://doc.rust-lang.org/std/i8/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/i8/constant.MAX.html)}
    - std::i16::{[MIN](https://doc.rust-lang.org/std/i16/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/i16/constant.MAX.html)}
    - std::i32::{[MIN](https://doc.rust-lang.org/std/i32/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/i32/constant.MAX.html)}
    - std::i64::{[MIN](https://doc.rust-lang.org/std/i64/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/i64/constant.MAX.html)}
    - std::i128::{[MIN](https://doc.rust-lang.org/std/i128/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/i128/constant.MAX.html)}
    - std::isize::{[MIN](https://doc.rust-lang.org/std/isize/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/isize/constant.MAX.html)}
    - std::u8::{[MIN](https://doc.rust-lang.org/std/u8/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/u8/constant.MAX.html)}
    - std::u16::{[MIN](https://doc.rust-lang.org/std/u16/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/u16/constant.MAX.html)}
    - std::u32::{[MIN](https://doc.rust-lang.org/std/u32/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/u32/constant.MAX.html)}
    - std::u64::{[MIN](https://doc.rust-lang.org/std/u64/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/u64/constant.MAX.html)}
    - std::u128::{[MIN](https://doc.rust-lang.org/std/u128/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/u128/constant.MAX.html)}
    - std::usize::{[MIN](https://doc.rust-lang.org/std/usize/constant.MIN.html), [MAX](https://doc.rust-lang.org/std/usize/constant.MAX.html)}
    - std::f32::{[DIGITS](https://doc.rust-lang.org/std/f32/constant.DIGITS.html), [EPSILON](https://doc.rust-lang.org/std/f32/constant.EPSILON.html), [INFINITY](https://doc.rust-lang.org/std/f32/constant.INFINITY.html), [MANTISSA_DIGITS](https://doc.rust-lang.org/std/f32/constant.MANTISSA_DIGITS.html), [MAX](https://doc.rust-lang.org/std/f32/constant.MAX.html), [MAX_10_EXP](https://doc.rust-lang.org/std/f32/constant.MAX_10_EXP.html), [MAX_EXP](https://doc.rust-lang.org/std/f32/constant.MAX_EXP.html), [MIN](https://doc.rust-lang.org/std/f32/constant.MIN.html), [MIN_10_EXP](https://doc.rust-lang.org/std/f32/constant.MIN_10_EXP.html), [MIN_EXP](https://doc.rust-lang.org/std/f32/constant.MIN_EXP.html), [MIN_POSITIVE](https://doc.rust-lang.org/std/f32/constant.MIN_POSITIVE.html), [NAN](https://doc.rust-lang.org/std/f32/constant.NAN.html), [NEG_INFINITY](https://doc.rust-lang.org/std/f32/constant.NEG_INFINITY.html), [RADIX](https://doc.rust-lang.org/std/f32/constant.RADIX.html)}
    - std::f64::{[DIGITS](https://doc.rust-lang.org/std/f64/constant.DIGITS.html), [EPSILON](https://doc.rust-lang.org/std/f64/constant.EPSILON.html), [INFINITY](https://doc.rust-lang.org/std/f64/constant.INFINITY.html), [MANTISSA_DIGITS](https://doc.rust-lang.org/std/f64/constant.MANTISSA_DIGITS.html), [MAX](https://doc.rust-lang.org/std/f64/constant.MAX.html), [MAX_10_EXP](https://doc.rust-lang.org/std/f64/constant.MAX_10_EXP.html), [MAX_EXP](https://doc.rust-lang.org/std/f64/constant.MAX_EXP.html), [MIN](https://doc.rust-lang.org/std/f64/constant.MIN.html), [MIN_10_EXP](https://doc.rust-lang.org/std/f64/constant.MIN_10_EXP.html), [MIN_EXP](https://doc.rust-lang.org/std/f64/constant.MIN_EXP.html), [MIN_POSITIVE](https://doc.rust-lang.org/std/f64/constant.MIN_POSITIVE.html), [NAN](https://doc.rust-lang.org/std/f64/constant.NAN.html), [NEG_INFINITY](https://doc.rust-lang.org/std/f64/constant.NEG_INFINITY.html), [RADIX](https://doc.rust-lang.org/std/f64/constant.RADIX.html)}

3. 在未來某個待確定的時間點（見下方「未解決問題」），廢棄步驟 2 中列出的項目。此外，廢棄以下關聯函式：
    - i8::{[min_value](https://doc.rust-lang.org/std/primitive.i8.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.i8.html#method.max_value)}
    - i16::{[min_value](https://doc.rust-lang.org/std/primitive.i16.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.i16.html#method.max_value)}
    - i32::{[min_value](https://doc.rust-lang.org/std/primitive.i32.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.i32.html#method.max_value)}
    - i64::{[min_value](https://doc.rust-lang.org/std/primitive.i64.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.i64.html#method.max_value)}
    - i128::{[min_value](https://doc.rust-lang.org/std/primitive.i128.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.i128.html#method.max_value)}
    - isize::{[min_value](https://doc.rust-lang.org/std/primitive.isize.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.isize.html#method.max_value)}
    - u8::{[min_value](https://doc.rust-lang.org/std/primitive.u8.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.u8.html#method.max_value)}
    - u16::{[min_value](https://doc.rust-lang.org/std/primitive.u16.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.u16.html#method.max_value)}
    - u32::{[min_value](https://doc.rust-lang.org/std/primitive.u32.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.u32.html#method.max_value)}
    - u64::{[min_value](https://doc.rust-lang.org/std/primitive.u64.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.u64.html#method.max_value)}
    - u128::{[min_value](https://doc.rust-lang.org/std/primitive.u128.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.u128.html#method.max_value)}
    - usize::{[min_value](https://doc.rust-lang.org/std/primitive.usize.html#method.min_value), [max_value](https://doc.rust-lang.org/std/primitive.usize.html#method.max_value)}

4. 完成步驟 3 後，以下模組將從標準函式庫文件首頁隱藏，因為它們不再包含任何非廢棄的項目：`std::{i8, i16, i32, i64, i128, isize, u8, u16, u32, u64, u128, usize}`（注意這不適用於 `std::{f32, f64}`；請見下方替代方案一節）

## 缺點
[drawbacks]: #drawbacks

1. 廢棄警告，不過這些很容易處理。
2. 由於關聯項目無法直接被引入，`use std::i32::MAX; foo(MAX, MAX);` 這類程式碼很可能需要改寫為 `foo(i32::MAX, i32::MAX)`，這可能稍微更冗長一些。然而，鑒於標準函式庫中有那麼多 `MAX` 和 `MIN` 常數，有充分理由認為在程式碼中使用這類無前綴常數會造成混淆，本就應該避免。無論如何，迫切需要這種行為的使用者完全可以輕易地將 `use std::i32::MAX;` 替換為 `const MAX: i32 = i32::MAX;`。

## 未解決問題

我們應該等多久再發出廢棄警告？在極端情況下，我們可以等到 Rust 下一個版次（edition）發布，讓舊版項目只在選擇使用新版次時才發出廢棄警告；這樣就能將影響限制在選擇採用新版次的使用者身上（而且作為一個可輕易解決的廢棄警告，其造成的干擾遠低於任何普通的版次相關變更；在更廣泛的版次相關影響面前，廢棄的影響不過是微小的雜音）。不論需要多長時間，作者認為廢棄*終究*應該發生，因為我們不應該給人留下「存在三種找到整數型別最大值的方式是理想狀態」的印象；我們期望有經驗的使用者能直覺地將本 RFC 提出的新方式視為這些常數「自然」的實作方式，但為了新使用者著想，允許三種方式並存而不明確指出首選方式，在教學上是一個瑕疵。

## 替代方案
[alternatives]: #alternatives

- 與十二個整數模組不同，本提案的變更不會完全廢棄兩個浮點數模組。這是因為 `std::f32` 和 `std::f64` 模組各自包含一個 `consts` 子模組，其中存放著更具數學性質的常數（其他語言可能放在 `std::math` 模組中的那種常數）。作者認為對這類「數學導向常數」（相對於本 RFC 所處理的「機器導向常數」）進行特殊處理，並沒有太多先例可循；例如，這種分離與現有的 `f32` 和 `f64` 固有函式集合並不一致，那些函式混合了涉及數學運算的函式（如 `f32::atanh`）和涉及機器表示的函式（如 `f32::is_sign_negative`）。然而，雖然本 RFC 的早期版本曾提議廢棄 `std::{f32, f64}::consts`（從而也廢棄 `std::{f32, f64}`），目前版本並未這樣做，因為此舉遭到了一些溫和的反對（而且無論如何，本 RFC 最大的收益將來自其對整數模組的影響）。最終，如果有需要，沒有理由不能將這樣的變更留給未來的 RFC 處理。不過，一種替代設計是將 `{f32, f64}` 中的所有常數也轉為關聯常數，這樣標準函式庫中就不會再有遮蔽原始型別的模組了。另一種替代方案是將本 RFC 的範圍限制在整數模組，將 f32 和 f64 留給未來的 RFC，因為整數模組是本 RFC 最重要的部分，若被浮點數模組的無關問題所牽累實為可惜。

- 我們可以不立即廢棄標準函式庫中現有的項目，而是在不進行任何對應廢棄的情況下新增新的關聯常數。這種想法的缺點是我們現在有了*三種*做完全相同事情的方式，而且在沒有廢棄警告（及其關聯說明）的情況下，幾乎沒有什麼能引導使用者判斷哪種方案是慣用的。作者認為在這種情況下廢棄警告沒有任何缺點，尤其是因為消除警告是微不足道的（如上方缺點一節所討論）。
