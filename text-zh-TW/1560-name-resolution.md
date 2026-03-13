> 本文為 [RFC 1560](https://rust-lang.github.io/rfcs/1560-name-resolution.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: item_like_imports
- Start Date: 2016-02-09
- RFC PR: [rust-lang/rfcs#1560](https://github.com/rust-lang/rfcs/pull/1560)
- Rust Issue: [rust-lang/rust#35120](https://github.com/rust-lang/rust/issues/35120)

## Summary
[summary]: #summary

針對名稱解析（name resolution）進行一些內部與語言層面的修改。

在內部實作上，名稱解析將被拆分為兩個部分——匯入解析（import resolution）和名稱查找（name lookup）。匯入解析將提前至與解析（parsing）和巨集展開（macro expansion）相同的階段執行。名稱查找則維持在目前名稱解析所在的位置（未來可能會改變，但不在本 RFC 的範圍內）。然而，如果有需要，名稱查找可以提前進行（重要的是，它可以在巨集展開期間執行，以允許在巨集中使用模組系統，這同樣不在本 RFC 的範圍內）。匯入解析將採用新的演算法。

本 RFC 的可觀察效果（即語言變更）是對名稱解析規則提供更大的靈活性，特別是圍繞 glob 匯入和遮蔽（shadowing）方面。

語言變更的實作可在 [PR #32213](https://github.com/rust-lang/rust/pull/32213) 中找到。

## Motivation
[motivation]: #motivation

目前，命名和匯入巨集的方式與命名和匯入其他項目的方式大相逕庭。由於巨集展開在編譯過程中發生在名稱解析之前，因此不可能使用相同的規則。實作本 RFC 意味著巨集展開和名稱解析可以在同一個階段進行，從而允許巨集正確使用 Rust 的模組系統。

與此同時，我們應該能夠透過調整目前關於匯入和名稱遮蔽的規則來接受更多的 Rust 程式。這應該能讓使用匯入進行程式設計變得更加容易。


### Rust 名稱解析中的一些問題

雖然名稱解析有時被認為是編譯器中較簡單的部分，但 Rust 中有一些細節使其難以正確規範和實作。其中一些可能看起來很明顯，但這些區別在後面將會很重要。

* 匯入名稱與宣告名稱——名稱可以被匯入（例如 `use foo;`）或宣告（例如 `fn foo ...`）。
* 單一匯入與 glob 匯入——名稱可以被明確匯入（例如 `use a::foo;`）或隱式匯入（例如 `use a::*;`，其中 `foo` 宣告在 `a` 中）。
* 公開名稱與私有名稱——名稱的可見性與名稱解析有些相互糾纏，例如在目前的 Rust 中，`use a::*;` 只匯入 `a` 中的公開名稱。
* 詞法作用域（lexical scoping）——名稱可以從外圍作用域繼承，而不是在當前作用域中宣告，例如 `let foo = ...; { foo(); }`。
* 作用域的種類有所不同——在項目（item）層級，名稱不會從外部模組繼承到內部模組。項目也可以在函式和函式內的區塊中宣告，其規則與模組不同。在表達式層級，區塊（`{...}`）提供明確的作用域，然而，從巨集衛生（macro hygiene）和區域推斷（region inference）的角度來看，每個 `let` 陳述式都開啟了一個新的隱式作用域。
* 明確宣告名稱與巨集生成名稱——名稱可以在源碼文字中明確宣告，或作為展開巨集的結果而宣告。
* Rust 有多個命名空間——型別（types）、值（values）和巨集（macros）存在於不同的命名空間中（某些項目會在多個命名空間中產生名稱）。匯入（隱式地）引用不同命名空間中的一個或多個名稱。

  請注意，路徑中除最後一個外的所有頂層（即非參數等）路徑段都必須在型別命名空間中，例如在 `a::b::c` 中，`a` 和 `b` 被假定在型別命名空間中，而 `c` 可以在任何命名空間中。
* Rust 有隱式 prelude——prelude 定義了一組始終可命名的名稱（除非明確選擇退出）。prelude 包含巨集。prelude 中的名稱可以被任何其他名稱遮蔽。


## Detailed design
[design]: #detailed-design

### 指導原則

我們希望以下原則能夠成立。可能存在它們不成立的邊緣情況，但我們希望這些情況盡可能少（並且最好完全不存在）。

##### 避免「時間旅行」的歧義，或在以不同順序解析名稱時產生不同的解析結果。

由於巨集展開，名稱可能先被解析，然後變得模糊，或者（以某種方式制定規則）名稱被解析、變得模糊，然後又可以重新解析（可能到不同的綁定）。

此外，巨集展開的順序具有一定的靈活性。名稱的解析結果應在任何排序下保持一致。

我認為，這個原則最強的形式是：在巨集展開的任何階段，以及在任何展開順序下，如果名稱解析到某個綁定，那麼它應該始終（即在任何其他展開序列的任何其他階段）解析到該綁定；如果解析名稱產生錯誤（注意，這與無法解析不同），它應該始終產生錯誤。


##### 避免因解析器卡住而產生的錯誤。

有具體原因和說明的錯誤更容易讓使用者理解和更正。如果錯誤是由名稱解析卡住引起的，而不是由具體問題引起的，則很難解釋或更正。

例如，如果我們支援一條規則，意味著某個 glob 在巨集展開之前無法展開，但巨集只能透過該 glob 匯入來命名，那麼存在一個明顯的解析由於我們的排序限制而無法達到。


##### 項目宣告的順序應該無關緊要。

也就是說，名稱應該可以在宣告之前使用。請注意，這顯然不適用於函式主體內陳述式中的變數宣告。


##### 巨集應可手動展開。

編譯程式在手動展開巨集前後應產生相同的結果，只要考慮到衛生性（hygiene）即可。


##### Glob 匯入應可手動展開。

程式設計師應該能夠將 glob 匯入替換為列表匯入（list import），該列表匯入匯入 glob 所匯入且在當前作用域中使用的任何名稱，而不改變名稱解析行為。


##### 可見性不應影響名稱解析。

顯然，可見性會影響名稱是否可以被使用。然而，它不應影響名稱解析的機制。也就是說，將名稱從公開更改為私有（或反之），不應導致更多或更少的名稱解析錯誤（當然可能會導致更多或更少的可訪問性錯誤）。


### 名稱解析規則的變更

#### 多個未使用的匯入

一個名稱可以被多次匯入，只有在該名稱被使用時才會產生名稱解析錯誤。例如：

```
mod foo {
    pub struct Qux;
}

mod bar {
    pub struct Qux;
}

mod baz {
    use foo::*;
    use bar::*; // Ok, no name conflict.
}
```

在這個範例中，在 `baz` 中新增對 `Qux` 的使用將導致名稱解析錯誤。

#### 多次匯入相同綁定

一個名稱可以被多次匯入並使用，前提是兩個名稱都綁定到相同的項目。例如：

```
mod foo {
    pub struct Qux;
}

mod bar {
    pub use foo::Qux;
}

mod baz {
    use foo::*;
    use bar::*;

    fn f(q: Qux) {}
}
```

#### 非公開匯入

目前 `use` 和 `pub use` 項目被區別對待。非公開匯入將以與公開匯入相同的方式處理，因此它們可以從有權存取的模組中被引用。例如：

```
mod foo {
    pub struct Qux;
}

mod bar {
    use foo::Qux;

    mod baz {
        use bar::Qux; // Ok
    }
}
```


#### 可存取但非公開名稱的 Glob 匯入

Glob 匯入將匯入所有可存取的名稱，而不僅僅是公開的名稱。例如：

```
struct Qux;

mod foo {
    use super::*;

    fn f(q: Qux) {} // Ok
}
```

這項變更是向後不相容的。然而，上面的第二條規則應該能解決大多數情況，例如：

```
struct Qux;

mod foo {
    use super::*;
    use super::Qux; // Legal due to the second rule above.

    fn f(q: Qux) {} // Ok
}
```

下面的規則（雖然更具爭議性）應該使這個變更完全向後相容。

請注意，結合上述規則，這意味著非公開匯入在它們是私有但可存取的情況下會被 glob 匯入。


#### 明確名稱可以遮蔽隱式名稱

這裡，隱式名稱是指透過 glob 匯入的名稱或從外部作用域繼承的名稱（相對於在內部作用域中直接宣告或匯入的名稱）。

明確名稱可以遮蔽隱式名稱而不會導致名稱解析錯誤。例如：

```
mod foo {
    pub struct Qux;
}

mod bar {
    pub struct Qux;
}

mod baz {
    use foo::*;

    struct Qux; // Shadows foo::Qux.
}

mod boz {
    use foo::*;
    use bar::Qux; // Shadows foo::Qux; note, ordering is not important.
}
```

或者

```
fn main() {
    struct Foo; // 1.
    {
        struct Foo; // 2.

        let x = Foo; // Ok and refers to declaration 2.
    }
}
```

請注意，遮蔽是命名空間特定的。我認為這與我們對命名空間的一般處理方式是一致的。例如：

```
mod foo {
    pub struct Qux;
}

mod bar {
    pub trait Qux;
}

mod boz {
    use foo::*;
    use bar::Qux; // Shadows only in the type name space.

    fn f(x: &Qux) {   // bound to bar::Qux.
        let _ = Qux;  // bound to foo::Qux.
    }
}
```

注意事項：由巨集展開所定義的明確名稱**不會**遮蔽隱式名稱。範例：

```
macro_rules! foo {
    () => {
        fn foo() {}
    }
}

mod a {
    fn foo() {}
}

mod b {
    use a::*;

    foo!(); // Expands to `fn foo() {}`, this `foo` does not shadow the `foo`
            // imported from `a` and therefore there is a duplicate name error.
}
```

此注意事項的理由是：在匯入解析期間，如果我們有 glob 匯入（或其他隱式名稱），我們可以確保任何匯入的名稱不會被遮蔽——要麼名稱繼續有效，要麼會有錯誤。如果沒有此注意事項，名稱可能是有效的，然後在進一步展開後，被更高優先級的名稱遮蔽。

如果由於缺乏遮蔽而導致名稱之間出現歧義，則會報告錯誤，例如（此範例假設模組化巨集）：

```
macro_rules! foo {
    () => {
        macro! bar { ... }
    }
}

mod a {
    macro! bar { ... }
}

mod b {
    use a::*;

    foo!(); // Expands to `macro! bar { ... }`.

    bar!(); // ERROR: bar is ambiguous.
}
```

關於注意事項的說明：只有在歧義名稱直接或間接被用於巨集使用時才會發出錯誤。也就是說，該名稱是被使用的巨集的名稱，或者是用於命名巨集的模組名稱（無論是在巨集使用中還是在匯入中）。

替代方案：即使歧義名稱未被使用，我們也可以發出錯誤；或者作為這兩者之間的折衷，如果名稱在型別或巨集命名空間中，我們可以發出錯誤（值命名空間中的名稱永遠不會造成問題）。

此變更在 [issue 31337](https://github.com/rust-lang/rust/issues/31337) 和本 RFC PR 的評論討論串中有所討論。


#### 重新匯出、命名空間與可見性

（這更多是一個釐清點，而不是明確的新行為。另請參見 [issue 31783](https://github.com/rust-lang/rust/issues/31783) 上的討論）。

匯入（`use`）或重新匯出（`pub use`）會在所有可用的命名空間中匯入名稱。例如，`use a::foo;` 將在型別和值命名空間中匯入 `foo`（如果它在 `a` 中的這些命名空間中被宣告）。

要重新匯出一個名稱，它必須是公開的，例如 `pub use a::foo;` 要求 `foo` 在 `a` 中被公開宣告。由於命名空間的存在，這變得複雜。對於 `foo` 的重新匯出，應遵循以下行為：

* `foo` 在其宣告的所有命名空間中都是私有的——發出錯誤。
* `foo` 在其宣告的所有命名空間中都是公開的——`foo` 在所有命名空間中被重新匯出。
* `foo` 是公開/私有混合的——`foo` 在公開宣告的命名空間中被重新匯出，在私有宣告的命名空間中被匯入但不重新匯出。

對於 glob 重新匯出，如果在任何命名空間中都沒有公開項目，則會報錯。否則，私有名稱被匯入，公開名稱按命名空間逐一重新匯出（即遵循上述規則）。

### 實作的變更

注意：下文我談到「綁定表（binding table）」，這有些概略。我設想的是一個集合作用域（sets-of-scopes）系統，其中實際上有一個單一的全局綁定表。然而，其細節超出本 RFC 的範圍。可以想像「綁定表」在當前系統中意味著每個作用域一個綁定表。

目前，解析和巨集展開在同一個階段進行。有了這個提案，我們也將匯入解析加入其中。綁定表和 AST 都將由 libsyntax 產生。名稱查找將繼續在目前名稱解析所在的位置進行。

要解析匯入，演算法按如下步驟進行：我們從盡可能多地解析程式開始；像今天一樣，我們不解析巨集。當我們發現綁定名稱的項目時，我們將名稱添加到綁定表中。當我們發現無法解析的匯入時，我們將其添加到工作清單（work list）中。當我們發現 glob 匯入時，我們必須記錄一個「反向連結（back link）」，以便當供應模組新增了公開名稱時，我們可以將其添加到匯入模組中。

然後我們在工作清單上循環並嘗試查找名稱。如果名稱恰好有一個最佳綁定，我們就使用它（並將綁定記錄在已解析名稱的清單中）。如果有零個，我們將其放回工作清單。如果有多個綁定，我們記錄歧義錯誤。當我們達到不動點（fixed point），即工作清單不再改變時，就完成了。如果工作清單為空，則展開/匯入解析成功，否則存在未找到的名稱或歧義名稱，我們失敗了。

在查找名稱時，我們將解析結果記錄在綁定表中。如果我們查找的名稱是針對 glob 匯入的，我們為目前已知的每個可存取名稱添加綁定。

要展開巨集使用，我們嘗試解析巨集的名稱。如果失敗，我們將其放入工作清單。否則，我們透過解析引數、模式比對和衛生展開來展開該巨集。然後我們以與解析原始程式相同的方式解析生成的代碼。我們將新名稱添加到綁定表中，並展開任何新的巨集使用。

如果我們為具有反向連結的模組添加名稱，我們必須追隨它們並將這些名稱添加到匯入模組中（如果它們是可存取的）。

以偽代碼表示：

```
// Assumes parsing is already done, but the two things could be done in the same
// pass.
fn parse_expand_and_resolve() {
    loop until fixed point {
        process_names()
        loop until fixed point {
            process_work_list()
        }
        expand_macros()
    }

    for item in work_list {
        report_error()
    } else {
        success!()
    }
}

fn process_names() {
    // 'module' includes `mod`s, top level of the crate, function bodies
    for each unseen item in any module {
        if item is a definition {
            // struct, trait, type, local variable def, etc.
            bindings.insert(item.name, module, item)
            populate_back_links(module, item)
        } else {
            try_to_resolve_import(module, item)
        }
        record_macro_uses()
    }
}

fn try_to_resolve_import(module, item) {
    if item is an explicit use {
        // item is use a::b::c as d;
        match try_to_resolve(item) {
            Ok(r) => {
                add(bindings.insert(d, module, r, Priority::Explicit))
                populate_back_links(module, item)
            }
            Err() => work_list.push(module, item)
        }
    } else if item is a glob {
        // use a::b::*;
        match try_to_resolve(a::b) {
            Ok(n) =>
                for binding in n {
                    bindings.insert_if_no_higher_priority_binding(binding.name, module, binding, Priority::Glob)
                    populate_back_links(module, binding)
                }
                add_back_link(n to module)
                work_list.remove()
            Err(_) => work_list.push(module, item)
        }
    }
}

fn process_work_list() {
    for each (module, item) in work_list {
        work_list.remove()
        try_to_resolve_import(module, item)
    }
}
```

請注意，這段偽代碼省略了一些細節：名稱被匯入到不同的命名空間（型別命名空間和值命名空間，以及在巨集命名更改後，還有巨集命名空間），以及我們必須記錄名稱是否由巨集展開引起，以符合「明確名稱遮蔽 glob 名稱」規則的注意事項。

如果 Rust 只有單一命名空間（或具有某些其他屬性），我們就不必區分失敗的匯入和未解析的匯入。但它確實有，我們必須這樣做。這在偽代碼中並不清楚，因為它省略了命名空間，但考慮以下小範例：

```
use a::foo; // foo exists in the value namespace of a.
use b::*;   // foo exists in the type namespace of b.
```

我們能否將型別位置中的 `foo` 使用解析為來自 `b` 的匯入？這取決於 `foo` 是否存在於 `a` 的型別命名空間中。如果我們能夠證明它不存在（即解析失敗），那麼我們可以使用 glob 匯入。如果我們不能（即名稱未解析，但我們無法證明它之後不會解析），那麼使用 glob 匯入是不安全的，因為它可能被明確匯入所遮蔽。（注意，由於 `foo` 至少存在於 `a` 的值命名空間中，不會因匯入不良而產生錯誤）。

為了使巨集展開對程式設計師來說是可理解的，我們必須確保所有巨集使用在解析結束時解析到與它們被解析時相同的綁定。

我們依賴巨集展開中的單調性（monotonicity）屬性——一旦項目存在於某個位置，它將始終存在於該位置。它永遠不會消失，也永遠不會改變。請注意，基於此屬性，我不認為帶有巨集注解的代碼在完全展開之前就存在。

由此可以推斷，如果編譯器解析了一個名稱，然後進行一些展開並再次解析它，第一次解析仍然有效。然而，可能會出現另一個解析，因此名稱的解析可能會隨著展開而改變。它也可以從良好解析變為歧義。也有可能從良好變為歧義再變回良好。甚至存在一個邊緣情況，我們從良好到歧義再到相同的良好解析（但通過不同的路徑）。

如果匯入解析成功，那麼我們檢查我們的名稱解析記錄。我們重新解析並檢查是否得到相同的結果。我們也可以在此時檢查未使用的巨集。

請注意，前一節中的規則已被仔細制定，以確保此檢查足以防止時間歧義。有許多細微的變體，此檢查是不夠的。

#### 隱私性

為了解析匯入（以及未來用於巨集隱私性），我們必須能夠判斷名稱是否可存取。這需要在解析/展開/匯入解析期間按需進行隱私性檢查。我們可以保留當前演算法，但按需檢查可存取性，而不是作為單獨的過程。

在巨集展開期間，一旦名稱可解析，我們就可以安全地執行隱私性檢查，因為解析和巨集展開永遠不會刪除項目，也不會在項目展開後改變其模組結構。

#### 元資料（Metadata）

當 crate 被打包成元資料時，我們還必須包含綁定表。我們必須包含私有條目，因為 crate 可能匯出的巨集。我們不需要函式主體的資料。對於為內聯/單態化（inlining/monomorphisation）序列化的函式，我們應該包含本地資料（儘管序列化 HIR 或 MIR 可能更好，這樣本地綁定就不必要了）。


## Drawbacks
[drawbacks]: #drawbacks

這是大量的工作，名稱解析是複雜的，因此存在引入錯誤的空間。

巨集的變更不向後相容，這意味著需要一個巨集系統 2.0。如果使用者不願意使用它，我們將永遠擁有兩個巨集系統。

## Alternatives
[alternatives]: #alternatives

### 命名規則

我們可以採用遮蔽變更的一個子集（或完全不採用），同時仍然更改名稱解析的實作。特別是，我們可能想要捨棄明確/glob 遮蔽規則的變更，或者只允許項目（而非匯入的名稱）進行遮蔽。

我們也可以考慮圍繞命名空間的不同遮蔽規則。在「glob 與明確名稱」規則變更中，我們可以考慮明確名稱遮蔽兩個命名空間並發出自定義錯誤。範例變為：


```
mod foo {
    pub struct Qux;
}

mod bar {
    pub trait Qux;
}

mod boz {
    use foo::*;
    use bar::Qux; // Shadows both name spaces.

    fn f(x: &Qux) {   // bound to bar::Qux.
        let _ = Qux;  // ERROR, unresolved name Qux; the compiler would emit a
                      // note about shadowing and namespaces.
    }
}
```

### 匯入解析演算法

與其在不動點迭代期間查找匯入的名稱，不如儲存匯入和定義之間的連結。當需要查找時（對於巨集，或在編譯器的後期），這些連結被追蹤以找到名稱，而不是讓名稱立即可用。


## Unresolved questions
[unresolved]: #unresolved-questions

### 名稱查找

名稱解析階段將被精簡的名稱查找階段所取代，其中在展開期間生成的綁定表被用於在 AST 中查找名稱。

我們可以走得更遠，兩個吸引人的可能性是：將名稱查找與從 AST 到 HIR 的降低合併，使 HIR 成為名稱已解析的資料結構；或者，名稱查找可以懶惰地進行（可能帶有某些快取），這樣就不需要保留將名稱綁定到定義的表。我傾向於第一種選擇，但這實際上不在本 RFC 的範圍內。

### `pub(restricted)`

在本 RFC 涉及隱私系統的地方，存在一些涉及 `pub(path)` 形式的受限可見性的邊緣情況。我預計精確的解決方案將在實作期間確定，本 RFC 應相應修訂以反映這些選擇。


## References

* [Niko 的原型](https://github.com/nikomatsakis/rust-name-resolution-algorithm)
* [部落格文章](http://ncameron.org/blog/name-resolution/)，包含關於名稱解析演算法如何與集合作用域衛生性（sets of scopes hygiene）互動的詳細資訊。
