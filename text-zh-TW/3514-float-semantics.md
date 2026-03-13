> 本文為 [RFC 3514](https://rust-lang.github.io/rfcs/3514-float-semantics.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `float_semantics`
- Start Date: 2023-10-14
- RFC PR: [rust-lang/rfcs#3514](https://github.com/rust-lang/rfcs/pull/3514)
- Tracking Issue: [rust-lang/rust#128288](https://github.com/rust-lang/rust/issues/128288)

## 摘要
[summary]: #summary

本 RFC 提出一份關於浮點運算預期行為的規範。
rustc 目前的實作已經符合此規範，因此在接受本 RFC 後不需要任何編譯器變更。
（不過我們可能可以穩定化一些 `const fn` 功能，詳見下文。）

Rust 的浮點運算遵循 IEEE 754-2008——但在產生 NaN 的運算上有一些注意事項：IEEE 幾乎不保證 NaN 的符號位元和 payload 位元；然而，實際硬體並不會完全任意地選擇這些位元，Rust 將會向程式設計師公開部分由硬體提供的保證。
另一方面，NaN 的產生是非確定性的：對相同的輸入執行相同的運算多次，可能會產生不同的結果。
還有一個注意事項：雖然 IEEE 規定浮點運算永遠不會輸出 signaling NaN，但 Rust 的浮點運算*可以*產生 signaling NaN，*但僅當*輸入是 signaling 的情況下。
這表示程式中唯一能看到 signaling NaN 的方式是透過 `from_bits`（或等效的 unsafe 操作）來建立。

編譯期的浮點運算遵循相同的規範。特別是，由於涉及 NaN 位元模式的運算是非確定性的，相同的運算在編譯期（`const` 上下文中）執行與在執行期執行可能會產生不同的 NaN 位元模式。
當然，編譯期直譯器仍然是確定性的。在確定性的機器上實作非確定性語言是完全可行的，只要做出某些固定的選擇即可。然而，我們不會指定特定的選擇，也不保證未來會保持不變。

## 動機
[motivation]: #motivation

我們有大量的 open issues 歸結為「這個浮點運算序列是否允許產生給定的結果」。
這是由 LLVM 最佳化帶來的意外效果、MIR 和 LLVM 最佳化中的 bug，以及某些 target 上的 bug（或至少是不合規）等因素共同造成的。相關 issues 的彙整請見[此處](https://github.com/rust-lang/unsafe-code-guidelines/issues/237)。

是時候不再讓我們的使用者對於實際上保證什麼、不保證什麼一無所知了。

## 指南層級說明
[guide-level-explanation]: #guide-level-explanation

浮點型別的基本運算通常會產生完全符合 IEEE 754-2008 的結果：
如果你從未在 NaN 上使用 `to_bits`、`copysign`、`is_sign_negative` 或 `is_sign_positive`，也沒有使用 `from_bits` 建構 NaN，也沒有使用任何與這些安全方法等效的 unsafe 操作，那麼你的程式碼將無法觀察到任何非確定性，且行為符合 IEEE 規範。

如果你*確實*在 NaN 上使用了這些操作，那麼你觀察到的確切行為可能取決於編譯器版本、編譯器旗標、目標架構，甚至可能是非確定性的（即對相同的輸入執行相同的運算兩次可能會產生不同的結果）。
在這些情況下產生的結果*不*總是符合 IEEE 規範。
請參閱參考章節了解確切的保證內容。

當浮點值僅被傳遞時，其內容（包括 NaN 的位元）*不會*改變。

當你在 [`const` 上下文](https://doc.rust-lang.org/reference/const_eval.html#const-context)中使用浮點運算時，適用相同的規範：NaN 位元模式是非確定性的。
特別是，編譯期產生的位元模式可能與相同運算在執行期產生的位元模式不同。

某些 target 已知無法精確實作這些語意（見[下方](#target-specific-problems)）。
[平台支援頁面](https://doc.rust-lang.org/rustc/platform-support.html)會列出這些注意事項。

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

本 RFC 規定了 `+`、`-`（一元和二元）、`*`、`/`、`%`、`abs`、`copysign`、`mul_add`、`sqrt`、涉及浮點型別的 `as` 轉型，以及浮點型別上所有比較運算的行為。
此處「浮點型別」指的是 `f32` 和 `f64`，以及未來可能新增的所有類似型別，如 `f16`、`f128`。
除了以下處理的情況外，這些運算產生的結果完全符合 IEEE 754-2008（使用 roundTiesToEven [浮點轉整數的轉型除外，它們使用向零捨入]，以及無 trap 的預設例外處理，不使用 abruptUnderflow/flush-to-zero）。
`%` 的行為與 C 語言中的 `fmod` 相同（此運算不在 IEEE 規範中）。
當浮點值僅被傳遞時（即在上述運算或任何函式庫提供的浮點運算之外），其表示位元*不會*改變。

例外情況適用於運算輸出為 NaN，且該運算不是「位元運算」（一元 `-`、`abs`、`copysign`）的情形。
在這種情況下，我們通常遵循[與 LLVM 相同的規則](https://llvm.org/docs/LangRef.html#behavior-of-floating-point-nan-values)，這些規則與 IEEE 規範不同。
此外，Rust 認為浮點狀態位元是不可觀察的，且 Rust 不支援以替代捨入模式或其他變更過的浮點控制位元來執行浮點運算。

具體來說，我們先建立一些術語：
浮點 NaN 值由符號位元、quiet/signaling 位元和 payload（構成 significand（即尾數）的其餘部分，不包含 quiet/signaling 位元）組成。Rust 假定 quiet/signaling 位元設為 ``1`` 表示 quiet NaN（QNaN），值為 ``0`` 表示 signaling NaN（SNaN）。以下我們將其簡稱為「quiet 位元」。

對於上述列出的運算，當回傳 NaN 值時，適用以下規則：
結果具有非確定性的符號；quiet 位元和 payload 從以下選項集合中非確定性地選擇：

- **偏好 NaN（Preferred NaN）**：quiet 位元被設定，payload 全為零。
- **靜默化 NaN 傳播（Quieting NaN propagation）**：quiet 位元被設定，payload 從任何是 NaN 的輸入運算元複製而來。
  如果輸入和輸出的 payload 大小不同（即 `as` 轉型的情況），則
  - 如果輸出比輸入小，payload 的低位位元會被丟棄。
  - 如果輸出比輸入大，payload 會在低位位元補零。
- **不變 NaN 傳播（Unchanged NaN propagation）**：quiet 位元和 payload 從任何是 NaN 的輸入運算元複製而來。
  如果輸入和輸出的大小不同（即 `as` 轉型的情況），適用與「靜默化 NaN 傳播」相同的規則，但有一個例外：如果輸出比輸入小，丟棄低位位元可能導致 payload 為 0；payload 為 0 對 signaling NaN 是不可能的（全零 significand 編碼的是無窮大），因此不變 NaN 傳播無法在某些輸入下發生。
- **Target 特定 NaN（Target-specific NaN）**：quiet 位元被設定，payload 從 target 特定的「額外」可能 NaN payload 集合中選取。該集合可能取決於輸入運算元的值。
  此集合在 x86、ARM 和 RISC-V（32 位元和 64 位元）上為空，但在其他架構上可能非空。此集合非空的 target 應在適當的位置記錄此資訊，例如其平台支援頁面。
  （例如，在 wasm 上，如果任何輸入 NaN 的 payload 不是偏好的全零，或任何輸入 NaN 是 SNaN，則此集合包含所有可能的 payload；否則為空。在 SPARC 上，此集合由全一 payload 組成。）

特別是，如果所有輸入 NaN 都是 quiet 的（或沒有輸入 NaN），那麼輸出 NaN 一定是 quiet 的。Signaling NaN 輸出只有在作為輸入值提供時才會發生。例如，"fmul SNaN, 1.0" 可能被簡化為 SNaN 而非 QNaN。類似地，如果所有輸入 NaN 都是偏好的（或沒有輸入 NaN）且 target 沒有任何「額外」NaN payload，則輸出 NaN 保證是偏好的。

非確定性的選擇在運算執行時發生；也就是說，NaN 產生的浮點運算結果是一個穩定的位元模式（多次查看這些位元會產生一致的結果），但對相同的輸入執行相同的運算兩次可能會產生不同的結果。

除非另有說明，相同的規則也適用於其他函式庫函式回傳的 NaN（例如 `min`、`minimum`、`max`、`maximum`）；它們語意的其他方面以及對應的 IEEE 754-2008 運算記載於各函式的文件中。

### `const` 語意

`const` 項目（以及 CTFE 的其他進入點）的求值必然是確定性的，以確保型別系統的健全性。
浮點的 `const` 使用不提供超出此範圍的保證：
當浮點運算產生 NaN 結果時，所得到的 NaN 位元模式是運算輸入的*某個*確定性函式，且滿足對執行期浮點語意施加的限制。
然而，確切的函式未被指定，且允許跨 target、跨 Rust 版本，甚至隨編譯器旗標而改變。
特別是，不保證 const 求值中做出的選擇與執行期做出的選擇一致。
也就是說，以下斷言是允許失敗的（實際上，它[在目前版本的 Rust 中確實會失敗](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=a594d2975c29b1c7fa457a4ec4ae4b87)）：

```rust
use std::hint::black_box;

const C: f32 = 0.0 / 0.0;

fn main() {
    let c: f32 = 0.0 / black_box(0.0);
    assert_eq!(C.to_bits(), c.to_bits());
}
```

這表示在相同的引數上求值相同的 `const fn` 可能在編譯期和執行期產生不同的結果。
然而，請注意這些函式本身就是非確定性的：即使在執行期對相同的引數求值相同的函式兩次也[可以且確實會](https://play.rust-lang.org/?version=stable&mode=release&edition=2021&gist=50b5a549fa1fe259cea5ad138066ccf0)產生不同的結果！

換句話說，考慮以下程式碼：

```rust
const fn div(x: f32) -> i32 {
    unsafe { std::mem::transmute(x / x) }
}

// 這不保證總是成功。這是新的，目前
// 所有你能寫的 `const fn` 都保證這一點。
assert_eq!(div(0.0), div(0.0));
// 因此，在編譯期和執行期可能觀察到不同的結果。
const C: i32 = div(0.0);
assert_eq!(C, div(0.0));
```

第一個斷言在實務上極不可能失敗（這需要兩次 `div` 的呼叫被以不同方式最佳化）。
但第二個斷言在目前的 nightly 版本中，在 debug 模式下[確實會失敗](https://play.rust-lang.org/?version=nightly&mode=debug&edition=2021&gist=0b4b952929c9ebcd2bd50aee54e6cdf4)。

即使在求值給定的 `const` 項目時執行相同的運算式（如 `0.0 / 0.0`）兩次，或在兩個不同的 `const` 項目中執行，也可能產生不同的結果。
型別系統唯一需要的保證是，在不同的編譯單元中重複求值 `some_crate::SOME_CONST` 會產生一致的結果，因此這就是我們所保證的全部。

這解決了阻礙浮點運算在 `const fn` 中使用的最後一個未解決問題。
當 RFC 被接受後，`const_fn_floating_point_arithmetic` feature gate 和 `const fn to_bits` 方法可以被穩定化。

### 關於浮點環境的假設

本 RFC 主要關注 Rust 向使用者提供的保證。
這些保證如何實現是實作細節，在撰寫純 Rust 程式碼時不可觀察。
然而，當 Rust 與 inline assembly 混合使用時，這些細節*確實*變得可觀察。
為確保 Rust 能向使用者程式碼提供上述保證，inline assembly 以任何方式改變浮點運算行為都是未定義行為：離開 inline assembly 區塊時，浮點控制位元必須與進入 inline assembly 區塊時完全相同。
這只是一般原則的一個實例：inline assembly 違反 Rust 編譯器在目標硬體上實作 Rust 語意時所依賴的任何不變條件都是未定義行為。
此外，觀察浮點例外狀態會產生完全未指定的結果：Rust 浮點運算可能會也可能不會在程式碼中原本撰寫的位置執行，即使原始碼中沒有浮點運算，浮點狀態位元也可能改變。

（這與 C 語言中不使用 `#pragma STD FENV_ACCESS` 的情況非常類似。）

**透過在 NaN 產生時觸發 trap 來除錯浮點計算。**
人們利用浮點控制位元的一種方式是用於除錯：透過啟用 NaN 產生時的 trap，程式可以在浮點運算產生 NaN 時中止或觸發除錯器。
根據上述措辭，這是未定義行為。
原因在於編譯器的轉換可以且將會改變 trap 觸發的時機和位置：
例如，最佳化器可能在未證明迴圈確實會執行的情況下，將浮點運算 `a / b` 移出迴圈，如果此運算最終產生 NaN，程式就會在 Rust 原始碼語意上甚至沒有任何浮點運算被執行的情況下觸發 trap。
這就是編譯器依賴浮點運算永不觸發 trap 的意義，也是違反該假設構成未定義行為的意義。
然而，就 RFC 作者所知，目前這是此特定未定義行為可能造成的最壞後果：trap 可能在原始程式中沒有浮點運算時觸發，且 trap 可能在確實有 NaN 產生時*不*觸發（因為最佳化移動或移除了此運算）。
使用 trap-on-NaN 作為除錯技術的程式設計師仍然可以使用此技術，只要他們了解這些注意事項。
話雖如此，這不是穩定的保證，且很難確定穩定保證該如何措辭。

## 缺點
[drawbacks]: #drawbacks

- 本 RFC 對某些 target 來說限制太多，對某些使用者來說又太模糊：太模糊是因為 NaN 的符號仍然完全是非確定性的，這在硬體上實際上並非如此。
  如下小節所示，它也限制太多。
- 看起來某些 target，如 FreeBSD，在 signal handler 中會將浮點環境置於未指定狀態（[相關連結](https://reviews.freebsd.org/D33599)）。
  [Linux 特意避免了這一點](https://yarchive.net/comp/linux/fp_state_save.html)，因為它會破壞例如 glibc 的 `memcpy` 實作（如果可用則使用 SSE 暫存器）。
  Rust（就像不使用 `#pragma STD FENV_ACCESS` 的 C 語言一樣）目前無法在這類 target 上用來撰寫 signal handler。
  以目前 LLVM 的狀態，我們在這裡能做的很少；即使 LLVM 提供了必要的功能，這些 signal handler 也需要在程式碼中加上標註，告知編譯器非預設的浮點狀態。
  這些 target 選擇使用的語意在高度最佳化的語言中難以良好支援，我們也無法太多地掩蓋這類 target 的特性。
  我們只能希望這些 target 最終會決定提供可靠的浮點環境。
  同時，最佳的解決方法是使用 inline assembly 將浮點環境變更為 rustc 預期的狀態。
  嚴格來說，這必須在任何 Rust 函式被呼叫之前完成，但實際上如果這是 signal handler 做的第一件事，不太可能造成問題：
  這需要編譯器在函式開頭和 inline assembly 區塊之間放置浮點運算。

### Target 特定問題

已知某些 target 因為與平台能力或 ABI 深層相關的原因，無法正確實作此規範，且不太可能被完全修復。
這些是 Rust 在這些 target 上的實作 bug。
我們應考慮在「平台支援」頁面上記錄這些問題（且我們可能希望有一個 issue 追蹤其中每一項）：
- 在 32 位元 x86 上（無論是否有 SSE），浮點型別的回傳值透過 x87 暫存器傳遞，這會改變 NaN 的 payload。這表示在回傳前後查看浮點值的位元模式可能產生不同的結果，違反了 NaN payload 一旦產生就是穩定位元模式的保證。[追蹤 issue](https://github.com/rust-lang/rust/issues/115567)
- 在沒有 SSE2 的 32 位元 x86 上（i586 target），x87 暫存器被更廣泛地使用，導致更多不穩定位元模式的機會。此外，運算在內部以不同的精度計算，這可能導致即使在 NaN 之外的結果也與 IEEE 754-2008 不同。[追蹤 issue](https://github.com/rust-lang/rust/issues/114479)
- 在舊版 MIPS 上，「signaling」和「quiet」的解釋與上述規定相反。這些 target 上的有效規範是任何產生 NaN 的運算都可以非確定性地產生任意的（signaling 或 quiet）NaN。目前 LLVM 沒有為此 target 實作自己的 NaN 語意的方法，因此在 Rust 端我們能做的不多。[LLVM issue](https://github.com/llvm/llvm-project/issues/60796)
- 在 32 位元 ARM 上，NEON SIMD 運算[總是 flush-to-zero](https://rust-lang.zulipchat.com/#narrow/stream/213817-t-lang/topic/Pre-RFC.3A.20floating.20point.20guarantees/near/376893307)。*如果* LLVM 為該 target 自動向量化程式碼，這會導致偏離 IEEE 語意。目前不清楚是否確實如此；人們一直提出這是潛在不合規的原因，但作者未能找到任何實際不當行為的具體紀錄。然而，如果 NEON 運算未來被公開給 Rust 使用者，這將成為問題：我們預期 SIMD 運算會遵循與非 SIMD 對應運算相同的 NaN 規則，但 ARM NEON 會違反這些語意。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 執行期語意的替代選項

#### 替代方案：適用於所有 target 的規範，或至少適用於所有 tier 1 target

要實現這一點，我們至少必須使 i686 target 合規，即我們必須說 NaN 位元模式在浮點值從函式回傳時允許改變。
這顯然不是合理的語意，也不是我們想要強加給不受 x87 影響的 target 的東西。

我們的 tier 1 i686 target 使用 `-C target-cpu=pentium` 時也受到「沒有 SSE2」問題的影響；
如果我們希望它以目前的形式符合規範，我們基本上無法對 `f64` 運算的行為做出任何陳述。

使用最廣泛的 target（64 位元 x86 和 64 位元 ARM，以及日益流行的 RISC-V）完全合規。讓*所有* target 完全合規的希望渺茫，因此記錄它們的不合規被認為是合理的折衷方案，而替代方案是為了支援舊 target 而使主要的新近 target 上的體驗變差。
這不妨礙程式碼刻意做到可移植到具有 bug 的浮點行為的 target，但它確實確立了不存在程式碼能處理不符合 IEEE 的結果（由於捨入差異或 flush-to-zero）或不穩定 NaN 位元的一般期望。

同時，任何改善這些 target 合規性的努力當然非常歡迎，例如[這個近期的 PR](https://github.com/rust-lang/rust/pull/115919)，它至少能修復 Rust ABI 中回傳值的不穩定 NaN 位元問題。
然而，鑑於讓 target 完全合規似乎不可能，這不應阻擋本 RFC。

#### 替代方案：完全確定性的規範

為什麼我們不「就」說 Rust 中的 NaN 行為與底層硬體完全一致呢？

原因之一是這樣的保證會阻止基本的轉換，而這些轉換在 IEEE 浮點數下是正確的，例如使用算術運算的交換律或加法/乘法的中性元素：如果兩個輸入都是 NaN，`a * b` 不會（或至少不會在所有硬體上）產生與 `b * a` 相同的 NaN。

另一個原因是 LLVM 目前在架構上無法在其常數摺疊器中反映 target 相關的行為，且 LLVM 開發者未表現出提供匹配 target 行為保證的興趣（除了透過「strict」浮點 intrinsic，但那些根本不會被最佳化）。
對我們來說，提供 LLVM 不打算提供的保證在實務上非常困難。

另外請注意，在某些情況下甚至底層 target 的行為也是非確定性的，即在 wasm 上。

#### 替代方案：運算永遠不會產生 signaling NaN

回傳 signaling NaN 的運算違反了 IEEE 的基本保證，即浮點運算永遠不會產生 signaling NaN。然而，LLVM 認為將 `x * 1.0` 摺疊為 `x` 是合法的，因此如果 `x` 是 signaling NaN，那麼乘法可以將該 signaling NaN 作為輸出。
類似地，`(x: f32) as f64 as f32` 可能被摺疊為 `x`，因此即使轉型也可以產生 signaling NaN。
鑑於 signaling NaN 在 Rust 中基本上是無用的——因為我們不認為例外狀態旗標是可觀察的（因此最佳化可以改變例外是否被觸發），限制最佳化只為了達成關於 signaling NaN 的保證是沒有意義的。

#### 替代方案：永遠不對 signaling/quiet 位元做任何保證

此替代方案會簡化規範並使舊版 MIPS 硬體合規。
signaling/quiet 的區別基本上也不重要，因為浮點例外旗標未被公開。
然而，C 語言中有一個運算在特定條件下可以在 *quiet* NaN 輸入時產生非 NaN 的結果：[`pow`](https://en.cppreference.com/w/c/numeric/math/pow)。例如，「`pow(+1, exponent)` 對任何 `exponent` 回傳 `1`，即使 `exponent` 是 `NaN`」。
C 也說「本規範不定義 signaling NaN 的行為」，實務上 `pow(1, sNaN)` 會回傳 NaN。
換句話說，`pow` *確實*[區分](https://play.rust-lang.org/?version=stable&mode=debug&edition=2021&gist=5a0855c2cb6630256e4407624650c4c9)了 quiet 和 signaling NaN。
因此，如果我們說任何運算都可以任意產生 signaling NaN，那就不可能依賴 `pow` 的「`pow(+1, exponent)` 對任何 `exponent` 回傳 `1`」這個特性。
由於 quiet/signaling 的區別很重要，我們提供的保證確保程式幾乎總是只會遇到 quiet NaN（取得 signaling NaN 的唯一安全方式是使用 `from_bits`）。

#### 替代方案：不提供嚴格的語意保證

提供嚴格的 IEEE 754-2008 保證會阻礙許多轉換，例如將 `a*b + c` 轉為 FMA 運算（因為不同的捨入會導致結果改變）。
我們可以提供較弱的保證以允許此類轉換。
（這也會使更高精度的 x87 指令符合規範。）
然而，無法限制此類轉換對程式行為的影響：它們會導致透過 `to_bits` 甚至純浮點運算可觀察到的不同結果，這可能擴大為行為上的任意變化。
精度也沒有「單調性」：例如，用 FMA 替代先乘後加會讓此特定運算的結果精度更高，但原則上可能導致後續計算的結果精度更低（例如，`x*x - x*x` 在被轉換為 `x.mul_add(x, -x*x)` 後可以產生非零結果）。

鑑於所有這些注意事項，對於此類改變語意的轉換，使用明確的 opt-in 似乎更為可取，例如透過不提供嚴格 IEEE 語意的「fast」浮點運算 intrinsic（以及使用這些 intrinsic 進行運算的型別）。

### `const` 語意的替代選項

#### 替代方案：`const` 必須是確定性的，且必須匹配執行期行為

本 RFC 提議我們首次接受 `const fn` 可以在執行期表現出非確定性行為，並在編譯期產生 target/版本/旗標特定的結果。它也可以在編譯期和執行期被呼叫時產生不同的結果。
[另一份提議的 RFC](https://github.com/rust-lang/rfcs/pull/3352) 收集了一些關於為什麼我們應該在 `const fn` 中允許此類行為的一般論點。
要點是禁止此類行為的好處是推測性的（unsafe 程式碼*可以*利用 `const fn` 即使在執行期也是確定性的這一點，但沒有已知的實際範例會這樣做——而且這會不必要地將函式限制在編譯期可實現的範圍內）。
另一方面，要求確定性的壞處很大：鑑於浮點運算的非確定性規範，在我們要嘛有確定性的浮點規範、要嘛允許 `const fn` 在執行期被呼叫時表現出非確定性行為之前，我們無法允許浮點運算在 `const fn` 中使用。
（關於為什麼本 RFC 不提出完全確定性的浮點規範，請見上文。）

總結來說，以目前的技術水準，達成確定性的浮點行為太困難了；接受非確定性的壞處很低；因此不值得因為這個問題而阻擋浮點運算在 `const fn` 中的使用。

請注意，本 RFC *不*暗示程式碼有可靠的方式來偵測它是在編譯期還是執行期執行。

#### 替代方案：`const` 在將產生 NaN 時直接失敗

處理 `const` 中浮點運算的另一個替代方案是在執行期會發生非確定性選擇時直接失敗，即每次產生 NaN 時。
然而，這是一個破壞性變更：`const C: f32 = 0.0 / 0.0;` 自 Rust 1.0 起就能在 stable Rust 上使用。

即使在此替代方案下，我們仍然會允許 `const fn` 執行在執行期是非確定性的運算，即 unsafe 程式碼仍然不能依賴 `const fn` 作為「這在執行期是確定性的」的標記。因此它與前一個替代方案有相同的所有缺點，它只是避免了讓 NaN 的選擇在 `const` 中變得可觀察。

此選項的核心優勢是避免了 `const` 結果在編譯器更新或跨編譯器時因未指定的編譯期 NaN 而改變。
然而，讓 `const` 結果依賴於 NaN 位元應該是非常罕見的，且我們已經有其他（更常見的）`const` 結果依賴於未指定的實作細節的案例，這些細節可以且有時確實會在編譯器更新時改變，即 `repr(Rust)` 型別的佈局（可透過 `size_of` 和 `offset_of` 觀察）。
我們也可以考慮新增一個 lint，用於警告在 CTFE 中意外產生 NaN。

#### 替代方案：`const` 追蹤 NaN 值，在編譯期其位元重要時失敗

`const` 原則上可以像追蹤指標一樣象徵性地追蹤 NaN，並將 NaN payload 位元的選擇延遲到 codegen 階段。
如果在 const 求值期間觀察了 NaN 的位元（例如在 const 求值期間呼叫了 `to_bits`），求值就會中止。
這會讓 `const C = 0.0/0.0;` 繼續運作，但需要 `const fn is_nan` 成為 intrinsic。
然而，這需要在編譯期直譯器中進行大量工作，其複雜度可與支援象徵性指標所需的全部工作相當（且 RFC 作者懷疑這兩種象徵性狀態不太有機會共用基礎設施）。
只有在回報顯著時才應投入這些努力。
RFC 作者認為在 const 求值中可觀察到未指定的 NaN 位元模式的壞處極小，因此此替代方案的回報很低。
處理 NaN 非確定性潛在問題的一個較不侵入性的方法是在 `const` 求值中產生 NaN 時發出 lint 警告。

## 先前技術
[prior-art]: #prior-art

C23 澄清了其對 signaling NaN 的立場：

> Where specification of signaling NaNs is not provided, the behavior of signaling NaNs is implementation-defined (either treated as an IEC 60559 quiet NaN or treated as an IEC 60559 signaling NaN).

它沒有提到 NaN 內部位元模式的任何內容。
這意味著嚴格來說，任何形式的 NaN boxing 都必須在每次運算後重新正規化 NaN。
就作者所知，這在實務上並未被執行；程式碼反而依賴編譯器實作更嚴格的語意。
然而，GCC 和 MSVC 都沒有記錄它們實際上提供更嚴格的語意。

編譯器對該標準的解讀似乎是，如果一個運算以 signaling NaN 作為輸入，那麼它可能產生 signaling NaN 作為輸出。
（作者不清楚這如何是上述語句的有效解讀，但標準本身提到將 `x * 1.0` 轉換為 `x` 是一個有效的轉換，
當實作沒有對 signaling NaN 的嚴格支援時。）

LLVM [最近採用了](https://github.com/llvm/llvm-project/pull/66579)新的 NaN 規則，本 RFC 將其完全複製到 Rust 中。
這意味著即使算術運算可以產生 signaling NaN，也有保證 signaling NaN 永遠不會「憑空出現」。
LLVM 實際上並未記錄它們使用 IEEE 浮點語意，但事實上它們在幾乎所有 target 上都是如此（例外是使用 x87 指令的 target，如上所述）。

Java 要求精確的 IEEE 754-2008 合規性，並為在沒有 SSE 的 32 位元 x86 上實現這一點付出了大量努力（見[此處](https://open-std.org/jtc1/sc22/jsg/docs/m3/docs/jsgn325.pdf)和[此處](https://open-std.org/JTC1/SC22/JSG/docs/m3/docs/jsgn326.pdf)）。然而，他們似乎沒有處理指定 NaN payload 位元的問題，即使這些位元[可以被觀察到](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/lang/Float.html#floatToRawIntBits(float))。

wasm [保證](https://webassembly.github.io/spec/core/exec/numerics.html#nan-propagation)「如果所有輸入 NaN 都是 canonical 的，那麼任何輸出 NaN 都是 canonical 的」。此處[「canonical」](https://webassembly.github.io/spec/core/syntax/values.html#canonical-nan)定義為 payload 的「最高有效位元為 1 而其餘位元為 0」的 NaN，即它與我們上面所稱的「偏好」相符。
（我們不使用 wasm 的術語，因為「canonical」在 IEEE 規範中已有不同的含義。出於類似原因，我們認為 NaN payload *不*包含 quiet/signaling 位元，而 wasm 認為 quiet/signaling 位元是 payload 的一部分。）
符號位元未被指定，即存在兩個 canonical NaN（在 signaling/quiet 位元的標準解讀下，兩者都是 quiet 的）。

在 Rust 本身中，關於浮點語意的問題已經討論了很長時間。
[此 issue](https://github.com/rust-lang/unsafe-code-guidelines/issues/237) 收集了大量的討論，最終催生了本 RFC。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

- 我們是否應該擔心 LLVM [實際上並未記錄](https://github.com/llvm/llvm-project/issues/60942)它使用 IEEE 浮點語意？
  它確實在自己的最佳化 pass 中假設了 IEEE 語意。
- 是否還有其他有浮點問題的 target？
- 所有其餘 target 的「額外」NaN 集合究竟是什麼？
- 此規範在多大程度上適用於平台 intrinsic？
  一方面，預期平台 intrinsic 具有平台指令的行為似乎是合理的。
  另一方面，我們用可攜式的 LLVM `simd` intrinsic 實作了一些平台 intrinsic，而這些受到上述 NaN 非確定性的影響。
  因此至少某些平台 intrinsic 目前的事實語意是它們*不*匹配平台的行為。

## 未來可能性
[future-possibilities]: #future-possibilities

- 目前本 RFC 只討論純量 `f32`/`f64` 運算。那麼 `std::simd` 中它們的（不穩定的）SIMD 等價物呢？我們大概希望所有相同的規則都適用。這裡的主要問題似乎是 32 位元 ARM，其 NEON SIMD 運算不遵循通常的語意（它們總是 flush to zero）。我們可以將此記錄為該 target 的勘誤，或避免將 NEON 用於 `std::simd`。
- 未來，我們可以嘗試為 `0.0 / 0.0`（以及一般而言，在沒有 NaN 輸入的情況下創建 NaN 的運算）產生的符號位元取得確定性的規範。然而，x86 和 ARM 的行為在此處不同：x86 產生負的 NaN，ARM 產生正的 NaN。LLVM 總是將此常數摺疊為正的 NaN——因此在讓 LLVM 的浮點常數摺疊器更具 target 感知能力之前，做任何類似的事情都會被阻擋。
- 對於某些使用案例，以不同的浮點環境執行 Rust 程式碼可能很有價值。然而，關於如何實現這一點存在重大的未解決問題：如果不假設浮點環境處於預設狀態，浮點運算的編譯期摺疊就會變得困難甚至不可能。任何允許替代浮點運算的提案都必須說明如何避免對只想使用預設設定的程式碼的最佳化造成懲罰。[這是 LLVM 在這方面提供的內容](https://llvm.org/docs/LangRef.html#constrained-floating-point-intrinsics)。C 語言有 `#pragma STD FENV_ACCESS` 和 `#pragma STDC FENV_ROUND`；一旦 clang 支援這些指令，我們應確定是否對其語意滿意，並考慮在 Rust 中也公開它們。
- 為支援 fast-math 轉換，未來可以引入獨立的 fast-path intrinsic / 型別（另見[此 issue](https://github.com/rust-lang/rust/issues/21690)）。
- 可能有一種方式來規定浮點運算，使得如果它們回傳 signaling NaN，則符號是確定性的。
  然而，這樣做需要 (a) 提出合適的規範，然後 (b) 說服 LLVM 採用該規範。
- 我們可以有一個 lint，在編譯期浮點運算產生 NaN 時觸發，因為這通常不是預期的行為。
