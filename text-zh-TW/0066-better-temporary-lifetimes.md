> 本文為 [RFC 0066](https://rust-lang.github.io/rfcs/0066-better-temporary-lifetimes.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-05-04
- RFC PR：[rust-lang/rfcs#66](https://github.com/rust-lang/rfcs/pull/66)
- Rust Issue：[rust-lang/rust#15023](https://github.com/rust-lang/rust/issues/15023)

## 摘要

當暫時值出現在 let 綁定中時，其生命週期會延續至所屬的區塊結束。但這僅在直接取得暫時值的參照時才成立。此邏輯應加以擴展，使任何生命週期最終歸屬於 let 綁定的暫時值，其清理範圍都能被延長。

例如，以下程式碼目前無法運作，但應該要可以：

```rust
use std::os;

fn main() {
	let x = os::args().slice_from(1);
	println!("{}", x);
}
```

## 動機

暫時值的生命週期目前有些令人困惑。有時候你可以保留對它們的參照，有時候則會遇到可怕的「borrowed value does not live long enough」錯誤。有時候某個操作可以運作，但等效的操作卻會報錯，例如 `~[T]` 自動參照為 `&[T]` 可以運作，但呼叫 `.as_slice()` 卻不行。整體而言，感覺編譯器在判定暫時值生命週期不夠長時，過於嚴格了。

## 缺點

我想不到任何缺點。

## 詳細設計

當暫時值的參照被傳遞給函式（無論是作為一般引數還是作為方法的 `self` 引數），且該函式回傳的值與暫時值參照具有相同的生命週期時，暫時值的生命週期應以與未呼叫該函式時相同的方式延長。

例如，`~[T].as_slice()` 接受 `&'a self` 並回傳 `&'a [T]`。在型別為 `~[T]` 的暫時值上呼叫 `as_slice()` 時，會隱式地取得參照 `&'a ~[T]` 並回傳值 `&'a [T]`。此回傳值應被視為延長了 `~[T]` 暫時值的生命週期，就如同直接取得明確的參照（並跳過方法呼叫）一樣。

## 替代方案

不做此變更。我們接受令人意外的借用檢查錯誤，以及醜陋的變通寫法：

```rust
let x = os::args();
let x = x.slice_from(1);
```

## 未解決的問題

據我所知沒有。
