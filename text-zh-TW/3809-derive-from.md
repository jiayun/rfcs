> 本文為 [RFC 3809](https://rust-lang.github.io/rfcs/3809-derive-from.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `derive_from`
- Start Date: 2025-05-06
- RFC PR: [rust-lang/rfcs#3809](https://github.com/rust-lang/rfcs/pull/3809)
- Tracking Issue: [rust-lang/rust#144889](https://github.com/rust-lang/rust/issues/144889)

## 摘要
[summary]: #summary

允許在只有單一欄位的 struct 上使用 `#[derive(From)]` 來衍生 `From` trait 的實作。

```rust
#[derive(From)]
struct TcpPort(u16);

// Generates:
impl From<u16> for TcpPort {
    fn from(value: u16) -> Self {
        Self(value)
    }
}
```

目前僅允許對單一欄位的 struct 使用，因為在這種情況下我們可以明確地判斷 struct 應該從哪個來源型別進行轉換。

## 動機
[motivation]: #motivation

主要動機是消除 Rust 語言中阻礙以直覺方式組合語言特性的一個缺口。`#[derive(Trait)]` 巨集和 `From` trait 在 Rust 生態系中被廣泛使用，但目前無法將它們組合在一起，即使在結果行為看起來*完全顯而易見*的情況下也是如此。

具體來說，當你有一個只有單一欄位的 struct，並且想要實作 `From` trait 以便從欄位值建立 struct 值時，`#[derive(From)]` 似乎是最直覺的做法。`From` 是一個標準函式庫 trait，`#[derive(Trait)]` 可以和許多其他此類 trait 一起使用（例如 `Hash`、`Eq`、`Clone` 等），而且基本上只有一種合理的實作方式。然而，當使用者目前嘗試這麼做時，會遇到編譯器錯誤。

啟用這個功能將使語言中又一個直覺的使用案例「直接可用」，並減少 Rust 使用者反覆撰寫的樣板程式碼，或是必須使用巨集或外部 crate 的情況。

### Newtype 模式
作為一個具體的使用案例，`#[derive(From)]` 與非常流行的 [newtype 模式](https://doc.rust-lang.org/rust-by-example/generics/new_types.html)搭配使用特別有用。在這個模式中，內部型別被包裝在一個新的型別中（因此得名），通常是 tuple struct，以便在型別系統中將其語義上區分為獨立的概念，從而降低意外混淆不相關型別的風險。例如，我們可以將一個數字包裝成 `Priority(i32)`、`PullRequestNumber(u32)` 或 `TcpPort(u16)`。

使用 newtype 模式時，通常會透過委派給內部型別來為其實作標準函式庫 trait。這可以透過 `#[derive]` 輕鬆達成：

```rust
#[derive(Hash, PartialEq, Eq, PartialOrd, Ord, Copy, Clone, Debug)]
struct UserId(u32);
```

然而，並非所有標準函式庫 trait 都能以這種方式衍生，包括 `From` trait。目前，使用者必須手動撰寫 `From` 的樣板實作。如果一個 crate 中有許多 newtype，這可能會導致使用者自行實作巨集（不必要地使程式碼變得晦澀），或使用外部 crate 來衍生實作（增加程式碼大小和編譯時間）。

值得注意的是，有些情況下 newtype 不應該能夠儲存內部欄位的所有可能值，例如 `struct Email(String)`。在這種情況下，`From` 的實作可能不是理想的選擇，而 newtype 可能會實作自己的建構函式來進行驗證。對於 newtype 可以表示內部欄位所有值的情況，為其實作 `From` 是相當自然的，因為它是 Rust 中用於執行無損轉換的指定 trait。

`From` 對 newtype 真的那麼有用嗎？除了使用 `From` 之外，還有兩種常見的替代方式來建構 newtype 的值：
- 直接使用 struct 字面語法，例如 `UserId(5)` 或 `UserId { id: 5 }`。這很明確，但在泛型程式碼中無法使用（不像 `From`），而且只能在 struct 所在的模組中使用，除非 struct 欄位被設為公開可見，而這通常不是理想的做法。
- 使用建構函式，通常命名為 `new`。這個函式無法被衍生（除非使用自訂的 proc macro），必須透過手動的 `impl` 區塊來實作。如果 newtype 不需要對欄位值進行任何驗證，這基本上就是樣板程式碼。如果可以輕鬆衍生 `From`，那麼它可以取代顯式的 `new` 函式，從而減少為簡單 newtype 建立任何 `impl` 區塊的需求。

總結來說，如果 `From` 可以被衍生，它可以減少使用巨集或外部 crate 的需求，並增加 `#[derive]` 處理給定 newtype 所有必要 `impl` 的案例數量。

### 為什麼衍生 `From` 是合理的？
Rust 標準函式庫中定義了各種「標準」trait，在整個生態系中被廣泛使用。目前，其中一些 trait 已經可以自動衍生，例如 `Hash` 或 `Debug`。這些 trait 可以自動衍生是因為它們具有可組合性；struct 的 trait 實作可以由其欄位的 trait 實作組合而成。

我們可能不想為特定 trait 啟用自動衍生的一個原因是，當實作不夠*明確*時。例如，如果我們允許衍生 `Display`，各個欄位的實作應該如何組合就不清楚了。應該用換行符分隔嗎？還是逗號？這取決於給定的型別。

然而，當為只有單一欄位的 struct 衍生 `From` 實作時，實作似乎是直截了當且*明確的*（只要將內部型別包裝到 struct 中即可）。因此應該可以自動衍生它。

話雖如此，`From` trait 是泛型的這一事實確實為替代設計提供了更多可能性。這些在[理由與替代方案](#rationale-and-alternatives)中討論。

### 實作和衍生 `From` 有多常見？
[這個](https://github.com/search?type=code&q=lang%3ARust+%2F%5C%5Bderive%5C%28.*%5CbFrom%5B%2C+%5C%29%5D%2F) GitHub Code Search 查詢顯示有數以萬計的 `From` trait 被衍生的情況，通常使用 `derive_more` crate。

我也使用一個簡單的[腳本](https://github.com/Kobzol/scan-from-impls)掃描了 crates.io 上前 100 個 crate 及其依賴項，以找出所有實作了 `From<FieldType>` 的單一欄位 tuple struct 實例。

在分析的 168 個 crate 中，找到了 559 個單一欄位 tuple struct，其中 49 個包含從其欄位型別轉換的 `From` 實作。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

你可以使用 `#[derive(From)]` 來自動為給定型別生成 `From` trait 的實作，這會從欄位值建立 struct 值：

```rust
#[derive(From)]
struct UserId(u32);

// Will generate:
impl From<u32> for UserId {
    fn from(value: u32) -> Self {
        Self(value)
    }
}
```

你只能在恰好包含一個欄位的 struct 上使用 `#[derive(From)]`，否則編譯器將無法判斷應該從哪個型別生成 `From` 實作。例如，以下程式碼片段無法編譯：

```rust
#[derive(From)] // <-- This DOES NOT compile
struct User {
    id: u32,
    name: String
}
```

在這種情況下，編譯器不知道應該生成 `From<u32> for User` 還是 `From<String> for User`，也不知道在建構 `User` 時應該如何得出另一個欄位的值。

請注意，生成的 `From` 實作僅允許將欄位值轉換為 struct 值。它不允許反方向的轉換：

```rust
#[derive(From)]
struct UserId(u32);

fn foo() {
    let user_id: UserId = 0.into(); // works
    let user_id: u32 = user_id.into(); // does NOT work
}
```

如果你需要支援反方向的轉換，你需要手動實作 `impl From<FieldType> for StructType`。

如果 struct 對內部欄位的型別是泛型的，`From` 實作也會是泛型的：

```rust
#[derive(From)]
struct Id<T: Debug>(T);

// Will generate:
impl<T: Debug> From<T> for Id {
    fn from(value: T) -> Self {
        Self(value)
    }
}
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

在 tuple struct 或具名欄位 struct `$s` 上放置 `#[derive(From)]` 是允許的，當且僅當該 struct 恰好有一個欄位，我們將其標記為 `$f`。我們用 `$t` 表示欄位 `$f` 的型別。在這種情況下，編譯器應生成以下內容：

- 如果 `$s` 是 tuple struct：
    ```rust
    impl ::core::convert::From<$t> for $s {
        fn from(value: $t) -> Self {
            Self(value)
        }
    }
    ```
- 如果 `$s` 是具名欄位 struct `$f`：
    ```rust
    impl ::core::convert::From<$t> for $s {
        fn from($f: $t) -> Self {
            Self {
                $f
            }
        }
    }
    ```

在 unit struct、列舉或不是恰好一個欄位的 tuple/具名欄位 struct 上使用 `#[derive(From)]` 會產生編譯器錯誤。

## 缺點
[drawbacks]: #drawbacks

雖然這確實讓更多 Rust 程式碼「直接可用」，但它也引入了一個需要向使用者解釋的特殊情況。不過在這種情況下，它似乎很容易理解（「它只適用於單一欄位的 struct」），而且我們應該能在編譯器中產生高品質的錯誤訊息，因為偵測 struct 有多少個欄位是微不足道的。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

根據 `derive_more` crate 的受歡迎程度（在[先前技術](#prior-art)中討論），該 crate 在此 RFC 提出時已有超過 1.25 億次下載，似乎有大量需求希望擴展可衍生標準 trait 的使用案例集合。此功能過去曾在[這裡](https://github.com/rust-lang/rfcs/issues/2026)討論過。

所提議的變更使現有功能（`#[derive]`）能在更多情況下使用。它透過使用直覺的內建功能來取代強迫使用者撰寫樣板程式碼或使用巨集，使程式碼更易於閱讀。

一如既往，另一個替代方案是什麼都不做，在這種情況下使用者將繼續使用樣板程式碼、巨集或外部 crate 來實作 `From`。

由於所提議變更的範圍相當小，它應該與未來讓它在更多情況下運作的設計向前相容（一些想法在[未來可能性](#future-possibilities)中討論）。下面討論了一個潛在（但不太可能）的不相容性。

### 使用 tuple 的替代設計
有一個可能的替代設計，理論上可能與此提案不相容。我們可以為具有任意數量欄位的 tuple struct 啟用 `#[derive(From)]`，方法是從包含 struct 欄位型別的 tuple 生成 `From` 實作：

```rust
#[derive(From)]
struct Foo(u32, u16, bool);

impl From<(u32, u16, bool)> for Foo { ... }
```

問題是，在此設計下，當 struct 恰好只有一個欄位時應該生成什麼。

- 我們可以生成 `From<T> for Type`，這與此 RFC 相容。不過它也會稍微不一致，因為只有在單一欄位的情況下才會生成不同的內容。
    - 這是 `derive_more::From` 巨集的行為方式。
- 或者，我們可以生成 `From<(T, )> for Type`，這與生成 `From<tuple>` 的邏輯一致。然而，單一欄位的 tuple 不太慣用，而且必須寫例如 `(value, ).into()` 來使用這個 impl 會很尷尬。

我認為第二種方式不是一個好主意，而且我認為我們不太可能會想使用它。

### 生成反方向的 `From`
此提議的變更對於生成將內部欄位轉換為包裝 struct 的 `From` impl（`impl From<Inner>` for `Newtype`）很有用。然而，有時生成另一個方向也很有用，即將 newtype 轉換回內部型別。這可以透過 `impl From<Newtype> for Innertype` 來實作。

我們可以讓 `#[derive(From)]` 同時生成兩個方向，但這將使得在沒有額外語法的情況下無法只請求「基本」的 `From` 方向。

更好的替代方案可能是未來透過類似 `#[derive(Into)]` 的方式來支援生成另一個方向。

### 更通用的 blanket 實作
作為生成 `From<Inner> for Newtype` 的替代方案，編譯器可以生成更通用的 blanket 實作，例如 `impl<T> From<T> for Newtype where Inner: From<T>`[^blanket]。

這將允許「遞迴轉換」，例如：
```rust
#[derive(From)]
struct UserId(u64);

// Generated code:
impl<T> From<T> for UserId where u64: From<T> {
    fn from(value: T) -> Self {
        let value: u64 = value.into();
        Self(value)
    }
}

fn create_user_id(value: u32) -> UserId {
    value.into()
}
```

雖然這在某些場景中肯定有用，但作為預設行為感覺太「魔法」了；它似乎不是使用者期望生成的最直接的實作。現有的標準函式庫 trait 並不是以這種方式衍生的，因為它們不是泛型的（不像 `From`）。

此生成的實作也會與「另一個方向」的 `From` 實作（從 newtype 到內部欄位，即 `impl From<UserId> for u32`）衝突，這似乎是有問題的。

`derive_more` crate 允許透過自訂屬性（`#[from(forward)]`）來選擇使用 blanket 實作。

[^blanket]: 在[這裡](https://internals.rust-lang.org/t/pre-rfc-derive-from-for-newtypes/22567/6)被提及。

### `From` impl 的方向
理論上，有人可能會困惑以下程式碼：
```rust
#[derive(From)]
struct Newtype(Inner);
```
生成的是這個 impl：
```rust
impl From<Inner> for Newtype { ... }
```
還是這個 impl：
```rust
impl From<Newtype> for Inner { ... }
```
然而，`impl From<Inner> for Newtype` 與目前所有可衍生的標準 trait 一致，因為它們都以 `impl Trait for Type` 的形式生成程式碼。因此，`#[derive(From)]` 為外部型別而非內部型別提供 impl 應該不會太令人意外。這也會被清楚地記載在文件中。

生成另一個方向的 impl 最好作為一個獨立的功能，這在[未來可能性][future-possibilities]中有簡短討論。

## 先前技術
[prior-art]: #prior-art

### 生態系 crate
有幾個 crate 提供了衍生 `From` trait 的功能。最受歡迎的是 [derive_more](https://crates.io/crates/derive_more)，它允許衍生幾個通常不可衍生的標準 trait，包括 `From`、`Display` 或 `Add`。

[`#[derive(derive_more::From)`](https://docs.rs/derive_more/latest/derive_more/derive.From.html) 對於單一欄位的 struct，其運作方式與此 RFC 提議的相同。然而，它也可用於其他類型的 struct 甚至列舉，並支援更複雜的使用案例。例如：
- 對於多欄位 struct，它從包含這些欄位的 tuple 生成 impl：
    ```rust
    #[derive(derive_more::From)]
    struct Point(i32, i32);

    assert_eq!(Point(1, 2), (1, 2).into());
    ```
- 你可以選擇為額外的型別生成 `From` impl：
    ```rust
    #[derive(derive_more::From)]
    #[from(Cow<'static, str>, String, &'static str)]
    struct Str(Cow<'static, str>);
    ```
- 對於列舉，它為每個列舉變體生成一個獨立的 `From` impl：
    ```rust
    #[derive(derive_more::From)]
    enum Foo {
        A(u32),
        B(bool)
    }
    // Generates
    impl From<u32> for Foo {
        fn from(value: u32) -> Self {
            Self::A(value)
        }
    }

    impl From<bool> for Foo {
        fn from(value: bool) -> Self {
            Self::B(value)
        }
    }
    ```

此 RFC 提議的設計應該與 `derive_more` 的所有功能向前相容[^enums]，如果我們未來決定採用其中任何功能的話。

[^enums]: 如果我們只允許 `#[derive(From)]` 用於 struct 而非列舉，請參閱[未解決的問題](#unresolved-questions)。

### Default trait
有一個 trait 只能在某些情況下自動衍生的先例。`Default` trait 最初只能在 struct 上衍生，不能在列舉上衍生，因為不清楚應該選擇哪個列舉變體作為預設值。後來透過添加自訂語法（`#[default]`）來選擇預設變體而得到了修正。

類似的解決方案未來也可以用來將 `#[derive(From)]` 擴展到更多使用案例；這將在[未來可能性](#future-possibilities)中討論。

`Default` trait 實際上與 `From` 有一個相似之處，它們都是建立給定型別新值的「建構子」trait，因此兩者都應該可以自動實作——至少在某些情況下——感覺是很自然的。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

### 列舉支援
我們是否也應該支援列舉？列舉的設計空間比 struct 更加複雜。例如，`derive_more` 預設為每個列舉變體生成一個獨立的 `From` impl，這意味著各個變體不能包含相同的內部型別，否則會發生 impl 衝突：

```rust
#[derive(derive_more::From)]
enum Foo {
    A(u32),
    B(u32)
}
// Generates the following two impls:
impl From<u32> for Foo {
    fn from(value: u32) -> Self {
        Foo::A(value)
    }
}

// [ERROR] Conflicting impl
impl From<u32> for Foo {
    fn from(value: u32) -> Self {
        Foo::B(value)
    }
}
```

這可能很難解釋。

作為替代方案，我們可以使用更簡單的方式，只允許 `#[derive(From)]` 用於包含單一欄位的單一變體列舉。然而，這類列舉可能不太常見。

更好的解決方案可能是使用自訂屬性（例如 `#[from]`）讓使用者自訂應該建立列舉的哪個變體（請參閱[未來可能性](#future-possibilities)），但這會使設計空間變得更加複雜。

基於這些原因，此 RFC 僅提議支援 struct 作為第一步，類似於 `Default` trait，它最初也只能在 struct 上衍生。我們可以透過未來的擴展來支援更多使用案例。

## 未來可能性
[future-possibilities]: #future-possibilities

### `#[from]` 屬性
未來，我們可以將支援的使用案例擴展到多欄位 struct。例如，我們可以允許使用者用 `#[from]` 屬性標記特定欄位，而所有其他欄位實作 `Default` 的情況：

```rust
#[derive(From)]
struct Port {
    #[from]
    port: u16,
    protocol: Protocol
}

#[derive(Default)]
enum Protocol {
    #[default]
    Tcp,
    Udp
}
```
這會生成以下 impl：
```rust
impl From<u16> for Port {
    fn from(port: u16) -> Self {
        Self {
            port,
            protocol: Default::default()
        }
    }
}
```

這類似於 [RFC#3107](https://rust-lang.github.io/rfcs/3107-derive-default-enum.html) 如何使用 `#[default]` 屬性擴展了 `Default` trait 的衍生。

### 衍生反方向的 From

生成 `From<InnerType> for Struct`，即生成反方向的 `From`，也是相當有用的。未來可以透過例如 `#[derive(Into)]` 來實現。

### 列舉支援
我們可以以類似的方式添加列舉支援，讓使用者用 `#[from]` 標記應該被建構的變體。

### 支援其他 trait
我們可以將相同的邏輯（僅允許為單一欄位 struct 衍生標準 trait）擴展到更多 trait。例如，`AsRef`、`Deref`，甚至像 `FromStr` 或 `Iterator` 這樣的 trait，在用於單一欄位 struct 時都可能以相同的方式衍生。
