> 本文為 [RFC 3308](https://rust-lang.github.io/rfcs/3308-offset_of.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`offset_of`
- 開始日期：2022-08-29
- RFC PR：[rust-lang/rfcs#3308](https://github.com/rust-lang/rfcs/pull/3308)
- Rust Issue：[rust-lang/rust#106655](https://github.com/rust-lang/rust/issues/106655)

## 摘要
[summary]: #summary

引入一個新的巨集 `core::mem::offset_of!`，其求值結果為一個常數，包含某個型別中某個欄位的位元組偏移量。

具體來說，此 RFC 允許如下用法：

```rs
use core::mem::offset_of;

const EXAMPLES: &[usize] = &[
    offset_of!(Struct, b),
    offset_of!(TupleStruct, 0),
    offset_of!(Union, y),
    offset_of!((i32, u32), 1),
    offset_of!(inner::SubmodGeneric<i32>, pub_field),
];

struct Struct { a: u64, b: &'static str }
struct TupleStruct(u8, i32);
union Union { x: u8, y: u64 }

mod inner {
    pub struct SubmodAndGeneric<T> {
        private_field: T,
        pub pub_field: u8,
    }
}
```

## 動機
[motivation]: #motivation

型別佈局資訊在低階程式碼中非常常用，特別是在進行序列化、FFI 或實作資料結構時。

雖然所需的資訊通常僅限於給定型別的大小和所需對齊方式，但有時也需要存取型別欄位的相關資訊，最常見（也最基本）的是欄位在包含它的型別中的偏移量（以位元組為單位）。

目前，Rust 的標準函式庫提供了良好的明確 API 來提供給定型別的大小和對齊方式資訊（具體來說，`core::mem` 有 `size_of`、`align_of`、`size_of_val` 和 `align_of_val`）。遺憾的是，它沒有提供任何用於確定欄位偏移量的 API，而是讓使用者基於隱式提供的佈局資訊來計算。

這是一個令人遺憾的缺口，我們已經看到無數的替代方案，它們在生態系中造成了無盡的麻煩。問題在於，雖然以這種方式恢復佈局資訊在 Rust 中完全可行（使用相同的技術甚至可以恢復大小和對齊方式），但要正確地做到這一點非常微妙。大多數看似明顯的實作實際上是錯誤的，通常是因為它們觸發了未定義行為。

不幸的是，這也意味著它們往往一開始能正常運作，但存在成為「定時炸彈」的風險，可能在未來的 Rust 或 LLVM 版本中失效。

這不是理論上的擔憂，不正確的 `offset_of` 實作曾經造成過大規模的破壞（例如當 `mem::zeroed` 開始執行有效性檢查時），而且可能再次發生（例如 `deref_nullptr` lint 揭露了大量包含不正確實作的程式碼）。

遺憾的是，之前沒有很好的替代方案。通常，給使用者的建議是：

1. 使用一個 crate，例如 `memoffset` 和 `bytemuck` 都有 `offset_of!` 的實作。
2. 硬編碼常數。

兩者都有若干缺點，但即使函式庫程式碼可以完美地執行此操作，本 RFC 作者認為這個操作足夠基本，標準函式庫至少應該提供此實作。

## 指南層級的說明
[guide-level-explanation]: #guide-level-explanation

在低階程式碼中，你可能會發現需要知道型別中欄位的位元組偏移量。這可以透過 `core::mem::offset_of!` 巨集來完成。

`core::mem::offset_of!` 接受兩個引數：持有欄位的型別，以及欄位的名稱。例如，如果你有：

```rs
#[repr(C)]
struct Vertex {
    tex: [u16; 2],
    pos: [f32; 3],
}
```

那麼你可以使用 `core::mem::offset_of!(Vertex, tex)` 來取得 `tex` 開始的位元組偏移量，以及 `core::mem::offset_of!(Vertex, pos)` 來取得 `pos` 開始的位元組偏移量。

在這個範例中，我們也指定了要使用的佈局演算法，所以我們知道 `offset_of!(Vertex, tex)` 將會是 0，而 `offset_of!(Vertex, pos)` 將會是 4。

然而，如果沒有使用 `#[repr(...)]`，編譯器可以自由地以它偏好的任何順序放置 `Vertex` 的欄位（即使它們與 struct 宣告中書寫的欄位順序不同），所以無法提前知道欄位的位置。

幸好，`offset_of!` 在這裡仍然可以使用：

```rs
// 不需要 `#[repr()]`！
struct Vertex {
    tex: [u16; 2],
    pos: [f32; 3],
}
// 這次讓我們定義一些包含偏移量值的常數，
// 如果你需要多次使用它們，這樣更容易閱讀。
const OFFSET_VERTEX_TEX: usize = core::mem::offset_of!(Vertex, tex);
const OFFSET_VERTEX_POS: usize = core::mem::offset_of!(Vertex, pos);
```

如你所見，用法與之前相同，但因為我們沒有指定 `#[repr(C)]`，編譯器可能已經改變了順序或位置，所以值可能不同——`pos` 位於偏移量 0 是完全可能的！幸好，透過使用 `core::mem::offset_of!`，這段程式碼無論如何都是正確的，即使佈局演算法在未來發生變化也會繼續保持正確。

### 在其他型別上使用 `offset_of!`

如果你的型別沒有具名欄位，`offset_of!` 仍然可以使用。對於元組和元組 struct，欄位的「名稱」就是你存取它時使用的數值。例如：

```rust
// 適用於元組 struct
struct KeyVal(&'static str, Vec<u8>);
const OFFSET_KV_KEY: usize = core::mem::offset_of!(KeyVal, 0);
const OFFSET_KV_VAL: usize = core::mem::offset_of!(KeyVal, 1);
// 或者匿名元組。
const OFFSET_ANON_KEY: usize = core::mem::offset_of!((&'static str, Vec<u8>), 0);
const OFFSET_ANON_VAL: usize = core::mem::offset_of!((&'static str, Vec<u8>), 1);
```

最後，`offset_of!` 也可以用來計算 union 中欄位的偏移量。雖然這可能令人驚訝，但編譯器允許在非 `#[repr(C)]` 的 union 中，在欄位前方放置填充，這將導致非零的欄位偏移量。

```rs
use core::mem::offset_of;
union Buffer {
    metadata: [u64; 3],
    datadata: [u8; 1024 * 1024 * 32],
}
const METADATA_OFFSET: usize = offset_of!(Buffer, metadata);
```

### 限制

有一些值得提及的限制。不過其中一些可能在未來被放寬。

1. 也許不令人意外的是，它遵守隱私性規則，因此你對 `offset_of!` 使用的型別和欄位都必須對呼叫 `offset_of!` 的程式碼可見。

2. 持有欄位的型別必須是 `Sized`，所以嘗試計算像 `offset_of!((i32, [u32]), 1)` 這樣 slice 開始的位置是不支援的。

3. 與 C 和 C++ 中的 `offsetof` 相比，你無法存取巢狀欄位/陣列。也就是說，你不能使用 `offset_of!(Foo, quank.zoop.2.quank[4])`，而是必須手動計算每一步的偏移量並加總。

4. 最後，目前不支援元組、struct 和 union 以外的型別。

## 參考層級的說明
[reference-level-explanation]: #reference-level-explanation

`offset_of` 是從 `core::mem` 匯出的新巨集，其簽名類似於以下內容：

```rs
pub macro offset_of($Container:ty, $field:tt $(,)?) {
    // ...實作由定義決定...
}
```

呼叫此巨集會展開為一個型別為 `usize` 的常數運算式，其求值結果為從 `$Container` 開頭到 `$field` 所在位置的位元組偏移量。

`$Container` 必須可見，且必須是或解析為以下型別之一：

1. 具有具名欄位或匿名/元組風格欄位的 `struct` 或 `union` 型別。

    在這種情況下，`$field` 必須與一個欄位共享名稱或元組索引，該欄位：
    - 存在於 `$Container` 上。
    - 在呼叫 `offset_of!` 的位置可見（但不要求 `$field` 以外的欄位在那裡可見）

2. 匿名元組型別。

    在這種情況下，`$field` 必須是存在於該元組型別上的元組索引（即整數字面值）。

在其他型別上使用會產生錯誤，儘管未來某些情況可能會被放寬（參見[未來可能性][future-possibilities]章節）。

附帶說明：強烈建議實作不要有依賴於 `$Container` 或 `$field` 值的執行時期資源使用。特別是，實作不應該在執行時期堆疊上為 `$Container` 的實例配置空間。

## 缺點
[drawbacks]: #drawbacks

1. 這在編譯時期暴露了佈局資訊，而這些資訊在其他情況下直到執行時期才會暴露。這可能造成類似於 `mem::size_of` 或 `mem::align_of` 的相容性風險，但可能更大，因為它提供了更多資訊。

    話雖如此，此 API 允許查詢在（如果需要在編譯時期使用）否則會被硬編碼的資訊，因此在某些情況下它可能降低相容性風險。

2. 同樣地，這減少了 Rust 實作對 `repr(Rust)` 型別可以使用的動態性。

    例如，它禁止 Rust 實作在同一個已編譯程式的不同執行之間改變 `repr(Rust)` 型別的欄位偏移量（例如透過解釋或程式碼修改），除非它也進行修改以調整 `offset_of!` 的結果（並重新計算衍生常數的值，以及重新產生相關程式碼，...）。

3. 這是大多數程式碼不需要使用的功能，對不熟悉低階程式設計的使用者來說可能會造成困惑。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

一般的理由是，它應該消除為了計算欄位偏移量而需要硬編碼、自行實作或引入第三方 crate 的需求。希望這能盡可能消除障礙。

話雖如此，有若干替代方案，其中一些甚至被考慮過：

1. 什麼都不做，告訴使用者使用 [`memoffset`][memoffset] crate，或硬編碼常數偏移量。

    這個方案沒有被採用，因為這個操作似乎足夠基本，應該由標準函式庫提供，尤其是考慮到它在實際使用中經常被錯誤實作。

2. 新增 `offset_of!`，但不允許在 `#[repr(Rust)]` 型別上使用。

    這會使 `core::mem::offset_of!` 的功能少於 `memoffset` 的實作，或少於使用者手動計算時可以實作的功能。

    在 `#[repr(Rust)]` 型別上需要欄位偏移量的情況不如那麼常見，但在需要向其他系統描述型別佈局精確細節的程式碼中仍然有用，包括接受可配置頂點格式的 GPU API，或包含記錄型別欄位偏移量描述的二進位序列化格式等。

    它對於將欄位投影實作為函式庫功能也很有用，如 [`field-offset`][fieldoffset] 的情況。

3. 要求 `$Container` 的所有欄位在呼叫位置都可見，而不僅僅要求 `$field` 可見。

    如上所述，這會使 `core::mem::offset_of!` 比使用者自行撰寫的版本和/或現成的實作更差。

4. 新增 `offset_of!`，但不允許在常數求值期間使用。

    這意味著需要在常數中存取 `offset_of!` 的使用者必須繼續將欄位偏移量硬編碼為常數，這是不理想的、容易出錯的，並且可能造成相容性風險。

5. 嘗試讓 `addr_of!((*null::<$Container>()).$field) as usize` 用於此目的：

    目前這是未定義行為（由於解參考空指標）且不支援在常數中使用（由於存取原始指標的位址）。改變這兩個問題將具有挑戰性，但可能是可行的。

    這個方案沒有被採用，因為它似乎很困難，比 `core::mem::offset_of` 更難教授（或閱讀），而且在很大程度上與是否提供專用的欄位偏移量 API 是正交的（換句話說，修復這些問題似乎不太可能使 `offset_of!` 顯得多餘）。

6. 等到這可以整合到某個更大的語言功能中，例如 C++ 風格的指標到欄位、Swift 風格的欄位路徑...

    除了避免範圍蔓延外，這個方案沒有被採用，因為 `offset_of!` 不會阻止這些功能在未來出現，甚至可能不會被它們解決。

7. 使用 `offset_of!($Container::$field)` 作為語法。

    這個方案沒有被採用，因為它不太適用於元組，而且似乎可能損害錯誤訊息的品質（例如，如果使用者忘記了 `::$field`，而寫了 `offset_of!(crate::path::to::SomeType)`）。

    此外，這對於未來工作中的某些擴展的泛化性不如現有方案。

8. 改為公開一個高階型別安全的 API，其中 `offset_of` 回傳一個帶有容器和欄位幻影參數的型別（例如，參見 [`field-offset`][fieldoffset] crate，以及下方先前技術章節中的相關說明）：

    這個方案沒有被採用，原因如下：

    1. 欄位投影只是取得欄位偏移量的幾個用例之一，而不是唯一的，甚至不是最常見的。雖然其他用途可以由回傳 `usize` 的函式支援，但似乎最好將這類功能推入生態系。

    2. 將此加入標準函式庫可能會與我們新增欄位投影和/或指標到成員功能的語言功能的能力產生衝突或加以限制。

    這些都不是致命的缺點，但保持簡單和有限似乎更好。這樣的型別安全 API 可以建立在回傳整數的 `offset_of!` 之上。

## 先前技術
[prior-art]: #prior-art

這裡有相當多的先前技術，我將其分為：

1. Crate：提供與此提案類似或等效功能的 Rust 函式庫。
2. 語言：其他提供此資訊存取的語言，無論是作為語言內建功能還是透過函式庫。

### 先前技術：Crate

生態系中有多個 crate 提供 `offset_of!` 實作。[`memoffset`][memoffset] 和 [`bytemuck`][bmuckcrate] 可能是最受歡迎的兩個，它們以不同的方式提供此功能。

- [`memoffset`][memoffset] crate 提供了一個與此提案非常相似的 `offset_of!` 巨集。它是一個相當直接的實作，避免了大多數陷阱，儘管它確實會在堆疊上配置型別的實例，這在除錯建置中可能導致堆疊溢位（編譯器在發佈建置中會移除此配置）。

    在 nightly 版本中，如果啟用了 `unstable_const` cargo 功能，`memoffset::offset_of!` 可以在常數求值期間使用。

- [`bytemuck`][bmuckcrate] crate 有一個 [`offset_of!`][bmuckoffset] 實作，與 `memoffset` 中的不同之處在於它接受三個引數，其中第一個是型別的現有實例（或者，由於其實作方式的特殊性，是對其的參考）。

    這旨在允許不需要 `unsafe` 的實作（因為它是在不清楚如何提供健全的 `offset_of!` 的時期新增的）。

    有趣的是，這個第一個參數可以透過在第一個參數中提供對 const/static 的參考來避免大量堆疊配置（例如 `bytemuck::offset_of!(&SOME_STATIC, SomeTy, field)`）。

    它不支援在常數求值期間使用。

- [`field-offset`][fieldoffset] crate 提供了一個類似於 C++ 中指標到成員功能的高階型別安全 API。它使用 `memoffset` 來實作 `offset_of!`。

    呼叫 `field_offset::offset_of!` 回傳一個 `FieldOffset<Field, Container>` 結構，它透明地包裝 `usize`，同時提供幻影標註以確保它與正確的容器和欄位型別一起使用。它利用此功能提供了一些泛型欄位投影功能，主要圍繞 `Pin`。

[memoffset]: https://crates.io/crates/memoffset/0.6.5
[bmuckcrate]: https://crates.io/crates/bytemuck/1.12.1
[bmuckoffset]: https://docs.rs/bytemuck/1.12.1/bytemuck/macro.offset_of.html
[fieldoffset]: https://crates.io/crates/field-offset/0.3.4

### 先前技術：語言

許多支援低階程式設計的語言都有與此功能等效的東西。

- C 程式語言以 [`offsetof`][coffsetof] 巨集的形式支援此功能，例如：`offsetof(struct some_struct, some_field)` 在精神上等同於此提案的 `offset_of!(SomeStruct, some_field)`。它產生一個整數常數，因此可以在 C 的常數求值等效機制中使用。

    值得注意的是，C 的 `offsetof` 比此 RFC 提出的 `offset_of!` 更強大，因為它支援存取巢狀型別的欄位，甚至可以透過陣列投影，例如 `offsetof(some_type, foo.bar[1].baz)` 是完全允許的。

    擴展 `core::mem::offset_of` 以支援其中一些用例可以在未來完成，如下方的未來可能性章節所討論的。

- C++ 有一個 [`offsetof`][cppoffsetof] 巨集，本質上與 C 的相容，儘管在非「標準佈局」的型別上使用它只是「有條件地支援」（請參閱連結的文件以瞭解引號文字的含義）。

    C++ 還支援透過其指標到成員功能來取得指向欄位的指標。這個功能很強大，雖然它取代了 `offsetof` 的某些用途，但並不能取代所有用途。

- Zig 透過 [`@offsetOf`][zigoffsetof] 函式支援此功能，它接受一個 `type` 和一個包含欄位名稱的 `u8[]` 字串，例如 `@offsetOf(SomeType, "some_field")` 本質上等同於此提案的 `core::mem::offset_of!(SomeType, some_field)`。

    Zig 還支援 [`@bitOffsetOf`][zigbitoffset] 函式，因為 Zig 允許 struct 包含非位元組對齊的欄位（例如位元欄位）。語法和語意在其他方面是相同的。

    這些都是 `comptime` 函式，意味著它們可以在精神上等同於 Rust 常數求值的情境中使用。

- D 語言允許透過每個欄位的屬性來存取偏移量。例如，`SomeType.some_field.offsetof` 本質上等同於此提案的 `core::mem::offset_of!(SomeType, some_field)`。

- Swift 透過 [`MemoryLayout.offset(of:)`][swiftoffset] 函式支援此功能（注意：連結中包含設計的良好概述）。例如，`MemoryLayout<SomeType>.offset(of: \.some_field))` 等同於 `core::mem::offset_of!(SomeType, some_field)`。

    `\.some_field` 語法是部分 key path（Swift 語言功能）。這可以類似於 C 的 `offsetof` 那樣存取巢狀 struct 的欄位，例如：`MemoryLayout<SomeType>.offset(of: \.foo.bar.baz)`。

[coffsetof]: https://en.cppreference.com/w/c/types/offsetof
[cppoffsetof]: https://en.cppreference.com/w/cpp/types/offsetof
[zigoffsetof]: hhttps://ziglang.org/documentation/0.9.1/#offsetOf
[zigbitoffset]: https://ziglang.org/documentation/0.9.1/#bitOffsetOf
[doffsetof]: https://dlang.org/spec/struct.html#struct_field_properties
[swiftoffset]: https://github.com/apple/swift-evolution/blob/ec2028964daeda2600e49aa89fd9e59d2363433b/proposals/0210-key-path-offset.md

## 未解決的問題
[unresolved-questions]: #unresolved-questions

1. 是否應該初始就支援列為「未來可能性」中的任何功能？

## 未來可能性
[future-possibilities]: #future-possibilities

此提案刻意保持最小化，因此有許多未來的可能性。

### 巢狀欄位存取

在 C 中，像 `offsetof(struct some_struct, foo.bar.baz[3].quux)` 這樣的運算式是允許的，其中 `foo.bar.baz[3].quux` 表示到衍生欄位的路徑。這可以有任意的複雜度，存取巢狀 struct 的欄位、執行陣列索引（這通常用於存取超出陣列末尾的位置），等等。Swift 中的 `MemoryLayout.offset` 也提供了類似的功能，它使用更複雜的語言功能來實現。

這從本提案中被省略，因為它不常用，而且通常可以（以犧牲便利性為代價）透過多次呼叫巨集來取代。

此外，未來可以以向後相容的方式新增類似功能，方法是直接允許 `offset_of!(SomeStruct, foo.bar.baz[3].quux)` 這樣的用法，或者要求每個欄位以逗號分隔，如 `offset_of!(SomeStruct, foo, bar, baz, [3], quux)`。

請注意，雖然此範例展示了支援陣列索引的組合，但不清楚這對 Rust 來說是否真的可取。

### 列舉支援（`offset_of!(SomeEnum::StructVariant, field_on_variant)`）

最終，可能會希望允許 `offset_of!` 存取某些列舉的 struct 和元組變體內部的欄位（可能僅限於具有原始整數表示的列舉，例如 `#[repr(C)]`、`#[repr(int)]` 或 `#[repr(C, int)]`——其中 `int` 是 Rust 的原始整數型別之一——u8、isize、u128 等）。

例如，未來可能允許如下用法：

```rs
use core::mem::offset_of;

#[repr(i8)]
enum Event {
    Key { pressed: bool, code: u32 },
    Resize(u32, u32),
}

const EVENT_KEY_CODE: usize = offset_of!(Event::Key, code);
const EVENT_KEY_PRESSED: usize = offset_of!(Event::Key, pressed);

const EVENT_RESIZE_W: usize = offset_of!(Event::Resize, 0);
const EVENT_RESIZE_H: usize = offset_of!(Event::Resize, 1);
```

在此範例中，變體的名稱/路徑用作第一個引數。雖然在低階 FFI 程式碼中有此用例（類似於 `#[repr(int)]` 和 `#[repr(C, int)]` 列舉的用例），但這可能需要進一步的設計工作，留待未來處理。

一個缺點是，不清楚如何在上面提出的「巢狀欄位存取」中支援這些型別，因此如果未來我們決定支援其中之一，可能需要對另一個做出決定。

### `memoffset::span_of!` 功能

`memoffset` crate 支援 [`span_of!`][spanof] 巨集（使用方式為 `memoffset::span_of!(SomeType, some_field)`），它展開為一個 `Range<usize>`，指示 `SomeType` 中哪些位元組來自欄位 `some_field`。

此用例比 `offset_of!` 更為有限，因此從本提案中被省略。話雖如此，如果這證明足夠有用，未來在 `core::mem` 中新增類似的巨集將很簡單。

[spanof]: https://docs.rs/memoffset/0.6.5/memoffset/macro.span_of.html

### 支援具有未定大小欄位的型別

#### ...透過 `offset_of_val!`

目前，我們不支援在未定大小型別上使用。也就是 `(A, B, ... [T])` 和/或 `(A, B, ..., dyn Foo)`，或它們在 struct 中的等效形式。

原因是未定大小欄位的偏移量並不總是已知的，例如 `(Foo, dyn SomeTrait)` 中最後一個欄位的情況，其偏移量取決於具體型別是什麼。值得注意的是，當你存取這樣的欄位時，編譯器必須從 vtable 中讀取對齊方式。

這等同於無法確定 `?Sized` 型別的大小和/或對齊方式，我們透過讓使用者提供他們感興趣的實例來解決，如 `core::mem::{size_of_val, align_of_val}`，所以我們可以提供類似的 `core::mem::offset_of_val!($val, $Type, $field)` 來支援此情況。

未來新增此功能是合理的，但目前先省略。

#### ...僅禁止邊界情況

我們目前*不*靜態知道欄位偏移量的唯一情況是，當使用者請求未定大小欄位的偏移量，且該未定大小欄位是 trait 物件時。

我們可以為以下情況提供偏移量：

1. 未定大小欄位之前的欄位，如 `offset_of!((i32, dyn Send), 0)`。

2. 未定大小欄位本身，如果它是一個不需要讀取中繼資料就能知道偏移量的型別，例如 `[T]`、`str`，以及以它們結尾的型別，如 `offset_of!((i32, [u16]), 1)` 或 `offset_of!((u16, (i64, str)), 2)`。

允許這些與 `core::mem::align_of` 有些不一致，後者在某些情況下（如 slice）可以提供對齊方式，但你必須對所有 `?Sized` 型別使用 `core::mem::align_of_val`（誠然，允許 `align_of::<[T]>()` 可能不太引人注目，因為它始終與 `align_of::<T>()` 相同）。

無論如何，我們最終開始允許這些是完全向後相容的，而對於尾部 slice/str 的情況，似乎很難確定允許的情況而不冒著使潛在未來功能（如自訂 DST、extern 型別，或我們可能想新增的其他未定大小型別）複雜化的風險。

因此，這留待未來的工作。

### Trait 中的欄位

如果未來新增了 trait 中的欄位支援，那麼當 `offset_of!` 應用於具有欄位的 trait 型別的泛型值時，它的行為將是一個待解決的問題。同樣地，如果新增了 `offset_of_val!`，它將與具有欄位的 trait 的 trait 物件互動。

在任一情況下，這可以被禁止或允許，但由於 trait 中的欄位尚不存在，這些決定目前被推遲。
