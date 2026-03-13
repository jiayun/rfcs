> 本文為 [RFC 1624](https://rust-lang.github.io/rfcs/1624-loop-break-value.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: loop_break_value
- Start Date: 2016-05-20
- RFC PR: [rust-lang/rfcs#1624](https://github.com/rust-lang/rfcs/pull/1624)
- Rust Issue: [rust-lang/rust#37339](https://github.com/rust-lang/rust/issues/37339)

## 摘要
[summary]: #summary

（這是對 [issue #961](https://github.com/rust-lang/rfcs/issues/961) 討論的結果，並且與 RFC
[352](https://github.com/rust-lang/rfcs/pull/352) 和
[955](https://github.com/rust-lang/rfcs/pull/955) 相關。）

讓 `loop { ... }` 運算式能夠透過 `break my_value;` 回傳一個值。

## 動機
[motivation]: #motivation

> Rust 是一種以運算式為導向的語言。目前迴圈結構作為運算式並不提供任何有用的值，
> 它們僅為了副作用而執行。但顯然存在一個「看起來很自然」的實際案例，
> 如[這個討論串](https://github.com/rust-lang/rfcs/issues/961)
> 和[這個] RFC 所描述的，迴圈運算式可以擁有有意義的值。我認為不允許這種情況
> 違背了 Rust 以運算式為導向的簡潔性。
> [golddranks 的評論](https://github.com/rust-lang/rfcs/issues/961#issuecomment-220820787)

以下是一些使用本 RFC 後可以更簡潔撰寫的範例：

```rust
// 沒有 loop-break-value：
let x = {
    let temp_bar;
    loop {
        ...
        if ... {
            temp_bar = bar;
            break;
        }
    }
    foo(temp_bar)
};

// 有 loop-break-value：
let x = foo(loop {
        ...
        if ... { break bar; }
    });

// 沒有 loop-break-value：
let computation = {
    let result;
    loop {
        if let Some(r) = self.do_something() {
            result = r;
            break;
        }
    }
    result.do_computation()
};
self.use(computation);

// 有 loop-break-value：
let computation = loop {
        if let Some(r) = self.do_something() {
            break r;
        }
    }.do_computation();
self.use(computation);
```

## 詳細設計
[design]: #detailed-design

本提案做了兩件事：讓 `break` 接受一個值，以及讓 `loop` 擁有 `()` 以外的結果型別。

### Break 語法

將支援四種形式的 `break`：

1.  `break;`
2.  `break 'label;`
3.  `break EXPR;`
4.  `break 'label EXPR;`

其中 `'label` 是迴圈的名稱，`EXPR` 是一個運算式。`break` 和 `break 'label` 分別等同於 `break ()` 和 `break 'label ()`。

### loop 的結果型別

目前不含 `break` 的 'loop' 的結果型別是 `!`（永不回傳），可以被強制轉換為任何型別。含有 `break` 的 'loop' 的結果型別是 `()`。這很重要，因為迴圈可能出現在函式的最後一個運算式位置：

```rust
fn f() {
    loop {
        do_something();
        // 永不中斷
    }
}
fn g() -> () {
    loop {
        do_something();
        if Q() { break; }
    }
}
fn h() -> ! {
    loop {
        do_something();
        // 此迴圈必須發散，函式才能通過型別檢查
    }
}
```

本提案允許 'loop' 運算式為任何型別 `T`，遵循與語言中其他運算式相同的型別推導與推斷規則。每個 `break EXPR` 和 `break 'label EXPR` 中的 `EXPR` 型別必須可以強制轉換為該 `EXPR` 所在迴圈的型別。

<!-- [ASIDE] The above paragraph captures pretty much every important typesystem interaction:
     * `!` coerces to any type, so `break (expr: !)` works regardless of the loop type;
         * It also does not preclude having `loop { break (expr: !) }: !`
     * It, works well for `T = !`, because nothing in this paragraph demands to have breaks, only
       sets requirements type coercibility;
     * Similarly it works well for `T = ()` with all break forms because of `break` ≡ `break ()`.
     * Finally the `loop { ... }: S` also works fine, because it requires every EXPR to coerce to
       S, which is consistent with the behaviour of `if` bodies, `match` bodies etc.
     * It also retains the `break`-less loop may be of type `!` property, because there's no EXPRs
       that have to coerce to `!`, whereas if it contains some `break`, then () cannot coerce to !.
-->

如果這些型別不一致，或編譯器的型別推導規則無法產生具體型別，則視為錯誤。

錯誤範例：

```rust
// 錯誤：迴圈型別必須為 () 且必須為 i32
let a: i32 = loop { break; };
// 錯誤：迴圈型別必須為 i32 且必須為 &str
let b: i32 = loop { break "I am not an integer."; };
// 錯誤：迴圈型別必須為 Option<_> 且必須為 &str
let c = loop {
    if Q() {
        break "answer";
    } else {
        break None;
    }
};
fn z() -> ! {
    // 函式不回傳
    // 錯誤：迴圈可能中斷（行為與之前相同）
    loop {
        if Q() { break; }
    }
}
```

展示 `break;` 與 `break ();` 等價性的範例：

```rust
fn y() -> () {
    loop {
        if coin_flip() {
            break;
        } else {
            break ();
        }
    }
}
```

強制轉換範例：

```rust
// ! 可強制轉換為任何型別
loop {}: ();
loop {}: u32;
loop {
    break (loop {}: !);
}: u32;
loop {
    // ...
    break 42;
    // ...
    break panic!();
}: u32;

// break EXPR 的型別不同，但都可以強制轉換為 `&[u8]`。
let x = [0; 32];
let y = [0; 48];
loop {
    // ...
    break &x;
    // ...
    break &y;
}: &[u8];
```


### 結果值

迴圈只有在透過某種形式的 `break ...;` 陳述式中斷時才會產生值，在這種情況下，它會產生該陳述式的運算式（上述的 `EXPR`）求值後的結果，若沒有 `EXPR` 運算式則為 `()`。

範例：

```rust
assert_eq!(loop { break; }, ());
assert_eq!(loop { break 5; }, 5);
let x = 'a loop {
    'b loop {
        break 'a 1;
    }
    break 'a 2;
};
assert_eq!(x, 1);
```

## 缺點
[drawbacks]: #drawbacks

本提案變更了 `break` 陳述式的語法，需要更新解析器以及可能的語法高亮工具。

## 替代方案
[alternatives]: #alternatives

沒有人提出替代設計方案。有人認為這個功能本身是不必要的，確實已有大量 Rust 程式碼在沒有它的情況下運作，但這個模式解決了一些難以用其他方式處理的情況，並且允許程式碼佈局有更大的彈性。

## 未解決的問題
[unresolved]: #unresolved-questions

### 擴展至 for、while、while let

一個經常被討論的議題是將此概念擴展到允許 `for`、`while` 和 `while let` 運算式以類似方式回傳值。然而有一個複雜之處：這些運算式也可能「自然地」終止（非透過 break），而對於在這種情況下結果值應如何決定，甚至結果型別應該是什麼，尚未達成共識。

有三個選項：

1.  目前不調整 `for`、`while` 或 `while let`
2.  調整這些控制結構使其回傳 `Option<T>`，在預設情況下回傳 `None`
3.  透過額外的語法指定預設回傳值

#### 透過 `Option<T>`

不幸的是，選項 (2) 無法在不破壞大量現有程式碼的情況下乾淨地實作：許多函式在尾端位置使用這些控制結構之一，其中運算式目前的「值」`()` 被隱式使用：

```rust
// 函式回傳 `()`
fn print_my_values(v: &Vec<i32>) {
    for x in v {
        println!("Value: {}", x);
    }
    // 迴圈以 `()` 結束，隱式地從函式「回傳」
}
```

選項 (2) 有兩種可能的變體：

*   僅在控制結構包含 `break EXPR;` 或 `break 'label EXPR;` 陳述式時才進行調整。這可能可行，但會使 `break;` 和 `break ();` 表示不同的意思。
*   作為特例，使 `break ();` 回傳 `()` 而非 `Some(())`，而對於其他值 `break x;` 回傳 `Some(x)`。

#### 透過額外語法設定預設值

已有人提出數種語法來設定控制結構的預設值。例如：

```rust
fn first<T: Copy>(list: Iterator<T>) -> Option<T> {
    for x in list {
        break Some(x);
    } else default {
        None
    }
}
```

或：

```rust
let x = for thing in things default "nope" {
    if thing.valid() { break "found it!"; }
}
```

在考慮新語法時需要注意兩件事：

*   不希望在 Rust 的關鍵字列表中新增關鍵字
*   強烈希望在語法解析 Rust 程式碼時*不需要*無界前瞻

更多關於此主題的討論，請參見 [issue #961](https://github.com/rust-lang/rfcs/issues/961)。
