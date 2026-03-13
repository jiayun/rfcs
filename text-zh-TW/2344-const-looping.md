> 本文為 [RFC 2344](https://rust-lang.github.io/rfcs/2344-const-looping.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `const_looping`
- Start Date: 2018-02-18
- RFC PR: [rust-lang/rfcs#2344](https://github.com/rust-lang/rfcs/pull/2344)
- Rust Issue: [rust-lang/rust#52000](https://github.com/rust-lang/rust/issues/52000)

## 摘要
[summary]: #summary

允許在常數求值期間使用 `loop`、`while` 和 `while let`。技術上 `for` 迴圈也是允許的，但實際上無法使用，因為每次迭代都會呼叫 `iterator.next()`，而該函式並非 `const fn`，因此無法在常數中呼叫。未來的 RFC（例如 https://github.com/rust-lang/rfcs/pull/2237）或許會解除這項限制。

## 動機
[motivation]: #motivation

任何迭代都可以用遞迴來表達。由於我們已經透過 `const fn` 允許遞迴，並透過 `if` 或 `match` 終止遞迴，所有透過常數遞迴能夠實現的程式碼現在已是合法的。有些演算法用命令式迴圈表達更為直觀，而且許多 Rust 程式碼都使用迴圈而非遞迴。在常數中允許迴圈，將使更多函式無需任何修改即可成為 `const fn`。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

如果你之前必須在常數中撰寫函數式風格的程式碼，現在可以將其改寫為命令式風格。例如，如果你寫了一個費氏數列函式如下：

```rust
const fn fib(n: u128) -> u128 {
    match n {
        0 => 1,
        1 => 1,
        n => fib(n - 1) + fib(n + 1)
    }
}
```

這個版本計算費氏數需要指數級的時間，你可以將其改寫為函數式迴圈：

```rust
const fn fib(n: u128) -> u128 {
    const fn helper(n: u128, a: u128, b: u128, i: u128) -> u128 {
        if i <= n {
            helper(n, b, a + b, i + 1)
        } else {
            b
        }
    }
    helper(n, 1, 1, 2)
}
```

但現在你可以直接將其寫成命令式迴圈，同樣能在線性時間內完成。

```rust
const fn fib(n: u128) -> u128 {
    let mut a = 1;
    let mut b = 1;
    let mut i = 2;
    while i <= n {
        let tmp = a + b;
        a = b;
        b = tmp;
        i += 1;
    }
    b
}
```

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

在 MIR 中，迴圈是由 `BasicBlock` 組成的循環圖。求值此類迴圈與求值一系列線性 `BasicBlock` 並無不同，差別只在於無法保證會終止。為了確保編譯器不會無限期掛起，我們計算已處理的終止子數量，每當達到固定上限時，便發出一個 lint 警告，說明無法保證求值會終止，並將計數器重置為零。此 lint 的出現頻率應控制在不令人煩擾的範圍內（例如，至少間隔 30 秒才觸發一次）。這意味著內部有一個確定性計數器（用於記錄終止子數量），以及上一次（若有）迴圈警告發出的時間戳記。只有當計數器達到上限，且距上次警告發出已超過 30 秒，才會發出新的警告。

## 缺點
[drawbacks]: #drawbacks

* 若未拒絕（deny）該 lint，無限迴圈將導致編譯器永遠無法完成

## 理由與替代方案
[alternatives]: #alternatives

- 什麼都不做，讓使用者繼續使用遞迴

## 未解決的問題
[unresolved]: #unresolved-questions

* 是否應加入真正的遞迴檢查，透過雜湊解譯器狀態來偵測是否已到達相同的狀態？
    * 這將大幅降低常數求值的速度，而且對於複雜的迭代幾乎毫無用處，因為需要極長的時間（例如從 0 計數到 `u64::max_value()`）
