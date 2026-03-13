> 本文為 [RFC 3014](https://rust-lang.github.io/rfcs/3014-must-not-suspend-lint.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `must_not_suspend_lint`
- Start Date: 2020-11-09
- RFC PR: [rust-lang/rfcs#3014](https://github.com/rust-lang/rfcs/pull/3014)
- Rust Issue: [rust-lang/rust#83310](https://github.com/rust-lang/rust/issues/83310)

## 摘要
[summary]: #summary

在編譯器中引入 `#[must_not_suspend]` lint，當使用者不正確地在 await 邊界跨越時持有某個結構體，將向使用者發出警告。

## 動機
[motivation]: #motivation

讓使用者能夠無懼地撰寫併發的非同步程式碼，而無需了解執行期（runtime）的內部運作，以及其程式碼會受到哪些影響。目標是提供一種盡力而為的警告，讓使用者知悉一個無法直接從程式碼中看出的潛在副作用。

這類副作用的其中一個例子，是在 await 邊界跨越時持有 `MutexGuard`。這將可能導致死鎖（deadlock），因為持有該鎖的 future 在讓出控制權之前並未將鎖釋放。對於運行在單執行緒執行期（`!Send`）的 future 而言，這是個問題——在讓出（yield）後仍持有鎖將導致死鎖。即使在多執行緒執行期，提供一個自訂的錯誤訊息來說明為何不應這樣做，也比只給出「future 非 `Send`」的通用訊息要好得多。任何依賴類似 `MutexGuard` 行為的 RAII 守衛（guard）都會遭遇相同問題。

納入這類 lint 的主要原因是：編譯器會在底層自動將 `async fn` 轉換為一個可儲存區域變數的狀態機。這個過程對使用者是不可見的，所產生的程式碼也會與實際的 Rust 檔案中的程式碼有所不同。因此，告知使用者其程式碼的行為可能與預期不符是非常重要的。

## 指南級別說明
[guide-level-explanation]: #guide-level-explanation

提供一個可附加到結構體上的 lint，讓編譯器知道此結構體不能在 await 邊界跨越時被持有。

```rust
#[must_not_suspend = "Your error message here"]
struct MyStruct {}
```

若此結構體在 await 邊界跨越時被持有，將觸發預設警告（warn-by-default）：

```rust
async fn foo() {
  let my_struct = MyStruct {};
  my_async_op.await;
  println!("{:?}", my_struct);
}
```

編譯器可能會輸出類似以下的訊息：

```
warning: `MyStruct` should not be held across an await point.
```

此 lint 的使用情境範例：

- `MutexGuard`：在單執行緒執行器的讓出邊界跨越時持有此守衛可能導致死鎖。在多執行緒執行期，所產生的 future 將變為 `!Send`，這會阻止使用者衍生（spawn）此 future 並引發問題。但在接受 `!Send` future 的單執行緒執行期中，死鎖仍可能發生。

- 同樣適用於其他同步原語（synchronization primitives），例如 `parking-lot` 中的鎖。

- `tracing::Span` 可以透過 `tracing::span::Entered` 守衛來進入（enter）span。雖然進入 span 完全正常，但在 `async fn` 中，span 只需要在 `.await` 呼叫之前進入一次，而 `.await` 可能會讓出執行權。

- 任何 RAII 守衛若在 await 邊界跨越時被持有，都可能產生意外行為。

此 lint 將讓編譯器警告使用者，其程式碼可能產生不可預見的副作用。以下是一些例子：

- [`std::sync::MutexGuard`](https://doc.rust-lang.org/std/sync/struct.MutexGuard.html)
- [`tracing::span::Entered`](https://docs.rs/tracing/0.1.15/tracing/span/struct.Entered.html)

這將是一個盡力而為的 lint，用以提醒使用者在 await 邊界跨越時使用某些型別的非預期副作用。

## 參考級別說明
[reference-level-explanation]: #reference-level-explanation

`must_not_suspend` 屬性用於在某個值未被「使用」時發出診斷警告。它可以被應用於使用者定義的複合型別（結構體、列舉和聯合型別）以及特徵。

`must_not_suspend` 屬性可以使用 [`MetaNameValueStr`] 語法來包含訊息，例如 `#[must_not_suspend = "example message"]`。該訊息將與警告一同顯示。

當用於使用者定義的複合型別時，若某個值存在於 await 點（await point）跨越處，則此 lint 被觸發。

```rust
#[must_not_suspend = "Your error message here"]
struct MyStruct {}

async fn foo() {
  let my_struct = MyStruct {};
  my_async_op.await;
  println!("{:?}", my_struct);
}
```

當用於[特徵宣告]時，若實作該特徵的值在 await 點跨越時被持有，則此 lint 被觸發。

```rust
#[must_not_suspend]
trait Lock {
    fn foo(&self) -> i32;
}

fn get_lock() -> impl Lock {
    1i32
}

async fn foo() {
    // violates the #[must_not_suspend] lint
    let bar = get_lock();
    my_async_op.await;
    println!("{:?}", bar);
}
```

當用於特徵實作中的函式時，該屬性不會產生任何效果。

[`MetaNameValueStr`]: https://doc.rust-lang.org/reference/attributes.html#meta-item-attribute-syntax
[特徵宣告]: https://doc.rust-lang.org/reference/items/traits.html

## 缺點
[drawbacks]: #drawbacks

- 這有可能產生誤報（false positive）警告，並可能變得相當擾人。但使用 `allow` 屬性可以與其他 [`warn-by-default`] lint 一樣來抑制警告。值得注意的是，與 `#[must_use]` lint 不同，使用者無法透過 `let _ = bar()` 的方式來消除此警告（其中 `bar()` 回傳一個帶有 `#[must_use]` 屬性的型別）。`#[allow]` 屬性將是唯一能夠消除此警告的方式。

[`warn-by-default`]: https://doc.rust-lang.org/rustc/lints/listing/warn-by-default.html

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

回顧既有技術，我們目前看到兩個提供類似或語意相近行為的系統：

### Clippy 的 `await_holding_lock` lint
此 lint 遍歷 `generator_interior_types` 中的所有型別，尋找 `MutexGuard`、`RwLockReadGuard` 和 `RwLockWriteGuard`。雖然這是很好的第一步，但我們認為這可以進一步擴展，不僅處理硬式編碼的鎖守衛，還能處理任何不應在 await 點跨越時被持有的型別。透過將型別標記為 `#[must_not_suspend]`，我們可以在任意型別於 await 邊界跨越時被持有時發出警告。此方法的另一個好處是，這種行為可以擴展到任何內部包含 `#[must_not_suspend]` 型別的型別。

### `#[must_use]` 屬性
`#[must_use]` 屬性確保當某個型別或函式的回傳值未被使用時顯示警告，以通知使用者該值的重要性。目前此屬性不會自動應用到包含 `#[must_use]` 型別的任何型別上，但 `#[must_not_suspend]` 和 `#[must_use]` 的實作在行為上應該是相似的。

#### 自動特徵（Auto trait）vs 屬性（Attribute）
`#[must_use]` 是以屬性的方式實作的，從既有技術和[其他文獻][linear-types]中，我們可以得知這個決定是由於在 Rust 中實作真正線性型別（linear types）的複雜性而做出的。另一方面，[`std::panic::UnwindSafe`][UnwindSafe] 是以帶有結構性組合（structural composition）的標記特徵（marker trait）方式實作的。

[linear-types]: https://gankra.github.io/blah/linear-rust/
[UnwindSafe]: https://doc.rust-lang.org/std/panic/trait.UnwindSafe.html

## 既有技術
[prior-art]: #prior-art

* [Clippy 的持有鎖跨越 await 點的 lint](https://github.com/rust-lang/rust-clippy/pull/5439)
* [函式的 must use](https://github.com/iopq/rfcs/blob/f4b68532206f0a3e0664877841b407ab1302c79a/text/1940-must-use-functions.md)
* MIR 如何轉換 `async fn` 的參考連結：https://tmandry.gitlab.io/blog/posts/optimizing-await-2/

## 未解決的問題
[unresolved-questions]: #unresolved-questions


## 與 `#[must_use]` lint 的共同行為

`#[must_use]` 和 `#[must_not_suspend]` 都是 [`warn-by-default`] lint，並應用於以該屬性裝飾的型別。目前 `#[must_use]` lint 不會自動在巢狀結構體/列舉中傳播，原因在於此舉會在現有行為之上增加額外的複雜性，並可能在更廣泛的生態系統中引入破壞性變更。

自動傳播包含某個被這些屬性之一標記的型別的 lint，將帶來更符合人體工學的使用者體驗，並減少語法雜訊。

雖然兩種方式各有取捨，但無論哪種情況，兩個 lint 都應展現相同的行為。

`#[must_use]` lint 在穩定版 Rust 中已被使用了很長一段時間（我能找到的最早參考是在 [1.27] 版本的發行說明中），並具有現有的行為。

[1.27]: https://github.com/rust-lang/rust/blob/master/RELEASES.md#version-1270-2018-06-21
