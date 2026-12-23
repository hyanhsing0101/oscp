# NOTE: this is a GNU Makefile.  You must use "gmake" rather than "make".
#
# Makefile for the threads assignment.  The threads assignment must
#  be done first!
#
# Copyright (c) 1992 The Regents of the University of California.
# All rights reserved.  See copyright.h for copyright notice and limitation 
# of liability and disclaimer of warranty provisions.

ifndef MAKEFILE_THREADS
define MAKEFILE_THREADS
yes
endef

include Makefile.local
include ../Makefile.common

endif # MAKEFILE_THREADS

# 自动建立构建目录，清空产物后也能直接 make。
$(ofiles): | $(obj_dir)
$(dfiles): | $(depends_dir)
$(program): | $(bin_dir)
$(obj_dir) $(bin_dir) $(depends_dir):
	mkdir -p $@

RUNNER ?=
.PHONY: check
check: $(program)
	python3 verify_lab3.py --runner "$(RUNNER)"

.PHONY: q1 q2 q3 q4 q5 q6
q1 q2 q3 q4 q5 q6: $(program)
q1:
	@$(call demo,$(RUNNER) ./nachos -rs 1)

q2:
	@$(call demo,$(RUNNER) ./nachos -rs 1 -d t)

q3:
	@$(call demo,$(RUNNER) ./nachos -rs 1 -barrier textbook)
	@$(call demo,$(RUNNER) ./nachos -rs 2 -barrier textbook)

q4:
	@$(call demo,$(RUNNER) ./nachos -rs 2 -barrier textbook)
	@$(call demo,$(RUNNER) ./nachos -rs 2 -barrier fixed)

q5:
	@$(call demo,$(RUNNER) ./nachos -rs 1 -delay none)
	@$(call demo,$(RUNNER) ./nachos -rs 7 -threads 3 -delay none -trace)
	@$(call demo,$(RUNNER) ./nachos -rs 7 -threads 3 -delay busy -trace)
	@$(call demo,$(RUNNER) ./nachos -rs 7 -threads 3 -delay sleep -trace)

q6:
	@$(call demo,$(RUNNER) ./nachos -rs 1 -delay none)
	@$(call demo,$(RUNNER) ./nachos -rs 1 -delay ticks)

demo = printf '\n【即将执行的指令】\n%s\n' "$(strip $(1))"; $(1)
