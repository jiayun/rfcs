> 本文為 [RFC 0640](https://rust-lang.github.io/rfcs/0640-debug-improvements.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-20
- RFC PR: [rust-lang/rfcs#640](https://github.com/rust-lang/rfcs/pull/640)
- Rust Issue: [rust-lang/rust#23083](https://github.com/rust-lang/rust/issues/23083)

## 摘要

`Debug` 特徵旨在讓每個型別都能實作，並顯示有助於除錯的有用執行期資訊。本 RFC 提議在 fmt API 中新增兩項功能：一項用於協助 `Debug` 的實作者，另一項用於協助 `Debug` 輸出的使用者。具體而言，`#` 格式指定符修飾詞將使 `Debug` 輸出以「美化列印」的方式呈現，並且會在 `std::fmt` 模組中新增一些工具建構器型別，以便更輕鬆地手動實作 `Debug`。

## 動機

### 美化列印

`Debug` 格式的慣例規定輸出應類似 Rust 結構體語法，且不新增換行符號。這會使在複雜且深度巢狀的結構體存在時，輸出難以閱讀：
```rust
HashMap { "foo": ComplexType { thing: Some(BufferedReader { reader: FileStream { path: "/home/sfackler/rust/README.md", mode: R }, buffer: 1013/65536 }), other_thing: 100 }, "bar": ComplexType { thing: Some(BufferedReader { reader: FileStream { path: "/tmp/foobar", mode: R }, buffer: 0/65536 }), other_thing: 0 } }
```
透過新增適當的縮排，可以讓輸出更易讀：
```rust
HashMap {
    "foo": ComplexType {
        thing: Some(
            BufferedReader {
                reader: FileStream {
                    path: "/home/sfackler/rust/README.md",
                    mode: R
                },
                buffer: 1013/65536
            }
        ),
        other_thing: 100
    },
    "bar": ComplexType {
        thing: Some(
            BufferedReader {
                reader: FileStream {
                    path: "/tmp/foobar",
                    mode: R
                },
                buffer: 0/65536
            }
        ),
        other_thing: 0
    }
}
```
然而，我們不希望預設使用這種「美化列印」的版本，因為它的輸出量顯著增加。

### 輔助型別

對於許多 Rust 型別，`Debug` 的實作可以由 `#[derive(Debug)]` 自動產生。然而，許多封裝型別無法使用自動衍生的實作。例如，`std::io::buffered` 中的型別都有手動的 `Debug` 實作。它們都維護著一個位元組緩衝區，這個緩衝區不僅極大（預設 64k），而且充滿了未初始化的記憶體。在 `Debug` 實作中列印它將是個糟糕的想法。取而代之，該實作會列印緩衝區的大小以及目前緩衝區中有多少資料：
https://github.com/rust-lang/rust/blob/0aec4db1c09574da2f30e3844de6d252d79d4939/src/libstd/io/buffered.rs#L48-L60

```rust
pub struct BufferedStream<S> {
    inner: BufferedReader<InternalBufferedWriter<S>>
}

impl<S> fmt::Debug for BufferedStream<S> where S: fmt::Debug {
    fn fmt(&self, fmt: &mut fmt::Formatter) -> fmt::Result {
        let reader = &self.inner;
        let writer = &self.inner.inner.0;
        write!(fmt, "BufferedStream {{ stream: {:?}, write_buffer: {}/{}, read_buffer: {}/{} }}",
               writer.inner,
               writer.pos, writer.buf.len(),
               reader.cap - reader.pos, reader.buf.len())
    }
}
```

純手動的實作既繁瑣又容易出錯。隨著上述「美化列印」格式的引入，這些困難會更加明顯。如果手動實作 `Debug` 太過痛苦，函式庫的開發者要麼會建立品質低落的實作，要麼乾脆省略不做。一些能自動建立正確輸出格式的簡單結構體，可以大幅簡化這些實作：
```rust
impl<S> fmt::Debug for BufferedStream<S> where S: fmt::Debug {
    fn fmt(&self, fmt: &mut fmt::Formatter) -> fmt::Result {
        let reader = &self.inner;
        let writer = &self.inner.inner.0;
        fmt.debug_struct("BufferedStream")
            .field("stream", writer.inner)
            .field("write_buffer", &format_args!("{}/{}", writer.pos, writer.buf.len()))
            .field("read_buffer", &format_args!("{}/{}", reader.cap - reader.pos, reader.buf.len()))
            .finish()
    }
}
```

## 詳細設計

### 美化列印

`#` 修飾詞（例如 `{:#?}`）將被 `Debug` 實作解讀為「美化列印」輸出的請求：

* 非複合型別的輸出與一般 `Debug` 輸出相同，不作改變：例如 `10`、`"hi"`、`None`。
* 陣列、集合和映射的輸出會以每行一個元素的方式列印，縮排四個空格，且各項目也以 `#` 修飾詞列印：例如
```rust
[
    "a",
    "b",
    "c"
]
```
```rust
HashSet {
    "a",
    "b",
    "c"
}
```
```rust
HashMap {
    "a": 1,
    "b": 2,
    "c": 3
}
```
* 結構體和元組結構體的輸出會以每行一個欄位的方式列印，縮排四個空格，且各欄位也以 `#` 修飾詞列印：例如
```rust
Foo {
    field1: "hi",
    field2: 10,
    field3: false
}
```
```rust
Foo(
    "hi",
    10,
    false
)
```

在所有情況下，美化列印與非美化列印的輸出差異*僅*在於換行符號和空白字元的新增。

### 輔助型別

`std::fmt` 中將新增與每種常見 `Debug` 輸出格式對應的型別。它們將提供類似建構器的 API 來建立格式正確的輸出，並在需要時遵循 `#` 旗標。完整的實作可在 https://gist.github.com/sfackler/6d6610c5d9e271146d11 找到。（請注意，各個實作中有許多幾乎但不完全重複的程式碼，應該可以稍作整理。）為方便起見，將在 `Formatter` 中新增建立這些型別的方法。`debug_struct` 方法的使用範例已在動機章節中展示。此外，`padded` 方法回傳一個實作了 `fmt::Writer` 的型別，用來對傳入的輸入進行填充。它在其他建構器內部使用，但也提供給那些需要其他輔助工具未涵蓋格式的 `Debug` 實作使用。
```rust
impl Formatter {
    pub fn debug_struct<'a>(&'a mut self, name: &str) -> DebugStruct<'a> { ... }
    pub fn debug_tuple<'a>(&'a mut self, name: &str) -> DebugTuple<'a> { ... }
    pub fn debug_set<'a>(&'a mut self, name: &str) -> DebugSet<'a> { ... }
    pub fn debug_map<'a>(&'a mut self, name: &str) -> DebugMap<'a> { ... }

    pub fn padded<'a>(&'a mut self) -> PaddedWriter<'a> { ... }
}
```

## 缺點

使用 `#` 修飾詞會增加 `Debug` 實作的複雜度。

建構器型別會在標準函式庫中新增額外的 `#[stable]` 介面，這些介面日後都需要維護。

## 替代方案

我們可以僅採用輔助結構體，而不引入美化列印格式。即使函式庫作者不需要擔心第二種格式，它們仍然有其用處。

## 未解決的問題

縮排層級目前硬式編碼為 4 個空格。我們也可以允許透過寬度或精度指定符來設定縮排，例如 `{:2#?}` 將以 2 個空格縮排進行美化列印。但我不完全確定這是否能帶來足夠的價值，值得增加額外的複雜度。
