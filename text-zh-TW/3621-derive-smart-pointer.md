> 本文為 [RFC 3621](https://rust-lang.github.io/rfcs/3621-derive-smart-pointer.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `derive_smart_pointer`
- Start Date: 2024-05-01
- RFC PR: [rust-lang/rfcs#3621](https://github.com/rust-lang/rfcs/pull/3621)
- Rust Issue: [rust-lang/rust#123430](https://github.com/rust-lang/rust/issues/123430)

## 摘要
[summary]: #summary

讓開發者能夠定義可與 trait 物件一起使用的自訂智慧指標。目前，只能透過 derive 巨集來實現這一點，因為我們不會穩定化底層的 trait。

此 RFC 建立在 [任意 self 型別 v2 RFC][ast] 之上。所有對 `Receiver` trait 的參考都指向該 RFC 所定義的版本，與撰寫本文時 nightly 中的 `Receiver` trait 有所不同。

## 動機
[motivation]: #motivation

目前，標準函式庫的 `Rc` 和 `Arc` 型別是特殊的。第三方函式庫無法定義可與 trait 物件一起使用的自訂智慧指標。

使 std 不那麼特殊是一個普遍的期望，但這個特定的 RFC 主要是由 Linux 核心的使用案例所驅動。在 Linux 核心中，我們經常需要參考計數物件，但我們無法使用標準函式庫的 `Arc`。這有幾個原因：

1. 標準的 Rust `Arc` 在溢位時會呼叫 `abort`。這在核心中是不可接受的；我們希望在計數達到 `isize::MAX` 時讓計數飽和，這實際上會洩漏該 `Arc`。
2. 使用 Rust 原子操作會引起記憶體模型的各種問題。我們使用 LKMM（Linux 核心記憶體模型）而非一般的 C++ 模型。這意味著所有原子操作都應該以 `asm!` 區塊或類似方式實現，以匹配核心 C 的行為，而非像現在這樣使用 LLVM 內部函式。

Linux 核心還需要另一個稱為 `ListArc` 的自訂智慧指標，這是為了核心所使用的鏈結串列提供安全 API 所必需的。核心需要這些鏈結串列來避免在自旋鎖的關鍵區段期間分配記憶體。

有關這些使用案例的更詳細說明，請參閱：

* [Arc in the Linux Kernel](https://rust-for-linux.com/arc-in-the-linux-kernel)。
  * 此文件在 [2024-03-06 與 t-lang 的會議](https://hackmd.io/OCz8EfzrRXeogXEDcOrL2w)中進行了討論。
* 核心的自訂鏈結串列：[郵件列表](https://lore.kernel.org/all/20240402-linked-list-v1-0-b1c59ba7ae3b@google.com/)、[GitHub](https://github.com/Darksonn/linux/commits/b4/linked-list/)。
* [與 t-opsem 關於記憶體模型問題的討論](https://rust-lang.zulipchat.com/#narrow/stream/136281-t-opsem/topic/.E2.9C.94.20Rust.20and.20the.20Linux.20Kernel.20Memory.20Model/near/422047516)

## 指南層次說明
[guide-level-explanation]: #guide-level-explanation

`SmartPointer` derive 巨集讓您能夠將自訂智慧指標與 trait 物件一起使用。這意味著當 `MyStruct` 實作 `MyTrait` 時，您將能夠從 `SmartPointer<MyStruct>` 強制轉換為 `SmartPointer<dyn MyTrait>`。此外，derive 巨集還讓您能夠在 trait 中使用 `self: SmartPointer<Self>`，而不會使其失去物件安全性。

不使用 derive 巨集就無法使用此功能，因為我們不會穩定化其展開內容。

### 強制轉換為 trait 物件

使用此巨集後，以下範例將能夠編譯：
```rust
#[derive(SmartPointer)]
#[repr(transparent)]
struct MySmartPointer<T: ?Sized>(Box<T>);

impl<T: ?Sized> Deref for MySmartPointer<T> {
    type Target = T;
    fn deref(&self) -> &T {
        &self.0
    }
}

trait MyTrait {}

impl MyTrait for i32 {}

fn main() {
    let ptr: MySmartPointer<i32> = MySmartPointer(Box::new(4));

    // This coercion would be an error without the derive.
    let ptr: MySmartPointer<dyn MyTrait> = ptr;
}
```
若沒有 `#[derive(SmartPointer)]` 巨集，此範例將因以下錯誤而失敗：
```
error[E0308]: mismatched types
  --> src/main.rs:11:44
   |
11 |     let ptr: MySmartPointer<dyn MyTrait> = ptr;
   |              ---------------------------   ^^^ expected `MySmartPointer<dyn MyTrait>`, found `MySmartPointer<i32>`
   |              |
   |              expected due to this
   |
   = note: expected struct `MySmartPointer<dyn MyTrait>`
              found struct `MySmartPointer<i32>`
   = help: `i32` implements `MyTrait` so you could box the found value and coerce it to the trait object `Box<dyn MyTrait>`, you will have to change the expected type as well
```

### 物件安全性

考慮以下 trait：
```rust
trait MyTrait {
    // Arbitrary self types is enough for this.
    fn func(self: MySmartPointer<Self>);
}

// But this requires #[derive(SmartPointer)].
fn call_func(value: MySmartPointer<dyn MyTrait>) {
    value.func();
}
```
宣告此 trait 不需要 `#[derive(SmartPointer)]`（[任意 self 型別][ast] 就足夠了），但除非您將 `MySmartPointer` 標註為 `#[derive(SmartPointer)]`，否則此 trait 將不具備物件安全性。若沒有標註，使用 `dyn MyTrait` 將觸發以下錯誤：
```
error[E0038]: the trait `MyTrait` cannot be made into an object
  --> src/lib.rs:11:36
   |
8  |     fn func(self: MySmartPointer<Self>);
   |                   -------------------- help: consider changing method `func`'s `self` parameter to be `&self`: `&Self`
...
11 | fn call_func(value: MySmartPointer<dyn MyTrait>) {
   |                                    ^^^^^^^^^^^ `MyTrait` cannot be made into an object
   |
note: for a trait to be "object safe" it needs to allow building a vtable to allow the call to be resolvable dynamically; for more information visit <https://doc.rust-lang.org/reference/items/traits.html#object-safety>
  --> src/lib.rs:8:19
   |
7  | trait MyTrait {
   |       ------- this trait cannot be made into an object...
8  |     fn func(self: MySmartPointer<Self>);
   |                   ^^^^^^^^^^^^^^^^^^^^ ...because method `func`'s `self` parameter cannot be dispatched on
```
請注意，使用 `self: MySmartPointer<Self>` 語法需要您實作 `Receiver`（或 `Deref`），因為 derive 巨集不會產生 `Receiver` 的實作。

### 使用巨集的要求

每當在 trait 物件上呼叫 `self: MySmartPointer<Self>` 方法時，編譯器將使用類似 transmute 的方式從 `MySmartPointer<dyn MyTrait>` 轉換為 `MySmartPointer<MyStruct>`。因此，對 `MySmartPointer` 的佈局有嚴格的要求。`MySmartPointer` 必須是 `#[repr(transparent)]` 結構體，且其非零大小欄位的型別必須是標準函式庫的指標型別（參考、原始指標、`NonNull`、`Box`、`Arc` 等）或另一個同樣使用此 derive 巨集的使用者自訂型別。
```rust
#[derive(SmartPointer)]
#[repr(transparent)]
struct MySmartPointer<T: ?Sized> {
    ptr: Box<T>,
    _phantom: PhantomData<T>,
}
```

#### 多個型別參數

如果型別有多個型別參數，則必須明確指定哪一個應用於動態分派。例如：
```rust
#[derive(SmartPointer)]
#[repr(transparent)]
struct MySmartPointer<#[pointee] T: ?Sized, U> {
    ptr: Box<T>,
    _phantom: PhantomData<U>,
}
```
當結構體只有一個型別參數時，允許指定 `#[pointee]`，但不是必要的。

### 固定指標

`#[derive(SmartPointer)]` 巨集不足以在智慧指標包裹在 `Pin` 中時執行強制轉換。也就是說，即使 `MySmartPointer<MyStruct>` 可以強制轉換為 `MySmartPointer<dyn MyTrait>`，您也無法將 `Pin<MySmartPointer<MyStruct>>` 強制轉換為 `Pin<MySmartPointer<dyn MyTrait>>`。類似地，具有 `Pin<MySmartPointer<Self>>` 型別 self 的 trait 也不具備物件安全性。

如果您為 `MySmartPointer` 實作了名為 `PinCoerceUnsized` 的不穩定 unsafe trait，則智慧指標將獲得在包裹在 `Pin` 中時也能被強制轉換的能力。此 trait 並未在本 RFC 中穩定化。

### 自訂 Rc 的範例
[custom-rc]: #example-of-a-custom-rc

此巨集讓實作自訂智慧指標成為可能。例如，您可以這樣實作自己的 `Rc` 型別：

```rust
#[derive(SmartPointer)]
#[repr(transparent)]
pub struct Rc<T: ?Sized> {
    inner: NonNull<RcInner<T>>,
}

struct RcInner<T: ?Sized> {
    refcount: usize,
    value: T,
}

impl<T: ?Sized> Deref for Rc<T> {
    type Target = T;
    fn deref(&self) -> &T {
        let ptr = self.inner.as_ptr();
        unsafe { &*ptr.value }
    }
}

impl<T> Rc<T> {
    pub fn new(value: T) -> Self {
        let inner = Box::new(RcInner {
            refcount: 1,
            value,
        });
        Self {
            inner: NonNull::from(Box::leak(inner)),
        }
    }
}

impl<T: ?Sized> Clone for Rc<T> {
    fn clone(&self) -> Self {
        unsafe { (*self.inner.as_ptr()).refcount += 1 };
        Self { inner: self.inner }
    }
}

impl<T: ?Sized> Drop for Rc<T> {
    fn drop(&mut self) {
        let ptr = self.inner.as_ptr();
        unsafe { (*ptr).refcount -= 1 };
        if unsafe { (*ptr).refcount } == 0 {
            drop(unsafe { Box::from_raw(ptr) });
        }
    }
}
```
在此範例中，`#[derive(SmartPointer)]` 使得使用 `Rc<dyn MyTrait>` 成為可能。

## 參考層次說明
[reference-level-explanation]: #reference-level-explanation

derive 巨集將展開為兩個 trait 實作：[`core::ops::CoerceUnsized`] 用於啟用非定大小強制轉換，以及 [`core::ops::DispatchFromDyn`] 用於動態分派。若未來非定大小強制轉換和動態分派接收器的底層機制發生變化，此展開內容將相應調整。

如[理由][why-only-macro]一節所述，此 RFC 僅提議穩定化 derive 巨集。其展開所使用的底層 trait 目前仍保持不穩定。

### 輸入要求
[input-requirements]: #input-requirements

此巨集對輸入設定了以下要求：

1. 定義必須是結構體。
2. 結構體必須至少有一個型別參數。如果有多個型別參數，則必須有且僅有一個標註了 `#[pointee]` derive 輔助屬性。
3. 結構體必須是 `#[repr(transparent)]`。
4. 結構體必須至少有一個欄位。
5. 假設 `T` 是一個可以非定大小為 `U` 的型別，令 `FT` 和 `FU` 分別為當指標目標等於 `T` 和 `U` 時結構體欄位的型別。如果結構體的 trait 約束對 `T` 和 `U` 都滿足，則必須能夠使用非定大小強制轉換將 `FT` 轉換為 `FU`。

（改編自 [`DispatchFromDyn`] 的文件。）

第 1、2、3 點由 derive 巨集以語法方式驗證。第 4 和 5 點由編譯器在檢查生成的 [`DispatchFromDyn`] 實作時以語意方式驗證，如同今日的做法。

`#[pointee]` 屬性也可以寫成 `#[smart_pointer::pointee]`。

### 展開

此巨集將展開為兩個實作，一個用於 [`core::ops::CoerceUnsized`]，另一個用於 [`core::ops::DispatchFromDyn`]。這足以讓一個型別參與非定大小強制轉換和動態分派。

derive 巨集將按照以下程序為型別實作這兩個 trait：

- 將結構體定義中的所有泛型參數複製到 impl 中。
- 新增一個額外的型別參數 `U`。
- 對於 trait 上宣告的每個 trait 約束，在 trait 實作中加入兩次。一次完全按照書寫方式，一次將 `#[pointee]` 參數的所有實例替換為 `U`。
- 在 `#[pointee]` 型別參數上新增一個額外的 `Unsize<U>` 約束。
- 被實作 trait 的泛型參數將是 `Self`，但 `#[pointee]` 型別參數替換為 `U`。

給定以下範例程式碼：
```rust
#[derive(SmartPointer)]
#[repr(transparent)]
struct MySmartPointer<'a, #[pointee] T, A>
where
    T: ?Sized + SomeTrait<T>,
{
    ptr: &'a T,
    phantom: PhantomData<A>,
}
```

我們將得到以下展開：

```rust
#[automatically_derived]
impl<'a, T, A, U> ::core::ops::CoerceUnsized<MySmartPointer<'a, U, A>> for MySmartPointer<'a, T, A>
where
    T: ?Sized + SomeTrait<T>,
    U: ?Sized + SomeTrait<U>,
    T: ::core::marker::Unsize<U>,
{}

#[automatically_derived]
impl<'a, T, A, U> ::core::ops::DispatchFromDyn<MySmartPointer<'a, U, A>> for MySmartPointer<'a, T, A>
where
    T: ?Sized + SomeTrait<T>,
    U: ?Sized + SomeTrait<U>,
    T: ::core::marker::Unsize<U>,
{}
```

### `Receiver` 與 `Deref` 實作

此巨集不會產生 [`Receiver`][ast] 實作。未實作 `Receiver` 的型別仍然可以使用 `#[derive(SmartPointer)]`，但它們無法直接用於動態分派。

原始指標型別就是一個（行為上類似於）標註了 `#[derive(SmartPointer)]` 但沒有 `Receiver` 實作的型別範例。在原始指標的情況下，您可以從 `*const MyStruct` 強制轉換為 `*const dyn MyTrait`，但必須先將其轉換為參考才能用於動態分派。

### 虛函式表要求

如 `Rc` 範例所示，此巨集需要能夠在指標為 `NonNull<RcInner<T>>`（而非 `NonNull<T>`）的情況下使用。

### `PinCoerceUnsized`

標準函式庫定義了以下不穩定 trait：
```rust
/// Trait that indicates that this is a pointer or a wrapper for one, where
/// unsizing can be performed on the pointee when it is pinned.
///
/// # Safety
///
/// If this type implements `Deref`, then the concrete type returned by `deref`
/// and `deref_mut` must not change without a modification. The following
/// operations are not considered modifications:
///
/// * Moving the pointer.
/// * Performing unsizing coercions on the pointer.
/// * Performing dynamic dispatch with the pointer.
/// * Calling `deref` or `deref_mut` on the pointer.
///
/// The concrete type of a trait object is the type that the vtable corresponds
/// to. The concrete type of a slice is an array of the same element type and
/// the length specified in the metadata. The concrete type of a sized type
/// is the type itself.
pub unsafe trait PinCoerceUnsized<U>: CoerceUnsized<U> {}

impl<T, U> CoerceUnsized<Pin<U>> for Pin<T>
where
    T: PinCoerceUnsized<U>,
{}

impl<T, U> DispatchFromDyn<Pin<U>> for Pin<T>
where
    T: PinCoerceUnsized<U> + DispatchFromDyn<U>,
{}
```
此 trait 為所有實作了 `CoerceUnsized` 的標準函式庫型別所實作。

儘管此 RFC 提議新增 `PinCoerceUnsized` trait 以確保固定指標的非定大小強制轉換不會導致不健全性，但 RFC 並不提議穩定化此 trait。

## 缺點
[drawbacks]: #drawbacks

- 穩定化此巨集會限制底層 trait 未來的變更方式，因為我們無法以使巨集無法按現有方式實作的方式變更它們。

- 穩定化此巨集降低了穩定化底層 trait 的動力，這意味著我們可能需要更長的時間才能這樣做。此 RFC 不包含對強制轉換透明容器（如 [`Cell`]）的支援，希望這能成為繼續推進底層 trait 工作的足夠動力。

- 這將是標準函式庫中第一個 derive 巨集不實作與巨集同名 trait 的例子。（然而，有一些巨集實作多個 trait 的例子：`#[derive(PartialEq)]` 也實作了 `StructuralPartialEq`。）

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 為什麼只穩定化一個巨集？
[why-only-macro]: #why-only-stabilize-a-macro

此 RFC 提議在不穩定化其展開內容的情況下穩定化 `#[derive(SmartPointer)]` 巨集。這實際上意味著對於自訂型別，該巨集是使用這些功能的唯一方式。其理由是我們目前不知道如何穩定化這些 trait，而這是推進此問題的嚴重阻礙。穩定化此巨集將解除希望定義自訂智慧指標的專案的封鎖，且不會阻礙底層 trait 的演進。

另請參閱[先前技術][prior-art]一節，其中討論了之前穩定化底層 trait 的嘗試。

### Receiver 與 Deref trait

絕大多數自訂智慧指標都會實作 `Receiver`（通常是透過 `Deref`，由於有全域 impl，這會產生一個 `Receiver` 實作）。那麼為什麼不在巨集的輸出中也產生 `Receiver`/`Deref` 實作呢？這樣做的一個優點是，這可能足以限制此巨集，使我們不需要解決[未解決問題][unresolved-questions]一節中討論的固定健全性問題。

然而，事實證明，我們可能有相當多種不同的方式來實作 `Deref`。例如，考慮[自訂 `Rc` 範例][custom-rc]：
```rust
#[derive(SmartPointer)]
#[repr(transparent)]
pub struct Rc<T: ?Sized> {
    inner: NonNull<RcInner<T>>,
}

struct RcInner<T: ?Sized> {
    refcount: usize,
    value: T,
}

impl<T: ?Sized> Deref for Rc<T> {
    type Target = T;
    fn deref(&self) -> &T {
        let ptr = self.inner.as_ptr();
        unsafe { &*ptr.value }
    }
}
```
使巨集足夠通用以生成如此複雜的 `Deref` impl 是不可行的。若不支援自訂 `Rc` 的情況，穩定化此巨集就沒有意義，因為在 Linux 核心中實作自訂 `Arc` 是此 RFC 的主要動機。

請注意，讓巨集生成 `Receiver` impl 也不可行，因為這會阻止使用者完全實作 `Deref`。（有一個針對所有 `Deref` 型別的 `Receiver` 全域 impl。）

### 透明容器

智慧指標並非實作 [`CoerceUnsized`] 和 [`DispatchFromDyn`] trait 的唯一使用案例。它們也用於「透明容器」，如 [`Cell`]。這個使用案例允許諸如 `Cell<Box<MyStruct>>` 到 `Cell<Box<dyn MyTrait>>` 之類的強制轉換。（`Cell` 在 `Box` 內部的強制轉換在穩定版 Rust 中已經支援。）

由於透明容器在實作這些 trait 時需要一組不同的 where 約束，因此無法將本 RFC 提議的 derive 巨集用於透明容器。比較一下：
```rust
// smart pointer example
impl<T, U> DispatchFromDyn<Box<U>> for Box<T>
where
    T: Unsize<U> + ?Sized,
    U: ?Sized,
{}

// transparent container example
impl<T, U> DispatchFromDyn<Cell<U>> for Cell<T>
where
    T: DispatchFromDyn<U>,
{}
```
嘗試將 `#[derive(SmartPointer)]` 標註在透明容器上將無法編譯，因為[它違反了實作 `DispatchFromDyn` 的規則][tc-pg]。支援自訂透明容器超出了本 RFC 的範圍。

[tc-pg]: https://play.rust-lang.org/?version=nightly&mode=debug&edition=2021&gist=c3fe2a11822e4c5e2dae5bfec9d77b9e

### 為什麼不使用兩個 derive 巨集？

derive 巨集生成兩個不同的 trait 實作：

- [`CoerceUnsized`] 允許從 `SmartPtr<MyStruct>` 轉換為 `SmartPtr<dyn MyTrait>`。
- [`DispatchFromDyn`] 允許從 `SmartPtr<dyn MyTrait>` 轉換為 `SmartPtr<MyStruct>`。

有人可能會認為這些應該拆分為兩個獨立的 derive 巨集。我們不這樣做有以下幾個原因：

- 如果有兩個 derive 巨集，我們就必須支援只使用其中一個的情況。這樣做的理由並不充分，且作者也不清楚有什麼例子會讓人只實作其中一個 trait 而不同時實作兩者。

- 使用兩個不同的巨集意味著我們將自己鎖定在涉及兩個 trait 的解決方案中，這兩個 trait 以我們今天分割的方式來分割功能。然而，很容易想象我們會想要以不同方式分割 trait 的情況。例如，我們可能希望一個 trait 用於智慧指標，另一個用於透明容器。或者我們可能只想要一個同時完成兩件事的 trait。

- 作者認為，即使底層 trait 被穩定化之後，便利的 `#[derive(SmartPointer)]` 巨集仍然有意義。它比直接展開要容易使用得多。

- 如果我們希望巨集與底層 trait 一一對應，那麼我們會希望使用與底層 trait 相同的名稱。然而，我們不知道當我們最終找到如何穩定化它們時，這些 trait 會叫什麼名字。（其中一個 trait 已經被重命名過一次了！）

即使是不實作 `Receiver` 的原始指標類型型別，仍然希望實作 `DispatchFromDyn`，因為這讓您能夠將它們用作其他使用 `#[derive(SmartPointer)]` 的結構體中的欄位型別。例如，自訂 `Rc` 有一個 `NonNull` 型別的欄位，這能夠運作是因為 `NonNull` 實作了 `DispatchFromDyn`。

[`Cell`]: https://doc.rust-lang.org/stable/core/cell/struct.Cell.html

### `#[pointee]` 怎麼樣？

此 RFC 目前提議用 `#[pointee]` 標記用於動態分派的泛型參數。為了方便，此 RFC 提議只有在有多個泛型參數時才需要這樣做。

智慧指標有額外泛型參數的潛在使用案例是存在的。具體來說，鏈結串列使用的 `ListArc` 型別目前有一個額外的 const 泛型參數，讓您能夠對多個串列使用相同的參考計數值。有人認為最好將其改為泛型型別而非 const 泛型，因此保留在結構體上有多個泛型型別的選項是有用的。

#### 與第三方 derive 巨集的衝突

`#[pointee]` 屬性原則上可能與其他也希望用名為 `#[pointee]` 的屬性標記某個參數的 derive 巨集發生衝突。為了消除歧義，我們也允許將該屬性寫成 `#[smart_pointer::pointee]`。

同時指定 `#[pointee]` 和 `#[smart_pointer::pointee]` 是一個錯誤，因此兩個巨集都必須支援這種消歧義方式。

另一種避免 `#[derive(SmartPointer)]` 與第三方巨集衝突的方式是始終假設第一個泛型參數是指標目標。此 RFC 不提議這個解決方案，因為：

* 它阻止指標目標有預設值，除非它是唯一的參數，因為有預設值的參數必須排在最後。
* 如果「第一個參數」這樣的邏輯在巨集設計中變得普遍，那麼它實際上並不能解決衝突問題：您可能會有兩個巨集都假設第一個參數是特殊的。而這種衝突將比屬性衝突更常見，因為只有當兩個巨集使用相同名稱的屬性時，屬性才會衝突。

作者目前不清楚有任何巨集使用 `#[pointee]` 屬性。

### 使用還是不使用 derive 巨集？

將其穩定化為 derive 巨集或多或少地將我們鎖定在「編譯器將使用 trait 來指定哪些型別與 trait 物件相容」這一決定中。然而，人們可以想像其他機制。例如，穩定版 Rust 目前有一個邏輯，說明任何最後一個欄位是 `?Sized` 的結構體都可以進行非定大小操作。（例如，如果 `Wrapper` 是這樣的結構體，則您可以從 `Box<Wrapper<[u8; 10]>>` 轉換為 `Box<Wrapper<[u8]>>`。）這個機制不是用 trait 來指定的。

然而，使用 trait 來實現此功能似乎是最靈活的方式。為了解決未解決的問題，我們很可能需要用比結構體上指定的 trait 約束更嚴格的 trait 約束來約束 `Pin` 的這些 trait 實作。如果我們使用 trait 以外的機制來指定這個邏輯，情況將會變得複雜得多。

### `PinCoerceUnsized`

除了新增 `#[derive(SmartPointer)]` 巨集之外，此 RFC 還提議新增一個名為 `PinCoerceUnsized` 的新不穩定 trait。此 trait 是必要的，因為否則此 RFC 提議的 API 將是不健全的：

> 您可以使用 `Pin::new` 建立一個 `Pin<SmartPtr<MyUnpinFuture>>`，並將其強制轉換為 `Pin<SmartPtr<dyn Future>>`。然後，如果 `SmartPtr` 有一個惡意的 `Deref` trait 實作，`deref` 可能返回一個 `&mut dyn Future`，其具體型別不是 `MyUnpinFuture`，而是某個確實需要被固定的其他 future 型別。由於這些步驟中沒有涉及任何 unsafe 程式碼，這意味著我們能夠安全地建立一個指向未被固定的值的固定指標。

新增 unsafe 的 `PinCoerceUnsized` trait 確保了使用者在不使用 unsafe 的情況下無法將 `Pin<SmartPtr<MyUnpinFuture>>` 強制轉換為 `Pin<SmartPtr<dyn Future>>`，因為這需要承諾在呼叫結果 `Pin<SmartPtr<dyn Future>>` 上的 `deref` 時返回的具體型別是 `MyUnpinFuture`。

此 RFC 不提議穩定化 `PinCoerceUnsized`，因為存在命名問題。如果我們不知道 `CoerceUnsized` 在穩定化時是否仍使用這個名稱，那麼我們就無法穩定化一個名為 `PinCoerceUnsized` 的 trait。此外，Linux 核心（構成此 RFC 動機的主要原因）目前不需要穩定化它。

`PinCoerceUnsized` 有一些替代方案。替代解決方案的主要競爭者是 `DerefPure`。然而，該解決方案涉及微小的破壞性變更，即使我們現在採用 `PinCoerceUnsized`，我們以後也可以決定切換到 `DerefPure`。

#### `StableDeref`

此 RFC 的先前版本提議改為新增一個名為 `StableDeref` 的 trait，其要求與 `PinCoerceUnsized` 幾乎相同，但還額外要求 `deref` 返回的位址是穩定的。

新增 `StableDeref` trait 而非 `PinCoerceUnsized` 的動機是，`StableDeref` 也對其他事情有用，且這兩個 trait 本質上都只是說 `Deref` 實作不做任何不合理的事情。位址穩定性的要求並非嚴格需要保持 API 健全，但語意上來說，有一個位址可以改變的固定指標是不一致的，因此要求這一點並不過分苛刻。

然而，由於與生態系統中定義的 `StableDeref` trait 不一致，這個建議被放棄了。那個 trait 要求指標內容的原始指標即使在智慧指標被移動後也保持有效，但 `Box` 和 `&mut T` 不滿足這個要求，因為移動這些指標意味著它們是唯一的。這是個問題，因為無論我們使用哪個 trait 進行固定非定大小強制轉換，它都必須由 `Box` 和 `&mut T` 實作。

#### `DerefPure`

與 `StableDeref` 選項類似，我們可以使用現有的 `DerefPure` trait。這個選項是一個合理的前進方式，但此 RFC 不提議它，因為這是一個破壞性變更。（請注意，`StableDeref` 出於相同原因也是破壞性變更。）

基本上，問題在於 `Deref` 是 `DerefPure` 的父 trait，但有一些可以在固定時被強制轉換的型別並不實作 `Deref`。例如，以下程式碼今天可以編譯：
```rust
trait MyTrait {}
impl MyTrait for String {}

fn pin_cell_map(p: Pin<Cell<Box<String>>>) -> Pin<Cell<Box<dyn MyTrait>>> {
    p
}
```
`Cell` 型別不實作 `Deref`，但上述程式碼仍然可以編譯。請注意，由於 `Pin` 上的所有方法確實需要 `Deref`，這樣的固定指標是無用的且無法構造。但這仍然是一個破壞性變更。

如果這種破壞被認為是可以接受的，那麼使用 `DerefPure` 代替新的 `PinCoerceUnsized` 將是一個合理的前進方式。

#### 讓 derive 巨集成為 unsafe 的

我們可以仿照 [unsafe 屬性 RFC][unsafe-attribute] 的方式，讓巨集成為 unsafe 的。
```rust
// SAFETY: The Deref impl is not malicious.
#[unsafe(derive(SmartPointer))]
#[repr(transparent)]
pub struct Rc<T: ?Sized> {
    inner: NonNull<RcInner<T>>,
}
```
這將解決不健全性問題，但此 RFC 不提議這樣做，因為這會帶來向前相容性風險。我們可能從不安全的 derive 巨集開始，然後在未來決定改用 `PinCoerceUnsized` 解決方案。那時，`#[unsafe(derive(SmartPointer))]` 將必須也生成 `PinCoerceUnsized` trait 的實作，因為否則 `#[unsafe(derive(SmartPointer))] Pin<Rc<MyStruct>>` 將失去被非定大小強制轉換的能力，這將是一個破壞性變更。這意味著 `#[unsafe(derive(SmartPointer))]` 和 `#[derive(SmartPointer)]` 可能最終展開為不同的東西。

#### 負 trait 約束

也有各種涉及負 trait 約束的解決方案。例如，您可以這樣修改 `CoerceUnsized`：
```rust
// Permit going from `Pin<impl Unpin>` to` Pin<impl Unpin>`
impl<P, U> CoerceUnsized<Pin<U>> for Pin<P>
where
    P: CoerceUnsized<U>,
    P: Deref<Target: Unpin>,
    U: Deref<Target: Unpin>,
{ }

// Permit going from `Pin<impl !Unpin>` to `Pin<impl !Unpin>`
impl<P, U> CoerceUnsized<Pin<U>> for Pin<P>
where
    P: CoerceUnsized<U>,
    P: core::ops::Deref<Target: !Unpin>,
    U: core::ops::Deref<Target: !Unpin>,
{ }
```
此 RFC 不提議這樣做，因為這是一個破壞性變更，且 `PinCoerceUnsized` 或 `DerefPure` 解決方案更簡單。這個解決方案在[穩定化底層 trait 的 pre-RFC][pre-rfc] 中有更詳細的討論。

## 先前技術
[prior-art]: #prior-art

### 穩定化功能子集

有幾個先前的例子，其中因各種原因被阻止穩定化的不穩定功能，我們能夠透過縮小範圍並穩定化子集來取得進展。

- 最近的例子是[任意 self 型別 RFC][ast]，[在那裡提議縮小範圍][ast-scope]以不阻礙功能的進展。
- 另一個例子是 [trait 中的 async fn 功能][rpit]。儘管由於功能缺失部分，在公共 API 的 crate 中使用它尚不建議，但它已被穩定化。

之前已有[穩定化底層 trait 的嘗試][pre-rfc]，但進展不大。因此，此 RFC 提議縮小範圍，改為穩定化一個 derive 巨集。

[ast-scope]: https://github.com/rust-lang/rfcs/pull/3519#discussion_r1492385549
[rpit]: https://blog.rust-lang.org/2023/12/21/async-fn-rpit-in-traits.html

### 輸出不穩定的巨集

Rust 測試框架被認為是不穩定的，與之互動的唯一穩定方式是透過 `#[test]` 屬性巨集。該巨集的輸出使用了測試框架的不穩定內部機制。這允許測試框架在未來進行更改。

另請注意，`pin!` 巨集展開為使用不穩定功能的內容，但其理由與 `#[derive(SmartPointer)]` 和 `#[test]` 有所不同。

## 未解決問題
[unresolved-questions]: #unresolved-questions

名稱仍有討論空間。

`#[derive(SmartPointer)]` 這個名稱有些不盡如人意，因為智慧指標通常希望實作一些此巨集不會展開的 trait。最突出的是，任何智慧指標都應該實作 `Deref` 或 `Receiver`。事實上，這個巨集只是說此指標可以與非定大小和動態分派一起使用。

我們將在穩定化之前確定最終名稱。

## 未來可能性
[future-possibilities]: #future-possibilities

此 RFC 的設計目標之一是讓 crate 能夠使用這個功能，而不會顯著限制底層 trait 的演進方式。作者希望未來能夠找到穩定化底層 trait 的方法。

此 RFC 範圍之外的事項之一是涉及自訂透明容器（類似於 [`Cell`]）的強制轉換。它們需要您以不同的 where 約束實作 trait。支援自訂透明容器作為此功能的未來擴展是有意義的。

我們也有可能能夠解除對結構體形狀的一些[限制][input-requirements]。目前的限制只是 [`DispatchFromDyn`] 今日所要求的，之前也出現過放寬這些限制的提案（例如，在 [pre-RFC][pre-rfc] 中）。

我們可以解除的限制的一個例子是非零大小欄位只有一個的限制（即必須是 `#[repr(transparent)]`）。這將允許智慧指標使用自訂分配器。（今天，`Box` 和 `Rc` 等型別只在使用預設零大小分配器時才能與 trait 物件一起使用。）

這也可以允許將值和參考計數存儲在兩個不同分配中的 `Rc` 和 `Arc` 實作，就像 C++ 的 `shared_ptr` 工作方式一樣。
```rust
#[derive(SmartPointer)]
pub struct Rc<T: ?Sized> {
    refcount: NonNull<Refcount>,
    value: NonNull<T>,
}
```
實作這個可能需要 `#[derive(SmartPointer)]` 巨集從語法上知道哪個欄位持有虛函式表。一個簡單的方法可以是說它必須是最後一個欄位，類比於也必須是最後一個欄位的非定大小欄位。另一個選項是新增另一個類似 `#[pointee]` 的屬性，必須標註在相關欄位上。

[ast]: https://github.com/rust-lang/rfcs/pull/3519
[pre-rfc]: https://internals.rust-lang.org/t/pre-rfc-flexible-unsize-and-coerceunsize-traits/18789
[`CoerceUnsized`]: https://doc.rust-lang.org/stable/core/ops/trait.CoerceUnsized.html
[`core::ops::CoerceUnsized`]: https://doc.rust-lang.org/stable/core/ops/trait.CoerceUnsized.html
[`DispatchFromDyn`]: https://doc.rust-lang.org/stable/core/ops/trait.DispatchFromDyn.html
[`core::ops::DispatchFromDyn`]: https://doc.rust-lang.org/stable/core/ops/trait.DispatchFromDyn.html
[unsafe-attribute]: https://github.com/rust-lang/rfcs/pull/3325
