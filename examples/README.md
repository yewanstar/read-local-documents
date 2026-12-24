# 同一个关键词，三处不同含义

[返回首页](../README.md) · [完整查询输出](查询结果.txt) · [解析策略](../references/routing.md)

对一份由 WPS 导出的匿名业务流程 PDF 做了本地检索。该文件有可读文字层，建索引时关闭了 OCR。下列命令已将源文件路径替换为占位符。

```sh
scripts/docread index /path/to/source.pdf --ocr never
scripts/docread search /path/to/source.pdf 费用 --max-hits 3 --context 1
```

| 命中位置 | 可以读到什么 | 下一步 |
| --- | --- | --- |
| L6–L8 | “使用与费用”是栏目名称 | 找章节时有用 |
| L23–L25 | “API采购参考费用” | 需要查采购相关内容时优先看这里 |
| L45–L47 | 表格中的费用说明，句子被截断 | 回到对应页查看表格及相邻单元格 |

`--max-hits 3` 限制命中数，`--context 1` 保留前后各一行。相邻窗口会合并。若来源是图片 OCR，结果还能带出图片编号，方便回看。

![原文件、缓存、检索、局部读取和回看原图的流程示意](images/workflow.png)

## 手边没有文档也能试

在仓库根目录运行内置测试。测试使用临时样例和模拟输入，能验证相邻命中合并、图片 OCR 文本搜索、无命中退出码以及 Word 页码边界。

```sh
python3 -B -m unittest discover -s scripts
```

这组测试不需要原始客户文档。要检验自己电脑上的 PDF 提取或 OCR 效果，请用本地文件实际运行首页的索引和查询命令。
