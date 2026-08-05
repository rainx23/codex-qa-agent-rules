# v6 规则验证清单

```text
python -m compileall -q scripts tests
python -m unittest discover -s tests -v
python scripts/qa.py regression
python scripts/qa_repo.py schema-check
python scripts/qa_repo.py formal-scan
python scripts/qa_repo.py docs-check
python scripts/qa_repo.py ci-check
python scripts/qa_repo.py release
```

业务 Local 目录使用 `python scripts/qa.py validate --input <five-file-dir>`。默认 CLI 不接受 `--engine`，发布门禁不依赖旧语义模型 Fixture 或完整文本 Golden。
