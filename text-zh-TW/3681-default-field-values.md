> 本文為 [RFC 3681](https://rust-lang.github.io/rfcs/3681-default-field-values.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`default_field_values`
- 開始日期：2024-08-22
- RFC PR：[rust-lang/rfcs#3681](https://github.com/rust-lang/rfcs/pull/3681)
- 追蹤 Issue：[rust-lang/rust#132162](https://github.com/rust-lang/rust/issues/132162)

## 摘要
[summary]: #summary

允許 `struct` 定義為個別欄位提供預設值，從而允許在初始化器中省略這些欄位。當衍生 `Default` 時，將使用所提供的值。例如：

```rust
#[derive(Default)]
struct Pet {
    name: Option<String>, // impl Default for Pet will use Default::default() for name
    age: i128 = 42, // impl Default for Pet will use the literal 42 for age
}
```

[FUS]: https://doc.rust-lang.org/reference/expressions/struct-expr.html#functional-update-syntax

這些可以透過現有的[函式更新語法][FUS]以下列方式使用，但不需要 `..` 後面的「基底運算式」：

```rust
// Pet { name: Some(""), age: 42 }
let _ = Pet { name: Some(String::new()), .. }
// Compilation error: `name` needs to be specified
let _ = Pet { .. }
```

衍生的 `Default` `impl` 也會使用結構體欄位預設值（如果存在）：

```rust
// Pet { name: None, age: 42 }
let _ = Pet::default();
```

## 動機
[motivation]: #motivation

### 減少樣板程式碼

#### 對於 `struct`

[update-syntax]: https://doc.rust-lang.org/book/ch05-01-defining-structs.html#creating-instances-from-other-instances-with-struct-update-syntax

Rust 允許你使用結構體字面值語法 `Foo { bar: expr, baz: expr }` 建立 `struct` 的實例。要這麼做，`struct` 中的所有欄位都必須被賦予一個值。這使得建立欄位通常接收相同值的大型 `struct` 變得不方便。它也允許你[透過消耗現有值的部分（或全部）欄位來建構相同 `struct` 的新實例][update-syntax]，這可以在 `struct` 衍生 `Default` 時減少雜訊，但在 `struct` 有不可存取的欄位時也是無效的，而且不允許建立某些欄位是必要的 `impl`。

為了解決這些缺點，你可以建立建構函式：

```rust
struct Foo {
    alpha: &'static str,
    beta: bool,
    gamma: i32,
}

impl Foo {
    /// Constructs a `Foo`.
    fn new(alpha: &'static str, gamma: i32) -> Self {
        Self {
            alpha,
            beta: true,
            gamma
        }
    }
}

let foo = Foo::new("Hello", 42);
```

[`process::Command`]: https://doc.rust-lang.org/stable/std/process/struct.Command.html

建構函式的問題是你需要為呼叫者可以提供的每種欄位組合都準備一個。為了解決這個問題，你可以使用建造者模式，例如標準函式庫中的 [`process::Command`]。建造者模式能實現更進階的初始化，但需要額外的樣板程式碼。為了展示差異，我們可以看到語意上微小的變更所造成的戲劇性語法增長：

```rust
// All fields are mandatory
struct Foo {
    alpha: &'static str,
    beta: bool,
    gamma: i32,
}
```

```rust
impl Foo {
    /// Constructs a `Foo`.
    fn new(alpha: &'static str, gamma: i32) -> Self {
        Self {
            alpha,
            beta: true,
            gamma
        }
    }
}
```

```rust
// A builder type that is able to construct a `Foo`, but that will fail at runtime if a field is
// missing.
#[derive(Default)]
struct FooBuilder {
    pub alpha: Option<&'static str>,
    pub beta: Option<bool>,
    pub gamma: Option<i32>,
}

impl FooBuilder {
    fn new() -> Self {
        FooBuilder::default()
    }
    fn set_alpha(&mut self, alpha: &'static str) -> &mut Self {
        self.alpha = Some(alpha);
        self
    }
    fn set_beta(&mut self, beta: &'static str) -> &mut Self {
        self.beta = Some(beta);
        self
    }
    fn set_gamma(&mut self, gamma: &'static str) -> &mut Self {
        self.gamma = Some(gamma);
        self
    }

    fn build(self) -> Foo {
        Foo {
            alpha: self.alpha.unwrap(),
            beta: self.beta.unwrap(),
            gamma: self.gamma.unwrap_or(0),
        }
    }
}
```

```rust
pub struct Foo {
    pub alpha: &'static str,
    pub beta: bool,
    pub gamma: i32,
}

// A builder type that is able to construct a `Foo`, but that will fail at compile time if a field
// is missing.
#[derive(Default)]
pub struct FooBuilder<const A: bool, const B: bool, const G: bool> {
    alpha: Option<&'static str>,
    beta: Option<bool>,
    gamma: Option<i32>,
}

// We provide this `impl` on its own so that `FooBuilder::new()` will work without specifying the
// const parameters.
impl FooBuilder<false, false, false> {
    fn new() -> FooBuilder<false, false, false> {
        FooBuilder::default()
    }
}

// The fields can only be set once. Calling `set_alpha` twice will result in a compilation error.
impl<const B: bool, const G: bool> FooBuilder<false, B, G> {
    fn set_alpha(mut self, alpha: &'static str) -> FooBuilder<true, B, G> {
        self.alpha = Some(alpha);
        unsafe { std::mem::transmute(self) }
    }
}
impl<const A: bool, const G: bool> FooBuilder<A, false, G> {
    fn set_beta(mut self, beta: bool) -> FooBuilder<A, true, G> {
        self.beta = Some(beta);
        unsafe { std::mem::transmute(self) }
    }
}
impl<const A: bool, const B: bool> FooBuilder<A, B, false> {
    fn set_gamma(mut self, gamma: i32) -> FooBuilder<A, B, true> {
        self.gamma = Some(gamma);
        unsafe { std::mem::transmute(self) }
    }
}
// If any field is optional,
impl<const G: bool> FooBuilder<true, true, G> {
    fn build(self) -> Foo { // can only be called if all fields have been set
        Foo {
            alpha: self.alpha.unwrap(),
            beta: self.beta.unwrap(),
            gamma: self.gamma.unwrap_or(0), // This is an optional field with a default.
        }
    }
}

fn main() {
    let _ = FooBuilder::new()
        .set_alpha("")
        .set_beta(false) // If we comment this out, it will no longer compile.
        .set_gamma(42) // If we comment this out, it will still compile.
        .build();
}
```

以上所有情況都可以用結構體欄位預設值來表示，並得到完全相同的結果，但樣板程式碼大幅減少：

```rust
pub struct Foo {
    pub alpha: &'static str,
    pub beta: bool,
    pub gamma: i32 = 0,
}

fn main() {
    let _ = Foo {
        alpha: "",
        beta: false,
        ..
    };
}
```

建造者模式在 Rust 生態系中相當常見，但如上所示，透過 `struct` 欄位預設值，其需求大幅降低。

### 在更多情況下使用 `#[derive(Default)]`

`#[derive(..)]`（「自訂衍生」）機制透過定義程序式*巨集*來運作。因為它們是巨集，所以它們操作的是抽象*語法*，沒有更多的資訊可用。因此，當你對資料型別定義使用 `#[derive(Default)]` 時，如同：

```rust
#[derive(Default)]
struct Foo {
    bar: u8,
    baz: String,
}
```

它只有直接的「文字」定義可用。

因為 Rust 目前沒有語言內建的方式來定義預設值，所以在你不滿意每個欄位型別所提供的自然預設值的情況下，你無法使用 `#[derive(Default)]`。透過擴展 Rust 的語法使得預設值可以被提供，`#[derive(Default)]` 可以在更多情況下使用，從而進一步減少樣板程式碼。新增一個欄位，會將 `struct` 作者所寫的程式碼從單一的 `derive` 行擴展為整個 `Default` `impl`，其冗長程度隨欄位數量線性增長。

#### 不完美的衍生

[perfect derives]: https://smallcultfollowing.com/babysteps/blog/2022/04/12/implied-bounds-and-perfect-derive/

值得注意的是，在 `#[derive(Default)]` 的展糖過程中考慮預設值，可以藉由讓展糖在語法上檢查哪些型別參數對應到沒有預設欄位值的欄位來規避我們缺乏[完美衍生][perfect derives]的問題，因為在展開中它們會使用預設值而非 `Default::default()`。藉由這麼做，使用者可以透過指定與 `Default::default()` 回傳值相同的預設值來規避不必要的約束引入：

```rust
#[derive(Default)]
struct Foo<T> {
    bar: Option<T>,
}
```

之前展開為：

```rust
struct Foo<T> {
    bar: Option<T>,
}
impl<T: Default> Default for Foo<T> {
    fn default() -> Foo<T> {
        Foo {
            bar: Default::default(),
        }
    }
}
```

但我們可以讓以下程式碼：

```rust
#[derive(Default)]
struct Foo<T> {
    bar: Option<T> = None,
}
```

展開為：

```rust
struct Foo<T> {
    bar: Option<T>,
}
impl<T> Default for Foo<T> {
    fn default() -> Foo<T> {
        Foo {
            bar: None,
        }
    }
}
```

### 其他 `#[derive(..)]` 巨集的使用

[`serde`]: https://serde.rs/attributes.html

存在具有或使用預設值概念的自訂衍生巨集。

#### `serde`

例如，[`serde`] crate 提供了 `#[serde(default)]` 屬性，可以用在 `struct` 和欄位上。這會使用欄位或型別的 `Default` 實作。這與欄位預設值配合良好；`serde` 可以繼續依賴 `Default` 實作，在這種情況下本 RFC 促進了欄位預設值的指定；或者它可以直接使用型別定義中提供的預設值。

#### `structopt`

另一個例子是 `structopt` crate，你可以這樣寫：

```rust
#[derive(Debug, StructOpt)]
#[structopt(name = "example", about = "An example of StructOpt usage.")]
struct Opt {
    /// Set speed
    #[structopt(short = "s", long = "speed", default_value_t = 42)]
    speed: f64,
    ...
}
```

透過在語言中擁有預設欄位值，`structopt` 可以讓你這樣寫：

```rust
#[derive(Debug, StructOpt)]
#[structopt(name = "example", about = "An example of StructOpt usage.")]
struct Opt {
    /// Set speed
    #[structopt(short = "s", long = "speed")]
    speed: f64 = 42,
    ...
}
```

#### `derive_builder`

[`derive_builder`]: https://docs.rs/derive_builder/0.7.0/derive_builder/#default-values

第三個例子來自 [`derive_builder`] crate。顧名思義，你可以用它來為你的型別 `#[derive(Builder)]`。範例如下：

```rust
#[derive(Builder, Debug, PartialEq)]
struct Lorem {
    #[builder(default = "42")]
    pub ipsum: u32,
}
```

#### 結論

如同前幾節所示，與其讓衍生 `Default` 更加神奇，透過在語言中允許預設欄位值，使用者空間的自訂衍生巨集可以利用它們。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

### 提供欄位預設值

考慮這樣一個資料型別 (1)：

```rust
pub struct Probability {
    value: f32,
}
```

你想要將預設機率值編碼為 `0.5`；透過本 RFC，你現在可以直接在 `Probability` 的定義處提供這樣的預設值 (2)：

```rust
pub struct Probability {
    value: f32 = 0.5,
}
```

這樣做之後，你現在可以使用結構體初始化器建構 `Probability`，並省略 `value` 以使用預設值 (3)：

```rust
let prob = Probability { .. };
```

### 衍生 `Default`

以前，你可能會改為實作 `Default` 特徵 (4)：

```rust
impl Default for Probability {
    fn default() -> Self {
        Self { value: 0.5 }
    }
}
```

你現在可以將其簡化為 (5)：

```rust
impl Default for Probability {
    fn default() -> Self {
        Self { .. }
    }
}
```

然而，由於你已在 `Probability` 的定義中指定了 `value: f32 = 0.5`，你可以利用它來撰寫更簡潔、更慣用的寫法 (6)：

```rust
#[derive(Default)]
pub struct Probability {
    value: f32 = 0.5,
}
```

這樣做之後，會為你產生一個等同於 (5) 的 `Default` 實作。

### 更多欄位

如同你在[摘要][summary]中所見，你不限於單一欄位，而且不是所有欄位都需要有預設值。相反地，你可以自由混合搭配。以[動機][motivation]中 `LaunchCommand` 的定義為例 (7)：

```rust
struct LaunchCommand {
    cmd: String,
    args: Vec<String> = Vec::new(),
    some_special_setting: Option<FancyConfig> = None,
    setting_most_people_will_ignore: Option<FlyMeToTheMoon> = None,
}
```

你可以省略除 `cmd` 以外的所有欄位 (8)：

```rust
let ls_cmd = LaunchCommand {
    cmd: "ls".to_string(),
    ..
};
```

你也可以選擇覆蓋所提供的預設值 (9)：

```rust
let ls_cmd2 = LaunchCommand {
    cmd: "ls".to_string(),
    args: vec!["-lah".to_string()],
    some_special_setting: make_special_setting(),
    // setting_most_people_will_ignore is still defaulted.
    ..
};
```

### 預設欄位值是 [`const` 上下文][`const` context]

[`const` context]: https://github.com/rust-lang-nursery/reference/blob/66ef5396eccca909536b91cad853f727789c8ebe/src/const_eval.md#const-context

如你在 (7) 中所見，使用了 `Vec::new()`，一個函式呼叫。然而，這假設 `Vec::new` 是一個 *`const fn`*。也就是說，當你提供預設值 `field: Type = value` 時，給定的 `value` 必須是一個*常數運算式*，使其在 [`const` 上下文][`const` context]中有效。因此，你不能寫出像這樣的東西 (10)：

```rust
fn launch_missiles() -> Result<(), LaunchFailure> {
    authenticate()?;
    begin_launch_sequence()?;
    ignite()?;
    Ok(())
}

struct BadFoo {
    bad_field: u8 = {
        launch_missiles().unwrap();
        42
    },
}
```

由於發射飛彈與真實世界互動並在其中產生*副作用*，在 `const` 上下文中不可能這樣做，因為它可能違反確定性編譯。

### 隱私性互動

在結構體更新語法中，當存在基底時所具有的相同隱私性互動在本 RFC 下仍然適用：如果因為私有欄位而無法從另一個基底運算式建構型別，那麼也無法從欄位預設值建構。請參閱[未來可能性][future-privacy]以取得更多背景資訊。

### `#[non_exhaustive]` 互動

[RFC 2008]: https://github.com/rust-lang/rfcs/blob/master/text/2008-non-exhaustive.md#structs-1

[RFC 2008] 引入了 `#[non_exhaustive]` 屬性，可以放在 `struct`、`enum` 和 `enum` 變體上。該 RFC 指出，在 *crate A* 中定義如下的 `struct` (12)：

```rust
#[non_exhaustive]
pub struct Config {
    pub width: u16,
    pub height: u16,
}
```

在不同的 *crate B* 中**不**可能初始化 `Config` (13)：

```rust
let config = Config { width: 640, height: 480 };
```

當附加了 `#[non_exhaustive]` 時這是被禁止的，因為該屬性的目的是允許在不造成破壞性變更的情況下向 `Config` 新增欄位。然而，該 RFC 繼續指出，如果你允許使用 `..` 忽略欄位的可能性，你可以進行模式匹配 (14)：

```rust
let Config { width, height, .. } = config;
```

本 RFC 限制預設欄位值只能用於*未*標註 `#[non_exhaustive]` 的型別，將其與允許時的具體互動細節留作未來關注的開放問題。在沒有額外編譯器支援的情況下支援這一點可能意味著以下程式碼

```rust
#[non_exhaustive]
pub struct Foo;

// another crate
let _ = Foo { .. }; // Currently forbidden
```

將會被*允許*，以違背使用者意圖的方式改變這段程式碼的含義。

針對上述情況，一些替代方案如下：

- 新增一個私有的非預設欄位：
  ```rust
  #[non_exhaustive]
  pub struct Config {
      pub width: u16 = 640,
      pub height: u16 = 480,
      __priv: PhantomData<()>
  }
  ```
  這會禁止以下寫法
  ```rust
  let _ = Config { .. };
  let _ = Config { width: 800, height: 600, .. };
  ```
  代價是強制 API 內部的 `Config` 建構都必須指定 `__priv`。
- 如果允許在當前 crate 外部為私有欄位設定預設值，或者該行為可以由使用者明確設定，那麼以下寫法：
  ```rust
  #[non_exhaustive]
  pub struct Config {
      pub width: u16 = 640,
      pub height: u16 = 480,
      __priv: PhantomData<()> = PhantomData,
  }
  ```
  仍然禁止以下寫法
  ```rust
  let _ = Config { .. };
  let _ = Config { width: 800, height: 600, .. };
  ```
  同時也允許在 API 內部建構 `Config` 時精確使用該語法。

### `enum` 的預設值

賦予欄位預設值的能力不限於 `struct`。`enum` 變體的欄位也可以有預設值 (16)：

```rust
enum Ingredient {
    Tomato {
        color: Color = Color::Red,
        taste: TasteQuality,
    },
    Onion {
        color: Color = Color::Yellow,
    }
}
```

有了這些預設值，你可以像使用 `struct` 一樣初始化 `Ingredient` (17)：

```rust
let sallad_parts = vec![
    Ingredient::Tomato { taste: Yummy, .. },
    Ingredient::Tomato { taste: Delicious, color: Color::Green, },
    Ingredient::Onion { .. },
];
```

注意 `enum` 變體的欄位是公開的，在目前的 Rust 中，無法透過變體上的可見性修飾符來控制。

此外，當 `#[non_exhaustive]` 直接指定在 `enum` 上時，它與預設值以及建構該列舉變體的能力沒有互動。然而，如 [RFC 2008] 所規定，`#[non_exhaustive]` 允許用在變體上。當這種情況發生時，行為與將其附加到具有相同欄位和欄位可見性的 `struct` 時相同。

#### 與 `#[default]` 的互動

[default]: https://github.com/rust-lang/rfcs/pull/3107

今天可以在列舉中指定 [`#[default]` 變體][default]，使其可以 `#[derive(Default)]`。標記了 `#[default]` 的變體在存在時會使用預設欄位。

```rust
#[derive(Default)]
enum Ingredient {
    Tomato {
        color: Color = Color::Red,
        taste: TasteQuality,
    },
    Onion {
        color: Color = Color::Yellow,
    },
    #[default]
    Lettuce {
        color: Color = Color::Green,
    },
}
```

現在編譯器知道 `Ingredient::Lettuce` 應該被視為預設值，並會相應地產生一個適當的 `Default for Ingredient` 實作 (19)：

```rust
impl Default for Ingredient {
    fn default() -> Self {
        Ingredient::Lettuce {
            color: Color::Green,
        }
    }
}
```

### 元組 `struct` 和元組 `enum` 變體的預設值

預設值僅允許用在具名欄位上。不提供用於元組型別如 `struct S(i32)` 或 `enum E { V(i32), }` 的語法。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

### 欄位預設值

#### 文法

設 `struct` 和 `enum` 變體中記錄欄位的文法定義如下（以 `.lyg` 表示法）：

```rust
RecordField = attrs:OuterAttr* vis:Vis? name:IDENT ":" ty:Type;
```

然後，`RecordField` 被改為：

```rust
RecordField = attrs:OuterAttr* vis:Vis? name:IDENT ":" ty:Type { "=" def:Expr }?;
```

進一步地，給定以下運算式文法的部分定義：

```rust
Expr = attrs:OuterAttr* kind:ExprKind;
ExprKind =
  | ...
  | Struct:{ path:Path "{" attrs:InnerAttr* fields:StructExprFieldsAndBase "}" }
  ;

StructExprFieldsAndBase =
  | Fields:{ fields:StructExprField* % "," ","? }
  | Base:{ ".." base:Expr }
  | FieldsAndBase:{ fields:StructExprField+ % "," "," ".." base:Expr }
  ;
StructExprField = attrs:OuterAttr* kind:StructExprFieldKind;
StructExprFieldKind =
  | Shorthand:IDENT
  | Explicit:{ field:FieldName ":" expr:Expr }
  ;
```

規則 `StructExprFieldsAndBase` 擴展為：

```rust
StructExprFieldsAndBase =| FieldsAndDefault:{ fields:StructExprField+ % "," "," ".." };
StructExprFieldsAndBase =| Default:{ ".." }
```

#### 靜態語意

##### 定義預設值

給定一個指定了預設值的 `RecordField`，即：

```rust
RecordField = attrs:OuterAttr* vis:Vis? name:IDENT ":" ty:Type "=" def:Expr;
```

在型別檢查時適用以下所有規則：

1. 運算式 `def` 必須是常數運算式。

2. 運算式 `def` 必須可以強制轉換為型別 `ty`。

3. 當前項目的泛型參數是可存取的
   ```rust
   struct Bar<const A: usize> {
       field: usize = A,
   }
   ```

4. 預設 const 運算式*不*在定義時求值，只在實例化時求值。這意味著以下程式碼不會編譯失敗：
   ```rust
   struct Bar {
       field1: usize = panic!(),
       field2: usize = 42,
   }

   let _ = Bar { field1: 0, .. };
   ```
   話雖如此，可以主動嘗試求值預設值，並在運算式確定總是會失敗的情況下發出 lint（這只有在運算式不參考 `const` 參數時才可能）。

5. `struct` 的參數會正確傳播，這意味著以下是可能的：
   ```rust
   struct Bar<T> {
       field: Vec<T> = Vec::new(),
   }

   let _ = Bar::<i32> { .. };
   ```

當 lint 檢查屬性如 `#[allow(lint_name)]` 放在 `RecordField` 上時，如果 `def` 存在，它也適用於 `def`。

##### 初始化運算式

`Path { fields, .. }` 是 `const` 的，因為預設欄位是從常數初始化的。

### `#[derive(Default)]`

當為一個附加了 `#[derive(Default)]` 的名為 `$s` 的 `struct` 產生 `Default` 實作時，編譯器將省略所有在 `struct` 中提供了預設值的欄位。關聯函式 `default` 應被定義為（其中 `$f_i` 表示 `$s` 的第 `i` 個欄位）：

```rust
fn default() -> Self {
    $s { $f_i: Default::default(), .. }
}
```

## 缺點
[drawbacks]: #drawbacks

增加語言複雜度的一般缺點適用。然而，複雜度增加的程度並不顯著。

特別是，語法 `Foo { .. }` 鏡射了相同且已存在的模式語法。這使得 `Foo { .. }` 的新增在最壞情況下是低成本的，並且可能是零成本的。

確實存在 `Foo { ..Default::default() }` 被允許而 `Foo { .. }` 不被允許的情況，反之亦然。

這個新語法使用起來更符合人體工學，但它要求為每個欄位指定預設值，這可能比在型別上使用 `#[derive(Default)]` 更不符合人體工學。以下兩者幾乎等效，而且欄位越多，冗長程度越高：

```rust
#[derive(Default)]
struct S {
    foo: Option<String>,
    bar: Option<String>,
}
```

```rust
struct S {
    foo: Option<String> = None,
    bar: Option<String> = None,
}
```

當 API 作者想要推動使用者使用新語法（因為 `..` 比 `..Default::default()` 更短）時，或者當一些具有 `impl Default` 型別的欄位是可選的但因為某些欄位是必要的而無法使用 `#[derive(Default)]` 時，這就變得相關了。

主要的複雜性來自引入 `field: Type = expr`。然而，如[先前技術][prior-art]所示，有幾種廣泛使用的語言具有欄位/屬性/實例變數預設值的概念。因此，這個新增是直覺的，其成本被認為是有限的。作為實作細節，`rustc` *已經*解析 `field: Type = expr`，純粹是為了提供適當的診斷錯誤：

```
error: default values on `struct` fields aren't supported
 --> src/lib.rs:2:28
  |
2 |     pub alpha: &'static str = "",
  |                            ^^^^^ help: remove this unsupported default value
```

在考慮 `const` 模式時出現了一個問題。模式 `Foo { .. }` 可以匹配的東西比運算式 `Foo { .. }` 更多，因為模式匹配的是未提及欄位的任何值，但運算式將它們設為特定值。這意味著，使用不穩定的 `inline_const_pat`，分支 `const { Foo { .. } } =>` 匹配的範圍比分支 `Foo { .. } =>` 更小（假設型別為 `struct Foo { a: i32 = 1 }`）。一個緩解方法可能是使用替代語法，如 `...` 或 `..kw#default`。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

除了給定的[動機][motivation]之外，還有一些特定的設計選擇值得更深入的討論，這是本節的目標。

### 提供的關聯項目作為先例

雖然 Rust 對欄位或函式的形式參數不支援預設值，但預設值的概念對 Rust 來說並不陌生。

事實上，可以在 `trait` 定義中為 `fn` 項目提供預設函式體。例如：

```rust
pub trait PartialEq<Rhs: ?Sized = Self> {
    fn eq(&self, other: &Rhs) -> bool;

    fn ne(&self, other: &Rhs) -> bool { // A default body.
        !self.eq(other)
    }
}
```

在特徵中，`const` 項目也可以被賦予預設值。例如：

```rust
trait Foo {
    const BAR: usize = 42; // A default value.
}
```

因此，將 Rust 擴展為具有欄位預設值的概念並不是一個完全陌生的概念。

### 模式匹配遵循建構

[dual]: https://en.wikipedia.org/wiki/Duality_(mathematics)

在數學中有一個概念是某事物是另一個事物的*[對偶][dual]*。寬泛地說，對偶通常是關於反轉某些東西。在 Rust 中，這種反轉的一個例子是運算式和模式。

運算式用於*建構*，模式用於*解構*；雖然這不是普遍成立的，但在 Rust 和其他具有模式匹配的語言中，一個語言設計原則是模式的語法應該盡可能地遵循運算式的語法。

例如：

+ 你可以用 `Foo { field }` 匹配或建構結構體。對於模式，這會使 `field` 可用作綁定；對於運算式，綁定 `field` 將用於建構 `Foo`。

  對於元組結構體，`Foo(x)` 對建構和匹配都有效。

+ 如果你想要更靈活，模式和運算式都允許 `Foo { field: bar }`。

+ 你可以使用 `&x` 來解參考並綁定到 `x`，或者建構對 `x` 的參考。

+ 陣列可以用 `[a, b, c, d]` 建構，同樣的語法也是解構陣列的有效模式。

匹配應遵循建構的原因是它使語言更容易理解；你只需學習運算式語法，然後重用它來反向執行過程。

在某些地方，Rust 在遵守這一原則方面可以做得比目前更好。在這個特定情況下，模式語法 `Foo { a, b: c, .. }` 在運算式語法中沒有對應物。本 RFC 透過允許 `Foo { a, b: c, .. }` 作為運算式語法來矯正這一點；這與運算式語法相同，因此獲得了一致性。

然而，僅使用相同的語法用於運算式是不夠的；語意也必須具有類似的性質才能運作良好。本 RFC 認為確實如此，因為在兩個上下文中，`..` 都表示某些可以部分忽略的事情正在發生：「我正在*解構*/*建構*這個結構體，順帶一提還有一些我不關心的欄位，*讓我們丟棄那些* / *讓我們用預設值填入*」。在某種程度上，使用 `_` 同時表示萬用模式和型別/值佔位符類似於 `..`；在 `_` 的情況下，兩種情況都表示某些不重要的事情正在發生。對於模式，`_` 匹配所有東西且不提供對值的存取；對於型別，佔位符只是一個無約束的推導變數。

### 關於 `const` 上下文

回顧一下，預設值的計算運算式必須是常數。這個限制有很多原因：

+ 如果不強制*確定性*，那麼僅僅寫出以下程式碼片段，條件 `x == y` 就可能失敗：

  ```rust
  let x = Foo { .. };
  let y = Foo { .. };
  ```

  這整體上造成了令人驚訝的行為。

  現在你可能會用一個觀察來反對：如果你把 `Foo { .. }` 替換為 `make_foo()`，那麼讀者從語法形式上就不再知道 `x == y` 是否仍然成立。這確實是真的。然而，在 Rust 中有一個普遍的預期，即函式呼叫可能不會確定性地行為。同時，對於語法形式 `Foo { .. }` 和預設值，整個概念是它們不需要密切關注。

+ 非確定性所凸顯的更廣泛問題類別是*副*作用。這些效果就程式行為而言被冠以*「副」*字首，因為它們發生時不會在型別系統中或更具體地在函式的輸入和輸出中被傳達。

  一般而言，對缺乏副作用的程式進行形式驗證更容易。雖然在使用 Rust 程式設計時，要求通常不是那麼嚴苛和健壯。然而，使純邏輯更容易進行形式驗證的相同屬性也使得*局部推理*更容易。

  [reasoning footprint]: https://blog.rust-lang.org/2017/03/02/lang-ergonomics.html#implicit-vs-explicit

  _透過要求預設欄位值為 `const` 上下文，可以避免全域推理。因此，`Foo { .. }` 的[推理範圍][reasoning footprint]被縮小了。_

+ 透過限制我們使用 `const` 上下文，你可以確信預設字面值具有某種程度的*廉價性*。

  雖然 `const` 運算式構成了一個圖靈完備的語言，因此除了可計算性之外沒有複雜度的限制，但這些運算式在*編譯時*求值。因此，*`const` 運算式在執行時不可能有無限的複雜度*。`const` 運算式最多可以建立巨大的陣列和類似的情況；

  確保 `Foo { .. }` 保持相對廉價因此很重要，因為有一個普遍的預期，即字面值運算式具有小而可預測的執行時間成本，且是容易預測的。這對 Rust 尤其重要，因為這是一個旨在提供高度控制空間和時間以及可預測效能特性的語言。

+ 將預設值限制在 `const` 運算式可以確保如果出現以下情況：

  ```rust
  // Crate A:
  pub struct Foo {
      bar: u8 = const_expr,
  }

  // Crate B:
  const fn baz() -> Foo {
      Foo { .. }
  }
  ```

  那麼 crate A 不能突然且不知不覺地用 `non_const_expr` 替換 `const_expr` 來為 crate B 造成語意版本破壞，因為編譯器會拒絕這樣的變更（見引理 1-2）。因此，強制常數性有助於尊重語意版本。

  注意，如果 Rust 曾經獲得一種機制來聲明函式不會發散，例如：

  ```rust
  nopanic fn foo() -> u8 { 42 } // The weaker variant; more easily attainable.
  total fn bar() -> u8 { 24 } // No divergence, period.
  ```

  那麼同樣的語意版本問題會對那些型別的函式顯現出來。然而，Rust 目前沒有任何這樣的強制機制，而且如果有的話，確保函式是全的通常比確保它是確定性的更困難；因此，雖然這是遺憾的，但這是一個可接受的取捨。

+ 最後，注意 `const fn` 可以變得相當有表達力。例如，可以使用 `loop`、`match`、`let` 陳述式和 `panic!(..)`。另一個未來可能的擴展是記憶體分配。

  因此，常數運算式應該足以滿足大多數表達需求。

### 替代 `Foo { ..Default::default() }`

作為所提議設計的替代方案，一個是明確寫出 `..Default::default()`，另一個是擴展語言使得 `Foo { .. }` 成為 `Foo { ..Default::default() }` 的語法糖。雖然前者的想法不能滿足任何提出的[動機][motivation]，但後者在小程度上可以。

特別是，`Foo { .. }` 作為語法糖略微改善了人體工學。然而，它有一些顯著的問題：

+ 因為它展糖為 `Foo { ..Default::default() }`，所以無法要求該運算式是常數。這帶來了前一節關於預設欄位值應該是 `const` 上下文的所有問題。

+ 沒有辦法實作一個 `Default` 實作，其中使用者在值建構期間需要指定必要欄位。

+ 它對*指定*預設值的人體工學改善為零，只改善了使用它們的部分。可以說，本 RFC 最重要的方面不是語法 `Foo { .. }`，而是為欄位提供預設值的能力。

+ 進一步地，對文件清晰度的改善也失去了。

+ 特徵 `Default` 現在必須成為 `#[lang_item]`。這是整體系統中魔法增加的跡象；與此同時，本提案使所提供的預設值可被其他自訂衍生巨集使用。

因此總結來說，雖然將 `..` 展糖為 `Default::default()` 成本較低，但它也提供了顯著較少的價值，以至於不值得。

### `..` 作為標記的用處

目前設計的一個可能變更是允許透過簡單地寫 `Foo {}` 來填入預設值；換句話說，從運算式中直接省略 `..`。

好處包括：

+ 進一步增強初始化的人體工學。

+ 引入更少的語法。

+ 更符合其他語言處理預設值的方式。

缺點包括：

+ 語法 `Foo { .. }` 不再被引入來補充相同的模式語法。如前所述，解構（和模式匹配）在 Rust 中通常嘗試遵循建構。因此，引入 `Foo { .. }` 在複雜度預算方面本質上是零成本的。它可以說甚至是負成本的。

+ 透過寫 `Foo { .. }`，有明確的指示表明正在使用預設值；這進一步增強了局部推理。

本 RFC 要求使用 `..` 來取得預設欄位，因為它想要繼續允許這樣的工作流程：有意地*不*在結構體字面值運算式中包含 `..`，這樣當使用者新增一個欄位時，他們會在每個使用處得到編譯錯誤——就像目前在模式中不包含 `..` 的結構體模式一樣。

### 具有預設值的具名函式引數

一個經常被請求的功能是具名函式引數。今天，在語言中缺乏這些功能時的設計方法有：

+ 建造者模式
+ 定義一個 `struct`「包物件」，其中設定可選欄位，讓使用者以以下方式呼叫函式：
  `foo(mandatory, Optionals { bar: 42, ..Default::default() })`
+ 提供多個方法：`fn foo(mandatory)` *和* `fn foo_with_bar(mandatory, bar)`

## 先前技術
[prior-art]: #prior-art

本 RFC 的先前版本，其中部分內容被引用到本版本中，存在於 https://github.com/Centril/rfcs/pull/19。

本 RFC 參考了幾年前在 [internals.rust-lang.org 上的冗長討論](https://internals.rust-lang.org/t/pre-pre-rfc-syntactic-sugar-for-default-default/13234/75)。

另一個相同功能的先前 RFC 在 https://github.com/rust-lang/rfcs/pull/1806。

### 其他語言

這些語言的選擇並非詳盡的；而是使用了一些值得注意或典型的範例。

#### Java

在 Java 中，可以將由任意運算式計算的預設值賦給實例變數；例如，你可以寫：

```java
class Main {
    public static void main(String[] args) {
        new Foo();
    }

    public static int make_int() {
        System.out.println("I am making an int!");
        return 42;
    }

    static class Foo {
        private int bar = Main.make_int();
    }
}
```

執行此程式時，JVM 將向 `stdout` 列印以下內容：

```
I am making an int!
```

有兩點值得注意：

1. 可以在計算 `bar` 預設值的運算式中造成任意副作用。此行為與本 RFC 所提議的不同。

2. 即使 `bar` 具有 `private` 可見性，仍然可以建構使用 `bar` 預設值的 `Foo`。這是因為預設值充當預設建構函式 `Foo()` 應如何運作的語法糖。Rust 中沒有建構函式這種東西。然而，Java 的行為在道德上等同於本 RFC，因為字面值具有建構函式般的特性，並且因為本 RFC 也允許在欄位不可見的地方使用私有欄位的預設值。

#### Scala

作為 JVM 語言，Scala 建立在 Java 之上並保留了預設欄位值的概念。例如，你可以寫：

```scala
case class Person(name: String = make_string(), age: Int = 42)

def make_string(): String = {
    System.out.println("foo");
    "bar"
}

var p = new Person(age = 24);
System.out.println(p.name);
```

如預期的，這會向終端列印 `foo`，然後是 `bar`。

#### Kotlin

Kotlin 與 Java 和 Scala 類似；在這裡你也可以使用預設值：

```kotlin
fun make_int(): Int {
    println("foo");
    return 42;
}

class Person(val age: Int = make_int());

fun main() {
    Person();
}
```

與 Java 和 Scala 類似，Kotlin 也允許預設值中的副作用，因為這兩種語言都沒有防止這些效果的手段。

#### C#

另一種具有物件導向預設值的語言是 C#。行為類似於 Java：

```csharp
class Foo {
    int bar = 42;
}
```

#### C++

物件導向家族中的另一種語言是 C++。它也提供如下的預設值：

```cpp
#include <iostream>

int make_int() {
    std::cout << "hello" << std::endl; // As in Java.
    return 42;
}

class Foo {
    private:
        int bar = make_int();
    public:
        int get_bar() {
          return this->bar;
        }
};

int main() {
    Foo x;
    std::cout << x.get_bar() << std::endl;
}
```

在 C++ 中，預設值仍然可以使用，這是因為建構函式。雖然語言有 `constexpr` 來強制在編譯時求值的能力，但如上面的程式碼片段所示，對預設欄位值沒有這樣的要求。

#### Swift

[Swift]: https://docs.swift.org/swift-book/LanguageGuide/Initialization.html

一種更接近 Rust 的語言是 [Swift]，它允許預設值：

```swift
struct Person {
    var age = 42
}
```

這等同於寫：

```swift
struct Person {
    var age: Int
    init() {
        age = 42
    }
}
```

#### Agda

記錄欄位的預設值不是 OO 語言的專利。純的、全的、依值型別的函數式程式語言 Agda 也提供預設值。例如，你可以寫：

```agda
-- | Define the natural numbers inductively:
-- This corresponds to an `enum` in Rust.
data Nat : Set where
    zero : Nat
    suc  : Nat → Nat

-- | Define a record type `Foo` with a field named `bar` typed at `Nat`.
record Foo : Set where
    bar : Nat
    bar = zero -- An optionally provided default value.

myFoo : Foo
myFoo = record {} -- Construct a `Foo`.
```

與 Java 等語言不同，Agda 沒有建構函式的概念。而是 `record {}` 填入預設值。

[strongly normalizing]: https://en.wikipedia.org/wiki/Normalization_property_(abstract_rewriting)

此外，Agda 是一種純的且[強正規化][strongly normalizing]的語言，因此 `record {}` 不可能造成任何副作用甚至發散。然而，由於 Agda 採用了 Haskell 風格的 monadic IO，可以在記錄中儲存 `IO Nat` 值：

```agda
record Foo : Set where
    bar : IO Nat
    bar = do
        putStrLn "hello!"
        pure zero
```

注意這被明確地型別為 `bar : IO Nat`，而且 `record {}` 不會真正執行該動作。要這樣做，你需要取出 `bar` 值並在 `IO` 上下文中執行它。

### 程序式巨集

有許多 crate 在不同程度上提供了用於預設欄位值和相關設施的巨集。

#### `#[derive(Builder)]`

第三個例子來自 [`derive_builder`] crate。顧名思義，你可以用它來為你的型別 `#[derive(Builder)]`。範例如下：

```rust
#[derive(Builder, Debug, PartialEq)]
struct Lorem {
    #[builder(default = "42")]
    pub ipsum: u32,
}
```

在本 RFC 下，程式碼會是

```rust
#[derive(Default, Debug, PartialEq)]
struct Lorem {
    pub ipsum: u32 = 42,
}
```


#### `#[derive(Derivative)]`

[`derivative`]: https://crates.io/crates/derivative

[`derivative`] crate 提供了 `#[derivative(Default)]` 屬性。使用它，你可以寫：

```rust
#[derive(Derivative)]
#[derivative(Default)]
struct RegexOptions {
    #[derivative(Default(value="10 * (1 << 20)"))]
    size_limit: usize,
    #[derivative(Default(value="2 * (1 << 20)"))]
    dfa_size_limit: usize,
    #[derivative(Default(value="true"))]
    unicode: bool,
}

#[derive(Derivative)]
#[derivative(Default)]
enum Foo {
    #[derivative(Default)]
    Bar,
    Baz,
}
```

與本 RFC 風格的等效寫法對比：

```rust
#[derive(Default)]
struct RegexOptions {
    size_limit: usize = 10 * (1 << 20),
    dfa_size_limit: usize = 2 * (1 << 20),
    unicode: bool = true,
}

#[derive(Default)]
enum Foo {
    #[default]
    Bar,
    Baz,
}
```

[perfect-derives]: https://smallcultfollowing.com/babysteps/blog/2022/04/12/implied-bounds-and-perfect-derive/

有幾個方面值得注意：

1. 與本 RFC 中的表示法相比，信噪比較低。大量的語法開銷累積於指定預設值。

2. 運算式需要包裝在字串中，即 `value="2 * (1 << 20)"`。雖然這很靈活並允許嵌入大多數邏輯，但該機制與 IDE 和其他工具配合不佳。語法高亮也失效了，因為高亮器不知道引號中包含的字串是 Rust 程式碼。它也可能是莎士比亞的一首詩。充其量，高亮器可以使用某種啟發式方法。

3. 巨集無法強制嵌入字串中的程式碼是常數運算式。可能可以修復這個問題，但這可能會大幅增加巨集的邏輯。

4. 因為巨集只是自訂了衍生 `Default` 的運作方式，它無法提供語法 `Foo { .. }`、與隱私性互動，也無法為 `enum` 變體提供預設值。

5. 如同本 RFC，`derivative` 允許你為 `enum` 衍生 `Default`。巨集中使用的語法是 `#[derivative(Default)]`，而本 RFC 提供了更符合人體工學且直接的表示法 `#[default]`。

6. 值得肯定的是，巨集提供了 `#[derivative(Default(bound=""))]`，你可以用它來移除不必要的約束以及新增需要的約束。這解決了內建衍生巨集在[當前衍生系統中的缺陷][perfect-derives]。然而，該屬性解決的是一個正交的問題。指定預設值的能力意味著 `derivative` 可以依靠本 RFC 的預設值語法。移除或新增約束的機制可以保持不變。類似的機制也可以新增到語言本身。

#### `#[derive(SmartDefault)]`

[`smart-default`]: https://crates.io/crates/smart-default

[`smart-default`] 提供了 `#[derive(SmartDefault)]` 自訂衍生巨集。它的功能類似於 `derivative`，但專門用於 `Default` 特徵。使用它，你可以寫：


```rust
#[derive(SmartDefault)]
struct RegexOptions {
    #[default = "10 * (1 << 20)"]
    size_limit: usize,
    #[default = "2 * (1 << 20)"]
    dfa_size_limit: usize,
    #[default = true]
    unicode: bool,
}

#[derive(SmartDefault)]
enum Foo {
    #[default]
    Bar,
    Baz,
}
```

+ 與本 RFC 的表示法相比，信噪比仍然較高。前面提到的 `derivative` crate 將 Rust 程式碼嵌入字串的問題也持續存在。

+ 關於 `derivative` 的第 2-4 點也適用於 `smart-default`。

+ 相同的語法 `#[default]` 被 `smart-default` 和本 RFC 同時使用。雖然看起來本 RFC 可能受到了 `smart-default` 的啟發，但事實並非如此。相反地，本 RFC 的作者獨立提出了這個表示法。這暗示該表示法是直覺的，且是一個可靠的設計選擇。

+ 即使正在衍生的是 `SmartDefault`，也不存在 `SmartDefault` 特徵。這之所以行得通，是因為 `#[proc_macro_derive(SmartDefault)]` 實際上不綁定到任何特徵。`#[derive(Serialize)]` 指向與巨集同名的特徵，從語言的靜態語意角度來看完全是巧合。

  然而，對於不知道這一點的使用者來說，`SmartDefault` 應該為 `Default` 特徵衍生，可能看起來很奇怪。

#### `#[derive(new)]`

[`derive-new`]: https://crates.io/crates/derive-new

[`derive-new`] crate 提供了 `#[derive(new)]` 自訂衍生巨集。與前面兩個程序式巨集 crate 不同，`derive-new` 不提供 `Default` 的實作。相反地，該巨集促進了 `MyType::new` 建構函式的產生。

例如，你可以寫：

```rust
#[derive(new)]
struct Foo {
    x: bool,
    #[new(value = "42")]
    y: i32,
    #[new(default)]
    z: Vec<String>,
}

Foo::new(true);

#[derive(new)]
enum Enum {
    FirstVariant,
    SecondVariant(bool, #[new(default)] u8),
    ThirdVariant { x: i32, #[new(value = "vec![1]")] y: Vec<u8> }
}

Enum::new_first_variant();
Enum::new_second_variant(true);
Enum::new_third_variant(42);
```

注意 `#[new(value = "vec![1]")`、`#[new(value = "42")]` 和 `#[new(default)]` 是如何用來提供值的，這些值隨後從各自產生的建構函式中被省略。

如果你盡可能地將上面的程式碼片段轉寫為本 RFC 提議的系統，你會得到：

```rust
struct Foo {
    x: bool,
    y: i32 = 42,
    z: Vec<String> = <_>::default(),
    //               --------------
    //               note: assuming some `impl const Default { .. }` mechanism.
}

Foo { x: true };

enum Enum {
    FirstVariant,
    SecondVariant(bool, u8), // See future possibilities.
    ThirdVariant { x: i32, y: Vec<u8> = vec![1] }
}

Enum::FirstVariant;
Enum::SecondVariant(true, 0);
Enum::ThirdVariant { x: 42 };
```

相對於 `#[derive(new)]`，主要好處是：

+ 不需要將程式碼包裝在字串中，如前幾節所述。
+ 使用的預設值可以混合搭配；請求所有預設值或只請求其中一些都可以。

建構函式 `new_first_variant(..)` 不會為你提供。然而，應該可以調整 `#[derive(new)]` 來與本 RFC 互動，以便在需要時重新獲得建構函式。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

### `#[non_exhaustive]`
1. 關於 `#[non_exhaustive]` 的正確互動是什麼？

   特別是，如果給定以下定義：

   ```rust
   #[non_exhaustive]
   pub struct Config {
       pub height: u32,
       pub width: u32,
   }
   ```

   如果允許建構沒有預設欄位值的型別（以支援語意版本變更），則可以像這樣建構 `Config`：

   ```rust
   let config = Config { width: 640, height: 480, .. };
   ```

   那麼向 `Config` 新增欄位只有在該欄位被提供預設值時才能進行。

   這種安排，雖然減少了 `#[non_exhaustive]` 的用處，但使語言的規則集更簡單、更一致，也簡化了型別檢查，因為在檢查 `Foo { fields, .. }` 運算式時完全忽略 `#[non_exhaustive]`。

   作為替代方案，希望上述語意的使用者可以從其型別中省略 `#[non_exhaustive]`，並改為新增一個具有 ZST 的私有預設欄位，前提是允許建構具有私有欄位的結構體。如果不允許，那麼該屬性仍然是相關且必要的，用來控制接受的程式碼以強制使用 `..`。

### `enum` 變體

[RFC-3683]: https://github.com/rust-lang/rfcs/pull/3683

目前 `#[derive(Default)]` 只支援單元 `enum` 變體。在本 RFC 中，我們提議在結構體 `enum` 變體上支援 `..`。保持與 `struct` 的對稱性並在它們上支援 `#[derive(Default)]` 會很好，但並非絕對必要。[RFC-3683] 提議了該支援。這兩個功能在技術上是正交的，但配合使用效果很好。

## 未來可能性
[future-possibilities]: #future-possibilities

### `#[non_exhaustive]` 互動

本 RFC 不允許混合使用預設欄位值和 `#[non_exhaustive]`，因為它與允許建構具有私有欄位的結構體字面值的互動：

```rust
#[non_exhaustive]
pub struct Foo {
    bar: i32 = 42,
}

// another crate
let _ = Foo { .. }; // Currently forbidden, but would be allowed by this RFC without the attribute
```

有幾個選項：

 - 允許 `#[non_exhaustive]` 但在存在不可存取的具有預設值的欄位時拒絕建構結構體字面值的能力
 - 同時禁止 `#[non_exhaustive]` 和建構具有私有欄位的結構體字面值，以便在未來某個時候解決互動問題，因為*啟用*任一能力是向後相容的變更，嚴格地允許更多程式碼運作
 - 有額外的規則來規定互動是什麼，例如允許建構具有私有欄位的結構體字面值，*只要*該型別沒有標註 `#[non_exhaustive]`
 - 擴展 `#[non_exhaustive]` 的引數以指定所需的行為
 - 變更 `#[non_exhaustive]` 的預設行為，並允許設定它的含義變更

我提議採用預設欄位值功能的最大限制版本，並允許未來實驗這些選項中哪一個最適合語言。

以下也需要被規定：

```rust
#[non_exhaustive]
pub struct Foo;

// another crate
let _ = Foo { .. }; // Currently forbidden
```

### 隱私性：建構具有私有預設欄位的 `struct`

[future-privacy]: #future-privacy

[RFC-0736]: https://github.com/rust-lang/rfcs/blob/master/text/0736-privacy-respecting-fru.md

在本 RFC 中，我們不提議對正常可見性規則進行任何變更：建構具有預設欄位的 `struct` 需要這些欄位在該作用域中可見。

讓我們考慮一個涉及此的情境：

```rust
pub mod foo {
    pub struct Alpha {
        beta: u8 = 42,
        gamma: bool = true,
    }
}

mod bar {
    fn baz() {
        let x = Alpha { .. };
    }
}
```

儘管 `foo::bar` 與 `foo::Alpha` 在不同的模組中，且 `beta` 和 `gamma` 對 `foo::bar` 來說是私有的，Rust 編譯器可以接受上面的程式碼片段。這是合法的，因為當 `Alpha { .. }` 展開為 `Alpha { beta: 42, gamma: true }` 時，欄位 `beta` 和 `gamma` 可以在 `foo::Alpha` 的*定義處*的上下文中被考慮，而不是 `bar::baz` 的定義處。

透過允許上面的程式碼片段，你能夠更符合人體工學地用 `Foo { .. }` 建構型別的預設值。由於 `beta` 中的函式無法存取 `field` 的值，值 `42` 或任何其他值始終對 `alpha` 保持私有。因此，隱私性以及進而的健全性得到了保證。

這曾經是[函式記錄更新語法在 [RFC-0736] *之前*的行為，我們之前允許使用來自基底運算式的值建構具有私有欄位的值。

如果使用者希望阻止其他模組用 `Foo { .. }` 建構 `Foo`，他們可以新增或保留一個沒有預設值的私有欄位，或者新增（目前）`#[non_exhaustive]`，因為在本 RFC 下不允許混合使用這兩個功能。這很重要的情況包括 `Foo` 是某種資源的權杖，而偽造 `Foo` 可能證明是危險的或更糟的不健全。然而，這與不小心新增 `#[derive(Default)]` 沒有什麼不同。

在本 RFC 穩定後變更此行為確實存在潛在的陷阱：如果 API 作者依賴預設欄位的隱私性來使型別在其定義 crate 外部不可建構，那麼此變更會導致 API 不再正確，需要新增一個非預設的私有欄位來保持其先前的行為。如果我們要進行此變更，我們可以在所有預設值都是私有的情況下發出 lint，這可以透過新增另一個非預設的私有欄位來消除。

另一個替代方案是以可選擇加入的方式允許此新行為，例如使用屬性或項目修飾符：

```rust
pub mod foo {
    #[allow_private_defaults(gamma)]
    pub struct Alpha {
        beta: u8 = 42,
        gamma: bool = true,
    }
}
```

```rust
pub mod foo {
    struct Alpha {
        pub(default) beta: u8 = 42,
        pub(default) gamma: bool = true,
    }
}
```

此外，此隱私性行為與 `#[non_exhaustive]` 之間的互動是困難的，需要額外的討論。

### 「空」型別和沒有預設欄位值的型別

在本 RFC 下，以下程式碼並未被明確規定：

```rust
pub struct Foo;

let _ = Foo { .. }; // should be denied
```

我提議至少在初始階段禁止這一點。`..` 只能在至少有一個預設欄位時使用。我們未來可能想要變更此規則，但要小心它如何與 `#[non_exhaustive]` 互動，因為它可能會意外地允許不打算在給定 crate 外部建構的型別突然變得可建構。

一個替代方案是提供一個明確的可選擇加入屬性，以允許使用預設欄位值，即使該型別目前沒有任何預設欄位：

```rust
#[allow(default_field_construction)]
pub struct Foo;

let _ = Foo { .. }; // ok
```

### 在結構體字面值中使用 `_`

在模式中，目前可以使用 `field: _` 來明確忽略單一具名欄位，以便在明確向型別新增欄位時在模式使用處強制產生編譯錯誤。可以設想一種需求，允許在建構期間使用相同的語法，作為設定給定預設值的明確運算式，但如果向型別新增了欄位仍然會編譯失敗：

```rust
struct Foo {
    bar: i32 = 42,
}

let _ = Foo {
    bar: _,
};
```

### 元組結構體和元組變體

雖然可以，但本提案不提供為元組結構體/變體欄位指定預設值的方式。例如，你不能寫：

```rust
#[derive(Default)]
struct Alpha(u8 = 42, bool = true);

#[derive(Default)]
enum Ingredient {
    Tomato(TasteQuality, Color = Color::Red),
    Lettuce,
}
```

雖然可以為這些位置欄位定義良好的語意，但存在一些棘手的設計選擇；特別是：

+ 不清楚是否應該允許以下寫法：

  ```rust
  #[derive(Default)]
  struct Beta(&'static str = "hello", bool);
  ```

  特別是，具有預設值的欄位不在結構體的末尾。可以施加限制來強制這一點。然而，也有用的是允許上面的 `Beta` 定義，以便 `#[derive(Default)]` 可以利用 `"hello"`。

+ 語法 `Alpha(..)` 作為運算式已經有含義。即，它是 `Alpha(RangeFull)` 的語法糖。因此不幸的是，這個語法不能用來表示 `Alpha(42, true)`。在較新的版次中，語法 `Alpha(...)`（三個點）可以用來填入預設值。這表面上意味著也要新增模式語法 `Alpha(...)`。

+ 如前一節所述，`_` 也可以在 `struct` 字面值中被允許。如果是這樣，那麼它們也會在元組字面值中被允許，讓我們可以用 `Beta(_, true)` 使用先前程式碼片段中的 `struct`。

基於這些原因，位置欄位的預設值不包含在本 RFC 中，而是留作可能的未來擴展。

### 與結構化記錄的整合

[RFC 2584]: https://github.com/rust-lang/rfcs/pull/2584

在 [RFC 2584] 中提議了結構化記錄。這些記錄像元組一樣是結構化的，但具有具名欄位。例如，你可以寫：

```rust
let color = { red: 255u8, green: 100u8, blue: 70u8 };
```

其型別為：

```rust
{ red: u8, green: u8, blue: u8 }
```

這些可以進一步用來模擬具名引數。例如：

```rust
fn open_window(config: { height: u32, width: u32 }) {
    // logic...
}

open_window({ height: 720, width: 1280 });
```

由於本提案引入了欄位預設值，與結構化記錄的自然結合是允許它們有預設值。例如：

```rust
fn open_window(config: { height: u32 = 1080, width: u32 = 1920 }) {
    // logic...
}
```

一個強制轉換可以讓你寫：

```rust
open_window({ .. });
```

這可以被解釋為 `open_window({ RangeFull })`，見前一節的討論...或者可以允許 `open_window(_)` 作為一般值推導，其中 `_` 是類似於 `_` 作為型別運算式佔位符的佔位符運算式（即一個新鮮的、無約束的統一變數）。

如果你想覆蓋一個預設值，你可以寫：

```rust
open_window({ height: 720, });
```

注意，用於在結構化記錄中賦予欄位預設值的語法屬於型別文法；換句話說，以下將是合法的：

```rust
type RGB = { red: u8 = 0, green: u8 = 0, blue: u8 = 0 };

let color: RGB = { red: 255, };
```

由於結構化記錄尚未在語言中，弄清楚如何將本 RFC 擴展到它們的設計留作未來可能的工作。


### 與結構體字面值型別推導的整合

另一個常見的請求功能是引入結構體字面值型別推導，以省略 ADT 字面值名稱的形式（當它可以從上下文推斷時）。這有時被提議作為結構化記錄的替代或補充。這將允許人們寫 `foo(_ { bar: 42 })`，其中函式引數型別從 `foo` 定義中推導。結構體字面值型別推導加上預設結構體欄位也會允許人們撰寫在呼叫時「感覺像」具名函式引數的 API，儘管在定義時並非如此。

```rust
struct Config {
    height: u32 = 1080,
    width: u32 = 1920,
}
fn open_window(config: Config) {
    // logic...
}

open_window(_ { width: 800, .. });
```

### 從型別存取預設值

如果將預設欄位值概念化為以下方式：

```rust
struct Config {
    height: u32 = Self::HEIGHT,
    width: u32 = Self::WIDTH,
}

impl Config {
    const HEIGHT: u32 = 1080,
    const WIDTH: u32 = 1920,
}
```

那麼應該可以在*不*建構 `Config` 的情況下，透過寫 `Config::HEIGHT` 來存取這些預設值的值。我不認為應該這樣做或推進這一點，但本 RFC 中沒有任何東西排除*某種*在未來存取這些值的機制。根據本 RFC 的寫法，這些值可以透過實例化 `Config { .. }.height` 來存取，只要 `height` 在當前作用域中可見。

注意*相反*的方向是被支援的，寫那段程式碼可以編譯，所以任何想要在型別上公開這些 `const` 值的 API 作者可以：

```rust
struct Config {
    height: u32 = Config::HEIGHT,
    width: u32 = Config::WIDTH,
}

impl Config {
    const HEIGHT: u32 = 1080,
    const WIDTH: u32 = 1920,
}
```
### 非常數值

[strong reasons]: #on-const-contexts

雖然有[充分的理由][strong reasons]將預設值限制在 const 值，但也可以允許非 const 值，可能是被允許但會被 lint 警告。可以在未來擴展被接受的值的種類。

值得注意的是，`Default` 實作目前不是 `~const`，但那是透過在適當時使它們成為 `~const` 來解決的事情。

### 當 `#[derive(Default)]` 可以使用時對明確 `impl Default` 進行 lint

作為未來的改進，我們可以推動實作者利用該功能以減少冗長程度，但需要注意不要過於煩人，特別是對於有 MSRV 限制而無法使用此功能的 crate。這可以是一個版次 lint，這將簡化實作。
