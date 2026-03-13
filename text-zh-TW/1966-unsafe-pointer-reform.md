> 本文為 [RFC 1966](https://rust-lang.github.io/rfcs/1966-unsafe-pointer-reform.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: Unsafe Pointer ~~Reform~~ Methods
- Start Date: 2015-08-01
- RFC PR: [rust-lang/rfcs#1966](https://github.com/rust-lang/rfcs/pull/1966)
- Rust Issue: [rust-lang/rust#43941](https://github.com/rust-lang/rust/issues/43941)


## 摘要
[summary]: #summary

將大多數靜態 `ptr::` 函式複製為不安全指標本身的方法。同時為 `ptr.offset` 搭配無符號整數的使用新增一些便利功能。

```rust
// 原本這樣寫：
ptr::read(self.ptr.offset(idx as isize))

// 現在變成這樣：
self.ptr.add(idx).read()
```

不安全指標應該還可以加入更多便利功能，但本提案基本上只涵蓋「最無爭議」的部分。




## 動機
[motivation]: #motivation


Swift 可以這樣寫：

```swift
let val = ptr.advanced(by: idx).move()
```

我們也想像 Swift 一樣酷，對吧？




### 靜態函式

`ptr::foo(ptr)` 是一個奇怪的介面。Rust 開發者通常偏好由型別驅動的方法分派，也就是 `ptr.foo()`。一般來說，我們之所以會避免使用方法，是因為當方法被加到一個泛型實作了 `Deref` 的型別上時，`.` 運算子會沿著 `Deref` 實作鏈尋找匹配的函式。這可能導致令人困惑的編譯器錯誤，或是程式碼「莫名其妙地通過編譯」，卻因為在 `Deref` 鏈中找到了意外的匹配而執行了非預期的行為。這就是為什麼 `Rc` 的許多操作都是靜態函式，需要以 `Rc::foo(&the_rc)` 的方式呼叫。

這個理由並不適用於裸指標型別，因為它們沒有提供 `Deref` 實作。雖然裸指標型別涉及一些型別強制轉換，但這些強制轉換不是由點運算子觸發的。這也是為什麼長久以來大家認為裸指標擁有 `deref` 和 `as_ref` 方法是合理的。

事實上，靜態函式有時候正是因為*確實*會執行裸指標強制轉換而顯得有用，因此可以寫成 `ptr::read(&val)`，而非 `ptr::read(&val as *const _)`。

然而，在最常見的情況下（你已經持有一個裸指標），這些靜態函式用起來相當繁瑣。




### 有符號位移

`ptr.offset(idx as isize)` 中的強制轉換令人感到不必要的惱人。慣用的 Rust 程式碼使用無符號位移，但底層程式碼卻被迫不斷轉換這些位移。要理解為何這個介面如此設計，需要一些背景知識。

`offset` 直接對應到 LLVM 的 `getelementptr` 指令，並帶有 `inbounds` 關鍵字。`wrapping_offset` 則移除了 `inbounds` 關鍵字。`offset` 接受有符號整數，因為那是 GEP 所公開的介面。我們在這裡保守一點是可以理解的；GEP 非常複雜，甚至有一份[完整的 FAQ](http://llvm.org/docs/GetElementPtr.html)。

話雖如此，LLVM 坦白地將指標建模為二補數整數，而負整數不就只是一個很大的正整數嗎？那麼我們能否提供一個無符號版本的 offset，直接傳入 GEP 呢？

[相關的 FAQ 條目](http://llvm.org/docs/GetElementPtr.html#what-happens-if-a-gep-computation-overflows)如下：

> 如果 GEP 計算發生溢位，會發生什麼事？
>
> 如果 GEP 沒有 inbounds 關鍵字，其值為對應的二補數整數計算結果。然而，由於無法保證物件在位址空間中的分配位置，這樣的值意義有限。
>
> 如果 GEP 帶有 inbounds 關鍵字，當 GEP 溢位（即繞回位址空間末端）時，結果值為未定義（一個「陷阱值」）。
>
> 因此，對於帶有 inbounds 的 GEP，有一些含義需要注意：陣列／向量／指標索引所隱含的縮放比例，因為是有符號值乘以元素大小，所以已知為 "nsw"。這些值也允許為負數（例如「`gep i32 *%P, i32 -1`"），但指標本身在邏輯上被視為無符號值。這意味著 GEP 在指標基底（視為無符號）和應用於它的偏移量（視為有符號）之間存在不對稱關係。偏移量計算中的加法不能有有符號溢位，但在應用到基底指標時，則可以有有符號溢位。

這段描述有些令人困惑，以下是我們所關心部分的簡化摘要：

* 指標被視為無符號數，偏移量被視為有符號數。
* 在計算位元組偏移量（`idx * size_of::<T>()`）時，不允許有符號溢位（nsw）。
* 在將偏移量應用到指標（`ptr + offset`）時，不允許無符號溢位（nuw）。

Rust 歷史上使用有符號位移的部分論點是對這些溢位問題的*警告*，但仔細檢視後，這其實並不合理。

* 如果將一個 `*const i16` 位移 `isize::MAX / 3 * 2`（這個值可以放入有符號整數），在隱式的 `offset` 計算中仍然會發生有符號整數溢位。
* 沒有任何跡象表明無符號溢位應該是個值得關注的問題。
* 位移的位置*甚至不是*處理這個問題的地方。`offset` 使用有符號整數的根本後果，是 LLVM 無法支援大於 `isize::MAX` 位元組的記憶體配置。因此，這個問題應該在記憶體配置程式碼層級處理。
* `offset` 是 `unsafe` 的這一事實，對於抱持「這不過就是加法」心態的人來說已經夠令人驚訝了，這會促使他們閱讀文件並學習實際的規則。

結論：`as isize` 並不能幫助開發者寫出更好的程式碼。




## 詳細設計
[design]: #detailed-design


### 方法化

為 `*const T` 和 `*mut T` 上的靜態 `ptr` 函式新增以下等效方法：

（請注意，本提案不棄用靜態函式，因為它們仍然讓某些程式碼比使用方法更符合人體工學，我們希望避免任何使用情境的人體工學退步。更多討論請見替代方案。）

```rust
impl<T> *(const|mut) T {
  unsafe fn read(self) -> T;
  unsafe fn read_volatile(self) -> T;
  unsafe fn read_unaligned(self) -> T;

  unsafe fn copy_to(self, dest: *mut T, count: usize);
  unsafe fn copy_to_nonoverlapping(self, dest: *mut T, count: usize);
  unsafe fn copy_from(self, src: *mut T, count: usize);
  unsafe fn copy_from_nonoverlapping(self, src: *mut T, count: usize);
}
```

以下方法僅在 `*mut T` 上提供：

```rust
impl<T> *mut T {
  // 請注意，我將這些方法從兩者都有改為僅 `*mut T`，以配合 `copy_from`
  unsafe fn drop_in_place(self) where T: ?Sized;
  unsafe fn write(self, val: T);
  unsafe fn write_bytes(self, val: u8, count: usize);
  unsafe fn write_volatile(self, val: T);
  unsafe fn write_unaligned(self, val: T);
  unsafe fn replace(self, val: T) -> T;
  unsafe fn swap(self, with: *mut T);
}
```

（關於為何同時提供 `copy_to` 和 `copy_from`，請見替代方案）


### 無符號位移

為 `*const T` 和 `*mut T` 兩者新增以下便利功能：

```rust
impl<T> *(const|mut) T {
  unsafe fn add(self, offset: usize) -> Self;
  unsafe fn sub(self, offset: usize) -> Self;
  fn wrapping_add(self, offset: usize) -> Self;
  fn wrapping_sub(self, offset: usize) -> Self;
}
```

我預期 `ptr.add` 將取代約 95% 的 `ptr.offset` 使用，而 `ptr.sub` 將取代剩餘 5% 中的約 95%。在實務中，很少出現你不知道位移正負號、同時又不需要特別處理的情況。




## 如何教導這些概念
[how-we-teach-this]: #how-we-teach-this

文件應該更新為使用新方法取代舊方法，幾乎無條件地如此。除此之外，我認為沒有什麼特別需要做的。

這些方法的所有文件基本上都可以從它們所包裝的現有函式直接複製貼上，只需做少許調整。




## 缺點
[drawbacks]: #drawbacks

我能想到的唯一缺點是，這在舊函式和新函式之間引入了「何謂慣用寫法」的分歧。




## 替代方案
[alternatives]: #alternatives


### 多載運算子以提供更符合人體工學的位移

Rust 不支援「不安全運算子」，而 `offset` 是不安全函式，原因在於 GetElementPointer 的語義。我們可以將 `wrapping_add` 作為 `+` 的實作，但幾乎沒有程式碼應該真正使用帶繞回的位移，因此我們不應該做任何事情使它看起來比非繞回位移更「受到偏好」。

除此之外，`(ptr + idx).read_volatile()` 寫起來有點奇怪——方法鏈比運算子鏈更順暢。




### 使 `offset` 支援泛型

我們可以讓 `offset` 支援泛型，使其同時接受 `usize` 和 `isize`。但我們仍然需要 `sub` 方法，既然如此，為了對稱性也不妨提供 `add`。而且 `add` 更短，這對使用者來說是個不錯的誘因。




### 只提供 `copy_to` 或 `copy_from` 之一

`copy` 是唯一一個不對*第一個*參數進行寫入的變動 `ptr` 操作。事實上，它的參數順序與 C 的 `memcpy` 相反，而是類比於 `fs::copy` 的順序。

方法化可以是一個「修正」這個問題並重新排列參數、只提供 `copy_from` 的機會。然而，有人擔心這會導致使用者在不確認參數順序的情況下進行盲目遷移。

一個可能的解決方案是在引入新 API 的同時棄用 `ptr::copy`，作為「有些事情改變了」的訊號。但如下一節所討論，在引入替代方案的同時立即棄用一個 API，往往會在更廣泛的生態系統中造成混亂。

另一方面，`copy_to` 不夠慣用（參見：`clone_from`），強化這個 API 設計怪癖也令人感到不滿意。

作為折衷，我們選擇兩者都提供，強制 `copy` 的使用者決定要用哪一個。理想情況下，大家會選擇帶有反轉參數的 `copy_from`，因為這更符合慣用寫法。長期來看，如果有需要，我們可以考慮棄用 `copy_to` 和 `ptr::copy`。否則，擁有這些重複的方法也無傷大雅（而且對於同時持有參考和裸指標的使用者來說，*技術上*更方便一些）。




### 棄用靜態函式

為了避免方法和靜態函式共存所產生的任何問題，我們可以棄用靜態函式。如動機一節所述，這些函式目前的用處在於能對第一個參數執行強制轉換。然而，那些利用了這個特性的使用者可以輕鬆地將程式碼改寫為以下任一形式：

```
(ptr as *mut _).foo();
<*mut _>::foo(ptr);
```

我個人認為這相比 `ptr::foo(ptr)` 是一個小幅度的人體工學和可讀性退步，因此寧願不這樣做。

更重要的是，這會對舊程式碼造成不必要的變動——那些程式碼仍然*完全沒問題*，只是不如可能的那樣符合人體工學。更符合人體工學的介面應該憑藉自身的優點被採用，而不是因為「這是新的方式，所有人都應該採用新的方式」。

事實上，即使我們決定應該棄用這些函式，也應該將棄用分散在數個版本發布中，以將生態系統的變動降到最低。當棄用發生時，使用最新編譯器的使用者會受到診斷訊息的壓力，促使他們將程式碼更新到新 API。如果那些 API 在同一個版本中引入，那麼他們的函式庫就只能在最新版本上編譯，實際上讓任何尚未升級的人都無法使用該函式庫。反之，如果棄用推遲到數個版本之後，那麼當使用者被迫使用新 API 時，已經有數個穩定版本能夠編譯使用新 API 的程式碼了。


## 未解決的問題
[unresolved]: #unresolved-questions

無。
