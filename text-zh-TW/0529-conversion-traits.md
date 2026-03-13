> 本文為 [RFC 0529](https://rust-lang.github.io/rfcs/0529-conversion-traits.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: convert
- Start Date: 2014-11-21
- RFC PR: [rust-lang/rfcs#529](https://github.com/rust-lang/rfcs/pull/529)
- Rust Issue: [rust-lang/rust#23567](https://github.com/rust-lang/rust/issues/23567)

## 摘要

本 RFC 提議數個新的*泛型轉換*特徵。動機是消除僅用於泛型約束的臨時轉換特徵（如 `FromStr`、`AsSlice`、`ToSocketAddr`、`FromError`）的需求。除了減少特徵的激增之外，集中化這些特徵也有助於生態系統避免在型別下游定義不相容的臨時轉換特徵。同時也為未來基於轉換的語法糖重載功能預做準備。

## 動機

泛型轉換特徵的想法[不時](https://github.com/rust-lang/rust/issues/7080)[被](http://discuss.rust-lang.org/t/pre-rfc-add-a-coerce-trait-to-get-rid-of-the-as-slice-calls/415)[提出](http://discuss.rust-lang.org/t/pre-rfc-remove-fromerror-trait-add-from-trait/783/3)，而現在有了多重分派，它們可以運作得相當好。鑑於它們能解決的問題（如下所述），值得加以考慮，而且*現在*就該考慮，因為它們將會取代 `std` 中若干臨時轉換特徵（以及更多正在規劃中的特徵）。

### 問題一：基於轉換的重載

Rust 目前不支援任意的隱式轉換——這有一些充分的理由。然而，有時從人體工學的角度來看，允許單一函式基於轉換進行*顯式*重載是很重要的。

例如，[最近提議的路徑 API](https://github.com/rust-lang/rfcs/pull/474) 引入了 `AsPath` 特徵，使各種路徑操作更加便利：

```rust
pub trait AsPath {
    fn as_path(&self) -> &Path;
}

impl Path {
    ...

    pub fn join<P: AsPath>(&self, path: &P) -> PathBuf { ... }
}
```

特別的想法是，給定一個路徑，你可以直接使用字串字面值來做 join。也就是：

```rust
// 寫這樣：
let new_path = my_path.join("fixed_subdir_name");

// 而不是這樣：
let new_path = my_path.join(Path::new("fixed_subdir_name"));
```

每次需要這樣的重載就必須引入新的臨時特徵，這是很可惜的。而且因為這些特徵是臨時的，也無法對轉換本身進行泛型程式設計。

### 問題二：重複且不相容的轉換特徵

還有一個更微妙的問題加劇了上述情況：如果路徑 API 的作者忽略為其核心型別提供像 `AsPath` 這樣的特徵，但下游 crate 又想對這些轉換進行重載，這些下游 crate 可能各自引入自己的轉換特徵，而這些特徵之間將互不相容。

擁有標準的泛型轉換特徵可以減少特徵的總數，同時也確保所有 Rust 程式庫在討論轉換時有一致的方式。

### 非目標

在考慮泛型轉換特徵的設計時，很容易會想嘗試取消*所有*臨時轉換方法。也就是用單一方法 `to::<String>` 和 `to::<Vec<u8>>` 來取代像 `to_string` 和 `to_vec` 這樣的方法。

不幸的是，這種方式帶來了幾個人體工學上的缺點：

* 所需的 `::< _ >` 語法相當不友善。像 `to<String>` 這樣會好得多，但考慮到目前的語法規則，這不太可能實現。

* 設計允許這種用法的特徵出乎意料地微妙——它實際上需要每種泛型轉換型別*兩個特徵*，並透過 blanket `impl` 將一個映射到另一個。對 Rust 中*所有轉換*都有如此複雜度似乎是不可行的。

* 可發現性會有所下降。瀏覽方法列表看到 `to_string` 比起必須查閱某個特徵的 `impl`（尤其是考慮到上述的特徵複雜度）更容易理解（特別是對新手而言）。

儘管如此，這是一個嚴肅的替代方案，將在下方更詳細地闡述，值得社群討論。

## 詳細設計

### 基本設計

設計相當簡單，雖然可能不像預期的那麼簡單：我們總共引入*四個*特徵：

```rust
trait AsRef<T: ?Sized> {
    fn as_ref(&self) -> &T;
}

trait AsMut<T: ?Sized> {
    fn as_mut(&mut self) -> &mut T;
}

trait Into<T> {
    fn into(self) -> T;
}

trait From<T> {
    fn from(T) -> Self;
}
```

前三個特徵對應我們的 `as`/`into` 慣例，但為它們添加了更多結構：`as` 風格的轉換是從參考到參考，而 `into` 風格的轉換則是在任意型別之間（消耗其引數）。

`To` 特徵遵循我們的 `to` 慣例，從參考轉換為任意型別，雖然可行但目前暫緩。

最後一個特徵 From 模仿了 `from` 建構子。預期這個特徵將直接取代大多數自訂的 `from` 建構子。詳見下方。

**為什麼要有參考限制？**

如果所有的轉換特徵都是在任意型別之間，即使是簡單的情況你也必須使用泛化 where 子句和明確的生命週期：

```rust
// 可能的替代方案：
trait As<T> {
    fn convert_as(self) -> T;
}

// 但你會得到這樣的結果：
fn take_as<'a, T>(t: &'a T) where &'a T: As<&'a MyType>;

// 而不是這樣：
fn take_as<T>(t: &T) where T: As<MyType>;
```

如果你需要一個適用於任何生命週期的轉換，你需要使用高階特徵約束：

```rust
... where for<'a> &'a T: As<&'a MyType>
```

這種情況在你無法提前命名生命週期時特別重要，因為它將在函式內部的堆疊上建立。也許可以加入語法糖讓 `where &T: As<&MyType>` 自動展開為上述形式，但這樣的省略可能會有其他問題，而且在任何情況下它都會排除像 `fn foo<P: AsPath>` 這樣的直接約束寫法。

提議的特徵定義本質上*內建了*所需的生命週期關聯，捕捉了 `as`/`to`/`into` 轉換最常見的使用模式。未來，基於 HKT 的版本可能可以進一步泛化。

**為什麼要有多個特徵？**

擁有多個特徵的最大原因是利用上述解釋的生命週期關聯。此外，Rust 程式庫的基本原則是根據成本和消耗來區分轉換，而擁有多個特徵使得（依慣例）可以將注意力限制在例如「免費的」`as` 風格轉換，只需約束 AsRef。

為什麼同時有 Into 和 From？有幾個原因：

* 一致性問題：型別的順序很重要，所以 From 在某些 Into 無法擴展的情況下允許擴展。

* 為了與現有的轉換和建構子慣例相匹配（特別是取代許多 `from` 建構子）。

### Blanket `impl`

鑑於上述特徵設計，有幾個如預期般直觀的 blanket `impl`：

```rust
// AsMut 蘊含 Into
impl<'a, T, U> Into<&'a mut U> for &'a mut T where T: AsMut<U> {
    fn into(self) -> &'a mut U {
        self.as_mut()
    }
}

// Into 蘊含 From
impl<T, U> From<T> for U where T: Into<U> {
    fn from(t: T) -> U { t.into() }
}
```

### 範例

使用以上所有內容，以下是一些 `impl` 範例及其使用方式：

```rust
impl AsRef<str> for String {
    fn as_ref(&self) -> &str {
        self.as_slice()
    }
}
impl AsRef<[u8]> for String {
    fn as_ref(&self) -> &[u8] {
        self.as_bytes()
    }
}

impl Into<Vec<u8>> for String {
    fn into(self) -> Vec<u8> {
        self.into_bytes()
    }
}

fn main() {
    let a = format!("hello");
    let b: &[u8] = a.as_ref();
    let c: &str = a.as_ref();
    let d: Vec<u8> = a.into();
}
```

在函式主體中這樣使用泛型轉換預期會很少見；通常這些特徵是用在泛型函式中的：

```
impl Path {
    fn join_path_inner(&self, p: &Path) -> PathBuf { ... }

    pub fn join_path<P: AsRef<Path>>(&self, p: &P) -> PathBuf {
        self.join_path_inner(p.as_ref())
    }
}
```

在這種非常典型的模式中，你引入一個接受轉換後值的「內部」函式，而公開 API 只是它的薄包裝。這樣做的主要原因是避免程式碼膨脹：鑑於泛型約束僅用於可以預先完成的轉換，沒有理由為每個輸入型別單態化整個函式主體。

#### 題外話：在語言中正式化泛型模式

這個模式非常常見，我們可能應該考慮為它提供語法糖，例如類似這樣：

```rust
impl Path {
    pub fn join_path(&self, p: ~Path) -> PathBuf {
        ...
    }
}
```

這將會去糖化為上述的形式（假設 `~` 符號限定於 AsRef 轉換）。這樣的功能超出了本 RFC 的範圍，但它是這裡提議的特徵的一個自然且極為便利的擴展。

### 初步慣例

是否*所有*轉換特徵都會被提議的特徵取代？可能不會，原因是以下兩個因素的結合（以 `To` 為例，儘管它目前暫緩）：

* 你仍然需要像 `ToString` 對 `Show` 的 blanket `impl`，但：
* 本 RFC 提議特定的轉換*方法*如 `to_string` 仍保持常用。

另一方面，你會預期任何 `T: ToString` 都有 `To<String>` 的 blanket `impl`，而且為了一致性，應該優先約束 `To<String>` 而非 `ToString`。基本上，`ToString` 的角色僅是以 blanket 方式提供臨時方法名稱 `to_string`。

所以一個粗略的初步慣例如下：

* *臨時轉換方法*是遵循 `as_foo`、`to_foo`、`into_foo` 或 `from_foo` 正常慣例的方法。「泛型」轉換方法是透過本 RFC 提議的泛型特徵進行的方法。*臨時轉換特徵*是提供臨時轉換方法的特徵。

* 對於「自然的」、*對外*的轉換，使用臨時轉換方法，這些轉換應該有簡單的方法名稱和良好的可發現性。一個轉換是「自然的」，如果你在一般程式碼中會直接在型別上呼叫它；「非自然的」轉換通常來自泛型程式設計。

  例如，`to_string` 對 `str` 來說是自然的轉換，而 `into_string` 則不是；但後者在泛型上下文中有時很有用——這正是泛型轉換特徵可以幫助的地方。

* 另一方面，對所有轉換建構子優先使用 From。

* 如果需要提供臨時轉換方法的 blanket `impl`，或需要特殊功能，則引入臨時轉換*特徵*。例如，`to_string` 需要一個特徵，這樣每個 `Show` 型別都能自動提供它。

* 對於任何臨時轉換方法，*也*提供對應泛型版本的 `impl`；對於特徵，這應該透過 blanket `impl` 來完成。

* 在使用以轉換為約束的泛型時，始終優先使用泛型轉換特徵。例如，約束 `S: To<String>` 而非 `S: ToString`。這鼓勵了一致性，同時也允許使用者利用各種 blanket 泛型轉換 `impl`。

* 使用上述的「內部函式」模式來避免程式碼膨脹。

### Prelude 變更

*所有*轉換特徵都被加入 prelude。這樣做有兩個原因：

* 對於 AsRef/AsMut/Into，理由類似於 `PartialEq` 等被納入的原因：它們預期會作為約束無處不在地出現。

* 對於 From，約束雖然較不常見，但 `from` 建構子的使用預期會相當普遍。

## 缺點

提議的設計有一些缺點：

* 由於它不會取代所有轉換特徵，因此會出現同時存在 `ToString` 特徵和 `To<String>` 特徵約束的不幸情況。提議的慣例在保持 API 一致性方面有所幫助，但這種冗餘是令人遺憾的。替代方案中有更激進的提議。

* 它可能鼓勵更多基於強制轉換的重載，以及更多泛型程式碼膨脹（假設未遵循「內部函式」模式）。然而，強制轉換重載不一定是壞事，因為它仍然在簽名中是顯式的，而非完全隱式的。如果我們確實朝這個方向發展，可以考慮語言擴展使其既便利*又*避免程式碼膨脹。

## 替代方案

本 RFC 的原始形式使用了 `As.convert_as`、`AsMut.convert_as_mut`、`To.convert_to` 和 `Into.convert_into`（但仍為 `From.from`）。經過討論後 `As` 被改為 AsRef，消除了方法名 `as` 與關鍵字的衝突，並移除了 `convert_` 前綴。

---

主要的替代方案是試圖提供能*完全取代*臨時轉換方法的方法。為了使其運作，使用了一種雙重分派的形式，使得方法被添加到*每個型別*上，但受一組獨立的轉換特徵約束。

在這個草案提議中，「view shift」用於 `as` 轉換，「conversion」用於 `to` 轉換，「transformation」用於 `into` 轉換。這些名稱並不太重要，但需要用來區分各種泛型方法。

最終結果是，我們可以寫出

```rust
let s = format!("hello");
let b = s.shift_view::<[u8]>();
```

或者換句話說，用 `shift_view::<[u8]>` 取代 `as_bytes`——不論好壞。

除了複雜度的大幅增加之外，這個替代設計也有錯誤訊息不佳的問題。例如，如果你不小心打了 `shift_view::<u8>` 而不是正確的形式，你會收到：

```
error: the trait `ShiftViewFrom<collections::string::String>` is not implemented for the type `u8`
```

這需要一些思考和對特徵的熟悉才能完全理解。綜合考慮複雜度、錯誤訊息，以及像 `convert::<u8>` 而非 `as_bytes` 這樣的差勁人體工學，作者決定捨棄這個替代設計。

```rust
// 視圖轉換（VIEW SHIFTS）

// 這裡的「視圖」總是輕量級的、無損的、總是
// 成功的參考型別之間的視圖轉換

// 不可變視圖

trait ShiftViewFrom<T: ?Sized> {
    fn shift_view_from(&T) -> &Self;
}

trait ShiftView {
    fn shift_view<T: ?Sized>(&self) -> &T where T: ShiftViewFrom<Self>;
}

impl<T: ?Sized> ShiftView for T {
    fn shift_view<U: ?Sized + ShiftViewFrom<T>>(&self) -> &U {
        ShiftViewFrom::shift_view_from(self)
    }
}

// 可變強制轉換

trait ShiftViewFromMut<T: ?Sized> {
    fn shift_view_from_mut(&mut T) -> &mut Self;
}

trait ShiftViewMut {
    fn shift_view_mut<T: ?Sized>(&mut self) -> &mut T where T: ShiftViewFromMut<Self>;
}

impl<T: ?Sized> ShiftViewMut for T {
    fn shift_view_mut<U: ?Sized + ShiftViewFromMut<T>>(&mut self) -> &mut U {
        ShiftViewFromMut::shift_view_from_mut(self)
    }
}

// 轉換（CONVERSIONS）

trait ConvertFrom<T: ?Sized> {
    fn convert_from(&T) -> Self;
}

trait Convert {
    fn convert<T>(&self) -> T where T: ConvertFrom<Self>;
}

impl<T: ?Sized> Convert for T {
    fn convert<U>(&self) -> U where U: ConvertFrom<T> {
        ConvertFrom::convert_from(self)
    }
}

impl ConvertFrom<str> for Vec<u8> {
    fn convert_from(s: &str) -> Vec<u8> {
        s.to_string().into_bytes()
    }
}

// 變換（TRANSFORMATION）

trait TransformFrom<T> {
    fn transform_from(T) -> Self;
}

trait Transform {
    fn transform<T>(self) -> T where T: TransformFrom<Self>;
}

impl<T> Transform for T {
    fn transform<U>(self) -> U where U: TransformFrom<T> {
        TransformFrom::transform_from(self)
    }
}

impl TransformFrom<String> for Vec<u8> {
    fn transform_from(s: String) -> Vec<u8> {
        s.into_bytes()
    }
}

impl<'a, T, U> TransformFrom<&'a T> for U where U: ConvertFrom<T> {
    fn transform_from(x: &'a T) -> U {
        x.convert()
    }
}

impl<'a, T, U> TransformFrom<&'a mut T> for &'a mut U where U: ShiftViewFromMut<T> {
    fn transform_from(x: &'a mut T) -> &'a mut U {
        ShiftViewFromMut::shift_view_from_mut(x)
    }
}

// 範例

impl ShiftViewFrom<String> for str {
    fn shift_view_from(s: &String) -> &str {
        s.as_slice()
    }
}
impl ShiftViewFrom<String> for [u8] {
    fn shift_view_from(s: &String) -> &[u8] {
        s.as_bytes()
    }
}

fn main() {
    let s = format!("hello");
    let b = s.shift_view::<[u8]>();
}
```

### 可能的後續工作

我們可以新增一個 `To` 特徵。

```rust
trait To<T> {
    fn to(&self) -> T;
}
```

至於 blanket `impl`，有幾個簡單的：

```rust
// AsRef 蘊含 To
impl<'a, T: ?Sized, U: ?Sized> To<&'a U> for &'a T where T: AsRef<U> {
    fn to(&self) -> &'a U {
        self.as_ref()
    }
}

// To 蘊含 Into
impl<'a, T, U> Into<U> for &'a T where T: To<U> {
    fn into(self) -> U {
        self.to()
    }
}
```
