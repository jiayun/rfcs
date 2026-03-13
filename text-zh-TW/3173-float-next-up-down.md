> 本文為 [RFC 3173](https://rust-lang.github.io/rfcs/3173-float-next-up-down.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `float_next_up_down`
- Start Date: 2021-09-06
- RFC PR: [rust-lang/rfcs#3173](https://github.com/rust-lang/rfcs/pull/3173)
- Rust Issue: [rust-lang/rust#91399](https://github.com/rust-lang/rust/issues/91399)

## 摘要
[summary]: #summary

本 RFC 為 `f32`/`f64` 新增兩個無參數方法：`next_up` 和 `next_down`。這些函式定義於 IEEE 754 標準中，提供依序列舉浮點數值的能力。


## 動機
[motivation]: #motivation

目前在 Rust 中，若不深入了解 IEEE 754 標準，便無法回答「`x` 之後的下一個浮點數值是什麼」這個問題。回答此問題有多種用途：

 - 純粹的探索或教育目的。能夠列舉數值對於理解浮點數的運作方式，以及它們在不同大小下具有不同精確度至關重要。例如，有人可能想知道 `f32` 在 10,000 附近的數字有什麼樣的精確度。透過此功能，只需印出 `10_000f32.next_up() - 10_000f32` 即可得知結果為 `0.0009765625`。

 - 測試。若您希望確保某個屬性在特定範圍內的所有值都成立，就需要能夠列舉它們。您也可能想檢查函式在其支援範圍之外是否及如何失敗。

 - 排他範圍。若您想確保變數落在排他範圍內，這些函式可以幫助您。例如，要確保 `x` 落在 [0, 1) 內，可以寫成 `x.clamp(0.0, 1.0.next_down())`。


## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

由於浮點數具有有限精確度，有時您可能想知道哪個浮點數正好在您已有的數字之下或之上。為此，您可以分別使用 `next_down` 或 `next_up` 方法。重複使用它們可讓您迭代某個範圍內的所有值。

定義於 `f32` 和 `f64` 上的方法 `x.next_up()` 會回傳大於 `x` 的最小數字。類似地，`x.next_down()` 會回傳小於 `x` 的最大數字。

若您想測試 1 到 2 之間所有 `f32` 浮點數值的某個函式，例如可以這樣寫：
```rust
let mut x = 1.0;
while x <= 2.0 {
    test(x);
    x = x.next_up();
}
```

另一種情況是，您可能對 `f32` 和 `f64` 在一百萬附近的精確度差異感興趣。這很容易查出：
```rust
dbg!(1_000_000f32.next_up() - 1_000_000.0);
dbg!(1_000_000f64.next_up() - 1_000_000.0);
```

答案是：
```rust
1_000_000f32.next_up() - 1_000_000.0 = 0.0625
1_000_000f64.next_up() - 1_000_000.0 = 0.00000000011641532182693481
```

若您想確保某個值 `s` 落在 -1 到 1 之間（不包含端點），可以簡單地這樣做：
```rust
s.clamp((-1.0).next_up(), 1.0.next_down())
```


## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

函式 `nextUp` 和 `nextDown` 在 IEEE 754-2008 和 IEEE 754-2019 標準中被精確地（且相同地）定義。本 RFC 提議新增方法 `f32::next_up`、`f32::next_down`、`f64::next_up` 和 `f64::next_down`，其行為完全依照這些標準的規範。

精確地說，令 `tiny` 為最小的可表示正值，`max` 為該浮點型別最大的可表示有限正值。則對於任意值 `x`，`x.next_up()` 的規範如下：

 - 若 `x.is_nan()` 則為 `x`，
 - 若 `x` 為負無窮大則為 `-max`，
 - 若 `x` 為 `-tiny` 則為 `-0.0`，
 - 若 `x` 為 `0.0` 或 `-0.0` 則為 `tiny`，
 - 若 `x` 為 `max` 或正無窮大則為正無窮大，且
 - 在所有其他情況下，為滿足 `x < y` 的明確且唯一的最小有限值 `y`。

`x.next_down()` 的規範為 `-(-x).next_up()`。

以下是 `f32` 的參考實作，僅使用整數運算。`f64` 的實作完全類似，唯一的例外是常數 `0x7fff_ffff` 和 `0x8000_0001` 分別替換為 `0x7fff_ffff_ffff_ffff` 和 `0x8000_0000_0000_0001`。僅使用整數運算有助於作為 `const fn` 穩定化，減少浮點數與整數暫存器或執行單元之間的轉移（在某些處理器上會產生效能損失），並避免在某些平台上進行浮點運算時，非正規值可能被清除為零的問題。

```rust
/// Returns the least number greater than `self`.
///
/// Let `TINY` be the smallest representable positive `f32`. Then,
///  - if `self.is_nan()`, this returns `self`;
///  - if `self` is `NEG_INFINITY`, this returns `-MAX`;
///  - if `self` is `-TINY`, this returns -0.0;
///  - if `self` is -0.0 or +0.0, this returns `TINY`;
///  - if `self` is `MAX` or `INFINITY`, this returns `INFINITY`;
///  - otherwise the unique least value greater than `self` is returned.
///
/// The identity `x.next_up() == -(-x).next_down()` holds for all `x`. When `x`
/// is finite `x == x.next_up().next_down()` also holds.
pub const fn next_up(self) -> Self {
    const TINY_BITS: u32 = 0x1; // Smallest positive f32.
    const CLEAR_SIGN_MASK: u32 = 0x7fff_ffff;

    let bits = self.to_bits();
    if self.is_nan() || bits == Self::INFINITY.to_bits() {
        return self;
    }

    let abs = bits & CLEAR_SIGN_MASK;
    let next_bits = if abs == 0 {
        TINY_BITS
    } else if bits == abs {
        bits + 1
    } else {
        bits - 1
    };
    Self::from_bits(next_bits)
}

/// Returns the greatest number less than `self`.
///
/// Let `TINY` be the smallest representable positive `f32`. Then,
///  - if `self.is_nan()`, this returns `self`;
///  - if `self` is `INFINITY`, this returns `MAX`;
///  - if `self` is `TINY`, this returns 0.0;
///  - if `self` is -0.0 or +0.0, this returns `-TINY`;
///  - if `self` is `-MAX` or `NEG_INFINITY`, this returns `NEG_INFINITY`;
///  - otherwise the unique greatest value less than `self` is returned.
///
/// The identity `x.next_down() == -(-x).next_up()` holds for all `x`. When `x`
/// is finite `x == x.next_down().next_up()` also holds.
pub const fn next_down(self) -> Self {
    const NEG_TINY_BITS: u32 = 0x8000_0001; // Smallest (in magnitude) negative f32.
    const CLEAR_SIGN_MASK: u32 = 0x7fff_ffff;

    let bits = self.to_bits();
    if self.is_nan() || bits == Self::NEG_INFINITY.to_bits() {
        return self;
    }

    let abs = bits & CLEAR_SIGN_MASK;
    let next_bits = if abs == 0 {
        NEG_TINY_BITS
    } else if bits == abs {
        bits - 1
    } else {
        bits + 1
    };
    Self::from_bits(next_bits)
}
```

## 缺點
[drawbacks]: #drawbacks

`f32` 和 `f64` 會再多兩個函式，有些人可能認為它們已經夠雜亂了。

此外，關於帶號零有一個小陷阱。對負數重複呼叫 `next_up` 會迭代其上方的所有值，但 +0.0 除外，只會訪問 -0.0。類似地，從正數開始向下迭代只會訪問 +0.0，而非 -0.0。

然而，若我們將 `(-0.0).next_up()` 定義為 `0.0`，就會失去對 IEEE 754 標準的合規性，也會失去對所有有限 `x` 而言 `x.next_up() > x` 的性質。這也會導致一個陷阱：`(0.0).next_down()` 不會是最小的負數，而是 -0.0。

最後，關於一元負號的優先順序有一個小混淆風險。使用者可能不小心寫成 `-1.0.next_up()` 而非 `(-1.0).next_up()`，得到 -1 錯誤一側的值。不過，這種潛在混淆適用於 `f32`/`f64` 上的大多數方法，謹慎的使用者可以透過寫成 `f32::next_up(-1.0)` 來避免。


## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

要實作動機中描述的功能，使用者基本上*需要* `next_up`/`next_down` 方法，或下方提到的替代方案。若這些方法不可用，使用者必須為一個基本的基礎函式安裝第三方函式庫，或自行使用 `to_bits` 和 `from_bits` 來實作。這有幾個問題或陷阱：

 1. 使用者可能根本不知道第三方函式庫的存在，徒勞地搜尋標準函式庫。即使找到第三方函式庫，也可能無法判斷其品質是否足夠，以及是否具有他們期望的確切語義。

 2. 即使使用者了解 IEEE 754 表示法並選擇自行實作，也可能無法正確處理邊界情況。這也是重複的浪費努力。

 3. 使用者可能誤解 `f32::EPSILON` 的意義，以為將其加到某個數字就能得到下一個浮點數。或者他們可能誤解 `f32::MIN_POSITIVE` 為最小的正 `f32`，或認為 `x + f32::MIN_POSITIVE` 是 `x.next_up()` 的正確實作。

 4. 使用者可能完全放棄，直接選擇一個任意的偏移量，例如不寫 `x.clamp(0, 1.0.next_down())` 而寫成 `x.clamp(0, 1.0 - 1e-9)`。

這兩個函式的主要替代方案是 `nextafter(x, y)`（有時稱為 `nexttoward`）。此函式在 IEEE 754-1985 中被定義為「回傳 `x` 朝向 `y` 方向的下一個可表示鄰居」。若 `x == y` 則應回傳 `x`。除了錯誤訊號和 NaN 之外，這就是完整的規範。

我們沒有選擇此函式有三個原因：

 - IEEE 規範不足且已被棄用。不幸的是，IEEE 754-1985 完全沒有指定如何處理帶號零，而某些實作（例如 ISO C 標準中的實作）偏離了 IEEE 754 標準，將 `nextafter(x, y)` 在 `x == y` 時定義為 `y`。IEEE 754-2008 和 IEEE 754-2019 規範完全沒有提及 `nextafter`。

 - 從一項非正式研究中，我們跨多種語言搜尋使用 `nextafter` 或 `nexttoward` 的程式碼，發現實際使用場景中幾乎每個用例都是 `nextafter(x, c)`，其中 `c` 是一個實際上等於負無窮大或正無窮大的常數。也就是說，使用者用 `x.next_up()` 或 `x.next_down()` 會更合適。

   更糟的是，我們也看到很多場景中 `c` 被相當隨意地選擇為大於或小於 `x` 的值，這在不更新 `c` 的情況下不小心修改 `x` 時可能導致錯誤。

 - 函式 `next_after` 過去已被 libs team 棄用（見[先前技術](#prior-art)）。

潛在的 `x.next_toward(y)` 方法的優點是只需要為 `f32`/`f64` 新增一個方法，但我們認為這只是將負擔從文件膨脹轉移到程式碼膨脹。其他優點是某些人可能認為它更易讀，且對於習慣其他語言中 `nextafter` 的人來說更熟悉。

最後，若我們要從 Julia 和 Ruby 獲取靈感，這兩個函式可以命名為 `next_float` 和 `prev_float`，這些名稱可能更易讀，但關於「next」的方向則稍微模糊。


## 先前技術
[prior-art]: #prior-art

首先必須提到，Rust 過去曾有 `next_after` 函式，它在 https://github.com/rust-lang/rust/issues/27752 中被棄用。我們引用 @alexcrichton 的話：

> 如果我沒記錯的話，我們對於是否穩定化或棄用這些函式有些猶豫不決。這些功能可能有人需要，但名稱對於模組中的其餘部分來說不夠理想。
> [...]
> 我們了解此議題的 FCP 相當短，因此如有任何異議請留言！我們非常願意在本週期中回溯取消棄用少數幾個 API。

這可以被視為一個正式的取消棄用請求，儘管使用不同的名稱和略有不同的 API。

在 Rust 生態系統中，crate `float_next_after` 僅提供 `x.next_after(y)` 方法，撰寫本文時累計下載量為 30,000 次。crate `ieee754` 提供 `next` 和 `prev` 方法及其他一些功能，累計下載量為 244,000 次。

至於其他支援此功能的語言，先前技術的清單相當廣泛：

 - C 有 `nextafter` 和 `nexttoward`，本質上相同：
   https://en.cppreference.com/w/c/numeric/math/nextafter

 - C++ 沿用 C 的做法：
   https://en.cppreference.com/w/cpp/numeric/math/nextafter

 - Python 有 `nextafter`：
   https://docs.python.org/3/library/math.html#math.nextafter

 - Java 有 `nextUp`、`nextDown` 和 `nextAfter`：
   https://docs.oracle.com/javase/8/docs/api/java/lang/Math.html#nextUp-double-

 - Swift 有 `nextUp` 和 `nextDown`：
   https://developer.apple.com/documentation/swift/double/1847593-nextup

 - Go 有 `Nextafter`：
   https://pkg.go.dev/math#Nextafter

 - Julia 有 `nextfloat` 和 `prevfloat`：
   https://docs.julialang.org/en/v1/base/numbers/#Base.nextfloat

 - Ruby 有 `next_float` 和 `prev_float`：
   https://ruby-doc.org/core-3.0.2/Float.html#next_float-method


## 未解決問題
[unresolved-questions]: #unresolved-questions

 - 哪一對名稱更好，`next_up` 和 `next_down` 還是 `next_float` 和 `prev_float`？

## 未來可能性
[future-possibilities]: #future-possibilities

未來 Rust 可能會考慮為 `f32` / `f64` 範圍提供一個內部使用 `next_up` 或 `next_down` 的迭代器。

也可能會考慮 `ulp` 方法，它是本文件中以 `x.next_up() - x` 近似之結果的更精確實作。其實作方式會直接透過檢查 IEEE 754 數字的指數欄位來計算正確的 [ULP](https://en.wikipedia.org/wiki/Unit_in_the_last_place)。
