> 本文為 [RFC 2523](https://rust-lang.github.io/rfcs/2523-cfg-path-version.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cfg_version` and `cfg_accessible`
- Start Date: 2018-08-12
- RFC PR: [rust-lang/rfcs#2523](https://github.com/rust-lang/rfcs/pull/2523)
- Rust Issue: [rust-lang/rust#64796](https://github.com/rust-lang/rust/issues/64796) and [rust-lang/rust#64797](https://github.com/rust-lang/rust/issues/64797)

## 摘要
[summary]: #summary

允許使用者透過 `#[cfg(..)]` 來判斷以下條件：

+ 是否具有特定的最低 Rust 版本（`#[cfg(version(1.27.0))]`）。
+ 某個外部路徑是否可存取
  （`#[cfg(accessible(::std::mem::ManuallyDrop))]`）。

## 動機
[motivation]: #motivation

[stability_stagnation]: https://blog.rust-lang.org/2014/10/30/Stability.html
[what_is_rust2018]: https://blog.rust-lang.org/2018/07/27/what-is-rust-2018.html

Rust 的核心理念之一是
[*「穩定而不停滯」*][stability_stagnation]。
在持續改進語言和社群的同時，我們在堅守這個理念方面取得了長足的進步。這在即將到來的 [Rust 2018 版本][what_is_rust2018] 中尤為明顯。

然而，儘管語言演進的情況良好，
函式庫作者的處境卻不盡如人意。
如今，crate 作者常常面臨一個兩難困境：*「我應該為較新版本的 Rust 提供更多功能和實作，還是應該維持與更多編譯器版本的相容性？」*

[cargo_version_selection]: http://aturon.github.io/2018/07/25/cargo-version-selection/

儘管 [有許多思考][cargo_version_selection] 致力於透過強化 cargo 來減少「依賴地獄」：

+ 使用者對其依賴項的**控制**能力。
+ crate 彼此之間的**相容性**。
+ 減少確保版本互相協作的**維護**負擔。

[RFC 2483]: https://github.com/rust-lang/rfcs/pull/2483

……但對於如何改善條件式編譯以擴展 crate 所支援的版本範圍，卻鮮少受到關注。若我們如 [RFC 2483] 所提議獲得 LTS 頻道，這一點將變得至關重要。

[version_check]: https://crates.io/crates/version_check

目前對此類條件式編譯的支援十分不足。
雖然 [確實可以][version_check] 檢查是否高於特定編譯器版本，但這些工具目前在人體工學方面不夠理想。
特別是，它們需要設定 `build.rs` 檔案，並預先宣告你想了解的版本。
這些工具也無法在不對 `use ::std::some::path;` 等簡單程式進行試驗性建置的情況下，
確認某個路徑是否存在，反而迫使你去查詢該路徑是在哪個版本中引入的。

*我們可以做得更好。* 本 RFC 旨在透過在語言本身中提供函式庫作者所需的工具來解決此問題。透過[摘要]中提出的功能，我們希望讓維持*相容性*和支援更多編譯器版本變得*輕鬆無痛*，並給予作者對所支援內容的大量*控制*能力。

[rust-lang-nursery/error-chain#101]: https://github.com/rust-lang-nursery/error-chain/issues/101

本 RFC 支援的另一個使用案例是透過檢查特定版本來繞過編譯器錯誤。這種情況的一個範例記錄在 [rust-lang-nursery/error-chain#101] 中。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### `#[cfg(accessible($path))]`

假設我們希望在標準函式庫提供 `Iterator::flatten` 方法時使用它（因為它在某個 Rust 版本中已可使用），否則退回使用 `Itertools::flatten`。
我們可以用以下程式碼片段來實現：

```rust
#[cfg(accessible(::std::iter::Flatten))]
fn make_iter(limit: u8) -> impl Iterator<Item = u8> {
    (0..limit).map(move |x| (x..limit)).flatten()
}

#[cfg(not(accessible(::std::iter::Flatten)))]
fn make_iter(limit: u8) -> impl Iterator<Item = u8> {
    use itertools::Itertools;
    (0..limit).map(move |x| (x..limit)).flatten()
}

// 更好的寫法
fn make_iter(limit: u8) -> impl Iterator<Item = u8> {
    #[cfg(not(accessible(::std::iter::Flatten)))]
    use itertools::Itertools;
    (0..limit).map(move |x| (x..limit)).flatten()
}

fn main() {
    println!("{:?}", make_iter(10).collect::<Vec<_>>());
}
```

這段程式碼的作用如下：

1. 如果路徑 `::std::iter::Flatten` 存在，編譯器將編譯第一個版本的 `make_iter`。如果路徑不存在，編譯器將改為編譯第二個版本的 `make_iter`。

第 1 點的結果是，你的 crate 將在較新版本的 Rust 上使用 `Iterator::flatten`，在較舊的編譯器上使用 `Itertools::flatten`。
這樣的結果是，作為 crate 作者，當使用者使用較新版本的 Rust 時，你無需發布任何新版本的 crate，編譯器就會自動切換到 libstd 版本。

[`proptest`]: https://github.com/altsysrq/proptest
[adding support]: https://github.com/AltSysrq/proptest/blob/67945c89e09f8223ae945cc8da029181822ce27e/src/num.rs#L66-L76

一旦標準函式庫穩定了 `iter::Flatten`，
未來的穩定版編譯器將開始使用第一個版本的函式。

在這個案例中，我們使用了 `accessible` 旗標來處理因加入 `Iterator::flatten` 而對我們使用 `Itertools::flatten` 造成的問題。
我們也可以將這些機制用於純粹的加法案例。
以 [`proptest`] crate [加入支援] `RangeInclusive` 為例：

```rust
// #[cfg_attr(feature = "unstable", feature(inclusive_range))]
// ^-- 如果加入這行；那麼 `cargo build --features unstable`
//     會讓 nightly 編譯器啟用功能閘門。
//     注意這有一些內在風險，類似於
//     `#[cfg(nightly)]`（如本 RFC 後文所討論）。

macro_rules! numeric_api {
    ($typ:ident) => {
        ...

        #[cfg(accessible(::core::ops::RangeInclusive))]
        impl Strategy for ::core::ops::RangeInclusive<$typ> {
            type Tree = BinarySearch;
            type Value = $typ;

            fn new_tree(&self, runner: &mut TestRunner) -> NewTree<Self> {
                Ok(BinarySearch::new_clamped(
                    *self.start(),
                    $crate::num::sample_uniform_incl(runner, *self.start(), *self.end()),
                    *self.end()))
            }
        }

        ...
    }
}

macro_rules! unsigned_integer_bin_search {
    ($typ:ident) => {
        pub mod $typ {
            use rand::Rng;

            use strategy::*;
            use test_runner::TestRunner;

            int_any!($typ);
        }
    }
}

unsigned_integer_bin_search!(u8);
unsigned_integer_bin_search!(u16);
...
```

這意味著 `proptest` 可以持續演進並加入對標準函式庫中 `RangeInclusive` 及語言中 `x..=y` 語法的支援，而無需發布新的破壞性變更版本。
`proptest` 的依賴者只需使用定義了 `::core::ops::RangeInclusive` 的編譯器版本，即可利用此功能。

到目前為止，我們只使用 `accessible(..)` 來參照標準函式庫中的路徑。然而，雖然這將是一個較少見的使用案例，你也可以使用此旗標來測試某個路徑是否存在於生態系統中的某個函式庫裡。例如，當你需要支援某個函式庫的較低次要版本，同時又要加入對較高次要版本中某些功能的支援時，這就非常有用。

### `#[cfg(version(1.27.0))]`

到目前為止，我們只改善了對函式庫功能的支援，從未涉及語言功能。透過檢查是否在某個最低 Rust 版本或更高版本上，我們可以條件式地支援此類新功能。
例如：

```rust
#[cfg_attr(version(1.27), must_use)]
fn double(x: i32) -> i32 {
    2 * x
}

fn main() {
    double(4);
    // warning: unused return value of `double` which must be used
    // ^--- 此警告只在 Rust >= 1.27 時出現。
}
```

另一個範例是在 Rust 1.28 及更高版本上選用系統分配器：

```rust
#[cfg(version(1.28))]
// 或：#[cfg(accessible(::std::alloc::System))]
use std::alloc::System;

#[cfg_attr(version(1.28), global_allocator)]
static GLOBAL: System = System;

fn main() {
    let mut v = Vec::new();
    // 這將使用系統分配器來分配記憶體。
    // ^--- 但只在 Rust 1.28 及更高版本上！
    v.push(1);
}
```

請注意，對於這些特定功能，你將無法使用 `#[cfg(version(..))]`，因為它們是在本 RFC 的功能穩定之前引入的。這意味著你不能在程式碼中加入 `version(1.28)` 並期望 Rust 1.28 編譯器啟用該程式碼。
不過，未來將有功能可以使用此機制。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### `#[cfg(version(<semver>))]`

`cfg` 屬性新增了一個 `version` 旗標。
此旗標具有以下語法（其中 `\d` 是 `0` 到 `9` 的任意數字）：

```rust
flag : "version" "(" semver ")" ;
semver : digits ("." digits ("." digits)?)? ;
digits : \d+ ;
```

[caret requirements]: https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html#caret-requirements

當且僅當 Rust 編譯器認為自身版本大於或等於 `semver` 字串中的版本時，`#[cfg(version(<semver>)]` 旗標才被視為啟用。
大於或等於的定義依據 [插入號需求（caret requirements）][caret requirements]。

### `#[cfg(accessible($path))]`

`cfg` 屬性新增了一個 `accessible` 旗標。

#### 語法形式

此旗標要求在括號內指定一個 `path` 片段，而非字串字面值。`$path` 必須以前導的 `::` 開頭，且不得參照當前 crate 的任何部分（例如使用 `::crate::foo`、`::self::foo` 或 `::super::foo`，若此類路徑合法的話）。
此限制的存在是為了確保使用者不會嘗試對自己 crate 的部分進行條件式編譯，因為當 `accessible` 旗標在項目上被檢查時，該 crate 尚未被編譯。

#### 基本語義

當且僅當 `$path` 所指的路徑存在且為公開時，`#[cfg(accessible($path))]` 旗標才被視為啟用。

#### `#![feature(..)]` 閘門控制

在檢查路徑是否存在時，如果閘門已被啟用，編譯器將認為受功能閘門控制的項目存在。

**注意：** 在關於 `#[cfg(nightly)]` 的章節以及[指南級說明][guide-level-explanation]中，我們指出了將 `cfg(feature = "unstable")` 與 `accessible(..)` 結合使用以加入對預期將穩定的不穩定功能的條件式支援時，存在一些風險。關於此類使用方式：

1. 關於 `accessible(..)` 的面向使用者文件，應透過範例突顯風險場景，包括可能的破壞性變更。

2. 我們的穩定性政策更新為：因誤用 `accessible(..)` 造成的破壞屬於*允許的*破壞。因此，Rust 團隊不會因為破壞了使用 `accessible(..)` 來閘控這些功能的 crate 而延遲發布或取消穩定化功能。

#### 固有實作

如果路徑指向固有實作中的項目，當任何泛型參數組合都能導向該項目時，該路徑將被視為存在。要檢查某個項目是否存在於套用了特定具體型別序列的型別建構子的實作中，可以使用 `::foo::bar::<T>::item` 語法。

#### 欄位

也可以參照 `struct`、`enum` 和 `union` 的欄位。
假設 `foobar` crate 中有以下定義：

```rust
pub struct Person { pub ssn: SSN, age: u16 }

pub enum Shape<Unit> {
    Triangle { pub sides: [Unit; 3] },
    ...
}

pub union MaybeUninit<T> { uninit: (), pub value: T }
```

我們可以像這樣參照它們：

```rust
#[cfg(all(
    accessible(::foobar::Person::ssn),
    accessible(::foobar::Shape::Triangle::sides),
    accessible(::foobar::Shape::MaybeUninit::value)
))]
fn do_stuff() {
    ...
}
```

#### 巨集

最後，在判斷路徑是否可存取時，還會考慮到 bang 巨集、derive 巨集、各種屬性（包括內建的、使用者提供的，以及潛在的 derive 輔助屬性）。

### `cfg_attr` 和 `cfg!`

請注意，上述章節同樣適用於屬性 `#[cfg_attr(..)]` 以及特殊巨集 `cfg!(..)`，即 `version(..)` 和 `accessible(..)` 也被加入到這些中。

## 缺點
[drawbacks]: #drawbacks

有一個論點是，假設標準函式庫移除了某個不穩定項目，如果每個人都透過 `#[cfg(accessible(..))]` 使用它，我們可能「不會注意到」。

### 漸增的垃圾程式碼及其回收

有時功能閘門永遠無法進入穩定版而被廢棄，這種情況雖然不常見，但確實會發生。
當這種情況發生時，在 `#[cfg(accessible(::std::the::obsoleted::path))]` 下條件式編譯的程式碼將成為只是擺在那裡的垃圾。隨著時間推移，這些垃圾可能增長到不可忽視的程度。

然而，如果我們以 [RFC 2483] 的方式提供 LTS 頻道，那麼當 LTS 版本更換時，就有機會對不再使用的定義進行一些「垃圾回收」。

## 理由和替代方案
[alternatives]: #rationale-and-alternatives

### `accessible(..)`

`accessible` 機制的主要理由是，當你想支援某個函式庫功能時，你腦中所想的是某個路徑，而非它是在哪個版本加入的。例如，如果你想使用 `ManuallyDrop`，你可以直接詢問它是否存在。`version` 反而是該功能的代理。與其透過間接方式偵測我們所需的路徑是否可用，我們可以直接檢查路徑是否存在。
這樣，使用者就不必查找功能的最低版本號。

你可能認為 `version(..)` 涵蓋了 `accessible(..)`。
然而，我們認為並非如此。原因在於，在啟用 libstd 中路徑的 `feature = "unstable"` 功能時，我們尚不知道它將在哪個最低版本下受支援。
如果我們嘗試使用 `version(..)` 來支援它，可能需要更新最低版本少數幾次。
然而，即使只更新一次，也意味著你需要發布新版本的 crate。如果改用 `accessible(..)`，除非路徑名稱在中間發生變化，否則甚至一次都不需要更新。

`accessible(..)` 支援而 `version(..)` 不支援的另一個使用案例是檢查原子型別的支援，例如 `accessible(::std::sync::atomic::AtomicU8)`。這涵蓋了提議中的 `#[cfg(target_has_atomic = "..")]` 構造。

#### 防止相對路徑

我們強制要求 `accessible(..)` 中的所有路徑必須以 `::` 開頭，原因是如果允許相對路徑，且使用者寫了 `accessible(self::foo)`，那麼可能構造出如下情況：

```rust
#[cfg(accessible(self::bar)]
fn foo() {}

#[cfg(accessible(self::foo)]
fn bar() {}
```

一種解決方法是在 `cfg` 剝離之前收集所有項目，但這可能導致階段分離方面的問題。
因此，我們透過一個簡單的語法檢查來防止此情況發生。

我們可以使用的一種機制是讓 `accessible(..)` 使用不同於 `use` 的解析演算法。我們首先在語法上拒絕 `self::$path`、`super::$path` 和 `crate::$path`。
然後，解析演算法需要處理如下情況：

```rust
#[cfg(accessible(bar)]
fn foo() {}

#[cfg(accessible(foo)]
fn bar() {}
```

只需不考慮本地項目，並假設 `bar` 和 `foo` 是 crate。雖然這樣可以透過省去兩個字元來使 `accessible($path)` 更符合人體工學，但假設採用 `uniform_paths` 系統，這可能會讓一些認為 `bar` 和 `foo` 指的是本地 crate 的使用者感到困惑。這是個問題，因為使用者無法立即辨別兩者的差異，需要一個不同的 crate 才能觀察到差異。

另外請注意，要求帶前導 `::` 的絕對路徑與不要求前導 `::` 完全向前相容。如果我們在未來發現此限制是個問題，可以移除該限制。

#### `#[cfg(accessible(..))` 或 `#[cfg(accessible = ..)`

我們需要在語法 `accessible(..)` 和 `accessible = ..` 之間做選擇。
我們選擇前者而非後者的原因是前者的語法更像是一個問題/查詢，而後者更像是一個既成事實的陳述。

此外，若要啟用 `accessible = $path`，我們需要擴展元語法（meta grammar）。我們可以透過觀察 `serde_derive` 等 crate 允許使用者寫 `#[serde(default = "some::function")]` 來自行證明此改動的合理性。透過修改語法，我們可以允許使用者改寫為 `#[serde(default = some::function)]`。
然而，在此情況下，`accessible($path)` 似乎是最佳的符號方式。

如果我們希望擴展元語法，可以透過將：

```
named_value : "=" lit ;

meta_or_lit : meta | lit ;
meta_or_lit_list : meta_or_lit "," meta_or_lit_list ","? ;
meta_list : "(" meta_or_lit_list ")" ;
meta : path ( named_value | meta_list )? ;
```

改為：

```
lit_or_path : path | lit ;
named_value : "=" lit_or_path ;

meta_or_lit : meta | lit ;
meta_or_lit_list : meta_or_lit "," meta_or_lit_list ","? ;
meta_list : "(" meta_or_lit_list ")" ;
meta : path ( named_value | meta_list )? ;
```

#### 命名爭議

有人可能考慮用其他名稱來替代 `accessible`。
一些候選名稱包括：

+ `reachable`
+ `path_accessible`
+ `usable`
+ `can_use`
+ `path_exists`
+ `have_path`（或 `has_path`）
+ `have`
+ `have_item`
+ `path_reachable`
+ `item_reachable`
+ `item_exists`

##### `accessible`

目前選擇 `accessible` 是因為它清楚地傳達了意圖，同時又足夠簡短，便於使用。
特別是，雖然 `path_accessible` 可能更明確，但我們認為從看到 `accessible(::std::foo::bar)` 的語境中，可以清楚地判斷出我們談論的是路徑，因為參數是路徑而非其他東西。

##### `reachable`

`reachable` 這個詞也是 `accessible` 的同義詞，且少一個字元。然而，它在程式碼中往往有不同的含義。例如：

+ `std::hint::unreachable_unchecked`
+ `std::unreachable`

總體而言，我們選擇使用 `accessible` 作為更直觀的選項。

##### `usable`

雖然 `can_use` 和 `usable` 也是強有力的候選者，但我們拒絕這些選項，因為它們可能讓使用者誤以為只有可以 `use $path;` 的東西才能放在裡面。然而，你可以使用 `#[cfg(accessible(::foo::MyTrait::my_method))`，而這*無法*以 `use ::foo::MyTrait::my_method;` 的方式使用。這同樣適用於其他關聯項目、固有方法以及 `struct` 欄位。

##### `has_path`

另一個強有力的候選者是 `has_path` 或 `have_path`。

然而，這個變體對於「擁有」某物的含義模糊不清。
換句話說，它沒有說明是指可存取且公開，還是可使用等。

如前所述，在名稱中包含 `path` 也有些多餘，因為很明顯 `::std::bar` 是一個路徑。

另一個小問題是，不清楚應該用 `have` 還是 `has`。
這個選擇取決於人們認為主詞是什麼。例如，如果認為模組是「它」，那麼可能應該用 `has`。

`has_path` 的一個優點是它在 `clang` 編譯器中有先例。
例如，使用者可以寫：`#if __has_feature(cxx_rvalue_references)`
或 `__has_feature(c_generic_selections)`。

另一個好處是 `has_` 給了我們引入一族 `has_path`、`has_feature` 和 `has_$thing` 的機會。

### `#[cfg(version(..))`

談到 `version(..)`，它是支援語言功能條件式編譯所必需的，而不僅僅是如前所示的函式庫功能。
另外，如我們所見，`version(..)` 並不涵蓋 `accessible(..)`，而是互補的機制。

`version(..)` 特有的一個問題是它可能過於 `rustc` 特有。
對於 `rustc` 以外的其他 Rust 實作，使用這種版本號碼可能很困難，因為函式庫將根據 `rustc` 的版本號碼進行編譯。然而，其他實作可以在版本號碼和所提供的功能上跟隨 `rustc`。考慮到 `rustc` 是參考實作，其他實作可能會落後，這可能並不過分。事實上，這就是 `GHC` 和替代 Haskell 編譯器的經驗。

#### 命名爭議 - 參數語法

關於如何指定 `version` 旗標，大致有兩個選項：

1. `version = "<semver>"`
2. `version(<semver>)`

第 2 種語法目前在 `#[cfg(..)]` 中是一個錯誤，如以下示例所示：

```rust
// error[E0565]: unsupported literal
#[cfg(abracadabra(1.27))] fn bar() {}
                  ^^^^
```

[attr_grammar]: https://github.com/rust-lang/rust/blob/097c40cf6e1defc2fc49d521374254ee27f5f1fb/src/libsyntax/parse/attr.rs#L141-L149

然而，屬性語法在[技術上][attr_grammar]是：

```rust
attribute  : "#" "!"? "[" path attr_inner? "]" ;
attr_inner : "[" token_stream "]"
           | "(" token_stream ")"
           | "{" token_stream "}"
           | "=" token_tree
           ;
```

特別注意，`#[my_attribute(<token_stream>)]` 在語法中是合法的，因此如果我們願意，可以支援 `#[cfg(version(1.27.0))]`。

[@eddyb]: https://github.com/eddyb

鑑於語法 2. 是可行的，我們決定使用它，因為如 [@eddyb] 所指出的，使用 `flag = ".."` 語法的 `cfg` 旗標全都是靜態的，而非動態的。換句話說，`cfg(x = "y")` 的語義是在預先確定的固定集合中進行成員測試。
此集合也可透過 `rustc --print=cfg` 獲得。

使用者可能從其他 `cfg(flag = "..")` 旗標的工作方式推斷出 `version = ".."` 是在檢查*精確*版本。但如前所述，這種解釋不符合本 RFC 的意圖。

然而，選擇語法 1. 的一個理由是 `version(..)` 看起來像一個列表。

#### 命名爭議 - 屬性名稱

自然地，旗標也有其他可能的名稱。例如：

+ `rustc_version`
+ `compiler_version`
+ `min_version`

我們選擇目前的命名，因為我們認為它足夠清晰，同時也簡潔明瞭。不過，`min_version` 是一個很好的替代方案，因為它傳達了旗標的 `>=` 性質。

至於 `<semver>` 語法，也可以調整為讓你寫 `version(>= 1.27)`。我們也可以支援精確版本檢查（`==`）以及檢查編譯器是否低於某個版本（`<=`）。Cargo 還有「波浪號需求」和「萬用字元需求」等特性可以添加。然而，作為第一次迭代，`version(1.27.0)` 簡單且涵蓋了大多數使用案例。

### [version_check] 作為替代方案

使用 `version_check` crate，我們可以透過 `build.rs` 檔案進行條件式編譯。例如，[dbg] crate 這樣做：

```rust
// src/lib.rs:
// -----------------------------------------------------------------------------

#![cfg_attr(use_nightly, feature(core_intrinsics, specialization))]

// 處理特化：
// 在 nightly 上：typeof(expr) 不需要是 Debug。
#[allow(dead_code)]
#[doc(hidden)]
pub struct WrapDebug<T>(pub T);
use std::fmt::{Debug, Formatter, Result};

#[cfg(use_nightly)]
impl<T> Debug for WrapDebug<T> {
    default fn fmt(&self, f: &mut Formatter) -> Result {
        use ::std::intrinsics::type_name;
        write!(f, "[<unknown> of type {} is !Debug]",
            unsafe { type_name::<T>() })
    }
}

...

// build.rs:
// -----------------------------------------------------------------------------

//!
//! 此建置腳本偵測我們是否在 nightly 上
//!

extern crate version_check;

fn main() {
    println!("cargo:rerun-if-changed=build.rs");
    if let Some(true) = version_check::is_nightly() {
        println!("cargo:rustc-cfg=use_nightly");
    }
}
```

[version_check] crate 也支援使用以下方式測試最低 `version(..)`：

```rust
extern crate version_check;

if let Some((true, _)) = version_check::is_min_version("1.13.0") {
    println!("cargo:rustc-cfg=MIN_COMPILER_1_13");
}
```

然而，相較之下這相當冗長，並且要求你為 `#[cfg(..)]` 旗標發明特定於 crate 的臨時名稱，例如 `MIN_COMPILER_1_13`，且每個 crate 的名稱都不會相同。
你還需要為每個想要支援的版本重複此過程。
這導致此機制的可擴展性不如 `version(1.27)`，我們認為後者更簡單直觀。

### 功能閘門的條件式編譯

`version(..)` 和 `accessible(..)` 的替代方案是允許使用者查詢某個功能閘門是否穩定。
然而，有人認為允許這樣做本質上是穩定化閘門的名稱，而這在歷史上是我們未曾做過的。

我們也認為 `accessible(..)` 更直觀，因為以你將如何使用功能（透過其路徑）來思考一個功能，比以有時有些隨意命名的功能閘門來思考更自然。

## 先前技術
[prior-art]: #prior-art

### Crates

[rustc_version]: https://crates.io/crates/rustc_version

如前所述，[version_check] crate 為本 RFC 中所需的條件式編譯提供了先例。還有 [rustc_version] crate。這兩個 crate 合計有 18 + 67 個直接逆向依賴。這表明該功能既被需要也被使用。

### Haskell

使用 Glasgow Haskell Compiler（GHC），可以透過其提供的預處理器進行條件式編譯：

```haskell
{-# LANGUAGE CPP #-}

module Main where

version :: String
#if __GLASGOW_HASKELL__ >= 706
version = "Version 7.0.6"
#else
version = "Below."
#endif

main :: IO ()
main = putStrLn version
```

### Clang

[clang_check]: https://clang.llvm.org/docs/LanguageExtensions.html#feature-checking-macros

`clang` 編譯器提供了一套[功能檢查巨集][clang_check]，
你可以用它來檢查某個功能、擴展或屬性是否受支援。例如：

```cpp
#if __has_feature(cxx_rvalue_references)

// 此程式碼只會使用 -std=c++11 和 -std=gnu++11 選項進行編譯，
// 因為右值參照只在 C++11 中標準化。

#endif
```

這類似於在 Rust 中檢查功能閘門的存在。

[clang_include]: https://clang.llvm.org/docs/LanguageExtensions.html#include-file-checking-macros

Clang 也支援檢查 [include][clang_include] 是否會成功。
例如，你可以寫：

```cpp
#if __has_include("myinclude.h") && __has_include(<stdint.h>)
#include "myinclude.h"
#endif
```

這在精神上類似於 `accessible($path)`。

## 未解決的問題
[unresolved]: #unresolved-questions

可選的 cargo 依賴項能力超出本 RFC 的範圍。

1. `accessible(..)` 在技術上是否可行？
   例如，如果 cfg 剝離在解析之前執行，可能會很困難。

   @eddyb 表示：

   > 好消息是，我們現在應該能夠在巨集展開期間解析這個問題。壞消息是，我不知道早期穩定性檢查會有多困難，但不，我們應該能夠在某個地方輕鬆地添加一個 `DefId -> Option<Stability>` 方法，並有足夠的資訊來對功能閘門進行檢查（假設本地 crate 中的 `#![feature(...)]` 集合在 `cfg` 剝離時已知）。

2. 我們是否應該允許在 `accessible(..)` 中參照型別定義的欄位？

3. 在[參考級說明]中，我們指出：
   > 當且僅當 Rust 編譯器認為自身版本大於或等於 `semver` 字串中的版本時，`#[cfg(version(<semver>)]` 旗標才被視為啟用。

   然而，目前並未明確指定「認為自身」的確切含義。更具體地說，如果查詢一個週期中的 nightly 編譯器使用 `rustc --version` 得到 `rustc 1.29.0-nightly (31f1bc7b4 2018-07-15)`，但 1.29.0 尚未在穩定頻道發布，那麼 `version(1.29.0)` 對這個 nightly 版本是否啟用？

   這個問題之所以重要，是因為在某個 1.29.0-nightly 編譯器上，某個功能可能尚未穩定。幾天後，在 1.29.0 進入 beta 或穩定版編譯器之前，一個功能確實得到了穩定化。

   要解決這個問題，大致有 3 種方法：

   1. 對問題給予肯定的回答。
      這意味著在使用 nightly 編譯器時，有時可能會發生一些破壞性變更。

   2. 透過更改編譯器中版本常數的提升時機來給予否定回答。也就是說，版本只在發布新的穩定版或 beta 版編譯器時提升，而 nightly 編譯器始終以最新的穩定版/beta 版為版本號。這也意味著對於某個功能 `foobar`，給定 `#[stable(feature = "foobar", since = "1.42.0")]`，該功能只有在實際進入穩定版/beta 版時才可用。

   3. 與第 2 種方法相同，但分開 `rustc --version` 報告的版本和 `version(..)` 使用的版本。例如，如果最後的穩定版編譯器是 `1.42.0`，那麼 `version(..)` 將使用它，而 `rustc --version` 將報告 `1.43.0-nightly`。這種方法在技術上可以透過維護一個追蹤最後穩定版/beta 版編譯器的版本常數 `x.y.z` 來實現，然後 `--version` 報告 `x.(y + 1).0-nightly`。

   支持第 2 或第 3 種方法的兩個論點是，它們更有原則性，因為在功能進入穩定版或 beta 版之前，我們並沒有真正穩定化它。

   我們認為這個未解決的問題是實作細節，可以在實作過程中解決。

## 可能的未來工作
[possible future work]: #possible-future-work

### `#[cfg(rust_feature(..))]`

[GAT]: https://github.com/rust-lang/rust/issues/44265

我們在未來可能希望做的一個可能擴展是允許使用者檢查某個 `rustc` 功能閘門是否啟用。
例如，我們可以寫 `#[cfg(rustc_feature(generic_associated_types))]` 來檢查編譯器是否支援 [GAT] 功能。

這種方法的主要好處是它比檢查特定版本更直接。另外請注意，`clang` 使用此方法，如[先前技術][prior-art]所述。

然而，也有一些缺點：

1. 功能閘門的名稱並不總是恰當，通常也不遵循一致的命名系統。作為 RFC 的頻繁作者，本 RFC 的作者深知它們在命名 RFC 方面沒有一個有原則的方法。編譯器中使用的功能名稱通常直接取自 RFC，因此我們要麼需要接受功能閘門的隨機命名，要麼需要強加某種系統。

2. 允許在穩定版上依賴功能閘門的名稱，將要求我們對功能閘門採取更有原則的態度。
   例如，`rustc` 或任何其他 Rust 編譯器，將無法在不更改名稱的情況下移除閘門或大幅更改其實作。更有原則的做法可能會給函式庫和編譯器團隊帶來不必要的負擔。

### `#[cfg(has_attr($attribute))]`

一個可能的擴展是引入 `has_attr(..)` 功能。
`has_attr` 將檢查指定的屬性是否可以在附加 `cfg`（或 `cfg_attr`）指令的項目上使用。例如：

```rust
#[cfg_attr(have_attr(must_use), must_use)]
fn double(x: i32) -> i32 {
    2 * x
}
```

這將允許程式碼在使用屬性之前偵測其可用性，同時在屬性不存在時不會失敗。

在 `cfg` 區塊中使用 `has_attr` 可能對於條件式編譯只有在給定屬性存在時才有意義的程式碼很有用（例如 `global_allocator`），而在 `cfg_attr` 區塊中使用 `has_attr` 可能對於在受支援時向項目加入屬性，同時仍支援不支援該屬性的編譯器很有用。

如前所述，目前功能閘門的名稱並不傾向於出現在以穩定版 Rust 為目標的程式碼中。允許程式碼透過名稱偵測指定功能閘門的可用性，將需要承諾這些功能的穩定名稱，並要求這些名稱指向一組固定的功能。這將需要額外的整理工作。
然而，由於屬性名稱已經需要標準化，`has_attr(..)` 不會遇到同樣的問題，因此它可能是更好的解決方案。

### `#[cfg(nightly)]`

在本 RFC 的前一個迭代版本中，包含了一個 `#[cfg(nightly)]` 旗標。
然而，此旗標此後已從 RFC 中移除。
如果我們願意，將來仍然可以加入此功能。
因此，我們概述了 `nightly` 原本的含義以及加入它的優缺點。

#### 技術規格

`cfg` 屬性新增了一個 `nightly` 旗標。

當且僅當 Rust 編譯器允許使用者指定 `#![feature(..)]` 時，`nightly` 旗標才被視為啟用。

#### 缺點：結合 `nightly` 和 `accessible(..)`

考慮一個流行的函式庫這樣寫：

```rust
#![cfg_attr(nightly, feature(some_feature))]
#[cfg(accessible(::std::foo:SomeFeature))]
use std::foo::SomeFeature;

#[cfg(not(accessible(::std::foo:SomeFeature)))]
struct SomeFeature { ... }
```

編寫此遷移構造時的一個潛在風險是，一旦 `SomeFeature` 最終穩定化，它可能以修改後的形式發布。這種修改可能包括更改 `SomeFeature` 的方法名稱、型別簽章，或 `SomeFeature` 存在的 trait 實作。

此問題只在你結合使用 `nightly` 和 `accessible(..)` 或 `nightly` 和 `version(..)` 時才會出現。然而，確實存在一個在一個穩定版 Rust 上可以運作的程式碼，在之後一個或多個版本上無法運作的風險。

一些緩解因素需要考慮：

+ 可以透過使用路徑來檢查 `SomeFeature` 的方法是否 `accessible`。這在一定程度上降低了風險。

+ 如果 crate 作者在持續整合（CI）建置中包含在 nightly 工具鏈上測試 crate，可以在任何 crate 損壞之前發現問題，並可以發布 crate 的修補版本，要麼移除 nightly 功能，要麼調整其使用方式。剩餘的問題是，依賴 crate 可能有 `Cargo.lock` 檔案，其中固定了 crate 的修補版本。

+ 使用者應注意，只有在相當確信不會對函式庫做出重大更改時，才使用此機制。風險仍然存在，但它是選擇性加入的。

然而，最終，與 `feature = "unstable"` 相比，後者的逆向依賴者可以選擇退出，`nightly` 無法被選擇退出（除非我們在 Cargo 中加入執行此覆蓋的機制，但這會違反模組化原則）。
這是目前我們在提案中未包含 `nightly` 的根本原因。

#### 優點

[dbg]: https://crates.io/crates/dbg

包含 `#[cfg(nightly)]` 的一個理由是，與在 `Cargo.toml` 中提供 `unstable` 功能相比，它本身就很有用，可以基於 nightly/非 nightly 進行條件式編譯。[dbg] crate 的例子提供了這種自動化，它目前使用 [version_check] 來實現。

#### 替代方案 `#![if_possible_feature(<feature>)]`

作為 `#[cfg_attr(nightly, feature(<feature>))]` 的替代方案，
我們可以允許使用者寫 `#![if_possible_feature(<feature>)]`。
這樣做的優點是在意圖方面非常直接。
然而，使用 `nightly` 來表達這一點在 [version_check] 中已有先例。此外，`nightly` 也可以使用 `any`、`not` 和 `all` 與其他旗標組合。

此替代方案也面臨前文所述的問題。

#### 屬性的命名

如果此旗標再次被提議，可能會以不同的名稱提議，而非 `nightly`。相對而言，更符合意圖的名稱可能是 `unstable_features`。
