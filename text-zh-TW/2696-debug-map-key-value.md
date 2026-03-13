> 本文為 [RFC 2696](https://rust-lang.github.io/rfcs/2696-debug-map-key-value.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `debug_map_key_value`
- Start Date: 2019-05-01
- RFC PR: [rust-lang/rfcs#2696](https://github.com/rust-lang/rfcs/pull/2696)
- Rust Issue: [rust-lang/rust#62482](https://github.com/rust-lang/rust/issues/62482)

## 摘要
[summary]: #summary

為 `std::fmt::DebugMap` 新增兩個方法，以便分別寫入 map 條目的鍵與值：

```rust
impl<'a, 'b: 'a> DebugMap<'a, 'b> {
    pub fn key(&mut self, key: &dyn Debug) -> &mut Self;
    pub fn value(&mut self, value: &dyn Debug) -> &mut Self;
}
```

## 動機
[motivation]: #motivation

`std::fmt::Debug` 實作透過 `std::fmt::Formatter` 所能使用的格式建構器，有助於保持 Rust 結構體文字除錯表示的一致性。這些建構器使用方便，且能確保在格式化條目時各種格式化旗標得以保留。`std::fmt` 中的標準格式化 API 與 `serde::ser` 類似：

- `Debug` -> `Serialize`
- `Formatter` -> `Serializer`
- `DebugMap` -> `SerializeMap`
- `DebugList` -> `SerializeSeq`
- `DebugTuple` -> `SerializeTuple` / `SerializeTupleStruct` / `SerilizeTupleVariant`
- `DebugStruct` -> `SerializeStruct` / `SerializeStructVariant`

然而有一個值得注意的不一致之處：`SerializeMap` 的實作必須支援獨立序列化鍵與值，而 `DebugMap` 並不支援此功能，因為其 `entry` 方法會同時接受鍵與值。這意味著無法撰寫一個完全依賴格式建構器的 `Serializer`。

為 `DebugMap` 新增獨立的 `key` 與 `value` 方法，將使其更貼近 `SerializeMap`，並讓基於標準格式建構器的 `Serializer` 得以實現。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

在 `DebugMap` 中，一個條目是鍵與值的配對。因此，以下 `Debug` 實作：

```rust
use std::fmt;

struct Map;

impl fmt::Debug for Map {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        let mut map = f.debug_map();

        map.entry(&"key", &"value");

        map.finish()
    }
}
```

等同於：

```rust
impl fmt::Debug for Map {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        let mut map = f.debug_map();

        // Equivalent to map.entry
        map.key(&"key").value(&"value");

        map.finish()
    }
}
```

每次呼叫 `key` 之後，必須緊接著呼叫對應的 `value` 以完成條目：

```rust
impl fmt::Debug for Map {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        let mut map = f.debug_map();

        map.key(&1);

        // err: attempt to start a new entry without finishing the current one
        map.key(&2);

        map.finish()
    }
}
```

`key` 必須在 `value` 之前呼叫：

```rust
impl fmt::Debug for Map {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        let mut map = f.debug_map();

        // err: attempt to write a value without first writing its key
        map.value(&"value");
        map.key(&"key");

        map.finish()
    }
}
```

每個條目都必須在 map 結束之前完成：

```rust
impl fmt::Debug for Map {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        let mut map = f.debug_map();

        map.key(&1);

        // err: attempt to finish a map that has an incomplete key
        map.finish()
    }
}
```

任何對 `key` 和 `value` 的不正確呼叫都會觸發 panic。

### 何時使用 `key` 與 `value`

如果 `entry` 更為方便，為何要直接使用 `key` 與 `value`？原因在於當驅動 `DebugMap` 的是像 `serde` 這樣的框架，而非直接由資料結構驅動時：

```rust
struct DebugMap<'a, 'b: 'a>(fmt::DebugMap<'a, 'b>);

impl<'a, 'b: 'a> SerializeMap for DebugMap<'a, 'b> {
    type Ok = ();
    type Error = Error;

    fn serialize_key<T: ?Sized>(&mut self, key: &T) -> Result<(), Self::Error>
    where
        T: Serialize,
    {
        self.0.key(&key.to_debug());
        Ok(())
    }

    fn serialize_value<T: ?Sized>(&mut self, value: &T) -> Result<(), Self::Error>
    where
        T: Serialize,
    {
        self.0.value(&value.to_debug());
        Ok(())
    }

    fn serialize_entry<K: ?Sized, V: ?Sized>(
        &mut self,
        key: &K,
        value: &V,
    ) -> Result<(), Self::Error>
    where
        K: Serialize,
        V: Serialize,
    {
        self.0.entry(&key.to_debug(), &value.to_debug());
        Ok(())
    }

    fn end(self) -> Result<Self::Ok, Self::Error> {
        self.0.finish().map_err(Into::into)
    }
}
```

使用者應優先呼叫 `entry`，而非 `key` 與 `value`。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

`key` 與 `value` 方法可透過在 `DebugMap` 中以 `bool` 追蹤目前條目的狀態，並將現有的 `entry` 方法拆分為兩個來實作：

```rust
pub struct DebugMap<'a, 'b: 'a> {
    has_key: bool,
    ..
}

pub fn debug_map_new<'a, 'b>(fmt: &'a mut fmt::Formatter<'b>) -> DebugMap<'a, 'b> {
    DebugMap {
        has_key: false,
        ..
    }
}

impl<'a, 'b: 'a> DebugMap<'a, 'b> {
    pub fn entry(&mut self, key: &dyn fmt::Debug, value: &dyn fmt::Debug) -> &mut DebugMap<'a, 'b> {
        self.key(key).value(value)
    }

    pub fn key(&mut self, key: &dyn fmt::Debug) -> &mut DebugMap<'a, 'b> {
        // Make sure there isn't a partial entry
        assert!(!self.has_key, "attempted to begin a new map entry without completing the previous one");

        self.result = self.result.and_then(|_| {
            // write the key

            // Mark that we're in an entry
            self.has_key = true;
            Ok(())
        });

        self
    }

    pub fn value(&mut self, value: &dyn fmt::Debug) -> &mut DebugMap<'a, 'b> {
        // Make sure there is a partial entry to finish
        assert!(self.has_key, "attempted to format a map value before its key");

        self.result = self.result.and_then(|_| {
            // write the value

            // Mark that we're not in an entry
            self.has_key = false;
            Ok(())
        });

        self.has_fields = true;
        self
    }

    pub fn finish(&mut self) -> fmt::Result {
        // Make sure there isn't a partial entry
        assert!(!self.has_key, "attempted to finish a map with a partial entry");

        self.result.and_then(|_| self.fmt.write_str("}"))
    }
}
```

## 缺點
[drawbacks]: #drawbacks

所提出的 `key` 與 `value` 方法對於能夠改呼叫 `entry` 的 `Debug` 實作者而言並無立即的用處。這在原本不存在的地方製造了一個決策點。此外，提出的實作也將比現有的實作效率稍低，因為它引入了一些額外的條件判斷。

整體而言，新增的 `key` 與 `value` 方法是一個小而不令人意外的補充，能夠實現一組之前無法完成的使用情境，並與 `serde` 更為一致。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

對於「完全不做此事」的通用替代方案，需要獨立格式化 map 鍵與值的使用者有以下幾個選擇：

- 自行撰寫格式建構器的替代實作。此替代實作的輸出需要與標準函式庫中的實作保持合理的同步。雖然標準函式庫的實作變動不頻繁，但偶爾仍會有所調整。此外，還必須像標準函式庫實作一樣，在處理條目時注意保留格式化旗標。
- 緩衝鍵，並在整個條目可用時將其與值一起格式化。除非鍵保證在值提供之前都有效（這意味著它可能需要是 `'static`），否則鍵就需要先格式化成字串。這意味著需要分配記憶體（雖然成本可以在整個 map 中分攤），且緩衝時可能遺失格式化旗標。

另一個替代方案是，若條目序列不遵循預期的 `key` 後接 `value` 模式，避免觸發 panic。`DebugMap` 可以盡力嘗試表示沒有值的鍵以及沒有鍵的值。然而，此方式的缺點是會掩蓋不正確的 `Debug` 實作，可能產生令人意外的輸出，且不會降低實作的複雜度（我們仍然需要判斷鍵之後應該跟 `: ` 分隔符還是 `, `）。

## 先前技藝
[prior-art]: #prior-art

`serde::ser::SerializeMap` API（以及 `libserialize::Encoder`，雖然其意義有限）要求 map 的鍵與值可以獨立序列化。`SerializeMap` 提供了 `serialize_entry` 方法，這與現有的 `DebugMap::entry` 類似，但僅應作為最佳化時使用。

## 未解決問題
[unresolved-questions]: #unresolved-questions

## 未來可能性
[future-possibilities]: #future-possibilities

內部實作可以最佳化 `entry` 方法，以避免一些冗餘的檢查。
