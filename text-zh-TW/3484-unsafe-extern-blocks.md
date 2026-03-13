> 本文為 [RFC 3484](https://rust-lang.github.io/rfcs/3484-unsafe-extern-blocks.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `unsafe_extern`
- Start Date: 2023-05-23
- RFC PR: [rust-lang/rfcs#3484](https://github.com/rust-lang/rfcs/pull/3484)
- Tracking Issue: [rust-lang/rust#123743](https://github.com/rust-lang/rust/issues/123743)

## 摘要
[summary]: #summary

宣告 `extern` 區塊是不安全的。從 Rust 2024 版次開始，所有 `extern` 區塊都必須標記為 `unsafe`。在所有版次中，`unsafe extern` 區塊內的項目可以標記為安全使用。

## 動機
[motivation]: #motivation

當我們在 `extern` 區塊中宣告項目的簽名時，我們是在向編譯器斷言這些宣告是正確的。編譯器本身無法驗證這些斷言。如果我們宣告的簽名實際上不正確，使用這些項目可能會導致未定義行為。*不合理地*期望*呼叫者*（在函式項目的情況下）必須證明簽名是有效的。相反，確保 `extern` 區塊內所有簽名正確性的責任在於撰寫該區塊的人。

由於這項證明義務必須在 `extern` 區塊的位置履行，且編譯器無法檢查此證明，這意味著 `extern` 區塊是*不安全的*。因此，我們希望用 `unsafe` 關鍵字標記這些區塊，並對它們觸發 `unsafe_code` lint。

透過釐清這項證明義務的歸屬，我們現在可以允許在 `unsafe extern` 區塊中宣告可從*安全*程式碼直接使用的項目。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

Rust 程式碼可以使用來自外部程式碼的函式和靜態變數。這些外部項目的型別簽名必須由程式設計師在 `extern` 區塊中提供。這些區塊必須包含正確的簽名以避免未定義行為。Rust 編譯器無法檢查這些區塊中簽名的正確性，因此撰寫這些區塊是*不安全的*。

`extern` 區塊可以放置在任何允許函式宣告的位置。

- 在 >= 2024 的版次中，你*必須*將所有 `extern` 區塊寫為 `unsafe extern`。
- 在 < 2024 的版次中，你*可以*寫 `unsafe extern`，也可以不帶 `unsafe` 關鍵字撰寫 `extern` 區塊。不帶 `unsafe` 關鍵字撰寫 `extern` 區塊僅為相容性而保留，最終將產生警告。
- 在所有版次中，使用 `unsafe extern` 會觸發 `unsafe_code` lint。

`extern` 區塊內包含零個或多個外部函式及/或外部靜態變數的宣告。extern 函式使用 `;`（分號）而非函式主體來宣告（類似於 trait 的方法）。extern 靜態值也使用 `;`（分號）而非運算式來宣告（類似於 trait 的關聯常數）。在這兩種情況下，實際的函式主體或值由某個外部來源提供。

`unsafe extern` 區塊內的宣告*可以*用 `safe` 或 `unsafe` 來標註其簽名。如果區塊內的簽名未被標註，則假定為 `unsafe`。`safe` 關鍵字是上下文關鍵字，目前僅允許在 `extern` 區塊內使用。

如果 `extern` 區塊在較舊的版次中未使用 `unsafe` 關鍵字，項目宣告*不可以*指定 `safe` 或 `unsafe`。程式碼必須更新為 `unsafe extern` 才能進行 `safe` 項目宣告。

```rust
unsafe extern {
    // sqrt (from libm) may be called with any `f64`
    pub safe fn sqrt(x: f64) -> f64;

    // strlen (from libc) requires a valid pointer,
    // so we mark it as being an unsafe fn
    pub unsafe fn strlen(p: *const c_char) -> usize;

    // this function doesn't say safe or unsafe, so it defaults to unsafe
    pub fn free(p: *mut core::ffi::c_void);

    pub safe static IMPORTANT_BYTES: [u8; 256];

    pub safe static LINES: SyncUnsafeCell<i32>;
}
```

一旦經過不安全地宣告，`unsafe extern` 區塊中的 `safe` 項目便可直接從安全的 Rust 程式碼中使用。確保簽名正確的不安全義務由宣告該項目簽名的區塊來承擔。

當一個項目被宣告為 `unsafe` 時，如同 Rust 中的慣例，這意味著呼叫者（或一般而言，使用者）可能需要維護某些未經檢查的義務以防止未定義行為，因此該項目只能在 `unsafe` 區塊中使用。然而，`extern` 區塊（而非呼叫者或其他使用者）仍然負責確保該項目的簽名是正確的。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

語言的文法更新如下：

- >= 2024 的版次*必須*在所有 `extern` 區塊前加上 `unsafe`。
- < 2024 的版次*應該*在 `extern` 區塊前加上 `unsafe`；當缺少 `unsafe` 時，最終會產生一個預設為警告的相容性 lint。

本 RFC 以下列內容取代 Rust Reference 中 [external blocks][] 章節的 *["functions"][]* 與 *["statics"][]* 節：

["functions"]: https://doc.rust-lang.org/nightly/reference/items/external-blocks.html#functions
["statics"]: https://doc.rust-lang.org/nightly/reference/items/external-blocks.html#statics
[external blocks]: https://doc.rust-lang.org/nightly/reference/items/external-blocks.html

### 函式

外部區塊中的函式宣告方式與其他 Rust 函式相同，但不得有函式主體，而是以分號結尾。參數中不允許使用 pattern，只能使用 `IDENTIFIER` 或 `_`（底線）。不允許使用 `const`、`async` 和 `extern` 函式修飾符。如果呼叫該函式是不安全的，則應使用 `unsafe` 修飾符。如果呼叫該函式是安全的，則應使用 `safe` 修飾符（上下文關鍵字）。未以 `unsafe` 或 `safe` 修飾的函式假定為 `unsafe`。

如果在 Rust 中宣告的函式簽名與在外部程式碼中宣告的函式簽名不相容，則產生的程式行為可能是未定義行為。

外部區塊中的函式可由 Rust 程式碼呼叫，就像在 Rust 中定義的函式一樣。Rust 編譯器會在呼叫時自動使用正確的外部 ABI。

當強制轉換為函式指標時，在 extern 區塊中宣告的函式型別為：

```rust
extern "abi" for<'l1, ..., 'lm> fn(A1, ..., An) -> R
```
其中 `'l1`, ..., `'lm` 是其生命週期參數，`A1`, ..., `An` 是其參數的宣告型別，`R` 是宣告的回傳型別。

### 靜態變數

外部區塊中的靜態變數宣告方式與外部區塊外的靜態變數相同，但沒有初始化值的運算式。如果存取該靜態變數是不安全的，則應使用 `unsafe` 修飾符。如果存取該靜態變數是安全的（且不可變），則應使用 `safe` 修飾符（上下文關鍵字）。未以 `unsafe` 或 `safe` 修飾的靜態變數假定為 `unsafe`。

extern 靜態變數可以是不可變的或可變的，就像外部區塊外的靜態變數一樣。不可變靜態變數必須在任何 Rust 程式碼執行之前初始化。僅在 Rust 程式碼讀取之前初始化是不夠的。可變的 extern 靜態變數存取時始終是 `unsafe` 的，與 Rust 的可變靜態變數相同，因此不可以用 `safe` 修飾符標記。

## 缺點
[drawbacks]: #drawbacks

此變更會造成一些程式碼異動。希望允許人們安全地呼叫某些外部函式能彌補這一點。

## 替代方案
[alternatives]: #alternatives

### 不在 `extern` 前加 `unsafe`

有人可能會問，為什麼不允許 `extern` 區塊中的每個項目都加上 `safe` 或 `unsafe` 前綴，但不在 `extern` 前加 `unsafe`？例如：

```rust
extern {
    pub safe fn sqrt(x: f64) -> f64;
    pub unsafe fn strlen(p: *const c_char) -> usize;
}
```

問題在於：程式設計師斷言這些簽名是正確的，但編譯器無法檢查此斷言。人類必須確保這些是正確的，如果沒有做到，呼叫這些函式中的任何一個——即使是標記為 `safe` 的那個——都可能導致未定義行為。

在 Rust 中，我們使用 `unsafe { .. }`（以及根據 [RFC 3325][]，`unsafe(..)`）來表示其中封裝的內容必須由程式設計師證明正確以避免未定義行為。本 RFC 將此模式延伸至 `extern` 區塊。

[RFC 3325]: https://github.com/rust-lang/rfcs/pull/3325

### 不在 `extern` 前加 `unsafe` 且僅支援 `unsafe` 項目

有人可能會問，為什麼不在 `extern` 區塊中僅支援 `unsafe` 項目，然後就不要求這些區塊被標記為 `unsafe`？例如：

```rust
extern {
    pub unsafe fn sqrt(x: f64) -> f64;
    pub unsafe fn strlen(p: *const c_char) -> usize;
}
```

有人可能會認為，既然呼叫這些函式中的任何一個都必須使用 `unsafe { .. }` 區塊，這樣就可以了。

這有兩個問題。

第一，我們必須思考*誰*負責履行確保這些簽名正確的義務。呼叫這些函式的*呼叫者*有責任確保簽名是正確的嗎？這似乎不合理。因此，即使呼叫者必須撰寫 `unsafe { .. }` 來呼叫這些函式，這也暗示著 `extern` *本身*應該以某種方式標記或包裹在 `unsafe` 中。

第二，不允許項目被標記為 `safe` 會移除本 RFC 為使用者提供的一個關鍵實質*好處*。這將降低做出此變更的動機。

### 僅在 `extern` 前加 `safe` 或 `unsafe`

有人可能會問，為什麼不*僅*在 `extern` 前加 `safe` 或 `unsafe`？例如：

```rust
safe extern {
    pub fn sqrt(x: f64) -> f64;
}
unsafe extern {
    pub fn strlen(p: *const c_char) -> usize;
}
```

如前兩節所述，問題在於撰寫 `extern` 區塊的人必須履行一項未經檢查的義務來證明簽名是正確的。即使對於 `sqrt` 函式，程式設計師也必須證明這一點。本 RFC 的目的之一是用 `unsafe` 標記此義務。此變體方案將無法做到這一點。

### 將 `extern` 包裹在 `unsafe { .. }` 中

從語意上來說，我們試圖表達的內容可能最精確地由以下語法表示：

```rust
unsafe { extern {
    pub safe fn sqrt(x: f64) -> f64;
    pub unsafe fn strlen(p: *const c_char) -> usize;
}}
```

然而，我們目前不支援在項目層級使用 `unsafe { .. }` 區塊，且額外的大括號和縮排在這裡顯得不太理想。可以將 `unsafe extern { .. }` 正好理解為上述形式，但省略了大括號。

### 不新增 `safe` 上下文關鍵字，翻轉預設值

有人可能會問，為什麼要加入 `safe` 上下文關鍵字？為什麼不直接*假設*在 `unsafe extern` 區塊中未標記為 `unsafe` 的項目實際上是安全可呼叫的（就像 Rust 中其他地方一樣）？例如：

```rust
unsafe extern {
    pub fn sqrt(x: f64) -> f64; // Safe to call.
    pub unsafe fn strlen(p: *const c_char) -> usize;
}
```

這實際上是最初的提案。我們最終沒有採用此方案的原因是為了減少使用者會經歷的異動，並使過渡更加漸進。

考慮到今天所有的 `extern` 區塊看起來像這樣：

```rust
extern {
    pub fn sqrt(x: f64) -> f64; // Unsafe to call.
    pub fn strlen(p: *const c_char) -> usize; // Unsafe to call.
    // Many more items follow...
}
```

我們希望使用者能夠僅修改一行就採用新語法，例如：

```rust
unsafe extern { // <--- We added `unsafe` here.
    pub fn sqrt(x: f64) -> f64; // Unsafe to call.
    pub fn strlen(p: *const c_char) -> usize; // Unsafe to call.
    // Many more items follow...
}
```

如果我們讓寫 `unsafe extern` 翻轉預設值，使每個項目都變為安全可呼叫，那麼使用者在做出此變更時，將不得不同時檢查每個項目以確定它是否應該是安全可呼叫的（或者，至少必須保守地為每個項目加上 `unsafe`）。我們希望避免這種情況。

不過，使用者可以從此變更中獲得即時的*好處*，因為使用者現在可以*漸進地*標記項目為安全可呼叫，例如：

```rust
unsafe extern {
    pub safe fn sqrt(x: f64) -> f64; // <--- We added `safe` here.
    pub fn strlen(p: *const c_char) -> usize; // Unsafe to call.
    // Many more items follow...
}
```

我們可能會在之後的版次中決定切換預設值，從而使 `safe` 上下文關鍵字變得多餘——也可能不會。無論如何，新增 `safe` 關鍵字使遷移更加直觀，同時為使用者提供價值，並更好地指出使用者必須在哪裡向編譯器做出正確性斷言。

### 不新增 `safe` 上下文關鍵字，保持預設值

有人可能會問，為什麼不允許但不要求 `unsafe extern` 區塊中的項目加上 `unsafe` 前綴，但不支援加上 `safe` 前綴，並將未加前綴的項目視為 `unsafe`？例如：

```rust
unsafe extern {
    pub fn sqrt(x: f64) -> f64; // Unsafe to call.
    pub unsafe fn strlen(p: *const c_char) -> usize;
}
```

這樣做將消除本 RFC 的一個關鍵實質好處，即允許使用者表達在 `unsafe extern` 區塊中宣告的項目實際上可以在安全程式碼中直接使用。

雖然我們可以在之後的版次中翻轉預設值使項目變為安全可呼叫，但只有在足夠多的程式碼已經遷移的情況下才能這樣做。但在此期間，我們會要求使用者接受遷移至此語法的異動而不獲得任何好處。這似乎是一種循環依賴，因此我們選擇不這樣做。

### 要求所有項目都標記為 `safe` 或 `unsafe`

有人可能會問，為什麼不要求 `unsafe extern` 區塊中的所有項目都標記為 `safe` 或 `unsafe`，而是讓它成為可選的？或者，有人可能會問，為什麼不*僅*允許項目標記為 `unsafe` 並*要求*所有項目都標記 `unsafe`？

如上一節所述，這樣做會導致更差的使用者遷移體驗，因此我們選擇不這樣做。

### 等到我們切換到 `safe { .. }` 區塊

有人可能會問，為什麼不等到我們將語言切換為使用 `safe { .. }` 而非 `unsafe { .. }` 區塊後，再配合本 RFC 一起做？

問題在於目前沒有進行此切換的計劃。等待一個可能發生也可能不發生——且無論如何不會很快發生——的可能性來改進語言，通常不是好的計劃。

### 使用 `trusted` 作為上下文關鍵字

有人可能會問，為什麼不使用 `trusted` 而非 `safe` 作為上下文關鍵字？例如：

```rust
unsafe extern {
    pub trusted fn sqrt(x: f64) -> f64; // Safe to call.
    pub unsafe fn strlen(p: *const c_char) -> usize;
}
```

Rust 語言已經有對「safe」和「unsafe」的既定語意。如果我們要引入一個獨立的「trusted」概念，那需要成為一個更大計劃的一部分。目前這樣的計劃尚未以任何具體形式存在，也不清楚任何相關計劃是否能達成共識。等待那種可能性來在此處交付價值似乎是個不好的計劃。

如果我們之後決定（例如）用 `trusted { .. }` 取代所有 `unsafe { .. }` 的使用，在那次遷移中將需要變更大量程式碼。作為其中一部分，將 `safe fn` 改為 `trusted fn`（如本 RFC 所要求的）似乎不會使該遷移顯著更痛苦。

### 也為 `extern` 區塊觸發 `unsafe_code` lint

本 RFC 指定 `unsafe_code` lint 會為 `unsafe extern` 觸發，但不會為 `extern` 區塊觸發。有人可能會問，為什麼不也為 `extern` 區塊觸發此 lint？

這樣做的問題在於它可能在現有版次上產生大量噪音。我們在擴展現有 lint 的含義時很謹慎，不會為現有版次上的現有程式碼製造太多噪音，而這樣做——至少是立即這樣做——可能違反此原則。

當然，在將程式碼遷移到*新*版次時，人們會將 `extern` 改為 `unsafe extern`，因此如果這些人同時特別提高了 `unsafe_code` lint 的嚴重性（該 lint 預設設定為 `allow`）且有現在必須標記為 `unsafe` 的 `extern` 區塊，他們將看到此 lint。這是此變更的意圖，因為我們在釐清撰寫 `unsafe extern` 區塊的人有責任證明其正確性以確保健全性，這使得此程式碼是*不安全的*。

## 問題與回答
[q-and-a]: #q-and-a

### 為什麼我們要將 `extern` 區塊標記為 `unsafe`？

在*安全的* Rust 中，我們希望編譯器能*證明*所有程式碼是*健全的*，因此不會展現未定義行為。然而，對於某些事情，編譯器在沒有程式設計師的幫助下無法完成此證明。當程式設計師必須做出編譯器無法檢查的斷言以保持健全性時，我們稱之為*不安全的* Rust。我們使用 `unsafe` 關鍵字來指定程式設計師有此證明義務的位置。

過去，`extern` 區塊一直是此規則的例外。程式設計師被要求證明這些區塊是正確的，而編譯器無法檢查這一點，但我們尚未想到要在這裡撰寫 `unsafe`。本 RFC 填補了這個缺口。

### 新增此功能是否會破壞人們在現有版次上的既有程式碼？

不會。Rust 有在 [RFC 1122][] 中概述的穩定性保證。新增此功能不會在更新到較新版本的 Rust 編譯器時破壞任何現有版次上的既有程式碼。

[RFC 1122]: https://github.com/rust-lang/rfcs/pull/1122

### 未標記 `unsafe extern` 的 `extern` 區塊是否會觸發 `unsafe_code` lint？

不會。本 RFC 指定 `unsafe extern` 區塊會觸發此 lint。目前生態系統中不存在此類區塊，因此擁有 `#![forbid(unsafe_code)]` 的人只會在將區塊從 `extern` 切換為 `unsafe extern` 時才會新遇到此 lint。

### 本 RFC 是否要求 `unsafe extern` 區塊中的所有項目都標記為 `safe` 或 `unsafe`？

不要求。本 RFC 允許 `unsafe extern` 區塊中的項目不被標記為 `safe` 或 `unsafe`。未以任何方式標記的項目假定為 `unsafe`。

### #46188 的情況是什麼？

目前，帶有不正確簽名的 `extern` 區塊可能導致程式展現未定義行為，即使該區塊中的項目都未被 Rust 程式碼使用。參見例如 [#46188][]。

最初，這種未定義行為的可能性是本 RFC 的動機之一。然而，我們可能可以透過其他方式解決此問題，因此我們重新起草了本 RFC 以排除此動機。

本 RFC 的核心動機是釐清撰寫 `extern` 區塊的人有責任證明其中簽名的正確性，且編譯器無法檢查此證明。

[#46188]: https://github.com/rust-lang/rust/issues/46188

## 未來可能性
[future-possibilities]: #future-possibilities

### 與 extern types 的互動

如果我們之後接受 [RFC 3396][]（「Extern types v2」），那將在 `extern` 區塊中引入 `type` 項目，而這些項目、本 RFC 與 `unsafe_code` lint 之間的互動將需要處理。

[RFC 3396]: https://github.com/rust-lang/rfcs/pull/3396
