> 本文為 [RFC 0474](https://rust-lang.github.io/rfcs/0474-path-reform.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- 開始日期：2014-11-12
- RFC PR：[rust-lang/rfcs#474](https://github.com/rust-lang/rfcs/pull/474)
- Rust Issue：[rust-lang/rust#20034](https://github.com/rust-lang/rust/issues/20034)

## 摘要

本 RFC 改革 `std::path` 模組的設計，為 API 穩定化做準備。路徑 API 必須處理許多相互競爭的需求，目前的設計已處理了其中許多，但仍存在下文「動機」中列出的一些重大問題。本 RFC 提出一個大致以現有 API 為藍本的重新設計，在維持現有設計優勢的同時解決這些問題。

## 動機

設計路徑抽象出乎意料地困難。路徑在不同平台上的運作方式截然不同，因此提供跨平台抽象具有挑戰性。在某些平台上，路徑不要求為 Unicode，這對 Rust API 造成了人因工程和語意上的困難。如果同時還要提供高效的路徑操作（例如不需要額外的複製），這些困難會進一步加劇。當然，API 還應該易於使用且令人愉快。

目前的 `std::path` 模組在平衡這些設計約束方面做了很大的努力，但隨著時間的推移，出現了一些關鍵的不足之處。

### 語意問題

最重要的是，目前的 `std::path` 模組對路徑做了一些語意上的假設，而這些假設已被證明是不正確的。

#### 正規化

`std::path` 中的路徑始終會被*正規化*，這意味著 `a/../b` 會被視為 `b`（以及其他情況）。不幸的是，這種正規化在存在符號連結時會改變路徑的含義：如果 `a` 是一個符號連結，那麼相對路徑 `a/../b` 和 `b` 可能指向完全不同的位置。詳情請參見[此 issue](https://github.com/rust-lang/rust/issues/14028)。

因此，大多數路徑程式庫*不*會對路徑進行完整的正規化，儘管它們可能會將 `a/./b` 這類路徑正規化為 `a/b`。取而代之的是，它們提供 (1) 可選的正規化方法，以及 (2) 根據底層檔案系統內容進行正規化的方法。

由於我們目前的正規化方案可能會悄無聲息地錯誤改變路徑的含義，因此需要加以修改。

#### Unicode 與 Windows

在最初的 `std::path` 設計中，假設 Windows 上的所有路徑都是 Unicode。然而，[事實證明](https://github.com/rust-lang/rust/issues/12056) Windows 的檔案系統 API 實際上使用 [UCS-2](http://en.wikipedia.org/wiki/UTF-16)，這大致意味著它們接受任意的 `u16` 值序列，但在有效時會將其解釋為 UTF-16。

目前的 `std::path` 實作建立在「Windows 路徑可以表示為 Rust 字串切片」的假設之上，需要進行大幅修訂。

### 人因工程問題

由於路徑通常不是 Unicode，`std::path` 模組無法依賴內部的字串或字串切片表示。這反過來為 `dirname` 等旨在提取路徑子元件的方法帶來了麻煩——它應該回傳什麼？

基本上有三種可能的選項，而今天的 `std::path` 模組選擇了*全部*：

* 產出位元組序列：`dirname` 產出 `&[u8]`
* 產出字串切片，考慮潛在的非 UTF-8 值：`dirname_str` 產出 `Option<&str>`
* 產出另一個路徑：`dir_path` 產出 `Path`

這種冗餘存在於大多數分解方法中。值得慶幸的是，一般而言，路徑方法會消費 `BytesContainer` 值，因此可以使用 `&[u8]` 變體但繼續使用其他路徑方法。但一般來說 `&[u8]` 值的使用體驗並不好，而且方法數量的膨脹使得模組比預期的更加（表面上）複雜。

你可能會傾向於只提供第三個選項，但 `Path` 值是*擁有的*且*可變的*，所以這意味著每次分解操作都需要克隆。對於像 Cargo 這樣大量使用路徑的應用程式來說，這將是一種不幸的（且看似不必要的）開銷。

### 組織問題

最後，`std::path` 模組呈現了一個相當複雜的 API 組織方式：

* `Path` 型別是平台特定路徑型別的直接別名。
* `GenericPath` 特徵提供了兩個平台上預期的大部分通用 API。
* `GenericPathUnsafe` 特徵出於效能原因提供了一些 unsafe/unchecked 函式。
* `posix` 和 `windows` 子模組提供了它們自己的 `Path` 型別和一些平台特定功能（特別是 `windows` 提供了對磁碟區和以 `\\?\` 為前綴的「逐字」路徑的支援）

此組織方式需要更新以符合當前慣例，並在可能的情況下加以簡化。

值得注意的一點是：使用目前的組織方式，可以處理非本機路徑，這對於互操作有時很有用。新設計應保留此功能。

## 詳細設計

注意：此設計受到
[Boost filesystem 程式庫](www.boost.org/doc/libs/1_57_0/libs/filesystem/doc/reference.html)
以及 [Scheme48](http://s48.org/1.8/manual/manual-Z-H-6.html#node_sec_5.15) 和
[Racket](http://plt.eecs.northwestern.edu/snapshots/current/doc/reference/windowspaths.html#%28part._windowspathrep%29)
在 Windows 上處理編碼問題的方式影響。

### 概覽

基本設計使用 DST 來遵循與 `Vec<T>/[T]` 和 `String/str` 相同的模式：有一個用於擁有的、可變路徑的 `PathBuf` 型別和一個用於切片的未定大小的 `Path` 型別。各種用於提取路徑元件的「分解」方法都回傳切片，而 `PathBuf` 本身會 deref 為 `Path`。

結果是一個既高效又符合人因工程的 API：分解路徑時無需分配/複製，但也無需提供多種方法變體來提取位元組或 Unicode 字串。例如，`Path` 切片型別提供了一個*單一*方法來轉換為 `str` 切片（在適用時）。

此設計的一個關鍵面向是完全沒有對路徑進行內部正規化。除了解決符號連結問題外，這個選擇對 API 的其餘部分也有有用的影響，如下所述。

提議的 API 處理了上述其他問題，並使模組符合當前的 Rust 模式和慣例。這些細節將在初步了解核心 API 之後進行討論。

### 跨平台 API

新的 `std::path` 提供的核心跨平台 API 如下：

```rust
// A sized, owned type akin to String:
pub struct PathBuf { .. }

// An unsized slice type akin to str:
pub struct Path { .. }

// Some ergonomics and generics, following the pattern in String/str and Vec<T>/[T]
impl Deref<Path> for PathBuf { ... }
impl BorrowFrom<PathBuf> for Path { ... }

// A replacement for BytesContainer; used to cut down on explicit coercions
pub trait AsPath for Sized? {
    fn as_path(&self) -> &Path;
}

impl<Sized? P> PathBuf where P: AsPath {
    pub fn new<T: IntoString>(path: T) -> PathBuf;

    pub fn push(&mut self, path: &P);
    pub fn pop(&mut self) -> bool;

    pub fn set_file_name(&mut self, file_name: &P);
    pub fn set_extension(&mut self, extension: &P);
}

// These will ultimately replace the need for `push_many`
impl<Sized? P> FromIterator<P> for PathBuf where P: AsPath { .. }
impl<Sized? P> Extend<P> for PathBuf where P: AsPath { .. }

impl<Sized? P> Path where P: AsPath {
    pub fn new(path: &str) -> &Path;

    pub fn as_str(&self) -> Option<&str>
    pub fn to_str_lossy(&self) -> Cow<String, str>; // Cow will replace MaybeOwned
    pub fn to_owned(&self) -> PathBuf;

    // iterate over the components of a path
    pub fn iter(&self) -> Iter;

    pub fn is_absolute(&self) -> bool;
    pub fn is_relative(&self) -> bool;
    pub fn is_ancestor_of(&self, other: &P) -> bool;

    pub fn path_relative_from(&self, base: &P) -> Option<PathBuf>;
    pub fn starts_with(&self, base: &P) -> bool;
    pub fn ends_with(&self, child: &P) -> bool;

    // The "root" part of the path, if absolute
    pub fn root_path(&self) -> Option<&Path>;

    // The "non-root" part of the path
    pub fn relative_path(&self) -> &Path;

    // The "directory" portion of the path
    pub fn dir_path(&self) -> &Path;

    pub fn file_name(&self) -> Option<&Path>;
    pub fn file_stem(&self) -> Option<&Path>;
    pub fn extension(&self) -> Option<&Path>;

    pub fn join(&self, path: &P) -> PathBuf;

    pub fn with_file_name(&self, file_name: &P) -> PathBuf;
    pub fn with_extension(&self, extension: &P) -> PathBuf;
}

pub struct Iter<'a> { .. }

impl<'a> Iterator<&'a Path> for Iter<'a> { .. }

pub const SEP: char = ..
pub const ALT_SEPS: &'static [char] = ..

pub fn is_separator(c: char) -> bool { .. }
```

與今天的 API 有很多重疊之處，這裡保留的方法基本上具有相同的語意。

但此設計也有一些可能令人意外的面向值得說明：

* **為什麼 `PathBuf::new` 接受 `IntoString`？** 它內部需要一個擁有的緩衝區，接受字串意味著保證了 Unicode 輸入，這在所有平台上都可行。（一般而言，假設非 Unicode 路徑最常由*讀取*檔案系統中的路徑產生，而非建立新的路徑。如下文所述，有*平台特定*的方式來建立非 Unicode 路徑。）

* **為什麼沒有 `Path::as_bytes` 方法？** 沒有跨平台的方式可以直接以位元組序列來暴露路徑，因為每個平台都以自己的方式擴展了 Unicode 之外的範圍。特別是，Unix 平台接受任意的 u8 序列，而 Windows 接受任意的 *u16* 序列（兩者都不允許內部的 0）。Windows 提供的 u16 序列沒有標準的位元組編碼方式；本 RFC 提議使用 [WTF-8](http://simonsapin.github.io/wtf-8/)（見下文），但不會暴露這個選擇。

* **內部空值怎麼辦？** 目前各種 Rust 系統 API 在接收到包含內部空值的字串時會 panic，因為雖然這些是有效的 UTF-8，但無法將它們原樣傳送給期望以空值結尾的字串的 C API。這裡的 API 採用相同的方式，在接收到包含內部空值的路徑時會 panic。

* **為什麼 `file_name` 和 `extension` 操作使用 `Path` 而非其他型別？** 特別是，將副檔名視為路徑可能看起來很奇怪。但這樣做可以讓我們不必暴露路徑中使用的各種字元集的平台差異。在實務中，副檔名通常是有效的 Unicode，因此各種與 `str` 之間相互轉換的方法就足夠了。但與路徑一般情況一樣，有平台特定的方式來處理非 Unicode 資料，如下文所述。

* **`push_many` 和相關方法去哪了？** 它們被實作 `FromIterator` 和 `Extend` 所取代，遵循與 `Vec` 型別類似的模式。（這樣做時需要一些工作來保持完整的效率。）

* **`Path::new` 如何運作？** 能夠直接從 `&str` 取得 `&Path`（即不需要分配或其他工作）是表示選擇的關鍵部分，如下所述。

* **`normalize` 方法在哪裡？** 由於路徑型別不再進行內部正規化，顯式請求正規化可能是有用的。這可以透過對路徑 `p` 撰寫 `let normalized: PathBuf = p.iter().collect()` 來完成，因為迭代器會執行一些即時正規化（見下文）。**注意**，此正規化*不*包括移除 `..`，原因在 RFC 開頭已說明。

* **迭代器產出什麼？** 與今天的 `components` 不同，這裡的 `iter` 方法在有 `root_path` 時會從它開始。因此，`a/b/c` 會產出 `a`、`b` 和 `c`，而 `/a/b/c` 會產出 `/`、`a`、`b` 和 `c`。

### 重要的語意規則

路徑 API 被設計為滿足下述的幾個語意規則。**注意這裡的 `==` 是*惰性*正規化的**，將 `./b` 視為 `b`，將 `a//b` 視為 `a/b`；更多細節請參見下一節。

假設 `p` 是某個 `&Path` 且 `dot == Path::new(".")`：

```rust
p == p.join(dot)
p == dot.join(p)

p == p.root_path().unwrap_or(dot)
      .join(p.relative_path())

p.relative_path() == match p.root_path() {
    None => p,
    Some(root) => p.path_relative_from(root).unwrap()
}

p == p.dir_path()
      .join(p.file_name().unwrap_or(dot))

p == p.iter().collect()

p == match p.file_name() {
    None => p,
    Some(name) => p.with_file_name(name)
}

p == match p.extension() {
    None => p,
    Some(ext) => p.with_extension(ext)
}

p == match (p.file_stem(), p.extension()) {
    (Some(stem), Some(ext)) => p.with_file_name(name).with_extension(ext),
    _ => p
}
```

### 表示選擇、Unicode 和正規化

本 RFC 的許多設計取決於一個關鍵屬性：Unix 和 Windows 路徑都可以輕鬆表示為與 UTF-8「相容」的扁平位元組序列。對於 Unix 平台，這很簡單：它們接受任何位元組序列，並且在有效時通常會將位元組序列解釋為 UTF-8。對於 Windows，這種表示涉及一個巧妙的技巧——正式提出為 [WTF-8](http://simonsapin.github.io/wtf-8/)——以 UTF-8 的泛化形式編碼其原生的 UCS-2。本 RFC 不會深入探討該技巧的細節；如果您有興趣，請閱讀 Simon 的精彩文章。

所有這一切的結果是，我們可以統一地將路徑切片表示為新型別的位元組切片，任何 UTF-8 編碼的資料都會在所有平台上「做正確的事」。

此外，由於不進行任何內部的、預先的正規化，可以提供一個從 `&str` 到 `&Path` 的 `Path::new`，無需中間分配或驗證。在您使用 Rust 字串來建構路徑的常見情況下，開銷為零。這也意味著 `Path::new(some_str).as_str = Some(some_str)`。

此選擇的主要缺點是，某些路徑功能必須處理非正規化的路徑。因此，例如，迭代器必須跳過 `.` 路徑元件（除非它是整個路徑），`pop` 等方法也是如此。一般而言，產出新路徑切片的方法預期表現得如同：

* `./b` 就是 `b`
* `a//b` 就是 `a/b`

路徑之間的比較也應該表現得如同路徑已經以這種方式正規化過一樣。

### 組織方式和平台特定 API

最後，提議的 API 組織為 `std::path`，包含 `unix` 和 `windows` 子模組，與今天相同。然而，不再有 `GenericPath` 或 `GenericPathUnsafe`；取而代之的是，上述 API 被實作為 `unix` 或 `windows` 子模組（基於 `#[cfg]`）所提供的路徑實作的簡單封裝。換言之：

* `std::path::windows::Path` 處理 Windows 風格的路徑
* `std::path::unix::Path` 處理 Unix 風格的路徑
* `std::path::Path` 是當前平台路徑實作的薄新型別封裝

此組織方式使得可以透過使用適當的子模組來操作外部路徑。

此外，每個子模組定義了一些擴展特徵，如下所述，以與其路徑變體相關的功能補充路徑 API。

但如果您正在編寫平台特定的應用程式並希望直接在 `std::path::Path` 上使用擴展功能呢？在這種情況下，您可以根據您的平台透過 `os::unix` 或 `os::windows` 匯入適當的擴展特徵。這是一種新的通用策略的一部分，透過從 `os::some_platform` 匯入來明確「選擇加入」平台特定功能（其中 `some_platform` 子模組僅在該平台上可用）。

#### Unix

在 Unix 平台上，唯一的額外功能是讓您直接使用各種路徑型別的底層位元組表示：

```rust
pub trait UnixPathBufExt {
    fn from_vec(path: Vec<u8>) -> Self;
    fn into_vec(self) -> Vec<u8>;
}

pub trait UnixPathExt {
    fn from_bytes(path: &[u8]) -> &Self;
    fn as_bytes(&self) -> &[u8];
}
```

這是可以接受的，因為該平台支援任意位元組序列（通常被解釋為 UTF-8）。

#### Windows

在 Windows 上，額外的 API 允許您與 UCS-2（大致上是任意的 `u16` 序列，在適用時被解釋為 UTF-16）進行相互轉換；由於「UCS-2」這個名稱沒有明確的含義，這些 API 使用 `u16_slice` 並將被仔細地文件化。它們還提供了今天的路徑模組所支援的其餘 Windows 特定路徑分解功能。

```rust
pub trait WindowsPathBufExt {
    fn from_u16_slice(path: &[u16]) -> Self;
    fn make_non_verbatim(&mut self) -> bool;
}

pub trait WindowsPathExt {
    fn is_cwd_relative(&self) -> bool;
    fn is_vol_relative(&self) -> bool;
    fn is_verbatim(&self) -> bool;
    fn prefix(&self) -> PathPrefix;
    fn to_u16_slice(&self) -> Vec<u16>;
}

enum PathPrefix<'a> {
    Verbatim(&'a Path),
    VerbatimUNC(&'a Path, &'a Path),
    VerbatimDisk(&'a Path),
    DeviceNS(&'a Path),
    UNC(&'a Path, &'a Path),
    Disk(&'a Path),
}
```

## 缺點

DST/切片方式在概念上比今天的 API 更為複雜，但在實務中似乎能產出更精簡的 API 表面。

## 替代方案

由於已知的語意問題，保留目前的路徑實作實際上不是一個選項。如上所述，支援 UCS-2 也意味著目前 API 中的各種位元組切片方法是站不住腳的，因此 API 也需要改變。

提議的 API 的主要替代方案可能是*不*使用 DST/切片，而是在所有地方使用擁有的路徑（可能同時對 `.` 進行一些正規化）。雖然由此產生的 API 在某些方面會更簡單，但對於常見操作來說效率也會大幅降低。

## 未解決的問題

目前尚不清楚如何最好地將 [WTF-8 實作](https://github.com/SimonSapin/rust-wtf8)（或要納入多少）整合到 `libstd` 中。

長期以來一直有關於路徑是否應該實作 `Show` 的爭論，因為它們可能包含非 UTF-8 資料。本 RFC 不對此表態（API 可能會包含類似今天的 `display` 適配器之類的東西），但後續的 RFC 將更全面地解決這個問題。
