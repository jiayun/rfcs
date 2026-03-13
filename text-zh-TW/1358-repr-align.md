> 本文為 [RFC 1358](https://rust-lang.github.io/rfcs/1358-repr-align.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `repr_align`
- Start Date: 2015-11-09
- RFC PR: [rust-lang/rfcs#1358](https://github.com/rust-lang/rfcs/pull/1358)
- Rust Issue: [rust-lang/rust#33626](https://github.com/rust-lang/rust/issues/33626)

## 摘要
[summary]: #summary

擴充 `struct` 上現有的 `#[repr]` 屬性，加入 `align = "N"` 選項，以便為 `struct` 型別指定自訂對齊方式。

## 動機
[motivation]: #motivation

一般來說，型別的對齊方式不需要特別操心，因為編譯器會針對一般使用情境「做出正確的選擇」。然而，在與外部系統互動時，有時會需要非標準的對齊方式。以下這些情境往往需要自訂對齊，或是有了自訂對齊會容易許多：

* 硬體通常有些晦澀的要求，例如「此結構體對齊至 32 位元組」，但實際上它只由 4 位元組的值組成。雖然這通常可以手動計算和管理，但將其表達為型別的屬性，讓編譯器多做一些工作，往往也很有用。
* gcc 和 clang 等 C 編譯器提供了為結構體指定自訂對齊的能力，如果 Rust 也能對應地要求自訂對齊，就能更輕鬆地與這些型別互通（例如，將結構體正確地傳遞給 C 會容易許多）。
* 自訂對齊通常可用於各種技巧，作為「讓我們試試這個實作」的工具非常方便。例如，這可以用來在核心中靜態分配頁表，或輕鬆建立至少有快取行大小的結構體以用於併發程式設計。

目前，這類情境在 Rust 中雖然可行，但程式設計師必須手動管理對齊，並不算最符合人體工學。本 RFC 的目的是提供一個輕量的標註，用來改變編譯器推斷的結構體對齊方式，讓這些情境更容易達成。

## 詳細設計
[design]: #detailed-design

`struct` 上的 `#[repr]` 屬性將被擴充，以支援如下形式：

```rust
#[repr(align = "16")]
struct MoreAligned(i32);
```

此結構體的對齊方式仍為 16（如 `mem::align_of` 所回傳），在此情況下大小也會是 16。

在語法上，`repr` 元清單（meta list）將被擴充，以接受名稱為 "align"、值為可解析成 `u64` 的字串的名稱/值對。關於此屬性可放置的位置以及可接受的值，限制如下：

* 目前自訂對齊只能在 `struct` 宣告上指定。在 `enum` 或 `type` 定義上指定不同對齊方式，應可作為向後相容的擴充。
* 對齊值必須是 2 的冪次。

在一個 `struct` 宣告上可接受多個 `#[repr(align = "..")]` 指令，結構體的實際對齊方式將取所有 `align` 指令與結構體自然對齊方式的最大值。

在語義上，自訂對齊方式將被保證（在沒有 `unsafe` 程式碼的情況下）始終得到遵守。若存在指向未對齊結構體的指標並加以使用，則視為不安全行為。區域變數、陣列中的物件、靜態變數等，都將遵守為型別指定的自訂對齊方式。

目前，任何 `#[repr(packed)]` 結構體若透過遞移方式包含帶有 `#[repr(align)]` 的結構體，則視為非法。具體而言，這兩個屬性不能同時套用在同一個結構體上，且 `#[repr(packed)]` 結構體不能透過遞移方式包含另一個帶有 `#[repr(align)]` 的結構體。反過來，將 `#[repr(packed)]` 結構體包含在 `#[repr(align)]` 結構體中則是被允許的。MSVC 和 gcc 在這兩個屬性的互動行為上有所不同，在我們累積了這兩個屬性的使用經驗之前，暫時會直接產生錯誤。

以下是一些 `#[repr(align)]` 的範例：

```rust
// Raising alignment
#[repr(align = "16")]
struct Align16(i32);

assert_eq!(mem::align_of::<Align16>(), 16);
assert_eq!(mem::size_of::<Align16>(), 16);

// Lowering has no effect
#[repr(align = "1")]
struct Align1(i32);

assert_eq!(mem::align_of::<Align1>(), 4);
assert_eq!(mem::size_of::<Align1>(), 4);

// Multiple attributes take the max
#[repr(align = "8", align = "4")]
#[repr(align = "16")]
struct AlignMany(i32);

assert_eq!(mem::align_of::<AlignMany>(), 16);
assert_eq!(mem::size_of::<AlignMany>(), 16);

// Raising alignment may not alter size.
#[repr(align = "8")]
struct Align8Many {
    a: i32,
    b: i32,
    c: i32,
    d: u8,
}

assert_eq!(mem::align_of::<Align8Many>(), 8);
assert_eq!(mem::size_of::<Align8Many>(), 16);
```

## 缺點
[drawbacks]: #drawbacks

透過字面整數值來指定自訂對齊並不總是最方便的做法。在某些情況下可能需要使用 `#[cfg_attr]`，或者改為命名一個不同的型別反而更方便。不過，使用原始整數應能提供建構其他抽象的基礎，且具有最大的彈性。它也提供了相對簡單的實作方式，以及對此屬性的直觀理解。

此外，目前不允許在不使用新型別（newtype）結構體的情況下指定結構體欄位的自訂對齊（C 編譯器也允許這樣做）。目前 `#[repr]` 在此處無法識別，但開始在結構體欄位上讀取它，應可作為向後相容的擴充。

## 替代方案
[alternatives]: #alternatives

除了使用 `#[repr]` 屬性作為自訂對齊的「容器」，也可以改為新增一個 `#[align = "..."]` 屬性。這或許更容易擴充至其他位置的對齊需求，例如區域變數（搭配運算式上的屬性）、結構體欄位（`#[repr]` 更像是「外部屬性」），或是列舉變體（enum variant）等。

## 未解決的問題
[unresolved]: #unresolved-questions

* 就自訂對齊而言，最佳做法可能是直接匹配 C/C++ 的語義，但能否確保本 RFC 與標準 C 編譯器的行為一致？
