> 本文為 [RFC 1240](https://rust-lang.github.io/rfcs/1240-repr-packed-unsafe-ref.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: NA
- Start Date: 2015-08-06
- RFC PR: [rust-lang/rfcs#1240](https://github.com/rust-lang/rfcs/pull/1240)
- Rust Issue: [rust-lang/rust#27060](https://github.com/rust-lang/rust/issues/27060)

## 摘要

對標記為 `repr(packed)` 的結構體取參考應變為 `unsafe`，因為這可能導致未定義行為。出於此原因，`repr(packed)` 結構體需要禁止儲存實作了 `Drop` 的型別。

## 動機

Issue [#27060](https://github.com/rust-lang/rust/issues/27060) 發現可以透過 `repr(packed)` 在安全程式碼中觸發未定義行為：藉由建立不滿足 `T` 所期望對齊需求的參考 `&T`。

具體而言，編譯器假設任何參考（或原始指標）都至少對齊到 `align_of::<T>()`，也就是說下列程式碼片段應該可以正常執行：

```rust
let some_reference: &T = /* arbitrary code */;

let actual_address = some_reference as *const _ as usize;
let align = std::mem::align_of::<T>();

assert_eq!(actual_address % align, 0);
```

然而，`repr(packed)` 允許違反這個假設——透過移除通常為維持 `struct` 對齊而插入的填充位元組，可以建立儲存在「任意」位元組位址的任意型別值。例如，假設有一個結構體 `Foo` 定義為 `#[repr(packed, C)] struct Foo { x: u8, y: u32 }`，且有一個 `Foo` 的實例分配在 0x1000，則 `u32` 會被放置在 `0x1001`，而這個位址並不是 4 位元組對齊的（`u32` 的對齊要求）。

Issue #27060 有一個程式碼片段，在至少兩個 x86-64 CPU（作者的 CPU 以及 playpen 運行的 CPU）上會在執行期崩潰，幾乎可以確定在其他大多數平台上也會如此。

```rust
#![feature(simd, test)]

extern crate test;

// simd types require high alignment or the CPU faults
#[simd]
#[derive(Debug, Copy, Clone)]
struct f32x4(f32, f32, f32, f32);

#[repr(packed)]
#[derive(Copy, Clone)]
struct Unalign<T>(T);

struct Breakit {
    x: u8,
    y: Unalign<f32x4>
}

fn main() {
    let val = Breakit { x: 0, y: Unalign(f32x4(0.0, 0.0, 0.0, 0.0)) };

    test::black_box(&val);

    println!("before");

    let ok = val.y;
    test::black_box(ok.0);

    println!("middle");

    let bad = val.y.0;
    test::black_box(bad);

    println!("after");
}
```

在 playpen 上，它輸出：

```
before
middle
playpen: application terminated abnormally with signal 4 (Illegal instruction)
```

也就是說，`bad` 變數導致了 CPU 錯誤。該 `let` 陳述式在（偽 Rust 中）的行為類似 `let bad = load_with_alignment(&val.y.0, align_of::<f32x4>());`，但對齊需求並未被滿足。（`ok` 那行被編譯為 `movupd` 指令，而 `bad` 被編譯為 `movapd`：`u` 代表未對齊，`a` 代表已對齊。）

（注意：範例中使用 SIMD 型別只是為了能在 x86 上展示這個問題。該平台對指標對齊通常相對寬鬆，因此 SIMD 及其專用 `mov` 指令是在執行期展示被違反的假設的最簡單方式。其他平台可能會在其他型別上出錯。）

能夠假設存取是對齊的對於效能很有幫助，而且幾乎所有參考都會被正確對齊（`repr(packed)` 型別及其內部參考相當少見）。

未對齊存取的問題可以透過確保存取實際上是對齊的來避免（例如，透過執行期檢查，或是其他編譯器無法直接理解的外部約束）。例如，考慮以下程式碼：

```rust
#[repr(packed, C)]
struct Bar {
    x: u8,
    y: u16,
    z: u8,
    w: u32,
}
```

對這些欄位取參考有時會導致未定義行為，但並非總是如此。對 `x` 或 `z` 取參考永遠是正確的，因為 `u8` 的對齊要求是 1。如果結構體值本身是 4 位元組對齊的（這並不保證），`w` 也會是 4 位元組對齊的，因為 `u8, u16, u8` 共佔用 4 個位元組，因此在這種情況下（且僅限於這種情況）對 `w` 取參考是正確的。同樣地，只有當結構體位於奇數位址時，對 `y` 取參考才是正確的，這樣 `u16` 就會從偶數位址開始（即 2 位元組對齊）。

## 詳細設計

對 `repr(packed)` 結構體的欄位取參考是 `unsafe` 的。這仍然是可行的，但程式設計師必須確保對齊需求得到滿足。以傳參考或傳值的方式參考 `repr(packed)` 結構體內儲存的結構體（包括對固定長度陣列元素的索引）的子欄位，算作對 `packed` 欄位取參考，因此也是 unsafe 的。

以傳值方式操作 `packed` 結構體的欄位仍然是合法的，例如，無論 `bar` 的對齊為何，以下程式碼是正確的（且不是 `unsafe` 的）：

```rust
let bar: Bar = ...;

let x = bar.y;
bar.w = 10;
```

在 `repr(packed)` 型別中儲存實作了 `Drop` 的型別 `T`（包含泛型型別）是非法的，因為 `T` 的解構函式會接收一個 `T` 的參考。crater 執行結果（見附錄）發現沒有任何 crate 需要使用 `repr(packed)` 來儲存 `Drop` 型別（或泛型型別）。泛型型別規則的保守近似作法是完全禁止泛型 `repr(packed)` 結構體，但這條規則可以放寬（見替代方案）。

具體來說，本 RFC 提議在以下程式碼中引入 `// error` 標記的部分。

```rust
struct Baz {
    x: u8,
}

#[repr(packed)]
struct Qux<T> { // error: generic repr(packed) struct
    y: Baz,
    z: u8,
    w: String, // error: storing a Drop type in a repr(packed) struct
    t: [u8; 4],
}

let mut qux = Qux { ... };

// all ok:
let y_val = qux.y;
let z_val = qux.z;
let t_val = qux.t;
qux.y = Baz { ... };
qux.z = 10;
qux.t = [0, 1, 2, 3];

// new errors:

let y_ref = &qux.y; // error: taking a reference to a field of a repr(packed) struct is unsafe
let z_ref = &mut qux.z; // ditto
let y_ptr: *const _ = &qux.y; // ditto
let z_ptr: *mut _ = &mut qux.z; // ditto

let x_val = qux.y.x; // error: directly using a subfield of a field of a repr(packed) struct is unsafe
let x_ref = &qux.y.x; // ditto
qux.y.x = 10; // ditto

let t_val = qux.t[0]; // error: directly indexing an array in a field of a repr(packed) struct is unsafe
let t_ref = &qux.t[0]; // ditto
qux.t[0] = 10; // ditto
```

（注意：子欄位和索引的情況可以透過先將 packed 欄位的值複製到堆疊上，再存取所需的值來解決。）

### 分階段實施

這個變更將首先以警告的形式落地，提示程式碼將會被破壞，警告將在一個發布週期後切換為預期的錯誤。

## 缺點

這將導致某些功能以可能令人意外的方式停止運作（注意：這裡的缺點主要是「可能令人意外」，因為對於通用的 `packed` 型別來說，該功能本來就是有問題的）。例如，`#[derive]` 通常會對結構體的欄位取參考，因此 `#[derive(Clone)]` 將產生錯誤。然而，對於通用情況來說，這種 derive 用法是不正確的（無法保證欄位是對齊的），而且可以很容易地替換為：

```rust
#[derive(Copy)]
#[repr(packed)]
struct Foo { ... }

impl Clone for Foo { fn clone(&self) -> Foo { *self } }
```

同樣地，`println!("{}", foo.bar)` 將會是一個錯誤，儘管沒有明顯的參考（`println!` 在內部取了一個），不過這可以透過例如指派給臨時變數來解決。

## 替代方案

- 短期解決方案是對 `repr(packed)` 設置 feature gate，同時解決其中的問題。
- 取內部參考可以直接變為非法，而在正確情況下的模擬則由手動的原始指標操作來處理。
- 規則可以在幾種情況下變得不那麼保守，然而 crater 執行結果並未顯示有此需求：
  - 泛型 `repr(packed)` 結構體可以以避免 `Drop` 問題的方式使用泛型，例如，如果泛型以 `Copy` 為界，或者型別的使用方式是 `Copy` 的，例如放在 `*const T` 後面。
  - 以傳值方式使用 `repr(packed)` 結構體欄位的子欄位可能是允許的。

## 未解決問題

無。

## 附錄

### Crater 分析

Crater 於 2015/07/23 以一個對 `repr(packed)` 設置 feature gate 的補丁執行。

高層摘要：

- 有幾個不必要的 `repr(packed)` 用法（補丁已提交並合併以移除所有這些用法）
- 大多數必要的用法是為了與 C 中的結構體宣告相符
- 許多「必要」的用法可以用位元組陣列／更小型別的陣列來替代
- 8 個 crate 目前在 stable 上（依賴項情況不確定），4 個已在 nightly 上
  - 8 個中有 1 個，http2parse，本質上只被一個 nightly only 的 crate（tendril）使用
  - 4 個 stable 和 1 個 nightly 的 crate 根本不需要 `repr(packed)`

|            | stable | needed | FFI only |
|------------|--------|--------|----------|
| image      | ✓      |        |          |
| nix        | ✓      | ✓      | ✓        |
| tendril    |        | ✓      |          |
| assimp-sys | ✓      | ✓      | ✓        |
| stemmer    | ✓      |        |          |
| x86        | ✓      | ✓      | ✓        |
| http2parse | ✓      | ✓      |          |
| nl80211rs  | ✓      | ✓      | ✓        |
| openal     | ✓      |        |          |
| elfloader  |        | ✓      | ✓        |
| x11        | ✓      |        |          |
| kiss3d     | ✓      |        |          |

更詳細的分析內嵌於受影響的 crate 中。（不要錯過非根目錄部分的 `kiss3d`。）

#### 回歸報告 c85ba3e9cb4620c6ec8273a34cce6707e91778cb vs. 7a265c6d1280932ba1b881f31f04b03b20c258e5

* From: c85ba3e9cb4620c6ec8273a34cce6707e91778cb
* To: 7a265c6d1280932ba1b881f31f04b03b20c258e5

##### 覆蓋率

* 測試了 2617 個 crate：1404 個正常 / 1151 個失敗 / 40 個回歸 / 0 個修復 / 22 個未知。

##### 回歸

* 有 11 個根回歸
* 有 40 個回歸

##### 根回歸，依排名排序：

* [image-0.3.11](https://crates.io/crates/image)
  ([before](https://tools.taskcluster.net/task-inspector/#V6QBA9LfTT6mhFJ0Yo7nJg))
  ([after](https://tools.taskcluster.net/task-inspector/#QU9d4XEPSWOg7CIGFpATDg))
  - [用法](https://github.com/PistonDevelopers/image/blob/8e64e0d78e465ddfa13cd6627dede5fd258386f6/src/tga/decoder.rs#L75)
    似乎完全不必要（結構體本身沒有進行原始位元組運算）

  在 stable 上。
* [nix-0.3.9](https://crates.io/crates/nix)
  ([before](https://tools.taskcluster.net/task-inspector/#X3HMXrq4S_GMNbeeAY8i6w))
  ([after](https://tools.taskcluster.net/task-inspector/#kz0vDaAhRRuKww2l-FvYpQ))
  - [用法](https://github.com/carllerche/nix-rust/blob/5801318c0c4c6eeb3431144a89496830f55d6628/src/sys/epoll.rs#L98)
    必要，為了與
    [C 結構體](https://github.com/torvalds/linux/blob/de182468d1bb726198abaab315820542425270b7/include/uapi/linux/eventpoll.h#L53-L62)
    相符

  在 stable 上。
* [tendril-0.1.2](https://crates.io/crates/tendril)
  ([before](https://tools.taskcluster.net/task-inspector/#zQH7ShADR5O9eQe1mg3e6A))
  ([after](https://tools.taskcluster.net/task-inspector/#zI-PoIZHTm-7Urq3CLsXeg))
  - [用法 1](https://github.com/servo/tendril/blob/faf97ded26213e561f8ad2768113cc05b6424748/src/buf32.rs#L19)
    不一定必要？
  - [用法 2](https://github.com/servo/tendril/blob/faf97ded26213e561f8ad2768113cc05b6424748/src/tendril.rs#L43)
    在 64 位元平台上是必要的，以使 size_of::&lt;Header>() == 12 而非 16。
  - [用法 3](https://github.com/servo/tendril/blob/faf97ded26213e561f8ad2768113cc05b6424748/src/tendril.rs#L91)，
  如上，對佈局做了一些精確的技巧以進行最佳化。

  需要 nightly。
* [assimp-sys-0.0.3](https://crates.io/crates/assimp-sys) ([before](https://tools.taskcluster.net/task-inspector/#rTrUh0VQR2uWXMQw14kRIA)) ([after](https://tools.taskcluster.net/task-inspector/#AR36o35FRV-mVInHKWFDrg))
  - [許多用法](https://github.com/Eljay/assimp-sys/search?utf8=%E2%9C%93&q=packed)，
    必要，為了與
    [C 結構體](https://github.com/assimp/assimp/blob/f3d418a199cfb7864c826665016e11c65ddd7aa9/include/assimp/types.h#L227)
    相符（其中一個例子）。作者的話：

    > [11:36:15] &lt;eljay> huon: well my assimp binding is basically abandoned for now if you are just worried about breaking things, and seems unlikely anyone is using it :P

  在 stable 上。
* [stemmer-0.1.1](https://crates.io/crates/stemmer) ([before](https://tools.taskcluster.net/task-inspector/#0Affr5PrTnGoBukeRwuiKw)) ([after](https://tools.taskcluster.net/task-inspector/#8xGRmPxOQS2NHbvgXMvmWQ))
  - [用法](https://github.com/lady-segfault/stemmer-rs/blob/4090dcf7a258df5031c10754c8de118e0ca93512/src/stemmer.rs#L7)，完全不必要

  在 stable 上。
* [x86-0.2.0](https://crates.io/crates/x86) ([before](https://tools.taskcluster.net/task-inspector/#__VYVs6QSYm4JF68fSXibw)) ([after](https://tools.taskcluster.net/task-inspector/#xj8paeiaR0OGkK1v2raHYg))
  - [幾個類似用法](https://github.com/gz/rust-x86/search?utf8=%E2%9C%93&q=packed)，
    特定佈局對於與 CPU 功能的原始互動是必要的

  需要 nightly。
* [http2parse-0.0.3](https://crates.io/crates/http2parse) ([before](https://tools.taskcluster.net/task-inspector/#CUr_5dfgQMywZmG_ER7ZGQ)) ([after](https://tools.taskcluster.net/task-inspector/#rQO3m_8iQQapN2l-PvGrRw))
  - [用法](https://github.com/reem/rust-http2parse/blob/b363139ac2f81fa25db504a9256face9f8c799b6/src/payload.rs#L206)，
    用於透過將 `&[u8]` 轉型為 `&[Setting]` 實現超快速的標頭「解析」。

  在 stable 上，然而：

    ```irc
    [11:30:38] <huon> reem: why is https://github.com/reem/rust-http2parse/blob/b363139ac2f81fa25db504a9256face9f8c799b6/src/payload.rs#L208 packed?
    [11:31:59] <reem> huon: I transmute from & [u8] to & [Setting]
    [11:32:35] <reem> So repr packed gets me the layout I need
    [11:32:47] <reem> With no padding between the u8 and u16
    [11:33:11] <reem> and between Settings
    [11:33:17] <huon> ok
    [11:33:22] <huon> (stop doing bad things :P )
    [11:34:00] <huon> (there's some problems with repr(packed) https://github.com/rust-lang/rust/issues/27060 and we may be feature gating it)
    [11:35:02] <reem> Ah yes, looks like I forgot to finish the Setting interface
    [11:36:16] <reem> The identifier and value methods take care of converting to types values
    [11:36:27] <reem> The goal is just to avoid copying the whole buffer and requiring an allocation
    [11:36:39] <reem> Right now the whole parser takes like 9 ns to parse a frame
    [11:39:11] <huon> would you be sunk if repr(packed) was feature gated?
    [11:40:17] <huon> or, is maybe something like `struct SettingsRaw { identifier:  [u8; 2], value:  [u8; 4] }` OK (possibly with conversion functions etc.)?
    [11:40:46] <reem> Yea, I could get around it if I needed to
    [11:40:58] <reem> Anyway the primary consumer is transfer and I'm running on nightly there
    [11:41:05] <reem> So it doesn't matter too much
    ```

* [nl80211rs-0.1.0](https://crates.io/crates/nl80211rs) ([before](https://tools.taskcluster.net/task-inspector/#rhEG57vQQHWiVCcS3kIWrA)) ([after](https://tools.taskcluster.net/task-inspector/#s97ED8oXQ4WN-Pbm3ZsFJQ))
  - [三個類似用法](https://github.com/carrotsrc/nl80211rs/search?utf8=%E2%9C%93&q=packed)，
    為了與
    [C 結構體](http://lxr.free-electrons.com/source/include/uapi/linux/nl80211.h#L2288)
    相符。

  在 stable 上。
* [openal-0.2.1](https://crates.io/crates/openal) ([before](https://tools.taskcluster.net/task-inspector/#XUvl-638T82xgGwkrxpz5g)) ([after](https://tools.taskcluster.net/task-inspector/#Oc9wEFpbQM2Tja9sv0qt4g))
  - [幾個類似用法](https://github.com/meh/rust-openal/blob/9e35fd284f25da7fe90a8307de85a6ec6d392ea1/src/util.rs#L6)，
    可能不必要，只是需要結構體表現得像 `[f32; 3]`：其指標
    [被傳遞](https://github.com/meh/rust-openal/blob/9e35fd284f25da7fe90a8307de85a6ec6d392ea1/src/listener/listener.rs#L204-L205)
    給[期望 `*mut f32` 指標的函式](https://github.com/meh/rust-openal-sys/blob/master/src/al.rs#L146)。

  在 stable 上。
* [elfloader-0.0.1](https://crates.io/crates/elfloader) ([before](https://tools.taskcluster.net/task-inspector/#ssE4lk0xR3q1qYZBXK24aA)) ([after](https://tools.taskcluster.net/task-inspector/#SAH7AAVIToKkhf7QRK4C1g))
  - [兩個類似用法](https://github.com/gz/rust-elfloader/blob/d61db7c83d66ce65da92aed5e33a4baf35f4c1e7/src/elf.rs#L362)，
    必要，為了精確匹配檔案標頭/格式。

  需要 nightly。
* [x11cap-0.1.0](https://crates.io/crates/x11cap) ([before](https://tools.taskcluster.net/task-inspector/#7wn8cjqXSOaZfpekKRY-yw)) ([after](https://tools.taskcluster.net/task-inspector/#bA6LwPreTMa8R_zYNt8Z3w))
  - [用法](https://github.com/bryal/X11Cap/blob/d11b7170e6fa7c1ab370c69887b9ce71a542335d/src/lib.rs#L41) 不必要。

  需要 nightly。

##### 非根回歸，依排名排序：

* [glium-0.8.0](https://crates.io/crates/glium) ([before](https://tools.taskcluster.net/task-inspector/#m5yEIEu-QEeM_2t4_11Opg)) ([after](https://tools.taskcluster.net/task-inspector/#Wztxoh9SQ-GqA4F3inaR9Q))
* [mio-0.4.1](https://crates.io/crates/mio) ([before](https://tools.taskcluster.net/task-inspector/#RtT-HmwbTYuG0djpAkVLvA)) ([after](https://tools.taskcluster.net/task-inspector/#Lx1d3ukPSGyRIwIDt_w0gw))
* [piston_window-0.11.0](https://crates.io/crates/piston_window) ([before](https://tools.taskcluster.net/task-inspector/#QE421inlRgShgoXKcUkEEA)) ([after](https://tools.taskcluster.net/task-inspector/#wIKQPW_7TjmrztHQ4Kk3hw))
* [piston2d-gfx_graphics-0.4.0](https://crates.io/crates/piston2d-gfx_graphics) ([before](https://tools.taskcluster.net/task-inspector/#hIUDm8m6QrCdOpSF30aPjQ)) ([after](https://tools.taskcluster.net/task-inspector/#HOw14MCoQxGj7GjYIy-Lng))
* [piston-gfx_texture-0.2.0](https://crates.io/crates/piston-gfx_texture) ([before](https://tools.taskcluster.net/task-inspector/#om-wlRW-Tm65MTlrpa8u7Q)) ([after](https://tools.taskcluster.net/task-inspector/#m9e9Vx58RA6KhCljujzzMQ))
* [piston2d-glium_graphics-0.3.0](https://crates.io/crates/piston2d-glium_graphics) ([before](https://tools.taskcluster.net/task-inspector/#vHeYcL2gRT2aIz9JeksAfw)) ([after](https://tools.taskcluster.net/task-inspector/#yEKBSm1BQ_C0O-4GKhQgUQ))
* [html5ever-0.2.0](https://crates.io/crates/html5ever) ([before](https://tools.taskcluster.net/task-inspector/#C0yCazihTWa4x2GxCUxasQ)) ([after](https://tools.taskcluster.net/task-inspector/#Vbl4HjqcQlq4-sJ2m1yBnQ))
* [caribon-0.6.2](https://crates.io/crates/caribon) ([before](https://tools.taskcluster.net/task-inspector/#AJZzG5gLSY-WVMKc-MoV5w)) ([after](https://tools.taskcluster.net/task-inspector/#ornLa3ZaSC-Zbz7ICg33Tg))
* [gj-0.0.2](https://crates.io/crates/gj) ([before](https://tools.taskcluster.net/task-inspector/#xhaiB76FQAKCEsmBkQtp1A)) ([after](https://tools.taskcluster.net/task-inspector/#rBJke3wpQqaq7wmEiQtLJA))
* [glium_text-0.5.0](https://crates.io/crates/glium_text) ([before](https://tools.taskcluster.net/task-inspector/#IMdXVtTYSIaDrCRQ6SbLTA)) ([after](https://tools.taskcluster.net/task-inspector/#t322h_mzQGarVmsf5MHqKA))
* [glyph_packer-0.0.0](https://crates.io/crates/glyph_packer) ([before](https://tools.taskcluster.net/task-inspector/#JmIVzau8RyOhnlTvdsRIHQ)) ([after](https://tools.taskcluster.net/task-inspector/#7k9GF09SQPya4ZrLuR6cJw))
* [html5ever_dom_sink-0.2.0](https://crates.io/crates/html5ever_dom_sink) ([before](https://tools.taskcluster.net/task-inspector/#7GJmaAYKS9WNqnbCx5XMrw)) ([after](https://tools.taskcluster.net/task-inspector/#pHotnKLkTAqK4-LP-n2MUQ))
* [identicon-0.1.0](https://crates.io/crates/identicon) ([before](https://tools.taskcluster.net/task-inspector/#15nnASVgStmrwqdCS1q8Rg)) ([after](https://tools.taskcluster.net/task-inspector/#WgJb_jEMQIebNgb_D2uq7Q))
* [assimp-0.0.4](https://crates.io/crates/assimp) ([before](https://tools.taskcluster.net/task-inspector/#-i-FYpJ2Rz-bcmxGVmxoOQ)) ([after](https://tools.taskcluster.net/task-inspector/#HXR8V8NeRMyOxF0Nnhdl0w))
* [jamkit-0.2.4](https://crates.io/crates/jamkit) ([before](https://tools.taskcluster.net/task-inspector/#mcpl8Z62Td-DFfoi9AqRnw)) ([after](https://tools.taskcluster.net/task-inspector/#XGOIXxqpRbCMy5bZ42GV5w))
* [coap-0.1.0](https://crates.io/crates/coap) ([before](https://tools.taskcluster.net/task-inspector/#SI137HlpRsSuQrlhxlRHpQ)) ([after](https://tools.taskcluster.net/task-inspector/#dT3pt46pQtmy3CvIaC_71Q))
* [kiss3d-0.1.2](https://crates.io/crates/kiss3d) ([before](https://tools.taskcluster.net/task-inspector/#2Bbro6uZQQCudv2ClalFTw)) ([after](https://tools.taskcluster.net/task-inspector/#9vRbugDKTDm94fjw6BcS6A))
  - [用法](https://github.com/sebcrozet/kiss3d/blob/1c1d39d5f8a428609b2f7809c7237e8853ac24e9/src/text/glyph.rs#L7) 似乎不必要：語意上無用，只是一個空間「最佳化」，實際上沒有任何差異，因為 Vec 欄位永遠會被適當對齊。

  在 stable 上。
* [compass-sprite-0.0.3](https://crates.io/crates/compass-sprite) ([before](https://tools.taskcluster.net/task-inspector/#dTcfDsk1QYKWtK7EH5gnwg)) ([after](https://tools.taskcluster.net/task-inspector/#rElhdv9GS8-Zi14LSL-6Ng))
* [dcpu16-gui-0.0.3](https://crates.io/crates/dcpu16-gui) ([before](https://tools.taskcluster.net/task-inspector/#mtbOQfFUTDiZcMUc65LD3w)) ([after](https://tools.taskcluster.net/task-inspector/#co31ZVgNQ1mYyDCnSwBxJg))
* [piston3d-gfx_voxel-0.1.1](https://crates.io/crates/piston3d-gfx_voxel) ([before](https://tools.taskcluster.net/task-inspector/#2nZmq4zORIOdJ-ErCOCmww)) ([after](https://tools.taskcluster.net/task-inspector/#epzWs2zuSiWxfoWyMCv0Kw))
* [dev-0.0.7](https://crates.io/crates/dev) ([before](https://tools.taskcluster.net/task-inspector/#5hSafPV2RlKlubg7WHniPw)) ([after](https://tools.taskcluster.net/task-inspector/#ITQ6zXYpSAC3_AtmMe4xRw))
* [rustty-0.1.3](https://crates.io/crates/rustty) ([before](https://tools.taskcluster.net/task-inspector/#jlstxp6mSPqzQ1n3FgHSRA)) ([after](https://tools.taskcluster.net/task-inspector/#HgrQz6UVQ5yCkVX25Py-2w))
* [skeletal_animation-0.1.1](https://crates.io/crates/skeletal_animation) ([before](https://tools.taskcluster.net/task-inspector/#nyMUzqs6RZKIZJ1v1xcglA)) ([after](https://tools.taskcluster.net/task-inspector/#10lM9Vh5SBa7YD3swbm6pw))
* [slabmalloc-0.0.1](https://crates.io/crates/slabmalloc) ([before](https://tools.taskcluster.net/task-inspector/#li_vsJY8S9-OKEP_KIzEyQ)) ([after](https://tools.taskcluster.net/task-inspector/#1lcKVbKVQNqkKSfwEKIvkg))
* [spidev-0.1.0](https://crates.io/crates/spidev) ([before](https://tools.taskcluster.net/task-inspector/#5YidcvWyQ0KSmX_9yHjL5A)) ([after](https://tools.taskcluster.net/task-inspector/#mmDafSdlSIS-xfDvyeIckQ))
* [sysfs_gpio-0.3.2](https://crates.io/crates/sysfs_gpio) ([before](https://tools.taskcluster.net/task-inspector/#KEO87BJHSB-9wNHvTGgEiQ)) ([after](https://tools.taskcluster.net/task-inspector/#44Qnzq6CSBSrMti4utYEZQ))
* [texture_packer-0.0.1](https://crates.io/crates/texture_packer) ([before](https://tools.taskcluster.net/task-inspector/#-yNhXPaFSBK59eEPRBChVw)) ([after](https://tools.taskcluster.net/task-inspector/#dY5YnW-uTRuCAxxh93_P1w))
* [falcon-0.0.1](https://crates.io/crates/falcon) ([before](https://tools.taskcluster.net/task-inspector/#hsFGvgrWTL6yY5JVjm20Sw)) ([after](https://tools.taskcluster.net/task-inspector/#YMYfL2KkTH2fct8CD9nqUg))
* [filetype-0.2.0](https://crates.io/crates/filetype) ([before](https://tools.taskcluster.net/task-inspector/#bCC3ps_gT6m05BNm5lEnFw)) ([after](https://tools.taskcluster.net/task-inspector/#trGw9uPMTgiuxp-w821ZgA))
