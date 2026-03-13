> 本文為 [RFC 1644](https://rust-lang.github.io/rfcs/1644-default-and-expanded-rustc-errors.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `default_and_expanded_errors_for_rustc`
- Start Date: 2016-06-07
- RFC PR: [rust-lang/rfcs#1644](https://github.com/rust-lang/rfcs/pull/1644)
- Rust Issue: [rust-lang/rust#34826](https://github.com/rust-lang/rust/issues/34826)
              [rust-lang/rust#34827](https://github.com/rust-lang/rust/issues/34827)

## 摘要

本 RFC 提議更新 rustc 的錯誤回報機制。其重點在於改變 Rust 錯誤訊息的格式，並改進 `--explain` 功能，使其更聚焦於使用者的程式碼。最終目標是讓錯誤訊息和說明文字更易於閱讀，對新使用者更加友善，同時仍能幫助 Rust 開發者盡快修復錯誤。我們預計在本 RFC 之後跟進一份補充 RFC，提供錯誤訊息和說明文字的寫作風格指南，著重於可讀性和教育性。

## 動機

### 預設錯誤格式

Rust 在程式語言的版圖中提供了獨特的價值主張，部分原因在於它將所有權和借用等概念編碼化。由於這些概念是 Rust 獨有的，讓學習曲線盡可能平滑就顯得至關重要。而降低學習曲線最重要的工具之一，就是提供優秀的錯誤訊息，讓這些概念不再令人望而生畏，並在程式設計師的程式碼脈絡中幫助「講述」這些概念的意義。

[文字版本]
```
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:29:22: 29:30 error: cannot borrow `foo.bar1` as mutable more than once at a time [E0499]
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:29     let _bar2 = &mut foo.bar1;
                                                                                         ^~~~~~~~
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:29:22: 29:30 help: run `rustc --explain E0499` to see a detailed explanation
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:28:21: 28:29 note: previous borrow of `foo.bar1` occurs here; the mutable borrow prevents subsequent moves, borrows, or modification of `foo.bar1` until the borrow ends
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:28     let bar1 = &mut foo.bar1;
                                                                                        ^~~~~~~~
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:31:2: 31:2 note: previous borrow ends here
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:26 fn borrow_same_field_twice_mut_mut() {
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:27     let mut foo = make_foo();
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:28     let bar1 = &mut foo.bar1;
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:29     let _bar2 = &mut foo.bar1;
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:30     *bar1;
src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:31 }
                                                                    ^
```

[圖片版本]
![新錯誤流程的圖片](http://www.jonathanturner.org/images/old_errors_3.png)

*當前編譯器中借用檢查錯誤的範例*

儘管在當前錯誤訊息上已投入了大量時間，但它們存在幾個缺陷，使其難以使用。具體而言，當前的錯誤格式：

* 在左側重複顯示檔案位置。這沒有提供任何額外資訊，反而使錯誤更難閱讀。
* 通常以亂序列印關於各行的訊息。這使開發者難以瞥一眼錯誤就明白為何發生該錯誤。
* 缺乏各錯誤之間清晰的視覺分隔。隨著錯誤越來越多，越來越難以區分它們。
* 使用技術術語，對於可能不熟悉編譯器術語或 Rust 特定術語的新使用者來說相當困難。

本 RFC 詳細說明了一種重新設計的錯誤格式，更加專注於程式設計師所寫的原始碼。此格式通過消除雜訊、遵循更自然的幫助訊息順序，並利用顏色標記標籤來將使用者指向錯誤的「是什麼」和「為什麼」，從而解決上述問題。以下您可以看到同樣的錯誤，這次採用提議的格式：

[文字版本]
```
error[E0499]: cannot borrow `foo.bar1` as mutable more than once at a time
  --> src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:29:22
   |
28 |      let bar1 = &mut foo.bar1;
   |                      -------- first mutable borrow occurs here
29 |      let _bar2 = &mut foo.bar1;
   |                       ^^^^^^^^ second mutable borrow occurs here
30 |      *bar1;
31 |  }
   |  - first borrow ends here
```

[圖片版本]

<a href="http://www.jonathanturner.org/images/new_errors_3.png"><img src="http://www.jonathanturner.org/images/new_errors_3.png" height="200" width="750" ></a>

*提議格式中同一借用檢查錯誤的範例*

### 擴展錯誤格式（修訂後的 --explain）

Elm 等語言已展示了，若將類似我們 `--explain` 的說明文字與使用者的程式碼結合，錯誤訊息作為教育工具可以有多有效。如前所述，Rust 易於使用至關重要，尤其是因為它引入了相當多使用者可能不熟悉的概念。即使是有經驗的使用者，在遇到不熟悉的訊息時，也可能需要偶爾使用 `--explain` 文字。

雖然我們今天已有 `--explain` 文字，但它使用通用範例，需要使用者在腦海中將給定範例轉換成適合其特定情況的內容。

```
You tried to move out of a value which was borrowed. Erroneous code example:

use std::cell::RefCell;

struct TheDarkKnight;

impl TheDarkKnight {
    fn nothing_is_true(self) {}
}
...
```

*當前 --explain 的範例（顯示 E0507）*

為了幫助使用者，本 RFC 提議一種新的 `--explain errors` 模式。這種新模式是更豐富的文字錯誤回報模式，提供額外的說明以幫助更好地理解編譯器訊息。最終結果是一種更豐富的、按需提供的錯誤回報風格。

```
error: cannot move out of borrowed content
   --> /Users/jturner/Source/errors/borrowck-move-out-of-vec-tail.rs:30:17

I'm trying to track the ownership of the contents of `tail`, which is borrowed, through this match
statement:

29  |              match tail {

In this match, you use an expression of the form [...]. When you do this, it's like you are opening
up the `tail` value and taking out its contents. Because `tail` is borrowed, you can't safely move
the contents.

30  |                  [Foo { string: aa },
    |                                 ^^ cannot move out of borrowed content

You can avoid moving the contents out by working with each part using a reference rather than a
move. A naive fix might look this:

30  |                  [Foo { string: ref aa },

```

## 詳細設計

本 RFC 分為兩個部分：錯誤訊息的格式，以及擴展錯誤訊息的格式（使用 `--explain errors`）。

### 錯誤訊息格式

該提案採用更輕量的錯誤格式，專注於使用者所寫的程式碼。幫助理解錯誤發生原因的訊息以標籤形式顯示在原始碼上。這種新格式的目標是：

* 創建視覺上易於解析的內容
* 移除噪音/不必要的資訊
* 以一種適合新開發者、入門後階段和有經驗開發者的方式呈現資訊，無需特殊配置
* 從 Elm 以及 Dybuk 和其他已改進 Rust 類型錯誤的系統汲取靈感

為了實現這一點，提議的設計需要滿足多項約束，以確保結果在各種終端機上具有最大的彈性：

* 並排的多個錯誤應該清晰分隔，不應混在一起。
* 每條錯誤訊息應將目光引導至錯誤發生處，並提供足夠的上下文以理解錯誤發生的原因。
* 每個錯誤應有一個「標頭」部分，在視覺上與程式碼部分明顯區分。
* 程式碼應在視覺上與文字和其他錯誤訊息區分開來。這使開發者能立即識別其程式碼。
* 不使用顏色時，錯誤訊息應同樣可讀（例如，對於使用黑白終端機的使用者、色覺障礙的讀者、我們無法預測的奇特顏色主題，或只是關閉了顏色的人）
* 謹慎使用「ASCII 藝術」並避免 Unicode。改為尋找能在最廣泛終端機上運作的簡潔資訊顯示方式。我們預期 IDE 未來可能允許更圖形化的錯誤展示。
* 盡可能在原始碼本身上使用標籤，而不是在末尾使用句子形式的「注意」
* 保持 filename:line 易於辨識，方便使用允許點擊錯誤的編輯器的使用者

#### 標頭

```
error[E0499]: cannot borrow `foo.bar1` as mutable more than once at a time
  --> src/test/compile-fail/borrowck/borrowck-borrow-from-owned-ptr.rs:29:22
```

標頭仍然服務於原有目的，即了解：a) 是警告還是錯誤，b) 警告/錯誤的文字，以及 c) 此警告/錯誤的位置。我們保留錯誤代碼，現在作為錯誤指示符的一部分，作為幫助改善搜尋結果的方式。

#### 行號欄

```
   |
28 |
   |
29 |
   |
30 |
31 |
   |
```

行號欄讓您知道錯誤在檔案中的發生位置。因為我們只顯示對給定錯誤/警告有意義的行，所以如果行沒有被標注為訊息的一部分，我們會省略這些行（我們目前使用在一行未標注行後省略的啟發式方法）。

受 Dybuk 和 Elm 的啟發，行號通過「牆」分隔，即由管道字元（`|`）組成的分隔符，以便一眼就能清楚區分什麼是行號，什麼是原始碼。

由於「牆」也形成了一種在視覺上分隔各個錯誤的方式，我們提議擴展此概念，使其也支援無位置標記的注意事項和提示。例如：

```
92 |         config.target_dir(&pkg)
   |                           ^^^^ expected `core::workspace::Workspace`, found `core::package::Package`
   = note: expected type `&core::workspace::Workspace<'_>`
   = note:    found type `&core::package::Package`
```
#### 原始碼區域

```
      let bar1 = &mut foo.bar1;
                      -------- first mutable borrow occurs here
      let _bar2 = &mut foo.bar1;
                       ^^^^^^^^ second mutable borrow occurs here
      *bar1;
  }
  - first borrow ends here
```

原始碼區域顯示錯誤/警告相關的原始碼。原始碼按其在原始碼檔案中出現的順序排列，讓使用者能夠將訊息對應到他們所寫的原始碼。

程式碼的關鍵部分被標記訊息，以幫助使用者理解該訊息。

主要標籤是與主要警告/錯誤相關聯的標籤。它解釋了編譯器訊息的**是什麼**。閱讀它，使用者可以開始理解錯誤或警告的根本原因。此標籤的顏色與訊息的嚴重級別相匹配（警告為黃色，錯誤為紅色），並使用 `^^^` 底線。

次要標籤幫助理解錯誤，使用藍色文字和 `---` 底線。這些標籤解釋了編譯器訊息的**為什麼**。您可以在上述訊息中看到一個這樣的例子，次要標籤解釋了已有另一個借用正在進行。在另一個例子中，我們看到主要和次要標籤如何共同作用，講述錯誤發生的完整故事。

主要和次要標籤合在一起，在訊息中創造了一種「流程」。訊息中的流程讓使用者瞥一眼彩色標籤，就能快速形成如何正確更新程式碼的合理猜測。

注意：我們將在後續的風格 RFC 中更多地討論關於措辭的額外風格指南，以幫助創造流程。

### 擴展錯誤訊息

目前，`--explain` 文字專注於錯誤代碼。您使用 `--explain <錯誤代碼>` 呼叫編譯器，並收到對導致該編號錯誤原因的詳細描述。結果訊息可能很有用，但它使用通用的範例程式碼，使其感覺與使用者的程式碼脫節。

我們提議增加一種新的 `--explain errors` 模式。通過將此傳遞給編譯器（或 cargo），編譯器將切換到擴展錯誤格式，該格式將使用者在預設訊息中看到的相同原始碼和標籤資訊與更多說明文字結合在一起。

```
error: cannot move out of borrowed content
   --> /Users/jturner/Source/errors/borrowck-move-out-of-vec-tail.rs:30:17

I'm trying to track the ownership of the contents of `tail`, which is borrowed, through this match
statement:

29  |              match tail {

In this match, you use an expression of the form [...]. When you do this, it's like you are opening
up the `tail` value and taking out its contents. Because `tail` is borrowed, you can't safely move
the contents.

30  |                  [Foo { string: aa },
    |                                 ^^ cannot move out of borrowed content

You can avoid moving the contents out by working with each part using a reference rather than a
move. A naive fix might look this:

30  |                  [Foo { string: ref aa },
```

*擴展錯誤訊息的範例*

擴展錯誤訊息實際上成為一個模板。模板的文字是更詳細解釋訊息的教育性文字。然後使用預設模式中列印的同一編譯器訊息中的原始碼行、標籤和位置標記來填充模板。這讓訊息撰寫者可以在擴展文字中適當地呼叫每個標籤或位置標記。

也可以添加在預設錯誤模式中不一定顯示但在擴展錯誤格式中可用的額外標籤。這給了說明文字撰寫者最大的彈性，而不影響預設訊息的可讀性。我目前正在原型設計這種模板化在實踐中如何運作的實作。

### 整合在一起

最後，我們提議將最終的錯誤訊息：

```
error: aborting due to 2 previous errors
```

改為通知使用者此功能的存在：

```
note: compile failed due to 2 errors. You can compile again with `--explain errors` for more information
```

## 缺點

錯誤格式的改變可能影響與其他工具的整合。例如，使用簡單正則表達式來偵測錯誤的 IDE 需要更新以支援新格式。這需要時間和社群協調。

雖然新的錯誤格式有很多優點，但某些錯誤可能會感覺被「硬塞進」其中，即使在仔細選擇次要標籤之後，仍可能無法像原始格式那樣讀起來流暢。

更新錯誤和說明文字到提議格式需要相當多的工作量。

## 替代方案

與其使用提議的錯誤格式，我們可以只提供本 RFC 中提議的詳細 `--explain` 風格。像 [John Carmack](https://twitter.com/ID_AA_Carmack/status/735197548034412546) 這樣受人尊敬的程式設計師已讚揚了 Elm 的錯誤格式。

```
Detected errors in 1 module.

-- TYPE MISMATCH ---------------------------------------------------------------
The right argument of (+) is causing a type mismatch.

25|       model + "1"
                  ^^^
(+) is expecting the right argument to be a:

    number

But the right argument is:

    String

Hint: To append strings in Elm, you need to use the (++) operator, not (+).
<http://package.elm-lang.org/packages/elm-lang/core/latest/Basics#++>

Hint: I always figure out the type of the left argument first and if it is acceptable on its own, I
assume it is "correct" in subsequent checks. So the problem may actually be in how the left and
right arguments interact.
```

*Elm 錯誤的範例*

在開發本 RFC 的過程中，我們對兩種風格都進行了試驗。Elm 的錯誤格式作為教育工具非常出色，我們希望在 Rust 中借鑒其風格。然而，對於日常工作而言，我們更傾向於一種更重視快速引導使用者了解錯誤是什麼以及為什麼發生的錯誤格式，並通過 `--explain` 在使用者需要時提供更豐富的說明。

## 穩定化

目前，這種新的 Rust 錯誤格式可以在 nightly 上通過 `export RUST_NEW_ERROR_FORMAT=true` 環境變數使用。最終，這應該成為預設值。為了達到這一目標，我們需要確保新的錯誤格式在實踐中確實優於現有格式。

我們也尚未實作擴展錯誤格式。這種格式在我們探索和穩定化它的過程中也將受到其自己的旗標的控制。由於這裡相對成熟度的差異，預設錯誤訊息在成為預設之前將在一個週期內隱藏在旗標後面。擴展錯誤格式將被實作，並將發布後續 RFC 描述其設計。這將開始其穩定化期，之後它也將被啟用。

我們如何衡量錯誤訊息的可讀性？本 RFC 詳細說明了一個關於什麼會改善當前狀態的有根據的猜測，但沒有展示任何衡量成功的方法。

同樣，雖然我們中的一些人一直在試用這些錯誤，但我們不知道長期使用的感受如何。例如，過一段時間後，顏色的使用是否會感覺過度？我們總是可以隨時更新錯誤，但如果可能的話，盡早發現問題會更有幫助。

## 未解決的問題

有幾個未解決的問題：
* 依賴模式配對編譯器輸出的編輯器需要更新。如何最好地過渡到使用新錯誤是一個開放性問題。目前正在進行關於標準化 JSON 輸出的討論，這也可以被使用。
* 是否可以在沒有「彩虹問題」的情況下顯示額外的錯誤注意事項，即過多的顏色和粗體導致錯誤的可讀性降低？
