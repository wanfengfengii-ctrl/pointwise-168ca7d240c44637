# WaveVault 录波库

WaveVault 是疲劳台架使用的目录式录波库。采集端成批写入测点原样，质检端读取单键或具名范围内的原样，值班端在线压实数据目录。每份原样由小端有符号 16 位整数计数组成，空原样允许存在。一个目录由一个进程打开，同一实例可以供多个线程使用。

```python
from wavevault import Vault, encode_samples, review

with Vault('station') as vault:
    vault.write({'left': encode_samples([-3, 4]), 'right': encode_samples([10, 14])})
    with vault.snapshot() as readings:
        print(review(readings.rows()))
    vault.compact()
```

`Vault(path, hook=None)` 打开或创建目录。`write(mapping, tag='')` 接收非空的字符串键到原样 bytes 的映射，成功返回整数回执。`tag` 用于本班次的观察标签，整数回执可用于记录一次成功写入。键为非空 UTF-8 字符串，编码长度至多 1024 字节，批正文最大 128 MiB。原样必须是完整的整数计数序列。非法批整体拒绝。

`get(key)` 返回当前原样或 `None`。`snapshot(start=None, stop=None)` 返回可关闭的范围读点，区间左闭右开，省略任一端表示无该端限制。`rows()` 返回按键排序的 `(key, bytes)` 列表。`review(rows)` 返回每键样点数及整数峰峰值，空样值的峰峰值为 `None`。`compact()` 执行一次在线压实，静止库中的重复历史写入可由压实回收。正常关闭后可重开原目录。

用于重演班次的观察回调签名为 `hook(event, tag)`。事件 `batch-partial` 表示该批原样的实际写入已完成一部分且整体写入尚未完成，标签为 write 的 tag。事件 `compact-partial` 表示压实输出已经实际写入一部分、压实尚未完成，标签为空字符串。回调可在所在操作的线程内等待。`disk_peak` 返回实例存续期间库目录文件逻辑字节总量的已观测峰值，包括临时文件和仍打开的已解除链接文件。目录内整数及原样采用 V1 二进制格式，正当的已有 V1 数据可直接打开。

## 本地入口

- `python3 -B -m unittest discover -s tests -v` 运行库的原业务回归。
- `python3 -B incident.py --cut all --payload-mib 8` 重演事故并输出各读点、重开结果及文件峰值。每批总载荷为给定 MiB 数，传入 0 时使用小样本。
- `python3 -B verify.py` 依次运行回归和事故核验。

`.pointwise-runtime.json` 是运行清单，version 为 1，kind 为 cli。setup 是准备命令的 argv 列表，verify 和 demo 是各自的 argv 数组。无需安装第三方依赖。
