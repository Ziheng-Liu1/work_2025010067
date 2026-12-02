# Week1 任务 2：C++ 示例工程

Ubuntu 20.04 + VSCode + g++ 的 Hello World 工程，配合 `../doc/` 里的实验报告使用。

## 文件说明

| 文件 | 作用 |
| --- | --- |
| `hello.cpp` | Hello World 源码（含中文输出） |
| `.vscode/tasks.json` | 构建任务：`Ctrl+Shift+B` 调用 g++ 编译 |
| `.vscode/launch.json` | 调试配置：`F5` 调用 gdb 调试 |
| `.gitignore` | 忽略编译产物（`hello`、`*.o`） |

## 怎么运行

```bash
g++ -g hello.cpp -o hello && ./hello
```

预期输出：

```text
Hello World from Ubuntu 20.04 + VSCode!
Week1 任务2：C++ 环境测试
```

在 VSCode 里打开本目录后，也可以：

- `Ctrl+Shift+B` 编译（走 `tasks.json`）
- `F5` 断点调试（走 `launch.json`）

## 环境

- Ubuntu 20.04.6 LTS（内核 5.15.0-139-generic）
- g++ 9.4.0（build-essential）
- VSCode 1.148.0 + 扩展 `ms-vscode.cpptools` 1.35.6
