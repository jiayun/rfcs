> 本文為 [RFC 0823](https://rust-lang.github.io/rfcs/0823-hash-simplification.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: hash
- Start Date: 2015-02-17
- RFC PR: [rust-lang/rfcs#823](https://github.com/rust-lang/rfcs/pull/823)
- Rust Issue: [rust-lang/rust#22467](https://github.com/rust-lang/rust/issues/22467)

## 摘要

精簡 `std::hash` 模組的 API，以改善使用和定義時的人體工學。雖然也考慮了更接近 Java 和 C++ 的替代方案，但目前的 `std::hash` 模組將大體保持原狀，僅對其核心特徵進行修改。

## 動機

本 RFC 有若干動機，以下將逐一說明。

### API 人體工學

目前 `std::hash` 模組的 API 有時被認為過於複雜，可能無法充分發揮其價值。回顧一下，目前的 API 如下：

```rust
trait Hash<H: Hasher> {
    fn hash(&self, state: &mut H);
}
trait Hasher {
    type Output;
    fn reset(&mut self);
    fn finish(&self) -> Self::Output;
}
trait Writer {
    fn write(&mut self, data: &[u8]);
}
```

`Hash` 特徵由各種型別實作，其中型別參數 `H` 表示該 `impl` 區塊對應的雜湊演算法。每個 `Hasher` 在泛型使用時是不透明的，且經常與 `Writer` 的約束搭配使用，以允許輸入任意位元組。

不在 `Hasher` 或型別參數 `H` 上設置 `Writer` 父特徵的目的，是為了允許*非*位元組串流導向的雜湊演算法（例如類似 Java 的演算法）。不幸的是，Rust 中所有基本型別都只為 `Hash<H> where H: Writer + Hasher` 定義，實際上強制所有雜湊都使用位元組串流導向的演算法。

使用此 API 的一些範例如下：

```rust
use std::hash::{Hash, Hasher, Writer, SipHasher};

impl<S: Hasher + Writer> Hash<S> for MyType {
    fn hash(&self, s: &mut S) {
        self.field1.hash(s);
        // don't want to hash field2
        self.field3.hash(s);
    }
}

fn sip_hash<T: Hash<SipHasher>>(t: &T) -> u64 {
    let mut s = SipHasher::new_with_keys(0, 0);
    t.hash(&mut s);
    s.finish()
}
```

隨著時間推移，迫使許多 `impl` 區塊要求 `Hasher + Writer` 變得越來越繁重，且自訂實作 `hash` 至少需要 3 個匯入。泛型地接受一個可雜湊的 `T` 也相當麻煩，特別是當事先不知道雜湊演算法時。

總體而言，`std::hash` API 的泛型程度使其使用較為冗長，長期使用令人疲倦。本 RFC 致力於讓此 API 更易於使用。

### 強制使用位元組串流導向雜湊

目前 `std::hash` API 大部分都圍繞著對位元組串流（`&[u8]` 的區塊）進行雜湊。雖然 API 本身並不強制要求這一點（如上所述），但實際上這基本上就是到處發生的事情。這種雜湊形式並非總是最有效率的，儘管它通常是較靈活的雜湊形式之一。

Java 和 C++ 等其他語言的雜湊 API 看起來更像：

```rust
trait Hash {
    fn hash(&self) -> usize;
}
```

這種雜湊的表達方式不是位元組導向的，但也更不具泛型性（雜湊演算法由型別本身預先決定）。今天的特徵可以將此 API 編碼為：

```rust
struct Slot(u64);

impl Hash<Slot> for MyType {
    fn hash(&self, slot: &mut Slot) {
        *slot = Slot(self.precomputed_hash);
    }
}

impl Hasher for Slot {
    type Output = u64;
    fn reset(&mut self) { *self = Slot(0); }
    fn finish(&self) -> u64 { self.0 }
}
```

這種雜湊形式（有時對效能有用）主要因為雜湊中對 `Writer` 的頻繁約束而難以使用。

### 不適用於知名雜湊演算法

`std::hash` 模組目前的抱負之一是適用於 MD5、SHA\* 等雜湊演算法。然而，目前的 API 已被證明不夠充分，主要原因是雜湊過於泛型。例如，理論上應該可以透過以下方式計算位元組切片的 SHA1 雜湊：

```rust
let data: &[u8] = ...;
let hash = std::hash::hash::<&[u8], Sha1>(data);
```

這種方法有若干陷阱：

* 由於切片可以被泛型地雜湊，每個位元組將被逐一寫入 `Sha1` 狀態，這可能效率不高。
* 由於切片可以被泛型地雜湊，切片的長度會首先被寫入 `Sha1` 狀態，這可能不是所期望的。

關鍵觀察是，Rust 程式中產生的雜湊值在 Rust 之外是**無法**重現的。因此，用於在其他地方驗證的可重現雜湊的 API，明確不會被納入 `std::hash` 的設計考量。預期外部 crate 可能希望為這些雜湊演算法提供特徵，且不會被 `std::hash::Hash` 約束，而是可能被某種形式的「位元組容器」約束。

## 詳細設計

本 RFC 考慮了兩種可能的設計作為今日 `std::hash` API 的替代。一種是對目前 API 進行「小幅重構」，另一種是更激進的保守性改變。本節將提出小幅重構的方案，另一種可在[替代方案](#alternatives)一節中找到。

### API

`std::hash` 的新 API 將是：

```rust
trait Hash {
    fn hash<H: Hasher>(&self, h: &mut H);

    fn hash_slice<H: Hasher>(data: &[Self], h: &mut H) {
        for piece in data {
            data.hash(h);
        }
    }
}

trait Hasher {
    fn write(&mut self, data: &[u8]);
    fn finish(&self) -> u64;

    fn write_u8(&mut self, i: u8) { ... }
    fn write_i8(&mut self, i: i8) { ... }
    fn write_u16(&mut self, i: u16) { ... }
    fn write_i16(&mut self, i: i16) { ... }
    fn write_u32(&mut self, i: u32) { ... }
    fn write_i32(&mut self, i: i32) { ... }
    fn write_u64(&mut self, i: u64) { ... }
    fn write_i64(&mut self, i: i64) { ... }
    fn write_usize(&mut self, i: usize) { ... }
    fn write_isize(&mut self, i: isize) { ... }
}
```

此 API 與今日的 API 非常相似，但有幾項調整：

* `Writer` 特徵已被移除，其功能直接整合進 `Hasher` 特徵中。作為此變更的一部分，`Hasher` 特徵增加了若干特化的 `write_foo` 方法，基本型別將呼叫這些方法。這應有助於在強制使用位元組導向串流造成效能損失的情況下恢復效能。

* `Hasher` 特徵不再有 `reset` 方法。

* `Hash` 特徵的型別參數在*方法*上，而非特徵上。這意味著該特徵不再是物件安全的，但在泛型操作上更具人體工學。

* `Hash` 特徵現在有一個 `hash_slice` 方法，可以一次對多個 `Self` 實例進行切片雜湊。這將允許優化 `&[u8]` 的 `Hash` 實作，使其轉換為原始的 `write`，以及其他各種基本型別切片。

* `Output` 關聯型別已被移除，`finish` 改為明確回傳 `u64`。

此 API 的目的是繼續允許 API 對所使用的雜湊演算法保持泛型。這將允許 `HashMap` 繼續使用隨機金鑰的 SipHash 作為其預設演算法（例如繼續提供 DoS 防護，下方有更多資訊）。替代 API（下方提議）的一個範例編碼如下：

```rust
impl Hasher for u64 {
    fn write(&mut self, data: &[u8]) {
        for b in data.iter() { self.write_u8(*b); }
    }
    fn finish(&self) -> u64 { *self }

    fn write_u8(&mut self, i: u8) { *self = combine(*self, i); }
    // and so on...
}
```

### `HashMap` 與 `HashState`

對於本推薦方案以及下方的替代方案，本 RFC 提議移除 `HashState` 特徵和 `Hasher` 結構體（以及 `hash_state` 模組），改採以下 API：

```rust
struct HashMap<K, V, H = DefaultHasher>;

impl<K: Eq + Hash, V> HashMap<K, V> {
    fn new() -> HashMap<K, V, DefaultHasher> {
        HashMap::with_hasher(DefaultHasher::new())
    }
}

impl<K: Eq, V, H: Fn(&K) -> u64> HashMap<K, V, H> {
    fn with_hasher(hasher: H) -> HashMap<K, V, H>;
}

impl<K: Hash> Fn(&K) -> u64 for DefaultHasher {
    fn call(&self, arg: &K) -> u64 {
        let (k1, k2) = self.siphash_keys();
        let mut s = SipHasher::new_with_keys(k1, k2);
        arg.hash(&mut s);
        s.finish()
    }
}
```

確切的細節將根據本 RFC 中選擇的設計而有所不同，但總體思路是從自訂特徵轉向標準 `Fn` 特徵來計算雜湊值。

## 缺點

* 此設計偏離了許多其他語言所設定的先例。然而，這樣做使得實作 `Hash` 可以說更容易，因為如何逐步輸入狀態更加直觀。我們也不會將自己鎖定在特定的雜湊演算法上，以防將來需要切換。

* `Hash` 的實作無法被特化，且被迫對所提供的雜湊演算法進行泛型操作。在某些情況下，這可能導致效能損失。請注意，可以透過將型別參數移至特徵而非方法上來解決此問題，但這會導致泛型消費者 `T: Hash` 的人體工學下降。

* 手動實作 `Hash` 仍然有些繁瑣，因為需要一個不一定總是需要的獨立 `Hasher` 參數。

* `Hasher` 的 API 正在接近序列化/反射的領域，目前不清楚其 API 是否應隨著時間推移增長以支援更多基本 Rust 型別。如果 `Hasher` 特徵發展成完整的 `Encoder` 特徵（如 `rustc-serialize` 所擁有的）將是不幸的。

## 替代方案

如「詳細設計」一節所提及，本 RFC 的主要替代方案（同樣改善了人體工學）是移除對雜湊演算法的泛型性。

### API

`std::hash` 的新 API 將是：

```rust
trait Hash {
    fn hash(&self) -> usize;
}

fn combine(a: usize, b: usize) -> usize;
```

`Writer`、`Hasher` 和 `SipHasher` 結構體/特徵都將從 `std::hash` 中移除。此定義或多或少是 Java/C++ 雜湊基礎架構的 Rust 等價物。此 API 是對現有設計的大幅簡化，讓 `Hash` 的實作者和消費者都能非常符合人體工學地處理雜湊值及可雜湊物件。

> **注意**：選擇 `usize` 而非 `u64` 反映了 [C++ 的選擇][cpp-hash]，但兩者之間的切換相當容易。

### 雜湊演算法

使用此 `Hash` 的定義，每種型別必須預先指定其實作的特定雜湊演算法。使用替代演算法需要獨立的 newtype 包裝器。

大多數實作仍將使用 `#[derive(Hash)]`，這將利用 `hash::combine` 來合併聚合欄位的雜湊值。只想對選定數量欄位進行雜湊的手動實作如下所示：

```rust
impl Hash for MyType {
    fn hash(&self) -> usize {
        // ignore field2
        (&self.field1, &self.field3).hash()
    }
}
```

combine 的可能實作可在 [boost 原始碼][boost-combine]中找到。

[boost-combine]: https://github.com/boostorg/functional/blob/master/include/boost/functional/hash/hash.hpp#L209-L213

### `HashMap` 與 DoS 防護

目前標準函式庫 `HashMap` 實作的特點之一是，它預設透過兩項措施提供 DoS 防護：

1. 使用強大的雜湊演算法 SipHash 2-4，相當難以找到碰撞。
2. SipHash 演算法對每個 `HashMap` 實例隨機播種。該演算法使用 128 位元金鑰播種。

這兩項措施確保每個 `HashMap` 都是隨機排列的，即使以相同順序插入相同的鍵也是如此。因此，很難對 `HashMap` 發動 DoS 攻擊，因為難以預測會發生哪些碰撞。

然而，上述提議的 `Hash` 特徵不再允許 SipHash 被泛型地實作。例如，`#[derive(Hash)]` 將不再利用 SipHash。此外，由於 `hash` 函式沒有狀態輸入，每個 `HashMap` 也沒有隨機狀態來產生不同的雜湊值。

針對雜湊映射的阻斷服務攻擊並非新現象，它們
[廣為人知](http://www.ocert.org/advisories/ocert-2011-003.html)
[且有記錄](http://lwn.net/Articles/474912/)，
並已在
[Python](http://bugs.python.org/issue13703)、
[Ruby](https://www.ruby-lang.org/en/news/2011/12/28/denial-of-service-attack-was-found-for-rubys-hash-algorithm-cve-2011-4815/)
（[另一個 Ruby](https://www.ruby-lang.org/en/news/2012/11/09/ruby19-hashdos-cve-2012-5371/)）、
[Perl](http://blog.booking.com/hardening-perls-hash-function.html)
及許多其他語言/框架中被回報。Rust 從一開始就採取了相當積極主動的步驟，自 `HashMap` 誕生以來便使用強大且隨機播種的演算法。

一般而言，標準函式庫除了記憶體安全之外並不提供許多安全相關的保證。例如，新的 `Read::read_to_end` 函式使用各種技術向 `read` 的實作傳遞安全的未初始化資料緩衝區，以防止記憶體安全問題。然而，針對雜湊映射的 DoS 攻擊是如此常見且廣為人知的漏洞，以至於本 RFC 認為在設計 `Hash` 及其與 `HashMap` 的關係時必須考慮這一點。

### DoS 攻擊的緩解措施

其他語言已透過幾項措施緩解 DoS 攻擊：

* [C++ 規定][cpp-hash] `hash` 的回傳值不保證在程式執行之間保持穩定，允許將全域鹽值混入計算的雜湊中。
* [Ruby 有一個全域種子][ruby-seed]，在啟動時隨機初始化，並在雜湊記憶體區塊（例如字串）時使用。
* PHP 和 Tomcat 對 POST HTTP 請求允許的最大鍵數量添加了限制（以限制自動生成映射的大小）。此策略不一定適用於標準函式庫。

[cpp-hash]: http://en.cppreference.com/w/cpp/utility/hash
[ruby-seed]: https://github.com/ruby/ruby/blob/193ad64359b8ebcd77a2cba50a62d64311e26b22/random.c#L1248-L1251

然而[有人聲稱](http://bugs.python.org/issue13703#msg150558)，全域種子可能只能緩解一些最簡單的攻擊。主要缺點是長時間運行的程序可能透過其他形式洩漏「全域種子」，從而危及該特定程序中的映射。

使用上述 `Hash` 特徵緩解這些攻擊的一個可能方案是：

1. 所有基本型別（整數等）都與在首次使用時初始化的全域隨機種子 `combine`。
2. 字串將繼續使用 SipHash 作為預設演算法，初始化金鑰在首次使用時隨機初始化。

然而，鑑於現有關於其他語言雜湊映射 DoS 緩解措施的資訊，目前尚不清楚這是否能提供與今日相同程度的 DoS 防護。例如，[@DaGenix 解釋得很好](https://github.com/rust-lang/rfcs/pull/823#issuecomment-74013800)，我們可能根本無法提供任何形式的 DoS 防護保證。

### 替代方案的缺點

* 所提議 `Hash` 特徵的主要缺點之一是，現在無法選擇對型別進行雜湊所使用的演算法。相反，每種型別的雜湊定義只能透過 newtype 包裝器來改變。

* 目前大多數 Rust 型別可以使用位元組導向的演算法進行雜湊，因此可以使用任意數量的此類演算法（例如 SipHash、Fnv 雜湊）。使用新的 `Hash` 定義，這些演算法將不再易於使用。

* 由於雜湊缺乏輸入狀態，`HashMap` 型別不再能為每個獨立實例隨機播種，最多只能有一個全域種子。這相應地提高了 `HashMap` 實例遭受 DoS 攻擊的風險。

* 將雜湊值合併的方法在其他語言中尚未得到驗證，且不保證能提供我們所期望的保證。這種偏離可能帶來未知的後果。

## 未解決的問題

* `HashMap` 應在多大程度上嘗試防止 DoS 攻擊？這是標準函式庫的責任，還是應作為 crates.io 上的外部 crate 提供？
