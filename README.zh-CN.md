# bk-git 中文指南

[English](README.md) · [示例审查包](docs/example.md) · [逐文件清单](docs/example.json)

把 Git 暂存区或两次提交之间的改动整理成 Markdown，交给同事或 AI 审查。文件差异按整份收录，放不下的内容会记入清单。导出后还能重新比对，检查旧材料是否过期。

## 先用示例试一次

准备 Python 3.10 及以上版本和 Git 2.31 及以上版本。在 PowerShell 里运行以下命令。

```powershell
git clone https://github.com/bukuanhe-bl/bk-git.git
cd bk-git
py -3 examples/demo.py
```

如果电脑使用 `python` 命令，把 `py -3` 替换为 `python` 即可。示例在临时目录创建独立 Git 仓库。打开终端最后打印的 HTML 路径，可以切换中英文、搜索文件、查看跳过原因、另存 Markdown。

示例把免运费条件从“大于 50”改成“大于等于 50”。对应测试只检查了 49 和 51，漏掉了恰好等于 50 的订单。工具会把这份未修改的测试附在补丁后面，便于审查时发现缺口。它不会自动运行测试或判断业务正确性。

## 审查自己的代码

在目标项目中用 `git add` 暂存需要审查的改动，再回到本工具目录执行以下命令。将路径换成自己的项目位置。

```powershell
py -3 -m bk_git --repo "D:\Projects\my-app" -o review.md --report review.json --html review.html
py -3 -m bk_git --repo "D:\Projects\my-app" --check review.md
```

- 默认读取 HEAD 和暂存区。未暂存的修改和未跟踪文件不会进入结果，首次提交前按空仓库比较。
- `--base HEAD~1` 比较上一次提交与当前 HEAD。加 `--head 分支名` 可指定右侧提交，加 `--staged` 则指定暂存区。
- `--focus "src/*"` 优先收录匹配路径。`--exclude "internal/*"` 排除路径及其内容。参数可重复，区分大小写，星号可跨目录，排除规则优先。
- `--max-bytes 12000` 设置 Markdown 字节上限。默认 24000 字节，中文字符和英文字符占用的字节数可能不同。这个数不能直接当作模型的 Token 数。
- `--no-tests` 关闭同名测试匹配。默认通过文件名和后缀寻找测试，存在漏选和误选的可能。
- `--check` 按相同参数重新生成并逐字节比较，不改写文件。输出路径必须是新的，避免覆盖已有资料。
- `--fail-on-skip` 在存在未收录变更时返回 3。返回 0 表示操作成功，1 表示内容不一致，2 表示没有变更或存在输入、Git、文件读写错误。

## 分享前请检查

打开 HTML，查看“已跳过”和“查看全文”。搜索、筛选只影响画面，复制和另存始终包含完整审查包。若剪贴板受限，使用“另存为 .md”。

默认过滤部分凭据、软链接、大文件、二进制、生成文件等。规则可能漏检，也可能误判。旧代码、测试、路径和文档里都有可能保留敏感内容。HTML 内含所有已收录代码和清单，JSON 可能包含路径。请将文件保存在受审项目以外的私有目录，分享前逐项复核。详见[过滤规则与限制](SECURITY.md)。

从源码运行无需第三方 Python 包。需要全局命令时，可在虚拟环境内执行 `py -3 -m pip install .`，之后使用 `bk-git --help`。构建过程可能需要下载 setuptools。
