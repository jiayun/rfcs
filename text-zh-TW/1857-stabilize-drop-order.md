> 本文為 [RFC 1857](https://rust-lang.github.io/rfcs/1857-stabilize-drop-order.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: stable_drop_order
- Start Date: 2017-01-19
- RFC PR: [rust-lang/rfcs#1857](https://github.com/rust-lang/rfcs/pull/1857)
- Rust Issue: [rust-lang/rust#43034](https://github.com/rust-lang/rust/issues/43034)

## Summary
[summary]: #summary

我提議將 Rust 中的釋放順序（drop order）加以規範並穩定化，而非將其視為實作細節。穩定後的釋放順序應以現行實作為基礎。這樣做既可避免造成破壞性變更，也保留了未來以可選方式引入替代釋放順序的空間。

## Motivation
[motivation]: #motivation

經過 [issue 744](https://github.com/rust-lang/rfcs/issues/744) 上的大量討論，社群對於需要穩定釋放順序已達成共識。例如，可參考[這則](https://github.com/rust-lang/rfcs/issues/744#issuecomment-231215181)及[這則](https://github.com/rust-lang/rfcs/issues/744#issuecomment-231237499)留言。

目前的釋放順序看似違反直覺（欄位以先進先出（FIFO）順序釋放，而非後進先出（LIFO）），但若要更改，必然會造成破壞性變更。近期已有程式碼因依賴未規範行為而損壞的案例（例如這篇關於[結構體欄位重新排序](https://internals.rust-lang.org/t/rolling-out-or-unrolling-struct-field-reorderings/4485)的文章）。更改釋放順序極有可能造成類似的破壞。例如，@sfackler 的這則[留言](https://github.com/rust-lang/rfcs/issues/744#issuecomment-225918642)就反映了可能產生的問題：

> 現實中的程式碼確實依賴當前的釋放順序，包括 rust-openssl，而且*沒有升級路徑*可以讓我們逆轉它。舊版函式庫在使用新版 rustc 編譯時會悄悄損壞，新版函式庫在使用舊版 rustc 編譯時也會損壞。

若要在不造成破壞的情況下引入新的釋放順序，需要解決以下問題：

* 禁止舊版編譯器（使用舊釋放順序）編譯近期的 Rust 程式碼（後者可能依賴新釋放順序）。
* 讓新版編譯器（使用新釋放順序）能夠識別舊版 Rust 程式碼（後者可能依賴舊釋放順序），並選擇：(a) 拒絕編譯；或 (b) 以舊釋放順序進行編譯。

即使不是完全不可能，這兩項要求似乎也相當難以達成。即便我們找到了滿足這些要求的方法，這種做法的複雜度也可能遠超過保留現行這個不夠直觀的釋放順序所帶來的複雜度。

最後，若真的有人對現行釋放順序感到不滿，或許仍有可能以向後相容的方式引入替代的、可選擇的釋放順序。但這不在本 RFC 的討論範圍之內。

## Detailed design
[design]: #detailed-design

此設計與目前 rustc 的實作相同，說明如下。相關行為將由執行測試（run-pass tests）加以確認。

### 元組、結構體與列舉變體

結構體欄位的釋放順序與宣告順序相同。以下列結構體為例：

```rust
struct Foo {
    bar: String,
    baz: String,
}
```

在此情況下，`bar` 將是第一個被銷毀的欄位，接著是 `baz`。

元組與元組結構體也呈現相同行為，列舉的兩種變體（結構體變體與元組變體）亦然。

請注意，在建構上述任一資料結構的過程中若發生 panic，則銷毀順序將有所不同。由於物件尚未建構完成，其欄位會被視為區域變數（以 LIFO 順序銷毀）。請參考以下範例：

```rust
let x = MyStruct {
    field1: String::new(),
    field2: String::new(),
    field3: panic!()
};
```

在此情況下，`field2` 將先被析構，`field1` 其次。這乍看之下似乎違反直覺，但若考慮到已初始化的欄位實際上是暫時變數，就說得通了。請注意，釋放順序取決於欄位在*初始化式（initializer）*中的順序，而非結構體宣告中的順序。

### 切片與 Vec

切片和向量（vector）呈現與結構體和列舉相同的行為。下列程式碼說明了這種行為，即第一個元素最先被釋放。

```rust
for x in xs { drop(x) }
```

若在建構切片或 `Vec` 的過程中發生 panic，釋放順序將會反轉（即使用 `[]` 字面值或 `vec![]` 巨集時）。請考慮以下範例：

```rust
let xs = [X, Y, panic!()];
```

此處，`Y` 將先被釋放，`X` 其次。

### 允許未規範的行為

除了上述構造之外，還有其他不需要穩定釋放順序的構造（至少目前尚未有證據表明穩定化有其必要）。`vec![expr; n]` 和閉包捕獲（closure captures）即屬此類。

以 `vec![expr; n]` 語法初始化的向量會複製（clone）`expr` 的值來填充向量。若 `clone` 發生 panic，目前已產生的值將以未規範的順序被釋放。此順序與實作細節緊密相關，穩定化的好處似乎不大。在現實場景中，很難想出複製物件的釋放順序對確保某種不變條件（invariant）至關重要的情況。此外，我們未來可能還需要修改這部分實作。

閉包捕獲也以未規範的順序釋放。目前看來，其釋放順序似乎與捕獲在閉包內被消耗的順序相近（詳情請參閱[這篇部落格文章](https://ochagavia.nl/blog/exploring-rusts-unspecified-drop-order/)）。同樣地，此順序與我們未來可能需要更改的實作緊密相關，穩定化的好處似乎不大。此外，透過閉包捕獲來強制不變條件，往好處說也只是非常危險的設計（同樣的效果可以用更不晦澀的方式達成，例如將結構體作為參數（argument）傳入）。

注意：以 `[expr; n]` 語法初始化的切片在此予以忽略，因為它們只能包含 `Copy` 型別，而這些型別無法實作 `Drop`。

## How We Teach This
[how-we-teach-this]: #how-we-teach-this

在 Rust 手冊、參考文件及其他說明文件中提及析構函式（destructor）時，也應說明實作了 `Drop` 的型別的整體情況。具體而言，若一個 `struct`/`enum` 實作了 `Drop`，則在它被釋放時，會先執行使用者的程式碼，再按照指定順序釋放所有欄位。因此，`Drop` 中的任何程式碼都必須讓欄位保持在已初始化的狀態，使其可以被釋放。若希望將欄位釋放與使用者程式碼的執行交錯進行，可以將欄位改為 `Option`，並在自訂的 `Drop` 中呼叫 `take()`（或者將型別包裝在只有單一成員的 union 中，並實作 `Drop` 以呼叫 `ptr::read()` 或類似的方法）。

同樣重要的是，應提及 `union` 型別永遠不會釋放其內容。

## Drawbacks
[drawbacks]: #drawbacks

* 這個違反直覺的釋放順序將會長期存在。

## Alternatives
[alternatives]: #alternatives

* 研究如何讓 rustc 知道特定程式所針對的語言版本。這樣就可以在不破壞現有程式碼的情況下引入新的釋放順序。
* 不管後果地引入新的釋放順序，透過執行 crater 來盡量減少破壞，並寄望一切順利。

## Unresolved questions
[unresolved]: #unresolved-questions

* 我們應如何劃定需要穩定釋放順序的構造與其他構造之間的界線？閉包捕獲的釋放順序是否應加以規範？`vec![expr; n]` 的釋放順序又如何？
