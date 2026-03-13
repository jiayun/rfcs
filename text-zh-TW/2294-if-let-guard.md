> 本文為 [RFC 2294](https://rust-lang.github.io/rfcs/2294-if-let-guard.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `if_let_guard`
- Start Date: 2018-01-15
- RFC PR: [rust-lang/rfcs#2294](https://github.com/rust-lang/rfcs/pull/2294)
- Rust Issue: [rust-lang/rust#51114](https://github.com/rust-lang/rust/issues/51114)

## 摘要
[summary]: #summary

允許在 `match` 運算式的分支中使用 `if let` 守衛（guard）。

## 動機
[motivation]: #motivation

此功能可大幅簡化某些邏輯——當我們必須在配對某模式的同時，還需確認由 `match` 綁定值所計算出的某個值具有特定形式，而該值因成本高昂或由於仿射語意（affine semantics）無法重新計算時尤為有用。

關於更多動機，請參閱導引層級說明中的範例。若缺少此功能，我們可能需改寫成以下形式：
```rust
match ui.wait_event() {
    KeyPress(mod_, key, datum) =>
        if let Some(action) = intercept(mod_, key) { act(action, datum) }
        else { accept!(KeyPress(mod_, key, datum)) /* can't re-use event verbatim if `datum` is non-`Copy` */ }
    ev => accept!(ev),
}
```

`accept` 通常很冗長，將其移入另一個函式也不方便，例如當它參照了許多區域變數時。

以下是一個取自真實程式碼庫的（不完整）範例，用於回應 ANSI CSI 跳脫序列：

```rust
#[inline]
fn csi_dispatch(&mut self, parms: &[i64], ims: &[u8], ignore: bool, x: char) {
    match x {
        'C' => if let &[n] = parms { self.screen.move_x( n as _) }
               else { log_debug!("Unknown CSI sequence: {:?}, {:?}, {:?}, {:?}",
                                 parms, ims, ignore, x) },
        'D' => if let &[n] = parms { self.screen.move_x(-n as _) }
               else { log_debug!("Unknown CSI sequence: {:?}, {:?}, {:?}, {:?}",
                                 parms, ims, ignore, x) },
        'J' => self.screen.erase(match parms {
            &[] |
            &[0] => Erasure::ScreenFromCursor,
            &[1] => Erasure::ScreenToCursor,
            &[2] => Erasure::Screen,
            _ => { log_debug!("Unknown CSI sequence: {:?}, {:?}, {:?}, {:?}",
                              parms, ims, ignore, x); return },
        }, false),
        'K' => self.screen.erase(match parms {
            &[] |
            &[0] => Erasure::LineFromCursor,
            &[1] => Erasure::LineToCursor,
            &[2] => Erasure::Line,
            _ => { log_debug!("Unknown CSI sequence: {:?}, {:?}, {:?}, {:?}",
                              parms, ims, ignore, x); return },
        }, false),
        'm' => match parms {
            &[] |
            &[0] => *self.screen.def_attr_mut() = Attr { fg_code: 0, fg_rgb: [0xFF; 3],
                                                         bg_code: 0, bg_rgb: [0x00; 3],
                                                         flags: AttrFlags::empty() },
            &[n] => if let (3, Some(rgb)) = (n / 10, color_for_code(n % 10, 0xFF)) {
                self.screen.def_attr_mut().fg_rgb = rgb;
            } else {
                log_debug!("Unknown CSI sequence: {:?}, {:?}, {:?}, {:?}",
                           parms, ims, ignore, x);
            },
            _ => log_debug!("Unknown CSI sequence: {:?}, {:?}, {:?}, {:?}",
                            parms, ims, ignore, x),
        },
        _ => log_debug!("Unknown CSI sequence: {:?}, {:?}, {:?}, {:?}",
                        parms, ims, ignore, x),
    }
}
```

以下範例在使用 `if let` 守衛後都會更加清晰。特別是後者，作者認為控制流程更易於理解。

## 導引層級說明
[guide-level-explanation]: #guide-level-explanation

*（改編自 Rust 手冊）*

*配對守衛*（match guard）是在 `match` 分支的模式之後指定的 `if let` 條件，在模式配對成功的前提下，還必須滿足此條件才能選擇該分支。配對守衛適合用來表達單靠模式無法呈現的複雜邏輯。

條件中可使用模式所建立的變數，而 `match` 分支可使用 `if let` 模式中綁定的任何變數（以及 `match` 模式中綁定的任何變數，除非 `if let` 運算式已將它們移出）。

讓我們考慮一個範例，接收一個使用者介面事件（例如按鍵、指標移動），並走向以下兩條路徑之一：攔截事件並採取某些動作，或正常處理（此處的「正常處理」代表任意邏輯）：
```rust
match ui.wait_event() {
    KeyPress(mod_, key, datum) if let Some(action) = intercept(mod_, key) => act(action, datum),
    ev => accept!(ev),
}
```

以下是另一個範例，用於回應 ANSI CSI 跳脫序列：

```rust
#[inline]
fn csi_dispatch(&mut self, parms: &[i64], ims: &[u8], ignore: bool, x: char) {
    match x {
        'C' if let &[n] = parms => self.screen.move_x( n as _),
        'D' if let &[n] = parms => self.screen.move_x(-n as _),
        _ if let Some(e) = erasure(x, parms) => self.screen.erase(e, false),
        'm' => match parms {
            &[] |
            &[0] => *self.screen.def_attr_mut() = Attr { fg_code: 0, fg_rgb: [0xFF; 3],
                                                         bg_code: 0, bg_rgb: [0x00; 3],
                                                         flags: AttrFlags::empty() },
            &[n] if let (3, Some(rgb)) = (n / 10, color_for_code(n % 10, 0xFF)) =>
                self.screen.def_attr_mut().fg_rgb = rgb,
            _ => log_debug!("Unknown CSI sequence: {:?}, {:?}, {:?}, {:?}",
                            parms, ims, ignore, x),
        },
        _ => log_debug!("Unknown CSI sequence: {:?}, {:?}, {:?}, {:?}",
                        parms, ims, ignore, x),
    }
}

#[inline]
fn erasure(x: char, parms: &[i64]) -> Option<Erasure> {
    match x {
        'J' => match parms {
            &[] |
            &[0] => Some(Erasure::ScreenFromCursor),
            &[1] => Some(Erasure::ScreenToCursor),
            &[2] => Some(Erasure::Screen),
            _ => None,
        },
        'K' => match parms {
            &[] |
            &[0] => Some(Erasure::LineFromCursor),
            &[1] => Some(Erasure::LineToCursor),
            &[2] => Some(Erasure::Line),
            _ => None,
        },
        _ => None,
    }
}
```


## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

本提案為 `match` 分支引入以下語法：`pat if let guard_pat = guard_expr => body_expr`，其語意為：當且僅當 `match` 的參數配對 `pat`，且 `guard_expr` 配對 `guard_pat` 時，才選擇此分支。`pat` 的變數在 `guard_expr` 中可見，而 `pat` 與 `guard_pat` 的變數在 `body_expr` 中均可使用。其餘語法與 `if` 守衛相同。（事實上，`if` 守衛實質上成為 `if let` 守衛的語法糖。）

一個分支不可同時擁有 `if` 和 `if let` 守衛。

## 缺點
[drawbacks]: #drawbacks

* 進一步增加了文法的複雜度。
* 本質上仍是語法糖，但轉換回現有 Rust 語法的過程可能不直觀。

## 理由與替代方案
[alternatives]: #alternatives

* 主要替代方案是將守衛改寫為 `if` 守衛並在 `match` 分支中綁定，或在某些情況下改寫進 `match` 的參數中；或是在 `match` 分支中撰寫 `if let` 並將 `match` 其餘部分複製到 `else` 分支中——此語法所能做到的事，現有的 Rust 語法已經可以實作（據作者所知）；本提案純屬人體工學改善，但作者認為在人體工學上的收益是顯著的。
* 所提出的語法與我們既有的 `if` 守衛語法，以及 `if` 與 `if let` 運算式之間的類比，使其感覺相當自然。未考慮其他替代語法。

## 未解決的問題
[unresolved]: #unresolved-questions

本提案範圍內的問題：目前尚無已知問題。

範圍外的問題：

* 是否應允許多個守衛？本提案僅允許單一 `if let` 守衛。`if` 守衛可透過 `&&` 組合——[已有一個 RFC](https://github.com/rust-lang/rfcs/issues/929) 提議允許在 `if let` 中使用 `&&`，因此未來在 `if let` 守衛中也可能需要跟進此做法。
* 如果 `guard_expr` 移出了 `pat` 但配對失敗，會發生什麼？這對 `if` 守衛而言已是一個已知問題，且（據作者所知）尚未在任何地方正式規範——本提案（隱含地）沿用了該行為。
