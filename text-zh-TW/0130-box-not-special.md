> 本文為 [RFC 0130](https://rust-lang.github.io/rfcs/0130-box-not-special.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-07-29
- RFC PR: [rust-lang/rfcs#130](https://github.com/rust-lang/rfcs/pull/130)
- Rust Issue: [rust-lang/rust#16094](https://github.com/rust-lang/rust/issues/16094)

## 摘要

移除借用檢查器對 `Box<T>` 的特殊處理。

## 動機

目前 `Box<T>` 型別在內部被特別處理，轉換為舊有的 `~T`。這對使用者大多是不可見的，但會在某些地方以特殊方式對待 `Box<T>` 時顯現出來。本 RFC 特別關注的是：借用檢查器在對 `Box<T>` 進行解引用時，比起依賴 `Deref` trait 的其他智慧指標，能提供更高的精確度。與其他種類的特殊處理不同，我們目前沒有如何將此行為延伸至所有智慧指標型別的計畫，因此希望移除它。

以下範例說明了 `Box<T>` 相對於其他實作 `Deref` trait 的型別所擁有的額外精確度。下面這段使用 `Box` 型別撰寫的程式可以成功編譯：

    struct Pair {
        a: uint,
        b: uint
    }

    fn example1(mut smaht: Box<Pair>) {
        let a = &mut smaht.a;
        let b = &mut smaht.b;
        ...
    }

此程式能夠編譯，是因為型別檢查器可以看出 `(*smaht).a` 和 `(*smaht).b` 永遠是不同的路徑。相比之下，若使用智慧指標，則會出現編譯錯誤：

    fn example2(cell: RefCell<Pair>) {
        let mut smaht: RefMut<Pair> = cell.borrow_mut();
        let a = &mut smaht.a;

        // 錯誤：不能同時對 `smaht` 進行多次可變借用
        let b = &mut smaht.b;
    }

要理解原因，請看展開後的語法糖：

    fn example2(smaht: RefCell<Pair>) {
        let mut smaht = smaht.borrow_mut();

        let tmp1: &mut Pair = smaht.deref_mut(); // 借用 `smaht`
        let a = &mut tmp1.a;

        let tmp2: &mut Pair = smaht.deref_mut(); // 再次借用 `smaht`！
        let b = &mut tmp2.b;
    }

當對 `a` 的引用仍然有效且可使用時呼叫 `deref_mut`，違反了 Rust 的型別系統，因為 `deref_mut` 需要 `&mut self`，這意味著不能有對 `self` 或 `self` 所擁有內容的別名。

這種語法糖展開方式暗示了在使用者程式碼中的解決方法：將解引用的結果提取到一個新的暫時變數中：

    fn example3(smaht: RefCell<Pair>) {
        let mut smaht: RefMut<Pair> = smaht.borrow_mut();
        let temp: &mut Pair = &mut *smaht;
        let a = &mut temp.a;
        let b = &mut temp.b;
    }

## 詳細設計

從借用檢查器中移除此處理，基本上意味著要改變為唯一指標建構借用路徑的方式。

我實際上還不知道在借用檢查器中最好的實作方式，特別是關於保留從 box 中移出值以及在模式中使用它們的能力。這需要一些調查。最簡單且最佳的方式可能是「做對」，也就是以類似於處理多載解引用的方式來處理 `Box<T>` 的解引用，但要稍有不同以考慮從中移出值的可能性。還需要一些調查。

## 缺點

借用檢查器的規則會因此變得更加嚴格。

## 替代方案

我們已排除 `Box` 與其他智慧指標型別之間不一致行為的可能性。我們考慮了幾種將目前對 box 的處理延伸至其他智慧指標型別的方式：

1. *要求*編譯器在可能的情況下自動引入解引用暫時變數。這作為未來的擴充是可行的，但需要一些思考以解決所有情況。這可能令人感到意外。請注意，這將是一個必要的最佳化，因為若未進行此最佳化，則會影響哪些程式能成功通過型別檢查。（自然地，它也是可觀察的。）

2. 某種 unsafe 的解引用 trait，承認可能存在其他指向被引用物件的指標。這不吸引人，因為問題還沒嚴重到需要使用 unsafe 的程度。

3. 確定某些條件（或許基於參數性？），在這些條件下呼叫解引用是可以被證明是安全的。這是否成立或意味著什麼都是可疑且未知的。Rust 也因為反射和 unsafe 程式碼的存在而實際上不具備參數性。

## 未解決的問題

最佳的實作策略。
