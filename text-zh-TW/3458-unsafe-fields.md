> 本文為 [RFC 3458](https://rust-lang.github.io/rfcs/3458-unsafe-fields.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`unsafe_fields`
- 開始日期：2023-07-13
- RFC PR：[rust-lang/rfcs#3458](https://github.com/rust-lang/rfcs/pull/3458)
- Rust Issue：[rust-lang/rust#132922](https://github.com/rust-lang/rust/issues/132922)

## 摘要

本 RFC 提議擴展 Rust 對安全衛生（safety hygiene）的工具支援，使其涵蓋攜帶函式庫安全不變量的具名欄位。因此，Rust 程式設計師將能夠使用 `unsafe` 關鍵字來標示某個具名欄位攜帶函式庫安全不變量；例如：

```rust
struct UnalignedRef<'a, T> {
    /// # Safety
    ///
    /// `ptr` is a shared reference to a valid-but-unaligned instance of `T`.
    unsafe ptr: *const T,
    _lifetime: PhantomData<&'a T>,
}
```

Rust 將強制要求對此類欄位的潛在無效化使用只能在 `unsafe` 區塊的上下文中發生，而 Clippy 的 [`missing_safety_doc`] lint 將檢查此類欄位是否附有安全性文件。

[`missing_safety_doc`]: https://rust-lang.github.io/rust-clippy/master/index.html#missing_safety_doc

## 動機

安全衛生是一種標示和記錄記憶體安全義務在何處產生以及在何處被履行的實踐。Rust 為此實踐提供了一些工具支援。例如，如果一個函式有必須由其呼叫者履行的安全義務，該函式*應該*被標記為 `unsafe`，並且*應該*提供關於其不變量的文件（這由 Clippy 透過 [`missing_safety_doc`] lint 選擇性地強制執行）。消費者*必須*使用 `unsafe` 關鍵字來呼叫它（這由 rustc 強制執行），並且*應該*解釋為何其安全義務已被履行（同樣由 Clippy 選擇性地強制執行）。

函式通常被標記為 `unsafe` 是因為它們涉及欄位的安全不變量。例如，[`Vec::set_len`] 是 `unsafe` 的，因為它直接操作其 `Vec` 的長度欄位，該欄位攜帶的不變量為：它小於 `Vec` 的容量，且 `Vec<T>` 中 0 到 `len` 之間的所有元素都是有效的 `T`。維護這些不變量至關重要；如果它們被違反，呼叫 `Vec` 的大多數其他方法將導致未定義行為。

[`Vec::set_len`]: https://doc.rust-lang.org/std/vec/struct.Vec.html#method.set_len

為了幫助確保此類不變量被維護，程式設計師可以將安全衛生技術應用於欄位，標示它們何時攜帶不變量，並記錄為何它們的使用滿足其不變量。例如，`zerocopy` crate 維護的政策是：具有安全不變量的欄位具有 `# Safety` 文件，且對這些欄位的使用發生在具有適當 `// SAFETY` 註解的 `unsafe` 區塊的詞法上下文中。

不幸的是，Rust 尚未為欄位安全衛生提供工具支援。由於 `unsafe` 關鍵字無法應用於欄位定義，Rust 無法強制要求對欄位的潛在無效化使用發生在 `unsafe` 區塊的上下文中，Clippy 也無法強制要求在定義或使用處存在安全性註解。本 RFC 的動機在於彌合此工具缺口所帶來的好處。

### 好處：改善欄位安全衛生

缺乏欄位安全衛生的工具支援使其實踐完全取決於程式設計師的紀律，因此在 Rust 生態系中相當罕見。標準函式庫中的欄位安全不變量的記錄既稀少又不一致；例如，在撰寫本文時，`Vec` 的容量不變量在內部有記錄，但其長度不變量則沒有。

使用 `unsafe` 區塊來標示對具有安全不變量的欄位的危險使用的做法極為罕見，因為 Rust 透過 `unused_unsafe` lint 主動對此實踐發出警告。

另一種方式是，Rust 的可見性機制可以被（濫）用來幫助強制危險使用發生在 `unsafe` 區塊中，方法是將型別定義包裝在一個封閉的 `def` 模組中，透過 `unsafe` 函式來中介建構和存取；例如：

```rust
/// Used to mediate access to `UnalignedRef`'s conceptually-unsafe fields.
///
/// No additional items should be placed in this module. Impl's outside of this module should
/// construct and destruct `UnalignedRef` solely through `from_raw` and `into_raw`.
mod def {
    pub struct UnalignedRef<'a, T> {
        /// # Safety
        ///
        /// `ptr` is a shared reference to a valid-but-unaligned instance of `T`.
        pub(self) unsafe ptr: *const T,
        pub(self) _lifetime: PhantomData<&'a T>,
    }

    impl<'a, T> UnalignedRef<'a, T> {
        /// # Safety
        ///
        /// `ptr` is a shared reference to a valid-but-unaligned instance of `T`.
        pub(super) unsafe fn from_raw(ptr: *const T) -> Self {
            Self { ptr, _lifetime: PhantomData }
        }

        pub(super) fn into_raw(self) -> *const T {
            self.ptr
        }
    }
}

pub use def::UnalignedRef;
```

這種技術帶來顯著的語言摩擦，且在需要分割借用時可能不可行。因此，這種方法在 Rust 生態系中並不常見。

我們希望支援和獎勵良好欄位安全衛生的工具將使這種實踐在 Rust 生態系中更加普遍。

### 好處：改善函式安全衛生

Rust 的安全工具確保 `unsafe` 操作只能在 `unsafe` 區塊或 `unsafe` 函式的詞法上下文中發生。當某個操作的安全義務無法在進入 `unsafe` 區塊之前完全履行時，其所在的函式本身必須是 `unsafe` 的。這個工具提示引導程式設計師走向良好的函式安全衛生。

缺乏欄位安全衛生的工具支援削弱了這個提示。[`Vec::set_len`] 方法*必須*被標記為 `unsafe`，因為它將維護 `Vec` 安全不變量的責任委託給了呼叫者。然而，[`Vec::set_len`] 的實作並不包含任何明確的 `unsafe` 操作。因此，沒有工具提示建議此函式應該是不安全的——這樣做完全取決於程式設計師的紀律。

為欄位安全衛生提供工具支援將彌合函式安全衛生工具中的這個缺口。

### 好處：使不安全的 Rust 更容易審計

作為改善函式和欄位安全衛生的結果，審計內部不安全抽象的過程將在至少兩個方面變得更容易。首先，如前所述，我們預期欄位安全衛生的工具支援將鼓勵程式設計師記錄其欄位何時攜帶安全不變量。

其次，我們預期良好的欄位安全衛生將縮小安全審計的範圍。目前，要評估一個 `unsafe` 區塊的健全性，審查者*僅僅*檢查 `unsafe` 程式碼是不夠的；`unsafe` 程式碼所依賴的不變量也可能在安全程式碼中被違反。如果 `unsafe` 程式碼依賴於欄位安全不變量，這些不變量目前可以在這些欄位可見的任何安全（或不安全）上下文中被違反。只要 Rust 允許安全不變量在安全程式碼中被遠端違反，不安全程式碼的審計就必須考慮遠端的安全程式碼。（參見 [*The Scope of Unsafe*]。）

[*The Scope of Unsafe*]: https://www.ralfj.de/blog/2016/01/09/the-scope-of-unsafe.html

對於實踐良好安全衛生的 crate，審查者大多能夠將對遠端例程的審查限制在僅 `unsafe` 程式碼。

## 指南級說明

安全不變量是關於電腦在某時刻 *t* 的任何布林陳述，它應該保持為真，否則可能會產生未定義行為。語言安全不變量由 Rust 本身施加，絕不可被違反；例如，`NonZeroU8` 絕對*不能*為 0。

相比之下，函式庫安全不變量由 API 施加。例如，`str` 封裝了有效的 UTF-8 位元組，其大部分 API 假設這是成立的。此不變量可以暫時被違反，只要不呼叫假設此安全不變量成立的程式碼即可。

安全衛生是標示和記錄記憶體安全義務在何處產生以及在何處被履行的實踐。要標示某個欄位攜帶函式庫安全不變量，請在其宣告中使用 `unsafe` 關鍵字並記錄其不變量；例如：

```rust
pub struct UnalignedRef<'a, T> {
    /// # Safety
    ///
    /// `ptr` is a shared reference to a valid-but-unaligned instance of `T`.
    unsafe ptr: *const T,
    _lifetime: PhantomData<&'a T>,
}
```

您應該在任何攜帶與其型別所提供的不變量不同的函式庫安全不變量的欄位上使用 `unsafe` 關鍵字。

`unsafe` 欄位修飾符僅適用於具名欄位。您應該避免將函式庫安全不變量附加到未命名欄位。

Rust 提供工具來幫助您維護良好的欄位安全衛生。Clippy 的 [`missing_safety_doc`] lint 檢查 `unsafe` 欄位是否附有安全性文件。

Rust 編譯器強制要求對 `unsafe` 欄位的可能違反其不變量的使用——即初始化、寫入、參考和複製——必須在 `unsafe` 區塊的上下文中發生。例如，編譯此程式：

```rust
#![forbid(unsafe_op_in_unsafe_fn)]

pub struct Alignment {
    /// SAFETY: `pow` must be between 0 and 29 (inclusive).
    pub unsafe pow: u8,
}

impl Alignment {
    pub fn new(pow: u8) -> Option<Self> {
        if pow > 29 {
            return None;
        }

        Some(Self { pow })
    }

    pub fn as_log(self) -> u8 {
        self.pow
    }

    /// # Safety
    ///
    /// The caller promises to not write a value greater than 29 into the returned reference.
    pub unsafe fn as_mut_log(&mut self) -> &mut u8 {
        &mut self.pow
    }
}
```

...會產生以下錯誤：

```
error[E0133]: initializing type with an unsafe field is unsafe and requires unsafe block
  --> src/lib.rs:14:14
   |
14 |         Some(Self { pow })
   |              ^^^^^^^^^^^^ initialization of struct with unsafe field
   |
   = note: unsafe fields may carry library invariants

error[E0133]: use of unsafe field is unsafe and requires unsafe block
  --> src/lib.rs:18:9
   |
18 |         self.pow
   |         ^^^^^^^^ use of unsafe field
   |
   = note: unsafe fields may carry library invariants

error[E0133]: use of unsafe field is unsafe and requires unsafe block
  --> src/lib.rs:25:14
   |
25 |         &mut self.pow
   |              ^^^^^^^^ use of unsafe field
   |
   = note: for more information, see <https://doc.rust-lang.org/nightly/edition-guide/rust-2024/unsafe-op-in-unsafe-fn.html>
   = note: unsafe fields may carry library invariants
note: an unsafe function restricts its caller, but its body is safe by default
  --> src/lib.rs:24:5
   |
24 |     pub unsafe fn as_mut_log(&mut self) -> &mut u8 {
   |     ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
note: the lint level is defined here
  --> src/lib.rs:1:38
   |
1  | #![forbid(unsafe_op_in_unsafe_fn)]
   |           ^^^^^^^^^^^^^^^^^^^^^^

For more information about this error, try `rustc --explain E0133`.
```

...這些錯誤可以透過將使用處包裝在 `unsafe { ... }` 區塊中來解決；例如：

```diff
  #![forbid(unsafe_op_in_unsafe_fn)]

  pub struct Alignment {
      /// SAFETY: `pow` must be between 0 and 29 (inclusive).
      pub unsafe pow: u8,
  }

  impl Alignment {
      pub fn new(pow: u8) -> Option<Self> {
          if pow > 29 {
              return None;
          }
-         Some(Self { pow })
+         // SAFETY: We have ensured that `pow <= 29`.
+         Some(unsafe { Self { pow } })
      }

      pub fn as_log(self) -> u8 {
-         self.pow
+         // SAFETY: Copying `pow` does not violate its invariant.
+         unsafe { self.pow }
      }

      /// # Safety
      ///
      /// The caller promises to not write a value greater than 29 into the returned reference.
      pub unsafe fn as_mut_log(&mut self) -> &mut u8 {
-         &mut self.pow
+         // SAFETY: The caller promises not to violate `pow`'s invariant.
+         unsafe { &mut self.pow }
      }
  }
```

您可以使用 `unsafe` 來標示某個型別放寬了其型別的函式庫安全不變量；例如：

```rust
struct MaybeInvalidStr {
    /// SAFETY: `maybe_invalid` may not contain valid UTF-8. Nonetheless, it MUST always contain
    /// initialized bytes (per language safety invariant on `str`).
    unsafe maybe_invalid: str
}
```

...但您*必須*確保該欄位在被丟棄之前是可以安全丟棄的。`str` 受到其包含有效 UTF-8 的函式庫安全不變量的約束，但因為它是平凡可解構的，所以不需要採取特別措施來確保它處於安全可丟棄的狀態。

相比之下，`Box` 有一個非平凡的解構子，要求其參照物具有與分配時相同的大小和對齊。僅僅在 `Box` 欄位上添加 `unsafe` 修飾符，例如：

```rust
struct BoxedErased {
    /// SAFETY: `data`'s logical type has `type_id`.
    unsafe data: Box<[MaybeUninit<u8>]>,
    /// SAFETY: See [`BoxErased::data`].
    unsafe type_id: TypeId,
}

impl BoxedErased {
    fn new<T: 'static>(src: Box<T>) -> Self {
        let data = …; // cast `Box<T>` to `Box<[MaybeUninit<u8>]>`
        let type_id = TypeId::of::<T>();
        // SAFETY: …
        unsafe {
            BoxedErased {
                data,
                type_id,
            }
        }
    }
}
```

...並不能確保在安全上下文中使用 `BoxedErased` 或其 `data` 欄位不會導致未定義行為：也就是說，如果 `BoxedErased` 或其 `data` 欄位被丟棄，其解構子可能導致未定義行為。

在這種情況下，您可以透過將有問題的欄位包裝在 `ManuallyDrop` 中來避免未定義行為的可能性；例如：

```diff
  struct BoxedErased {
      /// SAFETY: `data`'s logical type has `type_id`.
-     unsafe data: Box<[MaybeUninit<u8>]>,
    /// SAFETY: See [`BoxedErased::data`].
+     unsafe data: ManuallyDrop<Box<[MaybeUninit<u8>]>>,
      unsafe type_id: TypeId,
  }
```

### 何時*不*使用不安全欄位

#### 放寬語言不變量

`unsafe` 修飾符僅適用於標示*函式庫*安全不變量。它對*語言*安全不變量沒有影響，而語言安全不變量*絕不*可被違反。例如，這是一個不健全的 API：

```rust
struct Zeroed<T> {
    // SAFETY: The value of `zeroed` consists only of bytes initialized to `0`.
    unsafe zeroed: T,
}

impl<T> Zeroed<T> {
    pub fn zeroed() -> Self {
        unsafe { Self { zeroed: core::mem::zeroed() }}
    }
}
```

...因為 `Zeroed::<NonZeroU8>::zeroed()` 會導致未定義行為。

#### 標示正確性不變量

函式庫*正確性*不變量是由 API 施加的不變量，其違反不得導致未定義行為。在以下範例中，不安全程式碼可以依賴 `alignment_pow` 的不變量，但不能依賴 `size` 的不變量：

```rust
struct Layout {
    /// The size of a type.
    ///
    /// # Invariants
    ///
    /// For well-formed layouts, this value is less than `isize::MAX` and is a multiple of the alignment.
    /// To accommodate incomplete layouts (i.e., those missing trailing padding), this is not a safety invariant.
    pub size: usize,
    /// The log₂(alignment) of a type.
    ///
    /// # Safety
    ///
    /// `alignment_pow` must be between 0 and 29.
    pub unsafe alignment_pow: u8,
}
```

`unsafe` 修飾符應只用於具有*安全*不變量的欄位，而非僅具有正確性不變量的欄位。

我們也可以想像上述範例的一個變體，其中 `alignment_pow` 像 `size` 一樣不攜帶安全不變量。最終，某個欄位是否應該是 `unsafe` 取決於程式設計師的偏好和 API 需求。

### 完整範例

以下範例展示了欄位安全支援如何應用於建構一個具有小安全邊界的實用抽象
（[playground](https://play.rust-lang.org/?version=nightly&mode=debug&edition=2024&gist=e8aa2af933f5bf4892d1be951062538d)）：

```rust
#![deny(
    unfulfilled_lint_expectations,
    clippy::missing_safety_doc,
    clippy::undocumented_unsafe_blocks,
)]

use std::{
    cell::UnsafeCell,
    ops::{Deref, DerefMut},
    sync::Arc,
};

/// An `Arc` that provides exclusive access to its referent.
///
/// A `UniqueArc` may have any number of `KeepAlive` handles which ensure that
/// the inner value is not dropped. These handles only control dropping, and do
/// not provide read or write access to the value.
pub struct UniqueArc<T: 'static> {
    /// # Safety
    ///
    /// While this `UniqueArc` exists, the value pointed by this `arc` may not
    /// be accessed (read or written) other than via this `UniqueArc`.
    unsafe arc: Arc<UnsafeCell<T>>,
}

/// Keeps the parent [`UniqueArc`] alive without providing read or write access
/// to its value.
pub struct KeepAlive<T> {
    /// # Safety
    ///
    /// `T` may not be accessed (read or written) via this `Arc`.
    #[expect(unused)]
    unsafe arc: Arc<UnsafeCell<T>>,
}

impl<T> UniqueArc<T> {
    /// Constructs a new `UniqueArc` from a value.
    pub fn new(val: T) -> Self {
        let arc = Arc::new(UnsafeCell::new(val));
        // SAFETY: Since we have just created `arc` and have neither cloned it
        // nor leaked a reference to it, we can be sure `T` cannot be read or
        // accessed other than via this particular `arc`.
        unsafe { Self { arc } }
    }

    /// Releases ownership of the enclosed value.
    ///
    /// Returns `None` if any `KeepAlive`s were created but not destroyed.
    pub fn into_inner(self) -> Option<T> {
        // SAFETY: Moving `arc` out of `Self` releases it from its safety
        // invariant.
        let arc = unsafe { self.arc };
        Arc::into_inner(arc).map(UnsafeCell::into_inner)
    }

    /// Produces a `KeepAlive` handle, which defers the destruction
    /// of the enclosed value.
    pub fn keep_alive(&self) -> KeepAlive<T> {
        // SAFETY: By invariant on `KeepAlive::arc`, this clone will never be
        // used for accessing `T`, as required by `UniqueArc::arc`. The one
        // exception is that, if a `KeepAlive` is the last reference to be
        // dropped, then it will drop the inner `T`. However, if this happens,
        // it means that the `UniqueArc` has already been dropped, and so its
        // invariant will not be violated.
        unsafe {
            KeepAlive {
                arc: self.arc.clone(),
            }
        }
    }
}

impl<T> Deref for UniqueArc<T> {
    type Target = T;

    fn deref(&self) -> &T {
        // SAFETY: We do not create any other owning references to `arc` - we
        // only dereference it below, but do not clone it.
        let arc = unsafe { &self.arc };
        let ptr = UnsafeCell::get(arc);
        // SAFETY: We satisfy all requirements for pointer-to-reference
        // conversions [1]:
        // - By invariant on `&UnsafeCell<T>`, `ptr` is well-aligned, non-null,
        //   dereferenceable, and points to a valid `T`.
        // - By invariant on `Self::arc`, no other `Arc` references exist to
        //   this value which will be used for reading or writing. Thus, we
        //   satisfy the aliasing invariant of `&` references.
        //
        // [1] https://doc.rust-lang.org/1.85.0/std/ptr/index.html#pointer-to-reference-conversion
        unsafe { &*ptr }
    }
}

impl<T> DerefMut for UniqueArc<T> {
    fn deref_mut(&mut self) -> &mut T {
        // SAFETY: We do not create any other owning references to `arc` - we
        // only dereference it below, but do not clone it.
        let arc = unsafe { &mut self.arc };
        let val = UnsafeCell::get(arc);
        // SAFETY: We satisfy all requirements for pointer-to-reference
        // conversions [1]:
        // - By invariant on `&mut UnsafeCell<T>`, `ptr` is well-aligned,
        //   non-null, dereferenceable, and points to a valid `T`.
        // - By invariant on `Self::arc`, no other `Arc` references exist to
        //   this value which will be used for reading or writing. Thus, we
        //   satisfy the aliasing invariant of `&mut` references.
        //
        // [1] https://doc.rust-lang.org/1.85.0/std/ptr/index.html#pointer-to-reference-conversion
        unsafe { &mut *val }
    }
}
```

## 參考級說明

### 語法

[`StructField` 語法][struct syntax]，用於結構體、列舉和聯合體的具名欄位，將被更新以在欄位 `IDENTIFIER` 之前容納一個選用的 `unsafe` 關鍵字：

```diff
 StructField :
   OuterAttribute*
   Visibility?
+  unsafe?
   IDENTIFIER : Type
```

[struct syntax]: https://doc.rust-lang.org/stable/reference/items/structs.html#structs

在[此功能對聯合體的影響](#安全聯合體)確定之前，不安全欄位在聯合體上的使用將繼續被禁止。

### 語義

標記為 `unsafe` 的欄位的投影必須在 `unsafe` 的上下文中發生。

Clippy 的 [`missing_safety_doc`] lint 確保此類欄位附有安全性文件。

## 理由與替代方案

本提案的設計主要由三個原則指導：

1. [**不安全欄位標示安全不變量**](#原則不安全欄位標示安全不變量)
   如果一個欄位相對於其封閉型別攜帶任意函式庫安全不變量，它*應該*被標記為 `unsafe`。
2. [**不安全的使用始終是不安全的**](#原則不安全的使用始終是不安全的)
   對 `unsafe` 欄位的可能違反其不變量的使用*必須*在 `unsafe` 區塊的範圍內發生。
3. [**安全的使用通常是安全的**](#原則安全的使用通常是安全的)
   對 `unsafe` 欄位的不可能違反其不變量的使用*不應該*需要 unsafe 區塊。

本 RFC 將前兩個原則置於第三個之前。我們相信這樣做的好處——更廣泛的實用性、更一致的工具支援，以及簡化的安全衛生故事——超過了其成本，即[警報疲勞](#警報疲勞)。第三個原則促使我們權衡這個成本。

### 原則：不安全欄位標示安全不變量

> 如果一個欄位攜帶函式庫安全不變量，它*應該*被標記為 `unsafe`。

我們採用此原則是因為它與 `unsafe` 關鍵字在其他宣告位置的用途一致，在那裡它向 `unsafe` 項目的消費者發出信號，表明其使用取決於維護安全不變量；例如：

- `unsafe` 特徵標示其攜帶必須由實作者維護的安全不變量。
- `unsafe` 函式標示其攜帶必須由呼叫者維護的安全不變量。

### 原則：不安全的使用始終是不安全的

> 對 `unsafe` 欄位的可能違反其不變量的使用*必須*在 `unsafe` 區塊的範圍內發生。

我們採用此原則是因為它與 `unsafe` 關鍵字應用於其他宣告時施加的要求一致；例如：

- `unsafe` 特徵只能透過 `unsafe impl` 來實作。
- `unsafe` 函式只能在 `unsafe` 區塊的範圍內呼叫。

### 原則：安全的使用通常是安全的

> 對 `unsafe` 欄位的不可能違反其不變量的使用*不應該*需要 unsafe 區塊。

良好的安全衛生是一種社會契約，對該契約的遵守將取決於實踐它的使用者體驗。我們採用此原則作為滿足前兩個原則的設計之間的強制函式。在其他條件相同的情況下，我們優先考慮最小化不必要使用 `unsafe` 的設計。

### 替代方案

這些原則有效地限制了欄位安全衛生工具的設計空間；我們考慮過的替代方案與這些原則中的一個或多個相衝突。

#### 不安全變體

我們提議 `unsafe` 關鍵字按每個欄位單獨適用。另一種方式是，我們可以想像它按每個建構子適用；例如：

```rust
// SAFETY: ...
unsafe struct Example {
    foo: X,
    bar: Y,
    baz: Z,
}

enum Example {
    Foo,
    // SAFETY: ...
    unsafe Bar(baz)
}
```

對於具有多個不安全欄位的結構體和列舉變體，這種替代方案有語法上的優勢：每個具有安全不變量的列舉變體或結構體只需輸入一次 `unsafe` 關鍵字。

然而，在混合了安全和不安全欄位的結構體和列舉變體中，這種替代方案剝奪了程式設計師區分概念上安全和不安全欄位的機制。因此，基於此機制建構的任何安全工具都必須假設此類變體的*所有*欄位在概念上都是不安全的，要求程式設計師即使在消費「安全」欄位時也要使用 `unsafe`。這違反了[*原則：安全的使用通常是安全的*](#原則安全的使用通常是安全的)。

#### 欄位移動是安全的

我們提議所有對 `unsafe` 欄位的使用都需要 `unsafe`，包括讀取。另一種方式是，我們可以考慮使讀取成為安全的。然而，一個欄位可能攜帶會被讀取違反的不變量。在[*完整範例*](#完整範例)中，`KeepAlive<T>::arc` 被標記為 `unsafe`，因為它攜帶了這樣的不變量：

```rust
/// Keeps the parent [`UniqueArc`] alive without providing read or write access
/// to its value.
pub struct KeepAlive<T> {
    /// # Safety
    ///
    /// `T` may not be accessed (read or written) via this `Arc`.
    unsafe arc: Arc<UnsafeCell<T>>,
}
```

允許 `arc` 被安全地從 `KeepAlive<T>` 中移出會造成使用 `arc` 是安全的錯誤印象——實際上並非如此。透過要求 `unsafe` 來讀取 `arc`，Rust 的安全工具確保了狹窄的安全邊界：使用者被迫在存取 `arc` 時為自己的行為辯護（它記錄了與 `KeepAlive` 相關的安全條件），而不是在與 `UnsafeCell<T>` 的下游互動中（其方法必然只提供一般性指導）。因此，我們要求將不安全欄位從其封閉型別中移出需要 `unsafe`。

#### 欄位複製是安全的

我們提議所有對不安全欄位的使用都需要 `unsafe`，包括複製。另一種方式是，我們可以考慮使欄位複製成為安全的。然而，一個欄位可能攜帶會因複製而被違反的不變量。例如，考慮一個 `&'static RefCell<T>` 型別的欄位，它對 `T` 的值施加了不變量。在這種替代提案中，此類欄位可以被安全地從其封閉型別中複製出來，然後透過 `RefCell` 的 API 安全地進行可變操作。因此，我們要求將不安全欄位從其封閉型別中複製出來需要 `unsafe`。

#### Copy 實作是安全的

我們提議 `Copy` 有條件地不安全實作；也就是說，對於具有不安全欄位的型別，實作 `Copy` 需要 `unsafe` 修飾符。另一種方式是，我們可以想像保留 Rust 目前的行為，即 `Copy` 對所有型別都是無條件安全可實作的；例如：

```rust
struct UnalignedMut<'a, T> {
    /// # Safety
    ///
    /// `ptr` is an exclusive reference to a valid-but-unaligned instance of `T`.
    unsafe ptr: *mut T,
    _lifetime: PhantomData<&'a T>,
}

impl<'a, T> Copy for UnalignedMut<'a, T> {}

impl<'a, T> Clone for UnalignedMut<'a, T> {
    fn clone(&self) -> Self {
        *self
    }
}
```

然而，`ptr` 欄位引入了一個宣告處的安全義務，在任何使用處都沒有透過 `unsafe` 來履行；這違反了[**原則：不安全的使用始終是不安全的**](#原則不安全的使用始終是不安全的)。

#### 禁止非平凡解構子

如果程式設計師將 `unsafe` 修飾符應用於具有非平凡解構子的欄位，並將其不變量放寬到超出該欄位解構子所需的範圍，Rust 無法防止在安全上下文中不健全地使用該欄位。這看似是對[**原則：不安全的使用始終是不安全的**](#原則不安全的使用始終是不安全的)的輕微違反。我們透過記錄此類欄位嚴重違反良好安全衛生來解決此問題，並接受此文件被忽略的風險。此風險被流行率所降低：我們認為將欄位的不變量放寬到超出其解構子要求的情況是欄位攜帶放寬不變量的罕見子集，而後者本身是欄位攜帶安全不變量的罕見子集。

另一種方式是，我們先前考慮過此風險可以透過要求 `unsafe` 欄位具有平凡解構子來避免，類似於聯合體欄位，要求 `unsafe` 欄位型別必須是 `Copy` 或 `ManuallyDrop`。

不幸的是，我們發現採用這種方法會與我們的設計原則相矛盾，並使函式庫作者陷入不可能的困境。為了說明，假設一位函式庫作者目前提供了以下形狀的 API：

```rust
pub struct SafeAbstraction {
    pub safe_field: NotCopy,
    // SAFETY: [some additive invariant]
    unsafe_field: Box<NotCopy>,
}
```

...而一位下游使用者目前這樣消費此 API：

```rust
let val = SafeAbstraction::default();
let SafeAbstraction { safe_field, .. } = val;
```

然後，`unsafe` 欄位穩定化了，函式庫作者嘗試重構其 crate 以使用它們。他們將 `unsafe_field` 標記為 `unsafe`，並——忠實地遵循 rustc 診斷的建議——將欄位包裝在 `ManuallyDrop` 中：

```rust
pub struct SafeAbstraction {
    pub safe_field: NotCopy,
    // SAFETY: [some additive invariant]
    unsafe unsafe_field: ManuallyDrop<Box<NotCopy>>,
}
```

但是，為了避免記憶體洩漏，他們現在還必須提供一個 `Drop` 實作；例如：

```rust
impl Drop for SafeAbstraction {
    fn drop(&mut self) {
        // SAFETY: `unsafe_field` is in a library-valid
        // state for its type.
        unsafe { ManuallyDrop::drop(&mut self.unsafe_field) }
    }
}
```

這是一個破壞語義版本控制的變更。如果函式庫作者這樣做，上述下游程式碼將不再能編譯。在這個情境中，函式庫作者無法使用 `unsafe` 來標示此欄位攜帶安全不變量；這*既*是對[**原則：不安全欄位標示安全不變量**](#原則不安全欄位標示安全不變量)的硬性違反，*也*是（在要求平凡的 `unsafe` drop 膠合碼方面）對[**原則：安全的使用通常是安全的**](#原則安全的使用通常是安全的)的違反。

#### 不安全包裝型別

本 RFC 提議在 Rust 語言中擴展對欄位（不）安全性的第一級支援。另一種方式是，我們可以嘗試利用 Rust 現有的可見性和安全機制來達到相同效果。乍看之下，這似乎是可行的；定義一個只提供不安全初始化和存取其值的包裝器是很簡單的：

```rust
#[repr(transparent)]
pub struct Unsafe<T: ?Sized>(T);

impl<T: ?Sized> Unsafe<T> {

    pub fn new(val: T) -> Self
    where
        T: Sized
    {
        Self(val)
    }

    pub unsafe fn as_ref(&self) -> &T {
        &self.0
    }

    pub unsafe fn as_mut(&mut self) -> &mut T {
        &mut self.0
    }

    pub unsafe fn into_inner(self) -> T
    where
        T: Sized
    {
        self.0
    }
}
```

然而，這無法達到第一級欄位安全支援所提供的保證。其存取器的安全條件繼承了 `Unsafe` 被讀取或參考的來源欄位的安全條件。因此，使用此包裝器時必須撰寫的安全證明取決於程式的資料流。

更糟糕的是，某些危險的流程完全不需要 `unsafe`。例如，相同型別的不安全欄位可以在具有不同不變量的欄位之間進行洗白；安全程式碼可以交換 `Even` 和 `Odd` 的 `val`：

```rust
struct Even {
    val: Unsafe<usize>,
}

struct Odd {
    val: Unsafe<usize>,
}
```

我們可以透過在 `Unsafe` 中添加一個編碼外部資料型別 `O` 的型別參數來堵住這個特定的漏洞；例如：

```rust
#[repr(transparent)]
pub struct Unsafe<O: ?Sized, T: ?Sized>(PhantomData<O>, T);
```

然而，仍然可以在同一型別內交換不安全欄位；例如，安全程式碼可以自由交換此假設向量的 `len` 和 `cap` 的值：

```rust
struct Vec<T> {
    alloc: Unsafe<Self, *mut T>,
    len: Unsafe<Self, usize>,
    cap: Unsafe<Self, usize>,
}
```

[`unsafe-fields`](https://crates.io/crates/unsafe-fields) crate 透過使用持有欄位名稱雜湊的 const 泛型來擴展 `Unsafe` 以堵住這個漏洞。即便如此，安全程式碼仍然可以在同一型別的不同實例之間交換相同的不安全欄位（例如，交換上述 `Vec` 的兩個實例的 `len`）。

這些挑戰促使了對欄位安全工具的第一級支援。

#### 更多語法粒度

本 RFC 提議的規則是*標記為 `unsafe` 的欄位使用起來是不安全的*。此規則足夠靈活以處理任意欄位不變量，但——在某些情境中——要求使用者撰寫平凡的安全註解。例如，在某些情境中，不安全欄位讀取起來是平凡健全的：

```rust
struct Even {
    /// # Safety
    ///
    /// `val` is an even number.
    val: u8,
}

impl Into<u8> for Even {
    fn into(self) -> u8 {
        // SAFETY: Reading this `val` cannot
        // violate its invariant.
        unsafe { self.val }
    }
}
```

在其他情境中，不安全欄位 `&`-參考是平凡健全的（但 `&mut`-參考不是）。

由於編譯器不可能從型別導向分析中精確確定不安全欄位的安全需求，我們必須*要麼*選擇一個適用於所有情境的使用規則（即本 RFC 採用的方法），*要麼*為使用者提供一個向編譯器傳達其需求的機制。在此，我們探討這種替代方案。

語法旋鈕的設計空間是廣闘的。例如，我們可以要求使用者列舉需要 `unsafe` 的操作；例如：

- `unsafe(init,&mut,&,read)`（一切都是不安全的）
- `unsafe(init,&mut,&)`（除了讀取之外一切都是不安全的）
- `unsafe(init,&mut)`（除了讀取和 `&`-參考之外一切都是不安全的）
- 等等。

除了無參數 `unsafe()` 的語義不明確之外，此設計的缺點是最寬鬆的（因此最危險的）語義是最省力的。為了減輕這一點，我們可以想像反轉修飾符的極性：

- `safe(read)` 除了讀取之外的所有操作都是安全的
- `safe(read,&)` 除了讀取和 `&`-參考之外的所有操作都是安全的
- 等等。

...但在 Rust 現有安全工具的上下文中，使用 `safe` 來標示安全不變量的存在可能太令人驚訝了。

另一種方式是，如果我們確信操作存在層次結構，可以透過讓一個修飾符的存在暗示其他修飾符來改善 API 的簡潔性（例如，`unsafe(&mut)` 可以標示初始化、可變操作和 `&mut`-參考是不安全的）。然而，這要求使用者內化此層次結構，否則可能為其不變量選擇錯誤的修飾符。

雖然我們無法在此探索語法修飾符的整個設計空間，但我們廣泛地認為其額外的複雜性超過了我們提議的設計。我們提議的規則——*標記為 `unsafe` 的欄位使用起來是不安全的*——既在教學上簡單又具有防故障性；也就是說，只要一個欄位被標記為 `unsafe`，它就不可能在安全程式碼中被誤用以致其不變量被違反。

#### 混合語法旋鈕與包裝型別

本 RFC 討論中提出的一種替代方案建議結合語法旋鈕和包裝型別。簡而言之，將提供一個簡單的 [`Unsafe` 包裝型別](#不安全包裝型別)，以及兩個欄位安全修飾符：

- `unsafe`
  除了讀取之外的所有使用都是 `unsafe` 的。
- `unsafe(mut)`
  除了讀取和 `&`-參考之外的所有使用都是 `unsafe` 的。

在此提案下，程式設計師將使用 `unsafe`、`unsafe(mut)` 和 `Unsafe` 的某種組合來精確調整 Rust 的安全工具保護，取決於其不變量的危險性。

此方法的主要優勢是它導致[程式設計師必須撰寫「平凡」安全證明](#平凡安全證明)的情況相對較少。然而，它透過前置要求程式設計師想像其欄位的所有可能安全危險來實現這一點。這裡的錯誤可能導致虛假的安全感，因為 Rust 未能對實際上危險的使用要求 `unsafe`。相比之下，本 RFC 要求程式設計師僅在需要時才解決這些問題；例如，在您需要 `&`-參考一個欄位之前，您不需要面對這樣做是否*始終*是安全操作的問題。

此替代方案也繼承了 [`Unsafe` 包裝型別](#不安全包裝型別)的一些缺點；即操作 `Unsafe` 包裝值所需的安全證明取決於程式的資料流；必須追蹤包裝值到其來源欄位，以便檢查該欄位的安全文件。

相比之下，我們相信本 RFC 的提案在教學上更簡單且更不容易被誤用，而這些好處超過了其[缺點](#缺點)。

## 缺點

### 平凡安全證明

本提案的主要缺點是它——在某些情境中——需要撰寫「平凡」的安全證明。例如，僅僅讀取 `Vec` 的 `len` 欄位顯然不能使其不變量失效；儘管如此，此欄位如果被標記為 `unsafe`，讀取它也會是 `unsafe` 的。需要一個 `unsafe` 區塊和附帶的 `SAFETY` 註解。在大多數情況下，這是一次性的工作：維護者可以定義一個*安全的*存取器（即 [`Vec::len`](https://doc.rust-lang.org/std/vec/struct.Vec.html#method.len)）來封裝此證明。然而，在需要多個部分欄位借用的情況下，此類存取器無法被呼叫。[未來允許部分借用的語言擴展可能會解決此缺點。](#部分借用)

在極端情況下，對欄位安全工具感到沮喪的程式設計師可能會選擇繼續使用目前維護欄位不變量的方法。此類對安全工具的拒絕在 Rust 生態系中並非史無前例。即使在知名專案中，也不罕見地發現概念上不安全但未標記為 unsafe 的函式或 impl。更廣泛的 Rust 社群發現此類函式時，偶爾會引發爭議。

本 RFC 小心地不助長此類爭論；例如，[**原則：不安全欄位標示安全不變量**](#原則不安全欄位標示安全不變量)勸告程式設計師*應該*——但**不是***必須*——使用 `unsafe` 關鍵字標示欄位安全不變量。繼續遵循使用可見性來強制欄位安全不變量的現行慣例，既不是健全性問題也不是安全性問題。

## 先前技術

Rust 標準函式庫中的一些項目具有 `#[rustc_layout_scalar_valid_range_start]`、`#[rustc_layout_scalar_valid_range_end]` 或兩者兼有。這些項目的行為與此處描述的不安全欄位相同。這些項目很可能（雖然本 RFC 不要求）將被要求使用不安全欄位，這將減少標準函式庫的特殊處理。

## 未解決問題

- 如果限制的語法不改變，既是不安全又有 mut 限制的欄位上的關鍵字順序是什麼？

### 術語

本 RFC 定義了三個術語：*安全不變量*、*函式庫安全不變量*和*語言安全不變量*。這些術語的含義並非本 RFC 首創，而關於哪些術語應被賦予這些含義的問題[正在激烈爭論中](https://github.com/rust-lang/unsafe-code-guidelines/issues/539)。本 RFC 不規定其術語。不安全欄位工具的文件應反映更廣泛的共識，一旦達成共識。

## 未來可能性

### 部分借用

本提案的主要缺點是它——在某些情境中——需要撰寫「平凡」的安全證明。例如，僅僅讀取 `Vec` 的 `len` 欄位顯然不能使其不變量失效；儘管如此，此欄位如果被標記為 `unsafe`，讀取它也會是 `unsafe` 的。需要一個 `unsafe` 區塊和附帶的 `SAFETY` 註解。在大多數情況下，這是一次性的工作：維護者可以定義一個*安全的*存取器（即 [`Vec::len`](https://doc.rust-lang.org/std/vec/struct.Vec.html#method.len)）來封裝此證明。然而，在需要多個部分欄位借用的情況下，此類存取器無法被呼叫。未來允許部分借用的語言擴展將解決此缺點。

### 語法旋鈕與包裝型別

雖然我們有信心本 RFC 在設計空間中的替代方案中具有最佳的權衡，但這不是一扇單向門。對 `unsafe` 預設語義的變更可以在版本邊界上實現。本 RFC 也與未來添加某些[語法旋鈕](#更多語法粒度)和[包裝型別](#不安全包裝型別)的[組合](#混合語法旋鈕與包裝型別)是向前相容的。例如，除了本 RFC 的 `unsafe` 修飾符之外，還可以添加 `unsafe(<modifiers>)` 形式的額外變體（例如 `unsafe(mut)`）來標示某些使用子集始終是安全的。

### 安全聯合體

今天，聯合體為具有削減性*語言*不變量的欄位提供語言支援。聯合體可以安全地定義、建構和可變操作——但讀取需要 unsafe。因此，僅使用安全程式碼就可以將聯合體置於其欄位無法被健全讀取的狀態；例如
（[playground](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=1d816399559950ccae810c4a41fab4e9)）：

```rust
#[derive(Copy, Clone)] #[repr(u8)] enum Zero { V = 0 }
#[derive(Copy, Clone)] #[repr(u8)] enum One  { V = 1 }

union Tricky {
    a: (Zero, One),
    b: (One, Zero),
}

let mut tricky = Tricky { a: (Zero::V, One::V) };
tricky.b.0 = One::V;

// Now, neither `tricky.a` nor `tricky.b` are in a valid state.
```

此類聯合體的可能性使得改造安全存取機制變得棘手：因為定義或可變操作此聯合體不需要 unsafe，使讀取健全的不變量完全是隱式的。

推測性地，可能可以使聯合體欄位的削減性語言不變量變為*顯式*；例如：

```rust
union MaybeUninit<T> {
    uninit: (),
    unsafe(invalid) value: ManuallyDrop<T>,
}
```

透過版本邊界將今天隱式不安全的聯合體遷移到明天顯式不安全的聯合體，將為安全聯合體釋放語法空間。
