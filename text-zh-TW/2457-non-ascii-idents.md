> 本文為 [RFC 2457](https://rust-lang.github.io/rfcs/2457-non-ascii-idents.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `non_ascii_idents`
- Start Date: 2018-06-03
- RFC PR: [rust-lang/rfcs#2457](https://github.com/rust-lang/rfcs/pull/2457)
- Rust Issue: [rust-lang/rust#55467](https://github.com/rust-lang/rust/issues/55467)

## 摘要
[summary]: #summary

允許在 Rust 識別符中使用非 ASCII 字母（如重音字元、西里爾文、希臘文、漢字等）。

## 動機
[motivation]: #motivation

使用領域特定術語來撰寫程式碼，相較於將專案需求中的詞彙翻譯成英文，可以簡化實作和討論。當程式碼僅面向有限的受眾時，例如內部專案或教學用途，使用該群體的語言來撰寫程式碼是有益的，因為這能促進溝通，並幫助不擅長英語的人參與及自行撰寫 Rust 程式碼。

來自 [PEP 3131] 的理由很好地解釋了這一點：

> ~~Python~~ *Rust* 程式碼由世界各地許多不熟悉英語、甚至不太熟悉拉丁書寫系統的人所撰寫。這些開發者經常希望以母語來定義 class 和 function 的名稱，而不是被迫想出一個（往往不正確的）英文翻譯來表達他們想命名的概念。透過使用母語的識別符，程式碼的清晰度以及該語言使用者之間的程式碼可維護性都會提升。
>
> 對於某些語言，存在常用的轉寫系統（特別是基於拉丁文的書寫系統）。對於其他語言，使用者在使用拉丁文書寫母語詞彙時面臨更大的困難。

此外，一些數學導向的專案可能希望使用與數學寫法高度相似的識別符。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

識別符包括變數名稱、function 與 trait 名稱以及模組名稱。識別符以字母或底線開頭，後面可以跟著更多字母、數字和一些連接標點符號。

合法識別符的範例：

* ASCII 字母和數字：`image_width`、`line2`、`Photo`、`el_tren`、`_unused`
* 包含重音字元的詞彙：`garçon`、`hühnervögel`
* 其他文字系統的識別符：`Москва`、`東京`、...

不合法識別符的範例：

* 關鍵字：`impl`、`fn`、`_`（底線）、...
* 以數字開頭或包含「非字母」的識別符：`42_the_answer`、`third√of7`、`◆◆◆`、...
* 許多 Emoji：🙂、🦀、💩、...

[組合字元]（Composed characters）如 `ḱṷṓn` 中使用的字元，可以用不同的方式以 Unicode 表示。這些不同的表示方式在 Rust 中都是同一個識別符。

若要在專案中禁止任何 Unicode 識別符（例如為了方便協作或基於安全考量），可以將接受的識別符限制為 ASCII，在專案的 `lib.rs` 或 `main.rs` 檔案中加入此 lint：

```rust
#![forbid(non_ascii_idents)]
```

某些 Unicode 字元看起來與其他字元令人混淆地相似，甚至完全相同，例如拉丁文 **A** 和西里爾文 **А**。編譯器可能會警告你有些名稱容易與關鍵字、同一個 crate 中的名稱以及匯入項目混淆。如果需要（但不建議），可以在外層 function 或模組上加上 `#[allow(confusable_idents)]` 註解來消除此警告。

### 使用注意事項

所有在 Rust 語言組織中撰寫的程式碼（*rustc*、工具、std、常用 crate）將繼續僅使用 ASCII 識別符和英語。

對於開源 crate，建議以英語撰寫並僅使用 ASCII。如果應用領域（例如數學）受益於 Unicode，且目標受眾（例如與俄羅斯護照介接的 crate）對所使用的語言和字元感到自在，則可以例外。此外，crate 應考慮提供僅 ASCII 的 API。

私人專案可以使用開發者所需的任何文字和語言。與任何語言特性一樣，不要過度使用仍然是個好主意。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

Rust 中的識別符基於 [Unicode® Standard Annex #31 Unicode Identifier and Pattern Syntax][UAX31]。

注意：支援的 Unicode 版本應在文件中載明。

詞法分析器（lexer）定義識別符如下：

> **<sup>Lexer:</sup>**
> IDENTIFIER_OR_KEYWORD:
> &nbsp;&nbsp; XID_Start&nbsp;XID_Continue<sup>\*</sup>
> &nbsp;&nbsp; | `_` XID_Continue<sup>*</sup>
>
> IDENTIFIER :
> IDENTIFIER_OR_KEYWORD <sub>*除了 [strict] 或 [reserved] 關鍵字*</sub>

`XID_Start` 和 `XID_Continue` 的定義如上述標準所述。識別符的定義對每個後續的 Unicode 版本都是向前相容的，因為只有適當的新字元會被加入這些類別，而不會移除任何字元。我們實際上使用的是 UAX 31 的預設合法識別符定義，並做了一項客製化調整：底線被納入 `XID_Start`。（注意，這允許單獨的底線作為識別符，目前在識別符上下文中 `_` 也是一個保留關鍵字。）

Rust 詞法分析器將識別符正規化為 [NFC][UAX15]。每個接受字串形式識別符的 API（如 `proc_macro::Ident::new`）會將其正規化為 NFC，而回傳字串形式的 API（如 `proc_macro::Ident::to_string`）會回傳正規化後的形式。程序式巨集（procedural macro）和宣告式巨集（declarative macro）在其輸入中也會收到正規化後的識別符。這意味著兩個識別符相等，當且僅當它們的 NFC 形式相等。

編譯器新增了一個 `non_ascii_idents` lint。此 lint 預設為 `allow`。此 lint 會檢查目前上下文中的任何識別符是否包含值等於或大於 0x80 的碼位（在 ASCII 範圍之外）。不僅檢查本地定義的識別符，也會檢查從其他 crate 和模組匯入到目前上下文的識別符。

### 維持僅 ASCII 的名稱

在 external block 中以及宣告為 `#[no_mangle]` 的 function 簽名中，只允許 ASCII 識別符。否則會回報錯誤。

注意：這些 function 與其他程式語言介接，而這些語言可能允許不同的字元，或可能不對識別符套用正規化。由於這是一個利基用例，因此被排除在本 RFC 之外。未來的 RFC 可能會解除此限制。

本 RFC 維持沒有 `#[path]` 屬性的外部模組僅限 ASCII。crates.io 上名稱的允許字元集不做變更。

注意：這是為了*目前*避免處理不同系統上的檔案系統問題。未來的 RFC 可能會在檔案系統問題解決後允許非 ASCII 字元。

### 混淆偵測

Rust 編譯器應偵測令人混淆的相似 Unicode 識別符，並向使用者發出警告。

注意：這對所有 Rust 編譯器*並非*強制性的，因為它需要相當大的實作工作量，且與編譯器的核心功能無關。它更多是一個偵測意外拼寫錯誤和蓄意同形攻擊（homograph attack）的工具。

編譯器新增了一個 `confusable_idents` lint。預設設定為 `warn`。

注意：混淆偵測設為 `warn` 而非 `deny`，是為了啟用向前相容性。混淆字元清單將在未來擴充，而曾經合法的程式可能會無法編譯。

混淆偵測演算法基於 [Unicode® Technical Standard #39 Unicode Security Mechanisms 第 4 節 Confusable Detection][TR39Confusable]。對每個不同的識別符 X 執行函式 `skeleton(X)`。如果同一個 crate 中存在兩個不同的識別符 X 和 Y，且 `skeleton(X) = skeleton(Y)`，則回報之。編譯器使用相同的機制來檢查識別符是否與關鍵字過於相似。

注意：一種快速的實作方式是對每個識別符計算一次 `skeleton`，並將結果作為鍵放入 hashmap 中。如果嘗試插入一個已存在的鍵，則檢查兩個識別符是否彼此不同。若是，則回報這兩個可混淆的識別符。

### 特殊碼位偵測

編譯器新增了一個 `less_used_codepoints` lint。預設設定為 `warn`。

當識別符包含不屬於 [Unicode® Technical Standard #39 Unicode Security Mechanisms 第 3.1 節 General Security Profile for Identifiers][TR39Allowed] 所描述的「Allowed」碼位集合中的碼位時，此 lint 會被觸發。

注意：新的 Unicode 版本會更新允許的碼位集合。此外，編譯器作者可能決定允許更多碼位，或針對已發現會造成混淆的碼位發出警告。

供參考，此 lint 允許的所有碼位清單可以在[這裡][unicode-set-allowed]找到，右側標示了文字群組。

有些特定的碼位值得在此特別說明：

 - `less_used_codepoints` 會對 U+200C ZERO WIDTH NON-JOINER 和 U+200D ZERO WIDTH JOINER 發出警告，儘管這些在波斯—阿拉伯文和某些印度文字中是有用的。在印度文字中，這些字元會強制產生不同的視覺形式，這對程式設計來說不太必要。這些字元在阿拉伯文中有進一步的語義意義，可用於標記前綴或混合文字的詞彙，但在程式設計中不太常出現（我們在拉丁文字識別符中也無法使用 `-` 來標記前綴/後綴，而且這也沒什麼問題）。波斯語似乎最常使用這些字元，有些複合詞需要使用它們。目前本 RFC 不嘗試處理此問題，而是遵循規範的建議；如果未來有需要，我們可以為波斯語使用者加入此支援。
 - `less_used_codepoints` 不會對 U+02BB MODIFIER LETTER TURNED COMMA 或 U+02BC MODIFIER LETTER APOSTROPHE 發出警告。這些看起來有點像與 Rust 語法相關的標點符號，所以它們有點棘手。然而，這些碼位在烏克蘭語、夏威夷語和許多其他語言中很重要（U+02BB 在夏威夷語中被視為正式的字母）。目前本 RFC 遵循規範的建議並允許這些字元，但我們未來可以更改此決定。我們期望語法高亮足以處理這些字元引起的混淆。


### 「不良風格」lint 的調整

Rust [RFC 0430] 為 Rust ASCII 識別符建立了命名慣例。*rustc* 編譯器包含用於推廣這些建議的 lint。

以下名稱指的是 Unicode 字元類別：

* `Ll`：Letter, Lowercase（字母，小寫）
* `Lu`：Letter, Uppercase（字母，大寫）

以下是三種不同的命名慣例，以及其對應的 lint 如何調整以適應非 ASCII 碼位：

* UpperCamelCase/`non_camel_case_types`：第一個碼位不得屬於 `Ll`。除了作為兩個既非 `Lu` 也非 `Ll` 的碼位之間的分詞符號外，不允許使用底線。
* snake_case/`non_snake_case`：不得包含 `Lu` 碼位。
* SCREAMING_SNAKE_CASE/`non_upper_case_globals`：不得包含 `Ll` 碼位。

注意：具有大小寫變體的文字（「雙形文字」，bicameral scripts）其行為類似於 ASCII。沒有此區分的文字（「單形文字」，unicameral scripts）也可以使用，但無論是指向型別、變數還是常數，所有識別符看起來都一樣。在單形文字中，即使在 UpperCamelCase 上下文中也可以使用底線來分隔詞彙。

### 混合文字混淆 lint

我們使用 [Unicode® Technical Standard #39 Unicode Security Mechanisms 第 5.2 節 Restriction-Level Detection][TR39RestrictionLevel] 中的比較啟發式方法來追蹤文件中使用的文字群組。

我們辨識出由 [UTS 39 第 3.1 節][TR39Allowed]「Allowed」的碼位清單（即不會被 `less_used_codepoints` lint 標記的碼位），這些碼位是來自其他 `Allowed` 文字的碼位之間的「精確」混淆字元。這類似於西里爾文 `о`（可與拉丁文 `o` 混淆），但不包括像希伯來文 `ס` 這樣與拉丁文 `o` 仍可區分的字元。這份精確混淆字元清單未來可以修改。

我們預期大多數混淆會出現在西里爾文—拉丁文—希臘文之間，以及一些在衣索比亞文—亞美尼亞文之間，但可以在穩定化之前進行適當的審查。不同文字之間也存在可混淆的修飾符。

在程式碼庫中，如果來自某個文字群組（除了 `Latin`、`Common` 和 `Inherited`）的*唯一*碼位都是此類精確混淆字元，則使用 `mixed_script_confusables`（lint 名稱稍後可以確定）發出 lint 警告。

作為實作注意事項，可能值得透過單獨的 lint 檢查來處理可混淆的修飾符——如果修飾符來自與其前面內容不同的（非 `Common`/`Inherited`）文字群組。這在行為上有一些差異，但不應增加誤報的機會。

對 `Latin` 的例外是因為標準函式庫使用拉丁文字。它可能可以被移除，因為使用標準函式庫（或任何使用拉丁文的函式庫）的程式碼庫很可能會使用足夠多的非混淆字元。（這屬於未解決的問題。）


### 可重用性

用於實作各種 lint 和檢查的程式碼將發佈到 crates.io。這包括：

 - 測試識別符的合法性
 - 測試 `less_used_codepoints`（[UTS #39 第 3.1 節][TR39Allowed]）
 - `mixed_script_confusables` 的文字辨識和比較（[UTS #39 第 5.2 節][TR39RestrictionLevel]）
 - 用於混淆偵測的 `skeleton(X)` 演算法（[UTS #39 第 4 節][TR39Confusable]）

混淆偵測在有其他識別符可供比較時效果很好，但在某些情況下，程式碼中只有一個識別符的實例，且它與使用者提供的字串進行比較。例如，我們有使用 proc macro 來公開命令列選項或 REST 端點的 crate。做這類事情的 crate 可以使用此類演算法來確保更好的錯誤處理；例如，如果我們不小心有了一個 `/арр` 端點（西里爾文），當訪問 `/app`（拉丁文）時可能會顯示一個全面的錯誤訊息（或通過，取決於需求）。

### 一致性聲明

* UAX31-C1：Rust 語言符合 Unicode® Standard Annex #31 for Unicode Version 10.0.0。
* UAX31-C2：它遵循以下要求：
  * UAX31-R1. Default Identifiers：為了判斷一個字串是否為識別符，使用 UAX31-D1 並搭配以下 profile：
    * Start := XID_Start，加上 `_`
    * Continue := XID_Continue
    * Medial := empty
  * UAX31-R1b. Stable Identifiers：一旦一個字串符合識別符的條件，它在所有未來版本中都會保持此資格。
  * UAX31-R3. Pattern_White_Space and Pattern_Syntax Characters：Rust 僅使用這些類別中的字元作為空白和語法。其他字元可能允許也可能不允許出現在識別符中。
  * UAX31-R4. Equivalent Normalized Identifiers：所有識別符在比較前都會根據正規化形式 C 進行正規化。



## 缺點
[drawbacks]: #drawbacks

* 「ASCII 對任何人都夠用了。」由於原始碼應該且只應該用英語撰寫（來源：各種人），因此不需要 ASCII 範圍外的字元來表達識別符。因此，對 Unicode 識別符的支援為編譯器引入了不必要的複雜性。
* 「外語字元很難輸入。」通常電腦鍵盤提供了 US-ASCII 可列印字元和本地語言字元的存取。來自其他文字系統的字元很難輸入，需要輸入數字碼或根本無法使用。這些字元要麼需要複製貼上，要麼需要使用替代輸入法。
* 「外語字元很難閱讀。」如果一個人不熟悉所使用的字元，可能很難區分它們（例如 φ 和 ψ），且可能無法以適當的方式指稱識別符（例如用「loop」和「trident」而不是 phi 和 psi）。
* 「我最喜歡的終端機/文字編輯器/網頁瀏覽器對 Unicode 的支援不完整。」即使在 2018 年，某些字元仍未在原始碼通常顯示的所有地方得到廣泛支援。
* 同形攻擊（homoglyph attack）是可能的。如果沒有混淆偵測，識別符對編譯器來說可以是不同的，但視覺上看起來相同。即使有混淆偵測，仍然存在外觀相似的字元可能被隨意閱讀者混淆。

## 理由與替代方案
[alternatives]: #alternatives

如[動機](#motivation)中所述，允許 ASCII 範圍外的 Unicode 識別符可以提升 Rust 對非英語工作開發者的可及性。特別是在教學中以及當應用領域詞彙不是英語時，使用母語名稱是有益的。為此，有必要在識別符中允許廣泛的 Unicode 字元。基於 Unicode TR31 的提議實作已被其他程式語言使用，並且在 *rustc* 中透過 `non_ascii_idents` feature gate 實作，但缺少本提案中的 NFC 正規化。

選擇 NFC 正規化而非 NFKC 正規化的原因如下：

* [數學家希望使用映射到相同 NFKC 形式的符號](https://github.com/rust-lang/rfcs/pull/2457#issuecomment-394928432)，如 π 和 ϖ，在同一上下文中使用。
* [某些詞彙會被 NFKC 以令人驚訝的方式破壞](https://github.com/rust-lang/rfcs/pull/2457#issuecomment-394922103)。
* 簡單的（搜尋）工具無法找到同一個 NFKC 識別符的不同變體。由於大多數文字已經是 NFC 形式，搜尋工具運作良好。

可能的變體：

1. 要求所有識別符已經是 NFC 形式。
2. 兩個識別符相等，當且僅當它們的碼位相等。
3. 對識別符執行 NFKC 映射而非 NFC 映射。
4. 僅支援一些常用的文字系統。
5. 指定一個[限制級別][TR39Restriction]，僅允許文字的子集並限制識別符內的文字混合。

另一種替代設計是使用 [Immutable Identifiers][TR31Alternative]，如 [C++] 中所做的。在此情況下，一組 Unicode 碼位被保留用於語法（ASCII 運算子、括號、空白），而所有其他碼位（包括目前未指派的碼位）都允許出現在識別符中。優點是編譯器不需要知道每個字元的 Unicode 字元類別 XID_Start 和 XID_Continue，且允許的識別符集合永遠不會改變。缺點是在建立時所有未被明確排除的字元都可以用於識別符。這使得開發者可以建立無法被識別為識別符的識別符。如果自訂運算子在最初未被保留，這也會阻礙 Rust 語法中 Unicode 的其他用途。

什麼都不做並將識別符限制為 ASCII 始終是一種可能性。

有人建議 Unicode 識別符應該是 opt-in 而非 opt-out。本提案選擇 opt-out 以造福國際 Rust 社群。新的 Rust 使用者不應該需要搜尋他們可能甚至不知道存在的設定選項。此外，這簡化了其他語言的教學，因為它們可以省略每個程式碼片段中的註解。

### 混淆偵測

選擇目前的設計是因為演算法和相似字元清單已由 Unicode 聯盟提供。可以建立不同的演算法和字元清單。我不知道有任何其他程式語言實作了混淆偵測。混淆偵測主要被納入是因為同形攻擊是社群中一些成員的重大關切。

作為提供混淆偵測的替代方案，lint `forbid(non_ascii_idents)` 足以保護以英語撰寫的專案免受同形攻擊。使用不同語言的專案可能是由學生、小團隊或區域性公司撰寫的。這些專案不像大型開源專案那樣受到同形攻擊的威脅，但仍然受益於更容易的錯字除錯。


### 替代的混合文字 lint

以下是先前提議的 lint，試圖防止混合文字造成的問題，最終被目前的混合文字混淆 lint 所取代。

#### 混合文字偵測

編譯器將新增一個 `mixed_script_idents` lint。預設設定為 `warn`。

當識別符不符合 [Unicode® Technical Standard #39 Unicode Security Mechanisms 第 5.2 節 Restriction-Level Detection][TR39RestrictionLevel] 中指定的「Moderately Restrictive」識別符 profile 時，此 lint 會被觸發。

注意：「Moderately Restrictive」的定義可能會被未來版本的 Unicode 標準更改，以反映所使用的自然語言的變化或其他原因。

#### 全域混合文字偵測與混淆

作為額外措施，我們會嘗試偵測一個主要使用某種文字的程式碼庫中，有來自不同文字且可與該文字混淆的識別符的情況。

在 `mixed_script_idents` 計算期間，追蹤各文字群組的識別符出現頻率。如果一個識別符來自一個較不常見的文字群組（例如少於 1% 的識別符），_且_它完全可以與使用中的主要文字混淆（例如西里爾文的字串 `"арр"` 或 `"роре"`）。

這可以觸發 `confusable_idents`、`mixed_script_idents`，或一個新的 lint。

我們辨識出完全可混淆的字元集合：例如，對於西里爾文—拉丁文，我們有 `а, е, о, р, с, у, х, ѕ, і, ј, ԛ, ԝ, ѐ, ё, ї, ӱ, ӧ, ӓ, ӕ, ӑ` 等小寫字母（以及更多大寫字母）。這份清單很可能可以從 Unicode 已有的混淆資料中以程式方式衍生。可能值得篩選精確混淆字元。例如，西里爾文、希臘文和拉丁文有許多在大多數字型中幾乎無法區分的混淆字元，而 `ھ` 和 `ס` 看起來與 `o` 明顯不同，即使它們被標記為混淆字元。

我們需要擔心的主要混淆文字對是西里爾文/拉丁文/希臘文、亞美尼亞文/衣索比亞文，以及一些亞美尼亞文字元映射到希臘文/拉丁文。我們可以先保守地實作此 lint，處理這些文字對的已知混淆字元黑名單，並在需要時擴充。

文字*內部*有許多混淆字元——阿拉伯文有一些，漢字也有（包括與其他漢字以及與假名的混淆），但由於這些在同一語言群組內，因此不在本 RFC 的範圍內。此類混淆相當於某些字型中 `l` 與 `I` 的混淆。

供參考，所有不觸發 `less_used_codepoints` 但有混淆字元的可能 Rust 識別符字元清單可以在[這裡][unicode-set-confusables]找到，右側標示了它們的混淆骨架（confusable skeleton）和文字群組。注意，在許多情況下混淆字元在視覺上是可區分的，或者是變音符號。


## 先前技術
[prior-art]: #prior-art

「[Python PEP 3131][PEP 3131]：Supporting Non-ASCII Identifiers」是 Python 中與本提案對等的文件。提議的識別符語法 **XID_Start&nbsp;XID_Continue<sup>\*</sup>** 與 Python 3 中使用的語法相同。雖然 Python 使用 KC 正規化，本提案則提議使用正規化形式 C。

[JavaScript] 支援基於相同 Default Identifier Syntax 的 Unicode 識別符，但不套用正規化。

[CPP reference][C++] 描述了允許的 Unicode 識別符，它是基於不可變識別符（immutable identifier）原則。

[Java] 也支援 Unicode 識別符。字元必須屬於一些類似於 Python 中使用的 XID_start 和 XID_continue 的 Unicode 字元類別。與 Python 不同的是，不執行正規化。

[Go 語言][Go]允許 **Letter (Letter | Number)\*** 形式的識別符，其中 **Letter** 是 Unicode 字母，**Number** 是 Unicode 十進位數字。這比提議的設計更受限制，主要是因為它不允許撰寫某些語言（如印地語）所需的組合字元。

## 未解決的問題
[unresolved]: #unresolved-questions

* 混淆偵測的適當上下文是什麼：檔案、目前作用域、crate？
* [ZWNJ 和 ZWJ 是否應該允許出現在識別符中][TR31Layout]？
* 在除錯器中如何最佳地支援非 ASCII 識別符？
* 編譯器使用哪種名稱修飾（name mangling）方案？
* `less_used_codepoints` lint 是否有更好的名稱？
* 全域混合文字混淆偵測應觸發哪個 lint？
* 非 ASCII 識別符在多大程度上加劇了 const pattern 混淆問題
  （rust-lang/rust#7526、rust-lang/rust#49680）？
  我們能否提高此處 lint 的精確度？
* 在 `mixed_script_confusables` 中，我們是否真的需要為 `Latin` 識別符做例外？
* 終端機寬度在 Unicode 中很棘手。某些字元較寬，某些字元的寬度取決於安裝的字型（例如 emoji 序列），而修飾符也是一個問題。等寬字型的概念不能很好地推廣到其他文字系統。rustfmt 在判斷行寬時如何處理這個問題？
* 從右到左（RTL）的文字在混合上下文中可能導致奇怪的渲染（取決於使用的軟體），特別是與運算子混合時。這不應阻礙穩定化，但我們認為有必要明確提出。未來的 RFC（最好由使用 RTL 的社群提出）可能會嘗試改善此情況（例如在特定上下文中允許雙向控制字元）。


[PEP 3131]: https://www.python.org/dev/peps/pep-3131/
[UAX31]: http://www.unicode.org/reports/tr31/
[UAX15]: https://www.unicode.org/reports/tr15/
[TR31Alternative]: http://unicode.org/reports/tr31/#Alternative_Identifier_Syntax
[TR31Layout]: https://www.unicode.org/reports/tr31/#Layout_and_Format_Control_Characters
[TR39Confusable]: https://www.unicode.org/reports/tr39/#Confusable_Detection
[TR39Restriction]: https://www.unicode.org/reports/tr39/#Restriction_Level_Detection
[C++]: https://en.cppreference.com/w/cpp/language/identifiers
[Julia Unicode PR]: https://github.com/JuliaLang/julia/pull/19464
[Java]: https://docs.oracle.com/javase/specs/jls/se10/html/jls-3.html#jls-3.8
[JavaScript]: http://www.ecma-international.org/ecma-262/6.0/#sec-names-and-keywords
[Go]: https://golang.org/ref/spec#Identifiers
[Composed characters]: https://en.wikipedia.org/wiki/Precomposed_character
[RFC 0430]: http://rust-lang.github.io/rfcs/0430-finalizing-naming-conventions.html
[TR39Allowed]: https://www.unicode.org/reports/tr39/#General_Security_Profile
[TR39RestrictionLevel]: https://www.unicode.org/reports/tr39/#Restriction_Level_Detection
[unicode-set-confusables]: https://unicode.org/cldr/utility/list-unicodeset.jsp?a=%5B%5B%3AIdentifier_Status%3DAllowed%3A%5D%26%5B%3AXID_Continue%3DYes%3A%5D%26%5B%3AConfusable_MA%3A%5D%5D&g=&i=Confusable_MA%2CScript_Extensions
[unicode-set-allowed]: https://unicode.org/cldr/utility/list-unicodeset.jsp?a=%5B%5B%3AIdentifier_Status%3DAllowed%3A%5D%26%5B%3AXID_Continue%3DYes%3A%5D%5D&g=&i=Script_Extensions
