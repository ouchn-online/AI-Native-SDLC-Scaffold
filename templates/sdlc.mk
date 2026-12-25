# TASK/BASE 进入 shell 前先按原始值校验（$(value) 不展开变量值本身，
# 防止值中的 $(shell ...) 在 Make 展开阶段被求值执行）。
TASK_RAW := $(value TASK)
BASE_RAW := $(value BASE)
ifneq ($(findstring ",$(TASK_RAW))$(findstring ',$(TASK_RAW))$(findstring ;,$(TASK_RAW))$(findstring |,$(TASK_RAW))$(findstring &,$(TASK_RAW))$(findstring $$,$(TASK_RAW))$(findstring `,$(TASK_RAW)),)
$(error TASK 含不允许字符；请只传 kebab-case 任务名)
endif
ifneq ($(findstring ",$(BASE_RAW))$(findstring ',$(BASE_RAW))$(findstring ;,$(BASE_RAW))$(findstring |,$(BASE_RAW))$(findstring &,$(BASE_RAW))$(findstring $$,$(BASE_RAW))$(findstring `,$(BASE_RAW)),)
$(error BASE 含不允许字符；请只传 Git 引用或提交 SHA)
endif
ifneq ($(words $(TASK_RAW)),0)
ifneq ($(words $(TASK_RAW)),1)
$(error TASK 只能是单个词，不能包含空白)
endif
endif
ifneq ($(words $(BASE_RAW)),0)
ifneq ($(words $(BASE_RAW)),1)
$(error BASE 只能是单个词，不能包含空白)
endif
endif

.PHONY: sdlc-doctor sdlc-test sdlc-lint sdlc-build sdlc-security sdlc-check
sdlc-doctor:
	python3 scripts/sdlc.py doctor
sdlc-test:
	python3 scripts/sdlc.py check test
sdlc-lint:
	python3 scripts/sdlc.py check lint
sdlc-build:
	python3 scripts/sdlc.py check build
sdlc-security:
	python3 scripts/sdlc.py check security
sdlc-check:
	python3 scripts/sdlc.py check all

.PHONY: sdlc-verify sdlc-eval
sdlc-verify:
	@case '$(TASK)' in *[!a-z0-9-]*|'') echo "TASK 须为 kebab-case 任务名" >&2; exit 1;; esac
	@case '$(BASE)' in *[!A-Za-z0-9._/-]*|*..*|'') echo "BASE 须为 Git 引用或提交 SHA" >&2; exit 1;; esac
	python3 scripts/sdlc.py verify "$(TASK)" --base "$(BASE)"
sdlc-eval:
	python3 scripts/sdlc.py eval
