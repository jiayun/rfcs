> 本文為 [RFC 0736](https://rust-lang.github.io/rfcs/0736-privacy-respecting-fru.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-26
- RFC PR: [rust-lang/rfcs#736](https://github.com/rust-lang/rfcs/pull/736)
- Rust Issue: [rust-lang/rust#21407](https://github.com/rust-lang/rust/issues/21407)

## 摘要

修改結構體字面運算式的函式式記錄更新（Functional Record Update，FRU），使其遵守結構體的隱私性規則。

## 動機

函式式記錄更新（Functional Record Update）是一種慣用寫法，可在結構體字面運算式的末尾寫上 `..<expr>`，利用 `<expr>` 作為來源，填入結構體字面中所有尚未指定的欄位。

```rust
mod foo {
    pub struct Bar { pub a: u8, pub b: String, _cannot_construct: () }

    pub fn new_bar(a: u8, b: String) -> Bar {
        Bar { a: a, b: b, _cannot_construct: () }
    }
}

fn main() {
    let bar_1 = foo::new_bar(3, format!("bar one"));

    let bar_2a = foo::Bar { b: format!("bar two"), ..bar_1 }; // FRU!

    println!("bar_1: {} bar_2a: {}", bar_1.b, bar_2a.b);

    let bar_2b = foo::Bar { a: 17, ..bar_2a };                // FRU again!

    println!("bar_1: {} bar_2b: {}", bar_1.b, bar_2b.b);
}
```

目前，函式式記錄更新會自由地移動或複製所有在結構體字面運算式中未明確提及的欄位，因此上面的程式碼能夠成功執行。

特別考慮如下的情況：

```rust
#![allow(unstable)]
extern crate alloc;
use self::foo::Secrets;
mod foo {
    use alloc;
    #[allow(raw_pointer_derive)]
    #[derive(Debug)]
    pub struct Secrets { pub a: u8, pub b: String, ptr: *mut u8 }

    pub fn make_secrets(a: u8, b: String) -> Secrets {
        let ptr = unsafe { alloc::heap::allocate(10, 1) };
        Secrets { a: a, b: b, ptr: ptr }
    }

    impl Drop for Secrets {
        fn drop(&mut self) {
            println!("because of {}, deallocating {:p}", self.b, self.ptr);
            unsafe { alloc::heap::deallocate(self.ptr, 10, 1); }
        }
    }
}

fn main() {
    let s_1 = foo::make_secrets(3, format!("ess one"));
    let s_2 = foo::Secrets { b: format!("ess two"), ..s_1 }; // FRU ...

    println!("s_1.b: {} s_2.b: {}", s_1.b, s_2.b);
    // at end of scope, ... both s_1 *and* s_2 get dropped.  Boom!
}
```

這個範例會印出以下內容（假設記憶體分配器未檢查重複釋放的情況）：

```text
s_1.b: ess one s_2.b: ess two
because of ess two, deallocating 0x7f00c182e000
because of ess one, deallocating 0x7f00c182e000
```

特別是，從閱讀模組 `foo` 的角度來看，作者似乎試圖維護一個不變量（invariant）：每個 `Secrets` 實例都擁有自己唯一的 `ptr` 值；但這個不變量被 FRU 的使用所破壞。

請注意，目前實際上沒有辦法繞過這個抽象違規問題；正如 [Issue 21407] 中所示，`Vec` 的底層儲存空間透過使用平凡的 FRU 運算式 `{ ..t }`（其中 `t: Vec<T>`）被複製到第二個 `Vec` 中。

[Issue 21407]: https://github.com/rust-lang/rust/issues/21407#issuecomment-71374092

這是由於目前的規則：函式式記錄更新會自由地移動或複製所有在結構體字面運算式中未明確提及的欄位，*無論*它們在程式碼中的那個位置是否可見（就隱私性而言）。

本 RFC 提議修改這條規則，規定使用 FRU 的結構體字面運算式實際上會展開為一個完整的結構體字面（即包含所有欄位初始化器、不使用 FRU 的結構體字面），且這個展開後的結構體字面受到隱私性限制的約束。

這樣做的主要動機是以盡可能少地改動 Rust 語言的規則、實作和特性的方式，堵住這個違反抽象封裝的漏洞。


## 詳細設計

如上所述，此處提議的修改是：使用 FRU 的結構體字面運算式實際上會展開為一個完整的結構體字面（即包含所有欄位初始化器、不使用 FRU 的結構體字面），且這個展開後的結構體字面受到隱私性限制的約束。

（另一種理解這個修改的方式是：只有當你對結構體的所有已宣告欄位都具有可見性時，才能對該結構體使用 FRU。如果有任何欄位被隱私性隱藏，那麼所有形式的結構體字面語法都不可用，包括 FRU。）

----

這樣一來，上面的 `Secrets` 範例將等效於：

```rust
#![allow(unstable)]
extern crate alloc;
use self::foo::Secrets;
mod foo {
    use alloc;
    #[allow(raw_pointer_derive)]
    #[derive(Debug)]
    pub struct Secrets { pub a: u8, pub b: String, ptr: *mut u8 }

    pub fn make_secrets(a: u8, b: String) -> Secrets {
        let ptr = unsafe { alloc::heap::allocate(10, 1) };
        Secrets { a: a, b: b, ptr: ptr }
    }

    impl Drop for Secrets {
        fn drop(&mut self) {
            println!("because of {}, deallocating {:p}", self.b, self.ptr);
            unsafe { alloc::heap::deallocate(self.ptr, 10, 1); }
        }
    }
}

fn main() {
    let s_1 = foo::make_secrets(3, format!("ess one"));
    // let s_2 = foo::Secrets { b: format!("ess two"), ..s_1 };
    // is rewritten to:
    let s_2 = foo::Secrets { b: format!("ess two"),
                             /* remainder from FRU */
                             a: s_1.a, ptr: s_1.ptr };

    println!("s_1.b: {} s_2.b: {}", s_1.b, s_2.b);
}
```

這段程式碼會被拒絕，因為 `foo::Secrets` 的欄位 `ptr` 是私有的，無法從 `fn main` 存取（無論是從 `s_1` 讀取它，還是用它來建構 `foo::Secrets` 的新實例，都不行）。

----

（雖然上面以改寫程式碼的方式描述了語言的修改，但實作不一定要走那條路。特別是，[這個 commit] 展示了一種不同的策略，僅限於 `librustc_privacy` crate 內部。）

[這個 commit]: https://github.com/pnkfelix/rust/commit/c651bac4189dc03d6a5637323b6ae02fc30e711a

----

提議的修改僅適用於結構體字面運算式。特別是，列舉結構體變體不受影響，因為其所有欄位已經隱式公開。

## 缺點

允許私有欄位透過 FRU 被移動或複製有一個使用情境，我稱之為「未來可擴展性」函式庫設計模式：這是函式庫作者告知客戶端以不感知新私有欄位添加的方式製作記錄更新副本的便利方法（至少，對於實作 `Copy` 的新私有欄位而言……）。

例如，在今日尚未採用此 RFC 提議修改的 Rust 中，使用 `Bar` 的第一個範例裡，`mod foo` 的作者可以這樣修改 `Bar`：

```rust
    pub struct Bar { pub a: u8, pub b: String, _hidden: u8 }

    pub fn new_bar(a: u8, b: String) -> Bar {
        Bar { a: a, b: b, _hidden: 17 }
    }
```

而第一個範例中 `fn main` 裡的所有程式碼仍然可以繼續執行。

此外，當結構體透過 FRU 運算式被移動（而非複製）時，即使新私有欄位未實作 `Copy`，同樣的模式也適用且有效。

然而，有一種小型的程式碼模式可以讓函式庫作者繼續保有這種未來可擴展性：將結構體分成完全 `pub` 的前端，以及一個成員是包含完全私有內容的 `pub` 後端，如下所示：

```rust
mod foo {
    pub struct Bar { pub a: u8, pub b: String, pub _hidden: BarHidden }
    pub struct BarHidden { _cannot_construct: () }
    fn new_hidden() -> BarHidden {
        BarHidden { _cannot_construct: () }
    }

    pub fn new_bar(a: u8, b: String) -> Bar {
        Bar { a: a, b: b, _hidden: new_hidden() }
    }
}

fn main() {
    let bar_1 = foo::new_bar(3, format!("bar one"));

    let bar_2a = foo::Bar { b: format!("bar two"), ..bar_1 }; // FRU!

    println!("bar_1: {} bar_2a: {}", bar_1.b, bar_2a.b);

    let bar_2b = foo::Bar { a: 17, ..bar_2a };                // FRU again!

    println!("bar_1: {} bar_2b: {}", bar_1.b, bar_2b.b);
}
```

所有原本會對 `Bar` 本身進行的隱藏修改，現在都改為對 `BarHidden` 進行。結構體 `Bar` 是完全公開的（包括那個名為 `_hidden` 的所謂隱藏欄位），因此即使在本 RFC 提議的新規則下，在所有能看到 `Bar` 型別的客戶端情境中，合法地使用 FRU 仍然可行。



## 替代方案

最重要的是：如果我們對此不採取*任何*措施，那麼像 `Vec` 這樣的標準函式庫型別和使用者自定型別都將從根本上無法執行抽象封裝。換句話說，Rust 語言將是有缺陷的。

----

glaebhoerl 和 pnkfelix 概述了一系列潛在的替代方案，包括本方案。以下是對它們的謄寫與摘要：

  1. 修改 FRU 形式 `Bar { x: new_x, y: new_y, ..old_b }`，使其以某種方式被視為消耗 `old_b`，而非移動或複製 `old_b` 中剩餘的各個欄位。

     目前尚不完全清楚這種形式的語義究竟是什麼。此外，可能沒有足夠時間在 1.0 之前妥善完成這項工作。

  2. 嘗試採用類似 [glaebhoerl 草稿 RFC] 中的資料型別與抽象型別區分方式。

[glaebhoerl 草稿 RFC]: https://raw.githubusercontent.com/glaebhoerl/rust-notes/master/my_rfcs/Distinguish%20data%20types%20from%20abstract%20types.txt

     關於這個替代方案的一個特別子注：雖然 [glaebhoerl 草稿 RFC] 提議了表示資料型別與抽象型別區分的語法形式，但我們也可以（或改為）僅根據是否存在單一非 `pub` 欄位來判斷，正如 glaebhoerl 在[此評論]中所指出的。

[此評論]: https://github.com/rust-lang/rust/issues/21407#issuecomment-71196581

    （另一個潛在的判斷準則可以是「擁有*全部*私有欄位」；請參見下方「禁止平凡 FRU 形式 Foo」條目中的相關討論。）

  3. 讓 FRU 保持其目前違反隱私性的語義，但同時將 FRU 改為型別必須選擇支援才能使用的功能。例如，設立一個內建的 `FunUpdate` 特徵，結構體必須實作它才能與 FRU 一起使用。（或者也許是一個附加到結構體項目上的屬性。）

     這種方法會給今日所有使用 FRU 的程式碼帶來負擔，因為它們都必須開始實作 `FunUpdate`。因此，對於函式庫和整個生態系統而言，實作起來並不簡單。還有哪些其他設計值得考慮？不這樣做的影響是什麼？

  4. 採用本 RFC，但添加一個內建的 `HygienicFunUpdate` 特徵，讓人可以選擇採用舊有（違反隱私性）的語義。

     雖然這顯然較為複雜，但它的優點在於具有分階段落地的策略：我們可以只採用並實作本 RFC 用於 1.0 beta 版本。`HygienicFunUpdate` 可以在未來任意時間點添加；不必在 1.0 版本中發布。

     （關於特徵為何命名為 `HygienicFunUpdate`，請參見 [Issue 21407] 的評論串。）

  5. 新增方式讓結構體項目完全選擇退出 FRU 支援，例如透過屬性。

     這看起來相當脆弱；也就是說，很容易忘記加上。

  6. 禁止平凡的 FRU 形式 `Foo { ..<expr> }`。也就是說，要使用 FRU，構造運算式中至少必須使用一個欄位。這意味著像 `Vec` 和 `HashMap` 這樣的型別不會受到此處所述的漏洞影響。

     這解決了像 `Vec` 和 `HashMap` 這類型別的漏洞，但動機章節中的 `Secrets` 範例仍然有問題；`mod foo` 函式庫的作者將需要更謹慎地編寫程式碼，確保秘密內容包含在一個所有欄位都為私有的獨立結構體中，就像上面討論的 `BarHidden` 程式碼模式一樣。

## 未解決的問題

「缺點」章節中描述的「未來可擴展性」函式庫設計模式有多重要？有多少 Cargo 套件（如果有的話）使用了它？
