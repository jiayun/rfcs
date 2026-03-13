> 本文為 [RFC 0369](https://rust-lang.github.io/rfcs/0369-num-reform.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-09-16
- RFC PR: [rust-lang/rfcs#369](https://github.com/rust-lang/rfcs/pull/369)
- Rust Issue: [rust-lang/rust#18640](https://github.com/rust-lang/rust/issues/18640)

## 摘要

本 RFC 是為 `std::num` 模組的 API 穩定化所做的準備。提案內容是完成在
[@bjz 的數值階層反轉](https://github.com/rust-lang/rust/issues/10387) 中開始的簡化工作。

大致上，提案是將 `std::num` 中剩餘的數值階層合併，並僅提供有限的泛型程式設計支援（大致上僅針對依大小而異的原始數值型別）。提供詳細數值階層的特徵可以且應該透過 Cargo 生態系統另行提供。

因此，本 RFC 提案將目前 `std::num` 提供的大多數特徵扁平化或移除，並整體上盡可能簡化該模組，以便為 API 穩定化做準備。

## 動機

### 歷史背景

從 2013 年初開始，曾有
[一項努力](https://github.com/rust-lang/rust/issues/4819) 致力於為 Rust 設計一套完整的「數值階層」：一組對多種數值及其他代數物件進行分類的特徵集合。其目的是允許針對代數結構撰寫高度泛型的程式碼，再將其實例化到特定型別。

這個階層涵蓋了 bigint 等結構，也包括原始整數和浮點型別。這是一項龐大且持續多時的社群努力。

後來，[人們認識到](https://github.com/rust-lang/rust/issues/10387) 在 `libstd` 中建構這樣的階層是不妥的：

> @bjz #4819 所產生的 API 試圖像 Haskell 一樣，將原始數值和更高層次的數學概念融合成一個 API。這導致了一個醜陋的混合體，兩個目標都未能充分達成。我認為 libstd 應該專注於為基礎數值型別實作基本運算，僅此而已。將更高層次的概念留給 libnum 或未來的社群專案。

`std::num` 模組因此一直在緩慢地從龐大的特徵階層*遷移*至更簡單的架構，僅提供原始資料型別的 API：這就是
[@bjz 的數值階層反轉](https://github.com/rust-lang/rust/issues/10387)。

在此努力的同時，已有外部數值套件，例如
[@bjz 的 num-rs](https://github.com/bjz/num-rs)。

但我們尚未完成。

### 現況

`std::num` 模組仍然包含相當多的特徵，將數值的各種功能細分：

```rust
pub trait Zero: Add<Self, Self> {
    fn zero() -> Self;
    fn is_zero(&self) -> bool;
}

pub trait One: Mul<Self, Self> {
    fn one() -> Self;
}

pub trait Signed: Num + Neg<Self> {
    fn abs(&self) -> Self;
    fn abs_sub(&self, other: &Self) -> Self;
    fn signum(&self) -> Self;
    fn is_positive(&self) -> bool;
    fn is_negative(&self) -> bool;
}

pub trait Unsigned: Num {}

pub trait Bounded {
    fn min_value() -> Self;
    fn max_value() -> Self;
}

pub trait Primitive: Copy + Clone + Num + NumCast + PartialOrd + Bounded {}

pub trait Num: PartialEq + Zero + One + Neg<Self> + Add<Self,Self> + Sub<Self,Self>
             + Mul<Self,Self> + Div<Self,Self> + Rem<Self,Self> {}

pub trait Int: Primitive + CheckedAdd + CheckedSub + CheckedMul + CheckedDiv
             + Bounded + Not<Self> + BitAnd<Self,Self> + BitOr<Self,Self>
             + BitXor<Self,Self> + Shl<uint,Self> + Shr<uint,Self> {
    fn count_ones(self) -> uint;
    fn count_zeros(self) -> uint { ... }
    fn leading_zeros(self) -> uint;
    fn trailing_zeros(self) -> uint;
    fn rotate_left(self, n: uint) -> Self;
    fn rotate_right(self, n: uint) -> Self;
    fn swap_bytes(self) -> Self;
    fn from_be(x: Self) -> Self { ... }
    fn from_le(x: Self) -> Self { ... }
    fn to_be(self) -> Self { ... }
    fn to_le(self) -> Self { ... }
}

pub trait FromPrimitive {
    fn from_i64(n: i64) -> Option<Self>;
    fn from_u64(n: u64) -> Option<Self>;

    // many additional defaulted methods
    // ...
}

pub trait ToPrimitive {
    fn to_i64(&self) -> Option<i64>;
    fn to_u64(&self) -> Option<u64>;

    // many additional defaulted methods
    // ...
}

pub trait NumCast: ToPrimitive {
    fn from<T: ToPrimitive>(n: T) -> Option<Self>;
}

pub trait Saturating {
    fn saturating_add(self, v: Self) -> Self;
    fn saturating_sub(self, v: Self) -> Self;
}

pub trait CheckedAdd: Add<Self, Self> {
    fn checked_add(&self, v: &Self) -> Option<Self>;
}

pub trait CheckedSub: Sub<Self, Self> {
    fn checked_sub(&self, v: &Self) -> Option<Self>;
}

pub trait CheckedMul: Mul<Self, Self> {
    fn checked_mul(&self, v: &Self) -> Option<Self>;
}

pub trait CheckedDiv: Div<Self, Self> {
    fn checked_div(&self, v: &Self) -> Option<Self>;
}

pub trait Float: Signed + Primitive {
    // a huge collection of static functions (for constants) and methods
    ...
}

pub trait FloatMath: Float {
    // an additional collection of methods
}
```

`Primitive` 特徵主要是為了支援 `#[deriving(FromPrimitive)]` 機制，使從數值型別到類 C `enum` 的轉換更為便利。

`Saturating` 和 `Checked` 特徵提供了對溢位和其他數值錯誤進行特殊處理的運算。

這些特徵幾乎全部都包含在 prelude 中。

除了這些特徵之外，`std::num` 模組還包含數十個自由函式，其中大多數都複製了可透過特徵取得的方法。

### 目標方向：摘要

本 RFC 的目標是以下列目標重構 `std::num` 階層：

* 簡潔性。

* *有限的*泛型程式設計：能夠針對僅依大小而異的*原始*數值型別自然分類進行泛型操作。應提供足夠的抽象，以支援移植 `strconv`（`std` 中使用的泛型字串／數值轉換程式碼）。

* 最小化 `libcore` 的相依性。例如，不應要求依賴 `cmath`。

* 為外部數值套件預留空間。Cargo 生態系統最終應提供各種精緻數值階層的選擇，`std::num` 不應妨礙這一點。

## 詳細設計

### 概覽：新的階層

本 RFC 提案將 `std::num` 中的特徵階層縮減為以下幾個特徵：

* `Int`，由所有原始整數型別實作（`u8` - `u64`、`i8`-`i64`）
    * `UnsignedInt`，由 `u8` - `u64` 實作
* `Signed`，由所有有號原始數值型別實作（`i8`-`i64`、`f32`-`f64`）
* `Float`，由 `f32` 和 `f64` 實作
    * `FloatMath`，由 `f32` 和 `f64` 實作，提供來自 `cmath` 的功能

這些特徵繼承自所有適用的運算子多載特徵（來自 `core::ops`）。它們足以對幾個基本類別的原始數值型別進行泛型程式設計。

如此設計後，`Int` 和 `Float` 之間存在一定程度的冗餘。替代方案一節展示了如何將其提取到一個獨立的 `Num` 特徵中。但這樣做意味著這些特徵並不打算支援那種層級的泛型程式設計。

將 `Signed` 獨立成自己的特徵，主要原因是讓它可以加入 prelude。（詳細討論見下文。）

### 詳細定義

以下是這些特徵的完整定義。功能大致維持現狀，只是整理到更少的特徵中：

```rust
pub trait Int: Copy + Clone + PartialOrd + PartialEq
             + Add<Self,Self> + Sub<Self,Self>
             + Mul<Self,Self> + Div<Self,Self> + Rem<Self,Self>
             + Not<Self> + BitAnd<Self,Self> + BitOr<Self,Self>
             + BitXor<Self,Self> + Shl<uint,Self> + Shr<uint,Self>
{
    // Constants
    fn zero() -> Self;  // These should be associated constants when those are available
    fn one() -> Self;
    fn min_value() -> Self;
    fn max_value() -> Self;

    // Deprecated:
    // fn is_zero(&self) -> bool;

    // Bit twiddling
    fn count_ones(self) -> uint;
    fn count_zeros(self) -> uint { ... }
    fn leading_zeros(self) -> uint;
    fn trailing_zeros(self) -> uint;
    fn rotate_left(self, n: uint) -> Self;
    fn rotate_right(self, n: uint) -> Self;
    fn swap_bytes(self) -> Self;
    fn from_be(x: Self) -> Self { ... }
    fn from_le(x: Self) -> Self { ... }
    fn to_be(self) -> Self { ... }
    fn to_le(self) -> Self { ... }

    // Checked arithmetic
    fn checked_add(self, v: Self) -> Option<Self>;
    fn checked_sub(self, v: Self) -> Option<Self>;
    fn checked_mul(self, v: Self) -> Option<Self>;
    fn checked_div(self, v: Self) -> Option<Self>;
    fn saturating_add(self, v: Self) -> Self;
    fn saturating_sub(self, v: Self) -> Self;
}

pub trait UnsignedInt: Int {
    fn is_power_of_two(self) -> bool;
    fn checked_next_power_of_two(self) -> Option<Self>;
    fn next_power_of_two(self) -> Self;
}

pub trait Signed: Neg<Self> {
    fn abs(&self) -> Self;
    fn signum(&self) -> Self;
    fn is_positive(&self) -> bool;
    fn is_negative(&self) -> bool;

    // Deprecated:
    // fn abs_sub(&self, other: &Self) -> Self;
}

pub trait Float: Copy + Clone + PartialOrd + PartialEq + Signed
               + Add<Self,Self> + Sub<Self,Self>
               + Mul<Self,Self> + Div<Self,Self> + Rem<Self,Self>
{
    // Constants
    fn zero() -> Self;  // These should be associated constants when those are available
    fn one() -> Self;
    fn min_value() -> Self;
    fn max_value() -> Self;

    // Classification and decomposition
    fn is_nan(self) -> bool;
    fn is_infinite(self) -> bool;
    fn is_finite(self) -> bool;
    fn is_normal(self) -> bool;
    fn classify(self) -> FPCategory;
    fn integer_decode(self) -> (u64, i16, i8);

    // Float intrinsics
    fn floor(self) -> Self;
    fn ceil(self) -> Self;
    fn round(self) -> Self;
    fn trunc(self) -> Self;
    fn mul_add(self, a: Self, b: Self) -> Self;
    fn sqrt(self) -> Self;
    fn powi(self, n: i32) -> Self;
    fn powf(self, n: Self) -> Self;
    fn exp(self) -> Self;
    fn exp2(self) -> Self;
    fn ln(self) -> Self;
    fn log2(self) -> Self;
    fn log10(self) -> Self;

    // Conveniences
    fn fract(self) -> Self;
    fn recip(self) -> Self;
    fn rsqrt(self) -> Self;
    fn to_degrees(self) -> Self;
    fn to_radians(self) -> Self;
    fn log(self, base: Self) -> Self;
}

// This lives directly in `std::num`, not `core::num`, since it requires `cmath`
pub trait FloatMath: Float {
    // Exactly the methods defined in today's version
}
```

### 浮點常數、浮點數學與 `cmath`

本 RFC 提案：

* 從 `Float` 特徵中移除所有浮點常數。這些常數可直接從 `f32` 和 `f64` 模組取得，對這些新特徵所支援的泛型程式設計而言並不實用。

* 繼續以 `FloatMath` 特徵中的方法提供各種 `cmath` 函式。將其放在獨立的特徵中，意味著 `libstd` 依賴 `cmath` 而 `libcore` 不依賴。

### 自由函式

`std::num` 中定義的所有自由函式均被廢棄。

### Prelude

Prelude 中將只包含 `Signed` 特徵，因為它所提供的運算在適用時被廣泛期望能夠使用。

移除其餘特徵的理由有兩個：

* 其餘的運算相對不常見。請注意，各種多載運算子，例如 `+`，無論此選擇如何都能正常運作。密集使用例如浮點數的人只需匯入 `Float` 和 `FloatMath` 即可。

* 將此功能排除在 prelude 之外，意味著方法名稱和關聯項目的名稱對 Cargo 生態系統中的外部數值函式庫仍然可用。

### `strconv`、`FromStr`、`ToStr`、`FromStrRadix`、`ToStrRadix`

目前，從 `&str` 轉換以及轉換到 `String` 的特徵都包含在 `libstd` 的各自模組中。這主要是出於為數值型別提供 `impl` 的需求，而這又依賴於 `std::num::strconv`。

本 RFC 提案：

* 將 `FromStr` 特徵移至 `core::str`。
* 將 `ToStr` 特徵更名為 `ToString`，並移至 `collections::string`。
* 將 `std::num::strconv` 拆解並修訂為獨立的*私有*模組，為 `from_str` 和 `to_string` 方法提供所需功能。（此功能的部分內容已遷移至 `fmt` 並在 `strconv` 中被廢棄。）
* 將 `FromStrRadix` 移至 `core::num`。
* 移除已廢棄（改用 `fmt`）的 `ToStrRadix`。

### `FromPrimitive` 及相關

理想情況下，`FromPrimitive`、`ToPrimitive`、`Primitive`、`NumCast` 這些特徵都應被移除，改以更有原則的方式處理類 C 的列舉。然而，這樣的替代方案超出了本 RFC 的範疇，因此這些特徵目前暫時保留（標記為 `#[experimental]`）。提出更好解決方案的後續 RFC 應當很快出現。

同時，請參閱
[此提案](https://github.com/rust-lang/rust/issues/10418) 以及關於
[此議題](https://github.com/rust-lang/rust/issues/10272) 中有關 `Ordinal` 的討論，以了解大致的前進方向。

## 缺點

本 RFC 在一定程度上減少了使用 `std::num` 特徵撰寫泛型數值程式碼的可能性。然而，這是有意為之的：新設計代表了「剛好足夠」的泛型，以涵蓋不同大小的內建型別，而不試圖進行通用的代數抽象。

## 替代方案

現狀顯然並不理想，如上文所述，曾有長期努力嘗試在 `std` 中提供更完整的數值階層。因此，*某種程度的*階層合併似乎是可取的。

話雖如此，還存在其他可能的拆分方式。我們可以引入以下 `Num` 特徵，以提取 `Int` 和 `Float` 之間的共同點：

```rust
pub trait Num: Copy + Clone + PartialOrd + PartialEq
             + Add<Self,Self> + Sub<Self,Self>
             + Mul<Self,Self> + Div<Self,Self> + Rem<Self,Self>
{
    fn zero() -> Self;  // These should be associated constants when those are available
    fn one() -> Self;
    fn min_value() -> Self;
    fn max_value() -> Self;
}
```

然而，目前尚不清楚這樣的拆分是否值得引入更複雜的階層，尤其是因為這些特徵並不打算支援那種層級的泛型程式設計（跨整數和浮點型別的泛型程式設計可能極為罕見）。

有號和無號運算可以提供給更多型別，允許移除更多特徵，但語義也會變得不那麼清晰。

## 未解決的問題

本 RFC 未提出 `#[deriving(FromPrimitive)]` 的替代方案，使相關特徵處於懸而未決的狀態。（請參閱
[此提案](https://github.com/rust-lang/rust/issues/10418) 以及關於
[此議題](https://github.com/rust-lang/rust/issues/10272) 中有關 `Ordinal` 的討論，以了解大致的前進方向。）
