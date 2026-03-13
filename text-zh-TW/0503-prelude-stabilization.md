> 本文為 [RFC 0503](https://rust-lang.github.io/rfcs/0503-prelude-stabilization.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-12-20
- RFC PR: [rust-lang/rfcs#503](https://github.com/rust-lang/rfcs/pull/503)
- Rust Issue: [rust-lang/rust#20068](https://github.com/rust-lang/rust/issues/issues/20068)

## 摘要

透過移除 `std::prelude` 模組中較少使用的功能來穩定化該模組。

## 動機

標準函式庫的 prelude 預設會被引入所有 Rust 程式中，因此在穩定化標準函式庫時，這是一個相當重要的模組。prelude 的主要任務包括：

* prelude 用於代表那些否則會出現在幾乎所有 Rust 模組中的引入項目。因此進入 prelude 的門檻相當高，因為它幾乎不可能以向下相容的方式進行修改。
* 像 `str` 和 `char` 這樣的原始型別無法附加固有方法。為了提供方法，必須使用擴充特徵（extension trait）。所有這些特徵都是 prelude 的成員，以便在語言定義的型別上啟用方法。

本 RFC 目前著重於從 prelude 中移除功能，而非新增功能。在 1.0 之前仍可繼續新增，並將逐案評估。移除或保留的理由將於下方說明。

## 詳細設計

目前的 `std::prelude` 模組已複製到本 RFC 的文件中，下方應列出並分類每個重新匯出項目。每種型別的保留理由以行內方式說明。

### 保留的重新匯出項目

本節提供本 RFC 所提議的確切 prelude 內容：

```rust
// Box 是 Rust 中無所不在的型別，用於表示具有已知固定地址的記憶體配置。
// 它也是所有權型別的典範範例之一，出現在許多範例和測試中。
// 由於其常見用途，Box 型別被保留在 prelude 中。
pub use boxed::Box;

// 這兩個特徵的存在是為了在 `char` 原始型別上提供方法。
// 這兩個特徵將被合併為 `std::char` 模組中的一個 `CharExt` 特徵，
// 而非重新匯出兩個特徵。
pub use char::{Char, UnicodeChar};

// 在 Rust 中處理參考時，最常見的操作之一是使用 `clone()` 方法
// 將參考提升為所有權值。作為幾乎所有程式都會使用的核心概念，
// 此特徵被包含在 prelude 中。
pub use clone::Clone;

// 預期這些特徵在泛型約束中的使用頻率遠高於手動實作的情況。
// 這些特徵在約束中的常見用途，提供了比較兩個值的基本能力，
// 這就是將它們包含在 prelude 中的原因。
pub use cmp::{PartialEq, PartialOrd, Eq, Ord};

// 迭代器是標準函式庫中最核心的原始元素之一，
// 用於在任何類型的資料序列之間進行互通。
// 由於廣泛使用，這些特徵和擴充特徵都存在於 prelude 中。
//
// 如果實作了方法的通用 where 子句，`Iterator*Ext` 特徵可以被移除，
// 目前包含它們是為了代表今日提供的功能。
// 除了 `Iterator` 之外的各種特徵，例如 `DoubleEndedIterator`
// 和 `ExactSizeIterator`，是為了確保方法像 `Iterator` 方法一樣可用。
pub use iter::{DoubleEndedIteratorExt, CloneIteratorExt};
pub use iter::{Extend, ExactSizeIterator};
pub use iter::{Iterator, IteratorExt, DoubleEndedIterator};
pub use iter::{IteratorCloneExt};
pub use iter::{IteratorOrdExt};

// 作為核心語言概念以及泛型上常用的約束，這些 kind 預設都包含在 prelude 中。
// 但請注意，prelude 中確切的 kind 集合將由本模組的穩定化來決定。
pub use kinds::{Copy, Send, Sized, Sync};

// Rust 的基本原則之一是所有權，理解型別的移動是其關鍵所在。
// `drop` 函式雖然是一個便利功能，但它代表了所有權和放棄所有權的概念，
// 因此被包含在 prelude 中。
pub use mem::drop;

// 如下所述，很少有 `ops` 特徵會繼續保留在 prelude 中。
// 然而 `Drop` 因為與 `drop` 函式許多相似的理由而脫穎而出。
pub use ops::Drop;

// 與 `cmp` 特徵類似，這些特徵預期會相當常見地作為泛型約束，
// 以表示一個可以執行的待處理計算。
pub use ops::{Fn, FnMut, FnOnce};

// `Option` 型別是 Rust 中最常見且無所不在的型別之一，
// 這理所當然地使它及其兩個變體都被包含在 prelude 中。
pub use option::Option::{mod, Some, None};

// 為了在原始指標上提供方法，這兩個特徵被包含在 prelude 中。
// 預計這些特徵將被重新命名為 `PtrExt` 和 `MutPtrExt`。
pub use ptr::{RawPtr, RawMutPtr};

// 此型別的包含理由與 `Option` 型別相同。
pub use result::Result::{mod, Ok, Err};

// 提供切片家族的所有特徵，是為了匯出語言切片型別上的方法。
// `SlicePrelude` 和 `SliceAllocPrelude` 將被合併為 `std::slice` 模組中的
// 一個 `SliceExt` 特徵。許多其餘的特徵需要方法上的通用 where 子句
// 才能合併到 `SliceExt` 特徵中，這在 1.0 之前可能無法實現。
pub use slice::{SlicePrelude, SliceAllocPrelude, CloneSlicePrelude};
pub use slice::{CloneSliceAllocPrelude, OrdSliceAllocPrelude};
pub use slice::{PartialEqSlicePrelude, OrdSlicePrelude};

// 這些特徵和上述特徵一樣，是在切片上提供固有方法，
// 但不是合併到 `SliceExt` 的候選項。儘管如此，
// 這些常見操作被包含在內，目的是為語言定義的型別新增方法。
pub use slice::{BoxedSlicePrelude, AsSlice, VectorVector};

// str 家族的特徵在 `str` 型別上提供固有方法。
// `StrPrelude`、`StrAllocating` 和 `UnicodeStrPrelude` 特徵都將被
// 合併為一個 `StrExt` 特徵並在 prelude 中重新匯出。
// `Str` 特徵本身將在 `str` 模組的穩定化中處理，但目前為了一致性而保留。
// 同樣地，`StrVector` 特徵仍在穩定化中，但為了一致性而保留。
pub use str::{Str, StrPrelude};
pub use str::{StrAllocating, UnicodeStrPrelude};
pub use str::{StrVector};

// 作為標準函式庫預設的所有權字串型別，`String` 被提供在 prelude 中。
// `Box` 被包含的許多相同理由也適用於 `String`。
pub use string::String;

// 將型別轉換為 `String` 被視為一種足夠常見的操作，
// 因此將此特徵包含在 prelude 中。
pub use string::ToString;

// 包含理由與 `String` 和 `Box` 相同。
pub use vec::Vec;
```

### 要移除的重新匯出項目

以下所有重新匯出項目目前都存在於 prelude 中，本 RFC 提議將其移除。

```rust
// 雖然這些特徵目前存在於 prelude 中，但使用與每個特徵相關的語言語法
// 並不需要它們在作用域內。這些特徵在泛型約束中也很少使用，
// 因此主要用於 `impl` 區塊。由於不需要將它們包含在 Rust 的所有模組中，
// 這些特徵都從 prelude 中移除。
pub use ops::{Add, Sub, Mul, Div, Rem, Neg, Not};
pub use ops::{BitAnd, BitOr, BitXor};
pub use ops::{Deref, DerefMut};
pub use ops::{Shl, Shr};
pub use ops::{Index, IndexMut};
pub use ops::{Slice, SliceMut};

// 現在語言已有 tuple 索引功能，這些特徵不再必要，可以棄用。
pub use tuple::{Tuple1, Tuple2, Tuple3, Tuple4};
pub use tuple::{Tuple5, Tuple6, Tuple7, Tuple8};
pub use tuple::{Tuple9, Tuple10, Tuple11, Tuple12};

// 與 ASCII 資料互通不一定是核心語言操作，
// 且 ascii 模組本身目前正在進行穩定化。
// 最終設計可能只有一個特徵（而非這裡列出的許多個）。
// prelude 將負責在原始型別上提供尊重 Unicode 的方法，
// 同時要求手動引入 ASCII 特定的操作。
pub use ascii::{Ascii, AsciiCast, OwnedAsciiCast, AsciiStr};
pub use ascii::IntoBytes;

// 包含此特徵主要是舊行為的遺留產物，
// `into_cow` 方法並不需要普遍可用。
// 雖然主要用於泛型約束，但此特徵本身並不像 `FnMut` 那樣常用。
pub use borrow::IntoCow;

// `c_str` 模組目前也在進行穩定化，但 `to_c_str` 不太可能成為
// 幾乎所有 Rust 程式碼中的常見操作，因此此特徵即使通過穩定化，
// 也會從 prelude 中移除。
pub use c_str::ToCStr;

// 此特徵在 `std::cmp` 模組中是 `#[experimental]`，
// 而 prelude 旨在成為 Rust 的穩定子集。
// 如果後來標記為 `#[stable]`，該特徵可能重新進入 prelude，
// 但在此之前將被移除。
pub use cmp::Equiv;

// `Ordering` 列舉及其變體在 Rust 程式碼中實際使用相當罕見。
// `Ord` 和 `PartialOrd` 特徵的實作者可能需要引入這些名稱，
// 但預計整體 Rust 程式碼不需要將這些名稱放在 prelude 中。
pub use cmp::Ordering::{mod, Less, Equal, Greater};

// 有了語言定義的 `..` 語法，`range` 函式就不再需要保留在 prelude 中了。
// 然而本 RFC 建議在 `..` 語法實作之前將此函式保留在 prelude 中，
// 以提供更平滑的棄用策略。
pub use iter::range;

// `FromIterator` 特徵不需要存在於 prelude 中，
// 因為它不是為迭代器新增方法，而且主要只需要由實作者引入，
// 這不夠常見而無法包含。
pub use iter::{FromIterator};

// 與 `cmp::Equiv` 類似，這兩個迭代器是 `#[experimental]` 的，
// 因此從 prelude 中移除。
pub use iter::{RandomAccessIterator, MutableDoubleEndedIterator};

// I/O 穩定化很快就會有自己的 RFC，該 RFC 的一部分涉及
// 建立一個 `std::io::prelude` 模組，這些特徵將成為其新家。
// 然而本 RFC 提議在 I/O 穩定化完成之前將這些保留在當前 prelude 中。
pub use io::{Buffer, Writer, Reader, Seek, BufferPrelude};

// 這兩個特徵是舊版 `std::num` 模組的遺留產物，不再需要包含在 prelude 中。
// 它們的方法不常被呼叫，也不常被當作約束使用，
// 不足以合理化它們在 prelude 中的存在。
pub use num::{ToPrimitive, FromPrimitive};

// 作為 Path 穩定化 RFC 的一部分，這些特徵和結構體將從 prelude 中移除。
// 請注意，現在開啟 File 的人機互動性會降低，因為必須引入 `Path`，
// 但最終由於 `AsPath` 特徵，引入 `Path` 將不再必要。
// 更多詳細資訊可以在 path 穩定化 RFC 中找到。
pub use path::{GenericPath, Path, PosixPath, WindowsPath};

// 此函式作為 `FromStr::from_str` 關聯函式的便利函式被包含在 prelude 中。
// 然而，包含此方法與例如缺乏包含 `default` 方法不一致。
// 也不一定認為 `from_str` 足夠常見以合理化其包含。
pub use str::from_str;

// 此特徵目前只為 `Vec<Ascii>` 實作，
// 這可能會作為 `std::ascii` 穩定化的一部分而被移除，
// 從而使該特徵及其在 prelude 中的存在變得過時。
pub use string::IntoString;

// Rust 關於並發程式的故事從一開始就在不斷演變，
// prelude 不一定總能跟上。訊息傳遞只是 Rust 提供的並發原始元素之一，
// 將其包含在 prelude 中可能會給人錯誤的印象，
// 認為它是 Rust 提供的*唯一*並發原始元素。
// 為了在 Rust 的並發故事中提供更統一的呈現，
// 這些原始元素將從 prelude 中移除（並且很快也會移至 std::sync）。
//
// 此外，雖然生成新執行緒是並發程式設計中的常見操作，
// 但在一般程式碼中並不是頻繁的操作。例如，即使是高度並發的應用程式
// 也可能最終只在一兩個地方呼叫 `spawn`，
// 這不一定能合理化將其包含在所有 Rust 程式碼的 prelude 中。
pub use comm::{sync_channel, channel};
pub use comm::{SyncSender, Sender, Receiver};
pub use task::spawn;
```

### 移至內部 `v1` 模組

本 RFC 也提議將所有重新匯出移至 `std::prelude::v1` 模組，而非直接在 `std::prelude` 內。編譯器將開始注入 `use std::prelude::v1::*`。

這是一個預先性的移動，以幫助隨時間推移為 prelude 模組提供成長空間。任何重新匯出幾乎不可能以向下相容的方式被新增到 prelude 中，因此較新的 prelude（隨著時間推移可能會發生）將必須存在於新模組中。如果標準函式庫隨著時間推移增加了多個 prelude，預計 crate 將能夠指定它們希望使用哪個 prelude 來編譯。然而，這個功能被留作未解決的問題，而移至內部 `v1` 模組只是為這個可能在未來發生的移動做準備。

prelude 隨時間推移的版本控制方案（如果發生的話）也被本 RFC 留作未解決的問題。

## 缺點

為了聚焦於 prelude 的核心目標，從 prelude 中移除了相當大量的功能，但這不幸意味著目前使用這些重新匯出項目的程式碼中必須新增許多引入。然而，預計最痛苦的移除在未來將有大致相同人機互動性的替代方案。例如：

* 移除 `Path` 及相關項目將透過 `AsPath` 特徵在無需引入的情況下保留目前的人機互動性水準。
* 移除 `iter::range` 將透過*更*人性化的 `..` 語法來替代。

許多其他最初看起來難以遷移的情況，都旨在與當今其他 Rust 慣例和實踐保持一致。例如，養成引入已實作特徵（例如 `ops` 特徵）的習慣，與許多實作的工作方式是一致的。同樣地，移除同步原始元素允許在 Rust 提供的所有並發原始元素的使用上保持一致性。

## 替代方案

上文已討論了許多替代方案，否則本節大體上可以用在上述「保留」和「移除」部分之間移動重新匯出項目的各種排列組合來填充。

## 未解決的問題

本 RFC 對於從 prelude 中移除功能相當積極，但尚不清楚這是否有必要。如果 Rust 獲得了以某種方式向下相容地修改 prelude 的能力（例如引入可以選擇加入的多個 prelude），那麼積極的移除可能就沒有必要了。

如果以某種形式允許使用者定義的 prelude，也不清楚這將如何影響標準函式庫 prelude 中以某種形式包含重新匯出項目。
