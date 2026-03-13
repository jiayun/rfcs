> 本文為 [RFC 1640](https://rust-lang.github.io/rfcs/1640-duration-checked-sub.html) 的繁體中文翻譯。
> 如有疑義，以英文原文為準。

- Feature Name: `duration_checked`
- Start Date: 2016-06-04
- RFC PR: [rust-lang/rfcs#1640](https://github.com/rust-lang/rfcs/pull/1640)
- Rust Issue: [rust-lang/rust#35774](https://github.com/rust-lang/rust/issues/35774)

## 摘要
[summary]: #summary

本 RFC 為 `Duration` 新增 `checked_*` 系列方法，與 `usize` 等基本型別上已有的同名方法一致。

## 動機
[motivation]: #motivation

此功能在需要對 `Duration` 進行減法運算時特別有用，而這類情況相當常見。

一個抽象的範例是：每隔固定時間重複執行某段程式碼。

具體的應用場景包括網路服務或渲染程序以固定的每秒幀數輸出畫面。

範例程式碼如下：

```rust

// This function is called repeatedly
fn render() {
    // 10ms delay results in 100 frames per second
    let wait_time = Duration::from_millis(10);

    // `Instant` for elapsed time
    let start = Instant::now();

    // execute code here
    render_and_output_frame();

    // there are no negative `Duration`s so this does nothing if the elapsed
    // time is longer than the defined `wait_time`
    start.elapsed().checked_sub(wait_time).and_then(std::thread::sleep);
}
```

當然，這同樣適用於在進行 `Duration` 加法時避免產生 `panic!()`。

## 詳細設計
[design]: #detailed-design

詳細設計與現有的 `sub()` 方法完全相同，差別在於回傳 `Option<Duration>`，並將底層基本型別可能產生的 `None` 值向上傳遞：

```rust
impl Duration {
    fn checked_sub(self, rhs: Duration) -> Option<Duration> {
        if let Some(mut secs) = self.secs.checked_sub(rhs.secs) {
            let nanos = if self.nanos >= rhs.nanos {
                self.nanos - rhs.nanos
            } else {
                if let Some(secs) = secs.checked_sub(1) {
                    self.nanos + NANOS_PER_SEC - rhs.nanos
                }
                else {
                    return None;
                }
            };
            debug_assert!(nanos < NANOS_PER_SEC);
            Some(Duration { secs: secs, nanos: nanos })
        }
        else {
            None
        }
    }
}
```

所有其他新增的方法亦採用相同的做法，分別為：

- `checked_add()`
- `checked_sub()`
- `checked_mul()`
- `checked_div()`

## 缺點
[drawbacks]: #drawbacks

`None`。

## 替代方案
[alternatives]: #alternatives

替代方案就是不實作此功能，讓程式設計師自行撰寫檢查邏輯。
這並非理想的做法。

## 未解決問題
[unresolved]: #unresolved-questions

`None`。
