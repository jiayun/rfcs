> 本文為 [RFC 1252](https://rust-lang.github.io/rfcs/1252-open-options.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `expand_open_options`
- Start Date: 2015-08-04
- RFC PR: [rust-lang/rfcs#1252](https://github.com/rust-lang/rfcs/pull/1252)
- Rust Issue: [rust-lang/rust#30014](https://github.com/rust-lang/rust/issues/30014)

## 摘要

說明並擴充開啟檔案的選項。


## 動機

開啟檔案時可傳遞給作業系統的選項，因系統而異。即使選項看似相同或相似，也可能存在意料之外的邊界情況。

本 RFC 嘗試：
- 描述各種作業系統的不同邊界情況與行為。
- 描述 Rust 選項的預期行為與相互作用。
- 修正跨平台的不一致性。
- 建議額外選項以公開更多平台特定的功能。


## 詳細設計

### 存取模式

#### 唯讀
以唯讀方式開啟檔案。


#### 唯寫
以唯寫方式開啟檔案。

若檔案已存在，其內容會被覆寫，但不會截斷。範例：
```
// contents of file before: "aaaaaaaa"
file.write(b"bbbb")
// contents of file after: "bbbbaaaa"
```


#### 讀寫
此模式是唯讀與唯寫的簡單組合。


#### 附加模式
附加模式與唯寫相似，但所有寫入操作都會發生在檔案末尾。此模式在多個行程或執行緒寫入同一個檔案（例如日誌檔）時特別有用。作業系統保證所有寫入都是不可分割的：不會因為其他行程同時寫入而導致資料損毀。但對於寫入資料在檔案中的最終順序，並不提供任何保證。

注意：附加模式在 NFS 檔案系統上遺憾地無法保證不可分割性。

使用附加模式時有一點也許顯而易見：請確保屬於同一批次的所有資料，在一次操作中寫入檔案。這可以透過在傳遞給 `write()` 之前串接字串，或使用緩衝寫入器（搭配足夠大的緩衝區）並在訊息完整時呼叫 `flush()` 來實現。

_實作細節_：在 Windows 上，以附加模式開啟檔案會少設定一個旗標，移除修改現有資料的權限。在 Unix 上，以附加模式開啟檔案會多設定一個旗標，將檔案描述符的狀態設為附加模式。可以說，在 Windows 上寫入是附加的超集，而在 Unix 上附加是寫入的超集。

因此，附加在 Rust 中被視為獨立的存取模式，若指定了 `.append(true)`，則 `.write()` 會被忽略。


#### 讀取附加
對檔案的寫入操作與附加模式完全相同。

讀取則較為複雜，可能需要大量的定位操作。開啟檔案時，讀取位置可能被設在檔案末尾，因此應先定位到開頭。此外，每次寫入後，位置都會被設到檔案末尾。所以寫入前應儲存當前位置，並在寫入後還原。
```
try!(file.seek(SeekFrom::Start(0)));
try!(file.read(&mut buffer));
let pos = try!(file.seek(SeekFrom::Current(0)));
try!(file.write(b"foo"));
try!(file.seek(SeekFrom::Start(pos)));
try!(file.read(&mut buffer));
```

#### 未設定存取模式
即使你沒有讀取或寫入某個檔案的權限，在某些系統上仍可以不設定存取模式（或其等效方式）來開啟它。這在 Windows、Linux（使用旗標 `O_PATH`）和 GNU/Hurd 上均成立。

以此方式開啟的檔案能執行哪些操作，取決於具體系統且屬於利基用途。自 Linux 2.6.39 版本起，這三個作業系統都支援讀取中繼資料，例如檔案大小和時間戳記。

在幾乎所有 Unix 變體上，開啟檔案時若未指定存取模式，會回退為以唯讀方式開啟。這是因為存取旗標傳統上的定義方式：`O_RDONLY = 0`、`O_WRONLY = 1` 和 `O_RDWR = 2`。當沒有設定任何旗標時，存取模式為 `0`：唯讀。但依賴此行為的程式碼被認為有缺陷且不具可攜性。

當未指定存取模式時，Rust 應該怎麼做？回退為唯讀、以最相近的系統特定模式開啟，還是一律拒絕開啟？本 RFC 提議一律拒絕開啟。這是保守的選擇，若有明確的使用場景出現，可以改為以系統特定模式開啟。實作回退並不值得：明確設定存取模式並不需要太多工夫。


#### Windows 特定
`.access_mode(FILE_READ_DATA)`

在 Windows 上，你可以細部指定是否要對檔案的資料、屬性及/或延伸屬性擁有讀取及/或寫入存取權限。以如此細緻的方式管理權限已被證實過於複雜，且通常不值得如此。

在 Rust 中，`.read(true)` 會賦予你對資料、屬性和延伸屬性的讀取存取權限。類似地，`.write(true)` 會賦予對這三者的寫入存取權限，以及在目前檔案末尾之後附加資料的權限。

但如果你需要細粒度控制，`access_mode` 可以滿足你的需求。

`.access_mode()` 會覆蓋由 Rust 跨平台選項設定的存取模式。原因如下：
- 無法取消 Rust 選項所設定的旗標；
- 否則跨平台選項就必須用 `#[cfg(unix)]` 包裝，而不是只有 Windows 特定選項需要包裝。

以下是 Rust 存取模式所設定旗標的參考：

bit| flag                  | read  | write | read-write | append | read-append |
--:|:----------------------|:-----:|:-----:|:----------:|:------:|:-----------:|
   | **generic rights**    |       |       |            |        |             |
31 | GENERIC_READ          |  set  |       |    set     |        |     set     |
30 | GENERIC_WRITE         |       |  set  |    set     |        |             |
29 | GENERIC_EXECUTE       |       |       |            |        |             |
28 | GENERIC_ALL           |       |       |            |        |             |
   | **specific rights**   |       |       |            |        |             |
 0 | FILE_READ_DATA        |implied|       |  implied   |        |   implied   |
 1 | FILE_WRITE_DATA       |       |implied|  implied   |        |             |
 2 | FILE_APPEND_DATA      |       |implied|  implied   |  set   |     set     |
 3 | FILE_READ_EA          |implied|       |  implied   |        |   implied   |
 4 | FILE_WRITE_EA         |       |implied|  implied   |  set   |     set     |
 6 | FILE_EXECUTE          |       |       |            |        |             |
 7 | FILE_READ_ATTRIBUTES  |implied|       |  implied   |        |   implied   |
 8 | FILE_WRITE_ATTRIBUTES |       |implied|  implied   |  set   |     set     |
   | **standard rights**   |       |       |            |        |             |
16 | DELETE                |       |       |            |        |             |
17 | READ_CONTROL          |implied|implied|  implied   |  set   | set+implied |
18 | WRITE_DAC             |       |       |            |        |             |
19 | WRITE_OWNER           |       |       |            |        |             |
20 | SYNCHRONIZE           |implied|implied|  implied   |  set   | set+implied |

隱含的旗標可以透過常數 `FILE_GENERIC_READ` 和 `FILE_GENERIC_WRITE` 明確指定。


### 建立模式

creation mode                | file exists | file does not exist | Unix              | Windows                                   |
:----------------------------|-------------|---------------------|:------------------|:------------------------------------------|
not set (open existing)      | open        | fail                |                   | OPEN_EXISTING                             |
.create(true)                | open        | create              | O_CREAT           | OPEN_ALWAYS                               |
.truncate(true)              | truncate    | fail                | O_TRUNC           | TRUNCATE_EXISTING                         |
.create(true).truncate(true) | truncate    | create              | O_CREAT + O_TRUNC | CREATE_ALWAYS                             |
.create_new(true)            | fail        | create              | O_CREAT + O_EXCL  | CREATE_NEW + FILE_FLAG_OPEN_REPARSE_POINT |


#### 未設定（開啟現有檔案）
開啟一個已存在的檔案。若檔案不存在則失敗。


#### 建立
`.create(true)`

開啟一個已存在的檔案，若不存在則建立新檔案。


#### 截斷
`.truncate(true)`

開啟一個已存在的檔案，並將其截斷為零長度。若檔案不存在則失敗。被截斷檔案的屬性和權限會被保留。

注意，當使用 Windows 特定的 `.access_mode()` 時：截斷僅在設定了 `GENERIC_WRITE` 旗標時才有效。單獨設定對應的個別旗標是不夠的。


#### 建立並截斷
`.create(true).truncate(true)`

開啟一個已存在的檔案並截斷為零長度，若不存在則建立新檔案。

注意，當使用 Windows 特定的 `.access_mode()` 時：與僅使用 `.truncate(true)` 不同，使用 `.create(true).truncate(true)` 時，Windows _可以_ 在不需要設定任何旗標的情況下截斷現有檔案。

在 Windows 上，現有檔案的屬性可能導致 `.open()` 失敗。若現有檔案設有 _hidden_（隱藏）屬性，必須以 `FILE_ATTRIBUTE_HIDDEN` 開啟。類似地，若現有檔案設有 _system_（系統）屬性，必須以 `FILE_ATTRIBUTE_SYSTEM` 開啟。請參閱下方 Windows 特定的 `.attributes()` 以瞭解如何設定這些屬性。


#### create_new
`.create_new(true)`

建立一個新檔案，若已存在則失敗。

在 Unix 上，這個選項最初是作為安全措施而存在的。若你先用 `exists()` 檢查檔案不存在，然後呼叫 `open()`，其他行程可能在此期間已建立了該檔案。`.create_new()` 是一個不可分割的操作，若目標位置已存在檔案則會失敗。

`.create_new()` 在 Unix 上有一條特殊規則來處理符號連結。若路徑的最後一個元素（即檔案名稱）處存在符號連結，開啟操作將失敗。這是為了防止一種安全漏洞，其中非特權行程可能誘騙特權行程跟隨符號連結並覆寫非特權行程無權存取的檔案。
參見 [Exploiting symlinks and tmpfiles](https://lwn.net/Articles/250468/)。
在 Windows 上，此行為透過不僅指定 `CREATE_NEW` 同時也指定 `FILE_FLAG_OPEN_REPARSE_POINT` 來模擬。

簡而言之：目標位置不允許存在任何東西，包括（懸空的）符號連結。

若設定了 `.create_new(true)`，則 `.create()` 和 `.truncate()` 會被忽略。


#### Unix 特定：Mode（權限模式）
`.mode(0o666)`

在 Unix 上，新檔案預設以 `0o666` 減去系統 `umask` 的權限建立（參見 [Wikipedia](https://en.wikipedia.org/wiki/Umask)）。可以透過此選項設定其他模式。

若檔案已存在，或未指定 `.create(true)` 或 `.create_new(true)`，則 `.mode()` 會被忽略。

Rust 目前未公開修改 umask 的方式。


#### Windows 特定：Attributes（屬性）
`.attributes(FILE_ATTRIBUTE_READONLY | FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM)`

Windows 上的檔案可以具有多種屬性，最常見的是以下四種之一或多種：唯讀、隱藏、系統和封存。大多數[其他屬性](https://msdn.microsoft.com/en-us/library/windows/desktop/gg258117%28v=vs.85%29.aspx)是由檔案系統設定的屬性。在其他屬性中，只有 `FILE_ATTRIBUTE_ENCRYPTED`、`FILE_ATTRIBUTE_TEMPORARY` 和 `FILE_ATTRIBUTE_OFFLINE` 可以在建立新檔案時設定。所有其他屬性會被靜默忽略。

設定封存屬性沒有意義，因為 Windows 在檔案新建或修改時會自動設定它。此旗標可用於備份應用程式以指示哪些檔案已更改。

若因為檔案尚未存在且指定了 `.create(true)` 或 `.create_new(true)` 而建立了 _新_ 檔案，新檔案將被賦予以 `.attributes()` 宣告的屬性。

若以 `.create(true).truncate(true)` 開啟 _現有_ 檔案，其現有屬性會被保留，並與以 `.attributes()` 宣告的屬性合併。

在所有其他情況下，屬性會被忽略。


#### 存取模式與建立模式的組合

某些建立模式與存取模式的組合沒有意義。

例如：以唯讀方式開啟時使用 `.create(true)`。若檔案不存在，它會被建立，你將從空白檔案開始讀取。而且，若你沒有寫入存取權限，是否有權建立新檔案也值得商榷。我測試的所有系統上都會建立新檔案，但沒有文件明確保證此行為。

`.truncate(true)` 與讀取及/或附加模式的組合也是如此。若你沒有寫入權限，是否應該修改現有檔案？在 Unix 上這是未定義行為（參見 OpenBSD 郵件列表上的[一些](http://www.monkey.org/openbsd/archive/tech/0009/msg00299.html)[討論](http://www.monkey.org/openbsd/archive/tech/0009/msg00304.html)）。Windows 上的行為不一致，取決於是否設定了 `.create(true)`。

為了保證跨平台（且合理）的行為，Rust 應只允許以下存取模式與建立模式的組合：

creation mode           | read  | write | read-write | append | read-append |
:-----------------------|:-----:|:-----:|:----------:|:------:|:-----------:|
not set (open existing) |   X   |   X   |     X      |   X    |      X      |
create                  |       |   X   |     X      |   X    |      X      |
truncate                |       |   X   |     X      |        |             |
create and truncate     |       |   X   |     X      |        |             |
create_new              |       |   X   |     X      |   X    |      X      |

可以透過使用系統特定選項來繞過這些限制（因為在此情況下你已經必須自行處理跨平台支援）。在 Unix 上，這可透過使用 `.custom_flags()` 搭配 `O_CREAT`、`O_TRUNC` 及/或 `O_EXCL` 來設定建立模式。在 Windows 上，可透過手動指定 `.access_mode()` 來完成（見上文）。


### 非同步 IO
超出範疇。


### 其他選項

#### 檔案描述符的繼承
將檔案描述符洩漏給子行程可能導致問題並形成安全漏洞。參見 [Python](https://www.python.org/dev/peps/pep-0446/) 的相關報告。

在 Windows 上，子行程預設不繼承檔案描述符（但可以更改）。在 Unix 上，它們總是繼承，除非設定了 close-on-exec 旗標。

close-on-exec 旗標可以在開啟檔案時不可分割地設定，或稍後使用 `fcntl` 設定。`O_CLOEXEC` 旗標在相對較新的 POSIX-2008 標準中，所有現代 Unix 版本都支援它。下表列出了我們可以依賴此旗標被支援的作業系統版本。

os            | since version | oldest supported version
:-------------|:--------------|:------------------------
OS X          | 10.6          | 10.7?
Linux         | 2.6.23        | 2.6.32 (supported by Rust)
FreeBSD       | 8.3           | 8.4
OpenBSD       | 5.0           | 5.7
NetBSD        | 6.0           | 5.0
Dragonfly BSD | 3.2           | ? (3.2 is not updated since 2012-12-14)
Solaris       | 11            | 10

這意味著我們可以始終設定 `O_CLOEXEC` 旗標，並在作業系統為 NetBSD 或 Solaris 時額外執行一次 `fcntl`。


#### 自訂旗標
`.custom_flags()`

Windows 和各種 Unix 變體支援不可跨平台移植但在某些情況下有用的旗標。在 Unix 上，它們會作為變數 _flags_ 傳遞給 `open`；在 Windows 上，作為 _dwFlagsAndAttributes_ 參數傳遞。

Rust 的跨平台選項可以進行一些魔法操作：它們可以設定任何必要的旗標以確保按預期運作。例如，Unix 上的 `.append(true)` 不僅設定 `O_APPEND` 旗標，還會自動設定 `O_WRONLY` 或 `O_RDWR`。這種特殊處理不適用於自訂旗標。

自訂旗標只能設定旗標，無法移除由 Rust 選項設定的旗標。

對於 Unix 上的自訂旗標，定義存取模式的位元會以 `O_ACCMODE` 遮罩，以確保它們不會干擾 Rust 選項設定的存取模式。

[Windows](https://msdn.microsoft.com/en-us/library/windows/desktop/hh449426%28v=vs.85%29.aspx)：

bit| flag
--:|:--------------------------------
31 | FILE_FLAG_WRITE_THROUGH
30 | FILE_FLAG_OVERLAPPED
29 | FILE_FLAG_NO_BUFFERING
28 | FILE_FLAG_RANDOM_ACCESS
27 | FILE_FLAG_SEQUENTIAL_SCAN
26 | FILE_FLAG_DELETE_ON_CLOSE
25 | FILE_FLAG_BACKUP_SEMANTICS
24 | FILE_FLAG_POSIX_SEMANTICS
23 | FILE_FLAG_SESSION_AWARE
21 | FILE_FLAG_OPEN_REPARSE_POINT
20 | FILE_FLAG_OPEN_NO_RECALL
19 | FILE_FLAG_FIRST_PIPE_INSTANCE
18 | FILE_FLAG_OPEN_REQUIRING_OPLOCK


Unix：

| POSIX       | Linux       | OS X        | FreeBSD     | OpenBSD     | NetBSD      |Dragonfly BSD| Solaris     |
|:------------|:------------|:------------|:------------|:------------|:------------|:------------|:------------|
| O_TRUNC     | O_TRUNC     | O_TRUNC     | O_TRUNC     | O_TRUNC     | O_TRUNC     | O_TRUNC     | O_TRUNC     |
| O_CREAT     | O_CREAT     | O_CREAT     | O_CREAT     | O_CREAT     | O_CREAT     | O_CREAT     | O_CREAT     |
| O_EXCL      | O_EXCL      | O_EXCL      | O_EXCL      | O_EXCL      | O_EXCL      | O_EXCL      | O_EXCL      |
| O_APPEND    | O_APPEND    | O_APPEND    | O_APPEND    | O_APPEND    | O_APPEND    | O_APPEND    | O_APPEND    |
| O_CLOEXEC   | O_CLOEXEC   | O_CLOEXEC   | O_CLOEXEC   | O_CLOEXEC   | O_CLOEXEC   | O_CLOEXEC   | O_CLOEXEC   |
| O_DIRECTORY | O_DIRECTORY | O_DIRECTORY | O_DIRECTORY | O_DIRECTORY | O_DIRECTORY | O_DIRECTORY | O_DIRECTORY |
| O_NOCTTY    | O_NOCTTY    | O_NOCTTY    | O_NOCTTY    |             | O_NOCTTY    |             | O_NOCTTY    |
| O_NOFOLLOW  | O_NOFOLLOW  | O_NOFOLLOW  | O_NOFOLLOW  | O_NOFOLLOW  | O_NOFOLLOW  | O_NOFOLLOW  | O_NOFOLLOW  |
| O_NONBLOCK  | O_NONBLOCK  | O_NONBLOCK  | O_NONBLOCK  | O_NONBLOCK  | O_NONBLOCK  | O_NONBLOCK  | O_NONBLOCK  |
| O_SYNC      | O_SYNC      | O_SYNC      | O_SYNC      | O_SYNC      | O_SYNC      | O_FSYNC     | O_SYNC      |
| O_DSYNC     | O_DSYNC     | O_DSYNC     |             |             | O_DSYNC     |             | O_DSYNC     |
| O_RSYNC     |             |             |             |             | O_RSYNC     |             | O_RSYNC     |
|             | O_DIRECT    |             | O_DIRECT    |             | O_DIRECT    | O_DIRECT    |             |
|             | O_ASYNC     |             |             |             | O_ASYNC     |             |             |
|             | O_NOATIME   |             |             |             |             |             |             |
|             | O_PATH      |             |             |             |             |             |             |
|             | O_TMPFILE   |             |             |             |             |             |             |
|             |             | O_SHLOCK    | O_SHLOCK    | O_SHLOCK    | O_SHLOCK    | O_SHLOCK    |             |
|             |             | O_EXLOCK    | O_EXLOCK    | O_EXLOCK    | O_EXLOCK    | O_EXLOCK    |             |
|             |             | O_SYMLINK   |             |             |             |             |             |
|             |             | O_EVTONLY   |             |             |             |             |             |
|             |             |             |             |             | O_NOSIGPIPE |             |             |
|             |             |             |             |             | O_ALT_IO    |             |             |
|             |             |             |             |             |             |             | O_NOLINKS   |
|             |             |             |             |             |             |             | O_XATTR     |
| [POSIX](http://pubs.opengroup.org/onlinepubs/9699919799/functions/open.html) | [Linux](http://man7.org/linux/man-pages/man2/open.2.html) | [OS X](https://developer.apple.com/library/mac/documentation/Darwin/Reference/ManPages/man2/open.2.html) | [FreeBSD](https://www.freebsd.org/cgi/man.cgi?query=open&sektion=2) | [OpenBSD](http://www.openbsd.org/cgi-bin/man.cgi/OpenBSD-current/man2/open.2?query=open&sec=2) | [NetBSD](http://netbsd.gw.com/cgi-bin/man-cgi?open+2+NetBSD-current) | [Dragonfly BSD](http://leaf.dragonflybsd.org/cgi/web-man?command=open&section=2) | [Solaris](http://docs.oracle.com/cd/E23824_01/html/821-1463/open-2.html) |


#### Windows 特定的旗標與屬性
以下 CreateFile2 的變數目前在 Rust 中沒有對應的設定函數：
```
DWORD                 dwSecurityQosFlags;
LPSECURITY_ATTRIBUTES lpSecurityAttributes;
HANDLE                hTemplateFile;
```


### 與現行實作的差異

#### 存取模式
- 現行：`.append(true)` 在 Unix 上需要 `.write(true)`，但在 Windows 上不需要。
  新：若指定了 `.append(true)`，則忽略 `.write()`。
- 現行：設定 `.append(true)` 時，在 Windows 上無法修改檔案屬性，但在 Unix 上可以更改檔案模式。
  新：在 Windows 的附加模式中允許修改檔案屬性。
- 現行：在 Windows 上，`.read()` 和 `.write()` 設定個別的位元旗標而非通用旗標。
  新：設定通用旗標，如 Microsoft 建議。例如使用 `GENERIC_WRITE` 而非 `FILE_GENERIC_WRITE`，使用 `GENERIC_READ` 而非 `FILE_GENERIC_READ`。目前 Windows 上的截斷功能是壞的，此修改可以修正它。
- 現行：當未設定存取模式時，在 Unix 上回退為以唯讀方式開啟檔案，在 Windows 上以無存取權限開啟。
  新：若未設定存取模式，一律拒絕開啟。
- 將 Windows 特定的 `.desired_access()` 重新命名為 `.access_mode()`

#### 建立模式
- 實作 `.create_new()`。
- 若存取模式為唯讀及/或附加，不允許 `.truncate(true)`。
- 若存取模式為唯讀，不允許 `.create(true)` 或 `.create_new(true)`。
- 移除 Windows 特定的 `.creation_disposition()`。
  它沒有用處，因為所有選項都可以以跨平台的方式設定。
- 將 Windows 特定的 `.flags_and_attributes()` 拆分為 `.custom_flags()` 和 `.attributes()`。這是一種面向未來的做法，因為新的 Windows 8 `Createfile2` 也將這些屬性分開。這樣做的優點是清晰地區分了與 Unix 模式位元有些相似的檔案屬性，以及修改目前檔案控制代碼行為的自訂旗標。

#### 其他選項
- 在 Unix 上支援時不可分割地設定 close-on-exec 旗標。
- 在 Windows 和 Unix 上實作 `.custom_flags()` 以傳遞自訂旗標給系統。


## 缺點
這在原始作業系統呼叫之上增加了一層薄薄的抽象。在這個[拉取請求](https://github.com/rust-lang/rust/pull/26772#issuecomment-126753342)中的結論是：對於像 OpenOptions 這樣的「高層次」抽象，這似乎是個好主意。

這增加了許多應用程式不需要的額外選項（否則它們早就已經實作了）。

此 RFC 也符合 [IO-OS-redesign](https://github.com/rust-lang/rfcs/blob/master/text/0517-io-os-reform.md#vision-for-io) 中對 IO 的願景：
- [API] 應該在底層作業系統服務之上幾乎零成本；核心 API 應該對應到單一的系統呼叫，除非跨平台相容性需要更多。
- API 應該在很大程度上感覺像是 「Rust」 的一部分，而不是任何舊有系統的一部分，它們應該能夠實現真正可攜的程式碼。
- 覆蓋率。std API 應該隨著時間推移，力求完整涵蓋非利基的跨平台功能。


## 替代方案
本 RFC 的第一版包含了控制快取和檔案鎖定選項的提案。它們目前超出範疇，但在此保留以供參考。


### 共享 / 鎖定
在 Unix 上，多個行程可以同時對同一個檔案進行讀取和寫入。

在 Windows 上開啟檔案時，系統預設會拒絕其他行程讀取、寫入或刪除該檔案。透過設定共享模式，可以允許其他行程進行讀取、寫入及/或刪除存取。為了跨平台一致性，Rust 透過設定所有共享旗標來模擬 Unix 的行為。

Unix 沒有相當於 Windows 那種類型的檔案鎖定。它有兩種類型的建議性鎖定：POSIX 和 BSD 風格。建議性意味著任何不使用鎖定的行程都可以無視其他行程的鎖定。即使這還不夠糟糕，它們都有[問題](http://0pointer.de/blog/projects/locking.html)，使得它們對現代多執行緒程式幾乎無法使用。在某些非常罕見的情況下，Linux 可能支援強制性檔案鎖定，但它同樣是壞的。


#### Windows 特定：共享模式
`.share_mode(FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE)`

可以使用 `.share_mode()` 設定個別的共享權限。

此函數目前的哲學是，除非明確授予，否則其他人沒有任何權限。我認為更符合 Rust 風格的做法是給予其他人所有權限，除非明確拒絕，例如：
`.share_mode(DENY_READ | DENY_WRITE | DENY_DELETE)`。


### 控制快取
在處理檔案系統和硬碟時，存在多種類型的快取。提供提示或控制它們可能會改善效能或資料一致性。
1. *預讀取（讀取和覆寫的效能）*
   作業系統可能會從儲存裝置請求比單一 `read()` 呼叫所需更多的資料，以便為下一次讀取預先準備。
2. *作業系統快取（讀取和覆寫的效能）*
   作業系統可能將之前讀取和寫入的資料保存在記憶體中，以提升未來讀取和可能寫入的效能。
3. *作業系統暫存區（讀寫的便利性/效能）*
   對磁碟的資料讀寫大小和對齊應與儲存裝置上的磁區對應，通常為 512 或 4096 位元組。作業系統確保一般的 `write()` 或 `read()` 不必關心這一點。例如，一次小寫入（比如 100 位元組）必須重寫整個磁區。作業系統通常在其快取中保有周圍的資料，可以有效率地將其合併以寫入整個磁區。
4. *延遲寫入（寫入的效能/正確性）*
   作業系統可能延遲寫入以改善效能，例如透過批次連續寫入，並配合讀取進行排程以減少尋道。
5. *磁碟寫入快取（寫入的效能/正確性）*
   大多數硬碟/儲存裝置有一個小型 RAM 快取。它可以加速讀取，並且寫入可以在資料寫入裝置快取後立即返回。


#### 預讀取提示
```
.read_ahead_hint(enum CacheHint)

enum ReadAheadHint {
    Default,
    Sequential,
    Random,
}
```

若你循序讀取檔案，預讀取是有益的；對於完全隨機存取，它可能成為一種負擔。

- `Default` 使用作業系統通常良好的啟發式演算法。
- `Sequential` 表示循序但不必然是連續的存取。使用此設定，作業系統可能增加預讀的資料量。
- `Random` 表示主要是隨機存取。作業系統可能停用其預讀快取。

此選項被視為提示。若作業系統不支援它，或應用程式的行為證明設定有誤，它會被忽略。

開啟旗標 / 系統呼叫：
- Windows：旗標 `FILE_FLAG_SEQUENTIAL_SCAN` 和 `FILE_FLAG_RANDOM_ACCESS`
- Linux、FreeBSD、NetBSD：使用旗標 `POSIX_FADV_SEQUENTIAL` 和 `POSIX_FADV_RANDOM` 的 `posix_fadvise()`
- OS X：使用 `F_RDAHEAD 0` 表示隨機的 `fcntl()`（沒有循序的特殊模式）。


#### 作業系統快取
`used_once(true)`

當讀取多個 GB 的資料時，行程可能將其他行程的有用資料從作業系統快取中擠出。為了維持整個系統的效能，行程可以向作業系統指示資料是否只需要一次，或不再需要。在 Linux、FreeBSD 和 NetBSD 上，這可以在讀取或寫入並同步後（或關閉前）使用 fcntl `POSIX_FADV_DONTNEED` 實現。在 FreeBSD 和 NetBSD 上，也可以提前使用 fnctl `POSIX_FADV_NOREUSE` 指定，在 OS X 上使用 fnctl `F_NOCACHE`。Windows 似乎不提供此選項。

此選項可能對小於磁區大小的寫入效能產生負面影響，因為作業系統暫存區可能無法取得快取的資料。

對作業系統快取的這種控制，是某些應用程式使用直接 IO 的主要原因，儘管它不那麼方便且會停用其他有用的快取。


#### 延遲寫入和磁碟寫入快取
`.sync_data(true)` 和 `.sync_all(true)`

從應用程式執行寫入到資料寫入持久儲存之間，可能存在兩段延遲（由作業系統和磁碟快取造成）。它們提升效能，但在系統崩潰或斷電時增加了資料遺失的風險。

在處理關鍵資料時，控制這些快取以降低資料遺失的機率可能很有用。應用程式通常應在有意義的時間點（例如，當檔案處於一致狀態，或可以從中恢復的狀態時）呼叫 Rust 的獨立函數 `sync_data()` 或 `sync_all()`。

但是，`.sync_data()` 和 `.sync_all()` 也可以作為開啟選項提供。這保證每次寫入在資料寫入磁碟前不會返回。這些選項提升可靠性，因為你永遠不會意外忘記同步。

使用這些選項的效能是否比使用獨立函數更差，很難說。使用這些選項，資料可能需要更頻繁地同步。但獨立函數通常同步所有檔案的未完成寫入，而這些選項可能只同步當前檔案。

`.sync_all()` 和 `.sync_data(true)` 的差異在於，`.sync_data(true)` 不更新較不關鍵的中繼資料，例如最後修改時間戳記（儘管最終仍會被寫入）。

開啟旗標：
- Windows：`.sync_all()` 使用 `FILE_FLAG_WRITE_THROUGH`
- Unix：`.sync_all()` 使用 `O_SYNC`，`.sync_data()` 使用 `O_DSYNC`

若系統不支援僅同步資料，此選項將回退為同步資料和中繼資料兩者。若指定了 `.sync_all(true)`，則 `.sync_data()` 會被忽略。


#### 直接存取 / 無快取
大多數作業系統提供一種模式，可以直接從磁碟讀取資料到應用程式緩衝區，或從緩衝區直接寫入磁碟。這避免了記憶體複製的小額開銷。其副作用是資料不會被作業系統用於提供快取服務。此外，由於不使用 _作業系統暫存區_，所有讀取和寫入必須自行處理資料大小和對齊問題。

概覽：
- _作業系統暫存區_：不使用
- _預讀取_：不使用
- _作業系統快取_：資料可能被使用，但不會被加入
- _延遲寫入_：沒有延遲
- _磁碟寫入快取_：可能

開啟旗標 / 系統呼叫：
- Windows：旗標 `FILE_FLAG_NO_BUFFERING`
- Linux、FreeBSD、NetBSD、Dragonfly BSD：旗標 `O_DIRECT`

其他選項提供對快取更細粒度的控制，通常提供更好的效能或正確性保證。此選項有時被應用程式作為控制（停用）_作業系統快取_ 的粗略方式使用。

Rust 目前不應將此作為開啟選項公開，因為它應與能夠處理資料大小和對齊要求的抽象層 / 外部 crate 一起使用。如果應該使用的話。


## 未解決的問題
無。
