FC = gfortran
FFLAGS = -std=f2023 -Wall -Wextra -I src -Os
TEST_FFLAGS = $(FFLAGS) -fcheck=all
PLOT_FFLAGS = $(FFLAGS) -Oz -fno-asynchronous-unwind-tables

BUILD_DIR = build
TEST_BUILD_DIR = build-test
PLOT_BUILD_DIR = $(BUILD_DIR)/plot
PLOT_MOD_DIR = $(PLOT_BUILD_DIR)/mod
TEST_PLOT_BUILD_DIR = $(TEST_BUILD_DIR)/plot
TEST_PLOT_MOD_DIR = $(TEST_PLOT_BUILD_DIR)/mod
BIN_DIR = bin
MOD_DIR = $(BUILD_DIR)/mod
TEST_MOD_DIR = $(TEST_BUILD_DIR)/mod
PREFIX ?= /usr/local
DESTDIR ?=
HYPERFART_SKILL_PATH ?= skills/hyperfart/SKILL.md

HOST_OS := $(shell uname -s)
HOST_ARCH := $(shell uname -m)
ifeq ($(HOST_OS),Linux)
  ifeq ($(filter $(HOST_ARCH),x86_64 aarch64),)
    $(error Unsupported Linux architecture: $(HOST_ARCH))
  endif
  OS_SRC = src/os_linux.f90
  PLATFORM_LDFLAGS =
  PRODUCTION_LDFLAGS = -Wl,-s
else ifeq ($(HOST_OS),Darwin)
  ifeq ($(filter $(HOST_ARCH),x86_64 arm64),)
    $(error Unsupported macOS architecture: $(HOST_ARCH))
  endif
  # Use the same compiler driver defaults for C and Fortran on macOS.
  ifeq ($(origin CC),default)
    CC = $(FC)
  endif
  OS_SRC = src/os_darwin.f90
  PLATFORM_LDFLAGS = -lproc
  PRODUCTION_LDFLAGS = -Wl,-s
else
  $(error Unsupported operating system: $(HOST_OS))
endif

LIB_SRCS = src/statistics.f90 src/outliers.f90 src/tokenizer.f90 src/parameters.f90 src/environment.f90 src/shell_syntax.f90 src/metrics.f90 src/cli.f90 src/posix.f90 src/progress.f90 src/report.f90 src/string_builder.f90 src/export.f90
LIB_OBJS = $(patsubst src/%.f90,$(BUILD_DIR)/%.o,$(LIB_SRCS))
OS_OBJECT = $(patsubst src/%.f90,%.o,$(OS_SRC))
APP_OBJS = $(BUILD_DIR)/$(OS_OBJECT) $(LIB_OBJS) $(BUILD_DIR)/display_width.o $(BUILD_DIR)/main.o $(BUILD_DIR)/spawn_actions.o

TEST_BINS = $(BIN_DIR)/test_statistics $(BIN_DIR)/test_tokenizer \
            $(BIN_DIR)/test_parameters $(BIN_DIR)/test_environment \
            $(BIN_DIR)/test_shell_syntax \
            $(BIN_DIR)/test_metrics $(BIN_DIR)/test_cli $(BIN_DIR)/test_posix \
            $(BIN_DIR)/test_export $(BIN_DIR)/test_spawn_actions \
            $(BIN_DIR)/test_progress $(BIN_DIR)/test_plot

.PHONY: build test clean install

build: $(BIN_DIR)/hyperfart $(BIN_DIR)/hyperfart-plot $(BIN_DIR)/hyperfart-mcp

test: build $(TEST_BINS)
	./$(BIN_DIR)/test_statistics
	./$(BIN_DIR)/test_plot
	./$(BIN_DIR)/test_tokenizer
	./$(BIN_DIR)/test_parameters
	./$(BIN_DIR)/test_environment
	./$(BIN_DIR)/test_shell_syntax
	./$(BIN_DIR)/test_metrics
	./$(BIN_DIR)/test_cli
	./$(BIN_DIR)/test_export
	./$(BIN_DIR)/test_posix
	./$(BIN_DIR)/test_spawn_actions
	./$(BIN_DIR)/test_progress
	@if command -v valgrind >/dev/null 2>&1; then \
		sh test/leak_audit.sh ./$(BIN_DIR)/hyperfart ./$(BIN_DIR)/hyperfart-plot ./$(BIN_DIR)/hyperfart-mcp; \
	else \
		printf 'skip: leak audit (valgrind not installed)\n'; \
	fi
	sh test/cli_tests.sh ./$(BIN_DIR)/hyperfart
	sh test/test_install.sh ./$(BIN_DIR)/hyperfart
	python3 test/test_iteration.py ./$(BIN_DIR)/hyperfart
	python3 test/test_streams.py ./$(BIN_DIR)/hyperfart
	python3 test/test_signals_exit_codes.py ./$(BIN_DIR)/hyperfart ./$(BIN_DIR)/hyperfart-plot
	python3 test/test_locale_independence.py ./$(BIN_DIR)/hyperfart ./$(BIN_DIR)/hyperfart-plot
	python3 test/test_shell_syntax_edge.py ./$(BIN_DIR)/hyperfart
	python3 test/test_export_roundtrip.py ./$(BIN_DIR)/hyperfart
	python3 test/test_hyperfart_plot.py ./$(BIN_DIR)/hyperfart-plot
	python3 test/test_hyperfart_mcp.py ./$(BIN_DIR)/hyperfart-mcp
	HYPERFART_SKILL_PATH="$(HYPERFART_SKILL_PATH)" python3 test/test_hyperfart_skill.py
	python3 test/test_runtime_dependencies.py ./$(BIN_DIR)/hyperfart ./$(BIN_DIR)/hyperfart-plot ./$(BIN_DIR)/hyperfart-mcp
	python3 test/test_python_imports.py
	python3 test/verify_documentation.py ./$(BIN_DIR)/hyperfart
	python3 test/test_probe_definitions.py

install: build
	install -d "$(DESTDIR)$(PREFIX)/bin" \
		"$(DESTDIR)$(PREFIX)/share/man/man1" \
		"$(DESTDIR)$(PREFIX)/share/bash-completion/completions" \
		"$(DESTDIR)$(PREFIX)/share/zsh/site-functions" \
		"$(DESTDIR)$(PREFIX)/share/fish/vendor_completions.d"
	install -m 0755 "$(BIN_DIR)/hyperfart" "$(DESTDIR)$(PREFIX)/bin/hyperfart"
	install -m 0755 "$(BIN_DIR)/hyperfart-plot" "$(DESTDIR)$(PREFIX)/bin/hyperfart-plot"
	install -m 0755 "$(BIN_DIR)/hyperfart-mcp" "$(DESTDIR)$(PREFIX)/bin/hyperfart-mcp"
	install -m 0644 doc/hyperfart.1 "$(DESTDIR)$(PREFIX)/share/man/man1/hyperfart.1"
	install -m 0644 doc/hyperfart-plot.1 "$(DESTDIR)$(PREFIX)/share/man/man1/hyperfart-plot.1"
	install -m 0644 doc/hyperfart-mcp.1 "$(DESTDIR)$(PREFIX)/share/man/man1/hyperfart-mcp.1"
	install -m 0644 doc/completions/hyperfart.bash "$(DESTDIR)$(PREFIX)/share/bash-completion/completions/hyperfart"
	install -m 0644 doc/completions/hyperfart-plot.bash "$(DESTDIR)$(PREFIX)/share/bash-completion/completions/hyperfart-plot"
	install -m 0644 doc/completions/hyperfart-mcp.bash "$(DESTDIR)$(PREFIX)/share/bash-completion/completions/hyperfart-mcp"
	install -m 0644 doc/completions/hyperfart.zsh "$(DESTDIR)$(PREFIX)/share/zsh/site-functions/_hyperfart"
	install -m 0644 doc/completions/hyperfart-plot.zsh "$(DESTDIR)$(PREFIX)/share/zsh/site-functions/_hyperfart-plot"
	install -m 0644 doc/completions/hyperfart-mcp.zsh "$(DESTDIR)$(PREFIX)/share/zsh/site-functions/_hyperfart-mcp"
	install -m 0644 doc/completions/hyperfart.fish "$(DESTDIR)$(PREFIX)/share/fish/vendor_completions.d/hyperfart.fish"
	install -m 0644 doc/completions/hyperfart-plot.fish "$(DESTDIR)$(PREFIX)/share/fish/vendor_completions.d/hyperfart-plot.fish"
	install -m 0644 doc/completions/hyperfart-mcp.fish "$(DESTDIR)$(PREFIX)/share/fish/vendor_completions.d/hyperfart-mcp.fish"

clean:
	rm -rf $(BUILD_DIR) $(TEST_BUILD_DIR) $(BIN_DIR)

$(BUILD_DIR)/statistics.o: src/statistics.f90
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/outliers.o: src/outliers.f90 $(BUILD_DIR)/statistics.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/tokenizer.o: src/tokenizer.f90
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/parameters.o: src/parameters.f90 $(BUILD_DIR)/tokenizer.o $(BUILD_DIR)/metrics.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/environment.o: src/environment.f90 $(BUILD_DIR)/tokenizer.o $(BUILD_DIR)/parameters.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/shell_syntax.o: src/shell_syntax.f90
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/metrics.o: src/metrics.f90
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/cli.o: src/cli.f90 $(BUILD_DIR)/tokenizer.o $(BUILD_DIR)/parameters.o $(BUILD_DIR)/environment.o $(BUILD_DIR)/metrics.o $(BUILD_DIR)/posix.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/$(OS_OBJECT): $(OS_SRC) src/os_rusage.inc src/os_platform.inc
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/posix.o: src/posix.f90 $(BUILD_DIR)/tokenizer.o $(BUILD_DIR)/$(OS_OBJECT)
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/spawn_actions.o: src/spawn_actions.c
	@mkdir -p $(BUILD_DIR)
	$(CC) $(CFLAGS) -Wall -Wextra -c $< -o $@

$(BUILD_DIR)/display_width.o: src/display_width.f90 src/display_width_tables.inc
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/progress.o: src/progress.f90 $(BUILD_DIR)/display_width.o $(BUILD_DIR)/cli.o $(BUILD_DIR)/posix.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/report.o: src/report.f90 $(BUILD_DIR)/parameters.o $(BUILD_DIR)/metrics.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/string_builder.o: src/string_builder.f90
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/export.o: src/export.f90 $(BUILD_DIR)/report.o $(BUILD_DIR)/parameters.o $(BUILD_DIR)/string_builder.o $(BUILD_DIR)/metrics.o $(BUILD_DIR)/posix.o $(BUILD_DIR)/$(OS_OBJECT)
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/main.o: src/main.f90 $(BUILD_DIR)/$(OS_OBJECT) $(LIB_OBJS)
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BIN_DIR)/hyperfart: $(APP_OBJS)
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) $(APP_OBJS) $(PLATFORM_LDFLAGS) $(PRODUCTION_LDFLAGS) -o $@

$(PLOT_BUILD_DIR)/plot_json.o: src/plot_json.f90
	@mkdir -p $(PLOT_BUILD_DIR) $(PLOT_MOD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(PLOT_FFLAGS) -J $(PLOT_MOD_DIR) -I $(MOD_DIR) -I $(PLOT_MOD_DIR) -c $< -o $@

$(PLOT_BUILD_DIR)/plot_stats.o: src/plot_stats.f90 $(BUILD_DIR)/statistics.o $(BUILD_DIR)/outliers.o
	@mkdir -p $(PLOT_BUILD_DIR) $(PLOT_MOD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(PLOT_FFLAGS) -J $(PLOT_MOD_DIR) -I $(MOD_DIR) -I $(PLOT_MOD_DIR) -c $< -o $@

$(PLOT_BUILD_DIR)/plot_render.o: src/plot_render.f90 $(PLOT_BUILD_DIR)/plot_stats.o
	@mkdir -p $(PLOT_BUILD_DIR) $(PLOT_MOD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(PLOT_FFLAGS) -J $(PLOT_MOD_DIR) -I $(MOD_DIR) -I $(PLOT_MOD_DIR) -c $< -o $@

$(PLOT_BUILD_DIR)/hyperfart_plot.o: src/hyperfart_plot.f90 $(PLOT_BUILD_DIR)/plot_json.o $(PLOT_BUILD_DIR)/plot_stats.o $(PLOT_BUILD_DIR)/plot_render.o
	@mkdir -p $(PLOT_BUILD_DIR) $(PLOT_MOD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(PLOT_FFLAGS) -J $(PLOT_MOD_DIR) -I $(MOD_DIR) -I $(PLOT_MOD_DIR) -c $< -o $@

$(BIN_DIR)/hyperfart-plot: $(BUILD_DIR)/display_width.o $(PLOT_BUILD_DIR)/plot_json.o $(PLOT_BUILD_DIR)/plot_stats.o $(PLOT_BUILD_DIR)/plot_render.o $(PLOT_BUILD_DIR)/hyperfart_plot.o $(BUILD_DIR)/statistics.o $(BUILD_DIR)/outliers.o
	@mkdir -p $(PLOT_BUILD_DIR) $(PLOT_MOD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) $(PLOT_BUILD_DIR)/plot_json.o $(PLOT_BUILD_DIR)/plot_stats.o $(PLOT_BUILD_DIR)/plot_render.o $(PLOT_BUILD_DIR)/hyperfart_plot.o $(BUILD_DIR)/statistics.o $(BUILD_DIR)/outliers.o $(BUILD_DIR)/display_width.o $(PLATFORM_LDFLAGS) $(PRODUCTION_LDFLAGS) -o $@

$(BUILD_DIR)/mcp_json.o: src/mcp_json.f90
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/mcp_plot_tools.o: src/mcp_plot_tools.f90 $(BUILD_DIR)/mcp_json.o $(PLOT_BUILD_DIR)/plot_json.o $(PLOT_BUILD_DIR)/plot_stats.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(PLOT_BUILD_DIR) $(PLOT_MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -I $(PLOT_MOD_DIR) -c $< -o $@

$(BUILD_DIR)/mcp_bench.o: src/mcp_bench.f90 $(BUILD_DIR)/mcp_json.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -c $< -o $@

$(BUILD_DIR)/mcp_bench_posix.o: src/mcp_bench_posix.c
	@mkdir -p $(BUILD_DIR)
	$(CC) $(CFLAGS) -Wall -Wextra -c $< -o $@

$(BUILD_DIR)/hyperfart_mcp.o: src/hyperfart_mcp.f90 $(BUILD_DIR)/mcp_json.o $(BUILD_DIR)/mcp_plot_tools.o $(BUILD_DIR)/mcp_bench.o $(BUILD_DIR)/metrics.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) -J $(MOD_DIR) -I $(MOD_DIR) -I $(PLOT_MOD_DIR) -c $< -o $@

$(BIN_DIR)/hyperfart-mcp: $(BUILD_DIR)/metrics.o $(BUILD_DIR)/mcp_json.o $(BUILD_DIR)/mcp_plot_tools.o $(BUILD_DIR)/mcp_bench.o $(BUILD_DIR)/mcp_bench_posix.o $(PLOT_BUILD_DIR)/plot_json.o $(PLOT_BUILD_DIR)/plot_stats.o $(BUILD_DIR)/statistics.o $(BUILD_DIR)/outliers.o $(BUILD_DIR)/hyperfart_mcp.o
	@mkdir -p $(BUILD_DIR) $(MOD_DIR) $(BIN_DIR)
	$(FC) $(FFLAGS) $(BUILD_DIR)/metrics.o $(BUILD_DIR)/mcp_json.o $(BUILD_DIR)/mcp_plot_tools.o $(BUILD_DIR)/mcp_bench.o $(BUILD_DIR)/mcp_bench_posix.o $(PLOT_BUILD_DIR)/plot_json.o $(PLOT_BUILD_DIR)/plot_stats.o $(BUILD_DIR)/statistics.o $(BUILD_DIR)/outliers.o $(BUILD_DIR)/hyperfart_mcp.o $(PLATFORM_LDFLAGS) $(PRODUCTION_LDFLAGS) -o $@

$(TEST_BUILD_DIR)/statistics.o: src/statistics.f90
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/outliers.o: src/outliers.f90 $(TEST_BUILD_DIR)/statistics.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/tokenizer.o: src/tokenizer.f90
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/parameters.o: src/parameters.f90 $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/metrics.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/environment.o: src/environment.f90 $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/shell_syntax.o: src/shell_syntax.f90
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/metrics.o: src/metrics.f90
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/cli.o: src/cli.f90 $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/environment.o $(TEST_BUILD_DIR)/metrics.o $(TEST_BUILD_DIR)/posix.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/$(OS_OBJECT): $(OS_SRC) src/os_rusage.inc src/os_platform.inc
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/posix.o: src/posix.f90 $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/$(OS_OBJECT)
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/spawn_actions.o: src/spawn_actions.c
	@mkdir -p $(TEST_BUILD_DIR)
	$(CC) $(CFLAGS) -Wall -Wextra -c $< -o $@

$(TEST_BUILD_DIR)/progress.o: src/progress.f90 $(TEST_BUILD_DIR)/display_width.o $(TEST_BUILD_DIR)/cli.o $(TEST_BUILD_DIR)/posix.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/display_width.o: src/display_width.f90 src/display_width_tables.inc
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/report.o: src/report.f90 $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/metrics.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/string_builder.o: src/string_builder.f90
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(TEST_BUILD_DIR)/export.o: src/export.f90 $(TEST_BUILD_DIR)/report.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/string_builder.o $(TEST_BUILD_DIR)/metrics.o $(TEST_BUILD_DIR)/posix.o $(TEST_BUILD_DIR)/$(OS_OBJECT)
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) -c $< -o $@

$(BIN_DIR)/test_statistics: test/test_statistics.f90 $(TEST_BUILD_DIR)/statistics.o $(TEST_BUILD_DIR)/outliers.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/statistics.o $(TEST_BUILD_DIR)/outliers.o -o $@

$(BIN_DIR)/test_tokenizer: test/test_tokenizer.f90 $(TEST_BUILD_DIR)/tokenizer.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/tokenizer.o -o $@

$(BIN_DIR)/test_parameters: test/test_parameters.f90 $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/metrics.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/metrics.o -o $@

$(BIN_DIR)/test_environment: test/test_environment.f90 $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/environment.o $(TEST_BUILD_DIR)/metrics.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/environment.o $(TEST_BUILD_DIR)/metrics.o -o $@

$(BIN_DIR)/test_shell_syntax: test/test_shell_syntax.f90 $(TEST_BUILD_DIR)/shell_syntax.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/shell_syntax.o -o $@

$(BIN_DIR)/test_metrics: test/test_metrics.f90 $(TEST_BUILD_DIR)/metrics.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/metrics.o -o $@

$(BIN_DIR)/test_cli: test/test_cli.f90 $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/environment.o $(TEST_BUILD_DIR)/metrics.o $(TEST_BUILD_DIR)/cli.o $(TEST_BUILD_DIR)/posix.o $(TEST_BUILD_DIR)/$(OS_OBJECT) $(TEST_BUILD_DIR)/spawn_actions.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/environment.o $(TEST_BUILD_DIR)/metrics.o $(TEST_BUILD_DIR)/cli.o $(TEST_BUILD_DIR)/posix.o $(TEST_BUILD_DIR)/$(OS_OBJECT) $(TEST_BUILD_DIR)/spawn_actions.o $(PLATFORM_LDFLAGS) -o $@

$(BIN_DIR)/test_posix: test/test_posix.f90 $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/posix.o $(TEST_BUILD_DIR)/$(OS_OBJECT) $(TEST_BUILD_DIR)/spawn_actions.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/posix.o $(TEST_BUILD_DIR)/$(OS_OBJECT) $(TEST_BUILD_DIR)/spawn_actions.o $(PLATFORM_LDFLAGS) -o $@

$(BIN_DIR)/test_spawn_actions: test/test_spawn_actions.c $(TEST_BUILD_DIR)/spawn_actions.o
	@mkdir -p $(BIN_DIR)
	$(CC) $(CFLAGS) -Wall -Wextra $< $(TEST_BUILD_DIR)/spawn_actions.o $(PLATFORM_LDFLAGS) -o $@

$(BIN_DIR)/test_progress: test/test_progress.f90 $(TEST_BUILD_DIR)/progress.o $(TEST_BUILD_DIR)/display_width.o $(TEST_BUILD_DIR)/cli.o $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/environment.o $(TEST_BUILD_DIR)/metrics.o $(TEST_BUILD_DIR)/posix.o $(TEST_BUILD_DIR)/$(OS_OBJECT) $(TEST_BUILD_DIR)/spawn_actions.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/progress.o $(TEST_BUILD_DIR)/display_width.o $(TEST_BUILD_DIR)/cli.o $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/environment.o $(TEST_BUILD_DIR)/metrics.o $(TEST_BUILD_DIR)/posix.o $(TEST_BUILD_DIR)/$(OS_OBJECT) $(TEST_BUILD_DIR)/spawn_actions.o $(PLATFORM_LDFLAGS) -o $@

$(BIN_DIR)/test_export: test/test_export.f90 $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/export.o $(TEST_BUILD_DIR)/report.o $(TEST_BUILD_DIR)/metrics.o $(TEST_BUILD_DIR)/string_builder.o $(TEST_BUILD_DIR)/posix.o $(TEST_BUILD_DIR)/$(OS_OBJECT) $(TEST_BUILD_DIR)/spawn_actions.o
	@mkdir -p $(TEST_BUILD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_MOD_DIR) -I $(TEST_MOD_DIR) $< $(TEST_BUILD_DIR)/tokenizer.o $(TEST_BUILD_DIR)/parameters.o $(TEST_BUILD_DIR)/export.o $(TEST_BUILD_DIR)/report.o $(TEST_BUILD_DIR)/metrics.o $(TEST_BUILD_DIR)/string_builder.o $(TEST_BUILD_DIR)/posix.o $(TEST_BUILD_DIR)/$(OS_OBJECT) $(TEST_BUILD_DIR)/spawn_actions.o $(PLATFORM_LDFLAGS) -o $@

$(TEST_PLOT_BUILD_DIR)/plot_json.o: src/plot_json.f90
	@mkdir -p $(TEST_PLOT_BUILD_DIR) $(TEST_PLOT_MOD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_PLOT_MOD_DIR) -I $(TEST_MOD_DIR) -I $(TEST_PLOT_MOD_DIR) -c $< -o $@

$(TEST_PLOT_BUILD_DIR)/plot_stats.o: src/plot_stats.f90 $(TEST_BUILD_DIR)/statistics.o $(TEST_BUILD_DIR)/outliers.o
	@mkdir -p $(TEST_PLOT_BUILD_DIR) $(TEST_PLOT_MOD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_PLOT_MOD_DIR) -I $(TEST_MOD_DIR) -I $(TEST_PLOT_MOD_DIR) -c $< -o $@

$(TEST_PLOT_BUILD_DIR)/plot_render.o: src/plot_render.f90 $(TEST_PLOT_BUILD_DIR)/plot_stats.o
	@mkdir -p $(TEST_PLOT_BUILD_DIR) $(TEST_PLOT_MOD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_PLOT_MOD_DIR) -I $(TEST_MOD_DIR) -I $(TEST_PLOT_MOD_DIR) -c $< -o $@

$(BIN_DIR)/test_plot: test/test_plot.f90 $(TEST_BUILD_DIR)/display_width.o $(TEST_PLOT_BUILD_DIR)/plot_json.o $(TEST_PLOT_BUILD_DIR)/plot_stats.o $(TEST_PLOT_BUILD_DIR)/plot_render.o $(TEST_BUILD_DIR)/statistics.o $(TEST_BUILD_DIR)/outliers.o
	@mkdir -p $(TEST_PLOT_BUILD_DIR) $(TEST_PLOT_MOD_DIR) $(TEST_MOD_DIR) $(BIN_DIR)
	$(FC) $(TEST_FFLAGS) -J $(TEST_PLOT_MOD_DIR) -I $(TEST_MOD_DIR) -I $(TEST_PLOT_MOD_DIR) $< $(TEST_PLOT_BUILD_DIR)/plot_json.o $(TEST_PLOT_BUILD_DIR)/plot_stats.o $(TEST_PLOT_BUILD_DIR)/plot_render.o $(TEST_BUILD_DIR)/statistics.o $(TEST_BUILD_DIR)/outliers.o $(TEST_BUILD_DIR)/display_width.o -o $@
