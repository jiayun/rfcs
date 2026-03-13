> 本文為 [RFC 0458](https://rust-lang.github.io/rfcs/0458-send-improvements.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-11-10
- RFC PR: [rust-lang/rfcs#458](https://github.com/rust-lang/rfcs/pull/458)
- Rust Issue: [rust-lang/rust#22251](https://github.com/rust-lang/rust/issues/22251)

## 摘要

本提案如 RFC #17 所建議，對 `Send` 特徵進行以下修改：

*   移除 `Send` 的隱式 `'static` 約束。
*   使 `&T` 實作 `Send` 若且唯若 `T` 實作 `Sync`。
    ```rust
    impl<'a, T> !Send for &'a T {}

    unsafe impl<'a, T> Send for &'a T where T: Sync + 'a {}
    ```
*   逐一評估目前 `libstd` 中所有 `Send` 的約束，並保留原樣、加入明確的 `'static` 約束，或以另一個生命週期參數加以限制。

## 動機

目前，Rust 有兩種用於處理併發的型別：`Sync` 和 `Send`。

若 `T` 實作 `Sync`，則 `&T` 是執行緒安全的（即可跨越任務邊界而不產生資料競爭）。這對所有具有簡單繼承可變性的型別而言都成立，對於具有內部可變性且執行明確同步操作的型別（例如 `Mutex` 和 `Arc`）亦然。依慣例，在安全程式碼中，所有靜態項目都需要 `Sync` 約束。`Sync` 最重要的應用場景是在 fork-join 併發模型中作為閉包的約束，在此模型中，執行閉包的執行緒可以保證在某個生命週期 `'a` 之前結束，以及作為 `Arc` 所需的約束之一。

若 `T` 實作 `Send`，則 `T` 可以安全地在執行緒間傳送。乍看之下，這個型別較難定義。`Send` 目前需要 `'static` 約束，這排除了帶有非 `'static` 參考的型別，且有少數型別（特別是 `Rc` 和 `local_data::Ref`）選擇不實作 `Send`。除了實作 `Sync` 但不實作 `Send` 的靜態項目（在標準函式庫中只有 `local_data::Ref` 及其衍生型別）之外，所有靜態項目都實作 `Send`。`Send` 最重要的應用場景是作為 `Mutex`、頻道、`spawn()` 及其他併發型別與函式的必要約束。

本 RFC 的主要動機來自在目前 Rust 中撰寫 fork-join 併發安全介面的挑戰。具體而言：

*   目前不清楚一個型別實作 `Sync` 但不實作 `Send` 意味著什麼。目前型別系統中沒有任何機制可以阻止此類型別被實體化。在具有有界非 `'static` 生命週期 `'a` 的 fork-join 模型中，對閉包使用 `Sync + 'a` 約束是確保操作可以安全地在另一個執行緒中平行執行的預期方式。但沒有辦法阻止主執行緒和工作執行緒同時存取實作 `Sync + NoSend` 的項目。
*   由於 `Send` 有 `'static` 約束，大多數併發結構在包含任何非靜態參考時都無法使用，即使是在有界生命週期的執行緒中也不例外。似乎應該有辦法將 `Send` 擴展到更短的生命週期。但單純移除 `'static` 約束會導致現有 API（如 `Mutex`）出現記憶體不安全問題。

## 詳細設計

### 提案

以（大體上）向後相容的方式擴展 `Send` 的現有語意，在保持記憶體安全的同時，允許現有的併發型別（如 `Arc` 和 `Mutex`）跨越非 `'static` 邊界使用。在 fork-join 併發中使用帶有有界生命週期的 `Send`，而非 `Sync`。

第一個提案變更是移除 `Send` 的 `'static` 約束。若不這樣做，我們就必須為 fork-join 函式庫撰寫全新的型別，這些型別採用 `Sync` 約束，卻與現有實作完全相同。例如，只要 `Mutex` 需要 `'static` 約束，我們就無法建立 `Mutex<Vec<&'a mut uint>>`。然而，單獨這樣做會造成不安全。例如，`Mutex<&'a Cell<bool>>` 不一定真的會鎖定 `Cell` 中的資料：

```rust
let cell = Cell:new(true);
let ref_ = &cell;
let mutex = Mutex::new(&cell);
ref_.set(false); // Modifying the cell without locking the Mutex.
```

這引出我們的第二個改進。我們加入規則：`&T` 實作 `Send` 若且唯若 `T` 實作 `Sync`——換句話說，我們不允許傳送具有非執行緒安全內部狀態的共享參考。不過，我們仍然允許 `&mut T`（其中 `T` 實作 `Send`），即使它不實作 `Sync`。這是安全的，因為 `&mut T` 會線性化存取——存取原始資料的唯一方式是透過唯一參考，所以傳送到其他執行緒是安全的。同樣地，我們允許 `&T`（其中 `T` 實作 `Sync`），即使它不實作 `Send`，因為根據 `Sync` 的定義，`&T` 已知是執行緒安全的。

請注意，在安全程式碼中限制為 `'static` 生命週期時，這個 `Send` 的定義與舊定義完全相同。由於 `static mut` 項目在安全程式碼中無法存取，且在安全程式碼中不可能在此類項目之外建立 `&'static mut`，我們知道若 `T: Send + 'static`，它要麼只有 `&'static` 參考，要麼完全沒有參考。由於 `'static` 參考在安全程式碼中只能在 `static` 項目和字面值中建立，而所有 `static` 項目（以及字面值）都實作 `Sync`，我們知道任何此類參考都是 `Sync` 的。因此，我們的新規則——`T` 必須實作 `Sync` 才能讓 `&'static T` 實作 `Send`——實際上並未從任何現有型別中移除 `Send`。由於 `T` 沒有 `&'static mut` 參考（除非它們是在不安全程式碼中建立的），我們也知道允許 `&'static mut T` 的規則並未為任何新型別加入 `Send`。我們得出結論：第二個改進與舊行為向後相容，前提是舊介面已更新為需要 `'static` 約束，且它們沒有建立不安全的 `'static` 和 `'static mut` 參考。但像這樣的不安全型別在 Rust 的型別系統中本來就無法保證是執行緒安全的。

另一個重要說明是，根據這個定義，`Send` 將滿足 `Sync` 在 fork-join 併發函式庫中的預期角色。目前，若要在 fork-join 函式庫中使用 `Sync`，必須隱含地假設若 `T` 實作 `Sync`，則 `T` 也實作 `Send`。有人可能會傾向於透過讓 `Sync` 成為 `Send` 的子型別來將此規範化。不幸的是，這並不總是成立，儘管在大多數情況下應該如此。一個型別可以有不安全於執行緒的 `&mut` 方法，但沒有不安全於執行緒的 `&` 方法。一個例子是名為 `RcMut` 的 `Rc` 版本。`RcMut` 會有一個接受 `&mut self` 的 `clone_mut()` 方法，而沒有其他 `clone()` 方法。`RcMut` 可以安全地共享，前提是 `&mut RcMut` 不被傳送到另一個執行緒。只要該不變式被維護，`RcMut` 只能在其原始執行緒中被複製，且在共享時不能被丟棄（因此，`RcMut` 實作 `Sync`），但可變參考不能安全地在執行緒間共享，也不能被移入另一個執行緒（因此，`&mut RcMut` 不實作 `Send`，這意味著 `RcMut` 不實作 `Send`）。由於根據新定義，`&T` 在 `T` 實作 `Sync` 時實作 `Send`，加入 `Send` 約束將保證只有此型別的共享指標在執行緒間移動，所以我們對 `Send` 的新定義在存在此類型別時仍能保持執行緒安全。

最後，我們將逐一審查 Rust 函式庫中現有的 `Send` 實例，並以合理的預設值替換它們。例如，`spawn()` API 都應該有 `'static` 約束，保留目前的行為。我認為這不會太困難，但可能存在一些邊緣情況，難以確定正確的解決方案。

### 較不尋常的型別

我們討論了一個帶有操作執行緒區域資料的解構函式的型別是否可以不實作 `Send`，即使 `&mut T` 實作了 `Send`。一般來說不能，因為你可以透過 `&mut` 參考呼叫解構函式（透過 `swap`，或單純地將新值指派給 `*x`，其中 `x: &mut T`）。有人指出，由於 `&uniq T` 不能被丟棄，這暗示了此類型別的一個用途。

`arielb1` 和我提出了一些不尋常的型別，用以解釋為何 `T: Send` 不意味著 `&mut T` 是執行緒安全的，以及 `T: Sync` 不蘊含 `T: Send`。第一個型別是底型別，第二個型別以值接受 `self`（因此 `RcMainTask` 不實作 `Send`，但 `&mut RcMainTask` 實作 `Send`）。

來自 arielb1 的評論：

請注意，`RcMainTask::main_clone` 在主執行緒之外呼叫將是不安全的。

`&mut Xyz` 和 `&mut RcMainTask` 都是完全合法的 `Send` 型別。然而，`Xyz` 是一個底型別（可用於違反記憶體安全），而 `RcMainTask` 不實作 `Send`。

```rust
#![feature(tuple_indexing)]
use std::rc::Rc;
use std::mem;
use std::kinds::marker;

// Invariant: &mut Xyz always points to a valid C xyz.
// Xyz rvalues don't exist.

// These leak. I *could* wrap a box or arena, but that would
// complicate things.

extern "C" {
    // struct Xyz;
    fn xyz_create() -> *mut Xyz;
    fn xyz_play(s: *mut Xyz);
}

pub struct Xyz(marker::NoCopy);

impl Xyz {
    pub fn new() -> &'static mut Xyz {
        unsafe {
            let x = xyz_create();
            mem::transmute(x)
        }
    }

    pub fn play(&mut self) {
        unsafe { xyz_play(mem::transmute(self)) }
    }
}

// Invariant: only the main task has RcMainTask values

pub struct RcMainTask<T>(Rc<T>);
impl<T> RcMainTask<T> {
    pub fn new(t: T) -> Option<RcMainTask<T>> {
        if on_main_task() {
            Some(RcMainTask(Rc::new(t)))
        } else { None }
    }

    pub fn main_clone(self) -> (RcMainTask<T>, RcMainTask<T>) {
        let new = RcMainTask(self.0.clone());
        (self, new)
    }
}

impl<T> Deref<T> for RcMainTask<T> {
    fn deref(&self) -> &T { &*self.0 }
}

//  - by Sharp

pub struct RcMut<T>(Rc<T>);
impl<T> RcMut<T> {
    pub fn new(t: T) -> RcMut<T> {
        RcMut(Rc::new(t))
    }

    pub fn mut_clone(&mut self) -> RcMut<T> {
        RcMut(self.0.clone())
    }
}

impl<T> Deref<T> for RcMut<T> {
    fn deref(&self) -> &T { &*self.0 }
}

// fn on_main_task() -> bool { false /* XXX: implement */ }
// fn main() {}
```

## 缺點

函式庫撰寫會變得稍微複雜，因為在過去只需寫 `Send` 的地方，現在可能需要寫 `Send + 'static`。

## 替代方案

我們可以接受現狀。這意味著任何現有的 `Sync` `NoSend` 型別（如上述所描述的）都將是不安全的（也就是說，將不可能撰寫具有正確約束的非 `'static` 閉包使其安全使用），且將無法撰寫像 `Arc<T>`（其中 `T` 具有有界生命週期）這樣的型別，以及用於 fork-join 併發的其他安全併發結構。我認為這不是一個好的替代方案。

我們可以如上述提案般實施，但將 `Sync` 改為 `Send` 的子型別。情況不會有太大差異，但你將無法撰寫上面討論的那類型別。我不確定那類型別是否真的有用，但即使我們這樣做，我認為你通常仍然會想使用 `Send` 約束。

我們可以如上述提案般實施，但不改變 `Send`，而是為此目的建立一個新型別。我認為這樣做的優點是，目前將 `Send` 用作獲取 `'static` 約束的使用者程式碼不會中斷。不過，如果這個提案被實作，我認為保留目前的 `Send` 型別沒有太大意義，因為新型別在語意正確地使用的地方應該與舊型別向後相容。

## 未解決的問題

*   新方案真的安全嗎？我*認為*是的，但我當然沒有加以證明。

*   如果實作的話，這能等到 Rust 1.0 之後嗎？我認為這是向後不相容的，但我也相信，一旦 opt-in kinds 完全實作後，這將更容易實作。

*   這真的有必要嗎？我斷言我認為在有界生命週期的執行緒中能夠做與一般執行緒相同的事是重要的，但也許實際上並非如此。

*   實作 `Sync` 但不實作 `Send` 的型別真的有用嗎？
