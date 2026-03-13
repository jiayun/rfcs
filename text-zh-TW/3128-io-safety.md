> 本文為 [RFC 3128](https://rust-lang.github.io/rfcs/3128-io-safety.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `io_safety`
- Start Date: 2021-05-24
- RFC PR: [rust-lang/rfcs#3128](https://github.com/rust-lang/rfcs/pull/3128)
- Rust Issue: [rust-lang/rust#87074](https://github.com/rust-lang/rust/issues/87074)

## 摘要
[summary]: #summary

透過引入 *I/O 安全性* 的概念以及一組新的型別與 trait，為 `AsRawFd` 及相關 trait 的使用者提供關於其原始資源控制代碼（raw resource handle）的保證，藉此封閉 Rust 封裝邊界中的漏洞。

## 動機
[motivation]: #motivation

Rust 的標準函式庫幾乎提供了 *I/O 安全性*——一種保證：如果程式的某個部分私有地持有一個原始控制代碼，其他部分就無法存取它。[`FromRawFd::from_raw_fd`] 是 unsafe 的，這防止使用者在 safe Rust 中執行像 `File::from_raw_fd(7)` 這樣的操作，對可能在程式其他地方被私有持有的檔案描述符進行 I/O。

然而，這裡存在一個漏洞。許多函式庫 API 使用 [`AsRawFd`]/[`IntoRawFd`] 來接受用於執行 I/O 操作的值：

```rust
pub fn do_some_io<FD: AsRawFd>(input: &FD) -> io::Result<()> {
    some_syscall(input.as_raw_fd())
}
```

`AsRawFd` 不限制 `as_raw_fd` 的回傳值，因此 `do_some_io` 最終可能會對任意 `RawFd` 值進行 I/O。甚至可以寫成 `do_some_io(&7)`，因為 [`RawFd`] 本身就實作了 `AsRawFd`。

這可能導致程式[存取錯誤的資源]，甚至透過建立對其他地方私有持有的原始控制代碼的別名來突破封裝邊界，造成[超距作用]。

而在特殊情況下，違反 I/O 安全性甚至可能導致違反記憶體安全。例如，理論上應該可以對 Linux 的 [`memfd_create`] 系統呼叫建立的檔案描述符進行 `mmap` 的安全包裝，並將 `&[u8]` 傳遞給 safe Rust，因為這是一個其他行程無法存取的匿名開啟檔案。然而，若沒有 I/O 安全性，且沒有永久密封該檔案，程式中的其他程式碼可能會意外地對該檔案描述符呼叫 `write` 或 `ftruncate`，破壞 `&[u8]` 的記憶體安全不變式。

本 RFC 引入了一條逐步封閉此漏洞的路徑：

 - 一個新概念——I/O 安全性，將記錄在標準函式庫文件中。
 - 一組新的型別與 trait。
 - 為 [`from_raw_fd`]/[`from_raw_handle`]/[`from_raw_socket`] 添加新文件，說明為何它們從 I/O 安全性的角度來看是 unsafe 的，回應一個[多次][few][被提出][times]的問題。

[few]: https://github.com/rust-lang/rust/issues/72175
[times]: https://users.rust-lang.org/t/why-is-fromrawfd-unsafe/39670
[存取錯誤的資源]: https://cwe.mitre.org/data/definitions/910.html
[超距作用]: https://en.wikipedia.org/wiki/Action_at_a_distance_(computer_programming)

## 指南級說明
[guide-level-explanation]: #guide-level-explanation

### I/O 安全性概念

Rust 的標準函式庫有低階型別，在類 Unix 平台上為 [`RawFd`]，在 Windows 上為 [`RawHandle`]/[`RawSocket`]，它們代表原始的作業系統資源控制代碼。這些型別本身不提供任何行為，僅代表可以傳遞給低階 OS API 的識別符。

這些原始控制代碼可以被視為原始指標，具有類似的風險。雖然*取得*原始指標是安全的，但*解參考*原始指標可能會引發未定義行為——如果它不是有效的指標，或者它的存活時間超過了它所指向的記憶體的生命週期。同樣地，*取得*原始控制代碼是安全的，透過 [`AsRawFd::as_raw_fd`] 及類似方法，但使用它來進行 I/O 可能會導致輸出損壞、輸入資料遺失或洩漏、或封裝邊界被破壞——如果它不是有效的控制代碼，或者在其資源 `close` 之後被使用。在這兩種情況下，影響都可能是非局部的，影響到程式中其他不相關的部分。對原始指標風險的保護稱為記憶體安全，因此對原始控制代碼風險的保護稱為 *I/O 安全性*。

Rust 的標準函式庫也有高階型別，例如 [`File`] 和 [`TcpStream`]，它們是這些原始控制代碼的包裝，提供高階的 OS API 介面。

這些高階型別還實作了在類 Unix 平台上的 [`FromRawFd`]，以及在 Windows 上的 [`FromRawHandle`]/[`FromRawSocket`] trait，這些 trait 提供將低階值包裝為高階值的函式。這些函式是 unsafe 的，因為它們無法保證 I/O 安全性。型別系統無法約束傳入的控制代碼：

```rust
    use std::fs::File;
    use std::os::unix::io::FromRawFd;

    // Create a file.
    let file = File::open("data.txt")?;

    // Construct a `File` from an arbitrary integer value. This type checks,
    // however 7 may not identify a live resource at runtime, or it may
    // accidentally alias encapsulated raw handles elsewhere in the program. An
    // `unsafe` block acknowledges that it's the caller's responsibility to
    // avoid these hazards.
    let forged = unsafe { File::from_raw_fd(7) };

    // Obtain a copy of `file`'s inner raw handle.
    let raw_fd = file.as_raw_fd();

    // Close `file`.
    drop(file);

    // Open some unrelated file.
    let another = File::open("another.txt")?;

    // Further uses of `raw_fd`, which was `file`'s inner raw handle, would be
    // outside the lifetime the OS associated with it. This could lead to it
    // accidentally aliasing other otherwise encapsulated `File` instances,
    // such as `another`. Consequently, an `unsafe` block acknowledges that
    // it's the caller's responsibility to avoid these hazards.
    let dangling = unsafe { File::from_raw_fd(raw_fd) };
```

呼叫者必須確保傳入 `from_raw_fd` 的值是明確由作業系統回傳的，且 `from_raw_fd` 的回傳值不會存活超過作業系統與該控制代碼關聯的生命週期。

I/O 安全性作為一個明確概念是新的，但它反映了常見的實踐。Rust 的 `std` 不需要對穩定介面進行任何變更，除了引入一些新型別、新 trait 及其對應的實作。最初，並非所有 Rust 生態系統都會支援 I/O 安全性；採用將是漸進的。

### `OwnedFd` 與 `BorrowedFd<'fd>`

這兩個型別是 `RawFd` 的概念性替代品，分別代表擁有的和借用的控制代碼值。`OwnedFd` 擁有一個檔案描述符，包括在它被丟棄（drop）時關閉它。`BorrowedFd` 的生命週期參數表示對這個檔案描述符的存取已被借用多長時間。這些型別會自動強制執行所有 I/O 安全不變式。

在 Windows 上，有類似的型別，但以 `Handle` 和 `Socket` 的形式存在。

這些型別在 I/O 中扮演的角色，類似於 Rust 中現有型別在記憶體中扮演的角色：

| 型別             | 類比於       |
| ---------------- | ------------ |
| `OwnedFd`        | `Box<_>`     |
| `BorrowedFd<'a>` | `&'a _`      |
| `RawFd`          | `*const _`   |

一個差異是 I/O 型別不區分可變與不可變。作業系統資源可以透過各種 Rust 無法控制的方式被共享，因此 I/O 可以被視為使用[內部可變性]。

[內部可變性]: https://doc.rust-lang.org/reference/interior-mutability.html

### `AsFd`、`Into<OwnedFd>` 與 `From<OwnedFd>`

這三者分別是 `AsRawFd::as_raw_fd`、`IntoRawFd::into_raw_fd` 和 `FromRawFd::from_raw_fd` 在大多數使用場景下的概念性替代品。它們以 `OwnedFd` 和 `BorrowedFd` 為基礎運作，因此會自動強制執行 I/O 安全不變式。

使用這些，[動機][motivation]中的 `do_some_io` 範例可以避免原有的問題。由於 `AsFd` 只為正確擁有或借用其檔案描述符的型別實作，這個版本的 `do_some_io` 不必擔心被傳入偽造的或懸空的檔案描述符：

```rust
pub fn do_some_io<FD: AsFd>(input: &FD) -> io::Result<()> {
    some_syscall(input.as_fd())
}
```

在 Windows 上，有類似的 trait，但以 `Handle` 和 `Socket` 的形式存在。

### 漸進式採用

I/O 安全性以及新的型別和 trait 不需要立即被採用；採用可以是漸進的：

 - 首先，`std` 新增新的型別和 trait，並為所有相關的 `std` 型別提供實作。這是一個向後相容的變更。

 - 之後，crate 可以開始使用新的型別，並為自己的型別實作新的 trait。這些變更將是小規模且 semver 相容的，不需要特別的協調。

 - 一旦標準函式庫和足夠多的熱門 crate 實作了新的 trait，crate 就可以開始按照自己的節奏改用新的 trait 作為接受泛型引數時的約束。這些將是 semver 不相容的變更，但大多數使用切換到這些新 trait 的 API 的使用者不需要做任何修改。

## 參考級說明
[reference-level-explanation]: #reference-level-explanation

### I/O 安全性概念

除了 Rust 語言的記憶體安全之外，Rust 的標準函式庫還保證 I/O 安全性。一個 I/O 操作是*有效的*，如果它操作的原始控制代碼（[`RawFd`]、[`RawHandle`] 和 [`RawSocket`]）的值是明確由作業系統回傳的，且該操作發生在作業系統與它們關聯的生命週期之內。Rust 程式碼具有 *I/O 安全性*，如果該程式碼不可能導致無效的 I/O 操作。

雖然某些作業系統會記錄其檔案描述符配置演算法，但利用這些演算法的知識來預測的控制代碼值不被視為「明確由作業系統回傳」。

接受任意原始 I/O 控制代碼值（[`RawFd`]、[`RawHandle`] 或 [`RawSocket`]）的函式，如果它們可能透過 safe API 導致對這些控制代碼的 I/O 操作，則應該是 `unsafe` 的。

### `OwnedFd` 與 `BorrowedFd<'fd>`

`OwnedFd` 和 `BorrowedFd` 都是 `repr(transparent)` 的，內部包含一個 `RawFd` 值，且兩者都可以使用 niche 最佳化，使得 `Option<OwnedFd>` 和 `Option<BorrowedFd<'_>>` 大小相同，並可用於 FFI 宣告中，供 `open`、`read`、`write`、`close` 等函式使用。以這種方式使用時，它們可以確保 I/O 安全性一直延伸到 FFI 邊界。

這些型別也實作了現有的 `AsRawFd`、`IntoRawFd` 和 `FromRawFd` trait，因此它們可以與使用 `RawFd` 型別的現有程式碼互操作。

### `AsFd`、`Into<OwnedFd>` 與 `From<OwnedFd>`

這些型別提供 `as_fd`、`into` 和 `from` 函式，分別類似於 `AsRawFd::as_raw_fd`、`IntoRawFd::into_raw_fd` 和 `FromRawFd::from_raw_fd`。

### 原型實作

以上所有內容都在此處有原型實作：

<https://github.com/sunfishcode/io-lifetimes>

README.md 中有文件連結、範例，以及對提供類似功能的現有 crate 的調查。

## 缺點
[drawbacks]: #drawbacks

使用檔案描述符 API 的 crate，例如 [`nix`] 和 [`mio`]，需要遷移到實作 `AsFd` 的型別，或將此類函式改為 unsafe。

使用 `AsRawFd` 或 `IntoRawFd` 來接受「任何類檔案型別」或「任何類 socket 型別」的 crate，例如 [`socket2`] 的 [`SockRef::from`]，需要改用 `AsFd` 或 `Into<OwnedFd>`，或將這些函式改為 unsafe。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

### 關於「unsafe 僅用於記憶體安全」

Rust 歷史上劃定了一條界線，聲明 `unsafe` 只用於記憶體安全。一個著名的例子是 [`std::mem::forget`]，它曾經是 `unsafe` 的，後來被[改為 safe][changed to safe]。該結論指出 unsafe 只應用於記憶體安全，認為 unsafe 不應用於「腳槍」或作為「應避免使用」API 的「一般性威懾」。

記憶體安全之所以被提升到高於其他程式設計風險的地位，是因為它不僅僅是避免意外行為，而是避免無法界定一段程式碼可能做什麼的情況。

I/O 安全性也屬於此類別，原因有二：

 - 在安全包裝 `mmap` 的情況下（在具有特定平台 OS API 使其在其他方面可以安全使用的平台上），I/O 安全性錯誤可能導致記憶體安全錯誤。

 - I/O 安全性錯誤也意味著一段程式碼可以讀取、寫入或刪除程式其他部分使用的資料，而無需命名它們或取得對它們的參考。若不知道連結到程式中的所有其他 crate 的實作細節，就無法界定一個 crate 能做什麼。

原始控制代碼很像指向獨立位址空間的原始指標；它們可以懸空或以偽造的方式計算。I/O 安全性類似於記憶體安全；兩者都防止超距作用，而在兩者中，所有權都是健全抽象的主要基礎，因此使用類似的安全概念是很自然的。

[`std::mem::forget` being safe]: https://doc.rust-lang.org/std/mem/fn.forget.html
[changed to safe]: https://rust-lang.github.io/rfcs/1066-safe-mem-forget.html

### I/O 控制代碼作為純資料

主要的替代方案是將原始控制代碼視為純資料，沒有 I/O 安全性的概念，也沒有與作業系統資源生命週期的固有關係。至少在類 Unix 平台上，這永遠不會導致記憶體不安全或未定義行為。

然而，大多數 Rust 程式碼不直接與原始控制代碼互動。這本身就是好事，獨立於本 RFC，因為資源最終確實有生命週期，所以大多數 Rust 程式碼總是會更適合使用自動管理這些生命週期的高階型別，這些型別在許多其他方面也提供更好的人體工學。因此，純資料方案最多只能讓原始控制代碼在相對不常見的使用場景中稍微更好用。這將是一個小小的好處，甚至可能是一個缺點，如果它最終鼓勵人們在不需要的時候編寫與原始控制代碼互動的程式碼。

純資料方案也不需要在任何 crate 中進行程式碼變更。I/O 安全方案將需要在 [`socket2`]、[`nix`] 和 [`mio`] 等具有涉及 [`AsRawFd`] 和 [`RawFd`] 的 API 的 crate 中進行變更，但這些變更可以在整個生態系統中逐步進行，而非一次到位。

### `IoSafe` trait（及其前身 `OwnsRaw`）

本 RFC 的早期版本提出了一個 `IoSafe` trait，旨在作為最小侵入性的修復。RFC 過程中的回饋促使了一組新型別和 trait 的發展。這具有更大的 API 表面積，設計和審查需要更多工作。而且隨著時間推移，它需要在 crate 生態系統中進行更廣泛的變更。然而，初步跡象表明，新的型別和 trait 更容易理解，也更容易且更安全地使用，因此是長期更好的基礎。

`IoSafe` 的早期版本稱為 `OwnsRaw`。很難為這個 trait 找到一個準確描述其功能的名稱，而這可以說是它不是正確 trait 的跡象之一。

## 先前技術
[prior-art]: #prior-art

大多數記憶體安全的程式語言都有圍繞原始控制代碼的安全抽象。最常見的做法是完全避免暴露原始控制代碼，例如 [C#]、[Java] 和其他語言。讓透過給定原始控制代碼執行 I/O 成為 `unsafe`，將使 safe Rust 擁有與這些語言實際提供的相同保證。

在 crates.io 上有幾個 crate 提供擁有和借用的檔案描述符包裝。[io-lifetimes README.md 的先前技術章節]詳細描述了這些 crate，以及 io-lifetimes 與這些現有 crate 的相似之處和差異。在高層次上，這些現有 crate 共享 io-lifetimes 使用的相同基本概念。所有這些都建立在 Rust 的生命週期和所有權概念之上，並確認這些概念非常適合這個問題。

Android 有特殊的 API 用於偵測不當的 `close`；詳情請參閱 rust-lang/rust#74860。這些 API 的動機也適用於此處的 I/O 安全性。Android 的特殊 API 使用動態檢查，使其能夠跨原始碼語言邊界強制執行規則。此處提出的 I/O 安全型別和 trait 僅旨在 Rust 程式碼內強制執行規則，因此能夠使用 Rust 的型別系統在編譯時而非執行時強制執行規則。

[io-lifetimes README.md 的先前技術章節]: https://github.com/sunfishcode/io-lifetimes#prior-art
[C#]: https://docs.microsoft.com/en-us/dotnet/api/system.io.file?view=net-5.0
[Java]: https://docs.oracle.com/javase/7/docs/api/java/io/File.html?is-external=true

## 未解決問題
[unresolved-questions]: #unresolved-questions

### 形式化所有權

本 RFC 未定義原始控制代碼所有權和生命週期的形式模型。本 RFC 中關於原始控制代碼的規則對其身份的定義是模糊的。如果控制代碼只是一個整數型別，那麼資源生命週期與控制代碼關聯意味著什麼？具有相同值的所有整數型別是否共享該關聯？

Rust [參考文件][reference]以 [LLVM 的指標別名規則]來定義記憶體的未定義行為；I/O 也可以想像需要類似的控制代碼別名規則概念。這對於目前的實際需求似乎並非必要，但將來可以進一步探索。

[reference]: https://doc.rust-lang.org/reference/behavior-considered-undefined.html

## 未來可能性
[future-possibilities]: #future-possibilities

一些可以在本 RFC 基礎上發展的未來構想包括：

 - Clippy lint 警告常見的 I/O 不安全模式。

 - 原始控制代碼的形式所有權模型。甚至可以想像擴展 Miri 來捕捉「關閉後使用」和「使用偽造計算的控制代碼」的錯誤。

 - 建立在以下事實之上的 Rust 細粒度基於能力的安全模型：有了這個新保證，原始控制代碼的高階包裝在 safe Rust 中是不可偽造的。

 - 有一些便利功能可以為實作 `AsFd`、`Into<OwnedFd>` 和/或 `From<OwnedFd>` 的型別實作：
     - 一個 `from_into_fd` 函式，接受一個 `Into<OwnedFd>` 並將其轉換為 `From<OwnedFd>`，讓使用者能夠在一個步驟中完成這個常見的操作序列。
     - 一個 `as_filelike_view::<T>()` 函式回傳一個 `View`，其中包含從所含檔案描述符建構的 T 的暫時實例，讓使用者將原始檔案描述符「視為」`File`、`TcpStream` 等。

 - 簡單使用場景的可攜性。這個領域的可攜性並不容易，因為 Windows 有兩種不同的控制代碼型別，而 Unix 只有一種。然而，某些使用場景可以類似地對待 `AsFd` 和 `AsHandle`，而其他一些使用場景可以類似地對待 `AsFd` 和 `AsSocket`。在這兩種情況下，簡單的 `Filelike` 和 `Socketlike` 抽象可以讓以這種方式運作的程式碼在 Unix 和 Windows 上是泛型的。

   類似的可攜性抽象可以套用到 `From<OwnedFd>` 和 `Into<OwnedFd>`。

## 致謝
[thanks]: #thanks

感謝 Ralf Jung（[@RalfJung]）引導我對這個主題達到目前的理解，鼓勵並審閱本 RFC 的草稿，以及耐心地回答我的許多問題！

[@RalfJung]: https://github.com/RalfJung
[`File`]: https://doc.rust-lang.org/stable/std/fs/struct.File.html
[`TcpStream`]: https://doc.rust-lang.org/stable/std/net/struct.TcpStream.html
[`FromRawFd`]: https://doc.rust-lang.org/stable/std/os/fd/trait.FromRawFd.html
[`FromRawHandle`]: https://doc.rust-lang.org/stable/std/os/windows/io/trait.FromRawHandle.html
[`FromRawSocket`]: https://doc.rust-lang.org/stable/std/os/windows/io/trait.FromRawSocket.html
[`AsRawFd`]: https://doc.rust-lang.org/stable/std/os/fd/trait.AsRawFd.html
[`AsRawHandle`]: https://doc.rust-lang.org/stable/std/os/windows/io/trait.AsRawHandle.html
[`AsRawSocket`]: https://doc.rust-lang.org/stable/std/os/windows/io/trait.AsRawSocket.html
[`IntoRawFd`]: https://doc.rust-lang.org/stable/std/os/fd/trait.IntoRawFd.html
[`IntoRawHandle`]: https://doc.rust-lang.org/stable/std/os/windows/io/trait.IntoRawHandle.html
[`IntoRawSocket`]: https://doc.rust-lang.org/stable/std/os/windows/io/trait.IntoRawSocket.html
[`RawFd`]: https://doc.rust-lang.org/stable/std/os/fd/type.RawFd.html
[`RawHandle`]: https://doc.rust-lang.org/stable/std/os/windows/io/type.RawHandle.html
[`RawSocket`]: https://doc.rust-lang.org/stable/std/os/windows/io/type.RawSocket.html
[`AsRawFd::as_raw_fd`]: https://doc.rust-lang.org/stable/std/os/fd/trait.AsRawFd.html#tymethod.as_raw_fd
[`FromRawFd::from_raw_fd`]: https://doc.rust-lang.org/stable/std/os/fd/trait.FromRawFd.html#tymethod.from_raw_fd
[`from_raw_fd`]: https://doc.rust-lang.org/stable/std/os/fd/trait.FromRawFd.html#tymethod.from_raw_fd
[`from_raw_handle`]: https://doc.rust-lang.org/stable/std/os/windows/io/trait.FromRawHandle.html#tymethod.from_raw_handle
[`from_raw_socket`]: https://doc.rust-lang.org/stable/std/os/windows/io/trait.FromRawSocket.html#tymethod.from_raw_socket
[`std::mem::forget`]: https://doc.rust-lang.org/stable/std/mem/fn.forget.html
[`SockRef::from`]: https://docs.rs/socket2/0.4.0/socket2/struct.SockRef.html#method.from
[`unsafe_io::OwnsRaw`]: https://docs.rs/unsafe-io/0.6.2/unsafe_io/trait.OwnsRaw.html
[LLVM 的指標別名規則]: http://llvm.org/docs/LangRef.html#pointer-aliasing-rules
[`nix`]: https://crates.io/crates/nix
[`mio`]: https://crates.io/crates/mio
[`socket2`]: https://crates.io/crates/socket2
[`unsafe-io`]: https://crates.io/crates/unsafe-io
[`posish`]: https://crates.io/crates/posish
[rust-lang/rust#76969]: https://github.com/rust-lang/rust/pull/76969
[`memfd_create`]: https://man7.org/linux/man-pages/man2/memfd_create.2.html
