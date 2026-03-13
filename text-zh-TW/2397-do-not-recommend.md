> 本文為 [RFC 2397](https://rust-lang.github.io/rfcs/2397-do-not-recommend.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `do_not_recommend`
- Start Date: 2018-04-07
- RFC PR: [rust-lang/rfcs#2397](https://github.com/rust-lang/rfcs/pull/2397)
- Rust Issue: [rust-lang/rust#51992](https://github.com/rust-lang/rust/issues/51992)

## 摘要
[summary]: #summary

可以在特徵實作上加入一個新屬性：`#[do_not_recommend]`。這個屬性會讓編譯器在推薦實作另一個特徵的途徑時，永遠不會以傳遞的方式推薦這個 impl。舉例來說，這個屬性會被放在 `impl<T: Iterator> IntoIterator for T` 上。這樣做的效果是，當 `T: IntoIterator` 不滿足時，錯誤訊息只會提到 `IntoIterator`，而不會說「或許應該實作 `Iterator`？」。

## 動機
[motivation]: #motivation

當某個型別無法實作某個特徵時，Rust 有個很棒的行為：它會查看其他可能使該特徵得到實作的 *特徵 impl*。這通常是好事。例如，在使用 Diesel 時，正因如此，它不會告訴你 `SelectStatement<{30 頁長的型別}>: ExecuteDsl is not satisfied`，而是告訴你 `posts::id: SelectableExpression<users::table> is not satisfied`。

然而，有些時候這個行為反而會讓產生的錯誤更加令人困惑。有些特定的特徵 impl 幾乎每次都會讓錯誤訊息變得更難理解。這些通常（但不總是）是對特徵名稱類似 `IntoFoo` 或 `AsBar` 的特徵所做的廣泛毯式實作。其中一個常見的問題 impl 是 `impl<T: Iterator> IntoIterator for T`。

### `IntoIterator` 的困惑

讓我們來看一個假設中的 Python 程式設計師第一次接觸 Rust 時所遭遇的困境。在 Python 中，tuple 是可迭代的。所以這位 Python 程式設計師寫了以下程式碼，並期望它能正常運作：

```rust
for i in (1, 2, 3) {
    println!("{}", i);
}
```

他們得到了以下錯誤：

```
error[E0277]: the trait bound `({integer}, {integer}, {integer}): std::iter::Iterator` is not satisfied
 --> src/main.rs:2:14
  |
2 |     for x in (1, 2, 3) {
  |              ^^^^^^^^^ `({integer}, {integer}, {integer})` is not an iterator; maybe try calling `.iter()` or a similar method
  |
```

這個錯誤訊息對於 `IntoIterator` 約束失敗的情況來說特別糟糕。在 `std` 中，唯一有 `iter` 方法但沒有實作 `IntoIterator` 的型別是固定大小陣列。對於所有這些型別，更慣用的寫法通常是在值前面加上 `&`。而在這個情況下，即使可行，兩種方式都沒有幫助，因為我們的主角可能期望 `x` 是 `i32`，而不是 `&i32`。

照著錯誤訊息的建議，他們嘗試在 tuple 上呼叫 `.iter`，然後得到了新的錯誤：

```
error[E0599]: no method named `iter` found for type `({integer}, {integer}, {integer})` in the current scope
 --> src/main.rs:2:24
  |
2 |     for x in (1, 2, 3).iter() {
  |
```

到這個時候，他們記起有朋友告訴他們，可以在文件中看到所有實作了某個特徵的型別。tuple 顯然不是我們需要的型別，所以讓我們看看是否能找到我們*真正*需要的型別。錯誤告訴我們應該查看 `Iterator`，所以我們就在文件中查找。

那裡的「實作者」小節... 幫助不大。除了 `Map` 這個型別（Rust 新手可能會誤以為是 `HashMap`），這裡沒有什麼看起來有用的。大多數都是奇怪的型別，叫做 `Iter`，還有一些奇怪的東西像是 `RSplitN`。到這個時候，完全看不出有什麼解決的路徑。

如果我們像本應做的那樣，把他們引導到 `IntoIterator`，那麼「實作者」小節... 其實也不會有太多幫助，因為那裡大多是每種可能大小的固定大小陣列的垃圾郵件。不過，那是完全不同的問題，而且至少 vec 和 slice，也就是他們最可能需要看到的型別，至少*在*那個頁面的某個地方。

退一步說，*在這個特定情況下*，至少有一條備註說明「required by `std::iter::IntoIterator::into_iter`」。然而，底部那個小小的腳注並不是大多數人會看的地方，而且如我們後面所見，也並不總是存在或有用的。

### 生態系統範例

讓我們看另一個來自標準函式庫之外的例子。這是 Diesel 多次遇到的問題。最常見的是我們的 `AsExpression` 特徵。Diesel 有一個叫做 `Expression` 的特徵，代表一段具有已知型別的 SQL 片段。還有一個叫做 `AsExpression` 的特徵，用來將——例如——一個 Rust 字串轉換成代表 `TEXT` SQL 運算式的資料結構。與 `IntoIterator`（其中 `Item` 是關聯型別）不同，在這個情況下 `SqlType` 是一個型別參數。

這被表示在型別系統中，以防止例如意外地將字串與文字欄位進行比較。有問題的程式碼可能看起來像這樣：`a_table::id.eq(1)`。然而，他們得到的錯誤訊息並沒有什麼幫助：

```
error[E0277]: the trait bound `str: diesel::Expression` is not satisfied
  --> src/lib.rs:14:17
   |
14 |     a_table::id.eq("1");
   |                 ^^ the trait `diesel::Expression` is not implemented for `str`
   |
   = note: required because of the requirements on the impl of `diesel::Expression` for `&str`
   = note: required because of the requirements on the impl of `diesel::expression::AsExpression<diesel::sql_types::Integer>` for `&str`
```

更糟糕的是，由於 `impl<T: Expression> AsExpression<T::SqlType> for T` 的主體暗示轉換回傳的是 `Self`，Rust 會繼續假設 `&str` 是出現在最終 AST 中的型別。這導致我們那個毫無幫助的訊息還被藏在 8 個根本不可能為 `&str` 實作的特徵 impl 之後。

再次地，我們確實有這個包含我們所關心資訊的小腳注，但只要多引入一層間接性，那個資訊就會完全消失。例如，如果那段程式碼改寫成 `a_table::table.find("1")`，我們看到的完整輸出將會是：

```
error[E0277]: the trait bound `str: diesel::Expression` is not satisfied
  --> src/lib.rs:14:20
   |
14 |     a_table::table.find("1");
   |                    ^^^^ the trait `diesel::Expression` is not implemented for `str`
   |
   = note: required because of the requirements on the impl of `diesel::Expression` for `&str`
   = note: required because of the requirements on the impl of `diesel::Expression` for `diesel::expression::operators::Eq<a_table::columns::id, &str>`
   = note: required because of the requirements on the impl of `diesel::EqAll<&str>` for `a_table::columns::id`
   = note: required because of the requirements on the impl of `diesel::query_dsl::filter_dsl::FindDsl<&str>` for `a_table::table`

error[E0277]: the trait bound `str: diesel::expression::NonAggregate` is not satisfied
  --> src/lib.rs:14:20
   |
14 |     a_table::table.find("1");
   |                    ^^^^ the trait `diesel::expression::NonAggregate` is not implemented for `str`
   |
   = note: required because of the requirements on the impl of `diesel::expression::NonAggregate` for `&str`
   = note: required because of the requirements on the impl of `diesel::expression::NonAggregate` for `diesel::expression::operators::Eq<a_table::columns::id, &str>`
   = note: required because of the requirements on the impl of `diesel::query_dsl::filter_dsl::FilterDsl<diesel::expression::operators::Eq<a_table::columns::id, &str>>` for `diesel::query_builder::SelectStatement<a_table::table>`
```

在這個輸出中，*實際上*缺少的特徵（`AsExpression`）沒有被提到，我們所關心的型別參數（`sql_types::Integer`）也沒有被提到，而那是*最重要的資訊*，從來沒有被提及過。

這個屬性的最後一個動機，實際上是為了*幫助* Rust 在目前沒有給出的情況下提供傳遞 impl 的資訊。Rust 唯一會建議實作特徵 `T` 以獲得特徵 `U` 的實作的時機，是當只有一個這樣的 impl 可能適用於你的型別，並且會導致該行為時。

例如，Diesel 必須提供一個特殊的 impl，以便在 SQLite 上一次插入多行，因為 SQLite 沒有在單一查詢中安全執行此操作所需的關鍵字。然而，在舊版本的 Diesel 中，如果有什麼缺少導致那個插入語句無效，Rust 就會放棄，因為它不知道你想要的是「插入東西的一般方式」impl 還是「在 SQLite 上插入迭代器」impl。在最好的情況下，這會導致「`InsertStatement<{30 頁型別}>: ExecuteDsl<Sqlite>` is not satisfied」，這沒什麼幫助，但至少沒有主動誤導。在最壞的情況下，它會導致「`YourRandomStruct: Iterator` is not satisfied. Perhaps you need to implement it?」，這簡直是一派胡言。

有了這個標注，Rust 就會知道它*永遠不*應該推薦與 `Iterator` 相關的 impl，並且總是以診斷的方式，就如同「插入東西的一般方式」impl 是唯一存在的那個。

## 指南級別說明
[guide-level-explanation]: #guide-level-explanation

由於關於這個 RFC 的診斷從未在指南中被提及，我不確定是否會有指南級別的說明，但以下是嘗試：

假設你有以下特徵：

```
pub trait Foo {
}

pub trait Bar {
}

impl<T: Foo> Bar for T {
}
```

如果你嘗試呼叫一個期望 `T: Bar` 的函式，但傳入的型別沒有實作 `Bar`，Rust 會貼心地注意到，如果 `T` 實作了 `Foo`，它也會實作 `Bar`。因此，它會建議你實作 `Foo` 而不是 `Bar`。

這通常是期望的行為，但在某些情況下可能導致令人困惑的錯誤訊息。也許當一個函式期望 `Bar` 但沒有被實作時，為那個型別實作 `Foo` 根本沒有意義。在這種情況下，我們可以在 impl 上方加上 `#[do_not_recommend]`，這樣 Rust 就*永遠不*會建議實作 `Foo` 作為獲得 `Bar` 的途徑。

## 參考級別說明
[reference-level-explanation]: #reference-level-explanation

在特徵解析過程中，Rust 會嘗試將 `IntoIterator(?T)` 這樣的查詢降解為一系列子查詢，例如 `IntoIterator(?T) :- Iterator(?T)`。如果只存在一個這樣的子查詢，它將被用於錯誤診斷。

根據這個 RFC，僅就診斷目的而言，標注了 `#[do_not_recommend]` 的 impl 將被視為不存在。這意味著原本有一個子查詢的情況將被視為有 0 個，原本有 2 個的情況將被視為有 1 個。

## 缺點
[drawbacks]: #drawbacks

雖然這個屬性只影響診斷，但它本質上與特徵解析的運作方式緊密相連。這可能會讓目前特徵系統上正在進行的工作（特別是關於 chalk 的部分）變得更加複雜。

## 理由與替代方案
[alternatives]: #alternatives

- 絕大多數會用到這個屬性的情況，都是針對看起來非常類似於 `Iterator` 和 `impl<T: Iterator> IntoIterator for T` 的特徵和 impl。我們有可能不使用這個屬性，而是嘗試改善編譯器的診斷，以偵測這些情況。

## 先前技術
[prior-art]: #prior-art

作者不知道有任何關於此功能的先前技術。

## 未解決的問題
[unresolved]: #unresolved-questions

- 除了 `#[do_not_recommend]` 之外，我們還可以使用什麼其他名稱？
