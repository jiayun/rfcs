> 本文為 [RFC 2338](https://rust-lang.github.io/rfcs/2338-type-alias-enum-variants.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `type_alias_enum_variants`
- Start Date: 2018-02-15
- RFC PR: [rust-lang/rfcs#2338](https://github.com/rust-lang/rfcs/pull/2338)
- Rust Issue: [rust-lang/rust#49683](https://github.com/rust-lang/rust/issues/49683)

## 摘要
[summary]: #summary

本 RFC 提議允許透過型別別名存取列舉的變體（variants）。這能讓開發者透過將列舉封裝在別名中來實現更好的抽象化與資訊隱藏，而無需另外建立新的列舉型別，也不需要進行「別名」列舉之間的相互轉換。

## 動機
[motivation]: #motivation

雖然型別別名提供了一種封裝型別定義的有用手段，可用於隱藏實作細節或提供更符合人體工學的 API，但目前的替換原則在面對列舉變體時會失效。我們理所當然地期望型別別名能夠完全取代原始型別規格，因此缺乏對別名列舉變體的有效支援，代表語言/型別系統在人體工學上存在一個缺口。這在將依賴項的介面公開給函式庫使用者，同時「隱藏」確切的實作細節時非常有用。至少有一些證據顯示人們之前曾詢問過這項功能。

由於 `Self` 也作為一種別名運作，這也應該讓 `Self` 能在更多地方被使用。

## 指引層次的說明
[guide-level-explanation]: #guide-level-explanation

一般而言，這裡簡單的解釋是：在與列舉變體相關的情況下，型別別名可以在目前必須使用原始型別定義的更多地方使用。列舉變體應盡可能如同指定了原始型別而非別名般運作。這應該讓型別別名比以前更容易學習，因為其適用性的例外情況更少了。

```rust
enum Foo {
    Bar(i32),
    Baz { i: i32 },
}

type Alias = Foo;

fn main() {
    let t = Alias::Bar(0);
    let t = Alias::Baz { i: 0 };
    match t {
        Alias::Bar(_i) => {}
        Alias::Baz { i: _i } => {}
    }
}
```

## 參考層次的說明
[reference-level-explanation]: #reference-level-explanation

若一個路徑指向別名內部，列舉變體的行為應如同別名被原始型別替換一樣。以下是一些邊界情況下新行為的範例：

```rust
type Alias<T> = Option<T>;

mod foo {
    pub use Alias::Some;
}

Option::<u8>::None // 不允許
Option::None::<u8> // 可以
Alias::<u8>::None // 不允許
Alias::None::<u8> // 可以
foo::Some::<u8> // 可以
```

以下是關於如何從別名路徑傳播型別引數的建議處理方式：

* 若前一個片段是型別（別名或列舉），變體片段會將其引數「贈予」給前一個片段。
* 若前一個片段不是型別（例如，是一個模組），變體片段會將引數視為變體列舉的引數。
* 在同時指定別名和變體的路徑中，型別引數必須在變體之後指定，而不是在被別名的型別之後。這將目前的行為延伸至列舉別名。

## 缺點
[drawbacks]: #drawbacks

若邊界情況使得實作行為過於複雜或難以推理別名替換，則不應採用此方案。

## 理由與替代方案
[alternatives]: #alternatives

此設計看起來是型別別名用途的直接延伸。從這個意義上說，主要的替代方案似乎是什麼都不做。目前有兩種解決方法：

1. 要求使用者實作包裝用的 `enum` 而非使用別名。這能隱藏更多資訊，因此可能提供更好的 API 穩定性。另一方面，這也強制需要裝箱（boxing）和拆箱（unboxing），會有執行期效能成本；而且在大多數其他情況下，API 穩定性本來就由使用者自行決定。

2. 透過 `use` 陳述式重新命名型別。這在沒有想要作為別名一部分填入的型別變數時提供了一個好的解決方案，但填入變數正是使用別名的主要動機使用案例之一。

因此，不實作別名列舉變體會使封裝或隱藏 API 部分內容變得更加困難。

## 未解決的問題
[unresolved]: #unresolved-questions

就目前所知，此時沒有任何未解決的問題。
