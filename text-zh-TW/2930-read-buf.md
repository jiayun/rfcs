> 本文為 [RFC 2930](https://rust-lang.github.io/rfcs/2930-read-buf.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: read_buf
- Start Date: 2020/05/18
- RFC PR: [rust-lang/rfcs#2930](https://github.com/rust-lang/rfcs/pull/2930)
- Rust Issue: [rust-lang/rust#78485](https://github.com/rust-lang/rust/issues/78485)

## 摘要
[summary]: #summary

`Read` trait 目前的設計並不理想，因為傳遞給各方法的緩衝區（buffer）必須事先初始化，即便其內容馬上就會被覆寫。本 RFC 提出一套介面，讓 `Read` 型別的實作者與使用者能夠健全、安全地操作未初始化的緩衝區。

## 動機
[motivation]: #motivation

### 背景
[motivation-background]: #motivation-background

`Read` trait 的核心如下：

```rust
pub trait Read {
    /// Reads data into `buf`, returning the number of bytes written.
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize>;
}
```

使用 reader 的程式碼需要建立傳給 `read` 的緩衝區；最簡單的做法大致如下：

```rust
let mut buf = [0; 1024];
let nread = reader.read(&mut buf)?;
process_data(&buf[..nread]);
```

然而，這種做法並不理想，因為將緩衝區歸零的工作是白費的。reader 終究會覆寫我們使用的那段緩衝區。理想情況下，我們完全不需要執行任何初始化：

```rust
let mut buf: [u8; 1024] = unsafe { MaybeUninit::uninit().assume_init() };
let nread = reader.read(&mut buf)?;
process_data(&buf[..nread]);
```

然而，對未初始化整數陣列呼叫 `assume_init()` 是否合法，[目前仍有爭議](https://github.com/rust-lang/unsafe-code-guidelines/issues/71)。無論如何，在處理任意 reader 時，這樣做絕對是不健全（unsound）的。`Read` trait 並非 `unsafe`，因此使用某個實作的健全性不能依賴於實作的「合理性」。實作可能會讀取緩衝區的內容，或回傳錯誤的已讀位元組數：

```rust
struct BrokenReader;

impl Read for BrokenReader {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        Ok(buf.len())
    }
}

struct BrokenReader2;

impl Read for BrokenReader2 {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        if buf[0] == 0 {
            buf[0] = 1;
        } else {
            buf[0] = 2;
        }

        Ok(1)
    }
}
```

在上述任一情況下，呼叫 `process_data` 時都會存取到未初始化的記憶體。未初始化記憶體是個危險（且常被誤解）的存在。未初始化記憶體並非擁有*任意*值，而是擁有*未定義*值。未定義值很快就會演變為未定義行為。請參閱 [Ralf 的部落格文章](https://www.ralfj.de/blog/2019/07/14/uninit.html)以獲得更深入的討論。

### 但未定義值究竟有多危險？
[motivation-badness]: #motivation-badness

未定義值在實際使用中真的*那麼*糟嗎？來看一個嘗試對 reader 使用未初始化緩衝區的函式：

```rust
fn unsound_read_u32_be<R>(r: &mut R) -> io::Result<u32>
where
    R: Read,
{
    let mut buf: [u8; 4] = unsafe { MaybeUninit::uninit().assume_init() };
    r.read_exact(&mut buf)?;
    Ok(u32::from_be_bytes(buf))
}
```

再來看看嘗試使用 `unsound_read_u32_be` 的這個函式：

```rust
pub fn blammo() -> NonZeroU32 {
    let n = unsound_read_u32_be(&mut BrokenReader).unwrap();
    NonZeroU32::new(n).unwrap_or(NonZeroU32::new(1).unwrap())
}
```

它顯然只能回傳非零值，但若以 rustc 1.42.0 針對 x86_64-unknown-linux-gnu 目標編譯，這個函式[會被編譯成這樣](https://rust.godbolt.org/z/Y9rL-5)：

```asm
example::blammo:
        ret
```

這表示它將回傳 `%rax` 暫存器中碰巧存在的任意數字。那個數字很可能是 0，進而違反 `NonZeroU32` 的不變式（invariant），任何呼叫 `blammo` 的上層程式碼都會遇到麻煩。由於 `unsound_read_u32_be` 回傳的值是未定義的，編譯器完全移除了對 0 的檢查！

我們希望能在安全程式碼中，利用避免緩衝區初始化所帶來的效能提升，同時不觸發未定義行為。

### 為何不直接初始化？
[motivation-why]: #motivation-why

如果使用未初始化緩衝區有這些風險，我們為何還要費心去做？標準函式庫及生態系中處理 IO 的程式碼今天就已經在使用未初始化緩衝區了，因為這樣做有具體且顯著的效能提升：

* [標準函式庫早在 2015 年就測量到](https://github.com/rust-lang/rust/pull/26950)效能基準測試提升了 7%。
* [hyper HTTP 函式庫測量到](https://github.com/tokio-rs/tokio/pull/1744#issuecomment-554543881)效能基準測試有顯著提升。
* [Quinn QUIC 函式庫測量到](https://github.com/tokio-rs/tokio/pull/1744#issuecomment-553501198)效能基準測試提升了 0.2% 到 2.45%。

鑑於生態系已發現使用未初始化緩衝區的重要性足以值得付出代價，標準函式庫應提供更健全的框架來處理這個問題。

此外，使用普通的已初始化緩衝區有時會比使用未初始化緩衝區*更加複雜*！2015 年時，標準函式庫的 `Read::read_to_end` 實作被發現由於對緩衝區大小的管理不夠謹慎而極度低效，正是因為需要進行初始化。[這個修復](https://github.com/rust-lang/rust/pull/23820)讓小資料量讀取的效能提升了超過 4,000 倍！如果緩衝區不需要初始化，簡單的實作就已足夠。

## 指引層級說明
[guide-level-explanation]: #guide-level-explanation

`ReadBuf` 型別管理一個*逐步初始化*的位元組緩衝區。它主要用於在操作實作 `Read` trait 的型別時，避免緩衝區初始化的額外開銷。它包裝一個可能未初始化的位元組緩衝區，並追蹤緩衝區中已初始化的部分以及已填入資料的部分。追蹤已初始化位元組的集合，使初始化成本即便在迴圈中重複使用緩衝區時也只需支付一次。

以下是使用 `ReadBuf` 操作 reader 的小範例：

```rust
// The base level buffer uses the `MaybeUninit` type to avoid having to initialize the whole 8kb of memory up-front.
let mut buf = [MaybeUninit::<u8>::uninit(); 8192];

// We then wrap that in a `ReadBuf` to track the state of the buffer.
let mut buf = ReadBuf::uninit(&mut buf);

loop {
    // Read some data into the buffer.
    some_reader.read_buf(&mut buf)?;

    // If nothing was written into the buffer, we're at EOF.
    if buf.filled().is_empty() {
        break;
    }

    // Otherwise, process the data.
    process_data(buf.filled());

    // And then clear the buffer out so we can read into it again. This just resets the amount of filled data to 0,
    // but preserves the memory of how much of the buffer has been initialized.
    buf.clear();
}
```

重要的是，我們必須在迴圈外建立 `ReadBuf`。若改為在每次迴圈迭代中建立，就無法保留已初始化程度的資訊。

在實作 `Read` 時，作者可以選擇完全安全的介面（暴露已初始化的緩衝區），或使用 `unsafe` 介面直接操作未初始化緩衝區以獲得更高效能。

安全的 `Read` 實作：

```rust
impl Read for MyReader {
    fn read_buf(&mut self, buf: &mut ReadBuf<'_>) -> io::Result<()> {
        // Get access to the unwritten part of the buffer, making sure it has been fully initialized. Since `ReadBuf`
        // tracks the initialization state of the buffer, this is "free" after the first time it's called.
        let unfilled: &mut [u8] = buf.initialize_unfilled();

        // Fill the whole buffer with some nonsense.
        for (i, byte) in unfilled.iter_mut().enumerate() {
            *byte = i as u8;
        }

        // And indicate that we've written the whole thing.
        let len = unfilled.len();
        buf.add_filled(len);

        Ok(())
    }
}
```

使用 `unsafe` 的 `Read` 實作：

```rust
impl Read for TcpStream {
    fn read_buf(&mut self, buf: &mut ReadBuf<'_>) -> io::Result<()> {
        unsafe {
            // Get access to the filled part of the buffer, without initializing it. This method is unsafe; we are
            // responsible for ensuring that we don't "de-initialize" portions of it that have previously been
            // initialized.
            let unfilled: &mut [MaybeUninit<u8>] = buf.unfilled_mut();

            // We're just delegating to the libc read function, which returns an `isize`. The return value indicates
            // an error if negative and the number of bytes read otherwise.
            let nread = libc::read(self.fd, unfilled.as_mut_ptr().cast::<libc::c_void>(), unfilled.len());

            if nread < 0 {
                return Err(io::Error::last_os_error());
            }

            let nread = nread as usize;
            // If the read succeeded, tell the buffer that the read-to portion has been initialized. This method is
            // unsafe; we are responsible for ensuring that this portion of the buffer has actually been initialized.
            buf.assume_init(nread);
            // And indicate that we've written the bytes as well. Unlike `assume_initialized`, this method is safe,
            // and asserts that the written portion of the buffer does not advance beyond the initialized portion of
            // the buffer. If we didn't call `assume_init` above, this call could panic.
            buf.add_filled(nread);

            Ok(())
        }
    }
}
```

## 參考層級說明
[reference-level-explanation]: #reference-level-explanation

```rust
/// A wrapper around a byte buffer that is incrementally filled and initialized.
///
/// This type is a sort of "double cursor". It tracks three regions in the buffer: a region at the beginning of the
/// buffer that has been logically filled with data, a region that has been initialized at some point but not yet
/// logically filled, and a region at the end that is fully uninitialized. The filled region is guaranteed to be a
/// subset of the initialized region.
///
/// In summary, the contents of the buffer can be visualized as:
/// ```not_rust
/// [             capacity              ]
/// [ filled |         unfilled         ]
/// [    initialized    | uninitialized ]
/// ```
pub struct ReadBuf<'a> {
    buf: &'a mut [MaybeUninit<u8>],
    filled: usize,
    initialized: usize,
}

impl<'a> ReadBuf<'a> {
    /// Creates a new `ReadBuf` from a fully initialized buffer.
    #[inline]
    pub fn new(buf: &'a mut [u8]) -> ReadBuf<'a> { ... }

    /// Creates a new `ReadBuf` from a fully uninitialized buffer.
    ///
    /// Use `assume_init` if part of the buffer is known to be already inintialized.
    #[inline]
    pub fn uninit(buf: &'a mut [MaybeUninit<u8>]) -> ReadBuf<'a> { ... }

    /// Returns the total capacity of the buffer.
    #[inline]
    pub fn capacity(&self) -> usize { ... }

    /// Returns a shared reference to the filled portion of the buffer.
    #[inline]
    pub fn filled(&self) -> &[u8] { ... }

    /// Returns a mutable reference to the filled portion of the buffer.
    #[inline]
    pub fn filled_mut(&mut self) -> &mut [u8] { ... }

    /// Returns a shared reference to the initialized portion of the buffer.
    ///
    /// This includes the filled portion.
    #[inline]
    pub fn initialized(&self) -> &[u8] { ... }

    /// Returns a mutable reference to the initialized portion of the buffer.
    ///
    /// This includes the filled portion.
    #[inline]
    pub fn initialized_mut(&mut self) -> &mut [u8] { ... }

    /// Returns a mutable reference to the unfilled part of the buffer without ensuring that it has been fully
    /// initialized.
    ///
    /// # Safety
    ///
    /// The caller must not de-initialize portions of the buffer that have already been initialized.
    #[inline]
    pub unsafe fn unfilled_mut(&mut self) -> &mut [MaybeUninit<u8>] { ... }

    /// Returns a mutable reference to the unfilled part of the buffer, ensuring it is fully initialized.
    ///
    /// Since `ReadBuf` tracks the region of the buffer that has been initialized, this is effectively "free" after
    /// the first use.
    #[inline]
    pub fn initialize_unfilled(&mut self) -> &mut [u8] { ... }

    /// Returns a mutable reference to the first `n` bytes of the unfilled part of the buffer, ensuring it is
    /// fully initialized.
    ///
    /// # Panics
    ///
    /// Panics if `self.remaining()` is less than `n`.
    #[inline]
    pub fn initialize_unfilled_to(&mut self, n: usize) -> &mut [u8] { ... }

    /// Returns the number of bytes at the end of the slice that have not yet been filled.
    #[inline]
    pub fn remaining(&self) -> usize { ... }

    /// Clears the buffer, resetting the filled region to empty.
    ///
    /// The number of initialized bytes is not changed, and the contents of the buffer are not modified.
    #[inline]
    pub fn clear(&mut self) { ... }

    /// Increases the size of the filled region of the buffer.
    ///
    /// The number of initialized bytes is not changed.
    ///
    /// # Panics
    ///
    /// Panics if the filled region of the buffer would become larger than the initialized region.
    #[inline]
    pub fn add_filled(&mut self, n: usize) { ... }

    /// Sets the size of the filled region of the buffer.
    ///
    /// The number of initialized bytes is not changed.
    ///
    /// Note that this can be used to *shrink* the filled region of the buffer in addition to growing it (for
    /// example, by a `Read` implementation that compresses data in-place).
    ///
    /// # Panics
    ///
    /// Panics if the filled region of the buffer would become larger than the initialized region.
    #[inline]
    pub fn set_filled(&mut self, n: usize) { ... }

    /// Asserts that the first `n` unfilled bytes of the buffer are initialized.
    ///
    /// `ReadBuf` assumes that bytes are never de-initialized, so this method does nothing when called with fewer
    /// bytes than are already known to be initialized.
    ///
    /// # Safety
    ///
    /// The caller must ensure that the first `n` unfilled bytes of the buffer have already been initialized.
    #[inline]
    pub unsafe fn assume_init(&mut self, n: usize) { ... }

    /// Appends data to the buffer, advancing the written position and possibly also the initialized position.
    ///
    /// # Panics
    ///
    /// Panics if `self.remaining()` is less than `buf.len()`.
    #[inline]
    pub fn append(&mut self, buf: &[u8]) { ... }
}
```

`Read` trait 在部分方法中使用此型別：

```rust
pub trait Read {
    /// Pull some bytes from this source into the specified buffer.
    ///
    /// This is equivalent to the `read` method, except that it is passed a `ReadBuf` rather than `[u8]` to allow use
    /// with uninitialized buffers. The new data will be appended to any existing contents of `buf`.
    ///
    /// The default implementation delegates to `read`.
    fn read_buf(&mut self, buf: &mut ReadBuf<'_>) -> io::Result<()> {
        let n = self.read(buf.initialize_unfilled())?;
        buf.add_filled(n);
        Ok(())
    }

    ...
}
```

`ReadBuf` 型別包裝一個可能已初始化的位元組緩衝區，並追蹤其中已初始化的程度。這項追蹤至關重要，因為它避免了對已初始化部分的重複初始化。此外，它還提供了一項保證：緩衝區中已初始化的部分*確實已被初始化*！`MaybeUninit` 有個微妙之處，就是你可以對值進行「反初始化」（de-initialize），而這個 API 正是防止這種情況發生。

它還額外追蹤直接讀入緩衝區的資料量，使得操作 `Read` 實作的程式碼可以保證：reader 宣稱已寫入的緩衝區區域，至少已被最低限度地初始化。回想動機章節中的 `BrokenReader`，現在一個實作在不撰寫不健全的 `unsafe` 程式碼的情況下，最多只能做到沒有將有用資料寫入緩衝區。使用 `BrokenReader` 的程式碼可能看到錯誤資料，但這些錯誤資料至少已有明確的內容了！

請注意，`read` 仍然是 `Read` trait 的必要方法。它可以輕鬆地委派給 `read_buf`：

```rust
impl Read for SomeReader {
    fn read(&mut self, buf: &mut [u8]) -> io::Result<usize> {
        let mut buf = ReadBuf::new(buf);
        self.read_buf(&mut buf)?;
        Ok(buf.filled().len())
    }

    fn read_buf(&mut self, buf: &mut ReadBuf<'_>) -> io::Result<()> {
        ...
    }
}
```

部分 `Read` 的便利方法將會修改以利用 `read_buf`，並會新增一些便利方法：

```rust
pub trait Read {
    /// Read the exact number of bytes required to fill `buf`.
    ///
    /// This is equivalent to the `read_exact` method, except that it is passed a `ReadBuf` rather than `[u8]` to
    /// allow use with uninitialized buffers.
    fn read_buf_exact(&mut self, buf: &mut ReadBuf<'_>) -> io::Result<()> {
        while buf.remaining() > 0 {
            let prev_filled = buf.filled().len();
            match self.read_buf(&mut buf) {
                Ok(()) => {}
                Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
                Err(e) => return Err(e),
            }

            if buf.filled().len() == prev_filled {
                return Err(io::Error::new(io::ErrorKind::UnexpectedEof, "failed to fill buffer"));
            }
        }

        Ok(())
    }

    fn read_to_end(&mut self, buf: &mut Vec<u8>) -> io::Result<usize> {
        let initial_len = buf.len();

        let mut initialized = 0;
        loop {
            if buf.len() == buf.capacity() {
                buf.reserve(32);
            }

            let mut read_buf = ReadBuf::uninit(buf.spare_capacity_mut());
            unsafe {
                read_buf.assume_init(initialized);
            }

            match self.read_buf(&mut read_buf) {
                Ok(()) => {}
                Err(e) if e.kind() = io::ErrorKind::Interrupted => continue,
                Err(e) => return Err(e),
            }

            if read_buf.filled().is_empty() {
                break;
            }

            initialized = read_buf.initialized().len() - read_buf.filled().len();
            let new_len = buf.len() + read_buf.filled().len();
            unsafe {
                buf.set_len(new_len);
            }
        }

        Ok(buf.len() - initial_len)
    }
}

pub fn copy<R, W>(reader: &mut R, writer: &mut W) -> io::Result<u64>
where
    R: Read,
    W: Write,
{
    let mut buf = [MaybeUninit::uninit(); 4096];
    let mut buf = ReadBuf::uninit(&mut buf);
    let mut len = 0;

    loop {
        match reader.read_buf(&mut buf) {
            Ok(()) => {},
            Err(e) if e.kind() == io::ErrorKind::Interrupted => continue,
            Err(e) => return Err(e),
        };

        if buf.filled().is_empty() {
            break;
        }

        len += buf.filled().len() as u64;
        writer.write_all(buf.filled())?;
        buf.clear();
    }

    Ok(len)
}
```

現有的 `std::io::Initializer` 型別與 `Read::initializer` 方法將被移除。

向量化讀取（vectored reads）使用類似的 API：

```rust
/// A possibly-uninitialized version of `IoSliceMut`.
///
/// It is guaranteed to have exactly the same layout and ABI as `IoSliceMut`.
pub struct MaybeUninitIoSliceMut<'a> { ... }

impl<'a> MaybeUninitIoSliceMut<'a> {
    /// Creates a new `MaybeUninitIoSliceMut` from a slice of maybe-uninitialized bytes.
    #[inline]
    pub fn new(buf: &'a mut [MaybeUninit<u8>]) -> MaybeUninitIoSliceMut<'a> { ... }
}

impl<'a> Deref for MaybeUninitIoSliceMut<'a> {
    type Target = [MaybeUninit<u8>];

    ...
}

impl<'a> DerefMut for MaybeUninitIoSliceMut<'a> { ... }


/// A wrapper over a set of incrementally-initialized buffers.
pub struct ReadBufs<'a> { ... }

impl<'a> ReadBufs<'a> {
    /// Creates a new `ReadBufs` from a set of fully initialized buffers.
    #[inline]
    pub fn new(bufs: &'a mut [IoSliceMut<'a>]) -> ReadBufs<'a> { ... }

    /// Creates a new `ReadBufs` from a set of fully uninitialized buffers.
    ///
    /// Use `assume_init` if part of the buffers are known to be already initialized.
    #[inline]
    pub fn uninit(bufs: &'a mut [MaybeUninitIoSliceMut<'a>]) -> ReadBufs<'a> { ... }

    ...
}

pub trait Read {
    /// Pull some bytes from this source into the specified set of buffers.
    ///
    /// This is equivalent to the `read_vectored` method, except that it is passed a `ReadBufs` rather than
    /// `[IoSliceMut]` to allow use with uninitialized buffers. The new data will be appended to any existing contents
    /// of `bufs`.
    ///
    /// The default implementation delegates to `read_vectored`.
    fn read_buf_vectored(&mut self, bufs: &mut ReadBufs<'_>) -> io::Result<()> {
        ...
    }
}
```

## 缺點
[drawbacks]: #drawbacks

這為標準函式庫的核心 trait 之一引入了相當複雜度，並產生一系列幾乎但不完全相同的方法（`read`/`read_buf`、`read_exact`/`read_buf_exact` 等）。基於 `read_buf` 實作 `Read` 的作者還需要額外新增樣板程式碼（boilerplate）來實作 `read`，這一點令人遺憾。

## 理由與替代方案
[rationale-and-alternatives]: #rationale-and-alternatives

任何解決此問題的方案都需要滿足一組限制條件：

1. 必須向下相容。這是顯而易見的。
2. 必須*有效率地*向下相容。不撰寫 `unsafe` 的程式碼不應因新 API 而受到懲罰。例如，在引入這些新 API 之前撰寫的 reader，在開始嘗試使用新 API 時，不應變慢。
3. 必須與 `dyn Read` 相容。Trait 物件在 IO 程式碼中被廣泛使用，因此方案不能依賴單態化（monomorphization）或特化（specialization）。
4. 必須同時支援一般 IO 和向量化 IO（透過 `read_vectored`）。
5. 必須具有可組合性。Reader 非常常見地被嵌套使用（例如 `GzipReader<TlsStream<TcpStream>>`），包裝 reader 應能選擇加入其內部 reader 支援的快速路徑。
6. 想要直接操作未初始化記憶體的 reader，在某個合理的點上，確實需要撰寫 `unsafe` 關鍵字。

本 RFC 涵蓋了提議的解決方案。關於其他選項及選擇此特定方案的詳細理由，請參閱這份 [Dropbox Paper 文章](https://paper.dropbox.com/doc/IO-Buffer-Initialization--Ax97Yz2_GUH23hVjfDf4JhCAAQ-MvytTgjIOTNpJAS6Mvw38)，或我與 [Niko Matsakis 的討論](http://smallcultfollowing.com/babysteps/blog/2020/01/20/async-interview-5-steven-fackler/)。

Dropbox Paper 中的提案與本 RFC 的提案有一個顯著差異：其中 `read_buf` 的定義像 `read` 一樣回傳 `io::Result<usize>`，且 `ReadBuf` 只追蹤已初始化區域而非已寫入區域：

```rust
pub trait Read {
    fn read_buf(&mut self, buf: &mut ReadBuf<'_>) -> io::Result<usize> { ... }
}
```

這有個微妙但重要的缺點。從操作 `Read` 實作的程式碼角度來看，緩衝區的初始化狀態是可信的，但已讀取的位元組數卻不可信！這種可信與不可信資訊混雜的情況，對於操作 reader 的 `unsafe` 程式碼而言是個潛在陷阱。例如，`read_to_end` 需要記得在對 `Vec<u8>` 呼叫 `set_len` 之前，確認已讀取的位元組數不超過已初始化的位元組數。將這部分狀態移入 `ReadBuf` 可以避免此問題，因為 `ReadBuf` 能保證這兩個值保持一致。

`ReadBuf` 的概念並非本質上與 `u8` 緩衝區綁定；它也可以被泛型化為其他值型別，並在其他情境下使用。然而，這樣一個型別的 API 可以在外部 crate 中逐步迭代完善。

## 先前技術
[prior-art]: #prior-art

標準函式庫目前有緩衝區「初始化器」（initializer）的概念。`Read` trait 有個（不穩定的）方法會回傳一個 `Initializer` 物件，它可以接受一個未初始化記憶體的 `&mut [u8]`，並視 reader 的需要對其初始化。之後緩衝區就像平常一樣傳給 `read`。

[`tokio::io::AsyncRead`](https://docs.rs/tokio/0.2.21/tokio/io/trait.AsyncRead.html) trait 採用了類似的做法，提供 `prepare_uninitialized_buffer` 方法，接受一個 `&mut [MaybeUninit<u8>]` 切片，並在必要時對其初始化。

關於這些做法的問題討論，請參閱上方「理由與替代方案」章節中的連結。

## 未解決的問題
[unresolved-questions]: #unresolved-questions

`read_buf` 應該像 `read` 一樣回傳已讀取的位元組數，還是應該由 `ReadBuf` 來追蹤這個資訊？若 `read_buf` 回傳該值，某些操作（例如檢查 EOF）會稍微簡單一些，但對於操作 `Read` 實作的 `unsafe` 程式碼而言，關於哪些資訊可信、哪些不可信的混淆令人擔憂。

## 未來可能性
[future-possibilities]: #future-possibilities

上述 `read_to_end` 實作之所以複雜，部分原因在於需要在讀取迴圈的各次迭代之間，手動追蹤 `Vec<u8>` 的備用容量（spare capacity）中有多少已被初始化。或許可以定義某種抽象來封裝這個邏輯。

使用者不應該被要求手動撰寫一個委派給 `read_buf` 的 `read` 版本。我們應該最終能夠為 `read` 加入預設實作，並要求 `read` 和 `read_buf` 至少需要覆寫其中一個。
