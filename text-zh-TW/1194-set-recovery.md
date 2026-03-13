> 本文為 [RFC 1194](https://rust-lang.github.io/rfcs/1194-set-recovery.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `set_recovery`
- Start Date: 2015-07-08
- RFC PR: [rust-lang/rfcs#1194](https://github.com/rust-lang/rfcs/pull/1194)
- Rust Issue: [rust-lang/rust#28050](https://github.com/rust-lang/rust/issues/28050)

## 概要

為 `std` 中的集合型別新增元素取回方法。

## 動機

集合有時被用作以某型別特定屬性為鍵的快取，但程式可能需要存取該型別的其他屬性以提升效率或實現特定功能。`std` 中的集合不會暴露其元素（無論是透過參考還是值），使得這種使用情境無法實現。

請參考以下範例：

```rust
use std::collections::HashSet;
use std::hash::{Hash, Hasher};

// The `Widget` type has two fields that are inseparable.
#[derive(PartialEq, Eq, Hash)]
struct Widget {
    foo: Foo,
    bar: Bar,
}

#[derive(PartialEq, Eq, Hash)]
struct Foo(&'static str);

#[derive(PartialEq, Eq, Hash)]
struct Bar(u32);

// Widgets are normally considered equal if all their corresponding fields are equal, but we would
// also like to maintain a set of widgets keyed only on their `bar` field. To this end, we create a
// new type with custom `{PartialEq, Hash}` impls.
struct MyWidget(Widget);

impl PartialEq for MyWidget {
    fn eq(&self, other: &Self) -> bool { self.0.bar == other.0.bar }
}

impl Eq for MyWidget {}

impl Hash for MyWidget {
    fn hash<H: Hasher>(&self, h: &mut H) { self.0.bar.hash(h); }
}

fn main() {
    // In our program, users are allowed to interactively query the set of widgets according to
    // their `bar` field, as well as insert, replace, and remove widgets.

    let mut widgets = HashSet::new();

    // Add some default widgets.
    widgets.insert(MyWidget(Widget { foo: Foo("iron"), bar: Bar(1) }));
    widgets.insert(MyWidget(Widget { foo: Foo("nickel"), bar: Bar(2) }));
    widgets.insert(MyWidget(Widget { foo: Foo("copper"), bar: Bar(3) }));

    // At this point, the user enters commands and receives output like:
    //
    // ```
    // > get 1
    // Some(iron)
    // > get 4
    // None
    // > remove 2
    // removed nickel
    // > add 2 cobalt
    // added cobalt
    // > add 3 zinc
    // replaced copper with zinc
    // ```
    //
    // However, `HashSet` does not expose its elements via its `{contains, insert, remove}`
    // methods,  instead providing only a boolean indicator of the elements's presence in the set,
    // preventing us from implementing the desired functionality.
}
```

## 詳細設計

為 `std::collections::{BTreeSet, HashSet}` 新增以下元素取回方法：

```rust
impl<T> Set<T> {
    // Like `contains`, but returns a reference to the element if the set contains it.
    fn get<Q: ?Sized>(&self, element: &Q) -> Option<&T>;

    // Like `remove`, but returns the element if the set contained it.
    fn take<Q: ?Sized>(&mut self, element: &Q) -> Option<T>;

    // Like `insert`, but replaces the element with the given one and returns the previous element
    // if the set contained it.
    fn replace(&mut self, element: T) -> Option<T>;
}
```

## 缺點

這會使集合的 API 變得更加複雜。

## 替代方案

維持現狀，不做任何修改。
