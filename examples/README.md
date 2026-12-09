# 先索引，再读取目标内容

流程示意；附本次真实查询输出，源路径已泛化。

![先索引，再读取目标内容](images/workflow.png)

本次对一份已有WPS导出的匿名业务流程PDF建立索引，使用干净文字层，无需OCR。随后搜索“费用”，结果见 [真实查询输出](查询结果.txt)。原客户文档及本机缓存不公开。

```sh
scripts/docread index /path/to/source.pdf --ocr never
scripts/docread search /path/to/source.pdf 费用 --max-hits 3 --context 1
```

## 如何复用

```text
请使用 $read-local-documents，参考本例的组织方法处理我提供的材料。
使用我自己的项目事实、模板和输出目录；保留已经确认的范围。
```
