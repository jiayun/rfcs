> 本文為 [RFC 1216](https://rust-lang.github.io/rfcs/1216-bang-type.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: bang_type
- Start Date: 2015-07-19
- RFC PR: [rust-lang/rfcs#1216](https://github.com/rust-lang/rfcs/pull/1216)
- Rust Issue: [rust-lang/rust#35121](https://github.com/rust-lang/rust/issues/35121)

## 摘要

將 `!` 提升為一個完整的型別，等同於一個沒有變體的 `enum`。

## 動機

要理解這項提案的動機，必須先了解空型別（empty type）的概念。空型別是一種沒有居民（inhabitant）的型別，也就是說，不存在任何屬於該型別的值。例如，考慮型別 `enum Never {}`。這個型別沒有建構子，因此永遠無法被實例化。它是「空的」，意思是不存在任何 `Never` 型別的值。注意，`Never` 不等同於 `()` 或 `struct Foo {}`，後兩者各有且僅有一個居民。空型別有一些有趣的性質，對於未曾接觸過它們的程式設計師來說可能不太熟悉。

  * 它們在執行期永遠不存在。
    因為沒有任何方法可以建立一個。

  * 它們沒有合理的機器層級表示方式。
    理解這一點的方法之一是考慮儲存某一型別的值所需的位元數。一個 `bool` 型別的值可以處於兩種可能的狀態（`true` 和 `false`）。因此，要指定一個 `bool` 處於哪個狀態，我們需要 `log2(2) ==> 1` 位元的資訊。一個 `()` 型別的值只能處於一種可能的狀態（`()`）。因此，要指定一個 `()` 處於哪個狀態，我們需要 `log2(1) ==> 0` 位元的資訊。一個 `Never` 型別的值沒有任何可能的狀態。因此，詢問它處於哪個狀態是一個無意義的問題，而我們有 `log2(0) ==> undefined`（或 `-∞`）。沒有表示方式並不成問題，因為安全的程式碼永遠沒有理由也沒有能力處理空型別的資料（因為這樣的資料永遠不可能存在）。在實務上，Rust 目前將空型別視為大小為 0。

  * 處理它們的程式碼永遠不會執行。
    因為不存在任何值可以讓它執行。因此，在作用域中擁有一個 `Never` 值是一個靜態保證，表示某段程式碼永遠不會被執行。

  * 它們代表不會回傳的函式之回傳型別。
    對於一個永遠不回傳的函式，例如 `exit`，它可能回傳的所有值的集合是空集合。也就是說，它可能回傳的所有值的型別就是沒有居民的型別，即 `Never` 或任何與其同構的型別。同樣地，對於永遠不回傳給呼叫者的運算式（如 `break`、`continue` 和 `return`），它們的邏輯型別也是如此。

  * 它們可以被轉換為任何其他型別。
    要指定一個函式 `A -> B`，我們需要為 `A` 中每個可能的引數指定一個 `B` 中的回傳值。例如，一個將 `bool -> T` 轉換的運算式需要為兩個可能的引數 `true` 和 `false` 各指定一個回傳值：

    ```rust
    let foo: &'static str = match x {
      true  => "some_value",
      false => "some_other_value",
    };
    ```

    同樣地，一個將 `() -> T` 轉換的運算式需要指定一個值，即對應於 `()` 的值：

    ```rust
    let foo: &'static str = match x {
      ()  => "some_value",
    };
    ```

    依此模式，要將 `Never -> T` 轉換，我們需要為每個可能的 `Never` 指定一個 `T`。而可能的 `Never` 有零個：

    ```rust
    let foo: &'static str = match x {
    };
    ```

    讀到這裡，你可能會想問「那 `foo` 的值是什麼？」。記住這取決於 `x` 的值。由於 `x` 沒有任何可能的值，這是一個無意義的問題，而且 `x` 的型別為 `Never` 這個事實給了我們一個靜態保證：match 區塊永遠不會被執行。

以下是一些使用 `Never` 的範例程式碼。這是合法的 Rust 程式碼，你今天就可以執行。

```rust
use std::process::exit;

// 我們的空型別
enum Never {}

// 一個具有一般回傳型別的發散函式
fn wrap_exit() -> Never {
    exit(0);
}

// 我們可以使用一個 `Never` 值來發散，而不需要使用 unsafe 程式碼或呼叫
// 任何發散的內部函式
fn diverge_from_never(n: Never) -> ! {
    match n {
    }
}

fn main() {
    let x: Never = wrap_exit();
    // `x` 在作用域中，以下所有程式碼都是死碼（dead code）。

    let y: String = match x {
        // 沒有 match 分支，因為 `Never` 沒有變體
    };

    // 我們仍然可以使用 `y`
    println!("Our string is: {}", y);

    // 我們可以使用 `x` 來發散
    diverge_from_never(x)
}
```

本 RFC 提議允許直接將 `!` 作為型別使用，而不是使用 `Never`（或等價物）來替代。在本 RFC 下，上述程式碼可以更簡潔地寫成：

```rust
use std::process::exit;

fn main() {
    let x: ! = exit(0);
    // `x` 在作用域中，以下所有程式碼都是死碼（dead code）。

    let y: String = match x {
        // 沒有 match 分支，因為 `Never` 沒有變體
    };

    // 我們仍然可以使用 `y`
    println!("Our string is: {}", y);

    // 我們可以使用 `x` 來發散
    x
}
```

那麼為什麼要這樣做？據我所知，主要有 3 個原因：

  * **它從語言中移除了一個多餘的概念，並允許發散函式在泛型程式碼中使用。**

    目前，Rust 的函式可以分為兩種：回傳一般型別的函式，以及使用 `-> !` 語法將自身標記為發散的函式。這種區分是不必要的，意味著後一種函式無法與泛型程式碼良好配合。

    例如：你想在某個期望 `Fn() -> T` 的地方使用一個發散函式

    ```rust
    fn foo() -> !;
    fn call_a_fn<T, F: Fn() -> T>(f: F) -> T;

    call_a_fn(foo) // 錯誤！
    ```

    或者你想使用一個發散函式來實作一個回傳關聯型別的 trait 方法：

    ```rust
    trait Zog {
        type Output
        fn zog() -> Output;
    };

    impl Zog for T {
        type Output = !;                    // 錯誤！
        fn zog() -> ! { panic!("aaah!") };  // 錯誤！
    }
    ```

    這些情況下的變通方法是定義一個像 `Never` 這樣的型別，並用它來代替 `!`。然後你可以定義 `wrap_foo` 和 `unwrap_zog` 函式，類似於前面定義的 `wrap_exit` 和 `diverge_from_never` 函式。如果不需要這種變通方法就好了。

  * **它為整個 Rust 程式碼建立了一個標準的空型別。**

    空型別的用途不僅僅是標記函式為發散。當用於 enum 變體時，它們可以防止該變體被實例化。一個主要的使用情境是：當一個方法需要回傳 `Result<T, E>` 以滿足某個 trait，但我們知道該方法永遠會成功時。

    例如，以下是一個比目前 `libstd` 中更合理的 `String` 的 `FromStr` 實作。

    ```rust
    impl FromStr for String {
        type Err = !;

        fn from_str(s: &str) -> Result<String, !> {
            Ok(String::from(s))
        }
    }
    ```

    這個結果可以被安全地解開為一個 `String`，而不需要使用像 `unreachable!()` 這樣有程式碼異味的東西，這類東西常常掩蓋程式碼中的錯誤。

    ```rust
    let r: Result<String, !> = FromStr::from_str("hello");
    let s = match r {
        Ok(s)   => s,
        Err(e)  => match e {},
    }
    ```

    空型別也可以在需要一個虛擬型別來實作 trait 時使用。因為 `!` 可以被轉換為任何其他型別，它對於任何僅有非靜態方法作為關聯項目的 trait 都有一個平凡的實作。該 impl 只需對每個方法的 self 進行 match 即可。

    範例：

    ```rust
    trait ToSocketAddr {
        fn to_socket_addr(&self) -> IoResult<SocketAddr>;
        fn to_socket_addr_all(&self) -> IoResult<Vec<SocketAddr>>;
    }

    impl ToSocketAddr for ! {
        fn to_socket_addr(&self) -> IoResult<SocketAddr> {
            match self {}
        }

        fn to_socket_addr_all(&self) -> IoResult<Vec<SocketAddr>> {
            match self {}
        }
    }
    ```

    對 `!` 而言，這個 trait 的所有可能實作都是等價的。這是因為任何兩個接受 `!` 引數並回傳相同型別的函式都是等價的——它們對相同的引數回傳相同的結果，且具有相同的效果（因為它們是不可呼叫的）。

    假設有人想用 `None` 來呼叫 `fn foo<T: SomeTrait>(arg: Option<T>)`。他們需要為 `T` 選擇一個型別，才能將 `None::<T>` 作為引數傳遞。然而，可能沒有合理的預設型別可用於 `T`，或者更糟的是，他們手邊可能根本沒有任何實作了 `SomeTrait` 的型別。由於使用者在這種情況下只使用 `None`，`T` 的一個合理選擇是使得 `Option<T>` 只能是 `None` 的型別，也就是說，使用 `!` 會很方便。如果 `!` 有 `SomeTrait` 的平凡實作，那麼 `T` 的選擇就真的無關緊要了，因為這意味著 `foo` 不使用 `T` 的任何關聯型別/生命週期/常數或靜態方法，因此無法區分 `None::<A>` 和 `None::<B>`。有了本 RFC，使用者可以 `impl SomeTrait for !`（如果 `SomeTrait` 的作者還沒這樣做的話）並呼叫 `foo(None::<!>)`。

    目前，`Never` 可以用於上述所有用途。它足夠實用，以至於 @reem 為它寫了一個套件，在[這裡](https://github.com/reem/rust-void)，命名為 `Void`。我也在自己的專案中獨立發明了它，其他人可能也是如此。然而 `!` 可以在邏輯上被擴展以涵蓋上述所有使用情境。這樣做可以標準化這個概念，並防止不同的人以不同的名稱重新實作它。

  * **更好的死碼偵測**

    考慮以下程式碼：

    ```
    let t = std::thread::spawn(|| panic!("nope"));
    t.join().unwrap();
    println!("hello");

    ```
    在本 RFC 下：閉包主體的型別為 `!` 而不是 `()`，`unwrap()` 的型別為 `!`，而 `println!` 將會產生一個死碼警告。目前的 Rust 無法偵測到這類情況。

  * **因為這才是正確的做法。**

    空型別是一個如此基本的概念——鑑於它已經以空 enum 的形式存在——它值得在語言中擁有一個內建的標準形式。例如，`return` 和 `break` 運算式在邏輯上應該被型別化為 `!`，但目前似乎被型別化為 `()`。（編譯器中有些程式碼將 `()` 型別指派給發散運算式，因為它沒有合理的型別可以指派給它們。）這意味著我們可以寫出這樣的東西：

    ```rust
    match break {
      ()  => ...  // 咦？那個 `()` 是從哪來的？
    }
    ```

    但不能寫這個：

    ```rust
    match break {} // 什麼意思，非窮舉模式？
    ```

    這很奇怪，應該被修正。

我懷疑 `!` 尚未被視為標準空型別的原因，僅僅是大多數人對空型別不夠熟悉。用歷史來做個類比：在 C 語言中，`void` 本質上是一個像其他型別一樣的型別。然而它無法在所有型別可以使用的正常位置被使用。這破壞了泛型程式碼（例如 `T foo(); T val = foo()` 其中 `T == void`），並迫使人們使用變通方法，如定義 `struct Void {}` 和包裝回傳 `void` 的函式。

在程式設計的早期，擁有一個不包含資料的型別可能看起來毫無意義。畢竟，擁有一個 `void` 型別的函式引數或一個 `void` 的向量是沒有意義的。所以 `void` 被視為僅僅是用來標示函式不回傳值的特殊語法，導致語言比它需要的更破碎和複雜。

五十年後，Rust 站在數十年經驗的基礎上，決定修正 C 的短視，以空元組 `()` 的形式將 `void` 帶入型別系統。Rust 還引入了餘積型別（coproduct type，以 enum 的形式），允許程式設計師使用無居民型別（如 `Never`）。然而，Rust 也引入了一個用於標示函式永不回傳的特殊語法：`fn() -> !`。這裡的 `!` 本質上是一個像其他型別一樣的型別。然而它無法在所有型別可以使用的正常位置被使用。這破壞了泛型程式碼（例如 `fn() -> T; let val: T = foo()` 其中 `T == !`），並迫使人們使用變通方法，如定義 `enum Never {}` 和包裝回傳 `!` 的函式。

要明確的是，`!` 在任何其他型別能使用的場合都有意義。一個 `!` 函式引數使得函式不可呼叫，一個 `Vec<!>` 是一個永遠不能包含元素的向量，一個 `!` enum 變體使得該變體保證永遠不會出現，依此類推。使用 `!` 函式引數或 `Vec<!>` 可能看起來毫無意義（就像使用 `()` 函式引數或 `Vec<()>` 一樣毫無意義），但這不是禁止它的理由。而泛型程式碼有時需要它。

Rust 已經以空 enum 的形式擁有空型別。任何可以用本 RFC 的 `!` 撰寫的程式碼，都已經可以用 `Never` 替換 `!` 來撰寫（隱式轉型除外，見下文）。所以如果本 RFC 可能對語言造成任何問題（如使其不健全或使編譯器複雜化），這些問題對 `Never` 也已經存在。

同樣值得注意的是，這裡提議的 `!` *不是* Rust 早期曾經存在的底層型別（bottom type）。將 `!` 設為所有型別的子型別會大大增加複雜性，因為它將要求例如 `Vec<!>` 是 `Vec<T>` 的子型別。這個 `!` 僅僅是一個空型別（儘管它可以被轉型為任何其他型別）。

## 詳細設計

在 Rust 中加入型別 `!`。`!` 的行為類似於空 enum，但它可以被隱式轉型為任何其他型別。也就是說，以下程式碼是合法的：

```rust
let r: Result<i32, !> = Ok(23);
let i = match r {
    Ok(i)   => i,
    Err(e)  => e, // e 被轉型為 i32
}
```

隱式轉型對於向後相容性是必要的，這樣像以下的程式碼將繼續可以編譯：

```rust
let i: i32 = match some_bool {
    true  => 23,
    false => panic!("aaah!"), // 一個型別為 `!` 的運算式，被轉型為 `i32`
}

match break {
    ()  => 23,  // 用 `()` 進行配對，強制 match 引數被轉型為 `()` 型別
}
```
這些轉型可以透過讓編譯器為任何型別為 `!` 的運算式指派一個新的、發散的型別變數來實作。

在編譯器中，移除發散函式和收斂函式之間的區分。使用型別系統來進行可達性分析等工作。

允許型別為 `!` 的運算式被明確轉型為任何其他型別（例如 `let x: u32 = break as u32;`）。

為 `!` 加入它可以平凡實作的任何 trait 的實作。為 `Result<T, !>` 和 `Result<!, E>` 加入安全提取內部值的方法。將這些方法命名為類似 `unwrap_nopanic`、`safe_unwrap` 之類的名稱。

## 缺點

需要有人來實作這個。

## 替代方案

  * 不要這樣做。
  * 將 @reem 的 `Void` 型別移入 `libcore`。這將建立一個標準的空型別，並使其可在標準函式庫中使用。如果我們這樣做，將 `Void` 重新命名為其他名稱可能是個好主意（`Never`、`Empty` 和 `Mu` 都有人建議過）。雖然 `Void` 在 Haskell 和 Idris 等語言中有先例，但這個名稱可能會讓來自 C/Java 等背景的人感到困惑，因為 `Void` *不是* `void`，但兩者容易混淆。

## 未解決的問題

`!` 對於任何僅有非靜態方法作為項目的 trait 都有唯一的 impl。如果有一種方法可以自動建立這些 impl 就好了。`!` 是否應該自動滿足任何此類 trait？本 RFC 不會因為解決這個問題而被阻擋，前提是我們願意接受在有問題的程式碼中的向後不相容性——這些程式碼嘗試在發散運算式上呼叫 trait 方法並依賴於 trait 已為 `()` 實作。因此，這個議題已經有了[自己的 RFC](https://github.com/rust-lang/rfcs/pull/1637)。
