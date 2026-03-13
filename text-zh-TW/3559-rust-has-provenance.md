> 本文為 [RFC 3559](https://rust-lang.github.io/rfcs/3559-rust-has-provenance.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: rust_has_provenance
- Start Date: 2023-11-22
- RFC PR: [rust-lang/rfcs#3559](https://github.com/rust-lang/rfcs/pull/3559)
- Rust Issue: [rust-lang/rust#121243](https://github.com/rust-lang/rust/issues/121243)

## 摘要
[summary]: #summary

Rust 中的指標（包括參考型別的值）具有**兩個**組成部分。
* 指標的「位址」表示指標目前指向記憶體中的哪個位置。
* 指標的「來源（provenance）」表示該指標被允許在何處及何時存取記憶體。

（這裡不考慮寬指標可能攜帶的任何「中繼資料」，僅討論細指標 / 寬指標的資料部分。）

使用給定指標進行記憶體存取是否構成未定義行為（UB），取決於位址和 provenance 兩者：
同一個位址使用某個 provenance 存取可能是合法的，但使用另一個 provenance 存取則可能是 UB。

相比之下，整數**不**具有 provenance 組成部分。

其餘大部分細節，例如具體的 provenance 模型，都是刻意保留未指定的。

本 RFC 非常刻意地力求盡可能**精簡**，僅為了讓整個 Rust 專案對語言的長期未來發展取得共識。

## 動機
[motivation]: #motivation

「共享參考（以及從中衍生的指標）是唯讀的」是 Rust 中一個成熟的原則。
Provenance 的存在直接源自這個原則，如以下範例所示：

```rust
fn main() { unsafe {
    let mut x = 5;
    // Setup a mutable raw pointer and a shared reference to `x`,
    // and derive a raw pointer from that shared reference.
    let ptr = &mut x as *mut i32;
    let shrref = &*ptr;
    let shrptr = shrref as *const i32 as *mut i32;
    // `ptr` and `shrptr` point to the same address.
    assert_eq!(ptr, shrptr);
    // And yet, while writing to `ptr` here is perfectly fine,
    // the next line is UB!
    shrptr.write(0); // alternative: `ptr.write(0);`
} }
```

如果你同意這個程式具有 UB 而所指出的替代方案是被允許的，那麼作為邏輯推論，你必須同意 Rust 的指標具有 provenance。
畢竟，`ptr` 和 `shrptr` 在編譯後程式中的表示是相同的。
它們之間存在差異的唯一方式，就是指標攜帶了位址之外的「額外資訊」，來指示它們可以或不可以如何被使用。
這個「額外資訊」就是我們所稱的 *provenance*。

### 最佳化

Provenance 之所以有用，是因為它能實現強大的最佳化。

編譯器執行的許多（大多數？）最佳化都需要某種形式的*別名分析（alias analysis）*。這是一種報告兩個記憶體操作是否可能互為別名的分析。別名分析從 provenance 的概念中獲益匪淺，因為這通常意味著有更多的 UB 和更多的資訊可以用來證明最佳化的合理性。例如，考慮以下程式：

```rust
fn main() { unsafe {
    use core::ptr::{self, addr_of_mut};

    let mut p1 = 42u8;
    let mut p2 = 42u8;
    let p1_ptr = addr_of_mut!(p1).wrapping_add(1);
    let p2_ptr = addr_of_mut!(p2);
    if ptr::eq(p1_ptr, p2_ptr) {
        *p1_ptr = 10; // <-- assignment 1
        //*p2_ptr = 10; // <-- (alternative) assignment 2
        // This can be optimized only with provenance:
        println!("{}", p2);
    }
}}
```

所指出的[替代方案](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=a4dcbe22b8fe94d113ff6a27c3d43fc0)，即啟用第二個賦值並停用第一個賦值，「顯然」是定義完善的，因為它只是建立一個指向 `p2` 的指標然後寫入。
該程式因此要麼不印出任何東西，要麼印出 10，但絕不會有 UB。
由於 `p1_ptr` 和 `p2_ptr` 相等，假設「指標只是整數」（即假設*沒有*指標 provenance，或者至少它與程式行為無關），我們可以將其中一個替換為另一個，因此上述程式也必須是被允許的且具有相同的行為：不印出任何東西或印出 10，但絕不會有 UB。

然而，從別名分析的角度來看，我們希望這個程式具有 UB：查看 `p2` 和所有指向它的指標（只有 `p2_ptr`），我們可以看到它們都沒有被寫入，所以 `p2` 將始終包含其初始值 42。
因此，別名分析想要得出結論：如果這個程式印出任何東西，它必須印出 42，並將 `println!("{}", p2)` 替換為 `println!("{}", 42)`。
在這個轉換之後，程式現在可能不印出任何東西或印出 42，即使原始程式永遠不會印出 42。
Rust 編譯器不會對上述確切的程式執行此轉換（反而是最佳化掉整個 `if`），但[這個變體](https://godbolt.org/z/ce4bjqjbM)確實會印出 42。

以這種方式改變程式行為違反了「as-if」規則，該規則規範了編譯器可以做什麼。
使該轉換合法的唯一方式是說上述程式具有 UB。
使上述程式具有 UB，同時保持替代程式（寫入 `p2_ptr`）被允許的唯一方式，是說 `p1_ptr` 和 `p2_ptr` 在某種程度上是不同的，而透過其中一個指標寫入*不等同於*透過另一個指標寫入。
鑒於兩個指標指向的位址相同，這意味著它們之間必須有位址之外的「額外資訊」是不同的：`p1_ptr` 必須記住它「屬於」`p1` 而非 `p2`，因此使用它來寫入 `p2` 是 UB。
換句話說，指標攜帶著它們的 provenance，而指標的 provenance 會影響程式是否具有 UB。
上述程式具有 UB，但[替代程式](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=a4dcbe22b8fe94d113ff6a27c3d43fc0)沒有。[^miri]

[^miri]: 如果你嘗試在 Miri 中執行上述程式，你可能會驚訝地發現 Miri 並未報告 UB。這是因為只有在 `ptr::eq(p1_ptr, p2_ptr)` 為 true 時才能偵測到 UB，而使用 Miri 的隨機化配置器，這種情況不太可能發生。[這裡有另一個版本](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=88aaf7200e962050c140709fac24042c)嘗試了 `p1` 和 `p2` 之間的多個可能偏移量，並在當前版本的 Miri 下可靠地觸發 UB。

此最佳化由 [GCC](https://godbolt.org/z/G3jYEnWx6)、[clang](https://godbolt.org/z/cr7h6hhqf)、[ICC](https://godbolt.org/z/14b1d16Gc) 和 [MSVC](https://godbolt.org/z/MMxqToYjn) 全部執行：
在所有情況下，程式印出 `42`，表示印出的是 `p2` 的初始值，而非在 `print` 呼叫正上方寫入的值——儘管該寫入確實儲存到了 `print` 正在印出的同一位址。
這也不是新現象；至少可以追溯到 [GCC 4.6.4](https://godbolt.org/z/Yx6f389Gf)（2013 年發布）和 [clang 3.4.1](https://godbolt.org/z/nnhn6fdnj)（2014 年發布）。
這證明了它們兩者都實作了一個具有指標 provenance 的語言。[^cstandard]

[^cstandard]: 編譯器所做的事情是由 C 標準所證明合理的：`p1_ptr` 是一個「超出結尾一個位置」的指標，而那些指標不可以被寫入。然而，這只是證明了 C 標準在未明確承認的情況下內建了 provenance 的概念；沒有 provenance，標準就無法區分「超出結尾一個位置」的指標 `p1_ptr` 和完全有效的 `p2_ptr`。畢竟，替代程式中賦值寫入的是 `p2_ptr` 而非 `p1_ptr`，那是明確定義完善的——而兩個指標指向的是同一個位址。

[這篇部落格文章](https://www.ralfj.de/blog/2020/12/14/provenance.html)使用了上述範例的一個變體來展示當 provenance 與編譯器最佳化之間的互動被忽視時會出現什麼問題。

##### 參考型別的最佳化

同樣地，長期以來人們一直期望能健全地最佳化如下程式碼：

```rust
fn foo(x: &mut i32) -> i32 {
    *x = 10;
    bar();
    *x
}
```

很難看出如何在沒有 provenance 的情況下使這種最佳化健全。Ralf J. 過去曾[嘗試](https://www.ralfj.de/blog/2017/07/17/types-as-contracts.html)過這樣的模型，但在多方面都不成功：它允許的最佳化相當薄弱（將 `bar` 替換為同一函式內的未知程式碼區塊就已經會抑制最佳化），同時該模型與常見的 unsafe 程式碼模式不相容（以至於即使是標準函式庫也需要一個長長的允許清單才能讓 Miri 測試套件通過）。

相比之下，Ralf 的後續模型 [Stacked Borrows](https://github.com/rust-lang/unsafe-code-guidelines/blob/a4a6e5f28b6542da759db247db7db8b34d5f0ead/wip/stacked-borrows.md) 和更近期的 [Tree Borrows](https://perso.crans.org/vanille/treebor/) 確實能為參考實現強大的最佳化，同時與大多數現有的 unsafe 程式碼相容。
這兩個模型都大量依賴 provenance。

### LLVM

LLVM IR（儘管缺乏對 provenance 的清晰規範）承認了一種配置層級的 provenance 概念。這從兩方面可以看出：
- `getelementptr`（不帶 `inbounds`）產生的指標仍然「綁定於」其原始配置。即使其位址現在落在另一個配置的範圍內，透過此指標存取原始配置以外的區域仍然是 UB。這只能透過指標以獨立於其實際位址的方式「記住」它所屬的配置來解釋——這是 provenance 的經典範例。
- `noalias` 的規範明確提到了「從另一個指標衍生出的指標」。它沒有指定「衍生自」是如何定義的，但最合理的解釋是透過某種形式的 provenance，來「記住」一個指標是從哪個 `noalias` 指標衍生而來的。

如果 Rust 不承認 provenance，將 Rust 編譯到 LLVM IR 很可能是不可能的。我們可能必須在每次配置和每次記憶體存取後插入一個 `black_box`，而且還不確定這樣是否足夠。據我所知，沒有選項可以關閉這一點，而且這些假設足夠廣泛，我們不太可能說服上游新增一個。

### 整數不具有 provenance

雖然指標基於上述原因具有 provenance，但整數不具有。
這意味著整數型別的值完全由在編譯後程式執行期間可以觀察到的位元所決定。[^determined]
（這與其他型別形成對比，在那些型別中，看到位元不足以重建抽象值，因為無法推斷一個位元組是否已初始化或指標攜帶了哪個 provenance。）
這對於獲得整數上所有常見的算術運算至關重要：帶有 provenance 的整數難以支援像 `x * 0 --> 0` 這樣的轉換（這種轉換忘記了最終值曾在語法上依賴於 `x` 的事實），而且它們從根本上無法進行以下最佳化：
```rust
if x == y {
  // in this block, replace `x` by `y` or vice versa
}
```

[^determined]: 在本 RFC 的內容之外，這假設整數不能是未初始化的，目前的程式碼產生依賴於 `noundef` 屬性來保證這一點。

然而，作為一種低階系統語言，Rust 仍然需要某種方式來儲存和複製「具有任意內容的記憶體」，包括可能帶有 provenance 的指標。
普遍的看法認為 `u8` 陣列適合此用途，但這是不正確的，因為如上所述的 provenance。
事實上，「任意內容」可能是「未初始化記憶體」，而 `u8` 必須是已初始化的，所以即使不考慮 provenance，這已經不成立了。
然而，`MaybeUninit<u8>` *確實*適合此用途。
它已經必須能夠儲存和複製未初始化記憶體；讓它也能儲存和複製帶有 provenance 的指標不會有任何壞處。

### 描述性 vs 規範性 provenance

請注意，「provenance」是一個有些不幸的術語。
具體來說，有兩種完全不同形式的 provenance，我們可以稱之為「規範性（prescriptive）」和「描述性（descriptive）」。

「描述性」provenance 純粹是一種進行程式分析的手段。
例如，考慮以下程式碼片段：
```rust
let x = if b { y/2 } else { z+42 };
```
程式分析可能想要追蹤哪些變數可以影響 `x` 的值，而這通常被稱為「provenance」。
在我們的範例中，`x` 的 provenance 是 `{y, z}`，表示這兩個變數可以影響 `x` 的值。
然而，這種 provenance 純粹是*描述性*的，它只是陳述關於程式執行的事實。
這只是一種談論資料相依性（以及可能的控制相依性）的方式。
語言標準永遠不會提到這種形式的 provenance；編譯器會透過將其 provenance 分析與標準中指定的語意相關聯來證明其正確性。
在分析過程中「忘記」描述性 provenance 是安全的（而且它一開始就不存在於分析之外）；這只是意味著編譯器無法對受影響的值進行基於 provenance 的最佳化。
程式設計師在判斷其程式碼的正確性時永遠不需要考慮描述性 provenance。
描述性 provenance 永遠不會使程式產生 UB！

這與*規範性* provenance 形成強烈對比，本 RFC 所討論的正是這種 provenance。
規範性 provenance 是語言規範的一部分，它*可以*使程式產生 UB。
這意味著它存在於程式分析之外，甚至在程式執行期間，因為它決定了該次執行是否具有 UB。[^exists]
當一個語言有類似「使用帶有錯誤 provenance 的指標存取記憶體中的某個位址是 UB」這樣的要求時，在程式執行期間丟棄 provenance 是*不*安全的——provenance 現在變成了存取某個記憶體區域的權限，而丟棄該權限意味著失去存取權！[^erase]
這種 provenance 非常類似於像 [CHERI](https://www.cl.cam.ac.uk/research/security/ctsrd/cheri/) 這樣的能力機器在其寬指標中追蹤的記憶體能力。
然而，規範性指標 provenance 不必有任何真實的硬體對應物；類似於[已初始化和未初始化記憶體](https://www.ralfj.de/blog/2019/07/14/uninit.html)的區別，它也可以作為抽象機器的「純粹抽象」部分存在——對程式正確性和編譯器最佳化非常相關，但在編譯後的程式中不可觀察。
Sanitizer 和未定義行為偵測器如 [Miri](https://github.com/rust-lang/miri/) 將那些抽象狀態具體化，以便能夠偵測由抽象機器規則所管轄的 UB。

[^exists]: 這與已初始化和未初始化記憶體的區別在程式執行期間「存在」的意義相同，即使在大多數硬體上它是不可觀察的。
[^erase]: 當然，在編譯期間消除 provenance 仍然是可能的，*如果*我們編譯的目標實際上不會執行抽象機器所做的存取檢查。不安全的是有一個語言操作會剝除 provenance，並將其插入程式的任意位置。

本 RFC 的重點在於 Rust 具有*規範性* provenance。
作者不知道有哪些描述性 provenance 的案例實際使用了「provenance」這個術語；通常人們只是談論資料/控制相依性。
所以雖然「provenance」這個術語最初可能引起錯誤的期望，但也沒有迫切需要選擇一個不同的術語。
最終，幾乎任何名稱都會引起錯誤的期望，因為很少有人真正預期規範性 provenance 的存在。
（這包括本 RFC 的作者，他在 2017 年左右堅決反對規範性 provenance，但此後得出了沒有可靠替代方案的結論。）

*歷史註記：*作者假設 C 中的 provenance 最初是打算作為純描述性的。
然而，當編譯器開始進行利用依賴於指標 provenance 的未定義行為的最佳化時，事實上的 C 的 provenance 就變成了規範性的。
圍繞 provenance 的許多困惑源於許多人仍然認為它純粹是描述性的。
因此他們會同時接受「我們進行基於 provenance 的別名分析」和「指標只是整數」這兩個陳述為真，而沒有意識到這些陳述是相互矛盾的。
標準（尚未）更新以澄清這一點，但在 2022 年委員會已接受一份技術規範，明確聲明 C 具有規範性 provenance。

## 指引級說明
[guide-level-explanation]: #guide-level-explanation

這件事並不像看起來那麼嚴重，因為 provenance 在安全的 Rust 程式碼中永遠不需要被考慮。

如果本 RFC 被接受，計劃是穩定某種形式的[嚴格 provenance API](https://doc.rust-lang.org/nightly/std/ptr/index.html#strict-provenance)。
這將允許 unsafe 程式碼作者以非常明確的方式處理 provenance。

現有的使用指標轉整數和整數轉指標轉型的「逃生口」仍將被支援。
然而，目前尚不清楚如何以既滿足其預期用途所提出的要求、又允許對不相關程式構造進行所需最佳化的方式來指定這些操作。
本 RFC 和嚴格 provenance 不會改變整數轉指標轉型的現狀：在本 RFC 之前和之後，這些轉型都缺乏適當的規範。
嚴格 provenance 的好處在於，它能讓*一些*程式碼（例如指標位元打包）使用清楚指定、廣為理解的操作來撰寫，而不需要依賴整數轉指標轉型。

unsafe 程式碼需要注意的另一個重大變化源於整數*不*具有 provenance 這一事實。
這意味著指標通常攜帶的資訊量超過整數型別所能捕獲的。
例如，將原始指標轉型為 `u8` 陣列再轉型回來，*並不會*恢復原始指標！
（本 RFC 未指定該往返操作具體會做什麼。Unsafe 程式碼作者應保守地假設它是 UB。）
想要儲存任意型別資料的程式碼需要改用 `MaybeUninit<u8>` 陣列。
`MaybeUninit<u8>` 型別保證會保留其所有表示位元組的 provenance（以及（未）初始化狀態）。
（`u8` 在這裡不是特例，這適用於所有整數型別，更廣泛地說，適用於所有沒有填充位元組的型別。當 `T` 本身有填充位元組時，`MaybeUninit<T>` 就會[變得複雜](https://github.com/rust-lang/rust/issues/99604)。）

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

在 Rust Reference 中，「指標型別」一節將被擴充以說明指標具有 provenance，即兩個指標即使指向同一個位址，也可以在程式語意方面是「不同的」。
其他可以攜帶指標值的型別也是如此：參考和函式指標。

在「被視為未定義行為的行為」頁面上，「懸置指標」的定義將被調整為：

> 如果一個參考/指標為 null，或者並非其所指向的所有位元組都可以用其 provenance 存取，則該參考/指標是「懸置的」。特別是，它所指向的所有位元組都必須是同一個存活配置的一部分。

嚴格 provenance API 將被穩定，以提供 unsafe 程式碼更明確地維護指標 provenance 的能力；該 API 的細節將由 T-libs-api 與 T-opsem 合作確定。

此外，「整數型別」一節將被擴充以說明整數*不*具有 provenance，因此透過 `transmute` 或型別雙關從指標轉型到整數是一種*有損*操作，甚至可能是 UB。
（該操作的確切語意涉及一些微妙的權衡，不由本 RFC 決定。）

最後，`MaybeUninit<T>` 將被記錄為保留 provenance（[至少在 `T` 的非填充位元組中](https://github.com/rust-lang/rust/issues/99604)）。
（最終我們可能會想為所有 `union` 保證這一點，但目前只為 `MaybeUninit` 保證似乎就足夠了。）

## 缺點
[drawbacks]: #drawbacks

Provenance 最大的缺點是複雜性。Provenance 的存在意味著 unsafe 程式碼的作者不僅必須始終關心他們持有的指標是否指向正確的位置，還要關心它是否具有正確的 provenance（實務上，這意味著「是否以正確的方式取得」）。沒有 provenance 則確保這永遠不會是問題——所有指向正確位址的指標都同樣有效可用。

另一個主要缺點是 LLVM（我們的主要程式碼產生後端）缺乏對 provenance 的適當處理。
LLVM 受到各種長期存在的 provenance 相關 bug 的影響（[[1]](https://github.com/llvm/llvm-project/issues/34577)、[[2]](https://github.com/llvm/llvm-project/issues/33896)），目前沒有具體計劃來解決它們。
RFC 作者的意見是，LLVM 需要停止在 GVN 中使用指標比較，並且需要停止折疊 ptr2int2ptr 轉型往返。
這些最佳化無法用任何形式的 provenance 來證明其合理性，而 LLVM 的別名分析則無法在沒有某種形式的 provenance 的情況下被證明合理。
此外，LLVM 需要決定 `iN` 型別是否攜帶 provenance。
[這個提案](https://discourse.llvm.org/t/a-memory-model-for-llvm-ir-supporting-limited-type-punning/61948)描述了帶有 provenance 的 `iN` 型別如何運作。
如果 `iN` 不攜帶 provenance，那麼就需要一個*確實*攜帶 provenance 的 ["byte" 型別](https://lists.llvm.org/pipermail/llvm-dev/2021-June/151521.html)，因為沒有這樣的型別，就不可能以保留 provenance 的方式載入和儲存單個位元組（或更一般地說，任何非 ptr 大小的記憶體區塊）。
LLVM 一直陷在這種困境中（各種提案但對如何推進沒有共識），且最近沒有可見的進展。
如果 LLVM 最終接受這些提案中的任何一個，它將完全與本 RFC 相容。
如果 LLVM 做出某個不同的選擇，那可能與 Rust 的選擇不相容。
然而，不可能以與「LLVM 最終會做什麼」相容的方式來指定 Rust。
在 LLVM 專案方面，這些問題已經多年沒有進展（據作者所知），除了上述概述的提案外也沒有具體提案，所以只有兩個選項：(a) 等到 LLVM 做出決定，然後在 Rust 中做出相容的決定，或 (b) 做對 Rust 有意義的事，如果最終 LLVM 方面有所進展，與他們合作以確保 Rust 的需求得到滿足。
(a) 意味著無限期地阻礙 Rust 語意中緊迫問題的進展，因此本 RFC 採取的立場是我們應該選擇 (b)。
（據作者所知，GCC 的處境也好不到哪裡去，它也受到[類似 bug](https://gcc.gnu.org/bugzilla/show_bug.cgi?id=82282) 的影響，所以我們也無法使用他們的語意作為指導。）

## 理由和替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

幾乎所有合理可用的編譯器後端在最佳化程式碼時都使用*某種形式*的 provenance 邏輯。
（我們所知的唯一例外是 cranelift，但它目前不適合作為 release 建置的後端——而且除非它開始利用 provenance，否則不太可能適合 release 建置。）
基本上沒有已知的替代方案可以不以某種形式擁有 provenance。

一個經常被建議的替代方案是依賴配置器非確定性：
不相關的程式碼無法「猜測」未被「暴露」的記憶體配置的位址，因此我們仍然可以最佳化對該配置的存取。
這實際上對某些情況有效，甚至可以[與有限位址空間結合使用](https://research.ralfj.de/twinsem/twinsem.pdf)，儘管到那時語意已經開始看起來相當不尋常。
然而，「動機」一節中的所有範例都被特意選擇為*不能*被配置器非確定性所解決。
如果我們想要進行這些最佳化（而且我們今天已經在進行其中一些了），我們就需要 provenance。

對於指標到整數的轉型會發生什麼，存在一些替代設計的可能性：(1) 它們可以表現得像指標到整數的轉型，或 (2) 它們可以直接是 UB，或 (3) 它們可以從指標中剝除 provenance 以產生一個有效的整數，但 provenance 已被不可逆地丟失。
對於 (1)，使其像指標到整數的轉型是有問題的，因為[考慮 provenance 時，指標到整數的轉型是具有副作用的操作](https://www.ralfj.de/blog/2022/04/11/provenance-exposed.html)，因此即使其結果未被使用也不能被移除。
使所有轉型點（包括每次從記憶體載入）都可能以這種方式具有副作用，對最佳化來說將是災難性的（它將禁止消除無用載入），所以選項 (1) 似乎不可行。
然而，從 unsafe 程式碼正確性的角度來看，本 RFC 與最終選擇選項 (1) 是向前相容的，如果事實證明它畢竟是可行的。
對於 (2)，該選項的好處是它允許更少的程式碼，從而降低 Rust 語意與 LLVM 最終使用的語意不相容的風險。
然而，在 MIR 語意中使轉型成為 UB 實際上從最佳化角度來看是不利的：它意味著*添加* provenance 到一個位元組可能引入 UB，這會對某些最佳化造成問題，因為這些最佳化會以最終程式中的指標比原始程式「擁有更多 provenance」的方式轉換程式。
為了避免這些問題，最佳化 IR 應該宣告指標到整數的轉型是無 UB 的，如選項 (3)。
話雖如此，(2) 對於表面 Rust 來說仍然是一個有效的選項，因此本 RFC 故意不決定這個問題。

## 先前技術
[prior-art]: #prior-art

* "[N3057: A Provenance-aware Memory Object Model for C](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3057.pdf)"
  描述了 C 標準如何嘗試將 provenance 概念納入 C。
  這份[技術規範](https://www.iso.org/standard/81899.html)已被 C 標準委員會一致接受，但（尚未）成為正式 ISO 標準的一部分。

<details><summary>C 委員會會議記錄</summary>

[2022-01-31 最終會議記錄](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n2991.pdf)：

Straw poll: Does WG14 wish to see TS6010 working draft (N2676 or something similar) in some future version of the standard?<br>
21/0/1. Clear consensus.<br>
Straw poll: Does WG14 wish to see TS6010 working draft (N2676 or something similar) in C23?<br>
10/8/5. Clear indication people think this is important.<br>
Straw poll: (Opinion) Is WG 14 willing to move TS 6010 to DTS ballot as it stands now?<br>
19/1/3. The committee is OK to move forward.<br>
（數字為 贊成/反對/棄權）

[2022-05-16 - 2022-05-20 最終會議記錄](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3036.pdf)：

Straw poll: (decision) Does WG14 want to move to a DTS ballot for TS 6010?<br>
Result: 18-0-0 (consensus)<br>
Uecker: would like to mention that other languages, especially Rust, are adopting this, so now is a useful time to progress.<br>

[2023-01-23 - 2023-01-28 最終會議記錄](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3153.pdf)：

Keaton: any objections to a CD ballot for TS 6010?<br>
(none, unanimous consent)<br>
DECISION: Gustedt's document will go to SC22 and start the two-month ballot process this week.<br>
One month available if needed for ballot resolution.<br>
Sewell: can we start with ISO working in parallel?<br>
Keaton: yes, ISO has volunteered to start its review early.<br>
ACTION: Keaton to submit TS 6010 to ISO early.<br>
ACTION: Gustedt to make up an N-document for TS 6010.<br>

（該文件成為了 [N3057](https://www.open-std.org/jtc1/sc22/wg14/www/docs/n3057.pdf)。）

</details>

### Rust 中的先前討論

* Provenance 的問題已經討論了很多年。例如參見 [UCG 中的 provenance 標籤](https://github.com/rust-lang/unsafe-code-guidelines/issues?q=is%3Aissue+label%3AA-provenance)，以及[嚴格 provenance 討論](https://github.com/rust-lang/rust/issues/95228)。
* 2022 年 10 月 5 日有一場 [lang team 設計會議](https://github.com/rust-lang/lang-team/blob/c8f61dd9d933091b0487153d9db49034f8fa1002/design-meeting-minutes/2022-10-05-provenance.md)討論了此主題。那些會議記錄中最相關的部分被用作本 RFC 的起點。
* 本 RFC 曾在 [Zulip 上討論](https://rust-lang.zulipchat.com/#narrow/stream/136281-t-opsem/topic/Pre-RFC.3A.20Rust.20Has.20Provenance)。

## 未解決問題
[unresolved-questions]: #unresolved-questions

關於確切 provenance 模型的所有細節在很大程度上仍然未確定。
這是刻意為之的；RFC 的討論不應試圖深入探討這些細節。

讓程式設計師正確處理 provenance 的適當標準函式庫 API 函式（嚴格 provenance API）尚未定案；其確切形式可以交由 T-libs-api 與 T-opsem 合作確定。

可能有一個比「provenance」更好的名稱。
但是（出於[上文](#描述性-vs-規範性-provenance)所討論的原因），這個術語也不算太差。
最終，最大的障礙是概念本身，而非其名稱。

## 未來可能性
[future-possibilities]: #future-possibilities

未來的 RFC 將更具體地定義 provenance 在 Rust 中如何運作。
兩個具體的 provenance 模型提案是 [Stacked Borrows](https://github.com/rust-lang/unsafe-code-guidelines/blob/master/wip/stacked-borrows.md) 和更近期的 [Tree Borrows](https://perso.crans.org/vanille/treebor/)。
