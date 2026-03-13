> 本文為 [RFC 2504](https://rust-lang.github.io/rfcs/2504-fix-error.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `fix_error`
- Start Date: 2018-07-18
- RFC PR: [rust-lang/rfcs#2504](https://github.com/rust-lang/rfcs/pull/2504)
- Rust Issue: [rust-lang/rust#53487](https://github.com/rust-lang/rust/issues/53487)

## 摘要
[summary]: #summary

修改 `std::error::Error` 特徵以提升其易用性。在標準函式庫中引入 backtrace 模組，提供 backtrace 的標準介面。

## 動機
[motivation]: #motivation

`Error` 特徵長期以來在幾個方面被認為存在缺陷，具體而言：

1. 必要的 `description` 方法通常僅限於回傳靜態字串，其實用性幾乎完全被錯誤型別所需實作的 `Display` 所取代。
2. `cause` 方法的簽名不允許使用者將原因型別向下轉型（downcast），不必要地限制了該方法的實用性。
3. 它沒有提供標準的 API，讓含有 backtrace 的錯誤（某些使用者的錯誤確實包含 backtrace）能夠將其 backtrace 暴露給終端使用者。

我們提議透過棄用 `Error` 現有方法並加入兩個新的預設方法來解決這些問題。結果是，`Error` 特徵未棄用的部分將如下所示：

```rust
trait Error: Display + Debug {
    fn backtrace(&self) -> Option<&Backtrace> {
        None
    }

    fn source(&self) -> Option<&dyn Error + 'static> {
        None
    }
}
```

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### Error 特徵的新 API

新 API 提供三個主要元件：

1. `Display` 與 `Debug` 實作，用於印出錯誤訊息。理想情況下，`Display` API 聚焦於*終端使用者*的訊息，而 `Debug` 實作則包含與程式設計師相關的資訊。
2. `backtrace` 方法。若 `Error` 包含 backtrace，應透過此方法暴露它。錯誤不被要求包含 backtrace，也不預期如此。
3. `source` 方法。此方法回傳另一個 `Error` 型別，代表此錯誤的底層根源。若此錯誤沒有底層根源（即，它是錯誤的「根源」），此方法應回傳 `None`。

### Backtrace API

此 RFC 在 std 中新增一個 `backtrace` 模組，包含一個型別，其 API 如下：

```rust
pub struct Backtrace {
    // ...
}

impl Backtrace {
    // 若當前平台支援，擷取目前堆疊的 backtrace。
    //
    // 此方法會遵守控制 backtrace 的環境變數。
    pub fn capture() -> Backtrace {
        // ...
    }

    // 若當前平台支援，擷取目前堆疊的 backtrace。
    //
    // 此方法會忽略控制 backtrace 的環境變數。
    pub fn force_capture() -> Backtrace {
        // ...
    }

    pub fn status(&self) -> BacktraceStatus {
        // ...
    }
}

impl Display for Backtrace {
    // ...
}

impl Debug for Backtrace {
    // ...
}

#[non_exhaustive]
pub enum BacktraceStatus {
    Unsupported,
    Disabled,
    Captured
}
```

這個極簡的初始 API 僅用於向終端使用者印出 backtrace。未來，它可能會增加逐一訪問 backtrace 各個框架（frame）的能力。

#### 控制 Backtrace 的環境變數

目前，`RUST_BACKTRACE` 環境變數控制由 panic 所產生的 backtrace。在此 RFC 實施後，它也會控制標準函式庫中產生的 backtrace：除非設定此變數，否則呼叫 `Backtrace::capture` 時不會產生 backtrace。另一方面，`Backtrace::force_capture` 會忽略此變數。

另外還會新增兩個變數：`RUST_PANIC_BACKTRACE` 與 `RUST_LIB_BACKTRACE`，它們可以分別獨立覆寫 `RUST_BACKTRACE` 的行為，分別作用於 panic 產生的 backtrace 以及 std API 產生的 backtrace。

### 過渡計畫

棄用 `cause` 和 `description` 是向後相容的變更，新增 `backtrace` 和 `source` 預設方法也是向後相容的。我們可以不費周章地進行這些變更，而 `Error` 特徵將因此更加實用。

我們也會變更 `cause` 的預設定義，即便它已被棄用：

```rust
fn cause(&self) -> Option<&dyn Error> {
    self.source()
}
```

這樣一來，若某個錯誤定義了 `source`，呼叫已棄用 `cause` API 的人仍能取得正確的原因型別，即使他們無法對其進行向下轉型。

### 穩定性

`source` 的新增以及 `cause` 的棄用，將在實作此 RFC 後立即穩定化。

Backtrace 方法的新增以及整個 backtrace API，目前將以 `backtrace` feature 維持不穩定狀態。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 為何從 `cause` 改為 `source`

現有 `cause` API 的問題在於，它回傳的錯誤不帶 `'static` 生命週期。這意味著無法對錯誤特徵物件進行向下轉型，因為向下轉型只能作用於 `'static` 的特徵物件（基於健全性理由）。

### 關於 Backtrace 的注意事項

Backtrace 的行為在某種程度上與平台相關，在某些平台上，backtrace 可能包含奇怪且不準確的資訊。標準函式庫提供的 backtrace 僅供使用者顯示用途，無法保證能完美呈現程式狀態，這取決於平台的能力。

### 對 failure 的影響

`failure` crate 定義了一個 `Fail` 特徵，其 API 與此處提出的 API 相似（但並不完全相同）。在對 failure 進行重大變更時，我們會將該特徵改為 `Error` 的擴充特徵（extension trait）：

```rust
// 也許重新命名為 ErrorExt？
trait Fail: Error + Send + Sync + 'static {
    // 各種預設輔助方法
}

impl<E: Error + Send + Sync + 'static> Fail for E {

}
```

failure 不再為 `Fail` 提供 derive，而是為 std 函式庫的 `Error` 特徵提供 derive，例如：

```rust
#[derive(Debug, Display, Error)]
#[display = "My display message."]
struct MyError {
    #[error(source)]
    underlying: io::Error,
    backtrace: Backtrace,
}
```

新版 failure API 的確切形式將由 failure 的維護者決定，本 RFC 並不對此作出規定。本節僅為說明 failure 仍可使用 std 的 `Error` 特徵運作。

## 缺點
[drawbacks]: #drawbacks

這會造成一些代碼變動，因為已在使用其中一個已棄用方法的使用者將被（透過警告）鼓勵修改其程式碼，而函式庫作者也需要重新考量是否應覆寫其中一個新方法。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 提供新的錯誤特徵

對此 RFC 最明顯的替代方案，是提供一個全新的錯誤特徵。這可以對特徵 API 進行比此處更深層的變更。例如，我們可以採用類似 `failure` 的做法，對所有特徵實作施加更嚴格的約束：

```rust
trait Fail: Display + Debug + Send + Sync + 'static {
    fn cause(&self) -> Option<&dyn Fail> {
        None
    }

    fn backtrace(&self) -> Option<&Backtrace> {
        None
    }
}
```

這樣做可以讓我們打造出更完美的錯誤特徵，而不必受限於在現有特徵上所能進行的向後相容變更。

然而，這對整個生態系的影響將遠比修改現有特徵更具破壞性。我們已經看到 failure 與其他 API（例如 serde）之間存在一些摩擦，因為後者期望接收實作了 `Error` 的型別。目前，我們認為這些代碼變動對僅能帶來些微改善卻與現有 `Error` 特徵不相容的方案而言，並不值得。

未來，若這些變更仍不足以解決 `Error` 特徵的問題，我們可以採用此替代方案：屆時我們將棄用 `Error` 特徵並引入新的特徵。也就是說，現在接受此 RFC 並不排除日後採用此替代方案的可能性。

### 為 `source` 的命名進行討論

取代 `cause` 的方法可以使用另一個名稱。RFC 作者所想到的唯一其他選擇是 `origin`。

## 先前藝術
[prior-art]: #prior-art

此提案主要源於我們對現有 `Error` 特徵 API 的使用經驗，以及 `failure` 實驗的經驗。我們得出的主要結論是：

1. 目前的 `Error` 特徵有嚴重的缺陷。
2. failure 中的 `Fail` 特徵擁有更好的 API。
3. 在生態系中擁有多個錯誤特徵（例如同時有 `Error` 和 `Fail`）可能造成嚴重的破壞。

此 RFC 在 `Error` 特徵的問題與定義新特徵所帶來的問題之間找到了平衡點。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

### Backtrace API

此 RFC 刻意提出最精簡的 API。未來有許多 API 擴充可以考慮，以下是幾個重要範例：

1. 擴充 backtrace API，允許以程式方式迭代 backtrace 的各個框架等。
2. 在標準函式庫中為 `Display` 和 `Error` 等特徵提供 derive。
3. 在 `Error` 上提供 failure 中已實驗過的輔助方法，例如 causes 迭代器。

這些都不是*本* RFC 的一部分，未來將另行 RFC 討論。

此外，將空值性（nullability）實作在 backtrace 內部的選擇可能被證明是個錯誤：在 backtrace API 僅在 nightly 可用的期間，我們將累積更多經驗，並可能將 backtrace 的建構子改為回傳 `Option<Backtrace>` 而非直接回傳 `Backtrace`。
