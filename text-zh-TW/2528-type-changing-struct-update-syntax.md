> 本文為 [RFC 2528](https://rust-lang.github.io/rfcs/2528-type-changing-struct-update-syntax.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`type_changing_struct_update_syntax`
- 開始日期：2018-08-22
- RFC PR：https://github.com/rust-lang/rfcs/pull/2528
- Rust Issue：https://github.com/rust-lang/rust/issues/86555

## 摘要
[summary]: #summary

擴展 struct 更新語法（又稱 functional record update（FRU））以支援因泛型型別或生命週期參數不同而具有不同型別的*同一個* struct 的實例。型別不同的欄位必須在 struct 建構式中明確列出，但名稱相同且型別相同的欄位可以透過 struct 更新語法來移動。

這將使以下情形成為可能。在此範例中，`base` 和 `updated` 都是 `Foo` 的實例，但因為泛型參數 `T` 不同而具有不同的型別。`field2` 可以使用 struct 更新語法，因為它在 `base` 和 `updated` 中都具有相同的型別 `i32`：

```rust
struct Foo<T, U> {
    field1: T,
    field2: U,
}

let base: Foo<String, i32> = Foo {
    field1: String::from("hello"),
    field2: 1234,
};
let updated: Foo<f64, i32> = Foo {
    field1: 3.14,
    ..base
};
```

## 動機
[motivation]: #motivation

在目前的 Rust 中，struct 更新語法是一種方便的方式，可以從基礎實例中變更少量欄位，只要更新後的實例是基礎實例的子型別（亦即除了生命週期之外完全*相同*的型別）。然而，這個限制過於嚴格。在 Rust 中，實作型別檢查狀態機的常見模式是將狀態作為泛型型別參數來處理。例如：

```rust
struct Machine<S> {
    state: S,
    common_field1: &'static str,
    common_field2: i32,
}

struct State1;
struct State2;

impl Machine<State1> {
    fn into_state2(self) -> Machine<State2> {
        // 執行某些操作
        Machine {
            state: State2,
            common_field1: self.common_field1,
            common_field2: self.common_field2,
        }
    }
}
```

如果能夠寫成以下形式將會方便得多

```rust
Machine {
    state: State2,
    ..self
}
```

而不是

```rust
Machine {
    state: State2,
    common_field1: self.common_field1,
    common_field2: self.common_field2,
}
```

但這在目前的 Rust 中是不可能的，因為 `Machine<State1>` 和 `Machine<State2>` 是不同的型別，儘管它們都是 `Machine` struct。

## 教學層級說明
[guide-level-explanation]: #guide-level-explanation

建立一個 struct 的新實例，使用舊實例的大部分值但變更其中一些，這在實務上經常很有用。你可以使用 struct 更新語法來做到這一點。

考慮一個 `User` 型別，它可以處於 `LoggedIn` 狀態或 `LoggedOut` 狀態，並且有一些額外的欄位描述使用者的屬性。

```rust
struct User<S> {
    state: S,
    email: String,
    username: String,
}

struct LoggedIn;
struct LoggedOut;
```

假設我們有一個已登出的使用者：

```rust
let logged_out = User {
    state: LoggedOut,
    email: String::from("ferris@example.com"),
    username: String::from("ferris"),
};
```

此範例展示了如何在不使用更新語法的情況下建立一個名為 `logged_in` 的新 `User` 實例。我們為 `state` 設定一個新值，但從 `logged_out` 移動其他欄位的值。

```rust
let logged_in = User {
    state: LoggedIn,
    email: logged_out.email,
    username: logged_out.username,
};
```

使用 struct 更新語法，我們可以更簡潔地達到相同的效果，如下所示。`..` 語法指定未明確設定的其餘欄位應從基礎實例的欄位中移動。

```rust
let logged_in = User {
    state: LoggedIn,
    ..logged_out
};
```

注意，`..` 後面的是一個*運算式*；它不一定只是一個現有實例的識別符。例如，將 struct 更新語法與 `..Default::default()` 搭配使用，從預設值覆寫少數欄位值，這在實務上經常很有用。

Struct 更新語法允許用於*同一個* struct（範例中的 `User`）的實例，即使它們因為泛型型別或生命週期參數而具有不同的型別（範例中的 `User<LoggedOut>` 和 `User<LoggedIn>`）。然而，更新後實例中未明確列出的欄位（亦即那些透過 `..` 語法移動的欄位）的型別必須是基礎實例中對應欄位的子型別，並且所有欄位都必須是可見的（[RFC 736]）。換句話說，明確列出的欄位型別可以變更，例如範例中的 `state` 欄位，但未明確列出的欄位，例如範例中的 `email` 和 `username` 欄位，必須保持相同（模子型別關係）。

現有的 Rust 程式設計師可以將此 RFC 理解為將 struct 更新語法擴展到某些欄位型別發生變更的情況，只要這些欄位在 struct 建構式中被明確列出。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

Struct 更新語法現在允許用於*同一個* struct 的實例，即使基礎實例和更新後實例的泛型型別參數或生命週期不同。必須滿足以下條件：

1. 基礎實例和更新後實例屬於同一個 struct。

2. 更新後實例中每個被移動欄位（亦即每個未明確列出的欄位）的型別必須是基礎實例中對應欄位型別的子型別。

3. 所有欄位在更新位置必須是可見的（[RFC 736]）。

Struct 更新語法如下：

```rust
$struct_name:path {
    $($field_name:ident: $field_value:expr,)*
    ..$base_instance:expr
}
```

Struct 更新語法直接等同於明確列出所有欄位，型別推導可能是例外。例如，上一節中的寫法

```rust
let logged_in = User {
    state: LoggedIn,
    ..logged_out
};
```

直接等同於

```rust
let logged_in = User {
    state: LoggedIn,
    email: logged_out.email,
    username: logged_out.username,
};
```

但型別推導方面可能有所不同。

## 缺點
[drawbacks]: #drawbacks

在選擇型別推導策略時需要進行權衡，因為在 struct 更新語法中，基礎實例和更新後實例的欄位型別不再必然相同。請參閱[未解決問題](#unresolved-questions)中的*型別推導*章節。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

此提案是一個相對較小的使用者層面泛化，在某些情況下顯著改善了語言的人因工程。

### 進一步泛化

此提案維持了基礎實例和更新後實例的型別必須是同一個 struct 的限制。Struct 更新語法可以透過取消此限制來進一步泛化，使得唯一剩餘的限制是被移動的欄位名稱和型別必須匹配。例如，以下寫法可以被允許：

```rust
struct Foo {
    field1: &'static str,
    field2: i32,
}

struct Bar {
    field1: f64,
    field2: i32,
}

let foo = Foo { field1: "hi", field2: 1 };
let bar = Bar { field1: 3.14, ..foo };
```

雖然這在某些情況下會很方便，但它使欄位名稱成為 crate API 中更重要的一部分。這也可能被認為過於隱式。

此 RFC 中的提案並不排除未來在需要時進行這種進一步泛化。進一步泛化可以以與此 RFC 向後相容的方式實作。因此，此 RFC 中提出的保守方案是一個良好的第一步。在社群對此提案有了實際經驗之後，未來可以考慮進一步泛化。

### 維持現有行為

如果我們決定維持現有行為，我們實質上是在鼓勵使用者用執行期檢查來處理更多邏輯，以便他們可以使用簡潔的 struct 更新語法，而不是因型別變更而需要的冗長語法。透過實作此 RFC，我們改善了使用型別系統在編譯期強制約束的人因工程。

## 先例
[prior-art]: #prior-art

OCaml 和 Haskell 允許透過 functional record update 語法來變更泛型參數的型別，與此 RFC 相同。

* OCaml：

  ```ocaml
  # type 'a foo = { a: 'a; b: int };;
  type 'a foo = { a : 'a; b : int; }
  # let x: int foo = { a = 5; b = 6 };;
  val x : int foo = {a = 5; b = 6}
  # let y: float foo = { x with a = 3.14 };;
  val y : float foo = {a = 3.14; b = 6}
  ```

* Haskell：

  ```haskell
  Prelude> data Foo a = Foo { a :: a, b :: Int }
  Prelude> x = Foo { a = 5, b = 6 }
  Prelude> :type x
  x :: Num a => Foo a
  Prelude> y = x { a = 3.14 }
  Prelude> :type y
  y :: Fractional a => Foo a
  ```

與此 RFC 相同，OCaml 不允許前述的進一步泛化：

```ocaml
# type foo = { a: int; b: int };;
type foo = { a : int; b : int; }
# type bar = { a: int; b: int };;
type bar = { a : int; b : int; }
# let x: foo = { a = 5; b = 6 };;
val x : foo = {a = 5; b = 6}
# let y: bar = { x with a = 7 };;
File "", line 1, characters 15-16:
Error: This expression has type foo but an expression was expected of type
         bar
```

## 未解決問題
[unresolved-questions]: #unresolved-questions

### 型別推導

最佳的型別推導策略是什麼？在目前的 Rust 中，明確列出的欄位在基礎實例和更新後實例中的型別始終相同。透過此 RFC，明確列出的欄位在基礎實例和更新後實例之間的型別可以不同。與目前的 Rust 相比，這減少了型別推導的某些約束。在推導型別的向後相容性、型別推導中的 `i32`/`f64` 回退機制，以及所選策略的概念簡潔性方面，需要做出選擇。

### 進一步泛化

是否應該進一步泛化 struct 更新語法，忽略 struct 型別而僅考慮欄位名稱和欄位型別？此問題可以在使用者對此 RFC 的變更有了實際經驗之後再回答。進一步泛化可以以向後相容的方式實作。

[RFC 736]: https://github.com/rust-lang/rfcs/blob/master/text/0736-privacy-respecting-fru.md
