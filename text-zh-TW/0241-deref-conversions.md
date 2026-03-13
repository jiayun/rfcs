> 本文為 [RFC 0241](https://rust-lang.github.io/rfcs/0241-deref-conversions.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-09-16
- RFC PR：[rust-lang/rfcs#241](https://github.com/rust-lang/rfcs/pull/241)
- Rust Issue：[rust-lang/rust#21432](https://github.com/rust-lang/rust/issues/21432)

## 摘要

新增以下強制轉換：

* 當 `T: Deref<U>` 時，從 `&T` 到 `&U`。
* 當 `T: Deref<U>` 時，從 `&mut T` 到 `&U`。
* 當 `T: DerefMut<U>` 時，從 `&mut T` 到 `&mut U`。

這些強制轉換消除了「交叉借用」（例如 `&**v`）以及呼叫 `as_slice` 的需要。

## 動機

Rust 目前支援一組保守的*隱式強制轉換*，用於將引數的型別與函式參數所指定的型別進行匹配。例如，如果 `T: Trait`，那麼當 `&T` 作為函式引數使用時，會被隱式強制轉換為 `&Trait`：

```rust
trait MyTrait { ... }
struct MyStruct { ... }
impl MyTrait for MyStruct { ... }

fn use_trait_obj(t: &MyTrait) { ... }
fn use_struct(s: &MyStruct) {
    use_trait_obj(s)    // automatically coerced from &MyStruct to &MyTrait
}
```

在 Rust 的早期版本中，向量等型別是內建在語言中的，強制轉換包括自動借用（將 `T` 轉為 `&T`）、自動切片（將 `Vec<T>` 轉為 `&[T]`）和「交叉借用」（將 `Box<T>` 轉為 `&T`）。隨著內建型別遷移到標準函式庫，這些強制轉換已經消失：目前沒有任何一項適用。這意味著你必須撰寫像 `&**v` 這樣的程式碼來將 `&Box<T>` 或 `Rc<RefCell<T>>` 轉換為 `&T`，以及使用 `v.as_slice()` 來將 `Vec<T>` 轉換為 `&T`。

這個人體工學上的退步伴隨著一個承諾：我們會在之後以更通用的方式改善。

「之後」已經到來！本 RFC 的前提是：（1）我們在這段期間學到了一些寶貴的經驗，以及（2）有一種相當保守的強制轉換可以大幅改善目前的人體工學狀況。

## 詳細設計

### 設計原則

#### 所有權與借用的核心地位

隨著 Rust 的演進，[一個主題已經浮現](http://blog.rust-lang.org/2014/09/15/Rust-1.0.html)：*所有權*和*借用*是 Rust 設計的焦點，也是 Rust 眾多成就的關鍵推動者。

因此，推理所有權/借用是 Rust 程式設計的核心面向。

在舊的強制轉換模型中，借用可以完全隱式地進行，所以像這樣的呼叫：

```rust
foo(bar, baz, quux)
```

可能會移動 `bar`、不可變借用 `baz`、以及可變借用 `quux`。要理解所有權的流向，就必須了解所有相關函式簽名的細節——無法一眼看出所有權的變化。

當[自動借用被移除](https://mail.mozilla.org/pipermail/rust-dev/2013-November/006849.html)時，這種推理上的困難被引用為主要動機：

> 程式碼可讀性不一定受益於引數的自動參照：

  ```rust
  let a = ~Foo;
  foo(a); // reading this code looks like it moves `a`
  fn foo(_: &Foo) {} // ah, nevermind, it doesn't move `a`!

  let mut a = ~[ ... ];
  sort(a); // not only does this not move `a`, but it mutates it!
  ```

必須為引數額外加上 `&` 或 `&mut` 是個小小的不便，但這使得追蹤所有權變得容易許多。（請注意，所有權並非*完全*顯式的，因為有 `self` 和巨集；參見[附錄](#附錄今日-rust-中的所有權)。）

本 RFC 採用的基本原則是：**強制轉換絕不應隱式地從擁有的資料中借用**。

這是與[交叉借用 RFC](https://github.com/rust-lang/rfcs/pull/226) 的關鍵差異。

#### 限制隱式執行任意程式碼

Rust 目前設計的另一個正面特點是，像 `foo(bar, baz)` 這樣的函式呼叫不會調用任意程式碼（不像例如 Scala 中的通用隱式強制轉換）。它只是執行 `foo`。

這裡的權衡與所有權的權衡類似：允許任意的隱式強制轉換意味著程式設計師必須理解所給引數的型別、參數的型別，以及*所有*適用的強制轉換程式碼，才能理解哪些程式碼會被執行。雖然任意強制轉換很方便，但它們在程式碼的局部推理上付出了相當大的代價。

當然，方法分派可以透過 `Deref` 隱式執行程式碼。但 `Deref` 是一個相當專門的工具：

* 每個型別 `T` 只能 deref 到*一個*其他型別。

  （注意：這個限制目前尚未強制執行，但在[關聯型別](https://github.com/rust-lang/rfcs/pull/195)落地後將可強制執行。）

* Deref 使目標型別的所有方法在來源型別上可見。
* 來源型別和目標型別都是參照，限制了 `deref` 程式碼能做的事。

這些特性結合起來，使 `Deref` 適合用於類似智慧指標的型別，而鮮少用於其他地方。它們使 `Deref` 的實作相對少見。因此，你通常知道自己何時在使用實作了 `Deref` 的型別。

本 RFC 採用的基本原則是：**強制轉換應嚴格限制其執行的程式碼**。

透過 `Deref` 的強制轉換被認為足夠狹窄。

### 提案

其想法是引入對應於 `Deref`/`DerefMut` 的強制轉換，但*僅*適用於已經借用的值：

* 當 `T: Deref<U>` 時，從 `&T` 到 `&U`。
* 當 `T: Deref<U>` 時，從 `&mut T` 到 `&U`。
* 當 `T: DerefMut<U>` 時，從 `&mut T` 到 `&mut U`。

這些強制轉換會*遞迴地*應用，類似於方法分派的自動 deref。

以下是一個簡單的虛擬碼演算法，用於判斷強制轉換的適用性。令 `HasBasicCoercion(T, U)` 為使用現行強制轉換規則（即不含 deref）判斷 `T` 是否可被強制轉換為 `U` 的程序。通用的 `HasCoercion(T, U)` 程序運作如下：

```
HasCoercion(T, U):

  if HasBasicCoercion(T, U) then
      true
  else if T = &V and V: Deref<W> then
      HasCoercion(&W, U)
  else if T = &mut V and V: Deref<W> then
      HasCoercion(&W, U)
  else if T = &mut V and V: DerefMut<W> then
      HasCoercion(&W, U)
  else
      false
```

本質上，該程序在給定引數的遞增 deref 層級中尋找適用的「基本」強制轉換，就像方法解析在遞增的 deref 層級中尋找適用的方法一樣。

然而，與方法解析不同的是，這種強制轉換*不會*自動借用。

#### 設計的優點

在這種強制轉換設計下，我們將看到以下「交叉借用」的人體工學改善：

```rust
fn use_ref(t: &T) { ... }
fn use_mut(t: &mut T) { ... }

fn use_rc(t: Rc<T>) {
    use_ref(&*t);  // what you have to write today
    use_ref(&t);   // what you'd be able to write
}

fn use_mut_box(t: &mut Box<T>) {
    use_mut(&mut *t); // what you have to write today
    use_mut(t);       // what you'd be able to write

    use_ref(*t);      // what you have to write today
    use_ref(t);       // what you'd be able to write
}

fn use_nested(t: &Box<T>) {
    use_ref(&**t);  // what you have to write today
    use_ref(t);     // what you'd be able to write (note: recursive deref)
}
```

此外，如果 `Vec<T>: Deref<[T]>`（如[此處](https://github.com/rust-lang/rfcs/pull/235)所提議），切片操作將自動完成：

```rust
fn use_slice(s: &[u8]) { ... }

fn use_vec(v: Vec<u8>) {
    use_slice(v.as_slice());    // what you have to write today
    use_slice(&v);              // what you'd be able to write
}

fn use_vec_ref(v: &Vec<u8>) {
    use_slice(v.as_slice());    // what you have to write today
    use_slice(v);               // what you'd be able to write
}
```

#### 設計的特性

此設計滿足動機中列出的兩項原則：

* 它不會引入對擁有資料的隱式借用，因為它僅適用於已經借用的資料。

* 它僅適用於 `Deref` 型別，這意味著隱式執行未知程式碼的可能性有限；加上程式設計師通常知道自己何時在使用 `Deref` 型別，這應該保留了 Rust 程式設計師目前對函式/方法呼叫所能進行的局部推理能力。

這個設計中隱含了一個*概念模型*：`&` 是一個「借用」運算子，而在借用型別之間有更豐富的強制轉換可用。這個觀點與將 `&` 主要視為增加一層間接層的看法相對立——考慮到編譯器最佳化，後者的觀點往往並不準確。

## 缺點

與任何隱式調用程式碼的機制一樣，Deref 強制轉換使得完全理解一段程式碼在做什麼變得更加複雜。本 RFC 在行文中論證了該設計在實務上保留了局部推理能力。

如上所述，這種強制轉換設計也改變了圍繞 `&` 的心智模型，特別是在某種程度上模糊了它建立指標的概念。這個變化可能使 Rust 更難學習（不過請注意它將*更多*注意力放在所有權上），但從長遠來看會使 Rust 更方便使用。

## 替代方案

解決與本 RFC 相同目標的主要替代方案是[交叉借用 RFC](https://github.com/rust-lang/rfcs/pull/226)，它提出了一種更積極的 Deref 強制轉換形式：它允許直接將例如 `Box<T>` 轉換為 `&T`，以及將 `Vec<T>` 轉換為 `&[T]`。優點是更加方便：在許多情況下，甚至不需要 `&`。缺點是改變了對所有權的局部推理：

```rust
let v = vec![0u8, 1, 2];
foo(v); // is v moved here?
bar(v); // is v still available?
```

要知道 `v` 在呼叫 `foo` 時是否被移動，需要知道 `foo` 的簽名，因為強制轉換會*隱式地*從向量中借用。

## 附錄：今日 Rust 中的所有權

在今日的 Rust 中，所有權轉移/借用對於所有函式/方法引數都是顯式的。它僅在以下情況中是隱式的：

* *方法呼叫中的 `self`。* 在實務上，方法呼叫的名稱和上下文幾乎總是足以推斷其移動/借用語義。

* *巨集呼叫。* 由於巨集可以展開為任意程式碼，巨集呼叫可能看起來像是移動，但實際上是借用。
