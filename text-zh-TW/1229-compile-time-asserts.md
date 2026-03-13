> 本文為 [RFC 1229](https://rust-lang.github.io/rfcs/1229-compile-time-asserts.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: compile_time_asserts
- Start Date: 2015-07-30
- RFC PR: [rust-lang/rfcs#1229](https://github.com/rust-lang/rfcs/pull/1229)
- Rust Issue: [rust-lang/rust#28238](https://github.com/rust-lang/rust/issues/28238)

## 摘要

若常數求值器在求值一個並非真正常數求值情境的運算式時遭遇錯誤程式碼，必須發出警告，並以一般方式翻譯該運算式。

## 常數求值情境的定義

恰好有五個地方需要運算式為常數：

- 常數的初始化式：`const foo: ty = EXPR` 或 `static foo: ty = EXPR`
- 陣列的大小：`[T; EXPR]`
- 重複運算式的長度：`[VAL; LEN_EXPR]`
- 類 C 列舉變體的判別值
- 模式

未來 `const fn` 的函式主體也可能被視為常數求值情境。

任何其他運算式仍可能進行常數求值，但也可以以一般方式編譯並在執行期執行。

## 動機

即使運算式不在常數環境中，也會進行常數求值。

例如：

```rust
fn blub<T>(t: T) -> T { t }
let x = 5 << blub(42);
```

目前不會造成編譯器錯誤，而 `5 << 42` 則會。若常數求值器變得足夠智慧，它將能對 `blub` 函式進行常數求值。這將是一個破壞性變更，因為程式碼將無法再編譯。（這個情況發生在 https://github.com/rust-lang/rust/pull/26848）。

## 詳細設計

PR https://github.com/rust-lang/rust/pull/26848 與 https://github.com/rust-lang/rust/pull/25570 將為此類情況的警告樹立先例（進行中，尚未推送）。

當常數求值器在求值一般運算式時失敗，將發出警告，並繼續進行一般翻譯。

## 缺點

沒有。若我們不採取任何行動，常數求值器將無法變得更智慧。

## 替代方案

### 允許破壞性變更

讓編譯器對那些在執行期必然會 panic 的情況回報錯誤。

### 以無條件 panic 取代產生一般程式碼

GNAT（一個 Ada 編譯器）已經這樣做了：

```ada
procedure Hello is
  Var: Integer range 15 .. 20 := 21;
begin
  null;
end Hello;
```

匿名子型別 `Integer range 15 .. 20` 只接受 `[15, 20]` 範圍內的值。GNAT 利用這個知識，在編譯期發出以下警告：

```
warning: value not in range of subtype of "Standard.Integer" defined at line 2
warning: "Constraint_Error" will be raised at run time
```

我手邊沒有附帶 `-emit-llvm` 的 GNAT，但以下是使用 `-O0` 產生的組合語言：

```asm
.cfi_startproc
pushq   %rbp
.cfi_def_cfa_offset 16
.cfi_offset 6, -16
movq    %rsp, %rbp
.cfi_def_cfa_register 6
movl    $2, %esi
movl    $.LC0, %edi
movl    $0, %eax
call    __gnat_rcheck_CE_Range_Check
```


## 未解決的問題

### 對從未在常數環境中使用的 `const fn` 主體進行常數求值

目前，在非常數程式碼中被呼叫的 `const fn` 會被當作一般函式處理。

若函式主體中存在靜態已知的錯誤情況，編譯器應回報錯誤，即使該函式從未被呼叫。

同樣的規則也適用於未使用的關聯常數。
