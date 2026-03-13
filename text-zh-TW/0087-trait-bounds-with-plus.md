> 本文為 [RFC 0087](https://rust-lang.github.io/rfcs/0087-trait-bounds-with-plus.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-05-22
- RFC PR：[rust-lang/rfcs#87](https://github.com/rust-lang/rfcs/pull/87)
- Rust Issue：[rust-lang/rust#12778](https://github.com/rust-lang/rust/issues/12778)

## 摘要

特徵物件上的約束應以 `+` 分隔。

## 動機

在 DST 中，以下兩種形式之間存在歧義：

    trait X {
        fn f(foo: b);
    }


以及

    trait X {
        fn f(Trait: Share);
    }

詳情請參閱 Rust issue #12778。

此外，由於 kind 現在只是內建的特徵，將有約束的特徵物件視為特徵的組合是合理的。未來這可以擴展為允許由任意特徵組合構成的物件。

## 詳細設計

在一級特徵的特徵約束中，我們使用 `+` 取代 `:`（例如將 `&Trait:Share + Send` 改為 `&Trait + Share + Send`）。

在沒有括號的情況下，`+` 將不允許出現在 `as` 之後。這將透過型別文法中的一個特殊*限制*來實現：`as` 之後的特殊 `TYPE` 產生式將與一般的 `TYPE` 產生式相同，但不接受 `+` 作為二元運算子。

## 缺點

* `+` 可能不太美觀。

* 新增限制使型別文法比我期望的更加複雜，但社群對先前提案的反彈非常強烈。

## 替代方案

如果不這樣做，上述的不一致性和歧義將繼續存在。

## 未解決的問題

`'static` 約束在這一切中應如何定位？
