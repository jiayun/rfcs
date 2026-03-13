> 本文為 [RFC 0243](https://rust-lang.github.io/rfcs/0243-trait-based-exception-handling.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature-gates：`question_mark`、`try_catch`
- Start Date：2014-09-16
- RFC PR #：[rust-lang/rfcs#243](https://github.com/rust-lang/rfcs/pull/243)
- Rust Issue #：[rust-lang/rust#31436](https://github.com/rust-lang/rust/issues/31436)


## 摘要

為操作 `Result` 型別新增語法糖，以模擬常見的例外處理結構。

新增的結構包括：

 * `?` 運算子，用於明確傳播「例外」。

 * `catch { ... }` 表達式，用於方便地捕捉與處理「例外」。

`?` 運算子的構想源自 [@aturon](https://github.com/aturon) 提出的 [RFC PR 204][204]。

[204]: https://github.com/rust-lang/rfcs/pull/204


## 動機與概述

Rust 目前使用 `enum Result` 型別進行錯誤處理。這個方案簡單、行為良好且容易理解，但在實際使用時往往繁瑣且不便。我們希望解決後者的問題，同時保留其他優良特性，並避免功能重複。

我們可以透過新增結構來達成此目標——這些結構在外觀和行為上模擬其他語言的例外處理結構，同時以典型的 Rust 風格加以改進。它們的語意可以透過直觀的原始碼對原始碼轉換，加上一個非常簡單且明顯的新特性來定義。（它們也可以，但不一定要以這種方式實作。）

這些結構是對現有語言的嚴格擴充，除了關鍵字的議題外，所有目前存在的 Rust 程式的合法性和行為完全不受影響。

最重要的新增是用於傳播「例外」的後綴 `?` 運算子，以及用於捕捉例外的 `catch {..}` 表達式。所謂「例外」，目前本質上就是指 `Result` 的 `Err` 變體，不過「未解決問題」一節中有一些關於擴展到其他型別的討論。

### `?` 運算子

後綴 `?` 運算子可以套用於 `Result` 值，等同於目前的 `try!()` 巨集。它要麼直接回傳 `Ok` 值，要麼提前退出並將 `Err` 值進一步向外傳播。（因此，給定 `my_result: Result<Foo, Bar>`，我們有 `my_result?: Foo`。）這使得它可以用於例如方便地串聯可能各自「拋出例外」的方法呼叫：

```rust
foo()?.bar()?.baz()
```

自然地，在這種情況下，`foo()` 和 `bar()` 「拋出的例外」的型別必須統一。如同目前的 `try!()` 巨集，`?` 運算子也會對例外型別執行隱式「向上轉型」。

在 `catch` 區塊外使用時，`?` 運算子會將例外傳播給目前函式的呼叫者，就像目前的 `try!` 巨集一樣。（如果函式的回傳型別不是 `Result`，則這是一個型別錯誤。）在 `catch` 區塊內使用時，它會如預期地將例外向上傳播到最內層的 `catch` 區塊。

要求明確的 `?` 運算子來傳播例外，在完全自動的例外傳播（大多數語言都有）和完全手動的傳播（除了 `try!` 巨集之外的現況）之間取得了非常令人滿意的平衡。這意味著函式呼叫仍然只是普通的函式呼叫，將結果回傳給呼叫者，背後沒有任何魔法；而且這也*增加*了靈活性，因為可以在使用 `?` 傳播和直接消費回傳的 `Result` 之間做選擇。

`?` 運算子本身具有暗示性，語法上足夠輕量而不令人煩擾，並且讓讀者一眼就能判斷哪裡可能或不可能拋出例外。這也意味著如果函式的簽名在例外方面發生變化，將導致型別錯誤而非靜默的行為變更，這是件好事。最後，因為例外在型別系統中被追蹤，不存在靜默的例外傳播，而且所有可能拋出例外的位置在視覺上都一目了然，這也意味著我們不必太擔心「例外安全性」。

#### 例外型別向上轉型

在具有受檢例外和子型別的語言中，很明顯地，如果一個函式宣告為拋出特定型別，其主體也應該能夠拋出該型別的任何子型別。類似地，在具有結構化和型別（即匿名 `enum`、多型變體）的語言中，應該能夠在宣告可能拋出超集情況的函式中拋出較少情況的型別。這本質上就是常見的 Rust 實踐所達成的——宣告一個自訂的錯誤 `enum`，並為每個可能被傳播的上游錯誤型別提供 `From` `impl`：

```rust
enum MyError {
    IoError(io::Error),
    JsonError(json::Error),
    OtherError(...)
}

impl From<io::Error> for MyError { ... }
impl From<json::Error> for MyError { ... }
```

這裡 `io::Error` 和 `json::Error` 可以被視為 `MyError` 的子型別，具有清晰且直接的嵌入到超型別的方式。

因此，`?` 運算子應該執行這種隱式轉換，類似於子型別到超型別的強制轉換。本 RFC 為此目的使用 `std::convert::Into` 特徵（它有一個從 `From` 轉發的全面 `impl`）。轉換要「像」子型別強制轉換的確切要求是一個開放問題；參見「未解決問題」一節。

### `catch` 表達式

本 RFC 也引入了 `catch {..}` 表達式形式，用於界定 `?` 運算子的「作用域」。`catch` 運算子執行其關聯的區塊。如果沒有拋出例外，則結果為 `Ok(v)`，其中 `v` 是區塊的值。否則，如果拋出了例外，則結果為 `Err(e)`。注意，與其他語言不同，`catch` 區塊總是捕捉所有錯誤，且它們都必須可強制轉換為單一型別，因為 `Result` 只有單一的 `Err` 型別。這大幅簡化了對例外處理程式碼行為的推理。

注意 `catch { foo()? }` 本質上等同於 `foo()`。當你想要將*多個*潛在例外——`catch { foo()?.bar()?.baz()? }`——合併為單一 `Result` 時，`catch` 會很有用，例如你希望將結果原樣傳遞給另一個函式，而不是自己分析。（最後一個範例也可以用一系列 `and_then` 呼叫來表達。）

## 詳細設計

這些結構的語意將透過原始碼對原始碼的轉換來定義。我們利用了一個「從任意區塊提前退出」的功能——這個功能目前在語言中尚不存在，它泛化了目前的 `break` 和 `return` 結構，並且本身就是獨立有用的。

### 從任意區塊提前退出

這個能力可以透過泛化 `break` 使其接受可選的值引數並跳出任意區塊（不僅限於迴圈），或者透過泛化 `return` 使其接受可選的生命週期引數並從任意區塊返回（不僅限於函式的最外層區塊）來公開。這個功能在本 RFC 中僅作為解釋工具使用，實作本 RFC 不需要公開它，因此我將任意選擇 `break` 語法用於以下內容，並且不會進一步討論這個問題。

所以我們將 `break` 擴展為接受可選的值引數：`break 'a EXPR`。這是一個型別為 `!` 的表達式，它使得從 `'a` 指定的外圍區塊提前返回，該區塊接著求值為 `EXPR` 的值（當然，`EXPR` 的型別必須與該區塊最後一個表達式的型別統一）。這適用於任意區塊，不僅限於迴圈。

\[備註：此功能後來在 [RFC 2046](https://github.com/rust-lang/rfcs/blob/master/text/2046-label-break-value.md) 中被新增]

一個完全人為的範例：

```rust
'a: {
    let my_thing = if have_thing() {
        get_thing()
    } else {
        break 'a None
    };
    println!("found thing: {}", my_thing);
    Some(my_thing)
}
```

這裡如果我們沒有 thing，就以 `None` 提前跳出區塊。

如果沒有指定值，預設為 `()`：換言之，即目前的行為。我們也可以想像存在一個魔法生命週期 `'fn`，它指向整個函式的生命週期：在這種情況下，`break 'fn` 等同於 `return`。

再次強調，本 RFC 目前不提議以這種方式泛化 `break`：它僅作為解釋本 RFC 所提議結構的語意的方式。


### 結構的定義

最後，我們用原始碼對原始碼轉換的方式來定義新結構。

在除第一個之外的每種情況中，我會提供兩個定義：一個以先前定義的新結構來定義的單步「淺層」去糖化，以及一個「完全展開」的「深層」定義。

當然，這些定義可以用許多等價的方式來表達：以下的定義僅是其中一種方式。

 * 結構：

        EXPR?

   淺層：

    ```rust
    match EXPR {
        Ok(a)  => a,
        Err(e) => break 'here Err(e.into())
    }
    ```

   其中 `'here` 指向最內層的外圍 `catch` 區塊，如果沒有則指向 `'fn`。

   `?` 運算子的優先順序與 `.` 相同。

 * 結構：

    ```rust
    catch {
        foo()?.bar()
    }
    ```

   淺層：

    ```rust
    'here: {
        Ok(foo()?.bar())
    }
    ```

   深層：

    ```rust
    'here: {
        Ok(match foo() {
            Ok(a) => a,
            Err(e) => break 'here Err(e.into())
        }.bar())
    }
    ```

完全展開的轉換相當繁瑣，但這正是你不必親手編寫它們的好處！

一般來說，所定義結構的型別應與其定義的型別相同。

（如前所述，雖然結構的行為可以用這種原始碼對原始碼轉換的方式來*定義*，但它們不一定要以這種方式來*實作*。）

作為本 RFC 的結果，`Into` 和 `Result` 都必須成為語言項目（lang items）。


### 定律

以下是一些應該成立的等式，並未試圖完備列舉：

 * `catch { foo()          }                      ` = `Ok(foo())`
 * `catch { Err(e)?        }                      ` = `Err(e.into())`
 * `catch { try_foo()?     }                      ` = `try_foo().map_err(Into::into)`

（以上，`foo()` 是一個回傳任意型別的函式，`try_foo()` 是一個回傳 `Result` 的函式。）

### 功能門控

此處的兩個主要功能——`?` 語法和 `catch` 表達式——將由各自獨立的功能門控追蹤。每個功能都有不同的動機，我們應該獨立地評估它們。

## 未解決問題

這些問題最遲應在穩定化相關功能之前得到令人滿意的解決。

### 可選的 `match` 語法糖

最初，本 RFC 包含了透過撰寫 `catch { .. } match { .. }` 來 `match` 由 `catch` 捕捉到的錯誤的能力，可以轉換如下：

 * 結構：

    ```rust
    catch {
        foo()?.bar()
    } match {
        A(a) => baz(a),
        B(b) => quux(b)
    }
    ```

   淺層：

    ```rust
    match (catch {
        foo()?.bar()
    }) {
        Ok(a) => a,
        Err(e) => match e {
            A(a) => baz(a),
            B(b) => quux(b)
        }
    }
    ```

   深層：

    ```rust
    match ('here: {
        Ok(match foo() {
            Ok(a) => a,
            Err(e) => break 'here Err(e.into())
        }.bar())
    }) {
        Ok(a) => a,
        Err(e) => match e {
            A(a) => baz(a),
            B(b) => quux(b)
        }
    }
    ```

然而，它因以下原因被移除：

- `catch`（原為 `try`）關鍵字才是真正帶來表達力「提升」的部分，`match`（原為 `catch`）只是 `unwrap_or` 的語法糖。
- 一旦我們看到 `catch` 在實踐中如何被使用（或不被使用），將來添加進一步的語法糖會很容易。
- 有人擔心以下兩方面可能造成使用者混淆：
  - `catch { }` 產生 `Result<T,E>`，但 `catch { } match { }` 只產生 `T`；
  - `catch { } match { }` 處理所有種類的錯誤，不像其他語言的 `try/catch` 可以選擇性地處理。

將來可能值得添加這樣的語法糖，或者可能是一個不可反駁地綁定且不立即進入 `match` 區塊的變體。

### 關鍵字的選擇

本 RFC 到目前為止使用的關鍵字是 `catch`，但還有許多其他可能性，各有不同的優缺點：

 * `try { ... } catch { ... }`

 * `try { ... } match { ... }`

 * `try { ... } handle { ... }`

 * `catch { ... } match { ... }`

 * `catch { ... } handle { ... }`

 * `catch ...`（不帶大括號或第二子句）

考量因素包括：

 * 簡潔性。簡短。

 * 遵循既有流行語言的先例，以及與其類似結構的熟悉度。

 * 對結構實際行為的忠實度。例如，第一個子句總是捕捉「例外」；第二個只是對其分支。

 * 與既有 `try!()` 巨集的一致性。如果第一個子句稱為 `try`，那麼 `try { }` 和 `try!()` 本質上會有相反的含義。

 * 新增關鍵字時的語言層級向後相容性。我不確定這可以或應該如何處理。

### 「向上轉型」的語意

`From`/`Into` `impl` 的契約應該是什麼？這些是否是此功能應使用的正確特徵？

兩個明顯的最低要求是：

 * 它應該是純粹的：沒有副作用，也不觀察副作用。（結果應*僅*取決於引數。）

 * 它應該是全函式的：沒有 panic 或其他發散，除了可能在資源耗盡（OOM、堆疊溢位）的情況下。

隱式轉換在此功能脈絡下要表現良好的其他要求，應仔細思考。

以下是關於此事的一些進一步想法和可能性，僅作為腦力激盪：

 * 它應該「像從子型別到超型別的強制轉換」，如前所述。其確切含義並不明顯。

 * 子型別強制轉換的常見條件是一致性：如果你可以透過複合強制轉換沿多條不同路徑從 `A` 到 `Z`，它們都應該有相同的最終結果。

 * 它應該是無損的，換言之，是單射的：它應該將輸入型別中每個可觀察不同的元素映射到輸出型別中可觀察不同的元素。（可觀察不同意味著可以寫出一個程式，其行為取決於它得到的是哪一個，不計那些「不應算數」的事物，如觀察執行時間或資源使用。）

 * 它應該是明確的，或者說保留輸入的含義：`impl From<u8> for u32` 作為 `x as u32` 感覺是對的；作為 `(x as u32) * 12345` 感覺是錯的，即使這完全是純粹的、全函式的且單射的。在一般情況下這精確意味著什麼並不清楚。

 * 轉換的型別之間應該是「同類事物」：例如，*既有的* `impl From<u32> for Ipv4Addr` 在這方面就令人質疑。（這可能與子型別的角度有關：`Ipv4Addr` 顯然不是 `u32` 的超型別。）

### 前向相容性

如果我們之後想要將此功能泛化到其他型別如 `Option`（如下所述），我們能否在維持向後相容性的同時做到？

### 單子 do 記法

這個語法與單子 do 記法之間已經有許多比較。在穩定化之前，我們應該確定是否計劃做出變更以使此功能更好地與可能的 `do` 記法對齊（例如，移除 `catch` 區塊末尾的隱式 `Ok`）。注意，這樣的記法必須擴展標準的單子 bind，以容納豐富的控制流如 `break`、`continue` 和 `return`。

## 缺點

 * 增加了語言的語法表面積。

 * 沒有增加表達力，只增加了便利性。有些人原則上反對「達成同一件事有不止一種方法」。

 * 如果將來某個時候我們要添加高階型別和單子的語法糖（類似 Haskell 的 `do` 或 Scala 的 `for`），它們的功能可能會重疊並導致冗餘。然而，要讓泛型的單子語法糖完全取代這些功能，需要克服許多挑戰：首先是高階型別整合到 Rust 型別系統中、在具有生命週期和移動語意的語言中 `Monad` 特徵的形態、單子控制流與 Rust 原生控制流（「環境單子」）之間的互動、透過 `Into` 自動向上轉型例外型別（例外（`Either`、`Result`）單子通常不這樣做，而且目前不清楚是否可以），以及其他潛在問題。


## 替代方案

 * 不做。

 * 只新增 `?` 運算子，而不新增 `catch` 表達式。

 * 不用內建的 `catch` 結構，而嘗試用巨集來定義一個。然而，這可能會很笨拙，因為至少巨集只能將其內容作為單一區塊，而不是兩個。此外，巨集作為語言本身忘記添加的功能的「安全網」，或者只有特殊用途的功能是很好的；但通常有用的控制流結構作為語言功能仍然更好。

 * 添加[一流的受檢例外][notes]，它們會自動傳播（不需要 `?` 運算子）。

   這有一個缺點，即是更具侵入性的變更且會重複功能：每個函式都必須選擇是透過 `throws` 使用受檢例外，還是回傳 `Result`。雖然兩者是同構的且轉換很容易，但在本提案中，這個問題根本不會出現，因為例外處理是*以* `Result` *定義的*。此外，自動例外傳播引發了「例外安全性」的問題：這在實踐中會是多嚴重的問題，我不知道——有理由相信它會比在 C++ 中輕微得多。

 * 等待（並期望）高階型別和泛型單子語法糖。

[notes]: https://github.com/glaebhoerl/rust-notes/blob/268266e8fbbbfd91098d3bea784098e918b42322/my_rfcs/Exceptions.txt


## 未來可能性

### 如所述公開泛化形式的 `break` 或 `return`

本 RFC 目前不提議這樣做，但作為一個獨立有用的功能，它也可以被添加。

### `throw` 和 `throws`

可以進一步延伸例外處理的類比，並添加 `throw` 和 `throws` 結構。

`throw` 非常簡單：`throw EXPR` 本質上等同於 `Err(EXPR)?`；換言之，它將例外 `EXPR` 拋出到最內層的 `catch` 區塊，如果沒有則拋出到函式的呼叫者。

函式上的 `throws` 子句：

```rust
fn foo(arg: Foo) -> Bar throws Baz { ... }
```

意味著在函式主體中不是寫 `return Ok(foo)` 和 `return Err(bar)`，而是寫 `return foo` 和 `throw bar`，這些會隱式地為呼叫者轉換為 `Ok` 或 `Err`。這消除了「正常」和「拋出」程式碼路徑的語法開銷，並且（除了用 `?` 傳播例外之外）符合在具有原生例外的語言中程式碼可能看起來的樣子。

### 泛化至 `Result`、`Option` 及其他攜帶結果的型別

`Option<T>` 除了名稱之外完全等同於 `Result<T, ()>`，而且許多常見的 API 使用 `Option` 型別，因此將上述所有語法擴展到 `Option` 以及其他（可能是使用者定義的）等同於 `Result` 的型別也會很有用。

這可以透過指定一個特徵來完成，用於可以「攜帶」正常結果或例外的型別。有幾種不同但等價的表述方式，它們在提供的方法集合上有所不同，但語意在任何情況下本質上就是你可以選擇某些型別 `Normal` 和 `Exception` 使得 `Self` 與 `Result<Normal, Exception>` 同構。

以下是一種方式：

```rust
#[lang(result_carrier)]
trait ResultCarrier {
    type Normal;
    type Exception;
    fn embed_normal(from: Normal) -> Self;
    fn embed_exception(from: Exception) -> Self;
    fn translate<Other: ResultCarrier<Normal=Normal, Exception=Exception>>(from: Self) -> Other;
}
```

為了更清楚地了解這些方法如何運作，請參閱下方關於 `impl` 的章節。（關於使用 `Result` 直接表述的更簡單形式，請參見更下方。）

`translate` 方法表示應該能夠轉換到具有相同 `Normal` 和 `Exception` 型別的任何*其他* `ResultCarrier` 型別。這可能看起來不太有用，但事實上，這正是可以用來檢查結果的方式——透過將其轉換到具體的、已知的型別如 `Result<Normal, Exception>`，然後例如對其進行模式匹配。

定律：

 1. 對所有 `x`，      `translate(embed_normal(x): A): B      ` = `embed_normal(x): B`。
 2. 對所有 `x`，      `translate(embed_exception(x): A): B   ` = `embed_exception(x): B`。
 3. 對所有 `carrier`，`translate(translate(carrier: A): B): A` = `carrier: A`。

這裡我使用了明確的型別標註語法，以明確表示例如左側和右側的 `embed_` 型別是不同的。

前兩個定律表示將結果 `x` 嵌入到一個攜帶結果的型別中，然後將其轉換到第二個攜帶結果的型別，應與直接嵌入到第二個型別相同。

第三個定律表示轉換到不同的攜帶結果的型別然後再轉換回來應該是無操作的。


### 特徵的 `impl`

```rust
impl<T, E> ResultCarrier for Result<T, E> {
    type Normal = T;
    type Exception = E;
    fn embed_normal(a: T) -> Result<T, E> { Ok(a) }
    fn embed_exception(e: E) -> Result<T, E> { Err(e) }
    fn translate<Other: ResultCarrier<Normal=T, Exception=E>>(result: Result<T, E>) -> Other {
        match result {
            Ok(a)  => Other::embed_normal(a),
            Err(e) => Other::embed_exception(e)
        }
    }
}
```

如我們所見，`translate` 可以透過解構自身然後將包含的值重新嵌入到另一個攜帶結果的型別中來實作。

```rust
impl<T> ResultCarrier for Option<T> {
    type Normal = T;
    type Exception = ();
    fn embed_normal(a: T) -> Option<T> { Some(a) }
    fn embed_exception(e: ()) -> Option<T> { None }
    fn translate<Other: ResultCarrier<Normal=T, Exception=()>>(option: Option<T>) -> Other {
        match option {
            Some(a) => Other::embed_normal(a),
            None    => Other::embed_exception(())
        }
    }
}
```

可能還有：

```rust
impl ResultCarrier for bool {
    type Normal = ();
    type Exception = ();
    fn embed_normal(a: ()) -> bool { true }
    fn embed_exception(e: ()) -> bool { false }
    fn translate<Other: ResultCarrier<Normal=(), Exception=()>>(b: bool) -> Other {
        match b {
            true  => Other::embed_normal(()),
            false => Other::embed_exception(())
        }
    }
}
```

定律應該足以排除任何「不當」的 impl。例如，一個 `Vec` 的 impl，其中例外以空向量表示，正常結果以單元素向量表示：這裡第三個定律失敗，因為如果 `Vec` *一開始*有多於一個元素，那麼轉換到不同的攜帶結果型別然後再轉回來就不可能不丟失資訊。

`bool` 的 impl 可能令人意外，或者不實用，但它*是*行為良好的：畢竟 `bool` 與 `Result<(), ()>` 同構。

#### 關於 `ResultCarrier` 的其他雜項備註

 * 我們目前對未使用結果的 lint 可以替換為一個對任何實作了 `ResultCarrier` 的型別的未使用結果發出警告的 lint。

 * 如果曾經因為攜帶結果的型別未被確定而出現歧義（實務經驗應會揭示這是否是實踐中的問題），我們可以透過預設為 `Result` 來解決。

 * 在具有相同 `Normal` 和 `Exception` 型別的不同攜帶結果型別之間轉換*應該*是——但目前不一定*是*——大多數時候在機器層級的無操作。

   我們可以/應該使得：

     * repr(`Option<T>`) = repr(`Result<T, ()>`)
     * repr(`bool`) = repr(`Option<()>`) = repr(`Result<(), ()>`)

   如果這些成立，那麼這些型別之間的 `translate` 理論上可以編譯為僅僅一個 `transmute`。（LLVM 是否足夠聰明來做到這一點，我不知道。）

 * `translate()` 函式聞起來像是函子之間的自然變換，但我的範疇論素養不足以使其顯而易見。


#### `ResultCarrier` 特徵的替代表述

所有這些都具有如下形式：

```rust
trait ResultCarrier {
    type Normal;
    type Exception;
    ...方法...
}
```

且僅在方法上有所不同，以下將給出方法。

##### 與 `Result` 的明確同構

```rust
fn from_result(Result<Normal, Exception>) -> Self;
fn to_result(Self) -> Result<Normal, Exception>;
```

這當然是最簡單的可能表述。

其缺點是它在某種意義上特權化了 `Result` 相對於其他可能等價的型別，而且對那些型別可能效率較低：對於任何非 `Result` 型別，每次操作都需要兩次方法呼叫（一次轉入 `Result`，一次轉出），而使用正文中的 `ResultCarrier` 特徵，它們只需要一次。

定律：

  * 對所有 `x`，`from_result(to_result(x))` = `x`。
  * 對所有 `x`，`to_result(from_result(x))` = `x`。

以下其餘表述的定律留作讀者的練習。

##### 避免特權化 `Result`，最天真的版本

```rust
fn embed_normal(Normal) -> Self;
fn embed_exception(Exception) -> Self;
fn is_normal(&Self) -> bool;
fn is_exception(&Self) -> bool;
fn assert_normal(Self) -> Normal;
fn assert_exception(Self) -> Exception;
```

這當然很糟糕。

##### 使用高階函式解構（又稱 Church/Scott 編碼）

```rust
fn embed_normal(Normal) -> Self;
fn embed_exception(Exception) -> Self;
fn match_carrier<T>(Self, FnOnce(Normal) -> T, FnOnce(Exception) -> T) -> T;
```

這可能是適合 Haskell 的方法，但不適合 Rust。

使用這種表述，因為兩個閉包各自取得所有權，它們甚至不能捕獲相同的變數！

##### 使用高階函式解構，第二回合

```rust
trait BiOnceFn {
    type ArgA;
    type ArgB;
    type Ret;
    fn callA(Self, ArgA) -> Ret;
    fn callB(Self, ArgB) -> Ret;
}

trait ResultCarrier {
    type Normal;
    type Exception;
    fn normal(Normal) -> Self;
    fn exception(Exception) -> Self;
    fn match_carrier<T>(Self, BiOnceFn<ArgA=Normal, ArgB=Exception, Ret=T>) -> T;
}
```

這裡我們解決了上面的環境共用問題：我們不使用兩個各有單一方法的物件，而是使用一個有兩個方法的單一物件！我相信這是最靈活和最通用的表述（然而，當它們彼此都等價時，這是一個奇怪的信念）。當然，它在語法上更加笨拙。
