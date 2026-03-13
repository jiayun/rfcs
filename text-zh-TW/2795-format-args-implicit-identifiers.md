> 本文為 [RFC 2795](https://rust-lang.github.io/rfcs/2795-format-args-implicit-identifiers.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `format_args_implicits`
- Start Date: 2019-10-27
- RFC PR: [rust-lang/rfcs#2795](https://github.com/rust-lang/rfcs/pull/2795)
- Rust Issue: [rust-lang/rust#67984](https://github.com/rust-lang/rust/issues/67984)


## 摘要
[summary]: #summary

為 `std::format_args!` 新增隱式具名引數，從格式字串字面值中推斷。

這將使基於 `format_args!` 的下游巨集也能接受隱式具名引數，例如：

    let (person, species, name) = ("Charlie Brown", "dog", "Snoopy");

    // 隱式具名引數 `person`
    print!("Hello {person}");

    // 隱式具名引數 `species` 和 `name`
    format!("The {species}'s name is {name}.");

隱式具名引數的捕獲只會在巨集呼叫中未提供對應的具名引數時發生。因此在以下範例中，不會對 `species` 進行隱式查找：

    // 顯式具名引數 `species`
    // 隱式具名引數 `name`
    format!("The {species}'s name is {name}.", species="cat");

（基於 `format_args!` 的下游巨集包括但不限於 `format!`、`print!`、`write!`、`panic!`，以及 `log` crate 中的巨集。）


## 動機
[motivation]: #motivation

文字格式化巨集是 Rust 標準函式庫的核心組成部分。它們通常是語言新手最先接觸到的功能之一。對這些巨集進行小幅改善以提升人體工學，將惠及所有人——無論是撰寫第一行 Rust 程式碼的新手，還是在程式中散布日誌呼叫的資深開發者。

本提案引入隱式具名引數，旨在透過減少這些巨集典型呼叫時所需的打字量來改善人體工學，同時（主觀上）提高可讀性。


## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

若本提案被採納，以下（目前無效的）巨集呼叫：

    format_args!("hello {person}")

將成為有效的巨集呼叫，等同於以下已有效語法的簡寫：

    format_args!("hello {person}", person=person)

此識別符 `person` 即被稱為巨集的**隱式具名引數**。`format_args!` 可以此方式接受任意數量的隱式具名引數。每個隱式具名引數必須是一個在巨集呼叫作用域中存在的識別符。

若 `person` 在作用域中不存在，編譯器將發出常見的錯誤 E0425：

    error[E0425]: cannot find value `person` in this scope
     --> .\foo.rs:X:Y
      |
    X |     println!("hello {person}");
      |                     ^^^^^^^^ not found in this scope

由於此變更，基於 `format_args!` 的下游巨集也能以相同方式接受隱式具名引數。這將為生態系中許多巨集帶來人體工學上的好處，包括：

 - `format!`
 - `print!` 和 `println!`
 - `eprint!` 和 `eprintln!`
 - `write!` 和 `writeln!`
 - `panic!`、`unreachable!` 和 `unimplemented!`
 - `assert!` 及類似巨集
 - `log` crate 中的巨集
 - `failure` crate 中的巨集

（這並非本變更所影響的巨集的完整清單。在本 RFC 討論過程中，若有人指出其他常用巨集，可能會加入此清單。）

### 優先順序

隱式引數的優先順序低於 `format_args!` 已接受的現有具名引數。例如，在以下範例中，`person` 具名引數是顯式的，因此同一作用域中的 `person` 變數不會被捕獲：

    let person = "Charlie";

    // Person 是顯式具名引數，因此
    // 展開為 "hello Snoopy"。
    println!("hello {person}", person="Snoopy");

確實，在上面的範例中 `person` 變數是未使用的，因此在這種情況下將適用未使用變數的警告，如下所示：

    warning: unused variable: `person`
     --> src/foo.rs:X:Y
      |
    X |     let person = "Charlie";
      |         ^^^^^^ help: consider prefixing with an underscore: `_person`
      |
      = note: `#[warn(unused_variables)]` on by default

因為隱式具名引數的優先順序低於顯式具名引數，預期實作本 RFC 不會對現有程式碼造成任何破壞性變更。

### 產生的格式字串

`format_args!` 可以接受運算式而非字串字面值作為其第一個引數。`format_args!` 會嘗試將任何這樣的運算式展開為字串字面值。若成功，`format_args!` 的展開將如同使用者直接傳入該字串字面值一般繼續進行。

若格式字串是從展開中產生的，則不會執行隱式具名引數的捕獲。關於此決定的動機，請參閱[巨集衛生性](#巨集衛生性)的討論。


## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

實作路徑直接由上述指南層級說明所驅動：

1. `format_args!` 巨集可以繼續以現有方式解析傳入的格式字串和引數，將引數分類為位置引數或具名引數。

2. 在 `format_args!` 的當前實作中，解析完成後，格式字串中參考的所有引數都會與實際提供的引數進行驗證。若格式字串中參考了一個具名引數，但巨集未提供對應的具名引數，則會發出錯誤：

        error: there is no argument named `person`
        --> src/foo.rs:X:Y
         |
       X |     println!("hello {person}");
         |                     ^^^^^^^^

   若本 RFC 被實作，這將不再導致錯誤，而是將此具名引數視為**隱式具名引數**，`format_args!` 巨集展開的最終結果將等同於提供了一個名稱與識別符相同的具名引數。

   因為 `person` 只有在找不到現有具名引數時才會被視為隱式具名引數，這確保了隱式具名引數的優先順序低於顯式具名引數。

### 巨集衛生性
[macro-hygiene]: #macro-hygiene


以此方式展開巨集需要產生一個對應於隱式具名引數的識別符。此產生的識別符的衛生性將繼承自格式字串，位置資訊縮減至格式字串中包含隱式具名引數的區段。

一個值得考慮的有趣情況是，基於 `format_args!` 的巨集可以在格式字串位置接受任何運算式。巨集隨後會嘗試將此運算式展開為字串字面值。

這意味著以下 `format!` 呼叫範例在今日的穩定版 Rust 中可以成功編譯：

    format!(include_str!("README.md"), foo=1)
    format!(concat!("hello ", "{bar}")), bar=2)

本 RFC 主張，當巨集接收到的是運算式而非逐字字串字面值時，`format_args!` 不應嘗試展開任何隱式具名引數。

以下是本 RFC 為此立場提出的理由：

* 本 RFC 引入隱式具名引數的動機是為使用者提供簡潔的字串格式化語法。當格式字串是從其他運算式產生時，追求簡潔語法的動機便不再相關。

* 展開所產生的字串字面值的衛生上下文完全取決於該運算式。例如，`concat!` 巨集產生的字串字面值位於不同的衛生上下文中。結合隱式具名引數使用繼承自格式字串的衛生性，這會導致令人困惑的錯誤，如下所示：

      error[E0425]: cannot find value `person` in this scope
       --> scratch/test.rs:4:14
        |
        |     let person = "Charlie";
      4 |     println!(concat!("hello {person}"));
        |              ^^^^^^^^^^^^^^^^^^^^^^^^^ not found in this scope

* 運算式可能展開為包含使用者未撰寫的新識別符的格式字串，以令人驚訝的方式繞過巨集衛生性。例如，若 `concat!` 巨集不存在上述衛生性問題，它可以用來「拼接」出一個隱式具名引數，如下所示：

       let person = "Charlie";
       println!(concat!("hello {p", "er", "son", "}"));

   本 RFC 作者認為，在上述範例中發生 `person` 識別符的隱式捕獲是非常不理想的。

* 對隱式具名引數使用格式字串的衛生上下文，即使僅搭配 `macro_rules!` 巨集也可能產生令人驚訝的結果。

  例如，RFC 作者發現在隱式具名引數的概念驗證實作中，以下呼叫會印出 `"Snoopy"`：

      const PERSON: &'static str = "Charlie";

      fn main() {
          macro_rules! bar {
            () => { "{PERSON}" };
          }

          const PERSON: &'static str = "Snoopy";
          println!(bar!());
      }

  然而，僅僅改為使用 `let` 綁定，並將 `"Charlie"` 宣告向下移動三行至 `main()` 函式內部，如下所示，呼叫將改為印出 `"Charlie"`：

      fn main() {
          let person = "Charlie";
          macro_rules! bar {
              () => { "{person}" };
          }

          let person = "Snoopy";
          println!(bar!());
      }

   雖然可以說這個範例非常人為，但 RFC 作者認為將這種微妙的互動加入 `format_args!` 系列巨集是不理想的。

以上提供了充分的理由，說明當 `format_args!` 展開的是運算式而非逐字字串字面值時，應停用隱式引數捕獲。

## 缺點
[drawbacks]: #drawbacks

由於所提議的語法目前無法編譯，本 RFC 作者預見此新增不會對已在生產環境中使用的 Rust 程式碼造成破壞性變更。

然而，本提案確實增加了相關巨集的複雜度，因為使用者現在有三種方式可以向巨集提供引數（位置引數、具名引數，以及新的隱式具名引數）。

這也會改變使用者首次接觸這些巨集時的學習路徑。若隱式具名引數在 Rust 生態系中被證明方便且受歡迎，新手可能會先學習隱式具名引數形式的巨集用法，然後才接觸到其他兩種選項，甚至可能在 Rust 學習旅程中的一段時間後才了解其他兩種選項。

此外，熟悉隱式具名引數但不熟悉其他選項的使用者可能會嘗試將運算式作為引數傳遞給格式化巨集。運算式不是有效的隱式具名引數。例如：

    // get_person() 是函式呼叫運算式，不是識別符，
    // 因此無法作為隱式具名引數被接受
    println!("hello {}", get_person());

這並不是什麼大問題，因為只知道隱式具名引數（而不知道位置引數或具名引數）的使用者可能會寫出如下程式碼：

    let person = get_person();
    println!("hello {person}");

雖然是兩行而非一行，但仍然是完全可讀的程式碼。


## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

負責所有 Rust 字串格式化機制的核心巨集是 `std::format_args!`。它需要一個格式字串，以及對應數量的額外引數，這些引數將被替換到格式字串中的適當位置。

`format_args!` 可以接受兩種類型的引數：

1. 位置引數，需要較少的打字量，因此（根據 RFC 作者的經驗）使用更為頻繁：

       format_args!("The {}'s name is {}.", species, name)

2. 具名引數，需要更多打字量，但（根據 RFC 作者的經驗）優點是格式字串本身更容易閱讀：

       format_args!(
           "The {species}'s name is {name}",
           species=species,
           name=name
       )

位置引數和具名引數都不限於識別符。它們可以接受任何有效的 Rust 運算式，例如：

    format_args!("Hello {}", get_person())
    format_args!("Hello {person}", person=get_person())

然而，RFC 作者的經驗是，格式化巨集的引數中有很大比例是簡單的識別符。（坦承這是一個主觀的判斷。）

隱式具名引數旨在結合位置引數的簡潔性與具名引數為格式字串提供的清晰度：

    format_args!("The {species}'s name is {name}")

### 替代實作與語法

希望使用隱式具名引數的使用者可以使用第三方 crate，例如現有的 [fstrings crate](https://crates.io/crates/fstrings)，它是在早期討論此提案時建立的。本 RFC 承認延遲至第三方 crate 是一個合理的選項。然而，這將錯失為許多核心 Rust 語言巨集以及衍生自這些標準函式庫巨集的生態系提供小而直接的人體工學提升的機會。

基於類似理由，本 RFC 認為在標準函式庫中引入一個替代 `format_args!` 的新巨集，與在現有巨集上進行擴充相比，不是一個好的結果。

本 RFC 歡迎隱式具名引數的替代語法，只要能論證為何它比 RFC 提議的形式更可取。RFC 作者認為所選語法最為合適，因為它與現有的具名引數語法一致。

### 替代方案 - 內插
[interpolation]: #interpolation

有些人可能會認為，既然可以在格式字串中寫入識別符並將它們作為隱式具名引數傳遞給巨集，為何不也讓運算式可以如此。例如，以下巨集呼叫看起來足夠無害、相當可讀，且在 Python 3 和 JavaScript 的字串格式化機制中都受支援：

    println!("hello {get_person()}");  // 函式呼叫
    println!("hello {self.person}");   // 欄位存取

RFC 作者特別預期許多人會在本 RFC 中要求欄位存取功能。經過仔細考慮，本 RFC 不提議超出上述作為隱式具名引數提出的單一識別符特殊情況。

若格式字串開始接受識別符以外的任何運算式，RFC 作者預期使用者將不可避免地提出「為什麼*我的*特定運算式不被接受？」的疑問。這可能導致功能蔓延，不久之後以下可能成為有效的 Rust：

    println!("hello { if self.foo { &self.person } else { &self.other_person } }");

在 RFC 作者看來，這不再容易閱讀。

#### 提議的內插語法

本 RFC 的早期審查提出了一個觀察：這種功能蔓延的終點將是 Rust 最終在這些巨集中接受任何運算式的內插。

為了將內插與具名引數和位置引數隔離，以及為了可讀性和（可能的）降低解析複雜度，提出了大括號加小括號的語法用於內插：

    println!("hello {(get_person())}");
    println!("hello {(self.person)}");

確實，RFC 中那個刻意的範例用此語法讀起來稍微容易一些：

    println!("hello {( if self.foo { &self.person } else { &self.other_person } )}");

因為內插語法 `{(expr)}` 與位置引數 `{}` 和具名引數 `{ident}` 語法正交，且是隱式具名引數所提供功能的超集，有人提出我們應該直接跳到內插，而不引入隱式具名引數，以避免使現有情況更加複雜。

#### 反對內插的論點

首先應注意，其他語言中的內插通常是語言特性；如果它們有字串格式化函式，這些函式通常不享有語法層級的支援。相反，其他語言的格式化函式通常的行為與 Rust 的位置引數和/或具名引數類似。

例如，Python 3 的 `.format()` 方法表面上與 Rust 的格式化巨集極為相似：

    "hello {}".format(person)
    "hello {person}".format(person=person)

然而，Python 3 無法以本 RFC 提議使用隱式具名引數的方式來改善這些函式的人體工學。這是出於技術原因：Python 根本沒有可用於向 `.format()` 方法新增隱式具名引數的語言機制。因此，在 Python 中提供改善的人體工學需要引入語言層級的內插語法（f-strings，描述於[先前技術](#先前技術)章節）。

（注意，Python 3 的 `.format()` 最接近隱式具名引數的寫法是：

    "hello {person}".format(**locals())

但如 [PEP 498](https://www.python.org/dev/peps/pep-0498/#no-use-of-globals-or-locals) 中所述，Python 語言設計者有理由希望避免此模式在 Python 程式碼中變得普遍。）

Rust 的巨集不受相同技術限制的約束，只要巨集系統和衛生性支援，就可以自由引入語法。因此，巨集可以享有精心設計的人體工學改進，而無需訴諸內插等大規模擴充。

RFC 作者認為，若具名引數（隱式或常規）因本 RFC 的實作而變得流行，則以下不使用內插的呼叫方式將易於閱讀且風格良好：

    // 在簡單情況下直接使用具名引數
    println!("hello {person}", person=get_person());
    println!("hello {person}", person=self.person);

    // 對於冗長的運算式，建立識別符以隱式傳遞，
    // 以保持巨集呼叫的簡潔。
    let person = if self.foo { &self.person } else { &self.other_person };
    println!("hello {person}");

與隱式具名引數可由第三方 crate 提供類似，內插巨集已存在於 [ifmt crate](https://crates.io/crates/ifmt) 中。

#### 內插摘要

整體論點並非否認相關標準函式庫巨集若獲得完整內插功能將變得更具表達力。

然而，RFC 作者認為，與其他選擇引入語言層級內插支援的語言相比，為這些巨集新增內插在改善人體工學方面較不必要。引入隱式具名引數將涵蓋許多原本希望使用內插的常見場景。現有的位置引數和具名引數可以接受任意運算式，且在運算式本身也很複雜的情況下，使用起來也不會過於繁瑣。


## 先前技術
[prior-art]: #prior-art

### 欄位初始化簡寫

Rust 語言中已有另一個對單一識別符進行特殊處理的案例：

    struct Foo { bar: u8 }
    let bar = 1u8;

    let foo = Foo { bar: bar };
    let foo = Foo { bar };        // 此簡寫只接受單一識別符

此語法被廣泛使用且閱讀清晰。它在 [Rust Book 的 struct 章節中作為最早的主題之一被介紹](https://doc.rust-lang.org/book/ch05-01-defining-structs.html#using-the-field-init-shorthand-when-variables-and-fields-have-the-same-name)。這設立了一個先例：Rust 語言準備在保持語法簡潔明瞭時對單一識別符進行特殊處理。

### 其他語言

許多語言支援與 Rust 格式化巨集語法類似的字串內插功能。RFC 作者的靈感主要來自 Python 3 的「f-strings」和 JavaScript 的反引號。

以下程式碼是在各種語言中結合 `greeting` 和 `person` 產生新字串的等效方式：

    // Rust
    format!("{} {}", greeting, person)                                // 位置引數形式，
    format!("{greeting} {person}", greeting=greeting, person=person)  // 或具名引數形式

    # Python 3
    f"{greeting} {person}"

    // Javascript
    `${greeting} ${person}`

    // C# / VB
    $"{greeting} {person}"

    // Swift
    "\(greeting) \(person)"

    // Ruby
    "#{greeting} #{person}"

    // Scala
    s"$greeting $person"

    // Perl and PHP
    "$greeting $person"

RFC 作者的經驗是，這些內插機制從左到右閱讀很容易，且每個變數在格式字串中的替換位置很清楚。

在上面展示的 Rust 格式化巨集中，位置引數形式的缺點是無法嚴格從左到右閱讀；程式碼的讀者必須在格式字串和引數列表之間來回對照，才能確定每個變數將在何處被替換。具名引數形式避免了此缺點，但代價是更長的程式碼。

以本 RFC 建議的方式實作隱式具名引數，將消除每種 Rust 形式的缺點，並允許更接近其他語言的新語法：

    // Rust - 隱式具名引數
    format!("{greeting} {person}")

然而應注意，其他語言的字串內插機制允許替換超出本 RFC 所關注的簡單識別符情況的各種運算式。

請參閱[內插](#替代方案---內插)作為本 RFC 的替代方案的討論。

## 未解決問題
[unresolved-questions]: #unresolved-questions

### 與 `panic!` 的互動

`panic!` 巨集會轉發至 `format_args!` 進行字串格式化。例如，以下程式碼在今日的穩定版 Rust 中可以編譯：

    fn main() {
        panic!("Error code: {code}", code=1);
        // thread 'main' panicked at 'Error code: 1' ...
    }

然而，在目前的穩定版 Rust 中，若只有單一引數，`panic!` 巨集不會轉發至 `format_args!`。這與隱式具名引數會產生不良的互動。在以下呼叫中，例如，熟悉隱式具名引數捕獲的使用者會預期 panic 訊息被格式化。然而，根據 `panic!` 當前的語義，panic 訊息將是未格式化的字面值：

    fn main() {
        let code = 1;
        panic!("Error code: {code}");
        // thread 'main' panicked at 'Error code: {code}' ...
    }

`panic!` 的這個語義先前已被承認為一個「小缺陷」，例如在[此 Rust issue](https://github.com/rust-lang/rust/issues/22932) 中。然而，由於變更設計的優先順序較低，且變更可能破壞現有程式碼，因此一直維持現狀。

若本 RFC 被實作，使用者很可能會預期僅以字串字面值呼叫 `panic!` 時會捕獲任何隱式具名引數。這個語義將很快被視為重大 bug 而非小缺陷。

因此，實作本 RFC 將為對 `panic!` 進行小型破壞性變更提供強烈動機：當傳遞給 panic 的單一引數是字串字面值時，最終的 panic 訊息將不再是該字面值（當前行為），而是格式化後的字面值，替換字面值中標示的任何隱式具名引數。

也就是說，期望的行為如以下範例：

    fn main() {
        let code = 1;
        panic!("Error code: {code}");
        // thread 'main' panicked at 'Error code: 1' ...
    }

對 `panic!` 的此變更將改變現有程式碼的行為（如上面的範例）。它也會使某些程式碼不再被接受，例如 `panic!("{}")`，這在今日是有效程式碼但將變成編譯失敗（因為這將是一個缺少的位置引數）。實作語義類似於 `panic!` 的巨集的 crate（例如 `failure`）也可能希望與 `panic!` 的變更同步修改其 crate。這暗示對 `panic!` 的此變更可能最適合作為未來 Rust edition（例如 2021）的一部分發布。

變更 panic 的詳細路徑開放討論。一些可能的選項：

* `panic!` 本身可以成為內建巨集（這將允許其行為在不同 edition 之間有所不同）

* 可以為 `panic!` 新增一個 `$expr:literal` 匹配分支。此分支可以轉發到一個控制適當行為的內建巨集。

* 可以撰寫 `panic!` 的新實作，並透過新的 `std::prelude` 在實作之間切換。

無論選擇哪條路線，大家同意本 RFC 不應穩定化，除非 `format!("{foo}")` 和 `panic!("{foo}")` 在隱式具名引數方面能保持一致。

### 隱式具名引數是否應針對格式化參數被捕獲？

某些格式化 trait 可以接受額外的格式化參數來控制引數的顯示方式。例如，顯示浮點數的精度：

    println!("{:.5}", x);  // 以 5 位小數印出 x

精度也可以使用「美元語法」參考位置引數或具名引數：

    println!("{:.1$}", x, 5);
    println!("{:.prec$}", x, prec=5);

由於本 RFC，格式化參數可能也可以使用隱式具名引數捕獲：

    println!("{x:.precision$}");

RFC 作者相信，熟悉隱式具名引數的 Rust 使用者可能會預期上述程式碼可以編譯（只要 `x` 和 `precision` 在相關作用域中是有效的識別符）。然而，在本 RFC 過程中請求回饋，確認這是否應確實成為 RFC 的一部分。

所有這類格式化參數都可以使用美元語法參考引數，因此此問題也適用於它們。

### 我們是否應改善格式字串中無效運算式的錯誤訊息？

熟悉隱式具名引數的使用者可能會嘗試在格式字串中撰寫運算式，例如函式呼叫：

    println!("hello {get_person()}");

目前發出的錯誤訊息沒有解釋格式字串中不允許任意運算式：

    error: invalid format string: expected `'}'`, found `'('`
    --> .\foo.rs:X:Y
      |
    3 |     println!("hello {get_person()}");
      |                     -          ^ expected `}` in format string
      |                     |
      |                     because of this opening brace
      |
      = note: if you intended to print `{`, you can escape it using `{{`

一個告知使用者替代可能性的新訊息可能會有幫助：

    error: expressions may not be used inside format strings
    --> .\scratch\test.rs:3:37
      |
    3 |     println!("hello {get_person()}");
      |                     ^^^^^^^^^^^^^^ expression is here
      |
    = note: if you wanted to pass an expression as an argument to a formatting macro,
      try as a positional argument, e.g. println!("hello {}", get_person());
            or as a named argument, e.g. println!("hello {foo}", foo=get_person());

目前不清楚這可能需要對 `format_args!` 的解析機制進行多大的變更，或此錯誤訊息如何隨格式字串的複雜度而擴展。

## 未來可能性
[future-possibilities]: #future-possibilities

本 RFC 提出的主要替代方案是內插，它是隱式具名引數所提供功能的超集。然而，基於上述討論的理由，內插不是本 RFC 的目標。

現在接受新增隱式具名引數與日後新增內插並不矛盾。

未來對此主題的討論也可能聚焦於僅為運算式的子集新增內插，例如 `dotted.paths`。我們在本 RFC 的辯論中注意到，特別是對於格式化參數，現有的美元語法在解析和閱讀上都存在問題，例如 `{self.x:self.width$.self.precision$}`。

我們在 RFC 討論中得出的結論是，即使僅新增 `dotted.paths` 的內插也將需要新語法，我們暫定選擇本 RFC [內插](#替代方案---內插)替代方案章節中已建議的 `{(expr)}` 語法。

使用此小括號語法，例如，我們有朝一日可能接受 `{(self.x):(self.width).(self.precision)}` 以支援 `dotted.paths` 和一些其他簡單運算式。是否支援擴展子集、支援所有運算式的內插，或不再為此巨集新增任何複雜度，留待未來決定。

未來提議擴展內插支援的提案可能希望探索 `{(expr)}` 小括號以外的替代語法，使其也能舒適地被解析和閱讀。
