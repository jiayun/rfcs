> 本文為 [RFC 0256](https://rust-lang.github.io/rfcs/0256-remove-refcounting-gc-of-t.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-09-19
- RFC PR: [rust-lang/rfcs#256](https://github.com/rust-lang/rfcs/pull/256)
- Rust Issue: https://github.com/rust-lang/rfcs/pull/256

## 摘要

從標準函式庫中移除基於參考計數的 `Gc<T>` 型別，以及從 `rustc` 中移除其相關的支援基礎設施。

這樣做能為日後實作正式的追蹤式 GC 奠定更乾淨的基礎，並能避免使用者因目前的參考計數實作而對 Rust 產生錯誤的印象。

## 動機

### 遠古歷史

早期，Rust 語言透過型別建構子 `@T` 和 `@mut T`（適用於任意 `T`），對任意圖結構（特別是同一物件存在多個參考的情況）的自動管理記憶體提供了整合支援。其設計意圖是，Rust 將作為標準執行期的一部分，為 Rust 程式提供一個任務本地的垃圾回收器。

作為短期的便利措施，`@T` 和 `@mut T` 是透過參考計數來實作的：每個 `@T`/`@mut T` 的實例都加入了一個參考計數（以及其他同樣為實作便利性而存在的元資料）。為支援這一點，`rustc` 編譯器會針對任何複製或覆寫 `@T`/`@mut T` 實例的指令，發出相應更新參考計數的程式碼。

（與此同時，編譯器仍然將 `@T` 視為 `Copy` 的實例。維護 `@T` 的參考計數意味著，你*不能*透過盲目地 `memcpy` 來複製一個實作了 `Copy` 的型別；必須區分所謂「POD」資料（`Copy` 且不包含 `@T`）與「非 POD」的 `Copy` 資料（可以包含 `@T`，因此在建立副本時必須確保更新參考計數）。）

隨著時間推移，`@T` 被函式庫型別 `Gc<T>` 取代（`@mut T` 被改寫為 `Gc<RefCell<T>>`），但設計意圖是 Rust 仍然會整合垃圾回收的支援。為了繼續支援更新參考計數的語意，`Gc<T>` 型別擁有一個 lang item，`"gc"`。實際上，先前 `@T` 用來維護參考計數的所有編譯器支援仍然保留；將其轉移至函式庫型別 `Gc<T>` 只是從終端使用者（以及語法分析器）的角度進行了視角上的轉換。

### 近代歷史：從編譯器中移除 `Gc<T>` 的使用

主要得益於 `eddyb` 不懈的努力，`Gc<T>` 的主要客戶端之一——即 `rustc` 編譯器本身——已幾乎沒有剩餘的 `Gc<T>` 使用。

### 新的希望

這意味著我們現在有機會從 `libstd` 中移除 `Gc<T>` 型別，並從 `rustc` 本身移除其相關的內建參考計數支援。

我想區分：從編譯器和標準函式庫中移除這個特定的參考計數 `Gc<T>`（也就是本提案所建議的），與移除未來支援垃圾回收 `Gc<T>` 的目標（這是兩件不同的事）。我（以及我認為 Rust 核心團隊的大多數成員）仍然相信，存在一些使用案例非常適合由正式的追蹤式垃圾回收器來處理。

移除參考計數 `Gc<T>` 的預期結果如下：

 * 更乾淨的編譯器程式碼庫，

 * 更乾淨的標準函式庫，其中 `Copy` 資料確實可以被盲目複製（假設來源和目標型別一致，這對於追蹤式 GC 也是必要的），

 * 使用者將不再可能使用 `Gc<T>` 並進而對 Rust 未來 GC 的行為產生錯誤的印象。特別是，如果我們保留參考計數的 `Gc<T>`，使用者可能最終會依賴一些實作細節，而我們將被迫在未來繼續支援這些細節。（請注意，`Gc<T>` 已被標記為「實驗性」，所以這個動機並不是很強烈。）

## 詳細設計

移除 `std::gc` 模組。我認為，這就是本 RFC 對終端使用者可見變更的全部範圍，至少對於使用 `libstd` 的使用者而言（相對於自行實作的使用者）。

然後移除 `rustc` 對 `Gc<T>` 的支援。在此過程中，我們可以選擇保留或移除 lang items 表中的 `"gc"` 和 `"managed_heap"` 條目（以備未來 GC 實作所用）。我建議保留它們，但對我來說這並不是十分重要。重要的是，一旦 `std::gc` 消失，我們便可以移除與這兩個 lang items 相關的支援程式碼，這才是關鍵所在。

## 缺點

現在移除參考計數的 `Gc<T>` 可能會讓人認為 Rust 永遠不會有 `Gc<T>`。

 * 特別是，現在保留 `Gc<T>` 意味著更容易論證引入追蹤式回收器的必要性（因為假設它能正常運作，相比現狀這將是一個淨收益）。

   （這個子項目有點像稻草人論點，因為我猜測社群對於添加追蹤式 GC 的任何阻力，可能不受參考計數 `Gc<T>` 是否存在的影響。）

 * 另一個相關的注意事項是，現在移除 `Gc<T>` 型別，之後又以相同名稱添加另一個實作，這可能會讓人感到困惑。（當然，這比以如此根本的方式直接替換底層實作是更令人困惑還是更少困惑，是個問題。）

使用者今天可能正在使用 `Gc<T>`，他們將不得不切換到其他選項（例如 `Rc<T>`，但請注意兩者並非 100% 等價；請參閱 [Gc 與 Rc 的比較] 附錄）。

## 替代方案

保留我們今天擁有的 `Gc<T>` 實作，等到我們有追蹤式 GC 實作並準備好部署後，再移除為支援 `@T` 而建立的參考計數基礎設施。（這種情況可能永遠不會發生，因為添加追蹤式 GC 只是一個目標，並非確定的事，因此我們可能一直需要支援參考計數的 `Gc<T>`，直到我們最終決定在未來移除 `Gc<T>` 為止。所以本 RFC 只是建議我們主動出擊，現在就揭開這塊 OK 繃。

## 未解決的問題

目前沒有。

## 附錄

### Gc 與 Rc 的比較

目前參考計數的 `Gc<T>` 與函式庫型別 `Rc<T>` 之間存在效能差異，但此類差異低於本 RFC 關注的抽象層次。參考計數 `Gc<T>` 與函式庫型別 `Rc<T>` 之間，使用者可觀察到的主要差異在於：透過 `Gc<T>` 分配的循環結構，會在任務本身成功終止或透過展開（unwind）終止時被銷毀。

以下程式展示了這個差異。如果你有一個使用 `Gc` 的程式，並依賴這種在任務結束時銷毀的行為，那麼切換到 `Rc` 將不夠用。

```rust
use std::cell::RefCell;
use std::gc::{GC,Gc};
use std::io::timer;
use std::rc::Rc;
use std::time::Duration;

struct AnnounceDrop { name: String }

#[allow(non_snake_case)]
fn AnnounceDrop<S:Str>(s:S) -> AnnounceDrop {
    AnnounceDrop { name: s.as_slice().to_string() }
}

impl Drop for AnnounceDrop{
    fn drop(&mut self) {
       println!("dropping {}", self.name);
    }
}

struct RcCyclic<D> { _on_drop: D, recur: Option<Rc<RefCell<RcCyclic<D>>>> }
struct GcCyclic<D> { _on_drop: D, recur: Option<Gc<RefCell<GcCyclic<D>>>> }

type RRRcell<D> = Rc<RefCell<RcCyclic<D>>>;
type GRRcell<D> = Gc<RefCell<GcCyclic<D>>>;

fn make_rc_and_gc<S:Str>(name: S) -> (RRRcell<AnnounceDrop>, GRRcell<AnnounceDrop>) {
    let name = name.as_slice().to_string();
    let rc_cyclic = Rc::new(RefCell::new(RcCyclic {
        _on_drop: AnnounceDrop(name.clone().append("-rc")),
        recur: None,
    }));

    let gc_cyclic = box (GC) RefCell::new(GcCyclic {
        _on_drop: AnnounceDrop(name.append("-gc")),
        recur: None,
    });

    (rc_cyclic, gc_cyclic)
}

fn make_proc(name: &str, sleep_time: i64, and_then: proc():Send) -> proc():Send {
    let name = name.to_string();
    proc() {
        let (rc_cyclic, gc_cyclic) = make_rc_and_gc(name);

        rc_cyclic.borrow_mut().recur = Some(rc_cyclic.clone());
        gc_cyclic.borrow_mut().recur = Some(gc_cyclic);

        timer::sleep(Duration::seconds(sleep_time));

        and_then();
    }
}

fn main() {
    let (_rc_noncyclic, _gc_noncyclic) = make_rc_and_gc("main-noncyclic");

    spawn(make_proc("success-cyclic", 2, proc () {}));

    spawn(make_proc("failure-cyclic", 1, proc () { fail!("Oop"); }));

    println!("Hello, world!")
}
```

上述程式產生的輸出如下：

```
% rustc gc-vs-rc-sample.rs && ./gc-vs-rc-sample
Hello, world!
dropping main-noncyclic-gc
dropping main-noncyclic-rc
task '<unnamed>' failed at 'Oop', gc-vs-rc-sample.rs:60
dropping failure-cyclic-gc
dropping success-cyclic-gc
```

這說明，當 `Gc<T>` 和 `Rc<T>` 都用於表示非循環資料時，兩者都會被回收（標記為 `main-noncyclic-gc` 和 `main-noncyclic-rc` 的情況）。但當你實際完成循環結構後，在那些執行到完成的任務中（無論是成功完成還是從失敗中展開），我們仍然能夠 drop `Gc<T>` 的循環結構，這由標記為 `failure-cyclic-gc` 和 `success-cyclic-gc` 的情況的輸出所印證。
