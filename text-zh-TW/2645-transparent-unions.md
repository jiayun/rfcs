> 本文為 [RFC 2645](https://rust-lang.github.io/rfcs/2645-transparent-unions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `transparent_enunions`
- Start Date: 2019-02-13
- RFC PR: [rust-lang/rfcs#2645](https://github.com/rust-lang/rfcs/pull/2645)
- Rust Issue: [rust-lang/rust#60405](https://github.com/rust-lang/rust/issues/60405)

## 摘要
[summary]: #summary

允許在 `union` 和單變體 `enum` 上使用 `#[repr(transparent)]`，條件是恰好只有一個非零大小的欄位（與 `struct` 相同）。

## 動機
[motivation]: #motivation

某些 `union` 型別是對另一種型別的薄 newtype 風格包裝器，例如 `MaybeUninit<T>`（以及[曾經](https://doc.rust-lang.org/1.28.0/src/core/mem.rs.html#955)的 `ManuallyDrop<T>`）。這種型別的使用意圖是與 `T` 完全相容，但若未標記 `#[repr(transparent)]`，其與 `T` 的實際相容性便無從保證。

同樣地，某些 `enum` 型別只有單一變體，也是對另一種型別的薄包裝器。

在某些情況下，將這類型別標記為 `#[repr(transparent)]` 會很有用。例如，將型別 `Wrapper<T>`（一個含有單一 `T` 型別欄位的 `union` 或單變體 `enum`）設為透明：

- 清楚表達開發者的意圖。
- 防止意外違反該意圖（例如，新增一個新變體或非零大小型別欄位將導致編譯器錯誤）。
- 提供明確的 API 保證：`Wrapper<T>` 可以被轉換（transmute）為 `T`，或在 FFI 函式的簽名中作為 `T` 的替代（但使用者必須小心，不要透過 FFI 將未初始化的值傳遞給視未初始化值為未定義行為的程式碼，例如 C 和 C++）。

透明 `union` 和單變體 `enum` 是對透明 `struct` 的良好補充，本 RFC 完善了 `#[repr(transparent)]` 功能。

## 教學級說明
[guide-level-explanation]: #guide-level-explanation

`union` 可使用 `#[repr(transparent)]` 的條件，與 `struct` 可使用 `#[repr(transparent)]` 的條件完全相同。`enum` 可使用 `#[repr(transparent)]` 的條件是恰好只有一個變體，且該變體符合 `struct` 透明性所要求的相同條件。以下是一些具體範例。

`union` 可以在恰好只有一個非零大小欄位時使用 `#[repr(transparent)]`：

```rust
// This union has the same representation as `f32`.
#[repr(transparent)]
union SingleFieldUnion {
    field: f32,
}

// This union has the same representation as `usize`.
#[repr(transparent)]
union MultiFieldUnion {
    field: usize,
    nothing: (),
}

// This enum has the same representation as `f32`.
#[repr(transparent)]
enum SingleFieldEnum {
    Variant(f32)
}

// This enum has the same representation as `usize`.
#[repr(transparent)]
enum MultiFieldEnum {
    Variant { field: usize, nothing: () },
}
```

為了與透明 `struct` 保持一致，`union` 和 `enum` 必須恰好只有一個非零大小的欄位。若所有欄位都是零大小的，則 `union` 或 `enum` 不得使用 `#[repr(transparent)]`：

```rust
// This (non-transparent) union is already valid in stable Rust:
pub union GoodUnion {
    pub nothing: (),
}

// This (non-transparent) enum is already valid in stable Rust:
pub enum GoodEnum {
    Nothing,
}

// Error: transparent union needs exactly one non-zero-sized field, but has 0
#[repr(transparent)]
pub union BadUnion {
    pub nothing: (),
}

// Error: transparent enum needs exactly one non-zero-sized field, but has 0
#[repr(transparent)]
pub enum BadEnum {
    Nothing(()),
}

// Error: transparent enum needs exactly one non-zero-sized field, but has 0
#[repr(transparent)]
pub enum BadEmptyEnum {
    Nothing,
}
```

唯一的例外是：若 `union` 或 `enum` 對 `T` 泛型化，且有一個型別為 `T` 的欄位，即使 `T` 是零大小型別，也可以使用 `#[repr(transparent)]`：

```rust
// This union has the same representation as `T`.
#[repr(transparent)]
pub union GenericUnion<T: Copy> { // Unions with non-`Copy` fields are unstable.
    pub field: T,
    pub nothing: (),
}

// This enum has the same representation as `T`.
#[repr(transparent)]
pub enum GenericEnum<T> {
    Variant(T, ()),
}

// This is okay even though `()` is a zero-sized type.
pub const THIS_IS_OKAY: GenericUnion<()> = GenericUnion { field: () };
pub const THIS_IS_OKAY_TOO: GenericEnum<()> = GenericEnum::Variant((), ());
```

透明 `enum` 有額外的限制，即必須恰好只有一個變體：

```rust
// Error: transparent enum needs exactly one variant, but has 0
#[repr(transparent)]
pub enum TooFewVariants {
}

// Error: transparent enum needs exactly one variant, but has 2
#[repr(transparent)]
pub enum TooManyVariants {
    First(usize),
    Second(usize),
}
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

控制 `U` 型別的 `union` 是否可使用 `#[repr(transparent)]` 的邏輯，應與控制 `S` 型別的 `struct` 是否可使用 `#[repr(transparent)]` 的邏輯相符（假設 `U` 與 `S` 具有相同的泛型參數和欄位）。`E` 型別的 `enum` 可使用 `#[repr(transparent)]` 的條件是恰好只有一個變體，且該變體遵循控制 `S` 型別的 `struct` 是否可使用 `#[repr(transparent)]` 的所有規則和邏輯（假設 `E` 與 `S` 具有相同的泛型參數，且 `E` 的變體與 `S` 具有相同的欄位）。

與透明 `struct` 類似，`U` 型別的透明 `union` 和 `E` 型別的透明 `enum` 與其單一非零大小型別欄位具有相同的佈局、大小和 ABI。若它們對型別 `T` 泛型化，且除了恰好一個 `T` 型別欄位之外，其他所有欄位都是零大小型別，則它們與 `T` 具有相同的佈局和 ABI（即使 `T` 在單態化後是零大小型別）。

與透明 `struct` 類似，透明 `union` 和 `enum` 的 FFI 安全性，取決於其底層表示型別是否也是 FFI 安全的。

`union` 可能不符合 `struct` 或 `enum`（具有相同欄位時）所符合的 nonnull 風格最佳化資格。為 `union` 加上 `#[repr(transparent)]` 不會改變這一點。舉一個更具體的例子：`size_of::<T>()` 是否等於 `size_of::<Option<T>>()`（其中 `T` 是 `union`，無論是否透明）是未指定的。Rust 編譯器可以在可能的情況下執行此最佳化，但不是必須的，不同的編譯器版本在應用這些最佳化時可能有所不同。

## 缺點
[drawbacks]: #drawbacks

在 `union` 或 `enum` 上使用 `#[repr(transparent)]` 的用途有限。雖然有些情況下確實有用，但並不常見，某些使用者可能會以跟風（cargo-cult）的方式不必要地將 `#[repr(transparent)]` 應用於型別上。

## 理由與替代方案
[alternatives]: #alternatives

讓 `MaybeUninit<T>` 標記為 `#[repr(transparent)]` 將會很有用。這個型別是 `union`，因此需要本 RFC 才能使其透明。透明表示有用的一個例子是在 FFI 函式中處理未使用的參數：

```rust
#[repr(C)]
struct Context {
    // Imagine there a few fields here, defined by an external C library.
}

extern "C" fn log_event(message: core::ptr::NonNull<libc::c_char>,
                        context: core::mem::MaybeUninit<Context>) {
    // Log the message here, but ignore the context since we don't need it.
}

fn main() {
    extern "C" {
        fn set_log_handler(handler: extern "C" fn(core::ptr::NonNull<libc::c_char>,
                                                  Context));
    }

    // Set the log handler so the external C library can call log_event.
    unsafe {
        // Transmuting is safe since MaybeUninit<Context> and Context
        // have the same ABI.
        set_log_handler(core::mem::transmute(log_event as *const ()));
    }

    // We can call it too. And since we don't care about the context and
    // we're using MaybeUninit, we don't have to pay any extra cost for
    // initializing something that's unused.
    log_event(core::ptr::NonNull::new(b"Hello, world!\x00".as_ptr() as *mut _).unwrap(),
              core::mem::MaybeUninit::uninitialized());
}
```

透明表示對於消費指向未初始化記憶體的指標也很有用：

```rust
#[repr(C)]
struct Cryptor {
    // Imagine there a few fields here, defined by an external C library.
}

// This function may be called from C (or Rust!), and matches the C
// function signature: bool(Cryptor *cryptor)
pub extern "C" fn init_cryptor(cryptor: &mut core::mem::MaybeUninit<Cryptor>) -> bool {
    // Initialize the cryptor and return whether we succeeded
}
```

## 先前技術
[prior-art]: #prior-art

請參閱[關於 RFC #1758 的討論](https://github.com/rust-lang/rfcs/pull/1758)（此 RFC 引入了 `#[repr(transparent)]`），以了解關於將此屬性應用於 `union` 或 `enum` 的討論。討論摘要如下：

[nagisa_1]: https://github.com/rust-lang/rfcs/pull/1758#discussion_r80436621
> + **[nagisa][nagisa_1]：** 「為何不允許單變體 union 和 enum？」
> + **nox：** 「我試圖保守處理，因為目前沒有在 FFI 情境中使用單變體 union 和 enum 的使用案例。」

[eddyb_1]: https://github.com/rust-lang/rfcs/pull/1758#issuecomment-254872520
> + **[eddyb][eddyb_1]：** 「我發現了另一個重要使用案例：`ManuallyDrop<T>` 若要在陣列中有用（即小型向量最佳化），就需要與 `T` 具有相同的佈局，而且據我所知 `#[repr(C)]` 並不保證做正確的事。」
> + **retep998：** 「所以我們需要能夠在 union 上指定 `#[repr(transparent)]`？」
> + **eddyb：** 「據我所知，這是唯一確定的方法。」

[joshtriplett_1]: https://github.com/rust-lang/rfcs/pull/1758#issuecomment-274670231
> + **[joshtriplett][joshtriplett_1]：** 「在與其他功能的互動方面，我認為需要說明以下情況的處理方式：應用於單欄位 union、多欄位 union、多欄位 struct（元組或一般形式）、含單一欄位的單變體 enum，以及使用 `repr(u32)` 或類似形式的 enum struct 變體。其中某些答案可能是『編譯錯誤』，但某些（例如 union 的情況）在某些情境下可能有意義。」

[pnkfelix_1]: https://github.com/rust-lang/rfcs/pull/1758#issuecomment-290757356
> + **[pnkfelix][pnkfelix_1]：** 「然而，我個人認為我們不需要擴大此功能的範疇。因此，我同意將其僅定義在 `struct` 上，並將 `union`/`enum` 留給後續 RFC 處理。（與假設的 `newtype` 功能類似。）」

總結來說，關於在 `union` 或 `enum` 上使用 `#[repr(transparent)]` 的許多問題，與在多欄位 `struct` 上應用相同。這些問題已有了答案，因此將相同答案應用於 `union` 和單變體 `enum` 應不成問題。

## 未解決的問題
[unresolved]: #unresolved-questions

`#[repr(transparent)]` 在 nonnull 風格最佳化中的角色尚不完全清楚。具體而言，使用者在將型別設為透明時是否可以依賴這些最佳化被執行，目前仍不明確。[透明 `union` 在一定程度上使問題更加複雜](https://github.com/rust-lang/rfcs/pull/2645#issuecomment-470699497)。普遍共識似乎是：編譯器可以自由決定是否對 `union` 執行 nonnull 風格最佳化（無論 `union` 是否透明），且不對使用者保證這些最佳化何時或是否會被應用。Rust 對透明 `struct`（和 `enum`）與 nonnull 風格最佳化究竟做出哪些保證（如有的話），仍是一個開放問題。

本 RFC 不提議對透明 `struct` 做任何修改，因此嚴格而言不依賴此問題的解決。但由於本 RFC 試圖完善 `#[repr(transparent)]` 功能，花些時間嘗試完善關於 `struct` 上 `#[repr(transparent)]` 的保證似乎是合理的。

## 未來可能性
[future-possibilities]: #future-possibilities

若 `union` 有多個非零大小型別欄位，未來的 RFC 可以提出選擇該 `union` 表示方式的方法（[範例](https://internals.rust-lang.org/t/pre-rfc-transparent-unions/9441/6)）。
