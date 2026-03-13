> 本文為 [RFC 0326](https://rust-lang.github.io/rfcs/0326-restrict-xXX-to-ascii.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-09-26
- RFC PR: [rust-lang/rfcs#326](https://github.com/rust-lang/rfcs/pull/326)
- Rust Issue: [rust-lang/rust#18062](https://github.com/rust-lang/rust/issues/18062)

## 摘要

在字串字面值情境中，將 `\xXX` 跳脫序列限制為僅 ASCII 字元範圍，即 `\x00` -- `\x7F`。字串字面值中輸入數值較高的 `\xXX` 將被拒絕（並附上建議使用 `\uNNNN` 跳脫序列的錯誤訊息）。

## 動機
[Motivation]: #motivation

在字串字面值情境中，當輸入值大於 `0x7F` 時，目前的 `\xXX` 字元跳脫序列可能造成混淆，因為它並不會將該位元組直接編碼，而是編碼為 `\u00XX` 跳脫序列所產生的結果。

因此，對於大於 `0x7F` 的輸入，`\xXX` 會在產生的字串字面值中編碼出多個位元組，如 [Rust 範例][Rust example] 附錄所示。

這與 C/C++ 程式設計師的預期行為不同（請參見 [C 中 xXX 的行為][Behavior of xXX in C] 附錄）。

（將單一位元組直接編碼至字串字面值中是不合法的，因為這樣會使字串不符合格式良好的 UTF-8。）

有人建議應完全移除 `\xXX` 字元跳脫序列（至少在字串字面值情境中）。本 RFC 採取稍微不那麼激進的立場：保留 `\xXX`，但在字串字面值中僅允許 ASCII 輸入。如此一來，在合理的情況下，人們仍可繼續使用這種跳脫格式（它比 `\uNNNN` 格式更短）。

以下是此議題相關討論的連結，其中包含直接建議本 RFC 策略的評論。

 * https://github.com/rust-lang/rfcs/issues/312
 * https://github.com/rust-lang/rust/issues/12769
 * https://github.com/rust-lang/rust/issues/2800#issuecomment-31477259
 * https://github.com/rust-lang/rfcs/pull/69#issuecomment-43002505
 * https://github.com/rust-lang/rust/issues/12769#issuecomment-43574856
 * https://github.com/rust-lang/meeting-minutes/blob/master/weekly-meetings/2014-01-21.md#xnn-escapes-in-strings
 * https://mail.mozilla.org/pipermail/rust-dev/2012-July/002025.html

請特別注意會議記錄的條目，其中團隊明確決定將事情維持「現狀」。

然而，在那次會議時，Rust 尚未有位元組字串字面值；當時人們透過 `bytes!` 巨集將字串字面值轉換為位元組陣列。（同樣地，那篇 rust-dev 的文章也來自 2012 年夏天，當時我們還沒有位元組字串字面值。）

現在情況已有所不同。`\xXX` 在位元組字串字面值中表示碼元（code unit），而在字串字面值中表示碼點（code point），這種不一致似乎並不優雅，反而是造成混淆的根源。（附帶說明：雖然 Felix 確實認同這個論點，但這種 `\xXX` 的情境依賴解釋在 Python 和 Racket 中都有先例；請參見 [Racket 範例][Racket example] 和 [Python 範例][Python example] 附錄。）

透過將 `\xXX` 限制在 `0x00`--`0x7F` 範圍內，我們完全迴避了「它是碼元還是碼點？」這個問題（這才是 rust-dev 討論串和會議記錄條目的*真正*背景）。本 RFC 是一個遠比切換至「`\xXX` 為碼元」解釋更為保守的選擇，對短期（即 1.0 發布）而言可以安全地採用。

預期的結果是減少 C/C++ 程式設計師（畢竟他們是我們轉換的主要目標受眾）以及任何 `\xXX` 絕不會產生超過一個位元組的語言的使用者的困惑。錯誤訊息將引導他們採用所需的語法。

## 詳細設計

在字串字面值情境中，`XX > 0x7F` 的 `\xXX` 輸入將被拒絕（並附上提及 `\uNNNN` 跳脫序列及位元組字串字面值格式 `b".."` 其中之一或兩者的錯誤訊息）。

當 `\xXX` 用於位元組字串字面值 `b"..."` 時，仍支援完整的位元組範圍。

原始字串在設計上不提供跳脫序列，因此不受影響。

字元與字串跳脫常式（例如 `core::char::escape_unicode`，以及 `"{:?}"` 格式化器所使用的）將被更新，使原本會印出 `XX > 0x7F` 的 `\xXX` 的字串輸入改為使用 `\uNNNN` 跳脫序列。

## 缺點

不採用此方案的一些理由：

 * 我們認為目前的行為是直覺的，

 * 它與語言 X 一致（因此有先例），

 * 現有函式庫依賴此行為，或

 * 我們希望優化字串字面值中輸入碼點在 `0x7F` 以上範圍的字元，而非優化 ASCII。

本 RFC 的論點是第一條是錯誤的。

雖然在某些語言中確實有「`\xXX` 為碼點」解釋的先例，但[多數][majority]語言似乎偏好「`\xXX` 為碼元」的觀點。本 RFC 的提案是透過限制 `\xXX` 的輸入範圍來迴避這個區別。

[majority]: https://mail.mozilla.org/pipermail/rust-dev/2012-July/002025.html

第三條是稻草人論點，因為我們尚未發布 1.0，所有東西都還可以更改。

本 RFC 不對第四條的有效性置評。

## 替代方案

* 我們可以從字串字面值中完全移除 `\xXX`。這將要求人們即使對 `00`--`0x7F` 範圍內的位元組也使用 `\uNNNN` 跳脫格式，這似乎令人惱火。

* 我們可以將字串字面值和位元組字串字面值情境中的 `\xXX` 含義從碼點切換為碼元。這在先前的會議中已被考慮並明確拒絕，如[動機][Motivation]一節所述。

## 未解決的問題

無。

## 附錄

### C 中 xXX 的行為
[Behavior of xXX in C]: #behavior-of-xxx-in-c

以下是一個 C 程式，說明 `xXX` 跳脫序列在該情境下字串字面值中的處理方式：

```c
#include <stdio.h>

int main() {
    char *s;

    s = "a";
    printf("s[0]: %d\n", s[0]);
    printf("s[1]: %d\n", s[1]);

    s = "\x61";
    printf("s[0]: %d\n", s[0]);
    printf("s[1]: %d\n", s[1]);

    s = "\x7F";
    printf("s[0]: %d\n", s[0]);
    printf("s[1]: %d\n", s[1]);

    s = "\x80";
    printf("s[0]: %d\n", s[0]);
    printf("s[1]: %d\n", s[1]);
    return 0;
}
```

其輸出如下：
```
% gcc example.c && ./a.out
s[0]: 97
s[1]: 0
s[0]: 97
s[1]: 0
s[0]: 127
s[1]: 0
s[0]: -128
s[1]: 0
```

### Rust 範例
[Rust example]: #rust-example

以下是一個 Rust 程式，探索 `\xXX` 序列在字串字面值和位元組字串字面值情境中各種處理方式。

```rust
 #![feature(macro_rules)]

fn main() {
    macro_rules! print_str {
        ($r:expr, $e:expr) => { {
            println!("{:>20}: \"{}\"",
                     format!("\"{}\"", $r),
                     $e.escape_default())
        } }
    }

    macro_rules! print_bstr {
        ($r:expr, $e:expr) => { {
            println!("{:>20}: {}",
                     format!("b\"{}\"", $r),
                     $e)
        } }
    }

    macro_rules! print_bytes {
        ($r:expr, $e:expr) => {
            println!("{:>9}.as_bytes(): {}", format!("\"{}\"", $r), $e.as_bytes())
        } }

    // println!("{}", b"\u0000"); // invalid: \uNNNN is not a byte escape.
    print_str!(r"\0", "\0");
    print_bstr!(r"\0", b"\0");
    print_bstr!(r"\x00", b"\x00");
    print_bytes!(r"\x00", "\x00");
    print_bytes!(r"\u0000", "\u0000");
    println!("");
    print_str!(r"\x61", "\x61");
    print_bstr!(r"a", b"a");
    print_bstr!(r"\x61", b"\x61");
    print_bytes!(r"\x61", "\x61");
    print_bytes!(r"\u0061", "\u0061");
    println!("");
    print_str!(r"\x7F", "\x7F");
    print_bstr!(r"\x7F", b"\x7F");
    print_bytes!(r"\x7F", "\x7F");
    print_bytes!(r"\u007F", "\u007F");
    println!("");
    print_str!(r"\x80", "\x80");
    print_bstr!(r"\x80", b"\x80");
    print_bytes!(r"\x80", "\x80");
    print_bytes!(r"\u0080", "\u0080");
    println!("");
    print_str!(r"\xFF", "\xFF");
    print_bstr!(r"\xFF", b"\xFF");
    print_bytes!(r"\xFF", "\xFF");
    print_bytes!(r"\u00FF", "\u00FF");
    println!("");
    print_str!(r"\u0100", "\u0100");
    print_bstr!(r"\x01\x00", b"\x01\x00");
    print_bytes!(r"\u0100", "\u0100");
}
```

在目前的 Rust 中，它產生如下輸出：
```
% rustc --version && echo && rustc example.rs && ./example
rustc 0.12.0-pre (d52d0c836 2014-09-07 03:36:27 +0000)

                "\0": "\x00"
               b"\0": [0]
             b"\x00": [0]
   "\x00".as_bytes(): [0]
 "\u0000".as_bytes(): [0]

              "\x61": "a"
                b"a": [97]
             b"\x61": [97]
   "\x61".as_bytes(): [97]
 "\u0061".as_bytes(): [97]

              "\x7F": "\x7f"
             b"\x7F": [127]
   "\x7F".as_bytes(): [127]
 "\u007F".as_bytes(): [127]

              "\x80": "\x80"
             b"\x80": [128]
   "\x80".as_bytes(): [194, 128]
 "\u0080".as_bytes(): [194, 128]

              "\xFF": "\xff"
             b"\xFF": [255]
   "\xFF".as_bytes(): [195, 191]
 "\u00FF".as_bytes(): [195, 191]

            "\u0100": "\u0100"
         b"\x01\x00": [1, 0]
 "\u0100".as_bytes(): [196, 128]
%
```

請注意，位元組字串字面值上 `\xXX` 的行為符合 [C 中 xXX 的行為][Behavior of xXX in C] 所建立的預期；這是好事。問題在於字串字面值情境中 `XX > 0x7F` 的 `\xXX` 行為，即第四和第五個範例中 `.as_bytes()` 呼叫顯示底層位元組陣列有兩個元素而非一個。

### Racket 範例
[Racket example]: #racket-example

```
% racket
Welcome to Racket v5.93.
> (define a-string "\xbb\n")
> (display a-string)
»
> (bytes-length (string->bytes/utf-8 a-string))
3
> (define a-byte-string #"\xc2\xbb\n")
> (bytes-length a-byte-string)
3
> (display a-byte-string)
»
> (exit)
%
```

上述程式碼說明在 Racket 中，`\xXX` 跳脫序列在位元組字串情境（該語言中的 `#".."` ）中表示碼元，而在字串情境（`".."`）中表示碼點。

### Python 範例
[Python example]: #python-example

```
% python
Python 2.7.5 (default, Mar  9 2014, 22:15:05)
[GCC 4.2.1 Compatible Apple LLVM 5.0 (clang-500.0.68)] on darwin
Type "help", "copyright", "credits" or "license" for more information.
>>> a_string = u"\xbb\n";
>>> print a_string
»

>>> len(a_string.encode("utf-8"))
3
>>> a_byte_string = "\xc2\xbb\n";
>>> len(a_byte_string)
3
>>> print a_byte_string
»

>>> exit()
%
```

上述程式碼說明在 Python 中，`\xXX` 跳脫序列在位元組字串情境（該語言中的 `".."`）中表示碼元，而在 *unicode* 字串情境（`u".."`）中表示碼點。
