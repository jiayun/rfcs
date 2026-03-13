> 本文為 [RFC 0639](https://rust-lang.github.io/rfcs/0639-discriminant-intrinsic.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Start Date: 2015-01-21
- RFC PR: [rust-lang/rfcs#639](https://github.com/rust-lang/rfcs/pull/639)
- Rust Issue: [rust-lang/rust#24263](https://github.com/rust-lang/rust/issues/24263)

## Summary

新增一個新的 intrinsic 函式 `discriminant_value`，用於提取列舉型別的判別值（discriminant value）。

## Motivation

許多操作判別值的運算，若能直接提取用來區分列舉變體的判別值，就能獲得顯著的效能改善。雖然簡單的情況通常能夠自動最佳化，但更複雜的情況則需要直接存取此值。

一個好的例子是 `postgres` crate 中的 `SqlState` 列舉（列於本 RFC 結尾）。它包含 233 個變體，其中除了一個之外全部都不含欄位。實作（例如）`PartialEq` 特徵最直觀的做法如下：

```rust
match (self, other) {
    (&Unknown(ref s1), &Unknown(ref s2)) => s1 == s2,
    (&SuccessfulCompletion, &SuccessfulCompletion) => true,
    (&Warning, &Warning) => true,
    (&DynamicResultSetsReturned, &DynamicResultSetsReturned) => true,
    (&ImplicitZeroBitPadding, &ImplicitZeroBitPadding) => true,
	      .
		  .
		  .
    (_, _) => false
}
```

即使開啟最佳化，這段程式碼仍然非常低效，會產生[這樣的程式碼](https://gist.github.com/Aatch/c23a45634b10aaecad05)。若能提取判別值，就可以改寫成：

```rust
match (self, other) {
    (&Unknown(ref s1), &Unknown(ref s2)) => s1 == s2,
    (l, r) => unsafe {
	    discriminant_value(l) == discriminant_value(r)
	}
}
```

這段程式碼會被編譯成[這樣的 IR](https://gist.github.com/Aatch/beb736b93a908aa67e84)。

## Detailed design

### 什麼是判別值？

判別值（discriminant）是儲存在列舉型別中的一個值，用來標示該值屬於哪個變體。最常見的情況是判別值作為額外欄位直接儲存在變體中。然而，判別值可以儲存在任何位置，以任何格式存在。無論如何，我們始終能夠以某種方式從值中提取判別值。

### 實作

對於任意型別，`discriminant_value` 會回傳一個 `u64` 值。回傳值的規格如下：

* **非列舉型別（Non-Enum Type）**：永遠回傳 0
* **類 C 列舉型別（C-Like Enum Type）**：如果沒有任何變體包含欄位，則該列舉被視為「類 C」。在此情況下，使用者可以指定判別值，回傳值等同於將變體轉型為 `u64` 的結果。
* **ADT 列舉型別（ADT Enum Type）**：如果有任何變體包含欄位，則該列舉被視為「ADT」列舉。此時使用者無法指定判別值。精確的值未作規格保證，但具有以下特性：

  * 對同一列舉型別的相同變體回傳的值，比較結果會相等，即 `discriminant_value(v) == discriminant_value(v)`。
  * 對不同變體回傳的兩個值，會依照各自在列舉中的宣告順序比較大小。這意味著若變體 `A` 在變體 `B` 之前宣告，則 `discriminant_value(A) < discriminant_value(B)`。

注意，兩個不同型別的變體所回傳的值，其比較結果是未定義的。

## Drawbacks

* 可能暴露實作細節。然而，依賴 `discriminant_value` 所回傳的特定值應被視為不良實踐，因為此 intrinsic 不提供此類保證。

* 允許傳入非列舉型別。這對某些使用者而言可能出乎意料。

## Alternatives

* 更明確地規格化回傳值。這能支援更廣泛的使用情境，但需要規格化我們可能不想規範的行為。

* 禁止非列舉型別。非列舉型別沒有判別值，因此嘗試提取可能被視為錯誤。然而，沒有令人信服的理由禁止這些型別，因為我們可以簡單地將它們視為單一變體的列舉，並合成一個零常數。注意，這也正是單一變體列舉的處理方式。

* 什麼都不做。改進程式碼產生（codegen）和/或最佳化可能使此功能變得不必要。然而，「足夠聰明的編譯器」陷阱是反對這種論點的有力理由。使用者能夠撰寫比編譯器產生的程式碼更有效率的程式碼的情況，很可能永遠存在。

## Unresolved questions

* `#[derive]` 是否應該使用此 intrinsic 來改善衍生的特徵實作？雖然 intrinsic 本質上是不穩定的，但 `#[derive]` 產生的程式碼是由編譯器生成的，因此在 intrinsic 被修改或移除時可以相應更新。

## Appendix

```rust
pub enum SqlState {
    SuccessfulCompletion,
    Warning,
    DynamicResultSetsReturned,
    ImplicitZeroBitPadding,
    NullValueEliminatedInSetFunction,
    PrivilegeNotGranted,
    PrivilegeNotRevoked,
    StringDataRightTruncationWarning,
    DeprecatedFeature,
    NoData,
    NoAdditionalDynamicResultSetsReturned,
    SqlStatementNotYetComplete,
    ConnectionException,
    ConnectionDoesNotExist,
    ConnectionFailure,
    SqlclientUnableToEstablishSqlconnection,
    SqlserverRejectedEstablishmentOfSqlconnection,
    TransactionResolutionUnknown,
    ProtocolViolation,
    TriggeredActionException,
    FeatureNotSupported,
    InvalidTransactionInitiation,
    LocatorException,
    InvalidLocatorException,
    InvalidGrantor,
    InvalidGrantOperation,
    InvalidRoleSpecification,
    DiagnosticsException,
    StackedDiagnosticsAccessedWithoutActiveHandler,
    CaseNotFound,
    CardinalityViolation,
    DataException,
    ArraySubscriptError,
    CharacterNotInRepertoire,
    DatetimeFieldOverflow,
    DivisionByZero,
    ErrorInAssignment,
    EscapeCharacterConflict,
    IndicatorOverflow,
    IntervalFieldOverflow,
    InvalidArgumentForLogarithm,
    InvalidArgumentForNtileFunction,
    InvalidArgumentForNthValueFunction,
    InvalidArgumentForPowerFunction,
    InvalidArgumentForWidthBucketFunction,
    InvalidCharacterValueForCast,
    InvalidDatetimeFormat,
    InvalidEscapeCharacter,
    InvalidEscapeOctet,
    InvalidEscapeSequence,
    NonstandardUseOfEscapeCharacter,
    InvalidIndicatorParameterValue,
    InvalidParameterValue,
    InvalidRegularExpression,
    InvalidRowCountInLimitClause,
    InvalidRowCountInResultOffsetClause,
    InvalidTimeZoneDisplacementValue,
    InvalidUseOfEscapeCharacter,
    MostSpecificTypeMismatch,
    NullValueNotAllowedData,
    NullValueNoIndicatorParameter,
    NumericValueOutOfRange,
    StringDataLengthMismatch,
    StringDataRightTruncationException,
    SubstringError,
    TrimError,
    UnterminatedCString,
    ZeroLengthCharacterString,
    FloatingPointException,
    InvalidTextRepresentation,
    InvalidBinaryRepresentation,
    BadCopyFileFormat,
    UntranslatableCharacter,
    NotAnXmlDocument,
    InvalidXmlDocument,
    InvalidXmlContent,
    InvalidXmlComment,
    InvalidXmlProcessingInstruction,
    IntegrityConstraintViolation,
    RestrictViolation,
    NotNullViolation,
    ForeignKeyViolation,
    UniqueViolation,
    CheckViolation,
    ExclusionViolation,
    InvalidCursorState,
    InvalidTransactionState,
    ActiveSqlTransaction,
    BranchTransactionAlreadyActive,
    HeldCursorRequiresSameIsolationLevel,
    InappropriateAccessModeForBranchTransaction,
    InappropriateIsolationLevelForBranchTransaction,
    NoActiveSqlTransactionForBranchTransaction,
    ReadOnlySqlTransaction,
    SchemaAndDataStatementMixingNotSupported,
    NoActiveSqlTransaction,
    InFailedSqlTransaction,
    InvalidSqlStatementName,
    TriggeredDataChangeViolation,
    InvalidAuthorizationSpecification,
    InvalidPassword,
    DependentPrivilegeDescriptorsStillExist,
    DependentObjectsStillExist,
    InvalidTransactionTermination,
    SqlRoutineException,
    FunctionExecutedNoReturnStatement,
    ModifyingSqlDataNotPermittedSqlRoutine,
    ProhibitedSqlStatementAttemptedSqlRoutine,
    ReadingSqlDataNotPermittedSqlRoutine,
    InvalidCursorName,
    ExternalRoutineException,
    ContainingSqlNotPermitted,
    ModifyingSqlDataNotPermittedExternalRoutine,
    ProhibitedSqlStatementAttemptedExternalRoutine,
    ReadingSqlDataNotPermittedExternalRoutine,
    ExternalRoutineInvocationException,
    InvalidSqlstateReturned,
    NullValueNotAllowedExternalRoutine,
    TriggerProtocolViolated,
    SrfProtocolViolated,
    SavepointException,
    InvalidSavepointException,
    InvalidCatalogName,
    InvalidSchemaName,
    TransactionRollback,
    TransactionIntegrityConstraintViolation,
    SerializationFailure,
    StatementCompletionUnknown,
    DeadlockDetected,
    SyntaxErrorOrAccessRuleViolation,
    SyntaxError,
    InsufficientPrivilege,
    CannotCoerce,
    GroupingError,
    WindowingError,
    InvalidRecursion,
    InvalidForeignKey,
    InvalidName,
    NameTooLong,
    ReservedName,
    DatatypeMismatch,
    IndeterminateDatatype,
    CollationMismatch,
    IndeterminateCollation,
    WrongObjectType,
    UndefinedColumn,
    UndefinedFunction,
    UndefinedTable,
    UndefinedParameter,
    UndefinedObject,
    DuplicateColumn,
    DuplicateCursor,
    DuplicateDatabase,
    DuplicateFunction,
    DuplicatePreparedStatement,
    DuplicateSchema,
    DuplicateTable,
    DuplicateAliaas,
    DuplicateObject,
    AmbiguousColumn,
    AmbiguousFunction,
    AmbiguousParameter,
    AmbiguousAlias,
    InvalidColumnReference,
    InvalidColumnDefinition,
    InvalidCursorDefinition,
    InvalidDatabaseDefinition,
    InvalidFunctionDefinition,
    InvalidPreparedStatementDefinition,
    InvalidSchemaDefinition,
    InvalidTableDefinition,
    InvalidObjectDefinition,
    WithCheckOptionViolation,
    InsufficientResources,
    DiskFull,
    OutOfMemory,
    TooManyConnections,
    ConfigurationLimitExceeded,
    ProgramLimitExceeded,
    StatementTooComplex,
    TooManyColumns,
    TooManyArguments,
    ObjectNotInPrerequisiteState,
    ObjectInUse,
    CantChangeRuntimeParam,
    LockNotAvailable,
    OperatorIntervention,
    QueryCanceled,
    AdminShutdown,
    CrashShutdown,
    CannotConnectNow,
    DatabaseDropped,
    SystemError,
    IoError,
    UndefinedFile,
    DuplicateFile,
    ConfigFileError,
    LockFileExists,
    FdwError,
    FdwColumnNameNotFound,
    FdwDynamicParameterValueNeeded,
    FdwFunctionSequenceError,
    FdwInconsistentDescriptorInformation,
    FdwInvalidAttributeValue,
    FdwInvalidColumnName,
    FdwInvalidColumnNumber,
    FdwInvalidDataType,
    FdwInvalidDataTypeDescriptors,
    FdwInvalidDescriptorFieldIdentifier,
    FdwInvalidHandle,
    FdwInvalidOptionIndex,
    FdwInvalidOptionName,
    FdwInvalidStringLengthOrBufferLength,
    FdwInvalidStringFormat,
    FdwInvalidUseOfNullPointer,
    FdwTooManyHandles,
    FdwOutOfMemory,
    FdwNoSchemas,
    FdwOptionNameNotFound,
    FdwReplyHandle,
    FdwSchemaNotFound,
    FdwTableNotFound,
    FdwUnableToCreateExecution,
    FdwUnableToCreateReply,
    FdwUnableToEstablishConnection,
    PlpgsqlError,
    RaiseException,
    NoDataFound,
    TooManyRows,
    InternalError,
    DataCorrupted,
    IndexCorrupted,
    Unknown(String),
}
```

## History

本 RFC 於 2015-10-04 以試行方式被接受。目的是實作並試驗所提出的 intrinsic。RFC 討論中提出了一些在 RFC 完全被接受前需要解決的疑慮：

- 使用如 `T:Reflect` 之類的約束（bounds）來協助確保參數化性（parametricity）。
- 我們是否希望以某種方式更改回傳型別？
  - 若直接暴露判別值，在（可能）有負數判別值的情況下可能不太有用。
  - 我們可能希望回傳更不透明的型別，以防止無意間暴露內部表示。
- 此 intrinsic 是否需要是 unsafe 的？
