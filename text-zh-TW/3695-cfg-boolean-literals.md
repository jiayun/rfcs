> 本文為 [RFC 3695](https://rust-lang.github.io/rfcs/3695-cfg-boolean-literals.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `cfg_boolean_literals`
- Start Date: 2024-09-16
- RFC PR: [rust-lang/rfcs#3695](https://github.com/rust-lang/rfcs/pull/3695)
- Tracking Issue: [rust-lang/rust#131204](https://github.com/rust-lang/rust/issues/131204)

## Summary
[summary]: #summary

允許將 `true` 和 `false` 布林字面值作為 `cfg` 謂詞使用，即 `cfg(true)`/`cfg(false)`。

## Motivation
[motivation]: #motivation

在開發專案時，我們常常需要暫時停用某段程式碼；例如，在重構程式碼庫時，可以用來停用有錯誤的函式。

目前，程式設計師最常見的做法是將程式碼區塊註解掉（這樣語法高亮功能就會失效），或是使用 `cfg(any())`（其語意並不直觀）。

透過允許 `#[cfg(false)]`，我們可以提供一種明確且更直覺的方式來停用程式碼，同時保留 IDE 的功能。

允許 `cfg(true)` 也能讓暫時啟用被 `cfg` 排除的程式碼變得更簡便；可以在 `cfg(any(..))` 列表中加入一個 `true`。目前等效的做法是加入 `cfg(all())`。

## Guide-level explanation
[guide-level-explanation]: #guide-level-explanation

布林字面值（即 `true` 和 `false`）可作為 `cfg` 謂詞使用，分別恆常求值為 true/false。

## Reference-level explanation
[reference-level-explanation]: #reference-level-explanation

配置謂詞的語法應擴展以包含布林字面值：

> **<sup>Syntax</sup>**\
> _ConfigurationPredicate_ :\
> &nbsp;&nbsp; &nbsp;&nbsp; _ConfigurationOption_\
> &nbsp;&nbsp; | _ConfigurationAll_\
> &nbsp;&nbsp; | _ConfigurationAny_\
> &nbsp;&nbsp; | _ConfigurationNot_ \
> &nbsp;&nbsp; | `true` | `false`

並且應將以下說明加入謂詞的解釋中：
> - `true` 或 `false` 字面值，分別恆常為 `true`/`false`

`cfg(r#true)` 和 `cfg(r#false)` 應繼續按照先前的方式運作（即在傳入 `--cfg true`/`--cfg false` 時啟用）。

`true` 和 `false` 應在所有使用配置謂詞的地方都受到支援，包括：
- `#[cfg(..)]` 屬性
- `cfg!(..)` 巨集
- `#[cfg_attr(.., ..)]` 屬性

## Drawbacks
[drawbacks]: #drawbacks

由於使用上更加便利，這可能會鼓勵將無條件停用的程式碼區塊提交進版本庫，而這是不理想的行為。

## Rationale and alternatives
[rationale-and-alternatives]: #rationale-and-alternatives

- 也可以改用 `cfg(disabled|enabled)` 的寫法，或僅用 `cfg(none)` 來停用程式碼。然而，賦予有效識別符特殊含義會改變現有程式碼的語意，需要引入新版次（edition）。
- 由於現有謂詞都求值為布林值，使用布林字面值是最直覺的寫法。

## Prior art
[prior-art]: #prior-art

許多具有條件編譯機制的語言都提供完全停用程式碼區塊的方式。

- C：`#if 0`
- C#：`#if false`
- Dlang：`version(none)`
- Haskell：`#if 0`

在 [GitHub](https://github.com/search?q=%23%5Bcfg%28false%29%5D+language%3ARust&type=code) 上搜尋 `cfg(false)`，可以發現許多專案（包含 Rust 本身）使用 `cfg(FALSE)` 來達成這個效果——儘管這會觸發 `check-cfg` 警告。

## Future possibilities
[future-possibilities]: #future-possibilities

未來的 lint 可以建議將 `cfg(any())` 之類的結構替換為 `cfg(false)`，並將 `cfg(all())` 替換為 `cfg(true)`。

`check-cfg` 的 lint 也可以針對 `FALSE` 這類識別符加入特例處理，建議改用 `cfg(false)`。
