> 本文為 [RFC 0216](https://rust-lang.github.io/rfcs/0216-collection-views.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-08-28
- RFC PR: (https://github.com/rust-lang/rfcs/pull/216)
- Rust Issue: (https://github.com/rust-lang/rust/issues/17320)

## 摘要

為集合新增類似迭代器的 Entry 物件。Entry 提供一種可組合的機制，用於就地觀察和修改集合中的單一元素，無需多次「重新搜尋」該元素。這將棄用數個「內部修改」方法，例如 hashmap 的 `find_or_insert_with`。

## 動機

隨著我們接近 1.0，我們希望將標準 API 標準化，使其一致、可組合且簡潔。然而，這目前與以*高效*方式操作集合相互衝突。舉例來說，若要在某個具體的 map 之上建構一個累積性的 map，就需要區分要插入的元素*已存在*於 map 中，以及*不存在*的情況。其中一種做法如下：

```
if map.contains_key(&key) {
    *map.find_mut(&key).unwrap() += 1;
} else {
    map.insert(key, 1);
}
```

然而，這在每次操作時都會搜尋 `key` *兩次*。雖然可以透過對 `find_mut` 的結果進行配對來省去 `update` 的重複搜尋，但 `insert` 的情況始終需要重新搜尋。

為了解決這個問題，Rust 目前有一套臨時的「內部修改」方法，這些方法接受多個值或閉包供集合依情境使用。HashMap 特別有以下這些方法：

```
fn find_or_insert<'a>(&'a mut self, k: K, v: V) -> &'a mut V
fn find_or_insert_with<'a>(&'a mut self, k: K, f: |&K| -> V) -> &'a mut V
fn insert_or_update_with<'a>(&'a mut self, k: K, v: V, f: |&K, &mut V|) -> &'a mut V
fn find_with_or_insert_with<'a, A>(&'a mut self, k: K, a: A, found: |&K, &mut V, A|, not_found: |&K, A| -> V) -> &'a mut V
```

這些方法不僅使用起來相當複雜，而且過度設計且呈組合爆炸式增長。它們似乎都會「以防萬一」地回傳一個指向所存取區域的可變參考，而 `find_with_or_insert_with` 還接受一個神奇的參數 `a`，試圖繞過它所需的*兩個*閉包無法同時捕獲同一個值的問題（儘管只有其中一個會被呼叫）。`find_with_or_insert_with` 實際上也在扮演 `insert_with_or_update_with` 的角色，這表明這些方法並未被妥善理解。

Rust 曾經歷過類似的處境：內部迭代。（作者注：據我所知）內部迭代令人困惑且複雜。然而解決方案很簡單：外部迭代。你能獲得內部迭代的所有優點，但介面更簡單，組合性也更強。因此，本 RFC 針對內部修改問題提出相同的解決方案。

## 詳細設計

這個設計完整且經過測試的「概念驗證」草案已在 hashmap 之上實作，因為它似乎是問題最嚴重的對象，同時也易於使用。它作為一個 pull request 放在[這裡](https://github.com/rust-lang/rust/pull/17378)。

所有內部修改方法都被集合上的單一方法所取代：`entry`。`entry` 的簽章將取決於具體的集合，但通常會與該資料結構的搜尋簽章相似。`entry` 將回傳一個 `Entry` 物件，該物件捕獲已完成搜尋的*狀態*，並允許對該區域進行修改。

為了方便起見，我們將以 hashmap 草案作為範例。

```
/// Get an Entry for where the given key would be inserted in the map
pub fn entry<'a>(&'a mut self, key: K) -> Entry<'a, K, V>;

/// A view into a single occupied location in a HashMap
pub struct OccupiedEntry<'a, K, V>{ ... }

/// A view into a single empty location in a HashMap
pub struct VacantEntry<'a, K, V>{ ... }

/// A view into a single location in a HashMap
pub enum Entry<'a, K, V> {
    /// An occupied Entry
    Occupied(OccupiedEntry<'a, K, V>),
    /// A vacant Entry
    Vacant(VacantEntry<'a, K, V>),
}
```

當然，API 的核心在於 Entry 的介面（已移除實作細節）：

```
impl<'a, K, V> OccupiedEntry<'a, K, V> {
    /// Gets a reference to the value of this Entry
    pub fn get(&self) -> &V;

    /// Gets a mutable reference to the value of this Entry
    pub fn get_mut(&mut self) -> &mut V;

    /// Converts the entry into a mutable reference to its value
    pub fn into_mut(self) -> &'a mut V;

    /// Sets the value stored in this Entry
    pub fn set(&mut self, value: V) -> V;

    /// Takes the value stored in this Entry
    pub fn take(self) -> V;
}

impl<'a, K, V> VacantEntry<'a, K, V> {
    /// Set the value stored in this Entry, and returns a reference to it
    pub fn set(self, value: V) -> &'a mut V;
}
```

這裡確實有一些奇特之處，讓我們來討論其背後的理由！

首先，`entry` 以值的方式接受 `key`，因為這是內部修改方法所觀察到的行為。此外，預先取得 `key` 讓實作在插入時需要擁有所有權的 `key` 時，可以避免*驗證*所提供的鍵。這個 key 實際上是 entry 的一個*保證人*。

一旦集合改革落地且 `Borrow` 和 `ToOwned` 可用後，以值方式取得 key 的做法可能會改變。目前這是一個可接受的解決方案，因為特別是這個功能的主要使用情境是當你*不確定*是否需要插入時，在這種情況下你應該做好插入的準備。否則，`find_mut` 可能就足夠了。

結果實際上是一個列舉，它要麼是 Occupied（已佔用），要麼是 Vacant（空缺）。這兩個變體分別對應於 key 在 map 中有配對，以及 key 沒有配對的具體型別。

如果沒有配對，使用者只有一個選項：使用 `set` 插入一個值，這也會插入保證人並銷毀 Entry。這是為了避免維護結構的開銷，因為此後該結構已不再特別有趣。

如果有配對，則提供更豐富的選項集。`get` 和 `get_mut` 提供對該位置所找到值的存取。`set` 的行為與空缺變體相同，但不會銷毀 entry，並且會產出舊值。`take` 則直接移除找到的值，並以與 `set` 類似的理由銷毀 entry。

讓我們看看現在如何撰寫 `insert_or_update`：

有兩種選項。我們可以採用以下方式：

```
// cleaner, and more flexible if logic is more complex
let val = match map.entry(key) {
    Vacant(entry) => entry.set(0),
    Occupied(entry) => entry.into_mut(),
};
*val += 1;
```

或者

```
// closer to the original, and more compact
match map.entry(key) {
    Vacant(entry) => { entry.set(1); },
    Occupied(mut entry) => { *entry.get_mut() += 1; },
}
```

無論哪種方式，現在都可以撰寫出與「直覺式」低效程式碼等價的內容，但其效率卻與複雜的 `insert_or_update` 方法相當。事實上，這與低效的操作方式極為相似，使用者可以合理地在*效能成為問題之前*忽略 Entry，而到了那時，遷移幾乎是微不足道的。閉包也不再需要來繞過「可能想要避免生成某些值除非必要」的問題，因為這自然地從正常的控制流程中得到解決。

如果你查看實作這個功能的實際 patch，你會發現 Entry 本身的實作非常簡單。大部分邏輯都很直觀。最大的工作量只是正確地捕獲搜尋狀態，而那基本上也是複製貼上的工作。

有了 Entry，也為……*配接器*打開了大門！真的很想要 `insert_or_update` 回來？那可以輕鬆地在此基礎上泛型地撰寫出來。然而，此類討論超出了本 RFC 的範圍。配接器可以在本功能落地並觀察使用情況後，以向後相容的方式來處理。此外，本提案不提供任何泛型的 Entry 特徵，目前偏好具體實作。

## 缺點

* 短期內會有更多結構體和更多方法

* 使用者需要思考更多集合操作「模式」

* `insert_or_update_with` 在避免範例中那種樣板程式碼方面算是頗為方便

## 替代方案

* 直接強硬表態，聲明「不支援高效的複雜操作」，並在沒有替代方案的情況下移除所有內部修改的東西。

* 嘗試建立更合理/標準的內部操作方法。

* 嘗試讓此功能成為 [Cursors](http://discuss.rust-lang.org/t/pseudo-rfc-cursors-reversible-iterators/386/7) 的子集，這實際上是一種雙向 `mut_iter`，其中回傳的參考借用了游標以防止別名/安全問題，從而可以在游標所在位置執行修改。然而，防止失效的代價會更高，而且游標語義在例如 HashMap 上是否有意義也不明確，因為你無法在*任意*位置插入*任意* key。

* 本 RFC 最初[提出了一個不使用列舉的設計，該設計複雜得多](https://github.com/Gankro/rust/commit/6d6804a6d16b13d07934f0a217a3562384e55612)。然而它對於 Key 操作有一些有趣的想法，因此我們在此提及以作歷史記錄。

## 未解決的問題

命名討論！
