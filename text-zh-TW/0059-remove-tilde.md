> 本文為 [RFC 0059](https://rust-lang.github.io/rfcs/0059-remove-tilde.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-04-30
- RFC PR：[rust-lang/rfcs#59](https://github.com/rust-lang/rfcs/pull/59)
- Rust Issue：[rust-lang/rust#13885](https://github.com/rust-lang/rust/issues/13885)

## 摘要

波浪號（`~`）運算子與型別建構不支援 allocator，因此應移除，改為使用 `box` 關鍵字及型別的 language item。

## 動機

* 標準函式庫中將會有一個唯一指標型別 `Box<T,A>`，其中 `A` 是 allocator。`~T` 型別語法不允許自訂 allocator。因此，若要在支援 allocator 的同時保留 `~T`，我們需要讓它成為 `Box<T,Heap>` 的別名。本著「只用一種方式做事」的精神，移除 `~` 作為型別表示法似乎是更好的選擇。

* `~EXPR` 和 `box EXPR` 是重複的功能；前者不支援 allocator。同樣本著「只用唯一一種方式做事」的精神，我希望移除 `~EXPR`。

* 有些人認為 `~` 令人困惑，因為它不如 `Box` 具有自說明性。

* `~` 可能會鼓勵人們盲目地添加符號，試圖讓程式碼通過編譯，而不是查閱函式庫文件。

## 缺點

在某些情境下，`~T` 可能被視為常見模式的方便語法糖。

## 詳細設計

從語言中移除 `~EXPR` 產生式，並將所有此類用法轉換為 `box`。

新增一個 language item `box`。該 language item 將定義在 `liballoc` 中（注意：不是 `libmetal`/`libmini`，那是用於裸機程式設計的），如下所示：

    #[lang="box"]
    pub struct Box<T,A=Heap>(*T);

編譯器的所有部分對 `Box<T>` 實例的處理方式，與目前對 `~T` 的處理方式完全相同。

`Box<T>` 的解構形式將是 `box PAT`，如下所示：

    let box(x) = box(10);
    println!("{}", x); // 印出 10

## 替代方案

另一種可能的設計是保留 `~T` 作為語法糖。這樣做的影響是常見模式會更簡短，但基於上述「動機」中所述的理由，我不希望這樣做。

## 未解決的問題

Allocator 的設計尚未完全確定。

`Box<T>` 的 struct 本質與 `~T` 的內建本質合併時，可能會出現無法預見的交互作用。
