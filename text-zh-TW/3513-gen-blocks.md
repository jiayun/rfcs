> 本文為 [RFC 3513](https://rust-lang.github.io/rfcs/3513-gen-blocks.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 功能名稱：`gen_blocks`
- 開始日期：2023-10-10
- RFC PR：[rust-lang/rfcs#3513](https://github.com/rust-lang/rfcs/pull/3513)
- 追蹤 Issue：[rust-lang/rust#117078](https://github.com/rust-lang/rust/issues/117078)

## 摘要
[summary]: #summary

本 RFC 在 Rust 2024 版次中保留 `gen` 關鍵字用於產生器，並在語言中加入 `gen { .. }` 區塊。類似於 `async` 區塊產生可以用 `.await` 等待的值，`gen` 區塊產生可以用 `for` 疊代的值。

## 動機
[motivation]: #motivation

手動撰寫疊代器可能很痛苦。許多疊代器可以透過串接疊代器組合子來撰寫，但有些需要手動實作 `Iterator`。這可能會使人們避免使用疊代器，轉而做更糟糕的事情，例如撰寫迴圈將值急切地存入可變狀態。有了 `gen` 區塊，我們現在可以撰寫一個簡單的 `for` 迴圈，同時仍然得到一個惰性的值疊代器。

舉例來說，考慮以下表達[遊程編碼][run-length encoding]的不同方式：

[run-length encoding]: https://en.wikipedia.org/wiki/Run-length_encoding

```rust
// This example uses `gen` blocks, introduced in this RFC.
fn rl_encode<I: IntoIterator<Item = u8>>(
    xs: I,
) -> impl Iterator<Item = u8> {
    gen {
        let mut xs = xs.into_iter();
        let (Some(mut cur), mut n) = (xs.next(), 0) else { return };
        for x in xs {
            if x == cur && n < u8::MAX {
                n += 1;
            } else {
                yield n; yield cur;
                (cur, n) = (x, 0);
            }
        }
        yield n; yield cur;
    }.into_iter()
}

// This example uses a manual implementation of `Iterator`.
fn rl_encode<I: IntoIterator<Item = u8>>(
    xs: I,
) -> impl Iterator<Item = u8> {
    struct RlEncode<I: IntoIterator<Item = u8>> {
        into_xs: Option<I>,
        xs: Option<<I as IntoIterator>::IntoIter>,
        cur: Option<<I as IntoIterator>::Item>,
        n: u8,
        yield_x: Option<<I as IntoIterator>::Item>,
    }
    impl<I: IntoIterator<Item = u8>> Iterator for RlEncode<I> {
        type Item = u8;
        fn next(&mut self) -> Option<Self::Item> {
            let xs = self.xs.get_or_insert_with(|| unsafe {
                self.into_xs.take().unwrap_unchecked().into_iter()
            });
            if let Some(x) = self.yield_x.take() {
                return Some(x);
            }
            loop {
                match (xs.next(), self.cur) {
                    (Some(x), Some(cx))
                        if x == cx && self.n < u8::MAX => self.n += 1,
                    (Some(x), Some(cx)) => {
                        let n_ = self.n;
                        (self.cur, self.n) = (Some(x), 0);
                        self.yield_x = Some(cx);
                        return Some(n_);
                    }
                    (Some(x), None) => {
                        (self.cur, self.n) = (Some(x), 0);
                    }
                    (None, Some(cx)) => {
                        self.cur = None;
                        self.yield_x = Some(cx);
                        return Some(self.n);
                    }
                    (None, None) => return None,
                }
            }
        }
    }
    RlEncode {
        into_xs: Some(xs), xs: None, cur: None, n: 0, yield_x: None,
    }
}

// This example uses `iter::from_fn`.
fn rl_encode<I: IntoIterator<Item = u8>>(
    xs: I,
) -> impl Iterator<Item = u8> {
    let (mut cur, mut n, mut yield_x) = (None, 0, None);
    let (mut into_xs, mut xs) = (Some(xs), None);
    core::iter::from_fn(move || loop {
        let xs = xs.get_or_insert_with(|| unsafe {
            into_xs.take().unwrap_unchecked().into_iter()
        });
        if let Some(x) = yield_x.take() {
            return Some(x);
        }
        match (xs.next(), cur) {
            (Some(x), Some(cx)) if x == cx && n < u8::MAX => n += 1,
            (Some(x), Some(cx)) => {
                let n_ = n;
                (cur, n) = (Some(x), 0);
                yield_x = Some(cx);
                return Some(n_);
            }
            (Some(x), None) => (cur, n) = (Some(x), 0),
            (None, Some(cx)) => {
                cur = None;
                yield_x = Some(cx);
                return Some(n);
            }
            (None, None) => return None,
        }
    })
}
```

由 `gen` 區塊建立的疊代器在 `gen` 區塊返回後（無論是在作用域結尾隱式返回，還是透過 `return` 陳述式明確返回），會從 `next` 返回 `None`，並且是融合的（一旦 `next` 返回 `None`，之後將永遠持續返回 `None`）。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### 新關鍵字

從 2024 版次開始，`gen` 是一個關鍵字，不能用於命名任何項目或綁定。這意味著在遷移到 2024 版次時，所有名為 `gen` 的變數、函式、模組、型別等必須重新命名或透過 `r#gen` 來引用。

### 回傳值

`gen` 區塊必須發散或回傳單元型別。具體來說，尾端運算式必須是單元型別或 `!` 型別，且區塊中的任何 `return` 陳述式必須不帶引數，或帶單元型別或 `!` 型別的引數。

#### 發散

例如，一個產生無限序列 `0, 1, 0, 1, 0, 1, ..` 的 `gen` 區塊將永遠不會從 `next` 返回 `None`，並且只會在疊代器被丟棄時才丟棄其捕獲的狀態。例如：

```rust
gen {
    loop {
        yield 0;
        yield 1;
    }
}
```

如果 `gen` 區塊發生恐慌（panic），其行為類似於 `return`，只是對 `next` 的呼叫會展開（unwind）而非返回 `None`。

### 錯誤處理

在 `gen` 區塊內，`?` 運算子的行為如下。當其引數是表示「不要短路」的值時（例如 `Option::Some(..)`、`Result::Ok(..)`、`ControlFlow::Continue(..)`），該值照常成為運算式的結果。當其引數是表示希望短路的值時（例如 `Option::None`、`Result::Err(..)`、`ControlFlow::Break(..)`），該值會先被 yield（經過 `FromResidual::from_residual` 轉換後），然後區塊立即返回。

即使在 `gen` 區塊內使用 `?`，區塊仍必須回傳單元型別或 `!` 型別的值。也就是說，它不會像其他此類區塊那樣回傳 `Some(..)`、`Ok(..)` 或 `Continue(..)` 的值。

但是請注意，當在 `gen` 區塊內使用 `?` 時，所有 `yield` 陳述式都需要給予相容型別的引數。例如，如果在運算式中使用了 `None?`，那麼所有 `yield` 陳述式都需要給予某種 `Option` 型別（或 `!` 型別）的引數。

### 融合

由 `gen` 產生的疊代器在從 `next` 返回 `None` 之後，會持續從 `next` 返回 `None`。但是，它們不實作 `FusedIterator`，因為它不是語言項目，但未來可能會實作（參見未來可能性）。

### 跨 yield 持有借用

由於 `Iterator::next` 方法接受 `&mut self` 而非 `Pin<&mut Self>`，我們無法在不採取其他措施的情況下建立自引用的 `gen` 區塊（參見開放問題）。自引用的 `gen` 區塊會在跨越 yield 點持有對區域變數的借用時發生。例如：

```rust
gen {
    let xs = vec![1, 2, 3, 4];
    for x in xs.iter() {
        yield x * 2;
    }
    //~^ ERROR borrow may still be in use when `gen` block yields
}
```

這實際上可能是一個嚴重且令人驚訝的限制，是否應該在穩定化之前採取必要措施來解決這個問題，留作開放問題。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### 新關鍵字

在 2024 版次中，我們保留 `gen` 作為關鍵字。Rust 2021 將使用 `k#gen` 來存取相同的功能。對於更早的版次該怎麼做，留作開放問題。

### 錯誤處理

`gen` 區塊中的 `foo?` 將在第一個錯誤後停止疊代，如同它展開（desugar）為：

```rust
match foo.branch() {
    ControlFlow::Break(err) => {
        yield <_ as FromResidual>::from_residual(err);
        return
    },
    ControlFlow::Continue(val) => val,
}
```

### 實作

此功能主要透過現有的協程來實作，儘管有一些特殊情況。

我們可以說 `gen` 區塊與不穩定的協程相同……

- ……但不帶引數，
- ……並額外檢查禁止跨 `yield` 點持有借用，
- ……並自動實作一個特徵，允許該型別用於 `for` 迴圈（參見開放問題），
- ……並且在返回後再次呼叫時不會恐慌。

## 缺點
[drawbacks]: #drawbacks

主要缺點是為已經可以完全（儘管更痛苦地）在使用者程式碼中撰寫的東西新增了一個語言功能。

與完整的協程（目前不穩定）相比，`gen` 區塊無法跨 `yield` 點持有引用（參見開放問題，以及 [`from_coroutine`][]，它對其接受的產生器有一個 `Unpin` 約束來產生 `Iterator`）。

保留 `gen` 關鍵字將需要生態系統做一些調適，主要是因為 `rand` crate 在其特徵上有 `gen` 方法。

[`from_coroutine`]: https://doc.rust-lang.org/1.77.0/core/iter/fn.from_coroutine.html

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 關鍵字

我們可以使用 `iter` 作為關鍵字。

由於不穩定的協程最初在 `rustc` 和 nightly Rust 中被命名為「generators」，部分作者將「generators」與這種更強大的控制流構造聯繫在一起，它可以做 `gen` 區塊和 `async` 區塊能做的一切，甚至更多。

在語法上將 `Iterator` 特徵與 `iter` 區塊連結有一定的吸引力，但這需要我們為這個關鍵字開許多例外，因為 `iter` 被廣泛用於模組名稱和方法名稱，不僅在生態系統中，也在 `libstd` 和 `libcore` 中。這可能比 `gen` 關鍵字的情況更糟到什麼程度，我們留作開放問題。

不使用 `gen` 關鍵字會保留未來將 `gen` 關鍵字用於可能產生實作更強大 `Generator` 特徵（也許是接受 pinned 引用的 `self`）的型別的區塊，或實作 `Coroutine` 的區塊的可能性。

### 不做這件事

#### 新增更多組合子

一個替代方案是改為在 `Iterator` 上新增更多輔助方法。

然而，Rust 新手已經很難熟悉 `Iterator` 上眾多現有方法。此外，我們可能想要的一些新方法需要相當泛型化（類似於 [`array::try_map`][]）。

[`array::try_map`]: https://doc.rust-lang.org/1.77.0/std/primitive.array.html#method.try_map

#### 使用 crate

我們可以建議人們改用 [`genawaiter`][]、[`propane`][] 或 [`iterator_item`][] 等 crate。`genawaiter` 在穩定版 Rust 上運作，提供行為類似 `gen` 區塊的 `gen!` 巨集區塊，但它沒有編譯器支援的良好診斷或對 `?` 運算子的語言支援。`propane` 和 `iterator_item` crate 使用 nightly 的 `Coroutine` 特徵，運作方式大致類似 `gen`（但因此需要不穩定的 Rust）。

[`genawaiter`]: https://crates.io/crates/genawaiter
[`propane`]: https://crates.io/crates/propane
[`iterator_item`]: https://crates.io/crates/iterator_item

#### 使用 `iter::from_fn`

標準函式庫包含 [`std::iter::from_fn`][]，在某些情況下可以使用，但如我們在[動機範例][motivation]中所見，相對於手動撰寫 `Iterator` 實作，改進往往有限。

[`std::iter::from_fn`]: https://doc.rust-lang.org/1.77.0/std/array/fn.from_fn.html

### 讓尾端運算式 yield 最後一個元素

尾端運算式可以有一個有意義的值，在終止疊代之前被 yield。

然而，如果我們這樣做，我們需要新增某種方式來立即終止疊代而不 yield 值。我們可以做一些魔法，讓返回 `()` 終止疊代，這樣以下程式碼……

```rust
fn foo() -> impl Iterator<Item = i32> {
    gen { 42 }
}
```

……可以成為指定 `std::iter::once(42)` 的方式。然而，那麼邏輯上以下程式碼……

```rust
fn foo() -> impl Iterator<Item = i32> {
    gen { 42; } // Note the semicolon.
}
```

……由於分號的存在，將不會回傳值。

此外，這會使以下程式碼……

```rust
fn foo() -> impl Iterator<Item = ()> { gen {} }
```

……的行為變得不明確，因為它可以合理地是 `std::iter::once(())` 或 `std::iter::empty::<()>()`。

請注意，在本 RFC 下，由於 `gen` 區塊中的 `return` 接受 `()` 型別的引數，且 `gen` 區塊中的 `yield` 回傳 `()` 型別，因此可以用 `return yield EXPR` 簡潔地 yield 最後一個元素。

## 先前技術
[prior-art]: #prior-art

### CLU、Alphard

yield 值的產生器概念至少可以追溯到大約 1975 年的 Alphard 語言（參見 ["Alphard: Form and Content"][alphard]，Mary Shaw，1981）。這後來被精煉為 CLU 語言中的疊代器概念（參見 ["A History of CLU"][clu-history]，Barbara Liskov，1992 和 ["CLU Reference Manual"][clu-ref]，Liskov 等人，1979）。

CLU 語言以 `iter` 關鍵字開啟疊代器上下文，並以 `yield` 陳述式產生值。例如：

```
odds = iter () yields (int)
  x: int := 1
  while x <= 20 do
    yield x
    x := x + 2
  end
end odds
```

[alphard]: https://web.archive.org/web/20150926014020/http://repository.cmu.edu/cgi/viewcontent.cgi?article=1868&context=isr
[clu-history]: https://web.archive.org/web/20030917041834/http://www.lcs.mit.edu/publications/pubs/pdf/MIT-LCS-TR-561.pdf
[clu-ref]: https://web.archive.org/web/20211105171453/https://pmg.csail.mit.edu/ftp.lcs.mit.edu/pub/pclu/CLU/3.Documents/MIT-LCS-TR-225.pdf

### Icon

在 [Icon][icon-language]（大約 1977 年推出）中，產生器深深融入語言，任何函式都可以回傳一系列的值。當明確執行時，使用 `suspend` 關鍵字。例如：

```
procedure range(i, j)
  while i < j do {
    suspend i
    i +:= 1
  }
  fail
end
```

[icon-language]: https://web.archive.org/web/20230721102710/https://www2.cs.arizona.edu/icon/ftp/doc/lb1up.pdf

### Python

在 Python 中，任何包含 `yield` 陳述式的函式都會回傳一個產生器。例如：

```python
def odd_dup(xs):
  for x in xs:
    if x % 2 == 1:
      yield x * 2
```

### ECMAScript / JavaScript

在 JavaScript 中，`yield` 可以在 [`function*`][javascript-function*] 產生器函式中使用。例如：

```javascript
function* oddDupUntilNegative(xs) {
  for (const x of xs) {
    if (x < 0) {
      return;
    } else if (x % 2 == 1) {
      yield x * 2;
    }
  }
}
```

這些產生器函式是通用的協程。`yield` 構成一個運算式，回傳傳遞給 `next` 的值。例如：

```javascript
function* dup(x) {
  while (true) {
    x = yield x * 2;
  }
}

const g = dup(2);
console.assert(g.next().value === 4);
console.assert(g.next(3).value === 6);
```

[javascript-function*]: https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/function*

### Ruby

在 Ruby 中，`yield` 可以與 [`Enumerator`][ruby-enumerator] 類別一起使用來實作疊代器。例如：

```ruby
def odd_dup_until_negative xs
  Enumerator.new do |y|
    xs.each do |x|
      if x < 0
        return
      elsif x % 2 == 1
        y.yield x * 2
      end
    end
  end
end
```

Ruby 也將 `yield` 用於 [`Fiber`][ruby-fiber] 類別的通用協程機制。例如：

```ruby
def dup
  Fiber.new do |x|
    while true
      x = Fiber.yield x * 2
    end
  end
end

g = dup
4 == (g.resume 2)
6 == (g.resume 3)
```

[ruby-enumerator]: https://ruby-doc.org/3.2.2/Enumerator.html
[ruby-fiber]: https://ruby-doc.org/3.2.2/Fiber.html

### Kotlin

在 Kotlin 中，惰性 [`Sequence`][kotlin-sequences] 可以使用 `sequence` 運算式和 `yield` 來建構。例如：

```kotlin
fun oddDup(xs: Iterable<Int>): Sequence<Int> {
    return sequence {
        for (x in xs) {
            if (x % 2 == 1) {
                yield(x * 2);
            }
        }
    };
}

fun main() {
    for (x in oddDup(listOf(1, 2, 3, 4, 5))) {
        println(x);
    }
}
```

[kotlin-sequences]: https://kotlinlang.org/docs/sequences.html#from-elements

### Swift

在 Swift 中，[`AsyncStream`][swift-asyncstream] 與 `yield` 一起使用來產生非同步產生器。例如：

```swift
import Foundation

let sequence = AsyncStream { k in
    for x in 0..<20 {
        if x % 2 == 1 {
            k.yield(x * 2)
        }
    }
    k.finish()
}

let semaphore = DispatchSemaphore(value: 0)
Task {
    for await elem in sequence {
        print(elem)
    }
    semaphore.signal()
}
semaphore.wait()
```

同步產生器在 Swift 中尚不可用，但[可能是][swift-sync-gen]他們正在規劃的功能。

[swift-asyncstream]: https://developer.apple.com/documentation/swift/asyncstream
[swift-sync-gen]: https://forums.swift.org/t/is-it-possible-to-make-an-iterator-that-yelds/53995/7

### C# ##

在 C# 中，在[`iterator`][csharp-iterators]內，[`yield`][csharp-yield] 陳述式用於 yield 下一個值或停止疊代。例如：

```csharp
IEnumerable<int> OddDupUntilNegative(IEnumerable<int> xs)
{
    foreach (int x in xs)
    {
        if (x < 0)
        {
            yield break;
        }
        else if (x % 2 == 1)
        {
            yield return x * 2;
        }
    }
}
```

與本 RFC 和 Rust 中的 `async` 區塊類似（但不同於 C# 中的 `async Task`），C# 疊代器的執行在被疊代之前不會開始。

[csharp-iterators]: https://learn.microsoft.com/en-us/dotnet/csharp/iterators
[csharp-yield]: https://learn.microsoft.com/en-us/dotnet/csharp/language-reference/statements/yield

### D

在 D 中，`yield` 在建構 [`Generator`][dlang-generators] 時使用。例如：

```dlang
import std.concurrency;
import std.stdio: writefln;

auto odd_dup(int[] xs) {
    return new Generator!int({
        foreach(x; xs) {
            if (x % 2 == 1) {
                yield(x * 2);
            }
        }
    });
}

void main() {
    auto xs = odd_dup([1, 2, 3, 4, 5]);
    foreach (x; xs) {
        writefln("%d", x);
    }
}
```

與 Ruby 一樣，D 中的產生器是建構在更通用的 [`Fiber`][dlang-fibers] 類別之上的，也使用 `yield`。

[dlang-generators]: https://dlang.org/library/std/concurrency/generator.html
[dlang-fibers]: https://dlang.org/library/core/thread/fiber/fiber.html

### Dart

在 Dart 中，有同步和非同步[產生器函式][dart-generators]。同步產生器函式回傳一個 `Iterable`。例如：

```dart
Iterable<int> oddDup(Iterable<int> xs) sync* {
    for (final x in xs) {
        if (x % 2 == 1) {
            yield x * 2;
        }
    }
}

void main() {
    oddDup(List<int>.generate(20, (x) => x + 1)).forEach(print);
}
```

非同步產生器函式回傳一個 `Stream` 物件。例如：

```dart
Stream<int> oddDup(Iterable<int> xs) async* {
    for (final x in xs) {
        if (x % 2 == 1) {
            yield x * 2;
        }
    }
}

void main() {
  oddDup(List<int>.generate(20, (x) => x + 1)).forEach(print);
}
```

[dart-generators]: https://dart.dev/language/functions#generators

### F# ##

在 F# 中，產生器可以用[序列運算式][fsharp-sequences]和 `yield` 來表達。例如：

```fsharp
let oddDup xs = seq {
  for x in xs do
    if x % 2 = 1 then
      yield x * 2 }

for x in oddDup (seq { 1 .. 20 }) do
  printfn "%d" x
```

[fsharp-sequences]: https://learn.microsoft.com/en-us/dotnet/fsharp/language-reference/sequences

### Racket

在 Racket 中，產生器可以使用 [`generator`][racket-generators] 和 `yield` 來建構。例如：

```racket
#lang racket
(require racket/generator)

(define (odd-dup xs)
  (generator ()
    (for ([x xs])
      (when (odd? x)
        (yield (* 2 x))))))

(define g (odd-dup '(1 2 3 4 5)))
(= (g) 2)
(= (g) 6)
(= (g) 10)
```

請注意，由於 [`call/cc`][racket-callcc]（和延續的一般表達力），產生器可以在 Racket（以及其他 Scheme 方言）中作為普通函式庫來撰寫。

[racket-callcc]: https://docs.racket-lang.org/reference/cont.html
[racket-generators]: https://docs.racket-lang.org/reference/Generators.html

### Haskell、Idris、Clean 等

在 [Haskell][]（以及類似語言如 [Idris][idris-lang]、[Clean][clean-lang] 等）中，除非特別標註，否則所有函式都是惰性的。因此，Haskell 不需要特殊的 `yield` 運算子。任何函式都可以透過遞迴建構元素列表來成為產生器，這些元素將被惰性地逐一回傳。例如：

```haskell
oddDup :: (Integral x) => [x] -> [x]
oddDup [] = []
oddDup (x:xs)
  | odd x = x * 2 : oddDup xs
  | otherwise = oddDup xs

main :: IO ()
main = putStrLn $ show $ take 5 $ oddDup [1..20]
```

[haskell]: https://www.haskell.org/
[clean-lang]: https://wiki.clean.cs.ru.nl/Clean
[idris-lang]: https://www.idris-lang.org/

### Koka

相比之下，[Koka][] 語言不依賴惰性。與 Scheme 類似，Koka 提供強大的通用控制流構造，從中自然地衍生出產生器、async、協程和其他類似的東西。與 Scheme 不同的是，這些強大的控制流構造是*有型別的*，被稱為效果處理器（effect handlers）。例如：

```koka
effect yield<a>
  fun yield(x : a) : ()

fun odd_dup(xs : list<int>) : yield<int> ()
  match xs
    Cons(x,xx) ->
      if x % 2 == 1 then
        yield(x * 2)
      odd_dup(xx)
    Nil -> ()

fun main() : console ()
  with fun yield(i : int)
    println(i.show)
  list(1,20).odd_dup
```

請注意，這裡沒有使用任何函式庫，而且 `yield` 不是語言的關鍵字或功能。在 Koka 中，上面的程式碼就是表達產生器所需的全部。

[koka]: https://koka-lang.github.io/

### Rust

在 Rust 中，`async` 區塊建構在協程轉換之上。使用空操作的 `Waker`，可以暴露這個轉換。藉此，我們可以建構產生器。在沒有巨集輔助的情況下，結果看起來像這樣：

```rust
let odd_dup = |xs| {
    Gen::new(async move |mut y| {
        for x in xs {
            if x % 2 == 1 {
                y.r#yield(x * 2).await;
            }
        }
    })
};

let odd_dup = pin!(odd_dup(1u8..20));
let odd_dup = odd_dup.init();

for (i, x) in odd_dup.enumerate() {
    assert_eq!((i as u8 * 2 + 1) * 2, x);
}
```

像 [`genawaiter`][] 這樣的 crate 使用此技術。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

### 是否實作 `Iterator`

讓 `gen` 區塊回傳的型別*不*直接實作 `Iterator` 可能有一些好處。相反地，這些區塊會回傳一個實作 `IntoIterator` 或新的 `IntoGenerator` 特徵的型別。這樣的設計可以為支援自引用 `gen` 區塊留下更有吸引力的選項。我們將此留作開放問題。

### 自引用 `gen` 區塊

我們可以允許 `gen` 區塊跨 `yield` 點持有借用。這是否應該是初始穩定化的一部分？

以下是我們在穩定化之前或之後可能實現此功能的一些選項：

- 新增一個單獨的 pinned 疊代特徵，也可與 `gen` 和 `for` 一起使用。
    - *缺點*：我們會有非常相似的特徵用於相同的事情。
- 向後相容地新增一種方式來改變 `Iterator::next` 的引數型別。
    - *缺點*：不清楚這是否可行。
- 為 `Pin<&mut G>` 而非直接為 `G` 實作 `Iterator`（對於某些可由 `gen` 區塊產生的型別 `G`）。
    - *缺點*：`next` 方法會接受 `&mut Pin<&mut G>` 形式的雙重間接引用，這可能對最佳化造成挑戰。

如果我們穩定化無法跨 `yield` 點持有借用的 `gen` 區塊，這將是一個嚴重的可用性限制，使用者可能會感到驚訝。因此，我們是否應該在穩定化之前選擇解決此問題，是一個開放問題。

### 關鍵字

我們是否應該使用 `iter` 作為關鍵字，因為我們產生的是 `Iterator`？

或者，我們可以如本 RFC 提議的那樣使用 `gen`，然後在之後擴展其能力，使其包含更強大的產生器或協程的能力，從而證明使用更通用名稱的合理性。

### 上下文關鍵字

流行的 crate（如 `rand`）有名為 [`gen`][Rng::gen] 的方法。如果我們將 `gen` 保留為完整的關鍵字，Rust 2024 及之後版次的使用者需要將這些方法呼叫為 `r#gen`，直到這些 crate 更新以做出某些調適。

我們可以改為將 `gen` 作為上下文關鍵字，僅在以下情況禁止使用：

- 綁定
- 欄位名稱（因為解構綁定）
- 列舉變體
- 型別名稱

[Rng::gen]: https://docs.rs/rand/latest/rand/trait.Rng.html#method.gen

### `Iterator::size_hint`

我們是否應該嘗試計算保守的 `size_hint`？

這樣做會暴露產生器主體的資訊。但至少對於簡單的情況，使用者可能會期望 `size_hint` 不只是預設值。

之後新增對機會性實作 `size_hint` 的支援是向後相容的。

### 實作其他 `Iterator` 特徵

我們之後可能想要或能夠實作 `DoubleEndedIterator`、`ExactSizeIterator` 等特徵嗎？

### 對 Rust 2015 和 Rust 2018 該怎麼做

在 [RFC 3101][] 中，我們保留了 `prefix#ident` 等前綴識別符。因此，我們可以在 Rust 2021 中使用 `k#gen` 來提供 `gen` 區塊，正如（目前待定的）[RFC 3098][] 所預期的。

然而，是否以及如何在 Rust 2015 和 Rust 2018 中提供此功能，我們留作開放問題。

[RFC 3098]: https://github.com/rust-lang/rfcs/pull/3098
[RFC 3101]: https://github.com/rust-lang/rfcs/pull/3101

## 未來可能性
[future-possibilities]: #future-possibilities

### `yield from`（轉發運算子）

Python 有從疊代器 `yield from` 的能力。實際上這是對疊代器所有元素進行迴圈並逐一 yield 的語法糖。這裡有很大的設計空間，以下小節包含一些選項。

#### 不做任何事，只使用迴圈

與其為此新增特殊支援，我們可以期望使用者撰寫，例如：

```rust
for x in iter {
    yield x
}
```

#### 語言支援

我們可以做類似後綴 `yield` 的東西，例如：

```rust
iter.yield
```

或者，我們可以使用一個全新的關鍵字。

#### 標準函式庫巨集

我們可以在標準函式庫和前置匯入中新增一個巨集。該巨集會展開為 `for` 迴圈 + `yield`。例如：

```rust
yield_all!(iter)
```

### 完整的 `Coroutine` 支援

我們在 nightly 上有一個 `Coroutine` 特徵（之前稱為 `Generator`），它比 `Iterator` API 所能達到的更強大：

1. `resume` 接受 `Pin<&mut Self>`，允許跨 yield 點的自引用。
2. `yield` 回傳傳遞給 `resume` 的引數。

我們或許可以主張協程是 `gen` 閉包，而將 `gen` 區塊保持為較簡單的概念。

這裡有許多開放問題，因此我們將此留待未來的工作。

### `async` 互動

我們可以支援在 `gen async` 區塊中使用 `await`，方式類似於我們支援在 `gen` 區塊中使用 `?`。在沒有自引用產生器的解決方案下，我們會有這些區塊無法跨 `await` 點持有引用的限制。

這裡的解決方案空間很大。本 RFC 與我們可以預見的解決方案是前向相容的，因此我們將此留待後續工作。

### `try` 互動

我們可以允許 `gen try fn foo() -> i32` 表示類似 `gen fn foo() -> Result<i32, E>` 的含義。無論我們在這裡做什麼，都應該與未來 `try fn` 的含義保持一致。

### `gen fn`

本 RFC 不引入 `gen fn`。這方面的語法設計空間很大，並且在回傳或 yield 型別之間的區別上有開放問題。目前已知的選項包括，例如：

```rust
fn foo(..) yield .. { .. }
fn foo(..) yields .. { .. }
fn foo(..) => .. { .. }
// Each of the below may instead be combined
// with `yield`, `yields`, or `=>`.
fn* foo(..) -> .. { .. }
gen fn foo(..) -> .. { .. }
gen foo(..) -> .. { .. }
generator fn foo(..) -> .. { .. }
```

### 實作 `FusedIterator`

由 `gen` 區塊產生的疊代器是融合的，但不實作 `FusedIterator`，因為它不是語言項目。我們未來可能希望這些疊代器實作 `FusedIterator`。
