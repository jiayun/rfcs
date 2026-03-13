> 本文為 [RFC 2307](https://rust-lang.github.io/rfcs/2307-concrete-nonzero-types.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `concrete-nonzero-types`
- Start Date: 2018-01-21
- RFC PR: [rust-lang/rfcs#2307](https://github.com/rust-lang/rfcs/pull/2307)
- Rust Issue: [rust-lang/rust#49137](https://github.com/rust-lang/rust/issues/49137)

## 摘要
[summary]: #summary

新增 `std::num::NonZeroU32` 以及另外十一個具體型別（每種基本整數型別各一個），
用以取代並棄用 `core::nonzero::NonZero<T>`。
（非零／非空的原始指標可透過
[`std::ptr::NonNull<U>`](https://doc.rust-lang.org/nightly/std/ptr/struct.NonNull.html) 取得。）

## 背景
[background]: #background

`&T` 與 `&mut T` 型別在記憶體中以指標表示，
且型別系統確保它們始終有效。
特別是，它們永遠不會是 NULL。
至少自 2013 年起，rustc 便利用這一特性，
將 `Option<&T>` 和 `Option<&mut T>` 的記憶體表示最佳化為與 `&T` 和 `&mut T` 相同，
以被禁止的 NULL 值代表 `Option::None`。

後來（仍在 Rust 1.0 之前），
加入了一個泛型包裝型別 `core::nonzero::NonZero<T>`，
用來將此最佳化延伸至原始指標（如 `Box<T>` 或 `Vec<T>` 等型別中使用的指標）和整數，
在型別系統中編碼它們不能為 null／零。
其目前的 API 為：

```rust
#[lang = "non_zero"]
#[unstable]
pub struct NonZero<T: Zeroable>(T);

#[unstable]
impl<T: Zeroable> NonZero<T> {
    pub const unsafe fn new_unchecked(x: T) -> Self { NonZero(x) }
    pub fn new(x: T) -> Option<Self> { if x.is_zero() { None } else { Some(NonZero(x)) }}
    pub fn get(self) -> T { self.0 }
}

#[unstable]
pub unsafe trait Zeroable {
    fn is_zero(&self) -> bool;
}

impl Zeroable for /* {{i,u}{8, 16, 32, 64, 128, size}, *{const,mut} T where T: ?Sized} */
```

這些不穩定 API 的追蹤 issue 為
[rust#27730](https://github.com/rust-lang/rust/issues/27730)。

[`std::ptr::NonNull`](https://doc.rust-lang.org/nightly/std/ptr/struct.NonNull.html)
已於 [Rust 1.25 中穩定化](https://github.com/rust-lang/rust/pull/46952)，
在原始指標上進一步封裝 `NonZero` 並新增了指標專用的 API。

## 動機
[motivation]: #motivation

由於 `NonNull` 已涵蓋指標的使用情境，`NonZero` 的剩餘使用情境為整數。

目前 API 的一個問題是，
當 `T` 是原始指標或基本整數型別以外的某種型別時，
`NonZero<T>` 或 `Option<NonZero<T>>` 會發生什麼、或*應該*發生什麼，
都不甚明確。
特別是，`std` 以外的 crate 可以為其任意型別實作 `Zeroable`，
因為它是一個公開的特徵。

為了完全避免這個問題，
本 RFC 提議將泛型型別和特徵替換為 `std::num` 中的十二個具體型別，
每種基本整數型別各一個。
這與現有的原子整數型別（例如 `std::sync::atomic::AtomicU32`）類似。

## 使用者指南層級說明
[guide-level-explanation]: #guide-level-explanation

當某個整數值因演算法的運作方式而永遠不會為零時，
可以在型別系統中編碼這個事實，
例如使用 `NonZeroU32` 型別來取代 `u32`。

這讓接收此值的程式碼可以安全地做出某些假設，
例如，以此值除法不會引發 `attempt to divide by zero` panic。
這也可能讓編譯器進行某些記憶體最佳化，
例如 `Option<NonZeroU32>` 所佔用的空間可能不超過 `u32`
（以零表示 `None`）。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

在 `core::num` 中定義並使用一個新的私有 `macro_rules!` 巨集，
展開為如下的十二組項目，分別對應：

* `u8`
* `u16`
* `u32`
* `u64`
* `u128`
* `usize`
* `i8`
* `i16`
* `i32`
* `i64`
* `i128`
* `isize`

這些型別也會重新匯出至 `std::num`。

```rust
#[derive(Copy, Clone, Eq, PartialEq, Ord, PartialOrd, Hash)]
pub struct NonZeroU32(NonZero<u32>);

impl NonZeroU32 {
    pub const unsafe fn new_unchecked(n: u32) -> Self { Self(NonZero(n)) }
    pub fn new(n: u32) -> Option<Self> { if n == 0 { None } else { Some(Self(NonZero(n))) }}
    pub fn get(self) -> u32 { self.0.0 }
}

impl fmt::Debug for NonZeroU32 {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        fmt::Debug::fmt(&self.get(), f)
    }
}

// Similar impls for Display, Binary, Octal, LowerHex, and UpperHex
```

此外，`core::nonzero` 模組及其內容（`NonZero` 和 `Zeroable`）
將被棄用，並附上建議使用 `ptr::NonNull` 或 `num::NonZero*` 的警告訊息。

幾個發布週期後，該模組將對 libcore 變為私有，並精簡為：

```rust
/// Implementation detail of `ptr::NonNull` and `num::NonZero*`
#[lang = "non_zero"]
#[derive(Copy, Clone, Eq, PartialEq, Ord, PartialOrd, Hash)]
pub(crate) struct NonZero(pub(crate) T);

impl<T: CoerceUnsized<U>> CoerceUnsized<NonZero<U>> for NonZero<T> {}
```

`Option<&T>` 的記憶體佈局是 Rust 語言的一項
[已記錄的](https://doc.rust-lang.org/nomicon/other-reprs.html#reprc)
保證。
本 RFC **不**提議將此保證延伸至這些新型別。
例如，`size_of::<Option<NonZeroU32>>() == size_of::<NonZeroU32>()` 不一定成立。
在目前的 rustc 中確實如此，
但其他替代的 Rust 實作可以將 `num::NonZero*` 純粹定義為函式庫型別。

## 缺點
[drawbacks]: #drawbacks

這增加了標準函式庫不斷擴張的 API 範圍。

## 理由與替代方案
[alternatives]: #alternatives

* 非零整數的記憶體佈局最佳化在 rustc 中主要存在，
  是因為其實作與非空指標非常接近（甚至相同）。
  但也許它們還不夠實用，不足以為此提供任何專用的公開 API。
  `core::nonzero` 可以在不新增 `num::NonZero*` 的情況下被棄用並變為私有，
  只由 `ptr::NonNull` 公開此類功能。

* 另一方面，
  也許對整數而言，零並不像 NULL 對指標那般「特別」。
  也許我們不應考慮 `num::NonZero*`，而應考慮某種其他功能，
  以便建立將值限制在任意子範圍內的整數包裝型別
  （讓編譯器知道這一點以進行記憶體佈局最佳化），
  類似於 [PR #45225](https://github.com/rust-lang/rust/pull/45225)
  將基本型別 `char` 限制在 `0 ..= 0x10FFFF` 的方式。
  讓整個位元組可用，能解鎖比單一值更多的潛在未來最佳化。

  然而，目前尚無此類功能的設計提案，而 `NonZero` 已有實作。
  作者的立場是應新增 `num::NonZero*`，
  因為它仍然實用，可以更早穩定化，
  且不妨礙日後新增其他語言功能。

* 針對「如果 `Zeroable` 為其他型別實作」的問題，
  有人建議通過讓該特徵永久不穩定，
  或實際上變為私有（將其移至私有模組並保持 `pub trait` 以規避*私有型出現在公開中*的 lint），
  來防止此類 `impl`。
  作者認為，此類濫用穩定性或私有性系統的做法
  不應出現在穩定的 API 中。
  （提及像 `RangeArgument` 這樣尚不穩定但有穩定化路徑的特徵的穩定 API，
  濫用程度較輕。）

* 儘管如此，我們仍可以對「任意型別的 `Zeroable`」給出某個答案，
  實作並測試它，以現有形式穩定化 `NonZero<T>` 和 `Zeroable`
  （重新匯出至 `std`），並不新增 `num::NonZero*`。

* 新型別可以不放在 `std::num`，而放在其他位置，
  例如以各自基本型別命名的模組中。
  例如 `std::u32::NonZeroU32` 或 `std::u32::NonZero`。
  前者看起來冗餘，
  而後者若直接匯入型別本身而不是匯入模組並使用 `u32::NonZero` 的限定路徑，
  可能導致程式碼看起來模稜兩可。

* 我們可以捨棄有號整數的 `NonZeroI*` 包裝型別。
  本 RFC 納入它們是因為容易實作，
  但作者目前見到的所有非零整數使用案例都是無號整數。
  這將使新型別數量從 12 個減少到 6 個。

## 未解決的問題
[unresolved]: #unresolved-questions

例如 `Option<NonZeroU32>` 的記憶體佈局是否應該是語言保證？

關於限制在任意子範圍內的整數型別之新語言功能的設計討論（見第二個未解決問題），
不在本 RFC 的範疇之內。
將此類功能的潛在存在作為**不**新增非零整數型別的理由加以討論，
則在範疇之內。
