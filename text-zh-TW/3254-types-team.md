> 本文為 [RFC 3254](https://rust-lang.github.io/rfcs/3254-types-team.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2022-04-12
- RFC PR: [rust-lang/rfcs#3254](https://github.com/rust-lang/rfcs/pull/3254)
- Rust Issue: n/a

## 摘要
[summary]: #summary

* 引入一個新的「型別系統團隊」（簡稱「types 團隊」），負責**實作並正式定義** lang 團隊所決定的 Rust 語意。
* types 團隊擁有並維護：
    * rustc 中使用的 Rust 型別檢查器、特徵系統與借用檢查器的實作。
    * Rust 的正式定義、其型別檢查器及語意，隨著這些定義的持續發展。
    * 「不安全程式碼指引」（一旦確定後）。

## 動機
[motivation]: #motivation

types 團隊旨在為 Rust 正式化層面（包含設計與實作）建立一批維護者。這個領域長期以來「[巴士係數][bus factor]」極低，無論是編譯器（程式碼維護者寥寥無幾）還是語言設計（完全理解整個領域的人極少）皆然。這導致了一種普遍性的停滯：新特性（implied bounds、const generics、specialization 等）因為不靈活的實作、維護者不足，以及難以推理其相互作用，而長期受阻。

將一個團隊專注於 Rust 的「型別系統」，將使我們能夠進行有針對性的外展活動，並幫助人們學習在此貢獻所需的背景知識。

[bus factor]: https://en.wikipedia.org/wiki/Bus_factor

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

### 使命與章程

「types 團隊」擁有 Rust 型別系統的設計、實作與維護權（但不包含 Rust 面向使用者的語法）。這涵蓋了 Rust 型別檢查器、特徵系統、借用檢查器，以及 MIR 的操作語意（最終也包含 Rust 本身）。作為操作語意的一部分，該團隊最終也負責決定什麼是「未定義行為」。

### 與其他團隊的關係

types 團隊在概念上是 lang 團隊和 compiler 團隊的子團隊。由於團隊儲存庫目前無法真正對此建模，我們將其主要歸屬於 lang 團隊（但若未來增加支援，此安排可能會更改）。

#### Lang 團隊

* 穩定化與型別系統交叉的新特性，需要 types 團隊的批准。
    * 目前有一些平行工作正在提案中，以更好地「正式化」語言特性的多團隊「簽核」機制，這與此處相關。
    * 最終預計需要將「正式性」模型擴展以涵蓋該特性。
    * 此批准並非用來制定「政策」決定，而是用來強制確保特性本身的健全性與可實作性。
* 就如何處理健全性漏洞或其他微妙問題提供建議。
* 協助設計擴展核心 Rust 型別系統能力的語言擴充功能。
    * 維護 Rust 模型，並將其擴展以對與型別檢查器互動的新提案進行建模。

#### Compiler 團隊

* 評估並實作與型別系統相關的健全性漏洞修復。
* 維護實作 Rust 型別/特徵系統與借用檢查器的共享函式庫。

#### 倡議項目

擴展語言語意的倡議項目，例如 [generic associated types](https://rust-lang.github.io/generic-associated-types-initiative/) 倡議，將與本團隊密切合作，將這些變更整合進正式性模型中。

### 範例

以下是一些說明 types 團隊如何互動的範例。

#### 評估等式約束或負向特徵約束的影響

原始的 where 子句 RFC 包含了如 `where T == U` 這樣的等式約束（由 [#20041] 追蹤）；同樣地，人們也定期考慮是否要包含「否定的」where 子句，如 `where T: !Debug`。這兩個特性若被發展到完全的泛化程度，都會使 Rust 特徵求解器的實作顯著更加複雜。因此，types 團隊有權否決這些特性，或建議對其工作方式及含義進行適當修改。另一方面，lang 團隊則負責決定這些 where 子句的語法，以及它們是否會是對 Rust 有益的補充（假設 types 團隊對其語意感到滿意）。types 團隊無法獨自將特性加入 Rust，但它可以移除某個特性（因為不可行實作）或調整其正式語意（以確保其健全、可行等）。在這方面，它就像 compiler 團隊一樣。當然，這應該且必須以 Rust 專案目前已採用的完整團隊協作精神來進行。決策不是在真空中做出的。歸根結底，types 團隊作為 lang 團隊與 compiler 團隊之間涉及 Rust 型別系統的中間地帶的一部分而存在；透過創建這個團隊，lang 團隊和 compiler 團隊都授予 types 團隊權力，去處理該中間地帶的問題、提出解決方案，並最終引導那裡的決策。

[#20041]: https://github.com/rust-lang/rust/issues/20041

#### 型別檢查器中的錯誤

當 Rust 型別系統中發現健全性漏洞時，compiler 團隊可以聯繫 types 團隊，請求對該漏洞進行分類並準備修復。types 團隊擁有該程式碼，因此最終負責審查相關程式碼的變更。沿著這個思路，若必須對語言進行破壞性變更以修復不健全的程式碼，則由 types 團隊做出最終決定——此責任以前由 lang 團隊承擔。

#### 不安全程式碼指引

值得特別提及的一個倡議是不安全程式碼指引工作組。這個工作組相當老舊，需要在某個時間點重新活躍起來；屆時，它將有效地成為一個領域工作組，很像 async 工作組。types 團隊在其中的角色是幫助整合和建模不安全程式碼指引提案，並就所提議內容的技術影響向 lang 團隊提供建議。lang 團隊的角色則是決定終端使用者偏好哪種模型等事項。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 領導者

領導者負責：

* 主持並排程團隊會議
* 選擇深度探討會議的主題
* 就團隊成員資格做出決定
* 一般性的「最終拍板」類型決策

領導者通常任期 6 個月至 1 年，屆時我們將考慮是否輪替。

### 團隊成員資格

團隊成員資格依據在某個活躍倡議項目的實作、原始碼或設計方面的工作經驗來授予。成員資格保持最新狀態；若您停止活動超過 6 個月，我們可能會將您移至校友團隊。

要成為成員，您通常需要 (a) 在數個月的時間內持續貢獻，以及 (b) 主導至少一次「深度探討」（見下文）。第二點可以豁免。

請注意，與 compiler 或 lang 團隊一樣，成員資格通常不會僅憑詢問就予以授予。有意加入者應考慮透過參加規劃和深度探討會議，或參與特定倡議項目的會議和工作來積極投入。

### 初始細節

以下是本文撰寫時團隊的一些細節，預計會隨時間而改變。

#### 領導者與成員資格

目前的團隊領導者為 Nicholas Matsakis (nikomatsakis) 和 Jack Huey (jackh726)。初始成員資格將由領導者在團隊創建後確定。

#### 團隊會議

一般而言，每個活躍倡議項目各自協調其活動。對於全團隊、跨倡議項目的溝通，團隊目前有一個每週一次的例會，兼具兩個目的：

* 每月的第一次會議是**規劃會議**，我們在此回顧狀態更新，並排定當月其餘會議要涵蓋的主題。
* 後續的會議是**深度探討會議**，我們花費 60 至 90 分鐘深入閱讀某個 PR、設計文件或其他材料，並進行全團隊討論。

這些會議目前在 Zulip 上舉行。

##### 規劃會議

我們審查每個活躍倡議項目的整體路線圖並設定某種目標。

每個倡議項目負責在規劃會議前準備一份簡短（1-2 段）的文件，結構如下：

* 本月初的計劃是什麼（目標清單）？
* 發生了什麼？（簡短的敘述）
* 本月的計劃是什麼（目標清單）？

會議以閱讀這些文件並提問開始。目標是調整每個倡議項目的目標，使其切實可行；我們應該互相幫助校準並設定預期。最終文件將以部落格文章的形式發布。

##### 深度探討會議

「深度探討」會議採取審查書面資料、PR 或一同深入某個主題的形式。預計持續 90 分鐘，但可能更長。特定月份的深度探討會議在規劃會議期間排定。

[此處可找到先前深度探討會議的範例文字記錄。](https://zulip-archive.rust-lang.org/stream/144729-wg-traits/topic/deep.20dive.202022-03-18.3A.20intro.20to.20formality.html)

#### Github 專案

types 團隊維護以下專案：

* [chalk](https://github.com/rust-lang/chalk) 和 chalk-ty
* [polonius](https://github.com/rust-lang/polonius)
* [a-mir-formality](https://github.com/nikomatsakis/a-mir-formality)
    * 這最終可能會發展為多個「正式性」模型

該團隊還負責 [rust-lang/rust] 中實作型別系統的部分。這將與 compiler 團隊共同完成，因為這些部分無法與其他部分完全分離。然而，具體的執行細節不在本 RFC 的範疇內，因為它們可能會隨時間變化。

[a-mir-formality]: https://github.com/nikomatsakis/a-mir-formality
[rust-lang/rust]: https://github.com/rust-lang/rust

#### 活躍倡議項目

types 團隊目前活躍的倡議項目如下：

* [Impl trait](https://rust-lang.github.io/impl-trait-initiative/)：目前專注於 RPITIT 和 TAIT
    * 成員：oli-obk、nikomatsakis、spastorino
* [GATs](https://github.com/rust-lang/generic-associated-types-initiative)：目前專注於穩定化
    * 成員：jackh726、compiler-errors、nikomatsakis
* [連貫性中的負向 impls](https://github.com/rust-lang/negative-impls-initiative)
    * 成員：spastorino、nikomatsakis
* [Const eval](https://github.com/rust-lang/lang-team/issues/22) 和 [const generics](https://github.com/rust-lang/lang-team/issues/51)
    * 成員：lcnr、nikomatsakis
* [a MIR formality](https://github.com/nikomatsakis/a-mir-formality)，Rust 型別系統的一個模型
    * 成員：nikomatsakis
* [dyn upcasting 倡議](https://rust-lang.github.io/dyn-upcasting-coercion-initiative/)
    * 成員：nikomatsakis、crlf0710

##### 停滯的倡議項目

其他有些停滯但希望重振的倡議項目：

* Polonius：以更靈活的、類別名稱分析的方式重新實作 Rust 借用檢查器
* Chalk-ty：實作一個共享函式庫，以在 rustc、chalk、rust-analyzer 及更多工具中表示型別
* Chalk：實作一個函式庫
* 不安全程式碼指引：決定什麼行為對不安全程式碼是合法或不合法的


## 缺點
[drawbacks]: #drawbacks

### 使「所有權」歸屬稍微複雜化。

特定問題的所有權歸屬變得稍微複雜一些。對某些問題，更難判斷誰「擁有」最終決定權：lang 團隊、types 團隊還是 compiler 團隊。

相關但更技術性的是，types 團隊成員獲得 rustc 儲存庫的 r+ 存取權（以審查和管理特徵或借用檢查相關程式碼）可能是合理的。然而，特徵或借用檢查程式碼與其他一切之間的界線可能很模糊。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives


### 為什麼是團隊而不是工作組？這兩者之間有什麼區別？

團隊與工作組之間的區別仍在持續討論中，可能會導致一個單獨的 RFC。然而，以下說明給出了*一種*關於這可能是什麼樣子的看法。本 RFC 預計不會被用作未來相關決策理由的參考。

**團隊**專注於維護和擴展 Rust 的某個方面（例如編譯器、語言、標準函式庫），使其對所有 Rust 使用者都能良好運作。作為該領域的所有者，他們擁有**最終決策權**。團隊是（相對）**永久性的**，因為他們照料某個功能區域，需要進行維護、錯誤修復等工作。（當然也可能解散一個團隊，無論是因為沒有人做這項工作、因為工作現在由另一個團隊完成，還是因為團隊維護的產品已經消失。）

**工作組**專注於為特定目的或目標領域改善 Rust（例如 async、CLI，但也包括更抽象的目的，如錯誤處理）。通常，他們透過準備**建議**（例如以 RFC 的形式）來完成這項工作，然後由各團隊採納（儘管在某些情況下，工作組也擁有並維護儲存庫，對其擁有管轄權）。工作組是**暫時性的**——在某個時間點，該領域被服務得「足夠好」，行動便移至更廣泛的生態系統中。（然而，這可能需要很長時間。）

為完整起見，**倡議項目**是由某個（些）團隊或工作組承擔的具體專案。倡議項目處於團隊和工作組的交叉點，其中團隊負責確保倡議項目是對 Rust 的良好通用補充，而工作組則負責確保它能滿足其特定需求。

涉及團隊或工作組的組織程度是另一個因素。兩者都應有一個領導者和一定程度的協調，儘管那種協調不必以每週例會的形式進行。對於未達到那種組織程度的事項，我們可能需要另一個術語，例如「通知組」。

**注意：** 我們傳統上以各種方式使用這些術語，並非所有用法都符合上述定義。例如，compiler 團隊的 LLVM 工作組按照這些定義是一個子團隊（或者也許是通知組，因為據我所知 LLVM 子團隊沒有領導者或議程）。我認為我們應該更改 wg-llvm 以符合這些定義。--nikomatsakis

### 等等，它有兩個上級團隊？？這可以嗎？？？

為什麼不行！這個團隊確實具有兩個方面的特性，因此它可能同屬兩者。這一點進一步得到支持，因為 types 團隊將做出的決策處於語言設計與該設計實作的交叉點。

### 好吧，應該是個團隊，但為什麼叫「types」團隊？

我們對名稱反覆斟酌，最終決定「types」（或完整稱為「type system」）在簡短、暗示性和易記性方面恰到好處。Rust 的「型別系統」總體上涵蓋了其所有靜態檢查，因此這個名稱在這方面是恰當的；該團隊也負責定義 Rust 的操作語意（Rust 程式碼執行時的效果），這不是型別系統的一部分，但沒關係。

其他考慮過的名稱：

* traits 團隊
* semantics 團隊
* formality 團隊

### 你期望規劃會議做什麼？

規劃會議的作用是……

* 鼓勵各倡議項目設定目標並追蹤其進度。
* 為我們提供一種簡單的方式來宣傳正在完成的工作。
* 幫助各倡議項目在高層次上保持彼此聯繫。

### 你期望深度探討會議做什麼？

規劃會議旨在讓人們在高層次上保持聯繫，而深度探討會議則……

* 提供深入理解單一主題的機會
* 提供一個倡議項目請求幫助的機會，有足夠的時間來獲取必要的背景知識
* 準備會議的行為本身往往就有幫助
* 因為它們圍繞著可以發布的文件，提供了重要材料的記錄

## 先例
[prior-art]: #prior-art

已經有多個其他「子團隊」存在。例如，[rustfmt 和 rustup 最近從工作組「轉換」為團隊](https://github.com/rust-lang/team/pull/723)。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

無。

## 未來可能性
[future-possibilities]: #future-possibilities

無。
