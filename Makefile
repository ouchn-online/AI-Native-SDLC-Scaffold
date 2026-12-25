.DEFAULT_GOAL := help
.PHONY: help test lint demo eval ci
ci: lint test eval
help:
	@echo "make ci - 运行 lint、test 和 eval"
	@echo "make test - 脚手架集成测试（不调用真实模型）"
	@echo "make lint - Python 与 Bash 语法检查"
	@echo "make eval - 离线技能/工具入口契约评测"
	@echo "make demo - 在临时目录演示完整任务流程"
test:
	python3 -m unittest discover -s tests -v
lint:
	python3 scripts/lint.py
demo:
	python3 scripts/demo.py

eval:
	python3 scripts/sdlc.py eval
