> 本文為 [RFC 2603](https://rust-lang.github.io/rfcs/2603-rust-symbol-name-mangling-v0.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：N/A
- 開始日期：2018-11-27
- RFC PR：[rust-lang/rfcs#2603](https://github.com/rust-lang/rfcs/pull/2603)
- Rust Issue：[rust-lang/rust#60705](https://github.com/rust-lang/rust/issues/60705)

## 摘要
[summary]: #summary

本 RFC 提出一種新的名稱修飾方案，描述 Rust 編譯器產生的符號名稱應有的樣貌。這個新方案相較於現有隨時間演進但缺乏明確方向的方案，具有多項優點。新方案具有一致性，較少依賴編譯器內部實作，且儲存在符號名稱中的資訊可以被解碼，為使用外部工具處理 Rust 符號名稱的使用者提供了更好的體驗。

請注意，目前新的名稱修飾方案不會成為語言規格或穩定 Rust ABI 規格的一部分。未來它 _可能_ 成為兩者的一部分，且其設計考量了穩定性和可擴展性；但目前它仍只是 Rust 編譯器的實作細節。

## 動機
[motivation]: #motivation

由於其臨時性的本質，編譯器目前的名稱修飾方案有許多缺點：

- 關於泛型參數和其他資訊在名稱修飾過程中會遺失。無法從符號名稱中提取單態化函式的型別引數。

- 目前的方案不一致：大多數路徑使用 [Itanium ABI][itanium-mangling] 風格的編碼，但有些則不是。

- 它產生的符號名稱可能包含 `.` 字元，而這在所有平台上並非都受支援。\[[1][gas]\]
  \[[2][lld-windows-bug]\] \[[3][thin-lto-bug]\]

- 它依賴編譯器內部實作，且其結果無法被另一個編譯器實作或外部工具複製。

[gas]: https://sourceware.org/binutils/docs/as/Symbol-Names.html#Symbol-Names
[lld-windows-bug]: https://github.com/rust-lang/rust/issues/54190
[thin-lto-bug]: https://github.com/rust-lang/rust/issues/53912

所提出的方案解決了這些問題：

- 它以可逆的方式編碼泛型參數的資訊。
- 它有一致的定義，不依賴某些語言結構的美觀列印（pretty-printing）。
- 它產生的符號僅包含字元 `A-Z`、`a-z`、`0-9` 和 `_`。
- 雖然所提方案仍包含一些由實作定義的部分，但它為未來完全的名稱可預測性提供了更清晰的路徑。

這些特性應該讓第三方工具更容易處理 Rust 二進位檔。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

以下章節將說明名稱修飾方案的需求，然後透過一系列逐漸複雜的範例來介紹實際的方案。

### 符號名稱修飾方案的需求

符號名稱修飾方案有幾個目標，其中一個是必要的，其餘是期望的。必要的目標是：

- 該方案必須為所有可能出現在二進位檔符號表中的項目提供明確的字串編碼。

「明確」意味著沒有兩個不同的編譯器產生的實體（也就是主要為函式的目的碼）會被對應到相同的符號名稱。此消歧義是目前舊版名稱修飾方案中雜湊後綴的主要目的。而本 RFC 提出的方案則以一種同時也能滿足名稱修飾方案其他期望特性的方式來達成此目的：

 - 修飾後的符號應該在某種程度上是 *可解碼的*。也就是說，希望能夠分辨一個給定的符號到底識別的是哪一個具體實例，例如一個多型函式的哪個具體實例。對外部工具、回溯追蹤（backtraces），或者只擁有某段程式碼二進位表示的人來說都是如此。在目前的方案中，這類資訊會在神秘的雜湊後綴中遺失。

 - 名稱修飾方案應該是平台無關的。這主要透過將字元集限制為 `A-Z`、`a-z`、`0-9`、`_` 來達成。所有其他字元可能在某些情境中有特殊含義（例如 `.` 對 MSVC `DEF` 檔案而言），或者根本不被支援（例如 Unicode）。

 - 該方案應該是高效的，意味著它產生的符號不會不必要地過長（因為這會佔用目的檔中的空間，並意味著編譯器和連結器需要做更多工作）。此外，產生或還原符號名稱不應有過高的計算成本。

 - 當作為穩定 ABI 的一部分使用時，應該能夠預測給定原始碼層級結構的符號名稱。例如，給定定義 `fn foo<T>() { ... }`，該方案應允許手動建構例如 `foo<u32>` 或 `foo<extern fn(i32, &mut SomeStruct<(char, &str)>, ...) -> !>()` 的符號名稱。由於目前的方案從各種編譯器內部資料結構的值產生其雜湊，替代的編譯器實作即使對簡單的情況也無法預測符號名稱。請注意，本 RFC 提出的方案也尚未完全滿足此需求，因為某些事項仍交由編譯器實作決定。

本 RFC 也有幾個非目標：

 - 名稱修飾方案不嘗試與現有的（例如 C++）名稱修飾方案相容。雖然用現有方案編碼 Rust 符號聽起來很誘人，但作者認為實際效益不大（C++ 工具不會還原為 Rust 語法，還原後的名稱會難以閱讀），同時在現有工具中支援 Rust 特定方案似乎是完全可行的（許多工具如 GDB、LLDB、binutils 和 valgrind 已經有針對 Rust 符號的特殊程式碼路徑）。

 - 本 RFC 不嘗試定義符號名稱的標準化 _還原_ 形式。它定義修飾後的形式並確保可以高效地還原，但不同的還原器在如何向使用者呈現符號名稱方面仍有一定的自由度。


### 透過範例介紹名稱修飾方案

本節將透過一系列範例來建立名稱修飾方案的概觀。我們將從最簡單的情況開始——而這其中已經涉及一些可能令人驚訝的事情。

#### 獨立函式和靜態變數

獨立函式透過其絕對路徑來完全識別。例如，以下函式

```rust
mod foo {
  fn bar() {}
}
```

具有路徑 `foo::bar`，而 `NN3foo3bar` 是該路徑的一個可能的名稱修飾，符合我們受限的字元集。為什麼用這種嵌入數字的格式？這是一種行程長度編碼（run-length encoding），類似於 [Itanium C++ ABI][itanium-mangling] 名稱修飾方案用於識別符的方式。本 RFC 提出的方案也會使用此格式，因為它不需要識別符的終止標記（在我們有限的字元集中很難找到）。

請注意，路徑中的每個組件（即 `foo` 和 `bar`）開頭也有一個伴隨的 _起始標記_（此處為 `N`）。此起始標記是必要的，以便語法能夠表示複雜的巢狀結構，如我們稍後將看到的。

遺憾的是，上述符號名稱並非在每個情境中都能明確識別該函式。另一個 crate 完全可以在某處也定義 `mod foo { fn bar() {} }`。因此，為了在這種情況下避免衝突，絕對路徑必須始終包含 crate-id，如 `NNC7mycrate3foo3bar`。crate-id 有一個 `C` 起始標記。

還有另一個可能的歧義需要處理。Rust 有兩個不同的命名空間：型別命名空間和值命名空間。這導致 `crate_id::foo::bar` 形式的路徑無法唯一識別項目 `bar`，因為以下程式碼片段是合法的 Rust 程式碼：

```rust
fn foo() {
    fn bar() {}
}

mod foo {
    fn bar() {}
}
```

函式 `foo` 存在於值命名空間，而模組 `foo` 存在於型別命名空間。它們不會互相干擾。為了使兩個不同 `bar` 函式的符號名稱唯一，我們因此在需要的組件的起始標記中加入命名空間識別符，如第一種情況為 `NvNvC7mycrate3foo3bar`，第二種情況為 `NvNtC7mycrate3foo3bar`（注意差異：`NvNv...` vs `NvNt...`）。

還有最後一種名稱歧義情況需要處理。由於巨集衛生性（macro hygiene），多個同名項目可以出現在同一個上下文中。編譯器內部透過為它們附加數字索引來消除這些名稱的歧義。例如，名稱 `foo` 在其父級中的第一次出現實際上被視為 `foo'0`，第二次出現為 `foo'1`，接下來是 `foo'2`，依此類推。名稱修飾方案將採用此設置，為每個具有非零索引的識別符前置一個消歧義前綴。因此，如果巨集展開產生以下程式碼：

```rust
mod foo {
    fn bar'0() {}
    // The second `bar` function was introduced by macro expansion.
    fn bar'1() {}
}
```

那麼我們會將兩個函式的符號分別編碼為 `NvNtC7mycrate3foo3bar` 和 `NvNtC7mycrate3foos_3bar`（注意第二種情況中的 `s_` 前綴）。非常類似的消歧義也需要用於避免同名但不同版本的 crate 之間的衝突。因此，相同的語法前綴也用於 crate-id，我們將 crate 消歧義符編碼為 `NtNvCs1234_7mycrate3foo3bar`。關於此前綴形狀的細節在參考層級描述中提供。

與 C++ 和其他支援函式多載的語言不同，我們不需要在符號名稱中包含函式參數型別。Rust 不允許兩個同名但不同引數的函式。

函式的最終符號名稱還會包含前綴 `_R`，這是本方案產生的所有符號名稱共有的：

```
  _RNvNtCs1234_7mycrate3foo3bar
  <>^^^^^<----><------><--><-->
   ||||||   |      |     |   |
   ||||||   |      |     |   +--- "bar" identifier
   ||||||   |      |     +------- "foo" identifier
   ||||||   |      +------------- "mycrate" identifier
   ||||||   +-------------------- disambiguator for "mycrate"
   |||||+------------------------ start-tag for "mycrate"
   ||||+------------------------- namespace tag for "foo"
   |||+-------------------------- start-tag for "foo"
   ||+--------------------------- namespace tag for "bar"
   |+---------------------------- start-tag for "bar"
   +----------------------------- common Rust symbol prefix
```


#### 泛型函式

泛型函式的每個單態化都有自己的符號名稱。單態化透過具體泛型引數的列表來消歧義。這些引數透過在開頭加上 `I` 起始標記，並在結尾加上實際引數列表，來加入符號名稱。因此實例

```rust
std::mem::align_of::<f64>
```

會被修飾為

```
_RINvNtC3std3mem8align_ofdE
  ^                      ^^
  |                      ||
  |                      |+--- end of argument list
  |                      +--- f64
  +--- start-tag
```

其中 `I` 位於引數所屬的項目之前，`d` 表示 `f64`，`E` 結束引數列表。如我們所見，我們需要能夠表示可能作為此類引數列表一部分的各種型別。（未來，當 const 泛型被加入語言時，我們也需要表示 *值*）這些型別包括：

 - 基本型別（`char`、`()`、`str`、`!`、`i8`、`i16`、...）
 - 參考和指標型別，共享、`mut` 和 `const`
 - 元組
 - 陣列，有和沒有固定大小（例如 `[u8]`、`[u8; 17]`）
 - 結構體、列舉、閉包和其他具名型別，可能帶有自己的型別引數集
 - 函式型別如 `fn(&i32) -> u16`
 - `dyn` trait

基本型別都透過單個小寫字母編碼，如同 Itanium 方案。具名型別編碼為它們的絕對路徑（包含引數），如同函式符號一樣。複合型別如參考、元組和函式型別都遵循下方參考層級說明中給出的簡單文法。以下是一些範例修飾，讓人對它們的外觀有個大致感受：

 - `std::mem::align_of::<usize>`：`_RINvNtC3std3mem8align_ofjE`
 - `std::mem::align_of::<&char>`：`_RINvNtC3std3mem8align_ofRcE`
 - `std::mem::align_of::<std::mem::Discriminant>`：
   `_RINvNtC3std3mem8align_ofNtNtC3std3mem12DiscriminantE`
 - `std::mem::align_of::<&mut (&str,())>`：`_RINvNtC3std3mem8align_ofQTReuEE`

對於泛型函式，還有一件事需要考慮：編譯器可能會產生單態化的「crate 本地」副本。也就是說，如果有一個函式 `foo<T>` 在兩個不同的 crate 中被用作 `foo<u32>`，編譯器（取決於最佳化層級）可能會在 LLVM IR 層級產生兩個不同的函式，每個都有自己的符號。為了在不產生衝突的情況下支援此功能，單態化的符號名稱必須包含它們被實例化的 crate 的 id。本方案透過在符號後附加一個 `<crate-id>` 後綴來實現這一點。因此，例如 `std::mem::align_of::<usize>` 的修飾實際上會像這樣：

```
_RINvNtC3std3mem8align_ofjEC3foo (for crate "foo")
_RINvNtC3std3mem8align_ofjEC3bar (for crate "bar")
```


#### 閉包和閉包環境

該方案需要能夠為包含閉包程式碼的函式產生符號名稱，也需要能夠在閉包型別作為型別引數出現時參考它。由於閉包沒有名稱，我們需要產生一個。該方案提議為此目的使用上面已經介紹的命名空間和消歧義機制。閉包有自己的「命名空間」（即它們既不在型別也不在值命名空間中），每個閉包都有一個空名稱和一個消歧義索引（如同巨集衛生性一樣）在其父級中識別它們。閉包的完整名稱然後像任何其他具名項目一樣建構：

```rust
mod foo {
  fn bar(x: u32) {
    let a = |x| { x + 1 }; // local name: NC<...>0
    let b = |x| { x + 2 }; // local name: NC<...>s_0

    a(b(x))
  }
}

```

在上述範例中，我們有兩個閉包，一個賦值給 `a`，一個賦值給 `b`。第一個會得到本地名稱 `NC<...>0`，第二個得到名稱 `NC<...>s_0`。`0` 表示它們（空的）名稱的長度。`<...>` 部分是父級的路徑。`C` 是命名空間標記，類似於值命名空間的 `v` 標記。第二個閉包的 `s_` 是消歧義索引（索引 `0` 同樣透過不前置前綴來編碼）。它們的完整名稱分別為 `NCNvNtC7mycrate3foo3bar0` 和 `NCNvNtC7mycrate3foo3bars_0`。


#### 方法

方法巢狀在 `impl` 或 `trait` 項目內。因此可以像 `my_crate::foo::{{impl}}::some_method` 這樣的路徑來建構它們的符號名稱，其中 `{{impl}}` 以某種方式識別相關的 `impl`。由於 `impl` 沒有名稱，我們必須使用類似閉包的索引方案（實際上編譯器內部就是這樣做的）。加入泛型引數後，這會導致符號名稱看起來像 `my_crate::foo::impl'17::<u32, char>::some_method`。

然而，作者認為這些符號非常難以對應回它們代表的方法。考慮一個包含數十個型別的模組，每個型別都有透過 `#[derive(...)]` 產生的多個 `impl` 區塊。為了找出一個符號對應到哪個方法，必須計算模組中手寫 _和_ 巨集產生的 `impl` 區塊數量，並希望正確猜到給定 derive 巨集引入的 `impl` 區塊數量（每次巨集調用可以引入 `0..n` 個這樣的區塊）。方法的名稱可能提供提示，但仍然可能有數十個名為 `clone`、`hash`、`eq` 等的方法。

因此，本 RFC 提議保持符號名稱接近方法在錯誤訊息中的表示方式，即：

- `<Foo<u32, char>>::some_method` 用於固有方法，以及
- `<Foo<u32, char> as SomeTrait<Quux>>::some_method` 用於 trait 方法。

這可以透過擴展我們到目前為止使用的路徑定義來實現。路徑根不再總是 crate-id，我們現在也允許路徑以一個包含 self 型別和（對於 trait 方法）被實作的 trait 名稱的 `impl` 產生式開始。

因此，這種擴展形式的路徑將具有以下語法：

```
<path> = C <identifier>                      // crate-id root
       | M <type>                            // inherent impl root
       | X <type> <path>                     // trait impl root
       | N <namespace> <path> <identifier>   // nested path
       | I <path> {<generic-arg>} E          // generic arguments
```

以下是完整符號名稱的一些範例：

```
<mycrate::Foo<u32>>::foo => _RNvMINtC7mycrate3FoomE3foo
<u32 as mycrate::Foo>::foo => _RNvXmNtC7mycrate3Foo3foo
<mycrate::Foo<u32> as mycrate::Bar<u64>>::foo => _RNvXINtC7mycrate3FoomEINtC7mycrate3BaryE3foo
```


#### 泛型 Impl 中的項目

在 Rust 中，可以在泛型項目中定義項目，例如函式或 impl，如以下範例所示：

```rust
struct Foo<T>(T);

impl<T> From<T> for Foo<T> {
  fn from(x: T) -> Self {
    static MSG: &str = "...";
    panic!("{}", MSG)
  }
}
```

這裡的 `MSG`（或任何其他此類巢狀定義）不繼承 `impl` 的泛型上下文。`MSG` 是非泛型的，在其位置定義的函式也是如此。根據我們到目前為止的範例，`MSG` 的完全限定名稱因此是 `<mycrate::Foo<_> as std::convert::From<_>>::from::MSG`，其符號名稱為：

```
_RNvNvXINtC7mycrate3FoopEINtNtC3std7convert4FrompE4from3MSG
```

然而，透過 trait 特化（specialization），此符號可能會產生歧義。考慮以下程式碼：

```rust
struct Foo<T>(T);

impl<T> From<T> for Foo<T> {
  default fn from(x: T) -> Self {
    static MSG: &str = "...";
    panic!("{}", MSG)
  }
}

impl<T: Default> From<T> for Foo<T> {
  fn from(x: T) -> Self {
    static MSG: &str = "123";
    panic!("{}", MSG)
  }
}
```

請注意兩個 `MSG` 靜態變數都有路徑 `<Foo<_> as From<_>>::foo::MSG`。我們必須以某種方式消除 `impl` 的歧義。我們透過將 `impl` 的路徑加入符號名稱來做到這一點。

```
<path> = C <identifier>                      // crate-id root
       | M <impl-path> <type>                // inherent impl root
       | X <impl-path> <type> <path>         // trait impl root
       | N <namespace> <path> <identifier>   // nested path
       | I <path> {<generic-arg>} E          // generic arguments

<impl-path> = [<disambiguator>] <path>
```

兩個符號名稱將類似於：

```
_RNvNvXs2_C7mycrateINtC7mycrate3FoopEINtNtC3std7convert4FrompE4from3MSG
_RNvNvXs3_C7mycrateINtC7mycrate3FoopEINtNtC3std7convert4FrompE4from3MSG
       <----------><----------------><----------------------->
        impl-path      self-type            trait-name
```

與其他消歧義資訊一樣，此路徑通常不會由還原器實際顯示。

#### Unicode 識別符

Rust 允許 Unicode 識別符，但我們的字元集限制為 ASCII 字母數字和 `_`。為了將前者轉碼為後者，我們使用與 Swift 相同的方法，即：透過 [Punycode][punycode] 編碼所有非 ASCII 識別符，Punycode 是一種標準化且高效的編碼，能保持編碼字串相當容易閱讀的格式。例如，字串

```
"Gödel, Escher, Bach"
```

被編碼為

```
"Gdel, Escher, Bach-d3b"
```

相較於 _Base64_ 之類的編碼，這仍然能很好地呈現原始字串的樣貌。

名稱的每個組件，即在上述範例中以要讀取的位元組數開頭的任何內容，都是個別編碼的。以此方式編碼的組件會加上 `u` 前綴，讓還原器知道識別符需要進一步解碼。作為範例，函式：

```rust
mod gödel {
  mod escher {
    fn bach() {}
  }
}
```

會被修飾為：

```
_RNvNtNtC7mycrateu8gdel_5qa6escher4bach
                 <-------->
              Unicode component
```

#### 壓縮/替換

符號名稱的長度會影響編譯器、連結器和載入器需要執行的工作量。名稱越短越好。同時，Rust 的泛型可能導致相當長的名稱（由於型別推論和 `impl Trait`，這些名稱在程式碼中往往不可見）。例如，以下函式的回傳型別：

```rust
fn quux(s: Vec<u32>) -> impl Iterator<Item = (u32, usize)> {
    s.into_iter()
     .map(|x| x + 1)
     .filter(|&x| x > 10)
     .zip(0..)
     .chain(iter::once((0, 0)))
}
```

是

```rust
std::iter::Chain<
  std::iter::Zip<
    std::iter::Filter<
      std::iter::Map<
        std::vec::IntoIter<u32>,
        [closure@src/main.rs:16:11: 16:18]>,
      [closure@src/main.rs:17:14: 17:25]>,
    std::ops::RangeFrom<usize>>,
  std::iter::Once<(u32, usize)>>
```

如果此型別作為泛型引數被使用（可能反覆使用），將會產生很長的符號名稱。C++ 的模板也有同樣的問題；這就是 Itanium 名稱修飾引入壓縮概念的原因。如果定義的某個組件出現多次，它不會被重複，而是以替換標記的形式發出，允許重建它所參考的組件。本 RFC 提出的方案將使用相同的方法（但定義更簡單）。

確切的方案將在下方的參考層級說明中詳細描述，但大致運作如下：在建構修飾後的符號名稱時，我們記住輸出字串中每個可替換項目的位置，也就是說，我們追蹤那些後續出現可以被反向參考替換的內容。

可替換的項目有（1）路徑的所有前綴（包括完整路徑本身），（2）除基本型別外的所有型別，以及（3）型別層級的常數（陣列長度和傳遞給 const 泛型參數的值）。

以下是一個說明此概念的範例。名稱

```
std::iter::Chain<std::iter::Zip<std::vec::IntoIter<u32>, std::vec::IntoIter<u32>>>
```

被修飾為以下未壓縮的字串。下方的行顯示了修飾字串中已經出現過的部分，因此可以被反向參考替換。每個跨度開頭的數字給出了它第一次出現的以 0 為基底的位元組位置。

```
  0         10        20        30        40        50        60        70        80        90
_RINtNtC3std4iter5ChainINtNtC3std4iter3ZipINtNtC3std3vec8IntoItermEINtNtC3std3vec8IntoItermEEE
                            5----              5----                    5----
                          3-----------                                43---------
                                                                    41--------------------
                                                                   40-----------------------
```

編譯器應始終使用最長的可能替換以達到最佳壓縮。壓縮後的符號如下所示：

```
_RINtNtC3std4iter5ChainINtB2_3ZipINtNtB4_3vec8IntoItermEBt_EE
                          ^^^         ^^^               ^^^     back references
```

反向參考的形式為 `B<base-62-number>_`。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

參考層級說明由三個部分組成：

1. 修飾後名稱所遵循的語法規格。
2. 壓縮方案的規格。
3. Rust 實體到名稱修飾語法的對應。

對於實作還原器而言，只有前兩個章節是相關的，也就是說，還原器只需要理解名稱的語法和壓縮，而不需要關心編譯器如何產生修飾後的名稱。


### 修飾後名稱的語法

修飾後名稱的語法以擴展巴科斯-諾爾範式（extended Backus-Naur form）給出：

 - 非終端符號在角括號內（如 `<path>`）
 - 終端符號在引號內（如 `"_R"`），
 - 可選部分在方括號內（如 `[<disambiguator>]`），
 - 重複（零次或多次）以大括號表示（如 `{<type>}`）
 - 註解以 `//` 標記。

修飾後的名稱符合以下文法：

```
// The <decimal-number> specifies the encoding version.
<symbol-name> =
    "_R" [<decimal-number>] <path> [<instantiating-crate>] [<vendor-specific-suffix>]

<path> = "C" <identifier>                    // crate root
       | "M" <impl-path> <type>              // <T> (inherent impl)
       | "X" <impl-path> <type> <path>       // <T as Trait> (trait impl)
       | "Y" <type> <path>                   // <T as Trait> (trait definition)
       | "N" <namespace> <path> <identifier> // ...::ident (nested path)
       | "I" <path> {<generic-arg>} "E"      // ...<T, U> (generic args)
       | <backref>

// Path to an impl (without the Self type or the trait).
// The <path> is the parent, while the <disambiguator> distinguishes
// between impls in that same parent (e.g. multiple impls in a mod).
// This exists as a simple way of ensure uniqueness, and demanglers
// don't need to show it (unless the location of the impl is desired).
<impl-path> = [<disambiguator>] <path>

// The <decimal-number> is the length of the identifier in bytes.
// <bytes> is the identifier itself, and it's optionally preceded by "_",
// to separate it from its length - this "_" is mandatory if the <bytes>
// starts with a decimal digit, or "_", in order to keep it unambiguous.
// If the "u" is present then <bytes> is Punycode-encoded.
<identifier> = [<disambiguator>] <undisambiguated-identifier>
<disambiguator> = "s" <base-62-number>
<undisambiguated-identifier> = ["u"] <decimal-number> ["_"] <bytes>

// Namespace of the identifier in a (nested) path.
// It's an a-zA-Z character, with a-z reserved for implementation-internal
// disambiguation categories (and demanglers should never show them), while
// A-Z are used for special namespaces (e.g. closures), which the demangler
// can show in a special way (e.g. `NC...` as `...::{closure}`), or just
// default to showing the uppercase character.
<namespace> = "C"      // closure
            | "S"      // shim
            | <A-Z>    // other special namespaces
            | <a-z>    // internal namespaces

<generic-arg> = <lifetime>
              | <type>
              | "K" <const> // forward-compat for const generics

// An anonymous (numbered) lifetime, either erased or higher-ranked.
// Index 0 is always erased (can show as '_, if at all), while indices
// starting from 1 refer (as de Bruijn indices) to a higher-ranked
// lifetime bound by one of the enclosing <binder>s.
<lifetime> = "L" <base-62-number>

// Specify the number of higher-ranked (for<...>) lifetimes to bound.
// <lifetime> can then later refer to them, with lowest indices for
// innermost lifetimes, e.g. in `for<'a, 'b> fn(for<'c> fn(...))`,
// any <lifetime>s in ... (but not inside more binders) will observe
// the indices 1, 2, and 3 refer to 'c, 'b, and 'a, respectively.
// The number of bound lifetimes is value of <base-62-number> + 1.
<binder> = "G" <base-62-number>

<type> = <basic-type>
       | <path>                      // named type
       | "A" <type> <const>          // [T; N]
       | "S" <type>                  // [T]
       | "T" {<type>} "E"            // (T1, T2, T3, ...)
       | "R" [<lifetime>] <type>     // &T
       | "Q" [<lifetime>] <type>     // &mut T
       | "P" <type>                  // *const T
       | "O" <type>                  // *mut T
       | "F" <fn-sig>                // fn(...) -> ...
       | "D" <dyn-bounds> <lifetime> // dyn Trait<Assoc = X> + Send + 'a
       | <backref>

<basic-type> = "a"      // i8
             | "b"      // bool
             | "c"      // char
             | "d"      // f64
             | "e"      // str
             | "f"      // f32
             | "h"      // u8
             | "i"      // isize
             | "j"      // usize
             | "l"      // i32
             | "m"      // u32
             | "n"      // i128
             | "o"      // u128
             | "s"      // i16
             | "t"      // u16
             | "u"      // ()
             | "v"      // ...
             | "x"      // i64
             | "y"      // u64
             | "z"      // !
             | "p"      // placeholder (e.g. for generic params), shown as _

// If the "U" is present then the function is `unsafe`.
// The return type is always present, but demanglers can
// choose to omit the ` -> ()` by special-casing "u".
<fn-sig> = [<binder>] ["U"] ["K" <abi>] {<type>} "E" <type>

<abi> = "C"
      | <undisambiguated-identifier>

<dyn-bounds> = [<binder>] {<dyn-trait>} "E"
<dyn-trait> = <path> {<dyn-trait-assoc-binding>}
<dyn-trait-assoc-binding> = "p" <undisambiguated-identifier> <type>
<const> = <type> <const-data>
        | "p" // placeholder, shown as _
        | <backref>

// The encoding of a constant depends on its type. Integers use their value,
// in base 16 (0-9a-f), not their memory representation. Negative integer
// values are preceded with "n". The bool value false is encoded as `0_`, true
// value as `1_`. The char constants are encoded using their Unicode scalar
// value.
<const-data> = ["n"] {<hex-digit>} "_"

// <base-62-number> uses 0-9-a-z-A-Z as digits, i.e. 'a' is decimal 10 and
// 'Z' is decimal 61.
// "_" with no digits indicates the value 0, while any other value is offset
// by 1, e.g. "0_" is 1, "Z_" is 62, "10_" is 63, etc.
<base-62-number> = {<0-9a-zA-Z>} "_"

<backref> = "B" <base-62-number>

// We use <path> here, so that we don't have to add a special rule for
// compression. In practice, only a crate root is expected.
<instantiating-crate> = <path>

// There are no restrictions on the characters that may be used
// in the suffix following the `.` or `$`.
<vendor-specific-suffix> = ("." | "$") <suffix>
```

#### 命名空間標記

命名空間由實作定義的單一字元標記（`<namespace>` 產生式）識別。只有閉包（`C`）和 shim（`S`）有指定的特定字元，讓還原器可以可靠地據此調整其輸出。其他命名空間標記在還原時必須被省略或按原樣顯示。

這是對編譯器目前實作的讓步。雖然語言只知道兩個命名空間（型別命名空間和值命名空間），但編譯器在一些重要的資料結構中使用了更多命名空間，且消歧義索引是根據這些內部資料結構分配的。因此，為了不強迫編譯器花費處理時間重建不同的消歧義索引，使用了內部未指定的「命名空間」。這在未來可能會改變。

#### 型別層級常數

如上所述，文法透過 `<const-data> = {<hex-digit>} "_"` 產生式編碼常數值，其中 `{<hex-digit>}` 是常數的數值，而非其位元組表示。使用數值是平台無關的，但不容易擴展到非整數資料型別。

未來 Rust 可能會支援複雜的型別層級常數（即不僅僅是整數）。本 RFC 建議將為這些常數開發適當的名稱修飾作為未來 const 泛型工作的一部分，目前只定義整數值的名稱修飾。

#### Punycode 識別符

Punycode 產生形式為 `([[:ascii:]]+-)?[[:alnum:]]+` 的字串。這是有問題的，因為 `-` 字元不在支援的字元集中；Punycode 使用它來分隔 ASCII 部分（如果存在）和非 ASCII 字元的 base-36 編碼。

因此，我們偏離標準 Punycode，用 `_` 字元替換 `-` 字元。

以下是一些範例：

| 原始            | Punycode        | Punycode + 編碼     |
|-----------------|-----------------|---------------------|
| føø             | f-5gaa          | f_5gaa              |
| α_ω             | _-ylb7e         | __ylb7e             |
| 铁锈             | n84amf          | n84amf              |
| 🤦              | fq9h            | fq9h                |
| ρυστ            | 2xaedc          | 2xaedc              |

有了此後處理，Punycode 字串就可以像一般識別符一樣處理，不需要進一步的特殊處理。


#### 供應商特定後綴

類似於 [Itanium C++ ABI 名稱修飾方案][itanium-mangling-structure]，包含句點（`.`）或美元符號（`$`）的符號名稱表示該符號的供應商特定版本。句點或美元符號之後的字元沒有限制。

這在實務上可能發生在本地唯一的名稱需要變為全域唯一時。例如，LLVM 可以在 LTO 期間附加 `.llvm.<numbers>` 後綴以確保名稱唯一，而 `$` 可用於 Mach-O 上的線程局部資料。在這些情況下，忽略後綴通常是沒問題的：帶後綴的名稱與原始名稱具有相同的語意。

[itanium-mangling-structure]: https://itanium-cxx-abi.github.io/cxx-abi/abi.html#mangling-structure

### 壓縮

符號名稱壓縮透過將修飾名稱中已經出現過的部分替換為反向參考來運作。壓縮直接內建在名稱修飾演算法中，如以下虛擬碼所示：

```rust
fn mangle(node, output_string, substitution_dictionary) {
    if let Some(backref) = substitution_dictionary.get(node) {
        // Emit the backref instead of the node's contents
        mangle(backref, output_string)
    } else {
        // Remember where the current node starts in the output
        let start_position = output_string.len()

        // Do the actual mangling, including recursive mangling of child nodes

        // Add the current node to the substitution dictionary
        if node.is_substitutable() {
            substitution_dictionary.insert(node, start_position)
        }
    }
}
```

此演算法自動選擇最佳壓縮，因為父節點（總是更大的）會在子節點之前被訪問。

請注意，此種壓縮依賴於所有可替換的 AST 節點都具有自我終止的修飾形式這一事實，也就是說，給定編碼節點的起始位置，文法保證節點在哪裡結束始終是明確的。這透過不允許可替換產生式末尾有可選或重複元素來確保。


#### 解壓縮

解壓縮也直接內建在還原/解析中。當遇到反向參考時，我們解碼參考的位置並使用一個臨時的還原器/解析器來解碼節點的實際內容：

```rust
fn demangle_at(&mut pos, mangled, output_string) {
  if is_backref(*pos, mangled) {
    // Read the byte offset of the referenced node and
    // advance `pos` past the backref.
    let mut referenced_pos = decode(pos, mangled);
    demangle_at(&mut referenced_pos, mangled, output_string)
  } else {
    // do regular demangling
  }
}
```

使用位元組偏移量作為反向參考的鍵（如本 RFC 所做的），相較於使用後序遍歷索引（如 Itanium 名稱修飾所做的），有一個優勢：還原器不需要複製名稱修飾器的替換索引邏輯，而這可能變得相當複雜（如本 RFC 初始版本中提出的壓縮方案所展示的）。

#### 關於實作高效還原器的注意事項

名稱修飾語法的建構方式允許實作高效的還原器：

 - 修飾後的名稱包含的資訊順序與還原後的名稱預期包含的順序相同。因此，還原器可以在解析修飾形式的同時直接產生其輸出。不需要在記憶體中明確地實例化 AST。

 - 解壓縮也是如此。解壓縮可以在不分配堆疊以外的記憶體的情況下完成。或者，還原器可以維護一個簡單的陣列，將反向參考索引對應到已產生輸出中的範圍。當它遇到需要展開的 `<backref>` 時，它可以直接查找對應的範圍並執行簡單的 `memcpy`。

解析、解壓縮和還原因此可以在對修飾名稱的單次遍歷中完成，不需要複雜的資料結構，這在必須實作 `#[no_std]` 或 C 還原器時很有用。（請注意，Punycode 會稍微複雜化解碼，因為在一般情況下它需要動態記憶體配置，但可以用堆疊上的緩衝區針對合理的最大支援長度來實作）。

### 將 Rust 語言實體對應到符號名稱

本 RFC 建議以下 Rust 實體到修飾名稱的對應：

- 具名函式、方法和靜態變數應由 `<path>` 產生式表示。

- 路徑應以能作為路徑根的最內層實體為根。根可以是 crate-id、固有 impl、trait impl 和（對於預設方法中的項目）trait 定義。

- 編譯器可以自由選擇保留範圍中的消歧義索引和命名空間標記，只要它確保識別符的明確性。

- 等於預設值的泛型引數不應被編碼，以節省空間。


## 缺點
[drawbacks]: #drawbacks

為什麼我們 *不* 應該做這件事？

- 目前/舊版基於符號雜湊的方案具有靈活性，因為雜湊可以隨意更改。也就是說，目前名稱修飾方案的不穩定部分被很好地包含住，不會持續破壞外部工具。使用本 RFC 提出的方案，破壞的風險更大，因為它暴露了更多資訊。


## 理由和替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

考慮的替代方案有：

 1. 保留目前的方案。畢竟它確實滿足了最低需求。然而，普遍的共識似乎是，這會導致人們在回溯追蹤或效能分析器中遇到（還原後的）符號名稱時感到不愉快的驚訝。

 2. 保留目前的方案但加以清理，使非雜湊部分更一致且更具表達力。保留雜湊部分作為防止符號衝突的保障，其餘部分僅用於還原。這樣做的缺點是雜湊仍然不可預測，且如果符號應包含更多關於泛型引數的人類可讀資訊，符號會變得相當長。

 3. 為最終成為符號的項目定義一種標準化的美觀列印格式，然後透過 Punycode 編碼以滿足字元集限制。這會相當簡單。符號名稱將保持某種程度的人類可讀性（但不太好，因為所有分隔符都會被去除）。但如果沒有某種額外的壓縮，符號名稱會變得相當長。

 4. 使用前一個方案但套用上述壓縮方案。我們可以這樣做，但這實際上不會比本 RFC 提出的方案更簡單。

 5. 為最終成為符號的項目定義一種標準化的美觀列印格式，用 `zstd`（專門為 Rust 符號訓練的）壓縮，並將結果編碼為 `base63`。這相當簡單但失去了所有人類可讀性。不清楚壓縮效果如何。它會將 `zstd` 規格拉入名稱修飾方案規格中，以及預訓練的字典。

## 先前技術
[prior-art]: #prior-art

具有公開規格的主要現代名稱修飾方案之一是 [Itanium C++ ABI][itanium-mangling] 方案，用於 GCC 工具鏈的 C++。本 RFC 的初始版本緊密遵循 Itanium 名稱修飾，然而最新版本僅保留了識別符的行程長度編碼和一些用於標記基本型別等事項的字面值。Itanium 方案因其過於複雜而受到批評，原因在於其廣泛的文法和兩個獨立的壓縮方案。

使用 [Punycode][punycode] 處理 Unicode 識別符的想法取自 [Swift][swift-gh] 程式語言的[名稱修飾方案][swift-mangling]。

[punycode]: https://tools.ietf.org/html/rfc3492
[itanium-mangling]: http://refspecs.linuxbase.org/cxxabi-1.86.html#mangling
[swift-gh]: https://github.com/apple/swift
[swift-mangling]: https://github.com/apple/swift/blob/master/docs/ABI/Mangling.rst#identifiers


## 未解決的問題
[unresolved-questions]: #unresolved-questions

### Punycode vs UTF-8
在 pre-RFC 階段，有人建議在允許的平台上，Unicode 識別符應以 UTF-8 而非 Punycode 編碼。GCC、Clang 和 MSVC 似乎都是這樣做的。本 RFC 的作者很難對此問題做出決定。以下是一些可能影響最終決定的有趣觀點：

- 使用 UTF-8 而非 Punycode 會使包含非 ASCII 識別符的修飾字串更具人類可讀性。對於還原後的字串則沒有差異。

- Punycode 支援是不可省略的，因為某些平台只允許非常有限的符號名稱字元集。因此，我們會在某些平台上使用 UTF-8，在其他平台上使用 Punycode，使得更難預測給定項目的符號名稱。

- Punycode 編碼和解碼對名稱修飾器和還原器來說需要更多的執行時間開銷。

- 一旦還原器支援 Punycode，同時支援兩種編碼就不需要太多額外工作。`u` 識別符前綴告訴還原器是否為 Punycode。否則可以假設為 UTF-8，而 UTF-8 已經包含了 ASCII。

**更新**：本 RFC 建議還原器必須支援 Punycode 編碼的識別符，但目前由編譯器實作決定是否在給定平台上使用它。如果 Rust 未來想定義穩定的 ABI，則需要重新審視此問題。

### 在函式符號中編碼參數型別

有人建議函式和方法的參數型別也應以修飾形式編碼。這對於符號名稱的唯一性不是必要的，但它會提供額外的保障，防止定義和呼叫者對函式接受的參數做出不同假設的靜默 ABI 相關錯誤。本 RFC 不提議這樣做，因為：

 - Rust 透過 crate 中繼資料確保這不會發生，
 - 這會使符號名稱更長，且
 - 此保障只能捕獲部分而非全部的 ABI 相關錯誤。

然而，關於此主題尚未做出最終決定。

**更新**：本 RFC 建議參數型別 *不* 編碼到函式和方法符號中。符號名稱已經因為編碼額外資訊而變得明顯更長，且針對 ABI 不匹配提供的額外保障對 Rust 的相關性低於對其他沒有函式庫/crate 中繼資料概念的語言。


## 附錄 A - 建議的還原格式

本 RFC 建議名稱應還原為與 Rust 原始碼、編譯器錯誤訊息和 `rustdoc` 中使用的語法匹配的形式：

 - 路徑組件應以 `::` 分隔。

 - 如果路徑根是 `<crate-id>`，應列印為 crate 名稱。如果上下文需要以確保正確性，也可以列印 crate 消歧義符，例如 `std[a0b1c2d3]::collections::HashMap`。在這種情況下 `a0b1c2d3` 就是消歧義符。通常，為了更好的可讀性，消歧義符可以省略。

 - 如果路徑根是 impl，應列印為 `<SelfType>`（對於固有 impl）或 `<SelfType as Trait>`（對於 trait impl），就像編譯器在錯誤訊息中所做的那樣。AST 節點中也包含的 `<impl-path>` 通常應被省略。

 - 泛型引數列表應還原為 `<T1, T2, T3>`。

 - 識別符可以有數字消歧義符（`<disambiguator>` 產生式）。消歧義符的語法版本對應到一個數字索引。如果消歧義符不存在，此索引為 0。如果它的形式為 `s_`，則索引為 1。如果它的形式為 `s<base-62-digit>_`，則索引為 `<base-62-digit> + 2`。消歧義符的建議還原格式為 `[<index>]`。然而，為了更好的可讀性，這些消歧義符通常應在還原中完全省略。索引為零的消歧義符 _總是_ 可以省略。

   閉包是例外。由於閉包沒有名稱，消歧義符是唯一識別它們的東西。因此，閉包的建議還原格式為 `{closure}[<index>]`。

## 附錄 B - 範例

我們假設所有範例都定義在名為 `mycrate[1234]` 的 crate 中。


### 獨立項目

```rust
mod foo {
  mod bar {
    fn baz() {}
  }
}
```
- 未修飾：`mycrate::foo::bar::baz`
- 修飾後：`_RNvNtNtCs1234_7mycrate3foo3bar3baz`


### 在固有方法中定義的項目

```rust
struct Foo<T>(T);

impl<T> Foo<T> {
  pub fn bar<U>(_: U) {
    static QUUX: u32 = 0;
    // ...
  }
}
```

- 未修飾：`<mycrate::Foo<_>>::bar::QUUX`
- 修飾後：`_RNvNvMCs1234_7mycrateINtCs1234_7mycrate3FoopE3bar4QUUX`


### 在 Trait 方法中定義的項目

```rust
struct Foo<T>(T);

impl<T> Clone for Foo<T> {
  fn clone(&self) -> Self {
    static QUUX: u32 = 0;
    // ...
  }
}
```
- 未修飾：`<mycrate::Foo<_> as std::clone::Clone>::clone::QUUX`
- 修飾後：`_RNvNvXCs1234_7mycrateINtCs1234_7mycrate3FoopENtNtC3std5clone5Clone5clone4QUUX`


### 在靜態變數初始化器中定義的項目

```rust
pub static QUUX: u32 = {
  static FOO: u32 = 1;
  FOO + FOO
};
```
- 未修飾：`mycrate::QUUX::FOO`
- 修飾後：`_RNvNvCs1234_7mycrate4QUUX3FOO`


### 從本身包含替換的前綴建構的壓縮前綴 - TODO
- 未修飾：`mycrate::foo<mycrate::bar,mycrate::bar::baz>`
- 修飾後：`_RINvCs1234_7mycrate3fooNvB4_3barNvBn_3bazE`


### 漸進式型別壓縮
- 未修飾：`std::foo<(std::Bar,std::Bar),(std::Bar,std::Bar)>`
- 修飾後：`_RINxC3std3fooTNyB4_3BarBe_EBd_E`


## 附錄 C - 變更記錄
- 移除介紹中對 Itanium 名稱修飾的提及。
- 弱化「可預測性」目標。
- 移除不為生命週期提供名稱修飾的非目標。
- 新增不嘗試標準化還原形式的非目標。
- 更新規格和範例為 eddyb 提出的新文法。
- `impl` 消歧義策略改為使用 impl 路徑而非參數約束。
- 更新先前技術章節，不再說本 RFC 是 Itanium 名稱修飾的改編。
- 更新編譯器預期的消歧義索引和命名空間標記分配。
- 移除「複雜度」缺點，因為該方案已不再非常複雜。
- 移除未解決問題「為 crate 消歧義符重用 `<disambiguator>`」。
- 在參考層級說明中新增關於預設泛型引數的注意事項。
- 新增關於 Punycode 使解碼更複雜的注意事項。
- 解決複雜常數資料的問題。
- 為 Punycode 識別符的開放問題新增建議的解決方案。
- 為函式參數型別編碼的開放問題新增建議的解決方案。
- 允許識別符以數字開頭。
- 使 `<fn-sig>` 和 `<dyn-bounds>` 產生式中的 `<binder>` 成為可選。
- 擴展 `<const-data>` 以包含 `bool` 值、`char` 值和負整數值。
- 從常數佔位符移除型別。
- 允許供應商特定後綴。
