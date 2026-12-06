# 适配自检脚本

默认扫描 `TMessagesProj/src/main/java` 与 `src/main/kotlin`（`--roots` 可改），`.kt` 里的扩展函数 `fun Receiver.name(...)` 也算作成员。

这几个脚本假设仓库处于「NagramX 功能 + 官方 Telegram Android」的合入态（分支 `adapt/**`）。
每个都返回 0 = 干净，1 = 发现问题。

| 脚本 | 查什么 | 典型症状 |
|---|---|---|
| `check_dangling_calls.py` | NagramX 在 `portlist/*.nx.diff` 里新增过、但当前树里**没有任何定义**的方法名，并且仍被调用 | 回退某个文件时把它的私有 helper 一起带走了（`ChatAttachAlert.translateComment`） |
| `check_config_drift.py` | 旧式读取 `getMessagesController().<flag>`（13.4.4 已改成 `.config.<flag>.get()`） | 合并后的新代码沿用 NagramX 的旧写法 |
| `check_signature_drift.py` | 调用点参数个数与同名方法声明都不匹配（按参数个数近似，忽略类型/重载解析） | 上游改了方法签名，合并后的代码还传旧参数 |
| `check_imports.py` | `import` 指向的类在树里不存在（按文件声明的 package 建索引，认 static import / `*Kt` / Kotlin 顶层声明 / `a.b.*`） | 上游把文件删了，合并照删，但 fork 代码还在 import（`messenger/pip/**`、`blur3/source/**`） |
| `check_resources.py` | `R.string/drawable/id/style/...` 指向不存在的资源 | 资源改名（`StickersNameInfo` → `StickersNameInfo2`）或整组资源丢失 |
| `check_missing_members.py` | 在核心单例（`MessagesController` / `SharedConfig` / `NotificationCenter` …）上引用、但该类**已不再声明**的成员 | 上游重构时删掉的字段（`MessagesController.roundVideoSize`） |

`dangling_allow.txt` / `signature_drift_allow.txt` 里列的是**扫描器看不见的定义**（平台 API、上游自身不一致），不算合并引入的问题：`getOnBackInvokedDispatcher`（API 33 平台方法）、`MediaDataController.searchMessagesInChat`。

原来列的是**上游自身就不一致**的调用（当前只有 `MediaDataController.searchMessagesInChat`，
已在 `git show 7606ec2c4` 里核实过），不算合并引入的问题。

```bash
python3 Tools/adaptation/check_dangling_calls.py
python3 Tools/adaptation/check_config_drift.py
python3 Tools/adaptation/check_missing_members.py
python3 Tools/adaptation/check_signature_drift.py
python3 Tools/adaptation/check_imports.py
python3 Tools/adaptation/check_resources.py
```

`portlist/` 里是 10 个「整文件回退」的 NagramX 原始增量（相对官方 12.10.0），
回填这些文件时当参考用；脚本也依赖它来提取 NagramX 新增的成员名。

CI 里的 `static-checks` job 会跑这六个脚本，失败即红。`resources_allow.txt` 记录的是上游自身就缺的资源引用。
