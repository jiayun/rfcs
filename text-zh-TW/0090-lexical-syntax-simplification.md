> 本文為 [RFC 0090](https://rust-lang.github.io/rfcs/0090-lexical-syntax-simplification.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2014-05-23
- RFC PR: [rust-lang/rfcs#90](https://github.com/rust-lang/rfcs/pull/90)
- Rust Issue: [rust-lang/rust#14504](https://github.com/rust-lang/rust/issues/14504)

## 摘要

簡化 Rust 的詞法語法，使工具更易於使用，定義也更加明確。

## 動機

Rust 的詞法分析器（lexer）承擔了大量工作。它會對字串與字元字面值中的跳脫序列進行反跳脫處理，並解析 4 種不同進位制的數值字面值。此外它也會去除注解，這雖然合理，但在不借助特殊技巧的情況下，對於美化輸出或語法高亮而言可能並不理想。由於許多字元在字串中可以同時以跳脫或非跳脫形式出現（例如定位字元、換行字元以及 Unicode 字元），詞法分析後便無法判斷原始碼中某個字元究竟是跳脫形式還是非跳脫形式，這使得詞法分析器難以對照模型進行測試。

## 詳細設計

以下 (antlr4) 語法完整描述了所提議的詞法語法：

    lexer grammar RustLexer;

    /* import Xidstart, Xidcont; */

    /* Expression-operator symbols */

    EQ      : '=' ;
    LT      : '<' ;
    LE      : '<=' ;
    EQEQ    : '==' ;
    NE      : '!=' ;
    GE      : '>=' ;
    GT      : '>' ;
    ANDAND  : '&&' ;
    OROR    : '||' ;
    NOT     : '!' ;
    TILDE   : '~' ;
    PLUS    : '+' ;
    MINUS   : '-' ;
    STAR    : '*' ;
    SLASH   : '/' ;
    PERCENT : '%' ;
    CARET   : '^' ;
    AND     : '&' ;
    OR      : '|' ;
    SHL     : '<<' ;
    SHR     : '>>' ;

    BINOP
        : PLUS
        | MINUS
        | STAR
        | PERCENT
        | CARET
        | AND
        | OR
        | SHL
        | SHR
        ;

    BINOPEQ : BINOP EQ ;

    /* "Structural symbols" */

    AT         : '@' ;
    DOT        : '.' ;
    DOTDOT     : '..' ;
    DOTDOTDOT  : '...' ;
    COMMA      : ',' ;
    SEMI       : ';' ;
    COLON      : ':' ;
    MOD_SEP    : '::' ;
    LARROW     : '->' ;
    FAT_ARROW  : '=>' ;
    LPAREN     : '(' ;
    RPAREN     : ')' ;
    LBRACKET   : '[' ;
    RBRACKET   : ']' ;
    LBRACE     : '{' ;
    RBRACE     : '}' ;
    POUND      : '#';
    DOLLAR     : '$' ;
    UNDERSCORE : '_' ;

    KEYWORD : STRICT_KEYWORD | RESERVED_KEYWORD ;

    fragment STRICT_KEYWORD
      : 'as'
      | 'box'
      | 'break'
      | 'continue'
      | 'crate'
      | 'else'
      | 'enum'
      | 'extern'
      | 'fn'
      | 'for'
      | 'if'
      | 'impl'
      | 'in'
      | 'let'
      | 'loop'
      | 'match'
      | 'mod'
      | 'mut'
      | 'once'
      | 'proc'
      | 'pub'
      | 'ref'
      | 'return'
      | 'self'
      | 'static'
      | 'struct'
      | 'super'
      | 'trait'
      | 'true'
      | 'type'
      | 'unsafe'
      | 'use'
      | 'virtual'
      | 'while'
      ;

    fragment RESERVED_KEYWORD
      : 'alignof'
      | 'be'
      | 'const'
      | 'do'
      | 'offsetof'
      | 'priv'
      | 'pure'
      | 'sizeof'
      | 'typeof'
      | 'unsized'
      | 'yield'
      ;

    // Literals

    fragment HEXIT
      : [0-9a-fA-F]
      ;

    fragment CHAR_ESCAPE
      : [nrt\\'"0]
      | [xX] HEXIT HEXIT
      | 'u' HEXIT HEXIT HEXIT HEXIT
      | 'U' HEXIT HEXIT HEXIT HEXIT HEXIT HEXIT HEXIT HEXIT
      ;

    LIT_CHAR
      : '\'' ( '\\' CHAR_ESCAPE | ~[\\'\n\t\r] ) '\''
      ;

    INT_SUFFIX
      : 'i'
      | 'i8'
      | 'i16'
      | 'i32'
      | 'i64'
      | 'u'
      | 'u8'
      | 'u16'
      | 'u32'
      | 'u64'
      ;

    LIT_INTEGER
      : [0-9][0-9_]* INT_SUFFIX?
      | '0b' [01][01_]* INT_SUFFIX?
      | '0o' [0-7][0-7_]* INT_SUFFIX?
      | '0x' [0-9a-fA-F][0-9a-fA-F_]* INT_SUFFIX?
      ;

    FLOAT_SUFFIX
      : 'f32'
      | 'f64'
      | 'f128'
      ;

    LIT_FLOAT
      : [0-9][0-9_]* ('.' | ('.' [0-9][0-9_]*)? ([eE] [-+]? [0-9][0-9_]*)? FLOAT_SUFFIX?)
      ;

    LIT_STR
      : '"' ('\\\n' | '\\\r\n' | '\\' CHAR_ESCAPE | .)*? '"'
      ;

    /* this is a bit messy */

    fragment LIT_STR_RAW_INNER
      : '"' .*? '"'
      | LIT_STR_RAW_INNER2
      ;

    fragment LIT_STR_RAW_INNER2
      : POUND LIT_STR_RAW_INNER POUND
      ;

    LIT_STR_RAW
      : 'r' LIT_STR_RAW_INNER
      ;

    fragment BLOCK_COMMENT
      : '/*' (BLOCK_COMMENT | .)*? '*/'
      ;

    COMMENT
      : '//' ~[\r\n]*
      | BLOCK_COMMENT
      ;

    IDENT : XID_start XID_continue* ;

    LIFETIME : '\'' IDENT ;

    WHITESPACE : [ \r\n\t]+ ;


與現有詞法語法相比，有幾項值得注意的變更：

- 非文件注解不會被去除。作為補償，解析器在遇到 `COMMENT` token 時，可以自行判斷是否為文件注解。這可以用一個簡單的正規表達式完成：`(//(/[^/]|!)|/\*(\*[^*]|!))`。
- 數值字面值不再根據是否帶有型別後綴加以區分，也不再從二進位、八進位或十六進位轉換為十進位，底線也不會被去除。這些操作可以在解析器中輕易完成。
- 字元跳脫序列不會被反跳脫。也就是說，若你寫下 `'\x20'`，詞法分析器會回傳 `LIT_CHAR('\x20')` 而非 `LIT_CHAR(' ')`。字串字面值亦同。

詞法分析器的輸出結果將成為帶有標注的區間（annotated spans）——記錄文件的哪個部分對應哪種 token 型別。就連空白字元也會被分類。

## 缺點

在 token 串流中包含注解和空白字元的做法非常不傳統，且並非嚴格必要。
