> 本文為 [RFC 3537](https://rust-lang.github.io/rfcs/3537-msrv-resolver.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `msrv-resolver`
- Start Date: 2023-11-14
- Pre-RFC: [internals](https://internals.rust-lang.org/t/pre-rfc-msrv-aware-resolver/19871)
- RFC PR: [rust-lang/rfcs#3537](https://github.com/rust-lang/rfcs/pull/3537)
- Rust Issue: [rust-lang/cargo#9930](https://github.com/rust-lang/cargo/issues/9930)

## 摘要
[summary]: #summary

為需要使用較舊版本 Rust 的開發者提供順暢的開發體驗：
- 當 Cargo 解析相依套件時，優先選擇與 MSRV（最低支援 Rust 版本）相容的相依套件
- 確保 `cargo add` 自動選擇版本需求時能夠相容
- 讓設定和維護已驗證的 MSRV 的流程更加順暢，使上述功能更容易選到可用的版本

注意：`cargo install` 暫時被刻意排除在外，以便將關於安全性影響的討論分開處理。

**注意：** 本 RFC 的批准並不代表所有事項均已確定，與所有 RFC 一樣。
本 RFC 將在我們穩定每個部分時逐步推出。
特別是，我們預計最後才進行 `cargo new` 的變更，因為它依賴其他變更才能正常運作。
在評估穩定化時，我們會考量生態系中的變化以及對不穩定功能測試的回饋。
根據該評估，我們可能會對本 RFC 所述內容進行變更。
無論是否進行變更，穩定化都需要 cargo 團隊的批准才能合併
（所有成員中除 2 位以外的明確確認，且沒有任何成員有疑慮）
，之後還需要 10 天的最終意見期（FCP），供剩餘的 2 位團隊成員和更廣泛的社群參與。
Cargo 的 FCP 現在在《本週 Rust》中追蹤，以確保社群了解並可以參與。
即便如此，像 `cargo new` 這樣的變更也可以在不需要 RFC 的情況下撤銷，
可能只需要遵循 FCP 流程即可。

## 動機
[motivation]: #motivation

### 現狀

<details><summary>確保你的 <code>Cargo.lock</code> 中的相依套件與你的最低支援 Rust 版本（MSRV）相容是一項繁瑣的任務，需要反覆執行 <code>cargo update &lt;dep&gt; --precise &lt;ver&gt;</code> 直到成功為止</summary>

讓我們來走過一個簡單的情境，其中使用者使用最新版 Rust 進行開發，但生產環境使用較舊的版本：
```console
$ cargo new msrv-resolver
     Created binary (application) `msrv-resolver` package
$ cd msrv-resolver
$ # ... add `package.rust-version = "1.64.0"` to `Cargo.toml`
$ cargo add clap
    Updating crates.io index
      Adding clap v4.4.8 to dependencies.
             Features:
...
    Updating crates.io index
$ git commit -a -m "WIP" && git push
...
```

30 分鐘後，CI 失敗了。
第一步是在本地端重現此問題
```console
$ rustup install 1.64.0
...
$ cargo +1.64.0 check
    Updating crates.io index
       Fetch [===============>         ]  67.08%, (28094/50225) resolving deltas
```

等待幾分鐘後，抱怨著卡在 sparse registry 支援加入之前的版本……
```console
$ cargo +1.64.0 check
    Updating crates.io index
  Downloaded clap v4.4.8
  Downloaded clap_builder v4.4.8
  Downloaded clap_lex v0.6.0
  Downloaded anstyle-parse v0.2.2
  Downloaded anstyle v1.0.4
  Downloaded anstream v0.6.4
  Downloaded 6 crates (289.3 KB) in 0.35s
error: package `clap_builder v4.4.8` cannot be built because it requires rustc 1.70.0 or newer, while the currently ac
tive rustc version is 1.64.0
```

幸好，crates.io 現在顯示[支援的 Rust 版本](https://crates.io/crates/clap_builder/versions)，所以我選擇了 v4.3.24。
```console
$ cargo update -p clap_builder --precise 4.3.24
    Updating crates.io index
error: failed to select a version for the requirement `clap_builder = "=4.4.8"`
candidate versions found which didn't match: 4.3.24
location searched: crates.io index
required by package `clap v4.4.8`
    ... which satisfies dependency `clap = "^4.4.8"` (locked to 4.4.8) of package `msrv-resolver v0.1.0 (/home/epage/src/personal/dump/msrv-resolver)`
perhaps a crate was updated and forgotten to be re-vendored?
```

在論壇上瀏覽了一番後，我編輯 `Cargo.toml` 以回滾到 `clap = "4.3.24"` 並再試一次
```console
$ cargo update -p clap --precise 4.3.24
    Updating crates.io index
 Downgrading anstream v0.6.4 -> v0.3.2
 Downgrading anstyle-wincon v3.0.1 -> v1.0.2
      Adding bitflags v2.4.1
 Downgrading clap v4.4.8 -> v4.3.24
 Downgrading clap_builder v4.4.8 -> v4.3.24
 Downgrading clap_lex v0.6.0 -> v0.5.1
      Adding errno v0.3.6
      Adding hermit-abi v0.3.3
      Adding is-terminal v0.4.9
      Adding libc v0.2.150
      Adding linux-raw-sys v0.4.11
      Adding rustix v0.38.23
$ cargo +1.64.0 check
  Downloaded clap_builder v4.3.24
  Downloaded errno v0.3.6
  Downloaded clap_lex v0.5.1
  Downloaded bitflags v2.4.1
  Downloaded clap v4.3.24
  Downloaded rustix v0.38.23
  Downloaded libc v0.2.150
  Downloaded linux-raw-sys v0.4.11
  Downloaded 8 crates (2.8 MB) in 1.15s (largest was `linux-raw-sys` at 1.4 MB)
error: package `anstyle-parse v0.2.2` cannot be built because it requires rustc 1.70.0 or newer, while the currently a
ctive rustc version is 1.64.0
```

再次查閱 [crates.io](https://crates.io/crates/anstyle-parse/versions)
```console
$ cargo update -p anstyle-parse --precise 0.2.1
    Updating crates.io index
 Downgrading anstyle-parse v0.2.2 -> v0.2.1
$ cargo +1.64.0 check
error: package `clap_lex v0.5.1` cannot be built because it requires rustc 1.70.0 or newer, while the currently active
 rustc version is 1.64.0
```

再次查閱 [crates.io](https://crates.io/crates/clap_lex/versions)
```console
$ cargo update -p clap_lex --precise 0.5.0
    Updating crates.io index
 Downgrading clap_lex v0.5.1 -> v0.5.0
$ cargo +1.64.0 check
error: package `anstyle v1.0.4` cannot be built because it requires rustc 1.70.0 or newer, while the currently active
rustc version is 1.64.0
```

再次查閱 [crates.io](https://crates.io/crates/anstyle/versions)
```console
cargo update -p anstyle --precise 1.0.2
    Updating crates.io index
 Downgrading anstyle v1.0.4 -> v1.0.2
$ cargo +1.64.0 check
  Downloaded anstyle v1.0.2
  Downloaded 1 crate (14.0 KB) in 0.60s
   Compiling rustix v0.38.23
    Checking bitflags v2.4.1
    Checking linux-raw-sys v0.4.11
    Checking utf8parse v0.2.1
    Checking anstyle v1.0.2
    Checking colorchoice v1.0.0
    Checking anstyle-query v1.0.0
    Checking clap_lex v0.5.0
    Checking strsim v0.10.0
    Checking anstyle-parse v0.2.1
    Checking is-terminal v0.4.9
    Checking anstream v0.3.2
    Checking clap_builder v4.3.24
    Checking clap v4.3.24
    Checking msrv-resolver v0.1.0 (/home/epage/src/personal/dump/msrv-resolver)
    Finished dev [unoptimized + debuginfo] target(s) in 2.96s
```

成功！伴隨著許多眼淚和少了幾根頭髮。

</details>

這有多普遍？請保留一些懷疑，但根據 crates.io 的使用者代理程式資料：

| 常見的 MSRV           | 相容請求佔比 |
|--------------------:|:----------------------|
| N (`1.73.0`)        | 47.432%               |
| N-2 (`1.71.0`)      | 74.003%               |
| ~6 個月 (`1.69.0`)  | 93.272%               |
| ~1 年 (`1.65.0`)    | 98.766%               |
| Debian (`1.63.0`)   | 99.106%               |
| ~2 年 (`1.56.0`)    | 99.949%               |

*([來源](https://rust-lang.zulipchat.com/#narrow/stream/318791-t-crates-io/topic/cargo.20version.20usage/near/401440149))*

這得益於 `package.rust-version` 的存在。
在所有套件（137,569 個）中，只有 8,857 個（6.4%）設定了該欄位。
當限制在 61,758 個「最近」發布的套件（2023 年初以來有上傳的）時，
只有 8,550 個（13.8%）設定了該欄位。

人們嘗試以各種方式減少 MSRV 帶來的痛苦，但各有其代價：
- 將其視為重大變更（breaking change）：
  - 這會導致生態系中的額外混亂，而只有一小部分使用者可能從中受益
  - 在 Rust 生態系的其他地方，建置和執行時期的系統需求變更並非重大變更，例如當 rustc 需要更新版本的 glibc、Android NDK 等
- 對版本需求添加上限：
  - 這會讓套件之間無法相容，破壞生態系，Cargo 團隊[不鼓勵這樣做](https://doc.rust-lang.org/cargo/reference/specifying-dependencies.html#multiple-requirements)
- 避免使用相依套件，自己重新實作，代價是他們的時間和引入錯誤的風險，特別是涉及 `unsafe` 的情況
- 確保相依套件有比自己更寬鬆的 MSRV 政策
  - 這導致生態系中關於更新最低支援 Rust 版本（MSRV）的正確政策出現長期爭論，
    令所有人精疲力竭
    （例如
    [libc](https://github.com/rust-lang/libs-team/issues/72)、
    [time](https://github.com/time-rs/time/discussions/535)
    ）

我們越早改善現狀越好，因為這些變更可能需要數年才能滲透到那些專門使用較舊
Rust 版本的人（與上面的例子相比）。
如果可以使用較新的工具鏈進行開發而不升級 MSRV，這種延遲可以有所減少。

### 工作流程

在解決這個問題時，我們需要牢記人們是如何使用 Cargo 的，以及當不同工作流程的需求衝突時如何確定優先順序。
然後，我們將在這個框架的背景下審視潛在的設計方案。

我們可以用來評估工作流程的一些設計標準：
- Cargo 不應進行重大的破壞性變更
- 低門檻進入
- 「非推薦」設定的成本應集中在需要它們的人身上
- 鼓勵生態系內的品質標準，包括
  - 假設事情會按廣告運作（例如我們在 MSRV 方面的成功）
  - 愉快的體驗（例如有意義的錯誤訊息）
  - 安全
- 每個功能都有成本，我們應該在成本與我們預期的價值之間取得平衡
  - 功能可能會因向後相容性而進一步限制未來能做的事
  - 功能會增加維護負擔
  - 使用者面向的介面越大，使用者越不容易找到他們需要的功能，反而會使用最快的捷徑
- 透明度使偵錯更容易，有助於評估風險（包括安全性），並建立使用者的信心
- 鼓勵進步，避免停滯
  - 主動升級意味著對 Rust 投資所帶來的開發者總體利益更高
  - 反之，當社群的大多數人都在使用舊版本時，這會對改進 Rust 產生寒蟬效應
  - 這也意味著回饋可以更快到來，使根據使用者需求進行調整更容易且成本更低
  - 將升級成本分散在時間上，使強制升級（例如針對安全漏洞）不那麼緊急
  - 我們對相容性的承諾有助於保持升級成本低廉
- 在不與上述原則競爭時，我們應該為使用者做正確的事，而不是打擾他們的工作流程來告訴他們應該怎麼做

並牢記以下幾點：
- Rust 專案只支援最新版本
  （例如錯誤和安全性修正），
  對舊版本的支援責任由提供舊版 Rust 工具鏈的廠商承擔。
- 即使升級成本低廉，仍然存在關鍵任務應用程式必須承擔的重新驗證成本
- `Cargo.lock` 中的相依套件預計不會因為貢獻者使用不同版本的 Rust 工具鏈而改變，除非明確執行如變更 `Cargo.toml` 或執行 `cargo update` 等動作
  - 例如，如果維護者執行 `cargo add foo && git commit && git push`，
    那麼貢獻者執行 `git pull && cargo check` 時，應該選擇相同的相依套件，與他們的工具鏈版本無關（這可能意味著第二位使用者會看到關於不相容套件的錯誤）。

一些含義：
- MSRV 中的「支援」意味著對錯誤報告的品質和回應速度相同，不論 Rust 版本
- MSRV 適用於維護者控制範圍內的所有專案互動
  （包括作為 registry 相依套件、`cargo install --locked`、作為 git 相依套件、貢獻者體驗；排除傳遞性相依套件、rust-analyzer 等），
  除非另有文件說明，例如
  - 某些專案可能記載啟用某個 feature 會影響 MSRV（例如 [moka](https://docs.rs/moka/0.12.1/moka/#minimum-supported-rust-versions)）
  - 某些專案可能對建置 repo 有更高的 MSRV（例如 `Cargo.lock` 中有較新的相依套件、依賴發布時會被剝除的 cargo features）
- 我們應該將維護舊版 Rust 支援的成本集中在使用舊版本的使用者身上，而不是維護者或函式庫和工具的其他使用者
  - 成本包括由於無法使用功能而降低的開發者生產力、
    無法與最新功能整合的 API，
    以及由於需要引入額外程式碼來彌補缺失功能而導致的較慢建置時間
    （例如 clap 放棄依賴
    [is-terminal](https://crates.io/crates/is-terminal) 而改用
    [`IsTerminal`](https://doc.rust-lang.org/std/io/trait.IsTerminal.html)
    將建置時間從 [6s 縮短到 3s](https://github.com/rosetta-rs/argparse-rosetta-rs/commit/378cd2c30679afdf9b9843dbadea3e8951090809)）

#### 使用最新 Rust 且無 MSRV

使用者執行 `cargo new` 並開始開發。

維護者可能也希望避免限制其下游使用者，出於各種原因，而將 MSRV 支援視為灰色地帶。

**優先等級 1，因為：**
- ✅ 沒有 MSRV 是可接受的，因為強迫人們設定 MSRV 會導致以下其中一種情況
  - 不準確的 MSRV 報告（因為它會過時），降低生態系品質
  - 提高進入門檻，為套件要求更多流程，並將舊版 Rust 的成本推給不在意的人

**痛點：**

Rust 工具鏈沒有提供一種方式讓使用者知道新的相依套件版本可用，以幫助使用者保持最新狀態。
來自新相依套件版本的 MSRV 建置錯誤是一種方式，但並不理想，因為這會打斷使用者的工作。
否則，他們必須主動執行 `rustup update` 或追蹤 Rust 新聞。

對於下游使用者，這使得更難知道哪些版本是「安全」可用的。

#### 使用最新 Rust 作為 MSRV

維護者定期將其 MSRV 更新到最新版本。
他們可以選擇為舊 MSRV 提供一定程度的支援，方法是將 MSRV 變更保留到次要版本更新，
這樣他們就有空間向後移植修正。
由於下面列出的痛點，此工作流程的目標受眾可能很小，
可能促使他們選擇不指定 MSRV。

**優先等級 2，因為：**
- ✅ 維護高品質 MSRV 支援的門檻低
- ✅ 願意宣傳 MSRV，即使是最新版本，也改善了開發者可用的資訊，提高生態系品質
- ✅ 處理舊版 Rust 工具鏈的成本從維護者和使用受支援工具鏈的使用者轉移到使用不支援工具鏈的使用者
- ✅ 通過將新開發集中在最新 MSRV 上，這提供了激勵其他人主動升級的誘因

**痛點（除了前一個工作流程之外）：**

除了工具鏈版本之外，Rust 工具鏈沒有幫助這些使用者保持
MSRV 更新的功能。
他們可以使用其他工具，例如
[RenovateBot](https://github.com/rust-lang/cargo/blob/87eb374d499100bc945dc0e50ae5194ae539b964/.github/renovate.json5#L12-L24)
，但這會在 repo 中造成額外的混亂。

套件可以以非官方形式或較低品質的支援提供較低的 MSRV，
但要求下游使用者每次都必須傳遞 `--ignore-rust-version` 會造成干擾。

#### 延伸 MSRV

這可以是專門執行一個版本的人，也可以是支援一系列版本的人。
那麼，為什麼人們會使用舊版本呢？
- 不是每個人都專注於 Rust 開發，他們可能每隔幾個月才碰一次 Rust 程式碼，
  如果每次都要更新，會很麻煩。
  - 回想一下當你離開一段時間後緩慢的 git 索引更新，並考慮我們要告訴人們每次接觸 Rust 都要執行 `rustup update`
- 雖然發行版提供 rust 來建置發行版中的其他套件，
  使用者可能會假設那個版本就是要使用的版本，而不是通過 `rustup` 獲取 Rust
- 對於嵌入式 Linux 開發者來說，更新核心映像元件的重新驗證成本很高，使他們停留在較舊的版本上
- 在嚴格控制的環境中（隔離網路、文件審批等），更新可能很慢
- 資格認證 Rust 工具鏈需要時間和金錢，請參閱 [Ferrocene](https://ferrous-systems.com/ferrocene/)
- 在 rustc 不再支援的系統上建置或為其建置（例如舊版 glibc、AndroidNDK 等）
- 迎合上述使用情境的函式庫和工具維護者

MSRV 可能只延伸到幾個版本之前，也可能延伸到一年以上，
他們可能選擇按需更新或保持嚴格的節奏。

根據他們使用舊版本的原因，
他們可能使用舊版本進行開發，也可能使用最新的工具鏈。
對於其中一些使用情境，他們可能通過 `rust-toolchain.toml` 而非 `package.rust-version` 來控制他們的「MSRV」，因為那是他們唯一支援的 Rust 版本（例如具有經過驗證工具鏈的應用程式）。

當支援多個 Rust 版本時，例如函式庫和工具維護者，
他們至少需要驗證其 MSRV 和最新版本。
理想情況下，他們也[驗證其最新相依套件](https://doc.rust-lang.org/cargo/guide/continuous-integration.html#verifying-latest-dependencies)，
雖然這已是人們遵循[預設選擇提交 lockfile](https://doc.rust-lang.org/cargo/faq.html#why-have-cargolock-in-version-control) 時推薦的做法。
他們驗證相依套件的方式受到限制，因為他們不能依賴始終通過 Dependabot/RenovateBot 進行更新作為驗證方式。
維護者可能只需要為 MSRV 進行編譯檢查，因為他們的常規 CI 執行確保了行為（通常與 rust 版本無關）對 MSRV 相容的相依套件是正確的。

**優先等級 3，因為：**
- ✅ 此工作流程的幾個使用情境幾乎沒有替代方案
- ✅ MSRV 適用於所有專案互動，這也意味著「支援」的水準是一致的
- ❌ 這意味著停滯，有些情況下人們可以更容易地使用較新的工具鏈，例如 Debian 使用者，但其他使用者就不太是這樣了
- ❌ 對於函式庫和工具維護者，他們正在吸收來自這些較不常見使用情境的成本
  - 他們可以通過切換到「最新 MSRV」工作流程，允許使用者向較早的 MSRV 版本向後移植修正，將這些成本轉移給需要舊版本的人

**痛點：**

維護一個可用的 `Cargo.lock` 很令人沮喪，如前所述。

在使用最新工具鏈進行開發時，
回饋會延遲到 CI 或嵌入式映像建置流程，這可能令人沮喪
（使用了太新的相依套件、使用了太新的 Cargo 或 Rust 功能等）。

#### 延伸已發布 MSRV 搭配最新開發 MSRV

這是指已發布的專案套件聲稱有延伸的 MSRV，但 repo 內的互動需要最新的工具鏈。
對最新 MSRV 的需求可能來自 `Cargo.lock` 中包含最新 MSRV 的相依套件，或者他們可能使用不影響已發布套件的 Cargo features。
在某些情況下，廣告的 MSRV 可能是比最新版本支援更低層級的支援。
例如，一個專案可能故意跳過針對其 MSRV 的測試，因為存在已知的 bug 會導致測試套件失敗。

在某些情況下，不相容 MSRV 的相依套件可能僅限於 `dev-dependencies`。
雖然無法使用 MSRV 進行本地開發，
但測試（在較新的工具鏈上）驗證了建置/一般相依套件可用的事實，給人相當大的信心，認為只要它們能編譯，它們就能在 MSRV 上工作。

與上述工作流程相比，這可能僅針對函式庫和工具維護者，因為其他使用情境無法訪問最新版本，或者他們需要 repo 與其 MSRV 相容。

**優先等級 4，因為：**
- ❌ MSRV 有各種例外情況，與使用其他工作流程的其他套件相比，提供了不一致的體驗，影響生態系品質
  - 對於有執行檔的工作區，`cargo install --locked` 預計可以與 MSRV 一起工作，但不會
  - 如果他們使用新的 Cargo features，那麼通過 `[patch]` 引入 git 來源的相依套件將無法工作
  - 對於貢獻者，他們必須使用未指定的 Rust 工具鏈版本
- ❌ 此方法涉及的注意事項（見前一項）將導致更差的文件，降低使用者的品質
- ❌ 儘管能夠使用最新的相依套件，這仍然導致停滯，因為他們受到限制，無法使用相依套件的所有功能，也無法使用最新 Rust 工具鏈的功能
- ❌ 這些函式庫和工具維護者正在吸收來自其下游使用者中較不常見使用情境的成本
  - 他們可以通過切換到「最新 MSRV」工作流程，允許使用者向較早的 MSRV 版本向後移植修正，將這些成本轉移給需要舊版本的人

**痛點：**

與前一個工作流程一樣，在使用最新工具鏈進行開發時，
回饋會延遲到 CI 或嵌入式映像建置流程，這可能令人沮喪
（使用了太新的相依套件、使用了太新的 Cargo 或 Rust 功能等）。

當 `Cargo.lock` 針對最新相依套件進行解析，且與 MSRV 無關時，
驗證 MSRV 變得困難，因為他們必須處理兩個 lockfile 並保持同步，或者使用不穩定的 `-Zminimal-versions`。
兩個 lockfile 的方法也有前面提到的所有問題。

當只保留 MSRV 不相容的 `dev-dependencies` 時，
可以使用一個 lockfile，但要確保你在不影響其他相依套件類型的情況下獲取新的 `dev-dependencies` 可能很困難。

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

我們正在引入幾個新概念：
- v3 解析器（`package.resolver`），它將優先選擇與你的 `package.rust-version` 相容的套件
  - 如果 `package.rust-version` 未設定，則將使用你目前的 Rust 工具鏈版本
  - 此解析器版本將成為下一個 edition 的預設值
  - 將在 `.cargo/config.toml` 中添加一個欄位以停用此功能，例如用於 CI
- Cargo 將以不干擾的方式確保使用者知道他們的相依套件落後於最新版本
- `cargo add` 將選擇版本需求，使相依套件可以滿足相容版本
- `package.rust-version` 的新值 `"tbd-name-representing-currently-running-rust-toolchain"`，它將在你的已發布套件中宣傳你目前的工具鏈版本為最低支援 Rust 版本
  - `cargo new` 將預設為 `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"`
- 一個預設拒絕的 lint 將取代由套件具有不相容 Rust 版本引起的建置錯誤，允許使用者選擇覆蓋它

### 範例文件更新

#### `rust-version` 欄位

*（更新到[清單文件](https://doc.rust-lang.org/cargo/reference/manifest.html#the-rust-version-field)）*

`rust-version` 欄位是一個可選的鍵，告訴 cargo 你支援使用哪個版本的
Rust 語言和編譯器來編譯你的套件。如果目前選擇的 Rust 編譯器版本早於聲明的版本，cargo
將以錯誤退出，告訴使用者需要哪個版本。
為了支援這一點，Cargo 將優先選擇與你的 `rust-version` 相容的相依套件。

```toml
[package]
# ...
rust-version = "1.56"
```

Rust 版本可以是帶有兩個或三個元件的純版本號碼；它
不能包含 semver 運算子或預發布識別符。在檢查 Rust 版本時，編譯器預發布
識別符（如 -nightly）將被忽略。
`rust-version` 必須等於或新於首次引入所配置 `edition` 的版本。

Rust 版本也可以是 `"tbd-name-representing-currently-running-rust-toolchain"`。
這將與設定為你的 Rust 工具鏈版本時的行為相同。
你的已發布清單將把 `"tbd-name-representing-currently-running-rust-toolchain"` 替換為你的 Rust 工具鏈版本。

在 `[package]` 中設定 `rust-version` 鍵將影響
套件中的所有目標/crate，包括測試套件、基準測試、執行檔、範例等。

*注意：第一個支援此欄位的 Cargo 版本隨 Rust 1.56.0 一起發布。
在較舊的版本中，該欄位將被忽略，Cargo 將顯示警告。*

#### Rust 版本

*（更新到[相依套件解析的其他限制條件文件](https://doc.rust-lang.org/cargo/reference/resolver.html)）*

當一個相依套件的多個版本都滿足所有版本需求時，
cargo 將優先選擇那些具有相容 `package.rust-version` 的版本。
一些細節可能隨時間改變，不過 `cargo check && rustup update && cargo check` 不應該導致 `Cargo.lock` 改變。

###### `resolver.precedence`

*（更新到[配置](https://doc.rust-lang.org/cargo/reference/config.html)）*

* 類型：字串
* 預設值：`"rust-version"`
* 環境變數：`CARGO_RESOLVER_PRECEDENCE`

控制 `Cargo.lock` 在 `Cargo.toml` 變更和 `cargo update` 時如何更新。這不影響 `cargo install`。

* `maximum`：優先選擇相依套件的最高相容版本
* `rust-version`：優先選擇其 `package.rust-version` 小於或等於你的 `package.rust-version` 的相依套件

`rust-version` 可以用 `--ignore-rust-version` 覆蓋，這將回退到 `maximum`。

### 範例工作流程

我們將走過幾個情境，以突顯使用者體驗中的變化。

#### 使用最新 Rust 搭配 MSRV

我正在學習 Rust，想要編寫我的第一個應用程式。
這本書建議我使用 `rustup` 安裝。

<details><summary>展開以查看此工作流程的步驟</summary>

我最近更新了我的工具鏈
```console
$ rustup update
Downloading and install 1.92
```

在某個時間點，我開始一個專案：
```console
$ cargo new foo
$ cat foo/Cargo.toml
```

```toml
[package]
name = "foo"
version = "0.1.0"
edition = "2024"
rust-version = "tbd-name-representing-currently-running-rust-toolchain"

# See more keys and their definitions at https://doc.rust-lang.org/cargo/reference/manifest.html

[dependencies]
```

```console
$ cargo add clap -F derive
Adding clap 5.10.30
```

*（注意：此使用者傳統上是「最新 Rust」使用者，但 `package.rust-version` 自動將他們移動到「最新 Rust 搭配 MSRV」，無需額外的驗證工作或 MSRV 過時的風險）*

一段時間後，我回到我的專案並決定添加完成支援：
```console
$ cargo add clap_complete
Adding clap_complete 5.10.40
warning: clap_complete 5.11.0 exists but requires Rust 1.93 while you are running 1.92.
To use the clap_complete@5.11.0 with a compatible Rust version, run `rustup update && cargo add clap_complete@5.11.0`.
To force the use of clap_complete@5.11.0 independent of your toolchain, run `cargo add clap_complete@5.11.0`
```

想要使用最新版本，我執行
```console
$ rustup update
Downloading and install 1.94
$ cargo update
Updating clap v5.10.30 -> v5.11.0
Updating clap_complete v5.10.40 -> v5.11.0
```

**替代方案：** 但如果我手動編輯 `Cargo.toml` 而不是 `cargo add` 呢？
在這裡，我們可以跳過一些關於版本需求的問題，因為 clap 在次要版本上對齊。
```toml
[package]
name = "foo"
version = "0.1.0"
edition = "2024"
rust-version = "tbd-name-representing-currently-running-rust-toolchain"

# See more keys and their definitions at https://doc.rust-lang.org/cargo/reference/manifest.html

[dependencies]
clap = { version = "5.10.30", features = ["derive"] }
clap_complete = "5.10"  # <-- new
```

然後繼續：
```console
$ cargo check
Warning: adding clap_complete@5.10.40 because 5.11.0 requires Rust 1.93 while you are running 1.92.
To use the clap_complete@5.11.0 with a compatible Rust version, run `rustup update && cargo update`.
To force the use of clap_complete@5.11.0 independent of your toolchain, run `cargo update --ignore-rust-version`
```

但我很忙，不想打斷我的工作流程。
`clap_complete@5.10.40` 可能沒問題。
我正在執行 `clap@5.10.30`，那對我來說一直都在工作。
我甚至可能執行 [`cargo deny`](https://crates.io/crates/cargo-deny) 來查看是否有已知的漏洞。
所以我繼續開發。

稍後我執行：
```console
$ cargo update
Name          Current Latest Note
============= ======= ====== ==================
clap          5.10.30 5.11.0 requires Rust 1.93
clap_complete 5.10.40 5.11.0 requires Rust 1.93
note: To use the latest depednencies, run `rustup update && cargo update`.
To force the use of the latest dependencies, independent of your toolchain, run `cargo update --ignore-rust-version`
$ rustup update
Downloading and install 1.94
$ cargo update
Updating clap v5.10.30 -> v5.11.0
Updating clap_complete v5.10.40 -> v5.11.0
```

此時，我想要發布
```console
$ cargo publish
... crates.io error about missing fields
$ $EDITOR `Cargo.toml`
$ cargo publish
Published foo 0.1.0
```

如果我在 crates.io 上查看，新的 0.1.0 版本顯示 rust-version 為 1.94，
而我不必手動更新該欄位，
並依賴 `cargo publish` 的驗證步驟來驗證該 MSRV 的正確性。

</details>

#### 使用應用程式的延伸「MSRV」

我正在使用已認證的工具鏈開發應用程式。
我使用 `rust-toolchain.toml` 文件指定此工具鏈。

Rust 1.94 是最新版本，但我的已認證工具鏈是 1.92。

<details><summary>展開以查看此工作流程的步驟</summary>

在某個時間點，我開始一個專案：
```console
$ cargo new foo
$ cat foo/Cargo.toml
```

```toml
[package]
name = "foo"
version = "0.1.0"
edition = "2024"
rust-version = "tbd-name-representing-currently-running-rust-toolchain"

# See more keys and their definitions at https://doc.rust-lang.org/cargo/reference/manifest.html

[dependencies]
```

```console
$ cargo add clap -F derive
Adding clap 5.10.30
warning: clap 5.11.0 exists but requires Rust 1.93 while you are running 1.92.
To use the clap@5.11.0 with a compatible Rust version, run `rustup update && cargo add clap@5.10.0`.
To force the use of clap_complete@5.11.0 independent of your toolchain, run `cargo add clap@5.10.0`
```

此時，我有幾個選擇：
1. 我查看並發現 clap 宣稱他們通過向 5.10 版本向後移植修正來「支援」Rust 1.92，我對此感到滿意
2. 我查看 `cargo deny` 並沒有看到任何漏洞，這對我來說已經足夠了，知道我的大多數使用者可能在較新的版本上
3. 我決定 clap 不符合我的興趣，改用其他東西

假設（1）或（2）適用，我忽略警告並繼續。

</details>

#### 針對多個 Rust 版本的應用程式延伸 MSRV

*（這是動機範例的重新構想）*

我正在建置一個部署到多個嵌入式 Linux 目標的應用程式。
每個目標的映像建置器使用不同的 Rust 工具鏈版本，以避免重新驗證映像。

<details><summary>展開以查看此工作流程的步驟</summary>

我最近更新了我的工具鏈
```console
$ rustup update
Downloading and install 1.94
```

在某個時間點，我開始一個專案：
```console
$ cargo new foo
$ cat foo/Cargo.toml
```

```toml
[package]
name = "foo"
version = "0.1.0"
edition = "2024"
rust-version = "tbd-name-representing-currently-running-rust-toolchain"

# See more keys and their definitions at https://doc.rust-lang.org/cargo/reference/manifest.html

[dependencies]
```

```console
$ cargo add clap -F derive
Adding clap 5.11.0
```

我將此送到我的映像建置器，並收到其中一個嵌入式目標的以下失敗：
```console
$ cargo build
error: clap 5.11.0 requires Rust 1.93.0 while you are running 1.92.0

note: downgrade to 5.10.30 for a version compatible with Rust 1.92.0
note: set `package.rust-version = "1.92.0"` to ensure compatible versions are selected in the future
note: lint `cargo::incompatible-msrv` is denied by default

```

我進行了規定的變更：
```toml
[package]
name = "foo"
version = "0.1.0"
edition = "2024"
rust-version = "1.92"  # <-- was "tbd-name-representing-currently-running-rust-toolchain" before I edited it

# See more keys and their definitions at https://doc.rust-lang.org/cargo/reference/manifest.html

[dependencies]
clap = { version = "5.10.30", features = ["derive"] }  # <-- downgraded
```

我的映像建置成功了！

一段時間後，我執行：
```console
$ cargo update
Name          Current Latest Note
============= ======= ====== ==================
clap          5.10.30 5.11.0 requires Rust 1.93
clap_complete 5.10.40 5.11.0 requires Rust 1.93
note: To use the latest depednencies, run `rustup update && cargo update`.
To force the use of the latest dependencies, independent of your toolchain, run `cargo update --ignore-rust-version`
```

我們已經停止支援支援 1.92 的最後一個嵌入式目標，所以我們可以更新 `package.rust-version`，
這樣我們就可以更新它和我們的相依套件：
```console
$ cargo update --update-rust-version
Updating clap 5.10.30 to 5.11.0
Updating foo's rust-version from 1.92 to 1.93
```

</details>

#### 函式庫的延伸 MSRV

我正在開發一個新的函式庫，並願意承擔一些支援舊工具鏈的使用者的成本。

<details><summary>展開以查看此工作流程的步驟</summary>

我最近更新了我的工具鏈
```console
$ rustup update
Downloading and install 1.94
```

在某個時間點，我開始一個專案：
```console
$ cargo new foo --lib
```

我已決定採用「N-2」MSRV 政策：
```toml
[package]
name = "foo"
version = "0.1.0"
edition = "2024"
rust-version = "1.92"  # <-- was "tbd-name-representing-currently-running-rust-toolchain" before I edited it

# See more keys and their definitions at https://doc.rust-lang.org/cargo/reference/manifest.html

[dependencies]
```

```console
$ cargo add clap -F derive
Adding clap 5.10.30
warning: clap 5.11.0 exists but requires Rust 1.93 while `foo` has `package.rust-version = "1.92"`
To use clap@5.11.0 with a compatible package.rust-version, run `cargo add clap@5.11.0 --update-rust-version`
To force the use of clap@5.11.0 independent of your toolchain, run `cargo add clap@5.11.0`
```

此時，我有幾個選擇：
1. 我查看並發現 clap 宣稱他們通過向 5.10 版本向後移植修正來「支援」Rust 1.92，我對此感到滿意
2. 我查看 `cargo deny` 並沒有看到任何漏洞，這對我來說已經足夠了，知道我的大多數使用者可能在較新的版本上
3. 我決定 clap 不符合我的興趣，改用其他東西

假設（1）或（2）適用，我忽略警告並繼續。

一段時間後，我執行：
```console
$ cargo update
Name          Current Latest Note
============= ======= ====== ==================
clap          5.10.30 5.11.0 requires Rust 1.93
clap_complete 5.10.40 5.11.0 requires Rust 1.93
note: To use the latest depednencies, run `rustup update && cargo update`.
To force the use of the latest dependencies, independent of your toolchain, run `cargo update --ignore-rust-version`
```

此時，1.95 已發布，所以我可以更新我的 MSRV，我執行：
```console
$ cargo update --update-rust-version
Updating clap 5.10.30 to 5.11.0
Updating foo's rust-version from 1.92 to 1.93
```

相反，如果更新版本的 clap 需要 1.94 或 1.95，我會自己編輯 `Cargo.toml`。

</details>

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

我們預計這些變更足夠獨立且各自有益，可以在每個變更完成時分別穩定化。

### Cargo 解析器

我們將添加一個 v3 解析器，通過 `workspace.resolver` / `package.resolver` 指定。
這將在下一個 Edition 中成為預設值。

當設定了 `resolver = "3"` 時，Cargo 的解析器將在解析新相依套件時*優先選擇*與 MSRV 相容的版本，而不是不相容的版本，但 `cargo install` 除外。
初始時，沒有 `package.rust-version` 的相依套件將優先於
MSRV 不相容的套件，但低於相容的套件。
確定優先順序的確切細節可能會隨時間改變，
特別是當未指定 MSRV 時，
但這不應影響現有的 `Cargo.lock` 文件，因為目前
解析的相依套件始終獲得優先考慮。

這可以用 `--ignore-rust-version` 和配置中的 `resolver.precedence` 來覆蓋。

含義：
- 如果你使用 `cargo update --precise <msrv-incompatible-ver>`，它將正常工作
- 如果你一次使用了 `--ignore-rust-version`，你不需要再次指定它來保留這些相依套件，但在下一次編輯 `Cargo.toml` 或執行 `cargo update` 時，你可能再次需要它
- 如果一個相依套件沒有指定 `package.rust-version`，但其傳遞性相依套件指定了不相容的 `package.rust-version`，
  我們不會回退到舊版本的相依套件以找到具有 MSRV 相容傳遞性相依套件的版本。
- 具有多個 MSRV（取決於所選 features）的套件仍然可以這樣做，因為版本需求仍然可以要求比 MSRV 更新的版本，`Cargo.lock` 也可以依賴這些版本。

由於沒有 `workspace.rust-version`，
解析器將在工作區成員中選擇最低版本。
對於具有多個 MSRV 且相依套件對高 MSRV 套件是唯一的工作區，這將不太理想。
使用者可以通過提高版本需求或使用 `cargo update --precise` 來解決這個問題。

當 `rust-version` 未設定時，
如果不是預發布版，我們將回退到 `rustc --version`。
這主要針對幫助具有
[`rust-toolchain.toml` 文件](https://rust-lang.github.io/rustup/overrides.html#the-toolchain-file)的使用者
（以減少重複），
不過這也會幫助那些出於任何原因使用舊版 rustc 的使用者。
由於這只是解析相依套件的優先順序，而非規範性的，
這不應導致 `Cargo.lock` 文件的混亂。
我們已經調用 `rustc` 進行 feature 解析，所以希望這不會對效能產生影響。

### Cargo 配置

我們將在 `.cargo/config.toml` 中添加一個 `resolver.precedence` 欄位，用於控制套件版本優先順序政策。

```toml
[build]
resolver.precedence = "rust-version"  # Default with `v3`
```

可能的值包括：
- `maximum`：今天的行為（v1 和 v2 解析器的預設值）
  - 用於[驗證最新相依套件](https://doc.rust-lang.org/nightly/cargo/guide/continuous-integration.html#verifying-latest-dependencies)
- `minimum`（不穩定）：`-Zminimal-versions`
  - 由於這只是優先順序，`-Zdirect-minimal-versions` 不適合這裡
- `rust-version`：套件中定義的值（v3 解析器的預設值）
- `rust-version=`（未來可能性）
  - `package`：`rust-version` 的長格式
  - `rustc`：目前執行的版本
    - 用於「獨立開發/發布 MSRV」工作流程
  - `<x>[.<y>[.<z>]]`：手動覆蓋使用的版本

如果使用了 `rust-version` 值，當設定 `--ignore-rust-version` 時，我們將切換到 `maximum`。

### `cargo build`

MSRV 相容性建置檢查將從錯誤降級為預設拒絕的工作區級
[診斷](https://github.com/rust-lang/cargo/issues/12235)，
允許使用者在不支援（或支援程度較低）的 Rust 版本上故意使用相依套件，
而無需在每次呼叫時傳遞 `--ignore-rust-version`。

理想情況下，我們會預先呈現所有 MSRV 問題以一起解決。
至少，我們應該呈現從上到下的訊息，而不是從下到上。

如果 `package.rust-version` 未設定或為 `"tbd-name-representing-currently-running-rust-toolchain"`，診斷應建議設定它，
以幫助提高對 `package.rust-version` 能夠減少未來解析錯誤的認識。
這將受益於知道最舊的 MSRV。

### `cargo update`

`cargo update` 將在 MSRV 或 semver 不相容版本可用時通知使用者。
`cargo update --dry-run` 也將報告此資訊，以便使用者可以隨時查看此狀態。

使用者可以傳遞：
- `--ignore-rust-version` 來選擇最新的相依套件，忽略所有 `rust-version` 欄位（你自己的和相依套件的）
- `--update-rust-version` 來選擇與 `rustc --version` 相容的相依套件，如果需要，更新你的 `package.rust-version` 以符合你的相依套件中最高的版本
- `<pkgname> --precise <version>` 來選擇特定版本，與 `rust-version` 欄位無關

我們預計通知將告知使用者這些選項，讓他們能夠進行升級。

這些旗標也將被添加到 `cargo generate-lockfile`

### 在任何 Cargo 命令上將 `Cargo.toml` 同步到 `Cargo.lock`

除了 `cargo update` 輸出以報告何時有東西被保持（MSRV 和 semver 兩者），
我們將嘗試讓相依套件解析突出顯示由於 MSRV 或 semver 而被保持的新選擇的相依套件版本。
我們是否這樣做以及做多少，將取決於輸出噪音、效能等因素。

我們可以採取的一些方法包括：

解析後，我們可以對樹進行深度優先的差異比對，在第一個不同節點處停止並報告。
這將讓我們報告任何改變樹解析方式的命令
（從使用 `cargo update` 的明確變更到 `cargo build` 將 `Cargo.toml` 變更同步到 `Cargo.lock`）。
我們可能希望將輸出限制在僅改變的子樹。
如果之前沒有 `Cargo.lock`，這將意味著所有內容。

我們可以始終進行第二次解析，或者只在解析器更改任何內容時才進行第二次解析，
以較快者為準。

目前尚不清楚是否使多個解析的輸入可用會對效能產生影響。

雖然無變更的解析速度很快，但如果這對其影響足夠大，我們
可以探索雜湊解析輸入並將其存儲在 lockfile 中，
允許我們檢測輸入是否已更改，並僅在那時進行解析。

### `cargo add`

`cargo add <pkg>`（無版本）將選擇足夠低的版本需求，
以便在解析時，它可以選擇與 MSRV 相容的相依套件。
`cargo add` 在這樣做時會發出警告。

使用者可以傳遞：
- `--ignore-rust-version` 來選擇最新的相依套件，忽略所有 `rust-version` 欄位（你自己的和相依套件的）
- `--update-rust-version` 來選擇與 `rustc --version` 相容的相依套件，如果需要，更新你的 `package.rust-version` 以符合你的相依套件中最高的版本

### `cargo publish`

`package.rust-version` 除了部分版本號之外，還將支援 `"tbd-name-representing-currently-running-rust-toolchain"` 值。
在 `cargo publish` / `cargo package` 時，生成的 `*.crate` 的 `Cargo.toml` 將把 `"tbd-name-representing-currently-running-rust-toolchain"` 替換為 `rustc --version`。
如果 `rustc --version` 是預發布版，發布將失敗。

`cargo new` 將包含 `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"`。

## 缺點
[drawbacks]: #drawbacks

升級到下一個 Edition（或更改為 `resolver = '3"`）的使用者，必須手動更新他們的 CI 以使用 `CARGO_RESOLVER_PRECEDENCE=maximum` 測試最新相依套件。

工作區沒有 `edition`，所以使用者很容易不意識到他們需要設定 `resolver = "3"` 或將其 `resolver = "2"` 更新為 `"3"`
（Cargo 只在[沒有明確 `workspace.resolver` 的虛擬清單](https://github.com/rust-lang/cargo/pull/10910)上發出警告）。

雖然我們希望這將給維護者更多自由來升級他們的 MSRV，
但這反而可能進一步鞏固生態系中的 rust-version 停滯。

對於 MSRV 比相依套件更大的專案，
這引入了另一種與最新相依套件的漂移形式
（除了 [lockfiles](https://doc.rust-lang.org/cargo/faq.html#why-have-cargolock-in-version-control)）。
然而，我們已經推薦人們
[驗證其最新相依套件](https://doc.rust-lang.org/nightly/cargo/guide/continuous-integration.html#verifying-latest-dependencies)，
所以這進一步降級的唯一情境是當 lockfiles 通過始終更新到最新來驗證時，例如使用 RenovateBot，
且僅在使用者需要知道明確採取行動添加另一個 CI 驗證工作的意義上。

## 原理和替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

雜項替代方案：
- 未指定 `package.rust-version` 的相依套件：我們可以將它們標記為始終相容或始終不相容；這裡確實沒有正確答案。
- 解析器不支援回退，因為那是額外的複雜性，我們可以隨時採用，因為我們保留了對 `cargo generate-lockfile` 將產生什麼進行調整的權利。
- 使用 `CARGO_RESOLVER_PRECEDENCE` 而不是 CLI 選項（例如確保每個命令都有 `--ignore-rust-version` 或 `--rust-version <x.y.z>`）
  - 這不太可能用於一次性情況，而是用於整個互動，這更適合配置/環境變數而不是 CLI 選項
  - 最小化 CLI 雜亂
- `CARGO_RESOLVER_PRECEDENCE=rust-version` 意味著在 MSRV 相容的相依套件中進行最大解析。通常 MSRV 不會隨版本降低，所以最小解析可能會選擇具有相容 rust-version 的套件。
  - `cargo add` 通過選擇與 rust-version 相容的最低版本需求來幫助
  - 這通過使我們支援的狀態數量爆炸或讓使用者控制回退（通過將欄位設為策略陣列）來繞過很多複雜性。
- 我們可以不添加 `resolver = "3"`，而是保持預設解析器與今天相同，但允許通過 `CARGO_RESOLVER_PRECEDENCE=rust-version` 選擇加入 MSRV 感知解析器。
  - 建置舊版 Rust 時的錯誤訊息可能建議使用 `CARGO_RESOLVER_PRECEDENCE=rust-version` 重新解析。
    下一步（以及 cargo 的建議）取決於使用者正在做什麼，可以是
    - `git checkout main -- Cargo.lock && cargo check`
    - `cargo generate-lockfile`
  - 我們會從此提案中去掉 `cargo update [--ignore-rust-version|--update-rust-version]`，因為它們在這個新預設值下沒有意義
- `cargo build` 將把不相容的 MSRV 視為工作區級別的 lint，而不是套件級別的 lint，以避免將相依套件映射到工作區成員以選擇要尊重的 `[lint]` 表，然後處理成員之間 `[lint]` 表的衝突級別的複雜性。
- `--ignore-rust-version` 選擇絕對最新的相依套件，以支援最新 rustc 的使用者和想要「不支援」相依套件的使用者，代價是不在最新 rustc 但仍想要比 MSRV 允許的更新相依套件的使用者
- 編譯命令（例如 `cargo check`）將為 `--ignore-rust-version` 帶來兩個含義：（1）`allow` 工作區診斷和（2）在同步 `Cargo.toml` 到 `Cargo.lock` 時將已解析的相依套件更改為最新。
  - 這種範圍擴展是為了一致性
  - 作為將 `deny` 轉換為 `allow` 的旗標，這是一個高摩擦的工作流程，我們預計使用者不會因這種擴展而受到太大負面影響。
  - 有了解析器配置和可配置的 lint，我們也預計編譯命令上的旗標在價值上會有所降低。也許在未來我們甚至可以棄用它和/或隱藏它。
- `--update-rust-version` 選擇與 `rustc --version` 相容的相依套件，因此使用者可以輕鬆地在更新相依套件/MSRV 的跑步機上行走，無論他們的 `rustc` 版本如何。
  - 選擇高於其 Rust 工具鏈的 MSRV 幾乎沒有理由
  - 我們仍然應該警告使用者，如果他們升級 Rust 工具鏈，將有新的相依套件可用
  - 這以與 `--ignore-rust-version` 的不一致性為代價。
- 帶有 `"tbd-name-representing-currently-running-rust-toolchain"` 的 Nightly `cargo publish` 失敗，因為沒有好的值可以使用，這給了我們以後改變它的靈活性（例如，只是將 `rust-version` 設為未設定）。

### 確保 registry Index 具有 `rust-version` 而不影響品質

這裡的使用者體驗取決於資料的範圍和品質。
確保我們更頻繁地填充 `package.rust-version`（同時保持
資料品質）是一個重要問題，但不必在此 RFC 中解決，
可以單獨處理。

我們選擇了一個基於 `rustc --version` 填充 `package.rust-version` 的選擇加入機制（`"tbd-name-representing-currently-running-rust-toolchain"`）。
這將鼓勵基本品質，因為使用者正在使用該版本進行開發，而 `cargo publish` 將預設進行驗證步驟。
這將有助於為解析器在 Index 中填充更多 `package.rust-version` 資料。
缺點是 `package.rust-version` 可能比絕對必要的高。
然而，考慮到我們對「支援」的定義以及使用者不費心設定 MSRV 的事實，
在這種情況下，積極更新可能是可以接受的，特別是因為我們將讓下游使用者覆蓋 MSRV 不相容套件的建置失敗。

一些替代方案包括：

當缺失時，`cargo publish` 可以使用發布時使用的 rustc 版本注入 `package.rust-version`。
**然而**，這將偏向較高的 MSRV，而解決這個問題的唯一方法是設定 `CARGO_RESOLVER_PRECEDENCE=maximum`，這將失去所有其他保護。
如我們所說，這可能是可以的，但那時將沒有辦法為想要保持其支援定義模糊的維護者子集提供選擇退出。
隨著事情的發展，我們可以重新評估是否將 `"tbd-name-representing-currently-running-rust-toolchain"` 設為預設值。

~~我們可以通過讓 `cargo new` 預設設定 `package.rust-version` 來鼓勵人們設定其 MSRV。~~
**然而**，如果人們不致力於驗證隱式設定的值，
它很可能會過時，並宣稱一個比實際使用的 MSRV 要舊得多的版本。
如果我們有硬錯誤解析器模式和
[clippy 警告人們在其 MSRV 之後穩定的 API 項目](https://github.com/rust-lang/rust-clippy/issues/6324)，
這至少會煩擾人們要麼保持某種相容性，要麼刪除該欄位。

~~當缺失時，`cargo publish` 可以注入從
`package.edition` 和/或其他 `Cargo.toml` 欄位推斷的 `package.rust-version`。~~
**然而**，這將偏向太低的 MSRV。
這些欄位的資訊不完整。
雖然這有助於確保 MSRV 感知解析器有更多資料，
未來的分析將無法區分推斷的和明確的 `package.rust-version`。
我們還需要為那些故意不想設定 MSRV 的人提供明確的選擇退出。

或者，`cargo publish` / registry 可以在 Index 中添加新欄位
來表示推斷的 MSRV、已發布版本等，
這樣它就可以在不失去發布者意圖的情況下為我們的決策提供資訊。

我們可以通過讓他們指定政策來幫助人們保持 MSRV 更新
（例如 `rust-version-policy = "stable - 2"` 或 `rust-version-policy = "stable"`）；
然後，每次使用者執行 `cargo update` 時，
我們可以自動更新他們的 `rust-version` 欄位。
這也可以作為 `--update-rust-version` 的替代方案，如果需要，可以在未來進一步探索。
在走這條路之前，有一些方面需要解決：
- 如果不在旗標後面設定，這將推動人們只在次要版本更新時才更新 MSRV。
- 將此與 `cargo update` 連接鼓勵預設情況下的其他副作用（需要 `--workspace` 旗標來不進行其他更新），這推動人們採取更隨意的 MSRV 更新方式，即使我們有旗標
- 我們需要弄清楚哪些政策是合適的以及使用什麼語法
  - 雖然連續滑動視窗（`N-M`）在今天最常使用，
    但不清楚這是否是正確的政策，與其他政策相比，例如週期性更新（cron 語法中的 `*/M`），以幫助「延伸 MSRV」使用者以及其他所有人。
- `stable` 是否足夠清楚地表示「`cargo update` 時的當前版本，帶有棘輪語義」？什麼名稱效果最好？

當仍然沒有設定 MSRV 時，解析器可以：
- 假設下一個設定了 MSRV 的已發布套件的 MSRV
- 按最小版本對無 MSRV 版本進行排序，版本越低，越有可能與 rust-version 相容
  - 這遇到版本需求質量問題，對於套件實際需要的版本來說，版本需求可能太低
  - 對於從未設定其 MSRV 的相依套件，這實際上將我們從最大版本切換到最小版本。

### 在命令列或 `Cargo.toml` 上配置解析器模式

Cargo 團隊非常有興趣[將特定於專案的配置移至清單](https://github.com/rust-lang/cargo/issues/12738)。
然而，我們還有很多需要定義的事項才能到達那裡。一些需要進一步探索的路線包括：
- 如果是 CLI 旗標，那它是瞬時的，目前和未來哪些模式應該是瞬時的並不清楚
  - 我們可以通過在 `Cargo.lock` 中追蹤它來使它「持久化」，但這使得你所在的解析器模式以及如何更改它變得不那麼明顯
- 我們可以將其放在 `Cargo.toml` 中，但這意味著它無條件地適用於所有內容
  - 但我們希望 `cargo install` 使用最新的相依套件，以便人們能夠獲得錯誤/安全修正
  - 這妨礙了「延伸已發布 MSRV 搭配最新開發 MSRV」能夠在 CI 中更改它以驗證 MSRV 和「延伸 MSRV」能夠在 CI 中更改它以驗證最新相依套件

通過依賴配置，我們可以更快地獲得穩定的解決方案，並且可以在我們更好地了解相關問題時解決更多細節。

### 添加 `workspace.rust-version`

我們可以添加 `workspace.rust-version`，而不是使用工作區成員中最低的 MSRV。

這帶來了一組問題：
- 套件是否隱式繼承它？
- 未設定時的語義是什麼？
- 在混合 MSRV 工作區中設定這個會令人困惑嗎？阻止它是否與未設定時的語義不相容？
- 在混合 MSRV 工作區中，它需要是套件的最高還是最低 MSRV？
  - 對於解析器，它需要是最低的，但可能還有其他使用情境需要它是最高的

提議的解決方案不阻止我們以後走這條路，但
允許我們在不必弄清楚所有這些細節的情況下繼續前進。

### 解析器行為

當前解決方案對工作流程的影響（包括非解析器行為）：
1. 使用最新 Rust 且無 MSRV
  - ✅ `cargo new` 設定 `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"` 將大多數使用者移動到「最新 Rust 作為 MSRV」，無需額外的維護成本
  - ✅ 處理不相容的相依套件將有更友好的面孔，因為在更改相依套件後的硬建置錯誤被更改為在更新期間的通知，建議他們升級以獲得新的相依套件，因為我們在 `package.rust-version` 未設定時回退到 `rustc --version`（作為我們捕獲 `rust-toolchain.toml` 的副作用）
2. 使用最新 Rust 作為 MSRV
  - ✅ 套件可以更輕鬆地保持 MSRV 最新，通過
    - `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"`（對何時更改沒有政策），但這依賴於你的 Rust 工具鏈是最新的（參見「最新 Rust 且無 MSRV」以了解更多）
    - `cargo update --update-rust-version`（例如在更新次要版本時），但這依賴於你的相依套件使用的 MSRV
  - ✅ 套件可以更輕鬆地為 MSRV 提供非官方支援，因為將使用 MSRV 不相容相依套件的建置從錯誤轉換為 `deny` 診斷
3. 延伸 MSRV
  - ✅ `Cargo.lock` 將「直接工作」
4. 延伸已發布 MSRV 搭配最新開發 MSRV
  - ❌ 維護者將不得不在 `.cargo/config.toml` 中選擇加入最新相依套件
  - ✅ 驗證 MSRV 將不再需要處理 `Cargo.lock` 文件或使用不穩定功能

短期好處（因此這是分開的）是 MSRV 感知解析器預設是它可以用作
[`cfg(version)`](https://dev-doc.rust-lang.org/stable/unstable-book/language-features/cfg-version.html)
的填補方案
（在我們完成為 rustc 穩定化之後，cargo 可能需要大量工作）。
一個填補方案套件可以存在，它有多個維護的 semver 相容版本，具有不同的 MSRV，舊版本利用外部函式庫，而新版本利用標準函式庫。

#### 使其成為選擇加入而非選擇退出

我們可以保持預設解析器與今天相同，但允許通過 `CARGO_RESOLVER_PRECEDENCE=rust-version` 選擇加入 MSRV 感知解析器，而不是添加 `resolver = "3"`。
- 建置舊版 Rust 時，錯誤訊息可以建議使用 `CARGO_RESOLVER_PRECEDENCE=rust-version` 重新解析。
  下一步（以及 cargo 的建議）取決於使用者正在做什麼，可以是
  - `git checkout main -- Cargo.lock && cargo check`
  - `cargo generate-lockfile`
- 我們會從此提案中去掉 `cargo update [--ignore-rust-version|--update-rust-version]`，因為它們在這個新預設值下沒有意義

這對其他提案沒有影響（`cargo add` 選擇相容版本、`package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"`、`cargo build` 錯誤到診斷）。

對工作流程的影響（包括非解析器行為）：
1. 使用最新 Rust 且無 MSRV
  - ✅ `cargo new` 設定 `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"` 將大多數使用者移動到「最新 Rust 作為 MSRV」，無需額外的維護成本
  - 🟰 ~~處理不相容的相依套件將有更友好的面孔，因為在更改相依套件後的硬建置錯誤被更改為在更新期間的通知，建議他們升級以獲得新的相依套件，因為我們在 `package.rust-version` 未設定時回退到 `rustc --version`（作為我們捕獲 `rust-toolchain.toml` 的副作用）~~
2. 使用最新 Rust 作為 MSRV
  - ✅ 套件可以更輕鬆地保持 MSRV 最新，通過
    - `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"`（對何時更改沒有政策），但這依賴於你的 Rust 工具鏈是最新的（參見「最新 Rust 且無 MSRV」以了解更多）
    - ~~`cargo update --update-rust-version`（例如在更新次要版本時），但這依賴於你的相依套件使用的 MSRV~~
  - ❌ 沒有 `cargo update --update-rust-version`，`"tbd-name-representing-currently-running-rust-toolchain"` 將更多地是預設路徑，導致更多維護者更積極地更新其 MSRV 並等待次要版本
  - ✅ 套件可以更輕鬆地為 MSRV 提供非官方支援，因為將使用 MSRV 不相容相依套件的建置從錯誤轉換為 `deny` 診斷
3. 延伸 MSRV
  - ✅ 使用者將能夠在 `.cargo/config.toml` 中選擇加入 MSRV 相容的相依套件
  - ❌ 使用者會對工具知道他們想要什麼但沒有執行感到沮喪
4. 延伸已發布 MSRV 搭配最新開發 MSRV
  - 🟰 ~~維護者將不得不在 `.cargo/config.toml` 中選擇加入最新相依套件~~
  - ✅ 驗證 MSRV 將不再需要處理 `Cargo.lock` 文件或使用不穩定功能

#### 使 `CARGO_RESOLVER_PRECEDENCE=rustc` 成為預設值

我們可以將 `resolver = "3"` 的行為更改為 `CARGO_RESOLVER_PRECEDENCE=rustc`，其中解析器選擇與當前工具鏈相容的套件，
與 `cargo build` 不相容相依套件錯誤匹配，而不是將行為更改為 `CARGO_RESOLVER_PRECEDENCE=rust-version`。
- 我們仍然會支援 `CARGO_RESOLVER_PRECEDENCE=rust-version` 來幫助「延伸 MSRV」使用者
- 我們會從此提案中去掉 `cargo update [--ignore-rust-version|--update-rust-version]`，因為它們在這個新預設值下沒有意義

這對其他提案沒有影響（`cargo add` 選擇相容版本、`package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"`、`cargo build` 錯誤到診斷）。

這是一個自動適應的變體，其中：
- 如果他們使用最新的工具鏈，他們獲得當前行為
- 如果他們的工具鏈與其 MSRV 匹配，他們獲得 MSRV 感知解析器

對工作流程的影響（包括非解析器行為）：
1. 使用最新 Rust 且無 MSRV
  - ✅ `cargo new` 設定 `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"` 將大多數使用者移動到「最新 Rust 作為 MSRV」，無需額外的維護成本
  - ✅ 處理不相容的相依套件將有更友好的面孔，因為在更改相依套件後的硬建置錯誤被更改為在更新期間的通知，建議他們升級以獲得新的相依套件，因為我們在 `package.rust-version` 未設定時回退到 `rustc --version`（作為我們捕獲 `rust-toolchain.toml` 的副作用）
2. 使用最新 Rust 作為 MSRV
  - ✅ 套件可以更輕鬆地保持 MSRV 最新，通過
    - `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"`（對何時更改沒有政策），但這依賴於你的 Rust 工具鏈是最新的（參見「最新 Rust 且無 MSRV」以了解更多）
    - ~~`cargo update --update-rust-version`（例如在更新次要版本時），但這依賴於你的相依套件使用的 MSRV~~
  - ❌ 沒有 `cargo update --update-rust-version`，`"tbd-name-representing-currently-running-rust-toolchain"` 將更多地是預設路徑，導致更多維護者更積極地更新其 MSRV 並等待次要版本
  - ✅ 套件可以更輕鬆地為 MSRV 提供非官方支援，因為將使用 MSRV 不相容相依套件的建置從錯誤轉換為 `deny` 診斷
3. 延伸 MSRV
  - ✅ 使用者將能夠在 `.cargo/config.toml` 中選擇加入 MSRV 相容的相依套件
  - ❌ 使用者會對工具知道他們想要什麼但沒有執行感到沮喪
  - ❌ 這可能鼓勵維護者使用其 MSRV 進行開發，降低他們的體驗品質（無法獲得最新的 lint、無法獲得最新的 cargo 功能如「等待發布」等）
4. 延伸已發布 MSRV 搭配最新開發 MSRV
  - ❌ 維護者將不得不在 `.cargo/config.toml` 中選擇加入以確保他們獲得最新的相依套件
  - ✅ 驗證 MSRV 將不再需要處理 `Cargo.lock` 文件或使用不穩定功能

#### 硬錯誤

解析器可以在只有 MSRV 不相容版本可用時硬錯誤，而不是*優先選擇* MSRV 相容的相依套件。
- `--ignore-rust-version` 需要在 `Cargo.lock` 中「持久化」，以避免下一次執行命令時回滾 `Cargo.lock`，這可能令人困惑，因為它「眼不見，心不念」。
- 為避免 `Cargo.lock` 混亂，當 `package.rust-version` 不存在時，我們不能回退到 `rustc --version`

除了錯誤之外，與「偏好」解決方案的差異包括：
- 增加 MSRV 相容 `Cargo.lock` 的機會，因為解析器可以在 MSRV 不相容的傳遞性相依套件上回退，嘗試直接相依套件的替代版本
- 當工作區成員具有不同的 MSRV 時，專屬於較高 MSRV 套件的相依套件可以使用較高版本

要使錯誤報告達到足夠的品質，將需要在 Cargo 複雜的高風險領域（解析器）進行重大工作。
這將無限期阻止穩定化。
如果需要，我們可以在未來採用這種方法。

對工作流程的影響（包括非解析器行為）：
1. 使用最新 Rust 且無 MSRV
  - ✅ `cargo new` 設定 `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"` 將大多數使用者移動到「最新 Rust 作為 MSRV」，無需額外的維護成本
  - ❌ 處理不相容的相依套件將有更友好的面孔，因為在更改相依套件後的硬建置錯誤被更改為在更新期間的通知，建議他們升級以獲得新的相依套件，因為我們在 `package.rust-version` 未設定時回退到 `rustc --version`（作為我們捕獲 `rust-toolchain.toml` 的副作用）
2. 使用最新 Rust 作為 MSRV
  - ✅ 套件可以更輕鬆地保持 MSRV 最新，通過
    - `package.rust-version = "tbd-name-representing-currently-running-rust-toolchain"`（對何時更改沒有政策），但這依賴於你的 Rust 工具鏈是最新的（參見「最新 Rust 且無 MSRV」以了解更多）
    - `cargo update --update-rust-version`（例如在更新次要版本時），但這依賴於你的相依套件使用的 MSRV
  - ✅ 套件可以更輕鬆地為 MSRV 提供非官方支援，因為將使用 MSRV 不相容相依套件的建置從錯誤轉換為 `deny` 診斷
3. 延伸 MSRV
  - ✅ `Cargo.lock` 將為 `package.rust-version` 「直接工作」
  - ❌ 使用 `rust-toolchain.toml` 的應用程式開發者將不得不在 `package.rust-version` 中複製該資訊並保持同步
4. 延伸已發布 MSRV 搭配最新開發 MSRV
  - ❌ 尚未設計出允許此工作流程的方案
  - ❌ 如果無條件執行，`Cargo.lock` 將在升級時改變
  - ❌ 這與每個 `feature` 的 MSRV 不相容

## 先前技術
[prior-art]: #prior-art

- Python：社群不是將套件與特定工具版本綁定，而是專注於其等效的 [`rustversion` crate](https://crates.io/crates/rustversion) 與工具版本條件相依套件相結合，允許填補方案。
  - 我們有 [cfg_accessible](https://github.com/rust-lang/rust/issues/64797) 作為第一步，雖然它已停滯
  - 這些不必是互斥的解決方案，因為條件編譯以維護成本為代價提供靈活性。不同的維護者可能在如何利用每個方面做出不同的決定
  - 一個主要差異是 Python 繼續支援以前的版本，這在社群中為「MSRV」政策設定了標準。
- [PHP 平台套件](https://getcomposer.org/doc/01-basic-usage.md#platform-packages) 是比 MSRV 更通用的機制，允許聲明對外部執行時期需求的相依，如直譯器版本、直譯器擴充套件的存在和版本，甚至直譯器是否是 64 位元。
  - 解析為當前系統
  - 可以覆蓋，使當前系統始終被認為是相容的
  - 不在其 lockfile 中追蹤
  - 在不相容的系統上執行時，它將報錯並需要執行命令以重新解析當前系統的相依套件
  - 一個差異是 PHP 是直譯型的，其 lockfile 必須涵蓋不僅是開發相依套件，還有部署相依套件。這與 Rust 相反，Rust 通過 lockfile 追蹤開發和部署建置相依套件，而部署使用作業系統特定的相依套件，如 ELF 執行檔的共享物件相依套件，它們本質上不被鎖定，開發者依賴其他技術如 docker 或 Nix（即使靜態連結也無法幫助，因為在非裸機部署中它們仍然受到核心版本的影響）。

## 未解決問題
[unresolved-questions]: #unresolved-questions

配置欄位相當粗糙：
- 名稱不夠清晰
- 值很尷尬
- 我們是否應該只有一個 `resolver.rust-version = true`？
  - 如果我們以後添加「解析到工具鏈」版本，這可能會令人困惑。
  - 也許是枚舉，如 `resolver.rust-version = <manifest|toolchain|ignore>`？

`rust-version = "tbd-name-representing-currently-running-rust-toolchain"` 的欄位名稱未定，但決定它對穩定化並非必要阻擋。
理想情況下，我們讓它清楚地表明這不是從語法推斷的，
這是目前執行的工具鏈，
我們忽略預發布工具鏈，
並且如果我們決定添加「解析到工具鏈版本」並希望它們保持一致，該名稱也適用於解析器配置。
一些選項包括：
- `"tbd-name-representing-currently-running-rust-toolchain"` 可以暗示「從語法最小值推斷」
- `latest` 可以暗示「全球最新（即來自 rust-lang.org）」
- `stable` 可以暗示「全球最新（即來自 rust-lang.org）」
- `toolchain` 看起來可能很奇怪？
- `local` 暗示有 `remote`
- `current` 像 `latest` 但稍微柔和一些，可能有效

當 `package.rust-version` 未設定時，解析回退到 `rustc --version` 僅在非預發布版本時有效。
我們是否應該改為選擇前一個穩定版本（例如，nightly 1.77 會為 1.76 解析）？

我們是否只在 `cargo update` 上或每個命令上報告過時的相依套件。
參見「在任何 Cargo 命令上將 `Cargo.toml` 同步到 `Cargo.lock`」。

## 未來可能性
[future-possibilities]: #future-possibilities

### 整合 `cargo audit`

如果我們[整合 `cargo audit`](https://github.com/rust-lang/cargo/issues/7678)，
我們可以更好地幫助使用較舊相依套件的使用者識別安全漏洞，
降低使用舊版本的相關風險。

### "cargo upgrade"

當我們[將 `cargo upgrade` 引入 cargo](https://github.com/rust-lang/cargo/issues/12425) 時，
我們希望讓它也遵守 MSRV。

### cargo install

`cargo install` 可以自動選擇一個與將用於建置它的 rustc 版本相容的頂級套件。

這可以通過配置欄位控制，
朝向這個目標的一個較小步驟是我們可以穩定化該欄位
而不將預設值從 `maximum` 改變，
允許人們故意選擇加入自動選擇相容的頂級套件。

相依套件解析可以通過配置欄位 `install.resolver.precedence` 控制，
映射到 `resolver.precedence`。
與 `--locked` 相比，這樣做的附加值尚不清楚。

更多討論請參見 [rust-lang/cargo#10903](https://github.com/rust-lang/cargo/issues/10903)。

**注意：** [rust-lang/cago#12798](https://github.com/rust-lang/cargo/pull/12798)
（在 1.75 版本中發布）使 `cargo install` 預先報錯，
建議要使用的套件版本並傳遞 `--locked`，假設捆綁的
`Cargo.lock` 具有 MSRV 相容的相依套件。

### cargo publish

如果你使用你的 MSRV 發布一個函式庫，並且存在 MSRV 不相容的相依套件，發布驗證步驟將失敗。
你可以通過以下方式解決：
- 升級
- 使用 `--no-verify` 執行

參見 [rust-lang/cargo#13306](https://github.com/rust-lang/cargo/issues/13306)。

### `resolver.precedence = "rust-version=<X>[.<Y>[.<Z>]]"`

我們可以允許人們在配置中設定有效的 rust-version。
這對於有理由不設定 `package.rust-version` 的人
以及重現不同 Rust 版本的行為非常有用。

### rustup 支援 `+msrv`

參見 https://github.com/rust-lang/rustup/issues/1484#issuecomment-1494058857

### 語言版本 lint

如果我們提供 lint，可以讓使用舊 MSRV 的最新工具鏈開發更容易。
由於資訊準確性，這可能從 clippy lint 開始，參見
[#6324](https://github.com/rust-lang/rust-clippy/issues/6324)。
這不必是完美的（涵蓋語言的所有方面）也能有助於幫助開發者盡早識別其變更是否與 MSRV 不相容。

如果我們允許這繞過 caplints，
那麼你就可以更輕鬆地追蹤具有未指定 MSRV 的相依套件何時不相容。

### rust-analyzer 的語言版本感知

rust-analyzer 可以標記自動完成選項為與 MSRV 不相容，並
如果選擇，自動提升 MSRV，就像自動添加 `use` 語句一樣。

### 建立 MSRV 政策

要說「你的 MSRV 應該是 X」，可能既過早又對不同使用情境有很多注意事項。

通過 [rust-lang/cargo#13056](https://github.com/rust-lang/cargo/pull/13056)，
我們至少明確了人們應該驗證他們的 MSRV。

理想情況下，我們至少應該幫助人們設定他們的 MSRV。一些可能有幫助的資料包括：
- 通過使用者代理程式確定的對 crates.io 的請求中使用的 rust-version 報告
- crates.io 上最新版本套件的 `package.rust-version` 報告
- crates.io 上最近下載版本套件的 `package.rust-version` 報告

一旦人們有更多資料幫助他們選擇 MSRV 政策，
記錄 MSRV 政策在何時更新它應該是主動的還是被動的之間的權衡也會有所幫助。

### 在添加沒有指定 MSRV 的相依套件時發出警告

添加沒有 MSRV 的套件時，
不清楚它是否能與你的專案一起工作。
知道他們沒有為你的工具鏈版本聲明支援可能很重要，
在我們讓聲明 MSRV 更容易之後。

### 在 crates.io 上追蹤版本維護狀態

如果你 `cargo add` 一個相依套件，它說有更新版本可用但它支援的 MSRV 與你的差異很大，
很容易假設期望不符，你不應該使用那個相依套件。
然而，你可能仍然通過 LTS 獲得支援，但這些資訊只能在文件中捕獲，而不在開發者的工作流程中。

如果 crates.io 有一個可變的套件和套件版本元資料資料庫，
維護者可以報告特定版本（或者可能編碼他們的維護政策）的維護狀態，
允許 cargo 不僅報告你是否在最新版本，還報告你是否受到支援。
