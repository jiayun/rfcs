> 本文為 [RFC 1066](https://rust-lang.github.io/rfcs/1066-safe-mem-forget.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: N/A
- Start Date: 2015-04-15
- RFC PR: [rust-lang/rfcs#1066](https://github.com/rust-lang/rfcs/pull/1066)
- Rust Issue: [rust-lang/rust#25186](https://github.com/rust-lang/rust/issues/25186)

## 摘要

修改 `std::mem::forget` 函式的簽名，移除 `unsafe`。明確聲明不執行解構式並不被視為不安全行為。

## 動機

@arielb1 [最近發現][scoped-bug] `thread::scoped` API 存在健全性問題。回顧一下，該 API 先前允許產生一個共享父執行緒堆疊的子執行緒，並回傳一個 RAII 守衛，當該守衛離開作用域時會對子執行緒執行 `join`。這裡的 drop 時 join 行為對於此 API 的安全性至關重要，以確保父執行緒不會彈出子執行緒正在參照的堆疊框架。換句話說，`thread::scoped` 的安全性依賴於 `JoinGuard` 的 Drop 實作*總是*被執行這一事實。

[scoped-bug]: https://github.com/rust-lang/rust/issues/24292

此安全漏洞的[根本問題][forget-bug]在於，可以在不使用 `unsafe` 程式碼的情況下撰寫一個 `mem::forget` 的版本（丟棄一個值但不執行其解構式）。這是透過建立一個 `Rc` 指標的循環來完成的，洩漏了實際內容。[有人指出][dtor-comment]，`Rc` 並非目前洩漏內容的唯一途徑，因為存在[已知的][dtor-bug1] [bug][dtor-bug2]，其中 `panic!` 可能無法執行解構式。此外，[也有人指出][drain-bug]，不執行解構式除了影響 `thread::scoped` 之外，還可能影響 `Vec::drain_range` 等 API 的安全性。

[forget-bug]: https://github.com/rust-lang/rust/issues/24456
[dtor-comment]: https://github.com/rust-lang/rust/issues/24292#issuecomment-93505374
[dtor-bug1]: https://github.com/rust-lang/rust/issues/14875
[dtor-bug2]: https://github.com/rust-lang/rust/issues/16135
[drain-bug]: https://github.com/rust-lang/rust/issues/24292#issuecomment-93513451

Rust 從未保證型別的解構式一定會被執行，而 `thread::scoped` API 在設計時忽略了這一點——它要求其解構式必須被執行！要調和這兩個需求，引發了大量關於各種緩解策略的討論。本 RFC 中提出的策略旨在以非侵入性的方式融入標準函式庫，避免大規模的 API 改動或不穩定化。

## 詳細設計

主要的變更是移除 `mem::forget` 函式上的 `unsafe` 標註，允許從安全的 Rust 中呼叫它。這個轉變將透過聲明解構式**可能不會**在所有情況下被執行（無論是語言層面還是函式庫層面）來實現。標準函式庫及其提供的基本型別將始終嘗試執行解構式，但不會保證解構式一定會被執行。

呼叫 `mem::forget` 仍然很可能是一個陷阱，因為記憶體洩漏幾乎總是不理想的，但 Rust 中 `unsafe` 關鍵字的目的是表示**記憶體不安全**，而不是作為「應該避免」的 API 的一般性警示。鑑於型別必須假設其解構式可能不會被執行來撰寫，如果 `mem::forget` 會觸發記憶體不安全，那是該型別本身的問題，因此允許 `mem::forget` 成為一個安全函式。

請注意，這項對 `mem::forget` 的修改是一個破壞性變更，因為函式的簽名被改變了，但預計大多數程式碼在實際中不會受到影響，而且這將是一個可以接受的變更，可以被挑選進入 1.0 版本。

## 缺點

能夠依賴型別的解構式總是被執行，這顯然是 Rust 一個非常好的特性（例如 `thread::scoped` API）。承認解構式可能不會被執行，可能會導致日後困難的 API 設計決策，甚至意外的不安全性。然而，這條路徑對標準函式庫的侵入性最小，不需要大幅度改變 `Rc` 等型別，也不需要快速修復 panic 時的解構式問題。

## 替代方案

本提案的主要替代方案是提供型別的解構式總是被執行的保證，並且不這樣做是記憶體不安全的。這需要多個部分協同運作：

* panic 時的解構式未執行其他區域變數的解構式的問題[需要被修復][dtor-bug1]
* 容器元素中的 panic [需要被修復][dtor-bug2]以繼續執行其他元素的解構式。
* `Rc` 和 `Arc` 型別需要以某種方式重新評估。一個選項是靜態地防止循環，另一個選項是禁止將洩漏時不安全的型別放入 `Rc` 和 `Arc`（更多細節見下文）。
* 需要進行稽核以確保沒有其他已知的型別洩漏位置。除了此處列出的之外，可能還有不止一個需要處理的位置，而且很可能會繼續存在解構式未被執行的地方。

關於 `Rc` 和 `Arc` 已有相當多的討論，因為它們可能是棘手的案例。具體來說，編譯器可以執行某種形式的分析來禁止*所有*循環，或僅禁止會導致記憶體不安全的循環。不幸的是，禁止所有循環可能會使 `Rc` 過於受限而失去實用性。然而，僅禁止「有害的」循環是一個更可行的選項。

另一個由 @arielb1 提出的替代方案是[一個 `Leak` 標記 trait][leak]，用來表示一個型別「可以安全地洩漏」。像 `Rc` 這樣的型別會要求其內容是 `Leak` 的，而 `JoinGuard` 型別則會選擇退出。這個標記 trait 可以類似於 `Send` 的運作方式，所有型別預設都被認為是可洩漏的，但型別可以選擇退出 `Leak`。然而，這種方法要求 `Rc` 和 `Arc` 在其型別參數上有一個 `Leak` 約束，這不幸地經常會洩漏到許多泛型上下文中（例如 trait 物件）。另一個選項是將 `Leak` 更類似於 `Sized` 來處理，所有型別參數預設都有 `Leak` 約束。但這個變更也可能造成混淆，因為它會造成不必要的限制（例如所有集合可能都想接受 `T: ?Leak`）。

[leak]: https://github.com/rust-lang/rust/issues/24292#issuecomment-91646130

整體而言，這個策略所需的變更比承認解構式可能不會被執行更具侵入性，因此本 RFC 不採用此替代方案。

## 未解決的問題

標準函式庫中是否還有依賴解構式被執行以確保記憶體安全的 API？
